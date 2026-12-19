; A frame-pointer function allocates its frame before saving the caller's FP
; (no red zone below SP), and restores the saved FP before moving SP.
;
; RUN: %llc -march=dadao -O0 -frame-pointer=all -filetype=asm %s -o - | %FileCheck %s

; Small frame: the saved FP is addressed through the decremented SP.
; CHECK-LABEL: plain_fp:
; CHECK:       add.si rb1, -16
; CHECK-NEXT:  st.o rb2, [rb1, 8]
; CHECK:       rb2rb {rb2}, {rb1}
; CHECK-NEXT:  add.si rb2, 16
; CHECK-NOT:   st.o rb2, [rb1, -8]
; CHECK:       ld.o rd4, [rb2, -8]
; CHECK-NEXT:  rb2rb {rb1}, {rb2}
; CHECK-NEXT:  rd2rb {rb2}, {rd4}
define i64 @plain_fp(i64 %x) {
entry:
  %p = alloca i64, align 8
  store volatile i64 %x, ptr %p, align 8
  %v = load volatile i64, ptr %p, align 8
  ret i64 %v
}

; Large frame: the SP-relative save offset exceeds simm12, so the address is
; built in a caller-saved RB scratch after SP is decremented.
; CHECK-LABEL: large_fp:
; CHECK:       add.si rb1, -2064
; CHECK-NEXT:  rb2rb {rb7}, {rb1}
; CHECK-NEXT:  add.si rb7, 2056
; CHECK-NEXT:  st.o rb2, [rb7, 0]
; CHECK:       rb2rb {rb2}, {rb1}
; CHECK-NEXT:  add.si rb2, 2064
; CHECK:       ld.o rd4, [rb2, -8]
; CHECK-NEXT:  rb2rb {rb1}, {rb2}
; CHECK-NEXT:  rd2rb {rb2}, {rd4}
define i64 @large_fp(i64 %x) {
entry:
  %buf = alloca [2048 x i8], align 1
  store volatile i8 1, ptr %buf, align 1
  %v = load volatile i8, ptr %buf, align 1
  %z = zext i8 %v to i64
  %r = add i64 %z, %x
  ret i64 %r
}
