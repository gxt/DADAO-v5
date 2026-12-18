/*
 * ABI regression vectors: >64-byte byval copy, >16-byte stack alignment and
 * integer _Complex va_arg classification.
 *
 * Freestanding (only the compiler-provided <stdarg.h>); main returns 0 when
 * all checks pass and a distinct non-zero code for the first failing group.
 */

#include <stdarg.h>

typedef struct {
  long a[9];
} Big;

static Big g_big = {{1, 2, 3, 4, 5, 6, 7, 8, 9}};

__attribute__((noinline)) static long touch_big(Big s) {
  s.a[0] = 99;
  __asm__ volatile("" : : "r"(&s) : "memory");
  return s.a[0] + s.a[8];
}

__attribute__((noinline)) static long read_big(volatile Big *p) {
  __asm__ volatile("" : : "r"(p) : "memory");
  return p->a[0];
}

__attribute__((noinline)) static void opaque(volatile void *p) {
  __asm__ volatile("" : : "r"(p) : "memory");
}

static int test_byval(void) {
  Big y = g_big;
  opaque(&y);
  long r = touch_big(y);
  opaque(&y);
  long ly = read_big(&y);
  touch_big(g_big);
  opaque(&g_big);
  long lg = read_big(&g_big);
  return (r == 108 && ly == 1 && lg == 1) ? 0 : 1;
}

__attribute__((noinline)) static unsigned long opaque_addr(volatile void *p) {
  unsigned long v;
  __asm__ volatile("" : "=r"(v) : "0"((unsigned long)p));
  return v;
}

__attribute__((noinline)) static int check_align(int depth) {
  _Alignas(64) volatile char buf[64];
  buf[0] = (char)depth;
  __asm__ volatile("" : : "r"(&buf[0]) : "memory");
  if ((opaque_addr(&buf[0]) & 63UL) != 0)
    return 1;
  return depth ? check_align(depth - 1) : 0;
}

__attribute__((noinline)) static int va_complex_int(int n, ...) {
  va_list ap;
  va_start(ap, n);
  _Complex int c = va_arg(ap, _Complex int);
  long t = va_arg(ap, long);
  va_end(ap);
  return (__real__ c == 3 && __imag__ c == 4 && t == 77) ? 0 : 1;
}

__attribute__((noinline)) static int va_complex_long(int n, ...) {
  va_list ap;
  va_start(ap, n);
  _Complex long c = va_arg(ap, _Complex long);
  long t = va_arg(ap, long);
  va_end(ap);
  return (__real__ c == 3 && __imag__ c == 4 && t == 77) ? 0 : 1;
}

static int test_va_complex(void) {
  _Complex int ci;
  __real__ ci = 3;
  __imag__ ci = 4;
  if (va_complex_int(0, ci, 77L) != 0)
    return 1;
  _Complex long cl;
  __real__ cl = 3;
  __imag__ cl = 4;
  if (va_complex_long(0, cl, 77L) != 0)
    return 2;
  return 0;
}

int main(void) {
  if (test_byval() != 0)
    return 11;
  if (check_align(4) != 0)
    return 22;
  if (test_va_complex() != 0)
    return 33;
  return 0;
}
