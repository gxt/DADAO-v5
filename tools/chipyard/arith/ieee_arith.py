#!/usr/bin/env python3
"""Independent add/sub/mul model for the m19-chipyard-008 probe.

The model itself is `idl/tools/idl_fp.py`, derived from `spec/SimRISC-07`
(exact rational arithmetic, one rounding, IEEE flags).  It does not read the
RTL, the pre-change binary, QEMU or gem5.  This module only re-exports the two
entry points the probe needs and adds the DADAO ft write-width rule
(`spec/SimRISC-07 §1.3`: an ft result writes only the low 32 bits of `rf`).
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "idl" / "tools"))
sys.dont_write_bytecode = True
import idl_fp as F  # noqa: E402

FT = (8, 24)
FO = (11, 53)
RNE, RTZ, RDN, RUP = 0, 1, 2, 3
NV, DZ, OF, UF, NX = 1, 2, 4, 8, 16
MODES = (RNE, RTZ, RDN, RUP)


def add(fmt, a, b, sub, mode, high_half=0):
    word, flags = F.add_exact(fmt[0], fmt[1], a, b, sub, mode)
    if fmt == FT:
        word = (high_half & 0xFFFFFFFF00000000) | word
    return word, flags


def mul(fmt, a, b, mode, high_half=0):
    word, flags = F.mul_exact(fmt[0], fmt[1], a, b, mode)
    if fmt == FT:
        word = (high_half & 0xFFFFFFFF00000000) | word
    return word, flags


def calculate(fmt, op, a, b, mode, high_half=0):
    if op == "add":
        return add(fmt, a, b, False, mode, high_half)
    if op == "sub":
        return add(fmt, a, b, True, mode, high_half)
    if op == "mul":
        return mul(fmt, a, b, mode, high_half)
    raise ValueError(op)
