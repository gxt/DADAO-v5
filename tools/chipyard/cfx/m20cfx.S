@@ m20cfx.S — M20 cfx register/exception representative RTL probe
@@
@@ 目的（`m20-chipyard-002`）：在 Kaiwu-Vast RTL 上按 `DADAO-12` 0.8.1 的
@@ cg4/cg5/cg6/cg7 重排、cfx 编号（uart=61 / time=62 / ptw=4）、UART32/33
@@ 寄存器面与 `PTWFAULT`/`cfx_ptw cg8 rc4` 细节做一次代表集观测；值全部由
@@ 宿主 `check_m20cfx.py` 现场从 `spec/`、`.tao/contracts/` 派生后逐槽比对。
@@
@@ 载体：`WumingVastConfig`。body 以 cfx_power(63)/hypv 交付；先经 monitor
@@ 打开 cfx_time/cfx_uart/cfx_ptw 的 hypv 源掩码（`DIV-07`），再读/写代表行。
@@
@@ 故障观察：共享 Tiny hmon 把 `cg4 rc4/rc2/rc5` 存进数据页
@@ `HMON_DATA_BASE + 0x00/0x08/0x10`，再从 `+0x18` 取回落点写 `cg5 rc3`。
@@ 每个故障例先清 cause 槽、写回落点，再触发；回落点读 cause 槽原样入签名流。
@@
@@ 槽序（27 槽；期望见 check_m20cfx.py，位号/编号均现场解析）：
@@   0 time_freq、1 time cfx_id、2 time version、3 scratch_regs_num、
@@   4 rc63 scratch 回读、5 rc62 scratch 回读、6 cg6 rc0 desc、
@@   7 cg6 rc4 desc、8 cg5 rc0 初值、9 cg5 rc0 写后回读、10 cg5 rc3 初值（=0；mask 在 rc2）、
@@   11 uart_exist、12 uart cfx_id、13 cg32 rc0 回读、14 cg33 rc63 回读、
@@   15 cg16 rc16 mask、16 cg16 rc17 pending、17 cg16 rc18 ack 读、
@@   18 ptw cfx_id、19 cg8 rc4 初值、20 cg8 rc8 初值、
@@   21 保留行 cg5 rc4 ⇒ CFXREG、22 窗口外 cg7 rc61 ⇒ CFXREG、
@@   23 reserved cfx34 ⇒ ILLI、24 PTW 故障 cause、25 PTW cause_info、
@@   26 PTW `cg8 rc4` 细节。

	.include "tests/shared/asm/signature.inc"
	.include "tests/shared/asm/perm_hypv.inc"
	.include "tests/shared/asm/machine-tiny.inc"

	@@ Vast hmon mode-SRAM 头区（spec/Kaiwu §1.1）：签名 +0x1000、EXIT +0x30。
	.equ	SIG_BUF,  HMON_BASE + 0x1000
	.equ	EXITB,    HMON_BASE + 0x30
	.equ	SIG_SLOTS, 27
	.equ	SENT_A,   0x0123456789abcdef
	.equ	SENT_B,   0xfedcba9876543210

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
	trap	cfx0, 0x3FF18
	swym	0
.endm

.macro DUMP_AND_EXIT code
	SIG_DUMP	SIG_BUF, SIG_SLOTS
	EXIT	\code
.endm

	.text
	.globl	_start
_start:
	@@ 本 probe 只读代表行；先让 body（源 cfx = power）能访问目标 cfx。
	PERM_MON_OPEN	perm_mon
	jump	[rb0, body]

	.balign	4
@@ monitor 放行块：以 cfx_hmon 运行（源 cfx = 3），把三个目标 cfx 的
@@ hypv 四类源掩码清零；随后把 hmon 出口意图 ip 设为 `trap + 4` 并返回。
perm_mon:
	PERM_OPEN	cfx_time
	PERM_OPEN	cfx_uart
	PERM_OPEN	cfx_ptw
	cfx2rd	cfx_hmon, cg5, rc3, rd29
	add.si	rd29, 4
	cfx2rc	cfx_hmon, cg5, rc3, rd29
	escape	cfx_hmon
	swym	0

body:
	SIG_BEGIN	SIG_BUF, SIG_SLOTS

	@@ 0-3：cfx_time 的配置面（cfxha 62、cg7 rc0/1/6、cg10 rc0）
	cfx2rd	cfx_time, cg10, rc0, rd5
	REC	rd5
	cfx2rd	cfx_time, cg7, rc0, rd5
	REC	rd5
	cfx2rd	cfx_time, cg7, rc1, rd5
	REC	rd5
	cfx2rd	cfx_time, cg7, rc6, rd5
	REC	rd5

	@@ 4-5：scratch 窗口（N=2 ⇒ rc63/rc62）RW
	set.rd	rd6, SENT_A
	cfx2rc	cfx_time, cg7, rc63, rd6
	cfx2rd	cfx_time, cg7, rc63, rd5
	REC	rd5
	set.rd	rd6, SENT_B
	cfx2rc	cfx_time, cg7, rc62, rd6
	cfx2rd	cfx_time, cg7, rc62, rd5
	REC	rd5

	@@ 6-7：cg6 空间描述（`spec/Kaiwu §1.1`：cfx_time 有 8 KiB SRAM ⇒
	@@ block0 = exists|SRAM = 0x3；block1 未实现 = 0；期望由宿主按 spec 派生）
	cfx2rd	cfx_time, cg6, rc0, rd5
	REC	rd5
	cfx2rd	cfx_time, cg6, rc4, rd5
	REC	rd5

	@@ 8-10：cg5 出口意图（rc0 初值 0、写后回读、rc3 初值 0；mask 在 rc2）
	cfx2rd	cfx_time, cg5, rc0, rd5
	REC	rd5
	set.rd	rd6, 2
	cfx2rc	cfx_time, cg5, rc0, rd6
	cfx2rd	cfx_time, cg5, rc0, rd5
	REC	rd5
	cfx2rd	cfx_time, cg5, rc3, rd5
	REC	rd5

	@@ 11-17：cfx_uart（cfxha 61）寄存器面 + cg16 mask/pending/ack
	cfx2rd	cfx_uart, cg8, rc1, rd5
	REC	rd5
	cfx2rd	cfx_uart, cg7, rc0, rd5
	REC	rd5
	set.rd	rd6, SENT_A
	cfx2rc	cfx_uart, cg32, rc0, rd6
	cfx2rd	cfx_uart, cg32, rc0, rd5
	REC	rd5
	set.rd	rd6, SENT_B
	cfx2rc	cfx_uart, cg33, rc63, rd6
	cfx2rd	cfx_uart, cg33, rc63, rd5
	REC	rd5
	cfx2rd	cfx_uart, cg16, rc16, rd5
	REC	rd5
	cfx2rd	cfx_uart, cg16, rc17, rd5
	REC	rd5
	cfx2rd	cfx_uart, cg16, rc18, rd5
	REC	rd5

	@@ 18-20：cfx_ptw（cfxha 4）身份与 cg8 rc4/rc8 初值
	cfx2rd	cfx_ptw, cg7, rc0, rd5
	REC	rd5
	cfx2rd	cfx_ptw, cg8, rc4, rd5
	REC	rd5
	cfx2rd	cfx_ptw, cg8, rc8, rd5
	REC	rd5

	@@ 21：保留行 cg5 rc4（0.8.1 起 rc4-rc63 保留）⇒ CFXREG
	set.rb	rb20, HMON_DATA_BASE
	set.rd	rd5, 0
	st.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
p1_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	cfx2rc	cfx_time, cg5, rc4, rd6
p1_res:
	ld.o	rd7, [rb20, HMON_FRAME_CAUSE_ID]
	REC	rd7

	@@ 22：scratch 窗口外 rc61（N=2）⇒ CFXREG
	set.rd	rd5, 0
	st.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
p2_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	cfx2rd	cfx_time, cg7, rc61, rd6
p2_res:
	ld.o	rd7, [rb20, HMON_FRAME_CAUSE_ID]
	REC	rd7

	@@ 23：reserved cfxha 34 ⇒ ILLI（编号层判定先于实现层）
	set.rd	rd5, 0
	st.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
p3_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	cfx2rd	cfx34, cg0, rc0, rd6
p3_res:
	ld.o	rd7, [rb20, HMON_FRAME_CAUSE_ID]
	REC	rd7

	@@ 24-26：PTW 故障 ⇒ cause = PTWFAULT(1<<15)，细节在 cg8 rc4
	@@ PTBR = 0、L1@PA0 = 0 ⇒ 数据普通页缺失（detail bit4 MISSDGP）
	set.rd	rd5, 0
	st.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	st.o	rd5, [rb20, HMON_FRAME_CAUSE_INFO]
	set.rd	rd6, 0
	cfx2rc	cfx_ptw, cg9, rc0, rd6
	set.rd	rd6, 1
	cfx2rc	cfx_ptw, cg8, rc8, rd6
	set.rb	rb4, 0x10000
p4_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	ld.o	rd5, [rb4, 0]
p4_res:
	ld.o	rd7, [rb20, HMON_FRAME_CAUSE_ID]
	REC	rd7
	ld.o	rd7, [rb20, HMON_FRAME_CAUSE_INFO]
	REC	rd7
	cfx2rd	cfx_ptw, cg8, rc4, rd7
	REC	rd7

	DUMP_AND_EXIT	0

	@@ PA0 的 L1 表项必须确定为零（`+loadmem` 逐字节装入）；否则未初始化
	@@ 的 PA RAM 会让 L2 地址随机，PTW 走到「非页表窗口」而不是缺页。
	.section .pt_l1, "a"
	.balign	8
	.dd.o64	0
