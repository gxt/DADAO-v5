@@ smon.body.S — `arch-smon-001/002` 的 supv body（QEMU/gem5 载体）
@@
@@ 运行模式环境（进入 supv、权限准备、栈）在 `tdd/arch/common/env-smon/env.S`；
@@ 本文件在 supv 里把共享 S 探针（`smon_probe.inc`）拷到 smon SRAM 入口
@@ `SMON_BASE+0x2000`、异常处理拷到 `+0x2800`，然后 `trap cfx_smon, 0`
@@ （cfx_smon 的 supv 行 `switch_run_mode`/`excp_vector`）进入 S 态探针。

	.include "tdd/shared/asm/signature.inc"

	.section .bodycode,"ax",@progbits
	.globl	test_body
test_body:
	@@ 拷主探针（0x800 B = 256 octas）到 SMON_ENTRY。
	set.rb	rb4, s_probe_start
	rb2rd	rd20, rb4, 1
	set.rb	rb5, SMON_ENTRY
	set.rd	rd21, 256
	.balign	4
body_cp1:
	ld.o	rd22, [rb4, 0]
	st.o	rd22, [rb5, 0]
	add.si	rb4, 8
	add.si	rb5, 8
	add.si	rd21, -1
	br.nz	{rd21}?, [rb0, body_cp1]

	@@ 拷异常处理（0x400 B = 128 octas）到 SMON_HND。
	set.rb	rb4, s_handler_start
	rb2rd	rd20, rb4, 1
	set.rb	rb5, SMON_HND
	set.rd	rd21, 128
body_cp2:
	ld.o	rd22, [rb4, 0]
	st.o	rd22, [rb5, 0]
	add.si	rb4, 8
	add.si	rb5, 8
	add.si	rd21, -1
	br.nz	{rd21}?, [rb0, body_cp2]

	@@ 安装 cfx_smon 的 S 态向量（supv 行），再 trap cfx_smon 进入 S 态。
	set.rd	rd6, 2
	cfx2rc	cfx_smon, cg2, rc14, rd6
	set.rd	rd6, SMON_ENTRY
	cfx2rc	cfx_smon, cg2, rc15, rd6
	@@ 记录 S 探针返回点（escape cfx_smon 回到本 body）。
	set.rb	rb2, body_after_smon
	rb2rd	rd6, rb2, 1
	set.rb	rb4, SMON_RET
	st.o	rd6, [rb4, 0]
	trap	cfx_smon, 0
	swym	0
body_after_smon:
	@@ escape cfx_smon 返回（supv / cfx_hmon）：输出签名并退出。
.if	TBOARD
__body_spin:
	jump	[rb0, __body_spin]
.else
	set.rd	rd5, SMON_CASE
	.if	SMON_CASE == 1
	SIG_DUMP SMON_SIG, 34
	.else
	SIG_DUMP SMON_SIG, 11
	.endif
	set.rb	rb16, SMON_EXITB
	set.rd	rd6, 0x20026
	st.o	rd6, [rb16, 0]
	st.o	rd0, [rb16, 8]
	set.zw	rd16, wp0, 0x18
	trap	cfx_hmon, 0x3FF18
	swym	0
.endif

	.balign	8
	.include "tdd/arch/smon/smon_probe.inc"
