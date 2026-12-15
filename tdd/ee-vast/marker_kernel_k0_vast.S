@@ marker_kernel_k0_vast.S — Kaiwu-Vast K0 board marker kernel
@@
@@ Entered by smon_k0's `escape cfx_smon` at VA kernel_base (supv, PTW on,
@@ PTBR = 0, rb16 = entry VA, rb17 = boot info VA, rb3 = 0).  It reads the
@@ first 32 bytes of boot info through the prebuilt VA mapping (magic,
@@ version/size, ram_base, ram_size, kernel_base) and writes them to PA
@@ 0x20_0000 as the marker block the host reads back over TSI:
@@
@@   +0x00  boot_info[0x00..0x08): magic | version | size
@@   +0x08  boot_info[0x08]      ram_base
@@   +0x10  boot_info[0x10]      ram_size
@@   +0x18  boot_info[0x18]      kernel_base
@@
@@ The marker block is staged in the cfx_pmem SRAM and copied to PA memory
@@ through cfx_pmem DMA: the D-cache is write-back and TSI/DMA does not snoop
@@ (`contract-see` cfx_pmem DMA consistency), so plain stores would stay
@@ dirty.  The host zeroes the marker block before release and polls its last
@@ 4 bytes (+0x1c), so a partially written block is never observed as ready.
@@ Then the kernel locks in a self-loop.  The executed code stays within one
@@ 64-byte I-cache line.  Built as a raw flat image at kernel_base (RAW path)
@@ with `probe_kernel_k0_vast.lds`.

	.include "tdd/shared/asm/machine-vast.inc"

	.ifndef	BI_VA
	.equ	BI_VA, 0x020000010000
	.endif
	.ifndef	MARKER_PA
	.equ	MARKER_PA, 0x200000
	.endif

	.text
	.globl	_start

_start:
	set.rb	rb4, BI_VA
	ldm.o	{rd8:rd11}, [rb4, rd0]
	set.rb	rb5, PMEM_BASE
	stm.o	{rd8:rd11}, [rb5, rd0]
	rb2rd	rd12, rb5, 1
	cfx2rc	cfx_pmem, cg15, rc0, rd12	@@ dma_src = pmem SRAM
	set.rd	rd12, MARKER_PA
	cfx2rc	cfx_pmem, cg15, rc1, rd12	@@ dma_dst = marker PA
	set.rd	rd12, 0x20
	cfx2rc	cfx_pmem, cg15, rc2, rd12	@@ 32 bytes
	set.rd	rd12, 0x1
	cfx2rc	cfx_pmem, cg15, rc3, rd12	@@ START, DIR=0 (cfx -> PA)
spin:
	jump	[rb0, spin]
	swym	0
