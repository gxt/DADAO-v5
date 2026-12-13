#!/usr/bin/env python3
"""Minor cycle-table audit and Vast Minor/RTL cycle-ratio report.

The cycle figures are read from ``sdd/data/wuming-cycles.yaml`` only; this
script carries no cycle count.  It applies the Minor layer policy
(``docs/gem5-minor-cycle-layering.md``): memory classes C/D/E are delegated to
the LSQ + memory system and must have an effective table value of 0, while the
non-memory classes keep the RTL figure for the ratio report.

Two independent audit paths:

* ``--check`` compares the table's own memory classes (derived from the
  mnemonics) with the zeroed class set and checks that every memory row's
  effective Minor value is 0.  ``--zeroed-classes`` narrows the policy, so an
  injected "memory row carries a table figure again" really FAILs instead of
  being re-derived from the same policy.
* ``--stats-dir`` / ``--trace`` add a run-time view: the gem5 Minor
  ``system.cpu.numCycles`` is structural only (the ISA rejects
  ``--wuming-cycles`` on Minor); the field trace supplies the executed id mix
  so the table's contribution is printed separately.  A non-zero memory
  contribution is exactly the double-count the zeroing policy prevents.

No threshold is applied: ratios are reported, never asserted against a
per-cycle bound (``ADR-0068`` D6).
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_TABLE = ROOT / "sdd/data/wuming-cycles.yaml"

# The Minor layer only zeroes the instruction classes whose data round trip is
# accounted by the LSQ + memory system.  The set is checked against the table
# below, so a stale policy is a FAIL, not a silent default.
DEFAULT_ZEROED = ("C", "D", "E")

# §2 memory classes are named by their mnemonics; deriving them from the table
# (rather than copying the class set) keeps the two sides independent.
MEMORY_MNEMONIC_STEMS = ("ld", "st", "ldm", "stm", "lr", "sc")

STATS_KEYS = ("simInsts", "simOps", "system.cpu.numCycles",
              "system.cpu.executeStats0.numMemRefs")


def load_table(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict) or "instructions" not in data:
        raise SystemExit("minor-cycle-audit: %s is not a cycle table" % path)
    return data


def is_memory(entry: dict) -> bool:
    stem = entry["mnemonic"].split(".")[0]
    return stem in MEMORY_MNEMONIC_STEMS


def memory_classes(table: dict) -> set[str]:
    out: set[str] = set()
    for entry in table["instructions"]:
        if is_memory(entry):
            out.update(entry.get("klass") or [])
    return out


def effective_minor_value(entry: dict, zeroed: set[str]):
    """Minor-layer figure for one row: 0 for a zeroed class, else the RTL
    figure.  ``None`` means the row is dynamic and carries no static figure."""
    if set(entry.get("klass") or []) & zeroed:
        return 0
    return entry.get("value")


def check_table(table: dict, zeroed: set[str]) -> list[str]:
    problems: list[str] = []
    derived = memory_classes(table)
    if derived != zeroed:
        problems.append(
            "zeroing policy %s != table memory classes %s"
            % (sorted(zeroed), sorted(derived)))
    for entry in table["instructions"]:
        if not is_memory(entry):
            continue
        value = effective_minor_value(entry, zeroed)
        if value != 0:
            problems.append("%s: Minor memory value %r (expected 0)"
                            % (entry["id"], value))
    return problems


def class_sums(table: dict, zeroed: set[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for entry in table["instructions"]:
        classes = entry.get("klass") or []
        value = effective_minor_value(entry, zeroed)
        rtl = entry.get("value")
        for klass in classes:
            slot = out.setdefault(klass, {"rtl": 0, "minor": 0,
                                          "static": 0, "ids": 0})
            slot["ids"] += 1
            if isinstance(rtl, int):
                slot["rtl"] += rtl
                slot["static"] += 1
            if isinstance(value, int):
                slot["minor"] += value
    return out


def parse_stats(path: Path) -> dict:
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
    """Count executed ids from the field trace (one JSON object per line)."""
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


def table_contribution(table: dict, zeroed: set[str], counts: Counter):
    """(non-memory extra cycles, memory contribution, dynamic skips).

    The non-memory figure mirrors ``ISA::extraExecLatency``: a static row with
    value V adds ``max(0, V-1)`` to the one-cycle execute placeholder.  Dynamic
    rows are skipped (their runtime parameters are not in the trace); the count
    is reported so the omission stays visible.
    """
    by_id = {entry["id"]: entry for entry in table["instructions"]}
    nonmem = 0
    mem = 0
    dynamic = 0
    for ident, n in counts.items():
        entry = by_id.get(ident)
        if entry is None:
            continue
        if is_memory(entry):
            value = effective_minor_value(entry, zeroed)
            mem += (value or 0) * n
            continue
        value = effective_minor_value(entry, zeroed)
        if not isinstance(value, int):
            dynamic += n
            continue
        nonmem += max(0, value - 1) * n
    return nonmem, mem, dynamic


RTL_CYCLE_RE = re.compile(r"cycle=(\d+)")


def parse_rtl_cycle(path: Path) -> int | None:
    cycles = RTL_CYCLE_RE.findall(path.read_text(encoding="utf-8",
                                                 errors="replace"))
    return int(cycles[-1]) if cycles else None


def report_table(table: dict, zeroed: set[str]) -> str:
    lines = ["class  ids  static  rtl_sum  minor_sum  ratio"]
    for klass, slot in sorted(class_sums(table, zeroed).items()):
        ratio = ("-" if not slot["rtl"]
                 else "%.2f" % (slot["minor"] / slot["rtl"]))
        lines.append("%-4s %4d %7d %8d %9d  %s"
                     % (klass, slot["ids"], slot["static"], slot["rtl"],
                        slot["minor"], ratio))
    return "\n".join(lines)


def run(args) -> int:
    table = load_table(Path(args.table))
    zeroed = set(args.zeroed_classes.split(",")) if args.zeroed_classes else set()
    problems = check_table(table, zeroed)
    print(report_table(table, zeroed))
    for problem in problems:
        print("[FAIL] %s" % problem)
    ok = not problems

    if args.stats_dir:
        stats = parse_stats(Path(args.stats_dir) / "stats.txt")
        if not stats:
            print("[FAIL] no stats in %s" % args.stats_dir)
            return 1
        counts = parse_trace(Path(args.trace)) if args.trace else Counter()
        nonmem, mem, dynamic = table_contribution(table, zeroed, counts)
        cycles = stats.get("system.cpu.numCycles")
        insts = stats.get("simInsts")
        memrefs = stats.get("system.cpu.executeStats0.numMemRefs")
        model = None if cycles is None else cycles + nonmem + mem
        rtl = None
        if args.rtl_cycle is not None:
            rtl = args.rtl_cycle
        elif args.rtl_log:
            rtl = parse_rtl_cycle(Path(args.rtl_log))
        cpi = (cycles / insts) if cycles and insts else None
        model_cpi = (model / insts) if model and insts else None
        rtl_cpi = (rtl / insts) if rtl and insts else None
        print("case              %s" % (args.case or Path(args.stats_dir).name))
        print("  numCycles       %s" % (cycles if cycles is not None else "-"))
        print("  simInsts        %s" % (insts if insts is not None else "-"))
        print("  data mem refs   %s" % (memrefs if memrefs is not None else "-"))
        print("  cycles/inst     %s" % ("%.3f" % cpi if cpi else "-"))
        print("  table non-mem   %d cycles (%d dynamic insts skipped)"
              % (nonmem, dynamic))
        print("  table memory    %d cycles" % mem)
        print("  model cycles    %s" % (model if model is not None else "-"))
        print("  model cycles/i  %s" % ("%.3f" % model_cpi if model_cpi else "-"))
        print("  RTL cycles      %s" % (rtl if rtl is not None else "-"))
        print("  RTL cycles/inst %s" % ("%.3f" % rtl_cpi if rtl_cpi else "-"))
        if cycles and rtl:
            print("  Minor/RTL ratio %.4f" % (cycles / rtl))
            if model is not None:
                print("  model/RTL ratio %.4f" % (model / rtl))
        if mem:
            print("[FAIL] memory rows contribute %d cycles "
                  "(double counting)" % mem)
            ok = False
        if args.json_out:
            Path(args.json_out).write_text(json.dumps({
                "case": args.case, "num_cycles": cycles, "sim_insts": insts,
                "mem_refs": memrefs, "cycles_per_inst": cpi,
                "table_non_memory": nonmem, "table_memory": mem,
                "dynamic_skipped": dynamic, "model_cycles": model,
                "rtl_cycles": rtl,
                "ratio_minor_over_rtl": (cycles / rtl) if cycles and rtl else None,
                "ratio_model_over_rtl": (model / rtl) if model and rtl else None,
            }, indent=1) + "\n", encoding="utf-8")

    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--table", default=str(DEFAULT_TABLE))
    ap.add_argument("--check", action="store_true",
                    help="audit the table only (same reachable FAIL path)")
    ap.add_argument("--zeroed-classes", default=",".join(DEFAULT_ZEROED),
                    help="Minor zeroing policy (default C,D,E); narrowing it "
                         "injects the double-count regression")
    ap.add_argument("--stats-dir", default="",
                    help="gem5 --outdir holding stats.txt")
    ap.add_argument("--trace", default="",
                    help="field-trace JSONL (pc/insn/id/...) for the id mix")
    ap.add_argument("--rtl-cycle", type=int, default=None,
                    help="RTL total cycle count for the same kernel")
    ap.add_argument("--rtl-log", default="",
                    help="chipyard log carrying `cycle=<n>` at SYS_EXIT")
    ap.add_argument("--case", default="")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()
    if not args.check and not args.stats_dir:
        ap.error("give --check or --stats-dir")
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
