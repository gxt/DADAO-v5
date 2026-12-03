@@ moderows.S — M20 mode-row / shared-face RTL probe (m20-chipyard-003)
@@
@@ 目的：在 Kaiwu-Vast 与 Kaiwu-Tiny RTL 上实测 `DADAO-12 §3.1`–`§3.4` 的
@@ 共有 mode 行（`cg0`–`cg2 rc0`–`rc3`/`rc14`/`rc15`）、`cg3 rc12` 的
@@ `hypv_cg_reg_deleg`，以及 `cfx0`–`cfx3` 的 `cg15 rc2`
@@ `cfx_<monitor>_async_intr_mask`。期望值全部由宿主 `check_moderows.py` 现场
@@ 从 `tests/data/cfx/cfx-register-matrix.tsv` 派生（reset/access/平台列），
@@ 本文件只提供探针输入（写入哨兵）。
@@
@@ 载体：两台机器同一份源，`--defsym MACHINE_TINY=1` 选 Tiny。
@@   * monitor 恒为 `cfx_hmon`（cfx3，两机都有）；
@@   * partner：Vast = `cfx_ptw`（cfx4）、Tiny = `cfx_power`（cfx63）。
@@ body 以 cfx_power/hypv 交付；经 `PERM_MON_OPEN` 让 body（源 cfx = power）
@@ 能访问 partner（其 hypv `cfxreg` 掩码只允许源 hmon）。
@@
@@ 故障观察（与 `m20cfx.S` 同口径）：共享 hmon 固件把 `cg4 rc4` 存进数据页
@@ `HMON_DATA_BASE + 0x00`，再从 `+0x18` 取回落点写 `cg5 rc2`。每次访问前把
@@ 回落点设为访问后的下一条指令、清 cause 槽；访问后读 cause 槽 ⇒ 0 = 成功，
@@ 否则为 `CFXREG`/`CFXPERM` 等编码。这样缺行（CFXREG）时探针仍能跑完并逐槽
@@ 报红，而不是陷入固件重试。
@@
@@ 槽序（81 槽）：每个 cfx 38 槽 ×2 + monitor `cg15 rc2` 5 槽。
@@   读 = 2 槽（cause、值）；写 = 1 槽（cause）。
@@   每 cfx：12 个读（cg0 rc0-3、cg1/cg2 rc0、cg0-2 rc14、cg0-2 rc15）
@@           + cg0 rc14 写 1 / 读回 + cg2 rc15 写 VEC_W / 读回
@@           + cg3 rc12 读 / 写 0 / 读回 + cg0 rc0 写 SENT_A / 读回。

	.include "tests/shared/asm/signature.inc"
	.include "tests/shared/asm/perm_hypv.inc"
	.include "tests/shared/asm/machine-tiny.inc"

	@@ 头区随机器（spec/Kaiwu §1.1）：Tiny 主 SRAM +0x1000/+0x30；
	@@ Vast H 态 hmon mode-SRAM +0x1000/+0x30。
.ifdef	MACHINE_TINY
	.equ	SIG_BUF,  RAM_BASE + 0x1000
	.equ	EXITB,    EXIT_BLOCK
.else
	.equ	SIG_BUF,  HMON_BASE + 0x1000
	.equ	EXITB,    HMON_BASE + 0x30
.endif
	.equ	SIG_SLOTS, 81
	.equ	SENT_A,   0x0123456789abcdef
	.equ	SENT_B,   0xfedcba9876543210
	.equ	VEC_W,    0x0123456789abcfff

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

@@ 访问前清 cause 槽、把回落点设为「访问后下一条」（`aip+16`）。
.macro OBS_ARM
	set.rb	rb20, HMON_DATA_BASE
	set.rd	rd7, 0
	st.o	rd7, [rb20, HMON_FRAME_CAUSE_ID]
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
.endm

@@ 读一行：记 cause + 值（2 槽）。
.macro OBS_READ cfx, cg, rc
	OBS_ARM
	cfx2rd	\cfx, \cg, \rc, rd5
	ld.o	rd7, [rb20, HMON_FRAME_CAUSE_ID]
	REC	rd7
	REC	rd5
.endm

@@ 写一行：记 cause（1 槽）。
.macro OBS_WRITE cfx, cg, rc, reg
	OBS_ARM
	cfx2rc	\cfx, \cg, \rc, \reg
	ld.o	rd7, [rb20, HMON_FRAME_CAUSE_ID]
	REC	rd7
.endm

@@ 一个 cfx 的 mode 面 38 槽（`\cfx` = cfxha 记号）。
.macro PROBE_CFX cfx
	@@ 12 个读：cg0 rc0-rc3（四类同步来源 mask）、cg1/cg2 rc0、
	@@ cg0/cg1/cg2 rc14（switch_run_mode）、cg0/cg1/cg2 rc15（excp_vector）
	OBS_READ	\cfx, cg0, rc0
	OBS_READ	\cfx, cg0, rc1
	OBS_READ	\cfx, cg0, rc2
	OBS_READ	\cfx, cg0, rc3
	OBS_READ	\cfx, cg1, rc0
	OBS_READ	\cfx, cg2, rc0
	OBS_READ	\cfx, cg0, rc14
	OBS_READ	\cfx, cg1, rc14
	OBS_READ	\cfx, cg2, rc14
	OBS_READ	\cfx, cg0, rc15
	OBS_READ	\cfx, cg1, rc15
	OBS_READ	\cfx, cg2, rc15
	@@ user switch_run_mode RW
	set.rd	rd6, 1
	OBS_WRITE	\cfx, cg0, rc14, rd6
	OBS_READ	\cfx, cg0, rc14
	@@ supv excp_vector 写丢低 2 位
	set.rd	rd6, VEC_W
	OBS_WRITE	\cfx, cg2, rc15, rd6
	OBS_READ	\cfx, cg2, rc15
	@@ hypv cg_reg_deleg：复位全 1，写 0 后 bit3 恒 1
	OBS_READ	\cfx, cg3, rc12
	set.rd	rd6, 0
	OBS_WRITE	\cfx, cg3, rc12, rd6
	OBS_READ	\cfx, cg3, rc12
	@@ user cfxtrap mask RW
	set.rd	rd6, SENT_A
	OBS_WRITE	\cfx, cg0, rc0, rd6
	OBS_READ	\cfx, cg0, rc0
.endm

	.text
	.globl	_start
_start:
	@@ body（源 cfx = power）先经 monitor 放行 partner 的 hypv 源掩码。
	.ifdef	MACHINE_TINY
	PERM_MON_OPEN	perm_tiny
	.else
	PERM_MON_OPEN	perm_vast
	.endif
	jump	[rb0, body]

	.balign	4
	.ifdef	MACHINE_TINY
perm_tiny:
	PERM_OPEN	cfx63
	.else
perm_vast:
	PERM_OPEN	cfx4
	.endif
	PERM_MON_CLOSE

body:
	SIG_BEGIN	SIG_BUF, SIG_SLOTS
	PROBE_CFX	cfx3
	.ifdef	MACHINE_TINY
	PROBE_CFX	cfx63
	.else
	PROBE_CFX	cfx4
	.endif

	@@ cfx_hmon cg15 rc2 async_intr_mask（复位全 1、RW）
	OBS_READ	cfx3, cg15, rc2
	set.rd	rd6, SENT_B
	OBS_WRITE	cfx3, cg15, rc2, rd6
	OBS_READ	cfx3, cg15, rc2

	DUMP_AND_EXIT	0
