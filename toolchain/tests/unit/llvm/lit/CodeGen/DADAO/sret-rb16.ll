;
; RUN: %llc -march=dadao -O0 -stop-after=finalize-isel %s -o - | %FileCheck %s
;
; A function with a hidden sret pointer must return with rb16 still holding it
; (DADAO-21 / contract-abi.md sret return contract), so the return terminator
; uses rb16 as an implicit input (the pointer is restored from its save slot).
;
; CHECK-LABEL: name:{{ +}}make_big
; CHECK: RET_PSEUDO implicit $rb16
%Big = type { [10 x i64] }

define void @make_big(ptr sret(%Big) %ret, i64 %x) {
  store i64 %x, ptr %ret
  ret void
}

; CHECK-LABEL: name:{{ +}}no_sret
; CHECK-NOT: implicit $rb16
; CHECK: RET_PSEUDO implicit $rd8
define i64 @no_sret(i64 %x) {
  ret i64 %x
}
