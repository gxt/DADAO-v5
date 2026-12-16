@@ smon.S — Kaiwu-Vast K1 smon firmware (sdd/spec/Kaiwu)
@@
@@ Linked at SMON_BASE (0x0bff_0000_0000, 64 KiB) and entered by
@@ `trap cfx_smon, 0x30001` from the K1 boot hmon, which programs
@@ cfx_smon.hypv_excp_vector = this image's e_entry and
@@ cfx_smon.hypv_switch_run_mode = supv (2).  smon therefore runs in supv
@@ (cfxcode 2) and hands the kernel over in the same mode.
@@
@@ What it does (spec):
@@   1. check the trap cause / boot magic (else semihosting exit 0xB8);
@@   2. DMA-read the host-written boot info (PA 0x1_0000, 0x60 bytes) into the
@@      cfx_pmem staging page and validate it read-only; a bad field exits with
@@      its fixed code and never escapes;
@@   3. clear the 8 KiB cfx_pmem staging page, write ONE 512 MiB superpage PTE
@@      mapping VA [0x0200_0000_0000, +512 MiB) -> PA [0, 512 MiB) at L1 index
@@      VA[41:29] = 4096 (the kernel-window base segment; every other entry
@@      stays zero) and DMA the page to PA 0 in 8 KiB chunks (cfx_pmem SRAM is
@@      8 KiB, sdd/spec/Kaiwu; a 64 KiB transfer would be rejected);
@@   4. read the PTE back through the DMA, invalidate the TLB, set PTBR = 0 and
@@      ptw_enable = 1, then read both back;
@@   5. load rb16 = kernel_base (VA), rb17 = boot info VA, rb3 = 0;
@@   6. write cfx_smon's escape intent rc0-rc3 = (supv, smon,
@@      all-ones fail-safe mask, kernel_base), then `escape cfx_smon` — the
@@      only entry jump (rc2 = mask, rc3 = ip).
@@
@@ Why DMA: with `ptw_enable = 0` every access to the memory window
@@ (`addr[47:42] = 0`) is CFXMEM, so PA memory (boot info, page table target)
@@ is reachable only through the cfx_pmem DMA.  The DMA's 42-bit cfx view only
@@ covers the pmem SRAM window (the hmon/smon SRAM addresses alias it after
@@ masking), so the staging page is pmem SRAM.
@@
@@ The page table page has exactly one writer in the whole boot chain: smon.
@@ The K1 hmon and the host loader never write PA 0 (the probe re-checks that
@@ with the page-table page's non-zero entry count).
@@
@@ Boot info is read-only here: no store ever targets the boot info page, and
@@ every DMA destination lies in the page table page [PA 0, PA 0x10000), so the
@@ host-written page survives the handover (probe: tail non-zero count == 0).
@@
@@ Failure codes (task; identical in this source and
@@ sim/tools/qemu/k0_boot_probe.py):
@@   0xB8 trap cause / boot magic mismatch (step5 value, unchanged)
@@   0xC1 boot info magic or version mismatch
@@   0xC2 boot info size < 0x60
@@   0xC3 kernel_base not the fixed base VA / not 64 KiB aligned
@@   0xC4 initramfs fields out of range (size > 64 MiB, or base not fixed)
@@   0xC5 page-table DMA failed or the PTE read-back differs
@@   0xC6 PTBR / ptw_enable read-back differs
@@   0xC7 RAM geometry / page size / hart id mismatch
@@ No failure escapes into the kernel.

	.include "tdd/shared/asm/machine-vast.inc"

	.ifndef	BOOT_INFO_PA
	.equ	BOOT_INFO_PA, 0x10000
	.endif
	.ifndef	BOOT_INFO_VA
	.equ	BOOT_INFO_VA, 0x20000010000
	.endif
	.ifndef	KERNEL_BASE_VA
	.equ	KERNEL_BASE_VA, 0x20000100000
	.endif
	.ifndef	RAM_BASE_VA
	.equ	RAM_BASE_VA, 0x20000000000
	.endif
	.ifndef	RAM_SIZE
	.equ	RAM_SIZE, 0x40000000
	.endif
	.ifndef	PAGE_SHIFT
	.equ	PAGE_SHIFT, 16
	.endif
	.ifndef	PTE_INDEX
	.equ	PTE_INDEX, 4096			@@ VA[41:29] of 0x0200_0000_0000
	.endif
	.ifndef	PTE_VALUE
	.equ	PTE_VALUE, 0xC00000000000FFEF	@@ H=S=1, PPN 0, SPF=0xFF, RWX/G/A/D/SP/P
	.endif
	.ifndef	INITRAMFS_BASE_VA
	.equ	INITRAMFS_BASE_VA, 0x20004000000
	.endif
	.ifndef	INITRAMFS_MAX_SIZE
	.equ	INITRAMFS_MAX_SIZE, 0x4000000	@@ 64 MiB (user ruling 2026-12-04)
	.endif
	.ifndef	BOOTINFO_SIZE
	.equ	BOOTINFO_SIZE, 0x60
	.endif
	.ifndef	BOOTINFO_MAGIC
	.equ	BOOTINFO_MAGIC, 0x4442494E
	.endif
	.ifndef	BOOTINFO_VERSION
	.equ	BOOTINFO_VERSION, 1
	.endif
	.ifndef	HART_ID
	.equ	HART_ID, 0
	.endif

@@ ISS-left-011: default-off stage marker; check-linux-k1 assembles this
@@ source with SMON_MARK=1.
	.ifndef	SMON_MARK
	.equ	SMON_MARK, 0
	.endif

	.text
	.globl	_start

_start:
	set.rb rb1, SMON_BASE + 0x0ff0	@@ smon rbsp (SYS_EXIT block)

	.if SMON_MARK
	@@ SYS_WRITE0 with a PA pointer into smon SRAM.
	set.rb	rb16, smon_mark_msg
	set.rd	rd16, 0x04
	trap	cfx_hmon, 0x3FF00
	.endif

	@@ --- 1. trap cause / boot magic (CFXTRAP = 1<<0, magic 0x30001) ---
	cfx2rd	cfx_smon, cg4, rc4, rd6		@@ excp_cause_id（新布局 rc4）
	set.rd	rd7, 0x1
	cmp.uo	rd2, rd6, rd7
	br.nz	{rd2}?, [rb0, smon_exit_b8]
	cfx2rd	cfx_smon, cg4, rc5, rd6		@@ excp_cause_info（新布局 rc5）
	set.rd	rd7, 0x3ffff
	and.o	rd6, rd6, rd7
	set.rd	rd7, 0x30001
	cmp.uo	rd2, rd6, rd7
	br.nz	{rd2}?, [rb0, smon_exit_b8]

	@@ --- 2. DMA the boot info (PA) into the cfx_pmem staging page ---
	set.rb rb5, BOOT_INFO_PA
	rb2rd	rd9, rb5, 1
	cfx2rc	cfx_pmem, cg15, rc0, rd9	@@ dma_src = PA 0x1_0000
	set.rb rb5, PMEM_BASE
	rb2rd	rd9, rb5, 1
	cfx2rc	cfx_pmem, cg15, rc1, rd9	@@ dma_dst = pmem SRAM
	set.rd	rd9, 0x60
	cfx2rc	cfx_pmem, cg15, rc2, rd9	@@ dma_size
	call	[rb0, smon_dma_prepare]
	set.rd	rd9, 0x3			@@ START, DIR=1 (PA -> cfx)
	cfx2rc	cfx_pmem, cg15, rc3, rd9
	call	[rb0, smon_dma_wait]
	set.rb rb4, PMEM_BASE

	@@ magic / version (0xC1)
	ld.ut	rd6, [rb4, 0x00]
	set.rd	rd7, BOOTINFO_MAGIC
	cmp.uo	rd2, rd6, rd7
	br.nz	{rd2}?, [rb0, smon_exit_c1]
	ld.uw	rd6, [rb4, 0x04]
	set.rd	rd7, BOOTINFO_VERSION
	cmp.uo	rd2, rd6, rd7
	br.nz	{rd2}?, [rb0, smon_exit_c1]

	@@ size >= 0x60 (0xC2)
	ld.uw	rd6, [rb4, 0x06]
	set.rd	rd7, BOOTINFO_SIZE
	cmp.uo	rd2, rd6, rd7
	br.n	{rd2}?, [rb0, smon_exit_c2]

	@@ RAM geometry / page size / hart (0xC7)
	ld.o	rd6, [rb4, 0x08]
	set.rd	rd7, RAM_BASE_VA
	cmp.uo	rd2, rd6, rd7
	br.nz	{rd2}?, [rb0, smon_exit_c7]
	ld.o	rd6, [rb4, 0x10]
	set.rd	rd7, RAM_SIZE
	cmp.uo	rd2, rd6, rd7
	br.nz	{rd2}?, [rb0, smon_exit_c7]
	ld.ut	rd6, [rb4, 0x50]
	set.rd	rd7, PAGE_SHIFT
	cmp.uo	rd2, rd6, rd7
	br.nz	{rd2}?, [rb0, smon_exit_c7]
	ld.ut	rd6, [rb4, 0x54]
	set.rd	rd7, HART_ID
	cmp.uo	rd2, rd6, rd7
	br.nz	{rd2}?, [rb0, smon_exit_c7]

	@@ kernel_base: the fixed base VA, 64 KiB aligned (0xC3).  It is kept in
	@@ rb7 because the page clear below needs rd8-rd63 to read as zero.
	ld.o	rb7, [rb4, 0x18]
	rb2rd	rd20, rb7, 1
	set.rd	rd7, KERNEL_BASE_VA
	cmp.uo	rd2, rd20, rd7
	br.nz	{rd2}?, [rb0, smon_exit_c3]
	set.rd	rd7, 0xffff
	and.o	rd6, rd20, rd7
	br.nz	{rd6}?, [rb0, smon_exit_c3]

	@@ initramfs: size <= 64 MiB (0 = embedded rootfs only), base fixed (0xC4)
	ld.o	rd6, [rb4, 0x30]
	set.rd	rd7, INITRAMFS_MAX_SIZE
	cmp.uo	rd2, rd6, rd7
	br.p	{rd2}?, [rb0, smon_exit_c4]
	ld.o	rd6, [rb4, 0x28]
	set.rd	rd7, INITRAMFS_BASE_VA
	cmp.uo	rd2, rd6, rd7
	br.nz	{rd2}?, [rb0, smon_exit_c4]

	@@ --- 3. clear the 8 KiB cfx_pmem staging page (page table = zeros) ---
	@@ The store set is rd8-rd63, so every one of them must read as zero here
	@@ (rd6/rd7 hold the clear counter and are outside the set).  18*448 +
	@@ 16*8 = 8192 = the 8 KiB cfx_pmem SRAM (sdd/spec/Kaiwu); a 64 KiB
	@@ branch and 64 KiB DMA are illegal on this profile.
	set.rd	rd8, 0
	set.rd	rd9, 0
	set.rd	rd10, 0
	set.rd	rd11, 0
	set.rd	rd12, 0
	set.rd	rd13, 0
	set.rd	rd14, 0
	set.rd	rd15, 0
	set.rd	rd16, 0
	set.rd	rd17, 0
	set.rd	rd18, 0
	set.rd	rd19, 0
	set.rd	rd20, 0
	set.rd	rd21, 0
	set.rd	rd22, 0
	set.rd	rd23, 0
	set.rd	rd24, 0
	set.rd	rd25, 0
	set.rd	rd26, 0
	set.rd	rd27, 0
	set.rd	rd28, 0
	set.rd	rd29, 0
	set.rd	rd30, 0
	set.rd	rd31, 0
	set.rd	rd32, 0
	set.rd	rd33, 0
	set.rd	rd34, 0
	set.rd	rd35, 0
	set.rd	rd36, 0
	set.rd	rd37, 0
	set.rd	rd38, 0
	set.rd	rd39, 0
	set.rd	rd40, 0
	set.rd	rd41, 0
	set.rd	rd42, 0
	set.rd	rd43, 0
	set.rd	rd44, 0
	set.rd	rd45, 0
	set.rd	rd46, 0
	set.rd	rd47, 0
	set.rd	rd48, 0
	set.rd	rd49, 0
	set.rd	rd50, 0
	set.rd	rd51, 0
	set.rd	rd52, 0
	set.rd	rd53, 0
	set.rd	rd54, 0
	set.rd	rd55, 0
	set.rd	rd56, 0
	set.rd	rd57, 0
	set.rd	rd58, 0
	set.rd	rd59, 0
	set.rd	rd60, 0
	set.rd	rd61, 0
	set.rd	rd62, 0
	set.rd	rd63, 0
	set.rb rb3, PMEM_BASE
	set.rd	rd6, 18
smon_clear:
	stm.o	{rd8:rd63}, [rb3, rd0]
	add.si	rb3, 448
	add.si	rd6, -1
	br.nz	{rd6}?, [rb0, smon_clear]
	stm.o	{rd8:rd23}, [rb3, rd0]

	@@ --- 4. DMA the (zeroed) staging page to PA 0 in 8 KiB chunks ---
	@@ cfx_pmem SRAM is 8 KiB (sdd/spec/Kaiwu), so the 64 KiB page table page
	@@ is staged one chunk at a time; the staging page is zero, so every chunk
	@@ writes zeros and the page table stays all-zero except the PTE below.
	set.rb	rb5, PMEM_BASE
	set.zw	rb6, wp0, 0			@@ PA destination offset
	set.rd	rd12, 8				@@ 8 chunks of 8 KiB
smon_pt_chunk:
	rb2rd	rd7, rb5, 1
	cfx2rc	cfx_pmem, cg15, rc0, rd7	@@ dma_src = pmem SRAM
	rb2rd	rd9, rb6, 1
	cfx2rc	cfx_pmem, cg15, rc1, rd9	@@ dma_dst = PA offset
	set.rd	rd9, 0x2000
	cfx2rc	cfx_pmem, cg15, rc2, rd9	@@ 8 KiB
	call	[rb0, smon_dma_prepare]
	set.rd	rd9, 0x1			@@ START, DIR=0 (cfx -> PA)
	cfx2rc	cfx_pmem, cg15, rc3, rd9
	call	[rb0, smon_dma_wait]
	set.rd	rd9, 0x2000
	add.o	rb6, rb6, rd9
	add.si	rd12, -1
	br.nz	{rd12}?, [rb0, smon_pt_chunk]

	@@ --- 5. one superpage PTE at L1 index PTE_INDEX, then read it back ---
	@@ PTE bits (sdd/spec/DADAO-12): HSJU = H|S (0xC), PPN[55:29] = PA(0)>>29,
	@@ SPF = 0xFF, R=W=X=G=A=D=SP=P = 0xEF.  The staging page holds zeros, so
	@@ only the 8-byte PTE is written into PA at PTE_INDEX*8.
	set.rb rb3, PMEM_BASE
	set.rd	rd6, PTE_VALUE
	st.o	rd6, [rb3, 0]
	rb2rd	rd7, rb3, 1
	cfx2rc	cfx_pmem, cg15, rc0, rd7	@@ dma_src = pmem SRAM
	set.rd	rd9, PTE_INDEX * 8
	cfx2rc	cfx_pmem, cg15, rc1, rd9	@@ dma_dst = PA 0x8000
	set.rd	rd9, 0x8
	cfx2rc	cfx_pmem, cg15, rc2, rd9
	call	[rb0, smon_dma_prepare]
	set.rd	rd9, 0x1			@@ START, DIR=0
	cfx2rc	cfx_pmem, cg15, rc3, rd9
	call	[rb0, smon_dma_wait]

	set.rd	rd9, PTE_INDEX * 8
	cfx2rc	cfx_pmem, cg15, rc0, rd9	@@ dma_src = PA 0x8000 (PTE_INDEX*8)
	set.rb rb5, PMEM_BASE + 0x0e00
	rb2rd	rd9, rb5, 1
	cfx2rc	cfx_pmem, cg15, rc1, rd9
	set.rd	rd9, 0x8
	cfx2rc	cfx_pmem, cg15, rc2, rd9
	call	[rb0, smon_dma_prepare]
	set.rd	rd9, 0x3			@@ START, DIR=1
	cfx2rc	cfx_pmem, cg15, rc3, rd9
	call	[rb0, smon_dma_wait]
	set.rb rb4, PMEM_BASE + 0x0e00
	ld.o	rd6, [rb4, 0]
	set.rd	rd7, PTE_VALUE
	cmp.uo	rd2, rd6, rd7
	br.nz	{rd2}?, [rb0, smon_exit_c5]

	@@ --- 6. invalidate the TLB, PTBR = 0, ptw_enable = 1, read back ---
	set.rd	rd9, 0x2			@@ tlb_control = invalid all
	cfx2rc	cfx_ptw, cg12, rc0, rd9
	set.rd	rd9, 0x0
	cfx2rc	cfx_ptw, cg9, rc0, rd9		@@ PTBR PPN = 0 (PA 0)
	set.rd	rd9, 0x1
	cfx2rc	cfx_ptw, cg8, rc8, rd9		@@ ptw_enable = 1
	cfx2rd	cfx_ptw, cg9, rc0, rd6
	br.nz	{rd6}?, [rb0, smon_exit_c6]
	cfx2rd	cfx_ptw, cg8, rc8, rd7
	set.rd	rd9, 0x1
	cmp.uo	rd2, rd7, rd9
	br.nz	{rd2}?, [rb0, smon_exit_c6]

	@@ --- 6. handover registers (spec) ---
	rb2rb	rb16, rb7, 1			@@ rb16 = kernel_base (entry VA)
	set.rb rb17, BOOT_INFO_VA		@@ rb17 = boot info VA
	set.zw	rb3, wp0, 0			@@ rb3 (rbtp) = 0

	@@ --- 7. cfx_smon escape intent (DADAO-23): supv / smon / entry VA / all 1 ---
	set.rd	rd9, 0x2			@@ supv
	cfx2rc	cfx_smon, cg5, rc0, rd9		@@ escape run mode
	set.rd	rd9, 0x2			@@ cfx_smon
	cfx2rc	cfx_smon, cg5, rc1, rd9		@@ escape cfx code
	rb2rd	rd20, rb7, 1
	cfx2rc	cfx_smon, cg5, rc3, rd20	@@ escape ip = entry VA（rc3）
	set.rd	rd9, 0xFFFFFFFFFFFFFFFF
	cfx2rc	cfx_smon, cg5, rc2, rd9	@@ escape intr mask = 全 1（fail-safe, rc2）
	escape	cfx_smon			@@ the only entry jump
	swym	0
	jump	[rb0, smon_exit_b8]		@@ unreachable: escape never returns

@@ smon_dma_prepare — wait idle, W1C stale DONE/ERROR until status reads clear.
@@ `DADAO-12「cfx_pmem - physical memory management」`: DONE/ERROR are sticky,
@@ cleared only by dma_status W1C (START does not clear them; BUSY ignores W1C).
smon_dma_prepare:
	set.rd	rd2, 0x1			@@ BUSY
	set.rd	rd7, 0x6			@@ DONE | ERROR
smon_dma_prep_loop:
	cfx2rd	cfx_pmem, cg15, rc4, rd6
	and.o	rd6, rd6, rd2
	br.nz	{rd6}?, [rb0, smon_dma_prep_loop]
	cfx2rd	cfx_pmem, cg15, rc4, rd6
	and.o	rd6, rd6, rd7
	br.z	{rd6}?, [rb0, smon_dma_prep_ok]
	set.rd	rd6, 0x6
	cfx2rc	cfx_pmem, cg15, rc4, rd6	@@ W1C DONE | ERROR
	jump	[rb0, smon_dma_prep_loop]
smon_dma_prep_ok:
	ret	rd0, 0

@@ smon_dma_wait — wait for BUSY=0 and this transfer's DONE/ERROR; ERROR -> 0xC5.
smon_dma_wait:
	set.rd	rd2, 0x1			@@ BUSY
smon_dma_poll:
	cfx2rd	cfx_pmem, cg15, rc4, rd6
	and.o	rd7, rd6, rd2
	br.nz	{rd7}?, [rb0, smon_dma_poll]
	set.rd	rd7, 0x6			@@ DONE | ERROR
	and.o	rd7, rd6, rd7
	br.z	{rd7}?, [rb0, smon_dma_poll]
	set.rd	rd7, 0x4			@@ ERROR
	and.o	rd7, rd6, rd7
	br.nz	{rd7}?, [rb0, smon_exit_c5]
	set.rd	rd7, 0x2			@@ DONE
	and.o	rd7, rd6, rd7
	br.z	{rd7}?, [rb0, smon_exit_c5]
	ret	rd0, 0

smon_exit_c1:
	set.rd	rd1, 0xC1
	jump	[rb0, smon_exit]
smon_exit_c2:
	set.rd	rd1, 0xC2
	jump	[rb0, smon_exit]
smon_exit_c3:
	set.rd	rd1, 0xC3
	jump	[rb0, smon_exit]
smon_exit_c4:
	set.rd	rd1, 0xC4
	jump	[rb0, smon_exit]
smon_exit_c5:
	set.rd	rd1, 0xC5
	jump	[rb0, smon_exit]
smon_exit_c6:
	set.rd	rd1, 0xC6
	jump	[rb0, smon_exit]
smon_exit_c7:
	set.rd	rd1, 0xC7
	jump	[rb0, smon_exit]

smon_exit_b8:
	set.rd	rd1, 0xB8

smon_exit:
	@@ SYS_EXIT block in smon SRAM (semihosting reads it through the debug
	@@ identity translation, which covers the monitor SRAM).
	set.rb rb16, SMON_BASE + 0x0ff0
	set.rd	rd16, 0x20026
	st.o	rd16, [rb16, 0]
	st.o	rd1, [rb16, 8]
	set.rd	rd16, 0x18
	trap	cfx_hmon, 0x3FF00
	swym	0

	.if SMON_MARK
smon_mark_msg:
	.asciz	"K1 stage smon\n"
	.endif
