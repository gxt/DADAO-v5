@@ cfx15_xcut.S — `cfx_hart`（cfxha 15）异步**跨切面**探针（`m20-testcases-025`，S2）
@@
@@ 目的：补 `arch-hart-001/002` 的单源矩阵**之外**的三条跨切面语义
@@ （`spec/DADAO-12`）：
@@
@@   1) **进入-ack-返回跨模式**：事件在 `user`（umon）产生，异步进入 `cfx_hart`
@@      的 supv 单向量（`cg15 rc14` 复位 2）；handler 在 supv 里 **ack**
@@      （`cfx_hart cg16 rc18` W1C），随后 **不写 `cg5 rc0`–`rc3`**，直接用硬件
@@      捕获的出口意图 `escape cfx_hart` 返回 user 被中断现场。断言捕获的
@@      `cg5 rc0`–`rc3`（模式/cfx/ip/掩码）与 `cg15 rc0`–`rc5` 一致。
@@   2) **精确点 / 不重放**：在 `jump` 目标边界进入 ⇒ `cg15 rc3` = 目标；
@@      返回点也是目标（`escape` 不改 `rc3`），目标处的首条指令**只执行一次**
@@      （`rd9` 计数 = 1）：实现若把返回点报成已提交指令之前，目标会因为
@@      重放而执行两次。搜索方式与 `cfx15.S` 相同（cycle 偏移逐次 +1）。
@@   3) **双掩码 + pending 只由 ack 清**：源侧 `cfx_hart cg16 rc16` mask 与当前
@@      运行模式 monitor（umon）`cg15 rc2` **分别**能单独阻断进入；异步进入
@@      **不清** pending（`cg16 rc17` / `cg15 rc5`），只有源 `cg16 rc18` W1C 才清。
@@
@@ 期望值见 `check_cfx15_xcut.py`（现场从 `spec/DADAO-12`、
@@ `.tao/contracts/contract-see.md`、`contracts/opcodes.yaml` 派生；
@@ `cause_ip` 用 ELF 符号精确断言）。**只跑 user（TMODE=0）**：S/U 的单源
@@ 进入-ack-返回已由 `arch-hart-002` 覆盖，本件只补跨模式/跨切面缺口。
@@
@@ 寄存器约定：body 用 rd5–rd9、rb1–rb3、rb5；handler 用 rd5–rd8、rb21–rd23、
@@ rb2/rb4；rb30 = 签名写指针（不得写）；rd16/rb16 = semihosting。
@@ 只在 Vast（QEMU/gem5/RTL）上跑：Tiny 无 cfx15。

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

	@@ 槽数（与 check_cfx15_xcut.expected() 一一对应；`check_hart.py` 现场核对）
	.equ	SIG_SLOTS, 32

	@@ 源身份 = 源 cfxha：TIMER = cfx_hart = 15（一））
	.equ	TIMER_BIT,        0x0000000000008000
	.equ	MASK_ALLOW_TIMER, 0xFFFFFFFFFFFF7FFF
	.equ	MASK_ALL,         0xFFFFFFFFFFFFFFFF

@@ ---------------------------------------------------------------------------
@@ 文件专用宏（与 cfx15.S 同形）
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

.macro BURN rd, rb
	set.rd	\rd, 300
__burn_\@:
	add.si	\rb, 1
	add.si	\rd, -1
	br.nz	{\rd}?, [rb0, __burn_\@]
.endm

.macro BURN_SHORT rd, rb
	set.rd	\rd, 40
__spin_\@:
	add.si	\rb, 1
	add.si	\rd, -1
	br.nz	{\rd}?, [rb0, __spin_\@]
.endm

@@ ---------------------------------------------------------------------------
@@ 入口：cfx_power + hypv（固定 BootROM 移交）
@@ ---------------------------------------------------------------------------
	.text
	.globl	_start
_start:
	PERM_MON_OPEN perm_mon
	@@ 启动链的 DMA 完成事件会留下 cfx_pmem cg16 pending bit0；先 ack（二）：
	@@ 只有源 cg16 rc18 W1C 才清），否则 cg15 rc5 汇总带 bit32。
	WCFX_IMM   cfx_pmem, cg16, rc18, 1
	SIG_BEGIN SIG_BUF, SIG_N
	set.rb	rb1, sig_bytes
	set.rd	rd6, SIG_SLOTS*8
	st.o	rd6, [rb1, 0]
	set.rb	rb1, phase
	set.rd	rd6, 0
	st.o	rd6, [rb1, 0]

	@@ 异步入口 = cfx_hart 的 supv 单向量（五））；supv 下的意外同步异常
	@@ 走当前 cfx（cfx_hart）的 supv 行向量，落到 smon_fault 快速失败。
	WCFX_LABEL cfx_hart, cg15, rc15, async_entry
	WCFX_LABEL cfx_hart, cg2, rc15, smon_fault
	WCFX_LABEL cfx_umon, cg0, rc15, smon_fault
	WCFX_LABEL cfx_smon, cg2, rc15, smon_fault
	@@ 当前运行模式掩码（umon）：bit15 = 0（允许 TIMER）；smon/hmon 行保持复位全 1
	@@ ⇒ 若实现错取别的行，本 case 不会进入（可达 FAIL）。
	WCFX_IMM   cfx_umon, cg15, rc2, MASK_ALLOW_TIMER
	@@ timer 关；源 mask 放开（复位全 1 ⇒ 显式清）
	WCFX_IMM   cfx_hart, cg16, rc1, 0xFFFFFFFFFFFFFFFF
	WCFX_IMM   cfx_hart, cg16, rc0, 0
	WCFX_IMM   cfx_hart, cg16, rc16, 0
	@@ 两轴放行：cfx_hart 的 user 行允许源 cfx_umon（body 在 user 里读写 cg16）
	WCFX_IMM   cfx_hart, cg0, rc2, 0xFFFFFFFFFFFFFFF8
	@@ supv handler（cfx_hart 身份）访问自身 cg15/cg16/cg7 的 deleg 位
	WCFX_IMM   cfx_hart, cg3, rc12, 0xFFFFFFFFFFFE7C47

	.ifdef	PTW_UMAP
	@@ QEMU step5 页表在 PA 0；镜像所在 512 MiB 超页置 HSJU=0xF（U=1）
	set.rd	rd6, 0xF00000000000FFEF
	set.rb	rb2, 0
	st.o	rd6, [rb2, 0]
	set.rd	rd6, 2
	cfx2rc	cfx_ptw, cg12, rc0, rd6
	.endif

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
	@@ 语义（进入即屏蔽）：`trap` 进 user 已把 umon 掩码置全 1，
	@@ 软件保存现场后按策略重新放行 TIMER。
	WCFX_IMM   cfx_umon, cg15, rc2, MASK_ALLOW_TIMER
	@@ 0/1 初始：monitor 掩码放行 TIMER；源 mask = 0（允许）
	cfx2rd	cfx_umon, cg15, rc2, rd5
	REC	rd5
	cfx2rd	cfx_hart, cg16, rc16, rd5
	REC	rd5

	@@ ---- A) 源 mask 阻断（monitor 放行）：只置 pending、不进入 ----
	WCFX_IMM   cfx_hart, cg16, rc16, 1
	WCFX_IMM   cfx_hart, cg16, rc0, 0
	cfx2rd	cfx_hart, cg8, rc4, rd5
	add.si	rd5, 150
	cfx2rc	cfx_hart, cg16, rc1, rd5
	WCFX_IMM   cfx_hart, cg16, rc0, 1
	BURN	rd7, rb1
	cfx2rd	cfx_hart, cg16, rc17, rd5
	REC	rd5				@@ 2 源 pending bit0 置位
	cfx2rd	cfx_hart, cg15, rc5, rd5
	REC	rd5				@@ 3 汇总 = TIMER_BIT
	cfx2rd	cfx_hart, cg15, rc4, rd5
	REC	rd5				@@ 4 捕获缓冲未被覆盖
	cfx2rd	cfx_hart, cg7, rc4, rd5
	REC	rd5				@@ 5 未进入

	@@ ---- B) monitor mask 阻断（源放行）：先把当前模式掩码关掉，再放开源 ----
	WCFX_IMM   cfx_umon, cg15, rc2, MASK_ALL
	WCFX_IMM   cfx_hart, cg16, rc16, 0
	BURN_SHORT	rd7, rb1
	cfx2rd	cfx_hart, cg16, rc17, rd5
	REC	rd5				@@ 6 源 pending 保留（mask 变化不清 pending）
	cfx2rd	cfx_hart, cg15, rc5, rd5
	REC	rd5				@@ 7 汇总保留
	cfx2rd	cfx_hart, cg15, rc4, rd5
	REC	rd5				@@ 8 仍未进入
	cfx2rd	cfx_hart, cg7, rc4, rd5
	REC	rd5				@@ 9 计数仍 0

	@@ ---- C) 放行当前模式掩码 ⇒ 下一个指令边界进入（cause_ip = wait_begin） ----
	WCFX_IMM   cfx_umon, cg15, rc2, MASK_ALLOW_TIMER
wait_begin:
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
	set.rd	rd5, 0xDEAD0003
	REC	rd5
	jump	[rb0, fail_exit]

after_entry:
	@@ 24/25 返回后的证据：monitor 掩码按 cg5 rc2 整字恢复；进入计数 = 1
	cfx2rd	cfx_umon, cg15, rc2, rd5
	REC	rd5
	cfx2rd	cfx_hart, cg7, rc4, rd5
	REC	rd5
	jump	[rb0, jump_setup]

@@ ---------------------------------------------------------------------------
@@ 异步入口（supv）：phase 1 = 进入-ack-返回；phase > 1 = 精确点/不重放
@@ ---------------------------------------------------------------------------
async_entry:
	set.rb	rb4, phase
	ld.o	rd22, [rb4, 0]
	add.si	rd22, 1
	st.o	rd22, [rb4, 0]
	set.rd	rd23, 1
	br.eq	{rd22, rd23}?, [rb0, async_phase1]
	jump	[rb0, async_jump]

async_phase1:
	@@ 10-17 入口记录 + 源 pending（进入不清）
	cfx2rd	cfx_hart, cg15, rc0, rd5
	REC	rd5
	cfx2rd	cfx_hart, cg15, rc1, rd5
	REC	rd5
	cfx2rd	cfx_hart, cg15, rc2, rd5
	REC	rd5
	cfx2rd	cfx_hart, cg15, rc3, rd5
	REC	rd5
	cfx2rd	cfx_hart, cg15, rc4, rd5
	REC	rd5
	cfx2rd	cfx_hart, cg15, rc5, rd5
	REC	rd5
	cfx2rd	cfx_hart, cg16, rc17, rd5
	REC	rd5
	cfx2rd	cfx_hart, cg7, rc4, rd5
	REC	rd5
	@@ 18-21 出口意图由硬件捕获（模式/cfx/ip/mask）；本 handler 不写 rc0–rc3
	cfx2rd	cfx_hart, cg5, rc0, rd5
	REC	rd5
	cfx2rd	cfx_hart, cg5, rc1, rd5
	REC	rd5
	cfx2rd	cfx_hart, cg5, rc2, rd5
	REC	rd5
	cfx2rd	cfx_hart, cg5, rc3, rd5
	REC	rd5
	@@ ack 后才清 pending（二））
	WCFX_IMM   cfx_hart, cg16, rc18, 1
	cfx2rd	cfx_hart, cg15, rc5, rd5
	REC	rd5				@@ 22 ack 后汇总 = 0
	cfx2rd	cfx_hart, cg16, rc17, rd5
	REC	rd5				@@ 23 ack 后源 pending = 0
	@@ 纯硬件出口意图返回被中断现场（不重放）
	escape	cfx_hart
	swym	0

@@ ---------------------------------------------------------------------------
@@ 精确点/不重放：在 `jump` 目标边界进入 ⇒ 返回点 = 目标、首条指令只跑一次
@@ ---------------------------------------------------------------------------
jump_setup:
	WCFX_IMM   cfx_hart, cg16, rc18, 1
	WCFX_IMM   cfx_hart, cg16, rc0, 1	@@ ENABLE=1（cmp 写只重新 arm）
	set.rd	rd20, 1			@@ 搜索中
	set.rd	rd13, 0			@@ 尝试次数
	set.rd	rd12, 0			@@ cycle 偏移
jump_arm:
	set.rd	rd9, 0			@@ 目标到达计数（每次尝试清零）
	cfx2rd	cfx_hart, cg8, rc4, rd3
	add.uo	{rd0, rd5}, rd3, rd12
	cfx2rc	cfx_hart, cg16, rc1, rd5
	set.rb	rb2, jump_target
	jump	[rb2, rd0, 0]

jump_target:
	add.si	rd9, 1
	br.nz	{rd20}?, [rb0, jump_target]
	jump	[rb0, jump_done]

jump_retry:
	add.si	rd13, 1
	@@ 重试窗口要覆盖平台从「读 cycle」到「jump 目标边界」的取指开销。反汇编
	@@ jump_arm=0x1004e0、读 cycle=0x1004e4、jump=0x1004fc、目标=0x100500
	@@ （`set.rb` 展开 3 条），读→目标共 7 个取指间隔；二分实测 64 FAIL /
	@@ 96 FAIL / 112 PASS ⇒ 需 ∈(96,111]。取 4096（安全上限，最坏代价
	@@ ≈4096×16 cycle≈65k cycle 毫秒级，仍是有界失败、不降低精确点判据）。
	set.rd	rd7, 4096
	br.eq	{rd13, rd7}?, [rb0, jump_fail]
	add.si	rd12, 1
	jump	[rb0, jump_arm]

jump_done:
	@@ 30/31 返回后：目标首条指令只执行一次；monitor 掩码整字恢复
	REC	rd9
	cfx2rd	cfx_umon, cg15, rc2, rd5
	REC	rd5
	jump	[rb0, done_ok]

jump_fail:
	set.rd	rd5, 0xBAD00002
	REC	rd5
	jump	[rb0, fail_exit]

async_jump:
	cfx2rd	cfx_hart, cg15, rc3, rd5
	set.rb	rb2, jump_target
	rb2rd	rd6, rb2, 1
	cmp.uo	rd8, rd5, rd6
	br.nz	{rd8}?, [rb0, jump_miss]
	@@ 命中目标边界：先记录（ack 前），再保持硬件出口意图返回
	REC	rd5				@@ 26 cause_ip = jump_target
	cfx2rd	cfx_hart, cg15, rc0, rd5
	REC	rd5				@@ 27 prev_run_mode = user
	cfx2rd	cfx_hart, cg15, rc4, rd5
	REC	rd5				@@ 28 src_frame = TIMER_BIT
	cfx2rd	cfx_hart, cg15, rc5, rd5
	REC	rd5				@@ 29 进入不清 pending
	WCFX_IMM cfx_hart, cg16, rc18, 1
	set.rd	rd20, 0			@@ 命中：允许跳出目标循环
	escape	cfx_hart
	swym	0

jump_miss:
	@@ 未命中：ack 后把返回点改到 retry（软件出口意图），重新搜索
	WCFX_IMM cfx_hart, cg16, rc18, 1
	set.rd	rd6, jump_retry
	cfx2rc	cfx_hart, cg5, rc3, rd6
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

	@@ 放行块（cfx_hmon/hypv 下打开目标 cfx 的 hypv 源掩码）
	.balign 4
perm_mon:
	PERM_OPEN_DELEG	cfx_hart
	PERM_OPEN_DELEG	cfx_smon
	PERM_OPEN_DELEG	cfx_umon
	PERM_OPEN_DELEG	cfx_pmem
	PERM_OPEN	cfx_ptw
	PERM_MON_CLOSE

	.data
	.p2align 3
phase:
	.dd.o64	0
sig_bytes:
	.dd.o64	0
