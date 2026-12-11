#!/usr/bin/env python3
"""Build the DADAO rootfs with Buildroot's external-tree machinery (M23).

This is the one build entry point (ADR-0071 D4).  It is deliberately a thin
driver: the *recipes* live in ``userland/buildroot/external/``, the *patches* in
``userland/buildroot/patches`` (managed by ``tools/infra/make_patch.py``), and
the *toolchain* is this repo's clang + musl sysroot, exposed to Buildroot as a
GCC-shaped external toolchain generated at run time (absolute host paths never
enter the committed tree).

What it does
------------
1. **External toolchain** -- generate ``<build>/toolchain`` from
   ``userland/buildroot/toolchain/cc-wrapper.sh.in``: ``<prefix>-gcc/g++/…``
   wrappers that answer Buildroot's GCC probes and drive clang/llvm tools, plus
   a GNU-layout sysroot (musl public headers + kernel uapi + musl libs).
2. **Kernel uapi** -- ``make headers_install`` from the locked kernel checkout
   into that sysroot (busybox applets include ``<linux/...>``; musl ships no
   uapi headers).
3. **BusyBox config** -- start from our 1.38.0 tree's ``defconfig``, overlay
   ``userland/busybox/config.min`` (the single truth), resolve dependencies
   with ``silentoldconfig`` and re-assert every symbol (same code as
   ``userland/busybox/build.py``, imported not copied).
4. **Buildroot** -- out-of-tree build (``O=``), external tree
   ``userland/buildroot/external``, ``SOURCE_DATE_EPOCH=0``; busybox source is
   the patched private tree via ``<PKG>_OVERRIDE_SRCDIR`` (so the v5 patch set
   is what gets built, never the upstream tarball), and no kernel is built.
5. **Manifest** -- per-entry content SHA-256 (no timestamps), plus a
   ``--check-repro`` mode that builds a second clean tree and compares the two
   manifests.

Host paths (toolchain bin, musl sysroot, Buildroot output, download cache) are
runtime values passed on the command line; nothing here is committed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

from tools.infra import paths as install_paths  # noqa: E402
from userland.busybox import build as bb  # noqa: E402
from kernel.tools.linux import paths as linux_paths  # noqa: E402

EXTERNAL = REPO / "userland" / "buildroot" / "external"
TOOLCHAIN_TEMPLATE = REPO / "userland" / "buildroot" / "toolchain" / "cc-wrapper.sh.in"
DEFCONFIG = EXTERNAL / "configs" / "dadao_vast_defconfig"
BUSYBOX_SRC_DEFAULT = REPO / ".work" / "source" / "busybox"
EMBENCH_SRC_DEFAULT = REPO / ".work" / "source" / "embench-iot"

PREFIX = "dadao-unknown-linux-musl"
QUEUE_H_URL = ("https://github.com/NetBSD/src/raw/"
               "03be82a6b173b3c62116b7a186067fed3004dd44/sys/sys/queue.h")


class BuildError(RuntimeError):
    """A prerequisite or build step failed; the caller must not continue."""


def run(cmd: list[str], *, cwd: Path | None = None, env: dict | None = None,
        log: Path | None = None, what: str = "") -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=cwd, env=env, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if log is not None:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(proc.stdout, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        tail = "\n".join(proc.stdout.splitlines()[-40:])
        raise BuildError(f"{what or 'command'}: rc={proc.returncode}\n$ {' '.join(cmd)}\n{tail}")
    return proc


# ── external toolchain root ────────────────────────────────────────────────

def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def make_toolchain_root(root: Path, uapi_include: Path | None) -> Path:
    """Generate a GCC-shaped toolchain root; returns its bin directory."""
    clang_bin = install_paths.host_toolchain_bin()
    musl = install_paths.target_sysroot_dir()
    for exe in ("clang", "clang++", "llvm-ar", "llvm-nm", "llvm-strip",
                "llvm-objcopy", "llvm-objdump", "llvm-readobj", "lld"):
        if not (clang_bin / exe).is_file():
            raise BuildError(f"toolchain binary missing: {clang_bin / exe} "
                             f"(run 'make install-host')")
    if not (musl / "lib" / "libc.so").is_file():
        raise BuildError(f"musl sysroot missing: {musl}/lib/libc.so "
                         f"(run 'make build-musl-shared')")

    if root.exists():
        shutil.rmtree(root)
    bin_dir = root / "bin"
    sysroot = root / "sysroot"
    (sysroot / "usr" / "include").mkdir(parents=True)
    (sysroot / "lib").mkdir(parents=True)

    # Headers: musl's public set is self-contained (bits/ included), then the
    # kernel uapi tree is overlaid (linux/, mtd/, asm/).
    shutil.copytree(musl / "include", sysroot / "usr" / "include", symlinks=True,
                    dirs_exist_ok=True)
    if uapi_include is not None:
        shutil.copytree(uapi_include, sysroot / "usr" / "include", symlinks=True,
                        dirs_exist_ok=True)
    # Libraries are copied (not symlinked): Buildroot derives the sysroot from
    # `readlink -f $(gcc -print-file-name=libc.a)`, and a symlink would point
    # back at the shared install root, hiding usr/include from the staging copy.
    shutil.copytree(musl / "lib", sysroot / "lib", symlinks=True,
                    dirs_exist_ok=True)

    dumpversion = run([str(clang_bin / "clang"), "-dumpversion"], what="clang -dumpversion").stdout.strip()
    template = TOOLCHAIN_TEMPLATE.read_text(encoding="utf-8")
    rendered = (template
                .replace("@CLANG@", str(clang_bin / "clang"))
                .replace("@CLANGXX@", str(clang_bin / "clang++"))
                .replace("@SYSROOT@", str(sysroot))
                .replace("@PREFIX@", PREFIX)
                .replace("@DUMPVERSION@", dumpversion or "unknown"))
    bin_dir.mkdir(parents=True)
    gcc = bin_dir / f"{PREFIX}-gcc"
    gcc.write_text(rendered, encoding="utf-8")
    gcc.chmod(0o755)
    for alias in ("g++", "cpp"):
        (bin_dir / f"{PREFIX}-{alias}").symlink_to(f"{PREFIX}-gcc")
    for name, target in {
            "ar": "llvm-ar", "nm": "llvm-nm", "ranlib": "llvm-ar",
            "strip": "llvm-strip", "objcopy": "llvm-objcopy",
            "objdump": "llvm-objdump", "readelf": "llvm-readobj",
            "ld": "lld", "as": "clang"}.items():
        (bin_dir / f"{PREFIX}-{name}").symlink_to(clang_bin / target)
    return bin_dir


# ── busybox config (our fragment is the single truth) ──────────────────────

def make_busybox_config(busybox_src: Path, work: Path) -> Path:
    if not (busybox_src / "Makefile").is_file():
        raise BuildError(f"busybox source not found: {busybox_src} "
                         f"(run tools/infra/private_source.sh busybox <task>)")
    scratch = work / "busybox-config"
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)
    env = os.environ.copy()
    env["LC_ALL"] = "C"
    run(["make", "-C", str(busybox_src), f"O={scratch}", "defconfig"],
        env=env, log=work / "busybox-defconfig.log", what="busybox defconfig")
    wanted = bb.read_fragment()
    bb.apply_fragment(scratch, wanted)
    run(["make", "-C", str(busybox_src), f"O={scratch}", "silentoldconfig"],
        env=env, log=work / "busybox-silentoldconfig.log", what="busybox silentoldconfig")
    bb.assert_config(scratch, wanted)
    out = work / "busybox.config"
    shutil.copyfile(scratch / ".config", out)
    return out


# ── download cache (queue.h) ───────────────────────────────────────────────

def ensure_queue_h(dl_dir: Path, buildroot_src: Path) -> None:
    """Pre-populate musl-compat-headers/queue.h, hash-verified.

    Buildroot's download of musl-compat-headers goes through a URL that is
    intermittently unreachable from this build host, and a stalled transfer
    must not hang the build.  The pinned bytes are fetched from the first
    reachable candidate (`DADAO_QUEUE_H_URL` override first, then Buildroot's
    own backup mirror and the github paths), with a hard per-request timeout;
    the hash comes from Buildroot's own .hash file, so the bytes are never
    trusted on the strength of the mirror.
    """
    hash_file = buildroot_src / "package" / "musl-compat-headers" / "musl-compat-headers.hash"
    expected = None
    for line in hash_file.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] == "sha256" and parts[2] == "queue.h":
            expected = parts[1]
    if expected is None:
        raise BuildError(f"queue.h hash not found in {hash_file}")
    dest = dl_dir / "musl-compat-headers" / "queue.h"
    if dest.is_file() and _sha256(dest) == expected:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    curl = shutil.which("curl")
    if curl is None:
        raise BuildError("curl is required to fetch musl-compat-headers/queue.h "
                         f"(set DADAO_QUEUE_H_URL or pre-populate the download cache)")
    candidates = [os.environ["DADAO_QUEUE_H_URL"]] if os.environ.get("DADAO_QUEUE_H_URL") else []
    candidates += [
        # Buildroot's backup mirror holds the exact tarball-member bytes.
        "https://sources.buildroot.net/musl-compat-headers/queue.h",
        QUEUE_H_URL,
        ("https://raw.githubusercontent.com/NetBSD/src/"
         "03be82a6b173b3c62116b7a186067fed3004dd44/sys/sys/queue.h"),
    ]
    tmp = dest.with_suffix(".tmp")
    failures = []
    for url in candidates:
        proc = subprocess.run(
            [curl, "-fsSL", "--retry", "2", "--connect-timeout", "15",
             "--max-time", "60", "-o", str(tmp), url],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if proc.returncode != 0:
            failures.append(f"{url}: curl rc={proc.returncode} {proc.stdout.strip()[:200]}")
            continue
        digest = _sha256(tmp)
        if digest != expected:
            failures.append(f"{url}: sha256 {digest} != {expected}")
            continue
        tmp.replace(dest)
        return
    raise BuildError("queue.h download failed from every candidate:\n  "
                     + "\n  ".join(failures))


# ── manifest ───────────────────────────────────────────────────────────────

def build_manifest(root: Path) -> dict:
    entries = []
    for path in sorted(root.rglob("*"), key=lambda p: p.relative_to(root).as_posix()):
        rel = path.relative_to(root).as_posix()
        st = path.lstat()
        mode = stat.S_IMODE(st.st_mode)
        if stat.S_ISLNK(st.st_mode):
            entries.append({"path": rel, "type": "symlink", "mode": mode,
                            "target": os.readlink(path)})
        elif stat.S_ISDIR(st.st_mode):
            entries.append({"path": rel, "type": "dir", "mode": mode})
        elif stat.S_ISREG(st.st_mode):
            entries.append({"path": rel, "type": "file", "mode": mode,
                            "size": st.st_size, "sha256": _sha256(path)})
        else:
            entries.append({"path": rel, "type": "other", "mode": mode})
    return {"format": 1, "root": ".", "timestamps": "excluded", "entries": entries}


def write_manifest(target: Path, out: Path) -> dict:
    manifest = build_manifest(target)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    return manifest


def manifest_diff(a: dict, b: dict) -> list[str]:
    ea = {e["path"]: e for e in a["entries"]}
    eb = {e["path"]: e for e in b["entries"]}
    problems = []
    for p in sorted(set(ea) | set(eb)):
        if ea.get(p) != eb.get(p):
            problems.append(p)
    return problems


# ── Buildroot invocation ───────────────────────────────────────────────────

def _manifest_component(name: str) -> dict:
    with (REPO / "manifests" / "components.lock.toml").open("rb") as stream:
        manifest = tomllib.load(stream)
    for comp in manifest.get("component", []):
        if comp.get("name") == name:
            return comp
    raise BuildError(f"component {name!r} not in manifests/components.lock.toml")


def prepare_buildroot_src(work: Path, explicit: Path | None) -> Path:
    """Return a source tree with userland/buildroot/patches applied.

    The shared checkout ``.work/source/buildroot`` is read-only for tasks
    (AGENTS.md write-mutex), so the default is a private clone under the build
    dir, checked out at the manifest commit and patched with the exported
    series (``tools/infra/apply_series.py --source``, idempotent).  An explicit
    ``--buildroot-src`` is used as-is and must already carry the series.
    """
    if explicit is not None:
        return explicit.resolve()
    component = _manifest_component("buildroot")
    tree = work / "buildroot-src"
    if not (tree / ".git").is_dir():
        if tree.exists():
            shutil.rmtree(tree)
        mirror = REPO / ".cache" / "buildroot.git"
        if not mirror.is_dir():
            raise BuildError(f"Buildroot mirror missing: {mirror} (run 'make fetch')")
        run(["git", "clone", "--shared", "--no-checkout", str(mirror), str(tree)],
            log=work / "buildroot-clone.log", what="buildroot clone")
        run(["git", "-C", str(tree), "checkout", "--detach", component["commit"]],
            log=work / "buildroot-checkout.log", what="buildroot checkout")
    run([sys.executable, str(REPO / "tools" / "infra" / "apply_series.py"),
         "--component", "buildroot", "--source", str(tree)],
        log=work / "buildroot-patch.log", what="buildroot apply-series")
    return tree


def run_buildroot(buildroot_src: Path, out: Path, dl: Path, tc_root: Path,
                  busybox_src: Path, embench_src: Path, work: Path,
                  jobs: int, defconfig: Path, phase0: bool) -> None:
    if not (buildroot_src / "Makefile").is_file():
        raise BuildError(f"Buildroot source not found: {buildroot_src} (run 'make fetch')")
    env = os.environ.copy()
    env["LC_ALL"] = "C"
    env["TZ"] = "UTC"
    env["SOURCE_DATE_EPOCH"] = "0"
    env["PATH"] = f"{tc_root / 'bin'}:{env.get('PATH', '')}"

    # The patch-set commit hash changes whenever the series is edited, and
    # Buildroot's setlocalversion puts it into BR2_VERSION_FULL (then into
    # perl's Config/my $myuname and /etc/os-release).  Pin the locked tag so
    # `--check-repro` compares build content, not the local commit id.
    version = _manifest_component("buildroot").get("shallow_ref", "")

    common = [
        "make", "-C", str(buildroot_src), f"O={out}",
        f"BR2_EXTERNAL={EXTERNAL}",
        f"BR2_DL_DIR={dl}",
        f"BR2_TOOLCHAIN_EXTERNAL_PATH={tc_root}",
        f"DADAO_EMBENCH_SRC={embench_src}",
    ]
    if version:
        common.append(f"BR2_VERSION_FULL={version}")
    local_mk = work / "local.mk"
    if not phase0:
        config = make_busybox_config(busybox_src, work)
        local_mk.write_text(
            f"BUSYBOX_OVERRIDE_SRCDIR = {busybox_src}\n", encoding="utf-8")
        common += [
            f"BR2_PACKAGE_BUSYBOX_CONFIG={config}",
            f"BUSYBOX_CONFIG_FILE={config}",
            f"BR2_PACKAGE_OVERRIDE_FILE={local_mk}",
        ]
    ensure_queue_h(dl, buildroot_src)

    run(common + [f"BR2_DEFCONFIG={defconfig}", "defconfig"], env=env,
        log=work / "defconfig.log", what="buildroot defconfig")
    run(common + [f"-j{jobs}"], env=env, log=work / "build.log",
        what="buildroot build")


def write_phase0_defconfig(path: Path) -> None:
    path.write_text("\n".join([
        "# Phase 0: external toolchain + one self-built package, no busybox.",
        "BR2_dadao=y",
        "BR2_TOOLCHAIN_EXTERNAL=y",
        "BR2_TOOLCHAIN_EXTERNAL_CUSTOM=y",
        "BR2_TOOLCHAIN_EXTERNAL_PREINSTALLED=y",
        'BR2_TOOLCHAIN_EXTERNAL_CUSTOM_PREFIX="dadao-unknown-linux-musl"',
        "BR2_TOOLCHAIN_EXTERNAL_CUSTOM_MUSL=y",
        "BR2_TOOLCHAIN_EXTERNAL_GCC_OLD=y",
        "BR2_TOOLCHAIN_EXTERNAL_HEADERS_6_12=y",
        "BR2_TOOLCHAIN_EXTERNAL_HAS_SSP=y",
        "BR2_SHARED_LIBS=y",
        "BR2_TARGET_GENERIC_HOSTNAME=\"dadao\"",
        "BR2_TARGET_GENERIC_ISSUE=\"DADAO Vast Linux\"",
        "BR2_INIT_NONE=y",
        "# BR2_PACKAGE_BUSYBOX is not set",
        "BR2_ROOTFS_DEVICE_CREATION_DYNAMIC_DEVTMPFS=y",
        "BR2_SYSTEM_BIN_SH_NONE=y",
        "BR2_PACKAGE_DADAO_LOAD=y",
        "",
    ]), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--build-dir", default=".work/build/rootfs")
    parser.add_argument("--dl-dir", default=None,
                        help="Buildroot download cache (default <build-dir>/dl)")
    parser.add_argument("--busybox-src", default=str(BUSYBOX_SRC_DEFAULT))
    parser.add_argument("--embench-src", default=str(EMBENCH_SRC_DEFAULT))
    parser.add_argument("--buildroot-src", default=None,
                        help="pre-patched Buildroot source tree (default: private "
                             "runtime clone + userland/buildroot/patches)")
    parser.add_argument("--defconfig", default=str(DEFCONFIG))
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    parser.add_argument("--phase0", action="store_true",
                        help="minimal defconfig (external toolchain + dadao-load)")
    parser.add_argument("--check-repro", action="store_true",
                        help="build a second clean tree and compare manifests")
    parser.add_argument("--manifest", default=None,
                        help="manifest output path (default <build-dir>/manifest.json)")
    args = parser.parse_args()

    work = Path(args.build_dir).resolve()
    work.mkdir(parents=True, exist_ok=True)
    busybox_src = Path(args.busybox_src).resolve()
    embench_src = Path(args.embench_src).resolve()
    buildroot_src = prepare_buildroot_src(
        work, Path(args.buildroot_src) if args.buildroot_src else None)
    dl = Path(args.dl_dir).resolve() if args.dl_dir else work / "dl"

    # kernel uapi for busybox applets; reuses the busybox builder's generator
    uapi = bb.uapi_tree(work, {**os.environ, "LC_ALL": "C", "SOURCE_DATE_EPOCH": "0"})
    tc_root = work / "toolchain"
    make_toolchain_root(tc_root, uapi / "include")

    defconfig = Path(args.defconfig)
    if args.phase0:
        defconfig = work / "phase0.defconfig"
        write_phase0_defconfig(defconfig)

    out = work / "output"
    run_buildroot(buildroot_src, out, dl, tc_root, busybox_src, embench_src,
                  work, args.jobs, defconfig, args.phase0)
    target = out / "target"
    if not target.is_dir():
        raise BuildError(f"buildroot produced no target dir: {target}")

    manifest_path = Path(args.manifest) if args.manifest else work / "manifest.json"
    manifest = write_manifest(target, manifest_path)
    print(f"rootfs: {target}")
    print(f"manifest: {manifest_path} ({len(manifest['entries'])} entries)")

    if args.check_repro:
        out2 = work / "output-repro"
        run_buildroot(buildroot_src, out2, dl, tc_root, busybox_src, embench_src,
                      work, args.jobs, defconfig, args.phase0)
        manifest2 = build_manifest(out2 / "target")
        diff = manifest_diff(manifest, manifest2)
        if diff:
            raise BuildError("reproducibility: manifests differ at: " + ", ".join(diff[:20]))
        print(f"reproducibility: OK ({len(diff)} differing entries)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BuildError as exc:
        print(f"build-rootfs: ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
