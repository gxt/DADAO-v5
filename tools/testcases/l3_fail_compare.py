#!/usr/bin/env python3
"""l3_fail_compare.py -- compare L3 failing case ids with a baseline run.

The full-QEMU L3 member is allowed to be red only for cases that are already
red in the single-source `check-arch` baseline (the declared arch gaps).  This
script derives both sets live from the run artifacts -- no hand-written id
list -- and fails on any extra/missing failure.

Usage:
    l3_fail_compare.py --expect-work <arch/check-arch-full> --results <results.jsonl>
    l3_fail_compare.py ... --extra-fail <case>   # injection: must exit 1

Exit: 0 = sets equal, 1 = differ (or injected extra), 2 = unreadable input.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

MODES = ("hmon", "smon", "umon")


def expected_failures(work: Path) -> set[str]:
    fails: set[str] = set()
    for mode in MODES:
        p = work / mode / "run.json"
        if not p.is_file():
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        for rec in data.get("results", []):
            if rec.get("verdict") not in ("PASS", "GAP"):
                fails.add(rec.get("case"))
    fails.discard(None)
    return fails


def actual_failures(results: Path) -> set[str]:
    fails: set[str] = set()
    for line in results.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        for case in rec.get("cases") or []:
            if not case.get("ok"):
                fails.add(case.get("id"))
    fails.discard(None)
    return fails


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="compare L3 failure ids to baseline")
    ap.add_argument("--expect-work", required=True)
    ap.add_argument("--results", required=True)
    ap.add_argument("--extra-fail", default=None,
                    help="injection: pretend this case also failed")
    args = ap.parse_args(argv)
    try:
        want = expected_failures(Path(args.expect_work))
        got = actual_failures(Path(args.results))
    except (OSError, ValueError) as exc:
        sys.stderr.write("l3_fail_compare: cannot read input: %s\n" % exc)
        return 2
    if args.extra_fail:
        got.add(args.extra_fail)
    missing = sorted(want - got)
    extra = sorted(got - want)
    print("l3_fail_compare: expected=%d actual=%d missing=%s extra=%s"
          % (len(want), len(got), missing or "-", extra or "-"))
    return 0 if (want == got) else 1


if __name__ == "__main__":
    sys.exit(main())
