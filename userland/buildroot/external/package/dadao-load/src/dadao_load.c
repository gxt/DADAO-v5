/* Self-built C load (m23-userland-002, ADR-0071 D5).
 *
 * FNV-1a over 0..999; the expected value is computed independently of the
 * toolchain (Python, same 64-bit arithmetic) and is part of the contract this
 * program checks at run time.  A wrong result (e.g. wrong endianness, wrong
 * integer width) exits non-zero, so "exit 0" is not a free assertion.
 */
#include <stdio.h>

#define FNV_OFFSET 1469598103934665603UL
#define FNV_PRIME  1099511628211UL
#define EXPECTED   0x9e2d4968de3331c3UL

int
main (void)
{
  unsigned long h = FNV_OFFSET;
  unsigned int i;

  for (i = 0; i < 1000; i++)
    {
      h ^= i;
      h *= FNV_PRIME;
    }

  printf ("dadao-load-c %016lx\n", h);
  if (h != EXPECTED)
    {
      fprintf (stderr, "dadao-load-c: bad checksum (expected %016lx)\n",
               (unsigned long) EXPECTED);
      return 1;
    }
  return 0;
}
