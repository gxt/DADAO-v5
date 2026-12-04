@@ id：shr.sw_orri_rd.S — shr.sw orri
@@ 语义：rdHB ← 符号扩展16(rdHC[15:0] >> immu6)（算术右移，高位补 rdHC[15]）；rdHB[63:16] = 符号扩展
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ [1] （原 YAML 并入）encoding: word matches opcodes.yaml mask/value, fields legal, no ILLI
	.dd.t32	0x426C1001
	__CHECK_RD   1, rd1, 0x0000000000000000

	@@ [2] （原 YAML 并入）shr.sw orri: rd2(src)=0xf0f0f0f0f0f0f0f, immu6=2, N=15
	set.rd	rd2, 0x0F0F0F0F0F0F0F0F
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x426C1082
	__CHECK_RD   2, rd1, 0x00000000000003C3

	@@ [3] （原 YAML 并入）boundary shr.sw orri: rd2(src)=0xf0f0f0f0f0f0f0f, immu6=15=N, N=15
	set.rd	rd2, 0x0F0F0F0F0F0F0F0F
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x426C108F
	__CHECK_RD   3, rd1, 0x0000000000000000

	@@ [4] 最大寄存器字段：rd63 = rd1 >> 15（算术），0x8000 ⇒ −1（符号填充）
	set.rd	rd1, 0x0000000000008000
	.dd.t32	0x426FF04F
	__CHECK_RD   4, rd63, 0xFFFFFFFFFFFFFFFF

	@@ [5] 0x8000 >> 1 = 0xC000（高位补符号位 1）
	TEST_AR_ORRI     5, shr.sw, rd5, 0x0000000000000000, rd6, 0x0000000000008000, 1, 0xFFFFFFFFFFFFC000

	@@ [6] 0xF000 >> 4 = 0xFF00 ⇒ 符号扩展 −256
	TEST_AR_ORRI     6, shr.sw, rd5, 0x0000000000000000, rd6, 0x000000000000F000, 4, 0xFFFFFFFFFFFFFF00

	@@ [7] imm=0 ⇒ 符号扩展原值（0x8001 ⇒ 负）
	TEST_AR_ORRI     7, shr.sw, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFF8001, 0, 0xFFFFFFFFFFFF8001

	@@ [8] imm=15：0x8000 >> 15 ⇒ −1（15 位全为符号 1）
	TEST_AR_ORRI     8, shr.sw, rd5, 0x0000000000000000, rd6, 0x0000000000008000, 15, 0xFFFFFFFFFFFFFFFF

	@@ [9] imm=15：0x7FFF >> 15 = 0（正数）
	TEST_AR_ORRI     9, shr.sw, rd5, 0x0000000000000000, rd6, 0x0000000000007FFF, 15, 0x0000000000000000

	@@ [10] 源高位不参与：低 16 位 0x8000 >> 8 = 0xFF80
	TEST_AR_ORRI     10, shr.sw, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFF8000, 8, 0xFFFFFFFFFFFFFF80

	@@ [11] rd0 作源 C ⇒ 0
	TEST_AR_ORRI     11, shr.sw, rd5, 0x0000000000000000, rd0, 0x0000000000000000, 5, 0x0000000000000000

	@@ [12] 目的=源C（原地）：rd9 = rd9(0x7FFF) >> 8 = 0x007F
	TEST_AR_ORRI     12, shr.sw, rd9, 0x0000000000007FFF, rd9, 0x0000000000007FFF, 8, 0x000000000000007F

	@@ [13] 目的=源C（原地）：rd9 = rd9(0x8000) >> 8 = 0xFF80（符号扩展）
	TEST_AR_ORRI     13, shr.sw, rd9, 0x0000000000008000, rd9, 0x0000000000008000, 8, 0xFFFFFFFFFFFFFF80

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ [14] （原 YAML 并入）legality shr.sw: dest=rd0/rb0 → ILLI (dst_rd0)
	TEST_FAULT_ALU_ORRI 14, shr.sw, ILLI, rd0, rd0, 0

	@@ [15] immu6 = 16 > 15 ⇒ ILLI（`encode_sbz`）
	TEST_FAULT_ALU_ORRI 15, shr.sw, ILLI, rd1, rd2, 16

	@@ [16] immu6 = 63 > 15 ⇒ ILLI（`encode_sbz`）
	TEST_FAULT_ALU_ORRI 16, shr.sw, ILLI, rd1, rd2, 63

	@@ [17] dst_rd0：目的 rd0 ⇒ ILLI（`dst_rd0`）
	TEST_FAULT_ALU_ORRI 17, shr.sw, ILLI, rd0, rd6, 1

	__TEST_SECTIONS
