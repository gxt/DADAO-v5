;
; RUN: %llc -march=dadao -O0 -filetype=asm %s -o - | %FileCheck %s
;
; Re-aligned stack with a variable-sized object: SP moves for the dynamic
; allocation, so locals are addressed through the base pointer rb63, which the
; prologue saves (at entry SP - 16) and restores in the epilogue.

; CHECK-LABEL: vla_align:
; CHECK:       add.si rb1, -128
; CHECK-NEXT:  st.o rb2, [rb1, 120]
; CHECK-NEXT:  st.o rb63, [rb1, 112]
; CHECK:       rb2rb {rb2}, {rb1}
; CHECK:       add.si rb2, 128
; CHECK:       rb2rd {rd4}, {rb1}
; CHECK:       shr.uo rd4, rd4, 6
; CHECK:       shl.o rd4, rd4, 6
; CHECK:       rd2rb {rb1}, {rd4}
; CHECK:       rb2rb {rb63}, {rb1}
; CHECK:       st.b rd4, [rb63, 0]
; CHECK:       ld.o rb7, [rb2, -8]
; CHECK-NEXT:  ld.o rb63, [rb2, -16]
; CHECK-NEXT:  rb2rb {rb1}, {rb2}
; CHECK-NEXT:  rb2rb {rb2}, {rb7}
define i64 @vla_align(i64 %n, ptr %p) {
entry:
  %dyn = alloca i8, i64 %n, align 16
  %buf = alloca [64 x i8], align 64
  store volatile i8 1, ptr %buf, align 64
  store volatile i8 2, ptr %dyn, align 1
  %a = ptrtoint ptr %buf to i64
  %b = load volatile i8, ptr %buf, align 64
  %z = zext i8 %b to i64
  %r = add i64 %a, %z
  ret i64 %r
}
