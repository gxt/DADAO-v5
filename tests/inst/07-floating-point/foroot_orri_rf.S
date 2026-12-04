@@ id：foroot_orri_rf.S — foroot orri
@@ 语义：foroot orri 指令：rootn(x, 2)
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/07-floating-point/07-floating-point.inc"

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 规范编码字：dst=rf5 / src=rf6 / n=2（sqrt(4) = 2）
	TEST_FPENC_ROOT	1, fo, 0x44385182, rf5, rf6, 0x4010000000000000, 0x4000000000000000, 0x00
	@@ 字段边界：dst=rf63 / src=rf62（sqrt(9) = 3）
	TEST_FPENC_ROOT	2, fo, 0x443BFF82, rf63, rf62, 0x4022000000000000, 0x4008000000000000, 0x00

	@@ ---- semantic ----
	@@ sqrt(4.0) = 2.0（精确）
	TEST_FPROOT	3, fo, foroot, rf5, rf6, 0x4010000000000000, 2, 0, 0x4000000000000000, 0x00
	@@ sqrt(0.25) = 0.5（精确）
	TEST_FPROOT	4, fo, foroot, rf5, rf6, 0x3FD0000000000000, 2, 0, 0x3FE0000000000000, 0x00
	@@ sqrt(1.0) = 1.0（精确）
	TEST_FPROOT	5, fo, foroot, rf5, rf6, 0x3FF0000000000000, 2, 0, 0x3FF0000000000000, 0x00
	@@ sqrt(2.0) ⇒ 最近的 fo 值 + NX
	TEST_FPROOT	6, fo, foroot, rf5, rf6, 0x4000000000000000, 2, 0, 0x3FF6A09E667F3BCD, 0x10

	@@ ---- boundary ----
	@@ sqrt(+0) = +0，不置标志
	TEST_FPROOT	7, fo, foroot, rf5, rf6, 0x0000000000000000, 2, 0, 0x0000000000000000, 0x00
	@@ sqrt(-0) = +0（rootn 对 ±0 一律 +0）
	TEST_FPROOT	8, fo, foroot, rf5, rf6, 0x8000000000000000, 2, 0, 0x0000000000000000, 0x00
	@@ sqrt(-1.0) ⇒ qNaN + NV
	TEST_FPROOT	9, fo, foroot, rf5, rf6, 0xBFF0000000000000, 2, 0, 0x7FF8000000000000, 0x01
	@@ sqrt(-Inf) ⇒ qNaN + NV
	TEST_FPROOT	10, fo, foroot, rf5, rf6, 0xFFF0000000000000, 2, 0, 0x7FF8000000000000, 0x01
	@@ sqrt(qNaN) = canonical qNaN，不置标志
	TEST_FPROOT	11, fo, foroot, rf5, rf6, 0x7FF8000000000000, 2, 0, 0x7FF8000000000000, 0x00
	@@ sqrt(sNaN) = canonical qNaN + NV
	TEST_FPROOT	12, fo, foroot, rf5, rf6, 0x7FF0000000000001, 2, 0, 0x7FF8000000000000, 0x01
	@@ sqrt(+Inf) = +Inf，不置标志
	TEST_FPROOT	13, fo, foroot, rf5, rf6, 0x7FF0000000000000, 2, 0, 0x7FF0000000000000, 0x00
	@@ sqrt(2.0) 在 RUP 下 ⇒ 上邻值 + NX
	TEST_FPROOT	14, fo, foroot, rf5, rf6, 0x4000000000000000, 2, 3, 0x3FF6A09E667F3BCD, 0x10
	@@ sqrt(2.0) 在 RDN 下 ⇒ 下邻值 + NX
	TEST_FPROOT	15, fo, foroot, rf5, rf6, 0x4000000000000000, 2, 2, 0x3FF6A09E667F3BCC, 0x10
	@@ sqrt(最小次正规) = 2^-537（精确；偶指数）⇒ 不置标志
	TEST_FPROOT	16, fo, foroot, rf5, rf6, 0x0000000000000001, 2, 0, 0x1E60000000000000, 0x00
	@@ sqrt(fo_max) ⇒ 舍入值 + NX
	TEST_FPROOT	17, fo, foroot, rf5, rf6, 0x7FEFFFFFFFFFFFFF, 2, 0, 0x5FEFFFFFFFFFFFFF, 0x10

	@@ ---- overlap ----
	@@ 目的 = 源（rf9 = sqrt(rf9)）
	TEST_FPROOT	18, fo, foroot, rf9, rf9, 0x4022000000000000, 2, 0, 0x4008000000000000, 0x00

	@@ ---- legality ----
	@@ 目的 rf0 ⇒ ILLI（dst_rf0）
	TEST_FAULT_FP	19, ILLI, 0x44380082
	@@ n = 3 ⇒ ILLI（encode_fp_root_n）
	TEST_FAULT_FP	20, ILLI, 0x44381083

	__TEST_END

	__TEST_SECTIONS
