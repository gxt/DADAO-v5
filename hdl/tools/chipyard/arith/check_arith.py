#!/usr/bin/env python3
"""check_arith — `ftadd/ftsub/foadd/fosub/ftmul/fomul` independent verdict.

Observed on the Kaiwu-Tiny Verilator harness:
  A. six probe images (`gen_arith_probe.py`), two slots per vector
     (result, `rf0[4:0]`);
  B. the 07-floating-point instruction images (`ftadd`, `ftsub`, `ftmul`,
     `foadd`, `fomul`) whose inline expectations cover the whole FP book;
  C. `fofma` regression is covered by `hdl/tools/chipyard/fma/check_fma.py`, which
     is run by the same evidence driver.

Criteria (every slot, no sampling):
  A1 probe slot == `ieee_arith.py` (independent model from sdd/spec/SimRISC-07);
  A2 probe slot == the pinned oracle (`arith_oracle.json`, written once from a
     binary built from the pre-change patch set -- never from this tree);
  B  inst signature stream byte-identical to the pinned oracle.

`--pin` is the only mode that writes the oracle; run it against the
pre-change binary.  `--self-test` proves each criterion has a reachable FAIL
by perturbing a copy of the observed data (the oracle is never rewritten).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "fma"))
import gen_arith_probe as G  # noqa: E402
import ieee_arith as M  # noqa: E402
import tiny_probe as P  # noqa: E402

ORACLE = HERE / "arith_oracle.json"
INST_DIR = P.ROOT / "tests/inst/07-floating-point"
PRESET = G.PRESET
INST_LDS = P.ROOT / "tests/ee-tiny/tests_inst_tiny.lds"

INST_IMAGES = (
    "ftadd_orrr_rf", "ftsub_orrr_rf", "ftmul_orrr_rf",
    "foadd_orrr_rf", "fomul_orrr_rf",
)


def expected_slots(part):
    op, fmt, sub = G.CLASSES[part.split(".p")[0]]
    out = []
    for a, b, rm, _label in G.vectors(part):
        word, flags = M.calculate(fmt, op, a, b, rm, high_half=PRESET)
        out += [word, flags]
    return out


def inst_images():
    return [INST_DIR / (name + ".S") for name in INST_IMAGES]


def run_inst(sim, llvm, work, src):
    work.mkdir(parents=True, exist_ok=True)
    elf = work / (src.stem + ".elf")
    sig = work / (src.stem + ".sig")
    log = work / (src.stem + ".log")
    P.build(src, elf, llvm, INST_LDS)
    rc, text = P.sim_run(sim, elf, sig, log)
    code, _ = P.exit_code(text, src.stem)
    if rc != 0 or code != 0:
        raise P.Fail("%s: sim rc=%d SYS_EXIT code=%d (log %s)"
                     % (src.stem, rc, code, log))
    return sig.read_bytes().hex()


def collect(sim, llvm, work, jobs):
    probe, inst = {}, {}
    for part in G.parts():
        probe[part] = P.probe(sim, llvm, work / "probe", part, G.emit,
                              2 * len(G.vectors(part)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futs = {pool.submit(run_inst, sim, llvm, work / "inst", s): s
                for s in inst_images()}
        for f in concurrent.futures.as_completed(futs):
            src = futs[f]
            inst[src.stem] = f.result()
    return probe, inst


def pin(args):
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    with __import__("tempfile").TemporaryDirectory(prefix="arith-oracle-") as td:
        probe, inst = collect(sim, llvm, pathlib.Path(td), args.jobs)
    data = {"sim_md5": P.md5(sim),
            "probe": {k: P.hexslots(v) for k, v in probe.items()},
            "inst": inst}
    P.save_oracle(args.oracle, data)
    print("pinned oracle: %s (sim md5 %s, %d probe classes, %d inst images)"
          % (args.oracle, data["sim_md5"], len(probe), len(inst)))
    return 0


class Tally(object):
    def __init__(self):
        self.ok = 0
        self.bad = 0

    def check(self, ok, msg):
        if ok:
            self.ok += 1
        else:
            self.bad += 1
            print("  [FAIL] " + msg)


def compare(probe, inst, oracle, tally):
    for klass in oracle["probe"]:
        exp = expected_slots(klass)
        act = probe[klass]
        if len(act) != len(exp):
            tally.check(False, "%s: %d slots, expected %d"
                        % (klass, len(act), len(exp)))
            continue
        pin_slots = [int(x, 16) for x in oracle["probe"][klass]]
        vecs = G.vectors(klass)
        for i in range(len(act)):
            v = i // 2
            what = "slot%d(%s)" % (i % 2, vecs[v][3])
            tally.check(act[i] == exp[i],
                        "%s[%d] %s model=0x%016x actual=0x%016x"
                        % (klass, i, what, exp[i], act[i]))
            tally.check(act[i] == pin_slots[i],
                        "%s[%d] %s oracle=0x%016x actual=0x%016x"
                        % (klass, i, what, pin_slots[i], act[i]))
    for name in sorted(oracle["inst"]):
        tally.check(inst[name] == oracle["inst"][name],
                    "inst %s: signature differs from the pinned oracle" % name)


def self_test():
    """A copy of a clean observation with one deliberate error per criterion."""
    oracle = {"probe": {}, "inst": {}}
    probe, inst = {}, {}
    for part in (G.parts()[0], G.parts()[-1]):
        exp = expected_slots(part)
        probe[part] = list(exp)
        oracle["probe"][part] = P.hexslots(exp)
    oracle["inst"]["ftadd_orrr_rf"] = "deadbeef"
    inst["ftadd_orrr_rf"] = "deadbeef"
    t = Tally()
    compare(probe, inst, oracle, t)
    clean_bad = t.bad
    # 1. one rounding slot off by one (model + oracle read the observed data:
    #    both must flag it -- the oracle check is not the same source)
    key = G.parts()[0]
    probe[key][1] ^= 1
    t = Tally()
    compare(probe, inst, oracle, t)
    one_bad = t.bad
    probe[key][1] ^= 1
    # 2. a carrier signature differs
    inst["ftadd_orrr_rf"] = "deadbeee"
    t = Tally()
    compare(probe, inst, oracle, t)
    sig_bad = t.bad
    ok = clean_bad == 0 and one_bad == 2 and sig_bad == 1
    print("self-test: clean=%d round-slot=%d inst-signature=%d -> %s"
          % (clean_bad, one_bad, sig_bad, "PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim")
    ap.add_argument("--llvm")
    ap.add_argument("--work", default=None)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--oracle", default=str(ORACLE))
    ap.add_argument("--pin", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.sim or not args.llvm:
        ap.error("--sim and --llvm are required")
    if args.pin:
        return pin(args)
    oracle = P.load_oracle(args.oracle)
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    work = pathlib.Path(args.work or (HERE / ".work"))
    probe, inst = collect(sim, llvm, work, args.jobs)
    t = Tally()
    compare(probe, inst, oracle, t)
    print("check_arith: %d PASS, %d FAIL" % (t.ok, t.bad))
    return 0 if t.bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
