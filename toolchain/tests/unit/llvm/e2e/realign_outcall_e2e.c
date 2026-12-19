/*
 * Realign + stack outgoing argument runtime vector: an over-aligned local in
 * a function whose call passes arguments on the stack must still be addressed
 * correctly while SP is adjusted for the outgoing argument area.
 *
 * Freestanding; main returns 0 on success and non-zero on the first failure.
 */

static volatile long sink;

__attribute__((noinline)) long
write_through(long a, long b, long c, long d, long e, long f, long g, long h,
              long i, long j, long k, long l, long m, long n, long o, long p,
              long q, long r, volatile char *s) {
  s[0] = 7;
  unsigned long u = (unsigned long)s;
  __asm__ volatile("" : "+r"(u));
  return (long)(u & 63UL) + r;
}

__attribute__((noinline)) static int check_one(void) {
  _Alignas(64) volatile char buf[64];
  buf[0] = 1;
  long off = write_through(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
                           0, 0, (volatile char *)buf);
  long v = buf[0];
  sink = off + v;
  return (off == 0 && v == 7) ? 0 : 1;
}

int main(void) { return check_one(); }
