#!/usr/bin/env python3
"""Boot the EROFS rootfs on QEMU or gem5 (Vast) and feed the shell a script.

Both Vast platforms boot the same products: this image's ``vmlinux`` (the boot
initramfs is embedded), the BootROM built from ``tdd/ee-vast`` through the
shared ``sim.tools.qemu.k0_boot_probe`` builder, and ``sd.img`` attached to
``cfx_blk`` (QEMU: ``-machine kaiwu-vast,...,blk-drive=blk0`` +
``-drive if=none,...``; gem5: ``configs/dadao/fs.py --sd-image``).

The guest exit status is the process status: QEMU returns the shell's `exit N`
and gem5 prints ``GEM5_EXIT_CODE=N`` on stderr for a guest exit (the FS
config's own contract).  A non-guest gem5 stop (e.g. max ticks) reports no
guest code and keeps its failure status.

Usage:
  python3 userland/images/rootfs/boot.py --engine qemu \
      --command 'echo hi; exit 0'
  # --kernel / --sd default to <images_dir>/vmlinux and <images_dir>/sd.img

Exit status: the guest status (0 = its `exit 0`); 2 = setup error; 124 =
timeout; 125 = non-guest gem5 stop.
"""
from __future__ import annotations

import argparse
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from sdd.flow import paths as install_paths  # noqa: E402
from kernel.tools.linux import paths as linux_paths  # noqa: E402
from sim.tools.qemu import k0_boot_probe as k0  # noqa: E402

#: The semihosting console: host stdio, exactly like `boot_busybox.py`.
CONSOLE_ARGS = ["-display", "none", "-serial", "none",
                "-chardev", "stdio,id=semi",
                "-semihosting-config", "enable=on,target=native,chardev=semi"]

GEM5_EXIT_RE = re.compile(r"GEM5_EXIT_CODE=(-?\d+)")
GEM5_CAUSE_RE = re.compile(r"GEM5_EXIT_CAUSE=([^\r\n]*)")
NON_GUEST_EXIT = 125
LAST_THREAD_CAUSE = "exiting with last active thread context"
SEMI_PREFIX = "semi:"
FAULT_PREFIX = "DADAO_FS_FAULT_"
POWER_PREFIX = "DADAO_POWER_"


def gem5_exit_status(status: int, output: str) -> int:
    """Resolve the host status of a gem5 FS run from its output and process rc.

    The FS config's guest-exit causes are LAST_THREAD_CAUSE and the
    SEMI_/FAULT_/POWER_ prefixes; only those report GEM5_EXIT_CODE.  Any other
    stop keeps a non-zero failure status (NON_GUEST_EXIT when the process
    itself exited 0).
    """
    match = GEM5_CAUSE_RE.search(output)
    cause = match.group(1).strip() if match else ""
    guest_exit = (cause == LAST_THREAD_CAUSE or
                  cause.startswith(SEMI_PREFIX) or
                  cause.startswith(FAULT_PREFIX) or
                  cause.startswith(POWER_PREFIX))
    if not guest_exit:
        return status if status != 0 else NON_GUEST_EXIT
    code = GEM5_EXIT_RE.search(output)
    return int(code.group(1)) if code else status


class SetupError(RuntimeError):
    """A product/prerequisite is missing (exit 2)."""


def build_firmware(outdir: Path, hmon_src: Path | None = None) -> Path:
    k0.load_contract()
    if not k0.ABI:
        raise SetupError("the boot contract projection is empty")
    outdir.mkdir(parents=True, exist_ok=True)
    kwargs = {}
    if hmon_src is not None:
        if not hmon_src.is_file():
            raise SetupError(f"hmon source not found: {hmon_src}")
        kwargs["hmon_src"] = str(hmon_src)
    return Path(k0.build_firmware(str(outdir), name="bootrom_rootfs.bin", **kwargs))


def hmon_source(hmon_src: Path | None) -> Path:
    """The hmon source the firmware is built from (default: the repo's)."""
    if hmon_src is not None:
        return hmon_src
    return _REPO / "tdd" / "ee-vast" / "hmon_k0_vast.S"


def warn_missing_blk_permission(hmon_src: Path | None) -> None:
    """cfx_blk needs cfx source 2 opened by the BootROM.

    The kernel opens its own supv source in the early pass, but the BootROM must
    open the second half (sdd/spec/Kaiwu「cfx 与权限」); when the shipped hmon does
    not, the first block-device access traps with CFXPERM.  This is a carrier
    defect, not an image defect -- report it loudly instead of booting into a
    panic.
    """
    source = hmon_source(hmon_src)
    try:
        text = source.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise SetupError(f"cannot read hmon source {source}: {exc}") from exc
    if "OPEN_SUPV_REGS cfx_blk" not in text:
        print(f"boot: WARNING: {source} does not open cfx_blk's supv source "
              f"(OPEN_SUPV_REGS cfx_blk); the first block-device access will "
              f"trap with CFXPERM.  Pass --hmon-src with a patched copy.", file=sys.stderr)


def qemu_command(qemu: Path, firmware: Path, kernel: Path, sd: Path,
                 initrd: Path | None = None) -> list[str]:
    cmd = [str(qemu),
           "-machine", f"kaiwu-vast,bootrom-image={firmware},blk-drive=blk0",
           "-drive", f"if=none,file={sd},format=raw,id=blk0",
           *CONSOLE_ARGS,
           "-kernel", str(kernel)]
    if initrd is not None:
        cmd += ["-initrd", str(initrd)]
    return cmd


def gem5_command(gem5: Path, config: Path, outdir: Path, firmware: Path,
                 kernel: Path, sd: Path, initrd: Path | None = None) -> list[str]:
    cmd = [str(gem5), "--outdir", str(outdir), str(config),
           "--profile", "vast", "--bootrom", str(firmware),
           "--kernel", str(kernel), "--sd-image", str(sd), "--semihost", "on"]
    if initrd is not None:
        cmd += ["--initrd", str(initrd)]
    return cmd


def run_guarded(cmd: list[str], script: str, timeout: int, log: Path,
                outdir: Path) -> tuple[int, str]:
    """Run the engine with the guest script on stdin; return (status, output).

    The engine's stdout/stderr stream straight into ``log`` (a long gem5 FS boot
    must be observable while it runs); the same bytes are returned for parsing.
    """
    outdir.mkdir(parents=True, exist_ok=True)
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("wb") as stream:
        proc = subprocess.Popen(cmd, cwd=str(_REPO), stdin=subprocess.PIPE,
                                stdout=stream, stderr=subprocess.STDOUT,
                                start_new_session=True)
        try:
            try:
                proc.stdin.write(script.encode())
                proc.stdin.close()
            except (BrokenPipeError, ValueError, OSError):
                pass
            deadline = time.monotonic() + timeout
            while proc.poll() is None and time.monotonic() < deadline:
                time.sleep(0.2)
            timed_out = proc.poll() is None
            if timed_out:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
        finally:
            if proc.stdin is not None:
                try:
                    proc.stdin.close()
                except Exception:
                    pass
    output = log.read_text(encoding="utf-8", errors="replace")
    return (124 if timed_out else proc.returncode), output


def main() -> int:
    parser = argparse.ArgumentParser(description="boot the rootfs on QEMU/gem5")
    parser.add_argument("--engine", choices=("qemu", "gem5"), required=True)
    parser.add_argument("--kernel", default=None,
                        help="vmlinux (default: <images_dir>/vmlinux)")
    parser.add_argument("--sd", default=None,
                        help="sd.img (default: <images_dir>/sd.img)")
    parser.add_argument("--command", default=None,
                        help="guest shell script (default: a `mount` probe)")
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--outdir", default=None,
                        help="runtime directory for firmware/logs/gem5 output")
    parser.add_argument("--log", default=None, help="combined output log")
    parser.add_argument("--hmon-src", default=None,
                        help="hmon assembly to build the BootROM from "
                             "(default tdd/ee-vast/hmon_k0_vast.S)")
    parser.add_argument("--initrd", default=None,
                        help="external cpio newc archive overriding the embedded "
                             "boot initramfs (debugging / A-B evidence)")
    args = parser.parse_args()

    kernel = (Path(args.kernel).resolve() if args.kernel
              else install_paths.images_dir() / "vmlinux")
    sd = (Path(args.sd).resolve() if args.sd
          else install_paths.images_dir() / "sd.img")
    if not kernel.is_file():
        print(f"boot: SETUP ERROR: kernel not found: {kernel}", file=sys.stderr)
        return 2
    if not sd.is_file():
        print(f"boot: SETUP ERROR: sd image not found: {sd}", file=sys.stderr)
        return 2
    outdir = Path(args.outdir).resolve() if args.outdir else sd.parent / "boot"
    log = Path(args.log).resolve() if args.log else outdir / f"{args.engine}.log"

    script = args.command if args.command is not None else "mount; exit 0\n"
    if not script.endswith("\n"):
        script += "\n"
    if not re.search(r"^\s*exit(\s+\d+)?\s*$", script, re.MULTILINE):
        script += "exit\n"

    try:
        hmon_src = Path(args.hmon_src).resolve() if args.hmon_src else None
        initrd = Path(args.initrd).resolve() if args.initrd else None
        if initrd is not None and not initrd.is_file():
            raise SetupError(f"initrd not found: {initrd}")
        warn_missing_blk_permission(hmon_src)
        firmware = build_firmware(outdir / "firmware", hmon_src)
        if args.engine == "qemu":
            qemu = install_paths.host_toolchain_bin() / "qemu-system-dadao"
            if not os.access(qemu, os.X_OK):
                raise SetupError(f"{qemu} is not executable (run 'make install-host')")
            cmd = qemu_command(qemu, firmware, kernel, sd, initrd)
        else:
            gem5_src = linux_paths.component_source_dir("gem5")
            gem5 = gem5_src / "build" / "DADAO" / "gem5.opt"
            config = gem5_src / "configs" / "dadao" / "fs.py"
            if not os.access(gem5, os.X_OK):
                raise SetupError(f"{gem5} is not executable (run 'make build-gem5')")
            if not config.is_file():
                raise SetupError(f"{config} is missing")
            cmd = gem5_command(gem5, config, outdir / "gem5-out", firmware,
                               kernel, sd, initrd)
    except SetupError as exc:
        print(f"boot: SETUP ERROR: {exc}", file=sys.stderr)
        return 2

    status, output = run_guarded(cmd, script, args.timeout, log, outdir)
    if args.engine == "gem5":
        status = gem5_exit_status(status, output)
    print(f"boot: engine={args.engine} guest_status={status} log={log}")
    return status


if __name__ == "__main__":
    sys.exit(main())
