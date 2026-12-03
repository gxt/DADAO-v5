@@ hmon.S — Kaiwu-Vast hmon stage (TESTCASES-091t; fault policy 092t).
@@
@@ Linked at HMON_BASE + 0x2000 (0x0fff_0000_2000; 64 KiB mode SRAM code
@@ window) and entered by `trap cfx_hmon, <boot_magic>` from the Vast power
@@ stage.  Per spec/Kaiwu: SIGNATURE at +0x1000, code +0x2000..+0xBFFF,
@@ stack +0xC000..+0xFFFF (SP = base + 0x10000).  Scratch data (the page-table
@@ template and the SYS_EXIT block) sits at +0xBE00 so it never clobbers the
@@ header/DUMP/SIGNATURE regions.
@@
@@ Vast (user ruling 2026-11-02): hmon drives cfx_pmem, installs a first-level
@@ page table with four 512 MiB superpages covering PA [0, 2 GiB) (SPF=0xFF),
@@ enables PTW, then jumps to the profile ENTRY **still as cfx_hmon** (source
@@ cfx = 3; `m16-testcases-017` 执行环境起点)：不再把 ENTRY 写到 cfx_umon 的
@@ hypv 向量再 `trap`（那样 body 的源 cfx 会是 cfx0）。cfx_hmon 的 hypv 向量
@@ 保持本固件入口，故 body 的同步异常仍由 `hmon_fault` 处理。smon 保留，本阶段
@@ 不使用。
@@
@@ Page table PTE (spec/DADAO-12):
@@   HSJU=0xC (H=1, S=1, U=J=0), PPN[55:29]=i, SPF=0xFF,
@@   flags P/SP/D/A/G/X/W/R = 0xEF
@@   i = 0..3 -> PA i*512 MiB; L1 index VA[41:29] selects entry i.
@@ PTBR = 0 (PA 0) and ptw_enable = 1.  The table template lives in hmon SRAM
@@ and is copied to PA 0 through cfx_pmem DMA (PTW is off until the copy is done).
@@
@@ --- Fault policy (TESTCASES-092t) -------------------------------------
@@ Entry split (cfx_hmon cg4 rc4 = cause id, cg4 rc5 = boot magic):
@@   cause == CFXTRAP (1<<0) && magic == 0x30001 => power hand-off, unchanged;
@@   cause == CFXTRAP && magic != 0x30001      => hmon_exit_b7 (firmware error);
@@   otherwise (synchronous machine fault in the test body) => hmon_fault:
@@     * every policy first records the fault in the profile's fault-record
@@       slot (FAULT_RECORD: +0 cause, +8 prev ip) so the test body can
@@       read the cause instead of relying on cross-cfx register reads;
@@     * HMON_FAULT_POLICY=0 (resume, bootrom_step5.bin): software writes
@@       `cg5 rc3` = prev ip + 4 and `escape cfx_hmon` returns through it
@@       (m18-spec-007 /R3: imms18 is SBZ, no +4 offset);
@@     * HMON_FAULT_POLICY=1 (exit, bootrom_step5_inst.bin): exit code =
@@       monitor segment 0xC0 | (run_mode << 4) | cause_bit_index
@@       (spec/Kaiwu) so the inst harness observes the machine fault
@@       exactly as the vector expects it (no 0xB7 mask).  The policy runs in
@@       hmon, i.e. hypv (bit5:4 = 11), hence the 0xF0 base.
@@     * An unmatched cause stays on hmon_exit_b7 (unhandled fault).

	.include "tests/shared/asm/machine-vast.inc"

	.ifndef	HMON_FAULT_POLICY
	.equ	HMON_FAULT_POLICY, 0
	.endif

	.text
	.globl	_start
_start:
	set.rb rb1, HMON_BASE + 0x10000

	@@ --- 1. trap cause / magic check (CFXTRAP = 1<<0, magic 0x30001) ---
	cfx2rd	cfx_hmon, cg4, rc4, rd6		@@ excp_cause_id（新布局 cg4 rc4）
	set.rd rd7, 0x0000000000000001
	cmp.uo	rd8, rd6, rd7
	br.nz	{rd8}?, [rb0, hmon_fault]
	cfx2rd	cfx_hmon, cg4, rc5, rd6		@@ excp_cause_info（新布局 cg4 rc5）
	set.rd rd7, 0x000000000003ffff	@@ 0x0003_ffff
	and.o	rd6, rd6, rd7
	set.rd rd7, 0x0000000000030001	@@ 0x0003_0001
	cmp.uo	rd8, rd6, rd7
	br.nz	{rd8}?, [rb0, hmon_exit_b7]

	@@ --- 2. page-table template in hmon SRAM scratch (16 PTEs reserved, 4 used) ---
	set.rb rb2, HMON_BASE + 0xbe00
	set.rb rb3, PMEM_BASE
	set.rd rd4, 0xc00000000000ffef	@@ PTE0: PPN 0
	st.o	rd4, [rb2, 0]
	st.o	rd4, [rb3, 0]
	set.rd rd4, 0xc00000002000ffef	@@ PTE1: PPN 0x2000
	st.o	rd4, [rb2, 8]
	st.o	rd4, [rb3, 8]
	set.rd rd4, 0xc00000004000ffef	@@ PTE2: PPN 0x4000
	st.o	rd4, [rb2, 16]
	st.o	rd4, [rb3, 16]
	set.rd rd4, 0xc00000006000ffef	@@ PTE3: PPN 0x6000
	st.o	rd4, [rb2, 24]
	st.o	rd4, [rb3, 24]

	@@ --- 3. cfx_pmem DMA: PMEM SRAM -> PA 0, 32 bytes, DIR=0 ---
	set.rd rd9, PMEM_BASE
	cfx2rc	cfx_pmem, cg15, rc0, rd9	@@ dma_src
	cfx2rc	cfx_pmem, cg15, rc1, rd0	@@ dma_dst = PA 0
	set.rd rd9, 0x0000000000000020	@@ dma_size = 32
	cfx2rc	cfx_pmem, cg15, rc2, rd9
	set.rd rd9, 0x0000000000000001	@@ START, DIR=0
	cfx2rc	cfx_pmem, cg15, rc3, rd9
hmon_dma_poll:
	cfx2rd	cfx_pmem, cg15, rc4, rd9	@@ dma_status
	set.rd rd10, 0x0000000000000001
	and.o	rd9, rd9, rd10
	br.nz	{rd9}?, [rb0, hmon_dma_poll]

	@@ --- 3b. ack the PMEM_DMA interrupt pending bit0 ---
	@@ The completion event sets `cfx_pmem cg16 rc17` bit0 and only the source
	@@ `cg16 rc18` W1C clears it (`DADAO-12`, ADR-0064 D3); `dma_status` W1C is a
	@@ different object.  The loader uses the DMA as a copy engine, not as an
	@@ interrupt source, so it acks; otherwise every test body starts with
	@@ `cfx_hart cg15 rc5` bit32 set (`ISS-m20-450`).
	set.rd rd9, 0x0000000000000001
	cfx2rc	cfx_pmem, cg16, rc18, rd9	@@ ack PMEM_DMA pending

	@@ --- 4. invalidate TLB, PTBR=0, ptw_enable=1 ---
	set.rd rd9, 0x0000000000000002	@@ tlb_control = invalid all
	cfx2rc	cfx_ptw, cg12, rc0, rd9
	cfx2rc	cfx_ptw, cg9, rc0, rd0		@@ PTBR PPN = 0 (PA 0)
	set.rd rd9, 0x0000000000000001
	cfx2rc	cfx_ptw, cg8, rc8, rd9		@@ ptw_enable = 1

	@@ --- 5. hand-off to the test image: still cfx_hmon (source cfx = 3), hypv ---
	@@   `jump` 而不是 `trap cfx_umon`：power 阶段的 `trap cfx_hmon` 已把
	@@   `inner_cfx_code` 置为 3，跳转不改 cfx/ha ⇒ 测试镜像以 **cfx_hmon** 运行
	@@   （m16-testcases-017 的执行环境起点）。cfx_hmon 的 hypv 向量保持本固件
	@@   入口 ⇒ body 的同步异常仍走 `hmon_fault`（FAULT_RECORD + `escape` 回
	@@   `cg5 rc2`；返回点由 cg5 rc2 承载，imms18 = 0。
	set.rb	rb2, ENTRY
	jump	[rb2, rd0, 0]
	swym	0

@@ --- 7. synchronous machine fault in the test body (TESTCASES-092t) ---
@@   rd6 still holds the cause id read at entry.  Record it, then follow the
@@   build-selected policy.  (A fault raised inside hmon's own boot init would
@@   recurse here; boot init is expected not to fault -- it enables PTW below.)
hmon_fault:
	set.rb rb4, FAULT_RECORD
	st.o	rd6, [rb4, 0]			@@ fault-record[0] = cause
	cfx2rd	cfx_hmon, cg4, rc3, rd7		@@ cause ip（cg4 rc3）
	st.o	rd7, [rb4, 8]			@@ fault-record[1] = cause ip
	.if HMON_FAULT_POLICY == 0
	@@ resume: back to the instruction after the faulting one.  New escape
	@@ takes the return point from `cg5 rc3`; software writes cause_ip + 4.
	add.si	rd7, 4
	cfx2rc	cfx_hmon, cg5, rc3, rd7
	escape	cfx_hmon				@@ 返回点 = cg5 rc3（imms18 = 0）
	swym	0
	.else
	@@ exit: explicit cause -> spec/Kaiwu monitor code.
	@@ The policy runs in hmon (hypv, bit5:4 = 11): code = 0xF0 | index.
	.macro	HMON_FAULT_CODE cause, code
	set.rd rd7, \cause
	cmp.uo	rd8, rd6, rd7
	br.nz	{rd8}?, [rb0, 1f]
	set.rd rd9, \code
	jump	[rb0, hmon_exit_rd9]
1:
	.endm
	HMON_FAULT_CODE 0x0002, 0x00F1		@@ CFXMEM  (1<<1)
	HMON_FAULT_CODE 0x0004, 0x00F2		@@ CFXREG  (1<<2)
	HMON_FAULT_CODE 0x0080, 0x00F7		@@ CFXPERM (1<<7)
	HMON_FAULT_CODE 0x0100, 0x00F8		@@ ILLI    (1<<8)
	HMON_FAULT_CODE 0x0200, 0x00F9		@@ UNDI    (1<<9)
	HMON_FAULT_CODE 0x0400, 0x00FA		@@ RASOF   (1<<10)
	HMON_FAULT_CODE 0x0800, 0x00FB		@@ RASUF   (1<<11)
	HMON_FAULT_CODE 0x1000, 0x00FC		@@ MALIGN  (1<<12)
	HMON_FAULT_CODE 0x2000, 0x00FD		@@ IALIGN  (1<<13)
	@@ unmatched cause: firmware "unhandled fault" code
	jump	[rb0, hmon_exit_b7]
	.endif

hmon_exit_rd9:
	set.rb rb16, HMON_BASE + 0xbe40
	set.rd rd16, 0x0000000000020026
	st.o	rd16, [rb16, 0]
	st.o	rd9, [rb16, 8]
	jump	[rb0, hmon_sys_exit]

hmon_sys_exit:
	set.rd rd16, 0x0000000000000018
	trap	cfx_umon, 0x3FF00
	swym	0

hmon_exit_b7:
	@@ SYS_EXIT with the argument block in hmon SRAM.
	set.rb rb16, HMON_BASE + 0xbe40
	set.rd rd16, 0x0000000000020026
	st.o	rd16, [rb16, 0]
	set.rd rd16, 0x00000000000000b7
	st.o	rd16, [rb16, 8]
	set.rd rd16, 0x0000000000000018
	trap	cfx_umon, 0x3FF00
	swym	0
