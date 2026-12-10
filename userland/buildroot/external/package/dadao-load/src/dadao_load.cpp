/* Self-built C++ load (m23-userland-002, ADR-0071 D5).
 *
 * Deliberately uses no C++ standard library: the DADAO toolchain is
 * clang + musl and carries no libstdc++/libc++, so this program only
 * needs the C library (declared extern "C") plus language features that
 * do not require the runtime (-fno-exceptions -fno-rtti).  Sum of i*i for
 * i in 1..100 is 338350, checked at run time.
 */
extern "C" {
  int printf (const char *, ...);
}

namespace
{
  unsigned long
  sum_squares (unsigned n)
  {
    unsigned long acc = 0;
    for (unsigned i = 1; i <= n; i++)
      acc += static_cast<unsigned long> (i) * i;
    return acc;
  }
}

int
main ()
{
  unsigned long const got = sum_squares (100);
  printf ("dadao-load-cxx %lu\n", got);
  if (got != 338350UL)
    return 1;
  return 0;
}
