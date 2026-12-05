@@ id：trap_semihosting.S — semihosting 通路（`trap cfx_hmon, 0x3FFxx`）
@@ 语义：semihosting 通路（`trap cfx_hmon, 0x3FFxx`）
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ semihosting 控制台与签名流在四方实现里是**同一 chardev**（QEMU `-semihosting-config chardev=semi`、gem5 `--console-out`、chipyard `+semiout`）， 非空 SYS_WRITE0 输出会前插到签名流、破坏「长度 = 8 × 槽数」的判据 ⇒ 本文件的 WRITE0 用 NUL 字符串（输出 0 字节）；输出腿由 host 侧「流仍恰为 5×8 = 40 B」判。
@@ 非 `cfx_hmon`（如 cfx0）落在 0x3FF00–0x3FFFF 时 `contract-semihosting §1` 判「非 semihosting ⇒ 一般 trap（Tiny：cfx0 未实现 ⇒ ILLI）」；`m19-integ-005` 已把 IDL/QEMU/gem5/chipyard 四处统一为 `cfxha==3 && immu18[17:8]==0x3FF`，反向槽（故障例 6）走 ILLI 落点、与正向 1–5 槽分开。
@@ 交付形态（`contract-semihosting §1/§4`）：chipyard 仿真与 FPGA 走同一条真实路径
@@ （`trap` → cfx_hmon 向量 → hmon 固件 tohost 应答），QEMU/gem5 在模拟器内直接应答。
@@ 调用点因此永远发原始 `trap`；帧断言按**运行期**区分：hmon 路径把
@@ `cause_id`/`cause_info` 写成 CFXTRAP + 指令编码，模拟器直接应答时帧保持哨兵
@@ `SEMI_FRAME_SENT`（`DADAO_SEMIHOST_VIA_HMON` 编译开关已删除，m19-chipyard-030）。

	.include "tests/inst/macros/inst_test.inc"

@@ 服务号（`contract-semihosting §3`）
	.equ	SYS_WRITE0,     0x04
	.equ	SYS_ISERROR,    0x08
	.equ	SYS_SYNCCACHE,  0x19

@@ 数据区（TEST_DATA 零区；每例独立 8 B 数据单元）
	.equ	SEMI_STR0,      TEST_DATA + 0x500   @@ NUL 字符串（SYS_WRITE0 ⇒ 输出 0 字节）
	.equ	SEMI_BLK0,      TEST_DATA + 0x510   @@ SYS_ISERROR 状态字 = 0
	.equ	SEMI_BLK1,      TEST_DATA + 0x520   @@ SYS_ISERROR 状态字 = -1
	.equ	SEMI_FRAME_SENT, 0x53454D4953454D49 @@ 'SEMISEMI'：仿真形态的「hmon 帧未被改写」哨兵

@@ 调用点：仿真的 chipyard 与 QEMU/gem5、以及 FPGA 板级都发原始 `trap`。
@@ `DADAO_SEMIHOST_TOHOST` 只提供板上签名/退出客户端，不再参与本用例的形态选择。
.macro	SEMI_CALL tag
	trap	cfx_hmon, \tag
.endm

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

	@@ ---- semantic：SYS_SYNCCACHE（无返回）经 tag 0x3FF00；均返回 trap+4
	@@ chipyard/FPGA 进 hmon 向量，帧被写成 CFXTRAP + 指令编码；QEMU/gem5 直接
	@@ 应答，帧保持哨兵 ⇒ 运行期只对 hmon 路径断言帧 ----
__case1:
	set.zw	rd16, wp0, SYS_SYNCCACHE
	set.rb	rb16, 0
	aip.si	rb18, 0
	SEMI_CALL	0x3FF00
	aip.si	rb19, 0
	sub.o	rd2, rb19, rb18
	__CHECK_RD	1, rd2, 0x0000000000000008
	set.rb	rb21, HMON_DATA_BASE + HMON_FRAME_CAUSE_ID
	ld.o	rd21, [rb21, 0]
	set.rd	rd20, SEMI_FRAME_SENT
	br.eq	{rd20, rd21}?, [rb0, __semi_frame1_ok]
	set.rd	rd20, 0x1
	br.ne	{rd20, rd21}?, [rb0, __semi_frame1_fail]
	ld.o	rd21, [rb21, HMON_FRAME_CAUSE_INFO]
	set.rd	rd20, 0x7F0FFF00
	br.eq	{rd20, rd21}?, [rb0, __semi_frame1_ok]
__semi_frame1_fail:
	__EXIT	1
__semi_frame1_ok:

	@@ ---- semantic：SYS_ISERROR（有返回）参数块 = 0 ⇒ rd8 = 0；服务号在 rd16 ----
@@ tag 低字节 = 0（与 SYS_ISERROR = 8 不同）⇒ 若按 immu18[7:0] 取号必错。
__case2:
	set.rd	rd8, 0x0BADBADBADBADBAD
	set.zw	rd16, wp0, SYS_ISERROR
	set.rb	rb16, SEMI_BLK0
	SEMI_CALL	0x3FF00
	__CHECK_RD	2, rd8, 0x0000000000000000

	@@ ---- semantic：SYS_ISERROR 参数块 = -1 ⇒ rd8 = 1（参数块经 rb16 读取）----
__case3:
	set.rd	rd8, 0x0BADBADBADBADBAD
	set.zw	rd16, wp0, SYS_ISERROR
	set.rb	rb16, SEMI_BLK1
	SEMI_CALL	0x3FF00
	__CHECK_RD	3, rd8, 0x0000000000000001

	@@ ---- boundary：immu18 = 0x3FF00（下界）；SYS_WRITE0 空串（无返回）----
__case4:
	set.rd	rd9, 0
	set.zw	rd16, wp0, SYS_WRITE0
	set.rb	rb16, SEMI_STR0
	SEMI_CALL	0x3FF00
	set.rd	rd9, 0x53454D4934
	__CHECK_RD	4, rd9, 0x53454D4934

	@@ ---- boundary：immu18 = 0x3FFFF（上界）；tag 低字节 0xFF、服务号仍取 rd16 ----
__case5:
	set.rd	rd9, 0
	set.zw	rd16, wp0, SYS_SYNCCACHE
	set.rb	rb16, 0
	SEMI_CALL	0x3FFFF
	set.rd	rd9, 0x53454D4935
	__CHECK_RD	5, rd9, 0x53454D4935
	set.rb	rb21, HMON_DATA_BASE + HMON_FRAME_CAUSE_ID
	ld.o	rd21, [rb21, 0]
	set.rd	rd20, SEMI_FRAME_SENT
	br.eq	{rd20, rd21}?, [rb0, __semi_frame5_ok]
	set.rd	rd20, 0x1
	br.eq	{rd20, rd21}?, [rb0, __semi_frame5_ok]
	__EXIT	5
__semi_frame5_ok:

	__TEST_END

	@@ ---- 反向槽（故障例 6）：非 `cfx_hmon` 落 semihosting tag 窗口 ⇒ 一般 trap ----
	@@ `trap cfx_umon, 0x3FF00`（编码 0x7F03FF00）：cfxha=0 未实现 ⇒ Tiny ILLI，
	@@ 故障链落点核 one-hot `0x0100` 后正常收尾。若某平台仍只看 immu18（不看
	@@ cfxha）⇒ 短路成 semihosting、跳过落点 ⇒ 执行本体的 `__EXIT 6`，判红。
	@@ 槽位/失败点号与正向槽 1–5 分开（正向槽值见 case-ledger 的 5 条 `__CHECK_*`）。
	TEST_FAULT_ENC  6, ILLI, 0x7F03FF00, rb12, TEST_DATA, rd11, 0

	__TEST_SECTIONS
