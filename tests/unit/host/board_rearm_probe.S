@@ board_rearm_probe.S — m19-chipyard-025 offline re-arm probe (unit asset).
@@
@@ One board-form Tiny program: writes EXIT_BLOCK (spec/Kaiwu §5.5/§6.2.1),
@@ reports SYS_EXIT through the shared tohost client, and then takes the new
@@ FPGA return path (`SEMI_TOHOST_EXIT` -> reset -> power_wait).  Two builds
@@ with different `-defsym EXIT_CODE=<n>` prove that two releases on the same
@@ bitstream run two *different* payloads.
@@
@@ Build (see check_board_rearm.py):
@@   llvm-mc --triple=dadao-unknown-elf -filetype=obj \
@@       -defsym DADAO_SEMIHOST_TOHOST=1 -defsym EXIT_CODE=0x2a \
@@       tests/unit/host/board_rearm_probe.S -o probe.o
@@   ld.lld -T tests/unit/host/semihost_tohost_probe.lds probe.o -o probe.elf
@@
@@ `-defsym LEAK_CALLS=<n>` (default 0) emits n `call` instructions whose return
@@ entries are never popped before SYS_EXIT.  Each release therefore leaks n
@@ RegRAS entries: the m19-chipyard-035 chain regression uses this to prove that
@@ RACNT accumulates across rearm and that the power stub resets it on the next
@@ release (without the reset the core hits RASOF at release 64/n + 1).

	.include "tests/shared/asm/machine-tiny.inc"
	.include "tests/shared/asm/semihost_tohost.inc"

	.ifndef	LEAK_CALLS
	.equ	LEAK_CALLS, 0
	.endif

	.text
	.globl	_start
_start:
	@@ Leak return-address-stack entries: each site pushes a distinct return
	@@ address and continues at call+4 (never `ret`s), so RACNT grows by n.
	.rept	LEAK_CALLS
	call	[rb0, 4]
	.endr
	@@ EXIT_BLOCK: reason = ADP_Stopped_ApplicationExit, code = EXIT_CODE
	set.rb	rb16, EXIT_BLOCK
	set.zw	rd5, wp1, 0x0002
	or.w	rd5, wp0, 0x0026
	st.o	rd5, [rb16, 0]
	set.zw	rd5, wp0, EXIT_CODE
	st.o	rd5, [rb16, 8]

	@@ SYS_EXIT(0x18); EXIT_BLOCK is the parameter block pointer.
	set.rb	rb16, EXIT_BLOCK
	set.zw	rd16, wp0, 0x0018
	SEMI_TOHOST_EXIT
