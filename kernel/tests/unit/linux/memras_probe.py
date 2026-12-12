#!/usr/bin/env python3
"""memras_probe.py — m20-linux-015: initial user stack top + 64 KiB MemRAS.

The kernel side is the M20 change in `arch/dadao/kernel/setup.c`
(`start_thread` / `arch_setup_arg_pages`), `fs/exec.c` and `mm/vma_exec.c`:

  * `setup_arg_pages()` places the initial stack data below
    `stack_top - 64 KiB` and records the real `stack_top`;
  * `start_thread()` sets `ra0.MRPTR = stack_top - 8` (RACNT = 0) and writes
    zero to that slot;
  * the 64 KiB MemRAS is a writable VMA at `[stack_top - 64 KiB, stack_top)`.

The gate builds a K6-style image (`CONFIG_DADAO_K6_SHELL=y`) plus
`CONFIG_DADAO_MEMRAS_SELFTEST=y` and boots it on Kaiwu-Vast.  The shell runs the
image's own `/init.musl memras-test` several times and then once more after
`randomize_va_space = 0`.  The user half (tests/shared/init/init.c):

  * reads its own `ra0`, asserts `MRPTR == stack_top - 8` and the sentinel slot;
  * asserts every argc/argv/envp/auxv/string byte is below
    `stack_top - 64 KiB - 16`;
  * runs a 96-deep A<->B call chain (two distinct call sites, so C2 folding
    does not hide the depth), checks that it returns 97 (no RASOF), that the
    spilled return addresses are inside `[stack_top - 64 KiB, stack_top)`, and
    that argv/env are byte-identical afterwards;
  * prints one `memras:` line with every value for this gate to judge.

With ASLR on, `stack_top` must be randomised (the three runs differ) and the
MemRAS must move with it.  With `randomize_va_space = 0`, `stack_top` must be
exactly `TASK_SIZE`.

Exit status: 0 = all checks passed; 1 = a check failed; 2 = setup/build error.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from kernel.tools.linux import config_pins as pins                   # noqa: E402
from kernel.tools.linux import make_defconfig as defconfig          # noqa: E402
from kernel.tools.linux import paths as linux_paths                 # noqa: E402
from sim.tools.qemu import k0_boot_probe as k0                   # noqa: E402

JOBS = os.environ.get("JOBS", "32")
TIMEOUT_QEMU = int(os.environ.get("MEMRAS_QEMU_TIMEOUT", "300"))
TIMEOUT_BUILD = int(os.environ.get("MEMRAS_BUILD_TIMEOUT", "2400"))

SCRATCH = (Path(os.environ.get("MEMRAS_TMP")
                or os.environ.get("DADAO_TMP")
                or "/tmp/opencode/m20-linux-015") / "check-linux-memras")
LOG_DIR = SCRATCH / "log"
SOURCE = linux_paths.linux_source_dir()
BUILD = linux_paths.linux_build_dir()
VMLINUX = BUILD / "vmlinux"
INITRAMFS = BUILD / "initramfs" / "initramfs.cpio"

TASK_SIZE = 1 << 41
MEMRAS_SIZE = 0x10000
STACK_RND_MAX = 0x7f * 0x10000          # STACK_RND_MASK << PAGE_SHIFT
DATA_GAP = 0x10
DEPTH = 96

#: Every ``CONFIG_DADAO_*`` symbol of ``Kconfig.debug`` (``check-config-pins``
#: C3 requires the key set to equal the Kconfig set).  The K6 continuation is
#: on, and so is this probe's report switch.
CONFIG_PINS = {
    "CONFIG_DADAO_MEMRAS_SELFTEST": "y",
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

SCRIPT = "\n".join([
    "echo MEMRAS-BEGIN",
    "/init.musl memras-test",
    "echo MEMRAS-1",
    "/init.musl memras-test",
    "echo MEMRAS-2",
    "/init.musl memras-test",
    "echo MEMRAS-3",
    "echo 0 > /proc/sys/kernel/randomize_va_space",
    "echo MEMRAS-OFF",
    "/init.musl memras-test",
    "echo MEMRAS-END",
    "exit 0",
]) + "\n"

KSTACK_RE = re.compile(
    r"^K4 stack: sp_top=(0x[0-9a-f]+) sp=(0x[0-9a-f]+) "
    r"ra0=(0x[0-9a-f]+) slot=(0x[0-9a-f]+)$", re.MULTILINE)
MEMRAS_RE = re.compile(r"^memras: .*$", re.MULTILINE)
KV_RE = re.compile(r"(\w+)=(0x[0-9a-f]+|\d+)")


class Report:
    def __init__(self) -> None:
        self.checked = 0
        self.fails: list[str] = []

    def check(self, ident: str, name: str, ok: bool, expect,
              actual=None) -> bool:
        self.checked += 1
        print(f"  [{'PASS' if ok else 'FAIL'}] {ident} {name} | "
              f"期望={expect} 实际={actual}", flush=True)
        if not ok:
            self.fails.append(f"{ident} {name}: 期望={expect} 实际={actual}")
        return ok


def run_logged(label: str, cmd: list[str]) -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log = LOG_DIR / f"{label}.log"
    print(f"[INFO] {label}: {' '.join(cmd)}", flush=True)
    env = dict(os.environ, JOBS=JOBS)
    try:
        with log.open("wb") as stream:
            rc = subprocess.call(cmd, cwd=str(_REPO), stdout=stream,
                                 stderr=subprocess.STDOUT, env=env,
                                 timeout=TIMEOUT_BUILD)
    except subprocess.TimeoutExpired:
        rc = 124
    print(f"[INFO] {label}: rc={rc} (log {log})", flush=True)
    if rc != 0:
        tail = "\n".join(log.read_text(encoding="utf-8", errors="replace")
                         .splitlines()[-12:])
        print(tail, flush=True)
    return rc


def build_image() -> int:
    rc = run_logged("initramfs", [sys.executable,
                                  str(_REPO / "userland/images/minifs"
                                      / "make_initramfs.py")])
    if rc != 0:
        return rc
    rc = defconfig.apply_config_lines(
        pins.config_lines(CONFIG_PINS) + [
            K6_SHELL_LINE,
            'CONFIG_INITRAMFS_SOURCE="%s"' % INITRAMFS,
        ])
    if rc != 0:
        return rc
    return run_logged("kernel", [sys.executable,
                                 str(_REPO / "kernel/tools/linux/make_vmlinux.py"),
                                 "--jobs", JOBS, "--skip-code-range"])


_ROM: str | None = None


def firmware() -> str:
    global _ROM
    if _ROM is None:
        k0.load_contract()
        if not k0.ABI:
            raise SystemExit("memras_probe: the boot contract is empty")
        SCRATCH.mkdir(parents=True, exist_ok=True)
        _ROM = k0.build_firmware(str(SCRATCH / "bootrom"),
                                 name="bootrom_memras.bin")
    return _ROM


def boot(tag: str) -> tuple[int, str]:
    if not VMLINUX.is_file():
        raise SystemExit(f"memras_probe: {VMLINUX} missing")
    qemu = str(linux_paths.toolchain_bin() / "qemu-system-dadao")
    if not os.access(qemu, os.X_OK):
        raise SystemExit("memras_probe: qemu-system-dadao missing (make install-host)")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [qemu, "-machine", f"kaiwu-vast,bootrom-image={firmware()}",
           "-display", "none", "-serial", "none",
           "-chardev", "stdio,id=semi",
           "-semihosting-config", "enable=on,target=native,chardev=semi",
           "-kernel", str(VMLINUX)]
    try:
        proc = subprocess.run(cmd, cwd=str(_REPO), input=SCRIPT, text=True,
                              capture_output=True, timeout=TIMEOUT_QEMU)
        rc = proc.returncode
        text = (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired as exc:
        rc = 124
        out = exc.stdout or ""
        err = exc.stderr or ""
        if isinstance(out, bytes):
            out = out.decode(errors="replace")
        if isinstance(err, bytes):
            err = err.decode(errors="replace")
        text = out + err
    (LOG_DIR / f"{tag}.log").write_text(text, encoding="utf-8")
    return rc, text


def source_text(rel: str) -> str:
    path = SOURCE / rel
    if not path.is_file():
        raise SystemExit(f"memras_probe: source file missing: {path}")
    return path.read_text(encoding="utf-8")


def judge_static(rep: Report) -> None:
    setup = source_text("arch/dadao/kernel/setup.c")
    exec_c = source_text("fs/exec.c")
    vma_exec = source_text("mm/vma_exec.c")
    processor = source_text("arch/dadao/include/asm/processor.h")
    setup_h = source_text("arch/dadao/include/asm/setup.h")

    recorded = "unsigned long stack_top;" in processor
    rep.check("S", "thread_struct 记录 exec 的初始栈顶", recorded, True,
              recorded)
    data_top = "stack_top = arch_stack_data_top(stack_top);" in exec_c
    rep.check("S", "setup_arg_pages 把数据放在 MemRAS 之下", data_top, True,
              data_top)
    mapped = ("current->thread.stack_top = stack_top;" in setup
              and "MAP_FIXED_NOREPLACE" in setup
              and "DADAO_MEMRAS_SIZE" in setup)
    rep.check("S", "arch_setup_arg_pages 记录真实栈顶并映射 MemRAS", mapped,
              True, mapped)
    ra0_set = "regs->ra[0] = sp_top - 8;" in setup
    rep.check("S", "start_thread 设 ra0.MRPTR = stack_top - 8", ra0_set, True,
              ra0_set)
    sentinel = "put_user(0UL, (unsigned long __user *)(sp_top - 8))" in setup
    rep.check("S", "start_thread 写零到 MemRAS 顶端槽", sentinel, True,
              sentinel)
    gap = ("STACK_TOP_INIT_GAP" in vma_exec
           and "STACK_TOP_INIT_GAP" in processor)
    rep.check("S", "初始栈数据留出 16 字节间隙", gap, True, gap)
    match = re.search(r"DADAO_MEMRAS_SIZE\s+\((\d+)UL \* 1024UL\)", setup_h)
    size_ok = bool(match) and int(match.group(1)) * 1024 == MEMRAS_SIZE
    rep.check("S", "MemRAS 大小是 64 KiB", size_ok, hex(MEMRAS_SIZE),
              hex(int(match.group(1)) * 1024) if match else "absent")


def judge_runtime(rep: Report, text: str, rc: int) -> None:
    rep.check("R", "guest rc == 0", rc == 0, 0, rc)
    rep.check("R", "shell 到达 MEMRAS-BEGIN", "MEMRAS-BEGIN" in text, True,
              "MEMRAS-BEGIN" in text)
    rep.check("R", "shell 到达 MEMRAS-END", "MEMRAS-END" in text, True,
              "MEMRAS-END" in text)
    rep.check("R", "内核没有 RASOF", "RASOF" not in text, False,
              "RASOF" in text)
    rep.check("R", "内核没有 MemRAS 映射失败",
              not ("cannot map the MemRAS" in text or
                   "cannot seed the MemRAS sentinel" in text), False,
              "cannot map the MemRAS" in text or
              "cannot seed the MemRAS sentinel" in text)

    kstacks = []
    for match in KSTACK_RE.finditer(text):
        sp_top, sp, ra0, slot = (int(value, 16) for value in match.groups())
        kstacks.append(sp_top)
        tag = f"K4 stack sp_top={sp_top:#x}"
        rep.check("K", f"{tag}: ra0 == sp_top - 8", ra0 == sp_top - 8,
                  sp_top - 8, ra0)
        rep.check("K", f"{tag}: 顶端槽为 0", slot == 0, 0, slot)
        rep.check("K", f"{tag}: sp 在 MemRAS 之下",
                  sp <= sp_top - MEMRAS_SIZE - DATA_GAP, True,
                  sp <= sp_top - MEMRAS_SIZE - DATA_GAP)
        rep.check("K", f"{tag}: sp_top 页对齐", sp_top % MEMRAS_SIZE == 0, 0,
                  sp_top % MEMRAS_SIZE)
        rep.check("K", f"{tag}: sp_top <= TASK_SIZE", sp_top <= TASK_SIZE, True,
                  sp_top <= TASK_SIZE)

    lines = [line for line in MEMRAS_RE.findall(text)]
    rep.check("R", "四次 memras-test 都有报告", len(lines) == 4, 4, len(lines))
    parsed = []
    for index, line in enumerate(lines):
        values = {key: int(value, 0) for key, value in KV_RE.findall(line)}
        parsed.append(values)
        tag = f"run{index + 1}"
        got = values.get
        rep.check("R", f"{tag}: rc == 0", got("rc") == 0, 0, got("rc"))
        rep.check("R", f"{tag}: bad == 0", got("bad") == 0, 0, got("bad"))
        rep.check("R", f"{tag}: hash_ok == 1", got("hash_ok") == 1, 1,
                  got("hash_ok"))
        rep.check("R", f"{tag}: sentinel == 0", got("sentinel") == 0, 0,
                  got("sentinel"))
        top = got("sp_top", 0)
        rep.check("R", f"{tag}: MRPTR == sp_top - 8",
                  got("mrptr") == top - 8, top - 8, got("mrptr"))
        rep.check("R", f"{tag}: limit == sp_top - 64 KiB - 16",
                  got("limit") == top - MEMRAS_SIZE - DATA_GAP,
                  top - MEMRAS_SIZE - DATA_GAP, got("limit"))
        rep.check("R", f"{tag}: SP(argc) 在 limit 之下",
                  got("sp", 1 << 63) <= got("limit", 0), True,
                  got("sp"))
        rep.check("R", f"{tag}: 栈数据最高地址在 limit 之下",
                  got("data_max", 1 << 63) <= got("limit", 0), True,
                  got("data_max"))
        rep.check("R", f"{tag}: 深度 == 96", got("depth") == DEPTH, DEPTH,
                  got("depth"))
        rep.check("R", f"{tag}: 返回值 == 97", got("sum") == DEPTH + 1,
                  DEPTH + 1, got("sum"))
        rep.check("R", f"{tag}: 确实发生 MemRAS spill", got("spills", 0) > 0,
                  True, got("spills"))
        rep.check("R", f"{tag}: 最高 spill == sp_top - 16",
                  got("spill_hi") == top - 16, top - 16, got("spill_hi"))
        rep.check("R", f"{tag}: 最低 spill 在 MemRAS 内",
                  got("spill_lo", 0) >= top - MEMRAS_SIZE, True,
                  got("spill_lo"))
        logical = got("racnt2", 0) + ((got("mrptr", 0) - got("mrptr2", 0)) >> 3)
        rep.check("R", f"{tag}: 逻辑 RAS 深度回到起点", logical == got("racnt"),
                  got("racnt"), logical)
        rep.check("R", f"{tag}: sp_top 在随机化窗口内",
                  TASK_SIZE - STACK_RND_MAX <= top <= TASK_SIZE, True,
                  top)
        rep.check("R", f"{tag}: sp_top 出现在 K4 stack 行中", top in kstacks,
                  True, top in kstacks)

    if len(parsed) >= 4:
        on_tops = [values["sp_top"] for values in parsed[:-1]]
        off_top = parsed[-1]["sp_top"]
        rep.check("A", "ASLR 关闭时 sp_top == TASK_SIZE", off_top == TASK_SIZE,
                  TASK_SIZE, off_top)
        rep.check("A", "ASLR 开启时至少两次 sp_top 不同",
                  len(set(on_tops)) >= 2, True, len(set(on_tops)))
        rep.check("A", "ASLR 开启时 sp_top 都在随机化窗口内",
                  all(TASK_SIZE - STACK_RND_MAX <= top <= TASK_SIZE
                      for top in on_tops), True, on_tops)
        moved = all(values["limit"] == values["sp_top"] - MEMRAS_SIZE - DATA_GAP
                    for values in parsed[:-1])
        rep.check("A", "每次开启态 MemRAS 都随 sp_top 移动", moved, True, moved)


def main() -> int:
    parser = argparse.ArgumentParser(description="m20-linux-015 MemRAS gate")
    parser.add_argument("--no-build", action="store_true",
                        help="judge the existing image/log (diagnostic only)")
    parser.add_argument("--tag", default="run")
    args = parser.parse_args()

    if not args.no_build:
        rc = build_image()
        if rc != 0:
            print(f"memras_probe: build failed (rc={rc})", file=sys.stderr)
            return 2

    rc, text = boot(args.tag)
    rep = Report()
    judge_static(rep)
    judge_runtime(rep, text, rc)
    print(f"\nmemras probe: {rep.checked - len(rep.fails)}/{rep.checked} checks")
    if rep.fails:
        for failure in rep.fails:
            print(f"FAIL {failure}")
        return 1
    print("memras probe: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
