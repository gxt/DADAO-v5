/* Minimal freestanding <math.h> for the DADAO Embench port.
 *
 * Only `sqrt` (double) is referenced by the benchmark set (wikisort).  The
 * implementation is in tests/tset/embench/embench_runtime.c (no libm).
 */
#ifndef _DADAO_MATH_H
#define _DADAO_MATH_H

double sqrt (double x);

#endif /* _DADAO_MATH_H */
