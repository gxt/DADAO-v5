#!/usr/bin/env python3
"""种子 → 随机流镜像清单 / 哈希（`m21-testcases-009`）。

清单（JSON，schema = ``fuzz-manifest/1``）是「种子 → 可重放镜像」的唯一记录：

* ``layout``：槽位基址 / 槽数 / 数据区 / 结果缓冲（来自 `layout.py` 的派生值，
  不重复常量）；
* 每个例子：``index``、``exit_code``（= 例号哈希）、``words``（完整字流：
  prologue + 主体 + epilogue，按槽序）、``ids``（逐槽 opcode id，供 triage）、
  ``body_sha256`` / ``words_sha256``。

哈希口径：``sha256`` over ``"0x%08x\\n"`` 串接的字流（字节序无关，跨机稳定）。
生成物（清单 / `.S` / `.elf` / 日志）只落运行期证据目录；本文件只产数据。

主体生成**复用 `gen.py`**（同一 RNG 路径 + 编码闭环），只按 opcode 根过滤出
「无访存、无控制流、无异常」的 smoke 子集：本任务的验收是「布局可执行」，
不是「全指令族可执行」；访存/控制流/异常流由后续任务在**同一布局**上开启
（数据区与结果缓冲已按最终口径预留）。
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gen  # noqa: E402
import layout  # noqa: E402
import rules  # noqa: E402

SCHEMA = "fuzz-manifest/1"

# smoke 主体允许的 opcode 根：寄存器→寄存器运算/常量装载，无访存、无控制流、
# 无 trap/escape、排除 div/rem（除零语义）与 FP（cfx 状态依赖）。
SAFE_ROOTS = frozenset({
    "add", "sub", "and", "andn", "or", "xor", "xnor", "mul", "cmp",
    "clmul", "ctlz", "ctpop", "cttz", "ext", "rev", "rol", "shl", "shr",
    "cs", "set",
    "rd2rd", "rd2rb", "rd2rf", "rd2ra", "rb2rb", "rb2rd",
    "rf2rd", "rf2rf", "ra2rd",
})


def exit_code(seed: int, index: int) -> int:
    """例号哈希 → 退出码（1..255；同一 seed/index 恒定）。"""
    digest = hashlib.sha256(f"exit:{seed}:{index}".encode()).digest()
    return 1 + int.from_bytes(digest[:8], "big") % 255


def hash_words(words: list[int]) -> str:
    text = "".join("0x%08x\n" % (w & 0xFFFF_FFFF) for w in words)
    return hashlib.sha256(text.encode()).hexdigest()


def safe_pool(catalog: rules.Catalog) -> tuple[str, ...]:
    pool = tuple(op for op, spec in catalog.ops.items()
                 if spec.mnemonic.split(".")[0] in SAFE_ROOTS)
    if not pool:
        raise RuntimeError("smoke 主体池为空（SAFE_ROOTS 与 opcodes.yaml 不匹配）")
    return pool


def _round_seed(seed: int, index: int, round_no: int) -> int:
    return int(hashlib.sha256(
        f"body:{seed}:{index}:{round_no}".encode()).hexdigest()[:16], 16)


def body_words(catalog: rules.Catalog, lay: layout.Layout, seed: int,
               index: int) -> list[int]:
    """生成 `lay.body_slots` 个主体槽（复用 `gen.generate`，按 SAFE_ROOTS 过滤）。"""
    pool = set(safe_pool(catalog))
    out: list[int] = []
    for round_no in range(64):
        if len(out) >= lay.body_slots:
            break
        want = lay.body_slots - len(out)
        # 安全根占比 ≈ 43%，4× 留量；每轮独立派生种子，结果仍由 (seed,index) 唯一决定。
        records = gen.generate(catalog, _round_seed(seed, index, round_no),
                               want * 4)
        for rec in records:
            if rec["id"] in pool:
                out.append(int(rec["word"], 16))
                if len(out) == lay.body_slots:
                    break
    if len(out) != lay.body_slots:
        raise RuntimeError(
            f"seed={seed} index={index}: 只采到 {len(out)}/{lay.body_slots} 个安全槽")
    return out


def example(catalog: rules.Catalog, lay: layout.Layout, seed: int,
            index: int) -> dict:
    body = body_words(catalog, lay, seed, index)
    code = exit_code(seed, index)
    words = layout.program_words(catalog, lay, body, code)
    ids = [catalog.decode(word) for word in words]
    if any(op is None for op in ids):
        raise RuntimeError(f"seed={seed} index={index}: 字流中存在非法编码")
    return {
        "index": index,
        "exit_code": code,
        "body_slots": lay.body_slots,
        "body_offset": lay.body_slot_base,
        "words": words,
        "ids": ids,
        "body_sha256": hash_words(body),
        "words_sha256": hash_words(words),
    }


def build(catalog: rules.Catalog, lay: layout.Layout, seed: int,
          count: int) -> dict:
    if count <= 0:
        raise ValueError("count 必须为正")
    examples = [example(catalog, lay, seed, index) for index in range(count)]
    return {
        "schema": SCHEMA,
        "profile": layout.PROFILE,
        "seed": seed,
        "count": count,
        "layout": {
            "entry": lay.entry,
            "prologue_slots": lay.prologue_slots,
            "body_slots": lay.body_slots,
            "body_base": lay.body_base,
            "slot_count": lay.slot_count,
            "epilogue_base": lay.epilogue_base,
            "data_base": lay.data_base,
            "data_end": lay.data_end,
            "data_size": lay.data_size,
            "result_base": lay.result_base,
            "result_size": lay.result_size,
            "exit_block": lay.exit_block,
        },
        "examples": examples,
    }


def verify(manifest: dict, catalog: rules.Catalog) -> list[str]:
    """清单自检：哈希/槽序/解码闭环；返回问题列表（空 = 通过）。"""
    problems: list[str] = []
    if manifest.get("schema") != SCHEMA:
        problems.append(f"schema={manifest.get('schema')!r} != {SCHEMA!r}")
    les = manifest.get("layout", {})
    prologue = les.get("prologue_slots")
    body_slots = les.get("body_slots")
    entry = les.get("entry")
    if not all(isinstance(v, int) for v in (prologue, body_slots, entry)):
        return problems + ["layout 字段缺失"]
    seed = manifest.get("seed")
    if not isinstance(seed, int):
        problems.append("seed 缺失")
    for ex in manifest.get("examples", []):
        tag = f"index={ex.get('index')}"
        words = ex.get("words") or []
        ids = ex.get("ids") or []
        if len(words) != len(ids):
            problems.append(f"{tag}: words/ids 长度不等")
            continue
        if len(words) < prologue + body_slots:
            problems.append(f"{tag}: 字流短于 prologue+body")
            continue
        body = words[prologue:prologue + body_slots]
        if hash_words(body) != ex.get("body_sha256"):
            problems.append(f"{tag}: body 哈希不符")
        if hash_words(words) != ex.get("words_sha256"):
            problems.append(f"{tag}: words 哈希不符")
        if not 1 <= int(ex.get("exit_code", 0)) <= 0xFF:
            problems.append(f"{tag}: exit_code 越界")
        elif int(ex["exit_code"]) != exit_code(seed, int(ex["index"])):
            problems.append(f"{tag}: exit_code != 例号哈希")
        if int(ex.get("body_offset", -1)) != prologue:
            problems.append(f"{tag}: body_offset != prologue_slots")
        for slot, word in enumerate(words):
            if not 0 <= int(word) <= 0xFFFF_FFFF:
                problems.append(f"{tag}: slot {slot} 超过 32 位")
                break
            if catalog.decode(int(word)) != ids[slot]:
                problems.append(f"{tag}: slot {slot} 解码不符")
                break
    return problems


def write(manifest: dict, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")
    return path


def read(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--out", required=True, help="清单输出路径（运行期证据目录）")
    args = ap.parse_args(argv)
    cat = rules.load()
    lay = layout.load(catalog=cat)
    manifest = build(cat, lay, args.seed, args.count)
    problems = verify(manifest, cat)
    if problems:
        for p in problems:
            print("manifest: " + p, file=sys.stderr)
        return 1
    out = write(manifest, Path(args.out))
    codes = [ex["exit_code"] for ex in manifest["examples"]]
    print(f"manifest: {out}（{args.count} 例；exit codes={codes}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
