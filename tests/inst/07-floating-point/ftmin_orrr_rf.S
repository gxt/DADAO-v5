@@ id：ftmin_orrr_rf.S — ftmin orrr
@@ 语义：ftmin orrr 指令：单精 minimumNumber
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/07-floating-point/07-floating-point.inc"

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 规范编码字：dst=rf5 / c=rf6 / d=rf7（min(1.5, 2.5) = 1.5）
	TEST_FPENC	1, ft, 0x44985187, rf5, rf6, 0x000000003FC00000, rf7, 0x0000000040200000, 0x000000003FC00000, 0x00
	@@ 字段边界：dst=rf63 / c=rf62 / d=rf61（min(max, -max) = -max）
	TEST_FPENC	2, ft, 0x449BFFBD, rf63, rf62, 0x000000007F7FFFFF, rf61, 0x00000000FF7FFFFF, 0x00000000FF7FFFFF, 0x00

	@@ ---- semantic ----
	@@ min(1.5, 2.5) = 1.5
	TEST_FP3	3, ft, ftmin, rf5, rf6, 0x000000003FC00000, rf7, 0x0000000040200000, 0, 0x000000003FC00000, 0x00
	@@ min(-1.5, -2.5) = -2.5
	TEST_FP3	4, ft, ftmin, rf5, rf6, 0x00000000BFC00000, rf7, 0x00000000C0200000, 0, 0x00000000C0200000, 0x00
	@@ min(1.5, 1.5) = 1.5（相等同号）
	TEST_FP3	5, ft, ftmin, rf5, rf6, 0x000000003FC00000, rf7, 0x000000003FC00000, 0, 0x000000003FC00000, 0x00
	@@ min(-Inf, 1.0) = -Inf（Inf 按数值序）
	TEST_FP3	6, ft, ftmin, rf5, rf6, 0x00000000FF800000, rf7, 0x000000003F800000, 0, 0x00000000FF800000, 0x00

	@@ ---- boundary ----
	@@ min(+0, -0) = -0（-0 < +0，不得任选）
	TEST_FP3	7, ft, ftmin, rf5, rf6, 0x0000000000000000, rf7, 0x0000000080000000, 0, 0x0000000080000000, 0x00
	@@ min(-0, +0) = -0（顺序无关）
	TEST_FP3	8, ft, ftmin, rf5, rf6, 0x0000000080000000, rf7, 0x0000000000000000, 0, 0x0000000080000000, 0x00
	@@ min(qNaN, 1.0) = 1.0，不置标志
	TEST_FP3	9, ft, ftmin, rf5, rf6, 0x000000007FC00000, rf7, 0x000000003F800000, 0, 0x000000003F800000, 0x00
	@@ min(1.0, qNaN) = 1.0，不置标志
	TEST_FP3	10, ft, ftmin, rf5, rf6, 0x000000003F800000, rf7, 0x000000007FC00000, 0, 0x000000003F800000, 0x00
	@@ min(sNaN, 1.0) = 1.0 + NV（sNaN 作输入）
	TEST_FP3	11, ft, ftmin, rf5, rf6, 0x000000007F800001, rf7, 0x000000003F800000, 0, 0x000000003F800000, 0x01
	@@ min(qNaN, qNaN) = canonical qNaN，不置标志
	TEST_FP3	12, ft, ftmin, rf5, rf6, 0x000000007FC00000, rf7, 0x000000007FC00001, 0, 0x000000007FC00000, 0x00
	@@ min(qNaN, sNaN) = canonical qNaN + NV
	TEST_FP3	13, ft, ftmin, rf5, rf6, 0x000000007FC00000, rf7, 0x000000007F800001, 0, 0x000000007FC00000, 0x01
	@@ min(+Inf, ft_max) = ft_max
	TEST_FP3	14, ft, ftmin, rf5, rf6, 0x000000007F800000, rf7, 0x000000007F7FFFFF, 0, 0x000000007F7FFFFF, 0x00

	@@ ---- overlap ----
	@@ 目的 = 源C（rf9 = min(rf9, 2.5)）
	TEST_FP3	15, ft, ftmin, rf9, rf9, 0x000000003FC00000, rf7, 0x0000000040200000, 0, 0x000000003FC00000, 0x00
	@@ 目的 = 源D（rf9 = min(2.5, rf9)）
	TEST_FP3	16, ft, ftmin, rf9, rf6, 0x0000000040200000, rf9, 0x000000003FC00000, 0, 0x000000003FC00000, 0x00

	@@ ---- 收窄补点（m13-testcases-044；原 C 探针覆盖、本载体缺的边界，依据 `spec/SimRISC-07`）----
	@@ 单 NaN 的第 4 条对「带符号位的 qNaN」同样成立：min(−qNaN, 1.0) = 1.0，qNaN 不置标志
	TEST_FP3	17, ft, ftmin, rf5, rf6, 0x00000000FFC00000, rf7, 0x000000003F800000, 0, 0x000000003F800000, 0x00
	@@ 第 1 条按数值序含次正规：min(minsub, maxsub) = minsub（ft；高 32 位不比较）
	TEST_FP3	18, ft, ftmin, rf5, rf6, 0x0000000000000001, rf7, 0x00000000007FFFFF, 0, 0x0000000000000001, 0x00
	@@ min(minsub, +0) = +0
	TEST_FP3	19, ft, ftmin, rf5, rf6, 0x0000000000000001, rf7, 0x0000000000000000, 0, 0x0000000000000000, 0x00
	@@ min(+Inf, −Inf) = −Inf（第 6 条）
	TEST_FP3	20, ft, ftmin, rf5, rf6, 0x000000007F800000, rf7, 0x00000000FF800000, 0, 0x00000000FF800000, 0x00

	@@ ---- 同源补点（m20-testcases-075）：两源同一寄存器、同值（rf6 = −2.5）----
	@@ 相等（x == y 且同号）⇒ 返回该位型：ftmin(−2.5, −2.5) = −2.5，不置标志（§2.4 第 3 条）
	TEST_FP3	21, ft, ftmin, rf5, rf6, 0x00000000C0200000, rf6, 0x00000000C0200000, 0, 0x00000000C0200000, 0x00

	@@ ---- legality ----
	@@ 目的 rf0 ⇒ ILLI（dst_rf0）
	TEST_FAULT_FP	22, ILLI, 0x44980083

	__TEST_END

	__TEST_SECTIONS
