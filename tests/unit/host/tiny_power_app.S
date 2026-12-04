@@ tiny_power_app.S — 放核握手探针的最小应用（m19-fpga-005 单元 mock）。
@@ 只做 SYS_EXIT(0)；与仿真默认路径相同（trap/DPI），用来证明
@@ 「power 握手满足后确实到达 ENTRY 并执行应用」。

	.include "tests/shared/asm/machine-tiny.inc"

	.text
	.globl	_start
_start:
	set.rb	rb16, EXIT_BLOCK
	set.rd	rd5, 0x0000000000020026
	st.o	rd5, [rb16, 0]
	st.o	rd0, [rb16, 8]
	set.zw	rd16, wp0, 0x0018
	trap	cfx_hmon, 0x3FF00
	swym	0
