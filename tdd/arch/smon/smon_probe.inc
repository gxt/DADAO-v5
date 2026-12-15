@@ smon_probe.inc — shared S-mode probe + exception handler (position-independent)
@@
@@ Included by `smon.body.S` (QEMU/gem5, placed in `.bodycode`) and
@@ `smon_rtl.S` (RTL/board, placed in `.text` after the bootstrap).  The
@@ bootstrap copies the probe to SMON_BASE+0x2000 and the handler to
@@ SMON_BASE+0x2800; the probe and handler use only relative control flow and
@@ absolute constants (no label relocations), so the copies stay valid.
@@
@@ Signature buffer = HMON_BASE+0x1000 (the board host reads the hmon window).
@@ The probe ends with `escape cfx_smon` back to the carrier's resume label; the
@@ carrier (smon.body.S / smon_rtl.S) does the TBOARD=1 EXIT_BLOCK+spin or
@@ TBOARD=0 SIG_DUMP+SYS_EXIT footer.

	.ifndef	SMON_CASE
	.equ	SMON_CASE, 1
	.endif
	.ifndef	TBOARD
	.equ	TBOARD, 0
	.endif

	.if	SMON_CASE == 1
	.equ	SMON_SLOTS, 34
	.else
	.equ	SMON_SLOTS, 11
	.endif

.macro	P_EXIT code
	set.rb	rb16, SMON_EXITB
	set.rd	rd6, 0x20026
	st.o	rd6, [rb16, 0]
	set.rd	rd6, \code
	st.o	rd6, [rb16, 8]
.if	TBOARD
__pex_spin_\@:
	jump	[rb0, __pex_spin_\@]
.else
	set.zw	rd16, wp0, 0x18
	trap	cfx_hmon, 0x3FF18
	swym	0
.endif
.endm

	.balign	8
	.globl	s_probe_start
s_probe_start:
	rb2rd	rd15, rb0, 1			@@ 槽 0：入口 IP = SMON_BASE + 0x2000
	set.rb	rb1, SMON_STACK		@@ 系统态栈顶（16 KiB stack 上界）
	SIG_BEGIN SMON_SIG, SMON_SLOTS
	SIGUPD	rd15

.if	SMON_CASE == 1
	rb2rd	rd5, rb1, 1
	SIGUPD	rd5				@@ 槽 1：stack_top
	set.rd	rd6, MAGIC_STACK
	st.o	rd6, [rb1, -8]
	ld.o	rd5, [rb1, -8]
	SIGUPD	rd5				@@ 槽 2：stack_rw
	set.rb	rb4, SMON_SCRATCH
	set.rd	rd6, MAGIC_SRAM
	st.o	rd6, [rb4, 0]
	ld.o	rd5, [rb4, 0]
	SIGUPD	rd5				@@ 槽 3：sram_rw
	@@ Install the S-mode exception vector (handler copy at SMON_HND).
	set.rd	rd6, SMON_HND
	cfx2rc	cfx_smon, cg2, rc15, rd6
	cfx2rd	cfx_smon, cg7, rc0, rd5
	SIGUPD	rd5				@@ 槽 4：cfx_id
	cfx2rd	cfx_smon, cg6, rc0, rd5
	SIGUPD	rd5				@@ 5：space0 desc
	cfx2rd	cfx_smon, cg6, rc1, rd5
	SIGUPD	rd5				@@ 6：space0 start
	cfx2rd	cfx_smon, cg6, rc2, rd5
	SIGUPD	rd5				@@ 7：space0 size
	cfx2rd	cfx_smon, cg6, rc3, rd5
	SIGUPD	rd5				@@ 8：space0 attr
	cfx2rd	cfx_smon, cg6, rc4, rd5
	SIGUPD	rd5				@@ 9：space1 desc
	cfx2rd	cfx_smon, cg6, rc60, rd5
	SIGUPD	rd5				@@ 10：space15 desc
	cfx2rd	cfx_smon, cg4, rc4, rd5
	SIGUPD	rd5				@@ 11：入口帧 cause_id（CFXTRAP）
	cfx2rd	cfx_smon, cg4, rc5, rd5
	SIGUPD	rd5				@@ 12：入口帧 cause_info（trap 指令字）
	cfx2rd	cfx_smon, cg4, rc2, rd5
	SIGUPD	rd5				@@ 13：入口帧 prev_intr_mask
	cfx2rd	cfx_smon, cg5, rc1, rd5
	SIGUPD	rd5				@@ 14：出口意图 escape_cfx_code
	cfx2rd	cfx_smon, cg5, rc2, rd5
	SIGUPD	rd5				@@ 15：出口意图 escape_intr_mask
	cfx2rd	cfx_hart, cg8, rc0, rd5
	SIGUPD	rd5				@@ 16：current run mode（supv）
	cfx2rd	cfx_smon, cg0, rc14, rd5
	SIGUPD	rd5				@@ 17：user switch_run_mode
	cfx2rd	cfx_smon, cg1, rc14, rd5
	SIGUPD	rd5				@@ 18：jail switch_run_mode
	cfx2rd	cfx_smon, cg2, rc14, rd5
	SIGUPD	rd5				@@ 19：supv switch_run_mode
	set.rd	rd6, MODE_PAT
	cfx2rc	cfx_smon, cg2, rc1, rd6
	cfx2rd	cfx_smon, cg2, rc1, rd5
	SIGUPD	rd5				@@ 20：supv mask write/read
	set.rd	rd6, SMON_MASK_RESET
	cfx2rc	cfx_smon, cg2, rc0, rd6
	cfx2rc	cfx_smon, cg2, rc1, rd6
	cfx2rc	cfx_smon, cg2, rc2, rd6
	cfx2rc	cfx_smon, cg2, rc3, rd6
	cfx2rd	cfx_smon, cg2, rc1, rd5
	SIGUPD	rd5				@@ 21：supv mask 复位值
	cfx2rd	cfx_smon, cg15, rc2, rd5
	SIGUPD	rd5				@@ 22：async mask 初值全 1
	set.rd	rd6, ASYNC_PAT
	cfx2rc	cfx_smon, cg15, rc2, rd6
	cfx2rd	cfx_smon, cg15, rc2, rd5
	SIGUPD	rd5				@@ 23：async mask write/read
	set.rd	rd6, SMON_MASK_ALL
	cfx2rc	cfx_smon, cg15, rc2, rd6
	cfx2rd	cfx_smon, cg15, rc2, rd5
	SIGUPD	rd5				@@ 24：async mask 还原全 1
	set.rd	rd6, SCRATCH_A
	cfx2rc	cfx_smon, cg7, rc63, rd6
	cfx2rd	cfx_smon, cg7, rc63, rd5
	SIGUPD	rd5				@@ 25：scratch rc63
	set.rd	rd6, SCRATCH_B
	cfx2rc	cfx_smon, cg7, rc62, rd6
	cfx2rd	cfx_smon, cg7, rc62, rd5
	SIGUPD	rd5				@@ 26：scratch rc62
	set.rd	rd6, VEC_WRITE
	cfx2rc	cfx_smon, cg2, rc15, rd6
	cfx2rd	cfx_smon, cg2, rc15, rd5
	SIGUPD	rd5				@@ 27：S 态向量低 2 位清零
	set.rd	rd6, SMON_HND
	cfx2rc	cfx_smon, cg2, rc15, rd6
	cfx2rd	cfx_smon, cg2, rc15, rd5
	SIGUPD	rd5				@@ 28：S 态向量安装

	@@ S 态建立首张 L1 页表：4 个 512 MiB 超页，DMA 到 PA PT_PA。
	set.rb	rb4, PMEM_BASE
	set.rd	rd6, PTE_SUPER
	st.o	rd6, [rb4, 0]
	set.rd	rd7, 0x20000000
	add.uo	{rd0, rd6}, rd6, rd7
	st.o	rd6, [rb4, 8]
	add.uo	{rd0, rd6}, rd6, rd7
	st.o	rd6, [rb4, 16]
	add.uo	{rd0, rd6}, rd6, rd7
	st.o	rd6, [rb4, 24]
	set.rd	rd6, (DMA_ST_DONE | DMA_ST_ERR)
	cfx2rc	cfx_pmem, cg15, rc4, rd6
	set.rd	rd6, PMEM_BASE
	cfx2rc	cfx_pmem, cg15, rc0, rd6
	set.rd	rd6, PT_PA
	cfx2rc	cfx_pmem, cg15, rc1, rd6
	set.rd	rd6, 32
	cfx2rc	cfx_pmem, cg15, rc2, rd6
	set.rd	rd6, DMA_CTRL_START
	cfx2rc	cfx_pmem, cg15, rc3, rd6
	set.rd	rd10, POLL_LIMIT
dma_wait_loop:
	swym	4095
	cfx2rd	cfx_pmem, cg15, rc4, rd5
	set.rd	rd6, (DMA_ST_DONE | DMA_ST_ERR)
	and.o	rd7, rd5, rd6
	br.nz	{rd7}?, [rb0, dma_ready]
	add.si	rd10, -1
	br.nz	{rd10}?, [rb0, dma_wait_loop]
	set.rd	rd5, 0xBAD00004
	jump	[rb0, dma_slot]
dma_ready:
	and.o	rd5, rd5, rd6
dma_slot:
	SIGUPD	rd5				@@ 29：DMA DONE
	set.rd	rd6, 1
	cfx2rc	cfx_pmem, cg16, rc18, rd6
	set.rd	rd6, PT_PA
	cfx2rc	cfx_ptw, cg9, rc0, rd6
	cfx2rd	cfx_ptw, cg9, rc0, rd5
	SIGUPD	rd5				@@ 30：PTBR 读回
	set.rd	rd6, TLB_INVALID_ALL
	cfx2rc	cfx_ptw, cg12, rc0, rd6
	set.rd	rd6, 1
	cfx2rc	cfx_ptw, cg8, rc8, rd6
	cfx2rd	cfx_ptw, cg8, rc8, rd5
	SIGUPD	rd5				@@ 31：ptw_enable
	set.rb	rb4, DATA_VA
	set.rd	rd6, DATA_MAGIC
	st.o	rd6, [rb4, 0]
	ld.o	rd5, [rb4, 0]
	SIGUPD	rd5				@@ 32：VA 读写
	set.rd	rd5, END_MARKER
	SIGUPD	rd5				@@ 33：end marker
.else
	@@ Install the S-mode exception vector (handler copy at SMON_HND).
	set.rd	rd6, SMON_HND
	cfx2rc	cfx_smon, cg2, rc15, rd6
	cfx2rd	cfx_smon, cg7, rc0, rd5
	SIGUPD	rd5				@@ 槽 1：cfx_id
	set.rd	rd6, 0x1234
	@@ 每个拒绝例的 handler 追加一个 cause_id 槽（顺序 = 期望表）。
	cfx2rd	cfx_smon, cg15, rc3, rd5		@@ cg15 rc3 reserved
	cfx2rd	cfx_smon, cg8, rc1, rd5		@@ cg8 rc1 reserved
	cfx2rd	cfx_smon, cg0, rc9, rd5		@@ cg0 rc9 reserved
	cfx2rc	cfx_smon, cg4, rc0, rd6		@@ cg4 rc0 write HW-RO
	cfx2rc	cfx_smon, cg6, rc0, rd6		@@ cg6 rc0 write RO
	cfx2rd	cfx_smon, cg7, rc7, rd5		@@ cg7 rc7 reserved
	cfx2rc	cfx_smon, cg2, rc4, rd6		@@ cg2 rc4 reserved
	cfx2rd	cfx_smon, cg3, rc0, rd5		@@ cg3 in supv => CFXPERM
	cfx2rd	cfx_smon, cg7, rc0, rd5
	SIGUPD	rd5				@@ cfx_id after
.endif

	@@ 返回调用方（bootstrap 把返回点存在 SMON_RET）：出口意图 = supv /
	@@ cfx_hmon / 全 1 掩码 / 返回点；escape cfx_smon 回到 hmon 窗口的 resume。
	@@ 目标模式不高于当前 supv（向上返回 hypv 按规范会被 CFXESC 拒绝）。
	set.rb	rb4, SMON_RET
	ld.o	rd6, [rb4, 0]
	cfx2rc	cfx_smon, cg5, rc3, rd6
	set.rd	rd6, SMON_RET_MODE
	cfx2rc	cfx_smon, cg5, rc0, rd6
	set.rd	rd6, SMON_RET_CFX
	cfx2rc	cfx_smon, cg5, rc1, rd6
	set.rd	rd6, -1
	cfx2rc	cfx_smon, cg5, rc2, rd6
	escape	cfx_smon
	@@ escape 不应返回；落到这里说明出口失败。
	P_EXIT	126

	.balign	8
	.globl	s_handler_start
s_handler_start:
.if	SMON_CASE == 2
	@@ 记录 cause_id（追加槽），跳过触发指令（cause_ip + 4），escape 回 S 态。
	cfx2rd	cfx_smon, cg4, rc4, rd5
	SIGUPD	rd5
	cfx2rd	cfx_smon, cg4, rc3, rd6
	add.si	rd6, 4
	cfx2rc	cfx_smon, cg5, rc3, rd6
	set.rd	rd6, -1
	cfx2rc	cfx_smon, cg5, rc2, rd6
	escape	cfx_smon
	P_EXIT	126
.else
	@@ 未预期异常：非零退出。
	P_EXIT	126
.endif
	.globl	s_handler_end
s_handler_end:
