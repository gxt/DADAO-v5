#!/usr/bin/env python3
"""Build the DADAO vmlinux that boots the EROFS rootfs.

The kernel has no command line (and therefore no `root=`), so the boot initramfs
built by ``make_boot_initramfs.py`` is embedded in the kernel image
(``CONFIG_INITRAMFS_SOURCE``); its `/init` mounts ``/dev/dadao-blk0`` and
``switch_root``s into the EROFS rootfs.  The kernel itself is unmodified: this
script only supplies the configuration slice an image needs.

The slice is the K6 delivery slice from ``kernel/tools/linux/boot_busybox.py`` (every
``CONFIG_DADAO_*`` probe/boundary symbol off, ``CONFIG_DADAO_K6_SHELL=y``) plus
this image's initramfs, so a symbol cannot be inherited from a previous build.

A *private* build directory is mandatory: the shared ``.work/build/linux`` tree
is rewritten by the Linux gates and must not be clobbered by an image task.  The
kernel source tree can be overridden with ``--source`` (a private replay of the
locked patch series) exactly like the other Linux tools.

Usage:
  python3 userland/images/rootfs/build_boot_kernel.py \
      --build-dir .work/build/rootfs/linux \
      --cpio .dadao/images/initramfs.cpio \
      --jobs 32
  # vmlinux is copied to <images_dir>/ (override with --out)

Exit status: 0 = built and checked; 1 = build/config check failed; 2 = setup error.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from tools.infra import paths as install_paths  # noqa: E402
from kernel.tools.linux import boot_busybox as delivery  # noqa: E402
from kernel.tools.linux import config_pins  # noqa: E402

#: Symbols the boot path requires on top of the delivery slice.  Checked in the
#: produced .config, so a defconfig regression fails the build instead of the
#: boot.
REQUIRED_CONFIG = (
    "CONFIG_DADAO_BLK",
    "CONFIG_EROFS_FS",
    "CONFIG_TMPFS",
    "CONFIG_DEVTMPFS",
    "CONFIG_DEVTMPFS_MOUNT",
    "CONFIG_BLK_DEV_INITRD",
    "CONFIG_DADAO_K6_SHELL",
)


class SetupError(RuntimeError):
    """A prerequisite is missing (exit 2)."""


def _shared_build_dir() -> Path:
    """The shared kernel build tree, derived from the manifest (env independent)."""
    with (_REPO / "manifests" / "components.lock.toml").open("rb") as stream:
        work_root = tomllib.load(stream)["work_root"]
    return (_REPO / work_root / "build" / "linux").resolve()


class CheckError(RuntimeError):
    """The produced kernel/config violates a required property (exit 1)."""


def _run(label: str, cmd: list[str], env: dict[str, str]) -> None:
    print(f"[INFO] {label}: {' '.join(cmd)}", flush=True)
    rc = subprocess.call(cmd, env=env, cwd=str(_REPO))
    if rc != 0:
        raise CheckError(f"{label} failed (rc={rc})")


def config_enabled(config: str, symbol: str) -> bool:
    value = None
    for line in config.splitlines():
        if line.startswith(symbol + "="):
            value = line.split("=", 1)[1].strip()
            break
    return value in ("y", "1")


def main() -> int:
    parser = argparse.ArgumentParser(description="build the rootfs boot kernel")
    parser.add_argument("--build-dir", required=True,
                        help="private kernel build directory (never the shared one)")
    parser.add_argument("--cpio", required=True,
                        help="boot initramfs cpio embedded as CONFIG_INITRAMFS_SOURCE")
    parser.add_argument("--source", default=None,
                        help="kernel source tree (default: DADAO_LINUX_SOURCE / "
                             "the shared locked checkout)")
    parser.add_argument("--jobs", default=os.environ.get("JOBS", "32"))
    parser.add_argument("--out", default=None,
                        help="final vmlinux directory (default: images_dir from "
                             "manifests/install-dirs.lock.toml via paths.py)")
    args = parser.parse_args()

    cpio = Path(args.cpio).resolve()
    build = Path(args.build_dir).resolve()
    out = Path(args.out).resolve() if args.out else install_paths.images_dir()
    try:
        if not cpio.is_file():
            raise SetupError(f"boot initramfs not found: {cpio} "
                             f"(run userland/images/rootfs/make_boot_initramfs.py)")
        if build == _shared_build_dir():
            raise SetupError(f"refusing the shared kernel build dir {build}; "
                             f"pass a task-private --build-dir")
        build.mkdir(parents=True, exist_ok=True)

        env = dict(os.environ)
        env["DADAO_LINUX_BUILD"] = str(build)
        env["LC_ALL"] = "C"
        env["SOURCE_DATE_EPOCH"] = "0"
        if args.source:
            env["DADAO_LINUX_SOURCE"] = str(Path(args.source).resolve())

        extra = config_pins.config_lines(delivery.delivery_pins())
        extra += [
            "CONFIG_DADAO_K6_SHELL=y",
            f'CONFIG_INITRAMFS_SOURCE="{cpio}"',
        ]
        cmd = [sys.executable, str(_REPO / "kernel" / "tools" / "linux" / "make_defconfig.py"),
               "--jobs", str(args.jobs)]
        for line in extra:
            cmd += ["--extra-config", line]
        _run("defconfig", cmd, env)

        config = (build / ".config").read_text(encoding="utf-8")
        problems = [symbol for symbol in REQUIRED_CONFIG
                    if not config_enabled(config, symbol)]
        if problems:
            raise CheckError(f"kernel config is missing {problems}")
        if f'CONFIG_INITRAMFS_SOURCE="{cpio}"' not in config:
            raise CheckError("CONFIG_INITRAMFS_SOURCE does not point at the "
                             "boot initramfs")

        _run("vmlinux", [sys.executable,
                         str(_REPO / "kernel" / "tools" / "linux" / "make_vmlinux.py"),
                         "--jobs", str(args.jobs)], env)

        vmlinux = build / "vmlinux"
        if not vmlinux.is_file():
            raise CheckError(f"{vmlinux} was not produced")
        digest = hashlib.sha256(vmlinux.read_bytes()).hexdigest()
        out.mkdir(parents=True, exist_ok=True)
        final = out / "vmlinux"
        if final.resolve() != vmlinux.resolve():
            shutil.copy2(vmlinux, final)
        print(f"vmlinux: {final} ({final.stat().st_size} B, sha256 {digest})")
        if final.resolve() != vmlinux.resolve():
            print(f"vmlinux build tree: {vmlinux}")
        return 0
    except SetupError as exc:
        print(f"build-boot-kernel: SETUP ERROR: {exc}", file=sys.stderr)
        return 2
    except CheckError as exc:
        print(f"build-boot-kernel: FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
