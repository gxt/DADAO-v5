@@ cfx15_lrsc.S — `lr` 后 **异步中断进入** 清除保留标记 ⇒ `sc` 必败且不写内存
@@ （`m20-testcases-026`，S3；`spec/SimRISC-12`「保留机制」+ `spec/DADAO-12`）
@@
@@ 目的：补同步四路径（`tests/inst/12-misc/sc.b.nn_orrr_rd.S` 点 22–25 的
@@ MALIGN/CFXMEM/ILLI/trap，`m16-testcases-003`）**之外**的异步进入路径：
@@
@@   1) **中断进入是清除事件**：`lr` 置保留标记后，`cfx_hart` TIMER 异步中断
@@      在 lr→sc 之间进入（supv 单向量）⇒ 本 hart 全部保留标记被清；handler
@@      **只 ack**（源 `cg16 rc18` W1C）+ `escape cfx_hart` 返回，`sc` 必败
@@      （`rdHB = 1`，`spec/SimRISC-12`）且**不写内存**（目标单元保持初值）。
@@   2) **精确点 / 不重放**：异步在指令边界识别、被中断指令**已提交**
@@      （`spec/DADAO-12（四）`）；进入点由「lr 之后才放行 user 掩码」
@@      钉死为放行后的第一条边界 = `entry_point`（即 `sc` 本身）⇒ `cg15 rc2`
@@      = 提交后的 `rb0` = `sc` 地址，`escape` 返回点相同；`sc` 只执行一次。
@@      若返回点被前移（重放已提交指令）或 `sc` 被提前提交再重放，保留标记
@@      与目标数据单元（sc 源 ≠ 初值）会暴露（可达 FAIL）。
@@   3) **计数**：`cfx_hart cg7 rc4 excp_async_num` +1（每次进入 +1）；
@@      `cg7 rc5 escape_num` +1（每次 escape +1，（七））。
@@
@@ 期望值见 `check_cfx15_lrsc.py`（复用 `check_cfx15_xcut.facts()` 的真源解析，
@@ 再从 `spec/SimRISC-12` 派生「中断进入清除 + sc 失败不写 + lr 加载」，
@@ 从 `spec/DADAO-12` 派生进入点/返回点/计数；`cause_ip` 用 ELF 符号精确
@@ 断言）。**只跑 user（umon）**：S/U 的进入-ack-返回已由 `arch-hart-002/003`
@@ 覆盖，本件只挂「lr→异步→sc」语义。
@@
@@ 寄存器约定：body 用 rd2/rd4/rd5/rd7、rb1/rb3、rb30；handler 用 rd5/rd6、
@@ rb2、rb30；rb30 = 签名写指针（不得写）。rd4（sc 源）在 handler 中不被触碰
@@ ⇒ 跨异步进入保持。只在 Vast（QEMU/gem5/RTL）上跑。

	.include "tests/shared/asm/signature.inc"
	.include "tests/shared/asm/perm_hypv.inc"

	.ifndef	ENTRY
	.equ	ENTRY,   0x0fff00002000
	.endif
	.ifndef	SIG_BUF
	.equ	SIG_BUF, 0x0fff00001000
	.endif
	.equ	SIG_N,   32
	.ifndef	EXITB
	.equ	EXITB,   0x0fff00000030
	.endif
	.ifndef	HMON_BASE
	.equ	HMON_BASE, 0x0fff00000000
	.endif

	@@ 槽数（与 check_cfx15_lrsc.expected() 一一对应；`check_hart.py` 现场核对）
	.equ	SIG_SLOTS, 25
	.ifndef	TBOARD
	.equ	TBOARD, 0			@@ 0 = 仿真（SIG_DUMP + SYS_EXIT）
	.endif

	@@ 源身份 = 源 cfxha：TIMER = cfx_hart = 15（一））
	.equ	TIMER_BIT,        0x0000000000008000
	.equ	MASK_ALL,         0xFFFFFFFFFFFFFFFF
	.equ	MASK_ALLOW_TIMER, 0xFFFFFFFFFFFF7FFF
	@@ 探针输入（不是判据值）：目标单元初值 ≠ sc 源 ⇒ sc 若（错）写入会改变内存
	.equ	INIT_DATA,        0x0123456789ABCDEF
	.equ	SRC_DATA,         0xDEADBEEFCAFEF00D

@@ ---------------------------------------------------------------------------
@@ 文件专用宏（与 cfx15_xcut.S 同形）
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

.macro BOARD_EXIT code
	set.rb	rb16, EXITB
	set.rd	rd4, 0x20026
	st.o	rd4, [rb16, 0]
	set.rd	rd4, \code
	st.o	rd4, [rb16, 8]
__board_halt_\@:
	jump	[rb0, __board_halt_\@]
.endm

.macro BURN rd, rb
	set.rd	\rd, 300
__burn_\@:
	add.si	\rb, 1
	add.si	\rd, -1
	br.nz	{\rd}?, [rb0, __burn_\@]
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
	WCFX_IMM   cfx_hart, cg16, rc18, 1
	SIG_BEGIN SIG_BUF, SIG_N
	set.rb	rb1, sig_bytes
	set.rd	rd6, SIG_SLOTS*8
	st.o	rd6, [rb1, 0]

	@@ 异步入口 = cfx_hart 的 supv 单向量（五））；supv 下的意外同步异常
	@@ 走当前 cfx 的 supv 行向量，落到 smon_fault 快速失败。
	WCFX_LABEL cfx_hart, cg15, rc15, async_entry
	WCFX_LABEL cfx_hart, cg2, rc15, smon_fault
	WCFX_LABEL cfx_umon, cg0, rc15, smon_fault
	WCFX_LABEL cfx_smon, cg2, rc15, smon_fault
	@@ 当前运行模式掩码（umon）先**全屏蔽**：pending 可置位但不进入；body 在
	@@ lr 之后放行 ⇒ 进入点钉死在放行后的第一条指令边界（entry_point）。
	@@ smon/hmon 行保持复位全 1 ⇒ supv handler 执行时不会再嵌套进入。
	WCFX_IMM   cfx_umon, cg15, rc2, MASK_ALL
	@@ timer：源 mask 放开（复位全 1 ⇒ 显式清）；ctrl 关；cmp 全 1
	WCFX_IMM   cfx_hart, cg16, rc16, 0
	WCFX_IMM   cfx_hart, cg16, rc0, 0
	WCFX_IMM   cfx_hart, cg16, rc1, MASK_ALL
	@@ 两轴放行：cfx_hart 的 user 行允许源 cfx_umon（body 在 user 里读写 cg16/cg8/cg7）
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
	@@ 0 初始：user 掩码全屏蔽（TIMER 不放行）
	cfx2rd	cfx_umon, cg15, rc2, rd5
	REC	rd5

	@@ 武装 TIMER：cmp = cycle + 150、ENABLE=1；掩码仍全屏蔽 ⇒ 只置 pending
	cfx2rd	cfx_hart, cg8, rc4, rd5
	add.si	rd5, 150
	cfx2rc	cfx_hart, cg16, rc1, rd5
	WCFX_IMM   cfx_hart, cg16, rc0, 1
	BURN	rd7, rb1
	cfx2rd	cfx_hart, cg16, rc17, rd5
	REC	rd5				@@ 1 pending 已置位（被掩码挡住）
	cfx2rd	cfx_hart, cg15, rc5, rd5
	REC	rd5				@@ 2 汇总 = TIMER_BIT
	cfx2rd	cfx_hart, cg7, rc4, rd5
	REC	rd5				@@ 3 未进入（计数 0）

	@@ 初始化目标数据单元并置保留标记（lr 加载初值）；sc 源与初值不同
	set.rb	rb3, target
	set.rd	rd4, INIT_DATA
	st.o	rd4, [rb3, 0]
	lr.o.nn	rd2, [rb3]
	REC	rd2				@@ 4 lr 加载到 rd2 = INIT_DATA
	cfx2rd	cfx_hart, cg7, rc4, rd5
	REC	rd5				@@ 5 仍未进入（保留标记有效）
	set.rd	rd4, SRC_DATA			@@ sc 源（≠ 初值）

	@@ 放行 user 掩码 ⇒ 下一个指令边界（= sc 本身）进入
	WCFX_IMM   cfx_umon, cg15, rc2, MASK_ALLOW_TIMER
entry_point:
	sc.o.nn	rd5, rd4, [rb3]		@@ 中断进入已清标记 ⇒ 必败、不写
	REC	rd5				@@ 20 sc 结果 rdHB = 1（失败）
	ld.o	rd5, [rb3, 0]
	REC	rd5				@@ 21 目标单元保持初值（成功写会是 SRC）
	cfx2rd	cfx_hart, cg7, rc4, rd5
	REC	rd5				@@ 22 excp_async_num = 1
	cfx2rd	cfx_hart, cg7, rc5, rd5
	REC	rd5				@@ 23 escape_num = 1
	cfx2rd	cfx_umon, cg15, rc2, rd5
	REC	rd5				@@ 24 掩码按 cg5 rc2 整字恢复 = allow
	jump	[rb0, done_ok]

@@ ---------------------------------------------------------------------------
@@ 异步入口（supv）：只记录 + ack + 硬件出口意图 escape（不写 cg5）
@@ ---------------------------------------------------------------------------
async_entry:
	@@ 6-13 入口记录 + 源 pending（进入不清）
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
	@@ 14-17 出口意图由硬件捕获（模式/cfx/ip/mask）；本 handler 不写 rc0–rc3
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
	REC	rd5				@@ 18 ack 后汇总 = 0
	cfx2rd	cfx_hart, cg16, rc17, rd5
	REC	rd5				@@ 19 ack 后源 pending = 0
	@@ 纯硬件出口意图返回被中断现场（不重放）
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
.if	TBOARD
	BOARD_EXIT 1
.else
	DUMP_AND_EXIT 1
.endif

done_ok:
.if	TBOARD
	BOARD_EXIT 0
.else
	DUMP_AND_EXIT 0
.endif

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
target:
	.dd.o64	0
