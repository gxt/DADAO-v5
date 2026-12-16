#!/usr/bin/env python3
"""make_fpga_linux_image.py — FPGA Linux image with an external minifs initramfs.

Builds the K6 delivery kernel configuration with **no embedded boot
initramfs**: the only built-in archive is an empty cpio newc trailer, while
the full minifs archive (`userland/images/minifs/make_initramfs.py`, complete
busybox) is handed to the board loader as the external initramfs at
`boot_info.initramfs_size` / VA 0x0200_0400_0000.

Steps (all runtime trees come from `kernel/tools/linux/paths.py`):

1. run `userland/images/minifs/make_initramfs.py` (same bytes the K6 image
   ships; no busybox fork/crop here), then re-verify the produced archive and
   `/init` / applet surface with the generator's own parser;
2. write an empty cpio newc archive (TRAILER!!! only) under the build tree and
   apply the K6 config slice with `CONFIG_INITRAMFS_SOURCE` pointing at it, so
   the kernel image cannot carry the minifs archive;
3. run `make_vmlinux.py` (ELF/ABI checks + code-range guard);
4. check the image really embeds only the empty archive (`__irf_end -
   __irf_start` small and the minifs /init marker absent), record md5/sizes
   and the loader byte count (sum of PT_LOAD memsz);
5. optionally copy the verified image, initramfs, manifest and a JSON record
   into `--out-dir`.

Usage:
  python3 kernel/tools/linux/make_fpga_linux_image.py [--jobs N]
        [--out-dir PATH]

Exit status: 0 = built and checked; 1 = check/build failed; 2 = setup error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from kernel.tools.linux import config_pins as pins            # noqa: E402
from kernel.tools.linux import make_defconfig as defconfig    # noqa: E402
from kernel.tools.linux import make_vmlinux as make_vmlinux   # noqa: E402
from kernel.tools.linux import paths as linux_paths           # noqa: E402
from userland.images.minifs import make_initramfs as initramfs  # noqa: E402

#: Every ``CONFIG_DADAO_*`` symbol of ``Kconfig.debug`` (``check-config-pins``
#: C3 holds the key set against the Kconfig); the K6 delivery image turns
#: every probe/boundary off and keeps the K6 continuation on.
CONFIG_PINS = {
    "CONFIG_DADAO_MEMRAS_SELFTEST": "n",
    "CONFIG_DADAO_K1_EARLY_STOP": "n",
    "CONFIG_DADAO_K2_EARLY_STOP": "n",
    "CONFIG_DADAO_K2_TIME_STOP": "n",
    "CONFIG_DADAO_K2_TIME_CASE": "n",
    "CONFIG_DADAO_K2_IRQ_TEST": "n",
    "CONFIG_DADAO_K2_TRAP_SELFTEST": "n",
    "CONFIG_DADAO_K2_SELFTEST_REENTRY": "n",
    "CONFIG_DADAO_K2_SELFTEST_CFXTRAP": "n",
    "CONFIG_DADAO_K2_SELFTEST_CFXESC": "n",
    "CONFIG_DADAO_K2_SELFTEST_UNKNOWN": "n",
    "CONFIG_DADAO_K4_STACK_SELFTEST": "0",
    "CONFIG_DADAO_K4_COW_SELFTEST": "0",
    "CONFIG_DADAO_K4_SELFTEST": "n",
    "CONFIG_DADAO_K4_SWITCH_SELFTEST": "n",
    "CONFIG_DADAO_K4_KTHREAD_SELFTEST": "n",
    "CONFIG_DADAO_K5_SYSCALL_SELFTEST": "n",
    "CONFIG_DADAO_K5_CLONE_SELFTEST": "n",
    "CONFIG_DADAO_K5_FUTEX_SELFTEST": "n",
    "CONFIG_DADAO_M45_ENTRY_SELFTEST": "n",
    "CONFIG_DADAO_K5_SIGNAL_SELFTEST": "n",
    "CONFIG_DADAO_K5_CLOCK_SELFTEST": "n",
    "CONFIG_DADAO_K5_PAGESZ_SELFTEST": "n",
}

K6_SHELL_LINE = "CONFIG_DADAO_K6_SHELL=y"
#: The minifs/image boot path has no block media; cfx_blk does not exist in
#: the FPGA RTL, so the kernel must not probe it (DADAO_OPEN_SUPV(cfx_blk) is
#: compiled only when the driver is enabled).
BLK_OFF_LINE = "CONFIG_DADAO_BLK=n"
#: `scripts/setlocalversion` appends the private source tree's patch-series
#: commit id under `CONFIG_LOCALVERSION_AUTO=y`; a fresh private tree has a new
#: commit id, so the kernel release string and vmlinux bytes would change per
#: tree.  Pin the release to the bare kernel version instead.
LOCALVERSION_AUTO_OFF_LINE = "CONFIG_LOCALVERSION_AUTO=n"
INITRAMFS_SOURCE_FMT = 'CONFIG_INITRAMFS_SOURCE="%s"'
EMBEDDED_IRF_MAX_BYTES = 1024
MINIFS_INIT_MARKER = b"DADAO initramfs:"
REQUIRED_CONFIG = {
    "CONFIG_BLK_DEV_INITRD": "y",
    "CONFIG_BINFMT_SCRIPT": "y",
    "CONFIG_DEVTMPFS": "y",
    "CONFIG_TMPFS": "y",
    "CONFIG_PROC_FS": "y",
    "CONFIG_SYSFS": "y",
}


class CheckError(Exception):
    """A built artifact violates the external-initramfs image contract."""


def _md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _config_value(config: str, symbol: str) -> str | None:
    for line in config.splitlines():
        if line.startswith(symbol + "="):
            return line.split("=", 1)[1].strip()
    return None


def _run(cmd: list[str], env: dict[str, str] | None = None) -> int:
    print(f"[INFO] {' '.join(cmd)}", flush=True)
    return subprocess.call(cmd, cwd=str(_REPO_ROOT), env=env)


def empty_newc() -> bytes:
    """A cpio newc archive with only the TRAILER!!! entry (no rootfs files)."""
    encoded = b"TRAILER!!!\0"
    header = b"070701" + b"".join(
        f"{value:08X}".encode() for value in (
            0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, len(encoded), 0
        ))
    body = header + encoded
    return body + b"\0" * (-len(body) % 4)


def build_initramfs() -> Path:
    rc = _run([sys.executable, str(_REPO_ROOT / "userland" / "images" /
                                   "minifs" / "make_initramfs.py")])
    if rc != 0:
        raise CheckError(f"make_initramfs.py failed (rc={rc})")
    cpio = linux_paths.linux_initramfs_dir() / "initramfs.cpio"
    manifest = linux_paths.linux_initramfs_manifest()
    init_file = linux_paths.linux_initramfs_dir() / "init"
    for path in (cpio, manifest, init_file):
        if not path.is_file():
            raise CheckError(f"initramfs build did not produce {path.name}")
    return cpio


def verify_initramfs(cpio: Path) -> dict:
    initramfs_dir = linux_paths.linux_initramfs_dir()
    data = cpio.read_bytes()
    if len(data) > initramfs.INITRAMFS_MAX_BYTES:
        raise CheckError(
            f"initramfs {len(data)} B exceeds cap {initramfs.INITRAMFS_MAX_BYTES} B")
    init_elf = (initramfs_dir / initramfs.MUSL_INIT_NAME).read_bytes()
    busybox_product = initramfs.busybox_product()
    busybox = busybox_product.read_bytes()
    entries = initramfs.verify_archive(data, init_elf, busybox)
    names = [entry["name"] for entry in entries]
    for required in ("init", "bin/busybox", "dev/console", "bin/sh", "bin/ls",
                     *initramfs.PSEUDO_DIRS):
        if required not in names:
            raise CheckError(f"minifs archive is missing /{required}")
    init_bytes = (initramfs_dir / "init").read_bytes()
    if init_bytes != initramfs.INIT_SCRIPT:
        raise CheckError("/init on disk differs from the generator's INIT_SCRIPT")
    if b"busybox --install -s /bin" not in init_bytes:
        raise CheckError("/init does not expand the full busybox applet set")
    applets = initramfs.busybox_applets()
    if "sh" not in applets or len(applets) < 400:
        raise CheckError(
            f"built busybox applet set looks cropped ({len(applets)} applets)")
    manifest = json.loads(linux_paths.linux_initramfs_manifest().read_text())
    if manifest.get("cpio", {}).get("size") != len(data):
        raise CheckError("manifest cpio size differs from the archive")
    if manifest.get("cpio", {}).get("sha256") != _sha256(data):
        raise CheckError("manifest cpio sha256 differs from the archive")
    if manifest.get("busybox", {}).get("sha256") != _sha256(busybox):
        raise CheckError("manifest busybox sha256 differs from the build product")
    print(f"[PASS] minifs cpio: {len(data)} B, {len(entries) - 1} entries, "
          f"busybox applets={len(applets)}, /init={len(init_bytes)} B")
    return {"size": len(data), "md5": _md5(cpio), "sha256": _sha256(data),
            "entries": len(entries) - 1, "busybox_applets": len(applets),
            "busybox_sha256": _sha256(busybox),
            "busybox_size": len(busybox)}


def configure(empty_cpio: Path) -> None:
    rc = defconfig.apply_config_lines(
        pins.config_lines(CONFIG_PINS)
        + [K6_SHELL_LINE, BLK_OFF_LINE, LOCALVERSION_AUTO_OFF_LINE,
           INITRAMFS_SOURCE_FMT % empty_cpio])
    if rc != 0:
        raise CheckError(f"config slice failed (rc={rc})")
    path = defconfig.config_path()
    text = path.read_text(encoding="utf-8")
    if _config_value(text, "CONFIG_DADAO_K6_SHELL") != "y":
        raise CheckError("CONFIG_DADAO_K6_SHELL is not y")
    if _config_value(text, "CONFIG_DADAO_BLK") == "y":
        raise CheckError("CONFIG_DADAO_BLK must be off for the FPGA image")
    if "# CONFIG_LOCALVERSION_AUTO is not set" not in text.splitlines():
        raise CheckError(
            "CONFIG_LOCALVERSION_AUTO must be off for a reproducible release")
    if _config_value(text, "CONFIG_LOCALVERSION") != '""':
        raise CheckError("CONFIG_LOCALVERSION must be empty")
    on = [symbol for symbol, value in CONFIG_PINS.items()
          if value in ("n", "0") and _config_value(text, symbol) in ("y", "1")]
    if on:
        raise CheckError("probe/boundary symbols are on: " + " ".join(on))
    expected_source = INITRAMFS_SOURCE_FMT % empty_cpio
    if expected_source not in text.splitlines():
        raise CheckError(
            f"CONFIG_INITRAMFS_SOURCE is not pinned to the empty archive: "
            f"{_config_value(text, 'CONFIG_INITRAMFS_SOURCE')!r}")
    for symbol, value in REQUIRED_CONFIG.items():
        if _config_value(text, symbol) != value:
            raise CheckError(f"{symbol} is not {value}")
    print(f"[PASS] config: K6 delivery, embedded initramfs = empty cpio "
          f"({empty_cpio.name})")


def elf_nm_symbols(vmlinux: Path, nm: str) -> dict[str, int]:
    proc = subprocess.run([nm, str(vmlinux)], capture_output=True, text=True)
    if proc.returncode != 0:
        raise CheckError(f"llvm-nm failed: {proc.stderr.strip()}")
    symbols: dict[str, int] = {}
    for line in proc.stdout.splitlines():
        parts = line.split()
        if len(parts) == 3 and re.fullmatch(r"[0-9a-fA-F]+", parts[0]):
            symbols.setdefault(parts[2], int(parts[0], 16))
    return symbols


def verify_vmlinux_external(vmlinux: Path) -> dict:
    if not vmlinux.is_file():
        raise CheckError("make_vmlinux did not produce vmlinux")
    _cmd, tools = defconfig.kernel_make_base()
    make_vmlinux.verify_vmlinux(vmlinux, tools)
    syms = elf_nm_symbols(vmlinux, tools["NM"])
    for name in ("__irf_start", "__irf_end", "__initramfs_start"):
        if name not in syms:
            raise CheckError(f"vmlinux has no {name} symbol")
    embedded = syms["__irf_end"] - syms["__irf_start"]
    if embedded < 0:
        raise CheckError("__irf_end precedes __irf_start")
    if embedded > EMBEDDED_IRF_MAX_BYTES:
        raise CheckError(
            f"vmlinux embeds {embedded} B of initramfs (limit "
            f"{EMBEDDED_IRF_MAX_BYTES} B for the empty cpio)")
    blob = vmlinux.read_bytes()
    if MINIFS_INIT_MARKER in blob:
        raise CheckError("vmlinux contains the minifs /init marker (embedded cpio)")
    if b"/bin/busybox" in blob:
        raise CheckError("vmlinux references /bin/busybox (embedded rootfs)")

    proc = subprocess.run([tools["READELF"], "-l", str(vmlinux)],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise CheckError(f"llvm-readelf -l failed: {proc.stderr.strip()}")
    load_file = load_mem = 0
    max_end = 0
    for line in proc.stdout.splitlines():
        tokens = line.split()
        if len(tokens) < 8 or tokens[0] != "LOAD":
            continue
        try:
            vaddr = int(tokens[2], 16)
            filesz = int(tokens[4], 16)
            memsz = int(tokens[5], 16)
        except ValueError:
            continue
        load_file += filesz
        load_mem += memsz
        max_end = max(max_end, vaddr + memsz)
    if load_mem <= load_file or load_file < 1_000_000:
        raise CheckError(
            f"unexpected PT_LOAD extents: file={load_file} mem={load_mem}")
    kernel_size = max_end - make_vmlinux.KERNEL_BASE
    print(f"[PASS] vmlinux {vmlinux.stat().st_size} B: ELF/ABI ok, embedded "
          f"initramfs={embedded} B (empty), PT_LOAD file={load_file} "
          f"mem={load_mem}")
    return {"vmlinux_size": vmlinux.stat().st_size,
            "vmlinux_md5": _md5(vmlinux),
            "embedded_initramfs_bytes": embedded,
            "pt_load_file_bytes": load_file,
            "pt_load_mem_bytes": load_mem,
            "kernel_size": kernel_size}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jobs", type=int, default=defconfig.default_jobs())
    ap.add_argument("--out-dir", default=None,
                    help="copy the verified image artifacts and record here")
    args = ap.parse_args()

    build = linux_paths.linux_build_dir()
    try:
        if not defconfig.config_path().is_file():
            rc = _run([sys.executable,
                       str(_REPO_ROOT / "kernel" / "tools" / "linux" /
                           "make_defconfig.py"),
                       "--jobs", str(args.jobs)])
            if rc != 0:
                raise CheckError(f"make_defconfig.py failed (rc={rc})")
        cpio = build_initramfs()
        cpio_info = verify_initramfs(cpio)
        empty_path = build / "external_initramfs_empty.cpio"
        empty_bytes = empty_newc()
        if not empty_path.is_file() or empty_path.read_bytes() != empty_bytes:
            empty_path.write_bytes(empty_bytes)
        configure(empty_path)
        build_env = dict(os.environ)
        # Fixed build version/timestamp keep the image bytes identical across
        # consecutive builds so the board record binds the exact vmlinux.
        build_env["KBUILD_BUILD_VERSION"] = "1"
        build_env["KBUILD_BUILD_TIMESTAMP"] = "1970-01-01 00:00:00 UTC"
        # Set (empty) LOCALVERSION so setlocalversion does not fall back to
        # its SCM suffix either.
        build_env["LOCALVERSION"] = ""
        rc = _run([sys.executable,
                   str(_REPO_ROOT / "kernel" / "tools" / "linux" /
                       "make_vmlinux.py"),
                   "--jobs", str(args.jobs)], env=build_env)
        if rc != 0:
            raise CheckError(f"make_vmlinux.py failed (rc={rc})")
        vmlinux = build / "vmlinux"
        vmlinux_info = verify_vmlinux_external(vmlinux)

        record = {
            "format": 1,
            "image": {
                "vmlinux": {"name": "vmlinux", **vmlinux_info},
                "initramfs": {"name": "initramfs.cpio", **cpio_info},
                "config": {
                    "CONFIG_DADAO_K6_SHELL": "y",
                    "CONFIG_DADAO_BLK": "n",
                    "CONFIG_LOCALVERSION_AUTO": "n",
                    "CONFIG_INITRAMFS_SOURCE": str(empty_path.name),
                    **REQUIRED_CONFIG,
                    **{k: v for k, v in CONFIG_PINS.items()},
                },
            },
        }
        if args.out_dir:
            out = Path(args.out_dir)
            out.mkdir(parents=True, exist_ok=True)
            shutil.copy2(vmlinux, out / "vmlinux")
            shutil.copy2(cpio, out / "initramfs.cpio")
            shutil.copy2(linux_paths.linux_initramfs_manifest(),
                         out / "manifest.json")
            (out / "image.json").write_text(
                json.dumps(record, indent=2, sort_keys=True) + "\n")
            print(f"[PASS] staged image artifacts -> {out}")
        print(f"[PASS] image record: vmlinux md5={vmlinux_info['vmlinux_md5']} "
              f"initramfs md5={cpio_info['md5']}")
        print("make_fpga_linux_image: PASS")
        return 0
    except (CheckError, defconfig.SetupError) as exc:
        print(f"make_fpga_linux_image: FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
