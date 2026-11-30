#!/usr/bin/env python3
"""check_mul — integer multiply independent verdict (m19-chipyard-007,
extended by m19-chipyard-014).

The functional half of the multiplier's contract.  `m19-chipyard-014` turns the
product into a pipeline (`WumingMul`), which must not change a single value:
this check compares every form's architectural result against plain integer
arithmetic (`spec/SimRISC-04 §1`) *and* against the pinned pre-change RTL.

Observed on the Kaiwu-Tiny Verilator harness:
  A. one probe image per form (`gen_mul_probe.py`): 40 operand pairs each, the
     architectural result slots (128-bit hi/lo for `mul.uo`/`mul.so`, the
     extended low-width product for the narrow forms);
  A' the same, with `vectors_ext` (8 more pairs per form that put a carry on a
     16-bit limb boundary and the sign bit of both operands on the product
     — the cases the limb split and the signed correction can get wrong);
  B. the `mul.*` instruction images of the 04/08/09/10 books.

Criteria:
  A1 probe slots == plain integer arithmetic (spec/SimRISC-04 §1);
  A2 probe slots == the pinned pre-change oracle;
  A3 `vectors_ext` slots == both of the above (own pinned oracle);
  B  inst signature streams byte-identical to the pinned oracle;
  C  every run exits `SYS_EXIT(0)`.

`--pin` / `--pin ext` are the only writing modes (run them on the pre-change
binary).

Usage:
  check_mul.py --sim SIM --llvm LLVMBIN [--work DIR] [--jobs N]
  check_mul.py --pin [ext] --sim PRE_CHANGE_SIM --llvm LLVMBIN --oracle FILE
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
EXT_CLASSES = [k + ".ext" for k in G.CLASSES]
EXT_ORACLE = HERE / "mul_oracle_ext.json"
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


def expected_slots_ext(klass):
    """m19-chipyard-014: the limb-boundary / signed-correction vectors."""
    out = []
    for a, b in G.vectors_ext(G.mnemonic(klass)):
        out += G.expected(G.mnemonic(klass), a, b)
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
    ext = {}
    for klass in G.CLASSES:
        probe[klass] = P.probe(sim, llvm, work / "probe", klass, G.emit,
                               G.nslots(klass) * len(G.vectors(klass)))
    for klass in EXT_CLASSES:
        ext[klass] = P.probe(sim, llvm, work / "probe-ext", klass, G.emit_ext,
                             G.nslots(klass) * len(G.vectors_ext(G.mnemonic(klass))))
    inst = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futs = {pool.submit(run_inst, sim, llvm, work / "inst", b, n): n
                for b, n in INST_IMAGES}
        for f in concurrent.futures.as_completed(futs):
            inst[futs[f]] = f.result()
    return probe, ext, inst


def pin(args):
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    with __import__("tempfile").TemporaryDirectory(prefix="mul-oracle-") as td:
        probe, ext, inst = collect(sim, llvm, pathlib.Path(td), args.jobs)
    data = {"sim_md5": P.md5(sim),
            "probe": {k: P.hexslots(v) for k, v in probe.items()},
            "inst": inst}
    if args.pin == "ext":
        # m19-chipyard-014: the added limb/sign vectors, pinned on the same
        # pre-change binary (the form of the oracle is identical).
        data = {"sim_md5": P.md5(sim),
                "probe": {k: P.hexslots(v) for k, v in ext.items()}}
        P.save_oracle(args.oracle, data)
        print("pinned extended oracle: %s (sim md5 %s, %d classes)"
              % (args.oracle, data["sim_md5"], len(ext)))
        return 0
    P.save_oracle(args.oracle, data)
    print("pinned oracle: %s (sim md5 %s, %d classes, %d inst images)"
          % (args.oracle, data["sim_md5"], len(probe), len(inst)))
    return 0


def compare(probe, ext, inst, oracle, ext_oracle, tally):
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
    for klass in EXT_CLASSES:
        exp = expected_slots_ext(klass)
        act = ext[klass]
        pin_slots = [int(x, 16) for x in ext_oracle["probe"][klass]]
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
    ext = {k: list(expected_slots_ext(k)) for k in EXT_CLASSES}
    oracle = {"probe": {k: P.hexslots(expected_slots(k)) for k in G.CLASSES},
              "inst": {"img": "00"}}
    ext_oracle = {"probe": {k: P.hexslots(expected_slots_ext(k))
                            for k in EXT_CLASSES}}
    inst = {"img": "00"}
    compare(probe, ext, inst, oracle, ext_oracle, tally)
    if tally.bad:
        print("SELF-TEST FAILED: clean copy reported %d failures" % tally.bad)
        return 1
    print("  self-test: clean copy green (%d slots checked)" % tally.ok)
    bad = {k: list(v) for k, v in probe.items()}
    bad["mul.so"][0] ^= 1
    t = CF.Tally()
    compare(bad, ext, inst, oracle, ext_oracle, t)
    print("  self-test: perturbed result -> %d FAIL (expected 2)" % t.bad)
    if t.bad < 2:
        print("SELF-TEST FAILED: perturbation not detected")
        return 1
    bad_ext = {k: list(v) for k, v in ext.items()}
    # mul.so is the signed 64x64 form: flipping a bit of its high half is the
    # result of an uncorrected signed product (one model + one oracle failure).
    bad_ext["mul.so.ext"][1] ^= 1
    t = CF.Tally()
    compare(probe, bad_ext, inst, oracle, ext_oracle, t)
    print("  self-test: perturbed extension result -> %d FAIL (expected 2)" % t.bad)
    if t.bad != 2:
        print("SELF-TEST FAILED: extension perturbation not detected")
        return 1
    t = CF.Tally()
    compare(probe, ext, {"img": "ff"}, oracle, ext_oracle, t)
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
    ap.add_argument("--ext-oracle", default=str(EXT_ORACLE))
    ap.add_argument("--pin", nargs="?", const="base", default=None,
                    choices=["base", "ext"])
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
    ext_oracle = P.load_oracle(args.ext_oracle)
    work = pathlib.Path(args.work or (P.ROOT / ".work/mul-check"))
    probe, ext, inst = collect(pathlib.Path(args.sim), pathlib.Path(args.llvm),
                               work, args.jobs)
    tally = CF.Tally()
    compare(probe, ext, inst, oracle, ext_oracle, tally)
    print("check_mul: %d PASS, %d FAIL (probe %d classes + %d ext classes, "
          "%d inst images)"
          % (tally.ok, tally.bad, len(G.CLASSES), len(EXT_CLASSES), len(inst)))
    return 0 if tally.bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
