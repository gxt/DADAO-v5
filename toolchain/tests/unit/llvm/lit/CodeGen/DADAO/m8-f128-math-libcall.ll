;
; RUN: %llc -march=dadao -O2 -filetype=asm %s -o - | %FileCheck %s
;
; LLVM-114t (remainder): the f128 math intrinsics used by the 12
; remaining picolibc libm/ld TUs lower to out-of-line libm calls.  LLVM-106t
; registered the arithmetic/comparison/convert libcalls; the math face was
; missing, so makeLibCall aborted with "unsupported library call operation".
;
; The twelve symbols below are libm entry points (musl/picolibc `libc.a`),
; NOT compiler-rt builtins (does not apply).  floor/rint/round/trunc/log
; are required by the observed TUs; sqrt/fma are latent (same unregistered
; RTLIB entries, proven with minimal IR).  ceil/nearbyint/minnum/maxnum/modf
; were added by m20-llvm-012: picolibc's `-D_TEST_LONG_DOUBLE` math tests
; reach those f128 nodes through `ceill`/`nearbyintl`/`fminl`/`fmaxl`/`modfl`,
; and the type legalizer aborted with "unsupported library call operation"
; while the RTLIB entries had no registered implementation.
; `llvm.copysign.f128` needs no entry: FCOPYSIGN expands to an exact sign-bit
; inject (checked below).

define fp128 @f128_floor(fp128 %x) {
; CHECK-LABEL: f128_floor:
; CHECK: call [rb0, floorl]
  %r = call fp128 @llvm.floor.f128(fp128 %x)
  ret fp128 %r
}

define fp128 @f128_rint(fp128 %x) {
; CHECK-LABEL: f128_rint:
; CHECK: call [rb0, rintl]
  %r = call fp128 @llvm.rint.f128(fp128 %x)
  ret fp128 %r
}

define fp128 @f128_round(fp128 %x) {
; CHECK-LABEL: f128_round:
; CHECK: call [rb0, roundl]
  %r = call fp128 @llvm.round.f128(fp128 %x)
  ret fp128 %r
}

define fp128 @f128_trunc(fp128 %x) {
; CHECK-LABEL: f128_trunc:
; CHECK: call [rb0, truncl]
  %r = call fp128 @llvm.trunc.f128(fp128 %x)
  ret fp128 %r
}

define fp128 @f128_ceil(fp128 %x) {
; CHECK-LABEL: f128_ceil:
; CHECK: call [rb0, ceill]
  %r = call fp128 @llvm.ceil.f128(fp128 %x)
  ret fp128 %r
}

define fp128 @f128_nearbyint(fp128 %x) {
; CHECK-LABEL: f128_nearbyint:
; CHECK: call [rb0, nearbyintl]
  %r = call fp128 @llvm.nearbyint.f128(fp128 %x)
  ret fp128 %r
}

define fp128 @f128_minnum(fp128 %a, fp128 %b) {
; CHECK-LABEL: f128_minnum:
; CHECK: call [rb0, fminl]
  %r = call fp128 @llvm.minnum.f128(fp128 %a, fp128 %b)
  ret fp128 %r
}

define fp128 @f128_maxnum(fp128 %a, fp128 %b) {
; CHECK-LABEL: f128_maxnum:
; CHECK: call [rb0, fmaxl]
  %r = call fp128 @llvm.maxnum.f128(fp128 %a, fp128 %b)
  ret fp128 %r
}

define fp128 @f128_copysign(fp128 %a, fp128 %b) {
; CHECK-LABEL: f128_copysign:
; CHECK-NOT: call [rb0, copysignl]
; CHECK: rf2rd
; CHECK: rd2rf
  %r = call fp128 @llvm.copysign.f128(fp128 %a, fp128 %b)
  ret fp128 %r
}

define { fp128, fp128 } @f128_modf(fp128 %x) {
; CHECK-LABEL: f128_modf:
; CHECK: call [rb0, modfl]
  %r = call { fp128, fp128 } @llvm.modf.f128(fp128 %x)
  ret { fp128, fp128 } %r
}

define fp128 @f128_log(fp128 %x) {
; CHECK-LABEL: f128_log:
; CHECK: call [rb0, logl]
  %r = call fp128 @llvm.log.f128(fp128 %x)
  ret fp128 %r
}

define fp128 @f128_sqrt(fp128 %x) {
; CHECK-LABEL: f128_sqrt:
; CHECK: call [rb0, sqrtl]
  %r = call fp128 @llvm.sqrt.f128(fp128 %x)
  ret fp128 %r
}

define fp128 @f128_fma(fp128 %a, fp128 %b, fp128 %c) {
; CHECK-LABEL: f128_fma:
; CHECK: call [rb0, fmal]
  %r = call fp128 @llvm.fma.f128(fp128 %a, fp128 %b, fp128 %c)
  ret fp128 %r
}

declare fp128 @llvm.ceil.f128(fp128)
declare fp128 @llvm.nearbyint.f128(fp128)
declare fp128 @llvm.minnum.f128(fp128, fp128)
declare fp128 @llvm.maxnum.f128(fp128, fp128)
declare fp128 @llvm.copysign.f128(fp128, fp128)
declare { fp128, fp128 } @llvm.modf.f128(fp128)
declare fp128 @llvm.floor.f128(fp128)
declare fp128 @llvm.rint.f128(fp128)
declare fp128 @llvm.round.f128(fp128)
declare fp128 @llvm.trunc.f128(fp128)
declare fp128 @llvm.log.f128(fp128)
declare fp128 @llvm.sqrt.f128(fp128)
declare fp128 @llvm.fma.f128(fp128, fp128, fp128)
