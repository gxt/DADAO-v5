@@ hmon.S — Kaiwu-Vast K1 boot hmon (sdd/spec/Kaiwu)
@@
@@ Linked at HMON_BASE (0x0fff_0000_0000, 64 KiB) and entered by
@@ `trap cfx_hmon, 0x30001` from the reused step5 power stage.
@@
@@ K1 differs from the step5 hmon on purpose:
@@   * it does NOT build a page table and does NOT write PA 0 — the first page
@@     table belongs to smon alone (`PTBR = 0` is smon's write);
@@   * it does NOT touch the boot info page — the host loader writes it and
@@     power/hmon/smon only read it (sdd/spec/Kaiwu);
@@   * it copies the smon flat segment from BootROM to smon SRAM using the
@@     build-time constants (SMON_OFF / SMON_SIZE / SMON_TARGET, injected by
@@     `build_step5_bootrom.py` with --defsym), programs cfx_smon's hypv
@@     vector/switch mode and opens exactly the supv permissions smon needs,
@@     then traps into smon.  No image table / ELF parsing.
@@
@@ Failure codes: trap cause / boot magic mismatch 0xB8.  Every failure is a
@@ semihosting SYS_EXIT (block in hmon SRAM) and never traps into smon: a
@@ half-initialised chain must not hand over.
@@
@@ Test-only negative variants (`--defsym SMON_NEG_CASE=1|2`) DMA-patch one
@@ boot info field right before the smon trap so the probe can prove smon's
@@ read-only validation rejects a bad boot info.  The production image is
@@ assembled with SMON_NEG_CASE=0: the block expands to nothing.

	.include "tdd/shared/asm/machine-vast.inc"

@@ Build-time segment constants (sdd/spec/Kaiwu §6.1); the builder injects the
@@ computed values, the defaults keep a standalone build buildable.
	.ifndef	SMON_OFF
	.equ	SMON_OFF, 0
	.endif
	.ifndef	SMON_SIZE
	.equ	SMON_SIZE, 0
	.endif
	.ifndef	SMON_TARGET
	.equ	SMON_TARGET, SMON_BASE + 0x2000
	.endif

	.ifndef	SMON_NEG_CASE
	.equ	SMON_NEG_CASE, 0
	.endif
	.ifndef	HMON_STALE_DMA
	.equ	HMON_STALE_DMA, 0
	.endif
	.ifndef	BOOT_INFO_PA
	.equ	BOOT_INFO_PA, 0x10000
	.endif

@@ ISS-left-011: default-off stage marker; the K1 gate assembles this source
@@ with HMON_MARK=1 (see sim/tools/qemu/k0_boot_probe.build_firmware).
	.ifndef	HMON_MARK
	.equ	HMON_MARK, 0
	.endif

	.text
	.globl	_start

_start:
	set.rb rb1, SP

	.if HMON_MARK
	@@ SYS_WRITE0 with a PA pointer into hmon SRAM (the debug identity
	@@ translation covers the monitor windows).
	set.rb	rb16, hmon_mark_msg
	set.rd	rd16, 0x04
	trap	cfx_hmon, 0x3FF00
	.endif

	@@ --- 1. trap cause / boot magic (CFXTRAP = 1<<0, magic 0x30001) ---
	cfx2rd	cfx_hmon, cg4, rc4, rd6		@@ excp_cause_id（新布局 rc4）
	set.rd rd7, 0x0000000000000001
	cmp.uo	rd8, rd6, rd7
	br.nz	{rd8}?, [rb0, hmon_dispatch]
	cfx2rd	cfx_hmon, cg4, rc5, rd6		@@ excp_cause_info（新布局 rc5）
	set.rd rd7, 0x000000000003ffff
	and.o	rd6, rd6, rd7
	set.rd rd7, 0x0000000000030001	@@ 0x0003_0001
	cmp.uo	rd8, rd6, rd7
	br.nz	{rd8}?, [rb0, hmon_dispatch]

	@@ A legacy board payload at hmon + 0x2000 (loaded before the release
	@@ handshake) selects the cfx save-and-jump environment; the Linux chain
	@@ leaves that window zero and continues to smon below.
	set.rb	rb4, HMON_BASE + 0x2000
	ld.o	rd6, [rb4, 0]
	br.nz	{rd6}?, [rb0, hmon_legacy_entry]

	@@ --- 2. copy the smon flat segment (build-time constants; 8-byte ld/st) ---
	set.rb rb6, RESET_PC + SMON_OFF
	set.rb rb7, SMON_TARGET
	set.rd rd3, SMON_SIZE
	shr.uo rd5, rd3, 3
hmon_copy_smon:
	ld.o	rd6, [rb6, 0]
	st.o	rd6, [rb7, 0]
	add.si	rb6, 8
	add.si	rb7, 8
	add.si	rd5, -1
	br.nz	{rd5}?, [rb0, hmon_copy_smon]

	@@ --- 3. cfx_smon: hypv vector = smon entry, switch mode = supv (2) ---
	set.rd rd5, SMON_TARGET
	cfx2rc	cfx_smon, cg3, rc15, rd5		@@ hypv_excp_vector（原 rc10）
	set.rd rd6, 0x0000000000000002
	cfx2rc	cfx_smon, cg3, rc14, rd6		@@ hypv_switch_run_mode（原 rc8）

	@@ --- 5. hand every cfx's supv permissions to smon (hmon itself excluded) ---
	@@ Rule: hmon hands *every* cfx
	@@ over to smon, except hmon itself.  smon runs in supv with cfxcode 2,
	@@ so for a target cfx C != cfx_hmon the firmware opens all four
	@@ synchronous source masks of C's supv row (DADAO-12):
	@@   C supv cfxtrap/cfxmem/cfxreg/cfxexe (cg2 rc0..rc3) bit2 = 0
	@@     (source cfx 2 = smon may trap / ld-st / cfx2rd-cfx2rc / fetch
	@@      into C)
	@@   C hypv_cg_reg_deleg (cg3 rc12) = 0x8  (every cg row except the hypv
	@@     row cg3, whose bit3 is hardware-fixed 1; DADAO-13)
	@@ cfx_hmon is deliberately absent from the open list: the kernel may
	@@ neither enter nor read/write the hypervisor monitor, so its masks keep
	@@ the reset value (~0x8, i.e. bit2 still set = source smon denied).
	@@ hmon runs in hypv, so its own writes use the hypv rows (bit3 = 0).
	@@
	@@ The cleared source bits are {2, 15}: the kernel starts as cfx_smon (2),
	@@ and async entries deliver to cfx_hart (15); escape restores run mode/cfx/ip
	@@ from `cg5 rc0`-`rc3` (DADAO-12), so the kernel that runs inside the
	@@ async handler is still cfx_hart when it issues cfx-register accesses.
	@@ Both are the same kernel asking (tdd/tools/arch/min_rom_probe_integ051t.py
	@@ records the same convention), so both source bits are opened.
	.macro	OPEN_SUPV_REGS cfx
	cfx2rd	\cfx, cg2, rc0, rd20		@@ supv cfxtrap
	cfx2rd	\cfx, cg2, rc1, rd21		@@ supv cfxmem
	cfx2rd	\cfx, cg2, rc2, rd22		@@ supv cfxreg
	cfx2rd	\cfx, cg2, rc3, rd23		@@ supv cfxexe
	set.rd rd24, 0xffffffffffff7ffb	@@ ~((1 << 2) | (1 << 15))
	and.o	rd20, rd20, rd24
	and.o	rd21, rd21, rd24
	and.o	rd22, rd22, rd24
	and.o	rd23, rd23, rd24
	cfx2rc	\cfx, cg2, rc0, rd20
	cfx2rc	\cfx, cg2, rc1, rd21
	cfx2rc	\cfx, cg2, rc2, rd22
	cfx2rc	\cfx, cg2, rc3, rd23
	set.rd rd24, 0x0000000000000008
	cfx2rc	\cfx, cg3, rc12, rd24
	.endm

	@@ The three cfx the boot chain itself needs stay open unconditionally:
	@@ smon stages the page table through cfx_pmem (its SRAM is the staging
	@@ area, i.e. the cfxmem axis covers it), programs cfx_ptw and reads its
	@@ own cfx_smon exception frame -- all *before* the kernel exists, so a
	@@ negative variant that closed them would stop the chain at smon.
	OPEN_SUPV_REGS cfx_pmem
	OPEN_SUPV_REGS cfx_ptw
	OPEN_SUPV_REGS cfx_smon

	@@ Every other cfx is opened for smon by the same macro.  OPEN_SUPV_ALL=0
	@@ assembles the permission-negative variant the K0/K1/K2/K3 gates use to
	@@ prove these permissions really come from the firmware (not from a
	@@ hardware default): with it the kernel's first cfx2rd cfx_umon is
	@@ CFXPERM, and the boot chain still reaches the kernel.  The committed
	@@ image keeps them open.
	@@
	@@ Only cfx this machine implements are listed.  `sdd/spec/Kaiwu §「测试机 cfx
	@@ 实现范围（按 profile）」` fixes the Kaiwu-Vast set at
	@@ cfx0/2/3/4/5/15/32/33/61/62/63; cfx34–60 are reserved and cfx5 is the
	@@ cache.  cfx15 (hart) and cfx62 (time) are the K2 time sources this
	@@ machine implements (`sdd/spec/DADAO-12`/) and are opened below.  cfx33
	@@ (`cfx_blk`, SEE 0.8.5-rc / ADR-0070) is the M23 kernel block-device
	@@ face (`sdd/spec/DADAO-12 §4.12`); its supv row is opened below too.
	@@ cfx61 is the UART register face, but it is **not** opened here: the
	@@ current engine routes every cfx_uart register access through its UART
	@@ face and rejects the shared cg0–cg7 permission writes with CFXREG, so
	@@ no supv row can be configured.  Linux keeps only the UART32/33
	@@ constants (`asm/uart.h`) and does not touch cfx_uart at boot.
	@@ cfx_hmon (3) is excluded on purpose (see above), and so is the jail
	@@ monitor (cfx1): removed that monitor, so opening its row
	@@ would only hand the kernel a source that can never be entered.  A
	@@ platform that implements more must extend this list.
	.ifndef	OPEN_SUPV_ALL
	.equ	OPEN_SUPV_ALL, 1
	.endif
	.if OPEN_SUPV_ALL
	OPEN_SUPV_REGS cfx_umon
	@@ K2: the kernel reads cfx_time (freq/value) and programs
	@@ the cfx_hart timer (cmp/ctrl).  K2_TIME_PERM=0 closes exactly these two
	@@ so the K2 gate can show the same firmware-sourced permission.
	.ifndef	K2_TIME_PERM
	.equ	K2_TIME_PERM, 1
	.endif
	.if K2_TIME_PERM
	OPEN_SUPV_REGS cfx_hart
	OPEN_SUPV_REGS cfx_time
	.endif
	@@ cfx_cache (cfx5): the kernel cleans the D-cache lines behind
	@@ semihosting console/exit buffers before the host memory path reads
	@@ them (the FPGA TSI path does not snoop the CPU D-cache).
	OPEN_SUPV_REGS cfx_cache
	@@ cfx_blk (`sdd/spec/DADAO-12「cfx_blk - block device」`): hand its supv row to smon as
	@@ well where the platform implements it.  The FPGA RTL profile does not
	@@ implement cfx33 yet; touching it from hmon faults CFXREG into the hmon
	@@ vector (entry sees a non-handoff cause), so that build passes
	@@ OPEN_SUPV_BLK=0; QEMU/gem5 keep the default 1.
	.ifndef	OPEN_SUPV_BLK
	.equ	OPEN_SUPV_BLK, 1
	.endif
	.if OPEN_SUPV_BLK
	OPEN_SUPV_REGS cfx_blk
	.endif
	OPEN_SUPV_REGS cfx_power
	.endif

	@@ --- 6. test-only boot info patch (SMON_NEG_CASE 1|2) ---
	.if SMON_NEG_CASE != 0
	@@ DMA one field over the host-written boot info (PA side); PTW is still
	@@ off, so a direct store to PA memory is impossible by construction.
	@@ The staging word must live in the cfx_pmem SRAM: the DMA's 42-bit cfx
	@@ view only reaches that window (the hmon/smon SRAM addresses alias it
	@@ after masking), so staging in hmon SRAM would copy unrelated bytes.
	set.rb rb4, PMEM_BASE + 0x1000	@@ staging word in pmem SRAM
	.if SMON_NEG_CASE == 1
	set.rd rd6, 0x0000000000000020	@@ size = 0x20 (field 0x06)
	st.w	rd6, [rb4, 0]
	set.rb rb5, BOOT_INFO_PA + 0x06
	set.rd rd11, 0x0000000000000002	@@ 2 bytes
	.elseif SMON_NEG_CASE == 2
	set.rd rd6, 0x0000020000100001	@@ kernel_base VA | 1
	st.o	rd6, [rb4, 0]
	set.rb rb5, BOOT_INFO_PA + 0x18
	set.rd rd11, 0x0000000000000008	@@ 8 bytes
	.else
	@@ hart_id = 5 (field 0x54): zero is the *valid* value here, so this case
	@@ also proves the injected bytes really reach the boot info page (a
	@@ zero-filling or mis-addressed DMA would leave smon happy).
	set.rd rd6, 0x0000000000000005
	st.t	rd6, [rb4, 0]
	set.rb rb5, BOOT_INFO_PA + 0x54
	set.rd rd11, 0x0000000000000004	@@ 4 bytes
	.endif
	rb2rd	rd10, rb5, 1			@@ dma_dst = boot info field PA
	set.rd rd9, PMEM_BASE + 0x1000
	cfx2rc	cfx_pmem, cg15, rc0, rd9	@@ dma_src (pmem staging word)
	cfx2rc	cfx_pmem, cg15, rc1, rd10	@@ dma_dst
	cfx2rc	cfx_pmem, cg15, rc2, rd11	@@ dma_size
	@@ `DADAO-12「cfx_pmem - physical memory management」`: wait idle and
	@@ W1C DONE/ERROR before START; they are sticky and START preserves them.
hmon_neg_clear:
	cfx2rd	cfx_pmem, cg15, rc4, rd9
	set.rd rd7, 0x0000000000000001
	and.o	rd8, rd9, rd7
	br.nz	{rd8}?, [rb0, hmon_neg_clear]
	set.rd rd7, 0x0000000000000006	@@ DONE | ERROR
	and.o	rd8, rd9, rd7
	br.z	{rd8}?, [rb0, hmon_neg_clear_ok]
	cfx2rc	cfx_pmem, cg15, rc4, rd7	@@ W1C DONE | ERROR
	jump	[rb0, hmon_neg_clear]
hmon_neg_clear_ok:
	set.rd rd9, 0x0000000000000001	@@ START, DIR=0
	cfx2rc	cfx_pmem, cg15, rc3, rd9
hmon_neg_poll:
	cfx2rd	cfx_pmem, cg15, rc4, rd9
	set.rd rd7, 0x0000000000000001	@@ BUSY
	and.o	rd8, rd9, rd7
	br.nz	{rd8}?, [rb0, hmon_neg_poll]
	set.rd rd7, 0x0000000000000006	@@ DONE | ERROR
	and.o	rd8, rd9, rd7
	br.z	{rd8}?, [rb0, hmon_neg_poll]
	set.rd rd7, 0x0000000000000004	@@ ERROR
	and.o	rd8, rd9, rd7
	br.nz	{rd8}?, [rb0, hmon_exit_b8]
	set.rd rd7, 0x0000000000000002	@@ DONE
	and.o	rd8, rd9, rd7
	br.z	{rd8}?, [rb0, hmon_exit_b8]
	.endif

	@@ --- 6b. test-only stale dma_status (HMON_STALE_DMA=1) ---
	.if HMON_STALE_DMA != 0
	@@ Rejected START (size 0) leaves dma_status.ERROR + ERR_CODE sticky and
	@@ BUSY=0; smon must clear it before its own START.
	set.rd	rd7, 0
	cfx2rc	cfx_pmem, cg15, rc2, rd7	@@ dma_size = 0
	set.rd	rd7, 0x1
	cfx2rc	cfx_pmem, cg15, rc3, rd7	@@ START -> ERROR sticky
	.endif

	@@ --- 7. hand over to smon (runs in supv, cfxcode 2) ---
	trap	cfx_smon, 0x30001
	swym	0
	jump	[rb0, hmon_exit_b8]	@@ smon must not return; park loudly

hmon_dispatch:
	set.rb	rb4, HMON_BASE + 0x2000
	ld.o	rd6, [rb4, 0]
	br.nz	{rd6}?, [rb0, hmon_legacy_fault]
	jump	[rb0, hmon_exit_b8]

hmon_legacy_entry:
	@@ Deliver the payload as cfx_power/hypv, matching the old power stage:
	@@ escape cfx_hmon restores run mode/cfx from cg5 and takes the target IP
	@@ from cg5 rc3.  The payload then sees cfx_power (63) as its current cfx
	@@ and the legacy hmon save-and-jump body below catches its faults.
	set.rb	rb1, 0xffffff03f000
	set.rd	rd5, 0x0000000000000003
	cfx2rc	cfx_hmon, cg5, rc0, rd5
	set.rd	rd5, 0x000000000000003f
	cfx2rc	cfx_hmon, cg5, rc1, rd5
	set.rb	rb2, HMON_BASE + 0x2000
	rb2rd	rd5, rb2, 1
	cfx2rc	cfx_hmon, cg5, rc3, rd5
	escape	cfx_hmon
	swym	0

hmon_exit_rd8:
	rd2rd	rd9, rd8, 1
	jump	[rb0, hmon_exit]

hmon_exit_b8:
	set.rd rd9, 0x00000000000000b8

hmon_exit:
	@@ SYS_EXIT block in hmon SRAM (semihosting reads it through the debug
	@@ identity translation, which covers the monitor SRAM).
	set.rb rb16, HMON_BASE + 0x0d00
	set.rd rd16, 0x0000000000020026
	st.o	rd16, [rb16, 0]
	st.o	rd9, [rb16, 8]
	set.rd rd16, 0x0000000000000018
	trap	cfx_hmon, 0x3FF00
	swym	0

	.if HMON_MARK
hmon_mark_msg:
	.asciz	"K1 stage hmon\n"
	.endif

	@@ Legacy cfx-hmon save-and-jump frame (`firmware/tiny/cfx_hmon_tiny.S`
	@@ semantics) for board payloads at hmon + 0x2000.  It is placed at
	@@ hmon + 0x500 so the rb0-relative store of the original rb63 reaches the
	@@ data page at +0xC28 with a signed 12-bit immediate.
	.section .legacy, "ax"
	.globl	hmon_legacy_fault
hmon_legacy_fault:
	st.o	rb63, [rb0, 0x728]		@@ hmon data +0x28
	set.rb	rb63, HMON_BASE + 0x0c00
	st.o	rd63, [rb63, 0x20]
	st.o	rd8, [rb63, 0x70]
	cfx2rd	cfx_hmon, cg4, rc4, rd63
	st.o	rd63, [rb63, 0x00]
	cfx2rd	cfx_hmon, cg4, rc3, rd63
	st.o	rd63, [rb63, 0x08]
	cfx2rd	cfx_hmon, cg4, rc5, rd63
	st.o	rd63, [rb63, 0x10]
	cfx2rd	cfx_hmon, cg15, rc2, rd63
	st.o	rd63, [rb63, 0x30]
	ld.o	rd8, [rb63, 0x70]
	ld.o	rd63, [rb63, 0x18]
	cfx2rc	cfx_hmon, cg5, rc3, rd63
	ld.o	rd63, [rb63, 0x20]
	ld.o	rb63, [rb63, 0x28]
	escape	cfx_hmon
	swym	0
