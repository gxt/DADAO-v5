;
; RUN: %llc -march=dadao -O0 -filetype=asm %s -o - | %FileCheck %s
;
; Locals requiring more than 16-byte alignment: the prologue aligns SP down
; to the frame's maximum alignment, locals and spill slots are addressed from
; the stable base pointer rb63 (saved/restored by the prologue/epilogue), and
; incoming stack arguments stay addressed from FP.  The base pointer stays
; valid when SP moves around calls.

; CHECK-LABEL: aligned_local:
; CHECK:       add.si rb1, -128
; CHECK-NEXT:  st.o rb2, [rb1, 120]
; CHECK-NEXT:  st.o rb63, [rb1, 112]
; CHECK:       rb2rb {rb2}, {rb1}
; CHECK:       add.si rb2, 128
; CHECK:       rb2rd {rd4}, {rb1}
; CHECK:       shr.uo rd4, rd4, 6
; CHECK:       shl.o rd4, rd4, 6
; CHECK:       rd2rb {rb1}, {rd4}
; CHECK-NEXT:  rb2rb {rb63}, {rb1}
; CHECK:       set.zw rd4, wp0, 0x1
; CHECK:       st.b rd4, [rb63, 0]
; CHECK:       ld.o rd4, [rb2, -8]
; CHECK-NEXT:  ld.o rb63, [rb2, -16]
; CHECK-NEXT:  rb2rb {rb1}, {rb2}
; CHECK-NEXT:  rd2rb {rb2}, {rd4}
define i64 @aligned_local(ptr %p) {
entry:
  %buf = alloca [64 x i8], align 64
  store volatile i8 1, ptr %buf, align 64
  %v = ptrtoint ptr %buf to i64
  ret i64 %v
}

; 16 integer arguments fill rd16..rd31, so %x arrives on the stack; it is
; still loaded via FP (rb2), while the aligned local is addressed from rb63.
; CHECK-LABEL: mixed_args:
; CHECK:       add.si rb1, -128
; CHECK-NEXT:  st.o rb2, [rb1, 120]
; CHECK-NEXT:  st.o rb63, [rb1, 112]
; CHECK:       shr.uo rd4, rd4, 6
; CHECK:       shl.o rd4, rd4, 6
; CHECK:       rd2rb {rb1}, {rd4}
; CHECK-NEXT:  rb2rb {rb63}, {rb1}
; CHECK:       st.b rd4, [rb63, 0]
; CHECK:       ld.o rd4, [rb2, 0]
; CHECK:       ld.o rd4, [rb2, -8]
; CHECK-NEXT:  ld.o rb63, [rb2, -16]
; CHECK-NEXT:  rb2rb {rb1}, {rb2}
; CHECK-NEXT:  rd2rb {rb2}, {rd4}
define i64 @mixed_args(i64 %a0, i64 %a1, i64 %a2, i64 %a3, i64 %a4, i64 %a5, i64 %a6, i64 %a7, i64 %a8, i64 %a9, i64 %a10, i64 %a11, i64 %a12, i64 %a13, i64 %a14, i64 %a15, i64 %x) {
entry:
  %buf = alloca [64 x i8], align 64
  store volatile i8 1, ptr %buf, align 64
  %a = ptrtoint ptr %buf to i64
  %r = add i64 %a, %x
  ret i64 %r
}
