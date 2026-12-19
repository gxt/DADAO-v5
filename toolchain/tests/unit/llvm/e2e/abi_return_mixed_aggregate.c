/*
 * General aggregate return ABI vectors (contract-abi.md, DADAO-21).
 *
 * Aggregate returns fill each type's return bank from index 8 independently
 * and are carried in registers while every bank stays within K=8 slots.  A
 * return exceeding K=8 in any bank (or unable to fit the even/odd 16-byte
 * pair rule) uses a hidden sret pointer in rb16, with rb16 still holding the
 * address on return and later address arguments starting at rb17.
 *
 * The assembly probes check the return registers and sret memory directly;
 * main() also runs C caller -> C callee round trips at -O0 and -O2.
 */
struct Mixed96 {
  double a[4];
  long b[4];
  void *c[4];
};

struct Interleaved {
  long a;
  void *p;
  double f;
  long b;
  void *q;
  double g;
};

struct PtrPair {
  long x;
  void *p;
};

struct Mix8 {
  double a[8];
  long b[8];
  void *c[8];
};

struct HPA8 {
  void *p[8];
};

struct Mix9RD {
  double a[8];
  long b[9];
  void *c[8];
};

struct Mix9RF {
  double a[9];
  long b[8];
};

struct Mix9RB {
  void *p[9];
};

struct P64 {
  long a[8];
};

struct P72 {
  long a[9];
};

__attribute__((noinline)) struct Mixed96 ret_mixed96(double x) {
  struct Mixed96 r;
  for (int i = 0; i < 4; ++i) {
    r.a[i] = x + (double)i;
    r.b[i] = 0x10 + i;
    r.c[i] = (void *)(unsigned long)(0x100 + i);
  }
  return r;
}

__attribute__((noinline)) struct Interleaved ret_interleaved(
    long a, void *p, double f, long b, void *q, double g) {
  struct Interleaved r = {a, p, f, b, q, g};
  return r;
}

__attribute__((noinline)) struct PtrPair ret_ptr_pair(long x, void *p) {
  struct PtrPair r = {x, p};
  return r;
}

__attribute__((noinline)) struct Mix8 ret_mix8(double x) {
  struct Mix8 r;
  for (int i = 0; i < 8; ++i) {
    r.a[i] = x + (double)i;
    r.b[i] = 0x30 + i;
    r.c[i] = (void *)(unsigned long)(0x200 + i);
  }
  return r;
}

__attribute__((noinline)) struct HPA8 ret_hpa8(long base) {
  struct HPA8 r;
  for (int i = 0; i < 8; ++i)
    r.p[i] = (void *)(unsigned long)(base + i);
  return r;
}

__attribute__((noinline)) struct Mix9RD ret_mix9_rd(double x, long *p,
                                                     long *q) {
  struct Mix9RD r;
  for (int i = 0; i < 8; ++i) {
    r.a[i] = x + (double)i;
    r.b[i] = 0x40 + i;
    r.c[i] = (void *)(unsigned long)(0x300 + i);
  }
  r.b[8] = 0x48;
  *p = 0x77;
  *q = 0x88;
  return r;
}

__attribute__((noinline)) struct Mix9RF ret_mix9_rf(double x) {
  struct Mix9RF r;
  for (int i = 0; i < 9; ++i)
    r.a[i] = x + (double)i;
  for (int i = 0; i < 8; ++i)
    r.b[i] = 0x50 + i;
  return r;
}

__attribute__((noinline)) struct Mix9RB ret_mix9_rb(long base) {
  struct Mix9RB r;
  for (int i = 0; i < 9; ++i)
    r.p[i] = (void *)(unsigned long)(base + i);
  return r;
}

__attribute__((noinline)) long take_p64(struct P64 s) {
  return s.a[0] + s.a[7];
}

__attribute__((noinline)) long take_p72(struct P72 s) {
  return s.a[0] + s.a[8];
}

extern long probe_check_mixed96(void);
extern long probe_check_interleaved(void);
extern long probe_check_mix8(void);
extern long probe_check_hpa8(void);
extern long probe_check_mix9_rd(void);
extern long probe_check_mix9_rf(void);
extern long probe_check_mix9_rb(void);

static int self_checks(void) {
  struct Mixed96 m = ret_mixed96(1.0);
  for (int i = 0; i < 4; ++i) {
    if (m.a[i] != 1.0 + (double)i)
      return 1;
    if (m.b[i] != 0x10 + i)
      return 2;
    if ((unsigned long)m.c[i] != (unsigned long)(0x100 + i))
      return 3;
  }

  struct Interleaved iv =
      ret_interleaved(0x21, (void *)0x202UL, 1.5, 0x22, (void *)0x203UL, 2.5);
  if (iv.a != 0x21 || (unsigned long)iv.p != 0x202UL || iv.f != 1.5)
    return 4;
  if (iv.b != 0x22 || (unsigned long)iv.q != 0x203UL || iv.g != 2.5)
    return 5;

  struct PtrPair pp = ret_ptr_pair(0x31, (void *)0x204UL);
  if (pp.x != 0x31 || (unsigned long)pp.p != 0x204UL)
    return 6;

  struct Mix8 m8 = ret_mix8(1.0);
  for (int i = 0; i < 8; ++i) {
    if (m8.a[i] != 1.0 + (double)i)
      return 7;
    if (m8.b[i] != 0x30 + i)
      return 8;
    if ((unsigned long)m8.c[i] != (unsigned long)(0x200 + i))
      return 9;
  }

  struct HPA8 hpa = ret_hpa8(0x300);
  for (int i = 0; i < 8; ++i)
    if ((unsigned long)hpa.p[i] != (unsigned long)(0x300 + i))
      return 10;

  long p = 0;
  long q = 0;
  struct Mix9RD m9 = ret_mix9_rd(1.0, &p, &q);
  if (p != 0x77 || q != 0x88)
    return 11;
  for (int i = 0; i < 8; ++i) {
    if (m9.a[i] != 1.0 + (double)i)
      return 12;
    if (m9.b[i] != 0x40 + i)
      return 13;
    if ((unsigned long)m9.c[i] != (unsigned long)(0x300 + i))
      return 14;
  }
  if (m9.b[8] != 0x48)
    return 15;

  struct Mix9RF m9f = ret_mix9_rf(1.0);
  for (int i = 0; i < 9; ++i)
    if (m9f.a[i] != 1.0 + (double)i)
      return 16;
  for (int i = 0; i < 8; ++i)
    if (m9f.b[i] != 0x50 + i)
      return 17;

  struct Mix9RB m9b = ret_mix9_rb(0x400);
  for (int i = 0; i < 9; ++i)
    if ((unsigned long)m9b.p[i] != (unsigned long)(0x400 + i))
      return 18;

  struct P64 s64;
  for (int i = 0; i < 8; ++i)
    s64.a[i] = 0x60 + i;
  if (take_p64(s64) != 0xC7)
    return 19;

  struct P72 s72;
  for (int i = 0; i < 9; ++i)
    s72.a[i] = 0x70 + i;
  if (take_p72(s72) != 0xE8)
    return 20;

  return 0;
}

int main(void) {
  long r;

  r = self_checks();
  if (r)
    return (int)r;
  r = probe_check_mixed96();
  if (r)
    return 10 + (int)r;
  r = probe_check_interleaved();
  if (r)
    return 20 + (int)r;
  r = probe_check_mix8();
  if (r)
    return 30 + (int)r;
  r = probe_check_hpa8();
  if (r)
    return 40 + (int)r;
  r = probe_check_mix9_rd();
  if (r)
    return 50 + (int)r;
  r = probe_check_mix9_rf();
  if (r)
    return 60 + (int)r;
  r = probe_check_mix9_rb();
  if (r)
    return 70 + (int)r;
  return 0;
}
