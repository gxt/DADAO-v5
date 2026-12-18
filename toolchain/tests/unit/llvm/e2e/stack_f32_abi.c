/*
 * stack-f32 ABI runtime vectors (DADAO-21).
 *
 * Stack float slots are right-aligned in their 8-byte slot: the binary32
 * value sits at bytes 4..7 and bytes 0..3 are caller padding (never read).
 * The assembly probes write bytes 4..7 and deliberately plant junk in bytes
 * 0..3 (and vice versa check the C caller's stores), so a callee that reads
 * the slot start or a caller that writes there fails.
 */
#include <stdarg.h>

typedef unsigned int u32;

static u32 fbits(float f) {
  union {
    float f;
    u32 u;
  } x;
  x.f = f;
  return x.u;
}

struct F3 {
  float a;
  float b;
  float c;
};

/* 1.0f, 2.0f, 3.0f, 17.0f, 18.0f bit patterns. */
#define B_1_0 0x3F800000u
#define B_2_0 0x40000000u
#define B_3_0 0x40400000u
#define B_17_0 0x41880000u
#define B_18_0 0x41900000u

/* ---- named stack overflow f32 ---- */

extern long asm_18f32_callee(float, float, float, float, float, float, float,
                             float, float, float, float, float, float, float,
                             float, float, float, float);

__attribute__((noinline)) long call_named_from_c(void) {
  return asm_18f32_callee(
      1.0f, 2.0f, 3.0f, 4.0f, 5.0f, 6.0f, 7.0f, 8.0f, 9.0f, 10.0f, 11.0f, 12.0f,
      13.0f, 14.0f, 15.0f, 16.0f, 17.0f, 18.0f);
}

__attribute__((noinline)) long named_f32_callee(
    float a0, float a1, float a2, float a3, float a4, float a5, float a6,
    float a7, float a8, float a9, float a10, float a11, float a12, float a13,
    float a14, float a15, float a16, float a17) {
  if (fbits(a0) != 0 || fbits(a15) != 0)
    return 1;
  if (fbits(a16) != B_17_0)
    return 2;
  if (fbits(a17) != B_18_0)
    return 3;
  return 0;
}

extern long asm_caller_named(void);

__attribute__((noinline)) long named_f32_selfcall(void) {
  return named_f32_callee(0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f,
                          0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f,
                          17.0f, 18.0f);
}

/* ---- HFA float stack leaves ---- */

extern long asm_hfa_callee(double, double, double, double, double, double,
                           double, double, double, double, double, double,
                           double, double, double, double, struct F3);

__attribute__((noinline)) long call_hfa_from_c(void) {
  struct F3 v = {1.0f, 2.0f, 3.0f};
  return asm_hfa_callee(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                        0.0, 0.0, 0.0, 0.0, 0.0, 0.0, v);
}

__attribute__((noinline)) long hfa_f32_callee(
    double d0, double d1, double d2, double d3, double d4, double d5,
    double d6, double d7, double d8, double d9, double d10, double d11,
    double d12, double d13, double d14, double d15, struct F3 v) {
  (void)d0;
  (void)d15;
  if (fbits(v.a) != B_1_0)
    return 1;
  if (fbits(v.b) != B_2_0)
    return 2;
  if (fbits(v.c) != B_3_0)
    return 3;
  return 0;
}

extern long asm_caller_hfa(void);

__attribute__((noinline)) long hfa_f32_selfcall(void) {
  struct F3 v = {1.0f, 2.0f, 3.0f};
  return hfa_f32_callee(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                        0.0, 0.0, 0.0, 0.0, 0.0, 0.0, v);
}

/* ---- va_arg stack path (HFA float leaves) ---- */

__attribute__((noinline)) long va_hfa_f32_callee(
    double d0, double d1, double d2, double d3, double d4, double d5,
    double d6, double d7, double d8, double d9, double d10, double d11,
    double d12, double d13, double d14, double d15, ...) {
  va_list ap;
  struct F3 v;
  (void)d0;
  (void)d15;
  va_start(ap, d15);
  v = va_arg(ap, struct F3);
  va_end(ap);
  if (fbits(v.a) != B_1_0)
    return 1;
  if (fbits(v.b) != B_2_0)
    return 2;
  if (fbits(v.c) != B_3_0)
    return 3;
  return 0;
}

extern long asm_caller_va_hfa(void);

__attribute__((noinline)) long va_hfa_f32_selfcall(void) {
  struct F3 v = {1.0f, 2.0f, 3.0f};
  return va_hfa_f32_callee(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                           0.0, 0.0, 0.0, 0.0, 0.0, 0.0, v);
}

int main(void) {
  long r;

  r = call_named_from_c();
  if (r)
    return 10 + (int)r;
  r = asm_caller_named();
  if (r)
    return 20 + (int)r;
  r = named_f32_selfcall();
  if (r)
    return 30 + (int)r;

  r = call_hfa_from_c();
  if (r)
    return 40 + (int)r;
  r = asm_caller_hfa();
  if (r)
    return 50 + (int)r;
  r = hfa_f32_selfcall();
  if (r)
    return 60 + (int)r;

  r = asm_caller_va_hfa();
  if (r)
    return 70 + (int)r;
  r = va_hfa_f32_selfcall();
  if (r)
    return 80 + (int)r;
  return 0;
}
