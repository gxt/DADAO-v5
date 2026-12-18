;
; RUN: %llc -march=dadao -O0 -stop-after=finalize-isel %s -o - | %FileCheck %s
;
; 16-byte return values use an even/odd slot pair starting at an even return
; slot (DADAO-21): high half in the even slot, low half in the
; odd slot.  A preceding scalar that leaves the return cursor on an odd slot
; skips that slot, and a missing complete pair demotes the whole return to a
; hidden sret pointer (never split).
;

; CHECK-LABEL: name:{{ +}}pair_start_i128
; CHECK: RET_PSEUDO implicit $rd8, implicit $rd9
define i128 @pair_start_i128(i128 %v) {
  ret i128 %v
}

; CHECK-LABEL: name:{{ +}}pair_start_f128
; CHECK: RET_PSEUDO implicit $rf8, implicit $rf9
define fp128 @pair_start_f128(fp128 %v) {
  ret fp128 %v
}

; i64 occupies rd8; the i128 pair skips odd rd9 and lands in rd10/rd11.
; CHECK-LABEL: name:{{ +}}after_i64
; CHECK: RET_PSEUDO implicit $rd8, implicit $rd10, implicit $rd11
define { i64, i128 } @after_i64(i64 %a, i128 %b) {
  %r0 = insertvalue { i64, i128 } undef, i64 %a, 0
  %r1 = insertvalue { i64, i128 } %r0, i128 %b, 1
  ret { i64, i128 } %r1
}

; double occupies rf8; the fp128 pair skips odd rf9 and lands in rf10/rf11.
; CHECK-LABEL: name:{{ +}}after_f64
; CHECK: RET_PSEUDO implicit $rf8, implicit $rf10, implicit $rf11
define { double, fp128 } @after_f64(double %a, fp128 %b) {
  %r0 = insertvalue { double, fp128 } undef, double %a, 0
  %r1 = insertvalue { double, fp128 } %r0, fp128 %b, 1
  ret { double, fp128 } %r1
}

; Two scalars end on an even cursor: the pair takes rd10/rd11 without a skip.
; CHECK-LABEL: name:{{ +}}after_two_i64
; CHECK: RET_PSEUDO implicit $rd8, implicit $rd9, implicit $rd10, implicit $rd11
define { i64, i64, i128 } @after_two_i64(i64 %a, i64 %b, i128 %c) {
  %r0 = insertvalue { i64, i64, i128 } undef, i64 %a, 0
  %r1 = insertvalue { i64, i64, i128 } %r0, i64 %b, 1
  %r2 = insertvalue { i64, i64, i128 } %r1, i128 %c, 2
  ret { i64, i64, i128 } %r2
}

; The skipped odd slot is not backfilled: the scalar after the pair is rd12.
; CHECK-LABEL: name:{{ +}}i64_pair_i64
; CHECK: RET_PSEUDO implicit $rd8, implicit $rd10, implicit $rd11, implicit $rd12
define { i64, i128, i64 } @i64_pair_i64(i64 %a, i128 %b, i64 %c) {
  %r0 = insertvalue { i64, i128, i64 } undef, i64 %a, 0
  %r1 = insertvalue { i64, i128, i64 } %r0, i128 %b, 1
  %r2 = insertvalue { i64, i128, i64 } %r1, i64 %c, 2
  ret { i64, i128, i64 } %r2
}

; Five scalars fill rd8..rd12; the pair skips odd rd13 and fills rd14/rd15.
; CHECK-LABEL: name:{{ +}}boundary_odd_skip
; CHECK: RET_PSEUDO implicit $rd8, implicit $rd9, implicit $rd10, implicit $rd11, implicit $rd12, implicit $rd14, implicit $rd15
define { i64, i64, i64, i64, i64, i128 } @boundary_odd_skip(i64 %a, i64 %b, i64 %c, i64 %d, i64 %e, i128 %f) {
  %r0 = insertvalue { i64, i64, i64, i64, i64, i128 } undef, i64 %a, 0
  %r1 = insertvalue { i64, i64, i64, i64, i64, i128 } %r0, i64 %b, 1
  %r2 = insertvalue { i64, i64, i64, i64, i64, i128 } %r1, i64 %c, 2
  %r3 = insertvalue { i64, i64, i64, i64, i64, i128 } %r2, i64 %d, 3
  %r4 = insertvalue { i64, i64, i64, i64, i64, i128 } %r3, i64 %e, 4
  %r5 = insertvalue { i64, i64, i64, i64, i64, i128 } %r4, i128 %f, 5
  ret { i64, i64, i64, i64, i64, i128 } %r5
}

; Six scalars fill rd8..rd13; the pair starts on even rd14/rd15.
; CHECK-LABEL: name:{{ +}}boundary_even
; CHECK: RET_PSEUDO implicit $rd8, implicit $rd9, implicit $rd10, implicit $rd11, implicit $rd12, implicit $rd13, implicit $rd14, implicit $rd15
define { i64, i64, i64, i64, i64, i64, i128 } @boundary_even(i64 %a, i64 %b, i64 %c, i64 %d, i64 %e, i64 %f, i128 %g) {
  %r0 = insertvalue { i64, i64, i64, i64, i64, i64, i128 } undef, i64 %a, 0
  %r1 = insertvalue { i64, i64, i64, i64, i64, i64, i128 } %r0, i64 %b, 1
  %r2 = insertvalue { i64, i64, i64, i64, i64, i64, i128 } %r1, i64 %c, 2
  %r3 = insertvalue { i64, i64, i64, i64, i64, i64, i128 } %r2, i64 %d, 3
  %r4 = insertvalue { i64, i64, i64, i64, i64, i64, i128 } %r3, i64 %e, 4
  %r5 = insertvalue { i64, i64, i64, i64, i64, i64, i128 } %r4, i64 %f, 5
  %r6 = insertvalue { i64, i64, i64, i64, i64, i64, i128 } %r5, i128 %g, 6
  ret { i64, i64, i64, i64, i64, i64, i128 } %r6
}

; Seven scalars leave only the odd rd15 slot; no complete even/odd pair is
; left, so the whole return is demoted to sret (rb16).
; CHECK-LABEL: name:{{ +}}boundary_no_pair_sret
; CHECK: RET_PSEUDO implicit $rb16
define { i64, i64, i64, i64, i64, i64, i64, i128 } @boundary_no_pair_sret(i64 %a, i64 %b, i64 %c, i64 %d, i64 %e, i64 %f, i64 %g, i128 %h) {
  %r0 = insertvalue { i64, i64, i64, i64, i64, i64, i64, i128 } undef, i64 %a, 0
  %r1 = insertvalue { i64, i64, i64, i64, i64, i64, i64, i128 } %r0, i64 %b, 1
  %r2 = insertvalue { i64, i64, i64, i64, i64, i64, i64, i128 } %r1, i64 %c, 2
  %r3 = insertvalue { i64, i64, i64, i64, i64, i64, i64, i128 } %r2, i64 %d, 3
  %r4 = insertvalue { i64, i64, i64, i64, i64, i64, i64, i128 } %r3, i64 %e, 4
  %r5 = insertvalue { i64, i64, i64, i64, i64, i64, i64, i128 } %r4, i64 %f, 5
  %r6 = insertvalue { i64, i64, i64, i64, i64, i64, i64, i128 } %r5, i64 %g, 6
  %r7 = insertvalue { i64, i64, i64, i64, i64, i64, i64, i128 } %r6, i128 %h, 7
  ret { i64, i64, i64, i64, i64, i64, i64, i128 } %r7
}

; Same boundary in the RF bank: six doubles fill rf8..rf13, pair rf14/rf15.
; CHECK-LABEL: name:{{ +}}boundary_fp_even
; CHECK: RET_PSEUDO implicit $rf8, implicit $rf9, implicit $rf10, implicit $rf11, implicit $rf12, implicit $rf13, implicit $rf14, implicit $rf15
define { double, double, double, double, double, double, fp128 } @boundary_fp_even(double %a, double %b, double %c, double %d, double %e, double %f, fp128 %g) {
  %r0 = insertvalue { double, double, double, double, double, double, fp128 } undef, double %a, 0
  %r1 = insertvalue { double, double, double, double, double, double, fp128 } %r0, double %b, 1
  %r2 = insertvalue { double, double, double, double, double, double, fp128 } %r1, double %c, 2
  %r3 = insertvalue { double, double, double, double, double, double, fp128 } %r2, double %d, 3
  %r4 = insertvalue { double, double, double, double, double, double, fp128 } %r3, double %e, 4
  %r5 = insertvalue { double, double, double, double, double, double, fp128 } %r4, double %f, 5
  %r6 = insertvalue { double, double, double, double, double, double, fp128 } %r5, fp128 %g, 6
  ret { double, double, double, double, double, double, fp128 } %r6
}

; Seven doubles leave only odd rf15; demote to sret.
; CHECK-LABEL: name:{{ +}}boundary_fp_no_pair_sret
; CHECK: RET_PSEUDO implicit $rb16
define { double, double, double, double, double, double, double, fp128 } @boundary_fp_no_pair_sret(double %a, double %b, double %c, double %d, double %e, double %f, double %g, fp128 %h) {
  %r0 = insertvalue { double, double, double, double, double, double, double, fp128 } undef, double %a, 0
  %r1 = insertvalue { double, double, double, double, double, double, double, fp128 } %r0, double %b, 1
  %r2 = insertvalue { double, double, double, double, double, double, double, fp128 } %r1, double %c, 2
  %r3 = insertvalue { double, double, double, double, double, double, double, fp128 } %r2, double %d, 3
  %r4 = insertvalue { double, double, double, double, double, double, double, fp128 } %r3, double %e, 4
  %r5 = insertvalue { double, double, double, double, double, double, double, fp128 } %r4, double %f, 5
  %r6 = insertvalue { double, double, double, double, double, double, double, fp128 } %r5, double %g, 6
  %r7 = insertvalue { double, double, double, double, double, double, double, fp128 } %r6, fp128 %h, 7
  ret { double, double, double, double, double, double, double, fp128 } %r7
}
