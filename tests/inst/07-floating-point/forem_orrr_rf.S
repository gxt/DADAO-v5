@@ id：forem_orrr_rf.S — forem orrr
@@ 语义：forem orrr 指令：IEEE remainder
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/07-floating-point/07-floating-point.inc"

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 规范编码字：dst=rf5 / c=rf6 / d=rf7（5 rem 2 = 1）
	TEST_FPENC	1, fo, 0x44705187, rf5, rf6, 0x4014000000000000, rf7, 0x4000000000000000, 0x3FF0000000000000, 0x00
	@@ 字段边界：dst=rf63 / c=rf62 / d=rf61（7 rem 2 = -1，平局取偶）
	TEST_FPENC	2, fo, 0x4473FFBD, rf63, rf62, 0x401C000000000000, rf61, 0x4000000000000000, 0xBFF0000000000000, 0x00

	@@ ---- semantic ----
	@@ -5 rem 2 = -1（符号随被除数）
	TEST_FP3	3, fo, forem, rf5, rf6, 0xC014000000000000, rf7, 0x4000000000000000, 0, 0xBFF0000000000000, 0x00
	@@ 5 rem -2 = 1（除数符号不传递）
	TEST_FP3	4, fo, forem, rf5, rf6, 0x4014000000000000, rf7, 0xC000000000000000, 0, 0x3FF0000000000000, 0x00
	@@ 5.5 rem 2 = -0.5（n=3，精确余数）
	TEST_FP3	5, fo, forem, rf5, rf6, 0x4016000000000000, rf7, 0x4000000000000000, 0, 0xBFE0000000000000, 0x00
	@@ 5 rem Inf = 5
	TEST_FP3	6, fo, forem, rf5, rf6, 0x4014000000000000, rf7, 0x7FF0000000000000, 0, 0x4014000000000000, 0x00

	@@ ---- boundary ----
	@@ Inf rem 2 ⇒ qNaN + NV
	TEST_FP3	7, fo, forem, rf5, rf6, 0x7FF0000000000000, rf7, 0x4000000000000000, 0, 0x7FF8000000000000, 0x01
	@@ 5 rem 0 ⇒ qNaN + NV（不是 DZ）
	TEST_FP3	8, fo, forem, rf5, rf6, 0x4014000000000000, rf7, 0x0000000000000000, 0, 0x7FF8000000000000, 0x01
	@@ qNaN rem 0 ⇒ qNaN，不置 NV（NaN 优先）
	TEST_FP3	9, fo, forem, rf5, rf6, 0x7FF8000000000000, rf7, 0x0000000000000000, 0, 0x7FF8000000000000, 0x00
	@@ qNaN rem 2.0 ⇒ canonical qNaN（spec；不传播 payload）
	TEST_FP3	10, fo, forem, rf5, rf6, 0x7FF8000000000123, rf7, 0x4000000000000000, 0, 0x7FF8000000000000, 0x00
	@@ sNaN rem 0 ⇒ qNaN + NV
	TEST_FP3	11, fo, forem, rf5, rf6, 0x7FF0000000000001, rf7, 0x0000000000000000, 0, 0x7FF8000000000000, 0x01
	@@ +0 rem 2 = +0
	TEST_FP3	12, fo, forem, rf5, rf6, 0x0000000000000000, rf7, 0x4000000000000000, 0, 0x0000000000000000, 0x00
	@@ -0 rem 2 = -0
	TEST_FP3	13, fo, forem, rf5, rf6, 0x8000000000000000, rf7, 0x4000000000000000, 0, 0x8000000000000000, 0x00
	@@ 5 rem 5 = +0（零余数取被除数符号）
	TEST_FP3	14, fo, forem, rf5, rf6, 0x4014000000000000, rf7, 0x4014000000000000, 0, 0x0000000000000000, 0x00
	@@ 1.5 rem 1 = -0.5（平局取偶 n=2）
	TEST_FP3	15, fo, forem, rf5, rf6, 0x3FF8000000000000, rf7, 0x3FF0000000000000, 0, 0xBFE0000000000000, 0x00

	@@ ---- overlap ----
	@@ 目的 = 源C（rf9 = rf9 rem 2）
	TEST_FP3	16, fo, forem, rf9, rf9, 0x4014000000000000, rf7, 0x4000000000000000, 0, 0x3FF0000000000000, 0x00
	@@ 目的 = 源D（rf9 = 5 rem rf9）
	TEST_FP3	17, fo, forem, rf9, rf6, 0x4014000000000000, rf9, 0x4000000000000000, 0, 0x3FF0000000000000, 0x00

	@@ ---- boundary：零余数取被除数符号（`SimRISC-07` / IEEE 754-2019）----
	@@ 4 rem 2 = +0（除尽 ⇒ 零余数，符号取 rfHC 的「+」；注意不能用「+0 == -0」的数值比较判）
	TEST_FP3	18, fo, forem, rf5, rf6, 0x4010000000000000, rf7, 0x4000000000000000, 0, 0x0000000000000000, 0x00
	@@ -4 rem 2 = -0（零余数保留被除数的负号 ⇒ 符号位 1，与被除数为正时逐字节不同）
	TEST_FP3	19, fo, forem, rf5, rf6, 0xC010000000000000, rf7, 0x4000000000000000, 0, 0x8000000000000000, 0x00

	@@ ---- 同源补点（m20-testcases-075）：两源同一寄存器、同值（rf6 = −5.0）----
	@@ rem(x, x) 的商 n = 1 ⇒ 精确零；零余数取被除数符号 ⇒ −5 rem −5 = −0（位型 0x8000…，不置标志）
	TEST_FP3	20, fo, forem, rf5, rf6, 0xC014000000000000, rf6, 0xC014000000000000, 0, 0x8000000000000000, 0x00

	@@ ---- legality ----
	@@ 目的 rf0 ⇒ ILLI（dst_rf0）
	TEST_FAULT_FP	21, ILLI, 0x44700083

	__TEST_END

	__TEST_SECTIONS
