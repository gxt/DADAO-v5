@@ vast_smoke_app.S — minimal Kaiwu-Vast FPGA platform smoke payload (m22-fpga-001).
@@
@@ Purpose: prove the *platform* (TSI load -> release -> result readback), not
@@ any cfx semantics.  The flat image is loaded at hmon `base + 0x2000`
@@ (`spec/Kaiwu` Vast 64 KiB mode-SRAM ENTRY) and runs in hypv.
@@
@@ It writes:
@@   * SIGNATURE (hmon + 0x1000): 16 bytes, two known 64-bit words;
@@   * EXIT_BLOCK (hmon + 0x0030): reason 0x20026, code 0 (the spec's result
@@     commit word; +0x30 reason, +0x38 code);
@@ then spins forever.  The host does not use semihosting/tohost on Vast: the
@@ Tiny hmon handler's tohost words live inside its own code page, so a plain
@@ spin plus host TSI reads is the FPGA platform path.  No stack is used.
@@
@@ Build (in the evidence run.sh):
@@   llvm-mc --triple=dadao-unknown-elf -filetype=obj \
@@       tests/unit/host/vast_smoke_app.S -o vast_smoke_app.o
@@   ld.lld -z max-page-size=0x1000 -T firmware/vast/hmon_vast.lds \
@@       vast_smoke_app.o -o vast_smoke_app.elf
@@   llvm-objcopy -O binary vast_smoke_app.elf vast_smoke_app.bin

	.include "tests/shared/asm/machine-vast.inc"

	.text
	.globl	_start
_start:
	@@ SIGNATURE = { 0xDADA_0000_V5A5_0001, 0x0000_0000_0000_0002 }
	@@ (two independent words; the second catches a half-written first word).
	set.rb	rb16, HMON_BASE + 0x1000
	set.rd	rd5, 0xdada0000a5a50001
	st.o	rd5, [rb16, 0]
	set.rd	rd5, 0x0000000000000002
	st.o	rd5, [rb16, 8]

	@@ EXIT_BLOCK: reason = ADP_Stopped_ApplicationExit, code = 0.
	set.rb	rb16, HMON_BASE + 0x0030
	set.rd	rd5, 0x0000000000020026
	st.o	rd5, [rb16, 0]
	st.o	rd0, [rb16, 8]

	@@ Stay resident so the host can read the result over TSI.  A halted core
	@@ is not required: EXIT_BLOCK's non-zero reason is the commit.
spin:
	jump	[rb0, spin]
