#!/usr/bin/env python3
"""pf_regress_probe.py — page-fault channel regression probe on the K6 image.

The probe compiles `pf_regress_probe.c` against musl, appends it to the
built initramfs as `/kt`, boots the K6 delivery image once per case and
checks the case's verdict line:

  reread     20 read faults on one address with MADV_DONTNEED
  refault    20 write faults on one address with MADV_DONTNEED
  fork2      second fork keeps the first child isolated from the parent;
             after a single fork the exclusive parent page is re-writable
             without another page fault
  sigbus     read past EOF of a file mapping -> SIGBUS (7)
  futexrw    FUTEX_WAKE_OP on a writable page (control: succeeds)
  futexro    FUTEX_WAKE_OP on a read-only page -> -EFAULT, no kernel die
  futexcx    FUTEX_LOCK_PI on a read-only page -> -EFAULT, no kernel die
  futexcow   FUTEX_WAKE_OP on a COW (read-only PTE, writable VMA) page
  pfdisabled FUTEX_WAKE_OP with pagefaults disabled on a missing page:
             fixup path returns -EFAULT without faulting the page in
  nopage     fault-around returns VM_FAULT_NOPAGE for a warm tmpfs page:
             the access succeeds (requires CONFIG_DEBUG_FS=y for the
             fault_around_bytes switch)

Usage:
  python3 kernel/tests/unit/linux/pf_regress_probe.py [--build]
      [--case NAME ...] [--jobs N]

Exit status: 0 = every selected case passed; 1 = a case failed; 2 = an
input or build product is missing.
"""
from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from kernel.tools.linux import paths as linux_paths  # noqa: E402

CASE_EXPECT = {
    "reread": "reread: 20 次 OK",
    "refault": "refault: 20 次 OK",
    "fork2": ("fork2: 子进程1 读到 1 (期望 1) OK",
              "fork2: 父独占页回写缺页 0 (期望 0) OK"),
    "sigbus": "sigbus: 收到信号 7 (期望 SIGBUS=7) OK",
    "futexrw": "futexrw: 返回 0 errno=0 页值=1",
    "futexro": "futexro: 返回 -1 errno=14 页值=0",
    "futexcx": "futexcx: 返回 -1 errno=14 页值=0",
    "futexcow": "futexcow: 子返回 0 errno=0 子页值=1 父页值=5 (期望 0 0 1 5) OK",
    "pfdisabled": "pfdisabled: 返回 -1 errno=14 mincore=0/0 (期望 0 0/0) OK",
    "nopage": "nopage: 信号 0 值=90 (期望 0 90) OK",
}

TIMEOUT_BOOT = int(os.environ.get("PF_BOOT_TIMEOUT", "120"))


class SetupError(RuntimeError):
    """A build product or input is missing (exit 2)."""


def run(cmd: list[str], log: Path | None = None,
        timeout: int | None = None) -> subprocess.CompletedProcess[str]:
    try:
        if timeout is None:
            proc = subprocess.run(cmd, cwd=str(_REPO), text=True,
                                  stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT)
        else:
            spawn = subprocess.Popen(
                cmd, cwd=str(_REPO), text=True, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, start_new_session=True)
            try:
                stdout, _ = spawn.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                # boot_busybox forks qemu in this session; kill the group.
                try:
                    os.killpg(spawn.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                stdout, _ = spawn.communicate()
                raise subprocess.TimeoutExpired(cmd, timeout,
                                                output=stdout) from None
            proc = subprocess.CompletedProcess(cmd, spawn.returncode,
                                               stdout, None)
    except subprocess.TimeoutExpired as exc:
        raw = exc.stdout or ""
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", "replace")
        if log is not None:
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(raw, encoding="utf-8")
        raise
    if log is not None:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(proc.stdout, encoding="utf-8")
    return proc


def config_value(config: Path, symbol: str) -> str | None:
    if not config.is_file():
        return None
    for line in config.read_text(encoding="utf-8").splitlines():
        if line.startswith(symbol + "="):
            return line.split("=", 1)[1].strip()
    return None


def build_image(jobs: str) -> None:
    proc = run([sys.executable, str(_REPO / "kernel/tools/linux/boot_busybox.py"),
                "--build", "--command", "exit 0", "--jobs", jobs])
    if proc.returncode != 0:
        raise SetupError(f"K6 build failed (rc={proc.returncode}):\n{proc.stdout[-4000:]}")
    build = linux_paths.linux_build_dir()
    source = linux_paths.linux_source_dir()
    if config_value(build / ".config", "CONFIG_DEBUG_FS") != "y":
        scripts_config = source / "scripts" / "config"
        if not scripts_config.is_file():
            raise SetupError(f"missing {scripts_config}")
        proc = run([str(scripts_config), "--file", str(build / ".config"),
                    "--enable", "DEBUG_FS"])
        if proc.returncode != 0:
            raise SetupError(f"scripts/config failed: {proc.stdout}")
        proc = run([sys.executable, str(_REPO / "kernel/tools/linux/make_vmlinux.py"),
                    "--jobs", jobs, "--skip-code-range"])
        if proc.returncode != 0:
            raise SetupError(f"kernel rebuild failed (rc={proc.returncode}):\n"
                             f"{proc.stdout[-4000:]}")


def require_products(cases: list[str]) -> None:
    source = linux_paths.linux_source_dir()
    build = linux_paths.linux_build_dir()
    missing = []
    for path in (build / "vmlinux", build / "initramfs" / "initramfs.cpio",
                 build / "initramfs" / "init.musl"):
        if not path.is_file():
            missing.append(str(path))
    qemu = linux_paths.toolchain_bin() / "qemu-system-dadao"
    if not qemu.is_file():
        missing.append(str(qemu))
    if missing:
        raise SetupError("missing product(s):\n  " + "\n  ".join(missing))
    if "nopage" in cases and config_value(build / ".config", "CONFIG_DEBUG_FS") != "y":
        raise SetupError(
            f"{build / '.config'} lacks CONFIG_DEBUG_FS=y (needed by the nopage "
            "case); rerun with --build or enable it and rebuild vmlinux")
    if not (source / "arch/dadao/mm/fault.c").is_file():
        raise SetupError(f"kernel source missing under {source}")


def compile_probe(work: Path) -> Path:
    toolchain = linux_paths.toolchain_bin()
    source = linux_paths.linux_source_dir()
    musl = source.parent / "musl"
    if not (musl / "lib" / "crt1.o").is_file():
        musl = _REPO / ".work" / "source" / "musl"
    if not (musl / "lib" / "crt1.o").is_file():
        raise SetupError(f"musl product missing under {musl}")
    builtins = sorted((_REPO / ".dadao" / "cross-toolchain" / "lib" / "clang")
                      .rglob("libclang_rt.builtins.a"))
    if not builtins:
        raise SetupError("libclang_rt.builtins.a not found in the cross toolchain")
    src = Path(__file__).resolve().with_name("pf_regress_probe.c")
    obj = work / "pf_regress_probe.o"
    prog = work / "kt"
    proc = run([str(toolchain / "clang"), "-target", "dadao-unknown-elf",
                "-nostdinc", "-I", str(musl / "obj/include"),
                "-I", str(musl / "include"), "-I", str(musl / "arch/dadao"),
                "-I", str(musl / "arch/generic"), "-O1", "-std=gnu11", "-w",
                "-c", str(src), "-o", str(obj)])
    if proc.returncode != 0:
        raise SetupError(f"probe compile failed:\n{proc.stdout}")
    proc = run([str(toolchain / "ld.lld"), "-o", str(prog),
                str(musl / "lib" / "crt1.o"), str(obj), "--start-group",
                str(musl / "lib" / "libc.a"), str(builtins[0]), "--end-group"])
    if proc.returncode != 0:
        raise SetupError(f"probe link failed:\n{proc.stdout}")
    return prog


def cpio_entry(name: str, data: bytes, mode: int, ino: int) -> bytes:
    n = name.encode() + b"\0"
    header = "070701" + "".join(
        "%08x" % x for x in (ino, mode, 0, 0, 1, 0, len(data), 0, 0, 0, 0,
                             len(n), 0))
    out = header.encode() + n
    out += b"\0" * (-len(out) % 4)
    return out + data + b"\0" * (-len(data) % 4)


def make_initrd(base: Path, prog: Path, out: Path) -> None:
    blob = base.read_bytes()
    idx = blob.rfind(b"TRAILER!!!") - 110
    if idx < 0 or blob[idx:idx + 6] != b"070701":
        raise SetupError(f"{base} is not a newc cpio archive")
    data = blob[:idx] + cpio_entry("kt", prog.read_bytes(), 0o100755, 9999) \
        + cpio_entry("TRAILER!!!", b"", 0, 0)
    data += b"\0" * (-len(data) % 512)
    out.write_bytes(data)


def run_case(case: str, initrd: Path, work: Path) -> tuple[bool, str]:
    log = work / f"{case}-boot.log"
    problems = []
    try:
        proc = run([sys.executable, str(_REPO / "kernel/tools/linux/boot_busybox.py"),
                    "--initrd", str(initrd), "--command",
                    f"/kt {case}; echo ALIVE; exit 0"], log=log,
                   timeout=TIMEOUT_BOOT)
        out = proc.stdout
        if proc.returncode != 0:
            problems.append(f"boot rc={proc.returncode}")
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        problems.append(f"boot timeout after {TIMEOUT_BOOT}s")
    expected = CASE_EXPECT[case]
    expected_lines = expected if isinstance(expected, tuple) else (expected,)
    for line in expected_lines:
        if line not in out.splitlines():
            problems.append(f"missing verdict line {line!r}")
    if "ALIVE" not in out.splitlines():
        problems.append("missing ALIVE")
    if "dadao: die" in out:
        problems.append("kernel die on console")
    if "unserved PTW" in out:
        problems.append("unserved PTW on console")
    detail = "; ".join(problems)
    if detail:
        detail += f" (log {log})"
    return not problems, detail


def main() -> int:
    parser = argparse.ArgumentParser(description="page-fault channel K6 regression probe")
    parser.add_argument("--build", action="store_true",
                        help="build the K6 image (and enable CONFIG_DEBUG_FS)")
    parser.add_argument("--case", action="append", default=None,
                        help="run only this case (repeatable)")
    parser.add_argument("--jobs", default=os.environ.get("JOBS", "32"))
    args = parser.parse_args()

    cases = args.case or list(CASE_EXPECT)
    unknown = [c for c in cases if c not in CASE_EXPECT]
    if unknown:
        print(f"pf_regress_probe: unknown case(s): {' '.join(unknown)}",
              file=sys.stderr)
        return 2
    base = Path(os.environ.get("PF_REGRESS_TMP")
                or (linux_paths.linux_build_dir().parent / "pf-regress-probe"))
    try:
        if args.build:
            build_image(str(args.jobs))
        require_products(cases)
        work = base / "work"
        work.mkdir(parents=True, exist_ok=True)
        prog = compile_probe(work)
        initrd = work / "initramfs.cpio"
        make_initrd(linux_paths.linux_build_dir() / "initramfs" / "initramfs.cpio",
                    prog, initrd)
    except SetupError as exc:
        print(f"pf_regress_probe: SETUP ERROR: {exc}", file=sys.stderr)
        return 2

    passed = 0
    failed = 0
    for case in cases:
        ok, detail = run_case(case, initrd, work)
        if ok:
            passed += 1
            expected = CASE_EXPECT[case]
            shown = " / ".join(expected if isinstance(expected, tuple)
                               else (expected,))
            print(f"[PASS] {case} | {shown}")
        else:
            failed += 1
            print(f"[FAIL] {case} | {detail}")
    print(f"pf_regress_probe: PASS={passed} FAIL={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
