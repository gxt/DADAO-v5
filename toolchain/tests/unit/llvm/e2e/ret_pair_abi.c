/*
 * 128-bit return pairing ABI runtime vectors (DADAO-21).
 *
 * A 16-byte return value starts on an even return slot and skips an odd one:
 * a scalar in rd8/rf8 pushes the following i128/fp128 pair to rd10+rd11 /
 * rf10+rf11.  The assembly helpers call the C callees and inspect the
 * return registers directly, and one hand-written IR function checks the
 * no-complete-pair -> sret demotion path.
 */
typedef __int128 i128;
typedef __float128 f128;

struct I64I128 {
  long a;
  i128 b;
};

struct F64F128 {
  double a;
  f128 b;
};

struct BoundaryI128 {
  long a[5];
  i128 b;
};

struct BigSret {
  long v[7];
  i128 b;
};

__attribute__((noinline)) struct I64I128 ret_i64_i128(long a, i128 b) {
  struct I64I128 r;
  r.a = a;
  r.b = b;
  return r;
}

__attribute__((noinline)) struct F64F128 ret_f64_f128(double a, f128 b) {
  struct F64F128 r;
  r.a = a;
  r.b = b;
  return r;
}

__attribute__((noinline)) struct BoundaryI128 ret_boundary(long a0, long a1,
                                                           long a2, long a3,
                                                           long a4, i128 b) {
  struct BoundaryI128 r;
  r.a[0] = a0;
  r.a[1] = a1;
  r.a[2] = a2;
  r.a[3] = a3;
  r.a[4] = a4;
  r.b = b;
  return r;
}

extern long check_ret_i64_i128(void);
extern long check_ret_f64_f128(void);
extern long check_ret_boundary(void);
extern struct BigSret ret_sret_ll(long x, i128 y);

static i128 pat(void) {
  return ((i128)0x11112222ULL << 64) | (i128)0x33334444ULL;
}

int main(void) {
  long r;

  r = check_ret_i64_i128();
  if (r)
    return 10 + (int)r;
  r = check_ret_f64_f128();
  if (r)
    return 20 + (int)r;
  r = check_ret_boundary();
  if (r)
    return 30 + (int)r;

  /* C caller -> C callee self-check (same ABI on both sides). */
  {
    struct I64I128 v = ret_i64_i128(0x1234, pat());
    if (v.a != 0x1234 || v.b != pat())
      return 40;
  }
  {
    struct BoundaryI128 v =
        ret_boundary(0x10, 0x11, 0x12, 0x13, 0x14, pat());
    if (v.a[0] != 0x10 || v.a[4] != 0x14 || v.b != pat())
      return 41;
  }

  /* Direct 80-byte LLVM struct return: backend sret demotion. */
  {
    struct BigSret s = ret_sret_ll(0x1234, pat());
    int i;
    for (i = 0; i < 7; ++i)
      if (s.v[i] != 0x1234 + i)
        return 50 + i;
    if (s.b != pat())
      return 60;
  }
  return 0;
}
