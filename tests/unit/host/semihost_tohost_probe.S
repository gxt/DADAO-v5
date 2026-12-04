@@ semihost_tohost_probe.S — `tests/shared/asm/semihost_tohost.inc` 的执行探针
@@ （m19-fpga-005 单元级 mock；不是产品镜像）。
@@
@@ 用 `-defsym PROBE_BAD=1` 选择「SRAM 白名单拒绝」用例：把 SYS_WRITE0 的字符串
@@ 指针设成 `0x1000`（主 SRAM 之外），客户端必须返回 -1 且**不写 tohost**；
@@ 随后用同一客户端做 SYS_EXIT，让宿主读到探针自检结果。
@@
@@ 正常用例：先 SYS_WRITE0 打印 `message`，检查 rd8 == 0，再 SYS_EXIT(0x2a)。
@@ 外部 mock 宿主轮询 tohost/fromhost（Python），逐字段核对命令字与参数块。
@@
@@ `-defsym PROBE_REGS=1`：**寄存器保护**用例 —— 客户端写过的 6 个寄存器
@@ （`rd4`–`rd6`/`rb4`–`rb6`）、返回点 `rb7`、以及不应触碰的 `rb18`/`rb1`（SP）
@@ 全部置哨兵，
@@ 调一次 SYS_WRITE0 后逐个比对（期望值在调用**之后**重新装载，避免同源自比）；
@@ 另查 `rd16`/`rb16` 输入与 `rd8` 返回值。全部保持 ⇒ SYS_EXIT(0x2c)，
@@ 任一不符 ⇒ 0xe1 起的失败码（宿主读到）。

	.include "tests/shared/asm/machine-tiny.inc"
	.include "tests/shared/asm/semihost_tohost.inc"

	.text
	.globl	_start
_start:
.ifdef PROBE_REGS
	set.rd	rd4, 0x1111111111111111
	set.rd	rd5, 0x2222222222222222
	set.rd	rd6, 0x3333333333333333
	set.rd	rd7, 0x4444444444444444
	set.rb	rb4, 0x5555555555555555
	set.rb	rb6, 0x6666666666666666
	set.rb	rb17, 0x7777777777777777
	set.rb	rb18, 0x8888888888888888
	set.rb	rb1, 0x9999999999999999		@@ SP：客户端不得使用/改变（帧在自己段内）
	set.zw	rd16, wp0, 0x0004		@@ SYS_WRITE0
	set.rb	rb16, message
	.globl	regs_call
regs_call:
	SEMI_TOHOST
	.globl	regs_ret
regs_ret:
	br.nz	{rd8}?, [rb0, regs_fail_ret]
	set.rd	rd20, 0x1111111111111111
	br.ne	{rd4, rd20}?, [rb0, regs_fail_4]
	set.rd	rd20, 0x2222222222222222
	br.ne	{rd5, rd20}?, [rb0, regs_fail_5]
	set.rd	rd20, 0x3333333333333333
	br.ne	{rd6, rd20}?, [rb0, regs_fail_6]
	set.rd	rd20, 0x4444444444444444
	br.ne	{rd7, rd20}?, [rb0, regs_fail_7]
	@@ `br.* {rbA, rbB}` 会被汇编器静默编成 rd 形式（同助记符默认 rd 组），
	@@ 故 rb 侧先 `rb2rd` 搬到 rd21 再比。
	rb2rd	{rd21:rd21}, {rb4:rb4}
	set.rd	rd20, 0x5555555555555555
	br.ne	{rd21, rd20}?, [rb0, regs_fail_b4]
	rb2rd	{rd21:rd21}, {rb6:rb6}
	set.rd	rd20, 0x6666666666666666
	br.ne	{rd21, rd20}?, [rb0, regs_fail_b6]
	rb2rd	{rd21:rd21}, {rb17:rb17}
	set.rd	rd20, 0x7777777777777777
	br.ne	{rd21, rd20}?, [rb0, regs_fail_b17]
	rb2rd	{rd21:rd21}, {rb18:rb18}
	set.rd	rd20, 0x8888888888888888
	br.ne	{rd21, rd20}?, [rb0, regs_fail_b18]
	set.zw	rd20, wp0, 0x0004
	br.ne	{rd16, rd20}?, [rb0, regs_fail_16]
	rb2rd	{rd21:rd21}, {rb16:rb16}
	set.rb	rb20, message
	rb2rd	{rd20:rd20}, {rb20:rb20}
	br.ne	{rd21, rd20}?, [rb0, regs_fail_16p]
	set.rd	rd4, 0x000000000000002c		@@ 全部保持（宿主应读到 0x2c）
	jump	[rb0, probe_exit]
regs_fail_ret:
	set.rd	rd4, 0x00eb
	jump	[rb0, probe_exit]
regs_fail_4:
	set.rd	rd4, 0x00e1
	jump	[rb0, probe_exit]
regs_fail_5:
	set.rd	rd4, 0x00e2
	jump	[rb0, probe_exit]
regs_fail_6:
	set.rd	rd4, 0x00e3
	jump	[rb0, probe_exit]
regs_fail_7:
	set.rd	rd4, 0x00e4
	jump	[rb0, probe_exit]
regs_fail_b4:
	set.rd	rd4, 0x00e5
	jump	[rb0, probe_exit]
regs_fail_b6:
	set.rd	rd4, 0x00e6
	jump	[rb0, probe_exit]
regs_fail_b17:
	set.rd	rd4, 0x00e7
	jump	[rb0, probe_exit]
regs_fail_b18:
	set.rd	rd4, 0x00e8
	jump	[rb0, probe_exit]
regs_fail_sp:
	set.rd	rd4, 0x00ec
	jump	[rb0, probe_exit]
regs_fail_16:
	set.rd	rd4, 0x00e9
	jump	[rb0, probe_exit]
regs_fail_16p:
	set.rd	rd4, 0x00ea
	jump	[rb0, probe_exit]
.else
.ifdef PROBE_OUTBLOCK
	@@ 输出块白名单（finding ①，可达 FAIL）：两个非法指针都必须 rd8=-1 且
	@@ 不发请求；一个合法指针必须把 rb5 原值放进参数块 word1（mock 宿主读回）。
	set.zw	rd16, wp0, 0x0030		@@ SYS_ELAPSED
	set.rb	rb16, RAM_BASE + 0x0301	@@ 非 8 B 对齐 ⇒ 拒绝
	SEMI_TOHOST
	set.rd	rd5, -1
	cmp.uo	rd4, rd8, rd5
	br.nz	{rd4}?, [rb0, probe_out_fail]
	set.zw	rd16, wp0, 0x0016		@@ SYS_HEAPINFO
	set.rb	rb16, RAM_BASE + RAM_SIZE - 8	@@ ptr+32 > SRAM_END ⇒ 拒绝
	SEMI_TOHOST
	cmp.uo	rd4, rd8, rd5
	br.nz	{rd4}?, [rb0, probe_out_fail]
	set.zw	rd16, wp0, 0x0030		@@ 合法：8 B 对齐且在块内
	set.rb	rb16, RAM_BASE + 0x0300
	SEMI_TOHOST
	set.rd	rd4, 0x000000000000002d		@@ 两个拒绝 + 一次合法请求（宿主应读到 0x2d）
	jump	[rb0, probe_exit]
probe_out_fail:
	set.rd	rd4, 0x00e2
	jump	[rb0, probe_exit]
.else
.ifdef PROBE_BAD
	set.zw	rd16, wp0, 0x0004		@@ SYS_WRITE0
	set.rb	rb16, 0x0000000000001000	@@ 越界指针（主 SRAM 之外）
	SEMI_TOHOST
	set.rd	rd5, -1
	cmp.uo	rd4, rd8, rd5
	br.z	{rd4}?, [rb0, probe_ok_bad]
	set.rd	rd4, 0x00e1			@@ 白名单未拒绝 ⇒ 失败码
	jump	[rb0, probe_exit]
probe_ok_bad:
	set.rd	rd4, 0x000000000000002b		@@ 白名单拒绝且返回 -1（宿主应读到 0x2b）
	jump	[rb0, probe_exit]
.else
	set.zw	rd16, wp0, 0x0004		@@ SYS_WRITE0
	set.rb	rb16, message
	SEMI_TOHOST
	cmp.uo	rd4, rd8, rd0
	br.z	{rd4}?, [rb0, probe_ok]
	set.rd	rd4, 0x00e1			@@ 返回值不为 0 ⇒ 失败码
	jump	[rb0, probe_exit]
.endif
.endif
.endif
probe_ok:
	set.rd	rd4, 0x000000000000002a		@@ 正常退出码（宿主应读到 0x2a）
probe_exit:
	set.rb	rb16, EXIT_BLOCK
	set.rd	rd5, 0x0000000000020026		@@ ADP_Stopped_ApplicationExit
	st.o	rd5, [rb16, 0]
	st.o	rd4, [rb16, 8]
	set.zw	rd16, wp0, 0x0018		@@ SYS_EXIT
	SEMI_TOHOST
probe_hang:
	swym	0

	.section .rodata
message:
	.asciz	"hello-tohost\n"
