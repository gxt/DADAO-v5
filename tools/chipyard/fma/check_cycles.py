#!/usr/bin/env python3
"""check_cycles — per-instruction cycle cost (m21-chipyard-002).

Two independent measurements of the same images:

  * `retired`: 16 identical instructions in a row; the cost of one is
    `(cycles(test) - cycles(reference)) / 16 + 1`, where the reference image is
    the *same* harness with `add.si` (a single-cycle instruction; `add.uo` is now 2 cycles because both destinations are real) in the same
    slot.  This nets out fetch/exit overhead without assuming any number.
  * `trace`: the core's own `fma` / `fma-done` (and `fpslow` / `fpslow-done`)
    trace lines, which report the start and the write-back cycle of one
    instruction.  Only meaningful for the multi-cycle units.

Criteria (the pinned file records the values; `--pin` on the **pre-change**
binary fixes the instructions this task must not change):
  * every measured cost equals the pinned value, and
  * the two measurements of the multi-cycle instructions agree, and
  * `ftfma`/`fofma` cost exactly `WumingMulAddRecFN.Latency + 1` (the pipeline
    depth is a design parameter of this task, not a measurement to be
    discovered), and
  * `ftdiv`/`fodiv` did not regress: their pinned value is the pre-change one.

Usage:
  check_cycles.py --sim SIM --llvm LLVMBIN [--work DIR]
  check_cycles.py --pin --sim PRE_CHANGE_SIM --llvm LLVMBIN --oracle FILE
  check_cycles.py --self-test
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tiny_probe as P  # noqa: E402

ORACLE = HERE / "cycles_expect.json"
REPS = 16
LATENCY = 9              # WumingMulAddRecFN.Latency (pipeline stages)
FMA_COST = LATENCY + 2   # EXEC + sFmaSrc + the pipeline (m19-chipyard-013)

# Every image shares byte-identical setup code, so `cycles(test) - cycles(ref)`
# isolates the instruction itself: the immediate-load expansions (`set.rd` /
# `set.fo`) differ in length from value to value, which is why the operands are
# the same everywhere.
SETUP = [
    "\tset.rd\trd6, 0x0123456789ABCDEF",
    "\tset.rd\trd7, 0xFEDCBA9876543210",
    "\tset.rd\trd8, 0x0000000000000003",
    "\tset.fo\trf6, 0x0123456789ABCDEF",
    "\tset.fo\trf7, 0xFEDCBA9876543210",
    "\tset.fo\trf8, 0x0000000000000003",
]

# name -> the repeated instruction
IMAGES = {
    "add": "\tadd.si\trd5, 0",
    "mul.uo": "\tmul.uo\t{rd5, rd8}, rd6, rd7",
    "mul.uw": "\tmul.uw\trd5, rd6, rd7",
    "ftfma": "\tftfma\trf5, rf6, rf7, rf8",
    "fofma": "\tfofma\trf5, rf6, rf7, rf8",
    "ftdiv": "\tftdiv\trf5, rf6, rf7",
    "fodiv": "\tfodiv\trf5, rf6, rf7",
}

TRACE_RE = {
    "fma": re.compile(r"WumingCore: fma ip=\S+ .*cycle=\s*(\d+)"),
    "fma-done": re.compile(r"WumingCore: fma-done .*cycle=\s*(\d+)"),
    "fpslow": re.compile(r"WumingCore: fpslow ip=\S+ .*cycle=\s*(\d+)"),
    "fpslow-done": re.compile(r"WumingCore: fpslow-done .*cycle=\s*(\d+)"),
}


def emit(name, path):
    insn = IMAGES[name]
    body = list(SETUP) + [insn] * REPS
    P.emit_image(path, ["@@ cycle probe %s (%d reps) - m21-chipyard-002"
                        % (name, REPS)], 0, body)


def measure(sim, llvm, work, name):
    work.mkdir(parents=True, exist_ok=True)
    src, elf, sig, log = (work / (name + ext) for ext in (".S", ".elf", ".sig", ".log"))
    emit(name, src)
    P.build(src, elf, llvm)
    import subprocess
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


def trace_cost(text, which):
    start = TRACE_RE["fma" if which == "fma" else "fpslow"].findall(text)
    done = TRACE_RE["fma-done" if which == "fma" else "fpslow-done"].findall(text)
    if not start or not done or len(start) != len(done):
        raise P.Fail("trace: %d start / %d done lines" % (len(start), len(done)))
    costs = {int(d) - int(s) + 1 for s, d in zip(start, done)}
    if len(costs) != 1:
        raise P.Fail("trace: non-constant cost %s" % sorted(costs))
    return costs.pop()


def collect(sim, llvm, work, args_pin=False):
    cyc = {}
    traces = {}
    for name in IMAGES:
        cycle, text = measure(sim, llvm, work, name)
        cyc[name] = cycle
        if name in ("ftfma", "fofma"):
            # The pre-change binary has no `fma`/`fma-done` trace lines (they
            # are added by this task), so pinning tolerates their absence.
            try:
                traces[name] = trace_cost(text, "fma")
            except P.Fail:
                if not args_pin:
                    raise
        elif name in ("ftdiv", "fodiv"):
            traces[name] = trace_cost(text, "fpslow")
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


def pin(args):
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    with __import__("tempfile").TemporaryDirectory(prefix="cyc-oracle-") as td:
        costs, traces, raw = collect(sim, llvm, pathlib.Path(td), args_pin=True)
    # The fused multiply-add is *meant* to change in this task: its pinned cost
    # is the design's fixed latency, not the pre-change measurement.  Every
    # other entry is the pre-change measurement and must not move.
    costs["ftfma"] = costs["fofma"] = FMA_COST
    traces.pop("ftfma", None)
    traces.pop("fofma", None)
    data = {"sim_md5": P.md5(sim), "cost": costs, "trace": traces, "exit": raw}
    P.save_oracle(args.oracle, data)
    print("pinned cycles: %s (sim md5 %s)" % (args.oracle, data["sim_md5"]))
    for k in sorted(costs):
        print("  %-8s %d cycles" % (k, costs[k]))
    return 0


def check(args):
    oracle = P.load_oracle(args.oracle)
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    work = pathlib.Path(args.work or (P.ROOT / ".work/cyc-check"))
    costs, traces, raw = collect(sim, llvm, work)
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
    for k in ("ftfma", "fofma", "ftdiv", "fodiv"):
        chk("%s trace present" % k, k in traces, "a start/done pair", k in traces)
    for k in sorted(traces):
        chk("%s trace == retired" % k, traces[k] == costs[k], costs[k], traces[k])
    for k in ("ftfma", "fofma"):
        chk("%s pipeline depth" % k, costs[k] == FMA_COST, FMA_COST, costs[k])
    print("check_cycles: %d FAIL (%s)" % (bad, ", ".join(
        "%s=%d" % (k, costs[k]) for k in sorted(costs))))
    return 0 if bad == 0 else 1


def self_test():
    good = {"cost": dict((k, 1) for k in IMAGES),
            "trace": {"ftfma": FMA_COST, "fofma": FMA_COST}, "exit": {}}
    good["cost"].update({"ftfma": FMA_COST, "fofma": FMA_COST, "ftdiv": 27,
                         "fodiv": 56})
    bad = 0

    def one(costs, traces, label, expect_bad):
        nonlocal bad
        n = 0
        for k in sorted(costs):
            n += costs[k] != good["cost"][k]
        for k in sorted(traces):
            n += traces[k] != costs[k]
        for k in ("ftfma", "fofma"):
            n += costs[k] != FMA_COST
        print("  self-test: %-28s -> %d FAIL" % (label, n))
        if n != expect_bad:
            print("  SELF-TEST FAILED: expected %d" % expect_bad)
            bad += 1

    one(dict(good["cost"]), dict(good["trace"]), "clean copy", 0)
    short = dict(good["cost"], ftfma=FMA_COST - 1, fofma=FMA_COST - 1)
    one(short, {"ftfma": FMA_COST - 1}, "one stage less", 4)
    reg = dict(good["cost"], fodiv=57)
    one(reg, dict(good["trace"]), "div regression", 1)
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
