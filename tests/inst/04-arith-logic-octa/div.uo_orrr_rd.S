@@ id：div.uo_orrr_rd.S — div.uo orrr
@@ 语义：rdHB ← rdHC ÷ rdHD（无符号，向零截断）；**÷0 ⇒ 全 1**；无无符号溢出
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联； 双目的用例高半 `__VERIFY_RD` + 低半 `__CHECK_RD`（两条断言共用点号）。

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/04-arith-logic-octa/04-arith-logic-octa.inc"

	__TEST_BEGIN

	@@ rd5 = rd6 / rd7 的规范编码字直接执行（钉 mask/value）
	@@ 规范编码字 0x40E05187（opc<<24 | ha<<18 | rd5<<12 | rd6<<6 | rd7）
	set.rd	rd5, 0x0000000000000000
	set.rd	rd6, 0x0000000000000064
	set.rd	rd7, 0x0000000000000007
	.dd.t32	0x40E05187
	__CHECK_RD   1, rd5, 0x000000000000000E

	@@ 最高寄存器三字段（rd63）的编码字（字段边界）
	@@ 规范编码字 0x40E3F042（opc<<24 | ha<<18 | rd63<<12 | rd1<<6 | rd2）
	set.rd	rd63, 0x0000000000000000
	set.rd	rd1, 0xFFFFFFFFFFFFFFFF
	set.rd	rd2, 0x0000000000000001
	.dd.t32	0x40E3F042
	__CHECK_RD   2, rd63, 0xFFFFFFFFFFFFFFFF

	@@ 100 / 7 = 14（截断）
	TEST_AR_ORRR         3, div.uo, rd5, 0x0000000000000000, rd6, 0x0000000000000064, rd7, 0x0000000000000007, 0x000000000000000E

	@@ 1 / 1 = 1
	TEST_AR_ORRR         4, div.uo, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000001, rd7, 0x0000000000000001, 0x0000000000000001

	@@ 0 / 7 = 0
	TEST_AR_ORRR         5, div.uo, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000000, rd7, 0x0000000000000007, 0x0000000000000000

	@@ 7 / 8 = 0（向零截断）
	TEST_AR_ORRR         6, div.uo, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000007, rd7, 0x0000000000000008, 0x0000000000000000

	@@ rd0 作被除数：0 / 7 = 0
	TEST_AR_ORRR         7, div.uo, rd5, 0xFFFFFFFFFFFFFFFF, rd0, 0x0000000000000000, rd7, 0x0000000000000007, 0x0000000000000000

	@@ 除数为 0 ⇒ 全 1（定值，不触发异常）
	TEST_AR_ORRR         8, div.uo, rd5, 0x0000000000000000, rd6, 0x0000000000000064, rd7, 0x0000000000000000, 0xFFFFFFFFFFFFFFFF

	@@ max / 1 = max
	TEST_AR_ORRR         9, div.uo, rd6, 0x0000000000000000, rd7, 0xFFFFFFFFFFFFFFFF, rd8, 0x0000000000000001, 0xFFFFFFFFFFFFFFFF

	@@ max / 2 = 0x7FFF..F
	TEST_AR_ORRR        10, div.uo, rd6, 0x0000000000000000, rd7, 0xFFFFFFFFFFFFFFFF, rd8, 0x0000000000000002, 0x7FFFFFFFFFFFFFFF

	@@ 1 / max = 0
	TEST_AR_ORRR        11, div.uo, rd6, 0xFFFFFFFFFFFFFFFF, rd7, 0x0000000000000001, rd8, 0xFFFFFFFFFFFFFFFF, 0x0000000000000000

	@@ max / max = 1
	TEST_AR_ORRR        12, div.uo, rd6, 0x0000000000000000, rd7, 0xFFFFFFFFFFFFFFFF, rd8, 0xFFFFFFFFFFFFFFFF, 0x0000000000000001

	@@ 目的=源C（原地）
	TEST_AR_ORRR        13, div.uo, rd9, 0x0000000000000064, rd9, 0x0000000000000064, rd10, 0x0000000000000007, 0x000000000000000E

	@@ 目的=源D（原地）
	TEST_AR_ORRR        14, div.uo, rd9, 0x0000000000000007, rd10, 0x0000000000000064, rd9, 0x0000000000000007, 0x000000000000000E

	@@ 两源同名 ⇒ 1
	TEST_AR_ORRR        15, div.uo, rd9, 0x0000000000000000, rd11, 0x0000000000003039, rd11, 0x0000000000003039, 0x0000000000000001

	@@ ==== m20-testcases-011 追补：无符号视角（同一位型与 div.so 对照）====
	@@ 0xFFFF…F9 按无符号 = 2^64−7，除以 2 = 0x7FFF…FC（div.so 同操作数为 -3）。
	TEST_AR_ORRR        16, div.uo, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFFF9, rd7, 0x0000000000000002, 0x7FFFFFFFFFFFFFFC

	@@ 商余关系（无符号）：a=2^64−3、b=11 ⇒ q=0x1745D1745D1745D1、r=2。
	TEST_AR_DIVREM_REL  17, div.uo, rem.uo, 0xFFFFFFFFFFFFFFFD, 0x000000000000000B, 0x1745D1745D1745D1, 0x0000000000000002

	@@ 除数为 rd0（源读 0 ⇒ 除零定值全 1）：被除数最高位为 1 也不改变定值。
	TEST_AR_ORRR        18, div.uo, rd5, 0x0000000000000000, rd6, 0x8000000000000000, rd0, 0x0000000000000000, 0xFFFFFFFFFFFFFFFF

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ dst_rd0：目的 rd0 ⇒ ILLI
	TEST_FAULT_ALU3     19, div.uo, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
