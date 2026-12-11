@@ id：ut2fo_orri_rf.S — ut2fo orri
@@ 语义：转换族：immu6 三套语义（六档 one-hot / SBZ / 复制个数）互斥。
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/07-floating-point/07-floating-point.inc"

	__TEST_BEGIN
	@@ 规范编码字：dst=rf5 / src=rd6 / immu6=0x00，3 → 3.0（精确）
	TEST_FPCVT_ENC_RF	1, fo, 0x44F85180, rf5, rd6, 0x0000000000000003, 0x4008000000000000, 0x00
	@@ 字段边界：dst=rf63 / src=rd62
	TEST_FPCVT_ENC_RF	2, fo, 0x44FBFF80, rf63, rd62, 0x0000000000000001, 0x3FF0000000000000, 0x00
	@@ 0 → +0（精确）
	TEST_FPCVT_I2F	3, fo, ut2fo, rf5, rd6, 0x0000000000000000, 0x00, 0, 0x0000000000000000, 0x00
	@@ 1 → 1.0（精确）
	TEST_FPCVT_I2F	4, fo, ut2fo, rf5, rd6, 0x0000000000000001, 0x00, 0, 0x3FF0000000000000, 0x00
	@@ 2^20 一类的精确值 → 不置标志
	TEST_FPCVT_I2F	5, fo, ut2fo, rf5, rd6, 0x0000000000100000, 0x00, 0, 0x4130000000000000, 0x00
	@@ 源类型最大值 → 精确装入（SBZ 精确转换）
	TEST_FPCVT_I2F	6, fo, ut2fo, rf5, rd6, 0x00000000FFFFFFFF, 0x00, 0, 0x41EFFFFFFFE00000, 0x00
	@@ 源类型最小值 → 精确装入
	TEST_FPCVT_I2F	7, fo, ut2fo, rf5, rd6, 0x0000000000000000, 0x00, 0, 0x0000000000000000, 0x00
	@@ SBZ 与 rf0 无关：rf0=RDN 下仍精确（不读环境）
	TEST_FPCVT_I2F	8, fo, ut2fo, rf5, rd6, 0x00000000FFFFFFFF, 0x00, 2, 0x41EFFFFFFFE00000, 0x00
	@@ 源/目的同号（rf6 ← rd6，不同寄存器组）
	TEST_FPCVT_I2F	9, fo, ut2fo, rf6, rd6, 0x0000000000000005, 0x00, 0, 0x4014000000000000, 0x00
	@@ 窗口顶端同号（rf63 ← rd63）
	TEST_FPCVT_I2F	10, fo, ut2fo, rf63, rd63, 0x000000000000003F, 0x00, 0, 0x404F800000000000, 0x00
	@@ 源为 rd0（硬连零，读出 0）：0 → +0（精确，不置标志；宏内跳过对 rd0 的装载）
	TEST_FPCVT_I2F	11, fo, ut2fo, rf5, rd0, 0x0000000000000000, 0x00, 0, 0x0000000000000000, 0x00
	@@ legality：目的 rf0 ⇒ ILLI（dst_rf0）
	TEST_FAULT_FP	12, ILLI, 0x44F80180
	@@ legality：SBZ 非 0（immu6=0x01）⇒ ILLI（encode_sbz）
	TEST_FAULT_FP	13, ILLI, 0x44F85181
	@@ legality：SBZ 非 0（immu6=0x20）⇒ ILLI（encode_sbz）
	TEST_FAULT_FP	14, ILLI, 0x44F851A0

	__TEST_END

	__TEST_SECTIONS
