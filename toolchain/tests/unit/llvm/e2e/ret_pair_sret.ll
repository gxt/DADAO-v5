;
; A direct 80-byte struct return with seven i64 values before an i128: after
; the seven scalars only the odd rd15 slot is left, so no complete even/odd
; pair exists and the whole return must be demoted to a hidden sret pointer.
;
%Big = type { i64, i64, i64, i64, i64, i64, i64, i128 }

define %Big @ret_sret_ll(i64 %x, i128 %y) {
entry:
  %v0 = add i64 %x, 0
  %v1 = add i64 %x, 1
  %v2 = add i64 %x, 2
  %v3 = add i64 %x, 3
  %v4 = add i64 %x, 4
  %v5 = add i64 %x, 5
  %v6 = add i64 %x, 6
  %r0 = insertvalue %Big undef, i64 %v0, 0
  %r1 = insertvalue %Big %r0, i64 %v1, 1
  %r2 = insertvalue %Big %r1, i64 %v2, 2
  %r3 = insertvalue %Big %r2, i64 %v3, 3
  %r4 = insertvalue %Big %r3, i64 %v4, 4
  %r5 = insertvalue %Big %r4, i64 %v5, 5
  %r6 = insertvalue %Big %r5, i64 %v6, 6
  %r7 = insertvalue %Big %r6, i128 %y, 7
  ret %Big %r7
}
