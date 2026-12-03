@@ semihost_tohost_probe.S — `tests/shared/asm/semihost_tohost.inc` 的执行探针
@@ （m19-fpga-005 单元级 mock；不是产品镜像）。
@@
@@ 用 `-defsym PROBE_BAD=1` 选择「SRAM 白名单拒绝」用例：把 SYS_WRITE0 的字符串
@@ 指针设成 `0x1000`（主 SRAM 之外），客户端必须返回 -1 且**不写 tohost**；
@@ 随后用同一客户端做 SYS_EXIT，让宿主读到探针自检结果。
@@
@@ 正常用例：先 SYS_WRITE0 打印 `message`，检查 rd8 == 0，再 SYS_EXIT(0x2a)。
@@ 外部 mock 宿主轮询 tohost/fromhost（Python），逐字段核对命令字与参数块。

	.include "tests/shared/asm/machine-tiny.inc"
	.include "tests/shared/asm/semihost_tohost.inc"

	.text
	.globl	_start
_start:
.ifdef PROBE_BAD
	set.zw	rd16, wp0, 0x0004		@@ SYS_WRITE0
	set.rb	rb16, 0x0000000000001000	@@ 越界指针（主 SRAM 之外）
	call	[rb0, __semi_tohost]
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
	call	[rb0, __semi_tohost]
	cmp.uo	rd4, rd8, rd0
	br.z	{rd4}?, [rb0, probe_ok]
	set.rd	rd4, 0x00e1			@@ 返回值不为 0 ⇒ 失败码
	jump	[rb0, probe_exit]
.endif
probe_ok:
	set.rd	rd4, 0x000000000000002a		@@ 正常退出码（宿主应读到 0x2a）
probe_exit:
	set.rb	rb16, EXIT_BLOCK
	set.rd	rd5, 0x0000000000020026		@@ ADP_Stopped_ApplicationExit
	st.o	rd5, [rb16, 0]
	st.o	rd4, [rb16, 8]
	set.zw	rd16, wp0, 0x0018		@@ SYS_EXIT
	call	[rb0, __semi_tohost]
probe_hang:
	swym	0

	.section .rodata
message:
	.asciz	"hello-tohost\n"
