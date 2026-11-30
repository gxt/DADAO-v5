;
; RUN: %llc -march=dadao -O2 -filetype=asm %s -o - | %FileCheck %s
;
; LLVM-121t rework (ISS-313): a 1/2/4-byte compare-exchange must compare the
; W bytes of memory, not the whole 64-bit register.
;
; `lr.b/.w/.t` writes only the low 8/16/32 bits and keeps the rest
; (SimRISC-12 §1.1), so *both* sides of the compare have to be normalised to
; the width-width zero-extended form:
;
;   * the expected value, with `ext.uo cmp, src, 7/15/31`
;     (DADAOTargetLowering::LowerATOMIC_CMP_SWAP_WITH_SUCCESS), and
;   * the value the `lr` produced, with `ext.uo old, raw, 7/15/31` in the CAS
;     expansion (DADAOTargetLowering::EmitInstrWithCustomInserter,
;     ISS-m20-085).
;
; The very same normalised pair then feeds both the `br.ne` inside the machine
; loop and the SETCC that computes the success flag, so the two comparisons
; cannot drift apart.  Without the second one, the compare is "changed"
; whenever the `lr` destination happened to hold a large value, the CAS never
; stores, and a caller that loops on the success flag (the CmpXChg expansion of
; every `__atomic_*` RMW) spins forever.
;
;   WRONG: lr.t.an rd, [rb] ; br.ne {rd, cmp}?      (rd high bits are stale)
;   RIGHT: lr.t.an raw, [rb] ; ext.uo rd, raw, 31 ; br.ne {rd, cmp}?
;
; Every check below fails with the defective lowering: the runtime case has no
; `lr`-side `ext.uo` (it compares the raw register), and the constant cases
; materialise the compare word with the all-ones high pattern (`set.ow` /
; `andn.w`) instead of the width-width zero-extended form.
;

; i32, expected value arrives at run time: the mask must be applied explicitly.
define i32 @cas32_runtime_expected(ptr %p, i32 %c, i32 %n) {
; CHECK-LABEL: cas32_runtime_expected:
; CHECK: ext.uo [[CMP:rd[0-9]+]], rd{{[0-9]+}}, 31
; CHECK-NOT: set.ow
; CHECK-NOT: andn.w
; CHECK: lr.t.an [[RAW:rd[0-9]+]], [rb{{[0-9]+}}]
; CHECK-NEXT: ext.uo [[OLD:rd[0-9]+]], [[RAW]], 31
; CHECK-NEXT: br.ne {[[OLD]], [[CMP]]}?, [rb0,
; CHECK: sc.t.ar
; CHECK: ret
  %r = cmpxchg ptr %p, i32 %c, i32 %n monotonic monotonic
  %v = extractvalue { i32, i1 } %r, 0
  ret i32 %v
}

; i32, expected = 0x80000000 (INT_MIN): the compare word must be zero-extended
; (0x0000_0000_8000_0000), not sign-extended (0xFFFF_FFFF_8000_0000).
define i32 @cas32_top_bit(ptr %p, i32 %n) {
; CHECK-LABEL: cas32_top_bit:
; CHECK-NOT: set.ow
; CHECK: set.zw [[CMP:rd[0-9]+]], wp{{[0-9]+}}, 0x8000
; CHECK: lr.t.an [[RAW:rd[0-9]+]], [rb{{[0-9]+}}]
; CHECK-NEXT: ext.uo [[OLD:rd[0-9]+]], [[RAW]], 31
; CHECK-NEXT: br.ne {[[OLD]], [[CMP]]}?, [rb0,
; CHECK-NOT: andn.w
; CHECK: sc.t.ar
; CHECK: ret
  %r = cmpxchg ptr %p, i32 -2147483648, i32 %n monotonic monotonic
  %v = extractvalue { i32, i1 } %r, 0
  ret i32 %v
}

; i16, expected = 0x8000: same rule on the wyde window.
define i16 @cas16_top_bit(ptr %p, i16 %n) {
; CHECK-LABEL: cas16_top_bit:
; CHECK-NOT: set.ow
; CHECK: set.zw [[CMP:rd[0-9]+]], wp0, 0x8000
; CHECK: lr.w.an [[RAW:rd[0-9]+]], [rb{{[0-9]+}}]
; CHECK-NEXT: ext.uo [[OLD:rd[0-9]+]], [[RAW]], 15
; CHECK-NEXT: br.ne {[[OLD]], [[CMP]]}?, [rb0,
; CHECK: sc.w.ar
; CHECK: ret
  %r = cmpxchg ptr %p, i16 -32768, i16 %n monotonic monotonic
  %v = extractvalue { i16, i1 } %r, 0
  ret i16 %v
}

; i8, expected = 0x80: same rule on the byte window.
define i8 @cas8_top_bit(ptr %p, i8 %n) {
; CHECK-LABEL: cas8_top_bit:
; CHECK-NOT: set.ow
; CHECK: set.zw [[CMP:rd[0-9]+]], wp0, 0x80
; CHECK: lr.b.an [[RAW:rd[0-9]+]], [rb{{[0-9]+}}]
; CHECK-NEXT: ext.uo [[OLD:rd[0-9]+]], [[RAW]], 7
; CHECK-NEXT: br.ne {[[OLD]], [[CMP]]}?, [rb0,
; CHECK: sc.b.ar
; CHECK: ret
  %r = cmpxchg ptr %p, i8 -128, i8 %n monotonic monotonic
  %v = extractvalue { i8, i1 } %r, 0
  ret i8 %v
}

; The success flag is computed from the *same* normalised operand: `cmp.so`
; must compare the lr result against the very register the loop compared
; against (the zero-extended expected value).
define i1 @cas32_flag_uses_mask(ptr %p, i32 %c, i32 %n) {
; CHECK-LABEL: cas32_flag_uses_mask:
; CHECK: ext.uo [[CMP:rd[0-9]+]], rd{{[0-9]+}}, 31
; CHECK: lr.t.an [[RAW:rd[0-9]+]], [rb{{[0-9]+}}]
; CHECK-NEXT: ext.uo [[OLD:rd[0-9]+]], [[RAW]], 31
; CHECK-NEXT: br.ne {[[OLD]], [[CMP]]}?, [rb0,
; CHECK: sc.t.ar
; CHECK: cmp.so {{rd[0-9]+}}, [[OLD]], [[CMP]]
; CHECK: ret
  %r = cmpxchg ptr %p, i32 %c, i32 %n monotonic monotonic
  %s = extractvalue { i32, i1 } %r, 1
  ret i1 %s
}

; The 8-byte width is unaffected: no mask (the full register is the value).
define i64 @cas64_no_mask(ptr %p, i64 %c, i64 %n) {
; CHECK-LABEL: cas64_no_mask:
; CHECK-NOT: and.o
; CHECK: lr.o.an [[OLD:rd[0-9]+]], [rb{{[0-9]+}}]
; CHECK-NEXT: br.ne {[[OLD]], rd{{[0-9]+}}}?, [rb0,
; CHECK: sc.o.ar
; CHECK: ret
  %r = cmpxchg ptr %p, i64 %c, i64 %n monotonic monotonic
  %v = extractvalue { i64, i1 } %r, 0
  ret i64 %v
}
