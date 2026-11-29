@@ RUN: %llvm_mc --triple=dadao-unknown-elf -filetype=obj %s -o %t
@@ RUN: %llvm_objdump -d --triple=dadao-unknown-elf %t | %FileCheck %s --check-prefix=OBJ
@@ RUN: echo 'fence cfx0, extsym' | %not %llvm_mc --triple=dadao-unknown-elf -filetype=obj -o /dev/null 2>&1 | %FileCheck %s --check-prefix=SYM

@@ `fence` immu18[17:12] SBZ (ISS-m20-007; ADR-0044 D1/D3; SimRISC-11;
@@ contracts/opcodes.yaml `fence_ciii_cfx` legality `immu18[17:12] == 0`).
@@   word = (0x79 << 24) | (cfxha << 18) | (hb << 12) | (pred << 6) | succ
@@ hb is the SBZ field.  The assembler already rejects a non-zero hb; a
@@ hand-crafted word is an architectural ILLI word and MUST decode as
@@ `<unknown>` (the old behaviour folded hb into the printed pred value),
@@ while hb == 0 still decodes as a normal `fence`.
@@
@@ 0x79001000: cfxha=0,  hb=1   -> ILLI
@@ 0x79FC1000: cfxha=63, hb=1   -> ILLI
@@ 0x79FFF000: cfxha=63, hb=63  -> ILLI
@@ 0x79FC0FFF: cfxha=63, hb=0, pred=succ=0x3F -> legal, immu18 = 4095
@@
@@ A symbolic immediate has no relocation form in the ciii format: it must be
@@ a clean diagnostic, not the code emitter's report_fatal_error (ISS-m20-008).

@@ SYM: fence: symbolic operand is not supported
@@ SYM-NOT: LLVM ERROR

.text
@@ OBJ: {{[0-9a-f]+:}} 79 00 10 00{{.*}}<unknown>
	.dd.t32 0x79001000
@@ OBJ: {{[0-9a-f]+:}} 79 fc 10 00{{.*}}<unknown>
	.dd.t32 0x79FC1000
@@ OBJ: {{[0-9a-f]+:}} 79 ff f0 00{{.*}}<unknown>
	.dd.t32 0x79FFF000
@@ OBJ: {{[0-9a-f]+:}} 79 fc 0f ff{{.*}}fence{{.*}}cfx_power{{.*}}4095
	.dd.t32 0x79FC0FFF
