@@ id：trap_semihosting.S — semihosting 通路（`trap cfx_hmon, 0x3FFxx`）
@@ 语义：semihosting 通路（`trap cfx_hmon, 0x3FFxx`）
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ semihosting 控制台与签名流在四方实现里是**同一 chardev**（QEMU `-semihosting-config chardev=semi`、gem5 `--console-out`、chipyard `+semiout`）， 非空 SYS_WRITE0 输出会前插到签名流、破坏「长度 = 8 × 槽数」的判据 ⇒ 本文件的 WRITE0 用 NUL 字符串（输出 0 字节）；输出腿由 host 侧「流仍恰为 5×8 = 40 B」判。
@@ 非 `cfx_hmon`（如 cfx0）落在 0x3FF00–0x3FFFF 时 `contract-semihosting §1` 判「非 semihosting ⇒ Tiny ILLI」，但当前 QEMU（`immu18 >= 0x3FF00` 即短路）/ gem5 / chipyard（`isSemi := imm18(17,8) === 0x3FF`）仍与 cfxha 无关 ⇒ 该反向断言四方必红；待实现收口后另立一槽。
@@ FPGA 形态经 hmon 转发，依赖 `m19-chipyard-024` 的 bitstream；本任务先做 四方仿真，板级标「待 fpga-010」。`DADAO_SEMIHOST_TOHOST` 构建下调用点走 `SEMI_TOHOST`（1 条 4 B `jump`，与 `trap` 同宽），IP 差与哨兵断言不变。

	.include "tests/inst/macros/inst_test.inc"

@@ 服务号（`contract-semihosting §3`）
	.equ	SYS_WRITE0,     0x04
	.equ	SYS_ISERROR,    0x08
	.equ	SYS_SYNCCACHE,  0x19

@@ 数据区（TEST_DATA 零区；每例独立 8 B 数据单元）
	.equ	SEMI_STR0,      TEST_DATA + 0x500   @@ NUL 字符串（SYS_WRITE0 ⇒ 输出 0 字节）
	.equ	SEMI_BLK0,      TEST_DATA + 0x510   @@ SYS_ISERROR 状态字 = 0
	.equ	SEMI_BLK1,      TEST_DATA + 0x520   @@ SYS_ISERROR 状态字 = -1
	.equ	SEMI_FRAME_SENT, 0x53454D4953454D49 @@ 'SEMISEMI'：hmon 帧未被改写的哨兵

	__TEST_BEGIN

	@@ 参数块与 hmon 帧哨兵（准备段，不计检查点）
	set.rb	rb20, HMON_DATA_BASE
	set.rd	rd9, SEMI_FRAME_SENT
	st.o	rd9, [rb20, HMON_FRAME_CAUSE_ID]
	st.o	rd9, [rb20, HMON_FRAME_CAUSE_INFO]
	set.rb	rb5, SEMI_BLK0
	set.rd	rd6, 0
	st.o	rd6, [rb5, 0]
	set.rb	rb5, SEMI_BLK1
	set.rd	rd6, -1
	st.o	rd6, [rb5, 0]

	@@ ---- semantic：SYS_SYNCCACHE（无返回）经 tag 0x3FF00；不进向量、返回 trap+4 ----
__case1:
	set.zw	rd16, wp0, SYS_SYNCCACHE
	set.rb	rb16, 0
	aip.si	rb18, 0
.ifdef	DADAO_SEMIHOST_TOHOST
	SEMI_TOHOST
.else
	trap	cfx_hmon, 0x3FF00
.endif
	aip.si	rb19, 0
	sub.o	rd2, rb19, rb18
	__CHECK_RD	1, rd2, 0x0000000000000008
	__VERIFY_MEM	1, HMON_DATA_BASE, HMON_FRAME_CAUSE_ID, SEMI_FRAME_SENT
	__VERIFY_MEM	1, HMON_DATA_BASE, HMON_FRAME_CAUSE_INFO, SEMI_FRAME_SENT

	@@ ---- semantic：SYS_ISERROR（有返回）参数块 = 0 ⇒ rd8 = 0；服务号在 rd16 ----
@@ tag 低字节 = 0（与 SYS_ISERROR = 8 不同）⇒ 若按 immu18[7:0] 取号必错。
__case2:
	set.rd	rd8, 0x0BADBADBADBADBAD
	set.zw	rd16, wp0, SYS_ISERROR
	set.rb	rb16, SEMI_BLK0
.ifdef	DADAO_SEMIHOST_TOHOST
	SEMI_TOHOST
.else
	trap	cfx_hmon, 0x3FF00
.endif
	__CHECK_RD	2, rd8, 0x0000000000000000

	@@ ---- semantic：SYS_ISERROR 参数块 = -1 ⇒ rd8 = 1（参数块经 rb16 读取）----
__case3:
	set.rd	rd8, 0x0BADBADBADBADBAD
	set.zw	rd16, wp0, SYS_ISERROR
	set.rb	rb16, SEMI_BLK1
.ifdef	DADAO_SEMIHOST_TOHOST
	SEMI_TOHOST
.else
	trap	cfx_hmon, 0x3FF00
.endif
	__CHECK_RD	3, rd8, 0x0000000000000001

	@@ ---- boundary：immu18 = 0x3FF00（下界）；SYS_WRITE0 空串（无返回）----
__case4:
	set.rd	rd9, 0
	set.zw	rd16, wp0, SYS_WRITE0
	set.rb	rb16, SEMI_STR0
.ifdef	DADAO_SEMIHOST_TOHOST
	SEMI_TOHOST
.else
	trap	cfx_hmon, 0x3FF00
.endif
	set.rd	rd9, 0x53454D4934
	__CHECK_RD	4, rd9, 0x53454D4934

	@@ ---- boundary：immu18 = 0x3FFFF（上界）；tag 低字节 0xFF、服务号仍取 rd16 ----
__case5:
	set.rd	rd9, 0
	set.zw	rd16, wp0, SYS_SYNCCACHE
	set.rb	rb16, 0
.ifdef	DADAO_SEMIHOST_TOHOST
	SEMI_TOHOST
.else
	trap	cfx_hmon, 0x3FFFF
.endif
	set.rd	rd9, 0x53454D4935
	__CHECK_RD	5, rd9, 0x53454D4935
	__VERIFY_MEM	5, HMON_DATA_BASE, HMON_FRAME_CAUSE_ID, SEMI_FRAME_SENT

	__TEST_END

	__TEST_SECTIONS
