#!/usr/bin/env python3
"""merge_llvm_ts_shards.py — merge parallel shard JSONs into one round record.

Parallel drivers (``--shard-index/--shard-count``) each write a JSON covering
their own cases; the report and the A/B comparison need one record per round.
The merge refuses duplicate or missing case ids, missing/duplicate shards,
non-zero shard rc, process leaks, and inconsistent metadata instead of
silently producing a successful summary.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _shard_problem(rec: dict, first: dict) -> str:
    for key in ("mode", "tier", "baseline_json"):
        if rec.get(key) != first.get(key):
            return (f"{key} differs: {rec.get(key)!r} != "
                    f"{first.get(key)!r}")
    expected_count = first.get("shard_count")
    if "shard_count" in rec or "shard_count" in first:
        if rec.get("shard_count") != expected_count:
            return (f"shard_count differs: {rec.get('shard_count')!r} != "
                    f"{expected_count!r}")
    for key in ("rc", "exit_code", "returncode"):
        value = rec.get(key, 0)
        try:
            nonzero = int(value or 0) != 0
        except (TypeError, ValueError):
            return f"{key} is not an integer: {value!r}"
        if nonzero:
            return f"non-zero {key}={value!r}"
    leaks = rec.get("leaks")
    if leaks:
        return f"process leak recorded: {leaks!r}"
    for key in ("error", "setup_error"):
        if rec.get(key):
            return f"{key}: {rec.get(key)!r}"
    return ""


def _merge(recs: list[dict], out: Path) -> int:
    if not recs:
        print("ERROR: no shard JSON inputs", file=sys.stderr)
        return 2
    first = recs[0]
    if not isinstance(first, dict):
        print("ERROR: shard JSON top level must be an object", file=sys.stderr)
        return 2
    shard_count = first.get("shard_count")
    indices: list[int] = []
    for rec in recs:
        if not isinstance(rec, dict):
            print("ERROR: shard JSON top level must be an object",
                  file=sys.stderr)
            return 2
        problem = _shard_problem(rec, first)
        if problem:
            print(f"ERROR: shard metadata: {problem}", file=sys.stderr)
            return 2
        if shard_count is not None:
            idx = rec.get("shard_index")
            if not isinstance(idx, int):
                print(f"ERROR: shard_index missing/invalid: {idx!r}",
                      file=sys.stderr)
                return 2
            indices.append(idx)
        selected_here = rec.get("selected_here")
        rows = rec.get("rows", [])
        if selected_here is not None and len(rows) != int(selected_here):
            print(f"ERROR: shard {rec.get('shard_index', '?')}: rows "
                  f"{len(rows)} != selected_here {selected_here} "
                  f"(missing case)", file=sys.stderr)
            return 2
        compared = rec.get("compared")
        if compared is not None and int(compared) != len(rows):
            print(f"ERROR: shard {rec.get('shard_index', '?')}: rows "
                  f"{len(rows)} != compared {compared} (missing case)",
                  file=sys.stderr)
            return 2
        counts = rec.get("counts")
        if isinstance(counts, dict):
            total = sum(int(v or 0) for v in counts.values())
            if total != len(rows):
                print(f"ERROR: shard {rec.get('shard_index', '?')}: rows "
                      f"{len(rows)} != counts sum {total} (missing case)",
                      file=sys.stderr)
                return 2
    if shard_count is not None:
        try:
            count = int(shard_count)
        except (TypeError, ValueError):
            print(f"ERROR: shard_count invalid: {shard_count!r}",
                  file=sys.stderr)
            return 2
        if count < 1:
            print(f"ERROR: shard_count must be >= 1, got {count}",
                  file=sys.stderr)
            return 2
        if len(recs) != count:
            print(f"ERROR: missing shard(s): got {len(recs)} JSON(s) for "
                  f"shard_count={count}", file=sys.stderr)
            return 2
        missing = sorted(set(range(1, count + 1)) - set(indices))
        dup = sorted(i for i in set(indices) if indices.count(i) > 1)
        extra = sorted(set(indices) - set(range(1, count + 1)))
        if missing or dup or extra:
            print(f"ERROR: shard index coverage invalid: missing={missing} "
                  f"duplicate={dup} out-of-range={extra}", file=sys.stderr)
            return 2

    rows: dict[str, dict] = {}
    diffs: dict[str, dict] = {}
    carried: dict[str, dict] = {}
    timeouts: dict[str, int] = {}
    host_timeouts: list[str] = []
    images: list[dict] = []
    rounds: list[dict] = []
    for rec in recs:
        for label, items, target in (
                ("rows", rec.get("rows", []), rows),
                ("diff_rows", rec.get("diff_rows", []), diffs),
                ("carried", rec.get("carried", []), carried)):
            for row in items:
                cid = row.get("case")
                if not cid:
                    print(f"ERROR: {label} row without case id", file=sys.stderr)
                    return 2
                if cid in target:
                    print(f"ERROR: duplicate case {cid} in shard JSONs",
                          file=sys.stderr)
                    return 2
                target[cid] = row
        for cid, value in (rec.get("case_timeouts") or {}).items():
            timeouts[cid] = value
        host_timeouts.extend(rec.get("host_timeouts") or [])
        images.extend(rec.get("images") or [])
        rounds.extend(rec.get("rounds") or [])

    ordered = [rows[cid] for cid in sorted(rows)]
    counts = {k: sum(1 for r in ordered if r["system"] == k)
              for k in ("pass", "fail", "blocked", "missing")}
    starts = [r.get("started_epoch") for r in recs
              if r.get("started_epoch") is not None]
    finishes = [r.get("finished_epoch") for r in recs
                if r.get("finished_epoch") is not None]
    merged = dict(first)
    merged.update({
        "generated_at": max((r.get("generated_at") or "") for r in recs),
        "merged_from": len(recs),
        "compared": len(ordered),
        "counts": counts,
        "differences": len(diffs),
        "rows": ordered,
        "diff_rows": [diffs[cid] for cid in sorted(diffs)],
        "carried": [carried[cid] for cid in sorted(carried)],
        "host_timeouts": sorted(set(host_timeouts)),
        "case_timeouts": timeouts,
        "images": images,
        "rounds": rounds,
        "wall_seconds": (round(max(finishes) - min(starts), 1)
                         if starts and finishes else first.get("wall_seconds")),
        "image": {"bytes": sum(i.get("bytes", 0) for i in images),
                  "entries": sum(i.get("entries", 0) for i in images),
                  "shards": len(images)},
    })
    merged.pop("selected_here", None)
    merged.pop("shard_index", None)
    merged.pop("shard_count", None)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(merged, indent=1, ensure_ascii=False,
                              default=str) + "\n", encoding="utf-8")
    print(f"merged {len(recs)} shard JSON(s) -> {out}: {len(ordered)} rows, "
          f"pass={counts['pass']} fail={counts['fail']} "
          f"blocked={counts['blocked']} missing={counts['missing']} "
          f"differences={len(diffs)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--self-test" in argv:
        return self_test()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True)
    ap.add_argument("inputs", nargs="+")
    args = ap.parse_args(argv)
    out = Path(args.out)
    try:
        recs = [load(Path(p)) for p in args.inputs]
    except (OSError, ValueError) as exc:
        print(f"ERROR: cannot load shard JSON: {exc}", file=sys.stderr)
        out.unlink(missing_ok=True)
        return 2
    rc = _merge(recs, out)
    if rc != 0:
        out.unlink(missing_ok=True)
    return rc


def self_test() -> int:
    checks: list[tuple[str, bool, str]] = []

    def shard(idx: int, count: int, cases: list[str], **extra) -> dict:
        rec = {
            "mode": "dynamic", "tier": "default", "baseline_json": "b.json",
            "shard_index": idx, "shard_count": count,
            "selected_here": len(cases), "generated_at": "t",
            "rows": [{"case": c, "system": "pass", "baseline": "pass"}
                     for c in cases],
            "diff_rows": [], "carried": [], "images": [],
            "host_timeouts": [], "case_timeouts": {}, "rounds": [],
        }
        rec.update(extra)
        return rec

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        outs = base / "out.json"

        def run(name: str, recs: list[dict], want_ok: bool,
                must_contain: str = "") -> None:
            outs.unlink(missing_ok=True)
            rc = _merge(recs, outs)
            detail = f"rc={rc} out={outs.is_file()}"
            ok = (rc == 0) == want_ok
            if want_ok and rc == 0:
                try:
                    merged = json.loads(outs.read_text())
                    ok = ok and merged.get("compared") == 2
                except Exception:
                    ok = False
            if not want_ok:
                ok = ok and not outs.is_file()
            checks.append((name, ok, detail))

        run("two complete shards => merged",
            [shard(1, 2, ["a"]), shard(2, 2, ["b"])], True)
        run("missing shard (count=2, only index 1)",
            [shard(1, 2, ["a"])], False)
        run("duplicate shard index",
            [shard(1, 2, ["a"]), shard(1, 2, ["b"])], False)
        run("duplicate case across shards",
            [shard(1, 2, ["a"]), shard(2, 2, ["a"])], False)
        run("non-zero shard rc",
            [shard(1, 2, ["a"], rc=3), shard(2, 2, ["b"])], False)
        run("leaked process in shard",
            [shard(1, 2, ["a"], leaks=[123]), shard(2, 2, ["b"])], False)
        run("missing case inside shard (rows != selected_here)",
            [shard(1, 2, ["a"], selected_here=2),
             shard(2, 2, ["b"])], False)
        run("inconsistent shard_count",
            [shard(1, 2, ["a"]), shard(2, 3, ["b"])], False)
        run("shard error field",
            [shard(1, 2, ["a"], error="boom"), shard(2, 2, ["b"])], False)
    fails = sum(0 if ok else 1 for _, ok, _ in checks)
    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} ({detail})")
    print(f"merge_llvm_ts_shards --self-test: "
          f"{'PASS' if fails == 0 else 'FAIL'} "
          f"({len(checks) - fails}/{len(checks)})")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
