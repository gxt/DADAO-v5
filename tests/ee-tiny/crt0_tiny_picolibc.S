@@ tests_picolibc_crt0.S — stack-setup wrapper for the picolibc self-test harness
@@ (TESTCASES-042t).
@@
@@ QEMU's kaiwu-tiny "path A" (ELF over -kernel, components/qemu/patches/hw/dadao/
@@ dadao-machine.c.patch) jumps to e_entry with PC = e_entry and leaves the
@@ register file at its reset values — in particular rb1 (the stack pointer) is
@@ 0, because on the ELF path the ROM trampoline does not run.  picolibc's own
@@ crt0 (`crt0-semihost.o`, built from picocrt/shared/crt0.c) assumes the
@@ architecture start-up code has already established the stack; there is no
@@ `picocrt/machine/dadao` port, so nothing sets rb1.
@@
@@ This stub is linked with the entry symbol `_start`; picolibc's crt0.o is linked
@@ in with `--redefine-sym _start=_picolibc_start` (see the harness), so the flow
@@ is:
@@   _start (this stub): set rb1 = profile SP (0xffff_ff03_f000), plant the
@@                       single guard canary, then call picolibc `_picolibc_start`
@@   __start (picolibc): init .data/.bss, run constructors, call main, exit()
@@
@@ The canary (m19-testcases-018, plan B): one 8 B word at `__guard_canary`
@@ (STACK_BASE = 0xffff_ff03_9000; STACK_BASE-8 is the unmapped guard
@@ hole, so the address is derived as __heap_end + 4 KiB) is written here
@@ once at startup and
@@ compared once in the `_exit` override below (picolibc's `exit()` calls
@@ `_exit`).  A changed word means stack underflow or a heap overrun past
@@ `__heap_end`; the exit code then becomes GUARD_FAIL_CODE (0x7E) while the
@@ reason stays ADP_Stopped_ApplicationExit.  The 4 KiB guard hole itself is
@@ never filled (user 2026-12-04: 1024 accesses/case is unacceptable); the
@@ primary defence is sbrk failing at `__heap_end`.  Static `tests/inst`
@@ images use their own linker script and never link this stub.
@@
@@ The stub is placed in .text.start at the fixed SRAM entry 0xffff_ff00_2000
@@ (Tiny, spec/Kaiwu: crt and application are one SRAM image);
@@ picolibc __start clears BSS.
@@ Entry/exit conventions follow tests/ee-user/crt0_user.s and
@@ contract-semihosting.md (SYS_EXIT reaches the host $?).

	.include "tests/shared/asm/machine-tiny.inc"
	.include "tests/shared/asm/power_rearm.inc"

	.equ	GUARD_FAIL_CODE, 0x7e
	.equ	GUARD_SENTINEL_HI, 0xdead
	.equ	GUARD_SENTINEL_LO, 0xbeef

	.section	.text.start,"ax"
	.globl	_start
_start:
	@@ rb1 = profile SP (48-bit, near the RAM top).
	set.rb rb1, SP

	@@ Plant the guard canary once: rd5 = 0xDEADBEEF_DEADBEEF, one store.
	set.rb	rb4, __heap_end + 0x1000
	set.zw	rd5, wp3, GUARD_SENTINEL_HI
	or.w	rd5, wp2, GUARD_SENTINEL_LO
	or.w	rd5, wp1, GUARD_SENTINEL_HI
	or.w	rd5, wp0, GUARD_SENTINEL_LO
	st.o	rd5, [rb4, 0]

	@@ Hand control to picolibc's start-up (renamed _picolibc_start).
	call	[rb0, _picolibc_start]

	@@ __start is __noreturn; this guard is unreachable.
	swym	0

	@@ picolibc `exit()` -> `_exit(code)`: override the libos semihost _exit
	@@ (our object symbol wins over the libsemihost.a archive member) so the
	@@ canary can be checked at the single __EXIT point.  `code` arrives in
	@@ rd16 (first integer argument), reason stays 0x20026.
	.text
	.globl	_exit
	.type	_exit, @function
_exit:
	set.rb	rb4, __heap_end + 0x1000
	set.zw	rd5, wp3, GUARD_SENTINEL_HI
	or.w	rd5, wp2, GUARD_SENTINEL_LO
	or.w	rd5, wp1, GUARD_SENTINEL_HI
	or.w	rd5, wp0, GUARD_SENTINEL_LO
	ld.o	rd6, [rb4, 0]
	xor.o	rd6, rd6, rd5
	br.nz	{rd6}?, [rb0, .Lexit_corrupt]
	jump	[rb0, .Lexit_write]
.Lexit_corrupt:
	set.zw	rd16, wp0, GUARD_FAIL_CODE
.Lexit_write:
	set.rb	rb16, __exit_block
	set.zw	rd17, wp1, 0x0002
	or.w	rd17, wp0, 0x0026
	st.o	rd17, [rb16, 0]
	st.o	rd16, [rb16, 8]
	set.zw	rd16, wp0, 0x18
	trap	cfx_hmon, 0x3FF00
.ifdef	DADAO_SEMIHOST_TOHOST
	@@ M19 多放核（m19-chipyard-025 / spec §5.5）：FPGA 形态下 hmon 转发完
	@@ SYS_EXIT（EXIT_BLOCK/控制台已落定、宿主已应答）后 escape 回 trap+4；
	@@ 此处回放核轮询等下一例，不再永久停机。仿真（未定义 TOHOST）保持停机。
	set.rb	rb3, POWER_REARM_MAGIC
	set.rb	rb2, RESET_PC
	jump	[rb2, rd0, 0]
.else
	swym	0
.endif
	.size	_exit, . - _exit
