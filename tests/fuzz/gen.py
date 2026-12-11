#!/usr/bin/env python3
"""DADAO 随机指令流生成器的**最小骨架**（`m21-testcases-008`）。

本阶段只产出「32 位指令字 + 每字 id + 字段取值」，**不含布局/数据区/异常流**
（这些在后续任务：固定槽位布局、trap-mode）。所有合法性来自 `rules.py`
（现场派生自 `contracts/opcodes.yaml`），本文件不另建编码表。

用法：
    python3 tests/fuzz/gen.py --seed 42 --count 1000
    python3 tests/fuzz/gen.py --seed 7 --count 20 --rule encode_onehot
    python3 tests/fuzz/gen.py --seed 7 --count 5 --format text

输出（默认 JSONL，一行一条，按生成顺序）：

    {"fields": {...}, "id": "add.uo_rrrr_rd", "seq": 1, "word": "0x50..."}

同一 `--seed` + `--count` + `--rule` 的输出逐字节稳定；生成后立即用
`contracts/opcodes.yaml` 反查 id，反查不一致即抛错（禁止第二张编码表）。
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import layout  # noqa: E402
import rules  # noqa: E402

# ---------------------------------------------------------------------------
# trap-mode：六类异常的**定向触发**（调研 §4.3；本文件只产指令字/触发序列）
#
# 触发条件（每条都按 `contracts/legality_rules.yaml` 的语义，期望值来自
# `spec/SimRISC-*` + `spec/DADAO-12 §3.6`，不是从某个实现反推）：
#
#   ILLI   `swym` 的 SBZ 段 `immu18[17:12]` 非零（`encode_sbz`）。
#   MALIGN `ld.o`（8 B）的地址只 4 B 对齐（错位 4）。
#   IALIGN `jump` 到「本指令 + 2」的未对齐 IP（取指前检测）。
#   UNDI   保留编码 `0x00000000`（QFC 空白单元格）。
#   RASOF  RACNT=63、MRPTR=0 时执行 `call`（RegRAS 满且无 MemRAS）。
#   RASUF  RACNT=0、MRPTR=0 时执行 `ret`（RegRAS 空且无 MemRAS）。
#
# 异常后继续：handler 从 hmon 数据页 `+RETURN` 取返回点 escape，故每个触发
# 前先把 `+RETURN` 写成**触发槽的下一个槽地址**；handler 返回后随机流继续。
# 触发序列的**最后一个字**即触发指令槽。
# ---------------------------------------------------------------------------
TRAP_KINDS = ("ILLI", "MALIGN", "IALIGN", "UNDI", "RASOF", "RASUF")

# 同步 cause one-hot（`spec/DADAO-12 §3.6`：cfx0–cfx3 的异常原因位）。
TRAP_CAUSE = {
    "ILLI": 1 << 8,
    "UNDI": 1 << 9,
    "RASOF": 1 << 10,
    "RASUF": 1 << 11,
    "MALIGN": 1 << 12,
    "IALIGN": 1 << 13,
}

# IALIGN 的跳转偏移：2 = 跳到 `pc+2`（未对齐，触发）；证据脚本把它注入改成 4
# （跳到下一槽，对齐 ⇒ 不触发）来证明覆盖断言能失败。
IALIGN_OFFSET = 2

# 触发序列内部使用的临时寄存器；装载序列紧贴触发指令，随机填充不会插到中间。
_RET_BASE_RB = 60       # hmon 数据页基址
_RET_VALUE_RD = 59      # 返回地址
_SCRATCH_RD = 58        # 跳转偏移/64 位常量
_MALIGN_RB = 57         # 错位访存基址


def trap_cause_kind(cause: str | int) -> str | None:
    """异常对象 `cause` → 六类之一（低 16 位 one-hot；多位/未知 ⇒ None）。"""
    bits = int(cause, 16) if isinstance(cause, str) else int(cause)
    hits = [kind for kind, bit in TRAP_CAUSE.items() if (bits & 0xFFFF) & bit]
    return hits[0] if len(hits) == 1 else None


def trap_trigger_sequence(catalog: rules.Catalog, lay, kind: str,
                          trigger_slot: int, hmon_data_base: int,
                          return_offset: int) -> list[int]:
    """返回触发序列；最后一项是触发指令（位于 `trigger_slot`）。

    `lay` 提供绝对槽地址；`hmon_data_base`/`return_offset` 由调用方从
    `tools/testcases/lib/machine_profile.py`（唯一常量源）传入。
    """
    if kind not in TRAP_CAUSE:
        raise SystemExit(f"unknown trap kind {kind!r}; known: {TRAP_KINDS}")
    next_slot = trigger_slot + 1
    if not 0 <= trigger_slot < next_slot < lay.slot_count:
        raise layout.LayoutError(
            f"trap slot {trigger_slot} (next {next_slot}) 越界 0..{lay.slot_count - 1}")

    # 返回点 = 触发槽的下一个槽（异常精确、触发指令未完成 ⇒ 跳过它继续）。
    words = layout.imm64(catalog, "rb", _RET_BASE_RB, hmon_data_base)
    words += layout.imm64(catalog, "rd", _RET_VALUE_RD, lay.slot_addr(next_slot))
    words.append(layout.store(catalog, "rd", _RET_VALUE_RD, _RET_BASE_RB,
                              return_offset))

    if kind == "ILLI":
        # encode_sbz：swym 的 immu18[17:12] 非零 ⇒ ILLI（仍译码为 swym）。
        words.append(catalog.encode("swym_oiii_imm", {"immu18": 1 << 12}))
    elif kind == "MALIGN":
        # ld.o 要求 8 B 对齐；result_base 8 B 对齐 ⇒ +4 必错位。
        words += layout.imm64(catalog, "rb", _MALIGN_RB, lay.result_base + 4)
        words.append(catalog.encode(
            "ld.o_rrii_rd", {"rdha": _SCRATCH_RD, "rbhb": _MALIGN_RB, "imms12": 0}))
    elif kind == "IALIGN":
        # jump [rb0(=本指令 IP), rd=2] ⇒ 目标 pc+2（IALIGN 在取指前检测）。
        words.append(catalog.encode(
            "set.zw_rwii_rd", {"rdha": _SCRATCH_RD, "wpN": 0,
                               "immu16": IALIGN_OFFSET}))
        words.append(catalog.encode(
            "jump_rrii_rb", {"rbha": 0, "rdhb": _SCRATCH_RD, "imms12": 0}))
    elif kind == "UNDI":
        # QFC 空白单元格：全零字没有任何 operation 编码。
        words.append(0x0000_0000)
    elif kind == "RASOF":
        # ra0 = {RACNT=63, MRPTR=0}，随后 call ⇒ C3b ①（MRPTR==0）RASOF。
        words += layout.imm64(catalog, "rd", _SCRATCH_RD, 63 << 48)
        words.append(catalog.encode(
            "rd2ra_orri_ra", {"rahb": 0, "rdhc": _SCRATCH_RD, "immu6": 1}))
        words.append(catalog.encode("call_iiii_ra", {"imms24": 1}))
    elif kind == "RASUF":
        # ra0 = 0（空栈、无 MemRAS），随后 ret ⇒ D4a（MRPTR==0）RASUF。
        words.append(catalog.encode(
            "set.zw_rwii_rd", {"rdha": _SCRATCH_RD, "wpN": 0, "immu16": 0}))
        words.append(catalog.encode(
            "rd2ra_orri_ra", {"rahb": 0, "rdhc": _SCRATCH_RD, "immu6": 1}))
        words.append(catalog.encode("ret_riii_ra", {"rdha": 0, "imms18": 0}))
    return words


def generate(catalog: rules.Catalog, seed: int, count: int,
             rule: str | None = None) -> list[dict]:
    """生成 `count` 条合法指令字；同参数输出稳定。"""
    if count < 0:
        raise ValueError("--count must be >= 0")
    if rule is not None and rule not in catalog.rules:
        raise SystemExit(f"unknown rule {rule!r}; known: {sorted(catalog.rules)}")
    pool = catalog.ops_for_rule(rule) if rule else tuple(catalog.ops)
    if not pool:
        raise SystemExit(f"rule {rule!r} has no instruction to generate")

    rng = random.Random(seed)
    out = []
    for seq in range(1, count + 1):
        op_id = rng.choice(pool)
        values = catalog.sample(rng, op_id)
        word = catalog.encode(op_id, values)
        decoded = catalog.decode(word)
        if decoded != op_id:
            raise RuntimeError(
                f"round-trip failed at seq={seq}: {op_id} -> 0x{word:08x} "
                f"-> {decoded}")
        out.append({
            "seq": seq,
            "id": op_id,
            "word": f"0x{word:08x}",
            "fields": dict(values),
        })
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--rule", default=None,
                        help="只从引用该 legality 规则的指令中抽（默认全表）")
    parser.add_argument("--format", choices=("jsonl", "text"), default="jsonl")
    args = parser.parse_args(argv)

    catalog = rules.load()
    records = generate(catalog, args.seed, args.count, args.rule)
    for rec in records:
        if args.format == "text":
            print(f"{rec['word']} {rec['id']}")
        else:
            print(json.dumps(rec, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
