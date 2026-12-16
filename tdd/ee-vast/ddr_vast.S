@@ ddr_vast.S — Kaiwu-Vast FPGA DDR3/MIG self-check
@@
@@ Purpose: prove that PA `[0, 1 GiB)` on the Genesys2 board is real DDR3
@@ behind the MIG, and that `cfx_pmem`'s DMA reaches it.
@@
@@ The platform delivers the body as cfx_power/hypv with translation off; in
@@ that state a memory-window access is `CFXMEM` by specification (TLB-41: the
@@ memory window is never a pass-through), so PA RAM has to be reached through
@@ the PTW.  Bootstrap:
@@
@@   1. open `cfx_pmem`'s and `cfx_ptw`'s hypv source masks (PERM_MON_OPEN);
@@   2. build the L1 table (4 x 512 MiB superpages, VA = PA) in the pmem SRAM
@@      and **DMA it to PA 0x1_0000** — the DMA writes physical memory
@@      directly, which is the only way to seed a table without a mapping.
@@      The table sits outside every pattern window below (a table at PA 0
@@      would be overwritten by the first pattern write);
@@   3. PTBR = 0x1_0000 (`cfx_ptw_ptbr` holds the byte address, [15:0] forced
@@      to 0 ⇒ 64 KiB granularity), invalidate the TLB, `ptw_enable = 1`;
@@   4. every check below then runs with VA = PA.
@@
@@ Slots (`SIGNATURE` = hmon + 0x1000, one 8-byte big-endian word each; each
@@ store recomputes its own address so a clobbered pointer cannot move a slot):
@@
@@   0  page-table DMA to PA 0x1_0000: status (expect DONE = 2)
@@   1  VA/PA 0x0000_0000 1 KiB pattern, word mismatches (0 = pass)
@@   2  VA/PA 0x0020_0000 1 KiB pattern (the PA_T window of the Vast probes),
@@      word mismatches
@@   3  VA/PA 0x2000_0000 1 KiB pattern, word mismatches
@@   4  DMA CFX -> PA 0x2010_0000 (0x800 B) status (expect DONE = 2)
@@   5  DMA CFX -> PA target, element mismatches vs the pmem SRAM source
@@   6  DMA PA 0x2000_0000 -> CFX status (expect DONE = 2)
@@   7  DMA PA -> CFX target, element mismatches vs the PA source
@@   8  DMA CFX -> PA 0x4000_0000 (>= 1 GiB) status: ERROR|PA_FAULT = 4|64 = 68
@@   9  CPU store to VA 0x4000_0000: `excp_cause_id` (expect CFXMEM = 1<<1 = 2)
@@      (0xBAD0_0010 here means the store silently succeeded, i.e. FAIL)
@@  10  `excp_cause_info` of that fault (the address, 0x4000_0000)
@@  11  end marker 0x00DD_0002_A5A5_0002
@@
@@ Reachable FAILs: a wrong pattern word, a DMA that does not complete, a DMA
@@ to >= 1 GiB that is accepted, and a CPU store past PA RAM that does not
@@ raise CFXMEM.  The fault handler records the cause and finishes, so an
@@ unexpected fault shows up as a slot value, never as a silent pass.
@@
@@ Registers: rd5..rd12 scratch, rb16/rb17 pointers, rb30 slot pointer
@@ (recomputed per store), rb2 label loader, rd0 zero.

	.include "tdd/shared/asm/machine-vast.inc"
	.include "tdd/shared/asm/perm_hypv.inc"

	.equ	EXITB,       HMON_BASE + 0x0030
	.equ	SIG,         HMON_BASE + 0x1000
	.equ	PMEM_SRAM,   PMEM_BASE
	.equ	WORDS_1K,    128
	.equ	WORDS_2K,    256

	.equ	R0_BASE,     0x00000000
	.equ	R1_BASE,     0x00200000
	.equ	R2_BASE,     0x20000000
	.equ	R0_TAG,      0x5a5a000000000001
	.equ	R1_TAG,      0x5a5a000000000002
	.equ	R2_TAG,      0x5a5a000000000003
	.equ	STEP,        0x0001000100010001

	.equ	PT_DST,      (PMEM_SRAM + 0x0100)	@@ staging copy of the table
	.equ	PT_PA,       0x00010000			@@ table PA = PTBR value
	.equ	PTE_FLAGS,   0xc00000000000ffef
	.equ	PTE_STRIDE,  0x20000000

	@@ cfx_pmem owns an 8 KiB SRAM (`sdd/spec/Kaiwu` geometry), so every offset
	@@ below stays inside [0, 0x2000): an access at +0x2000 is CFXMEM.
	.equ	DMA_CFX_SRC, (PMEM_SRAM + 0x1000)
	.equ	DMA_CFX_DST, (PMEM_SRAM + 0x1800)
	.equ	DMA_PA_DST,  0x20100000
	.equ	DMA_CFX_TAG, 0x1122334455667788
	.equ	DMA_SIZE,    0x800
	.equ	DMA_PA_X,    0x40000000		@@ 1 GiB: first PA byte past DDR

	.equ	CTRL_START,  1
	.equ	CTRL_DIR,    2
	.equ	ST_DONE,     2
	.equ	ST_ERROR,    4
	.equ	ST_PA_FAULT, (1 << 6)
	.equ	POLL_LIMIT,  4096

	@@ cfx_cache D-side maintenance (`contract-cache` CACHE-07..CACHE-23):
	@@ ctrl = selection(bit14=D) | range([3:2]=10 PA interval) | operation([1:0]).
	.equ	CACHE_D_CLEAN_SPAN, 0x4009	@@ [1:0]=01 clean, [3:2]=10, bit14=D
	.equ	CACHE_D_INVAL_SPAN, 0x400A	@@ [1:0]=10 invalidate, [3:2]=10, bit14=D

	.equ	END_MARKER,  0x00dd0002a5a50002
	.equ	BAD_STORE_OK, 0xbad00010

@@ ---------------------------------------------------------------------------
@@ macros
@@ ---------------------------------------------------------------------------
@@ Store \reg into absolute slot \n of the signature.
.macro SLOT n, reg
	set.rb	rb30, SIG + 8 * (\n)
	st.o	\reg, [rb30, 0]
.endm

.macro WCFX_IMM ha, cg, rc, imm
	set.rd	rd6, \imm
	cfx2rc	\ha, \cg, \rc, rd6
.endm

.macro WCFX_LABEL ha, cg, rc, lab
	set.rb	rb2, \lab
	rb2rd	rd6, rb2, 1
	cfx2rc	\ha, \cg, \rc, rd6
.endm

.macro PMW rc, imm
	set.rd	rd6, \imm
	cfx2rc	cfx_pmem, cg15, rc\rc, rd6
.endm

.macro PMR rc, reg
	cfx2rd	cfx_pmem, cg15, rc\rc, \reg
.endm

@@ Acknowledge the cfx_pmem completion pending bit (not used as an interrupt
@@ here, but leaving it set would arm an async source for later code).
.macro ACK_DMA
	set.rd	rd6, 1
	cfx2rc	cfx_pmem, cg16, rc18, rd6
.endm

@@ Fill the L1 table at PT_DST (4 superpages, VA = PA).
.macro BUILD_PT
	set.rb	rb16, PT_DST
	set.rd	rd5, PTE_FLAGS
	set.rd	rd9, 4
pt_loop\@:
	st.o	rd5, [rb16, 0]
	set.rd	rd10, PTE_STRIDE
	add.uo	{rd11, rd5}, rd5, rd10
	add.si	rb16, 8
	add.si	rd9, -1
	br.nz	{rd9}?, [rb0, pt_loop\@]
.endm

@@ DMA 32 B of table from PT_DST to PT_PA (status left in rd5).
.macro DMA_PT
	PMW	4, (ST_DONE | ST_ERROR)
	set.rd	rd6, PT_DST
	cfx2rc	cfx_pmem, cg15, rc0, rd6
	set.rd	rd6, PT_PA
	cfx2rc	cfx_pmem, cg15, rc1, rd6
	set.rd	rd6, 32
	cfx2rc	cfx_pmem, cg15, rc2, rd6
	PMW	3, CTRL_START
	POLL_BUSY
	PMR	4, rd5
	ACK_DMA
.endm

@@ Write \n words at \base: word i = tag + i * STEP.
.macro WRITE_PAT base, tag, n
	set.rb	rb16, \base
	set.rd	rd5, \tag
	set.rd	rd9, STEP
	set.rd	rd10, \n
wp_loop\@:
	st.o	rd5, [rb16, 0]
	add.uo	{rd11, rd5}, rd5, rd9
	add.si	rb16, 8
	add.si	rd10, -1
	br.nz	{rd10}?, [rb0, wp_loop\@]
.endm

@@ Verify \n words at \base; the first mismatch jumps to `mismatch` with the
@@ failing address in rb16 and the value in rd6.
.macro VERIFY_PAT base, tag, n
	set.rb	rb16, \base
	set.rd	rd5, \tag
	set.rd	rd9, STEP
	set.rd	rd10, \n
vp_loop\@:
	ld.o	rd6, [rb16, 0]
	cmp.uo	rd7, rd6, rd5
	br.nz	{rd7}?, [rb0, mismatch]
	add.uo	{rd11, rd5}, rd5, rd9
	add.si	rb16, 8
	add.si	rd10, -1
	br.nz	{rd10}?, [rb0, vp_loop\@]
.endm

@@ Compare \n words at \a and \b; first mismatch jumps to `mismatch`.
.macro COMPARE_BUF a, b, n
	set.rb	rb16, \a
	set.rb	rb17, \b
	set.rd	rd10, \n
cb_loop\@:
	ld.o	rd6, [rb16, 0]
	ld.o	rd7, [rb17, 0]
	cmp.uo	rd12, rd6, rd7
	br.nz	{rd12}?, [rb0, mismatch]
	add.si	rb16, 8
	add.si	rb17, 8
	add.si	rd10, -1
	br.nz	{rd10}?, [rb0, cb_loop\@]
.endm

@@ D-side cache maintenance over the PA interval [req addr, addr + size)
@@ (`contract-cache` CACHE-03/CACHE-09/CACHE-20; the DMA does not snoop).
.macro CACHE_D addr, size, ctrl
	set.rd	rd6, \addr
	cfx2rc	cfx_cache, cg8, rc10, rd6
	set.rd	rd6, \size
	cfx2rc	cfx_cache, cg8, rc11, rd6
	set.rd	rd6, \ctrl
	cfx2rc	cfx_cache, cg8, rc9, rd6
.endm

@@ Wait for the transfer to report completion (BUSY=0 AND DONE|ERROR set).
@@ A dead MIG leaves BUSY high -> recorded and done.
.macro POLL_BUSY
	set.rd	rd10, POLL_LIMIT
pb_loop\@:
	swym	4095
	PMR	4, rd5
	set.rd	rd6, 1
	and.o	rd7, rd5, rd6
	br.nz	{rd7}?, [rb0, pb_next\@]
	set.rd	rd6, (ST_DONE | ST_ERROR)
	and.o	rd7, rd5, rd6
	br.nz	{rd7}?, [rb0, pb_ok\@]
pb_next\@:
	add.si	rd10, -1
	br.nz	{rd10}?, [rb0, pb_loop\@]
	set.rd	rd5, 0xbad00004
	SLOT	15, rd5
	jump	[rb0, finish]
pb_ok\@:
.endm

@@ ---------------------------------------------------------------------------
@@ body
@@ ---------------------------------------------------------------------------
	.text
	.globl	_start
_start:
	@@ The body runs as cfx_power/hypv, whose hypv masks block cfx_pmem and
	@@ cfx_ptw; open them the same way the other Vast probes do (hmon
	@@ registers are reachable from power by reset mask).
	PERM_MON_OPEN perm_mon
	WCFX_LABEL cfx_hmon, cg3, rc15, cpu_fault

	@@ ---- 0. seed the L1 table into DDR through the DMA, then enable PTW ----
	BUILD_PT
	DMA_PT
	SLOT	0, rd5				@@ expect DONE = 2
	WCFX_IMM cfx_ptw, cg9, rc0, PT_PA	@@ PTBR = table byte address
	WCFX_IMM cfx_ptw, cg12, rc0, 2		@@ TLB invalidate
	WCFX_IMM cfx_ptw, cg8, rc8, 1		@@ ptw_enable

	@@ ---- 1. DDR3 pattern write/read at three VA = PA bands ----
	WRITE_PAT  R0_BASE, R0_TAG, WORDS_1K
	VERIFY_PAT R0_BASE, R0_TAG, WORDS_1K
	SLOT	1, rd0

	WRITE_PAT  R1_BASE, R1_TAG, WORDS_1K
	VERIFY_PAT R1_BASE, R1_TAG, WORDS_1K
	SLOT	2, rd0

	WRITE_PAT  R2_BASE, R2_TAG, WORDS_1K
	VERIFY_PAT R2_BASE, R2_TAG, WORDS_1K
	SLOT	3, rd0

	@@ ---- 2. cfx_pmem DMA: CFX SRAM -> PA (DDR) ----
	WRITE_PAT  DMA_CFX_SRC, DMA_CFX_TAG, WORDS_2K
	PMW	4, (ST_DONE | ST_ERROR)		@@ clear sticky bits
	set.rd	rd6, DMA_CFX_SRC
	cfx2rc	cfx_pmem, cg15, rc0, rd6
	set.rd	rd6, DMA_PA_DST
	cfx2rc	cfx_pmem, cg15, rc1, rd6
	set.rd	rd6, DMA_SIZE
	cfx2rc	cfx_pmem, cg15, rc2, rd6
	PMW	3, CTRL_START
	POLL_BUSY
	PMR	4, rd5
	ACK_DMA
	SLOT	4, rd5				@@ expect DONE = 2
	@@ The DMA writes DDR directly: drop any stale D-cache lines for the
	@@ target interval before the CPU reads it back (`DADAO-12 §4.8`).
	CACHE_D	DMA_PA_DST, DMA_SIZE, CACHE_D_INVAL_SPAN
	COMPARE_BUF DMA_CFX_SRC, DMA_PA_DST, WORDS_2K
	SLOT	5, rd0

	@@ ---- 3. cfx_pmem DMA: PA (DDR) -> CFX SRAM ----
	@@ The CPU wrote R2_BASE through the D-cache: write the source interval
	@@ back to DDR before the DMA reads it (`DADAO-12 §4.8`).
	CACHE_D	R2_BASE, DMA_SIZE, CACHE_D_CLEAN_SPAN
	PMW	4, (ST_DONE | ST_ERROR)
	set.rd	rd6, R2_BASE
	cfx2rc	cfx_pmem, cg15, rc0, rd6
	set.rd	rd6, DMA_CFX_DST
	cfx2rc	cfx_pmem, cg15, rc1, rd6
	set.rd	rd6, DMA_SIZE
	cfx2rc	cfx_pmem, cg15, rc2, rd6
	PMW	3, (CTRL_START | CTRL_DIR)
	POLL_BUSY
	PMR	4, rd5
	ACK_DMA
	SLOT	6, rd5				@@ expect DONE = 2
	COMPARE_BUF R2_BASE, DMA_CFX_DST, WORDS_2K
	SLOT	7, rd0

	@@ ---- 4. cfx_pmem DMA target PA >= 1 GiB: must be rejected ----
	PMW	4, (ST_DONE | ST_ERROR)
	set.rd	rd6, DMA_CFX_SRC
	cfx2rc	cfx_pmem, cg15, rc0, rd6
	set.rd	rd6, DMA_PA_X
	cfx2rc	cfx_pmem, cg15, rc1, rd6
	set.rd	rd6, 0x40
	cfx2rc	cfx_pmem, cg15, rc2, rd6
	PMW	3, CTRL_START
	POLL_BUSY
	PMR	4, rd5
	ACK_DMA
	SLOT	8, rd5				@@ expect ERROR|PA_FAULT = 68

	@@ ---- 5. CPU store to VA >= 1 GiB: must raise CFXMEM ----
	set.rb	rb16, DMA_PA_X
	set.rd	rd5, 0xdead000000000002
	st.o	rd5, [rb16, 0]
	@@ Reaching here means the out-of-range store was accepted: FAIL marker.
	set.rd	rd5, BAD_STORE_OK
	SLOT	9, rd5
	SLOT	10, rd0
	jump	[rb0, finish]

@@ A pattern word or a DMA comparison differed: rb16 = failing address,
@@ rd6 = value read, rd7 = expected.
mismatch:
	SLOT	15, rb16
	SLOT	14, rd6
	SLOT	13, rd7
	jump	[rb0, finish]

@@ Unexpected synchronous fault: record the cause and finish (never a silent
@@ pass).  For the final out-of-range store this is slot 9/10.
cpu_fault:
	cfx2rd	cfx_hmon, cg4, rc4, rd5
	SLOT	9, rd5
	cfx2rd	cfx_hmon, cg4, rc5, rd5
	SLOT	10, rd5
	jump	[rb0, finish]

finish:
	set.rd	rd5, END_MARKER
	SLOT	11, rd5

	@@ EXIT_BLOCK: reason = ADP_Stopped_ApplicationExit, code = 0.
	set.rb	rb16, EXITB
	set.rd	rd5, 0x0000000000020026
	st.o	rd5, [rb16, 0]
	st.o	rd0, [rb16, 8]

spin:
	jump	[rb0, spin]

	@@ Runs as cfx_hmon (entered by the `trap` in PERM_MON_OPEN): open
	@@ cfx_pmem's and cfx_ptw's four hypv source masks, then escape back.
	.balign 4
perm_mon:
	PERM_OPEN cfx_pmem
	PERM_OPEN cfx_ptw
	PERM_OPEN cfx_cache
	PERM_MON_CLOSE
