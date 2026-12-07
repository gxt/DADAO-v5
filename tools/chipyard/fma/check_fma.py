#!/usr/bin/env python3
"""check_fma — `ftfma`/`fofma` independent verdict (m21-chipyard-002).

Observed on the Kaiwu-Tiny Verilator harness:
  A. the two probe images (`gen_fma_probe.py`): 72 operand/mode vectors each,
     two slots per vector (result, `rf0[4:0]`);
  B. the 07-floating-point instruction images (`tests/inst/07-floating-point`),
     whose inline expectations cover every FP family, so a change that leaks
     into add/mul/convert/compare/div is caught too.

Criteria (every slot, no sampling):
  A1 probe slot == `ieee_fma.py` (**independent model from spec/SimRISC-07**);
  A2 probe slot == the pinned oracle (`fma_oracle.json`, written once from a
     binary built from the **pre-change** patch set -- never from this tree);
  B  inst signature stream byte-identical to the pinned oracle;
  C  every run exits with `SYS_EXIT(0)`.

`--pin` is the only mode that writes the oracle; it must be run against the
pre-change binary.  `--self-test` proves each criterion has a reachable FAIL by
perturbing a copy of the observed data (the oracle and the model are never
rewritten).

Usage:
  check_fma.py --sim SIM --llvm LLVMBIN [--work DIR] [--jobs N]
  check_fma.py --pin --sim PRE_CHANGE_SIM --llvm LLVMBIN --oracle FILE
  check_fma.py --self-test
"""
from __future__ import annotations

import argparse
import concurrent.futures
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_fma_probe as G  # noqa: E402
import ieee_fma as M  # noqa: E402
import tiny_probe as P  # noqa: E402

ORACLE = HERE / "fma_oracle.json"
INST_DIR = P.ROOT / "tests/inst/07-floating-point"
PRESET = G.PRESET

# Instruction images used as carriers.  The fused multiply-add pair is the
# subject; the add/mul pair covers the other users of `WumingFPArith` (the
# wrapper the FMA left) and div/root/rem covers the multi-cycle family the core
# state machine shares.  The remaining images of the book are *not* carriers:
# `fosub`, `fosgnj`, `fosgnn`, `fosclb`, `foscmp` and others never reach
# `SYS_EXIT` on the chipyard harness **in the pre-change baseline as well**
# (measured on the pinned pre-change binary: they run to `+max-cycles`), so they
# are a pre-existing red of those carriers on this platform, not something this
# task can assert on.
INST_LDS = P.ROOT / "tests/ee-tiny/tests_inst_tiny.lds"

INST_IMAGES = (
    "ftfma_rrrr_rf", "fofma_rrrr_rf",
    "ftmul_orrr_rf", "fomul_orrr_rf",
    "ftadd_orrr_rf", "foadd_orrr_rf",
    "ftdiv_orrr_rf", "fodiv_orrr_rf",
    "ftroot_orri_rf", "foroot_orri_rf",
    "ftrem_orrr_rf", "forem_orrr_rf",
    "ftcls_orri_rf", "ftqcmp_orrr_rf",
)


def expected_slots(klass):
    """Per-slot expectations from the independent model."""
    fmt = G.CLASSES[klass]
    out = []
    for a, b, c, rm, _label in G.vectors(klass):
        word, flags = M.round_fma(fmt, a, b, c, rm, high_half=PRESET >> 32)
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
    probe = {}
    for klass in G.CLASSES:
        probe[klass] = P.probe(sim, llvm, work / "probe", klass, G.emit,
                               2 * len(G.vectors(klass)))
    inst = {}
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
    with __import__("tempfile").TemporaryDirectory(prefix="fma-oracle-") as td:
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
        self.verbose = False   # atomicity prints its PASS lines (only 5 of them)

    def check(self, ok, msg):
        if ok:
            self.ok += 1
            if self.verbose:
                print("  [PASS] " + msg)
        else:
            self.bad += 1
            print("  [FAIL] " + msg)


def compare(probe, inst, oracle, tally):
    for klass in G.CLASSES:
        exp = expected_slots(klass)
        act = probe[klass]
        pin_slots = [int(x, 16) for x in oracle["probe"][klass]]
        vecs = G.vectors(klass)
        for i in range(len(act)):
            v = i // 2
            what = "slot%d(%s)" % (i % 2, vecs[v][4])
            tally.check(act[i] == exp[i],
                        "%s[%d] %s model=0x%016x actual=0x%016x"
                        % (klass, i, what, exp[i], act[i]))
            tally.check(act[i] == pin_slots[i],
                        "%s[%d] %s oracle=0x%016x actual=0x%016x"
                        % (klass, i, what, pin_slots[i], act[i]))
    for name in sorted(oracle["inst"]):
        tally.check(inst[name] == oracle["inst"][name],
                    "inst %s: signature differs from the pinned oracle" % name)


RTL_PATCH = (P.ROOT / "components/chipyard/patches/generators/dadao-wuming/"
             "src/main/scala/wuming/common/WumingCore.scala.patch")


def rtl_text(path):
    """The RTL source, from either the file itself or its new-file patch."""
    lines = pathlib.Path(path).read_text(encoding="utf-8").splitlines()
    if not any(l.startswith("+++ ") for l in lines[:5]):
        return "\n".join(lines)
    out = []
    for line in lines:
        if line.startswith("--- ") or line.startswith("+++ "):
            continue
        out.append(line[1:] if line.startswith("+") else line)
    return "\n".join(out)


def atomicity(tally, path=None):
    """Static evidence that `sFma` is atomic -- *not* a behavioural interrupt
    test: Kaiwu-Tiny instantiates no interrupt source (`WumingTile` has no
    `cfx_hart`/TIMER/IRQ), so nothing can raise one in simulation.
    """
    text = rtl_text(path or RTL_PATCH)
    keep, tally.verbose = tally.verbose, True
    # m19-chipyard-013: the FMA reads its third rf source in `sFmaSrc`, so the
    # pipeline starts there (one cycle after EXEC); the state itself must stay
    # atomic, i.e. it never samples the interrupt interface.
    i = text.find("is(sFmaSrc) {")
    j = text.find("is(sFma) {", i)
    tally.check(i > 0 and j > i, "atomicity: sFmaSrc state block present")
    block = text[i:j] if i > 0 and j > i else ""
    body = "\n".join(l for l in block.splitlines()
                     if not l.strip().startswith("//"))
    for bad in ("gewu.io.intr", "asyncTake", "intrAck"):
        tally.check(bad not in body,
                    "atomicity: sFmaSrc must not reference %s" % bad)
    tally.check("val asyncTake = state === sExec && gewu.io.intr.valid" in text,
                "atomicity: asyncTake is sampled in sExec only")
    start = text.find("fma.io.start := state === sFmaSrc")
    tally.check(start > 0, "atomicity: fma.io.start is gated by sFmaSrc")
    tally.check("state := sFmaSrc" in text,
                "atomicity: EXEC enters sFmaSrc before the pipeline starts")
    take = text.find("when(asyncTake) {", text.find("is(sExec) {"))
    branch = text.find(".elsewhen(fmaOp) {", take)
    tally.check(take > 0 and branch > take,
                "atomicity: the asyncTake branch precedes the fma branch "
                "(the interrupt wins the boundary)")
    tally.verbose = keep


def self_test():
    """Every criterion must be able to fail: perturb a copy of good data."""
    tally = Tally()
    klass = "ftfma"
    good = expected_slots(klass)
    probe = {k: list(expected_slots(k)) for k in G.CLASSES}
    oracle = {"probe": {k: P.hexslots(expected_slots(k)) for k in G.CLASSES},
              "inst": {"img": "00"}}
    inst = {"img": "00"}
    compare(probe, inst, oracle, tally)
    if tally.bad:
        print("SELF-TEST FAILED: clean copy reported %d failures" % tally.bad)
        return 1
    print("  self-test: clean copy green (%d slots checked)" % tally.ok)

    # 1. model criterion: perturb one result slot (the flags stay right)
    bad = {k: list(v) for k, v in probe.items()}
    bad[klass][0] ^= 1
    t = Tally()
    compare(bad, inst, oracle, t)
    print("  self-test: perturbed result -> %d FAIL (expected 2: model+oracle)"
          % t.bad)
    if t.bad < 2:
        print("SELF-TEST FAILED: perturbation not detected")
        return 1
    # 2. oracle criterion: perturb one oracle slot only
    bad_oracle = {"probe": {k: list(v) for k, v in oracle["probe"].items()},
                  "inst": dict(oracle["inst"])}
    bad_oracle["probe"][klass][1] = "%016x" % (good[1] ^ 0x10)
    t = Tally()
    compare(probe, inst, bad_oracle, t)
    print("  self-test: perturbed oracle -> %d FAIL (expected 1)" % t.bad)
    if t.bad != 1:
        print("SELF-TEST FAILED: oracle perturbation not detected exactly once")
        return 1
    # 3. inst criterion
    t = Tally()
    compare(probe, {"img": "ff"}, oracle, t)
    print("  self-test: perturbed inst signature -> %d FAIL (expected 1)" % t.bad)
    if t.bad != 1:
        print("SELF-TEST FAILED: inst perturbation not detected")
        return 1
    t = Tally()
    atomicity(t, pathlib.Path("/dev/null"))
    print("  self-test: empty RTL -> %d FAIL (expected 5)" % t.bad)
    if t.bad != 5:
        print("SELF-TEST FAILED: the static atomicity checks are not reachable")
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
    ap.add_argument("--rtl", default=None,
                    help="RTL source or its patch (default: the WumingCore patch)")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.sim or not args.llvm:
        ap.error("--sim and --llvm are required")
    if args.pin:
        return pin(args)
    oracle = P.load_oracle(args.oracle)
    work = pathlib.Path(args.work or (P.ROOT / ".work/fma-check"))
    probe, inst = collect(pathlib.Path(args.sim), pathlib.Path(args.llvm),
                          work, args.jobs)
    tally = Tally()
    compare(probe, inst, oracle, tally)
    atomicity(tally, args.rtl)
    print("check_fma: %d PASS, %d FAIL (probe %d classes x %d slots, %d inst "
          "images, atomicity 8 static)" % (tally.ok, tally.bad, len(G.CLASSES),
                       2 * len(G.vectors("ftfma")), len(inst)))
    return 0 if tally.bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
