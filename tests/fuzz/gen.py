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

import rules  # noqa: E402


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
