;
; RUN: %llc -march=dadao -O2 -relocation-model=pic -filetype=asm %s -o - | %FileCheck %s --check-prefix=PIC
; RUN: %llc -march=dadao -O2 -relocation-model=static -filetype=asm %s -o - | %FileCheck %s --check-prefix=STATIC
;
; `&&label` used as a value under PIC (m23-llvm-006).
;
; contract-dynlink.md §2.3: a `-fPIC` / `-pie` / `-shared` object must not
; contain a link-time absolute address in code or data, except through the GOT
; or a dynamic relocation.  A block address has no link-time value in a PIE, and
; the dynamic relocation set has no way to patch a 16-bit instruction field
; (the dynamic types are 8-byte slots, §4.3).  The inline 3-slice
; set.zw/or.w materialization (R_DADAO_ABS48 sequence) is therefore only valid
; for a static link; under PIC the address must come from its `.got` slot,
; reached through the PC-relative hi/lo pair and turned into
; R_DADAO_RELATIVE by the linker -- exactly the path a `-fPIC` global address
; takes (ADR-0029 D4).
;
; Static (`Reloc::Static`, ET_EXEC / VA=PA): the absolute 3-slice form is a
; link-time constant and stays as before.
;
; PIC: aip.si rb[[S:[0-9]+]], .Lgot.[[G:[0-9]+]]
; PIC-NEXT: ld.o rb[[S]], [rb[[S]], %pcrel_lo(
; PIC-NOT: set.zw rb{{[0-9]+}}, wp0, .Ltmp
; PIC: .dd.o64 .Ltmp{{[0-9]+}}
;
; STATIC-NOT: .Lgot
; STATIC-DAG: set.zw rb{{[0-9]+}}, wp0, .Ltmp{{[0-9]+}}
; STATIC-DAG: or.w rb{{[0-9]+}}, wp1, .Ltmp{{[0-9]+}}
; STATIC-DAG: or.w rb{{[0-9]+}}, wp2, .Ltmp{{[0-9]+}}

@sink = global ptr null

define ptr @p(i1 %c, ptr %q) {
entry:
  br i1 %c, label %a, label %b
a:
  store ptr blockaddress(@p, %la), ptr @sink
  br label %la
b:
  store ptr blockaddress(@p, %lb), ptr @sink
  br label %lb
la:
  ret ptr blockaddress(@p, %la)
lb:
  ret ptr blockaddress(@p, %lb)
}
