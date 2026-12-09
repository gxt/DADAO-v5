@@ id：ftsub_orrr_rf.S — ftsub orrr
@@ 语义：ftsub orrr 指令：单精减法
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/07-floating-point/07-floating-point.inc"

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 规范编码字：dst=rf5 / c=rf6 / d=rf7（1.5 - 2.25 = -0.75）
	TEST_FPENC	1, ft, 0x44445187, rf5, rf6, 0x000000003FC00000, rf7, 0x0000000040100000, 0x00000000BF400000, 0x00
	@@ 字段边界：dst=rf63 / c=rf62 / d=rf61（1.0 - 1.0 = +0）
	TEST_FPENC	2, ft, 0x4447FFBD, rf63, rf62, 0x000000003F800000, rf61, 0x000000003F800000, 0x0000000000000000, 0x00

	@@ ---- semantic ----
	@@ 2.0 - 1.0 = 1.0
	TEST_FP3	3, ft, ftsub, rf5, rf6, 0x0000000040000000, rf7, 0x000000003F800000, 0, 0x000000003F800000, 0x00
	@@ -1.5 - 2.25 = -3.75
	TEST_FP3	4, ft, ftsub, rf5, rf6, 0x00000000BFC00000, rf7, 0x0000000040100000, 0, 0x00000000C0700000, 0x00
	@@ 0.1 - 0.2 ⇒ ft 舍入值 + NX
	TEST_FP3	5, ft, ftsub, rf5, rf6, 0x000000003DCCCCCD, rf7, 0x000000003E4CCCCD, 0, 0x00000000BDCCCCCD, 0x00
	@@ 1.5 - 0 = 1.5
	TEST_FP3	6, ft, ftsub, rf5, rf6, 0x000000003FC00000, rf7, 0x0000000000000000, 0, 0x000000003FC00000, 0x00

	@@ ---- boundary ----
	@@ 1.5 - 1.5 ⇒ +0（RNE）
	TEST_FP3	7, ft, ftsub, rf5, rf6, 0x000000003FC00000, rf7, 0x000000003FC00000, 0, 0x0000000000000000, 0x00
	@@ 1.5 - 1.5 ⇒ -0（RDN）
	TEST_FP3	8, ft, ftsub, rf5, rf6, 0x000000003FC00000, rf7, 0x000000003FC00000, 2, 0x0000000080000000, 0x00
	@@ qNaN - 1.0 ⇒ qNaN，不置标志
	TEST_FP3	9, ft, ftsub, rf5, rf6, 0x000000007FC00000, rf7, 0x000000003F800000, 0, 0x000000007FC00000, 0x00
	@@ sNaN - 1.0 ⇒ qNaN + NV
	TEST_FP3	10, ft, ftsub, rf5, rf6, 0x000000007F800001, rf7, 0x000000003F800000, 0, 0x000000007FC00000, 0x01
	@@ +Inf - +Inf ⇒ qNaN + NV
	TEST_FP3	11, ft, ftsub, rf5, rf6, 0x000000007F800000, rf7, 0x000000007F800000, 0, 0x000000007FC00000, 0x01
	@@ +Inf - 1.0 ⇒ +Inf
	TEST_FP3	12, ft, ftsub, rf5, rf6, 0x000000007F800000, rf7, 0x000000003F800000, 0, 0x000000007F800000, 0x00
	@@ ft_max - (-ft_max) ⇒ +Inf + OF|NX（RNE）
	TEST_FP3	13, ft, ftsub, rf5, rf6, 0x000000007F7FFFFF, rf7, 0x00000000FF7FFFFF, 0, 0x000000007F800000, 0x14
	@@ 同一减在 RTZ 下 ⇒ ft_max + OF|NX
	TEST_FP3	14, ft, ftsub, rf5, rf6, 0x000000007F7FFFFF, rf7, 0x00000000FF7FFFFF, 1, 0x000000007F7FFFFF, 0x14
	@@ 1.0 - 2^-25 恰在中点 ⇒ 1.0 + NX（RNE）
	TEST_FP3	15, ft, ftsub, rf5, rf6, 0x000000003F800000, rf7, 0x0000000033000000, 0, 0x000000003F800000, 0x10
	@@ 同一差在 RDN 下 ⇒ 1-2^-24 + NX
	TEST_FP3	16, ft, ftsub, rf5, rf6, 0x000000003F800000, rf7, 0x0000000033000000, 2, 0x000000003F7FFFFF, 0x10

	@@ ---- overlap ----
	@@ 目的 = 源C（rf9 = rf9 - 2.25）
	TEST_FP3	17, ft, ftsub, rf9, rf9, 0x000000003FC00000, rf7, 0x0000000040100000, 0, 0x00000000BF400000, 0x00
	@@ 目的 = 源D（rf9 = rf6 - rf9）
	TEST_FP3	18, ft, ftsub, rf9, rf6, 0x0000000040000000, rf9, 0x000000003FC00000, 0, 0x000000003F000000, 0x00

	@@ ---- 同源补点（m20-testcases-075）：两源同一寄存器、同值（rf6 = 2.25）----
	@@ x − x = 精确零；RNE 下零符号取 +0 ⇒ +0，不置标志（§「精确和为零」零符号规则）
	TEST_FP3	19, ft, ftsub, rf5, rf6, 0x0000000040100000, rf6, 0x0000000040100000, 0, 0x0000000000000000, 0x00

	@@ ---- legality ----
	@@ 目的 rf0 ⇒ ILLI（dst_rf0）
	TEST_FAULT_FP	20, ILLI, 0x44440083

	__TEST_END

	__TEST_SECTIONS
