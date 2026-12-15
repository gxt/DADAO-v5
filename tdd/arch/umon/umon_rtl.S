@@ umon_rtl.S — cfx0（umon）板上/RTL 全链探针：hmon → smon → umon。
@@
@@ 交付：hmon + 0x2000（cfx_power 或 cfx_hmon，hypv）。
@@
@@ 流程（`sdd/spec/Kaiwu`、`DADAO-12`）：
@@   1. 进入 cfx_hmon/hypv（源 cfx = cfx_hmon），配置两轴来源掩码/模式行；
@@   2. `trap cfx_smon` 进入 supv（smon 在 hmon SRAM 的执行体）；
@@   3. smon 用 cfx_pmem DMA 写 L1/L2 页表：
@@        L1[0]     = 512 MiB 恒等超页（HSJU=H|S|U，SPF=0xFF）
@@        L1[8184]  -> L2（PA 0x2_0000）
@@        L2[0]     = 64 KiB 普通页 0x03ff_0000_0000 -> PA 0x2000_0000
@@      设 PTBR = PA 0x1_0000、TLB invalid、`ptw_enable=1`；
@@   4. smon 经 PTW 把 U 态载体拷到 umon 保留区 VA `0x03ff_0000_2000`，再
@@      `trap cfx_umon` 进入 U（cfx_umon 的 supv 行 switch=0/user）；
@@   5. U 态访问 cfx0 寄存器面/模式行/掩码，检查 U 态栈 16 MiB 与紧贴其上的
@@      64 KiB MemRAS（VA = PA，经恒等超页），签名写 umon 保留区 `+0x1000`；
@@   6. U 以 `trap cfx_umon` 回到 supv，smon 收尾把签名拷到 hmon `+0x1000`
@@      并追加 S 态读数（ptw_enable/PTBR/运行模式）。
@@
@@ `--defsym TBOARD=1`：写 `EXIT_BLOCK` 后自锁（板上）；TBOARD=0：经 hypv
@@ 走 semihosting `SIG_DUMP` + `SYS_EXIT(0)`（sim preflight）。

	.include "tdd/shared/asm/machine-vast.inc"
	.include "tdd/shared/asm/signature.inc"

	.ifndef	TBOARD
	.equ	TBOARD, 0
	.endif

	.equ	UMON_BASE,    0x03ff00000000
	.equ	UMON_SIG,     UMON_BASE + 0x1000
	.equ	UMON_ENTRY,   UMON_BASE + 0x2000
	.equ	UMON_MARK,    UMON_BASE + 0x0100
	.equ	HMON_SIG,     HMON_BASE + 0x1000
	.equ	HMON_EXITB,   HMON_BASE + 0x0030
	.equ	UMON_SLOTS,   14
	.equ	SIG_SLOTS,    18

	@@ U 态栈 16 MiB（顶 = 0x0C00_0000，向下增长）+ 紧贴其上 64 KiB MemRAS。
	.equ	U_STACK_TOP,  0x0c000000
	.equ	U_STACK_LOW,  0x0b000008
	.equ	U_MRAS_FIRST, 0x0c000100
	.equ	U_MRAS_LAST,  0x0c00fff8
	.equ	SP_MAGIC,     0x53504b5f504f4b31
	.equ	SLOW_MAGIC,   0x53504b5f4c4f5731
	.equ	MRAS1_MAGIC,  0x4d454d5241535f31
	.equ	MRAS16_MAGIC, 0x4d454d5241535f45
	.equ	U_MAGIC,      0x554d4f4e00000001
	.equ	S_MARK,       0x00000000c0de5a5a
	.equ	MASK_PAT,     0x0f1e2d3c4b5a6978
	.equ	OPEN_MASK,    0x7ffffffffffffff2

	@@ 页表 PA 布局。
	.equ	PT_L1_PA,     0x00010000
	.equ	PT_L2_PA,     0x00020000
	.equ	UMON_PA,      0x20000000
	.equ	PTE_SUPER,    0xd00000000000ffe3
	.equ	PTE_L1_L2,    0x0000000000020001
	.equ	PTE_L2_LEAF,  0xd00000002000ffe1

	@@ cfx_pmem SRAM 暂存偏移（8 KiB SRAM 内）。
	.equ	STG,          PMEM_BASE
	.equ	ST_PTE0,      PMEM_BASE + 0x00
	.equ	ST_PTE1,      PMEM_BASE + 0x08
	.equ	ST_PTE2,      PMEM_BASE + 0x10

	@@ cfx_pmem DMA ctrl/status（`DADAO-12`）。
	.equ	CTRL_START,   1
	.equ	DMA_DONE,     2
	.equ	DMA_ERROR,    4
	.equ	POLL_LIMIT,   4096

.macro WCFX_IMM ha, cg, rc, imm
	set.rd	rd6, \imm
	cfx2rc	\ha, \cg, \rc, rd6
.endm

.macro WCFX_LABEL ha, cg, rc, lab
	set.rb	rb2, \lab
	rb2rd	rd6, rb2, 1
	cfx2rc	\ha, \cg, \rc, rd6
.endm

.macro ROW_MASKS name, row, val
	WCFX_IMM \name, cg\row, rc0, \val
	WCFX_IMM \name, cg\row, rc1, \val
	WCFX_IMM \name, cg\row, rc2, \val
	WCFX_IMM \name, cg\row, rc3, \val
.endm

.macro DMA_WAIT
	set.rd	rd10, POLL_LIMIT
dw_loop\@:
	swym	255
	cfx2rd	cfx_pmem, cg15, rc4, rd5
	set.rd	rd6, (DMA_DONE | DMA_ERROR)
	and.o	rd7, rd5, rd6
	br.nz	{rd7}?, [rb0, dw_done\@]
	add.si	rd10, -1
	br.nz	{rd10}?, [rb0, dw_loop\@]
	jump	[rb0, smon_fail]
dw_done\@:
.endm

@@ DMA \size 字节：CFX \src -> PA \dst。
.macro DMA_BLK src, dst, size
	WCFX_IMM cfx_pmem, cg15, rc0, \src
	WCFX_IMM cfx_pmem, cg15, rc1, \dst
	WCFX_IMM cfx_pmem, cg15, rc2, \size
	WCFX_IMM cfx_pmem, cg15, rc3, CTRL_START
	DMA_WAIT
	cfx2rd	cfx_pmem, cg15, rc4, rd5
	set.rd	rd6, DMA_DONE
	cmp.uo	rd7, rd5, rd6
	br.z	{rd7}?, [rb0, dma_ok\@]
	jump	[rb0, smon_fail]
dma_ok\@:
	WCFX_IMM cfx_pmem, cg16, rc18, 1	@@ ack PMEM_DMA pending
.endm

.macro DMA8 src, dst
	DMA_BLK \src, \dst, 8
.endm

	.text
	.globl	_start
_start:
	set.rb	rb1, HMON_BASE + 0x10000

	@@ 进入 cfx_hmon/hypv（交付源 = cfx_power 或 cfx_hmon）。
	WCFX_LABEL cfx_hmon, cg3, rc15, hmon_entered
	WCFX_IMM   cfx_hmon, cg3, rc14, 3
	trap	cfx_hmon, 0
	swym	0

hmon_entered:
	@@ 平台 hmon 向量还原（同步异常仍走平台固件）。
	set.rb	rb2, HMON_BASE
	rb2rd	rd6, rb2, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd6

	@@ ---- hmon 权限 / 模式行准备（源 cfx = cfx_hmon）----
	@@ cfx_hmon 的 supv/hypv 行：允许源 cfx_smon(2) 与 cfx_umon(0) 取指/访存。
	ROW_MASKS cfx_hmon, 2, OPEN_MASK
	ROW_MASKS cfx_hmon, 3, OPEN_MASK

	@@ cfx_smon hypv 行：hmon -> smon（supv）入口。
	WCFX_LABEL cfx_smon, cg3, rc15, smon_stage
	WCFX_IMM   cfx_smon, cg3, rc14, 2

	@@ cfx_umon：supv 行（smon -> user）、user 行（user -> supv 返回）、deleg。
	ROW_MASKS cfx_umon, 2, OPEN_MASK
	WCFX_LABEL cfx_umon, cg2, rc15, UMON_ENTRY
	WCFX_IMM   cfx_umon, cg2, rc14, 0
	WCFX_IMM   cfx_umon, cg0, rc0, OPEN_MASK
	WCFX_IMM   cfx_umon, cg0, rc1, OPEN_MASK
	WCFX_IMM   cfx_umon, cg0, rc3, OPEN_MASK
	WCFX_LABEL cfx_umon, cg0, rc15, smon_return
	WCFX_IMM   cfx_umon, cg0, rc14, 2
	WCFX_IMM   cfx_umon, cg3, rc12, 8

	@@ cfx_pmem：hypv 行（H 态把 U 载体拷到 pmem SRAM 后 DMA 到 PA）与
	@@ supv 行（S 态写页表项/DMA/开 PTW）来源掩码 + deleg。
	ROW_MASKS cfx_pmem, 3, OPEN_MASK
	ROW_MASKS cfx_pmem, 2, OPEN_MASK
	WCFX_IMM   cfx_pmem, cg3, rc12, 8
	ROW_MASKS cfx_ptw, 2, OPEN_MASK
	WCFX_IMM   cfx_ptw, cg3, rc12, 8

	@@ 把 U 态载体（512 octas = 4 KiB）经 pmem SRAM + DMA 播到 PA 0x2000_0000
	@@ （DMA 绕过 D-cache，U 侧首次取指即可见）。
	set.rb	rb4, umon_stage
	set.rb	rb5, STG
	set.rd	rd4, 512
h_copy_u:
	ld.o	rd5, [rb4, 0]
	st.o	rd5, [rb5, 0]
	add.si	rb4, 8
	add.si	rb5, 8
	add.si	rd4, -1
	br.nz	{rd4}?, [rb0, h_copy_u]
	DMA_BLK	STG, UMON_PA + 0x2000, 4096

	@@ cfx_hart：user/supv 行可读当前运行模式（cg8 rc0）。
	ROW_MASKS cfx_hart, 0, OPEN_MASK
	ROW_MASKS cfx_hart, 2, OPEN_MASK
	WCFX_IMM   cfx_hart, cg3, rc12, 8

	@@ hmon -> smon（supv）
	trap	cfx_smon, 0
	swym	0

@@ ---------------------------------------------------------------------------
@@ S 态执行体（supv，当前 cfx = cfx_smon）：建页表、开 PTW、进入 U。
@@ ---------------------------------------------------------------------------
smon_stage:
	set.rb	rb1, HMON_BASE + 0x10000

	@@ 页表项写入 cfx_pmem SRAM 暂存区。
	set.rb	rb4, STG
	set.rd	rd5, PTE_SUPER
	st.o	rd5, [rb4, 0x00]
	set.rd	rd5, PTE_L1_L2
	st.o	rd5, [rb4, 0x08]
	set.rd	rd5, PTE_L2_LEAF
	st.o	rd5, [rb4, 0x10]

	@@ DMA 到 PA：L1[0]、L1[8184]、L2[0]。
	DMA8	ST_PTE0, PT_L1_PA
	DMA8	ST_PTE1, (PT_L1_PA + 8184 * 8)
	DMA8	ST_PTE2, PT_L2_PA

	@@ PTBR = PA 0x1_0000，TLB invalid all，ptw_enable = 1。
	WCFX_IMM cfx_ptw, cg9, rc0, PT_L1_PA
	WCFX_IMM cfx_ptw, cg12, rc0, 0x12
	WCFX_IMM cfx_ptw, cg8, rc8, 1

	@@ S 态经 PTW 写映射见证字（U 态回读）。
	set.rb	rb4, UMON_MARK
	set.rd	rd5, S_MARK
	st.o	rd5, [rb4, 0]

	@@ smon -> umon（supv 行 switch=0/user，向量 = umon 保留区入口）。
	trap	cfx_umon, 0
	swym	0

@@ ---------------------------------------------------------------------------
@@ U 态载体（user，当前 cfx = cfx_umon，运行于 umon 保留区 VA +0x2000）。
@@ ---------------------------------------------------------------------------
	.balign 8
umon_stage:
	set.rb	rb1, U_STACK_TOP
	SIG_BEGIN UMON_SIG, UMON_SLOTS

	@@ 0：U 态到达魔数
	set.rd	rd5, U_MAGIC
	SIGUPD	rd5

	@@ 1：当前运行模式 = user(0)
	cfx2rd	cfx_hart, cg8, rc0, rd5
	SIGUPD	rd5

	@@ 2：cfx0 cfx_id = 0（共享面 cg7 rc0）
	cfx2rd	cfx_umon, cg7, rc0, rd5
	SIGUPD	rd5

	@@ 3：cfx_umon cg15 rc2 异步来源掩码（进入后全 1）
	cfx2rd	cfx_umon, cg15, rc2, rd5
	SIGUPD	rd5

	@@ 4：user 模式行 switch_run_mode（U 返回 supv 用的值 = 2）
	cfx2rd	cfx_umon, cg0, rc14, rd5
	SIGUPD	rd5

	@@ 5：user 模式行 cfxmem mask 写模式后读回
	set.rd	rd6, MASK_PAT
	cfx2rc	cfx_umon, cg0, rc1, rd6
	cfx2rd	cfx_umon, cg0, rc1, rd5
	SIGUPD	rd5

	@@ 6：user 模式行 cfxreg mask 复位值
	cfx2rd	cfx_umon, cg0, rc2, rd5
	SIGUPD	rd5

	@@ 7：supv 模式行 cfxtrap mask（放开源 cfx_smon）
	cfx2rd	cfx_umon, cg2, rc0, rd5
	SIGUPD	rd5

	@@ 8：cg6 第 16 块 desc = 0（cfx0 无内部空间）
	cfx2rd	cfx_umon, cg6, rc60, rd5
	SIGUPD	rd5

	@@ 9：U 态栈顶 - 8 写读（16 MiB 栈）
	set.rb	rb4, U_STACK_TOP - 8
	set.rd	rd5, SP_MAGIC
	st.o	rd5, [rb4, 0]
	ld.o	rd5, [rb4, 0]
	SIGUPD	rd5

	@@ 10：U 态栈下界页写读
	set.rb	rb4, U_STACK_LOW
	set.rd	rd5, SLOW_MAGIC
	st.o	rd5, [rb4, 0]
	ld.o	rd5, [rb4, 0]
	SIGUPD	rd5

	@@ 11：MemRAS 首写读（紧贴栈上，64 KiB）
	set.rb	rb4, U_MRAS_FIRST
	set.rd	rd5, MRAS1_MAGIC
	st.o	rd5, [rb4, 0]
	ld.o	rd5, [rb4, 0]
	SIGUPD	rd5

	@@ 12：MemRAS 末尾 8 字节写读
	set.rb	rb4, U_MRAS_LAST
	set.rd	rd5, MRAS16_MAGIC
	st.o	rd5, [rb4, 0]
	ld.o	rd5, [rb4, 0]
	SIGUPD	rd5

	@@ 13：S 态经 PTW 写入 umon 保留区的见证字
	set.rb	rb4, UMON_MARK
	ld.o	rd5, [rb4, 0]
	SIGUPD	rd5

	@@ U -> S（supv，cfx_umon user 行 switch=2、向量 = smon_return）
	trap	cfx_umon, 0
	swym	0

@@ ---------------------------------------------------------------------------
@@ S 态收尾（supv，当前 cfx = cfx_umon）：签名拷到 hmon 窗口并追加读数。
@@ ---------------------------------------------------------------------------
	.balign 8
smon_return:
	set.rb	rb1, HMON_BASE + 0x10000
	SIG_BEGIN HMON_SIG, SIG_SLOTS

	@@ 把 U 态在 umon 保留区 +0x1000 的 14 槽拷到 hmon +0x1000。
	set.rb	rb4, UMON_SIG
	set.rb	rb5, HMON_SIG
	set.rd	rd4, UMON_SLOTS
copy_sig:
	ld.o	rd5, [rb4, 0]
	st.o	rd5, [rb5, 0]
	add.si	rb4, 8
	add.si	rb5, 8
	add.si	rd4, -1
	br.nz	{rd4}?, [rb0, copy_sig]

	@@ 14：smon 开了 ptw_enable（=1）
	cfx2rd	cfx_ptw, cg8, rc8, rd5
	set.rb	rb30, HMON_SIG + 8 * 14
	st.o	rd5, [rb30, 0]

	@@ 15：PTBR 读回 = PA 0x1_0000
	cfx2rd	cfx_ptw, cg9, rc0, rd5
	set.rb	rb30, HMON_SIG + 8 * 15
	st.o	rd5, [rb30, 0]

	@@ 16：S 态运行模式 = supv(2)
	cfx2rd	cfx_hart, cg8, rc0, rd5
	set.rb	rb30, HMON_SIG + 8 * 16
	st.o	rd5, [rb30, 0]

	@@ 17：hmon 签名槽 0 读回 = U 魔数
	set.rb	rb4, HMON_SIG
	ld.o	rd5, [rb4, 0]
	set.rb	rb30, HMON_SIG + 8 * 17
	st.o	rd5, [rb30, 0]

.if	TBOARD
	set.rb	rb16, HMON_EXITB
	set.rd	rd4, 0x00020026
	st.o	rd4, [rb16, 0]
	st.o	rd0, [rb16, 8]
board_halt:
	jump	[rb0, board_halt]
.else
	@@ supv -> hypv（cfx_umon supv 行 switch=3，向量 hypv_exit）
	WCFX_LABEL cfx_umon, cg2, rc15, hypv_exit
	WCFX_IMM   cfx_umon, cg2, rc14, 3
	trap	cfx_umon, 0
	swym	0

hypv_exit:
	SIG_DUMP HMON_SIG, SIG_SLOTS
	set.rb	rb16, HMON_EXITB
	set.rd	rd4, 0x00020026
	st.o	rd4, [rb16, 0]
	st.o	rd0, [rb16, 8]
	set.zw	rd16, wp0, 0x18
	trap	cfx_hmon, 0x3FF18
	swym	0
.endif

@@ S 态异常/失败兜底（写错误标记到 hmon 签名首槽并退出）。
smon_fail:
	set.rb	rb30, HMON_SIG
	set.rd	rd5, 0x00000000bad00009
	st.o	rd5, [rb30, 0]
.if	TBOARD
	set.rb	rb16, HMON_EXITB
	set.rd	rd4, 0x00020026
	st.o	rd4, [rb16, 0]
	set.rd	rd5, 126
	st.o	rd5, [rb16, 8]
jump	[rb0, smon_fail]
.else
	SIG_DUMP HMON_SIG, SIG_SLOTS
	set.rb	rb16, HMON_EXITB
	set.rd	rd4, 0x00020026
	st.o	rd4, [rb16, 0]
	set.rd	rd5, 126
	st.o	rd5, [rb16, 8]
	set.zw	rd16, wp0, 0x18
	trap	cfx_hmon, 0x3FF18
	swym	0
.endif
