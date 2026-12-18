#!/usr/bin/env python3
"""console_termios_probe.py — /dev/console termios and job-control probe.

Builds a static musl /init program (console_termios_probe.c) into its own
initramfs and boots it on Kaiwu-Vast with the semihosting console attached to a
host pty.  The host drives the console byte-for-byte and judges:

  * the default canonical termios (flags, VMIN/VTIME, c_cc defaults) and the
    unchanged line/echo/erase/^C/^D behaviour;
  * non-canonical reads with ICANON|ECHO|ISIG cleared: read(1) returns at once,
    nothing is echoed, an ESC sequence arrives byte for byte, and restoring the
    initial termios restores line mode;
  * TIOCGPGRP/TIOCSPGRP validation and foreground pgrp updates after setpgid;
  * ISIG ^C -> SIGINT to the foreground pgrp, ^Z -> SIGTSTP stop with
    waitpid(WUNTRACED), SIGCONT -> WCONTINUED and resumed execution, background
    read -> SIGTTIN stop, and background write with TOSTOP -> SIGTTOU stop.

Exit status: 0 = every check passed; 1 = a check failed or the boot timed out;
2 = a build/setup input is missing.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import select
import subprocess
import sys
import time
import tty
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

sys.path.insert(0, str(_REPO / "toolchain" / "tools" / "infra"))

import build_musl as musl_elf                                      # noqa: E402
from kernel.tools.linux import config_pins as pins                 # noqa: E402
from kernel.tools.linux import make_defconfig as defconfig         # noqa: E402
from kernel.tools.linux import paths as linux_paths                # noqa: E402
from userland.images.minifs import make_initramfs as newc          # noqa: E402
from sim.tools.qemu import k0_boot_probe as k0                     # noqa: E402

TARGET = "dadao-unknown-elf"
JOBS = os.environ.get("JOBS", "32")
TIMEOUT_BUILD = int(os.environ.get("CTP_BUILD_TIMEOUT", "2400"))
TIMEOUT_BOOT = int(os.environ.get("CTP_BOOT_TIMEOUT", "60"))
TIMEOUT_STEP = int(os.environ.get("CTP_STEP_TIMEOUT", "10"))
C_SOURCE = Path(__file__).resolve().parent / "console_termios_probe.c"
PHASE = os.environ.get("CTP_PHASE", "default")

#: Every ``CONFIG_DADAO_*`` symbol of ``Kconfig.debug`` (the K6 delivery slice
#: keeps all probes off and the K6 continuation on).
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


class SetupError(RuntimeError):
    """Missing prerequisite or build failure (exit 2)."""


class ProbeFailure(RuntimeError):
    """A console check failed (exit 1)."""


def image_root() -> Path:
    return (linux_paths.linux_build_dir().parent / "console-termios-probe"
            / PHASE)


def build_root() -> Path:
    return image_root() / "build"


def image_dir() -> Path:
    return image_root() / "image"


def image_cpio() -> Path:
    return image_dir() / "initramfs.cpio"


def scratch_dir() -> Path:
    path = image_root() / "scratch"
    path.mkdir(parents=True, exist_ok=True)
    return path


def tool(name: str) -> Path:
    path = linux_paths.toolchain_bin() / name
    if not path.is_file():
        raise SetupError(f"{path} not found — run 'make install-host' first")
    return path


def musl_dir() -> Path:
    musl = linux_paths.linux_source_dir().parent / "musl"
    for rel in ("lib/crt1.o", "lib/libc.a"):
        if not (musl / rel).is_file():
            raise SetupError(f"{musl / rel} not found — run 'make build-musl' first")
    return musl


def include_flags(musl: Path) -> list[str]:
    return [f"-I{musl / 'arch' / 'dadao'}", f"-I{musl / 'arch' / 'generic'}",
            f"-I{musl / 'obj' / 'include'}", f"-I{musl / 'include'}"]


def run(cmd: list[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess:
    proc = subprocess.run([str(c) for c in cmd], cwd=cwd,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True)
    if proc.returncode != 0:
        raise SetupError(f"command failed (rc={proc.returncode}): "
                         f"{' '.join(str(c) for c in cmd)}\n{proc.stdout}")
    return proc


def builtins_archive() -> Path:
    proc = subprocess.run([str(tool("clang")), f"--target={TARGET}",
                           "-rtlib=compiler-rt", "-print-libgcc-file-name"],
                          capture_output=True, text=True)
    path = Path(proc.stdout.strip())
    if proc.returncode != 0 or not path.is_file():
        raise SetupError("target builtins archive not found — run 'make install-host'")
    return path


def build_program(musl: Path) -> Path:
    if not C_SOURCE.is_file():
        raise SetupError(f"{C_SOURCE} missing")
    build_root().mkdir(parents=True, exist_ok=True)
    obj = build_root() / "console_probe.o"
    elf = build_root() / "console_probe"
    run([tool("clang"), f"--target={TARGET}", "-O1", "-nostdinc",
         "-ffile-prefix-map=" + str(_REPO) + "=.",
         *include_flags(musl), "-c", str(C_SOURCE), "-o", str(obj)], cwd=_REPO)
    run([tool("ld.lld"), musl / "lib" / "crt1.o", obj,
         "--start-group", musl / "lib" / "libc.a", builtins_archive(),
         "--end-group", "-o", str(elf)], cwd=_REPO)
    elf.chmod(0o755)
    return elf


def check_static_elf(elf: Path) -> None:
    info = musl_elf.parse_elf(elf)
    problems = []
    if info["ei_class"] != 2 or info["ei_data"] != 2:
        problems.append("not ELF64 big-endian")
    if info["e_type"] != 2:
        problems.append("not ET_EXEC")
    if info["e_machine"] != musl_elf.EM_DADAO:
        problems.append("not EM_DADAO")
    if any(p["type"] == 3 for p in info["phdrs"]):
        problems.append("has PT_INTERP")
    if any(p["type"] == 2 for p in info["phdrs"]):
        problems.append("has PT_DYNAMIC")
    if problems:
        raise SetupError("static ELF check failed: " + "; ".join(problems))


def build_cpio(elf_bytes: bytes) -> bytes:
    entries = [
        newc.Entry(".", newc.MODE_DIR, "dir", b""),
        newc.Entry("dev", newc.MODE_DIR, "dir", b""),
        newc.Entry("dev/console", newc.MODE_CHARDEV, "chardev", b"", 240, 0),
        newc.Entry("init", newc.MODE_FILE, "file", elf_bytes),
    ]
    entries.sort(key=lambda entry: entry.name)
    encoded = [
        newc._newc_entry(entry.name, index + 1, entry.mode, entry.data,
                         nlink=(2 if entry.kind == "dir" else 1), mtime=0,
                         rdevmajor=entry.rdevmajor, rdevminor=entry.rdevminor)
        for index, entry in enumerate(entries)
    ]
    encoded.append(newc._newc_entry(newc.CPIO_TRAILER, 0, 0, b"", nlink=1,
                                    mtime=0))
    return b"".join(encoded)


def current_initramfs_source() -> str | None:
    config = linux_paths.linux_build_dir() / ".config"
    if not config.is_file():
        return None
    m = re.search(r'^CONFIG_INITRAMFS_SOURCE="([^"]*)"',
                  config.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else None


def build_image() -> Path:
    musl = musl_dir()
    elf = build_program(musl)
    check_static_elf(elf)
    elf_bytes = elf.read_bytes()
    cpio = build_cpio(elf_bytes)
    image_dir().mkdir(parents=True, exist_ok=True)
    image_cpio().write_bytes(cpio)

    build = linux_paths.linux_build_dir()
    if not (build / ".config").is_file():
        rc = subprocess.call([sys.executable,
                              str(_REPO / "kernel" / "tools" / "linux" /
                                  "make_defconfig.py"),
                              "--jobs", JOBS], cwd=str(_REPO))
        if rc != 0:
            raise SetupError(f"make_defconfig failed (rc={rc})")
    previous = current_initramfs_source()
    lines = list(pins.config_lines(CONFIG_PINS))
    lines += [K6_SHELL_LINE, f'CONFIG_INITRAMFS_SOURCE="{image_cpio()}"']
    rc = defconfig.apply_config_lines(lines)
    if rc != 0:
        raise SetupError(f"applying the image config slice failed (rc={rc})")
    try:
        rc = subprocess.call(
            [sys.executable,
             str(_REPO / "kernel" / "tools" / "linux" / "make_vmlinux.py"),
             "--jobs", JOBS, "--skip-code-range"], cwd=str(_REPO))
    finally:
        restore = previous if previous else str(
            linux_paths.linux_initramfs_dir() / "initramfs.cpio")
        defconfig.apply_config_lines([f'CONFIG_INITRAMFS_SOURCE="{restore}"'])
    if rc != 0:
        raise SetupError(f"kernel build failed (rc={rc})")
    print(f"[INFO] program sha256={hashlib.sha256(elf_bytes).hexdigest()[:12]} "
          f"cpio size={len(cpio)}")
    return build / "vmlinux"


def firmware() -> str:
    k0.load_contract()
    if not k0.ABI:
        raise SetupError("the boot contract is empty — cannot build the bootrom")
    return k0.build_firmware(str(scratch_dir() / "bootrom"),
                             name="bootrom_ctp.bin")


class Console:
    """Host side of the semihosting pty."""

    def __init__(self, fd: int, proc: subprocess.Popen, log: Path) -> None:
        self.fd = fd
        self.proc = proc
        self.log = log
        self.buf = bytearray()
        self.cursor = 0
        self.console_log = log.with_name(log.stem + "-console.bin")
        self._console_file = self.console_log.open("wb")

    def _read_until(self, rx: re.Pattern, timeout: float, what: str) -> re.Match:
        deadline = time.monotonic() + timeout
        while True:
            m = rx.search(self.buf, self.cursor)
            if m:
                return m
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                tail = bytes(self.buf[self.cursor:])
                raise ProbeFailure(
                    f"timeout waiting for {what!r} (log {self.log}); "
                    f"tail={tail[-160:]!r}")
            r, _, _ = select.select([self.fd], [], [], remaining)
            if not r:
                continue
            data = os.read(self.fd, 4096)
            if not data:
                raise ProbeFailure(
                    f"pty EOF while waiting for {what!r} (log {self.log})")
            self.buf.extend(data)
            self._console_file.write(data)
            self._console_file.flush()

    def wait_text(self, text: str, timeout: float = TIMEOUT_STEP) -> bytes:
        m = self._read_until(re.compile(re.escape(text.encode())),
                             timeout, text)
        segment = bytes(self.buf[self.cursor:m.start()])
        self.cursor = m.end()
        return segment

    def wait_ok(self, name: str, timeout: float = TIMEOUT_STEP) -> bytes:
        rx = re.compile(re.escape(f"{name} ok=".encode()) + rb"([01])")
        m = self._read_until(rx, timeout, f"{name} ok=")
        segment = bytes(self.buf[self.cursor:m.start()])
        self.cursor = m.end()
        if m.group(1) != b"1":
            time.sleep(0.2)
            try:
                while select.select([self.fd], [], [], 0)[0]:
                    data = os.read(self.fd, 4096)
                    if not data:
                        break
                    self.buf.extend(data)
                    self._console_file.write(data)
            except OSError:
                pass
            raise ProbeFailure(
                f"{name} reported ok=0; console={bytes(self.buf[m.start():])[-200:]!r} "
                f"log={self.console_log}")
        return segment

    def write(self, data: bytes) -> None:
        view = memoryview(data)
        while view:
            n = os.write(self.fd, view)
            if n <= 0:
                raise ProbeFailure("pty write failed")
            view = view[n:]


def start_qemu(vmlinux: Path, rom: str) -> tuple[Console, Path]:
    scratch = scratch_dir()
    link = scratch / "console.pty"
    if link.exists() or link.is_symlink():
        link.unlink()
    log = scratch / "qemu.log"
    qemu = tool("qemu-system-dadao")
    if not os.access(qemu, os.X_OK):
        raise SetupError(f"{qemu} missing — run 'make install-host'")
    cmd = [str(qemu), "-machine", f"kaiwu-vast,bootrom-image={rom}",
           "-display", "none", "-serial", "none", "-monitor", "none",
           "-chardev", f"pty,id=semi,path={link}",
           "-semihosting-config", "enable=on,target=native,chardev=semi",
           "-kernel", str(vmlinux)]
    logf = log.open("wb")
    proc = subprocess.Popen(cmd, cwd=str(_REPO), stdin=subprocess.DEVNULL,
                            stdout=logf, stderr=subprocess.STDOUT)
    deadline = time.monotonic() + 15
    while not link.exists():
        if proc.poll() is not None:
            logf.close()
            raise ProbeFailure(f"qemu exited early rc={proc.returncode} "
                               f"(log {log})")
        if time.monotonic() > deadline:
            proc.kill()
            logf.close()
            raise ProbeFailure(f"qemu did not create the pty (log {log})")
        time.sleep(0.02)
    fd = os.open(link, os.O_RDWR | os.O_NOCTTY)
    tty.setraw(fd)
    return Console(fd, proc, log), log


class Checks:
    def __init__(self) -> None:
        self.total = 0
        self.failed: list[str] = []

    def check(self, name: str, expected, actual) -> None:
        self.total += 1
        ok = expected == actual
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} | "
              f"want={expected!r} got={actual!r}", flush=True)
        if not ok:
            self.failed.append(name)


def run_scenario(host: Console, checks: Checks) -> None:
    host.wait_ok("P0 default", TIMEOUT_BOOT)

    host.wait_text("PROBE canon-line1-ready")
    host.write(b"hello\n")
    seg = host.wait_ok("P1 line1")
    checks.check("canonical echo hello", True, b"hello\r\n" in seg)

    host.wait_text("PROBE canon-bs-ready")
    host.write(b"ab\x7fc\n")
    seg = host.wait_ok("P1 bs")
    checks.check("canonical DEL erase echo", True,
                 b"ab\x08 \x08c" in seg)

    host.wait_text("PROBE canon-bs2-ready")
    host.write(b"xy\x08z\n")
    seg = host.wait_ok("P1 bs2")
    checks.check("canonical BS erase echo", True,
                 b"xy\x08 \x08z" in seg)

    host.wait_ok("P5 pgrp0")
    host.wait_ok("P5 reject")
    host.wait_ok("P5 session")
    host.wait_ok("P6 setget")

    host.wait_text("PROBE canon-int-ready")
    host.write(b"zz\x03")
    seg = host.wait_ok("P2 sigint")
    checks.check("canonical ^C echo", True, b"zz" in seg and b"^C" in seg)

    host.wait_ok("P3 raw-set")
    host.wait_text("PROBE raw-byte-ready")
    host.write(b"x")
    seg = host.wait_ok("P3 byte")
    checks.check("raw read no echo", False, b"x" in seg)

    host.wait_text("PROBE raw-esc-ready")
    host.write(b"\x1b[A")
    seg = host.wait_ok("P3 esc")
    checks.check("raw ESC no echo", False, b"\x1b" in seg)

    host.wait_ok("P4 restore")
    host.wait_text("PROBE canon2-line-ready")
    host.write(b"back\n")
    seg = host.wait_ok("P4 line")
    checks.check("restored canonical echo", True, b"back\r\n" in seg)

    host.wait_text("PROBE fg-int-ready")
    host.write(b"zz\x03")
    seg = host.wait_ok("P7 sigint")
    checks.check("foreground ^C echo", True, b"zz" in seg and b"^C" in seg)

    host.wait_text("PROBE fg-tstp-ready")
    host.write(b"zz\x1a")
    seg = host.wait_ok("P8 stop")
    checks.check("foreground ^Z echo", True, b"zz" in seg and b"^Z" in seg)
    host.wait_ok("P8 cont")
    host.wait_ok("P8 resumed")

    host.wait_ok("P9 bgread")
    host.wait_ok("P10 tostop")

    host.wait_text("PROBE canon-eof-ready")
    host.write(b"ab\x04")
    seg = host.wait_ok("P1 eof")
    checks.check("canonical VEOF echo ab", True, b"ab" in seg)
    checks.check("canonical VEOF not echoed as ^D", False, b"^D" in seg)

    host.wait_text("PROBE canon-eof-reread-ready")
    host.write(b"cd\n")
    seg = host.wait_ok("P1 eof-reread")
    checks.check("canonical read after VEOF gets new line", True,
                 b"cd" in seg)

    host.wait_text("PROBE canon-eof-empty-ready")
    host.write(b"\x04")
    host.wait_ok("P1 eof-empty")

    host.wait_text("PROBE canon-eof-after-empty-ready")
    host.write(b"ef\n")
    seg = host.wait_ok("P1 eof-after-empty")
    checks.check("canonical read after empty VEOF gets new line", True,
                 b"ef" in seg)

    m = host._read_until(re.compile(rb"PROBE end fails=(\d+)"),
                         TIMEOUT_STEP, "PROBE end fails=")
    end_fails = int(m.group(1))
    host.cursor = m.end()
    checks.check("probe fails counter", 0, end_fails)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-build", action="store_true",
                        help="reuse the existing probe image")
    args = parser.parse_args()
    proc = None
    fd = None
    try:
        vmlinux = (linux_paths.linux_build_dir() / "vmlinux"
                   if args.no_build else build_image())
        if not vmlinux.is_file():
            raise SetupError(f"{vmlinux} missing (build the probe image)")
        rom = firmware()
        host, log = start_qemu(vmlinux, rom)
        proc = host.proc
        fd = host.fd
        checks = Checks()
        try:
            run_scenario(host, checks)
        finally:
            if proc.poll() is None:
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            rc = proc.returncode
        checks.check("qemu exit status", 0, rc)
        if checks.failed:
            print(f"console_termios_probe: FAIL "
                  f"({checks.total - len(checks.failed)}/{checks.total})")
            for name in checks.failed:
                print(f"  - {name}")
            return 1
        print(f"console_termios_probe: PASS "
              f"({checks.total}/{checks.total}) log={log}")
        return 0
    except ProbeFailure as exc:
        print(f"console_termios_probe: FAIL: {exc}", file=sys.stderr)
        return 1
    except SetupError as exc:
        print(f"console_termios_probe: SETUP ERROR: {exc}", file=sys.stderr)
        return 2
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait()
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
