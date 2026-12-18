#!/usr/bin/env python3
"""pid1_signal_exit_probe.py — PID 1 signal death exit-code probe (K6/Vast).

The K6 image runs a static musl program as PID 1 from the initramfs.  A
signal-terminated PID 1 must not reach the semihosting host as exit code 0:
the host exit status follows the shell convention 128 + signal number, while a
normal `exit N` still propagates N.  The probe builds two initramfs variants
from the same binary (`/mode` selects the path) and boots each on Kaiwu-Vast:

  * `exit7`: PID 1 calls `_exit(7)` -> host status 7;
  * `segv`: PID 1 reads an unmapped user address -> the page fault channel
    raises SIGSEGV and the default action kills PID 1 -> host status
    128 + SIGSEGV.

The SIGSEGV number is read from the kernel's uapi header, not hard-coded.

Exit status: 0 = every check passed; 1 = a check failed or the boot timed out;
2 = a build/setup input is missing.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_REPO / "toolchain" / "tools" / "infra"))

import build_musl as musl_elf                                         # noqa: E402
from kernel.tools.linux import config_pins as pins                    # noqa: E402
from kernel.tools.linux import make_defconfig as defconfig            # noqa: E402
from kernel.tools.linux import paths as linux_paths                   # noqa: E402
from userland.images.minifs import make_initramfs as newc             # noqa: E402
from sim.tools.qemu import k0_boot_probe as k0                        # noqa: E402

TARGET = "dadao-unknown-elf"
JOBS = os.environ.get("JOBS", "32")
TIMEOUT_BUILD = int(os.environ.get("PID1P_BUILD_TIMEOUT", "2400"))
TIMEOUT_BOOT = int(os.environ.get("PID1P_BOOT_TIMEOUT", "120"))
PHASE = os.environ.get("PID1P_PHASE", "default")

#: Every ``CONFIG_DADAO_*`` symbol of ``Kconfig.debug``; the K6 delivery
#: slice keeps all probes off and the K6 continuation on.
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

PROBE_C = r"""
#define _GNU_SOURCE
#include <fcntl.h>
#include <string.h>
#include <unistd.h>

int main(void)
{
	char mode[8];
	int fd = open("/mode", O_RDONLY);
	ssize_t n = fd >= 0 ? read(fd, mode, sizeof(mode) - 1) : -1;

	if (fd >= 0)
		close(fd);
	if (n > 0)
		mode[n] = '\0';
	else
		mode[0] = '\0';

	if (strncmp(mode, "exit7", 5) == 0) {
		(void)write(1, "PID1-PROBE exit7\n", 17);
		_exit(7);
	}
	if (strncmp(mode, "segv", 4) == 0) {
		volatile unsigned long *p;

		(void)write(1, "PID1-PROBE segv\n", 16);
		p = (volatile unsigned long *)0x1000000000UL;
		return (int)*p;
	}
	(void)write(1, "PID1-PROBE bad-mode\n", 20);
	_exit(90);
}
"""


class SetupError(RuntimeError):
    """Missing prerequisite or build failure (exit 2)."""


class Report:
    def __init__(self) -> None:
        self.total = 0
        self.failed: list[str] = []

    def check(self, name: str, expected, actual) -> None:
        self.total += 1
        ok = expected == actual
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} | "
              f"expected={expected!r} actual={actual!r}", flush=True)
        if not ok:
            self.failed.append(name)


def image_root() -> Path:
    return (linux_paths.linux_build_dir().parent / "pid1-signal-exit-probe"
            / PHASE)


def build_root() -> Path:
    return image_root() / "build"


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
    build_root().mkdir(parents=True, exist_ok=True)
    src = build_root() / "pid1_probe.c"
    obj = build_root() / "pid1_probe.o"
    elf = build_root() / "pid1_probe"
    src.write_text(PROBE_C, encoding="utf-8")
    includes = [f"-I{musl / 'arch' / 'dadao'}",
                f"-I{musl / 'arch' / 'generic'}",
                f"-I{musl / 'obj' / 'include'}",
                f"-I{musl / 'include'}"]
    run([tool("clang"), f"--target={TARGET}", "-O1", "-nostdinc",
         "-ffile-prefix-map=" + str(_REPO) + "=.", *includes,
         "-c", str(src), "-o", str(obj)], cwd=_REPO)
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


def build_cpio(elf_bytes: bytes, mode: bytes) -> bytes:
    entries = [
        newc.Entry(".", newc.MODE_DIR, "dir", b""),
        newc.Entry("dev", newc.MODE_DIR, "dir", b""),
        newc.Entry("dev/console", newc.MODE_CHARDEV, "chardev", b"", 240, 0),
        newc.Entry("init", newc.MODE_FILE, "file", elf_bytes),
        newc.Entry("mode", newc.MODE_FILE, "file", mode),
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


def build_image(elf_bytes: bytes, mode_name: str, mode: bytes) -> Path:
    cpio = build_cpio(elf_bytes, mode)
    image_dir = image_root() / "image"
    image_dir.mkdir(parents=True, exist_ok=True)
    cpio_path = image_dir / f"initramfs-{mode_name}.cpio"
    cpio_path.write_bytes(cpio)

    build = linux_paths.linux_build_dir()
    if not (build / ".config").is_file():
        rc = subprocess.call([sys.executable,
                              str(_REPO / "kernel" / "tools" / "linux" /
                                  "make_defconfig.py"),
                              "--jobs", JOBS], cwd=str(_REPO))
        if rc != 0:
            raise SetupError(f"make_defconfig failed (rc={rc})")
    lines = list(pins.config_lines(CONFIG_PINS))
    lines += [K6_SHELL_LINE, f'CONFIG_INITRAMFS_SOURCE="{cpio_path}"']
    rc = defconfig.apply_config_lines(lines)
    if rc != 0:
        raise SetupError(f"applying the image config slice failed (rc={rc})")
    rc = subprocess.call(
        [sys.executable,
         str(_REPO / "kernel" / "tools" / "linux" / "make_vmlinux.py"),
         "--jobs", JOBS, "--skip-code-range"], cwd=str(_REPO))
    if rc != 0:
        raise SetupError(f"kernel build failed (rc={rc})")
    print(f"[INFO] mode={mode_name} cpio size={len(cpio)} "
          f"sha256={hashlib.sha256(cpio).hexdigest()[:12]}")
    return build / "vmlinux"


def firmware() -> str:
    k0.load_contract()
    if not k0.ABI:
        raise SetupError("the boot contract is empty — cannot build the bootrom")
    return k0.build_firmware(str(scratch_dir() / "bootrom"),
                             name="bootrom_pid1p.bin")


def boot(tag: str, vmlinux: Path) -> tuple[int, str]:
    qemu = tool("qemu-system-dadao")
    if not os.access(qemu, os.X_OK):
        raise SetupError(f"{qemu} missing — run 'make install-host'")
    cmd = [str(qemu), "-machine", f"kaiwu-vast,bootrom-image={firmware()}",
           "-display", "none", "-serial", "none",
           "-chardev", "stdio,id=semi",
           "-semihosting-config", "enable=on,target=native,chardev=semi",
           "-kernel", str(vmlinux)]
    try:
        proc = subprocess.run(cmd, cwd=str(_REPO), stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=TIMEOUT_BOOT)
        rc = proc.returncode
        text = proc.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as exc:
        rc = 124
        out = exc.stdout or b""
        if isinstance(out, str):
            out = out.encode()
        text = out.decode("utf-8", "replace")
    log = image_root() / "log"
    log.mkdir(parents=True, exist_ok=True)
    (log / f"{PHASE}-{tag}.log").write_text(text, encoding="utf-8")
    print(f"[INFO] boot {tag}: rc={rc} (log {log / f'{PHASE}-{tag}.log'})")
    return rc, text


def sigsegv_number(source: Path) -> int:
    header = source / "include" / "uapi" / "asm-generic" / "signal.h"
    if not header.is_file():
        raise SetupError(f"uapi signal header missing: {header}")
    m = re.search(r"^#define\s+SIGSEGV\s+(\d+)\b",
                  header.read_text(encoding="utf-8"), re.M)
    if not m:
        raise SetupError(f"SIGSEGV not found in {header}")
    return int(m.group(1))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-build", action="store_true",
                        help="reuse the existing probe images")
    parser.add_argument("--mode", choices=("all", "segv", "exit7"),
                        default="all",
                        help="which PID 1 termination path to boot")
    args = parser.parse_args()
    try:
        source = linux_paths.linux_source_dir()
        sigsegv = sigsegv_number(source)
        rep = Report()
        previous = current_initramfs_source()
        try:
            if args.no_build:
                musl = musl_dir()
                elf = build_root() / "pid1_probe"
                if not elf.is_file():
                    elf = build_program(musl)
            else:
                elf = build_program(musl_dir())
                check_static_elf(elf)
            elf_bytes = elf.read_bytes()
            modes = []
            if args.mode in ("all", "exit7"):
                modes.append(("exit7", b"exit7\n", 7, "PID1-PROBE exit7"))
            if args.mode in ("all", "segv"):
                modes.append(("segv", b"segv\n", 128 + sigsegv,
                              "PID1-PROBE segv"))
            for name, mode_bytes, expected_rc, marker in modes:
                if args.no_build:
                    vmlinux = linux_paths.linux_build_dir() / "vmlinux"
                else:
                    vmlinux = build_image(elf_bytes, name, mode_bytes)
                rc, text = boot(name, vmlinux)
                rep.check(f"{name}: marker printed", True, marker in text)
                rep.check(f"{name}: no Kernel panic", False,
                          "Kernel panic" in text)
                rep.check(f"{name}: host exit status", expected_rc, rc)
        finally:
            restore = previous if previous else str(
                linux_paths.linux_initramfs_dir() / "initramfs.cpio")
            if not args.no_build:
                defconfig.apply_config_lines(
                    [f'CONFIG_INITRAMFS_SOURCE="{restore}"'])
        if rep.failed:
            print(f"pid1_signal_exit_probe: FAIL "
                  f"({rep.total - len(rep.failed)}/{rep.total})")
            for name in rep.failed:
                print(f"  - {name}")
            return 1
        print(f"pid1_signal_exit_probe: PASS ({rep.total}/{rep.total})")
        return 0
    except SetupError as exc:
        print(f"pid1_signal_exit_probe: SETUP ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
