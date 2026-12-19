;
; RUN: %llc -march=dadao -O0 -filetype=asm %s -o - | %FileCheck %s --check-prefix=O0
; RUN: %llc -march=dadao -O2 -filetype=asm %s -o - | %FileCheck %s --check-prefix=O2
;
; A frame-pointer function ending in an indirect tail call must restore the
; caller's FP without clobbering the (allocatable, caller-saved) tail target.
; rb7 is an ordinary GPRBTC member, so the POC clobbers every other GPRBTC
; register and the target is allocated to rb7.

declare void @ext()

define void @t3(ptr %f) "frame-pointer"="all" {
  call void asm sideeffect "", "~{rb4},~{rb5},~{rb6},~{rb8},~{rb9},~{rb10},~{rb11},~{rb12},~{rb13},~{rb14},~{rb15},~{rb16},~{rb17},~{rb18},~{rb19},~{rb20},~{rb21},~{rb22},~{rb23},~{rb24},~{rb25},~{rb26},~{rb27},~{rb28},~{rb29},~{rb30},~{rb31}"()
  tail call void %f()
  ret void
}

define void @t2(ptr %f, ptr %a1, ptr %a2, ptr %a3, ptr %a4, ptr %a5, ptr %a6,
                ptr %a7, ptr %a8, ptr %a9, ptr %a10, ptr %a11, ptr %a12,
                ptr %a13, ptr %a14, ptr %a15) "frame-pointer"="all" {
  tail call void %f(ptr %f, ptr %a1, ptr %a2, ptr %a3, ptr %a4, ptr %a5,
                    ptr %a6, ptr %a7, ptr %a8, ptr %a9, ptr %a10, ptr %a11,
                    ptr %a12, ptr %a13, ptr %a14, ptr %a15)
  ret void
}

; VLA + frame pointer uses the base pointer rb63; the epilogue restores it
; before the FP swap and the jump keeps the tail target intact.
define void @vla_tail(ptr %f, i64 %n) "frame-pointer"="all" {
entry:
  %v = alloca i8, i64 %n, align 64
  store volatile i8 1, ptr %v, align 64
  tail call void %f()
  ret void
}

; The epilogue swaps the saved FP through a non-allocatable-at-return RD
; temporary; the tail target register (rb7 for t3) is never overwritten.
; O2-LABEL: t3:
; O2:       ld.o rd4, [rb2, -8]
; O2-NEXT:  rb2rb {rb1}, {rb2}
; O2-NEXT:  rd2rb {rb2}, {rd4}
; O2-NEXT:  jump [rb7, rd0, 0]
; O2-NOT:   ld.o rb7, [rb2, -8]

; O0-LABEL: t3:
; O0:       ld.o rd4, [rb2, -8]
; O0-NEXT:  rb2rb {rb1}, {rb2}
; O0-NEXT:  rd2rb {rb2}, {rd4}
; O0-NOT:   ld.o rb7, [rb2, -8]

; O2-LABEL: t2:
; O2:       ld.o rd4, [rb2, -8]
; O2-NEXT:  rb2rb {rb1}, {rb2}
; O2-NEXT:  rd2rb {rb2}, {rd4}
; O2-NEXT:  jump [
; O2-NOT:   ld.o rb7, [rb2, -8]

; O0-LABEL: t2:
; O0:       ld.o rd4, [rb2, -8]
; O0-NEXT:  rb2rb {rb1}, {rb2}
; O0-NEXT:  rd2rb {rb2}, {rd4}
; O0-NEXT:  jump [
; O0-NOT:   ld.o rb7, [rb2, -8]

; O2-LABEL: vla_tail:
; O2:       rb2rb {rb63}, {rb1}
; O2:       ld.o rd4, [rb2, -8]
; O2-NEXT:  ld.o rb63, [rb2, -16]
; O2-NEXT:  rb2rb {rb1}, {rb2}
; O2-NEXT:  rd2rb {rb2}, {rd4}
; O2-NEXT:  jump [
; O2-NOT:   ld.o rb7, [rb2, -8]

; O0-LABEL: vla_tail:
; O0:       rb2rb {rb63}, {rb1}
; O0:       ld.o rd4, [rb2, -8]
; O0-NEXT:  ld.o rb63, [rb2, -16]
; O0-NEXT:  rb2rb {rb1}, {rb2}
; O0-NEXT:  rd2rb {rb2}, {rd4}
; O0-NEXT:  jump [
; O0-NOT:   ld.o rb7, [rb2, -8]
