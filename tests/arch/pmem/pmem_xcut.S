@@ pmem_xcut.S — `cfx_pmem`（cfxha 32）异步**跨切面**探针（`m20-testcases-025`，S2）
@@
@@ 目的：补 `arch-pmem-001/002` 的单源矩阵**之外**的跨切面语义
@@ （`spec/DADAO-12`）：
@@
@@   1) **同界多源跨源**：`TIMER`(15) + `PMEM_DMA`(32) 在同一指令边界合并进入
@@      **同一次捕获**：`cg15 rc4 src_frame` = 两位并集、`excp_async_num` 只 +1、
@@      不按 cfxha 拆成两次进入。
@@   2) **双掩码**：两个源各自的 `cg16 rc16` mask（1 = 屏蔽）与当前运行模式
@@      monitor（umon）`cg15 rc2` 的 bit15/bit32 **分别**能阻断进入；两源都放行
@@      才合并进入。
@@   3) **pending 跨模式、ack 才清**：事件在 hypv 就置位（monitor 掩码 + 运行模式
@@      上限共同阻止进入），切换到 user 后仍置位（不迁移、不清）；异步进入**不清**
@@      pending，只有源 `cg16 rc18` W1C 才清。
@@   4) **进入-ack-返回跨模式**：handler 在 cfx_hart/supv 里 ack 两个源，随后
@@      **不写 `cg5 rc0`–`rc3`**，用硬件捕获的出口意图 `escape cfx_hart` 返回
@@      user 被中断现场（`cg15 rc3` = 已提交指令之后的 `rb0`，不重放）。
@@
@@ 期望值见 `pmem_xcut_oracle.py`（现场从 `spec/DADAO-12`、
@@ `contract-see`、`contracts/opcodes.yaml` 派生；`cause_ip` 用 ELF
@@ 符号精确断言）。**只跑 user（TMODE=0）**：S/U 的单源 DMA 投递由
@@ `arch-pmem-002` 覆盖，hmon 的多源/覆盖由 `arch-pmem-001` 覆盖。
@@
@@ 寄存器约定：body 用 rd5–rd9、rb1–rb3、rb5；handler 用 rd5–rd8、rd21–rd23、
@@ rb2/rb4；rb30 = 签名写指针（不得写）；rd16/rb16 = semihosting。
@@ 只在 Vast（QEMU/gem5/RTL）上跑：Tiny 无 cfx32。

	.include "tests/shared/asm/signature.inc"
	.include "tests/shared/asm/perm_hypv.inc"

	.ifndef	ENTRY
	.equ	ENTRY,   0x0fff00002000
	.endif
	.ifndef	SIG_BUF
	.equ	SIG_BUF, 0x0fff00001000
	.endif
	.equ	SIG_N,   96
	.ifndef	EXITB
	.equ	EXITB,   0x0fff00000030
	.endif
	.ifndef	HMON_BASE
	.equ	HMON_BASE, 0x0fff00000000
	.endif

	@@ 槽数（与 pmem_xcut_oracle.expected() 一一对应）
	.equ	SIG_SLOTS, 26

	@@ cfx_pmem SRAM（`spec/Kaiwu`：(cfxha 32 << 42) | 0x3ff_0000_0000）
	.equ	PMEM_SRAM, 0x83ff00000000
	@@ PA 测试窗（PTW 首张页表的 PTE0 覆盖 PA [0, 512 MiB)，VA = PA）
	.equ	PA_T,     0x200000

	@@ dma_ctrl（`DADAO-12`）
	.equ	CTRL_START, 1

	@@ 源位图 = 源 cfxha：TIMER = 15、PMEM_DMA = 32（一））
	.equ	TIMER_BIT,  0x0000000000008000
	.equ	PMEM_BIT,   0x0000000100000000
	.equ	SRC_UNION,  (TIMER_BIT | PMEM_BIT)
	.equ	MASK_ALL,          0xFFFFFFFFFFFFFFFF
	.equ	MASK_ALLOW_BOTH,   (0xFFFFFFFFFFFFFFFF & ~(SRC_UNION))

@@ ---------------------------------------------------------------------------
@@ 文件专用宏（与 pmem_dma.S 同形）
@@ ---------------------------------------------------------------------------
.macro REC reg
	st.o	\reg, [rb30, 0]
	add.si	rb30, 8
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

.macro EXIT code
	set.rb	rb16, EXITB
	set.rd	rd4, 0x20026
	st.o	rd4, [rb16, 0]
	set.rd	rd4, \code
	st.o	rd4, [rb16, 8]
	set.zw	rd16, wp0, 0x18
	trap	cfx_hmon, 0x3FF18
	swym	0
.endm

.macro DUMP_AND_EXIT code
	set.rb	rb1, sig_bytes
	ld.o	rd17, [rb1, 0]
	set.rb	rb16, SIG_BUF
	set.zw	rd16, wp0, 0x03
__dump_\@:
	trap	cfx_hmon, 0x3FF03
	add.si	rb16, 1
	add.si	rd17, -1
	br.nz	{rd17}?, [rb0, __dump_\@]
	EXIT	\code
.endm

.macro BURN_SHORT rd, rb
	set.rd	\rd, 40
__spin_\@:
	add.si	\rb, 1
	add.si	\rd, -1
	br.nz	{\rd}?, [rb0, __spin_\@]
.endm

@@ 有界轮询（`m20-qemu-011`）：每次迭代 `swym 4095` = 4096 拍 = 4096 ns
@@ （测试机 1 count = 1 ns），超 `POLL_LIMIT` 次写 0xBAD00006 走 `fail_exit`。
.equ	POLL_LIMIT, 65536

@@ 等 `cg15 rc5` 同时出现 TIMER 与 PMEM 两位（两源都在 hypv 置位）
.macro POLL_UNION
	set.rd	rd9, POLL_LIMIT
__pollu_\@:
	swym	4095
	cfx2rd	cfx_hart, cg15, rc5, rd5
	set.rd	rd6, SRC_UNION
	and.o	rd5, rd5, rd6
	cmp.uo	rd7, rd5, rd6
	br.z	{rd7}?, [rb0, __polluok_\@]
	add.si	rd9, -1
	br.nz	{rd9}?, [rb0, __pollu_\@]
	set.rd	rd5, 0xBAD00006
	REC	rd5
	jump	[rb0, fail_exit]
__polluok_\@:
.endm

@@ ---------------------------------------------------------------------------
@@ 入口：cfx_power + hypv（固定 BootROM 移交）
@@ ---------------------------------------------------------------------------
	.text
	.globl	_start
_start:
	PERM_MON_OPEN perm_mon
	SIG_BEGIN SIG_BUF, SIG_N
	set.rb	rb1, sig_bytes
	set.rd	rd6, SIG_SLOTS*8
	st.o	rd6, [rb1, 0]
	set.rb	rb1, phase
	set.rd	rd6, 0
	st.o	rd6, [rb1, 0]

	@@ PTW：PTBR = PA 0、TLB invalid、ptw_enable = 1（与 step5 BootROM 幂等）
	WCFX_IMM cfx_ptw, cg9, rc0, 0
	WCFX_IMM cfx_ptw, cg12, rc0, 2
	WCFX_IMM cfx_ptw, cg8, rc8, 1
	@@ user 要取指/访存：把 PA 0 首张页表 PTE0 的 HSJU 置 0xF（U=1）并失效 TLB
	set.rd	rd6, 0xF00000000000FFEF
	set.rb	rb2, 0
	st.o	rd6, [rb2, 0]
	set.rd	rd6, 2
	cfx2rc	cfx_ptw, cg12, rc0, rd6

	@@ 异步入口 = cfx_hart 的 supv 单向量；意外同步异常快速失败
	WCFX_LABEL cfx_hart, cg15, rc15, async_entry
	WCFX_LABEL cfx_hart, cg2, rc15, smon_fault
	WCFX_LABEL cfx_umon, cg0, rc15, smon_fault
	WCFX_LABEL cfx_smon, cg2, rc15, smon_fault
	@@ 当前运行模式掩码：hypv 与 user 都先全屏蔽（事件只置 pending）
	WCFX_IMM cfx_hmon, cg15, rc2, MASK_ALL
	WCFX_IMM cfx_umon, cg15, rc2, MASK_ALL
	@@ cfx_hart：user 行允许源 cfx_umon（body 在 user 读 cg16）；deleg 放开
	@@ cg15/cg16/cg7（supv handler 以 cfx_hart 身份访问）
	WCFX_IMM cfx_hart, cg0, rc2, 0xFFFFFFFFFFFFFFF8
	WCFX_IMM cfx_hart, cg3, rc12, 0xFFFFFFFFFFFE7C47
	@@ cfx_pmem：user 行允许 cfx_umon；supv 行允许 cfx_hart（handler ack）；
	@@ deleg 放开 cg16
	WCFX_IMM cfx_pmem, cg0, rc2, 0xFFFFFFFFFFFFFFFE
	WCFX_IMM cfx_pmem, cg2, rc2, 0xFFFFFFFFFFFF7FFA
	WCFX_IMM cfx_pmem, cg3, rc12, 0xFFFFFFFFFFFE0EF7
	@@ timer 关；两源 mask 放开（复位全 1）；ack 启动链 DMA 留下的 pending
	WCFX_IMM cfx_hart, cg16, rc1, 0xFFFFFFFFFFFFFFFF
	WCFX_IMM cfx_hart, cg16, rc0, 0
	WCFX_IMM cfx_hart, cg16, rc16, 0
	WCFX_IMM cfx_pmem, cg16, rc16, 0
	WCFX_IMM cfx_pmem, cg16, rc18, 1

	@@ ---- 在 hypv 里让两个源都置 pending（hmon 全屏蔽 + rc14 默认 2 > hypv?）
	@@   hypv = 3 > rc14(2) ⇒ 运行模式上限本身也阻止进入；只置 pending）----
	cfx2rd	cfx_hart, cg8, rc4, rd5
	add.si	rd5, 150
	cfx2rc	cfx_hart, cg16, rc1, rd5
	WCFX_IMM cfx_hart, cg16, rc0, 1
	PMW	4, 0
	PMW	0, (PMEM_SRAM + 0x100)
	PMW	1, (PA_T + 0x8000)
	PMW	2, 8
	PMW	3, CTRL_START
	POLL_UNION
	cfx2rd	cfx_hart, cg15, rc5, rd5
	REC	rd5				@@ 0 hypv pending = union
	cfx2rd	cfx_hart, cg15, rc4, rd5
	REC	rd5				@@ 1 捕获缓冲未被覆盖
	cfx2rd	cfx_hart, cg7, rc4, rd5
	REC	rd5				@@ 2 未进入

	@@ 进 user：umon 的 hypv switch_run_mode = user(0)、hypv 向量 = u_entry
	WCFX_LABEL cfx_umon, cg3, rc15, u_entry
	WCFX_IMM   cfx_umon, cg3, rc14, 0
	trap	cfx_umon, 0
	swym	0

u_entry:
	jump	[rb0, u_body]

@@ ---------------------------------------------------------------------------
@@ user 测试体
@@ ---------------------------------------------------------------------------
u_body:
	cfx2rd	cfx_umon, cg15, rc2, rd5
	REC	rd5				@@ 3 umon 行 = 全屏蔽（setup 写的）
	cfx2rd	cfx_hart, cg15, rc5, rd5
	REC	rd5				@@ 4 pending 跨模式仍为并集（不迁移/不清）
	cfx2rd	cfx_hart, cg15, rc4, rd5
	REC	rd5				@@ 5 捕获缓冲仍空
	cfx2rd	cfx_hart, cg7, rc4, rd5
	REC	rd5				@@ 6 未进入

	@@ ---- 双掩码阻断：两源 rc16 mask = 1（monitor 放行 bit15/bit32）----
	WCFX_IMM cfx_hart, cg16, rc16, 1
	WCFX_IMM cfx_pmem, cg16, rc16, 1
	WCFX_IMM cfx_umon, cg15, rc2, MASK_ALLOW_BOTH
	BURN_SHORT	rd7, rb1
	cfx2rd	cfx_hart, cg16, rc17, rd5
	REC	rd5				@@ 7 源 mask 不阻止 pending 置位（TIMER bit0）
	cfx2rd	cfx_pmem, cg16, rc17, rd5
	REC	rd5				@@ 8 源 mask 不阻止 pending 置位（DMA bit0）
	cfx2rd	cfx_hart, cg15, rc5, rd5
	REC	rd5				@@ 9 汇总 = 并集
	cfx2rd	cfx_hart, cg15, rc4, rd5
	REC	rd5				@@ 10 未进入
	cfx2rd	cfx_hart, cg7, rc4, rd5
	REC	rd5				@@ 11 计数 0

	@@ ---- 两源放行 ⇒ 同一指令边界合并进入 ----
	@@ 先把当前模式掩码关掉，再放开两个源，最后放开掩码 ⇒ 只有一次进入
	WCFX_IMM cfx_umon, cg15, rc2, MASK_ALL
	WCFX_IMM cfx_hart, cg16, rc16, 0
	WCFX_IMM cfx_pmem, cg16, rc16, 0
	WCFX_IMM cfx_umon, cg15, rc2, MASK_ALLOW_BOTH
multi_wait:
	set.rb	rb1, phase
	ld.o	rd5, [rb1, 0]
	set.rd	rd6, 1
	br.eq	{rd5, rd6}?, [rb0, after_entry]
	set.rd	rd7, 300
wait_loop:
	add.si	rb5, 1
	add.si	rd7, -1
	br.nz	{rd7}?, [rb0, wait_loop]
wait_end:
	set.rd	rd5, 0xDEAD0033
	REC	rd5
	jump	[rb0, fail_exit]

after_entry:
	cfx2rd	cfx_umon, cg15, rc2, rd5
	REC	rd5				@@ 24 返回后整字恢复
	cfx2rd	cfx_hart, cg7, rc4, rd5
	REC	rd5				@@ 25 一次进入只 +1
	jump	[rb0, done_ok]

@@ ---------------------------------------------------------------------------
@@ 异步入口（cfx_hart/supv）：记录并集现场 → ack 两个源 → 纯硬件出口意图返回
@@ ---------------------------------------------------------------------------
async_entry:
	set.rb	rb4, phase
	set.rd	rd6, 1
	st.o	rd6, [rb4, 0]
	cfx2rd	cfx_hart, cg15, rc0, rd5
	REC	rd5				@@ 12 进入前模式 = user
	cfx2rd	cfx_hart, cg15, rc1, rd5
	REC	rd5				@@ 13 进入前 cfx = cfx_umon
	cfx2rd	cfx_hart, cg15, rc2, rd5
	REC	rd5				@@ 14 进入前 monitor 掩码（cg15 rc2）
	cfx2rd	cfx_hart, cg15, rc3, rd5
	REC	rd5				@@ 15 提交后的 rb0 = multi_wait（cg15 rc3）
	cfx2rd	cfx_hart, cg15, rc4, rd5
	REC	rd5				@@ 16 src_frame = 两位并集
	cfx2rd	cfx_hart, cg15, rc5, rd5
	REC	rd5				@@ 17 src_pending = 并集（进入不清）
	cfx2rd	cfx_hart, cg16, rc17, rd5
	REC	rd5				@@ 18 TIMER 子事件仍置位
	cfx2rd	cfx_pmem, cg16, rc17, rd5
	REC	rd5				@@ 19 DMA 子事件仍置位
	cfx2rd	cfx_hart, cg7, rc4, rd5
	REC	rd5				@@ 20 一次进入只 +1（不是按源 +2）
	@@ ack 两个源（W1C）后才清 pending
	WCFX_IMM cfx_hart, cg16, rc18, 1
	WCFX_IMM cfx_pmem, cg16, rc18, 1
	cfx2rd	cfx_hart, cg15, rc5, rd5
	REC	rd5				@@ 21 ack 后汇总 = 0
	cfx2rd	cfx_hart, cg16, rc17, rd5
	REC	rd5				@@ 22 ack 后 TIMER pending = 0
	cfx2rd	cfx_pmem, cg16, rc17, rd5
	REC	rd5				@@ 23 ack 后 DMA pending = 0
	@@ 不写 cg5 rc0–rc3：用硬件捕获的出口意图返回 user 被中断现场
	escape	cfx_hart
	swym	0

@@ ---------------------------------------------------------------------------
@@ 收尾
@@ ---------------------------------------------------------------------------
smon_fault:
	set.rd	rd5, 0xBAD00001
	REC	rd5
	jump	[rb0, fail_exit]

fail_exit:
	DUMP_AND_EXIT 1

done_ok:
	DUMP_AND_EXIT 0

	@@ RTL 承载的页表由链接布局装到 PA 0；QEMU/gem5 用 step5 BootROM 的表。
	.ifdef	RTL_PTW_TABLE
	.section .pt_l1,"aw"
	.dd.o64	0xc00000000000ffef	@@ PTE0: PPN 0（VA = PA，[0, 512 MiB)）
	.dd.o64	0xc00000002000ffef	@@ PTE1: PPN 1
	.dd.o64	0xc00000004000ffef	@@ PTE2: PPN 2
	.dd.o64	0xc00000006000ffef	@@ PTE3: PPN 3
	.endif

	@@ 放行块（cfx_hmon/hypv 下打开目标 cfx 的 hypv 源掩码）
	.text
	.balign 4
perm_mon:
	PERM_OPEN	cfx_ptw
	PERM_OPEN_DELEG	cfx_pmem
	PERM_OPEN_DELEG	cfx_hart
	PERM_OPEN_DELEG	cfx_smon
	PERM_OPEN_DELEG	cfx_umon
	PERM_MON_CLOSE

	.data
	.p2align 3
phase:
	.dd.o64	0
sig_bytes:
	.dd.o64	0
