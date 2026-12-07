#!/usr/bin/env python3
"""check_cycles — per-instruction cycle cost for the FP add/mul/FMA families
(m21-chipyard-003).

Two independent measurements of the same images:

  * `retired`: 16 identical instructions in a row; the cost of one is
    `(cycles(test) - cycles(reference)) / 16 + 1`, where the reference image is
    the *same* harness with `add.si` (a single-cycle instruction; `add.uo` is now 2 cycles because both destinations are real) in the same
    slot.
  * `trace`: the core's own `fpadd` / `fpmul` / `fma` start and `*-done` lines,
    which report the write-back cycle of one instruction.

Criteria:
  * every measured cost equals the pinned/design value,
  * the two measurements of every multi-cycle instruction agree,
  * the pipeline depth is the design parameter of this task (`ADD_LATENCY`,
    `MUL_LATENCY`, `FMA_LATENCY`), and
  * `ftdiv`/`fodiv` did not regress: their pinned value is the pre-change one.

`--pin` records the pre-change measurements plus the design values; it must be
run on a binary built from the pre-change patch set.

Usage:
  check_cycles.py --sim SIM --llvm LLVMBIN [--work DIR]
  check_cycles.py --pin --sim PRE_CHANGE_SIM --llvm LLVMBIN --oracle FILE
  check_cycles.py --self-test
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "fma"))
import tiny_probe as P  # noqa: E402

ORACLE = HERE / "cycles_expect.json"
REPS = 16
ADD_LATENCY = 6          # WumingAddRecFN.Latency (pipeline stages)
MUL_LATENCY = 6          # WumingMulRecFN.Latency
FMA_LATENCY = 9          # WumingMulAddRecFN.Latency (rounding split in three)
ADD_COST = ADD_LATENCY + 1
MUL_COST = MUL_LATENCY + 1
FMA_COST = FMA_LATENCY + 2  # EXEC + sFmaSrc + the pipeline (m19-chipyard-013)

SETUP = [
    "\tset.rd\trd6, 0x0123456789ABCDEF",
    "\tset.rd\trd7, 0xFEDCBA9876543210",
    "\tset.rd\trd8, 0x0000000000000003",
    "\tset.fo\trf6, 0x0123456789ABCDEF",
    "\tset.fo\trf7, 0xFEDCBA9876543210",
    "\tset.fo\trf8, 0x0000000000000003",
]

IMAGES = {
    "add": "\tadd.si\trd5, 0",
    "ftadd": "\tftadd\trf5, rf6, rf7",
    "ftsub": "\tftsub\trf5, rf6, rf7",
    "foadd": "\tfoadd\trf5, rf6, rf7",
    "fosub": "\tfosub\trf5, rf6, rf7",
    "ftmul": "\tftmul\trf5, rf6, rf7",
    "fomul": "\tfomul\trf5, rf6, rf7",
    "ftfma": "\tftfma\trf5, rf6, rf7, rf8",
    "fofma": "\tfofma\trf5, rf6, rf7, rf8",
    "ftdiv": "\tftdiv\trf5, rf6, rf7",
    "fodiv": "\tfodiv\trf5, rf6, rf7",
}

TRACE_RE = {
    "fpadd": re.compile(r"WumingCore: fpadd ip=\S+ .*cycle=\s*(\d+)"),
    "fpadd-done": re.compile(r"WumingCore: fpadd-done .*cycle=\s*(\d+)"),
    "fpmul": re.compile(r"WumingCore: fpmul ip=\S+ .*cycle=\s*(\d+)"),
    "fpmul-done": re.compile(r"WumingCore: fpmul-done .*cycle=\s*(\d+)"),
    "fma": re.compile(r"WumingCore: fma ip=\S+ .*cycle=\s*(\d+)"),
    "fma-done": re.compile(r"WumingCore: fma-done .*cycle=\s*(\d+)"),
    "fpslow": re.compile(r"WumingCore: fpslow ip=\S+ .*cycle=\s*(\d+)"),
    "fpslow-done": re.compile(r"WumingCore: fpslow-done .*cycle=\s*(\d+)"),
}

ADD_KINDS = ("ftadd", "ftsub", "foadd", "fosub")
MUL_KINDS = ("ftmul", "fomul")
FMA_KINDS = ("ftfma", "fofma")
DIV_KINDS = ("ftdiv", "fodiv")


def emit(name, path):
    insn = IMAGES[name]
    body = list(SETUP) + [insn] * REPS
    P.emit_image(path, ["@@ cycle probe %s (%d reps) - m21-chipyard-003"
                        % (name, REPS)], 0, body)


def measure(sim, llvm, work, name):
    work.mkdir(parents=True, exist_ok=True)
    src, elf, sig, log = (work / (name + ext)
                          for ext in (".S", ".elf", ".sig", ".log"))
    emit(name, src)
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


def trace_cost(text, kind):
    start = TRACE_RE[kind].findall(text)
    done = TRACE_RE[kind + "-done"].findall(text)
    if not start or not done or len(start) != len(done):
        raise P.Fail("trace %s: %d start / %d done lines"
                     % (kind, len(start), len(done)))
    costs = {int(d) - int(s) + 1 for s, d in zip(start, done)}
    if len(costs) != 1:
        raise P.Fail("trace %s: non-constant cost %s" % (kind, sorted(costs)))
    return costs.pop()


def trace_kind(name):
    if name in ADD_KINDS:
        return "fpadd"
    if name in MUL_KINDS:
        return "fpmul"
    if name in FMA_KINDS:
        return "fma"
    if name in DIV_KINDS:
        return "fpslow"
    return None


def collect(sim, llvm, work, pinning=False):
    cyc, traces = {}, {}
    for name in IMAGES:
        cycle, text = measure(sim, llvm, work, name)
        cyc[name] = cycle
        kind = trace_kind(name)
        if kind is None:
            continue
        try:
            traces[name] = trace_cost(text, kind)
        except P.Fail:
            if not pinning:
                raise
    out = {}
    for name in IMAGES:
        if name == "add":
            out[name] = 1
        else:
            delta = cyc[name] - cyc["add"]
            if delta % REPS:
                raise P.Fail("%s: cycle delta %d not a multiple of %d"
                             % (name, delta, REPS))
            out[name] = delta // REPS + 1
    return out, traces, cyc


DESIGN = {"ftadd": ADD_COST, "ftsub": ADD_COST, "foadd": ADD_COST,
          "fosub": ADD_COST, "ftmul": MUL_COST, "fomul": MUL_COST,
          "ftfma": FMA_COST, "fofma": FMA_COST}


def pin(args):
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    with __import__("tempfile").TemporaryDirectory(prefix="cyc-oracle-") as td:
        costs, traces, raw = collect(sim, llvm, pathlib.Path(td), pinning=True)
    prechange = dict(costs)
    costs.update(DESIGN)
    traces.pop("ftadd", None)
    traces.pop("foadd", None)
    data = {"sim_md5": P.md5(sim), "cost": costs, "prechange": prechange,
            "trace": traces, "exit": raw}
    P.save_oracle(args.oracle, data)
    print("pinned cycles: %s (sim md5 %s)" % (args.oracle, data["sim_md5"]))
    for k in sorted(costs):
        print("  %-8s %d cycles (pre-change %d)"
              % (k, costs[k], prechange.get(k, -1)))
    return 0


def check(args):
    oracle = P.load_oracle(args.oracle)
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    work = pathlib.Path(args.work or (HERE / ".work"))
    costs, traces, _raw = collect(sim, llvm, work)
    bad = 0

    def chk(name, ok, expected, actual):
        nonlocal bad
        if not ok:
            bad += 1
        print("  [%s] %s expected=%s actual=%s"
              % ("PASS" if ok else "FAIL", name, expected, actual))

    for k in sorted(costs):
        chk("%s cycles" % k, costs[k] == oracle["cost"][k], oracle["cost"][k],
            costs[k])
    for k in sorted(IMAGES):
        if k == "add":
            continue
        expected = DESIGN.get(k, oracle["prechange"].get(k))
        if k in DESIGN or k in DIV_KINDS:
            chk("%s trace present" % k, k in traces, "a start/done pair",
                k in traces)
        if k in traces:
            chk("%s trace == retired" % k, traces[k] == costs[k], costs[k],
                traces[k])
    for k in sorted(DESIGN):
        chk("%s pipeline depth" % k, costs[k] == DESIGN[k], DESIGN[k], costs[k])
    print("check_cycles: %d FAIL (%s)" % (bad, ", ".join(
        "%s=%d" % (k, costs[k]) for k in sorted(costs))))
    return 0 if bad == 0 else 1


def self_test():
    good_cost = dict((k, 1) for k in IMAGES)
    good_cost.update(DESIGN)
    good_cost.update({"ftdiv": 28, "fodiv": 57})
    good_trace = dict((k, good_cost[k]) for k in ADD_KINDS + MUL_KINDS +
                      FMA_KINDS + DIV_KINDS)
    bad = 0

    def one(costs, traces, label, expect_bad):
        nonlocal bad
        n = 0
        for k in sorted(costs):
            n += costs[k] != good_cost[k]
        for k in sorted(traces):
            n += (k not in good_trace) or traces[k] != costs[k]
        for k in DESIGN:
            n += costs[k] != DESIGN[k]
        print("  self-test: %-30s -> %d FAIL" % (label, n))
        if n != expect_bad:
            print("  SELF-TEST FAILED: expected %d" % expect_bad)
            bad += 1

    one(dict(good_cost), dict(good_trace), "clean copy", 0)
    short = dict(good_cost, ftadd=ADD_COST - 1)
    one(short, dict(good_trace), "one add stage less", 3)
    reg = dict(good_cost, fodiv=58)
    one(reg, dict(good_trace), "div regression", 2)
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
