#!/usr/bin/env python3
"""check_ptw_regs — `tests/arch/ptw/ptw_regs.S` 的独立判据（`m16-chipyard-006`）。

探针把 23 个 8 字节实测值（13 个寄存器/路由检查点 + 4 个故障用例 ×
{cause_id, cause_info}，其中 2 个 PTW 故障另加 `cfx_ptw cg8 rc4`）写进结果缓冲。
本脚本**不保存期望常量**，而是现场从：

  * `.tao/contracts/contract-see.md` §6.1（cause 大类 `1 << N`）与 §6.1.1
    （`cfx_ptw cg8 rc4` 的 16 位 one-hot 细节表）解析位号；
  * `spec/DADAO-12 §4.5` 的同一张细节表（独立第二来源），

两侧逐位互校后，用它构造期望值（`AGENTS.md`「Independent oracle」）；PTW 故障的
同步 cause 恒为 `PTWFAULT`（`1<<15`），细节在 `cg8 rc4`；`ptw_enable = 0` 的记录
只置 `CFXMEM`。寄存器侧的期望值按 `spec/DADAO-12 §4.5` 的存储口径当场算
（PTBR 只存 `PPN[55:16]`、ASID 只存 `[15:0]`、addr_start 只存 `VA[41:0]`）。

判据：
  * 记录数 == 23、每条 8 字节；
  * 每条记录逐位等于期望（不做掩码）；
  * 结构：PTW 故障的 cause 恰为 `PTWFAULT`、细节恰一位、`cause_info` = VA；
    `ptw_enable = 0` 记录只置 `CFXMEM`；`[31:16]`/`[63:32]` 恒 0；
  * `cause_info` == 被访问的 VA。

用法：
  check_ptw_regs.py --stream <file> [--root <repo>]
  check_ptw_regs.py --self-test [--root <repo>]     # 合成坏流 ⇒ 每条断言都有可达 FAIL 路径
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

_REPO = pathlib.Path(__file__).resolve().parents[3]
if str(_REPO / "tests" / "shared") not in sys.path:
    sys.path.insert(0, str(_REPO / "tests" / "shared"))
import signature                      # noqa: E402  (签名流机制：单一实现)

# 探针的记录顺序（`ptw_regs.S`）：检查点 1..11 各 1 条，之后 4 个故障用例：
# PTW 故障各 3 条（cause_id、cause_info、cfx_ptw cg8 rc4 细节），非 PTW 各 2 条。
# 这里只记「哪一个语义」，值全部现场算。
REGISTER_CHECKS = ["enable reset", "enable write 1", "enable write 0",
                   "ptbr mask", "asid mask", "addr_start mask",
                   "addr_size roundtrip", "cg6 desc", "cg6 start",
                   "cg6 size", "cg6 attr",
                   "internal read enable=0", "internal read enable=1"]
# 故障用例：(名字, 是否 PTW 故障, `cfx_ptw cg8 rc4` 细节名, VA)
FAULT_CASES = [("data VA, enable=1", True, "MISSDGP", 0x1000),
               ("fetch VA, enable=1", True, "MISSIGP", 0x2000),
               ("data VA, enable=0", False, None, 0x1000),
               ("fetch VA, enable=0", False, None, 0x2000)]
N_RECORDS = len(REGISTER_CHECKS) + sum(3 if ptw else 2
                                       for _n, ptw, _s, _v in FAULT_CASES)
FIRST_FAULT = len(REGISTER_CHECKS)


# ---------------------------------------------------------------------------
# 合约 / ADR 现场解析（同名位号必须唯一，冲突即报错）
# ---------------------------------------------------------------------------
def _unique(pairs, what):
    table = {}
    for name, bit in pairs:
        if name in table and table[name] != bit:
            raise SystemExit("check_ptw_regs: %s has two bit numbers for %s (%d / %d)"
                             % (what, name, table[name], bit))
        table[name] = bit
    return table


def contract_table(root: pathlib.Path) -> dict:
    text = (root / ".tao/contracts/contract-see.md").read_text(encoding="utf-8")
    start = text.find("### §6.1.1")
    end = text.find("### §6.2")
    if start < 0 or end < 0:
        raise SystemExit("check_ptw_regs: contract-see §6.1.1 not found")
    sub_pairs = []
    for line in text[start:end].splitlines():
        m = re.match(r"^\|\s*`bit(\d+)`\s*\|\s*`([A-Z0-9_]+)`\s*\|", line)
        if m:
            sub_pairs.append((m.group(2), int(m.group(1))))
    sub = _unique(sub_pairs, "contract-see §6.1.1")
    # `| `1 << 1` | `CFXMEM` | ... |` 行（§6.1 的 cause 表）
    class_pairs = []
    for line in text.splitlines():
        m = re.match(r"^\|\s*`1 << (\d+)`\s*\|\s*`([A-Z0-9_]+)`", line)
        if m:
            class_pairs.append((m.group(2), int(m.group(1))))
    return {"sub": sub, "class": _unique(class_pairs, "contract-see §6.1")}


def spec_table(root: pathlib.Path) -> dict:
    """`spec/DADAO-12 §4.5` 的 `cfx_ptw cg8 rc4` 细节表（独立第二来源）。"""
    text = (root / "spec/DADAO-12-SEE-主管系统运行环境.md").read_text(
        encoding="utf-8")
    start = text.find("### 4.5 cfx_ptw")
    end = text.find("### 4.6")
    if start < 0 or end < 0:
        raise SystemExit("check_ptw_regs: spec §4.5 not found")
    pairs = [(m.group(2), int(m.group(1))) for m in re.finditer(
        r"^\|\s*bit(\d+)\s*\|\s*([A-Z0-9_]+)\s*\|", text[start:end], re.M)]
    return _unique(pairs, "spec §4.5")


def bit_table(root: pathlib.Path) -> dict:
    c = contract_table(root)
    s = spec_table(root)
    problems = []
    names = ("MISSIGP", "MISSISP", "MISSIGPF", "MISSISPF",
             "MISSDGP", "MISSDSP", "MISSDGPF", "MISSDSPF",
             "NUPERM", "NJPERM", "NSPERM", "NHPERM", "NRPERM", "NWPERM",
             "NXPERM", "PTWACCERR")
    for name in names:
        if name not in c["sub"]:
            problems.append("contract-see §6.1.1 missing %s" % name)
            continue
        if name not in s:
            problems.append("spec §4.5 missing %s" % name)
        elif s[name] != c["sub"][name]:
            problems.append("%s: contract bit%d != spec bit%d"
                            % (name, c["sub"][name], s[name]))
    if set(c["sub"].values()) != set(range(16)):
        problems.append("cg8 rc4 detail bits are not exactly 0..15: %r"
                        % sorted(c["sub"].values()))
    # 0.8.1: PTW detail moved to cg8 rc4; the old cause-id bitmap names are gone.
    for name in ("DGPTRAP", "IGPTRAP", "ISPTRAP", "IGPFTRAP", "ISPFTRAP",
                 "DSPTRAP", "DGPFTRAP", "DSPFTRAP", "ADWBFAIL",
                 "NCFXPERM", "NONPTW"):
        if name in c["sub"] or name in s:
            problems.append("old cause-bit name %s still present" % name)
    for name in ("CFXMEM", "CFXPERM", "PTWFAULT"):
        if name not in c["class"]:
            problems.append("contract-see §6.1 missing the %s class row" % name)
    if problems:
        raise SystemExit("check_ptw_regs: bit table cross-check failed: " + "; ".join(problems))
    return c


# ---------------------------------------------------------------------------
# 期望值（`DADAO-12 §4.5` 的存储口径 + 合约位号）
# ---------------------------------------------------------------------------
def ptw_space() -> tuple:
    """`cfx_ptw` 的 cg6 块 0：`machine.yaml` 的 ptw SRAM + §3.7 位号。"""
    import yaml

    doc = yaml.safe_load((_REPO / "contracts" / "machine.yaml").read_text(
        encoding="utf-8"))
    sram = doc["profiles"]["vast"]["cfx_sram"]
    entry = sram["blocks"]["ptw"]
    spec = (_REPO / "spec" / "DADAO-12-SEE-主管系统运行环境.md").read_text(
        encoding="utf-8")
    start = spec.find("### 3.7 cg6")
    end = spec.find("## 4.", start)
    bits = {name: int(n) for n, name in
            re.findall(r"bit(\d) = ([A-Za-z]+)", spec[start:end])}
    desc = (1 << bits["exists"]) | (1 << bits["SRAM"])
    attr = 0
    for name in str(entry.get("attr", "")).split("|"):
        name = name.strip()
        if name in ("R", "W", "X"):
            attr |= 1 << bits[name]
    return desc, int(sram["offset"]), int(entry["size"]), attr


def expected_records(table: dict) -> list:
    cfxmem = 1 << table["class"]["CFXMEM"]
    ptwfault = 1 << table["class"]["PTWFAULT"]
    recs = [0,                          # 1 enable reset (TLB-03)
            1,                          # 2 write 1 -> read 1
            0,                          # 3 write 0 -> read 0
            ((1 << 40) - 1) << 16,      # 4 PTBR keeps PPN[55:16] only
            (1 << 16) - 1,              # 5 ASID keeps [15:0]
            (1 << 42) - 1,              # 6 addr_start keeps VA[41:0]
            0x123456789ABCDEF0,         # 7 addr_size 64-bit round trip
            ptw_space()[0], ptw_space()[1],  # 8/9 cfx_ptw cg6 block 0 desc/start
            ptw_space()[2], ptw_space()[3],  # 10/11 cfx_ptw cg6 block 0 size/attr
            0x55, 0x55]                 # 10/11 internal marker, enable 0 / 1
    for _name, ptw, detail, va in FAULT_CASES:
        recs += [ptwfault if ptw else cfxmem, va]
        if ptw:
            recs.append(1 << table["sub"][detail])
    if len(recs) != N_RECORDS:
        raise SystemExit("check_ptw_regs: expected %d records, built %d"
                         % (N_RECORDS, len(recs)))
    return recs


# ---------------------------------------------------------------------------
# 判据
# ---------------------------------------------------------------------------
def parse_stream(path: pathlib.Path, count: int) -> list:
    """解析签名流：机制只有 `tests/shared/signature.py` 一份。

    长度不符（短流/长流/非 8 字节整记录）⇒ `None`，由 `check()` 的条数
    断言报 FAIL（不静默按「能读多少读多少」放过）。
    """
    try:
        return signature.parse(path.read_bytes(), count, sentinel=False)
    except signature.SignatureError:
        return None


def check(recs, expected: list, table: dict) -> list:
    if recs is None:
        return ["stream is not a whole number of 8-byte records"]
    fails = []
    if len(recs) != len(expected):
        fails.append("record count %d != %d" % (len(recs), len(expected)))
    for i, (got, want) in enumerate(zip(recs, expected)):
        if got != want:
            fails.append("record %d: got 0x%016x want 0x%016x" % (i, got, want))
    cfxmem = 1 << table["class"]["CFXMEM"]
    ptwfault = 1 << table["class"]["PTWFAULT"]
    # `[31:16]` and `[63:32]` are reserved and always 0.
    idx = FIRST_FAULT
    for _name, ptw, detail, va in FAULT_CASES:
        if idx + 1 >= len(recs):
            break
        base = idx
        cid, info = recs[idx], recs[idx + 1]
        if (cid >> 16) & 0xFFFF:
            fails.append("record %d: [31:16] reserved must be 0 (got 0x%04x)"
                         % (idx, (cid >> 16) & 0xFFFF))
        if cid >> 32:
            fails.append("record %d: [63:32] reserved must be 0 (got 0x%08x)"
                         % (idx, cid >> 32))
        if ptw:
            if cid != ptwfault:
                fails.append("record %d: cause 0x%x != PTWFAULT" % (idx, cid))
            if idx + 2 < len(recs):
                det = recs[idx + 2]
                if det != (1 << table["sub"][detail]):
                    fails.append("record %d: detail 0x%x != %s one-hot"
                                 % (idx + 2, det, detail))
                if det >> 16:
                    fails.append("record %d: cg8 rc4 [63:16] must be 0" % (idx + 2))
            idx += 3
        else:
            if cid != cfxmem:
                fails.append("record %d: cause 0x%x != CFXMEM" % (idx, cid))
            idx += 2
        if info != va:
            fails.append("record %d: cause_info 0x%x != VA 0x%x"
                         % (base + 1, info, va))
    return fails


# ---------------------------------------------------------------------------
# 自检：合成坏流 ⇒ 每条断言都能 FAIL
# ---------------------------------------------------------------------------
def selftest(table: dict) -> int:
    expected = expected_records(table)
    fails = 0

    def report(name, recs):
        nonlocal fails
        got = check(recs, expected, table)
        if got:
            print("  [PASS] %-34s rejected (%s)" % (name, got[0]))
            return
        print("  [FAIL] %-34s accepted" % name)
        fails += 1

    if check(list(expected), expected, table):
        print("  [FAIL] control stream rejected: %s"
              % "; ".join(check(list(expected), expected, table)))
        fails += 1
    else:
        print("  [PASS] control stream accepted (23 records)")

    # 故障记录布局：11 base；data PTW 11/12/13、fetch PTW 14/15/16、
    # data(enable=0) 17/18、fetch(enable=0) 19/20。
    i_ptw_cause = FIRST_FAULT       # data PTW cause_id
    i_ptw_info = FIRST_FAULT + 1    # data PTW cause_info
    i_ptw_detail = FIRST_FAULT + 2  # data PTW cg8 rc4
    i_fetch_cause = FIRST_FAULT + 3
    i_off_cause = FIRST_FAULT + 6

    m = list(expected); m[i_ptw_detail] = 0
    report("detail bit cleared", m)
    m = list(expected); m[i_ptw_detail] = 1 << 15   # PTWACCERR, not MISSDGP
    report("wrong detail bit", m)
    m = list(expected); m[i_ptw_cause] = 1 << table["class"]["CFXMEM"]
    report("PTW cause replaced by CFXMEM", m)
    m = list(expected); m[i_ptw_info] = 0x7F1C0000
    report("cause_info is not the address", m)
    m = list(expected); m[i_fetch_cause] |= 1 << 20
    report("reserved [31:16] bit set", m)
    m = list(expected); m[i_off_cause] = 1 << table["class"]["PTWFAULT"]
    report("enable=0 marked PTWFAULT", m)
    m = list(expected); m[4] = 0xFFFFFFFFFFFFFFFF
    report("ASID mask not applied", m)
    m = list(expected); m[6] = 0x0
    report("addr_size not stored", m)
    report("record truncated", expected[:-1])
    report("extra record", expected + [0])
    report("stream not 8-byte aligned", None)

    if (table["sub"]["PTWACCERR"] == 15 and table["sub"]["MISSDGP"] == 4
            and table["sub"]["MISSIGP"] == 0
            and table["sub"]["NUPERM"] == 8
            and table["class"]["CFXMEM"] == 1
            and table["class"]["PTWFAULT"] == 15):
        print("  [PASS] bit table parsed live (PTWFAULT=1<<15, MISSIGP=0, "
              "MISSDGP=4, NUPERM=8, PTWACCERR=15) + spec §4.5 cross-check")
    else:
        print("  [FAIL] parsed bit table != the contract's values")
        fails += 1
    return 1 if fails else 0


# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stream", help="result-buffer dump from the ptw_regs probe")
    ap.add_argument("--root", default=None,
                    help="repository root (default: three levels up from this file)")
    ap.add_argument("--self-test", action="store_true",
                    help="synthetic mutant streams must be rejected")
    args = ap.parse_args()
    root = pathlib.Path(args.root) if args.root else pathlib.Path(__file__).resolve().parents[3]

    table = bit_table(root)
    if args.self_test:
        print("check_ptw_regs: self-test")
        return selftest(table)
    if not args.stream:
        ap.error("--stream or --self-test is required")

    expected = expected_records(table)
    recs = parse_stream(pathlib.Path(args.stream), len(expected))
    fails = check(recs, expected, table)
    print("check_ptw_regs: records=%s expected=%d"
          % ("?" if recs is None else len(recs), len(expected)))
    for f in fails:
        print("  [FAIL] %s" % f)
    if fails:
        return 1
    print("check_ptw_regs: PASS (register face + address routing, %d records)" % len(recs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
