#!/usr/bin/env python3
# Verilator driver for the FP unit bench.
#
# Feeds `tb_fp_unit` (which drives `WumingFPUnitHarness`) and checks every
# result three ways:
#
#   * mine      -- the DADAO RTL (`WumingFP.scala`)
#   * hardfloat -- berkeley-hardfloat's `RoundAnyRawFNToRecFN`, instantiated
#                  next to mine inside the bench (ops 4-7 only)
#   * oracle    -- `idl_fp.round_exact`, the exact rational model derived from
#                  the IEEE definitions in sdd/spec/SimRISC-07
#
# The recoded outputs are compared by the IEEE value they denote
# (`idl_fp.recfn_value`): the recoding of zero has several equivalent spellings
# and both implementations pick different ones, so comparing raw bits there
# would be a false alarm.  Flags are compared exactly (the bench prints
# hardfloat's in its own order, which is reversed here).
#
# Usage: unit_run.py --bin PATH --workdir DIR [--n N] [--seed S] [--keep]

import argparse
import os
import random
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.path.insert(0, os.path.join(REPO_ROOT, "idl", "tools"))
sys.dont_write_bytecode = True       # idl/ 由 check-manifests-guard 做目录断言
import idl_fp as F  # noqa: E402

# rounding configurations: op -> (ie, isig, oe, osig)
CONFIGS = {
    4: ("ft", F.FT[0], F.FT[1] + 2, F.FT[0], F.FT[1]),
    5: ("fo", F.FO[0], F.FO[1] + 2, F.FO[0], F.FO[1]),
    6: ("fo2ft", F.FO[0], F.FO[1] + 2, F.FT[0], F.FT[1]),
    7: ("ft2fo", F.FT[0], F.FT[1] + 2, F.FO[0], F.FO[1]),
}


def rev5(x):
    out = 0
    for i in range(5):
        out = (out << 1) | ((x >> i) & 1)
    return out


def run_vectors(binary, path, ticks_out=None):
    out = subprocess.run([binary, "--vectors", path], check=True,
                         capture_output=True, text=True).stdout
    res = []
    for line in out.splitlines():
        f = line.split()
        if f and f[0] == "C" and ticks_out is not None:
            ticks_out[int(f[1])] = max(ticks_out.get(int(f[1]), 0), int(f[2]))
            continue
        if not f or f[0] != "V":
            continue
        res.append(dict(op=int(f[1]), in_lo=int(f[2], 16),
                        in_hi=int(f[3], 16), mode=int(f[4]),
                        in_extra=int(f[5], 16),
                        out=int(f[7], 16) << 64 | int(f[6], 16),
                        flags=int(f[8], 16),
                        hf_out=int(f[10], 16) << 64 | int(f[9], 16),
                        hf_flags=int(f[11], 16)))
    return res


_shown = {}


FT_MAX = 0x7F7FFFFF
FT_MAX_NEG = 0xFF7FFFFF
FT_INF = 0x7F800000
FT_INF_NEG = 0xFF800000
FO_MAX = 0x7FEFFFFFFFFFFFFF
FO_MAX_NEG = 0xFFEFFFFFFFFFFFFF
FO_INF = 0x7FF0000000000000
FO_INF_NEG = 0xFFF0000000000000
OFNX = F.OF | F.NX
OVF_MODES = (F.RNE, F.RTZ, F.RDN, F.RUP)
FMA_OVF_ROWS = (
    # format, shape, a, b, c, expected (value, rf0[4:0]) per OVF_MODES
    ("ft", "pos_sev", 0x7F7FFFFF, 0x40000000, 0,
     ((FT_INF, OFNX), (FT_MAX, OFNX), (FT_MAX, OFNX), (FT_INF, OFNX))),
    ("ft", "neg_sev", 0xFF7FFFFF, 0x40000000, 0,
     ((FT_INF_NEG, OFNX), (FT_MAX_NEG, OFNX), (FT_INF_NEG, OFNX),
      (FT_MAX_NEG, OFNX))),
    ("ft", "pos_mild", 0x7F7FFFFF, 0x3F800000, 0x72800000,
     ((FT_MAX, F.NX), (FT_MAX, F.NX), (FT_MAX, F.NX), (FT_INF, OFNX))),
    ("ft", "neg_mild", 0xFF7FFFFF, 0x3F800000, 0xF2800000,
     ((FT_MAX_NEG, F.NX), (FT_MAX_NEG, F.NX), (FT_INF_NEG, OFNX),
      (FT_MAX_NEG, F.NX))),
    ("ft", "pos_tie", 0x7F7FFFFF, 0x3F800000, 0x73000000,
     ((FT_INF, OFNX), (FT_MAX, F.NX), (FT_MAX, F.NX), (FT_INF, OFNX))),
    ("ft", "neg_tie", 0xFF7FFFFF, 0x3F800000, 0xF3000000,
     ((FT_INF_NEG, OFNX), (FT_MAX_NEG, F.NX), (FT_INF_NEG, OFNX),
      (FT_MAX_NEG, F.NX))),
    ("ft", "pos_tielo", 0x7F7FFFFF, 0x3F800000, 0x72FF0000,
     ((FT_MAX, F.NX), (FT_MAX, F.NX), (FT_MAX, F.NX), (FT_INF, OFNX))),
    ("ft", "neg_tielo", 0xFF7FFFFF, 0x3F800000, 0xF2FF0000,
     ((FT_MAX_NEG, F.NX), (FT_MAX_NEG, F.NX), (FT_INF_NEG, OFNX),
      (FT_MAX_NEG, F.NX))),
    ("ft", "pos_atmax", 0x7F7FFFFF, 0x3F800000, 0,
     ((FT_MAX, 0), (FT_MAX, 0), (FT_MAX, 0), (FT_MAX, 0))),
    ("ft", "neg_atmax", 0xFF7FFFFF, 0x3F800000, 0,
     ((FT_MAX_NEG, 0), (FT_MAX_NEG, 0), (FT_MAX_NEG, 0),
      (FT_MAX_NEG, 0))),
    ("ft", "pos_pow2", 0x5F800000, 0x5F800000, 0,
     ((FT_INF, OFNX), (FT_MAX, OFNX), (FT_MAX, OFNX), (FT_INF, OFNX))),
    ("ft", "neg_pow2", 0xDF800000, 0x5F800000, 0,
     ((FT_INF_NEG, OFNX), (FT_MAX_NEG, OFNX), (FT_INF_NEG, OFNX),
      (FT_MAX_NEG, OFNX))),
    ("fo", "pos_sev", 0x7FEFFFFFFFFFFFFF, 0x4000000000000000, 0,
     ((FO_INF, OFNX), (FO_MAX, OFNX), (FO_MAX, OFNX), (FO_INF, OFNX))),
    ("fo", "neg_sev", 0xFFEFFFFFFFFFFFFF, 0x4000000000000000, 0,
     ((FO_INF_NEG, OFNX), (FO_MAX_NEG, OFNX), (FO_INF_NEG, OFNX),
      (FO_MAX_NEG, OFNX))),
    ("fo", "pos_mild", 0x7FEFFFFFFFFFFFFF, 0x3FF0000000000000,
     0x7C80000000000000,
     ((FO_MAX, F.NX), (FO_MAX, F.NX), (FO_MAX, F.NX), (FO_INF, OFNX))),
    ("fo", "neg_mild", 0xFFEFFFFFFFFFFFFF, 0x3FF0000000000000,
     0xFC80000000000000,
     ((FO_MAX_NEG, F.NX), (FO_MAX_NEG, F.NX), (FO_INF_NEG, OFNX),
      (FO_MAX_NEG, F.NX))),
    ("fo", "pos_tie", 0x7FEFFFFFFFFFFFFF, 0x3FF0000000000000,
     0x7C90000000000000,
     ((FO_INF, OFNX), (FO_MAX, F.NX), (FO_MAX, F.NX), (FO_INF, OFNX))),
    ("fo", "neg_tie", 0xFFEFFFFFFFFFFFFF, 0x3FF0000000000000,
     0xFC90000000000000,
     ((FO_INF_NEG, OFNX), (FO_MAX_NEG, F.NX), (FO_INF_NEG, OFNX),
      (FO_MAX_NEG, F.NX))),
    ("fo", "pos_tielo", 0x7FEFFFFFFFFFFFFF, 0x3FF0000000000000,
     0x7C8FFFFE00000000,
     ((FO_MAX, F.NX), (FO_MAX, F.NX), (FO_MAX, F.NX), (FO_INF, OFNX))),
    ("fo", "neg_tielo", 0xFFEFFFFFFFFFFFFF, 0x3FF0000000000000,
     0xFC8FFFFE00000000,
     ((FO_MAX_NEG, F.NX), (FO_MAX_NEG, F.NX), (FO_INF_NEG, OFNX),
      (FO_MAX_NEG, F.NX))),
    ("fo", "pos_atmax", 0x7FEFFFFFFFFFFFFF, 0x3FF0000000000000, 0,
     ((FO_MAX, 0), (FO_MAX, 0), (FO_MAX, 0), (FO_MAX, 0))),
    ("fo", "neg_atmax", 0xFFEFFFFFFFFFFFFF, 0x3FF0000000000000, 0,
     ((FO_MAX_NEG, 0), (FO_MAX_NEG, 0), (FO_MAX_NEG, 0),
      (FO_MAX_NEG, 0))),
    ("fo", "pos_pow2", 0x5FF0000000000000, 0x5FF0000000000000, 0,
     ((FO_INF, OFNX), (FO_MAX, OFNX), (FO_MAX, OFNX), (FO_INF, OFNX))),
    ("fo", "neg_pow2", 0xDFF0000000000000, 0x5FF0000000000000, 0,
     ((FO_INF_NEG, OFNX), (FO_MAX_NEG, OFNX), (FO_INF_NEG, OFNX),
      (FO_MAX_NEG, OFNX))),
)

# ── `ftfma`/`fofma` overflow, cell by cell (sdd/spec/SimRISC-07 =
# IEEE 754-2019;) ────────────────────────────────
# The expectations are transcribed from the clause, *not* taken from the
# oracle, so the table is an independent opinion next to hardfloat and
# `idl_fp`: round the EXACT fused sum with an UNBOUNDED exponent in the
# selected direction, and only if that magnitude exceeds `max` replace it
# by `±Inf` (RNE, RUP on a positive sum, RDN on a negative one) or by
# `±max` (the other directions), raising `OF|NX`.  A magnitude that the
# direction rounds back onto `max` is *not* an overflow: `±max` with `NX`
# only.  The fused family has no RNA direction -- `rf0[33:32]` is the only
# source, four cells.
#
# Operands: `a = max`, `b = 1.0`, `c` = the amount carried above `max`
# (`atmax` has `c = 0`); `sev` doubles `max` (every direction overflows),
# `pow2` is the exactly representable 2^128 / 2^1024, `mild` is a quarter
# ulp above `max`, `tielo`/`tie` straddle the RNE midpoint `max + ulp/2`.


def requires_show(op):
    _shown[op] = _shown.get(op, 0) + 1
    return _shown[op] <= 4


def _write(args, name, lines):
    """Write one vector file and return its path."""
    path = os.path.join(args.workdir, name)
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    return path


def fn_val(x, ew, sw):
    """An IEEE binary word with every NaN collapsed to one value (hardfloat's
    word and mine are both canonical now, but collapsing
    keeps the comparison about values rather than about NaN spellings)."""
    if F.raw_from_fn(ew, sw, x)["is_nan"]:
        return "nan"
    return x & ((1 << (ew + sw)) - 1)


def fn_val_root(x, ew, sw):
    """`fn_val` with the two zero spellings collapsed.

    This is the one intentional value difference between the two RTLs:
    `rootn(+-0, 2)` is `+0` by sdd/spec/SimRISC-07 (= IEEE 754-2019),
    while hardfloat's `DivSqrtRecFN_small` implements `squareRoot`, whose
    `squareRoot(-0)` is `-0`.  Every other shape must still agree bit for bit.
    """
    v = fn_val(x, ew, sw)
    if v == 0 or v == (1 << (ew + sw - 1)):
        return 0
    return v


def check(args):
    rng = random.Random(args.seed)
    fails = 0
    summary = []

    # ── encode / decode (ops 0-3) and classify (8-9) ──────────────────────
    lines = []
    exp = {}
    for ew, sw, op in ((F.FT[0], F.FT[1], 0), (F.FO[0], F.FO[1], 2),
                       (F.FT[0], F.FT[1], 8), (F.FO[0], F.FO[1], 9)):
        for x in F.sample_fn(ew, sw, args.n, rng):
            lines.append(f"{op} {x:x} 0 0")
            exp[(op, x)] = x
    # decode: feed recFN words
    for ew, sw, op in ((F.FT[0], F.FT[1], 1), (F.FO[0], F.FO[1], 3)):
        for x in F.sample_fn(ew, sw, args.n, rng):
            rc = F.recfn_from_fn(ew, sw, x)
            lines.append(f"{op} {rc & ((1 << 64) - 1):x} {rc >> 64:x} 0")
            exp[(op, rc)] = x
    # sign injection
    for _ in range(args.n):
        hc = rng.getrandbits(64)
        hd = rng.getrandbits(64)
        for op, pos, inv in ((10, 31, False), (11, 31, True),
                             (12, 63, False), (13, 63, True)):
            lines.append(f"{op} {hc:x} {hd:x} 0")
            exp[(op, (hc, hd))] = F.sign_inject(hc, hd, pos, inv)

    vpath = os.path.join(args.workdir, "vectors_ctrl.txt")
    with open(vpath, "w") as f:
        f.write("\n".join(lines) + "\n")
    got = run_vectors(args.bin, vpath)
    if len(got) != len(lines):
        print(f"  [FAIL] vector count: sent {len(lines)} got {len(got)}")
        fails += 1
    per_op = {}
    for r in got:
        op = r["op"]
        if op in (0, 1, 2, 3, 8, 9):
            send = (r["in_hi"] << 64) | r["in_lo"]
            if op == 0:
                want = F.recfn_from_fn(F.FT[0], F.FT[1], send)
            elif op == 2:
                want = F.recfn_from_fn(F.FO[0], F.FO[1], send)
            elif op == 1:
                want = F.fn_from_recfn(F.FT[0], F.FT[1], send)
            elif op == 3:
                want = F.fn_from_recfn(F.FO[0], F.FO[1], send)
            elif op == 8:
                want = F.classify_fn(F.FT[0], F.FT[1], send)
            else:
                want = F.classify_fn(F.FO[0], F.FO[1], send)
            if r["out"] != want:
                fails += 1
                per_op[op] = per_op.get(op, 0) + 1
                if requires_show(op):
                    print(f"  [FAIL] op{op} in={send:x} want={want:x} "
                          f"got={r['out']:x}")
        else:
            hc, hd = r["in_lo"], r["in_hi"]
            pos, inv = {10: (31, False), 11: (31, True),
                        12: (63, False), 13: (63, True)}[op]
            want = F.sign_inject(hc, hd, pos, inv)
            if r["out"] != want:
                fails += 1
                per_op[op] = per_op.get(op, 0) + 1
                if requires_show(op):
                    print(f"  [FAIL] op{op} hc={hc:x} hd={hd:x} "
                          f"want={want:x} got={r['out']:x}")
    print(f"  ctrl per-op failures: {per_op}")
    summary.append(("encode/decode/classify/sign", len(got), fails))
    base_fail = fails

    # ── rounding: mine vs hardfloat vs the exact oracle ───────────────────
    for op, (name, ie, isig, oe, osig) in CONFIGS.items():
        packs = [F.raw_pack(r, ie, isig) for r in
                 F.sample_raw(ie, isig, args.n, rng)]
        lines = [f"{op} {p & ((1 << 64) - 1):x} {p >> 64:x} {mode}"
                 for p in packs for mode in (F.RNE, F.RTZ, F.RDN, F.RUP, F.RNA)]
        vpath = os.path.join(args.workdir, f"vectors_op{op}.txt")
        with open(vpath, "w") as f:
            f.write("\n".join(lines) + "\n")
        got = run_vectors(args.bin, vpath)
        if len(got) != len(lines):
            print(f"  [FAIL] {name}: vector count {len(lines)} vs {len(got)}")
            fails += 1
        bad_hf = bad_flag = bad_oracle = 0
        for r in got:
            rp = (r["in_hi"] << 64) | r["in_lo"]
            raw = F.raw_unpack(rp, ie, isig)
            mine_v = F.recfn_value(r["out"], oe, osig)
            hf_v = F.recfn_value(r["hf_out"], oe, osig)
            ol, ofl = F.round_exact(ie, isig, oe, osig, raw, r["mode"])
            or_v = F.recfn_value(ol, oe, osig)
            if mine_v != hf_v:
                bad_hf += 1
                if bad_hf <= 6:
                    print(f"  [DIFF] {name} mode={r['mode']} "
                          f"pack={rp:x} mine={r['out']:x} hf={r['hf_out']:x} "
                          f"mine_v={mine_v:x} hf_v={hf_v:x}")
            if r["flags"] != rev5(r["hf_flags"]):
                bad_flag += 1
                if bad_flag <= 6:
                    print(f"  [FLAG] {name} mode={r['mode']} pack={rp:x} "
                          f"mine={r['flags']:x} hf={rev5(r['hf_flags']):x}")
            if mine_v != or_v or r["flags"] != ofl:
                bad_oracle += 1
                if bad_oracle <= 6:
                    print(f"  [ORACLE] {name} mode={r['mode']} pack={rp:x} "
                          f"mine_v={mine_v:x}/{r['flags']:x} "
                          f"oracle={or_v:x}/{ofl:x}")
        print(f"  {name}: {len(got)} vectors | hf-value-diff={bad_hf} "
              f"hf-flag-diff={bad_flag} oracle-diff={bad_oracle}")
        fails += bad_hf + bad_flag + bad_oracle
        summary.append((name, len(got), bad_hf + bad_flag + bad_oracle))

    # ── conversions: mine vs hardfloat vs the oracle ─────
    MODES = (F.RNE, F.RTZ, F.RDN, F.RUP, F.RNA)
    # op -> (name, srcExp, srcSig, intWidth) / i2f (name, intWidth, outE, outS)
    F2I = {14: ("f2i ft->t32", F.FT[0], F.FT[1], 32),
           15: ("f2i ft->o64", F.FT[0], F.FT[1], 64),
           16: ("f2i fo->t32", F.FO[0], F.FO[1], 32),
           17: ("f2i fo->o64", F.FO[0], F.FO[1], 64)}
    I2F = {18: ("i2f t32->ft", 32, F.FT[0], F.FT[1]),
           19: ("i2f o64->ft", 64, F.FT[0], F.FT[1]),
           20: ("i2f t32->fo", 32, F.FO[0], F.FO[1]),
           21: ("i2f o64->fo", 64, F.FO[0], F.FO[1])}
    F2F = {22: ("f2f ft2fo", F.FT[0], F.FT[1], F.FO[0], F.FO[1]),
           23: ("f2f fo2ft", F.FO[0], F.FO[1], F.FT[0], F.FT[1])}

    for op, (name, ew, sw, iw) in F2I.items():
        vals = F.sample_fn(ew, sw, args.n, rng)
        lines = [f"{op} {x:x} {signed:x} {mode}"
                 for x in vals for signed in (0, 1) for mode in MODES]
        got = run_vectors(args.bin, _write(args, f"vectors_op{op}.txt", lines),
                          )
        bad_hf = bad_flag = bad_oracle = 0
        for r in got:
            x, signed = r["in_lo"], bool(r["in_hi"] & 1)
            want, wflags = F.f2i_exact(ew, sw, x, iw, signed, r["mode"])
            if r["out"] != want or r["flags"] != wflags:
                bad_oracle += 1
                if bad_oracle <= 6:
                    print(f"  [ORACLE] {name} x={x:x} signed={signed} "
                          f"mode={r['mode']} want={want:x}/{wflags:x} "
                          f"got={r['out']:x}/{r['flags']:x}")
            # an unordered pair is a NaN constant (canonical here, hardfloat
            # keeps sNaN for its signalling form) => compare only the ordered
            # values with hardfloat; the oracle checks the NaN bits above
            ordered = not (F.raw_from_fn(ew, sw, r["in_lo"])["is_nan"] or
                           F.raw_from_fn(ew, sw, r["in_hi"])["is_nan"])
            if ordered and r["out"] != r["hf_out"]:
                bad_hf += 1
                if bad_hf <= 6:
                    print(f"  [DIFF] {name} x={x:x} signed={signed} "
                          f"mode={r['mode']} mine={r['out']:x} "
                          f"hf={r['hf_out']:x}")
            if r["flags"] != r["hf_flags"]:
                bad_flag += 1
                if bad_flag <= 6:
                    print(f"  [FLAG] {name} x={x:x} signed={signed} "
                          f"mode={r['mode']} mine={r['flags']:x} "
                          f"hf={r['hf_flags']:x}")
        print(f"  {name}: {len(got)} vectors | hf-value-diff={bad_hf} "
              f"hf-flag-diff={bad_flag} oracle-diff={bad_oracle}")
        fails += bad_hf + bad_flag + bad_oracle
        summary.append((name, len(got), bad_hf + bad_flag + bad_oracle))

    for op, (name, iw, oe, osig) in I2F.items():
        vals = F.sample_ints(iw, args.n, rng)
        lines = [f"{op} {v:x} {signed:x} {mode}"
                 for v in vals for signed in (0, 1) for mode in MODES]
        got = run_vectors(args.bin, _write(args, f"vectors_op{op}.txt", lines))
        bad_hf = bad_flag = bad_oracle = 0
        for r in got:
            v, signed = r["in_lo"], bool(r["in_hi"] & 1)
            want_rec, wflags = F.i2f_exact(iw, oe, osig, v, signed, r["mode"])
            want = F.fn_from_recfn(oe, osig, want_rec)
            if r["out"] != want or r["flags"] != wflags:
                bad_oracle += 1
                if bad_oracle <= 6:
                    print(f"  [ORACLE] {name} v={v:x} signed={signed} "
                          f"mode={r['mode']} want={want:x}/{wflags:x} "
                          f"got={r['out']:x}/{r['flags']:x}")
            if fn_val(r["out"], oe, osig) != fn_val(r["hf_out"], oe, osig):
                bad_hf += 1
                if bad_hf <= 6:
                    print(f"  [DIFF] {name} v={v:x} signed={signed} "
                          f"mode={r['mode']} mine={r['out']:x} "
                          f"hf={r['hf_out']:x}")
            if r["flags"] != r["hf_flags"]:
                bad_flag += 1
                if bad_flag <= 6:
                    print(f"  [FLAG] {name} v={v:x} signed={signed} "
                          f"mode={r['mode']} mine={r['flags']:x} "
                          f"hf={r['hf_flags']:x}")
        print(f"  {name}: {len(got)} vectors | hf-value-diff={bad_hf} "
              f"hf-flag-diff={bad_flag} oracle-diff={bad_oracle}")
        fails += bad_hf + bad_flag + bad_oracle
        summary.append((name, len(got), bad_hf + bad_flag + bad_oracle))

    for op, (name, sew, ssw, dew, dsw) in F2F.items():
        vals = F.sample_fn(sew, ssw, args.n, rng)
        lines = [f"{op} {x:x} 0 {mode}" for x in vals for mode in MODES]
        got = run_vectors(args.bin, _write(args, f"vectors_op{op}.txt", lines))
        bad_hf = bad_flag = bad_oracle = 0
        for r in got:
            x = r["in_lo"]
            want_rec, wflags = F.f2f_exact(sew, ssw, dew, dsw, x, r["mode"])
            want = F.fn_from_recfn(dew, dsw, want_rec)
            if r["out"] != want or r["flags"] != wflags:
                bad_oracle += 1
                if bad_oracle <= 6:
                    print(f"  [ORACLE] {name} x={x:x} mode={r['mode']} "
                          f"want={want:x}/{wflags:x} got={r['out']:x}/{r['flags']:x}")
            if fn_val(r["out"], dew, dsw) != fn_val(r["hf_out"], dew, dsw):
                bad_hf += 1
                if bad_hf <= 6:
                    print(f"  [DIFF] {name} x={x:x} mode={r['mode']} "
                          f"mine={r['out']:x} hf={r['hf_out']:x}")
            if r["flags"] != r["hf_flags"]:
                bad_flag += 1
                if bad_flag <= 6:
                    print(f"  [FLAG] {name} x={x:x} mode={r['mode']} "
                          f"mine={r['flags']:x} hf={r['hf_flags']:x}")
        print(f"  {name}: {len(got)} vectors | hf-value-diff={bad_hf} "
              f"hf-flag-diff={bad_flag} oracle-diff={bad_oracle}")
        fails += bad_hf + bad_flag + bad_oracle
        summary.append((name, len(got), bad_hf + bad_flag + bad_oracle))

    # ── `fo2ft` overflow, cell by cell (sdd/spec/SimRISC-07 = IEEE 754-2019
    # restored) ─────────────────
    # Eight input shapes x the five static directions.  The expected
    # (value, rf0[4:0]) below are transcribed from the rule -- round the exact
    # value with an UNBOUNDED exponent in the selected direction, and only if
    # that magnitude exceeds `ft_max` replace it by `±Inf` (RNE/RNA, RUP on a
    # positive overflow, RDN on a negative one) or by `±ft_max` (the other
    # three cells), raising `OF|NX` -- **not** taken from the oracle, so the
    # table is an independent opinion next to hardfloat and `idl_fp`.
    #
    # `sev` = the largest double (overflow in every direction), `mild` = one
    # double ulp above the midpoint between `ft_max` and 2^128, `mid` = that
    # midpoint (a tie: RNE goes up to 2^128 and overflows), `ftmax` = exactly
    # `ft_max` (no exception at all).  A `mild`/`mid` value that the direction
    # rounds down to `ft_max` is *not* an overflow: it reports `NX` only.
    FT_MAX = 0x7F7FFFFF
    FT_MAX_NEG = 0xFF7FFFFF
    INF = 0x7F800000
    INF_NEG = 0xFF800000
    OFNX = F.OF | F.NX
    OVF_ROWS = (
        # shape, fo input bits, expected (value, flags) in MODES order
        ("pos_sev", 0x7FEFFFFFFFFFFFFF,
         ((INF, OFNX), (FT_MAX, OFNX), (FT_MAX, OFNX), (INF, OFNX),
          (INF, OFNX))),
        ("neg_sev", 0xFFEFFFFFFFFFFFFF,
         ((INF_NEG, OFNX), (FT_MAX_NEG, OFNX), (INF_NEG, OFNX),
          (FT_MAX_NEG, OFNX), (INF_NEG, OFNX))),
        ("pos_mild", 0x47EFFFFFF0000001,
         ((INF, OFNX), (FT_MAX, F.NX), (FT_MAX, F.NX), (INF, OFNX),
          (INF, OFNX))),
        ("neg_mild", 0xC7EFFFFFF0000001,
         ((INF_NEG, OFNX), (FT_MAX_NEG, F.NX), (INF_NEG, OFNX),
          (FT_MAX_NEG, F.NX), (INF_NEG, OFNX))),
        ("pos_mid", 0x47EFFFFFF0000000,
         ((INF, OFNX), (FT_MAX, F.NX), (FT_MAX, F.NX), (INF, OFNX),
          (INF, OFNX))),
        ("neg_mid", 0xC7EFFFFFF0000000,
         ((INF_NEG, OFNX), (FT_MAX_NEG, F.NX), (INF_NEG, OFNX),
          (FT_MAX_NEG, F.NX), (INF_NEG, OFNX))),
        ("pos_ftmax", 0x47EFFFFFE0000000,
         ((FT_MAX, 0), (FT_MAX, 0), (FT_MAX, 0), (FT_MAX, 0), (FT_MAX, 0))),
        ("neg_ftmax", 0xC7EFFFFFE0000000,
         ((FT_MAX_NEG, 0), (FT_MAX_NEG, 0), (FT_MAX_NEG, 0),
          (FT_MAX_NEG, 0), (FT_MAX_NEG, 0))),
    )
    ovf_lines, ovf_want = [], []
    for shape, x, table in OVF_ROWS:
        for mode, (wv, wf) in zip(MODES, table):
            ovf_lines.append(f"23 {x:x} 0 {mode}")
            ovf_want.append((f"{shape}", wv, wf))
    got = run_vectors(args.bin,
                      _write(args, "vectors_fo2ft_ovf.txt", ovf_lines))
    if len(got) != len(ovf_lines):
        print(f"  [FAIL] f2f fo2ft ovf: sent {len(ovf_lines)} got {len(got)}")
        fails += 1
    ovf_table = ovf_hf = ovf_hfflag = ovf_oracle = 0
    for r, (cname, wv, wf) in zip(got, ovf_want):
        mine = r["out"]                     # the conversion outputs an FN word
        if (mine, r["flags"]) != (wv, wf):
            ovf_table += 1
            if ovf_table <= 8:
                print(f"  [TABLE] {cname:10s} mode={r['mode']} "
                      f"want={wv:08x}/{wf:02x} mine={mine:08x}/{r['flags']:02x}")
        if fn_val(r["out"], F.FT[0], F.FT[1]) != \
                fn_val(r["hf_out"], F.FT[0], F.FT[1]):
            ovf_hf += 1
            if ovf_hf <= 8:
                print(f"  [DIFF] {cname} mode={r['mode']} mine={r['out']:x} "
                      f"hf={r['hf_out']:x}")
        if r["flags"] != r["hf_flags"]:
            ovf_hfflag += 1
            if ovf_hfflag <= 8:
                print(f"  [FLAG] {cname} mode={r['mode']} "
                      f"mine={r['flags']:x} hf={r['hf_flags']:x}")
        want_rec, wflags = F.f2f_exact(F.FO[0], F.FO[1], F.FT[0], F.FT[1],
                                       r["in_lo"], r["mode"])
        if (mine, r["flags"]) != (F.fn_from_recfn(F.FT[0], F.FT[1], want_rec),
                                  wflags):
            ovf_oracle += 1
            if ovf_oracle <= 8:
                print(f"  [ORACLE] {cname} mode={r['mode']} "
                      f"mine={mine:08x}/{r['flags']:02x} "
                      f"oracle={F.fn_from_recfn(F.FT[0], F.FT[1], want_rec):08x}"
                      f"/{wflags:02x}")
    print(f"  f2f fo2ft ovf: {len(got)} vectors | table-diff={ovf_table} "
          f"hf-value-diff={ovf_hf} hf-flag-diff={ovf_hfflag} "
          f"oracle-diff={ovf_oracle}")
    fails += ovf_table + ovf_hf + ovf_hfflag + ovf_oracle
    summary.append(("f2f fo2ft ovf", len(got),
                    ovf_table + ovf_hf + ovf_hfflag + ovf_oracle))

    # ── `fo2ft` underflow boundary (IEEE 754-2019 after rounding) ─────────
    # The expected values are transcribed from sdd/spec/SimRISC-07「异常与标志」
    # (IEEE 754-2019): round the exact value to ft precision as though
    # the exponent range were unbounded; it is tiny iff that tentative result
    # is strictly below the smallest normal, and UF needs tiny + inexact.  The
    # final target rounding keeps the subnormal grid, so a tiny value can
    # still be delivered as the smallest normal `0x00800000`.  The nearest
    # directions differ at the two boundary shapes:
    #   minnorm  = 0x380FFFFFEF800000 (tiny for RNE/RTZ/RDN/RNA; RUP's
    #              tentative rounding reaches min normal, so NX only)
    #   maxbelow = 0x380FFFFFFFFFFFFF (half a tentative ulp below min normal:
    #              RNE/RNA/RUP reach min normal, RTZ/RDN stay tiny)
    #   subexact = 2^-149 (an exact ft subnormal: tiny but exact, no flags)
    #   minfo    = the smallest positive double (tiny; underflows to 0)
    UF_ROWS = (
        ("minnorm", 0x380FFFFFEF800000, (
            (0x00800000, F.UF | F.NX), (0x007FFFFF, F.UF | F.NX),
            (0x007FFFFF, F.UF | F.NX), (0x00800000, F.NX),
            (0x00800000, F.UF | F.NX))),
        ("maxbelow", 0x380FFFFFFFFFFFFF, (
            (0x00800000, F.NX), (0x007FFFFF, F.UF | F.NX),
            (0x007FFFFF, F.UF | F.NX), (0x00800000, F.NX),
            (0x00800000, F.NX))),
        ("subexact", 0x36A0000000000000, (
            (0x00000001, 0), (0x00000001, 0), (0x00000001, 0),
            (0x00000001, 0), (0x00000001, 0))),
        ("zero", 0x0000000000000000, (
            (0x00000000, 0), (0x00000000, 0), (0x00000000, 0),
            (0x00000000, 0), (0x00000000, 0))),
        ("minfo", 0x0000000000000001, (
            (0x00000000, F.UF | F.NX), (0x00000000, F.UF | F.NX),
            (0x00000000, F.UF | F.NX), (0x00000001, F.UF | F.NX),
            (0x00000000, F.UF | F.NX))),
        ("minnorm_neg", 0xB80FFFFFEF800000, (
            (0x80800000, F.UF | F.NX), (0x807FFFFF, F.UF | F.NX),
            (0x80800000, F.NX), (0x807FFFFF, F.UF | F.NX),
            (0x80800000, F.UF | F.NX))),
        ("maxbelow_neg", 0xB80FFFFFFFFFFFFF, (
            (0x80800000, F.NX), (0x807FFFFF, F.UF | F.NX),
            (0x80800000, F.NX), (0x807FFFFF, F.UF | F.NX),
            (0x80800000, F.NX))),
    )
    uf_lines, uf_want = [], []
    for shape, x, table in UF_ROWS:
        for mode, (wv, wf) in zip(MODES, table):
            uf_lines.append(f"23 {x:x} 0 {mode}")
            uf_want.append((shape, wv, wf))
    got = run_vectors(args.bin, _write(args, "vectors_fo2ft_uf.txt",
                                       uf_lines))
    if len(got) != len(uf_lines):
        print(f"  [FAIL] f2f fo2ft uf: sent {len(uf_lines)} got {len(got)}")
        fails += 1
    uf_table = uf_hf = uf_hfflag = uf_oracle = 0
    for r, (cname, wv, wf) in zip(got, uf_want):
        mine = r["out"]
        if (mine, r["flags"]) != (wv, wf):
            uf_table += 1
            if uf_table <= 8:
                print(f"  [TABLE] {cname:12s} mode={r['mode']} "
                      f"want={wv:08x}/{wf:02x} mine={mine:08x}/{r['flags']:02x}")
        if fn_val(r["out"], F.FT[0], F.FT[1]) != \
                fn_val(r["hf_out"], F.FT[0], F.FT[1]):
            uf_hf += 1
            if uf_hf <= 8:
                print(f"  [DIFF] {cname} mode={r['mode']} mine={r['out']:x} "
                      f"hf={r['hf_out']:x}")
        if r["flags"] != r["hf_flags"]:
            uf_hfflag += 1
            if uf_hfflag <= 8:
                print(f"  [FLAG] {cname} mode={r['mode']} "
                      f"mine={r['flags']:x} hf={r['hf_flags']:x}")
        want_rec, wflags = F.f2f_exact(F.FO[0], F.FO[1], F.FT[0], F.FT[1],
                                       r["in_lo"], r["mode"])
        if (mine, r["flags"]) != (F.fn_from_recfn(F.FT[0], F.FT[1], want_rec),
                                  wflags):
            uf_oracle += 1
            if uf_oracle <= 8:
                print(f"  [ORACLE] {cname} mode={r['mode']} "
                      f"mine={mine:08x}/{r['flags']:02x} "
                      f"oracle={F.fn_from_recfn(F.FT[0], F.FT[1], want_rec):08x}"
                      f"/{wflags:02x}")
    print(f"  f2f fo2ft uf: {len(got)} vectors | table-diff={uf_table} "
          f"hf-value-diff={uf_hf} hf-flag-diff={uf_hfflag} "
          f"oracle-diff={uf_oracle}")
    fails += uf_table + uf_hf + uf_hfflag + uf_oracle
    summary.append(("f2f fo2ft uf", len(got),
                    uf_table + uf_hf + uf_hfflag + uf_oracle))

    # ── the divide-by-zero (`DZ`) lane of the rounding primitive ───────────
    # m12-011 tied `infiniteExc` to zero, so this lane had never been
    # compared.  With the flag raised the primitive's own output pattern for a
    # plain normal input is not an architectural value (the real producer, the
    # division family, drives `in.isInf`, arriving), so
    # what is asserted here is: the `DZ` bit is raised (plus the `NX` of an
    # inexact input), the sign is the input's, the result is ±Infinity for the
    # input shapes the division family drives (`in` zero or infinite), and the
    # whole value/flag word equals hardfloat's bit for bit.
    vals = F.sample_fn(F.FT[0], F.FT[1], args.n, rng)
    lines = [f"24 {x:x} 0 {mode}" for x in vals for mode in MODES]
    got = run_vectors(args.bin, _write(args, "vectors_op24.txt", lines))
    dz_bad = dz_hf = 0
    dz_inf_checked = 0
    for r in got:
        x = r["in_lo"]
        raw = F.raw_from_fn(F.FT[0], F.FT[1], x)
        _, own_flags = F.round_exact(F.FT[0], F.FT[1], F.FT[0], F.FT[1],
                                     raw, F.RNE)
        want_flags = F.DZ | (own_flags & F.NX)
        if F.recfn_value(r["out"], F.FT[0], F.FT[1]) != \
                F.recfn_value(r["hf_out"], F.FT[0], F.FT[1]) or \
                r["flags"] != r["hf_flags"]:
            dz_hf += 1
            if dz_hf <= 6:
                print(f"  [DIFF] dz x={x:x} mine={r['out']:x}/{r['flags']:x} "
                      f"hf={r['hf_out']:x}/{r['hf_flags']:x}")
        inf_pattern = (raw["sign"] << (F.FT[0] + F.FT[1])) | \
            ((6 << (F.FT[0] - 2)) << (F.FT[1] - 1))
        want_value = r["out"]
        if raw["is_zero"] or raw["is_inf"]:
            want_value = inf_pattern
            dz_inf_checked += 1
        if r["flags"] != want_flags or r["out"] != want_value or \
                (not raw["is_nan"] and
                 (r["out"] >> (F.FT[0] + F.FT[1])) != raw["sign"]):
            dz_bad += 1
            if dz_bad <= 6:
                print(f"  [ORACLE] dz x={x:x} want={want_value:x}/{want_flags:x} "
                      f"got={r['out']:x}/{r['flags']:x}")
    ndz = sum(1 for r in got if (r["flags"] & F.DZ) != 0)
    print(f"  dz lane: {len(got)} vectors | hf-diff={dz_hf} oracle-diff={dz_bad} "
          f"dz-flag-raised={ndz} inf-shape-checked={dz_inf_checked}")
    fails += dz_hf + dz_bad
    summary.append(("dz lane", len(got), dz_hf + dz_bad))

    # ── arithmetic family ──────────────────────────────
    # add/sub/mul/fma: value compared against hardfloat's RTL (NaNs collapsed,
    # since the two implementations pick different NaN payloads) and against
    # the exact oracle bit for bit (the DADAO payload rule is part of the
    # contract).  compare: ordered values against hardfloat's lt/eq/gt; an
    # unordered pair is the canonical quiet NaN for both
    # forms, so the NaN *value* is not compared with hardfloat (it keeps a
    # signalling NaN for its signalling form) -- the oracle below decides it.
    # Flags are compared strictly against hardfloat's own form (signalling
    # compare raises NV on any unordered pair; quiet compare raises it for an
    # sNaN input only), which is exactly sdd/spec/SimRISC-07 . min/max have no
    # hardfloat counterpart: oracle only.
    BIN = {25: ("add ft", F.FT, False), 26: ("sub ft", F.FT, True),
           27: ("mul ft", F.FT, None),
           29: ("add fo", F.FO, False), 30: ("sub fo", F.FO, True),
           31: ("mul fo", F.FO, None)}
    FMA = {28: ("fma ft", F.FT), 32: ("fma fo", F.FO)}
    CMP = {33: ("qcmp ft", F.FT, False), 34: ("scmp ft", F.FT, True),
           35: ("qcmp fo", F.FO, False), 36: ("scmp fo", F.FO, True)}
    MM = {37: ("min ft", F.FT, False), 38: ("max ft", F.FT, True),
          39: ("min fo", F.FO, False), 40: ("max fo", F.FO, True)}
    MODES = (F.RNE, F.RTZ, F.RDN, F.RUP, F.RNA)

    for op, (name, (ew, sw), sub) in BIN.items():
        pairs = F.sample_pairs(ew, sw, args.n, rng)
        lines = [f"{op} {a:x} {b:x} {mode} 0"
                 for (a, b) in pairs for mode in MODES]
        got = run_vectors(args.bin, _write(args, f"vectors_op{op}.txt", lines))
        bad_hf = bad_flag = bad_oracle = 0
        for r in got:
            a, b, mode = r["in_lo"], r["in_hi"], r["mode"]
            if sub is None:
                want, wflags = F.mul_exact(ew, sw, a, b, mode)
            else:
                want, wflags = F.add_exact(ew, sw, a, b, sub, mode)
            if r["out"] != want or r["flags"] != wflags:
                bad_oracle += 1
                if bad_oracle <= 6:
                    print(f"  [ORACLE] {name} a={a:x} b={b:x} mode={mode} "
                          f"want={want:x}/{wflags:x} got={r['out']:x}/{r['flags']:x}")
            if fn_val(r["out"], ew, sw) != fn_val(r["hf_out"], ew, sw):
                bad_hf += 1
                if bad_hf <= 6:
                    print(f"  [DIFF] {name} a={a:x} b={b:x} mode={mode} "
                          f"mine={r['out']:x} hf={r['hf_out']:x}")
            if r["flags"] != r["hf_flags"]:
                bad_flag += 1
                if bad_flag <= 6:
                    print(f"  [FLAG] {name} a={a:x} b={b:x} mode={mode} "
                          f"mine={r['flags']:x} hf={r['hf_flags']:x}")
        print(f"  {name}: {len(got)} vectors | hf-value-diff={bad_hf} "
              f"hf-flag-diff={bad_flag} oracle-diff={bad_oracle}")
        fails += bad_hf + bad_flag + bad_oracle
        summary.append((name, len(got), bad_hf + bad_flag + bad_oracle))

    for op, (name, (ew, sw)) in FMA.items():
        triples = F.sample_fma_triples(ew, sw, args.n, rng)
        lines = [f"{op} {a:x} {b:x} {mode} {c:x}"
                 for (a, b, c) in triples for mode in MODES]
        got = run_vectors(args.bin, _write(args, f"vectors_op{op}.txt", lines))
        bad_hf = bad_flag = bad_oracle = 0
        for r in got:
            a, b, c, mode = r["in_lo"], r["in_hi"], r["in_extra"], r["mode"]
            want, wflags = F.fma_exact(ew, sw, a, b, c, mode)
            if r["out"] != want or r["flags"] != wflags:
                bad_oracle += 1
                if bad_oracle <= 6:
                    print(f"  [ORACLE] {name} a={a:x} b={b:x} c={c:x} "
                          f"mode={mode} want={want:x}/{wflags:x} "
                          f"got={r['out']:x}/{r['flags']:x}")
            if fn_val(r["out"], ew, sw) != fn_val(r["hf_out"], ew, sw):
                bad_hf += 1
                if bad_hf <= 6:
                    print(f"  [DIFF] {name} a={a:x} b={b:x} c={c:x} "
                          f"mode={mode} mine={r['out']:x} hf={r['hf_out']:x}")
            if r["flags"] != r["hf_flags"]:
                bad_flag += 1
                if bad_flag <= 6:
                    print(f"  [FLAG] {name} a={a:x} b={b:x} c={c:x} "
                          f"mode={mode} mine={r['flags']:x} hf={r['hf_flags']:x}")
        print(f"  {name}: {len(got)} vectors | hf-value-diff={bad_hf} "
              f"hf-flag-diff={bad_flag} oracle-diff={bad_oracle}")
        fails += bad_hf + bad_flag + bad_oracle
        summary.append((name, len(got), bad_hf + bad_flag + bad_oracle))

    for op, (name, (ew, sw), signaling) in CMP.items():
        pairs = F.sample_pairs(ew, sw, max(1, args.n // 4), rng)
        lines = [f"{op} {a:x} {b:x} 0 0" for (a, b) in pairs]
        got = run_vectors(args.bin, _write(args, f"vectors_op{op}.txt", lines))
        bad_hf = bad_flag = bad_oracle = 0
        for r in got:
            a, b = r["in_lo"], r["in_hi"]
            want, wflags = F.cmp_exact(ew, sw, a, b, signaling)
            if r["out"] != want or r["flags"] != wflags:
                bad_oracle += 1
                if bad_oracle <= 6:
                    print(f"  [ORACLE] {name} a={a:x} b={b:x} "
                          f"want={want:x}/{wflags:x} got={r['out']:x}/{r['flags']:x}")
            # an unordered pair is a NaN constant (canonical here, hardfloat
            # keeps sNaN for its signalling form) => compare only the ordered
            # values with hardfloat; the oracle checks the NaN bits above
            ordered = not (F.raw_from_fn(ew, sw, r["in_lo"])["is_nan"] or
                           F.raw_from_fn(ew, sw, r["in_hi"])["is_nan"])
            if ordered and r["out"] != r["hf_out"]:
                bad_hf += 1
                if bad_hf <= 6:
                    print(f"  [DIFF] {name} a={a:x} b={b:x} "
                          f"mine={r['out']:x} hf={r['hf_out']:x}")
            if r["flags"] != r["hf_flags"]:
                bad_flag += 1
                if bad_flag <= 6:
                    print(f"  [FLAG] {name} a={a:x} b={b:x} "
                          f"mine={r['flags']:x} hf={r['hf_flags']:x}")
        print(f"  {name}: {len(got)} vectors | hf-value-diff={bad_hf} "
              f"hf-flag-diff={bad_flag} "
              f"oracle-diff={bad_oracle}")
        fails += bad_hf + bad_flag + bad_oracle
        summary.append((name, len(got), bad_hf + bad_flag + bad_oracle))

    ovf_lines, ovf_want = [], []
    for fmt, shape, a, b, c, table in FMA_OVF_ROWS:
        op = 28 if fmt == "ft" else 32
        for mode, (wv, wf) in zip(OVF_MODES, table):
            ovf_lines.append(f"{op} {a:x} {b:x} {mode} {c:x}")
            ovf_want.append((f"{fmt}/{shape}", fmt, a, b, c, mode, wv, wf))
    got = run_vectors(args.bin,
                      _write(args, "vectors_fma_ovf.txt", ovf_lines))
    if len(got) != len(ovf_lines):
        print(f"  [FAIL] fma ovf: sent {len(ovf_lines)} got {len(got)}")
        fails += 1
    ovf_table = ovf_hf = ovf_hfflag = ovf_oracle = 0
    cells = {}
    for r, (cname, fmt, a, b, c, mode, wv, wf) in zip(got, ovf_want):
        ew, sw = F.FT if fmt == "ft" else F.FO
        mask = (1 << (ew + sw)) - 1
        mine = r["out"] & mask
        cells.setdefault(cname, []).append((mode, mine, r["flags"]))
        if (mine, r["flags"]) != (wv, wf):
            ovf_table += 1
            if ovf_table <= 8:
                print(f"  [TABLE] {cname:12s} mode={mode} "
                      f"want={wv:016x}/{wf:02x} mine={mine:016x}"
                      f"/{r['flags']:02x}")
        if fn_val(r["out"], ew, sw) != fn_val(r["hf_out"], ew, sw):
            ovf_hf += 1
            if ovf_hf <= 8:
                print(f"  [DIFF] {cname} mode={mode} mine={mine:x} "
                      f"hf={r['hf_out'] & mask:x}")
        if r["flags"] != r["hf_flags"]:
            ovf_hfflag += 1
            if ovf_hfflag <= 8:
                print(f"  [FLAG] {cname} mode={mode} mine={r['flags']:x} "
                      f"hf={r['hf_flags']:x}")
        ow, ofl = F.fma_exact(ew, sw, a, b, c, mode)
        if (mine, r["flags"]) != (ow & mask, ofl):
            ovf_oracle += 1
            if ovf_oracle <= 8:
                print(f"  [ORACLE] {cname} mode={mode} mine={mine:x}"
                      f"/{r['flags']:x} oracle={ow & mask:x}/{ofl:x}")
    for cname, row in cells.items():
        print(f"  fma ovf {cname:12s} "
              + " ".join(f"{n}={v:016x}/{f:02x}"
                         for n, (_m, v, f)
                         in zip(("RNE", "RTZ", "RDN", "RUP"), row)))
    print(f"  fma ovf: {len(got)} vectors | table-diff={ovf_table} "
          f"hf-value-diff={ovf_hf} hf-flag-diff={ovf_hfflag} "
          f"oracle-diff={ovf_oracle}")
    fails += ovf_table + ovf_hf + ovf_hfflag + ovf_oracle
    summary.append(("fma ovf", len(got),
                    ovf_table + ovf_hf + ovf_hfflag + ovf_oracle))

    # ── arithmetic underflow boundary: the same after-rounding tininess rule
    # `min_normal * (1 - 2^-24)` is exactly `min_normal - 2^-150`, a 24-bit
    # value below min normal, so the unbounded-exponent tentative rounding is
    # tiny for every direction; the final subnormal-grid rounding hits the
    # half-ulp tie at `0x007FFFFF.5` (RNE goes to the even min normal).
    # Transcribed from sdd/spec/SimRISC-07「异常与标志」 / IEEE 754-2019.
    MUL_UF_ROWS = (
        ("ft_pos", 0x00800000, 0x3F7FFFFF, (
            (0x00800000, F.UF | F.NX), (0x007FFFFF, F.UF | F.NX),
            (0x007FFFFF, F.UF | F.NX), (0x00800000, F.UF | F.NX),
            (0x00800000, F.UF | F.NX))),
        ("ft_neg", 0x80800000, 0x3F7FFFFF, (
            (0x80800000, F.UF | F.NX), (0x807FFFFF, F.UF | F.NX),
            (0x80800000, F.UF | F.NX), (0x807FFFFF, F.UF | F.NX),
            (0x80800000, F.UF | F.NX))),
    )
    muf_lines, muf_want = [], []
    for shape, a, b, table in MUL_UF_ROWS:
        for mode, (wv, wf) in zip(MODES, table):
            muf_lines.append(f"27 {a:x} {b:x} {mode} 0")
            muf_want.append((shape, a, b, wv, wf))
    got = run_vectors(args.bin, _write(args, "vectors_mul_uf.txt", muf_lines))
    if len(got) != len(muf_lines):
        print(f"  [FAIL] mul ft uf: sent {len(muf_lines)} got {len(got)}")
        fails += 1
    muf_table = muf_hf = muf_hfflag = muf_oracle = 0
    for r, (cname, a, b, wv, wf) in zip(got, muf_want):
        mine = r["out"] & 0xFFFFFFFF
        if (mine, r["flags"]) != (wv, wf):
            muf_table += 1
            if muf_table <= 8:
                print(f"  [TABLE] mul {cname:8s} mode={r['mode']} "
                      f"want={wv:08x}/{wf:02x} mine={mine:08x}/{r['flags']:02x}")
        if fn_val(r["out"], F.FT[0], F.FT[1]) != \
                fn_val(r["hf_out"], F.FT[0], F.FT[1]):
            muf_hf += 1
            if muf_hf <= 8:
                print(f"  [DIFF] mul {cname} mode={r['mode']} "
                      f"mine={mine:x} hf={r['hf_out'] & 0xFFFFFFFF:x}")
        if r["flags"] != r["hf_flags"]:
            muf_hfflag += 1
            if muf_hfflag <= 8:
                print(f"  [FLAG] mul {cname} mode={r['mode']} "
                      f"mine={r['flags']:x} hf={r['hf_flags']:x}")
        ow, ofl = F.mul_exact(F.FT[0], F.FT[1], a, b, r["mode"])
        if (mine, r["flags"]) != (ow & 0xFFFFFFFF, ofl):
            muf_oracle += 1
            if muf_oracle <= 8:
                print(f"  [ORACLE] mul {cname} mode={r['mode']} "
                      f"mine={mine:08x}/{r['flags']:02x} "
                      f"oracle={ow:08x}/{ofl:02x}")
    print(f"  mul ft uf: {len(got)} vectors | table-diff={muf_table} "
          f"hf-value-diff={muf_hf} hf-flag-diff={muf_hfflag} "
          f"oracle-diff={muf_oracle}")
    fails += muf_table + muf_hf + muf_hfflag + muf_oracle
    summary.append(("mul ft uf", len(got),
                    muf_table + muf_hf + muf_hfflag + muf_oracle))

    for op, (name, (ew, sw), is_max) in MM.items():
        pairs = F.sample_pairs(ew, sw, max(1, args.n // 4), rng)
        lines = [f"{op} {a:x} {b:x} 0 0" for (a, b) in pairs]
        got = run_vectors(args.bin, _write(args, f"vectors_op{op}.txt", lines))
        bad_oracle = 0
        for r in got:
            a, b = r["in_lo"], r["in_hi"]
            want, wflags = F.minmax_exact(ew, sw, a, b, is_max)
            if r["out"] != want or r["flags"] != wflags:
                bad_oracle += 1
                if bad_oracle <= 6:
                    print(f"  [ORACLE] {name} a={a:x} b={b:x} "
                          f"want={want:x}/{wflags:x} got={r['out']:x}/{r['flags']:x}")
        print(f"  {name}: {len(got)} vectors | hf-value-diff=n/a "
              f"hf-flag-diff=n/a oracle-diff={bad_oracle}")
        fails += bad_oracle
        summary.append((name, len(got), bad_oracle))

    # ── divide / square root / remainder ───────────────
    # Division and the root are clocked (the TB pulses `slowStart` and ticks);
    # their value is compared against hardfloat's `DivSqrtRecFN_small` with the
    # NaN payload collapsed (the two implementations choose different NaN
    # payloads) and against the exact oracle bit for bit.  The IEEE remainder
    # has no hardfloat module, so only the oracle decides -- and since it is
    # exact, one rounding mode suffices.
    SLOW_DIV = {41: ("div ft", F.FT), 42: ("div fo", F.FO)}
    SLOW_SQRT = {43: ("sqrt ft", F.FT), 44: ("sqrt fo", F.FO)}
    SLOW_REM = {45: ("rem ft", F.FT), 46: ("rem fo", F.FO)}
    ticks = {}
    for op in list(SLOW_DIV) + list(SLOW_SQRT) + list(SLOW_REM):
        name = (SLOW_DIV.get(op) or SLOW_SQRT.get(op) or SLOW_REM.get(op))[0]
        ew, sw = (SLOW_DIV.get(op) or SLOW_SQRT.get(op) or SLOW_REM.get(op))[1]
        if op in SLOW_REM:
            pairs = F.sample_pairs(ew, sw, args.n, rng)
            lines = [f"{op} {a:x} {b:x} {F.RNE} 0" for (a, b) in pairs]
        elif op in SLOW_DIV:
            pairs = F.sample_pairs(ew, sw, args.n, rng)
            lines = [f"{op} {a:x} {b:x} {mode} 0"
                     for (a, b) in pairs for mode in MODES]
        else:
            vals = F.sample_fn(ew, sw, args.n, rng)
            lines = [f"{op} {x:x} 0 {mode} 0" for x in vals for mode in MODES]
        got = run_vectors(args.bin, _write(args, f"vectors_op{op}.txt", lines),
                          ticks)
        bad_hf = bad_flag = bad_oracle = 0
        for r in got:
            a, b, mode = r["in_lo"], r["in_hi"], r["mode"]
            if op in SLOW_DIV:
                want, wflags = F.div_exact(ew, sw, a, b, mode)
            elif op in SLOW_SQRT:
                want, wflags = F.sqrt_exact(ew, sw, a, mode)
            else:
                want, wflags = F.rem_exact(ew, sw, a, b)
            if r["out"] != want or r["flags"] != wflags:
                bad_oracle += 1
                if bad_oracle <= 8:
                    print(f"  [ORACLE] {name} a={a:x} b={b:x} mode={mode} "
                          f"want={want:x}/{wflags:x} got={r['out']:x}/{r['flags']:x}")
            if op in SLOW_REM:
                continue
            # The root's zero sign is the only intentional divergence from
            # hardfloat (`+0` per vs `squareRoot(-0) = -0`).
            mine_v = fn_val_root(r["out"], ew, sw) if op in SLOW_SQRT \
                else fn_val(r["out"], ew, sw)
            hf_v = fn_val_root(r["hf_out"], ew, sw) if op in SLOW_SQRT \
                else fn_val(r["hf_out"], ew, sw)
            if mine_v != hf_v:
                bad_hf += 1
                if bad_hf <= 6:
                    print(f"  [DIFF] {name} a={a:x} b={b:x} mode={mode} "
                          f"mine={r['out']:x} hf={r['hf_out']:x}")
            if r["flags"] != r["hf_flags"]:
                bad_flag += 1
                if bad_flag <= 6:
                    print(f"  [FLAG] {name} a={a:x} b={b:x} mode={mode} "
                          f"mine={r['flags']:x} hf={r['hf_flags']:x}")
        print(f"  {name}: {len(got)} vectors | hf-value-diff={bad_hf} "
              f"hf-flag-diff={bad_flag} oracle-diff={bad_oracle}")
        fails += bad_hf + bad_flag + bad_oracle
        summary.append((name, len(got), bad_hf + bad_flag + bad_oracle))
    if ticks:
        print("  measured latency (clock ticks to completion, per op): "
              + " ".join(f"op{o}={t}" for o, t in sorted(ticks.items())))

    # ── the two rules, point by point ──────────
    # The expected values below are transcribed from the clause, *not* taken
    # from the oracle, so this table is an independent opinion next to
    # `idl_fp` and hardfloat:
    # * `rootn(+-0, 2) = +0`, no flags (sdd/spec/SimRISC-07 = IEEE
    # 754-2019 ; the sign is cleared, the direction is irrelevant);
    #   * every NaN result is the canonical quiet NaN -- sign 0, payload all
    # zero -- for arithmetic, the conversions and the quiet
    #     compare; an sNaN input adds `NV`;
    #   * the exclusion the spec keeps: min/max returns the number for a
    #     single NaN.  (The signalling compare used to be a second exclusion
    # an sNaN result -- until aligned it to .)
    SPEC_POINTS = (
        # name, op, in_lo, in_hi, mode, value, rf0[4:0]
        ("root ft(-0)", 43, 0x80000000, 0, F.RNE, 0x00000000, 0),
        ("root ft(+0)", 43, 0x00000000, 0, F.RNE, 0x00000000, 0),
        ("root fo(-0)", 44, 0x8000000000000000, 0, F.RNE, 0, 0),
        ("root fo(+0)", 44, 0x0000000000000000, 0, F.RNE, 0, 0),
        ("root ft(-0) RUP", 43, 0x80000000, 0, F.RUP, 0x00000000, 0),
        ("root fo(-0) RDN", 44, 0x8000000000000000, 0, F.RDN, 0, 0),
        ("root ft(-4.0)", 43, 0xC0800000, 0, F.RNE, 0x7FC00000, F.NV),
        ("root fo(-4.0)", 44, 0xC010000000000000, 0, F.RNE,
         0x7FF8000000000000, F.NV),
        ("add ft(qNaN payload,1.0)", 25, 0x7FC12345, 0x3F800000, F.RNE,
         0x7FC00000, 0),
        ("sub ft(1.0,qNaN -payload)", 26, 0x3F800000, 0xFFC12345, F.RNE,
         0x7FC00000, 0),
        ("add fo(qNaN -payload,1.0)", 29, 0xFFF8000000000123,
         0x3FF0000000000000, F.RNE, 0x7FF8000000000000, 0),
        ("mul fo(1.0,qNaN payload)", 31, 0x3FF0000000000000,
         0x7FF8000000000123, F.RNE, 0x7FF8000000000000, 0),
        ("add ft(sNaN,1.0)", 25, 0x7F800001, 0x3F800000, F.RNE,
         0x7FC00000, F.NV),
        ("fo2ft(qNaN -payload)", 23, 0xFFF8000000000123, 0, F.RNE,
         0x7FC00000, 0),
        ("ft2fo(qNaN payload)", 22, 0x7FC12345, 0, F.RNE,
         0x7FF8000000000000, 0),
        ("scmp ft(qNaN,1.0)", 34, 0x7FC00000, 0x3F800000, 0,
         0x7FC00000, F.NV),
        ("scmp fo(qNaN,1.0)", 36, 0x7FF8000000000123,
         0x3FF0000000000000, 0, 0x7FF8000000000000, F.NV),
        ("qcmp fo(qNaN,1.0)", 35, 0x7FF8000000000123,
         0x3FF0000000000000, 0, 0x7FF8000000000000, 0),
        ("min fo(single qNaN)", 39, 0x7FF8000000000123,
         0x3FF0000000000000, 0, 0x3FF0000000000000, 0),
        ("min fo(qNaN,qNaN)", 39, 0x7FF8000000000123, 0x7FFC0000000000456,
         0, 0x7FF8000000000000, 0),
    )
    lines = [f"{op} {lo:x} {hi:x} {mode} 0"
             for (_n, op, lo, hi, mode, _v, _fl) in SPEC_POINTS]
    got = run_vectors(args.bin, _write(args, "vectors_spec_points.txt", lines))
    if len(got) != len(SPEC_POINTS):
        print(f"  [FAIL] spec points: sent {len(SPEC_POINTS)} got {len(got)}")
        fails += 1
    sp_bad = 0
    for r, (name, op, lo, hi, mode, wv, wfl) in zip(got, SPEC_POINTS):
        mark = "ok" if (r["out"], r["flags"]) == (wv, wfl) else "MISMATCH"
        if mark != "ok":
            sp_bad += 1
            print(f"  [SPEC] {name:30s} op{op} in={lo:x}/{hi:x} "
                  f"want={wv:x}/{wfl:x} got={r['out']:x}/{r['flags']:x}")
        print(f"  spec {name:30s} value=0x{r['out']:016x} "
              f"rf0=0x{r['flags']:02x} expect=0x{wv:016x}/0x{wfl:02x} {mark}")
    print(f"  spec points: {len(got)} vectors | table-diff={sp_bad}")
    fails += sp_bad
    summary.append(("spec points (m12-030)", len(got), sp_bad))

    # ── roundToIntegral / scaleB ───────────────────────
    # `rnd` (47/48): `inHi[5:0]` = the one-hot `immu6` code, `mode` =
    # `rf0[33:32]`.  berkeley-hardfloat has no `roundToIntegral`, so the
    # reference is the exact oracle (`idl_fp.rnd_exact`, cross-checked against
    # the shared spec-exact primitive `tdd/tools/lib/fp_spec_rnd.py` in the
    # evidence script).
    # The five static codes are driven under every `rf0[33:32]` setting too:
    # their results must not move (IEEE 754-2019 / spec).
    # `sclb` (49/50): the hardfloat reference is a multiply by `2^n` whenever
    # that power is a normal value of the format (an exact power of two, so the
    # product rounds once, i.e. genuine scaleB); outside that range there is no
    # hardfloat reference and the oracle decides.
    for op, (name, ew, sw) in ((47, ("rnd ft", F.FT[0], F.FT[1])),
                               (48, ("rnd fo", F.FO[0], F.FO[1]))):
        fmt = ">f" if (ew, sw) == F.FT else ">d"
        word = ">I" if (ew, sw) == F.FT else ">Q"

        def fnb(val):
            return struct.unpack(word, struct.pack(fmt, val))[0]

        w = ew + sw
        vals = [fnb(v) for v in (0.5, -0.5, 1.5, -1.5, 2.5, -2.5, 3.5, -3.5,
                                 0.4, -0.4, 2.7, -2.7, 1e-8, -1e-8)]
        ints = [0, 1 << (w - 1), 1, 0x7F7FFFFF if w == 32 else 0x7FEFFFFFFFFFFFFF]
        vals += ints
        vals += [1, (1 << (sw - 1)) - 1, 1 << (sw - 1)]  # subnormal / normal
        vals += F.sample_fn(ew, sw, args.n, rng)
        lines, meta = [], []
        for x in vals:
            for code in (0x01, 0x02, 0x04, 0x08, 0x10, 0x20):
                for fcs in (0, 1, 2, 3):
                    lines.append(f"{op} {x:x} {code:x} {fcs}")
                    meta.append((x, code, fcs))
        got = run_vectors(args.bin, _write(args, f"vectors_op{op}.txt", lines))
        if len(got) != len(lines):
            print(f"  [FAIL] {name}: vector count {len(lines)} vs {len(got)}")
            fails += 1
        bad_oracle = 0
        per_shape = {}
        for r, (x, code, fcs) in zip(got, meta):
            _, direction = F.mode_from_onehot(code, fcs)
            want, wflags = F.rnd_exact(ew, sw, x, direction, code == 0x20)
            if r["out"] != want or r["flags"] != wflags:
                bad_oracle += 1
                if bad_oracle <= 8:
                    print(f"  [ORACLE] {name} x={x:x} code={code:x} "
                          f"rf0={fcs} want={want:x}/{wflags:x} "
                          f"got={r['out']:x}/{r['flags']:x}")
            per_shape.setdefault((x, code), []).append(r["out"])
        moved = 0
        for (x, code), outs in per_shape.items():
            if code != 0x20 and len(set(outs)) != 1:
                moved += 1
                if moved <= 4:
                    print(f"  [STATIC] {name} x={x:x} code={code:x} moved "
                          f"with rf0[33:32]: {[f'{o:x}' for o in outs]}")
        print(f"  {name}: {len(got)} vectors | hf-value-diff=0 "
              f"oracle-diff={bad_oracle} static-rf0-sensitive={moved}")
        fails += bad_oracle + moved
        summary.append((name, len(got), bad_oracle + moved))

    MODES4 = (F.RNE, F.RTZ, F.RDN, F.RUP)
    SCLB_N = (0, 1, -1, 2, -2, 24, -24, 25, -25, 52, -52, 53, -53, 126, 127,
              -126, 128, 1023, 1024, -1022, -1023, -1074, 2000, -2000,
              2 ** 31, -(2 ** 31), 2 ** 63 - 1, -(2 ** 63))
    for op, (name, ew, sw) in ((49, ("sclb ft", F.FT[0], F.FT[1])),
                               (50, ("sclb fo", F.FO[0], F.FO[1]))):
        fmt = ">f" if (ew, sw) == F.FT else ">d"
        word = ">I" if (ew, sw) == F.FT else ">Q"

        def fnb(val):
            return struct.unpack(word, struct.pack(fmt, val))[0]

        w = ew + sw
        vals = [fnb(v) for v in (0.0, -0.0, 1.0, -1.0, 1.5, -1.5, 0.1, -0.1,
                                 1e-8, -1e-8, 3.0, -3.0)]
        vals += [1, (1 << (sw - 1)) - 1, 1 << (sw - 1),
                 0x7F800000 if w == 32 else 0x7FF0000000000000,
                 0xFF800000 if w == 32 else 0xFFF0000000000000,
                 0x7FC00000 if w == 32 else 0x7FF8000000000000,
                 0x7FC00123 if w == 32 else 0x7FF8000000000123,
                 0x7F800001 if w == 32 else 0x7FF0000000000001,
                 0x7F7FFFFF if w == 32 else 0x7FEFFFFFFFFFFFFF]
        vals += F.sample_fn(ew, sw, args.n, rng)
        # scaleB's direction is `rf0[33:32]`, which has the four directions
        # only (RNE/RTZ/RDN/RUP): `roundTiesToAway` is not encodable there.
        lines, meta = [], []
        for x in vals:
            for n in SCLB_N:
                for mode in MODES4:
                    lines.append(f"{op} {x:x} {n & ((1 << 64) - 1):x} {mode}")
                    meta.append((x, n, mode))
        got = run_vectors(args.bin, _write(args, f"vectors_op{op}.txt", lines))
        if len(got) != len(lines):
            print(f"  [FAIL] {name}: vector count {len(lines)} vs {len(got)}")
            fails += 1
        bad_oracle = bad_hf = bad_flag = 0
        emin, emax = 1 - ((1 << (ew - 1)) - 1), (1 << (ew - 1)) - 1
        hf_cases = 0
        for r, (x, n, mode) in zip(got, meta):
            want, wflags = F.sclb_exact(ew, sw, x, n, mode)
            # A NaN result's *sign* is unspecified (IEEE 754-2019): this
            # core and hardfloat clear it, softfloat/QEMU keep it, so only the
            # "is a NaN"/value distinction is asserted here (`fn_val`).
            if fn_val(r["out"], ew, sw) != fn_val(want, ew, sw) or \
                    r["flags"] != wflags:
                bad_oracle += 1
                if bad_oracle <= 8:
                    print(f"  [ORACLE] {name} x={x:x} n={n} mode={mode} "
                          f"want={want:x}/{wflags:x} "
                          f"got={r['out']:x}/{r['flags']:x}")
            if emin <= n <= emax:  # 2^n is a normal value of this format
                hf_cases += 1
                if fn_val(r["out"], ew, sw) != fn_val(r["hf_out"], ew, sw):
                    bad_hf += 1
                    if bad_hf <= 8:
                        print(f"  [DIFF] {name} x={x:x} n={n} mode={mode} "
                              f"mine={r['out']:x} hf={r['hf_out']:x}")
                if r["flags"] != r["hf_flags"]:
                    bad_flag += 1
                    if bad_flag <= 8:
                        print(f"  [FLAG] {name} x={x:x} n={n} "
                              f"mode={mode} mine={r['flags']:x} "
                              f"hf={r['hf_flags']:x}")
        print(f"  {name}: {len(got)} vectors | hf-value-diff={bad_hf} "
              f"hf-flag-diff={bad_flag} oracle-diff={bad_oracle} "
              f"hf-cases={hf_cases}")
        fails += bad_hf + bad_flag + bad_oracle
        summary.append((name, len(got), bad_hf + bad_flag + bad_oracle))

    # ── FCSR (clocked) ────────────────────────────────────────────────────
    fpath = os.path.join(args.workdir, "fcsr.txt")
    seq = [
        (0, 0x0, 0x00),  # reset value read back
        (0, 0x0, 0x01),  # NV accumulates
        (0, 0x0, 0x02),  # DZ accumulates on top
        (0, 0x0, 0x04),  # OF
        (0, 0x0, 0x08),  # UF
        (0, 0x0, 0x10),  # NX
        (1, 0x0, 0x00),  # software clear: all five flags drop
        (1, 0x7FF800037FC00003, 0x00),  # mode <- 11b (RUP), flags <- 3
        (0, 0x0, 0x10),  # NX accumulates on top of 3
        (1, 0x0000000000000000, 0x00),  # write everything: only [33:32],[4:0] take
    ]
    with open(fpath, "w") as f:
        for en, data, ff in seq:
            f.write(f"{en} {data:x} {ff}\n")
    out = subprocess.run([args.bin, "--fcsr", fpath], check=True,
                         capture_output=True, text=True).stdout
    reads = [int(l.split()[4], 16) for l in out.splitlines() if l.startswith("F")]
    const = 0x7FF800007FC00000
    want = [
        const | 0x00,
        const | 0x01,
        const | 0x03,
        const | 0x07,
        const | 0x0F,
        const | 0x1F,
        const | 0x00,
        (const | (3 << 32) | 0x03),
        (const | (3 << 32) | 0x13),
        (const & ~0x300000000) | 0x00,
    ]
    fcsr_bad = 0
    for i, (g, w) in enumerate(zip(reads, want)):
        if g != w:
            fcsr_bad += 1
            print(f"  [FAIL] fcsr step {i}: want={w:016x} got={g:016x}")
    print(f"  fcsr: {len(reads)} steps | mismatches={fcsr_bad}")
    fails += fcsr_bad
    summary.append(("fcsr", len(reads), fcsr_bad))

    print("== fp unit summary ==")
    for name, n, nf in summary:
        print(f"  {name:24s} vectors={n:6d} failed={nf}")
    print(f"  TOTAL failed={fails}")
    return 0 if fails == 0 else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--seed", type=int, default=20260111)
    args = ap.parse_args()
    os.makedirs(args.workdir, exist_ok=True)
    return check(args)


if __name__ == "__main__":
    sys.exit(main())
