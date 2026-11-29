#!/usr/bin/env python3
"""check_mul — integer multiply independent verdict (m19-chipyard-007).

The integer multiplier is *not* pipelined by this task unless the synthesis
report puts it on the critical path; this check is the functional / cycle
baseline that proves the claim "integer multiply is unchanged" either way.

Observed on the Kaiwu-Tiny Verilator harness:
  A. one probe image per form (`gen_mul_probe.py`): 40 operand pairs each, the
     architectural result slots (128-bit hi/lo for `mul.uo`/`mul.so`, the
     extended low-width product for the narrow forms);
  B. the `mul.*` instruction images of the 04/08/09/10 books.

Criteria:
  A1 probe slots == plain integer arithmetic (spec/SimRISC-04 §1);
  A2 probe slots == the pinned pre-change oracle;
  B  inst signature streams byte-identical to the pinned oracle;
  C  every run exits `SYS_EXIT(0)`.

`--pin` is the only writing mode (run it on the pre-change binary).

Usage:
  check_mul.py --sim SIM --llvm LLVMBIN [--work DIR] [--jobs N]
  check_mul.py --pin --sim PRE_CHANGE_SIM --llvm LLVMBIN --oracle FILE
  check_mul.py --self-test
"""
from __future__ import annotations

import argparse
import concurrent.futures
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "fma"))
sys.path.insert(0, str(HERE))
import check_fma as CF  # noqa: E402  (Tally + the inst-image runner)
import gen_mul_probe as G  # noqa: E402
import tiny_probe as P  # noqa: E402

ORACLE = HERE / "mul_oracle.json"
INST_LDS = P.ROOT / "tests/ee-tiny/tests_inst_tiny.lds"
INST_IMAGES = (
    ("04-arith-logic-octa", "mul.uo_rrrr_rd"),
    ("04-arith-logic-octa", "mul.so_rrrr_rd"),
    ("09-arith-logic-wyde", "mul.uw_orrr_rd"),
    ("09-arith-logic-wyde", "mul.sw_orrr_rd"),
    ("08-arith-logic-tetra", "mul.ut_orrr_rd"),
    ("08-arith-logic-tetra", "mul.st_orrr_rd"),
    ("10-arith-logic-byte", "mul.ub_orrr_rd"),
    ("10-arith-logic-byte", "mul.sb_orrr_rd"),
)


def expected_slots(klass):
    out = []
    for a, b in G.vectors(klass):
        out += G.expected(klass, a, b)
    return out


def run_inst(sim, llvm, work, book, name):
    work.mkdir(parents=True, exist_ok=True)
    src = P.ROOT / "tests/inst" / book / (name + ".S")
    elf = work / (name + ".elf")
    sig = work / (name + ".sig")
    log = work / (name + ".log")
    P.build(src, elf, llvm, INST_LDS)
    rc, text = P.sim_run(sim, elf, sig, log)
    code, _ = P.exit_code(text, name)
    if rc != 0 or code != 0:
        raise P.Fail("%s: sim rc=%d SYS_EXIT code=%d (log %s)"
                     % (name, rc, code, log))
    return sig.read_bytes().hex()


def collect(sim, llvm, work, jobs):
    probe = {}
    for klass in G.CLASSES:
        probe[klass] = P.probe(sim, llvm, work / "probe", klass, G.emit,
                               G.nslots(klass) * len(G.vectors(klass)))
    inst = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futs = {pool.submit(run_inst, sim, llvm, work / "inst", b, n): n
                for b, n in INST_IMAGES}
        for f in concurrent.futures.as_completed(futs):
            inst[futs[f]] = f.result()
    return probe, inst


def pin(args):
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    with __import__("tempfile").TemporaryDirectory(prefix="mul-oracle-") as td:
        probe, inst = collect(sim, llvm, pathlib.Path(td), args.jobs)
    data = {"sim_md5": P.md5(sim),
            "probe": {k: P.hexslots(v) for k, v in probe.items()},
            "inst": inst}
    P.save_oracle(args.oracle, data)
    print("pinned oracle: %s (sim md5 %s, %d classes, %d inst images)"
          % (args.oracle, data["sim_md5"], len(probe), len(inst)))
    return 0


def compare(probe, inst, oracle, tally):
    for klass in G.CLASSES:
        exp = expected_slots(klass)
        act = probe[klass]
        pin_slots = [int(x, 16) for x in oracle["probe"][klass]]
        for i in range(len(act)):
            tally.check(act[i] == exp[i],
                        "%s[%d] model=0x%016x actual=0x%016x"
                        % (klass, i, exp[i], act[i]))
            tally.check(act[i] == pin_slots[i],
                        "%s[%d] oracle=0x%016x actual=0x%016x"
                        % (klass, i, pin_slots[i], act[i]))
    for name in sorted(oracle["inst"]):
        tally.check(inst[name] == oracle["inst"][name],
                    "inst %s: signature differs from the pinned oracle" % name)


def self_test():
    tally = CF.Tally()
    probe = {k: list(expected_slots(k)) for k in G.CLASSES}
    oracle = {"probe": {k: P.hexslots(expected_slots(k)) for k in G.CLASSES},
              "inst": {"img": "00"}}
    inst = {"img": "00"}
    compare(probe, inst, oracle, tally)
    if tally.bad:
        print("SELF-TEST FAILED: clean copy reported %d failures" % tally.bad)
        return 1
    print("  self-test: clean copy green (%d slots checked)" % tally.ok)
    bad = {k: list(v) for k, v in probe.items()}
    bad["mul.so"][0] ^= 1
    t = CF.Tally()
    compare(bad, inst, oracle, t)
    print("  self-test: perturbed result -> %d FAIL (expected 2)" % t.bad)
    if t.bad < 2:
        print("SELF-TEST FAILED: perturbation not detected")
        return 1
    t = CF.Tally()
    compare(probe, {"img": "ff"}, oracle, t)
    print("  self-test: perturbed inst signature -> %d FAIL (expected 1)" % t.bad)
    if t.bad != 1:
        print("SELF-TEST FAILED: inst perturbation not detected")
        return 1
    print("SELF-TEST PASS")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim")
    ap.add_argument("--llvm")
    ap.add_argument("--work", default=None)
    ap.add_argument("--oracle", default=str(ORACLE))
    ap.add_argument("--pin", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--jobs", type=int, default=8)
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.sim or not args.llvm:
        ap.error("--sim and --llvm are required")
    if args.pin:
        return pin(args)
    oracle = P.load_oracle(args.oracle)
    work = pathlib.Path(args.work or (P.ROOT / ".work/mul-check"))
    probe, inst = collect(pathlib.Path(args.sim), pathlib.Path(args.llvm),
                          work, args.jobs)
    tally = CF.Tally()
    compare(probe, inst, oracle, tally)
    print("check_mul: %d PASS, %d FAIL (probe %d classes, %d inst images)"
          % (tally.ok, tally.bad, len(G.CLASSES), len(inst)))
    return 0 if tally.bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
