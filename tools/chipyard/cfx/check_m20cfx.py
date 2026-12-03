#!/usr/bin/env python3
"""check_m20cfx — `tools/chipyard/cfx/m20cfx.S` 的宿主判据（`m20-chipyard-002`）。

探针在 `WumingVastConfig` 上按 `DADAO-12` 0.8.1 的布局读/写代表行，并把
27 个 8 字节观测点写进签名区后经 `SYS_WRITE` 输出。本脚本：

  1. 用仓库安装根的 `llvm-mc`/`ld.lld` 汇编+链接探针；
  2. 用给定 Verilator 仿真器运行（`+loadmem` + `+semiout`）；
  3. 逐槽比对期望；期望值**现场从仓库可跟踪文件派生**：
       * cfxha 编号 ← `contracts/cfx-aliases.txt` 的 `scalar cfx_*` 行；
       * `cfx_time_freq` = 1 GHz ← `.tao/contracts/contract-see.md` §3；
       * scratch 数 N = 2 ← `.tao/contracts/contract-see.md` / `DADAO-12 §3.8`
         （regex 取 `scratch_regs_num` 行的复位值）；
       * `excp_cause_id` 位号 ← contract-see §6.1 表（`CFXREG`/`ILLI`/`PTWFAULT`）；
       * `cfx_ptw cg8 rc4` 细节位号 ← contract-see §6.1.1 表（`MISSDGP`）；
       * UART 子事件位 ← `cfx-aliases.txt` 的 `cfx_uart_uartNN_regs` 数组 cg 号。
     只有实现常量 `version = 0x10000`、scratch 哨兵值与 PTW VA 写在本文件
     （前者是测试机实现值、后两者是探针自身输入）。

用法：
  check_m20cfx.py --sim PATH [--work-dir DIR] [--signature-out PATH]
                  [--timeout N] [--tool-dir DIR] [--self-test]
退出码：0 = 全部通过；1 = 任一槽/流程失败；2 = 用法/缺件。
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[3]
DEFAULT_TOOL = _REPO / ".dadao" / "cross-toolchain" / "bin"
SLOT = 8
SIG_SLOTS = 27
SENT_A = 0x0123456789ABCDEF
SENT_B = 0xFEDCBA9876543210
VERSION = 0x10000
PTW_VA = 0x10000


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SystemExit("check_m20cfx: cannot read %s: %s" % (path, exc))


def parse_scalars(path: Path) -> dict[str, int]:
    out: dict[str, int] = {}
    for line in read(path).splitlines():
        m = re.match(r"^scalar\s+(cfx_\w+)\s+(\d+)\b", line)
        if m:
            out[m.group(1)] = int(m.group(2))
    for need in ("cfx_uart", "cfx_time", "cfx_ptw"):
        if need not in out:
            raise SystemExit("check_m20cfx: %s missing from cfx-aliases" % need)
    return out


def parse_causes(path: Path) -> dict[str, int]:
    out: dict[str, int] = {}
    for line in read(path).splitlines():
        m = re.match(r"^\|\s*`1 << (\d+)`\s*\|\s*`([A-Z0-9_]+)`\s*\|", line)
        if m:
            out[m.group(2)] = 1 << int(m.group(1))
    for need in ("CFXREG", "ILLI", "PTWFAULT"):
        if need not in out:
            raise SystemExit("check_m20cfx: cause %s missing" % need)
    return out


def parse_details(path: Path) -> dict[str, int]:
    out: dict[str, int] = {}
    for line in read(path).splitlines():
        m = re.match(r"^\|\s*`bit(\d+)`\s*\|\s*`([A-Z0-9_]+)`\s*\|", line)
        if m:
            out[m.group(2)] = 1 << int(m.group(1))
    if "MISSDGP" not in out:
        raise SystemExit("check_m20cfx: detail MISSDGP missing")
    return out


def parse_time_freq(path: Path) -> int:
    m = re.search(r"cfx_time_freq\s*=\s*([0-9_]+)", read(path))
    if not m:
        raise SystemExit("check_m20cfx: cfx_time_freq not found")
    return int(m.group(1).replace("_", ""))


def parse_scratch_n(path: Path) -> int:
    # §3.8 table row: `| 7 | 6 | cfx scratch regs num | ... | 2 | HW | ...`
    for line in read(path).splitlines():
        if "scratch regs num" in line and line.startswith("| 7 | 6 |"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) > 4 and cells[4].isdigit():
                return int(cells[4])
    # fall back to contract-see wording "范围 2..16 ... 复位/缺省 2"
    m = re.search(r"scratch_regs_num.*?范围\s*\*\*2\.\.16\*\*.*?复位/缺省\s*\*\*2\*\*", read(path))
    if m:
        return 2
    raise SystemExit("check_m20cfx: scratch_regs_num default not found")


def parse_vast_sram_spaces(path: Path) -> set[str]:
    """`spec/Kaiwu §1.1`「Kaiwu-Vast」表的 SRAM 行：cfx 名集合。

    行形如 `| **time SRAM** | `0xfbff_...` | 8 KiB | 62 / `time` | 同上 |`；
    每行**就是**该 cfx `cg6` 的一个空间块（§3.7：本表每行必须与 cg6 某块一致），
    故空间块 0 的 `desc` = `exists|SRAM` = 0x3。Tiny 表的 `hmon SRAM` 行也命中，
    但本探针不读 hmon 的 cg6，不影响。
    """
    names: set[str] = set()
    for line in read(path).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or "SRAM" not in cells[0]:
            continue
        m = re.match(r"^\d+\s*/\s*`([a-z_]+)`$", cells[3])
        if m:
            names.add(m.group(1))
    return names


def parse_uart_events(path: Path) -> int:
    cgs = set()
    for line in read(path).splitlines():
        m = re.match(r"^(?:reg|array)\s+cfx_uart_uart(\d+)_regs\s+61\s+(\d+)\s+", line)
        if m:
            cgs.add(int(m.group(2)))
    if not cgs:
        raise SystemExit("check_m20cfx: cfx_uart_uartNN_regs rows not found")
    mask = 0
    for cg in cgs:
        mask |= 1 << cg
    return mask


def expected(repo: Path) -> list[int]:
    have = repo / ".tao" / "contracts" / "contract-see.md"
    ids = parse_scalars(repo / "contracts" / "cfx-aliases.txt")
    causes = parse_causes(have)
    details = parse_details(have)
    freq = parse_time_freq(have)
    scratch_n = parse_scratch_n(repo / "spec" / "DADAO-12-SEE-主管系统运行环境.md")
    uart_mask = parse_uart_events(repo / "contracts" / "cfx-aliases.txt")
    # `cfx_time` 在 Kaiwu-Vast 有 8 KiB SRAM（§1.1）⇒ `cg6` 空间块 0 =
    # `exists|SRAM`；块 1 未实现 = 0。按 spec 派生，不按 RTL 实测抄（ISS-m20-056）。
    sram = parse_vast_sram_spaces(repo / "spec" / "Kaiwu-测试机运行环境.md")
    time_space0 = 0x3 if "time" in sram else 0
    return [
        freq,                       # 0
        ids["cfx_time"],            # 1
        VERSION,                    # 2 (implementation constant)
        scratch_n,                  # 3
        SENT_A,                     # 4
        SENT_B,                     # 5
        time_space0,                # 6
        0,                          # 7
        0,                          # 8
        2,                          # 9
        0,                          # 10 (cg5 rc3 = escape ip, ADR-0065 D3)
        0b11,                       # 11 uart_exist (two instances)
        ids["cfx_uart"],            # 12
        SENT_A,                     # 13
        SENT_B,                     # 14
        uart_mask,                  # 15
        0,                          # 16
        0,                          # 17
        ids["cfx_ptw"],             # 18
        0,                          # 19
        0,                          # 20
        causes["CFXREG"],           # 21
        causes["CFXREG"],           # 22
        causes["ILLI"],             # 23
        causes["PTWFAULT"],         # 24
        PTW_VA,                     # 25
        details["MISSDGP"],         # 26
    ]


def build(elf: Path, tool: Path) -> None:
    src = _HERE.parent / "m20cfx.S"
    lds = _HERE.parent / "m20cfx.lds"
    obj = elf.with_suffix(".o")
    subprocess.run([str(tool / "llvm-mc"), "--triple=dadao-unknown-elf",
                    "-filetype=obj", str(src), "-o", str(obj)],
                   check=True, cwd=str(_REPO))
    subprocess.run([str(tool / "ld.lld"), "-z", "max-page-size=0x1000",
                    "-T", str(lds), str(obj), "-o", str(elf)],
                   check=True, cwd=str(_REPO))


def run_sim(sim: Path, elf: Path, work: Path, timeout: int) -> bytes:
    out = work / "semiout.bin"
    if out.exists():
        out.unlink()
    cmd = [str(sim), "+permissive", "+verbose", "+loadmem=" + str(elf),
           "+semiout=" + str(out), "+max-cycles=20000000"]
    proc = None
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout,
                              stdin=subprocess.DEVNULL, cwd=str(work))
        out_bytes = proc.stdout
    except subprocess.TimeoutExpired as exc:
        out_bytes = exc.output or b""
        print("check_m20cfx: FAIL (simulator timeout after %ss; see %s)"
              % (timeout, work / "sim.log"))
        raise SystemExit(1)
    finally:
        (work / "sim.log").write_bytes(out_bytes)
    if not out.exists():
        raise SystemExit("check_m20cfx: simulator produced no +semiout stream "
                         "(rc=%d); see %s" % (proc.returncode, work / "sim.log"))
    return out.read_bytes()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", help="simulator-chipyard.harness-WumingVastConfig")
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--signature-out", default=None)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--tool-dir", default=str(DEFAULT_TOOL))
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    want = expected(_REPO)
    if args.self_test:
        print("check_m20cfx: self-test expected =", [hex(v) for v in want])
        return 0
    if not args.sim:
        print("check_m20cfx: --sim is required", file=sys.stderr)
        return 2
    sim = Path(args.sim).resolve()
    tool = Path(args.tool_dir)
    for p in (sim, tool / "llvm-mc", tool / "ld.lld"):
        if not p.exists():
            print("check_m20cfx: missing %s" % p, file=sys.stderr)
            return 2
    work = Path(args.work_dir or (_REPO / ".work" / "cfx-m20cfx")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    elf = work / "m20cfx.elf"
    build(elf, tool)
    if args.signature_out:
        shutil.copyfile(elf, args.signature_out)

    raw = run_sim(sim, elf, work, args.timeout)
    return judge(want, raw)


def judge(want: list[int], raw: bytes) -> int:
    """逐槽比对并打印；返回 FAIL 数（`main` 与证据脚本共用，含长度断言）。"""
    got = list(struct.unpack(">" + "Q" * SIG_SLOTS, raw[: SIG_SLOTS * SLOT])) \
        if len(raw) >= SIG_SLOTS * SLOT else []
    names = [
        "time_freq", "time_cfx_id", "time_version", "time_scratch_n",
        "time_scratch_rc63", "time_scratch_rc62", "time_space0_desc",
        "time_space1_desc", "time_escape_mode_init", "time_escape_mode_rw",
        "time_escape_mask_init", "uart_exist", "uart_cfx_id",
        "uart_cg32_rc0_rw", "uart_cg33_rc63_rw", "uart_irq_mask",
        "uart_irq_pending", "uart_irq_ack", "ptw_cfx_id", "ptw_fault_detail_init",
        "ptw_enable_init", "cfxreg_reserved_rc", "cfxreg_scratch_oob",
        "illi_reserved_cfx", "ptw_cause", "ptw_info", "ptw_detail",
    ]
    failed = 0
    if len(raw) != SIG_SLOTS * SLOT:
        print("  [FAIL] stream length expected=%d actual=%d"
              % (SIG_SLOTS * SLOT, len(raw)))
        failed += 1
    for i, name in enumerate(names):
        w = want[i]
        g = got[i] if i < len(got) else None
        ok = g == w
        print("  [%s] %-24s expected=%#x actual=%s"
              % ("PASS" if ok else "FAIL", name, w,
                 ("%#x" % g) if g is not None else "missing"))
        if not ok:
            failed += 1
    if failed:
        print("check_m20cfx: FAIL (%d)" % failed)
        return 1
    print("check_m20cfx: PASS (%d slots)" % SIG_SLOTS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
