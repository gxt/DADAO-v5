#!/usr/bin/env python3
"""Independent fused-multiply-add model, derived from `spec/SimRISC-07`.

The model is written from the IEEE 754-2019 definitions the spec adopts
(`SimRISC-07 §1.1` rounding directions, §1.3 flags / tininess-after-rounding,
§1.4 canonical quiet NaN, §2.5 fused multiply-add with a single rounding).  It
does **not** read the RTL, QEMU, gem5 or the pre-change binary; those are
independent oracles, compared against it.

Exactness: the product and the addend are kept as `fractions.Fraction` (a
rational with a power-of-two denominator), so the one rounding is applied to the
*exact* sum -- nothing is rounded twice.

API
  FT, FO                      (exp_bits, sig_bits) for binary32 / binary64
  round_fma(fmt, a, b, c, rm, high_half=None) -> (result_word, flags)
      operands are IEEE bit patterns; the result word is what the core writes
      to the `rf` register (ft: low 32 bits result, `high_half` preserved),
      `flags` is the `rf0[4:0]` word (1 NV, 2 DZ, 4 OF, 8 UF, 16 NX).
  vectors(fmt) -> [(a, b, c, rm, label)]   the probe's operand table
"""
from __future__ import annotations

from fractions import Fraction

FT = (8, 24)
FO = (11, 53)
RNE, RTZ, RDN, RUP = 0, 1, 2, 3  # rf0[33:32] codes (SimRISC-07 §1.1)
MODES = (RNE, RTZ, RDN, RUP)

NV, DZ, OF, UF, NX = 1, 2, 4, 8, 16


def fields(fmt, bits):
    ew, sw = fmt
    sign = (bits >> (ew + sw - 1)) & 1
    exp = (bits >> (sw - 1)) & ((1 << ew) - 1)
    frac = bits & ((1 << (sw - 1)) - 1)
    return sign, exp, frac


def is_nan(fmt, bits):
    ew, sw = fmt
    return fields(fmt, bits)[1] == (1 << ew) - 1 and fields(fmt, bits)[2] != 0


def is_snan(fmt, bits):
    ew, sw = fmt
    if not is_nan(fmt, bits):
        return False
    return (fields(fmt, bits)[2] >> (sw - 2)) == 0


def is_inf(fmt, bits):
    ew, sw = fmt
    sign, exp, frac = fields(fmt, bits)
    return exp == (1 << ew) - 1 and frac == 0


def is_zero(fmt, bits):
    ew, sw = fmt
    sign, exp, frac = fields(fmt, bits)
    return exp == 0 and frac == 0


def sign_of(fmt, bits):
    ew, sw = fmt
    return (bits >> (ew + sw - 1)) & 1


def value(fmt, bits) -> Fraction:
    """Exact value of a finite IEEE word."""
    ew, sw = fmt
    sign, exp, frac = fields(fmt, bits)
    bias = (1 << (ew - 1)) - 1
    if exp == 0:
        sig, e = frac, 1 - bias - (sw - 1)
    else:
        sig, e = (1 << (sw - 1)) + frac, exp - bias - (sw - 1)
    v = Fraction(sig) * (Fraction(2) ** e)
    return -v if sign else v


def encode(fmt, sign, exp, frac) -> int:
    ew, sw = fmt
    return (((sign & 1) << (ew + sw - 1))
            | ((exp & ((1 << ew) - 1)) << (sw - 1))
            | (frac & ((1 << (sw - 1)) - 1)))


def qnan(fmt) -> int:
    ew, sw = fmt
    return encode(fmt, 0, (1 << ew) - 1, 1 << (sw - 2))


def inf(fmt, sign) -> int:
    ew, sw = fmt
    return encode(fmt, sign, (1 << ew) - 1, 0)


def max_finite(fmt) -> int:
    ew, sw = fmt
    return encode(fmt, 0, (1 << ew) - 2, (1 << (sw - 1)) - 1)


def _log2_floor(v: Fraction) -> int:
    """floor(log2(v)) for v > 0."""
    n, d = v.numerator, v.denominator
    e = n.bit_length() - d.bit_length()
    two = Fraction(2)
    while two ** e > v:
        e -= 1
    while two ** (e + 1) <= v:
        e += 1
    return e


def _scale(v: Fraction, e: int) -> Fraction:
    return v * (Fraction(2) ** -e) if e >= 0 else v * (Fraction(2) ** -e)


def _round_quotient(v: Fraction, rm: int, negative: bool) -> int:
    """round(v) for v >= 0 under direction `rm` (result sign `negative`)."""
    q, r = divmod(v.numerator, v.denominator)
    if r == 0:
        return q
    twice = 2 * r
    if rm == RNE:
        if twice > v.denominator or (twice == v.denominator and (q & 1)):
            q += 1
    elif rm == RDN:
        if negative:
            q += 1
    elif rm == RUP:
        if not negative:
            q += 1
    return q


def _round_value(fmt, mag: Fraction, negative: bool, rm: int):
    """Round |mag| (> 0, exact) into `fmt`; returns (bits, NX/OF/UF flags)."""
    ew, sw = fmt
    bias = (1 << (ew - 1)) - 1
    emin, emax = 1 - bias, bias
    e = _log2_floor(mag)
    sign = 1 if negative else 0

    if e < emin:
        # Below the normal range the quantum is the fixed subnormal one, so a
        # value just under 2^emin rounds *up* to the smallest normal instead of
        # keeping the value's own (finer) ulp.
        qexp = emin - (sw - 1)
        q = _round_quotient(_scale(mag, qexp), rm, negative)
        exact = Fraction(q) * (Fraction(2) ** qexp) == mag
        flags = 0 if exact else NX
        # Underflow = tiny *and* inexact (tininess after rounding); an exact
        # subnormal result raises nothing (SimRISC-07 §1.3).
        uf = 0 if exact else UF
        if q >= (1 << (sw - 1)):
            return encode(fmt, sign, 1, q - (1 << (sw - 1))), flags
        if q == 0:
            return encode(fmt, sign, 0, 0), flags | uf
        return encode(fmt, sign, 0, q), flags | uf

    # Normal range: round at the value's own quantum, exponent unbounded.
    qexp = e - (sw - 1)
    q = _round_quotient(_scale(mag, qexp), rm, negative)
    exact = Fraction(q) * (Fraction(2) ** qexp) == mag
    flags = 0 if exact else NX
    if q >= (1 << sw):
        q >>= 1
        qexp += 1
        e += 1
    if e > emax:
        # Overflow (IEEE 754-2019 §7.4): the delivered value depends on the
        # direction; the magnitude that rounds back onto `max` under RTZ or a
        # direction pointing inward is *not* an overflow, only inexact.
        flags |= OF | NX
        if rm == RNE or (rm == RUP and not negative) or (rm == RDN and negative):
            return inf(fmt, sign), flags
        return max_finite(fmt) if not sign else encode(
            fmt, 1, (1 << ew) - 2, (1 << (sw - 1)) - 1), flags
    return encode(fmt, sign, e + bias, q - (1 << (sw - 1))), flags


def round_fma(fmt, a, b, c, rm, high_half=0):
    """One fused multiply-add: (64-bit rf word, rf0[4:0] flags)."""
    ew, sw = fmt
    wb = ew + sw
    mask = (1 << wb) - 1
    a, b, c = a & mask, b & mask, c & mask

    def pack(bits, flags):
        if wb == 32:
            return (((high_half & 0xFFFFFFFF) << 32) | (bits & 0xFFFFFFFF)), flags
        return bits & 0xFFFFFFFFFFFFFFFF, flags

    snan = is_snan(fmt, a) or is_snan(fmt, b) or is_snan(fmt, c)
    zero_inf = ((is_inf(fmt, a) and is_zero(fmt, b)) or
                (is_zero(fmt, a) and is_inf(fmt, b)))
    if snan or zero_inf:
        return pack(qnan(fmt), NV)
    if is_nan(fmt, a) or is_nan(fmt, b) or is_nan(fmt, c):
        return pack(qnan(fmt), 0)

    psign = sign_of(fmt, a) ^ sign_of(fmt, b)
    if is_inf(fmt, a) or is_inf(fmt, b):
        if is_inf(fmt, c) and sign_of(fmt, c) != psign:
            return pack(qnan(fmt), NV)          # Inf + (-Inf)
        return pack(inf(fmt, psign), 0)
    if is_inf(fmt, c):
        return pack(inf(fmt, sign_of(fmt, c)), 0)

    total = value(fmt, a) * value(fmt, b) + value(fmt, c)
    if total == 0:
        # IEEE 754-2019 §6.3: an exact zero from operands of opposite sign is
        # +0 except under roundTowardNegative; equal signs keep that sign.
        if is_zero(fmt, a) or is_zero(fmt, b):
            zsign = psign if psign == sign_of(fmt, c) else (1 if rm == RDN else 0)
        else:
            zsign = 1 if rm == RDN else 0
        return pack(encode(fmt, zsign, 0, 0), 0)
    bits, flags = _round_value(fmt, abs(total), total < 0, rm)
    return pack(bits, flags)


def vectors(fmt):
    """Probe operand table: 19 shapes x 4 rounding directions."""
    ew, sw = fmt
    bias = (1 << (ew - 1)) - 1
    allones = (1 << ew) - 1
    one = encode(fmt, 0, bias, 0)
    two = encode(fmt, 0, bias + 1, 0)
    three = encode(fmt, 0, bias + 1, 1 << (sw - 2))
    four = encode(fmt, 0, bias + 2, 0)
    half = encode(fmt, 0, bias - 1, 0)
    mone = encode(fmt, 1, bias, 0)
    neg2 = encode(fmt, 1, bias + 1, 0)
    nan = qnan(fmt)
    snan = encode(fmt, 0, allones, 1)
    pinf, ninf = inf(fmt, 0), inf(fmt, 1)
    pzero, nzero = 0, encode(fmt, 1, 0, 0)
    maxf = max_finite(fmt)
    minnorm = encode(fmt, 0, 1, 0)
    minsub = encode(fmt, 0, 0, 1)
    # exactly 2^-(sw-1): half an ulp of 1.0, so 1*1 + it is an RNE tie
    tie = encode(fmt, 0, bias - (sw - 1), 0)
    near1hi = encode(fmt, 0, bias, 1)
    near1lo = encode(fmt, 0, bias, (1 << (sw - 1)) - 2)
    big = encode(fmt, 0, bias + 20, 0)
    # An addend that sits entirely *below* the alignment window: it contributes
    # nothing to the magnitude but must still make the result inexact (the
    # window's sticky bit).  The window is `2*sig+2+guard` bits wide, so the
    # exponent is chosen from `sw` itself, not hard-coded.
    below = encode(fmt, 0, bias - (2 * sw + 10), 0)
    shapes = [
        (two, three, four, "2*3+4 exact"),
        (near1hi, near1lo, mone, "single rounding (fused)"),
        (one, one, mone, "exact zero"),
        (maxf, two, pzero, "overflow"),
        (minsub, half, pzero, "underflow to zero"),
        (pinf, three, one, "Inf product"),
        (pinf, one, ninf, "Inf + -Inf invalid"),
        (pzero, pinf, nan, "0*Inf invalid beats qNaN"),
        (snan, one, one, "sNaN invalid"),
        (nan, one, one, "qNaN propagation"),
        (one, one, tie, "RNE tie at 1+2^-ulp"),
        (mone, one, encode(fmt, 1, bias - (sw - 1), 0), "negative tie"),
        (minsub, one, minsub, "subnormal + subnormal"),
        (big, one, encode(fmt, 1, bias + 20, 0), "x - x cancellation"),
        (one, minsub, mone, "sticky only"),
        (minnorm, one, pzero, "min normal product"),
        (three, one, neg2, "-2*3+(-2)"),
        (pzero, one, nzero, "+0 + -0"),
        (one, one, below, "addend below the window (sticky)"),
    ]
    out = []
    for a, b, c, label in shapes:
        for rm in MODES:
            out.append((a, b, c, rm, "%s rm=%d" % (label, rm)))
    return out
