#!/usr/bin/env python3
"""Minor cycle report from a gem5 run's stats, field trace and RTL log.

Minor's ``system.cpu.numCycles`` is the structural time of the fetch/decode/
execute/lsq/commit pipeline plus the ``NoncoherentXBar``/``SimpleMemory``
round trips; it does not read any per-instruction cycle table.  This script
carries no cycle figure: every number is parsed from the run outputs.

The ratio is reported, never asserted against a per-cycle bound (``ADR-0068``
D6).  ``--trace`` is optional; when given it reports the executed id mix so
the dynamic stream stays visible next to the cycle count.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

STATS_KEYS = ("simInsts", "simOps", "system.cpu.numCycles",
              "system.cpu.executeStats0.numMemRefs")
RTL_CYCLE_RE = re.compile(r"cycle=(\d+)")


def parse_stats(path: Path) -> dict[str, float]:
    out: dict[str, float] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] in STATS_KEYS:
            try:
                out[parts[0]] = float(parts[1])
            except ValueError:
                pass
    return out


def parse_trace(path: Path) -> Counter:
    """Count executed instructions per id from the field trace (JSONL)."""
    counts: Counter = Counter()
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            ident = rec.get("id")
            if ident:
                counts[ident] += 1
    return counts


def parse_rtl_cycle(path: Path) -> int | None:
    cycles = RTL_CYCLE_RE.findall(path.read_text(encoding="utf-8",
                                                 errors="replace"))
    return int(cycles[-1]) if cycles else None


def build_report(case: str, stats: dict, trace_counts: Counter | None,
                 rtl: int | None) -> dict:
    cycles = stats.get("system.cpu.numCycles")
    insts = stats.get("simInsts")
    memrefs = stats.get("system.cpu.executeStats0.numMemRefs")
    cpi = (cycles / insts) if cycles and insts else None
    rtl_cpi = (rtl / insts) if rtl and insts else None
    return {
        "case": case,
        "num_cycles": cycles,
        "sim_insts": insts,
        "mem_refs": memrefs,
        "cycles_per_inst": cpi,
        "trace_instructions": (sum(trace_counts.values())
                               if trace_counts is not None else None),
        "trace_distinct_ids": (len(trace_counts)
                               if trace_counts is not None else None),
        "rtl_cycles": rtl,
        "rtl_cycles_per_inst": rtl_cpi,
        "ratio_minor_over_rtl": (cycles / rtl) if cycles and rtl else None,
    }


def report_problems(report: dict, trace_given: bool) -> list[str]:
    problems: list[str] = []
    if report["num_cycles"] is None:
        problems.append("missing system.cpu.numCycles in stats.txt")
    if not report["sim_insts"]:
        problems.append("missing or zero simInsts in stats.txt")
    if trace_given and not report["trace_instructions"]:
        problems.append("empty field trace (no instruction records)")
    return problems


def format_report(report: dict) -> str:
    cpi = report["cycles_per_inst"]
    rtl_cpi = report["rtl_cycles_per_inst"]
    ratio = report["ratio_minor_over_rtl"]
    lines = [
        "case              %s" % (report["case"] or "-"),
        "  numCycles       %s" % (report["num_cycles"]
                                   if report["num_cycles"] is not None else "-"),
        "  simInsts        %s" % (report["sim_insts"]
                                   if report["sim_insts"] is not None else "-"),
        "  data mem refs   %s" % (report["mem_refs"]
                                   if report["mem_refs"] is not None else "-"),
        "  cycles/inst     %s" % ("%.3f" % cpi if cpi else "-"),
    ]
    if report["trace_instructions"] is not None:
        lines.append("  trace           %d insts, %d distinct ids"
                     % (report["trace_instructions"],
                        report["trace_distinct_ids"]))
    lines += [
        "  RTL cycles      %s" % (report["rtl_cycles"]
                                   if report["rtl_cycles"] is not None else "-"),
        "  RTL cycles/inst %s" % ("%.3f" % rtl_cpi if rtl_cpi else "-"),
    ]
    if ratio is not None:
        lines.append("  Minor/RTL ratio %.4f" % ratio)
    return "\n".join(lines)


def run(args) -> int:
    stats_dir = Path(args.stats_dir)
    stats_path = stats_dir / "stats.txt"
    if not stats_path.is_file():
        print("[FAIL] no stats.txt in %s" % stats_dir)
        return 1
    stats = parse_stats(stats_path)
    trace_counts = None
    if args.trace:
        trace_path = Path(args.trace)
        if not trace_path.is_file():
            print("[FAIL] no field trace %s" % trace_path)
            return 1
        trace_counts = parse_trace(trace_path)
    rtl = args.rtl_cycle
    if rtl is None and args.rtl_log:
        rtl = parse_rtl_cycle(Path(args.rtl_log))
        if rtl is None:
            print("[FAIL] no cycle=<n> in RTL log %s" % args.rtl_log)
            return 1
    if rtl is not None and rtl <= 0:
        print("[FAIL] RTL cycle count must be positive (got %d)" % rtl)
        return 1
    report = build_report(args.case or stats_dir.name, stats, trace_counts, rtl)
    problems = report_problems(report, bool(args.trace))
    print(format_report(report))
    for problem in problems:
        print("[FAIL] %s" % problem)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=1) + "\n",
                                       encoding="utf-8")
    print("RESULT: %s" % ("PASS" if not problems else "FAIL"))
    return 0 if not problems else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stats-dir", required=True,
                    help="gem5 --outdir holding stats.txt")
    ap.add_argument("--trace", default="",
                    help="field-trace JSONL (pc/insn/id/...) for the id mix")
    ap.add_argument("--rtl-cycle", type=int, default=None,
                    help="RTL total cycle count for the same kernel")
    ap.add_argument("--rtl-log", default="",
                    help="chipyard log carrying `cycle=<n>` at SYS_EXIT")
    ap.add_argument("--case", default="")
    ap.add_argument("--json-out", default="")
    return run(ap.parse_args())


if __name__ == "__main__":
    sys.exit(main())
