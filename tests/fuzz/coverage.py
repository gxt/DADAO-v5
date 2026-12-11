#!/usr/bin/env python3
"""覆盖/收敛报表（`m21-testcases-013`；调研 §7.1 的「先报表、后门控」）。

本文件**只报表、不设阈值**：把一次批跑（`run.py`/`trap.py` 的运行期目录）
的 trace 与清单投影成三张表，缺哪条就列哪条，供后续任务据缺口清单决定门控：

* 每个 op（`contracts/opcodes.yaml` 的全部 id；条数现场派生、不写死）的执行次数
  （总数 + 主体槽内次数；生成次数另列，用于区分「没生成」与「生成了没执行」）；
* 每条 legality 规则（`contracts/legality_rules.yaml` 的全部规则）的触发次数：
  ``constructed`` = 执行到引用该规则的指令（生成侧 `construct` 口径），
  ``runtime`` = 现场触发的异常按「被违反的规则」归因（trap-mode 的异常类）；
* 收缩后长度直方图：优先用批跑报表里的 `shrink` 产物（`final` 槽数），
  没有收缩产物时退化为清单里的主体长度，并显式标注 ``source``。

计数全部**现场派生**：op/规则宇宙来自契约（`rules.load()`），执行次数来自
trace 的 `id`，异常归因先按指令字反查 `catalog.check` 的 `Violation.rule_id`，
动态规则（地址对齐/RAS/取指）再按 `cause` 的 fault 位回落（`gen.TRAP_CAUSE`，
`spec/DADAO-12 §3.6`）；同一 fault 对应多条规则且指令字不可判时**不做有罪推定**，
只进 `exceptions.unattributed`；本文件不写死任何 id 列表、次数或阈值。

用法：

    # 报表读一个批跑目录（每例子目录取 trace.idl.jsonl，其次 trace.r0.jsonl）
    python3 tests/fuzz/coverage.py --trace-dir <运行期目录> \\
        --manifest <运行期目录>/manifest.json --json-out <运行期目录>/coverage.json

    # 只要求若干 op/规则必须被覆盖（可达 FAIL 的反例入口；缺省不启用）
    python3 tests/fuzz/coverage.py --trace <trace.jsonl> --require-op <op_id>

退出码：0 = 报表已生成且 `--require-*` 全满足；1 = 有 `--require-*` 覆盖为 0；
2 = 输入/环境问题（无 trace、id 不在契约宇宙、清单不可读）。

与 `run.py` 的集成为 ``--report``：批跑后生成同一份 `coverage.json` 并打印
文本摘要，**不改变**批跑自身的退出码（门控留待后续任务）。
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.dont_write_bytecode = True
for _extra in ("tools/infra", "tools/chipyard", "tools/testcases/lib"):
    sys.path.insert(0, str(ROOT / _extra))
sys.path.insert(0, str(HERE))

import gen  # noqa: E402
import rules  # noqa: E402

SCHEMA = "fuzz-coverage/1"
# 每例子目录里的 trace 优先级：golden（IDL）→ 实测腿 run0 → 单文件 trace。
TRACE_NAMES = ("trace.idl.jsonl", "trace.r0.jsonl", "trace.jsonl")
TEXT_GAP_LIMIT = 12


# ---------------------------------------------------------------------------
# 输入：trace 读取 + 目录发现
# ---------------------------------------------------------------------------
def read_trace(path) -> list[dict]:
    """读一份 trace（复用 `legs.idl.read_trace` 的滚动分片口径）。"""
    import legs.idl as idl_leg

    if Path(idl_leg.__file__).resolve().parent != (HERE / "legs").resolve():
        raise RuntimeError(f"legs.idl 不是本仓库的 fuzz 腿: {idl_leg.__file__}")
    return idl_leg.read_trace(path)


def discover_traces(directory) -> list[Path]:
    """在一个批跑目录里按例子目录发现 trace（同目录按 `TRACE_NAMES` 取一份）。"""
    out: list[Path] = []
    root = Path(directory)
    if not root.is_dir():
        return out
    for child in sorted(root.iterdir()):
        if not child.is_dir():
            continue
        for name in TRACE_NAMES:
            candidate = child / name
            if candidate.is_file():
                out.append(candidate)
                break
    return out


def _pc_value(record) -> int | None:
    pc = record.get("pc")
    if isinstance(pc, int):
        return pc
    if isinstance(pc, str):
        try:
            return int(pc, 16)
        except ValueError:
            return None
    return None


def _body_range(manifest_data) -> tuple[int, int] | None:
    layout = (manifest_data or {}).get("layout") or {}
    base, slots = layout.get("body_base"), layout.get("body_slots")
    if not isinstance(base, int) or not isinstance(slots, int) or slots <= 0:
        return None
    return int(base), int(base) + 4 * int(slots)


# ---------------------------------------------------------------------------
# 异常 → 规则归因（两条通道，先静态违反、后 fault 位）
# ---------------------------------------------------------------------------
def rule_violations(catalog, word: int):
    """指令字解码后按同一条规则派生链复核；返回 ``(op_id, [rule_id...])``。"""
    op_id = catalog.decode(word)
    if op_id is None:
        return None
    op = catalog.ops[op_id]
    values = {f.name: (word >> f.lo) & ((1 << f.width) - 1) for f in op.fields}
    return op_id, [v.rule_id for v in catalog.check(op_id, values)]


def attribute_exception(catalog, record: dict, kind: str | None):
    """异常记录 → ``(规则集合, 通道)``。

    通道 = ``encoding``（指令字复核出被违反的规则）/ ``fault``（该 fault 只对应
    一条规则）/ ``ambiguous-fault``（同一 fault 多条规则且字不可判，不猜）/
    ``unattributed``。
    """
    insn = record.get("insn")
    if isinstance(insn, str) and insn:
        try:
            word = int(insn, 16)
        except ValueError:
            word = None
        if word is not None:
            hit = rule_violations(catalog, word)
            if hit is not None and hit[1]:
                return sorted(set(hit[1])), "encoding"
    if kind is not None:
        by_fault = sorted(rid for rid, rule in catalog.rules.items()
                          if rule.fault == kind)
        if len(by_fault) == 1:
            return by_fault, "fault"
        if by_fault:
            return [], "ambiguous-fault"
    return [], "unattributed"


def _cause_kind(exc) -> str | None:
    if not isinstance(exc, dict):
        return None
    try:
        return gen.trap_cause_kind(exc.get("cause"))
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# 报表主体
# ---------------------------------------------------------------------------
def build(catalog, *, manifest_data=None, trace_paths=(), shrink_results=(),
          sources=None) -> dict:
    """从 trace（+ 可选清单/收缩产物）现场派生覆盖报表。"""
    op_ids = sorted(catalog.ops)
    rule_ids = sorted(catalog.rules)
    op_rules = {op_id: tuple(catalog.ops[op_id].rule_refs) for op_id in op_ids}
    rule_ops = {rid: catalog.ops_for_rule(rid) for rid in rule_ids}

    # -- 生成侧（清单） ----------------------------------------------------
    generated = Counter()
    generated_undecoded = 0
    examples = 0
    if manifest_data:
        for ex in manifest_data.get("examples") or []:
            examples += 1
            ids = ex.get("ids")
            if ids is None:
                ids = [catalog.decode(int(w)) for w in ex.get("words") or []]
            for op_id in ids:
                if op_id is None:
                    generated_undecoded += 1
                else:
                    generated[op_id] += 1

    # -- 执行侧（trace） ---------------------------------------------------
    executed = Counter()
    executed_body = Counter()
    rule_constructed = Counter()
    rule_constructed_body = Counter()
    rule_runtime = Counter()
    exc_kinds = Counter()
    unattributed: list[dict] = []
    unknown_ids = Counter()
    undecoded = 0
    records_total = 0
    trace_files = 0
    body = _body_range(manifest_data)

    for path in trace_paths:
        records = read_trace(path)
        trace_files += 1
        for rec in records:
            records_total += 1
            pc = _pc_value(rec)
            in_body = (body is not None and pc is not None
                       and body[0] <= pc < body[1])
            op_id = rec.get("id")
            if op_id is None:
                undecoded += 1
            elif op_id in catalog.ops:
                executed[op_id] += 1
                if in_body:
                    executed_body[op_id] += 1
                for rid in op_rules[op_id]:
                    rule_constructed[rid] += 1
                    if in_body:
                        rule_constructed_body[rid] += 1
            else:
                unknown_ids[str(op_id)] += 1
            exc = rec.get("exc")
            if exc:
                kind = _cause_kind(exc)
                exc_kinds[kind or "unknown"] += 1
                hits, channel = attribute_exception(catalog, rec, kind)
                for rid in hits:
                    rule_runtime[rid] += 1
                if not hits:
                    unattributed.append({
                        "seq": rec.get("seq"), "id": op_id,
                        "cause": (exc.get("cause") if isinstance(exc, dict) else None),
                        "channel": channel})

    # -- op 表 -------------------------------------------------------------
    op_counts = {op_id: executed.get(op_id, 0) for op_id in op_ids}
    zero_ops = [op_id for op_id in op_ids if op_counts[op_id] == 0]
    covered_ops = [op_id for op_id in op_ids if op_counts[op_id] > 0]
    generated_counts = {op_id: generated.get(op_id, 0) for op_id in op_ids}
    ops_table = {
        "universe": len(op_ids),
        "counts": op_counts,
        "body_counts": {op_id: executed_body.get(op_id, 0) for op_id in op_ids},
        "generated": generated_counts,
        "covered": len(covered_ops),
        "zero": zero_ops,
        "min": min(op_counts.values()) if op_counts else 0,
        "min_covered": (min(op_counts[op_id] for op_id in covered_ops)
                        if covered_ops else 0),
        "generated_but_not_executed": [op_id for op_id in op_ids
                                       if generated_counts[op_id] > 0
                                       and op_counts[op_id] == 0],
        "executed_but_not_generated": ([op_id for op_id in op_ids
                                        if op_counts[op_id] > 0
                                        and generated_counts[op_id] == 0]
                                       if manifest_data else []),
        "generated_undecoded": generated_undecoded,
        "generated_available": bool(manifest_data),
    }

    # -- 规则表 ------------------------------------------------------------
    rules_table: dict[str, dict] = {}
    for rid in rule_ids:
        rule = catalog.rules[rid]
        constructed = rule_constructed.get(rid, 0)
        runtime = rule_runtime.get(rid, 0)
        rules_table[rid] = {
            "fault": rule.fault,
            "kind": rule.kind,
            "status": rule.status,
            "refs": len(rule_ops[rid]),
            "orphan": not rule_ops[rid],
            "constructed": constructed,
            "constructed_body": rule_constructed_body.get(rid, 0),
            "runtime": runtime,
            "total": constructed + runtime,
        }
    rule_totals = {rid: rules_table[rid]["total"] for rid in rule_ids}
    zero_rules = [rid for rid in rule_ids if rule_totals[rid] == 0]
    covered_rules = [rid for rid in rule_ids if rule_totals[rid] > 0]

    report = {
        "schema": SCHEMA,
        "sources": {
            "manifest": bool(manifest_data),
            "manifest_examples": examples,
            "traces": [str(p) for p in trace_paths],
            "trace_files": trace_files,
            "records": records_total,
            "undecoded_records": undecoded,
            "unknown_ids": dict(unknown_ids),
            "shrink_cases": len([r for r in shrink_results if r]),
            **(sources or {}),
        },
        "universe": {
            "ops": len(op_ids),
            "rules": len(rule_ids),
            "faults": dict(Counter(catalog.rules[rid].fault
                                   for rid in rule_ids)),
        },
        "ops": ops_table,
        "rules": {
            "universe": len(rule_ids),
            "counts": rules_table,
            "covered": len(covered_rules),
            "zero": zero_rules,
            "min": min(rule_totals.values()) if rule_totals else 0,
            "min_covered": (min(rule_totals[rid] for rid in covered_rules)
                            if covered_rules else 0),
        },
        "exceptions": {
            "by_kind": {kind: exc_kinds.get(kind, 0)
                        for kind in tuple(gen.TRAP_KINDS) + ("unknown",)},
            "unattributed": unattributed,
        },
        "shrink": shrink_histogram(shrink_results, manifest_data),
    }
    report["gaps"] = {
        "ops": zero_ops,
        "rules": zero_rules,
        "note": ("报表口径：op 覆盖 = trace 里该 id 的执行次数（含 prologue/"
                 "epilogue 与 swym 填充）；规则构造覆盖 = 执行到引用该规则的指令，"
                 "运行期覆盖 = 现场异常按被违反规则/fault 位归因（同 fault 多规则"
                 "且字不可判时不猜，只进 unattributed）；缺省不设阈值。"),
    }
    return report


def shrink_histogram(shrink_results=None, manifest_data=None) -> dict:
    """收缩后长度直方图：优先 `shrink.final`，否则清单主体长度（标注 source）。"""
    finals = [int(item["final"]) for item in (shrink_results or [])
              if isinstance(item, dict) and isinstance(item.get("final"), int)]
    if finals:
        return {"source": "shrink", "cases": len(finals),
                "bins": {str(k): v for k, v in sorted(Counter(finals).items())}}
    lengths = []
    for ex in (manifest_data or {}).get("examples") or []:
        length = ex.get("body_slots")
        if not isinstance(length, int):
            length = len(ex.get("words") or [])
        if length:
            lengths.append(int(length))
    if lengths:
        return {"source": "manifest", "cases": len(lengths),
                "bins": {str(k): v for k, v in sorted(Counter(lengths).items())}}
    return {"source": "none", "cases": 0, "bins": {}}


# ---------------------------------------------------------------------------
# 文本摘要 / 缺口语义
# ---------------------------------------------------------------------------
def format_text(report: dict) -> list[str]:
    """报表文本摘要（逐规则一行；缺口只列前 `TEXT_GAP_LIMIT` 个并给总数）。"""
    ops = report["ops"]
    rules = report["rules"]
    exc = report["exceptions"]["by_kind"]
    shrink = report["shrink"]
    lines = [
        f"coverage: ops {ops['universe']}（执行>=1: {ops['covered']}；"
        f"0 覆盖: {len(ops['zero'])}）；min={ops['min']} "
        f"已覆盖最小={ops['min_covered']}",
        f"coverage: 规则 {rules['universe']}（触发>=1: {rules['covered']}；"
        f"0: {len(rules['zero'])}）；min={rules['min']} "
        f"已覆盖最小={rules['min_covered']}",
        "coverage: 异常 " + " ".join(f"{k}={v}" for k, v in exc.items()),
        "coverage: 规则明细（refs/构造/主体内构造/运行期/合计）：",
    ]
    for rid in sorted(rules["counts"]):
        row = rules["counts"][rid]
        lines.append(
            f"  {rid:26s} refs={row['refs']:3d} constructed={row['constructed']:6d} "
            f"body={row['constructed_body']:6d} runtime={row['runtime']:3d} "
            f"total={row['total']:6d}")
    for label, key in (("ops", "ops"), ("规则", "rules")):
        gap = report["gaps"][key]
        shown = ", ".join(gap[:TEXT_GAP_LIMIT])
        rest = len(gap) - TEXT_GAP_LIMIT
        more = f" …（其余 {rest} 个）" if rest > 0 else ""
        lines.append(f"coverage: {label}缺口 {len(gap)}/{report['universe'][key]}"
                     + (f"：{shown}{more}" if gap else "（无）"))
    if ops["generated_available"]:
        generated_gap = ops["generated_but_not_executed"]
        lines.append(f"coverage: 生成但未执行 {len(generated_gap)}"
                     + (f"：{', '.join(generated_gap[:TEXT_GAP_LIMIT])}" if generated_gap
                        else "（无）"))
    lines.append(f"coverage: shrink 直方图（source={shrink['source']} "
                 f"cases={shrink['cases']}）：{shrink['bins']}")
    lines.append(f"coverage: trace {report['sources']['trace_files']} 文件 / "
                 f"{report['sources']['records']} 条记录"
                 f"（未解码 {report['sources']['undecoded_records']}）")
    return lines


def check_requirements(report: dict, require_ops=(), require_rules=()):
    """校验 `--require-*` 的覆盖；返回 ``(问题列表, 未知 id 列表)``。"""
    problems, unknown = [], []
    op_counts = report["ops"]["counts"]
    rule_counts = report["rules"]["counts"]
    for op_id in require_ops:
        if op_id not in op_counts:
            unknown.append(f"op {op_id!r} 不在契约 op 宇宙")
        elif op_counts[op_id] == 0:
            problems.append(f"op {op_id} 覆盖 0（未执行到）")
    for rid in require_rules:
        if rid not in rule_counts:
            unknown.append(f"规则 {rid!r} 不在契约规则宇宙")
        elif rule_counts[rid]["total"] == 0:
            problems.append(f"规则 {rid} 触发 0（构造+运行期都未覆盖）")
    return problems, unknown


# ---------------------------------------------------------------------------
# 写入 / CLI
# ---------------------------------------------------------------------------
def write(report: dict, path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")
    return path


def _load_manifest(path):
    import manifest

    return manifest.read(Path(path))


def _shrink_results_from(path) -> list[dict]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    results = payload.get("results") or []
    return [item.get("shrink") for item in results if item.get("shrink")]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", default=None, help="清单 JSON（生成次数来源）")
    ap.add_argument("--trace", action="append", default=[],
                    help="trace 文件（可重复；支持分片）")
    ap.add_argument("--trace-dir", action="append", default=[],
                    help="批跑目录（每例子目录取 trace.idl.jsonl / trace.r0.jsonl）")
    ap.add_argument("--report-json", default=None,
                    help="批跑报表（提供 shrink 产物 → 收缩长度直方图）")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--text-out", default=None)
    ap.add_argument("--require-op", action="append", default=[],
                    help="要求该 op 覆盖 >0（可重复；缺省不设阈值）")
    ap.add_argument("--require-rule", action="append", default=[],
                    help="要求该规则触发 >0（可重复）")
    args = ap.parse_args(argv)

    catalog = rules.load()
    trace_paths: list[Path] = [Path(p) for p in args.trace]
    for directory in args.trace_dir:
        found = discover_traces(directory)
        if not found:
            print(f"coverage: ERROR: {directory} 下没有例子的 trace", file=sys.stderr)
            return 2
        trace_paths.extend(found)
    if not trace_paths:
        print("coverage: ERROR: 需要 --trace 或 --trace-dir（执行次数只能从 trace "
              "现场派生）", file=sys.stderr)
        return 2
    missing = [str(p) for p in trace_paths if not Path(p).is_file()]
    if missing:
        print(f"coverage: ERROR: trace 不存在: {missing[:3]}", file=sys.stderr)
        return 2

    manifest_data = None
    if args.manifest:
        try:
            manifest_data = _load_manifest(args.manifest)
        except (OSError, ValueError, KeyError) as exc:
            print(f"coverage: ERROR: 读清单 {args.manifest}: "
                  f"{type(exc).__name__}: {exc}", file=sys.stderr)
            return 2

    shrink_results = []
    if args.report_json:
        try:
            shrink_results = _shrink_results_from(args.report_json)
        except (OSError, ValueError) as exc:
            print(f"coverage: ERROR: 读报表 {args.report_json}: "
                  f"{type(exc).__name__}: {exc}", file=sys.stderr)
            return 2

    report = build(catalog, manifest_data=manifest_data, trace_paths=trace_paths,
                   shrink_results=shrink_results,
                   sources={"report_json": bool(args.report_json)})
    problems, unknown = check_requirements(report, args.require_op,
                                           args.require_rule)
    for line in format_text(report):
        print(line)
    if unknown:
        for line in unknown:
            print(f"coverage: ERROR: {line}", file=sys.stderr)
        return 2
    if args.json_out:
        out = write(report, args.json_out)
        print(f"coverage: report -> {out}")
    if args.text_out:
        text_path = Path(args.text_out)
        text_path.parent.mkdir(parents=True, exist_ok=True)
        text_path.write_text("\n".join(format_text(report)) + "\n",
                             encoding="utf-8")
        print(f"coverage: text -> {text_path}")
    for line in problems:
        print(f"coverage: [FAIL] {line}")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
