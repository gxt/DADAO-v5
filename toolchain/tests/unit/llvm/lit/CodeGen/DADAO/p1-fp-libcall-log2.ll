;
; RUN: %llc -march=dadao -O2 -filetype=asm %s -o - | %FileCheck %s
;
; m23-llvm-002: the f32/f64 `log2` libcalls, the counterparts of the
; LLVM-089t/LLVM-103t `log`/`log10` entries checked in
; p1-fp-libcall-log{,f}.ll.  The DADAO ISA has no `flog2` instruction
; (`contracts/opcodes.yaml`, scope `fp`), so the `flog2` DAG node is
; `Expand`ed to an out-of-line call to the standard C routine
; (RTLIB::LOG2_F64 -> RTLIB::impl_log2, RTLIB::LOG2_F32 -> RTLIB::impl_log2f,
; DADAOSubtarget::initLibcallLoweringInfo).  Without that registration codegen
; aborts with "no libcall available for flog2": python3's `Modules/mathmodule.c`
; (`math.log2`) hit exactly that in m23-userland-005.
;
; The expected symbol name is the C library name mandated by the RTLIB enum,
; NOT read back from the backend.  The addend keeps the call out of tail
; position (a bare `return log2(x)` would be a `jump log2`).
;

declare double @llvm.log2.f64(double)
declare float @llvm.log2.f32(float)

define double @d_log2(double %x) {
; CHECK-LABEL: d_log2:
; CHECK: call [rb0, log2]
  %r = call double @llvm.log2.f64(double %x)
  %s = fadd double %r, 1.000000e+00
  ret double %s
}

define float @f_log2(float %x) {
; CHECK-LABEL: f_log2:
; CHECK: call [rb0, log2f]
  %r = call float @llvm.log2.f32(float %x)
  %s = fadd float %r, 1.000000e+00
  ret float %s
}
