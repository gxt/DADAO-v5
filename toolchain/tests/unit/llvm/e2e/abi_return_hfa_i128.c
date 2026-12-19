/*
 * HFA / 128-bit / hidden-sret return ABI vectors (contract-abi.md, DADAO-21).
 *
 * HFA members use the RF return bank from rf8 upward and i128/u128 return in
 * rd8 (high) / rd9 (low); both are direct register returns while they fit
 * K=8 slots per bank.  A return exceeding 8 slots in a bank or 64 bytes uses
 * a hidden sret pointer in rb16, and rb16 still holds that address on return.
 * The assembly probes check the return registers, sret writes and rb16
 * retention directly; main() also runs C caller -> C callee round-trips at
 * -O0 and -O2.
 */
typedef __int128 i128;
typedef unsigned __int128 u128;

struct HFA2D {
  double x, y;
};
struct HFA4F {
  float a, b, c, d;
};
struct HFA8D {
  double a[8];
};
struct F8 {
  float a[8];
};
struct Pair {
  double x;
  long y;
};
struct HFA9D {
  double a[9];
};
struct F9 {
  float a[9];
};

__attribute__((noinline)) struct HFA2D ret_hfa2d(double x, double y) {
  struct HFA2D r = {x, y};
  return r;
}

__attribute__((noinline)) struct HFA4F ret_hfa4f(float a, float b, float c,
                                                  float d) {
  struct HFA4F r = {a, b, c, d};
  return r;
}

__attribute__((noinline)) struct HFA8D ret_hfa8d(double x) {
  struct HFA8D r;
  for (int i = 0; i < 8; ++i)
    r.a[i] = x + i;
  return r;
}

__attribute__((noinline)) struct F8 ret_f8(float x) {
  struct F8 r;
  for (int i = 0; i < 8; ++i)
    r.a[i] = x + i;
  return r;
}

__attribute__((noinline)) struct HFA9D ret_hfa9d(double x, struct Pair *p,
                                                   double *q) {
  struct HFA9D r;
  for (int i = 0; i < 9; ++i)
    r.a[i] = x + i + p->x + *q;
  p->y = 77;
  return r;
}

__attribute__((noinline)) struct F9 ret_f9(float x) {
  struct F9 r;
  for (int i = 0; i < 9; ++i)
    r.a[i] = x + i;
  return r;
}

__attribute__((noinline)) i128 ret_i128(i128 x) { return x + 1; }

__attribute__((noinline)) u128 ret_u128(u128 x) { return x + 1; }

extern long probe_check_hfa2d(void);
extern long probe_check_hfa4f(void);
extern long probe_check_hfa8d(void);
extern long probe_check_f8(void);
extern long probe_check_f9(void);
extern long probe_check_hfa9d(void);
extern long probe_check_i128(void);
extern long probe_check_u128(void);
extern long probe_check_sret_explicit(void);

static int self_checks(void) {
  struct HFA2D h2 = ret_hfa2d(1.5, 2.5);
  if (h2.x != 1.5 || h2.y != 2.5)
    return 1;

  struct HFA4F h4 = ret_hfa4f(1.0f, 2.0f, 3.0f, 4.0f);
  if (h4.a != 1.0f || h4.b != 2.0f || h4.c != 3.0f || h4.d != 4.0f)
    return 2;

  struct HFA8D h8 = ret_hfa8d(1.0);
  for (int i = 0; i < 8; ++i)
    if (h8.a[i] != 1.0 + i)
      return 3;

  struct F8 f8 = ret_f8(1.0f);
  for (int i = 0; i < 8; ++i)
    if (f8.a[i] != 1.0f + i)
      return 4;

  struct Pair p = {4.0, 0};
  double q = 3.0;
  struct HFA9D h9 = ret_hfa9d(1.0, &p, &q);
  for (int i = 0; i < 9; ++i)
    if (h9.a[i] != 8.0 + i)
      return 5;
  if (p.y != 77)
    return 6;

  struct F9 f9 = ret_f9(1.0f);
  for (int i = 0; i < 9; ++i)
    if (f9.a[i] != 1.0f + i)
      return 7;

  i128 base = ((i128)0x11112222ULL << 64) | (i128)0x33334444ULL;
  if (ret_i128(base) != base + 1)
    return 8;
  i128 carry = ((i128)1 << 64) | (i128)(u128)0xFFFFFFFFFFFFFFFFULL;
  if (ret_i128(carry) != ((i128)2 << 64))
    return 9;

  u128 ubase = ((u128)0x11112222ULL << 64) | (u128)0x33334444ULL;
  if (ret_u128(ubase) != ubase + 1)
    return 10;
  u128 ucarry = ((u128)1 << 64) | (u128)0xFFFFFFFFFFFFFFFFULL;
  if (ret_u128(ucarry) != ((u128)2 << 64))
    return 11;

  return 0;
}

int main(void) {
  long r;

  r = self_checks();
  if (r)
    return (int)r;
  r = probe_check_hfa2d();
  if (r)
    return 10 + (int)r;
  r = probe_check_hfa4f();
  if (r)
    return 20 + (int)r;
  r = probe_check_hfa8d();
  if (r)
    return 30 + (int)r;
  r = probe_check_f8();
  if (r)
    return 40 + (int)r;
  r = probe_check_f9();
  if (r)
    return 50 + (int)r;
  r = probe_check_hfa9d();
  if (r)
    return 60 + (int)r;
  r = probe_check_i128();
  if (r)
    return 70 + (int)r;
  r = probe_check_u128();
  if (r)
    return 80 + (int)r;
  r = probe_check_sret_explicit();
  if (r)
    return 90 + (int)r;
  return 0;
}
