#!/usr/bin/env python3
"""check_fpcvt — FP compare / min-max / conversion / classify / scaleB verdict.

Observed on the Kaiwu-Tiny Verilator harness, one image per class
(`gen_fpcvt_probe.py`), two slots per vector (result, `rf0[4:0]`; one slot for
the class bits), every slot compared against

  A1 the independent model (`idl/tools/idl_fp.py`, derived from
     sdd/spec/SimRISC-07 -- never from this tree's RTL), and
  A2 the pinned pre-change-RTL oracle (`fpcvt_oracle.json`, written only by
     `--pin` against a binary built from the pre-change patch set).

`--self-test` proves both criteria have a reachable FAIL by perturbing a copy
of the observed data (the oracle is never rewritten).

Usage:
  check_fpcvt.py --sim SIM --llvm LLVMBIN [--work DIR] [--jobs N]
  check_fpcvt.py --pin --sim PRE_CHANGE_SIM --llvm LLVMBIN --oracle FILE
  check_fpcvt.py --self-test
"""
from __future__ import annotations

import argparse
import concurrent.futures
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "fma"))
import gen_fpcvt_probe as G  # noqa: E402
import tiny_probe as P  # noqa: E402

sys.path.insert(0, str(P.ROOT / "idl" / "tools"))
import idl_fp as F  # noqa: E402

ORACLE = HERE / "fpcvt_oracle.json"
PRESET = G.PRESET


def expected_slots(part):
    klass, vs = G._split(part)
    kind, fmt, arg, _mn, _src = G.CLASSES[klass]
    if kind == "f2f":
        sew, ssw = fmt[0]
        dew, dsw = fmt[1]
    else:
        ew, sw = fmt
    out = []
    for a, b, rm, _label in vs:
        fl = 0
        if kind == "cmp":
            word, fl = F.cmp_exact(ew, sw, a, b, bool(arg))
        elif kind in ("min", "max"):
            word, fl = F.minmax_exact(ew, sw, a, b, kind == "max")
        elif kind == "f2i":
            word, fl = F.f2i_exact(ew, sw, a, abs(arg), arg > 0, rm)
        elif kind == "i2f":
            intw = abs(arg)
            rec, fl = F.i2f_exact(intw, ew, sw, a, arg > 0, rm)
            word = F.fn_from_recfn(ew, sw, rec)
        elif kind == "f2f":
            rec, fl = F.f2f_exact(sew, ssw, dew, dsw, a, rm)
            word = F.fn_from_recfn(dew, dsw, rec)
        elif kind == "cls":
            out.append(F.classify_fn(ew, sw, a))
            continue
        elif kind == "sclb":
            word, fl = F.sclb_exact(ew, sw, a, b, rm)
        else:
            raise ValueError(kind)
        # ft results write only the low 32 bits; the probe presets the high
        # half of the destination (`sdd/spec/SimRISC-07 `).
        ft = (kind in ("min", "max", "i2f", "sclb") and fmt == G.FT) or \
             (kind == "f2f" and dew == 8)
        if ft:
            word = (PRESET & 0xFFFFFFFF00000000) | (word & 0xFFFFFFFF)
        out += [word, fl]
    return out


def collect(sim, llvm, work, jobs):
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futs = {pool.submit(P.probe, sim, llvm, work, part, G.emit,
                            G.nslots(part)): part for part in G.parts()}
        return {futs[f]: f.result() for f in concurrent.futures.as_completed(futs)}


def pin(args):
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    with tempfile.TemporaryDirectory(prefix="fpcvt-oracle-") as td:
        probe = collect(sim, llvm, pathlib.Path(td), args.jobs)
    data = {"sim_md5": P.md5(sim),
            "probe": {k: P.hexslots(v) for k, v in probe.items()}}
    P.save_oracle(args.oracle, data)
    print("pinned oracle: %s (sim md5 %s, %d classes)"
          % (args.oracle, data["sim_md5"], len(probe)))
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


def compare(probe, oracle, tally):
    for part in sorted(oracle["probe"]):
        exp = expected_slots(part)
        act = probe.get(part)
        if act is None:
            tally.check(False, "%s: missing observation" % part)
            continue
        if len(act) != len(exp):
            tally.check(False, "%s: %d slots, expected %d"
                        % (part, len(act), len(exp)))
            continue
        pin_slots = [int(x, 16) for x in oracle["probe"][part]]
        klass, vs = G._split(part)
        cls_pick = G.CLASSES[klass][0] == "cls"
        for i in range(len(act)):
            v = i if cls_pick else i // 2
            what = "slot%d(%s)" % (i % (1 if cls_pick else 2), vs[v][3])
            tally.check(act[i] == exp[i],
                        "%s[%d] %s model=0x%016x actual=0x%016x"
                        % (part, i, what, exp[i], act[i]))
            tally.check(act[i] == pin_slots[i],
                        "%s[%d] %s oracle=0x%016x actual=0x%016x"
                        % (part, i, what, pin_slots[i], act[i]))


def self_test():
    parts = G.parts()
    probe, oracle = {}, {"probe": {}}
    for part in (parts[0], parts[-1], "fo2ft.p0"):
        exp = expected_slots(part)
        probe[part] = list(exp)
        oracle["probe"][part] = P.hexslots(exp)
    t = Tally()
    compare(probe, oracle, t)
    clean_bad = t.bad
    # 1. one result slot off by one: the model must flag it (the oracle is a
    #    separate copy and is not consulted as the same source)
    key = parts[0]
    probe[key][0] ^= 1
    t = Tally()
    compare(probe, oracle, t)
    model_bad = t.bad
    probe[key][0] ^= 1
    # 2. one oracle slot differs: the pinned-oracle criterion must flag it
    oracle["probe"][parts[-1]][0] = "%016x" % (
        int(oracle["probe"][parts[-1]][0], 16) ^ 1)
    t = Tally()
    compare(probe, oracle, t)
    pin_bad = t.bad
    ok = clean_bad == 0 and model_bad == 2 and pin_bad == 1
    print("self-test: clean=%d model=%d pin=%d -> %s"
          % (clean_bad, model_bad, pin_bad, "PASS" if ok else "FAIL"))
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
    probe = collect(sim, llvm, work, args.jobs)
    t = Tally()
    compare(probe, oracle, t)
    print("check_fpcvt: %d PASS, %d FAIL" % (t.ok, t.bad))
    return 0 if t.bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
