@@ ptw_vast.S — cfx4 (PTW/TLB) board probe for Kaiwu-Vast (m22-testcases-006)
@@
@@ Purpose: drive the real `cfx_ptw` on the Genesys2 board (DDR PA behind the
@@ MIG) and prove the DADAO-12 §4.5 / §2.2 behaviour byte for byte against the
@@ simulator:
@@
@@   * TLB miss -> fill -> hit (a hit does not re-read the PTE: edit the leaf
@@     PTE through its identity-superpage VA alias and the mapped value must
@@     stay the old one);
@@   * VA -> PA translation (the L2 leaf is deliberately non-identity:
@@     VA 0x2000_0000 -> PA 0x0020_0000, then -> PA 0x0021_0000);
@@   * A/D maintenance (`clean` ORs the pending A / A+D bits back into the PTE,
@@     read back through the PTE's VA alias);
@@   * `PTWFAULT` (1<<15) for a missing L1 entry (MISSDGP) and for a read on a
@@     PTE with R=0 (NRPERM), `cause_info` = the accessed VA;
@@   * `ptw_enable = 0` => `CFXMEM` (not PTWFAULT, PTW detail untouched);
@@   * PTBR stores the **byte address** with [15:0] forced 0; PTBR = 0 walks a
@@     zero L1 entry and faults (it is not a silent pass-through).
@@
@@ Bootstrap (same as `tests/ee-vast/ddr_vast.S`, `m22-fpga-002`): the body is
@@ delivered as cfx_power/hypv with translation off, so physical memory can only
@@ be reached through the PTW.  The page tables therefore cannot be `+loadmem`ed
@@ (the board has no loadmem): build L1/L2 in the `cfx_pmem` SRAM and DMA them to
@@ PA 0x1_0000 / 0x2_0000 (PTBR holds the byte address, 64 KiB aligned), then
@@ PTBR -> invalidate -> `ptw_enable = 1`.
@@
@@ Layout:
@@   L1 PA 0x0001_0000  (64 KiB)  L1[0] = identity superpage VA [0, 512 MiB)
@@                               L1[1] -> L2 PA 0x0002_0000; L1[2] = 0 (miss)
@@   L2 PA 0x0002_0000  (64 KiB)  L2[0] -> PA 0x0020_0000 (VA 0x2000_0000)
@@                                 L2[1] -> PA 0x0022_0000, R=0 (VA 0x2001_0000)
@@   data pages seeded by the DMA before any CPU access.  L1[0] also makes the
@@   page tables reachable at VA 0x1_0000 / 0x2_0000: PTE reads/edits must use
@@   that coherent CPU path, because the PTW shares the cache port with the
@@   core (a DMA-written PTE line would be neither seen nor visible).
@@
@@ Slots (`SIGNATURE` = hmon + 0x1000, one big-endian 8-byte word each; every
@@ store recomputes its absolute address, so a fault cannot move a slot):
@@   0 poison DMA of L1 status (DONE = 2)
@@   1 poisoned L1 readback (not a stale table from a previous boot)
@@   2 poison DMA of L2 status / 3 poisoned L2 readback
@@   4 L1 page-table DMA status (DONE = 2)
@@   5 L1[1] read back through the DMA (proves this run seeded the table)
@@   6 L2 page-table DMA status
@@   7 L2[0] read back through the DMA
@@   8 seed data page A DMA status
@@   9 seed data page B DMA status
@@  10 `ptw_enable` readback after write 1 (expect 1)
@@  11 first load at VA 0x2000_0000 (miss -> fill) value (expect V1)
@@  12 leaf PTE after the read + `clean` (expect A=1, D=0)
@@  13 edited leaf PTE readback through the VA alias (the edit landed)
@@  14 load again **without** invalidate: still V1 (TLB hit, no PTE re-read)
@@  15 after `invalidate all`: V2 (new walk, new VA -> PA)
@@  16 leaf PTE after a store + `clean` (expect A=1, D=1)
@@  17 missing-page PTWFAULT `cause_id` (0x8000) / 18 `cause_info` (VA) /
@@    19 `cfx_ptw cg8 rc4` detail (MISSDGP = 0x10)
@@  20 permission PTWFAULT `cause_id` / 21 `cause_info` / 22 detail (NRPERM)
@@  23 `ptw_enable` readback after write 0 (expect 0)
@@  24 window load with `ptw_enable = 0` -> `cause_id` (CFXMEM = 2) /
@@    25 `cause_info` (VA) / 26 0 = PTW detail unchanged by that fault
@@  27 PTBR readback after writing 0x1_0003 (low 16 bits forced 0 => 0x1_0000)
@@  28 PTBR = 0 + zero L1 entry -> `cause_id` (PTWFAULT) / 29 `cause_info` (0) /
@@    30 detail (MISSDGP)
@@  31 end marker 0x00dd0003a5a50003
@@
@@ Reachable FAILs: a wrong PTE/translation value, a wrong A/D bit, a fault that
@@ does not fire (slot stays 0), a wrong cause/info/detail, a PTBR that is not
@@ masked, or a `ptw_enable = 0` access that does not raise CFXMEM.  The fault
@@ handler records cause/info/detail and escapes back to the armed resume point;
@@ an unexpected fault lands on `fatal` and overwrites slot 0, never a silent
@@ pass.
@@
@@ `--defsym TBOARD=1` (board) ends with `EXIT_BLOCK` + spin; TBOARD=0 (sim
@@ preflight) dumps the same slots through semihosting (`SYS_EXIT`), so the board
@@ record and the chipyard record are the same byte stream.
@@
@@ Registers: rd5..rd13 scratch (rd14 reserved for the fault handler), rb16/rb17
@@ pointers, rb14 = fault record base, rb15 = armed resume IP, rb2 label loader,
@@ rd0 zero.

	.include "tests/shared/asm/machine-vast.inc"
	.include "tests/shared/asm/perm_hypv.inc"
	.include "tests/shared/asm/signature.inc"

	.ifndef	TBOARD
	.equ	TBOARD, 0			@@ 0 = sim (SIG_DUMP + SYS_EXIT)
	.endif

	.equ	EXITB,        HMON_BASE + 0x0030
	.equ	SIG,          HMON_BASE + 0x1000
	.equ	SIG_N,        32

	@@ Physical layout (PTBR = byte address, low 16 bits forced 0).
	.equ	PT_L1_PA,     0x00010000
	.equ	PT_L2_PA,     0x00020000
	.equ	DATA_A_PA,    0x00200000
	.equ	DATA_B_PA,    0x00210000
	.equ	DATA_C_PA,    0x00220000
	.equ	VA_LEAF,      0x20000000	@@ L1[1] -> L2; L2[0]
	.equ	VA_PERM,      0x20010000	@@ L1[1] -> L2; L2[1] (R=0)
	.equ	VA_MISS,      0x40000000	@@ L1[2] = 0
	.equ	VA_ZERO,      0x00000000

	@@ cfx_pmem SRAM staging (8 KiB; offsets stay < 0x2000).
	.equ	STG_L1,       (PMEM_BASE + 0x0000)
	.equ	STG_L2,       (PMEM_BASE + 0x0100)
	.equ	STG_DATA,     (PMEM_BASE + 0x0200)
	.equ	STG_READ,     (PMEM_BASE + 0x0300)
	.equ	STG_POISON,   (PMEM_BASE + 0x0400)

	.equ	V1,           0x1111222233334444
	.equ	V2,           0x5555666677778888
	.equ	STORE_VAL,    0xdeadbeefcafef00d

	@@ Identity superpage: VA [0, 512 MiB) -> PA (L1[0], SPF all present).  It
	@@ also makes the page tables themselves reachable at VA 0x1_0000 /
	@@ 0x2_0000 so PTE reads/edits go through the coherent CPU path (the PTW
	@@ shares the cache port, so a DMA-written PTE would not be seen/visible).
	.equ	PTE_SUPER,    0xd00000000000ffe3

	@@ PTEs: HSJU = H|S|U (0xD), GPF/SPF = 0xFF, R/W/X = 111, G = 0.
	.equ	PTE_L1_L2,    0x0000000000020001	@@ non-leaf: PPN 2 -> PA 0x2_0000
	.equ	PTE_A,        0xd00000000020ffe1	@@ VA 0x2000_0000 -> PA 0x20_0000
	.equ	PTE_PERM,     0xd00000000022ff61	@@ VA 0x2001_0000 -> PA 0x22_0000, R=0
	.equ	PTE_B,        0xd00000000021ffe1	@@ VA 0x2000_0000 -> PA 0x21_0000
	.equ	PTE_A_RD,     0xd00000000020ffe9	@@ + A
	.equ	PTE_B_RW,     0xd00000000021ffed	@@ + A + D

	@@ VA aliases of the page tables through the identity superpage.
	.equ	VA_PT_L1,     0x00010000
	.equ	VA_PT_L2,     0x00020000

	.equ	POISON,       0xa5a5a5a5a5a5a5a5

	.equ	CTRL_START,   1
	.equ	CTRL_DIR,     2
	.equ	ST_DONE,      2
	.equ	ST_ERROR,     4
	.equ	POLL_LIMIT,   4096
	.equ	END_MARKER,   0x00dd0003a5a50003
	.equ	BAD_DMA,      0xbad00004

@@ ---------------------------------------------------------------------------
@@ macros
@@ ---------------------------------------------------------------------------
@@ Store \reg into absolute slot \n of the signature (addr recomputed).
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

.macro ACK_DMA
	set.rd	rd6, 1
	cfx2rc	cfx_pmem, cg16, rc18, rd6
.endm

@@ Wait for the transfer to report DONE or ERROR.  Polling *BUSY* is racy: it
@@ can still read 0 in the cycles between the START write and the engine
@@ leaving idle, which would let the next DMA overwrite src/dst/size while the
@@ previous transfer runs.  DONE/ERROR are sticky, so wait on them.
.macro DMA_WAIT
	set.rd	rd10, POLL_LIMIT
dw_loop\@:
	swym	255
	PMR	4, rd5
	set.rd	rd6, (ST_DONE | ST_ERROR)
	and.o	rd7, rd5, rd6
	br.nz	{rd7}?, [rb0, dw_ok\@]
	add.si	rd10, -1
	br.nz	{rd10}?, [rb0, dw_loop\@]
	set.rd	rd5, BAD_DMA
	jump	[rb0, fatal]
dw_ok\@:
.endm

@@ DMA \size bytes from CFX \src to PA \dst; status left in rd5.
.macro DMA src, dst, size
	PMW	4, (ST_DONE | ST_ERROR)
	set.rd	rd6, \src
	cfx2rc	cfx_pmem, cg15, rc0, rd6
	set.rd	rd6, \dst
	cfx2rc	cfx_pmem, cg15, rc1, rd6
	set.rd	rd6, \size
	cfx2rc	cfx_pmem, cg15, rc2, rd6
	PMW	3, CTRL_START
	DMA_WAIT
	PMR	4, rd5
	ACK_DMA
.endm

@@ DMA \size bytes from PA \src to CFX \dst (DIR = PA->CFX); status in rd5.
.macro DMA_PA src, dst, size
	PMW	4, (ST_DONE | ST_ERROR)
	set.rd	rd6, \src
	cfx2rc	cfx_pmem, cg15, rc0, rd6
	set.rd	rd6, \dst
	cfx2rc	cfx_pmem, cg15, rc1, rd6
	set.rd	rd6, \size
	cfx2rc	cfx_pmem, cg15, rc2, rd6
	PMW	3, (CTRL_START | CTRL_DIR)
	DMA_WAIT
	PMR	4, rd5
	ACK_DMA
.endm

@@ Read the 8-byte leaf PTE at VA \va (identity superpage) into \slot.  The
@@ CPU path is coherent with the PTW, unlike a DMA read of a cached PTE line.
.macro LOAD_PTE8 va, slot
	set.rb	rb16, \va
	ld.o	rd5, [rb16, 0]
	SLOT	\slot, rd5
.endm

@@ Zero 8 qwords at staging base \base.
.macro ZERO8 base
	set.rb	rb16, \base
	set.rd	rd13, 8
z_loop\@:
	st.o	rd0, [rb16, 0]
	add.si	rb16, 8
	add.si	rd13, -1
	br.nz	{rd13}?, [rb0, z_loop\@]
.endm

.macro STG_DATA_SET val
	set.rb	rb16, STG_DATA
	set.rd	rd5, \val
	st.o	rd5, [rb16, 0]
.endm

@@ Edit an 8-byte PTE through its coherent VA alias.
.macro STORE_PTE8 va, val
	set.rb	rb16, \va
	set.rd	rd5, \val
	st.o	rd5, [rb16, 0]
.endm

@@ DMA 8 bytes of PA \pa back and record the value in \slot (the seed readback
@@ proves this run's DMA landed, not a stale DDR page from a previous run).
.macro READ_PA8 pa, slot
	DMA_PA	\pa, STG_READ, 8
	set.rd	rd6, ST_DONE
	cmp.uo	rd7, rd5, rd6
	br.z	{rd7}?, [rb0, rpa_ok\@]
	set.rd	rd5, 0xbad00006
	SLOT	\slot, rd5
	jump	[rb0, finish]
rpa_ok\@:
	set.rb	rb16, STG_READ
	ld.o	rd5, [rb16, 0]
	SLOT	\slot, rd5
.endm

@@ cfx_ptw register helpers (§4.5).
.macro SET_PTBR imm
	set.rd	rd6, \imm
	cfx2rc	cfx_ptw, cg9, rc0, rd6
.endm

.macro RD_PTBR reg
	cfx2rd	cfx_ptw, cg9, rc0, \reg
.endm

.macro SET_ENABLE imm
	set.rd	rd6, \imm
	cfx2rc	cfx_ptw, cg8, rc8, rd6
.endm

.macro RD_ENABLE reg
	cfx2rd	cfx_ptw, cg8, rc8, \reg
.endm

.macro INVAL_ALL
	set.rd	rd6, 0x12		@@ cg12 rc0: invalid(10)|all(00)|ASID_ANY(bit4)
	cfx2rc	cfx_ptw, cg12, rc0, rd6
.endm

.macro CLEAN_ALL
	set.rd	rd6, 0x11		@@ cg12 rc0: clean(01)|all(00)|ASID_ANY(bit4)
	cfx2rc	cfx_ptw, cg12, rc0, rd6
.endm

@@ Clear the fault record and arm the resume IP.
.macro ARM_FAULT lab
	st.o	rd0, [rb14, 0]
	st.o	rd0, [rb14, 8]
	st.o	rd0, [rb14, 16]
	set.rb	rb15, \lab
.endm

@@ ---------------------------------------------------------------------------
@@ body
@@ ---------------------------------------------------------------------------
	.text
	.globl	_start
_start:
	@@ Body delivered as cfx_power/hypv: open cfx_pmem + cfx_ptw hypv masks.
	PERM_MON_OPEN perm_mon
	set.rb	rb14, fault_rec
	set.rb	rb15, fatal
	WCFX_LABEL cfx_hmon, cg3, rc15, cpu_fault

	@@ ---- 0. build the tables in pmem SRAM and DMA them into DDR PA ----
	ZERO8	STG_L1
	ZERO8	STG_L2
	set.rb	rb16, STG_POISON
	set.rd	rd5, POISON
	set.rd	rd13, 8
poison_loop:
	st.o	rd5, [rb16, 0]
	add.si	rb16, 8
	add.si	rd13, -1
	br.nz	{rd13}?, [rb0, poison_loop]
	set.rb	rb16, STG_L1
	set.rd	rd5, PTE_SUPER
	st.o	rd5, [rb16, 0]			@@ L1[0] identity superpage (also PT VAs)
	set.rd	rd5, PTE_L1_L2
	st.o	rd5, [rb16, 8]			@@ L1[1] -> L2 PA 0x2_0000
	set.rb	rb16, STG_L2
	set.rd	rd5, PTE_A
	st.o	rd5, [rb16, 0]			@@ L2[0] -> PA A
	set.rd	rd5, PTE_PERM
	st.o	rd5, [rb16, 8]			@@ L2[1] -> PA C, R=0

	DMA	STG_POISON, PT_L1_PA, 64
	SLOT	0, rd5
	READ_PA8 PT_L1_PA, 1			@@ poisoned, not a stale table
	DMA	STG_POISON, PT_L2_PA, 64
	SLOT	2, rd5
	READ_PA8 PT_L2_PA, 3
	DMA	STG_L1, PT_L1_PA, 64
	SLOT	4, rd5
	READ_PA8 (PT_L1_PA + 8), 5		@@ L1[1] as stored this run
	DMA	STG_L2, PT_L2_PA, 64
	SLOT	6, rd5
	READ_PA8 PT_L2_PA, 7			@@ L2[0] as stored this run
	STG_DATA_SET V1
	DMA	STG_DATA, DATA_A_PA, 8
	SLOT	8, rd5
	STG_DATA_SET V2
	DMA	STG_DATA, DATA_B_PA, 8
	SLOT	9, rd5

	@@ ---- 1. PTBR (byte address) + invalidate + enable ----
	SET_PTBR PT_L1_PA
	INVAL_ALL
	SET_ENABLE 1
	RD_ENABLE rd5
	SLOT	10, rd5

	@@ ---- 2. first access: TLB miss -> fill; VA 0x2000_0000 -> PA A ----
	set.rb	rb16, VA_LEAF
	ld.o	rd5, [rb16, 0]
	SLOT	11, rd5

	@@ ---- 3. A after a read: clean -> PTE A=1, D=0 ----
	CLEAN_ALL
	LOAD_PTE8 VA_PT_L2, 12

	@@ ---- 4. hit proof: edit the leaf PTE, do NOT invalidate ----
	STORE_PTE8 VA_PT_L2, PTE_B
	LOAD_PTE8 VA_PT_L2, 13			@@ the edit landed (still the same line)
	set.rb	rb16, VA_LEAF
	ld.o	rd5, [rb16, 0]			@@ still PA A -> V1 (hit)
	SLOT	14, rd5

	@@ ---- 5. invalidate: the edited PTE takes effect -> PA B -> V2 ----
	INVAL_ALL
	set.rb	rb16, VA_LEAF
	ld.o	rd5, [rb16, 0]
	SLOT	15, rd5

	@@ ---- 6. store -> D: clean -> PTE A=1, D=1 (edited PTE) ----
	set.rb	rb16, VA_LEAF
	set.rd	rd5, STORE_VAL
	st.o	rd5, [rb16, 0]
	CLEAN_ALL
	LOAD_PTE8 VA_PT_L2, 16

	@@ ---- 7. missing page: L1[2] = 0 -> PTWFAULT/MISSDGP ----
	ARM_FAULT r_miss
	set.rb	rb16, VA_MISS
	ld.o	rd5, [rb16, 0]
r_miss:
	ld.o	rd11, [rb14, 0]
	SLOT	17, rd11
	ld.o	rd11, [rb14, 8]
	SLOT	18, rd11
	ld.o	rd11, [rb14, 16]
	SLOT	19, rd11

	@@ ---- 8. permission: leaf R=0, load -> PTWFAULT/NRPERM ----
	ARM_FAULT r_perm
	set.rb	rb16, VA_PERM
	ld.o	rd5, [rb16, 0]
r_perm:
	ld.o	rd11, [rb14, 0]
	SLOT	20, rd11
	ld.o	rd11, [rb14, 8]
	SLOT	21, rd11
	ld.o	rd11, [rb14, 16]
	SLOT	22, rd11

	@@ ---- 9. ptw_enable = 0 -> CFXMEM, PTW detail untouched ----
	ld.o	rd13, [rb14, 16]		@@ last PTW detail (NRPERM)
	SET_ENABLE 0
	RD_ENABLE rd5
	SLOT	23, rd5
	ARM_FAULT r_off
	set.rb	rb16, VA_LEAF
	ld.o	rd5, [rb16, 0]
r_off:
	ld.o	rd11, [rb14, 0]
	SLOT	24, rd11
	ld.o	rd11, [rb14, 8]
	SLOT	25, rd11
	ld.o	rd12, [rb14, 16]
	cmp.uo	rd7, rd12, rd13
	br.nz	{rd7}?, [rb0, r_off_bad]
	SLOT	26, rd0
	jump	[rb0, r_off_done]
r_off_bad:
	set.rd	rd5, 0xbad00018
	SLOT	26, rd5
r_off_done:
	SET_ENABLE 1
	INVAL_ALL

	@@ ---- 10. PTBR low 16 bits forced 0 (byte address, no PPN shift) ----
	set.rd	rd6, 0x00010003
	cfx2rc	cfx_ptw, cg9, rc0, rd6
	RD_PTBR rd5
	SLOT	27, rd5

	@@ ---- 11. PTBR = 0 + zero L1 entry -> fault, never a pass-through ----
	@@ Zero the L1 entry at PA 0 through the coherent alias VA 0 (the identity
	@@ superpage still maps it), then switch PTBR to 0.
	STORE_PTE8 0, 0
	SET_PTBR 0
	INVAL_ALL
	ARM_FAULT r_zero
	set.rb	rb16, VA_ZERO
	ld.o	rd5, [rb16, 0]
r_zero:
	ld.o	rd11, [rb14, 0]
	SLOT	28, rd11
	ld.o	rd11, [rb14, 8]
	SLOT	29, rd11
	ld.o	rd11, [rb14, 16]
	SLOT	30, rd11

	jump	[rb0, finish]

@@ A fault outside an armed check (setup bug): overwrite slot 0, keep going.
fatal:
	ld.o	rd5, [rb14, 0]
	SLOT	0, rd5
	jump	[rb0, finish]

finish:
	set.rd	rd5, END_MARKER
	SLOT	31, rd5

	@@ Put the platform firmware's hmon entry back before the semihosting
	@@ footer (the board footer spins, so it does not matter there).
	set.rb	rb2, HMON_BASE
	rb2rd	rd6, rb2, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd6

.if	TBOARD
	set.rb	rb16, EXITB
	set.rd	rd4, 0x20026
	st.o	rd4, [rb16, 0]
	st.o	rd0, [rb16, 8]
board_halt:
	jump	[rb0, board_halt]
.else
	SIG_DUMP SIG, SIG_N
	set.rb	rb16, EXITB
	set.rd	rd4, 0x20026
	st.o	rd4, [rb16, 0]
	st.o	rd0, [rb16, 8]
	set.zw	rd16, wp0, 0x18
	trap	cfx_hmon, 0x3FF18
	swym	0
.endif

	@@ Fault handler: record cg4 rc4/rc5 + cfx_ptw cg8 rc4, then escape back
	@@ to the armed resume IP (cg5 rc3); rd14 is reserved for it.
	.balign 4
cpu_fault:
	cfx2rd	cfx_hmon, cg4, rc4, rd14
	st.o	rd14, [rb14, 0]
	cfx2rd	cfx_hmon, cg4, rc5, rd14
	st.o	rd14, [rb14, 8]
	cfx2rd	cfx_ptw, cg8, rc4, rd14
	st.o	rd14, [rb14, 16]
	rb2rd	rd14, rb15, 1
	cfx2rc	cfx_hmon, cg5, rc3, rd14
	escape	cfx_hmon
	swym	0

	@@ Mask-opening block (runs as cfx_hmon/hypv, source cfx = hmon).
	.balign 4
perm_mon:
	PERM_OPEN cfx_pmem
	PERM_OPEN cfx_ptw
	PERM_MON_CLOSE

	@@ Fault record: [cause_id, cause_info, cfx_ptw cg8 rc4 detail].
	.data
	.p2align 3
fault_rec:
	.dd.o64	0
	.dd.o64	0
	.dd.o64	0
