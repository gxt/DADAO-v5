@@ id：fomax_orrr_rf.S — fomax orrr
@@ 语义：fomax orrr 指令：maximumNumber
@@ 清单：清单字段见 tdd/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tdd/inst/inventory.md

	.include "tdd/inst/macros/inst_test.inc"
	.include "tdd/inst/07-floating-point/07-floating-point.inc"

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 规范编码字：dst=rf5 / c=rf6 / d=rf7（max(1.5, 2.5) = 2.5）
	TEST_FPENC	1, fo, 0x44BC5187, rf5, rf6, 0x3FF8000000000000, rf7, 0x4004000000000000, 0x4004000000000000, 0x00
	@@ 字段边界：dst=rf63 / c=rf62 / d=rf61（max(-max, max) = max）
	TEST_FPENC	2, fo, 0x44BFFFBD, rf63, rf62, 0xFFEFFFFFFFFFFFFF, rf61, 0x7FEFFFFFFFFFFFFF, 0x7FEFFFFFFFFFFFFF, 0x00

	@@ ---- semantic ----
	@@ max(1.5, 2.5) = 2.5
	TEST_FP3	3, fo, fomax, rf5, rf6, 0x3FF8000000000000, rf7, 0x4004000000000000, 0, 0x4004000000000000, 0x00
	@@ max(-1.5, -2.5) = -1.5
	TEST_FP3	4, fo, fomax, rf5, rf6, 0xBFF8000000000000, rf7, 0xC004000000000000, 0, 0xBFF8000000000000, 0x00
	@@ max(1.5, 1.5) = 1.5
	TEST_FP3	5, fo, fomax, rf5, rf6, 0x3FF8000000000000, rf7, 0x3FF8000000000000, 0, 0x3FF8000000000000, 0x00
	@@ max(+Inf, 1.0) = +Inf
	TEST_FP3	6, fo, fomax, rf5, rf6, 0x7FF0000000000000, rf7, 0x3FF0000000000000, 0, 0x7FF0000000000000, 0x00

	@@ ---- boundary ----
	@@ max(+0, -0) = +0
	TEST_FP3	7, fo, fomax, rf5, rf6, 0x0000000000000000, rf7, 0x8000000000000000, 0, 0x0000000000000000, 0x00
	@@ max(-0, +0) = +0（顺序无关）
	TEST_FP3	8, fo, fomax, rf5, rf6, 0x8000000000000000, rf7, 0x0000000000000000, 0, 0x0000000000000000, 0x00
	@@ max(qNaN, 1.0) = 1.0，不置标志
	TEST_FP3	9, fo, fomax, rf5, rf6, 0x7FF8000000000000, rf7, 0x3FF0000000000000, 0, 0x3FF0000000000000, 0x00
	@@ max(1.0, qNaN) = 1.0，不置标志
	TEST_FP3	10, fo, fomax, rf5, rf6, 0x3FF0000000000000, rf7, 0x7FF8000000000000, 0, 0x3FF0000000000000, 0x00
	@@ max(sNaN, 1.0) = 1.0 + NV
	TEST_FP3	11, fo, fomax, rf5, rf6, 0x7FF0000000000001, rf7, 0x3FF0000000000000, 0, 0x3FF0000000000000, 0x01
	@@ max(qNaN, qNaN) = canonical qNaN，不置标志
	TEST_FP3	12, fo, fomax, rf5, rf6, 0x7FF8000000000001, rf7, 0x7FF8000000000000, 0, 0x7FF8000000000000, 0x00
	@@ max(sNaN, qNaN) = canonical qNaN + NV
	TEST_FP3	13, fo, fomax, rf5, rf6, 0x7FF0000000000001, rf7, 0x7FF8000000000000, 0, 0x7FF8000000000000, 0x01
	@@ max(-Inf, fo_max) = fo_max
	TEST_FP3	14, fo, fomax, rf5, rf6, 0xFFF0000000000000, rf7, 0x7FEFFFFFFFFFFFFF, 0, 0x7FEFFFFFFFFFFFFF, 0x00

	@@ ---- overlap ----
	@@ 目的 = 源C（rf9 = max(rf9, 2.5)）
	TEST_FP3	15, fo, fomax, rf9, rf9, 0x3FF8000000000000, rf7, 0x4004000000000000, 0, 0x4004000000000000, 0x00
	@@ 目的 = 源D（rf9 = max(2.5, rf9)）
	TEST_FP3	16, fo, fomax, rf9, rf6, 0x4004000000000000, rf9, 0x3FF8000000000000, 0, 0x4004000000000000, 0x00

	@@ ---- 收窄补点（原 C 探针覆盖、本载体缺的边界，依据 `sdd/spec/SimRISC-07`）----
	@@ 单 NaN 的第 4 条对「带符号位的 qNaN」同样成立：max(−qNaN, 1.0) = 1.0，qNaN 不置标志
	TEST_FP3	17, fo, fomax, rf5, rf6, 0xFFF8000000000000, rf7, 0x3FF0000000000000, 0, 0x3FF0000000000000, 0x00
	@@ 第 1 条按数值序含次正规：max(minsub, maxsub) = maxsub
	TEST_FP3	18, fo, fomax, rf5, rf6, 0x0000000000000001, rf7, 0x000FFFFFFFFFFFFF, 0, 0x000FFFFFFFFFFFFF, 0x00
	@@ max(minsub, +0) = minsub（次正规 > 0）
	TEST_FP3	19, fo, fomax, rf5, rf6, 0x0000000000000001, rf7, 0x0000000000000000, 0, 0x0000000000000001, 0x00
	@@ max(+Inf, −Inf) = +Inf（第 6 条）
	TEST_FP3	20, fo, fomax, rf5, rf6, 0x7FF0000000000000, rf7, 0xFFF0000000000000, 0, 0x7FF0000000000000, 0x00
	@@ 单 NaN 的第二源分支（sNaN 在后）：max(1.0, sNaN) = 1.0 + NV（结果为数也置 NV）
	TEST_FP3	21, fo, fomax, rf5, rf6, 0x3FF0000000000000, rf7, 0x7FF0000000000001, 0, 0x3FF0000000000000, 0x01

	@@ ---- 同源补点：两源同一寄存器、同值（rf6 = 2.5）----
	@@ 相等（x == y 且同号）⇒ 返回该位型：max(2.5, 2.5) = 2.5，不置标志（§2.4 第 3 条）
	TEST_FP3	22, fo, fomax, rf5, rf6, 0x4004000000000000, rf6, 0x4004000000000000, 0, 0x4004000000000000, 0x00

	@@ ---- 双 NaN 补点：两源均为 sNaN ----
	@@ 双 NaN（任意 qNaN/sNaN 组合）⇒ canonical qNaN；任一输入 sNaN ⇒ NV：max(sNaN, sNaN) = 0x7FF8000000000000 + NV（SimRISC-07 §2.4 第 5 条 / contract-fp §19）
	TEST_FP3	23, fo, fomax, rf5, rf6, 0x7FF0000000000001, rf7, 0x7FF0000000000002, 0, 0x7FF8000000000000, 0x01

	@@ ---- legality ----
	@@ 目的 rf0 ⇒ ILLI（dst_rf0）
	TEST_FAULT_FP	24, ILLI, 0x44BC0083

	__TEST_END

	__TEST_SECTIONS
