#!/usr/bin/env python3
"""boot_busybox.py — one command from the tree to a busybox shell (`make linux-shell`).

What it does: resolves the K6 delivery image (busybox + initramfs + vmlinux +
BootROM firmware) through the same modules every gate uses, boots
``qemu-system-dadao`` on the semihosting console and hands the terminal to
busybox's ``sh`` (``m20-linux-017`` part C).

Image (all paths from ``kernel/tools/linux/paths.py`` — never a literal host path):

  * busybox   ``userland/busybox/build.py``  product under the Linux build root
  * initramfs ``make_initramfs.py``     ``initramfs/initramfs.cpio`` (+``/init``)
  * kernel    ``make_defconfig.py``     K6 slice then ``make_vmlinux.py``
  * firmware  ``sim.tools.qemu.k0_boot_probe`` (``load_contract`` + ``build_firmware``)

The K6 slice is the one ``check_k6.py`` builds: every ``CONFIG_DADAO_*`` symbol
of ``arch/dadao/Kconfig.debug`` off (ints ``0``), ``CONFIG_DADAO_K6_SHELL=y``,
and ``CONFIG_INITRAMFS_SOURCE`` pinned to this tree's cpio.  The symbol set is
declared in ``CONFIG_PINS`` and held against ``Kconfig.debug`` by the L1 gate
``make check-config-pins`` (C3), so a new milestone symbol cannot be inherited
from the previous image.

Usage:
  python3 kernel/tools/linux/boot_busybox.py                 # boot the built image
  python3 kernel/tools/linux/boot_busybox.py --build         # build what is missing first
  python3 kernel/tools/linux/boot_busybox.py --command 'echo hi; ls /; exit 0'
  make linux-shell
  make linux-shell LINUX_SHELL_ARGS="--build --command 'echo hi'"

Without ``--build`` the existing products are reused; a missing product is a
hard error that names the file and the command that produces it (never a silent
fallback).  ``--command``/``-c`` feeds the shell on stdin and returns its exit
status (the shell's ``exit N`` is the QEMU process status, exactly as
``check-linux-k6`` judges it); without it the console is the terminal.

Exit status: QEMU's (0 = shell exit 0); 2 = a product/prerequisite is missing
or the image is not the delivery configuration; 3 = the qemu process was killed
by the RSS guard (``DADAO_QEMU_RSS_LIMIT_MB``, default 16384 MiB, ``0``/negative
disables; smaps evidence under the boot scratch dir -- m20-infra-039).
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from kernel.tools.linux import config_pins as pins              # noqa: E402
from kernel.tools.linux import make_defconfig as defconfig      # noqa: E402
from userland.images.minifs import make_initramfs as initramfs      # noqa: E402
from kernel.tools.linux import paths as linux_paths             # noqa: E402
from sim.tools.qemu import k0_boot_probe as k0               # noqa: E402
from tools.testcases import rss_guard                    # noqa: E402

SOURCE = linux_paths.linux_source_dir()
BUILD = linux_paths.linux_build_dir()
VMLINUX = BUILD / "vmlinux"
CONFIG = BUILD / ".config"
SCRATCH = BUILD / "boot_shell"

K6_SHELL_LINE = "CONFIG_DADAO_K6_SHELL=y"

#: The K6 delivery image's pins: every ``CONFIG_DADAO_*`` of
#: ``arch/dadao/Kconfig.debug`` off (ints ``0``), the K6 continuation on.
#: ``check-config-pins`` C2/C3 require every script that slices the config to
#: declare the complete set here; the values are the same ones
#: ``check_k6.py`` builds, and the L1 gate holds both against the Kconfig.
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

JOBS = os.environ.get("JOBS", str(max(1, (os.cpu_count() or 2) // 2)))


class SetupError(Exception):
    """A product or prerequisite is missing: exit 2, never a silent fallback."""


#: The qemu process was killed by the RSS guard (m20-infra-039).
RSS_LIMIT_RC = 3


def initramfs_cpio() -> Path:
    return linux_paths.linux_initramfs_dir() / "initramfs.cpio"


def delivery_pins() -> dict[str, str]:
    """This image's pins (the K6 delivery slice, ``check-config-pins`` C3)."""
    return dict(CONFIG_PINS)


def config_value(config: str, symbol: str) -> str | None:
    for line in config.splitlines():
        if line.startswith(symbol + "="):
            return line.split("=", 1)[1].strip()
    return None


def config_enabled(config: str, symbol: str) -> bool:
    return config_value(config, symbol) in ("y", "1")


def run_script(label: str, script: Path, *args: str) -> None:
    cmd = [sys.executable, str(script), *args]
    print(f"[INFO] {label}: {' '.join(cmd)}", flush=True)
    rc = subprocess.call(cmd, cwd=str(_REPO))
    if rc != 0:
        raise SetupError(f"{label} failed (rc={rc}): {' '.join(cmd)}")


def build_image() -> None:
    """Build the K6 delivery image in dependency order (busybox → cpio → kernel)."""
    if not CONFIG.is_file():
        run_script("defconfig", _REPO / "kernel" / "tools" / "linux" / "make_defconfig.py",
                   "--jobs", JOBS)
    run_script("busybox", _REPO / "userland" / "busybox" / "build.py",
               "--jobs", JOBS)
    run_script("initramfs", _REPO / "userland" / "images" / "minifs"
               / "make_initramfs.py")
    rc = defconfig.apply_config_lines(
        pins.config_lines(delivery_pins())
        + [K6_SHELL_LINE,
           'CONFIG_INITRAMFS_SOURCE="%s"' % initramfs_cpio()])
    if rc != 0:
        raise SetupError(f"make_defconfig: K6 config slice failed (rc={rc})")
    run_script("kernel", _REPO / "kernel" / "tools" / "linux" / "make_vmlinux.py",
               "--jobs", JOBS, "--skip-code-range")


def verify_delivery_image() -> None:
    """The reused products must *be* the delivery image, not a probe leftover.

    Without ``--build`` this is the only thing standing between the user and a
    console that stops at a milestone boundary, so it fails closed.
    """
    if not CONFIG.is_file():
        raise SetupError(f"{CONFIG} missing — run with --build")
    config = CONFIG.read_text(encoding="utf-8")
    problems = []
    if not config_enabled(config, "CONFIG_DADAO_K6_SHELL"):
        problems.append("CONFIG_DADAO_K6_SHELL is not y (this is not the K6 image)")
    on = [symbol for symbol, value in delivery_pins().items()
          if value in ("n", "0") and config_enabled(config, symbol)]
    if on:
        problems.append("probe/boundary symbols are on: " + " ".join(on))
    if config_value(config, "CONFIG_INITRAMFS_SOURCE") != '"%s"' % initramfs_cpio():
        problems.append("CONFIG_INITRAMFS_SOURCE does not point at %s"
                        % initramfs_cpio())
    if problems:
        raise SetupError("the build tree is not the K6 delivery image:\n  "
                         + "\n  ".join(problems) + "\n  → run with --build")


def require_artifacts() -> None:
    hints = {
        VMLINUX: "make linux-vmlinux",
        initramfs_cpio(): "make linux-initramfs",
        initramfs.busybox_product(): "make build-busybox",
    }
    missing = [f"{path} (run `{hint}`)"
               for path, hint in hints.items() if not path.is_file()]
    qemu = linux_paths.toolchain_bin() / "qemu-system-dadao"
    if not qemu.is_file() or not os.access(qemu, os.X_OK):
        missing.append(f"{qemu} (run `make install-host`)")
    if missing:
        raise SetupError("missing prerequisite(s):\n  " + "\n  ".join(missing)
                         + "\n  → or pass --build")


_ROM: str | None = None


def firmware() -> str:
    global _ROM
    if _ROM is None:
        k0.load_contract()
        if not k0.ABI:
            raise SetupError("the boot contract projection is empty")
        SCRATCH.mkdir(parents=True, exist_ok=True)
        _ROM = k0.build_firmware(str(SCRATCH / "bootrom"),
                                 name="bootrom_shell.bin")
    return _ROM


def qemu_command(initrd: Path | None = None,
                 qemu_path: Path | None = None) -> list[str]:
    qemu = qemu_path if qemu_path is not None else \
        linux_paths.toolchain_bin() / "qemu-system-dadao"
    # Exactly the arguments `check_k6.py` boots with (m20-linux-017 E4):
    # semihosting console on the host's stdio, no display, no serial port.
    cmd = [str(qemu),
           "-machine", f"kaiwu-vast,bootrom-image={firmware()}",
           "-display", "none", "-serial", "none",
           "-chardev", "stdio,id=semi",
           "-semihosting-config", "enable=on,target=native,chardev=semi",
           "-kernel", str(VMLINUX)]
    if initrd is not None:
        # External initramfs (user ruling 2026-12-04): a runtime -initrd on top
        # of the embedded delivery image; the kernel is not relinked.
        cmd += ["-initrd", str(initrd)]
    return cmd


def feed(command: str) -> str:
    """The stdin script: @command verbatim, then ``exit`` unless it ends the shell."""
    text = command if command.endswith("\n") else command + "\n"
    if not re.search(r"^\s*exit(\s+\d+)?\s*$", text, re.MULTILINE):
        text += "exit\n"
    return text


def _run_guarded(cmd: list[str], stdin_text: str | None = None) -> int:
    """Run qemu with the host RSS guard; return its exit status (or 3 on a cap).

    ``stdin_text`` is fed on a pipe (``--command`` mode); ``None`` keeps the
    terminal's stdin/stdout/stderr connected (interactive ``sh``).  The guard is
    the shared ``rss_guard`` mechanism: only a ``qemu-system-dadao`` argv is
    watched, the ceiling is ``DADAO_QEMU_RSS_LIMIT_MB`` (default 16384 MiB), and
    on a hit the smaps evidence is written **before** the kill.
    """
    try:
        limit_mb = rss_guard.limit_mb()
    except rss_guard.RssGuardError as exc:
        raise SetupError(str(exc)) from exc
    guard = limit_mb is not None and rss_guard.matches_qemu(cmd)
    smaps_out = SCRATCH / "boot-shell-rss-limit.smaps.txt"
    if limit_mb is None:
        print("[INFO] qemu rss guard: disabled "
              "(DADAO_QEMU_RSS_LIMIT_MB <= 0)", flush=True)
    elif guard:
        print(f"[INFO] qemu rss guard: limit {limit_mb} MB", flush=True)
    kwargs = {}
    if stdin_text is not None:
        kwargs.update(stdin=subprocess.PIPE, text=True)
    else:
        # Interactive shell: feed the guest console from the terminal.  main()
        # refuses a non-tty stdin, so this is never /dev/null -- an EOF there
        # would make an idle shell read spin (m20-qemu-010; the qemu root fix
        # is the dadao ``.cpu_exec_halt``, this is defence in depth).
        kwargs.update(stdin=sys.stdin)
    proc = subprocess.Popen(cmd, cwd=str(_REPO), **kwargs)
    try:
        if stdin_text is not None and proc.stdin is not None:
            try:
                proc.stdin.write(stdin_text)
                proc.stdin.close()
            except (BrokenPipeError, ValueError):
                pass          # qemu exited before reading: its status decides
        while proc.poll() is None:
            if guard:
                rss_kb = rss_guard.read_rss_kb(proc.pid)
                if rss_kb is not None and rss_kb > limit_mb * 1024:
                    rss_guard.capture_smaps(proc.pid, smaps_out)
                    print(f"boot_busybox: RSS_LIMIT qemu pid {proc.pid} "
                          f"VmRSS {rss_kb} kB > {limit_mb} MB -- killed; "
                          f"smaps: {smaps_out}", file=sys.stderr, flush=True)
                    proc.terminate()
                    try:
                        proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                    return RSS_LIMIT_RC
            time.sleep(0.2)
        return proc.wait()
    except KeyboardInterrupt:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        return 130


def main() -> int:
    global JOBS
    parser = argparse.ArgumentParser(
        description="boot the K6 delivery image to a busybox shell")
    parser.add_argument("--build", action="store_true",
                        help="build busybox/initramfs/kernel first (missing "
                             "products are an error otherwise)")
    parser.add_argument("--command", "-c", default=None, metavar="SCRIPT",
                        help="feed SCRIPT to the shell on stdin and exit; "
                             "include `exit N` to choose the status")
    parser.add_argument("--jobs", default=JOBS,
                        help=f"parallel jobs for --build (default {JOBS})")
    parser.add_argument("--initrd", default=None, metavar="CPIO",
                        help="boot with this cpio newc archive as an external "
                             "-initrd instead of the embedded delivery image "
                             "(the kernel is not relinked; <= 64 MiB)")
    parser.add_argument("--qemu", default=None, metavar="PATH",
                        help="qemu-system-dadao to boot (default: the install "
                             "root's; a task can point at its private build)")
    args = parser.parse_args()

    JOBS = str(args.jobs)
    initrd = Path(args.initrd) if args.initrd else None
    qemu = Path(args.qemu) if args.qemu else None
    try:
        if args.build:
            build_image()
        else:
            verify_delivery_image()
        require_artifacts()
        if initrd is not None and not initrd.is_file():
            raise SetupError(f"--initrd {initrd} does not exist")
        if qemu is not None and not os.access(qemu, os.X_OK):
            raise SetupError(f"--qemu {qemu} is not executable")
        cmd = qemu_command(initrd, qemu)
    except SetupError as exc:
        print(f"boot_busybox: {exc}", file=sys.stderr)
        return 2

    if args.command is None:
        if not sys.stdin.isatty():
            print("boot_busybox: stdin is not a terminal; use --command for a "
                  "non-interactive run", file=sys.stderr)
            return 2
        print(f"[INFO] booting {VMLINUX} — type 'exit' to leave", flush=True)
        try:
            return _run_guarded(cmd)
        except SetupError as exc:
            print(f"boot_busybox: {exc}", file=sys.stderr)
            return 2
    try:
        return _run_guarded(cmd, feed(args.command))
    except SetupError as exc:
        print(f"boot_busybox: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
