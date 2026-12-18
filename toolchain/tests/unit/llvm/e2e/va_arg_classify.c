/* Caller/va_arg classification shapes for _Complex types. */
#include <stdarg.h>

extern void sink(int n, ...);
extern volatile long double ld_out;

void complex_callers(_Complex int ci, _Complex long cl, _Complex long double cld) {
  sink(0, ci, cl, cld);
}

__attribute__((noinline)) _Complex int va_ci(int n, ...) {
  va_list ap;
  va_start(ap, n);
  _Complex int c = va_arg(ap, _Complex int);
  va_end(ap);
  return c;
}

__attribute__((noinline)) _Complex long va_cl(int n, ...) {
  va_list ap;
  va_start(ap, n);
  _Complex long c = va_arg(ap, _Complex long);
  va_end(ap);
  return c;
}

__attribute__((noinline)) void va_cld(int n, ...) {
  va_list ap;
  va_start(ap, n);
  _Complex long double c = va_arg(ap, _Complex long double);
  va_end(ap);
  ld_out = __real__ c;
}
