;
; RUN: %llc -march=dadao -O0 -stop-after=finalize-isel %s -o - | %FileCheck %s --check-prefix=ISEL
; RUN: %llc -march=dadao -O0 -filetype=asm %s -o - | %FileCheck %s --check-prefix=ASM
;
; Aggregate return ABI (contract-abi.md, DADAO-21): aggregate members fill
; their per-type return banks from index 8 upward, at most K=8 slots per bank.
; HFA members are floating point and use rf8..rf15; 16-byte i128 uses the
; rd8/rd9 pair (high half in the even slot); a return that exceeds 8 slots in
; a bank is demoted as a whole to a hidden sret pointer carried in rb16.
;

; HFA 2 x double: rf8 / rf9.
; ISEL-LABEL: name:{{ +}}hfa2d
; ISEL: RET_PSEUDO implicit $rf8, implicit $rf9
define { double, double } @hfa2d(double %x, double %y) {
  %a = insertvalue { double, double } undef, double %x, 0
  %b = insertvalue { double, double } %a, double %y, 1
  ret { double, double } %b
}

; HFA 4 x float: rf8..rf11.
; ISEL-LABEL: name:{{ +}}hfa4f
; ISEL: RET_PSEUDO implicit $rf8, implicit $rf9, implicit $rf10, implicit $rf11
define { float, float, float, float } @hfa4f(float %a, float %b, float %c, float %d) {
  %r0 = insertvalue { float, float, float, float } undef, float %a, 0
  %r1 = insertvalue { float, float, float, float } %r0, float %b, 1
  %r2 = insertvalue { float, float, float, float } %r1, float %c, 2
  %r3 = insertvalue { float, float, float, float } %r2, float %d, 3
  ret { float, float, float, float } %r3
}

; HFA 8 x double (64 bytes, 8 leaves): rf8..rf15.
; ISEL-LABEL: name:{{ +}}hfa8d
; ISEL: RET_PSEUDO implicit $rf8, implicit $rf9, implicit $rf10, implicit $rf11, implicit $rf12, implicit $rf13, implicit $rf14, implicit $rf15
define { double, double, double, double, double, double, double, double } @hfa8d(double %x) {
  %r0 = insertvalue { double, double, double, double, double, double, double, double } undef, double %x, 0
  %r1 = insertvalue { double, double, double, double, double, double, double, double } %r0, double %x, 1
  %r2 = insertvalue { double, double, double, double, double, double, double, double } %r1, double %x, 2
  %r3 = insertvalue { double, double, double, double, double, double, double, double } %r2, double %x, 3
  %r4 = insertvalue { double, double, double, double, double, double, double, double } %r3, double %x, 4
  %r5 = insertvalue { double, double, double, double, double, double, double, double } %r4, double %x, 5
  %r6 = insertvalue { double, double, double, double, double, double, double, double } %r5, double %x, 6
  %r7 = insertvalue { double, double, double, double, double, double, double, double } %r6, double %x, 7
  ret { double, double, double, double, double, double, double, double } %r7
}

; HFA 8 x float (8 leaves): rf8..rf15.
; ISEL-LABEL: name:{{ +}}f8
; ISEL: RET_PSEUDO implicit $rf8, implicit $rf9, implicit $rf10, implicit $rf11, implicit $rf12, implicit $rf13, implicit $rf14, implicit $rf15
define { float, float, float, float, float, float, float, float } @f8(float %x) {
  %r0 = insertvalue { float, float, float, float, float, float, float, float } undef, float %x, 0
  %r1 = insertvalue { float, float, float, float, float, float, float, float } %r0, float %x, 1
  %r2 = insertvalue { float, float, float, float, float, float, float, float } %r1, float %x, 2
  %r3 = insertvalue { float, float, float, float, float, float, float, float } %r2, float %x, 3
  %r4 = insertvalue { float, float, float, float, float, float, float, float } %r3, float %x, 4
  %r5 = insertvalue { float, float, float, float, float, float, float, float } %r4, float %x, 5
  %r6 = insertvalue { float, float, float, float, float, float, float, float } %r5, float %x, 6
  %r7 = insertvalue { float, float, float, float, float, float, float, float } %r6, float %x, 7
  ret { float, float, float, float, float, float, float, float } %r7
}

; 9 floats (36 bytes <= 64, but 9 RF members > K=8): whole return demoted to
; sret, with the hidden pointer carried in rb16.
; ISEL-LABEL: name:{{ +}}f9_sret
; ISEL: RET_PSEUDO implicit $rb16
define { float, float, float, float, float, float, float, float, float } @f9_sret(float %x) {
  %r0 = insertvalue { float, float, float, float, float, float, float, float, float } undef, float %x, 0
  %r1 = insertvalue { float, float, float, float, float, float, float, float, float } %r0, float %x, 1
  %r2 = insertvalue { float, float, float, float, float, float, float, float, float } %r1, float %x, 2
  %r3 = insertvalue { float, float, float, float, float, float, float, float, float } %r2, float %x, 3
  %r4 = insertvalue { float, float, float, float, float, float, float, float, float } %r3, float %x, 4
  %r5 = insertvalue { float, float, float, float, float, float, float, float, float } %r4, float %x, 5
  %r6 = insertvalue { float, float, float, float, float, float, float, float, float } %r5, float %x, 6
  %r7 = insertvalue { float, float, float, float, float, float, float, float, float } %r6, float %x, 7
  %r8 = insertvalue { float, float, float, float, float, float, float, float, float } %r7, float %x, 8
  ret { float, float, float, float, float, float, float, float, float } %r8
}

; 9 doubles (72 bytes > 64): sret demotion in rb16.
; ISEL-LABEL: name:{{ +}}hfa9d_sret
; ISEL: RET_PSEUDO implicit $rb16
define { double, double, double, double, double, double, double, double, double } @hfa9d_sret(double %x) {
  %r0 = insertvalue { double, double, double, double, double, double, double, double, double } undef, double %x, 0
  %r1 = insertvalue { double, double, double, double, double, double, double, double, double } %r0, double %x, 1
  %r2 = insertvalue { double, double, double, double, double, double, double, double, double } %r1, double %x, 2
  %r3 = insertvalue { double, double, double, double, double, double, double, double, double } %r2, double %x, 3
  %r4 = insertvalue { double, double, double, double, double, double, double, double, double } %r3, double %x, 4
  %r5 = insertvalue { double, double, double, double, double, double, double, double, double } %r4, double %x, 5
  %r6 = insertvalue { double, double, double, double, double, double, double, double, double } %r5, double %x, 6
  %r7 = insertvalue { double, double, double, double, double, double, double, double, double } %r6, double %x, 7
  %r8 = insertvalue { double, double, double, double, double, double, double, double, double } %r7, double %x, 8
  ret { double, double, double, double, double, double, double, double, double } %r8
}

; i128 return: high half in even rd8, low half in odd rd9.
; ISEL-LABEL: name:{{ +}}i128ret
; ISEL: RET_PSEUDO implicit $rd8, implicit $rd9
define i128 @i128ret(i128 %x) {
  ret i128 %x
}

; Explicit sret argument: hidden pointer in rb16, stores through it, and
; rb16 still holds the address on return.
; ISEL-LABEL: name:{{ +}}explicit_sret
; ISEL: RET_PSEUDO implicit $rb16
define void @explicit_sret(ptr sret({ double, double }) %p, double %x, double %y) {
  %p0 = getelementptr { double, double }, ptr %p, i32 0, i32 0
  %p1 = getelementptr { double, double }, ptr %p, i32 0, i32 1
  store double %x, ptr %p0
  store double %y, ptr %p1
  ret void
}

; ASM-LABEL: explicit_sret:
; ASM: st.o rf16, [rb16, 0]
; ASM: st.o rf17, [rb16, 8]
; ASM: ld.o rd4, [rb1, 8]
; ASM: rd2rb {rb16}, {rd4}
; ASM: ret rd0, 0
