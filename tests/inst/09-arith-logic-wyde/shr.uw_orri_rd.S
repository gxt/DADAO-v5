@@ id：shr.uw_orri_rd.S — shr.uw orri
@@ 语义：rdHB ← 零扩展16(rdHC[15:0] >> immu6)（逻辑右移，高位补零）
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ [1] （原 YAML 并入）encoding: word matches opcodes.yaml mask/value, fields legal, no ILLI
	.dd.t32	0x42681001
	__CHECK_RD   1, rd1, 0x0000000000000000

	@@ [2] （原 YAML 并入）shr.uw orri: rd2(src)=0xf0f0f0f0f0f0f0f, immu6=2, N=15
	set.rd	rd2, 0x0F0F0F0F0F0F0F0F
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x42681082
	__CHECK_RD   2, rd1, 0x00000000000003C3

	@@ [3] （原 YAML 并入）boundary shr.uw orri: rd2(src)=0xf0f0f0f0f0f0f0f, immu6=15=N, N=15
	set.rd	rd2, 0x0F0F0F0F0F0F0F0F
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x4268108F
	__CHECK_RD   3, rd1, 0x0000000000000000

	@@ [4] 最大寄存器字段：rd63 = rd1 >> 15，0x8000 ⇒ 1
	set.rd	rd1, 0x0000000000008000
	.dd.t32	0x426BF04F
	__CHECK_RD   4, rd63, 0x0000000000000001

	@@ [5] 0x1234 >> 4 = 0x0123
	TEST_AR_ORRI     5, shr.uw, rd5, 0x0000000000000000, rd6, 0x0000000000001234, 4, 0x0000000000000123

	@@ [6] 0x00FF >> 8 = 0（低半字节移出）
	TEST_AR_ORRI     6, shr.uw, rd5, 0x0000000000000000, rd6, 0x00000000000000FF, 8, 0x0000000000000000

	@@ [7] 0x8000 >> 8 = 0x0080（逻辑：不补符号位）
	TEST_AR_ORRI     7, shr.uw, rd5, 0x0000000000000000, rd6, 0x0000000000008000, 8, 0x0000000000000080

	@@ [8] imm=0 ⇒ 原值（低 16 位，零扩展）
	TEST_AR_ORRI     8, shr.uw, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFFFF, 0, 0x000000000000FFFF

	@@ [9] imm=1：0xFFFF >> 1 = 0x7FFF（高位补零）
	TEST_AR_ORRI     9, shr.uw, rd5, 0x0000000000000000, rd6, 0x000000000000FFFF, 1, 0x0000000000007FFF

	@@ [10] imm=15：0x8000 >> 15 = 1
	TEST_AR_ORRI     10, shr.uw, rd5, 0x0000000000000000, rd6, 0x0000000000008000, 15, 0x0000000000000001

	@@ [11] 源高位不参与：低 16 位 0xFF00 >> 8 = 0x00FF
	TEST_AR_ORRI     11, shr.uw, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFF00, 8, 0x00000000000000FF

	@@ [12] rd0 作源 C ⇒ 0
	TEST_AR_ORRI     12, shr.uw, rd5, 0x0000000000000000, rd0, 0x0000000000000000, 5, 0x0000000000000000

	@@ [13] 目的=源C（原地）：rd9 = rd9(0x0100) >> 4 = 0x10
	TEST_AR_ORRI     13, shr.uw, rd9, 0x0000000000000100, rd9, 0x0000000000000100, 4, 0x0000000000000010

	@@ [14] 目的=源C（原地）：rd9 = rd9(0x8000) >> 8 = 0x0080
	TEST_AR_ORRI     14, shr.uw, rd9, 0x0000000000008000, rd9, 0x0000000000008000, 8, 0x0000000000000080

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ [15] （原 YAML 并入）legality shr.uw: dest=rd0/rb0 → ILLI (dst_rd0)
	TEST_FAULT_ALU_ORRI 15, shr.uw, ILLI, rd0, rd0, 0

	@@ [16] immu6 = 16 > 15 ⇒ ILLI（`encode_sbz`）
	TEST_FAULT_ALU_ORRI 16, shr.uw, ILLI, rd1, rd2, 16

	@@ [17] immu6 = 63 > 15 ⇒ ILLI（`encode_sbz`）
	TEST_FAULT_ALU_ORRI 17, shr.uw, ILLI, rd1, rd2, 63

	@@ [18] dst_rd0：目的 rd0 ⇒ ILLI（`dst_rd0`）
	TEST_FAULT_ALU_ORRI 18, shr.uw, ILLI, rd0, rd6, 1

	__TEST_SECTIONS
