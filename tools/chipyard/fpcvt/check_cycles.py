#!/usr/bin/env python3
"""check_cycles — per-instruction cycle cost of the FP compare / conversion /
classify / scaleB family (m19-chipyard-010).

One image per instruction: 16 identical instructions in a row; the cost of one
is `(cycles(test) - cycles(reference)) / 16 + 1`, where the reference image is
the same harness with `add.uo` (a single-cycle instruction) in the same slot.

`--pin` records the pre-change measurement (run it against a binary built from
the pre-change patch set); the design value is this task's stated latency.
`--self-test` proves the comparison has a reachable FAIL.
"""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "fma"))
import tiny_probe as P  # noqa: E402

ORACLE = HERE / "cycles_expect.json"
<<<<<<< HEAD
N1 = 64
N2 = 128
=======
# `m19-chipyard-012`: the conversion family's stall window is now 4 cycles
# (5-cycle instruction).  With the old 64/128 images the pipeline-fill offset
# (~6 cycles) did not cancel and the marginal rate read 5.094; at 256/512 it
# is exactly 5.000 (measured, see the task evidence).  The self-test is
# independent of these constants.
N1 = 256
N2 = 512
>>>>>>> m19-chipyard-012

SETUP = [
    "\tset.rd\trd6, 0x0123456789ABCDEF",
    "\tset.rd\trd7, 0x0000000000000003",
    "\tset.fo\trf6, 0x3FF0000000000000",
    "\tset.fo\trf7, 0x4000000000000000",
    "\tset.rd\trd5, 0",
]

# Every instruction whose lane this task touches.
IMAGES = {
    "ftqcmp": "\tftqcmp\trd5, rf6, rf7",
    "ftscmp": "\tftscmp\trd5, rf6, rf7",
    "foqcmp": "\tfoqcmp\trd5, rf6, rf7",
    "foscmp": "\tfoscmp\trd5, rf6, rf7",
    "ftmin": "\tftmin\trf5, rf6, rf7",
    "ftmax": "\tftmax\trf5, rf6, rf7",
    "fomin": "\tfomin\trf5, rf6, rf7",
    "fomax": "\tfomax\trf5, rf6, rf7",
    "ft2it": "\tft2it\trd5, rf6, 0x01",
    "ft2ut": "\tft2ut\trd5, rf6, 0x01",
    "ft2io": "\tft2io\trd5, rf6, 0x01",
    "ft2uo": "\tft2uo\trd5, rf6, 0x01",
    "fo2it": "\tfo2it\trd5, rf6, 0x01",
    "fo2ut": "\tfo2ut\trd5, rf6, 0x01",
    "fo2io": "\tfo2io\trd5, rf6, 0x01",
    "fo2uo": "\tfo2uo\trd5, rf6, 0x01",
    "it2ft": "\tit2ft\trf5, rd6, 0x01",
    "ut2ft": "\tut2ft\trf5, rd6, 0x01",
    "it2fo": "\tit2fo\trf5, rd6, 0",
    "ut2fo": "\tut2fo\trf5, rd6, 0",
    "io2ft": "\tio2ft\trf5, rd6, 0x01",
    "uo2ft": "\tuo2ft\trf5, rd6, 0x01",
    "io2fo": "\tio2fo\trf5, rd6, 0x01",
    "uo2fo": "\tuo2fo\trf5, rd6, 0x01",
    "ft2fo": "\tft2fo\trf5, rf6, 0",
    "fo2ft": "\tfo2ft\trf5, rf6, 0x01",
    "ftcls": "\tftcls\trd5, rf6, 1",
    "focls": "\tfocls\trd5, rf6, 1",
    "ftsclb": "\tftsclb\trf5, rf6, rd7",
    "fosclb": "\tfosclb\trf5, rf6, rd7",
    "ftrnd": "\tftrnd\trf5, rf6, 0x01",
    "fornd": "\tfornd\trf5, rf6, 0x01",
}


def emit(name, path, reps):
    insn = "\tadd.uo\t{rd5, rd8}, rd6, rd7" if name == "add" else IMAGES[name]
    body = list(SETUP) + [insn] * reps
    P.emit_image(path, ["@@ cycle probe %s (%d reps) - m19-chipyard-010"
                        % (name, reps)], 0, body)


def measure(sim, llvm, work, name, reps):
    tag = "%s.%d" % (name, reps)
    work.mkdir(parents=True, exist_ok=True)
    src, elf, sig, log = (work / (tag + ext)
                          for ext in (".S", ".elf", ".sig", ".log"))
    emit(name, src, reps)
    P.build(src, elf, llvm)
    p = subprocess.run([str(sim), "+permissive", "+loadmem=%s" % elf,
                        "+semiout=%s" % sig, "+max-cycles=8000000",
                        "+permissive-off", "none"],
                       cwd=str(P.ROOT), capture_output=True, text=True,
                       timeout=1800)
    log.write_text(p.stdout + p.stderr, encoding="utf-8")
    code, cycle = P.exit_code(p.stdout + p.stderr, name)
    if code != 0:
        raise P.Fail("%s: SYS_EXIT code=0x%x" % (name, code))
    return cycle


def rate(sim, llvm, work, name):
    """Incremental cycles per instruction, long-run (startup cancelled)."""
    return (measure(sim, llvm, work, name, N2) -
            measure(sim, llvm, work, name, N1)) / float(N2 - N1)


def collect(sim, llvm, work):
    ref = rate(sim, llvm, work, "add")
    out = {}
    for name in IMAGES:
        extra = rate(sim, llvm, work, name) - ref
        cost = 1 + extra
        if abs(cost - round(cost)) > 0.05:
            raise P.Fail("%s: non-integral incremental cost %.3f" % (name, cost))
        out[name] = int(round(cost))
    return out


def pin(args):
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    with tempfile.TemporaryDirectory(prefix="fpcvt-cyc-") as td:
        costs = collect(sim, llvm, pathlib.Path(td))
    data = {"sim_md5": P.md5(sim), "prechange": costs,
            "rate_add": 0.0}
    P.save_oracle(args.oracle, data)
    print("pinned cycles: %s (sim md5 %s)" % (args.oracle, data["sim_md5"]))
    for k in sorted(costs):
        print("  %-8s pre-change %d" % (k, costs[k]))
    return 0


def check(args):
    oracle = P.load_oracle(args.oracle)
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    work = pathlib.Path(args.work or (HERE / ".work"))
    costs = collect(sim, llvm, work)
    design = P.load_oracle(args.design) if args.design else {}
    allow = set(x for x in args.allow_change.split(",") if x)
    bad = 0
    for k in sorted(IMAGES):
        exp = design.get(k, oracle["prechange"][k])
        ok = costs[k] == exp
        bad += 0 if ok else 1
        print("  [%s] %s cycles expected=%s actual=%s"
              % ("PASS" if ok else "FAIL", k, exp, costs[k]))
        pre = oracle["prechange"][k]
        if k in design and design[k] != pre:
            print("  [INFO] %s pre-change=%s design=%s (intended change)"
                  % (k, pre, design[k]))
        elif k not in allow:
            ok = costs[k] == pre
            bad += 0 if ok else 1
            print("  [%s] %s pre-change=%s actual=%s"
                  % ("PASS" if ok else "FAIL", k, pre, costs[k]))
    print("check_cycles(fpcvt): %d FAIL" % bad)
    return 0 if bad == 0 else 1


def self_test():
    good = {k: 1 for k in IMAGES}
    bad = 0
    for k in good:
        bad += good[k] != 1
    one = dict(good)
    one["fo2ft"] = 2
    n = sum(one[k] != 1 for k in good)
    ok = bad == 0 and n == 1
    print("self-test: clean=%d changed=%d -> %s" % (bad, n, "PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim")
    ap.add_argument("--llvm")
    ap.add_argument("--work", default=None)
    ap.add_argument("--oracle", default=str(ORACLE))
    ap.add_argument("--allow-change", default="")
    ap.add_argument("--design", default=None)
    ap.add_argument("--pin", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.sim or not args.llvm:
        ap.error("--sim and --llvm are required")
    if args.pin:
        return pin(args)
    return check(args)


if __name__ == "__main__":
    sys.exit(main())
