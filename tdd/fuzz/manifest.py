#!/usr/bin/env python3
"""种子 → 随机流镜像清单 / 哈希。

清单（JSON，schema = ``fuzz-manifest/1``）是「种子 → 可重放镜像」的唯一记录：

* ``layout``：槽位基址 / 槽数 / 数据区 / 结果缓冲（来自 `layout.py` 的派生值，
  不重复常量）；
* 每个例子：``index``、``exit_code``（= 例号哈希）、``words``（完整字流：
  prologue + 主体 + epilogue，按槽序）、``ids``（逐槽 opcode id，供 triage）、
  ``body_sha256`` / ``words_sha256``。

哈希口径：``sha256`` over ``"0x%08x\\n"`` 串接的字流（字节序无关，跨机稳定）。
生成物（清单 / `.S` / `.elf` / 日志）只落运行期证据目录；本文件只产数据。

``target`` 随 `layout.Layout` 进清单（``sim`` / ``board``）：两种形态共用同一
组地址（entry / signature / exit / 数据区），``verify`` 从 ``layout.load`` 的
派生值独立复核，防止「清单声称是 board，地址却已漂移」。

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
sys.path.insert(0, str(Path(__file__).resolve().parents[2]
                       / "tdd" / "tools" / "lib"))

import gen  # noqa: E402
import layout  # noqa: E402
import machine_profile  # noqa: E402
import rules  # noqa: E402

SCHEMA = "fuzz-manifest/1"
TRAP_SCHEMA = "fuzz-trap-manifest/1"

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


# ---------------------------------------------------------------------------
# board 主体：只用 prologue 显式初始化的寄存器
# ---------------------------------------------------------------------------
# 板上没有「把入口寄存器态种进 guest」的通道（TSI 只写内存），而仿真腿用
# QEMU 观测的入口态给 IDL 起跑。主体若读到未初始化的寄存器，结果就依赖上电
# 残留/上一例 re-arm 清零点 ⇒ 板上与 QEMU 不可比、repeat 也不确定。
# board 的 prologue 因此把 rd1–63/rb1–63/rf1–62 置为下标、rf0/rf63 清零；主体仍排除
# `rd2ra`/`ra2rd`（RAS 需要 call/ret 建链，prologue 不展开）。仿真目标不受此限。
BOARD_BODY_REGS = {"rd": frozenset(range(64)),
                   "rb": frozenset(range(1, 64)),
                   "rf": frozenset(range(64))}
# RAS 只能靠 call/ret 初始化（board prologue 不展开返回链），RA 组按入口态
# 残留 ⇒ 这两类主体槽在板上不可比。
BOARD_EXCLUDE_MNEMONICS = frozenset({"rd2ra", "ra2rd"})


def body_word_ok(catalog: rules.Catalog, op_id: str, word: int,
                 target: str) -> bool:
    """board 主体槽的寄存器面自检（仿真目标恒真，不改变既有流）。"""
    if target != layout.TARGET_BOARD:
        return True
    spec = catalog.ops[op_id]
    if spec.mnemonic.split(".")[0] in BOARD_EXCLUDE_MNEMONICS:
        return False
    for field in spec.fields:
        if not field.is_reg:
            continue
        if field.bank not in BOARD_BODY_REGS:
            return False
        value = (word >> field.lo) & ((1 << field.width) - 1)
        if value not in BOARD_BODY_REGS[field.bank]:
            return False
    return True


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
            word = int(rec["word"], 16)
            if rec["id"] in pool and body_word_ok(catalog, rec["id"], word,
                                                  lay.target):
                out.append(word)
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
    if lay.target not in layout.TARGETS:
        raise ValueError(f"未知 target {lay.target!r}（可选 {layout.TARGETS}）")
    examples = [example(catalog, lay, seed, index) for index in range(count)]
    return {
        "schema": SCHEMA,
        "profile": layout.PROFILE,
        "target": lay.target,
        "seed": seed,
        "count": count,
        "layout": {
            "entry": lay.entry,
            "image_window": lay.image_window,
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


# ---------------------------------------------------------------------------
# trap-mode：每例一个定向触发 + 随机填充
# ---------------------------------------------------------------------------
# 随机填充排除 `rd2ra`：它会写 RA 组（ra0 = RACNT/MRPTR），会破坏 RASUF 的
# 「空栈」前提；其余 SAFE_ROOTS 都不写 RA、不访存、无控制流/异常。
TRAP_FILLER_EXCLUDE = frozenset({"rd2ra_orri_ra"})
# 触发槽放在主体 2/5 处：前面有随机流，后面留更长随机尾流验证「异常后继续」。
TRAP_SLOT_DENOM = 5


def trap_filler_pool(catalog: rules.Catalog) -> tuple[str, ...]:
    return tuple(op for op in safe_pool(catalog)
                 if op not in TRAP_FILLER_EXCLUDE)


def _trap_seed(seed: int, index: int, kind: str, round_no: int) -> int:
    return int(hashlib.sha256(
        f"trap:{seed}:{index}:{kind}:{round_no}".encode()).hexdigest()[:16], 16)


def trap_filler_words(catalog: rules.Catalog, lay: layout.Layout, seed: int,
                      index: int, kind: str) -> list[int]:
    pool = set(trap_filler_pool(catalog))
    if not pool:
        raise RuntimeError("trap 填充池为空（SAFE_ROOTS 与 opcodes.yaml 不匹配）")
    out: list[int] = []
    for round_no in range(64):
        if len(out) >= lay.body_slots:
            break
        want = lay.body_slots - len(out)
        records = gen.generate(catalog, _trap_seed(seed, index, kind, round_no),
                               want * 4)
        for rec in records:
            if rec["id"] in pool:
                out.append(int(rec["word"], 16))
                if len(out) == lay.body_slots:
                    break
    if len(out) != lay.body_slots:
        raise RuntimeError(
            f"seed={seed} index={index} kind={kind}: "
            f"只采到 {len(out)}/{lay.body_slots} 个填充槽")
    return out


def trap_body(catalog: rules.Catalog, lay: layout.Layout, seed: int,
              index: int, kind: str) -> tuple[list[int], int]:
    """主体槽（随机填充 + 触发序列）；返回 (words, 触发槽的主体下标)。"""
    body = trap_filler_words(catalog, lay, seed, index, kind)
    t_index = lay.body_slots * 2 // TRAP_SLOT_DENOM
    trigger_global = lay.body_slot_base + t_index
    sequence = gen.trap_trigger_sequence(
        catalog, lay, kind, trigger_global,
        machine_profile.HMON_DATA_BASE,
        machine_profile.HMON_FRAME["RETURN"])
    start = t_index - len(sequence) + 1
    if start < 0:
        raise RuntimeError(f"触发序列 {len(sequence)} 字放不进主体槽 {t_index}")
    body[start:t_index + 1] = sequence
    return body, t_index


def trap_example(catalog: rules.Catalog, lay: layout.Layout, seed: int,
                 index: int, kind: str) -> dict:
    body, t_index = trap_body(catalog, lay, seed, index, kind)
    code = exit_code(seed, index)
    words = layout.program_words(catalog, lay, body, code)
    ids = [catalog.decode(word) for word in words]
    return {
        "index": index,
        "kind": kind,
        "exit_code": code,
        "body_slots": lay.body_slots,
        "body_offset": lay.body_slot_base,
        "trigger_slot": lay.body_slot_base + t_index,
        "trigger_addr": lay.slot_addr(lay.body_slot_base + t_index),
        "words": words,
        "ids": ids,
        "body_sha256": hash_words(body),
        "words_sha256": hash_words(words),
    }


def build_trap(catalog: rules.Catalog, lay: layout.Layout, seed: int,
               per_kind: int, kinds=gen.TRAP_KINDS) -> dict:
    """每类 `per_kind` 例（例号顺序 = kinds 分块）；返回 trap 清单。"""
    kinds = tuple(kinds)
    if per_kind <= 0:
        raise ValueError("per_kind 必须为正")
    unknown = [k for k in kinds if k not in gen.TRAP_KINDS]
    if unknown:
        raise ValueError(f"未知 trap kind: {unknown}")
    if not kinds:
        raise ValueError("kinds 不能为空")
    examples = []
    index = 0
    for kind in kinds:
        for _ in range(per_kind):
            examples.append(trap_example(catalog, lay, seed, index, kind))
            index += 1
    return {
        "schema": TRAP_SCHEMA,
        "profile": layout.PROFILE,
        "seed": seed,
        "per_kind": per_kind,
        "kinds": list(kinds),
        "count": len(examples),
        "layout": {
            "entry": lay.entry,
            "prologue_slots": lay.prologue_slots,
            "body_slots": lay.body_slots,
            "body_base": lay.body_base,
            "slot_count": lay.slot_count,
            "epilogue_base": lay.epilogue_base,
            "result_base": lay.result_base,
            "result_size": lay.result_size,
            "exit_block": lay.exit_block,
        },
        "examples": examples,
    }


def _trap_trigger_ok(catalog: rules.Catalog, kind: str, ids: list,
                     words: list, slot: int) -> str | None:
    """触发槽的静态核对（按 kind 校验编码形态）；返回问题或 None。"""
    expect = {
        "ILLI": "swym_oiii_imm",
        "MALIGN": "ld.o_rrii_rd",
        "IALIGN": "jump_rrii_rb",
        "UNDI": None,
        "RASOF": "call_iiii_ra",
        "RASUF": "ret_riii_ra",
    }[kind]
    op_id, word = ids[slot], int(words[slot])
    if op_id != expect:
        return f"触发槽解码 {op_id!r} != {expect!r}"
    if kind == "UNDI" and word != 0:
        return f"UNDI 触发字 0x{word:08x} != 0"
    if kind == "ILLI" and not ((word >> 12) & 0x3F):
        return "ILLI 触发字 immu18[17:12] 为 0（不是 SBZ 违规）"
    if kind == "IALIGN":
        prev = slot - 1
        if prev < 0 or ids[prev] != "set.zw_rwii_rd":
            return "IALIGN 触发槽前一字不是 set.zw（偏移装载）"
        offset = int(words[prev]) & 0xFFFF
        if offset != gen.IALIGN_OFFSET:
            return f"IALIGN 偏移 {offset} != IALIGN_OFFSET {gen.IALIGN_OFFSET}"
    return None


def verify_trap(manifest: dict, catalog: rules.Catalog) -> list[str]:
    """trap 清单自检：哈希/槽序/解码闭环/触发槽形态；返回问题列表。"""
    problems: list[str] = []
    if manifest.get("schema") != TRAP_SCHEMA:
        problems.append(f"schema={manifest.get('schema')!r} != {TRAP_SCHEMA!r}")
    les = manifest.get("layout", {})
    prologue = les.get("prologue_slots")
    body_slots = les.get("body_slots")
    entry = les.get("entry")
    if not all(isinstance(v, int) for v in (prologue, body_slots, entry)):
        return problems + ["layout 字段缺失"]
    seed = manifest.get("seed")
    if not isinstance(seed, int):
        problems.append("seed 缺失")
    kinds = manifest.get("kinds") or []
    for ex in manifest.get("examples", []):
        tag = f"index={ex.get('index')}"
        kind = ex.get("kind")
        if kind not in gen.TRAP_KINDS or kind not in kinds:
            problems.append(f"{tag}: kind={kind!r} 不在清单 kinds")
            continue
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
        undecoded = [slot for slot, op in enumerate(ids) if op is None]
        if kind == "UNDI":
            if undecoded != [int(ex.get("trigger_slot", -1))]:
                problems.append(f"{tag}: UNDI 只允许触发槽不可解码，实际 {undecoded}")
        elif undecoded:
            problems.append(f"{tag}: 非 UNDI 例存在不可解码槽 {undecoded}")
        for slot, word in enumerate(words):
            if not 0 <= int(word) <= 0xFFFF_FFFF:
                problems.append(f"{tag}: slot {slot} 超过 32 位")
                break
            if catalog.decode(int(word)) != ids[slot]:
                problems.append(f"{tag}: slot {slot} 解码不符")
                break
        slot = int(ex.get("trigger_slot", -1))
        if not prologue <= slot < prologue + body_slots:
            problems.append(f"{tag}: trigger_slot {slot} 不在主体")
            continue
        issue = _trap_trigger_ok(catalog, kind, ids, words, slot)
        if issue:
            problems.append(f"{tag}: {issue}")
    return problems


def _verify_layout(manifest: dict, catalog: rules.Catalog,
                   problems: list[str]) -> None:
    """目标相关的地址/窗口复核（从 `layout.load` 独立派生，不复用清单值）。"""
    les = manifest.get("layout", {})
    target = manifest.get("target", layout.TARGET_SIM)
    if target not in layout.TARGETS:
        problems.append(f"target={target!r} 不在 {layout.TARGETS}")
        return
    try:
        ref = layout.load(catalog=catalog, target=target)
    except layout.LayoutError as exc:
        problems.append(f"layout 自检失败: {exc}")
        return
    for key, attr in (("entry", "entry"), ("result_base", "result_base"),
                      ("exit_block", "exit_block"), ("body_base", "body_base"),
                      ("data_base", "data_base"), ("data_end", "data_end"),
                      ("data_size", "data_size"),
                      ("image_window", "image_window")):
        got = les.get(key)
        if got is None:
            continue
        if got != getattr(ref, attr):
            problems.append(f"layout.{key}={got:#x} != 派生值 "
                            f"0x{getattr(ref, attr):x}")
    body_start = les.get("prologue_slots")
    body_slots = les.get("body_slots")
    for ex in manifest.get("examples", []):
        span = 4 * len(ex.get("words") or [])
        if span > ref.image_window:
            problems.append(f"index={ex.get('index')}: 镜像 {span} B 超过 "
                            f"image_window 0x{ref.image_window:x}")
        if (target == layout.TARGET_BOARD and isinstance(body_start, int)
                and isinstance(body_slots, int)):
            ids = ex.get("ids") or []
            words = ex.get("words") or []
            for slot in range(body_start, body_start + body_slots):
                if slot >= len(ids) or slot >= len(words):
                    continue
                if ids[slot] is None:
                    continue          # 非法编码由逐槽 decode 检查报告
                if not body_word_ok(catalog, ids[slot], int(words[slot]),
                                    target):
                    problems.append(f"index={ex.get('index')}: slot {slot} "
                                    f"的寄存器面不是 board 可确定的 {ids[slot]}")
                    break


def verify(manifest: dict, catalog: rules.Catalog) -> list[str]:
    """清单自检：哈希/槽序/解码闭环/地址窗口；返回问题列表（空 = 通过）。"""
    problems: list[str] = []
    if manifest.get("schema") != SCHEMA:
        problems.append(f"schema={manifest.get('schema')!r} != {SCHEMA!r}")
    les = manifest.get("layout", {})
    prologue = les.get("prologue_slots")
    body_slots = les.get("body_slots")
    entry = les.get("entry")
    if not all(isinstance(v, int) for v in (prologue, body_slots, entry)):
        return problems + ["layout 字段缺失"]
    _verify_layout(manifest, catalog, problems)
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
    ap.add_argument("--target", choices=layout.TARGETS, default=layout.TARGET_SIM)
    args = ap.parse_args(argv)
    cat = rules.load()
    lay = layout.load(catalog=cat, target=args.target)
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
