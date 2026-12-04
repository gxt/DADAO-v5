@@ tests_embench_crt0.S — minimal freestanding startup stub（Tiny embench；复制自 tests/ee-user/crt0_user.s）
@@
@@ Responsibilities (TESTCASES-091t; user ruling 2026-11-02):
@@   1. set SP = __stack_top (linker script / raw driver defines it);
@@   2. clear BSS [__bss_start, __bss_end) itself -- loaders do NOT zero it;
@@   2b. plant the single guard canary word at __guard_canary
@@      (STACK_BASE = 0xffff_ff03_9000; STACK_BASE-8 is unmapped guard):
@@      one store per case
@@      (m19-testcases-018; the 4 KiB guard hole is NOT filled -- user
@@      2026-12-04: 1024 extra accesses per case is unacceptable);
@@   3. call @main; the returned value becomes the SYS_EXIT status;
@@   4. read the canary once; a change means stack underflow or a heap
@@      overrun past __heap_end -> report GUARD_FAIL_CODE (0x7E, a guest
@@      FAIL in 0x01..0x7F; reason stays ADP_Stopped_ApplicationExit);
@@   5. report via semihosting SYS_EXIT (trap cfx_hmon, 0x3FF00; this is not a cfx
@@      service: Tiny has no cfx but semihosting is allowed).
@@
@@ The stub is placed in .text.start: Tiny links it at the fixed SRAM entry
@@ (0xffff_ff00_2000, spec/Kaiwu; `kernel_reserved = 0`), Vast at the
@@ profile entry.  The linked-ELF pipeline uses
@@ tests_freestanding_tiny.lds / kernel_vast.lds; the single-TU CodeGen pipeline
@@ supplies __stack_top/__exit_block/__bss_* as assembler symbols and loads the
@@ raw blob at the Tiny kernel base (= the entry itself now).
@@
@@ Exit block: {ADP_Stopped_ApplicationExit (0x20026), code} at __exit_block
@@ (`MAIN_SRAM_BASE + 0x0030`; code at +0x38).
@@
@@ MemRAS: this crt leaves `ra0` (MRPTR) at its reset value 0 = MemRAS disabled
@@ (`spec/SimRISC-00`; spec/Kaiwu fixes the 4 KiB MemRAS at
@@ MAIN_SRAM_BASE+0x3F000 with MRPTR = +0x40000, set only by a harness that wants
@@ it).  No C program here depends on MemRAS spill.

	.include "tests/shared/asm/machine-tiny.inc"
	.include "tests/shared/asm/power_rearm.inc"
	.include "tests/shared/asm/semihost_tohost.inc"

	.equ	GUARD_FAIL_CODE, 0x7e
	.equ	GUARD_SENTINEL_HI, 0xdead
	.equ	GUARD_SENTINEL_LO, 0xbeef

	.section	.text.start,"ax"
	.globl	_start
_start:
	@@ 1. SP = __stack_top
	set.rb	rb1, __stack_top

	@@ 2. Clear BSS byte-wise: [__bss_start, __bss_end)
	set.rb	rb2, __bss_start
	set.rb	rb3, __bss_end
bss_check:
	cmp.uo	rd4, rb2, rb3
	br.n	{rd4}?, [rb0, bss_clear]
	jump	[rb0, bss_done]
bss_clear:
	st.b	rd0, [rb2, 0]
	add.si	rb2, 1
	jump	[rb0, bss_check]

bss_done:
	@@ 2b. Plant the guard canary: one store, 8 B at __guard_canary
	@@     (STACK_BASE = 0x39000; -8 is the unmapped guard hole).
	@@     rd5 = 0xDEADBEEF_DEADBEEF (4 wyde builds).
	set.rb	rb4, __guard_canary
	set.zw	rd5, wp3, GUARD_SENTINEL_HI
	or.w	rd5, wp2, GUARD_SENTINEL_LO
	or.w	rd5, wp1, GUARD_SENTINEL_HI
	or.w	rd5, wp0, GUARD_SENTINEL_LO
	st.o	rd5, [rb4, 0]

	@@ 3. Call the program entry point; result returns in rd8 (M6).
	call	[rb0, main]

	@@ 4. Read the canary once and compare: any change means stack underflow or
	@@    a heap overrun past __heap_end.  rd8 keeps main's result unless the
	@@    canary was corrupted, in which case it becomes GUARD_FAIL_CODE.
	set.rb	rb4, __guard_canary
	set.zw	rd5, wp3, GUARD_SENTINEL_HI
	or.w	rd5, wp2, GUARD_SENTINEL_LO
	or.w	rd5, wp1, GUARD_SENTINEL_HI
	or.w	rd5, wp0, GUARD_SENTINEL_LO
	ld.o	rd6, [rb4, 0]
	xor.o	rd6, rd6, rd5
	br.nz	{rd6}?, [rb0, guard_corrupt]
	jump	[rb0, guard_check_done]
guard_corrupt:
	set.zw	rd8, wp0, GUARD_FAIL_CODE
guard_check_done:

	@@ 5. SYS_EXIT argument block at __exit_block:
	@@    block[0] = 0x20026 (ADP_Stopped_ApplicationExit).
	set.rb	rb16, __exit_block
	set.zw	rd16, wp1, 0x0002
	or.w	rd16, wp0, 0x0026
	st.o	rd16, [rb16, 0]

	@@    block[1] = @main return value (low byte = guest exit code).
	st.o	rd8, [rb16, 8]

	@@ 5. rd16 = 0x18 (SYS_EXIT)；板上（tohost 方案 A）写结果通道并等应答，
	@@    仿真默认仍走 semihosting trap（逐字节不变）。
	set.zw	rd16, wp0, 0x0018
.ifdef	DADAO_SEMIHOST_TOHOST
	SEMI_TOHOST
	@@ M19 多放核（m19-chipyard-025 / spec §5.5）：EXIT_BLOCK 与控制台已在
	@@ SYS_EXIT 请求内落定、宿主已应答（客户端返回前清 fromhost）⇒ 回放核
	@@ 轮询等待下一例，不再永久停机。经复位向量重入 power stub（表只读，
	@@ 重新校验无副作用），rb3 = POWER_REARM_MAGIC 让 power 走「撤销边沿」段。
	set.rb	rb3, POWER_REARM_MAGIC
	set.rb	rb2, RESET_PC
	jump	[rb2, rd0, 0]
.else
	trap	cfx_hmon, 0x3FF00
	swym	0
.endif
