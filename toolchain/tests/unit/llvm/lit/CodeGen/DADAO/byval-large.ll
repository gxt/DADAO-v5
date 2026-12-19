;
; RUN: %llc -march=dadao -O2 -filetype=asm %s -o - | %FileCheck %s
;
; A large byval object's caller-side copy must not be force-inlined into a
; huge load/store sequence: beyond the mem* inline limit it lowers to the
; runtime memcpy libcall.

%Huge = type { [128 x i64] }

declare void @callee(ptr byval(%Huge) align 8)

; CHECK-LABEL: caller_large:
; CHECK:       call [rb0, memcpy]
; CHECK:       call [rb0, callee]
; CHECK:       ret
define void @caller_large(ptr %p) {
entry:
  call void @callee(ptr byval(%Huge) align 8 %p)
  ret void
}
