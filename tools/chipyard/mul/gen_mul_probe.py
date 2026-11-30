#!/usr/bin/env python3
"""gen_mul_probe — integer multiply probe images (m19-chipyard-007).

One class per `mul.*` form: `mul.uo`/`mul.so` (rrrr, 128-bit result in the two
`rd` destinations) and the narrow `mul.{u,s}{w,t,b}` (orrr, 64-bit `rd`
destination).  Each vector writes the architectural result slots:

  mul.uo / mul.so   {hi, lo} = the 128-bit product's high / low halves
  mul.{u,s}{w,t,b}  the sign- or zero-extended low-`width` product

The expectations are computed in `check_mul.py` from plain integer arithmetic
(`spec/SimRISC-04 §1` width/sign rules) and compared against the pinned
pre-change-RTL oracle; nothing is taken from the RTL.

Usage: gen_mul_probe.py --out DIR [--class mul.uo]...
"""
from __future__ import annotations

import argparse
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "fma"))
sys.path.insert(0, str(HERE))
import tiny_probe as P  # noqa: E402

WIDTHS = {"b": 8, "w": 16, "t": 32, "o": 64}
CLASSES = ["mul.uo", "mul.so", "mul.uw", "mul.sw", "mul.ut", "mul.st",
           "mul.ub", "mul.sb"]
MASK64 = (1 << 64) - 1


def sx(value: int, width: int) -> int:
    value &= (1 << width) - 1
    if value >> (width - 1):
        value -= 1 << width
    return value


def vectors(klass):
    """(a, b) operand pairs; the high bits of narrow operands stay random."""
    width = WIDTHS[klass.split(".")[1][1]]
    mask = (1 << width) - 1
    top = 1 << (width - 1)
    specials = [0, 1, 2, 3, 7, 0x7F, 0x80, 0xFF, 0x1234, 0x8000, 0xFFFF,
                top, top - 1, mask, mask - 1, 0x80000000, 0xFFFFFFFF,
                1 << 63, MASK64, 0x5555555555555555, 0xAAAAAAAAAAAAAAAA,
                0x0123456789ABCDEF, 0xFEDCBA9876543210]
    pairs = [(a, b) for a in specials[:11] for b in specials[:4]]
    rng = random.Random(0x3A7)
    while len(pairs) < 40:
        pairs.append((rng.getrandbits(64), rng.getrandbits(64)))
    out = []
    for a, b in pairs:
        # keep the low `width` bits interesting, the high bits random: the
        # narrow forms must mask the operands, the 64-bit forms must not.
        out.append(((a & MASK64), (b & MASK64)))
    out = out[:40]
    if width < 64:
        out = [((a & mask) | (a & ~mask & MASK64 & 0xA5A5A5A5A5A5A5A5),
                (b & mask) | (b & ~mask & MASK64 & 0x5A5A5A5A5A5A5A5A))
               for a, b in out]
    return out


def expected(klass, a, b):
    """Architectural result slots from integer arithmetic (spec/SimRISC-04)."""
    width = WIDTHS[klass.split(".")[1][1]]
    signed = klass.split(".")[1][0] == "s"
    mask = (1 << width) - 1
    if width == 64:
        if signed:
            prod = sx(a, 64) * sx(b, 64)
            prod &= (1 << 128) - 1
        else:
            prod = (a & MASK64) * (b & MASK64)
        return [prod >> 64, prod & MASK64]
    au, bu = a & mask, b & mask
    prod = (sx(au, width) * sx(bu, width)) if signed else (au * bu)
    prod &= (1 << width) - 1
    if signed and (prod >> (width - 1)):
        prod |= MASK64 & ~mask          # sign-extend to 64 bits
    return [prod]


def nslots(klass):
    return 2 if WIDTHS[klass.split(".")[1][1]] == 64 else 1


def mnemonic(klass):
    """`mul.uo.ext` -> `mul.uo`: the `.ext` suffix only selects the vector set."""
    return klass[:-len(".ext")] if klass.endswith(".ext") else klass


def vectors_ext(klass):
    """m19-chipyard-014: the limb-boundary / signed-correction vectors.

    The pipelined multiplier splits each operand into 16-bit limbs and
    subtracts a two's-complement correction from the high half for the signed
    64x64 form.  These eight pairs per class put a carry across a limb boundary,
    the sign bit of both operands, or both, without leaving the class's width
    (the high bits of a narrow operand stay masked by the class rule).
    """
    width = WIDTHS[klass.split(".")[1][1]]
    mask = (1 << width) - 1
    top = 1 << (width - 1)
    pairs = [
        (0, 0),
        (top, top),                              # both sign bits set
        (mask, mask),                            # -1 * -1 per width
        (top, 1),                                # INT_MIN * 1
        (0x00000000FFFFFFFF, 0x00000000FFFFFFFF),  # carry out of limb 0/1
        (0xFFFFFFFF00000000, 0xFFFFFFFF00000000),  # all four limbs set
        (0x0000FFFFFFFF0000, 0x0001000000000000),
        (0x7FFFFFFFFFFFFFFF, 0x7FFFFFFFFFFFFFFF),  # top of the positive range
    ]
    return [((a & mask) | (a & ~mask & MASK64), (b & mask) | (b & ~mask & MASK64))
            for a, b in pairs]


def emit(klass, path):
    emit_vectors(klass, path, vectors(mnemonic(klass)))


def emit_ext(klass, path):
    emit_vectors(klass, path, vectors_ext(mnemonic(klass)))


def emit_vectors(klass, path, vs):
    mn = mnemonic(klass)
    body = []
    for a, b in vs:
        body += [
            "\tset.rd\trd6, 0x%016x" % a,
            "\tset.rd\trd7, 0x%016x" % b,
            "\tset.rd\trd5, 0x0",
            "\tset.rd\trd8, 0x0",
        ]
        if mn in ("mul.uo", "mul.so"):
            body += [
                "\t%s\t{rd5, rd8}, rd6, rd7" % mn,
                "\tSIGUPD\trd5",
                "\tSIGUPD\trd8",
            ]
        else:
            body += [
                "\t%s\trd5, rd6, rd7" % mn,
                "\tSIGUPD\trd5",
            ]
    header = [
        "@@ %s - generated by tools/chipyard/mul/gen_mul_probe.py" % klass,
        "@@ %d vectors; expected: tools/chipyard/mul/check_mul.py" % len(vs),
    ]
    P.emit_image(path, header, nslots(klass) * len(vs), body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--class", dest="klass", action="append", default=None)
    ap.add_argument("--ext", action="store_true",
                    help="emit the m19-chipyard-014 limb/sign vectors instead")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for klass in args.klass or CLASSES:
        name = klass + (".ext" if args.ext else "")
        (emit_ext if args.ext else emit)(name, out / (name + ".S"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
