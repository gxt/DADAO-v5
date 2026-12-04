@@ id：fosclb_orrr_rf.S — fosclb orrr
@@ 语义：缩放：fosclb rfHB, rfHC, rdHD
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ `fo` 形式按整 64 位写入

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/07-floating-point/07-floating-point.inc"

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 规范编码字：dst=rf5 / src=rf6 / 第三域 = rd7（指数 2）：1.5×2^2 = 6.0
	TEST_FPSCLB_ENC	1, 0x44745187, rf5, rf6, 0x3FF8000000000000, rd7, 0x0000000000000002, 0, 0x4018000000000000, 0x00
	@@ 字段边界：dst=rf63 / src=rf62 / rd63（指数 -3）：1.25×2^-3 = 0.15625
	TEST_FPSCLB_ENC	2, 0x4477FFBF, rf63, rf62, 0x3FF4000000000000, rd63, 0xFFFFFFFFFFFFFFFD, 0, 0x3FC4000000000000, 0x00

	@@ ---- semantic ----
	@@ 1.0×2^3 = 8.0（精确、不置标志）
	TEST_FPSCLB	3, fosclb, rf5, rf6, 0x3FF0000000000000, rd7, 0x0000000000000003, 0, 0x4020000000000000, 0x00
	@@ -1.5×2^2 = -6.0
	TEST_FPSCLB	4, fosclb, rf5, rf6, 0xBFF8000000000000, rd7, 0x0000000000000002, 0, 0xC018000000000000, 0x00
	@@ 1.0×2^-1 = 0.5（负指数按有符号 64 位解释）
	TEST_FPSCLB	5, fosclb, rf5, rf6, 0x3FF0000000000000, rd7, 0xFFFFFFFFFFFFFFFF, 0, 0x3FE0000000000000, 0x00
	@@ 指数源 = rd0 ⇒ 指数 0：1.5×2^0 = 1.5
	TEST_FPSCLB	6, fosclb, rf5, rf6, 0x3FF8000000000000, rd0, 0x0000000000000000, 0, 0x3FF8000000000000, 0x00
	@@ 最小次正规 ×2^1 = 2^-1073（精确次正规、不置 UF）
	TEST_FPSCLB	7, fosclb, rf5, rf6, 0x0000000000000001, rd7, 0x0000000000000001, 0, 0x0000000000000002, 0x00
	@@ 1.25×2^-3 = 0.15625（精确）
	TEST_FPSCLB	8, fosclb, rf5, rf6, 0x3FF4000000000000, rd7, 0xFFFFFFFFFFFFFFFD, 0, 0x3FC4000000000000, 0x00
	@@ 零保持符号：-0.0×2^5 = -0.0
	TEST_FPSCLB	9, fosclb, rf5, rf6, 0x8000000000000000, rd7, 0x0000000000000005, 0, 0x8000000000000000, 0x00

	@@ ---- boundary ----
	@@ 最大有限值×2^1 ⇒ +Inf + OF|NX（RNE 溢出取 Inf）
	TEST_FPSCLB	10, fosclb, rf7, rf8, 0x7FEFFFFFFFFFFFFF, rd7, 0x0000000000000001, 0, 0x7FF0000000000000, 0x14
	@@ 最大有限值×2^-1 = 精确减半（无标志）
	TEST_FPSCLB	11, fosclb, rf7, rf8, 0x7FEFFFFFFFFFFFFF, rd7, 0xFFFFFFFFFFFFFFFF, 0, 0x7FDFFFFFFFFFFFFF, 0x00
	@@ 最小正规数×2^-1 = 2^(emin-1)（精确次正规、不置 UF）
	TEST_FPSCLB	12, fosclb, rf7, rf8, 0x0010000000000000, rd7, 0xFFFFFFFFFFFFFFFF, 0, 0x0008000000000000, 0x00
	@@ 1.0×2^-1075 = ½·最小次正规 ⇒ RNE 得 +0 + UF|NX
	TEST_FPSCLB	13, fosclb, rf7, rf8, 0x3FF0000000000000, rd7, 0xFFFFFFFFFFFFFBCD, 0, 0x0000000000000000, 0x18
	@@ 同一值在 rf0=RUP 下 ⇒ 最小次正规 + UF|NX（动态模式生效）
	TEST_FPSCLB	14, fosclb, rf7, rf8, 0x3FF0000000000000, rd7, 0xFFFFFFFFFFFFFBCD, 3, 0x0000000000000001, 0x18
	@@ 1.0×2^2000 ⇒ +Inf + OF|NX
	TEST_FPSCLB	15, fosclb, rf7, rf8, 0x3FF0000000000000, rd7, 0x00000000000007D0, 0, 0x7FF0000000000000, 0x14
	@@ 1.0×2^-2000 ⇒ +0 + UF|NX
	TEST_FPSCLB	16, fosclb, rf7, rf8, 0x3FF0000000000000, rd7, 0xFFFFFFFFFFFFF830, 0, 0x0000000000000000, 0x18
	@@ +Inf×2^5 = +Inf（不置标志）
	TEST_FPSCLB	17, fosclb, rf7, rf8, 0x7FF0000000000000, rd7, 0x0000000000000005, 0, 0x7FF0000000000000, 0x00
	@@ -Inf×2^-5 = -Inf
	TEST_FPSCLB	18, fosclb, rf7, rf8, 0xFFF0000000000000, rd7, 0xFFFFFFFFFFFFFFFB, 0, 0xFFF0000000000000, 0x00
	@@ qNaN×2^3 = canonical qNaN（不置 NV）
	TEST_FPSCLB	19, fosclb, rf7, rf8, 0x7FF8000000000123, rd7, 0x0000000000000003, 0, 0x7FF8000000000000, 0x00
	@@ sNaN×2^3 = canonical qNaN + NV
	TEST_FPSCLB	20, fosclb, rf7, rf8, 0x7FF0000000000001, rd7, 0x0000000000000003, 0, 0x7FF8000000000000, 0x01
	@@ +0×2^5 = +0（零保持符号）
	TEST_FPSCLB	21, fosclb, rf7, rf8, 0x0000000000000000, rd7, 0x0000000000000005, 0, 0x0000000000000000, 0x00

	@@ ---- overlap ----
	@@ 目的 = 源（先读后写）：1.5×2^2 = 6.0
	TEST_FPSCLB	22, fosclb, rf9, rf9, 0x3FF8000000000000, rd7, 0x0000000000000002, 0, 0x4018000000000000, 0x00

	@@ ---- legality ----
	@@ 目的 rf0 ⇒ ILLI（dst_rf0）
	TEST_FAULT_FP	23, ILLI, 0x44740187

	__TEST_END

	__TEST_SECTIONS
