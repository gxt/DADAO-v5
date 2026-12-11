@@ tests/arch/hmon/hmon_rtl.S — `cfx_hmon`（cfxha 3）RTL 探针（m22-testcases-003）
@@
@@ 目的：在 **Kaiwu-Vast RTL（chipyard `WumingVastConfig`）** 上验证
@@ `spec/DADAO-12` §3.4–§3.8 / §4.4 的 `cfx_hmon`：寄存器面、hypv 向量、
@@ 保存-跳转、四类同步 mask（`HCASE=1`）与保留 rc / RO 写的拒绝面
@@ （`HCASE=2`）。同一份槽序与期望由 `hmon_oracle.py` 派生，QEMU 驱动
@@ `check_hmon.py` 与 RTL 承载 `check_hmon_rtl.py` 共用。
@@
@@ 载体差异：RTL 的 BootROM（`bootrom_vast.bin`）以 **cfx_power/hypv** 交付
@@ 测试体（`spec/Kaiwu` 启动链，power → hmon → 测试本体）；访问 `cfx_hmon`
@@ 的 cfx 轴由 hmon 自身 `cg3 rc2` 的源位 63 放行（复位值 `0x7FFF_..F7`）。
@@ 故障经共享的 Tiny 保存-跳转处理器（`firmware/tiny/cfx_hmon_tiny.S`）：
@@ 它在数据页 `+0x00/+0x08/+0x10` 记录 cause / cause_ip / cause_info，并从
@@ `+0x18` 取返回点后 `escape` 回 cfx_power；因此每个受控故障前都要把
@@ `+0x18` 写成该探针的落点（`machine-tiny.inc` 的 `HMON_FRAME_*`）。
@@
@@ 与 QEMU 的差异只在「故障观察通道」：QEMU 的 step5 hmon 把 cause 写进
@@ `FAULT_RECORD` 并从 `cause_ip + 4` 复位；探针的槽序与期望两侧相同。
@@
@@ 签名收尾：`SIG_DUMP` 的块写在 RTL 上不一定可用，故与 `time_rtl.S` 一样
@@ 逐字节 `SYS_WRITEC`（`HCASE` 决定槽数）。`--defsym HFOOT=1` 换成板上
@@ 收尾（写 `EXIT_BLOCK` 后自锁），供 `board_cfx_run.py` 复用同一槽体。
@@
@@ 寄存器约定：rb30 = 签名写指针（`SIG_BEGIN`）、rb63 = hmon 数据页基址、
@@ rb2 = 临时地址；探针用 rd5–rd15。

	.include "tests/shared/asm/signature.inc"
	.include "tests/shared/asm/machine-tiny.inc"

	.equ	ENTRY,   0x0fff00002000
	.equ	SIG_BUF, 0x0fff00001000
	.equ	SIG_N,   32
	.equ	EXITB,   0x0fff00000030

	.ifndef	HCASE
	.equ	HCASE, 1
	.endif
	.ifndef	HFOOT
	.equ	HFOOT, 0			@@ 0 = 仿真（SIG_DUMP + SYS_EXIT）
	.endif
	.if	HCASE == 1
	.equ	SIG_SLOTS, 27
	.else
	.equ	SIG_SLOTS, 12
	.endif

@@ ---------------------------------------------------------------------------
@@ 文件专用宏
@@ ---------------------------------------------------------------------------
.macro REC reg
	st.o	\reg, [rb30, 0]
	add.si	rb30, 8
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

@@ 受控故障（HCASE=2 拒绝面）：清 cause 槽 → 落点 = 触发指令之后 → 触发 →
@@ 读回 cause 槽。`\kind` = rd（cfx2rd）或 wr（cfx2rc 写 0）。
.macro FAULT cg, rc, kind
	st.o	rd0, [rb63, HMON_FRAME_CAUSE_ID]
	set.rb	rb2, __fault_after_\@
	st.o	rb2, [rb63, HMON_FRAME_RETURN]
.ifc	\kind, wr
	set.rd	rd6, 0
	cfx2rc	cfx_hmon, cg\cg, rc\rc, rd6
.else
	cfx2rd	cfx_hmon, cg\cg, rc\rc, rd6
.endif
__fault_after_\@:
	ld.o	rd5, [rb63, HMON_FRAME_CAUSE_ID]
	REC	rd5
.endm

@@ ---------------------------------------------------------------------------
	.text
	.globl	_start
_start:
	set.rb	rb1, sig_bytes
	set.rd	rd6, (SIG_SLOTS * 8)
	st.o	rd6, [rb1, 0]
	set.rb	rb63, HMON_DATA_BASE

.if	HCASE == 1
	jump	[rb0, hmon_face]
.else
	jump	[rb0, hmon_reject]
.endif

@@ ---------------------------------------------------------------------------
@@ HCASE=1：寄存器面 / 向量 / 保存-跳转 / 四类同步 mask（26 槽）
@@ ---------------------------------------------------------------------------
hmon_face:
	SIG_BEGIN SIG_BUF, SIG_SLOTS

	@@ 槽 0：cfx_id
	cfx2rd	cfx_hmon, cg7, rc0, rd5
	REC	rd5

	@@ 槽 1..4：cg6 块 0（hmon 自持 64 KiB SRAM）
	cfx2rd	cfx_hmon, cg6, rc0, rd5
	REC	rd5
	cfx2rd	cfx_hmon, cg6, rc1, rd5
	REC	rd5
	cfx2rd	cfx_hmon, cg6, rc2, rd5
	REC	rd5
	cfx2rd	cfx_hmon, cg6, rc3, rd5
	REC	rd5

	@@ 槽 5..6：空块（块 1 / 块 15）
	cfx2rd	cfx_hmon, cg6, rc4, rd5
	REC	rd5
	cfx2rd	cfx_hmon, cg6, rc60, rd5
	REC	rd5

	@@ 槽 7：hypv 向量落在 hmon SRAM 窗口内（原值存 rd14）
	cfx2rd	cfx_hmon, cg3, rc15, rd14
	set.rd	rd7, HMON_SRAM_BASE
	sub.uo	{rd0, rd6}, rd14, rd7
	set.rd	rd7, HMON_SRAM_SIZE
	cmp.uo	rd8, rd6, rd7
	set.rd	rd7, -1
	cmp.uo	rd9, rd8, rd7
	set.rd	rd5, 1
	br.z	{rd9}?, [rb0, vec_in_sram_rec]
	set.rd	rd5, 0
vec_in_sram_rec:
	REC	rd5

	@@ 槽 8..10：switch_run_mode / deleg / async_intr_mask
	cfx2rd	cfx_hmon, cg3, rc14, rd5
	REC	rd5
	cfx2rd	cfx_hmon, cg3, rc12, rd5
	REC	rd5
	cfx2rd	cfx_hmon, cg15, rc2, rd5
	REC	rd5

	@@ 槽 11..12：暂存寄存器 rc63 / rc62
	set.rd	rd6, HMON_SCRATCH_A
	cfx2rc	cfx_hmon, cg7, rc63, rd6
	cfx2rd	cfx_hmon, cg7, rc63, rd5
	REC	rd5
	set.rd	rd6, HMON_SCRATCH_B
	cfx2rc	cfx_hmon, cg7, rc62, rd6
	cfx2rd	cfx_hmon, cg7, rc62, rd5
	REC	rd5

	@@ 槽 13：向量写入忽略低 2 位
	set.rd	rd6, HMON_VEC_WRITE
	cfx2rc	cfx_hmon, cg3, rc15, rd6
	cfx2rd	cfx_hmon, cg3, rc15, rd5
	REC	rd5

	@@ 槽 14：写回保存的原值后，读回差 = 0
	cfx2rc	cfx_hmon, cg3, rc15, rd14
	cfx2rd	cfx_hmon, cg3, rc15, rd5
	sub.uo	{rd0, rd5}, rd5, rd14
	REC	rd5

	@@ 保存-跳转：记 sync/escape 计数 → 受控 CFXREG（cg3 rc4 保留 rc）
	cfx2rd	cfx_hmon, cg7, rc3, rd10
	cfx2rd	cfx_hmon, cg7, rc5, rd11
	st.o	rd0, [rb63, HMON_FRAME_CAUSE_ID]
	set.rb	rb2, sj_after
	st.o	rb2, [rb63, HMON_FRAME_RETURN]
	set.rb	rb2, sj_fault
	rb2rd	rd15, rb2, 1
sj_fault:
	cfx2rd	cfx_hmon, cg3, rc4, rd6
sj_after:

	@@ 槽 15：原因 = CFXREG
	cfx2rd	cfx_hmon, cg4, rc4, rd5
	REC	rd5

	@@ 槽 16：异常前运行模式 = hypv
	cfx2rd	cfx_hmon, cg4, rc0, rd5
	REC	rd5

	@@ 槽 17：原因 IP 归一化到故障指令
	cfx2rd	cfx_hmon, cg4, rc3, rd5
	sub.uo	{rd0, rd5}, rd5, rd15
	REC	rd5

	@@ 槽 18：cause_info = 触发指令字
	cfx2rd	cfx_hmon, cg4, rc5, rd5
	REC	rd5

	@@ 槽 19：sync 次数 +1
	cfx2rd	cfx_hmon, cg7, rc3, rd12
	sub.uo	{rd0, rd5}, rd12, rd10
	REC	rd5

	@@ 槽 20：escape 次数 +1
	cfx2rd	cfx_hmon, cg7, rc5, rd13
	sub.uo	{rd0, rd5}, rd13, rd11
	REC	rd5

	@@ 槽 20：cg3 rc0 初值（hmon 自身 0x7FFF_FFFF_FFFF_FFF7）
	cfx2rd	cfx_hmon, cg3, rc0, rd5
	REC	rd5

	@@ 槽 21..24：四类同步 mask 写哨兵后读回
	set.rd	rd6, HMON_PAT0
	cfx2rc	cfx_hmon, cg3, rc0, rd6
	cfx2rd	cfx_hmon, cg3, rc0, rd5
	REC	rd5
	set.rd	rd6, HMON_PAT1
	cfx2rc	cfx_hmon, cg3, rc1, rd6
	cfx2rd	cfx_hmon, cg3, rc1, rd5
	REC	rd5
	set.rd	rd6, HMON_PAT2
	cfx2rc	cfx_hmon, cg3, rc2, rd6
	cfx2rd	cfx_hmon, cg3, rc2, rd5
	REC	rd5
	set.rd	rd6, HMON_PAT3
	cfx2rc	cfx_hmon, cg3, rc3, rd6
	cfx2rd	cfx_hmon, cg3, rc3, rd5
	REC	rd5

	@@ 写回规范初值并复核 cg3 rc2
	set.rd	rd6, HMON_MASK_INIT
	cfx2rc	cfx_hmon, cg3, rc0, rd6
	cfx2rc	cfx_hmon, cg3, rc1, rd6
	cfx2rc	cfx_hmon, cg3, rc2, rd6
	cfx2rc	cfx_hmon, cg3, rc3, rd6
	cfx2rd	cfx_hmon, cg3, rc2, rd5
	REC	rd5

	jump	[rb0, done]

@@ ---------------------------------------------------------------------------
@@ HCASE=2：保留 rc / RO 写的拒绝面（12 槽）
@@ ---------------------------------------------------------------------------
hmon_reject:
	SIG_BEGIN SIG_BUF, SIG_SLOTS

	cfx2rd	cfx_hmon, cg7, rc0, rd5
	REC	rd5

	FAULT	3, 4, rd
	FAULT	3, 13, rd
	FAULT	3, 16, rd
	FAULT	4, 6, rd
	FAULT	4, 0, wr
	FAULT	5, 4, rd
	FAULT	6, 0, wr
	FAULT	7, 7, rd
	FAULT	15, 3, rd
	FAULT	8, 1, rd

	cfx2rd	cfx_hmon, cg7, rc0, rd5
	REC	rd5

	jump	[rb0, done]

@@ ---------------------------------------------------------------------------
done:
.if	HFOOT
	set.rb	rb16, HMON_BASE + 0x0030
	set.rd	rd5, 0x20026
	st.o	rd5, [rb16, 0]
	st.o	rd0, [rb16, 8]
	jump	[rb0, board_halt]
.else
	DUMP_AND_EXIT 0
.endif

abort:
.if	HFOOT
	set.rb	rb16, HMON_BASE + 0x0030
	set.rd	rd5, 0x20026
	st.o	rd5, [rb16, 0]
	set.rd	rd5, 126
	st.o	rd5, [rb16, 8]
board_halt:
	jump	[rb0, board_halt]
.else
	EXIT	126
.endif

	.data
	.p2align 3
sig_bytes:
	.dd.o64	0
