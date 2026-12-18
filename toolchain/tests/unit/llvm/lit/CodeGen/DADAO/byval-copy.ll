;
; RUN: %llc -march=dadao -O0 -filetype=asm %s -o - | %FileCheck %s
;
; A >64-byte aggregate passed by value is represented in IR as a byval
; pointer.  The ABI makes the caller own a stack copy, so the caller copies
; the object into a frame temporary before the call and passes the copy's
; address; the callee reads and writes through that pointer.

%S = type { [9 x i64] }

declare void @callee(ptr byval(%S) align 8)

; CHECK-LABEL: caller:
; CHECK:       add.si rb1, -80
; CHECK:       ld.o rd{{[0-9]+}}, [rb16, 0]
; CHECK:       st.o rd{{[0-9]+}}, [rb1, 8]
; CHECK:       ld.o rd{{[0-9]+}}, [rb16, 64]
; CHECK:       st.o rd{{[0-9]+}}, [rb1, 72]
; CHECK:       rb2rb {rb16}, {rb1}
; CHECK:       add.si rb16, 8
; CHECK:       call [rb0, callee]
; CHECK:       add.si rb1, 80
define void @caller(ptr %p) {
entry:
  call void @callee(ptr byval(%S) align 8 %p)
  ret void
}

; The callee writes through the byval pointer (rb16).
; CHECK-LABEL: callee_write:
; CHECK:       st.o rd{{[0-9]+}}, [rb16, 0]
define i64 @callee_write(ptr byval(%S) align 8 %p) {
entry:
  store i64 99, ptr %p, align 8
  %v = load i64, ptr %p, align 8
  ret i64 %v
}
