@@ trap_semihosting.S — semihosting 通路（`trap cfx_hmon, 0x3FFxx`）
@@ 大类：00-isa-design（**非 opcode 身份载体**：semihosting 是 `trap` 的交付形态，
@@   不是一条独立指令；索引 id 见 `tests/inst.yaml` 与 `NON_ID_CARRIERS`）
@@ 规范（真源，期望值全部由此派生，不从实现反推）：
@@   * `contract-semihosting §1`：入口判定 = `cfxha == 3`（`cfx_hmon`）**且**
@@     `immu18[17:8] == 0x3FF`（0x3FF00–0x3FFFF）；`immu18[7:0]` 不携带服务号；
@@   * `contract-semihosting §2`：服务号 → `rd16`、参数块指针 → `rb16`、返回值 → `rd8`；
@@   * `contract-semihosting §4`：仿真形态译码短路、**不进入异常向量**，完成后
@@     前移 IP 到 `trap + 4`；FPGA 形态经 hmon 转发、效果同为 `trap + 4`；
@@   * `spec/Kaiwu §5.1`/`§5.2`/`§5.4`：统一写法 `trap cfx_hmon, 0x3FF00`。
@@ 覆盖（链例 5）：
@@   * 不进异常向量 + 返回 `trap + 4`：trap 前把 hmon 数据页 `cause_id`/`cause_info`
@@     写成哨兵，trap 后二者必须不变（真进了向量会被固件改写）；IP 用两条 `aip.si`
@@     夹住 `trap` ⇒ 差值 8（4 B trap + 4 B 后一条 aip）⇒ 落点恰为 `trap + 4`；
@@   * 服务号取 `rd16`：tag 低字节与 `rd16` 故意不同（0x3FF00 + `rd16`=ISERROR；
@@     0x3FFFF + `rd16`=SYNCCACHE），仍按 `rd16` 选服务；
@@   * 参数块 `rb16`：SYS_ISERROR 读 `rb16` 指向的 8 B 状态字（0 ⇒ 返回 0；-1 ⇒ 返回 1）；
@@   * 返回值 `rd8`：有返回服务逐字节比对 0/1（trap 前预置 0xBAD… 排除「未写」）；
@@     无返回服务（SYS_WRITE0 空串 / SYS_SYNCCACHE）只断言返回点，**不**假定 `rd8`
@@     值（`contract-semihosting §3` 未定义无返回服务的 `rd8`）；
@@   * 服务：SYS_WRITE0(0x04，无返回) / SYS_ISERROR(0x08，有返回) / SYS_SYNCCACHE(0x19，无返回)；
@@   * 边界：immu18 = 0x3FF00（下界）与 0x3FFFF（上界）各一条。
@@ 输出腿的口径：semihosting 控制台与签名流在四方实现里是**同一 chardev**（QEMU
@@   `-semihosting-config chardev=semi`、gem5 `--console-out`、chipyard `+semiout`），
@@   非空 SYS_WRITE0 输出会前插到签名流、破坏「长度 = 8 × 槽数」的判据 ⇒ 本文件的
@@   WRITE0 用 NUL 字符串（输出 0 字节）；输出腿由 host 侧「流仍恰为 5×8 = 40 B」判。
@@ GAP（不构造用例，见任务书完成区）：非 `cfx_hmon`（如 cfx0）落在 0x3FF00–0x3FFFF 时
@@   `contract-semihosting §1` 判「非 semihosting ⇒ Tiny ILLI」，但当前 QEMU（`immu18 >=
@@   0x3FF00` 即短路）/ gem5 / chipyard（`isSemi := imm18(17,8) === 0x3FF`）仍与 cfxha
@@   无关 ⇒ 该反向断言四方必红；待实现收口后另立一槽。
@@ 板级：FPGA 形态经 hmon 转发，依赖 `m19-chipyard-024` 的 bitstream；本任务先做
@@   四方仿真，板级标「待 fpga-010」。`DADAO_SEMIHOST_TOHOST` 构建下调用点走
@@   `SEMI_TOHOST`（1 条 4 B `jump`，与 `trap` 同宽），IP 差与哨兵断言不变。
@@ 失败点号 = 用例序号 = `SYS_EXIT` 参数（`spec/Kaiwu`）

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
