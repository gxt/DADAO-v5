@@ id：cmp.so_orrr_rd.S — cmp.so orrr
@@ 语义：rdHB ← 比较(有符号 rdHC, rdHD)：< ⇒ -1、== ⇒ 0、> ⇒ 1（写满 64 位）
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/04-arith-logic-octa/04-arith-logic-octa.inc"

	__TEST_BEGIN

	@@ rd5 = cmp(rd6, rd7) 的规范编码字直接执行（钉 mask/value）
	@@ 规范编码字 0x40AC5187（opc<<24 | ha<<18 | rd5<<12 | rd6<<6 | rd7）
	set.rd	rd5, 0x0000000000000000
	set.rd	rd6, 0x0000000000000005
	set.rd	rd7, 0x0000000000000009
	.dd.t32	0x40AC5187
	__CHECK_RD   1, rd5, 0xFFFFFFFFFFFFFFFF

	@@ 最高寄存器三字段（rd63）的编码字（字段边界）
	@@ 规范编码字 0x40AFF042（opc<<24 | ha<<18 | rd63<<12 | rd1<<6 | rd2）
	set.rd	rd63, 0xFFFFFFFFFFFFFFFF
	set.rd	rd1, 0x0000000000000000
	set.rd	rd2, 0x0000000000000000
	.dd.t32	0x40AFF042
	__CHECK_RD   2, rd63, 0x0000000000000000

	@@ 5 < 9 ⇒ -1
	TEST_AR_ORRR         3, cmp.so, rd5, 0x0000000000000000, rd6, 0x0000000000000005, rd7, 0x0000000000000009, 0xFFFFFFFFFFFFFFFF

	@@ -1 < 0 ⇒ -1（符号比较）
	TEST_AR_ORRR         4, cmp.so, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFFFF, rd7, 0x0000000000000000, 0xFFFFFFFFFFFFFFFF

	@@ -1 > -2 ⇒ 1
	TEST_AR_ORRR         5, cmp.so, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFFFF, rd7, 0xFFFFFFFFFFFFFFFE, 0x0000000000000001

	@@ rd0 作源C：0 > -1 ⇒ 1
	TEST_AR_ORRR         6, cmp.so, rd5, 0xFFFFFFFFFFFFFFFF, rd0, 0x0000000000000000, rd7, 0xFFFFFFFFFFFFFFFF, 0x0000000000000001

	@@ 两源都是 rd0 ⇒ 0
	TEST_AR_ORRR         7, cmp.so, rd5, 0xFFFFFFFFFFFFFFFF, rd0, 0x0000000000000000, rd0, 0x0000000000000000, 0x0000000000000000

	@@ INT64_MIN < 1（有符号；无符号会判 >）⇒ -1
	TEST_AR_ORRR         8, cmp.so, rd6, 0x0000000000000000, rd7, 0x8000000000000000, rd8, 0x0000000000000001, 0xFFFFFFFFFFFFFFFF

	@@ max == max ⇒ 0
	TEST_AR_ORRR         9, cmp.so, rd6, 0xFFFFFFFFFFFFFFFF, rd7, 0x7FFFFFFFFFFFFFFF, rd8, 0x7FFFFFFFFFFFFFFF, 0x0000000000000000

	@@ max > -1 ⇒ 1
	TEST_AR_ORRR        10, cmp.so, rd6, 0x0000000000000000, rd7, 0x7FFFFFFFFFFFFFFF, rd8, 0xFFFFFFFFFFFFFFFF, 0x0000000000000001

	@@ min < max ⇒ -1
	TEST_AR_ORRR        11, cmp.so, rd6, 0x0000000000000000, rd7, 0x8000000000000000, rd8, 0x7FFFFFFFFFFFFFFF, 0xFFFFFFFFFFFFFFFF

	@@ 目的=源C（原地）
	TEST_AR_ORRR        12, cmp.so, rd9, 0x0000000000000005, rd9, 0x0000000000000005, rd10, 0x0000000000000009, 0xFFFFFFFFFFFFFFFF

	@@ 目的=源D（原地）
	TEST_AR_ORRR        13, cmp.so, rd9, 0x0000000000000009, rd10, 0x0000000000000005, rd9, 0x0000000000000009, 0xFFFFFFFFFFFFFFFF

	@@ 两源同名 ⇒ 0
	TEST_AR_ORRR        14, cmp.so, rd9, 0xFFFFFFFFFFFFFFFF, rd11, 0x8000000000000000, rd11, 0x8000000000000000, 0x0000000000000000

	@@ rd0 作源 D（rdHD）读出 0：cmp(-1, 0) ⇒ -1（与点 6 的「rd0 作源 C」配对，两源口接反即红）
	TEST_AR_ORRR        15, cmp.so, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFFFF, rd0, 0x0000000000000000, 0xFFFFFFFFFFFFFFFF

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ dst_rd0：目的 rd0 ⇒ ILLI
	TEST_FAULT_ALU3     16, cmp.so, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
