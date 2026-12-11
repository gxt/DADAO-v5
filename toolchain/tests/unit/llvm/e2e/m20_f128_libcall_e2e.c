/*
 * m20-llvm-012: runtime face of the f128 (long double) libcall fix.
 *
 * The bug: `llvm.ceil.f128` / `llvm.nearbyint.f128` / `llvm.minnum.f128` /
 * `llvm.maxnum.f128` had no RTLIB implementation on DADAO, so the type
 * legalizer aborted with "unsupported library call operation".  The fix
 * registers ceill/nearbyintl/fminl/fmaxl.
 *
 * This program is freestanding (no libc): it defines those four symbols
 * itself.  Each stub records its incoming f128 arguments and returns a
 * distinguished f128 constant, so main can prove -- by comparing the raw
 * 128-bit words, never by FP arithmetic -- that
 *   * the backend really emitted a call to the libm symbol (the stub ran),
 *   * the f128 arguments and the f128 return travelled through the DADAO
 *     calling convention intact (no silent f64 degrade).
 *
 * Guest exit code = first failing check (0 = all pass).
 */
typedef unsigned long u64;

typedef union {
    long double f;
    u64         w[2];
} Bits;

/* The arguments are volatile so clang cannot constant-fold the builtins away
 * at -O0 (a const global with a known initializer is folded); the call must
 * reach the backend.  RET_* stay plain const: the stubs are expected to
 * materialise them.  No f128 arithmetic is used, so the program links without
 * compiler-rt TF builtins. */
static volatile long double ARG0 = 1.5L;
static volatile long double ARG1 = 2.5L;
static const long double RET_CEIL = 3.5L;
static const long double RET_NEAR = 4.5L;
static const long double RET_MIN = 5.5L;
static const long double RET_MAX = 6.5L;

static long double seen_a;
static long double seen_b;

long double
ceill(long double x)
{
    seen_a = x;
    return RET_CEIL;
}

long double
nearbyintl(long double x)
{
    seen_a = x;
    return RET_NEAR;
}

long double
fminl(long double a, long double b)
{
    seen_a = a;
    seen_b = b;
    return RET_MIN;
}

long double
fmaxl(long double a, long double b)
{
    seen_a = a;
    seen_b = b;
    return RET_MAX;
}

static int
same(Bits a, Bits b)
{
    return a.w[0] == b.w[0] && a.w[1] == b.w[1];
}

int
main(void)
{
    Bits got, want, a, b;

    got.f = __builtin_ceill(ARG0);
    want.f = RET_CEIL;
    a.f = seen_a;
    if (!same(got, want) || !same(a, (Bits){ .f = ARG0 }))
        return 1;

    got.f = __builtin_nearbyintl(ARG0);
    want.f = RET_NEAR;
    a.f = seen_a;
    if (!same(got, want) || !same(a, (Bits){ .f = ARG0 }))
        return 2;

    got.f = __builtin_fminl(ARG0, ARG1);
    want.f = RET_MIN;
    a.f = seen_a;
    b.f = seen_b;
    if (!same(got, want) || !same(a, (Bits){ .f = ARG0 })
        || !same(b, (Bits){ .f = ARG1 }))
        return 3;

    got.f = __builtin_fmaxl(ARG0, ARG1);
    want.f = RET_MAX;
    a.f = seen_a;
    b.f = seen_b;
    if (!same(got, want) || !same(a, (Bits){ .f = ARG0 })
        || !same(b, (Bits){ .f = ARG1 }))
        return 4;

    return 0;
}
