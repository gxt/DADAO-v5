#!/usr/bin/env python3
"""gen_fpcvt_probe — compare / min-max / conversion / classify / scaleB probes.

One image per (operation, format [, signedness]) class.  Every vector sets the
rounding direction through `rf0[33:32]` (the six-direction forms are issued with
the dynamic code `0x20`), writes a 64-bit `rf` preset before an ft result so the
"ft writes only the low 32 bits" rule is observable, and records two slots:
the result (or class bits) and `rf0[4:0]`.

Expected values are **not** in this file: `check_fpcvt.py` uses the independent
model (`idl/tools/idl_fp.py`, derived from sdd/spec/SimRISC-07) and the pinned
pre-change-RTL oracle.

Usage: gen_fpcvt_probe.py --out DIR [--part CLASS]...
"""
from __future__ import annotations

import argparse
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "fma"))
import tiny_probe as P  # noqa: E402

ROOT = P.ROOT
sys.path.insert(0, str(ROOT / "idl" / "tools"))
import idl_fp as F  # noqa: E402

FT = (8, 24)
FO = (11, 53)
MODES = (0, 1, 2, 3)          # RNE, RTZ, RDN, RUP (rf0[33:32])
PRESET = 0xDEADBEEFCAFEF00D
SEED = 20261129
NRANDOM = 6
PAIRS_PER_PART = 40           # 4 modes x 40 = 160 vectors, 320 slots (SIG 12-bit)

# kind:  cmp | min | max | f2i | i2f | f2f | cls | sclb
# src:   fp2 (rf6,rf7) | f2i (rf6 -> rd5) | i2f (rd6 -> rf5)
#        | f2f (rf6 -> rf5) | cls (rf6 -> rd5) | sclb (rf6, rd7 -> rf5)
CLASSES = {
    "ftqcmp": ("cmp", FT, False, "ftqcmp\trd5, rf6, rf7", "fp2"),
    "ftscmp": ("cmp", FT, True, "ftscmp\trd5, rf6, rf7", "fp2"),
    "foqcmp": ("cmp", FO, False, "foqcmp\trd5, rf6, rf7", "fp2"),
    "foscmp": ("cmp", FO, True, "foscmp\trd5, rf6, rf7", "fp2"),
    "ftmin": ("min", FT, None, "ftmin\trf5, rf6, rf7", "fp2"),
    "ftmax": ("max", FT, None, "ftmax\trf5, rf6, rf7", "fp2"),
    "fomin": ("min", FO, None, "fomin\trf5, rf6, rf7", "fp2"),
    "fomax": ("max", FO, None, "fomax\trf5, rf6, rf7", "fp2"),
    "ft2it": ("f2i", FT, 32, "ft2it\trd5, rf6, 0x20", "f2i"),
    "ft2ut": ("f2i", FT, -32, "ft2ut\trd5, rf6, 0x20", "f2i"),
    "ft2io": ("f2i", FT, 64, "ft2io\trd5, rf6, 0x20", "f2i"),
    "ft2uo": ("f2i", FT, -64, "ft2uo\trd5, rf6, 0x20", "f2i"),
    "fo2it": ("f2i", FO, 32, "fo2it\trd5, rf6, 0x20", "f2i"),
    "fo2ut": ("f2i", FO, -32, "fo2ut\trd5, rf6, 0x20", "f2i"),
    "fo2io": ("f2i", FO, 64, "fo2io\trd5, rf6, 0x20", "f2i"),
    "fo2uo": ("f2i", FO, -64, "fo2uo\trd5, rf6, 0x20", "f2i"),
    "it2ft": ("i2f", FT, 32, "it2ft\trf5, rd6, 0x20", "i2f"),
    "ut2ft": ("i2f", FT, -32, "ut2ft\trf5, rd6, 0x20", "i2f"),
    "it2fo": ("i2f", FO, 32, "it2fo\trf5, rd6, 0", "i2f"),
    "ut2fo": ("i2f", FO, -32, "ut2fo\trf5, rd6, 0", "i2f"),
    "io2ft": ("i2f", FT, 64, "io2ft\trf5, rd6, 0x20", "i2f"),
    "uo2ft": ("i2f", FT, -64, "uo2ft\trf5, rd6, 0x20", "i2f"),
    "io2fo": ("i2f", FO, 64, "io2fo\trf5, rd6, 0x20", "i2f"),
    "uo2fo": ("i2f", FO, -64, "uo2fo\trf5, rd6, 0x20", "i2f"),
    "ft2fo": ("f2f", (FT, FO), None, "ft2fo\trf5, rf6, 0", "f2f"),
    "fo2ft": ("f2f", (FO, FT), None, "fo2ft\trf5, rf6, 0x20", "f2f"),
    "ftcls": ("cls", FT, None, "ftcls\trd5, rf6, 1", "cls"),
    "focls": ("cls", FO, None, "focls\trd5, rf6, 1", "cls"),
    "ftsclb": ("sclb", FT, None, "ftsclb\trf5, rf6, rd7", "sclb"),
    "fosclb": ("sclb", FO, None, "fosclb\trf5, rf6, rd7", "sclb"),
}

SCLB_N = (0, 1, -1, 2, -2, 24, -24, 126, -126, 127, -127, 128, -128,
          1022, -1022, 1023, -1023, 1024, -1024, 0x7FFFFFFFFFFFFFFF,
          -0x8000000000000000)


def vectors(klass):
    kind, fmt, arg, _mn, _src = CLASSES[klass]
    rng = random.Random(SEED)
    ew, sw = fmt if kind != "f2f" else fmt[0]
    if kind in ("cmp", "min", "max"):
        pairs = F.sample_pairs(ew, sw, NRANDOM, rng)
        out = []
        for a, b in pairs:
            for rm in MODES:
                out.append((a, b, rm, "%s a=%x b=%x rm=%d" % (klass, a, b, rm)))
        return out
    if kind == "f2i":
        vals = F.sample_fn(ew, sw, NRANDOM, rng)
        out = []
        for x in vals:
            for rm in MODES:
                out.append((x, 0, rm, "%s x=%x rm=%d" % (klass, x, rm)))
        return out
    if kind == "i2f":
        vals = F.sample_ints(abs(arg), NRANDOM, rng)
        out = []
        for v in vals:
            for rm in MODES:
                out.append((v & ((1 << abs(arg)) - 1), 0, rm,
                            "%s v=%x rm=%d" % (klass, v, rm)))
        return out
    if kind == "f2f":
        vals = F.sample_fn(ew, sw, NRANDOM, rng)
        out = []
        for x in vals:
            for rm in MODES:
                out.append((x, 0, rm, "%s x=%x rm=%d" % (klass, x, rm)))
        return out
    if kind == "cls":
        vals = F.sample_fn(ew, sw, NRANDOM, rng)
        return [(x, 0, 0, "%s x=%x" % (klass, x)) for x in vals]
    if kind == "sclb":
        vals = F.sample_fn(ew, sw, NRANDOM, rng)
        out = []
        for i, x in enumerate(vals):
            for j, n in enumerate(SCLB_N[:8]):
                rm = MODES[(i + j) % 4]
                out.append((x, n, rm, "%s x=%x n=%d rm=%d" % (klass, x, n, rm)))
        return out
    raise ValueError(kind)


def parts():
    out = []
    for klass in CLASSES:
        n = (len(vectors(klass)) + PAIRS_PER_PART - 1) // PAIRS_PER_PART
        out += ["%s.p%d" % (klass, i) for i in range(n)]
    return out


def _split(part):
    klass, idx = part.rsplit(".p", 1)
    vs = vectors(klass)
    lo = int(idx) * PAIRS_PER_PART
    return klass, vs[lo:lo + PAIRS_PER_PART]


def nslots(part):
    klass = _split(part)[0]
    return len(_split(part)[1]) * (1 if CLASSES[klass][0] == "cls" else 2)


def emit(part, path):
    klass, vs = _split(part)
    kind, fmt, arg, mnemonic, src = CLASSES[klass]
    # Only the rf-writing results follow the ft 32-bit write width; a compare
    # writes the full 64-bit rd (result -1/0/1 or the NaN pattern).
    ft = (kind in ("min", "max", "i2f", "sclb") and fmt == FT) or \
         (kind == "f2f" and fmt[1] == FT)
    body = []
    for a, b, rm, label in vs:
        body += ["\t@@ %s" % label]
        if src == "fp2":
            body += ["\tset.fo\trf6, 0x%016x" % a,
                     "\tset.fo\trf7, 0x%016x" % b]
        elif kind == "f2i":
            body += ["\tset.fo\trf6, 0x%016x" % a]
        elif kind == "i2f":
            body += ["\tset.rd\trd6, 0x%016x" % a]
        elif kind == "f2f":
            body += ["\tset.fo\trf6, 0x%016x" % a]
        elif kind == "cls":
            body += ["\tset.fo\trf6, 0x%016x" % a]
        elif kind == "sclb":
            body += ["\tset.fo\trf6, 0x%016x" % a,
                     "\tset.rd\trd7, 0x%016x" % (b & 0xFFFFFFFFFFFFFFFF)]
        if src == "cls":
            body += ["\t" + mnemonic, "\tSIGUPD\trd5"]
            continue
        if kind == "cmp":
            body += ["\tset.w\trf0, wp0, 0x0000",
                     "\t" + mnemonic,
                     "\tSIGUPD\trd5",
                     "\trf2rd\t{rd5:rd5}, {rf0:rf0}",
                     "\text.uo\trd5, rd5, 4",
                     "\tSIGUPD\trd5"]
            continue
        if kind == "f2i":
            # The result goes to the rd group, not rf; no ft write-width preset.
            body += ["\tset.w\trf0, wp0, 0x0000",
                     "\tset.w\trf0, wp2, %d" % rm,
                     "\t" + mnemonic,
                     "\tSIGUPD\trd5",
                     "\trf2rd\t{rd5:rd5}, {rf0:rf0}",
                     "\text.uo\trd5, rd5, 4",
                     "\tSIGUPD\trd5"]
            continue
        if ft:
            body += ["\tset.fo\trf5, 0x%016x" % PRESET]
        body += ["\tset.w\trf0, wp0, 0x0000"]
        if kind != "cls":
            body += ["\tset.w\trf0, wp2, %d" % rm]
        body += ["\t" + mnemonic]
        body += ["\trf2rd\t{rd5:rd5}, {rf5:rf5}",
                 "\tSIGUPD\trd5",
                 "\trf2rd\t{rd5:rd5}, {rf0:rf0}",
                 "\text.uo\trd5, rd5, 4",
                 "\tSIGUPD\trd5"]
    header = [
        "@@ %s - generated by hdl/tools/chipyard/fpcvt/gen_fpcvt_probe.py" % part,
        "@@ %d vectors x (result, rf0[4:0]) slots" % len(vs),
        "@@ expected: idl/tools/idl_fp.py + the pinned pre-change oracle",
    ]
    P.emit_image(path, header, nslots(part), body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--part", dest="part", action="append", default=None)
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for part in args.part or parts():
        emit(part, out / (part + ".S"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
