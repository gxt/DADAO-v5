;
; RUN: %llc -march=dadao -O0 -filetype=asm %s -o - | %FileCheck %s
;
; m20-llvm-010: 128-bit integer values in the calling convention.
; A __int128 (i128) is one 16-byte value carried as an even/odd RD pair with
; the high half in the even slot (ADR-0031 D6), and returned in rd8 (high) /
; rd9 (low).  On the stack it is 16-byte aligned and may not be split.
;
; CHECK-LABEL: id_i128:
; The incoming pair is rd16 (high) + rd17 (low); the return copy is rd8/rd9.
; CHECK-DAG: rd2rd {rd9}, {rd17}
; CHECK-DAG: rd2rd {rd8}, {rd16}
define i128 @id_i128(i128 %v) {
entry:
  ret i128 %v
}

; 16 integer registers are named, then an i64 pad occupies stack offset 0.
; The i128 pair must skip the odd slot and land at 16/24; the next i64 at 32.
; CHECK-LABEL: caller_spill:
; CHECK-DAG: st.o {{rd[0-9]+}}, [rb1, 16]
; CHECK-DAG: st.o {{rd[0-9]+}}, [rb1, 24]
; CHECK-DAG: st.o {{rd[0-9]+}}, [rb1, 32]
; CHECK-NOT: st.o {{rd[0-9]+}}, [rb1, 8]
define void @caller_spill() {
entry:
  call void @callee_spill(
      i64 0, i64 1, i64 2, i64 3, i64 4, i64 5, i64 6, i64 7,
      i64 8, i64 9, i64 10, i64 11, i64 12, i64 13, i64 14, i64 15,
      i64 33, i128 22774453838368691933757882222884355840, i64 77)
  ret void
}

; The callee reads the same offsets: pad at 0, pair at 16/24, y at 32.
; CHECK-LABEL: callee_spill:
; CHECK-DAG: ld.o {{rd[0-9]+}}, [{{rb[0-9]+}}, 0]
; CHECK-DAG: ld.o {{rd[0-9]+}}, [{{rb[0-9]+}}, 16]
; CHECK-DAG: ld.o {{rd[0-9]+}}, [{{rb[0-9]+}}, 24]
; CHECK-DAG: ld.o {{rd[0-9]+}}, [{{rb[0-9]+}}, 32]
; CHECK-NOT: ld.o {{rd[0-9]+}}, [{{rb[0-9]+}}, 8]
define i64 @callee_spill(
    i64 %i0, i64 %i1, i64 %i2, i64 %i3, i64 %i4, i64 %i5, i64 %i6, i64 %i7,
    i64 %i8, i64 %i9, i64 %i10, i64 %i11, i64 %i12, i64 %i13, i64 %i14,
    i64 %i15, i64 %pad, i128 %v, i64 %y) {
entry:
  %lo = trunc i128 %v to i64
  %hi128 = lshr i128 %v, 64
  %hi = trunc i128 %hi128 to i64
  %a = add i64 %pad, %y
  %b = add i64 %a, %lo
  %r = add i64 %b, %hi
  ret i64 %r
}
