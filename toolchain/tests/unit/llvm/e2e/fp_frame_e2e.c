/*
 * Runtime probe for frame-pointer prologues/epilogues: FP save/restore must
 * stay inside the allocated frame for VLA, over-aligned and large frames.
 *
 * Freestanding; main returns 0 when all checks pass and a distinct non-zero
 * code for the first failing group.
 */

static volatile long sink;

__attribute__((noinline)) static unsigned long opaque_addr(volatile void *p) {
  unsigned long v;
  __asm__ volatile("" : "=r"(v) : "0"((unsigned long)p));
  return v;
}

__attribute__((noinline)) static int check_vla(int n) {
  volatile char vla[n];
  for (int i = 0; i < n; i++)
    vla[i] = (char)(i + 1);
  for (int i = 0; i < n; i++)
    if (vla[i] != (char)(i + 1))
      return 1;
  return 0;
}

__attribute__((noinline)) static int check_big(void) {
  _Alignas(64) volatile char big[3000];
  big[0] = 11;
  big[2999] = 22;
  sink = big[0] + big[2999];
  if ((opaque_addr(&big[0]) & 63UL) != 0)
    return 2;
  return (big[0] == 11 && big[2999] == 22) ? 0 : 3;
}

__attribute__((noinline)) static int recurse_fp(int depth) {
  _Alignas(64) volatile char buf[64];
  buf[0] = (char)depth;
  if (depth > 0) {
    int r = recurse_fp(depth - 1);
    if (r != 0)
      return r;
  }
  if (buf[0] != (char)depth)
    return 4;
  if ((opaque_addr(&buf[0]) & 63UL) != 0)
    return 5;
  return 0;
}

__attribute__((noinline)) static int check_vla_align(int n) {
  _Alignas(64) volatile char buf[64];
  volatile char vla[n];
  buf[0] = 7;
  vla[n - 1] = 9;
  sink = buf[0] + vla[n - 1];
  if ((opaque_addr(&buf[0]) & 63UL) != 0)
    return 6;
  return (buf[0] == 7 && vla[n - 1] == 9) ? 0 : 7;
}

int main(void) {
  int r;
  if ((r = check_vla(37)) != 0)
    return 11 + r;
  if ((r = check_big()) != 0)
    return 21 + r;
  if ((r = recurse_fp(4)) != 0)
    return 31 + r;
  if ((r = check_vla_align(19)) != 0)
    return 41 + r;
  return 0;
}
