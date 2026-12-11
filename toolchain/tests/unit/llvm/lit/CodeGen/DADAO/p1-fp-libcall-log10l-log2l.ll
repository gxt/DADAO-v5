;
; RUN: %llc -march=dadao -O2 -filetype=asm %s -o - | %FileCheck %s
;
; m23-llvm-005: the f128 `log10`/`log2` libcalls, the counterparts of the
; LLVM-114t `LOG_F128` entry checked in f128-codegen.ll.  `long double` is
; binary128 (ADR-0030) and the DADAO ISA has no `flog10`/`flog2` instruction
; (`contracts/opcodes.yaml`, scope `fp`), so the `flog10`/`flog2` DAG nodes on
; f128 are `Expand`ed to out-of-line calls to the standard C `log10l`/`log2l`
; (RTLIB::LOG10_F128 -> RTLIB::impl_log10l_f128,
; RTLIB::LOG2_F128 -> RTLIB::impl_log2l_f128,
; DADAOSubtarget::initLibcallLoweringInfo).  Without those registrations codegen
; aborts with "unsupported library call operation", which is why stress-ng's
; build carries a `-fno-builtin-log10l/log2l` workaround (m23-userland-004).
;
; Only these two entries are registered here: the rest of the f128 math family
; (`expl`/`powl`/`sinl`/...) stays unregistered until a real source needs it.
;
; The expected symbol name is the C library name mandated by the RTLIB enum,
; NOT read back from the backend.  The addend keeps the call out of tail
; position (a bare `return log10l(x)` would be a `jump log10l`).
;

declare fp128 @llvm.log10.f128(fp128)
declare fp128 @llvm.log2.f128(fp128)

define fp128 @q_log10(fp128 %x, fp128 %y) {
; CHECK-LABEL: q_log10:
; CHECK: call [rb0, log10l]
  %r = call fp128 @llvm.log10.f128(fp128 %x)
  %s = fadd fp128 %r, %y
  ret fp128 %s
}

define fp128 @q_log2(fp128 %x, fp128 %y) {
; CHECK-LABEL: q_log2:
; CHECK: call [rb0, log2l]
  %r = call fp128 @llvm.log2.f128(fp128 %x)
  %s = fadd fp128 %r, %y
  ret fp128 %s
}
