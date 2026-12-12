#!/usr/bin/env python3
"""system_lib.py — shared plumbing for the qemu-system DADAO Linux rounds.

``m20-testcases-039`` runs the corpora that already have a qemu-user driver
(libc-test, Embench-IoT) on the **system** path: build the case ELFs with the
existing user-mode driver, put them in a test initramfs, boot the private
kernel image once, and read the per-case verdicts back from the guest
supervisor's markers.  This module is the common part:

  * the guest supervisor (``system_init.c``) builder;
  * the ``newc`` image builder (reuses
    ``userland/images/minifs/make_initramfs.py``'s writer, so the format cannot
    drift between the K6 image and this one);
  * the **private** kernel build (a separate ``O=`` tree under the runtime
    root; the shared ``.work/build/linux`` is never written);
  * the QEMU boot with ``run_group`` (own session, group kill, survivor check);
  * console marker parsing and the PASS/FAIL/BLOCKED classification.

Nothing here is a second source of truth for a corpus: enumeration, compile
command lines and the expected values stay in the user-mode drivers.  The only
new judgement is what a *system* run of an already-built ELF means (exit 0 =
the case's own verdict, as in the user rounds).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
for _sub in (("tools", "infra"), ("tools", "testcases"), ("tools", "linux")):
    _p = str(_REPO.joinpath(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)

#: Runtime root for every image / boot / result of this task.  Never inside the
#: repository: the delivered artefacts are the report and the drivers.
#: ``M20_SYSTEM_RUN`` is the shared name; ``M20_039_RUN`` stays honoured so the
#: 039 evidence script keeps working unchanged.
RUN_ROOT = Path(os.environ.get("M20_SYSTEM_RUN")
                or os.environ.get("M20_039_RUN")
                or "/tmp/opencode/m20-testcases-039/system").resolve()
KERNEL_BUILD = RUN_ROOT / "kbuild"

JOBS = int(os.environ.get("JOBS") or max(1, (os.cpu_count() or 4) * 3 // 4))
DEFAULT_CASE_TIMEOUT = 120
DEFAULT_BOOT_TIMEOUT = 3600

COPTS = ("-O2", "-g0")

ELFS_PER_IMAGE_WARN = 1500


class SetupError(RuntimeError):
    """A prerequisite is missing or unusable (driver exits 2)."""


# ---------------------------------------------------------------------------
# paths / primitives
# ---------------------------------------------------------------------------
def repo() -> Path:
    return _REPO


def toolchain_bin() -> Path:
    from tools.infra import build_musl
    return build_musl.TOOLCHAIN_BIN


def musl_src() -> Path:
    from tools.infra import build_musl
    return build_musl.MUSL_SRC


def busybox_product() -> Path:
    from userland.images.minifs import make_initramfs
    return make_initramfs.busybox_product()


def qemu_system() -> Path:
    return toolchain_bin() / "qemu-system-dadao"


def musl_include_flags() -> list[str]:
    musl = musl_src()
    flags = ["-nostdinc"]
    for d in ("arch/dadao", "arch/generic", "obj/include", "include"):
        flags += ["-I", str(musl / d)]
    return flags


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_checked(cmd, *, what: str, log: Path | None = None,
                env: dict | None = None,
                cwd: Path | None = None,
                ok_codes: tuple = (0,)) -> subprocess.CompletedProcess:
    """Run and fail loudly; stdout/stderr go to @log when given."""
    cmd = [str(c) for c in cmd]
    if log is not None:
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "wb") as fh:
            proc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT,
                                  env=env, cwd=cwd)
        text = ""
        if proc.returncode != 0:
            text = log.read_text(encoding="utf-8", errors="replace")[-4000:]
    else:
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env,
                              cwd=cwd)
        text = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode not in ok_codes:
        raise SetupError(f"{what}: rc={proc.returncode}\n$ {' '.join(cmd)}\n"
                         f"{text}")
    return proc


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False,
                                default=str) + "\n", encoding="utf-8")


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# guest supervisor
# ---------------------------------------------------------------------------
def build_supervisor() -> Path:
    """Compile ``system_init.c`` as the static musl PID 1."""
    src = Path(__file__).resolve().with_name("system_init.c")
    out = RUN_ROOT / "init"
    stamp = RUN_ROOT / "init.stamp"
    digest = sha256_file(src) + sha256_file(musl_src() / "lib" / "libc.a")
    if out.is_file() and stamp.is_file() and stamp.read_text() == digest:
        return out
    clang = toolchain_bin() / "clang"
    builtins = subprocess.run(
        [str(clang), "--target=dadao-unknown-elf", "-print-libgcc-file-name"],
        capture_output=True, text=True)
    if builtins.returncode != 0:
        raise SetupError("clang -print-libgcc-file-name failed: "
                         + builtins.stderr.strip()[:300])
    cmd = ([clang, "--target=dadao-unknown-elf"] + musl_include_flags()
           + list(COPTS) + [str(src), "-o", str(out),
                            str(musl_src() / "lib" / "crt1.o"),
                            str(musl_src() / "lib" / "libc.a"),
                            builtins.stdout.strip()])
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    run_checked(cmd, what="build guest supervisor")
    stamp.write_text(digest)
    return out


# ---------------------------------------------------------------------------
# dynamic busybox (test image only; the delivered image stays static)
# ---------------------------------------------------------------------------
def _busybox_dynamic_wrapper(build: Path) -> Path:
    """Same compile view as build_busybox, dynamic final link.

    The only difference from ``userland/busybox/build.py``'s wrapper is the
    final link line: ``crt1.o + libc.so + -dynamic-linker`` instead of
    ``crt1.o + libc.a``.  The config fragment stays ``config.min``; the single
    delta is ``CONFIG_STATIC=n`` (a link-mode switch, recorded in the manifest).
    """
    from userland.busybox import build as build_busybox
    uapi = build_busybox.build_dir() / "uapi"
    musl = musl_src()
    inc_parts = [f"-D__linux__ -isystem {uapi / 'include'}"]
    inc_parts += [f"-I{musl / d}" for d in build_busybox.MUSL_INCLUDE_DIRS]
    inc = " ".join(inc_parts)
    tools_dir = build / "tools"
    tools_dir.mkdir(parents=True, exist_ok=True)
    wrapper = tools_dir / "cc-dadao-dynamic"
    body = f"""#!/bin/sh
# Generated by tests/ee-system/system_lib.py (test image only).
T=dadao-unknown-elf
CLANG="{toolchain_bin() / 'clang'}"
MUSL="{musl}"
INC="-nostdinc {inc}"
LIB="-L$MUSL/lib"
link=1
for a in "$@"; do
  case "$a" in -c|-E|-S|-M|-MM|-r) link=0 ;; esac
done
if [ "$link" = 1 ]; then
  exec "$CLANG" --target=$T $INC $LIB "$@" -fPIC "$MUSL/lib/crt1.o" "$MUSL/lib/libc.so" -Wl,-dynamic-linker,/lib/ld-musl-dadao.so.1
fi
exec "$CLANG" --target=$T $INC -fPIC "$@"
"""
    wrapper.write_text(body)
    wrapper.chmod(0o755)
    return wrapper


def build_dynamic_busybox(log: Path | None = None) -> Path:
    """Build a dynamic busybox from the same ``config.min`` (link mode only)."""
    from userland.busybox import build as build_busybox
    out = RUN_ROOT / "busybox-dynamic" / "busybox"
    stamp = RUN_ROOT / "busybox-dynamic.stamp"
    src_static = _REPO / ".work" / "source" / "busybox"
    fragment = _REPO / "userland" / "busybox" / "config.min"
    digest = (sha256_file(fragment) + sha256_file(src_static / ".config")
              + sha256_file(musl_src() / "lib" / "libc.so"))
    if out.is_file() and stamp.is_file() and stamp.read_text() == digest:
        return out
    work = RUN_ROOT / "busybox-dynamic" / "src"
    shutil.rmtree(work, ignore_errors=True)
    shutil.copytree(src_static, work, symlinks=True,
                    ignore=shutil.ignore_patterns(".git"))
    cfg = work / ".config"
    text = cfg.read_text(encoding="utf-8")
    lines = [line for line in text.splitlines()
             if not line.startswith("CONFIG_STATIC=")]
    lines.append("CONFIG_STATIC=n")
    cfg.write_text("\n".join(lines) + "\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items()
           if k not in ("CC", "CFLAGS", "LDFLAGS", "CPPFLAGS", "HOSTCC",
                        "CROSS_COMPILE", "ARCH")}
    env.update(SOURCE_DATE_EPOCH="0", LC_ALL="C", LANG="C", TZ="UTC",
               PATH=f"{toolchain_bin()}:{env.get('PATH', '')}")
    hostcc = os.environ.get("HOSTCC") or "gcc"
    wrapper = _busybox_dynamic_wrapper(RUN_ROOT / "busybox-dynamic")
    # The object files were produced for the static variant; -fPIC is a
    # compile-time flag, so reuse would silently link non-PIC objects.  Clean
    # (the config delta CONFIG_STATIC=n alone does not force recompilation).
    run_checked(["make", "clean"], what="busybox dynamic make clean",
                log=log, env=env, cwd=work)
    for args, what in ((["make", f"HOSTCC={hostcc}", "silentoldconfig"],
                         "busybox dynamic silentoldconfig"),
                        (["make", f"-j{JOBS}", "ARCH=dadao", f"CC={wrapper}",
                          f"HOSTCC={hostcc}",
                          f"STRIP={toolchain_bin() / 'llvm-strip'}"],
                         "busybox dynamic build")):
        run_checked(args, what=what, log=log, env=env, cwd=work)
    # The loop above must run in the source copy.
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(work / "busybox", out)
    stamp.write_text(digest)
    return out


# ---------------------------------------------------------------------------
# initramfs image
# ---------------------------------------------------------------------------
class Entry:
    __slots__ = ("name", "mode", "data", "rdevmajor", "rdevminor", "kind")

    def __init__(self, name, mode, data=b"", *, rdevmajor=0, rdevminor=0,
                 kind="file"):
        self.name = name
        self.mode = mode
        self.data = data
        self.rdevmajor = rdevmajor
        self.rdevminor = rdevminor
        self.kind = kind


MODE_DIR = 0o040755
MODE_FILE = 0o100755
MODE_SYMLINK = 0o120777
MODE_CHARDEV = 0o020600


def _parents(name: str) -> list[str]:
    parts = name.split("/")[:-1]
    return ["/".join(parts[:i]) for i in range(1, len(parts) + 1)]


def build_image(entries: list[Entry], image_path: Path) -> dict:
    """Write one deterministic newc archive and verify it by re-parsing.

    Every payload is a build product of the same inputs, so the writer reuses
    ``userland/images/minifs/make_initramfs.py``'s ``_newc_entry``
    (mtime 0, uid/gid 0, lexicographic order) and then reads the bytes back.
    A silently dropped entry (e.g. a case ELF) fails here instead of producing
    a half image.
    """
    from userland.images.minifs import make_initramfs as newc
    # Duplicate names are legal in newc but the last one wins on extraction;
    # deduplicate explicitly so a DSO shared by two cases cannot silently
    # shadow a different file.
    unique: dict[str, Entry] = {}
    for e in entries:
        if e.name in unique:
            if unique[e.name].data != e.data:
                raise SetupError(f"image entry {e.name!r} defined twice with "
                                 "different payloads")
            continue
        unique[e.name] = e
    entries = list(unique.values())
    names = {e.name for e in entries}
    for e in list(entries):
        for parent in _parents(e.name):
            if parent and parent not in names:
                entries.append(Entry(parent, MODE_DIR, kind="dir"))
                names.add(parent)
    entries.sort(key=lambda e: e.name)
    encoded = []
    for index, e in enumerate(entries):
        nlink = 2 + sum(1 for other in entries
                        if other.kind == "dir" and other.name != "."
                        and other.name.startswith(e.name + "/")
                        and "/" not in other.name[len(e.name) + 1:])
        encoded.append(newc._newc_entry(
            e.name, index + 1, e.mode, e.data,
            nlink=(nlink if e.kind == "dir" else 1), mtime=0,
            rdevmajor=e.rdevmajor, rdevminor=e.rdevminor))
    encoded.append(newc._newc_entry(newc.CPIO_TRAILER, 0, 0, b"", nlink=1,
                                    mtime=0))
    blob = b"".join(encoded)
    image_path.parent.mkdir(parents=True, exist_ok=True)
    image_path.write_bytes(blob)
    parsed = newc.parse_newc(blob)
    got = {p["name"] for p in parsed} - {newc.CPIO_TRAILER}
    want = {e.name for e in entries}
    if got != want or parsed[-1]["name"] != newc.CPIO_TRAILER:
        missing = sorted(want - got)
        extra = sorted(got - want - {newc.CPIO_TRAILER})
        raise SetupError(f"image verification failed: missing={missing[:5]} "
                         f"extra={extra[:5]}")
    manifest = {
        "image": image_path.name,
        "bytes": len(blob),
        "sha256": hashlib.sha256(blob).hexdigest(),
        "entries": len(entries),
        "files": {e.name: hashlib.sha256(e.data).hexdigest()
                  for e in entries if e.kind == "file"},
    }
    (image_path.parent / (image_path.name + ".manifest.json")).write_text(
        json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    return manifest


def standard_entries(*, dynamic: bool, busybox: Path,
                     busybox_dynamic: Path | None = None) -> list[Entry]:
    """The userland every test image starts from (K6 set minus the shell)."""
    entries = [
        Entry(".", MODE_DIR, kind="dir"),
        Entry("bin", MODE_DIR, kind="dir"),
        Entry("bin/busybox", MODE_FILE, busybox.read_bytes()),
        Entry("dev", MODE_DIR, kind="dir"),
        Entry("dev/console", MODE_CHARDEV, rdevmajor=240, rdevminor=0,
              kind="chardev"),
        Entry("dev/null", MODE_CHARDEV, rdevmajor=1, rdevminor=3,
              kind="chardev"),
        Entry("dev/zero", MODE_CHARDEV, rdevmajor=1, rdevminor=5,
              kind="chardev"),
        Entry("etc", MODE_DIR, kind="dir"),
        Entry("etc/passwd", MODE_FILE,
              b"root:x:0:0:root:/:/bin/sh\n"
              b"nobody:x:65534:65534:nobody:/:/bin/false\n"),
        Entry("proc", MODE_DIR, kind="dir"),
        Entry("sys", MODE_DIR, kind="dir"),
        Entry("tmp", 0o041777, kind="dir"),
        Entry("work", MODE_DIR, kind="dir"),
        Entry("work/data", MODE_DIR, kind="dir"),
        Entry("tests", MODE_DIR, kind="dir"),
        Entry("tests/src", MODE_DIR, kind="dir"),
        Entry("tests/src/functional", MODE_DIR, kind="dir"),
    ]
    # Applet links for the benchmark programs that call the shell or run
    # commands through popen()/system() (nbench's "uname -s -r").
    # ``kill``/``test`` are used by libc-test's popen and vfork cases through
    # ``/bin/sh -c``; the K6 image links them too.  Without them those cases
    # fail on the *image*, not on the kernel.
    for applet in ("sh", "uname", "ls", "ps", "cat", "echo", "grep", "cp",
                   "mv", "rm", "mkdir", "kill", "test", "["):
        entries.append(Entry(f"bin/{applet}", MODE_SYMLINK,
                             b"busybox", kind="symlink"))
    if dynamic:
        musl = musl_src()
        entries += [
            Entry("lib", MODE_DIR, kind="dir"),
            Entry("lib/ld-musl-dadao.so.1", MODE_FILE,
                  (musl / "lib" / "libc.so").read_bytes()),
            Entry("lib/libc.so", MODE_FILE,
                  (musl / "lib" / "libc.so").read_bytes()),
        ]
    if busybox_dynamic is not None:
        entries.append(Entry("bin/busybox.dyn", MODE_FILE,
                             busybox_dynamic.read_bytes()))
    return entries


def add_case(entries: list[Entry], guest_id: str, elf: Path,
             helpers: list[Path] = (), *, mirror_functional: bool = False
             ) -> None:
    """Place one built ELF (and its DSO helpers) under /tests."""
    entries.append(Entry(f"tests/{guest_id}", MODE_FILE, Path(elf).read_bytes()))
    for helper in helpers:
        h = Path(helper)
        entries.append(Entry(f"tests/{h.name}", MODE_FILE, h.read_bytes()))
        if mirror_functional:
            entries.append(Entry(f"tests/src/functional/{h.name}", MODE_FILE,
                                 h.read_bytes()))


def add_tree(entries: list[Entry], guest_dir: str, host_dir: Path) -> int:
    """Copy one prepared run directory into the image, byte for byte.

    ``m20-testcases-040``'s prepared run tree is produced by the user driver's
    own case preparation (unit copy + ``llvm_test_data`` + source glue +
    generated inputs), so the guest sees exactly the inputs the qemu-user run
    saw.  Symlinks are preserved as symlinks; nothing is regenerated here.
    """
    host_dir = Path(host_dir)
    if not host_dir.is_dir():
        raise SetupError(f"prepared run directory missing: {host_dir}")
    count = 0
    for path in sorted(host_dir.rglob("*")):
        rel = path.relative_to(host_dir).as_posix()
        name = f"{guest_dir}/{rel}"
        if path.is_symlink():
            entries.append(Entry(name, MODE_SYMLINK,
                                 os.readlink(path).encode(), kind="symlink"))
        elif path.is_dir():
            entries.append(Entry(name, MODE_DIR, kind="dir"))
        elif path.is_file():
            entries.append(Entry(name, MODE_FILE, path.read_bytes()))
        else:
            raise SetupError(f"unsupported file type in prepared tree: {path}")
        count += 1
    return count


def _quote(arg: str) -> str:
    if arg and not any(c in arg for c in " \t\n'\""):
        return arg
    if "'" in arg:
        raise SetupError(f"plan argument with a single quote: {arg!r}")
    return "'" + arg + "'"


def plan_line(guest_id: str, timeout: int, cwd: str, prog: str,
              argv: list[str] = ()) -> str:
    return " ".join([guest_id, str(timeout), cwd, _quote(prog)]
                    + [_quote(a) for a in argv])


# ---------------------------------------------------------------------------
# private kernel image (never the shared build tree)
# ---------------------------------------------------------------------------
def _config_replace(text: str, lines: list[str]) -> str:
    out = text.splitlines()
    for line in lines:
        symbol = line.split("=")[0]
        out = [x for x in out
               if not x.startswith(symbol + "=")
               and x != f"# {symbol} is not set"]
        out.append(line)
    return "\n".join(out) + "\n"


def build_kernel(cpio: Path, *, log_dir: Path | None = None) -> Path:
    """Build/reuse the private vmlinux with @cpio as the built-in initramfs.

    The shared ``.work/build/linux`` is never touched: ``DADAO_LINUX_BUILD`` is
    pointed at this task's ``kbuild`` before any Linux helper is imported.
    Config = the locked arch defconfig + the K6 probe pins + ``K6_SHELL`` (the
    boot continues to the initramfs ``/init``) + ``CONFIG_INITRAMFS_SOURCE``.
    """
    from kernel.tools.linux import make_defconfig as defconfig
    from kernel.tools.linux import config_pins
    from kernel.tests.unit.linux import check_k6 as k6
    log_dir = log_dir or (RUN_ROOT / "log")
    KERNEL_BUILD.mkdir(parents=True, exist_ok=True)
    prev = os.environ.get("DADAO_LINUX_BUILD")
    os.environ["DADAO_LINUX_BUILD"] = str(KERNEL_BUILD)
    try:
        cmd, _vars = defconfig.kernel_make_base()   # honours DADAO_LINUX_BUILD
        config = KERNEL_BUILD / ".config"
        if not config.is_file():
            run_checked(cmd + ["defconfig"], what="private kernel defconfig",
                        log=log_dir / "kbuild-defconfig.log")
        pins = config_pins.config_lines(k6.CONFIG_PINS) + [
            k6.K6_SHELL_LINE,
            f'CONFIG_INITRAMFS_SOURCE="{cpio}"',
        ]
        config.write_text(
            _config_replace(config.read_text(encoding="utf-8"), pins),
            encoding="utf-8")
        run_checked(cmd + ["olddefconfig"], what="private kernel olddefconfig",
                    log=log_dir / "kbuild-olddefconfig.log")
        text = config.read_text(encoding="utf-8")
        if "CONFIG_DADAO_K6_SHELL=y" not in text:
            raise SetupError(
                "private kernel config lost CONFIG_DADAO_K6_SHELL=y")
        for symbol in k6.CONFIG_PINS:
            if re.search(rf"^{symbol}=[ym]$", text):
                raise SetupError(
                    f"private kernel config still enables probe {symbol}")
        run_checked(cmd + [f"-j{JOBS}", "vmlinux"],
                    what="private kernel vmlinux", log=log_dir / "kbuild.log")
    finally:
        if prev is None:
            os.environ.pop("DADAO_LINUX_BUILD", None)
        else:
            os.environ["DADAO_LINUX_BUILD"] = prev
    elf = KERNEL_BUILD / "vmlinux"
    if not elf.is_file():
        raise SetupError(f"{elf} was not produced")
    return elf


def build_bootrom() -> Path:
    from sim.tools.qemu import k0_boot_probe as k0
    path = RUN_ROOT / "bootrom" / "bootrom_k6g.bin"
    if path.is_file():
        return path
    k0.load_contract()
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    return Path(k0.build_firmware(str(RUN_ROOT / "bootrom"),
                                  name="bootrom_k6g.bin"))


# ---------------------------------------------------------------------------
# boot + parse
# ---------------------------------------------------------------------------
def boot(kernel: Path, tag: str, *, timeout: float = DEFAULT_BOOT_TIMEOUT
         ) -> tuple[str, dict]:
    """Boot @kernel to completion with a single overall watchdog."""
    text, meta = boot_round(kernel, tag, hard_timeout=timeout,
                            no_progress=timeout)
    return text, meta


def boot_round(kernel: Path, tag: str, *, hard_timeout: float,
               no_progress: float) -> tuple[str, dict]:
    """Boot @kernel; kill the group when the console makes no progress.

    ``no_progress`` is the wedge detector: the guest supervisor prints one
    marker per case, and its own per-case alarm fires inside ``case_timeout``,
    so a console that stays silent for longer than ``case_timeout + grace``
    means the *kernel* is stuck (a signal cannot interrupt it).  The host then
    kills the QEMU group and the caller resumes with the remaining plan --
    the wedged case is recorded as ``host-timeout`` and the batch continues.
    """
    import time as _time
    from tools.testcases import run_group
    qemu = qemu_system()
    if not os.access(qemu, os.X_OK):
        raise SetupError(f"qemu-system-dadao not executable: {qemu}")
    rom = build_bootrom()
    log = RUN_ROOT / "runs" / f"{tag}.console.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(qemu), "-machine", f"kaiwu-vast,bootrom-image={rom}",
           "-display", "none", "-serial", "none",
           "-chardev", "stdio,id=semi",
           "-semihosting-config", "enable=on,target=native,chardev=semi",
           "-kernel", str(kernel)]
    no_progress = float(no_progress)
    hard_timeout = float(hard_timeout)
    started = _time.monotonic()
    timed_out = False
    kernel_die = False
    with open(log, "wb") as fh:
        proc = run_group.start(cmd, stdout=fh, stderr=subprocess.STDOUT,
                               stdin=subprocess.DEVNULL)
        try:
            pgid = os.getpgid(proc.pid)
        except ProcessLookupError:
            pgid = None
        last_size = -1
        marker_count = 0
        read_pos = 0
        carry = b""
        deadline = started + no_progress
        while proc.poll() is None:
            now = _time.monotonic()
            # Progress means a *case marker* appeared, not "the console grew":
            # the kernel's page-fault diagnostics keep streaming during a hung
            # case and would otherwise mask a wedge forever.
            try:
                with open(log, "rb") as fh:
                    fh.seek(read_pos)
                    chunk = fh.read()
                    read_pos = fh.tell()
            except OSError:
                chunk = b""
            if chunk:
                # A fatal kernel die means the boot cannot make progress; kill
                # it immediately instead of waiting for the no-progress
                # deadline (m20-testcases-040 sees this on compute-heavy
                # cases, so the no-progress wait per event is pure overhead).
                # ``carry`` keeps a marker split across two 0.5 s reads.
                scan = carry + chunk
                if (b"dadao: die mode=" in scan
                        or b"is not a page-table cause" in scan):
                    kernel_die = True
                    run_group.kill_group(proc, 10.0)
                    break
                carry = scan[-64:]
                # ``SYS ALIVE`` is the capture-mode heartbeat: case output is
                # redirected to guest files, so a long case would otherwise
                # look like a wedge between BEGIN and END.
                marker_count += (chunk.count(b"SYS CASE ")
                                 + chunk.count(b"SYS DONE")
                                 + chunk.count(b"SYS ALIVE"))
                last_size = read_pos
                deadline = now + no_progress
            if now >= deadline or now - started >= hard_timeout:
                timed_out = True
                run_group.kill_group(proc, 10.0)
                break
            _time.sleep(0.5)
        proc.wait()
    survivors = run_group.group_members(pgid) if pgid is not None else []
    text = log.read_text(encoding="utf-8", errors="replace")
    # QEMU may exit on its own right after printing the fatal line, so the
    # last read can miss it; the final file is authoritative.
    if "dadao: die mode=" in text or "is not a page-table cause" in text:
        kernel_die = True
    meta = {
        "cmd": cmd,
        "log": str(log),
        "rc": proc.returncode,
        "timed_out": timed_out,
        "kernel_die": kernel_die,
        "survivors": survivors,
        "bytes": len(text),
        "seconds": round(_time.monotonic() - started, 1),
    }
    return text, meta


def execute_plan(rebuild, plan_lines: list[str], *, tag: str,
                 case_timeout: int, max_rounds: int = 64,
                 no_progress_s: float | None = None,
                 retry_host_timeouts: int = 1,
                 verbose=print) -> tuple[dict, list[dict]]:
    """Run @plan_lines, rebooting past a wedged case.

    ``rebuild(remaining_lines) -> (image, kernel, manifest)`` assembles the
    image for the *remaining* plan; the caller keeps every case ELF in it and
    only narrows the plan, so a reboot costs one cpio + kernel relink.

    Returns ``({guest_id: case_dict}, rounds)``.  A case that never ends before
    the host watchdog is ``status="host-timeout"`` and does not stop the rest.
    """
    remaining = list(plan_lines)
    done: dict[str, dict] = {}
    rounds: list[dict] = []
    for attempt in range(max_rounds):
        if not remaining:
            break
        image, kernel, manifest = rebuild(remaining)
        no_progress = (no_progress_s if no_progress_s is not None
                       else case_timeout + 15)
        hard = max(600.0, len(remaining) * (case_timeout + 20) * 1.5 + 600)
        verbose(f"[system] boot round {attempt}: {len(remaining)} case(s), "
                f"no-progress={no_progress}s hard={int(hard)}s")
        text, meta = boot_round(kernel, f"{tag}-r{attempt}",
                                hard_timeout=hard, no_progress=no_progress)
        parsed = parse_console(text)
        round_ids = [line.split()[0] for line in remaining]
        for gid in round_ids:
            if gid in parsed["cases"]:
                done[gid] = parsed["cases"][gid]
        in_flight = None
        if not parsed["done"]:
            for gid in parsed["order"]:
                if gid not in parsed["cases"]:
                    in_flight = gid
        tail = "\n".join(text.splitlines()[-12:])
        if in_flight is not None and in_flight not in done:
            done[in_flight] = {"guest_id": in_flight, "rc": None,
                               "status": "host-timeout",
                               "output": tail}
        elif in_flight is None and not parsed["done"] and remaining:
            # The guest wedged before naming a case (boot-time wedge): drop
            # the head of the plan so the next round makes progress.
            head = remaining[0].split()[0]
            done[head] = {"guest_id": head, "rc": None,
                          "status": "host-timeout", "output": tail}
            in_flight = head
        rounds.append({"attempt": attempt, "boot": meta,
                       "ended": len(parsed["cases"]),
                       "done_marker": parsed["done"],
                       "in_flight": in_flight,
                       "fatal": parsed["fatal"][:5]})
        remaining = [line for line in remaining
                     if line.split()[0] not in done]
        if parsed["done"] and not remaining:
            break
        if parsed["done"] and remaining:
            # The guest said it finished but a planned case is absent: the
            # supervisor's plan load failed.  Do not loop blindly.
            break
    # A `host-timeout` is a kernel wedge, not the case's verdict: retry those
    # cases once in a fresh boot.  If the wedge is intermittent they get their
    # real verdict; a deterministic wedge stays host-timeout (and is reported).
    for attempt in range(retry_host_timeouts):
        stuck = [line for line in plan_lines
                 if done.get(line.split()[0], {}).get("status") == "host-timeout"]
        if not stuck:
            break
        verbose(f"[system] retry {attempt + 1}: {len(stuck)} host-timeout "
                f"case(s) in a fresh boot")
        retry_done, retry_rounds = execute_plan(
            rebuild, stuck, tag=f"{tag}-retry{attempt + 1}",
            case_timeout=case_timeout, max_rounds=max_rounds,
            no_progress_s=no_progress_s, retry_host_timeouts=0,
            verbose=verbose)
        for gid, case in retry_done.items():
            if case.get("status") != "host-timeout":
                done[gid] = case
        rounds.extend(retry_rounds)
    return done, rounds



END_RE = re.compile(r"^SYS CASE END (\S+) rc=(-?\d+) status=(\w+)$")


def parse_console(text: str) -> dict:
    """Return {'cases': {id: {...}}, 'started': bool, 'done': bool, ...}.

    Output between ``SYS CASE BEGIN`` and ``SYS CASE END`` is kept per case.
    The kernel's early-console diagnostics (``K3 pf:`` …) are outside the
    markers and never attributed to a case.
    """
    cases: dict[str, dict] = {}
    order: list[str] = []
    current = None
    buf: list[str] = []
    started = done = False
    mounts: list[str] = []
    fatal: list[str] = []
    for line in text.splitlines():
        if line.startswith("SYS MOUNT "):
            mounts.append(line)
            continue
        if line == "SYS START":
            started = True
            continue
        if line.startswith("SYS FATAL"):
            fatal.append(line)
        if line.startswith("SYS CASE BEGIN "):
            current = line[len("SYS CASE BEGIN "):].strip()
            buf = []
            order.append(current)
            continue
        m = END_RE.match(line)
        if m and current is not None and m.group(1) == current:
            cases[current] = {
                "guest_id": current,
                "rc": int(m.group(2)),
                "status": m.group(3),
                "output": "\n".join(buf),
            }
            current = None
            buf = []
            continue
        if line == "SYS DONE cases=" + str(len(order)) or \
                line.startswith("SYS DONE"):
            done = True
            continue
        if current is not None:
            buf.append(line)
    # Do not synthesize an entry for an in-flight case: the caller must see it
    # as *missing* so its retry/host-timeout logic can decide.
    return {"cases": cases, "order": order, "started": started, "done": done,
            "mounts": mounts, "fatal": fatal}


def system_class(rc, status: str) -> str:
    """System verdict from the supervisor's status (guest's own exit code)."""
    if status == "timeout":
        return "blocked"
    if status == "signal":
        return "fail"
    if rc == 0:
        return "pass"
    if rc is None or status not in ("exit",):
        return "blocked"
    return "fail"


def missing_cases(plan_ids: list[str], parsed: dict) -> list[str]:
    got = set(parsed["cases"])
    return [cid for cid in plan_ids if cid not in got]


def host_free_gib() -> float | None:
    try:
        with open("/proc/meminfo") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) / 1024 / 1024
    except OSError:
        return None
    return None


def require_headroom(min_gib: float = 8.0) -> None:
    free = host_free_gib()
    if free is not None and free < min_gib:
        raise SetupError(f"only {free:.1f} GiB available; need >= {min_gib:.0f}")


def leftovers(tag: str) -> list[int]:
    """Live processes whose command line mentions @tag (host residue check)."""
    pids = []
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            cmdline = Path(f"/proc/{name}/cmdline").read_bytes()
        except OSError:
            continue
        if tag.encode() in cmdline:
            try:
                state = Path(f"/proc/{name}/stat").read_text().split(") ", 1)[1][0]
            except (OSError, IndexError):
                continue
            if state != "Z":
                pids.append(int(name))
    return sorted(pids)
