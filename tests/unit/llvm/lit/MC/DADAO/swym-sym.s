@@ RUN: echo 'swym extsym' | %not %llvm_mc --triple=dadao-unknown-elf -filetype=obj -o /dev/null 2>&1 | %FileCheck %s --check-prefix=SYM
@@ RUN: echo '.text' > %t.fwd.s
@@ RUN: echo ' swym L' >> %t.fwd.s
@@ RUN: echo 'L:' >> %t.fwd.s
@@ RUN: echo ' swym 0' >> %t.fwd.s
@@ RUN: %not %llvm_mc --triple=dadao-unknown-elf -filetype=obj %t.fwd.s -o /dev/null 2>&1 | %FileCheck %s --check-prefix=SYM
@@ RUN: echo '.text' > %t.bwd.s
@@ RUN: echo 'L:' >> %t.bwd.s
@@ RUN: echo ' swym 0' >> %t.bwd.s
@@ RUN: echo ' swym L' >> %t.bwd.s
@@ RUN: %not %llvm_mc --triple=dadao-unknown-elf -filetype=obj %t.bwd.s -o /dev/null 2>&1 | %FileCheck %s --check-prefix=SYM

@@ `swym` symbolic operand (ISS-m20-008; SimRISC-12 §2 / contracts/opcodes.yaml
@@ `swym_oiii_imm`): the oiii format has only a plain 18-bit immediate, so there
@@ is no relocation form for a symbol -- neither an external symbol nor a
@@ forward/backward local label can be encoded.  The operand must be rejected
@@ with a diagnostic (rc != 0); the old behaviour reached the code emitter's
@@ report_fatal_error ("no PC-relative fixup kind") and aborted (rc = 134).
@@ `swym 0` / `swym 4095` (absolute immediates) are unaffected (oiii.s).
@@
@@ A crash prints "LLVM ERROR ... / PLEASE submit a bug report" and no `swym:`
@@ diagnostic, so the positive match below fails on it; the NOT lines pin the
@@ clean-diagnostic requirement.

@@ SYM: swym: symbolic operand is not supported
@@ SYM-NOT: LLVM ERROR
@@ SYM-NOT: PLEASE submit a bug report
