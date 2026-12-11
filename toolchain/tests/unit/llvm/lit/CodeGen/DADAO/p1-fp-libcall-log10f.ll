;
; RUN: %llc -march=dadao -O2 -filetype=asm %s -o - | %FileCheck %s
;
; m23-llvm-004: the f32 `log10` libcall, the counterpart of the f64
; `LOG10_F64` entry checked in p1-fp-libcall-log.ll.  The DADAO ISA has no
; `flog10` instruction (`contracts/opcodes.yaml`, scope `fp`), so the `flog10`
; DAG node on f32 is `Expand`ed to an out-of-line call to the standard C
; `log10f` (RTLIB::LOG10_F32 -> RTLIB::impl_log10f,
; DADAOSubtarget::initLibcallLoweringInfo).  Without that registration codegen
; aborts with "no libcall available for flog10", which is why stress-ng's build
; carries a `-fno-builtin-log*` workaround (m23-userland-004).
;
; Only `LOG10_F32` is registered here: the rest of the f32 math family
; (`expf`/`powf`/`sinf`/...) stays unregistered until a real source needs it.
;
; The expected symbol name is the C library name mandated by the RTLIB enum,
; NOT read back from the backend.  The addend keeps the call out of tail
; position (a bare `return log10f(x)` would be a `jump log10f`).
;

declare float @llvm.log10.f32(float)

define float @f_log10(float %x) {
; CHECK-LABEL: f_log10:
; CHECK: call [rb0, log10f]
  %r = call float @llvm.log10.f32(float %x)
  %s = fadd float %r, 1.000000e+00
  ret float %s
}
