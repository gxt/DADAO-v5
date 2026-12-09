@@ id：fosub_orrr_rf.S — fosub orrr
@@ 语义：fosub orrr 指令：双精减法
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/07-floating-point/07-floating-point.inc"

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 规范编码字：dst=rf5 / c=rf6 / d=rf7（1.5 - 2.25 = -0.75）
	TEST_FPENC	1, fo, 0x44645187, rf5, rf6, 0x3FF8000000000000, rf7, 0x4002000000000000, 0xBFE8000000000000, 0x00
	@@ 字段边界：dst=rf63 / c=rf62 / d=rf61（1.0 - 1.0 = +0）
	TEST_FPENC	2, fo, 0x4467FFBD, rf63, rf62, 0x3FF0000000000000, rf61, 0x3FF0000000000000, 0x0000000000000000, 0x00

	@@ ---- semantic ----
	@@ 2.0 - 1.0 = 1.0
	TEST_FP3	3, fo, fosub, rf5, rf6, 0x4000000000000000, rf7, 0x3FF0000000000000, 0, 0x3FF0000000000000, 0x00
	@@ -1.5 - 2.25 = -3.75
	TEST_FP3	4, fo, fosub, rf5, rf6, 0xBFF8000000000000, rf7, 0x4002000000000000, 0, 0xC00E000000000000, 0x00
	@@ 0.1 - 0.2 ⇒ 双精舍入值 + NX
	TEST_FP3	5, fo, fosub, rf5, rf6, 0x3FB999999999999A, rf7, 0x3FC999999999999A, 0, 0xBFB999999999999A, 0x00
	@@ 1.5 - 0 = 1.5
	TEST_FP3	6, fo, fosub, rf5, rf6, 0x3FF8000000000000, rf7, 0x0000000000000000, 0, 0x3FF8000000000000, 0x00

	@@ ---- boundary ----
	@@ 1.5 - 1.5 ⇒ +0（RNE）
	TEST_FP3	7, fo, fosub, rf5, rf6, 0x3FF8000000000000, rf7, 0x3FF8000000000000, 0, 0x0000000000000000, 0x00
	@@ 1.5 - 1.5 ⇒ -0（RDN）
	TEST_FP3	8, fo, fosub, rf5, rf6, 0x3FF8000000000000, rf7, 0x3FF8000000000000, 2, 0x8000000000000000, 0x00
	@@ qNaN - 1.0 ⇒ qNaN，不置标志
	TEST_FP3	9, fo, fosub, rf5, rf6, 0x7FF8000000000000, rf7, 0x3FF0000000000000, 0, 0x7FF8000000000000, 0x00
	@@ sNaN - 1.0 ⇒ qNaN + NV
	TEST_FP3	10, fo, fosub, rf5, rf6, 0x7FF0000000000001, rf7, 0x3FF0000000000000, 0, 0x7FF8000000000000, 0x01
	@@ +Inf - +Inf ⇒ qNaN + NV
	TEST_FP3	11, fo, fosub, rf5, rf6, 0x7FF0000000000000, rf7, 0x7FF0000000000000, 0, 0x7FF8000000000000, 0x01
	@@ +Inf - 1.0 ⇒ +Inf
	TEST_FP3	12, fo, fosub, rf5, rf6, 0x7FF0000000000000, rf7, 0x3FF0000000000000, 0, 0x7FF0000000000000, 0x00
	@@ fo_max - (-fo_max) ⇒ +Inf + OF|NX（RNE）
	TEST_FP3	13, fo, fosub, rf5, rf6, 0x7FEFFFFFFFFFFFFF, rf7, 0xFFEFFFFFFFFFFFFF, 0, 0x7FF0000000000000, 0x14
	@@ 同一减在 RTZ 下 ⇒ fo_max + OF|NX
	TEST_FP3	14, fo, fosub, rf5, rf6, 0x7FEFFFFFFFFFFFFF, rf7, 0xFFEFFFFFFFFFFFFF, 1, 0x7FEFFFFFFFFFFFFF, 0x14
	@@ 1.0 - 2^-54 恰在中点 ⇒ 1.0 + NX（RNE）
	TEST_FP3	15, fo, fosub, rf5, rf6, 0x3FF0000000000000, rf7, 0x3C90000000000000, 0, 0x3FF0000000000000, 0x10
	@@ 同一差在 RDN 下 ⇒ 1-2^-53 + NX
	TEST_FP3	16, fo, fosub, rf5, rf6, 0x3FF0000000000000, rf7, 0x3C90000000000000, 2, 0x3FEFFFFFFFFFFFFF, 0x10

	@@ ---- overlap ----
	@@ 目的 = 源C（rf9 = rf9 - 2.25）
	TEST_FP3	17, fo, fosub, rf9, rf9, 0x3FF8000000000000, rf7, 0x4002000000000000, 0, 0xBFE8000000000000, 0x00
	@@ 目的 = 源D（rf9 = rf6 - rf9）
	TEST_FP3	18, fo, fosub, rf9, rf6, 0x4000000000000000, rf9, 0x3FF8000000000000, 0, 0x3FE0000000000000, 0x00

	@@ ---- 同源补点（m20-testcases-075）：两源同一寄存器、同值（rf6 = 3.75）----
	@@ x − x = 精确零；RNE 下零符号取 +0 ⇒ +0，不置标志（§「精确和为零」零符号规则）
	TEST_FP3	19, fo, fosub, rf5, rf6, 0x400E000000000000, rf6, 0x400E000000000000, 0, 0x0000000000000000, 0x00

	@@ ---- legality ----
	@@ 目的 rf0 ⇒ ILLI（dst_rf0）
	TEST_FAULT_FP	20, ILLI, 0x44640083

	__TEST_END

	__TEST_SECTIONS
