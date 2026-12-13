@@ power.S — DADAO-v5 step5 BootROM power stage + shared boot helpers
@@
@@ Kaiwu-Vast power stage.  The 64 KiB BootROM starts at
@@ RESET_PC (0xffff_ffff_0000 = BOOTROM_BASE); the power flat segment is image
@@ offset 0 (reset vector at 0) and is the only code the CPU runs at reset
@@ (cfx_power / cfxha 63 / hypv).  It:
@@
@@   * copies the hmon flat segment from BootROM to hmon SRAM using the
@@     build-time constants HMON_OFF / HMON_SIZE / HMON_TARGET
@@     (`--defsym`, sdd/spec/Kaiwu「BootROM 镜像的段拼接与构建期段常量」) — no
@@     image table, no ELF parsing;
@@   * programs hmon's H-mode vector/switch mode and traps into it; parks on
@@     return (poison + self loop).
@@
@@ The RTL (chipyard) test path boots the fixed step5 chain
@@ with this same source assembled once more with -defsym POWER_RTL_BODY=1.
@@ That variant additionally copies the smon flat segment (SMON_* constants)
@@ into smon SRAM and points the hmon save-and-jump return slot at the
@@ chipyard application entry (core-internal SRAM, `WumingVastAddressMap`),
@@ so the shared Tiny hmon handler hands control to the +loadmem test body.
@@ The QEMU/gem5 image keeps POWER_RTL_BODY=0.
	.include "tests/shared/asm/machine-vast.inc"

	.ifndef	POWER_RTL_BODY
	.equ	POWER_RTL_BODY, 0
	.endif

@@ The FPGA board has no simulator loader, so the power stage owns the Tiny
@@ release handshake (sdd/spec/Kaiwu「主 SRAM 布局与放核握手」): wait for the hmon
@@ mode-SRAM `VERSION == 1` and `MAILBOX == 0xDADA_0000_0000_ADAD` before
@@ copying the hmon flat segment over them.  QEMU/gem5 and the chipyard
@@ simulation image keep POWER_FPGA_RELEASE = 0 and stay byte-identical.
	.ifndef	POWER_FPGA_RELEASE
	.equ	POWER_FPGA_RELEASE, 0
	.endif

@@ Build-time segment constants (sdd/spec/Kaiwu「BootROM 镜像的段拼接与构建期段常量」).
@@ The builder injects the computed values; the defaults keep a standalone
@@ assemble/link buildable.
	.ifndef	HMON_OFF
	.equ	HMON_OFF, 0
	.endif
	.ifndef	HMON_SIZE
	.equ	HMON_SIZE, 0
	.endif
	.ifndef	HMON_TARGET
	.equ	HMON_TARGET, HMON_BASE
	.endif
	.ifndef	SMON_OFF
	.equ	SMON_OFF, 0
	.endif
	.ifndef	SMON_SIZE
	.equ	SMON_SIZE, 0
	.endif
	.ifndef	SMON_TARGET
	.equ	SMON_TARGET, SMON_BASE + 0x2000
	.endif

@@ ISS-left-011: a one-line semihosting stage marker, default off so the
@@ shipped QEMU/gem5 image AND the chipyard RTL image (assembled from this same
@@ source with POWER_RTL_BODY=1) stay byte-identical.  Only the K1 gate turns it
@@ on (`k0_boot_probe.build_firmware(power_defs=("POWER_MARK=1",))`).
	.ifndef	POWER_MARK
	.equ	POWER_MARK, 0
	.endif

	.text
	.globl	_start

_start:
	@@ power has no stack requirement, but the handoff contract sets rbsp.
	set.rb rb1, SP

	.if POWER_FPGA_RELEASE
	@@ Board release handshake: the host writes the payload at hmon `+0x2000`
	@@ first, then VERSION/MAILBOX at `+0x0000`/`+0x0100`; a satisfied poll
	@@ means the image is complete.  The hmon copy below overwrites these
	@@ words (they are dead after release).
	set.rb	rb4, HMON_BASE
	set.rd	rd20, 0x0000000000000001
	set.rd	rd25, 0xdada00000000adad
power_wait:
	ld.o	rd6, [rb4, 0x0000]
	cmp.uo	rd9, rd6, rd20
	br.nz	{rd9}?, [rb0, power_wait]
	ld.o	rd6, [rb4, 0x0100]
	cmp.uo	rd9, rd6, rd25
	br.nz	{rd9}?, [rb0, power_wait]
	.endif

	.if POWER_MARK
	@@ K1 stage marker (ISS-left-011): SYS_WRITE0 with a PA pointer into this
	@@ flat ROM segment.  Semicolons aside, nothing here depends on RAM.
	set.rb	rb16, power_mark_msg
	set.rd	rd16, 0x04		@@ SYS_WRITE0（0x3FF00 tag，rd16=服务号）
	trap	cfx_hmon, 0x3FF00
	.endif

	@@ Copy the hmon flat segment (build-time constants; 8-byte ld/st).
	set.rb rb6, BOOTROM_BASE + HMON_OFF	@@ src
	set.rb rb7, HMON_TARGET			@@ dst = hmon link base
	set.rd rd3, HMON_SIZE			@@ length (8-byte aligned)
	shr.uo rd5, rd3, 3			@@ 8-byte words
power_copy_hmon:
	ld.o	rd6, [rb6, 0]
	st.o	rd6, [rb7, 0]
	add.si	rb6, 8
	add.si	rb7, 8
	add.si	rd5, -1
	br.nz	{rd5}?, [rb0, power_copy_hmon]

	@@ cfx_hmon.hypv.excp_vector = hmon entry; switch_run_mode = hypv.
	set.rd	rd5, HMON_TARGET
	cfx2rc	cfx_hmon, cg3, rc15, rd5		@@ hypv_excp_vector
	set.rd rd6, 0x0000000000000003
	cfx2rc	cfx_hmon, cg3, rc14, rd6		@@ hypv_switch_run_mode

	.if POWER_RTL_BODY
	@@ RTL payload: copy the smon flat segment too (type 2 -> smon SRAM),
	@@ then set the hmon handler's return slot to just past the handoff trap
	@@ (sdd/spec/Kaiwu).
	set.rb	rb6, BOOTROM_BASE + SMON_OFF
	set.rb	rb7, SMON_TARGET
	set.rd	rd3, SMON_SIZE
	shr.uo	rd5, rd3, 3
power_copy_smon:
	ld.o	rd6, [rb6, 0]
	st.o	rd6, [rb7, 0]
	add.si	rb6, 8
	add.si	rb7, 8
	add.si	rd5, -1
	br.nz	{rd5}?, [rb0, power_copy_smon]

	@@ hmon's save-and-jump handler reads its return slot below; it must
	@@ point just past the handoff trap so hmon escapes back here.
	set.rb	rb7, HMON_TARGET + 0x0c00
	rb2rd	rd4, rb0, 1
	add.si	rd4, 16
	st.o	rd4, [rb7, 0x18]
	.endif

	@@ power -> hmon handoff.  The immediate is <boot_magic>; the builder
	@@ patches this instruction when --boot-magic overrides it.
	.globl	boot_magic_trap
boot_magic_trap:
	trap	cfx_hmon, 0x30001
	.if POWER_RTL_BODY
	@@ hmon escapes back to the instruction after the trap; hand the test
	@@ body (loaded by +loadmem) control.
	set.rb	rb2, 0x000000000fff00002000	@@ hmon mode-SRAM entry (base + 0x2000)
	jump	[rb2, rd0, 0]
	.endif

power_park:
	@@power never resumes.
power_spin:
	jump	[rb0, power_spin]

power_exit_code:
	@@ rd8 already holds the failure code; report it via SYS_EXIT.
	rd2rd	rd1, rd8, 1
	jump	[rb0, power_exit]

power_exit:
	@@ SYS_EXIT(rd1): argument block in RAM (power may access RAM: cfx63 self).
	set.rb rb16, HMON_BASE + 0x0d00
	set.rd rd16, 0x0000000000020026
	st.o	rd16, [rb16, 0]
	st.o	rd1, [rb16, 8]
	set.rd rd16, 0x0000000000000018
	trap	cfx_hmon, 0x3FF00
	swym	0

	.if POWER_MARK
power_mark_msg:
	.asciz	"K1 stage power\n"
	.endif
