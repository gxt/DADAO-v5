@@ id：fornd_orri_rf.S — fornd orri
@@ 语义：取整：fornd rfHB, rfHC, immu6
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ `fo` 形式按整 64 位写入

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/07-floating-point/07-floating-point.inc"

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 规范编码字：dst=rf5 / src=rf6 / immu6=0x01（RNE），2.5 → 2.0
	TEST_FPRND_ENC	1, 0x442C5181, rf5, rf6, 0x4320000000000001, 0, 0x4320000000000000, 0x00
	@@ 字段边界：dst=rf63 / src=rf62 / immu6=0x20（动态）＋rf0=RTZ，-2.7 → -2.0 + NX
	TEST_FPRND_ENC	2, 0x442FFFA0, rf63, rf62, 0xC00599999999999A, 1, 0xC000000000000000, 0x10

	@@ ---- semantic ----
	@@ 2.5 RNE（平局取偶）→ 2.0，静态档不置 NX
	TEST_FPRND	3, fornd, rf5, rf6, 0x4320000000000001, 0x01, 0, 0x4320000000000000, 0x00
	@@ 2.5 RNA（平局远离 0）→ 3.0，静态档不置 NX
	TEST_FPRND	4, fornd, rf5, rf6, 0x4320000000000001, 0x02, 0, 0x4320000000000002, 0x00
	@@ -2.7 RTZ → -2.0
	TEST_FPRND	5, fornd, rf5, rf6, 0xC00599999999999A, 0x04, 0, 0xC000000000000000, 0x00
	@@ 2.1 RUP（向 +∞）→ 3.0
	TEST_FPRND	6, fornd, rf5, rf6, 0x4000CCCCCCCCCCCD, 0x08, 0, 0x4008000000000000, 0x00
	@@ -2.1 RDN（向 −∞）→ -3.0
	TEST_FPRND	7, fornd, rf5, rf6, 0xC000CCCCCCCCCCCD, 0x10, 0, 0xC008000000000000, 0x00
	@@ 2.5 动态档 0x20 读 rf0=RNE → 2.0 + NX（结果≠输入）
	TEST_FPRND	8, fornd, rf5, rf6, 0x4320000000000001, 0x20, 0, 0x4320000000000000, 0x10
	@@ 2.1 动态档 0x20 读 rf0=RUP → 3.0 + NX
	TEST_FPRND	9, fornd, rf5, rf6, 0x4000CCCCCCCCCCCD, 0x20, 3, 0x4008000000000000, 0x10
	@@ 3.0 动态档 0x20 结果精确 ⇒ 不置 NX
	TEST_FPRND	10, fornd, rf5, rf6, 0x4008000000000000, 0x20, 0, 0x4008000000000000, 0x00
	@@ 静态 RNE（0x01）不受 rf0=RUP 影响 → 2.5 仍 2.0、不置 NX
	TEST_FPRND	11, fornd, rf5, rf6, 0x4320000000000001, 0x01, 3, 0x4320000000000000, 0x00

	@@ ---- boundary ----
	@@ -0.5 RTZ → -0（取整结果为 0 时沿用输入符号）
	TEST_FPRND	12, fornd, rf7, rf8, 0xBFE0000000000000, 0x04, 0, 0x8000000000000000, 0x00
	@@ +0.5 RNE → +0（平局取偶）
	TEST_FPRND	13, fornd, rf7, rf8, 0x3FE0000000000000, 0x01, 0, 0x0000000000000000, 0x00
	@@ -0.0 RNE → -0（零的符号保留）
	TEST_FPRND	14, fornd, rf7, rf8, 0x8000000000000000, 0x01, 0, 0x8000000000000000, 0x00
	@@ 最小次正规 → +0（|x|<1）
	TEST_FPRND	15, fornd, rf7, rf8, 0x0000000000000001, 0x01, 0, 0x0000000000000000, 0x00
	@@ 最大次正规 → +0（绝对值 < 1）
	TEST_FPRND	16, fornd, rf7, rf8, 0x000FFFFFFFFFFFFF, 0x01, 0, 0x0000000000000000, 0x00
	@@ 2^p（已是整数，且 |x| ≥ 2^p ⇒ 原样返回）
	TEST_FPRND	17, fornd, rf7, rf8, 0x4340000000000000, 0x08, 0, 0x4340000000000000, 0x00
	@@ 最大有限值 → 原样返回
	TEST_FPRND	18, fornd, rf7, rf8, 0x7FEFFFFFFFFFFFFF, 0x01, 0, 0x7FEFFFFFFFFFFFFF, 0x00
	@@ +Inf → +Inf（原样、不置标志）
	TEST_FPRND	19, fornd, rf7, rf8, 0x7FF0000000000000, 0x01, 0, 0x7FF0000000000000, 0x00
	@@ -Inf（RDN 档）→ -Inf
	TEST_FPRND	20, fornd, rf7, rf8, 0xFFF0000000000000, 0x10, 0, 0xFFF0000000000000, 0x00
	@@ qNaN → canonical qNaN（符号 0、payload 归零）、不置 NV
	TEST_FPRND	21, fornd, rf7, rf8, 0x7FF8000000000123, 0x01, 0, 0x7FF8000000000000, 0x00
	@@ sNaN（RUP 档）→ canonical qNaN + NV
	TEST_FPRND	22, fornd, rf7, rf8, 0x7FF0000000000001, 0x08, 0, 0x7FF8000000000000, 0x01

	@@ ---- overlap ----
	@@ 目的 = 源（先读后写）：-3.5 RNE → -4.0
	TEST_FPRND	23, fornd, rf9, rf9, 0xC00C000000000000, 0x01, 0, 0xC010000000000000, 0x00
	@@ 源 = rf0（FCSR 低 32 位是 ft canonical qNaN）→ qNaN、不置 NV
	TEST_FPRND	24, fornd, rf9, rf0, 0x7FF8000000000000, 0x01, 0, 0x7FF8000000000000, 0x00

	@@ ---- 收窄补点（m13-testcases-044；原 C 探针覆盖、本载体缺的负平局/动态方向）----
	@@ −2.5 RNA（平局远离 0）⇒ −3.0；静态档不置 NX（`spec/SimRISC-07`）
	TEST_FPRND	25, fornd, rf5, rf6, 0xC004000000000000, 0x02, 0, 0xC008000000000000, 0x00
	@@ −2.5 RNE（平局取偶）⇒ −2.0；静态档不置 NX
	TEST_FPRND	26, fornd, rf5, rf6, 0xC004000000000000, 0x01, 0, 0xC000000000000000, 0x00
	@@ +2.5 动态 0x20 读 rf0=RDN（10）⇒ +2.0 + NX（结果 ≠ 输入）
	TEST_FPRND	27, fornd, rf5, rf6, 0x4004000000000000, 0x20, 2, 0x4000000000000000, 0x10
	@@ −2.5 动态 0x20 读 rf0=RUP（11）⇒ −2.0 + NX
	TEST_FPRND	28, fornd, rf5, rf6, 0xC004000000000000, 0x20, 3, 0xC000000000000000, 0x10
	@@ 动态档 0x20 输入 qNaN ⇒ canonical qNaN；NaN 只做 canonical 化 ⇒ 不置 NX
	TEST_FPRND	29, fornd, rf5, rf6, 0x7FF8000000000123, 0x20, 0, 0x7FF8000000000000, 0x00
	@@ 动态档 0x20 输入 sNaN ⇒ canonical qNaN + NV（canonical 化仍不置 NX）
	TEST_FPRND	30, fornd, rf5, rf6, 0x7FF0000000000001, 0x20, 0, 0x7FF8000000000000, 0x01
	@@ RUP 档取整结果为 0 时沿用输入符号：−0.5 ⇒ −0（不是 +0）
	TEST_FPRND	31, fornd, rf5, rf6, 0xBFE0000000000000, 0x08, 0, 0x8000000000000000, 0x00

	@@ ---- legality ----
	@@ 目的 rf0 ⇒ ILLI（dst_rf0）
	TEST_FAULT_FP	32, ILLI, 0x442C0181
	@@ immu6=0x00 非 one-hot ⇒ ILLI（encode_onehot）
	TEST_FAULT_FP	33, ILLI, 0x442C5180
	@@ immu6=0x03 非 one-hot ⇒ ILLI
	TEST_FAULT_FP	34, ILLI, 0x442C5183
	@@ immu6=0x30 多位同置 ⇒ ILLI
	TEST_FAULT_FP	35, ILLI, 0x442C51B0

	__TEST_END

	__TEST_SECTIONS
