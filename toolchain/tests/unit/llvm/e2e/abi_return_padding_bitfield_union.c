/*
 * Aggregate return classification for padding, bit-fields and unions
 * (DADAO-21 aggregate return, contract-abi.md aggregate return).
 *
 * Structs and arrays are walked in C declaration order with compiler padding
 * skipped; a named bit-field is one member of its declared type and
 * anonymous/zero-width bit-fields occupy no slot; a union is not expanded and
 * its sizeof(T) rounded to 8-byte blocks all go to the RD bank (<= 64 B),
 * > 64 B uses sret.  Return slot capacity stays K=8 per bank and 16-byte
 * values keep the even/odd pair rule.
 *
 * Expected slot assignments below are derived from the declarations, not
 * from LLVM output.  The assembly probes check the return registers directly
 * and main() also runs C caller -> C callee round trips at -O0/-O1/-O2.
 */
typedef __int128 i128;

struct Pad8 {
  int a;
  _Alignas(8) int b;
};
struct Pad16 {
  int a;
  _Alignas(16) int b;
};
struct BF {
  int a : 3;
  int b : 5;
  int : 4;
  int : 0;
  int c : 7;
  unsigned d : 9;
};
union UMix {
  double d[4];
  void *p[4];
  long l[4];
};
union U64 {
  long l[8];
  double d[8];
};
union U72 {
  long l[9];
};
struct Mixed {
  char c;
  _Alignas(8) int a;
  union UMix u;
  void *p;
  double d;
  int bf : 5;
};
struct PairPad {
  int a;
  _Alignas(16) i128 b;
};
struct NinePad {
  int a;
  _Alignas(16) int b;
  int c;
  int d;
  int e;
  int f;
  int g;
  int h;
  int i;
};

__attribute__((noinline)) struct Pad8 ret_pad8(int a, int b) {
  struct Pad8 s = {a, b};
  return s;
}

__attribute__((noinline)) struct Pad16 ret_pad16(int a, int b) {
  struct Pad16 s = {a, b};
  return s;
}

__attribute__((noinline)) struct BF ret_bf(int a, int b, int c, unsigned d) {
  struct BF s;
  s.a = a;
  s.b = b;
  s.c = c;
  s.d = d;
  return s;
}

__attribute__((noinline)) union UMix ret_umix(long base) {
  union UMix u;
  for (int i = 0; i < 4; ++i)
    u.l[i] = base + i;
  return u;
}

__attribute__((noinline)) union U64 ret_u64(long base) {
  union U64 u;
  for (int i = 0; i < 8; ++i)
    u.l[i] = base + i;
  return u;
}

__attribute__((noinline)) union U72 ret_u72(long base, long *p) {
  union U72 u;
  for (int i = 0; i < 9; ++i)
    u.l[i] = base + i;
  *p = 0x55;
  return u;
}

__attribute__((noinline)) struct Mixed ret_mixed(int c, int a, long base,
                                                 void *p, double d, int bf) {
  struct Mixed s;
  s.c = (char)c;
  s.a = a;
  for (int i = 0; i < 4; ++i)
    s.u.l[i] = base + i;
  s.p = p;
  s.d = d;
  s.bf = bf;
  return s;
}

__attribute__((noinline)) struct PairPad ret_pairpad(int a, i128 b) {
  struct PairPad s;
  s.a = a;
  s.b = b;
  return s;
}

__attribute__((noinline)) struct NinePad ret_ninepad(int x, long *p) {
  struct NinePad s = {x, x + 1, x + 2, x + 3, x + 4,
                      x + 5, x + 6, x + 7, x + 8};
  *p = 0x66;
  return s;
}

extern long probe_check_pad8(void);
extern long probe_check_pad16(void);
extern long probe_check_bf(void);
extern long probe_check_umix(void);
extern long probe_check_u64(void);
extern long probe_check_u72(void);
extern long probe_check_mixed(void);
extern long probe_check_pairpad(void);
extern long probe_check_ninepad(void);

static int self_checks(void) {
  struct Pad8 p8 = ret_pad8(0x11, 0x22);
  if (p8.a != 0x11 || p8.b != 0x22)
    return 1;

  struct Pad16 p16 = ret_pad16(0x33, 0x44);
  if (p16.a != 0x33 || p16.b != 0x44)
    return 2;

  struct BF bf = ret_bf(-3, -9, -33, 0x155);
  if (bf.a != -3 || bf.b != -9 || bf.c != -33 || bf.d != 0x155)
    return 3;

  union UMix um = ret_umix(0x100);
  for (int i = 0; i < 4; ++i)
    if (um.l[i] != 0x100 + i)
      return 4;

  union U64 u64 = ret_u64(0x200);
  for (int i = 0; i < 8; ++i)
    if (u64.l[i] != 0x200 + i)
      return 5;

  long side = 0;
  union U72 u72 = ret_u72(0x300, &side);
  if (side != 0x55)
    return 6;
  for (int i = 0; i < 9; ++i)
    if (u72.l[i] != 0x300 + i)
      return 7;

  struct Mixed m = ret_mixed(0x7f, 0x1234, 0x400, (void *)0x5555UL, 1.5, -7);
  if (m.c != 0x7f || m.a != 0x1234)
    return 8;
  for (int i = 0; i < 4; ++i)
    if (m.u.l[i] != 0x400 + i)
      return 9;
  if ((unsigned long)m.p != 0x5555UL || m.d != 1.5 || m.bf != -7)
    return 10;

  i128 pat = ((i128)0x1111222233334444ULL << 64) | 0x5555666677778888ULL;
  struct PairPad pp = ret_pairpad(5, pat);
  if (pp.a != 5 || pp.b != pat)
    return 11;

  struct NinePad np = ret_ninepad(0x10, &side);
  if (side != 0x66)
    return 12;
  int vals[9] = {0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18};
  if (np.a != vals[0] || np.b != vals[1] || np.c != vals[2] ||
      np.d != vals[3] || np.e != vals[4] || np.f != vals[5] ||
      np.g != vals[6] || np.h != vals[7] || np.i != vals[8])
    return 13;

  return 0;
}

int main(void) {
  long r;

  r = self_checks();
  if (r)
    return (int)r;
  r = probe_check_pad8();
  if (r)
    return 20 + (int)r;
  r = probe_check_pad16();
  if (r)
    return 30 + (int)r;
  r = probe_check_bf();
  if (r)
    return 40 + (int)r;
  r = probe_check_umix();
  if (r)
    return 50 + (int)r;
  r = probe_check_u64();
  if (r)
    return 60 + (int)r;
  r = probe_check_u72();
  if (r)
    return 70 + (int)r;
  r = probe_check_mixed();
  if (r)
    return 80 + (int)r;
  r = probe_check_pairpad();
  if (r)
    return 90 + (int)r;
  r = probe_check_ninepad();
  if (r)
    return 100 + (int)r;
  return 0;
}
