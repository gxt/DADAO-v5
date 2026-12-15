@@ umon_mode_regs_rtl.S — `arch-umon-011` 的 RTL（chipyard WumingVastConfig）
@@ 承载外壳。
@@
@@ 同一份 body（`umon_mode_regs.body.S`）在 hmon/smon/umon 三模式下各跑一次，
@@ 签名期望由 `common/check_mode_env.py` 现场派生。与 QEMU/gem5 的差异只在交付
@@ 起点与运行模式进入方式：
@@   * RTL 平台以 cfx_power（或 cfx_hmon）/hypv 交付 ENTRY；先 `trap cfx_hmon`
@@     进入 cfx_hmon/hypv（源 cfx = cfx_hmon，与 QEMU step5 的交付源一致），
@@     再把平台 hmon 向量还原为 `HMON_BASE`。
@@   * smon/umon：写 `cfx_hmon` 的 hypv 行向量/切换值后 `trap cfx_hmon`；
@@     收尾经该模式的 cfx_hmon 行回到 hypv，输出签名并 SYS_EXIT。
@@   * supv 访问 cfx_umon 受 `cg3 rc12` 授权约束：进入前写 8（只留 bit3=1）。

	.include "signature.inc"

	.ifndef	ENV_SIG_BUF
	.equ	ENV_SIG_BUF,   0x0fff00001000
	.endif
	.ifndef	ENV_SIG_SLOTS
	.equ	ENV_SIG_SLOTS, 20
	.endif
	.ifndef	HMON_BASE
	.equ	HMON_BASE,     0x0fff00000000
	.endif
	.ifndef	EXITB
	.equ	EXITB,         HMON_BASE + 0x30
	.endif
	.ifndef	TMODE
	.equ	TMODE,         3		@@ 3=hmon/hypv、2=smon/supv、0=umon/user
	.endif

	.text
	.globl	_start
_start:
	set.rb	rb1, HMON_BASE + 0x10000

	@@ 进入 cfx_hmon/hypv（交付源可能是 cfx_power 或 cfx_hmon）。
	set.rb	rb2, rtl_entered
	rb2rd	rd6, rb2, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd6
	set.rd	rd6, 3
	cfx2rc	cfx_hmon, cg3, rc14, rd6
	trap	cfx_hmon, 0
	swym	0

rtl_entered:
	@@ 平台 hmon 处理程序入口还原（之后的同步异常仍归平台固件）。
	set.rb	rb2, HMON_BASE
	rb2rd	rd6, rb2, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd6

	@@ cfx_umon 的 supv 访问授权：整组开放（唯一置位为恒 1 的 bit3）。
	set.rd	rd6, 8
	cfx2rc	cfx_umon, cg3, rc12, rd6

	set.rb	rb6, tail
	.if	TMODE == 3
	set.rb	rb2, test_body
	jump	[rb2, rd0, 0]
	.else
	.if	TMODE == 2
	.equ	CMODE_IDX, 2
	.equ	CMODE_VAL, 2
	.else
	.equ	CMODE_IDX, 0
	.equ	CMODE_VAL, 0
	.endif

	@@ 该模式行：收尾 trap cfx_hmon 回 hypv。
	set.rb	rb2, hypv_exit
	rb2rd	rd6, rb2, 1
	.if	CMODE_IDX == 2
	cfx2rc	cfx_hmon, cg2, rc15, rd6
	.else
	cfx2rc	cfx_hmon, cg0, rc15, rd6
	.endif
	set.rd	rd6, 3
	.if	CMODE_IDX == 2
	cfx2rc	cfx_hmon, cg2, rc14, rd6
	.else
	cfx2rc	cfx_hmon, cg0, rc14, rd6
	.endif

	@@ hypv 行：进入目标模式。
	set.rb	rb2, test_body
	rb2rd	rd6, rb2, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd6
	set.rd	rd6, CMODE_VAL
	cfx2rc	cfx_hmon, cg3, rc14, rd6
	trap	cfx_hmon, 0
	swym	0
	.endif

tail:
	.if	TMODE != 3
	trap	cfx_hmon, 0
	swym	0
	.endif

hypv_exit:
	@@ 还原平台 hmon 向量后再做 semihosting 输出。
	set.rb	rb2, HMON_BASE
	rb2rd	rd6, rb2, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd6
	SIG_DUMP ENV_SIG_BUF, ENV_SIG_SLOTS
	set.rb	rb16, EXITB
	set.rd	rd4, 0x00020026
	st.o	rd4, [rb16, 0]
	st.o	rd0, [rb16, 8]
	set.zw	rd16, wp0, 0x18
	trap	cfx_hmon, 0x3FF18
	swym	0
