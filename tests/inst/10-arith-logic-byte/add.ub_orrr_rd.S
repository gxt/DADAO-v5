@@ id：add.ub_orrr_rd.S — add.ub orrr
@@ 语义：rdHB ← zero_extend8((rdHC[7:0] + rdHD[7:0]) mod 2^8)；只有低 8 位参与，进位静默丢弃， 结果按无符号（零扩展）写满 64 位 —— 与 `add.sb` 只差高位填充
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ ---- encoding（规范编码字直接执行，钉 mask/value）----
	@@ 0x43805187 = value | rd5<<12 | rd6<<6 | rd7：3 + 4 = 7
	set.rd	rd5, 0xFFFFFFFFFFFFFFFF
	set.rd	rd6, 0x0000000000000003
	set.rd	rd7, 0x0000000000000004
	.dd.t32	0x43805187
	__CHECK_RD   1, rd5, 0x0000000000000007

	@@ 0x4383F042 = value | rd63<<12 | rd1<<6 | rd2（字段边界：最大目的号）：0xFF + 2 = 0x101 ⇒ 0x01
	set.rd	rd63, 0xFFFFFFFFFFFFFFFF
	set.rd	rd1, 0x00000000000000FF
	set.rd	rd2, 0x0000000000000002
	.dd.t32	0x4383F042
	__CHECK_RD   2, rd63, 0x0000000000000001

	@@ ---- semantic ----
	@@ 0xFF + 0x01：回绕到 0
	TEST_AR_ORRR         3, add.ub, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x00000000000000FF, rd7, 0x0000000000000001, 0x0000000000000000

	@@ 0x7F + 0x01 = 0x80：零扩展（对照 add.sb 的 0xFFFFFFFFFFFFFF80）
	TEST_AR_ORRR         4, add.ub, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x000000000000007F, rd7, 0x0000000000000001, 0x0000000000000080

	@@ 源的高 56 位不参与：0x...FF + 1 = 0x00
	TEST_AR_ORRR         5, add.ub, rd5, 0x0000000000000000, rd6, 0x123456789ABCDEFF, rd7, 0x0000000000000001, 0x0000000000000000

	@@ 目的初值全 1 被完整覆盖（结果写满 64 位）
	TEST_AR_ORRR         6, add.ub, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000001, rd7, 0x0000000000000002, 0x0000000000000003

	@@ 0x80 + 0x00 = 0x80：零扩展（不是符号扩展）
	TEST_AR_ORRR         7, add.ub, rd5, 0x0000000000000000, rd6, 0x0000000000000080, rd7, 0x0000000000000000, 0x0000000000000080

	@@ ---- boundary ----
	@@ 0xFF + 0xFF = 0x1FE ⇒ 0xFE
	TEST_AR_ORRR         8, add.ub, rd5, 0x0000000000000000, rd6, 0x00000000000000FF, rd7, 0x00000000000000FF, 0x00000000000000FE

	@@ 0x80 + 0x80 = 0x100 ⇒ 0（最高进位丢弃）
	TEST_AR_ORRR         9, add.ub, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000080, rd7, 0x0000000000000080, 0x0000000000000000

	@@ 0 + 0 = 0
	TEST_AR_ORRR        10, add.ub, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000000, rd7, 0x0000000000000000, 0x0000000000000000

	@@ 0x01 + 0xFF = 0x100 ⇒ 0
	TEST_AR_ORRR        11, add.ub, rd5, 0x0000000000000000, rd6, 0x0000000000000001, rd7, 0x00000000000000FF, 0x0000000000000000

	@@ 低 8 位隔离：0xABCDEF0123456780 的低位 0x80 + 2 = 0x82
	TEST_AR_ORRR        12, add.ub, rd5, 0x0000000000000000, rd6, 0xABCDEF0123456780, rd7, 0x0000000000000002, 0x0000000000000082

	@@ ---- overlap ----
	@@ 目的 = 源 C（原地）：0xFE + 3 = 0x101 ⇒ 0x01
	TEST_AR_ORRR        13, add.ub, rd9, 0x00000000000000FE, rd9, 0x00000000000000FE, rd10, 0x0000000000000003, 0x0000000000000001

	@@ 两源同名：0x7F + 0x7F = 0xFE
	TEST_AR_ORRR        14, add.ub, rd5, 0x0000000000000000, rd11, 0x000000000000007F, rd11, 0x000000000000007F, 0x00000000000000FE

	@@ rd0 作源 C（读出 0）：0 + 5 = 5
	TEST_AR_ORRR        15, add.ub, rd5, 0xFFFFFFFFFFFFFFFF, rd0, 0x0000000000000000, rd7, 0x0000000000000005, 0x0000000000000005

	@@ [16] 孤立 D=rd0：0xFF + 0 = 0xFF ⇒ 零扩展写满
	TEST_AR_ORRR        16, add.ub, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x00000000000000FF, rd0, 0x0000000000000000, 0x00000000000000FF

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ legality（dst_rd0）：目的 rd0 ⇒ ILLI
	TEST_FAULT_ALU3     17, add.ub, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
