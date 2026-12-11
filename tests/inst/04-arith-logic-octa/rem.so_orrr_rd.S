@@ id：rem.so_orrr_rd.S — rem.so orrr
@@ 语义：rdHB ← rdHC mod rdHD（有符号，余数符号 = 被除数）；**÷0 ⇒ 被除数**；INT64_MIN mod −1 ⇒ 0
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/04-arith-logic-octa/04-arith-logic-octa.inc"

	__TEST_BEGIN

	@@ rd5 = rd6 rem rd7 的规范编码字直接执行（钉 mask/value）
	@@ 规范编码字 0x40EC5187（opc<<24 | ha<<18 | rd5<<12 | rd6<<6 | rd7）
	set.rd	rd5, 0x0000000000000000
	set.rd	rd6, 0x0000000000000064
	set.rd	rd7, 0x0000000000000007
	.dd.t32	0x40EC5187
	__CHECK_RD   1, rd5, 0x0000000000000002

	@@ 最高寄存器三字段（rd63）的编码字（字段边界）
	@@ 规范编码字 0x40EFF042（opc<<24 | ha<<18 | rd63<<12 | rd1<<6 | rd2）
	set.rd	rd63, 0x0000000000000000
	set.rd	rd1, 0xFFFFFFFFFFFFFFFF
	set.rd	rd2, 0x0000000000000001
	.dd.t32	0x40EFF042
	__CHECK_RD   2, rd63, 0x0000000000000000

	@@ 100 rem 7 = 2
	TEST_AR_ORRR         3, rem.so, rd5, 0x0000000000000000, rd6, 0x0000000000000064, rd7, 0x0000000000000007, 0x0000000000000002

	@@ -100 rem 7 = -2（余数符号 = 被除数）
	TEST_AR_ORRR         4, rem.so, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFF9C, rd7, 0x0000000000000007, 0xFFFFFFFFFFFFFFFE

	@@ 100 rem -7 = 2
	TEST_AR_ORRR         5, rem.so, rd5, 0x0000000000000000, rd6, 0x0000000000000064, rd7, 0xFFFFFFFFFFFFFFF9, 0x0000000000000002

	@@ -100 rem -7 = -2
	TEST_AR_ORRR         6, rem.so, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0xFFFFFFFFFFFFFF9C, rd7, 0xFFFFFFFFFFFFFFF9, 0xFFFFFFFFFFFFFFFE

	@@ rd0 作被除数：0 rem -7 = 0
	TEST_AR_ORRR         7, rem.so, rd5, 0xFFFFFFFFFFFFFFFF, rd0, 0x0000000000000000, rd7, 0xFFFFFFFFFFFFFFF9, 0x0000000000000000

	@@ 除数为 0 ⇒ 被除数（带符号扩展写满）
	TEST_AR_ORRR         8, rem.so, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFF9C, rd7, 0x0000000000000000, 0xFFFFFFFFFFFFFF9C

	@@ INT64_MIN rem (-1) = 0（溢出定值）
	TEST_AR_ORRR         9, rem.so, rd6, 0xFFFFFFFFFFFFFFFF, rd7, 0x8000000000000000, rd8, 0xFFFFFFFFFFFFFFFF, 0x0000000000000000

	@@ INT64_MIN rem 2 = 0
	TEST_AR_ORRR        10, rem.so, rd6, 0xFFFFFFFFFFFFFFFF, rd7, 0x8000000000000000, rd8, 0x0000000000000002, 0x0000000000000000

	@@ -1 rem 2 = -1（不是 1）
	TEST_AR_ORRR        11, rem.so, rd6, 0x0000000000000000, rd7, 0xFFFFFFFFFFFFFFFF, rd8, 0x0000000000000002, 0xFFFFFFFFFFFFFFFF

	@@ max rem (max-1) = 1
	TEST_AR_ORRR        12, rem.so, rd6, 0x0000000000000000, rd7, 0x7FFFFFFFFFFFFFFF, rd8, 0x7FFFFFFFFFFFFFFE, 0x0000000000000001

	@@ 目的=源C（原地）
	TEST_AR_ORRR        13, rem.so, rd9, 0x0000000000000064, rd9, 0x0000000000000064, rd10, 0x0000000000000007, 0x0000000000000002

	@@ 目的=源D（原地）
	TEST_AR_ORRR        14, rem.so, rd9, 0x0000000000000007, rd10, 0x0000000000000064, rd9, 0x0000000000000007, 0x0000000000000002

	@@ 两源同名 ⇒ 0
	TEST_AR_ORRR        15, rem.so, rd9, 0xFFFFFFFFFFFFFFFF, rd11, 0xFFFFFFFFFFFFCFC7, rd11, 0xFFFFFFFFFFFFCFC7, 0x0000000000000000

	@@ ==== m20-testcases-011 追补：定值表剩余分支 + 余数符号 ====
	@@ 同一位型的 .so/.uo 对照：-7 rem 2 ⇒ -1（余数符号 = 被除数）；rem.uo 同操作数 ⇒ 1。
	TEST_AR_ORRR        16, rem.so, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFFF9, rd7, 0x0000000000000002, 0xFFFFFFFFFFFFFFFF

	@@ INT64_MIN rem 3 ⇒ -2（2^63 mod 3 = 2，符号随被除数）。
	TEST_AR_ORRR        17, rem.so, rd5, 0x0000000000000000, rd6, 0x8000000000000000, rd7, 0x0000000000000003, 0xFFFFFFFFFFFFFFFE

	@@ 除数为 0 且被除数为正（既有第 8 点用负被除数）⇒ 被除数原样（符号扩展）。
	TEST_AR_ORRR        18, rem.so, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000064, rd7, 0x0000000000000000, 0x0000000000000064

	@@ rd0 作除数（rdHD）读出 0 ⇒ 被除数原样（÷0 定值，正被除数）
	TEST_AR_ORRR        19, rem.so, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000064, rd0, 0x0000000000000000, 0x0000000000000064

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ dst_rd0：目的 rd0 ⇒ ILLI
	TEST_FAULT_ALU3     20, rem.so, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
