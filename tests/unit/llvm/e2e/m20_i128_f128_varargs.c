/*
 * m20-int128-fp128-varargs -- 128-bit values across the calling convention.
 *
 * Covers, with real execution on the Kaiwu-Tiny machine (exit code = first
 * failing check number, 0 = all pass):
 *
 *   - `__int128` named parameters in an even/odd RD pair (rd16/rd17), the
 *     odd-cursor skip (a preceding int occupies rd16 so the pair moves to
 *     rd18/rd19), and the 16-byte-aligned stack path (16 integer registers
 *     exhausted, then an 8-byte pad slot before the pair).
 *   - `__int128` return in rd8 (high) / rd9 (low).
 *   - `va_arg(ap, __int128)` from the register save area (including the
 *     odd-cursor skip) and from the overflow stack area (16-byte aligned);
 *     the value must be read from BOTH slots, not truncated to one.
 *   - `__float128` named parameters and returns (RF even/odd pairs, high half
 *     in the even slot), the odd-cursor skip, and the 16-byte-aligned stack
 *     path.  (`_Float128` is not a Clang keyword in this toolchain baseline;
 *     `__float128` is the supported spelling and maps to BuiltinType::Float128,
 *     the same branch the va_arg classifier now handles.)
 *   - `va_arg(ap, __float128)` from the register save area and from the
 *     overflow stack area.  The bit pattern is checked (no floating-point
 *     arithmetic, so no libcall is needed).
 *   - `__SIG_ATOMIC_TYPE__` is a 32-bit int (SigAtomicType = SignedInt).
 *
 * Expectations are derived from ADR-0031 D6/D7, ADR-0030 and contract-abi
 * §4.2/§4.3 (16-byte value, high half in the even slot, even-slot start,
 * 16-byte stack alignment, never split between registers and stack), not from
 * the compiler's output.
 *
 * Freestanding: only the compiler-provided <stdarg.h> is included, no libc.
 */

#include <stdarg.h>

typedef unsigned long long u64;
typedef __int128 i128;
typedef unsigned __int128 u128;
typedef __float128 f128;

/* binary128 bit patterns of the values used below (ADR-0030: IEEEquad).
 * Written as high/low 64-bit halves: a 128-bit integer literal is not
 * portable, and the halves are exactly what the ABI moves. */
#define BITS_2_5 ((u128)0x4000400000000000ULL << 64 | 0x0000000000000000ULL)
#define BITS_3_0 ((u128)0x4000800000000000ULL << 64 | 0x0000000000000000ULL)
#define BITS_N1_25 ((u128)0xBFFF400000000000ULL << 64 | 0x0000000000000000ULL)

#define HI1 0x1122334455667788ULL
#define LO1 0x99AABBCCDDEEFF00ULL
#define HI2 0x0F1E2D3C4B5A6978ULL
#define LO2 0x8796A5B4C3D2E1F0ULL

_Static_assert(sizeof(__SIG_ATOMIC_TYPE__) == 4,
               "__SIG_ATOMIC_TYPE__ must be 32-bit int (three-ISA agreement)");
_Static_assert(__SIG_ATOMIC_WIDTH__ == 32,
               "__SIG_ATOMIC_WIDTH__ must be 32");

static i128 pat1(void) { return ((i128)HI1 << 64) | (i128)LO1; }
static i128 pat2(void) { return ((i128)HI2 << 64) | (i128)LO2; }

static u128 fbits(f128 x) {
  union {
    f128 f;
    u128 u;
  } b;
  b.u = 0;
  b.f = x;
  return b.u;
}

/* ---- __int128 parameters / return (RD even/odd pair) ---- */

__attribute__((noinline)) static i128 id_i128(i128 v) { return v; }

__attribute__((noinline)) static u128 id_u128(u128 v) { return v; }

__attribute__((noinline)) static i128 add_i128(i128 a, i128 b) { return a + b; }

/* int consumes rd16, so the pair must skip the odd rd17 -> rd18/rd19. */
__attribute__((noinline)) static i128 after_int(int a, i128 v, long y) {
  return v + (i128)(a + y);
}

__attribute__((noinline)) static i128 ret_parts(u64 hi, u64 lo) {
  return ((i128)hi << 64) | (i128)lo;
}

/* 16 integers fill rd16..rd31; the pair goes to the 16-byte-aligned stack. */
__attribute__((noinline)) static i128 stack_i128(
    long a0, long a1, long a2, long a3, long a4, long a5, long a6, long a7,
    long a8, long a9, long a10, long a11, long a12, long a13, long a14,
    long a15, i128 v, long y) {
  return v + (i128)(y - 0x55);
}

/* The pad slot (offset 0) makes the stack cursor odd; the pair must skip it. */
__attribute__((noinline)) static i128 stack_pad_i128(
    long a0, long a1, long a2, long a3, long a4, long a5, long a6, long a7,
    long a8, long a9, long a10, long a11, long a12, long a13, long a14,
    long a15, long pad, i128 v, long y) {
  return v + (i128)(pad - 0x33) + (i128)(y - 0x77);
}

/* ---- va_arg(__int128) ---- */

__attribute__((noinline)) static i128 va_i128_sum(int n, ...) {
  va_list ap;
  i128 s = 0;
  va_start(ap, n);
  for (int i = 0; i < n; ++i)
    s += va_arg(ap, i128);
  va_end(ap);
  return s;
}

__attribute__((noinline)) static u128 va_u128_one(int n, ...) {
  va_list ap;
  u128 v;
  va_start(ap, n);
  v = va_arg(ap, u128);
  va_end(ap);
  (void)n;
  return v;
}

/* A named __int128 pair (rd16/17) plus int n (rd18) leave an odd RD cursor;
 * va_start must snapshot from rd19 so the first variadic pair skips to 20/21. */
__attribute__((noinline)) static i128 va_after_named_i128(i128 first, int n,
                                                          ...) {
  va_list ap;
  i128 s = first;
  va_start(ap, n);
  for (int i = 0; i < n; ++i)
    s += va_arg(ap, i128);
  va_end(ap);
  return s;
}

/* ---- __float128 / _Float128 parameters and returns (RF pair) ---- */

__attribute__((noinline)) static f128 id_f128(f128 x) { return x; }

__attribute__((noinline)) static f128 pick_f128(f128 a, f128 b) { return b; }

/* double consumes rf16, so the binary128 pair moves to rf18/rf19. */
__attribute__((noinline)) static f128 after_double(double d, f128 x) {
  (void)d;
  return x;
}

/* 16 doubles fill rf16..rf31; the binary128 goes to the aligned stack. */
__attribute__((noinline)) static f128 stack_f128(
    double d0, double d1, double d2, double d3, double d4, double d5,
    double d6, double d7, double d8, double d9, double d10, double d11,
    double d12, double d13, double d14, double d15, f128 x) {
  return x;
}

/* ---- va_arg(__float128) ---- */

__attribute__((noinline)) static u128 va_f128_bits(int n, double d, ...) {
  va_list ap;
  f128 x;
  va_start(ap, d);
  x = va_arg(ap, f128);
  va_end(ap);
  (void)n;
  return fbits(x);
}

/* A named binary128 pair (rf16/17) plus double d (rf18) leave an odd RF
 * cursor; va_start snapshots from rf19 so the first variadic pair is 20/21. */
__attribute__((noinline)) static u128 va_after_named_f128(f128 first, double d,
                                                          ...) {
  va_list ap;
  f128 x;
  va_start(ap, d);
  x = va_arg(ap, f128);
  va_end(ap);
  (void)first;
  return fbits(x);
}

/* All 16 RF slots are named; the variadic binary128 comes from the stack. */
__attribute__((noinline)) static u128 va_f128_stack_bits(
    double d0, double d1, double d2, double d3, double d4, double d5,
    double d6, double d7, double d8, double d9, double d10, double d11,
    double d12, double d13, double d14, double d15, ...) {
  va_list ap;
  f128 x;
  va_start(ap, d15);
  x = va_arg(ap, f128);
  va_end(ap);
  return fbits(x);
}

int main(void) {
  i128 p = pat1();
  i128 q = pat2();
  f128 v125 = (f128)1.25L;
  f128 v25 = (f128)2.5L;
  f128 v30 = (f128)3.0L;
  f128 vn125 = (f128)-1.25L;

  /* 1: __int128 parameter pair (rd16/rd17) and return (rd8/rd9). */
  if (id_i128(p) != p)
    return 1;

  /* 2: two __int128 parameters; the second pair is rd18/rd19. */
  if (add_i128(p, q) != p + q)
    return 2;

  /* 3: odd-cursor skip (int in rd16 -> pair starts at rd18). */
  if (after_int(1, p, 0x40) != p + 0x41)
    return 3;

  /* 4: __int128 return built from two 64-bit halves. */
  if (ret_parts(HI1, LO1) != p)
    return 4;

  /* 5: 16-byte-aligned stack pair after all RD slots are exhausted. */
  if (stack_i128(0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, p,
                 0x55) != p)
    return 5;

  /* 6: odd stack cursor is padded so the pair stays 16-byte aligned. */
  if (stack_pad_i128(0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
                     0x33, p, 0x77) != p)
    return 6;

  /* 7: va_arg(__int128) from registers; named int puts the cursor on odd 17,
   *    so the first pair skips to 18/19 and the second is 20/21. */
  if (va_i128_sum(2, p, q) != p + q)
    return 7;

  /* 8: va_arg(__int128) overflow: 9 pairs = 7 register pairs + 2 stack pairs
   *    (the last two 16-byte aligned).  The low half must not be dropped. */
  {
    i128 vals[9];
    i128 sum = 0;
    vals[0] = p;
    vals[1] = q;
    vals[2] = p;
    vals[3] = q;
    vals[4] = p;
    vals[5] = q;
    vals[6] = p;
    vals[7] = q;
    vals[8] = p;
    for (int i = 0; i < 9; ++i)
      sum += vals[i];
    if (va_i128_sum(9, p, q, p, q, p, q, p, q, p) != sum)
      return 8;
  }

  /* 9: __float128 parameter/return pair (rf16/17 -> rf8/9). */
  if (fbits(id_f128(v25)) != BITS_2_5)
    return 9;

  /* 10: two binary128 parameters; the second pair is rf18/19, return is the
   *     second value. */
  if (fbits(pick_f128(v125, vn125)) != BITS_N1_25)
    return 10;

  /* 11: odd RF cursor skip (double in rf16 -> pair starts at rf18). */
  if (fbits(after_double(1.0, v25)) != BITS_2_5)
    return 11;

  /* 12: binary128 stack parameter, 16-byte aligned after 16 doubles. */
  if (fbits(stack_f128(0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
                       v30)) != BITS_3_0)
    return 12;

  /* 13: va_arg(__float128) from registers (double in rf16 -> pair 18/19). */
  if (va_f128_bits(1, 1.0, v25) != BITS_2_5)
    return 13;

  /* 14: va_arg(__float128) from the overflow stack area. */
  if (va_f128_stack_bits(0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
                         v30) != BITS_3_0)
    return 14;

  /* 15: unsigned __int128 uses the same RD pair (top bit set, both halves
   *     non-zero, so neither a 64-bit truncation nor a sign extension passes). */
  {
    u128 uv = ((u128)0xFEDCBA9876543210ULL << 64) | (u128)0x0123456789ABCDEFULL;
    if (id_u128(uv) != uv)
      return 15;
    if (va_u128_one(1, uv) != uv)
      return 16;
  }

  /* 17: a negative signed __int128 survives both halves. */
  if (id_i128(-p) != -p)
    return 17;

  /* 18: named __int128 + int names leave the variadic RD cursor odd; the
   *     va_start save area starts at rd19 and the pair skips to 20/21. */
  if (va_after_named_i128(p, 2, q, p) != p + q + p)
    return 18;

  /* 19: same for RF: named __float128 + double leave rf19, pair at 20/21. */
  if (va_after_named_f128(v125, 1.0, v25) != BITS_2_5)
    return 19;

  return 0;
}
