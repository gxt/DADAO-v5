;
; RUN: %llc -march=dadao -O0 -filetype=asm %s -o - | %FileCheck %s
;
; A function with a hidden sret pointer must leave rb16 holding the pointer on
; return.  A tail-jump bypasses LowerReturn (which reloads rb16 from its save
; slot), so a tail call in such a function is demoted to an ordinary call +
; return.

%Big = type { [10 x i64] }

declare void @sink(ptr)

; CHECK-LABEL: sret_tail:
; CHECK:       call [rb0, sink]
; CHECK:       rd2rb {rb16},
; CHECK:       ret
; CHECK-NOT:   jump {{.*}}sink
define void @sret_tail(ptr sret(%Big) %out, ptr %p) {
entry:
  tail call void @sink(ptr %p)
  ret void
}
