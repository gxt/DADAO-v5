#!/usr/bin/env python3
"""merge_llvm_ts_shards.py — merge parallel shard JSONs into one round record.

Parallel drivers (``--shard-index/--shard-count``) each write a JSON covering
their own cases; the report and the A/B comparison need one record per round.
The merge refuses duplicate or missing case ids instead of silently summing.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True)
    ap.add_argument("inputs", nargs="+")
    args = ap.parse_args()
    recs = [load(Path(p)) for p in args.inputs]
    if not recs:
        return 2
    first = recs[0]
    for rec in recs[1:]:
        for key in ("mode", "tier", "baseline_json"):
            if rec.get(key) != first.get(key):
                print(f"ERROR: {key} differs: {rec.get(key)!r} != "
                      f"{first.get(key)!r}", file=sys.stderr)
                return 2

    rows: dict[str, dict] = {}
    diffs: dict[str, dict] = {}
    carried: dict[str, dict] = {}
    timeouts: dict[str, int] = {}
    host_timeouts: list[str] = []
    images: list[dict] = []
    rounds: list[dict] = []
    for rec in recs:
        for row in rec.get("rows", []):
            cid = row["case"]
            if cid in rows:
                print(f"ERROR: duplicate case {cid} in shard JSONs",
                      file=sys.stderr)
                return 2
            rows[cid] = row
        for row in rec.get("diff_rows", []):
            diffs[row["case"]] = row
        for row in rec.get("carried", []):
            carried[row["case"]] = row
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
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(merged, indent=1, ensure_ascii=False,
                              default=str) + "\n", encoding="utf-8")
    print(f"merged {len(recs)} shard JSON(s) -> {out}: {len(ordered)} rows, "
          f"pass={counts['pass']} fail={counts['fail']} "
          f"blocked={counts['blocked']} missing={counts['missing']} "
          f"differences={len(diffs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
