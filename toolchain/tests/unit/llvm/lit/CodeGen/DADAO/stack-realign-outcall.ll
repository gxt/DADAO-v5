;
; RUN: %llc -march=dadao -O2 -filetype=asm %s -o - | %FileCheck %s
;
; An over-aligned local in a function with no variable-sized objects must be
; addressed through a stable base pointer (rb63), not SP: the call below spills
; integer arguments to the stack, which lowers SP around the call while the
; local address must stay unchanged.

declare void @take(ptr, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64)

; CHECK-LABEL: realign_outcall:
; CHECK:       st.o rb63, [rb1, {{[0-9]+}}]
; CHECK:       rb2rb {rb63}, {rb1}
; CHECK:       st.b {{rd[0-9]+}}, [rb63, 0]
; CHECK:       add.si rb1, -
; CHECK:       call [rb0, take]
; CHECK:       add.si rb1,
; CHECK:       ld.{{[bu]b}} {{rd[0-9]+}}, [rb63, 0]
define i64 @realign_outcall(i64 %a0, i64 %a1, i64 %a2, i64 %a3, i64 %a4,
                             i64 %a5, i64 %a6, i64 %a7, i64 %a8, i64 %a9,
                             i64 %a10, i64 %a11, i64 %a12, i64 %a13,
                             i64 %a14, i64 %a15, i64 %s0, i64 %s1) {
entry:
  %buf = alloca [64 x i8], align 64
  store volatile i8 1, ptr %buf, align 64
  call void @take(ptr %buf, i64 %a0, i64 %a1, i64 %a2, i64 %a3, i64 %a4,
                  i64 %a5, i64 %a6, i64 %a7, i64 %a8, i64 %a9, i64 %a10,
                  i64 %a11, i64 %a12, i64 %a13, i64 %a14, i64 %a15, i64 %s0,
                  i64 %s1)
  %v = load volatile i8, ptr %buf, align 64
  %z = zext i8 %v to i64
  ret i64 %z
}
