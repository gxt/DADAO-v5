#!/usr/bin/env python3
"""check_mul_cycles — per-instruction cycle cost of the integer multiplier
(m21-chipyard-006).

The multiplier left the single-cycle ALU cone: `WumingMul` is a fixed-latency
pipeline started in `EXEC`, and the core writes its result back in the `done`
cycle, so every `mul.*` form costs `Latency + 1` cycles.

Measurement: one probe image per form holds `REPS` identical instructions in a
row.  The core's *generic* `exec ip=... inst=... cycle=...` trace (present
before and after this task) gives the cycle of every retired instruction, so
the block's cadence `(cycle[REPS] - cycle[0]) / REPS` is the instruction's
cost, measured with the same instrument on the pre-change and the new binary
and on identical image bytes.

Why not a plain "total cycles vs an `add.uo` reference image" difference: the
images end with signature stores whose completion varies by a few cycles
depending on how far ahead the fetch stream ran when the block ended (measured
+84 instead of +80 at 16 reps), so a whole-image difference is not exact.  The
in-block cadence is, and it is cross-checked against the unit's own
`mul`/`mul-done` trace.

Criteria:
  * the block cadence of every form equals the pinned/design value,
  * the `mul`/`mul-done` trace reports the same cost (write-back in `done`),
  * the reference image (`add.uo`, unchanged by this task) still has cadence 1.

`--pin` records the pre-change cadence (1 for every form; no `mul` trace lines
existed) plus the design value; it must run on a binary built from the
pre-change patch set.

Usage:
  check_mul_cycles.py --sim SIM --llvm LLVMBIN [--work DIR]
  check_mul_cycles.py --pin --sim PRE_CHANGE_SIM --llvm LLVMBIN --oracle FILE
  check_mul_cycles.py --self-test
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "fma"))
sys.path.insert(0, str(HERE))
import tiny_probe as P  # noqa: E402

ORACLE = HERE / "mul_cycles_expect.json"
REPS = 16
MUL_LATENCY = 5          # WumingMul stage registers (m21-chipyard-006)
MUL_COST = MUL_LATENCY + 1       # single-destination forms
MUL_DUAL_COST = MUL_LATENCY + 2  # two real destinations: + sDual (013)
DESIGN = {k: MUL_COST for k in ("mul.uw", "mul.sw", "mul.ut", "mul.st", "mul.ub", "mul.sb")}
DESIGN.update({"mul.uo": MUL_DUAL_COST, "mul.so": MUL_DUAL_COST})

SETUP = [
    "\tset.rd\trd6, 0x0123456789ABCDEF",
    "\tset.rd\trd7, 0xFEDCBA9876543210",
    "\tset.rd\trd5, 0x0",
    "\tset.rd\trd8, 0x0",
]

REFERENCE = "\tadd.si\trd5, 0"

IMAGES = {
    "mul.uo": "\tmul.uo\t{rd5, rd8}, rd6, rd7",
    "mul.so": "\tmul.so\t{rd5, rd8}, rd6, rd7",
    "mul.uw": "\tmul.uw\trd5, rd6, rd7",
    "mul.sw": "\tmul.sw\trd5, rd6, rd7",
    "mul.ut": "\tmul.ut\trd5, rd6, rd7",
    "mul.st": "\tmul.st\trd5, rd6, rd7",
    "mul.ub": "\tmul.ub\trd5, rd6, rd7",
    "mul.sb": "\tmul.sb\trd5, rd6, rd7",
}

EXEC_RE = re.compile(
    r"WumingCore: exec ip=0x([0-9a-fA-F]+) inst=0x([0-9a-fA-F]+) cycle=\s*(\d+)")
TRACE_START = re.compile(r"WumingCore: mul ip=\S+ .*cycle=\s*(\d+)")
TRACE_DONE = re.compile(r"WumingCore: mul-done .*cycle=\s*(\d+)")


def emit(name, insn, path):
    body = list(SETUP) + [insn] * REPS
    P.emit_image(path, ["@@ cycle probe %s (%d reps) - m21-chipyard-006"
                        % (name, REPS)], 0, body)


def measure(sim, llvm, work, name, insn):
    work.mkdir(parents=True, exist_ok=True)
    src, elf, sig, log = (work / (name + ext)
                          for ext in (".S", ".elf", ".sig", ".log"))
    emit(name, insn, src)
    P.build(src, elf, llvm)
    p = subprocess.run([str(sim), "+permissive", "+verbose", "+loadmem=%s" % elf,
                        "+semiout=%s" % sig, "+max-cycles=8000000",
                        "+permissive-off", "none"],
                       cwd=str(P.ROOT), capture_output=True, text=True,
                       timeout=1800)
    log.write_text(p.stdout + p.stderr, encoding="utf-8")
    code, cycle = P.exit_code(p.stdout + p.stderr, name)
    if code != 0:
        raise P.Fail("%s: SYS_EXIT code=0x%x" % (name, code))
    return cycle, p.stdout + p.stderr


def block_cadence(text, name):
    """(cost, cycles) of the `REPS`-instruction block from the `exec` trace."""
    seq = [(int(ip, 16), inst, int(cyc))
           for ip, inst, cyc in EXEC_RE.findall(text)]
    runs = []
    i = 0
    while i < len(seq):
        j = i
        while (j + 1 < len(seq) and seq[j + 1][1] == seq[i][1] and
               seq[j + 1][0] == seq[j][0] + 4):
            j += 1
        runs.append((i, j))
        i = j + 1
    cand = [(i, j) for i, j in runs if j - i + 1 == REPS]
    if len(cand) != 1:
        raise P.Fail("%s: %d instruction runs of length %d (expected exactly 1)"
                     % (name, len(cand), REPS))
    i, j = cand[0]
    if j + 1 >= len(seq):
        raise P.Fail("%s: block is the last instruction of the image" % name)
    span = seq[j + 1][2] - seq[i][2]
    if span % REPS:
        raise P.Fail("%s: block span %d cycles not a multiple of %d"
                     % (name, span, REPS))
    return span // REPS, [c for _, _, c in seq[i:j + 1]]


def trace_cost(text, name):
    start = TRACE_START.findall(text)
    done = TRACE_DONE.findall(text)
    if len(start) != REPS or len(done) != REPS:
        raise P.Fail("%s: %d start / %d done trace lines (expected %d)"
                     % (name, len(start), len(done), REPS))
    costs = {int(d) - int(s) + 1 for s, d in zip(start, done)}
    if len(costs) != 1:
        raise P.Fail("%s: non-constant cost %s" % (name, sorted(costs)))
    return costs.pop()


def collect(sim, llvm, work, pinning=False):
    costs = {}
    traces = {}
    blocks = {}
    for name, insn in [("ref", REFERENCE)] + list(IMAGES.items()):
        cycle, text = measure(sim, llvm, work, name, insn)
        cost, block = block_cadence(text, name)
        costs[name] = cost
        blocks[name] = (cycle, block)
        if name == "ref":
            continue
        try:
            traces[name] = trace_cost(text, name)
        except P.Fail:
            if not pinning:
                raise
    return costs, traces, blocks


def pin(args):
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    work = pathlib.Path(args.work or (HERE / ".work-pin"))
    costs, _traces, blocks = collect(sim, llvm, work, pinning=True)
    data = {"sim_md5": P.md5(sim), "prechange": costs,
            "cost": dict(DESIGN), "latency": MUL_LATENCY,
            "reps": REPS, "exit": {k: v[0] for k, v in blocks.items()}}
    P.save_oracle(args.oracle, data)
    print("pinned mul cycles: %s (sim md5 %s)" % (args.oracle, data["sim_md5"]))
    for k in sorted(costs):
        print("  %-8s pre-change %d -> design %s"
              % (k, costs[k], data["cost"].get(k, "unchanged")))
    return 0


def check(args):
    oracle = P.load_oracle(args.oracle)
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    work = pathlib.Path(args.work or (HERE / ".work"))
    costs, traces, _blocks = collect(sim, llvm, work)
    bad = 0

    def chk(name, ok, expected, actual):
        nonlocal bad
        if not ok:
            bad += 1
        print("  [%s] %s expected=%s actual=%s"
              % ("PASS" if ok else "FAIL", name, expected, actual))

    for name in sorted(IMAGES):
        chk("%s cycles" % name, costs[name] == oracle["cost"][name],
            oracle["cost"][name], costs[name])
        # The `mul` trace covers the pipeline through `done`; a dual form's
        # second half is the extra `sDual` cycle after `done` (m19-chipyard-013).
        want_trace = costs[name] - (1 if name in ("mul.uo", "mul.so") else 0)
        chk("%s trace == block cadence" % name, traces.get(name) == want_trace,
            want_trace, traces.get(name))
        chk("%s pipeline depth" % name, costs[name] == DESIGN[name], DESIGN[name],
            costs[name])
    chk("ref image (add.si) unchanged", costs["ref"] == oracle["prechange"]["ref"],
        oracle["prechange"]["ref"], costs["ref"])
    print("check_mul_cycles: %d FAIL (pre-change %s; now %s)"
          % (bad, ", ".join("%s=%d" % (k, oracle["prechange"][k])
                            for k in sorted(oracle["prechange"])),
             ", ".join("%s=%d" % (k, costs[k]) for k in sorted(costs))))
    return 0 if bad == 0 else 1


def self_test():
    good = dict(DESIGN)
    good["ref"] = 1
    bad = 0

    def one(label, costs, traces, expect_bad):
        nonlocal bad
        n = 0
        for k in sorted(IMAGES):
            n += costs[k] != DESIGN[k]
            n += traces.get(k) != costs[k]
        n += costs["ref"] != 1
        print("  self-test: %-30s -> %d FAIL" % (label, n))
        if n != expect_bad:
            print("  SELF-TEST FAILED: expected %d" % expect_bad)
            bad += 1

    one("clean copy", dict(good), dict(good), 0)
    one("one stage less", dict(good, **{"mul.so": DESIGN["mul.so"] - 1}),
        dict(good), 2)
    one("trace regression", dict(good), dict(good, **{"mul.ub": DESIGN["mul.ub"] + 1}), 1)
    one("add.uo moved", dict(good, ref=2), dict(good), 1)
    print("SELF-TEST %s" % ("PASS" if bad == 0 else "FAIL"))
    return 0 if bad == 0 else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim")
    ap.add_argument("--llvm")
    ap.add_argument("--work", default=None)
    ap.add_argument("--oracle", default=str(ORACLE))
    ap.add_argument("--pin", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.sim or not args.llvm:
        ap.error("--sim and --llvm are required")
    return pin(args) if args.pin else check(args)


if __name__ == "__main__":
    sys.exit(main())
