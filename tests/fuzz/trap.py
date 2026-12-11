#!/usr/bin/env python3
"""trap-mode 批跑驱动（`m21-testcases-012`）：异常定向触发的 IDL↔QEMU 差分 +
覆盖报表。

一条 trap 例 = 固定布局镜像（`layout.py`）+ 随机安全填充（`manifest.py`）+
一个**定向触发**（`gen.trap_trigger_sequence`）。触发前把 hmon 数据页的
返回点（`machine_profile.HMON_FRAME["RETURN"]`）写成**触发槽的下一个槽**，
handler escape 后随机流继续执行 ⇒ 一次正常收尾的 SYS_EXIT 就是
「异常后现场可恢复」的证据。

比对口径（真源 `idl/docs/trace-format.md`）：

* `cause`/`ip`/`info`/`cfx` 逐字段比（`exc` 对象）；`cause` 低 16 位 one-hot
  映射回六类（`gen.TRAP_CAUSE`，`spec/DADAO-12 §3.6`）；
* E2 取指异常：QEMU 在 IALIGN 的非法 IP（`pc % 4 != 0`）上会多打一条记录，
  `legs.qemu.fold_fetch_faults` 按格式折掉（折叠数 `ffetch` 进报表），
  执行器侧本来就归并到前一条；
* 已登记 known-diff（`legs.qemu.KNOWN_DIFFS`）显式计数，未登记差异一律 FAIL；
* 每例**必须恰好出现一次焦点异常且只出现焦点类别**（覆盖的真实来源）；
* 覆盖报表按 `trace` 现场派生，断言每类 ≥ `--min-per-kind`（缺省 10）。

用法：

    python3 tests/fuzz/trap.py --seed 21012 --per-kind 12 \
        --workdir <运行期证据目录> --jobs 48 --min-per-kind 10

退出码：0 = 全通过；1 = 有失败/覆盖不足；2 = 环境/输入问题。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.dont_write_bytecode = True
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
for _extra in ("tools/infra", "tools/chipyard", "tools/testcases/lib", "idl/tools"):
    sys.path.insert(0, str(ROOT / _extra))
sys.path.insert(0, str(HERE))

import gen  # noqa: E402
import idl_exec_trace  # noqa: E402
import legs.idl as idl_leg  # noqa: E402
import legs.qemu as qleg  # noqa: E402
import layout  # noqa: E402
import manifest  # noqa: E402
import paths  # noqa: E402
import rules  # noqa: E402

SCHEMA = "fuzz-trap/1"


def exc_kind_counts(records) -> tuple[dict, list]:
    """逐条 `exc` → 六类计数；返回 ``(counts, unknown_causes)``。"""
    counts = {kind: 0 for kind in gen.TRAP_KINDS}
    unknown = []
    for rec in records:
        exc = rec.get("exc")
        if not exc:
            continue
        kind = gen.trap_cause_kind(exc["cause"])
        if kind is None:
            unknown.append(exc["cause"])
        else:
            counts[kind] += 1
    return counts, unknown


def run_case(*, index: int, kind: str, words, exit_code: int, entry: int,
             workdir, bootrom, toolchain, qemu=None,
             timeout: int = qleg.DEFAULT_TIMEOUT) -> dict:
    """跑一个 trap 例：QEMU（DUT）+ IDL（参考）→ 异常对象/全 trace 差分。"""
    stem = f"ex{index:03d}"
    out = Path(workdir) / stem
    out.mkdir(parents=True, exist_ok=True)
    reasons: list[str] = []
    idl_counts: dict = {}
    qemu_counts: dict = {}
    known: list[dict] = []
    first_diff = None
    signature_size = 8 * len(layout.RESULT_REGS)

    try:
        obs = qleg.run_words(words, out, stem, bootrom, toolchain,
                             expected_entry=entry, qemu=qemu, timeout=timeout,
                             fold_fetch=True)
    except (Exception, SystemExit) as exc:            # 保留现场，判 FAIL
        return _result(index, kind, [f"QEMU: {type(exc).__name__}: {exc}"],
                       idl_counts={}, qemu_counts={}, known=[], diff=None,
                       records=0, exit_code=None, signature=None, ffetch=0)
    qrecs = obs["records"]

    try:
        idl_trace = idl_exec_trace.build_trace(obs["elf"], bootrom, obs["entry"])
    except (Exception, SystemExit) as exc:            # 保留现场，判 FAIL
        reasons.append(f"IDL: {type(exc).__name__}: {exc}")
        idl_trace = None
    irecs = idl_trace["records"] if idl_trace is not None else []

    idl_exec_trace.write_trace(irecs, out / "trace.idl.jsonl").close()
    idl_exec_trace.write_trace(qrecs, out / "trace.qemu.jsonl").close()

    for label, recs in (("IDL", irecs), ("QEMU", qrecs)):
        problems = idl_leg.check_trace(recs)
        if problems:
            reasons.append(f"{label} trace 格式: " + "; ".join(problems[:3]))

    idl_counts, idl_unknown = exc_kind_counts(irecs)
    qemu_counts, qemu_unknown = exc_kind_counts(qrecs)
    for label, counts, unknown in (("IDL", idl_counts, idl_unknown),
                                   ("QEMU", qemu_counts, qemu_unknown)):
        if unknown:
            reasons.append(f"{label} 未识别 cause: {unknown[:3]}")
        got = {k: n for k, n in counts.items() if n}
        if got != {kind: 1}:
            reasons.append(f"{label} 焦点异常计数 {got} != {{{kind!r}: 1}}")

    if obs["exit_code"] != exit_code:
        reasons.append(f"QEMU 退出码 {obs['exit_code']!r} != 清单 {exit_code}")
    if idl_trace is not None and idl_trace["exit_code"] != exit_code:
        reasons.append(f"IDL 退出码 {idl_trace['exit_code']!r} != 清单 {exit_code}")
    if idl_trace is not None and not idl_trace["halted"]:
        reasons.append("IDL 执行器未在收尾 semihosting 停机")
    if obs["exit_code"] == exit_code and len(obs["guest_out"]) != signature_size:
        reasons.append(f"QEMU 签名 {len(obs['guest_out'])} B != {signature_size} B")

    if idl_trace is not None:
        diffs = qleg.compare_traces(irecs, qrecs, max_diffs=1000)
        unregistered = []
        for diff in diffs:
            hit = qleg.classify_known_diff(diff, irecs)
            if hit is not None:
                known.append(hit)
            else:
                unregistered.append(diff)
                if first_diff is None:
                    first_diff = diff
        if unregistered:
            reasons.append("差分: " + "; ".join(
                qleg.format_diff(d) for d in unregistered[:3])
                + f"（共 {len(diffs)} 处，已登记 {len(known)} 处）")

    signature = {"bytes": len(obs["guest_out"]),
                 "sha256": hashlib.sha256(obs["guest_out"]).hexdigest()}
    return _result(index, kind, reasons, idl_counts=idl_counts,
                   qemu_counts=qemu_counts, known=known, diff=first_diff,
                   records=len(qrecs), exit_code=obs["exit_code"],
                   signature=signature, ffetch=obs.get("fetch_folded", 0))


def _result(index, kind, reasons, *, idl_counts, qemu_counts, known, diff,
            records, exit_code, signature, ffetch) -> dict:
    return {
        "index": index, "kind": kind, "ok": not reasons,
        "records": records, "exit_code": exit_code,
        "idl_counts": idl_counts, "qemu_counts": qemu_counts,
        "known_diffs": known, "diff": diff, "signature": signature,
        "ffetch": ffetch,
        "detail": "; ".join(reasons) if reasons else
        "异常对象/后续 trace/退出码/签名全等",
    }


def _worker(job: dict) -> dict:
    return run_case(**job)


def _resolve_bootrom(explicit) -> Path:
    if explicit:
        return Path(explicit)
    return paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin"


def _sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write_report(path, payload) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")
    return path


def _default_jobs(count: int) -> int:
    cores = os.cpu_count() or 1
    return max(1, min(count, cores * 3 // 4))


def _print_result(result: dict) -> None:
    tag = "PASS" if result["ok"] else "FAIL"
    kinds = {k: n for k, n in (result["idl_counts"] or {}).items() if n}
    print(f"trap: [{tag}] {result['index']:03d} kind={result['kind']} "
          f"exc={kinds} records={result['records']} exit={result['exit_code']} "
          f"ffetch={result.get('ffetch', 0)} known={len(result['known_diffs'])} "
          f"{result['detail']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=21_012)
    ap.add_argument("--per-kind", type=int, default=12,
                    help="每类例数（缺省 12）")
    ap.add_argument("--kinds", default=",".join(gen.TRAP_KINDS),
                    help="逗号分隔的类别（缺省六类全开）")
    ap.add_argument("--min-per-kind", type=int, default=10,
                    help="覆盖断言下限（缺省 10）")
    ap.add_argument("--workdir", default=None, help="运行期证据目录")
    ap.add_argument("--jobs", type=int, default=None,
                    help="并发例数（缺省 = 核数×3/4）")
    ap.add_argument("--bootrom", default=None)
    ap.add_argument("--toolchain", default=None)
    ap.add_argument("--qemu", default=None)
    ap.add_argument("--qemu-timeout", type=int, default=qleg.DEFAULT_TIMEOUT)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--emit-manifest", default=None,
                    help="只生成 trap 清单并退出（不跑模型）")
    args = ap.parse_args(argv)

    kinds = tuple(k.strip() for k in args.kinds.split(",") if k.strip())
    unknown = [k for k in kinds if k not in gen.TRAP_KINDS]
    if unknown:
        print(f"trap: 未知 kind {unknown}（可选 {gen.TRAP_KINDS}）",
              file=sys.stderr)
        return 2

    cat = rules.load()
    lay = layout.load(catalog=cat)
    data = manifest.build_trap(cat, lay, args.seed, args.per_kind, kinds)
    problems = manifest.verify_trap(data, cat)
    if problems:
        for problem in problems:
            print(f"trap: manifest: {problem}", file=sys.stderr)
        return 2

    if args.emit_manifest:
        out = manifest.write(data, Path(args.emit_manifest))
        print(f"trap: manifest -> {out}（{data['count']} 例）")
        return 0

    if not args.workdir:
        ap.error("--workdir required（批跑）")
    workdir = Path(args.workdir).resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    manifest_path = manifest.write(data, workdir / "manifest.json")

    bootrom = _resolve_bootrom(args.bootrom)
    toolchain = Path(args.toolchain) if args.toolchain else paths.host_toolchain_bin()
    qemu = Path(args.qemu) if args.qemu else toolchain / "qemu-system-dadao"
    needed = [("bootrom", bootrom), ("llvm-mc", toolchain / "llvm-mc"),
              ("ld.lld", toolchain / "ld.lld"),
              ("llvm-objcopy", toolchain / "llvm-objcopy"),
              ("qemu", qemu),
              ("bootrom layout", bootrom.with_name(bootrom.stem + ".layout.json"))]
    for what, path in needed:
        if not Path(path).is_file():
            print(f"trap: ERROR: {what} 不存在: {path}", file=sys.stderr)
            return 2

    examples = data["examples"]
    count = len(examples)
    jobs = args.jobs if args.jobs is not None else _default_jobs(count)
    if jobs < 1:
        print("trap: --jobs 必须 >= 1", file=sys.stderr)
        return 2

    entry = int(data["layout"]["entry"])
    jobs_payload = [{
        "index": ex["index"], "kind": ex["kind"], "words": list(ex["words"]),
        "exit_code": int(ex["exit_code"]), "entry": entry,
        "workdir": str(workdir), "bootrom": str(bootrom),
        "toolchain": str(toolchain), "qemu": str(qemu),
        "timeout": args.qemu_timeout,
    } for ex in examples]

    started = time.time()
    results = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=jobs) as pool:
        for result in pool.map(_worker, jobs_payload):
            results.append(result)
    results.sort(key=lambda item: item["index"])

    coverage_idl = {kind: sum(r["idl_counts"].get(kind, 0) for r in results)
                    for kind in kinds}
    coverage_qemu = {kind: sum(r["qemu_counts"].get(kind, 0) for r in results)
                     for kind in kinds}
    coverage_problems = []
    for kind in kinds:
        if coverage_idl[kind] < args.min_per_kind:
            coverage_problems.append(
                f"{kind} IDL 触发 {coverage_idl[kind]} < 下限 {args.min_per_kind}")
        if coverage_qemu[kind] != coverage_idl[kind]:
            coverage_problems.append(
                f"{kind} QEMU 触发 {coverage_qemu[kind]} != IDL {coverage_idl[kind]}")

    failures = [item for item in results if not item["ok"]]
    known_total = sum(len(item.get("known_diffs") or []) for item in results)
    known_kinds = sorted({hit["name"] for item in results
                          for hit in (item.get("known_diffs") or [])})
    ffetch_total = sum(item.get("ffetch", 0) for item in results)
    failure_details = [{"index": item["index"], "kind": item["kind"],
                        "detail": item["detail"]} for item in failures]
    for result in results:
        _print_result(result)

    elapsed = time.time() - started
    print("-" * 78)
    for kind in kinds:
        print(f"trap: coverage {kind:7s} idl={coverage_idl[kind]:3d} "
              f"qemu={coverage_qemu[kind]:3d}")
    for problem in coverage_problems:
        print(f"trap: [FAIL] coverage: {problem}")
    print(f"trap: {len(results) - len(failures)}/{len(results)} 例通过"
          f"（seed={args.seed} per-kind={args.per_kind} jobs={jobs} "
          f"ffetch={ffetch_total} known-diff={known_total} 耗时 {elapsed:.1f}s）")

    report = {
        "schema": SCHEMA,
        "engine": "qemu",
        "baseline": "idl",
        "seed": args.seed,
        "per_kind": args.per_kind,
        "count": count,
        "kinds": list(kinds),
        "min_per_kind": args.min_per_kind,
        "jobs": jobs,
        "manifest": str(manifest_path),
        "manifest_sha256": _sha256_file(manifest_path),
        "bootrom": str(bootrom),
        "qemu": str(qemu),
        "coverage": {"idl": coverage_idl, "qemu": coverage_qemu},
        "coverage_problems": coverage_problems,
        "ffetch_folded": ffetch_total,
        "known_diffs": known_total,
        "known_diff_kinds": known_kinds,
        "failures": len(failures),
        "failure_details": failure_details,
        "results": results,
    }
    report_path = (Path(args.json_out) if args.json_out
                   else workdir / "report.json")
    _write_report(report_path, report)
    print(f"trap: report -> {report_path}")
    ok = not failures and not coverage_problems
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
