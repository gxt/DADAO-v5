@@ id：rol.w_orri_rd.S — rol.w orri
@@ 语义：rdHB ← 零扩展16(rol(rdHC[15:0], immu6))；旋转量取 immu6（0..15），结果零扩展写满 64 位（`sdd/spec/SimRISC-09`）
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ [1] （原 YAML 并入）encoding: word matches opcodes.yaml mask/value, fields legal, no ILLI
	set.rd	rd2, 0x0000000000000000
	.dd.t32	0x42641080
	__CHECK_RD   1, rd1, 0x0000000000000000

	@@ [2] （原 YAML 并入）rol.w orri: rd2(src)=0xFFFFFFFFFFFFBEEF immu6=0, W=16
	set.rd	rd2, 0xFFFFFFFFFFFFBEEF
	set.rd	rd1, 0xFFFFFFFFFFFFFFFF
	.dd.t32	0x42641080
	__CHECK_RD   2, rd1, 0x000000000000BEEF

	@@ [3] （原 YAML 并入）rol.w orri: rd2(src)=0xFFFFFFFFFFFFBEEF immu6=1, W=16
	set.rd	rd2, 0xFFFFFFFFFFFFBEEF
	set.rd	rd1, 0xFFFFFFFFFFFFFFFF
	.dd.t32	0x42641081
	__CHECK_RD   3, rd1, 0x0000000000007DDF

	@@ [4] （原 YAML 并入）rol.w orri: rd2(src)=0xFFFFFFFFFFFFBEEF immu6=14, W=16
	set.rd	rd2, 0xFFFFFFFFFFFFBEEF
	set.rd	rd1, 0xFFFFFFFFFFFFFFFF
	.dd.t32	0x4264108E
	__CHECK_RD   4, rd1, 0x000000000000EFBB

	@@ [5] （原 YAML 并入）rol.w orri: rd2(src)=0xFFFFFFFFFFFFBEEF immu6=15, W=16
	set.rd	rd2, 0xFFFFFFFFFFFFBEEF
	set.rd	rd1, 0xFFFFFFFFFFFFFFFF
	.dd.t32	0x4264108F
	__CHECK_RD   5, rd1, 0x000000000000DF77

	@@ [6] （原 YAML 并入）boundary rol.w orri: immu6=15=W-1, W=16
	set.rd	rd2, 0xFFFFFFFFFFFFBEEF
	set.rd	rd1, 0xFFFFFFFFFFFFFFFF
	.dd.t32	0x4264108F
	__CHECK_RD   6, rd1, 0x000000000000DF77

	@@ [7] 最大寄存器字段：rd63 = rol.w(rd1, imm=1)，0x8000 ⇒ 0x0001
	set.rd	rd1, 0x0000000000008000
	.dd.t32	0x4267F041
	__CHECK_RD   7, rd63, 0x0000000000000001

	@@ [8] imm=8：0xABCD ⇒ 0xCDAB（半字交换）
	TEST_AR_ORRI     8, rol.w, rd5, 0x0000000000000000, rd6, 0x000000000000ABCD, 8, 0x000000000000CDAB

	@@ [9] imm=4：0x1234 ⇒ 0x2341
	TEST_AR_ORRI     9, rol.w, rd5, 0x0000000000000000, rd6, 0x0000000000001234, 4, 0x0000000000002341

	@@ [10] 0x00FF << 8 = 0xFF00
	TEST_AR_ORRI     10, rol.w, rd5, 0x0000000000000000, rd6, 0x00000000000000FF, 8, 0x000000000000FF00

	@@ [11] imm=0 ⇒ 原值（低 16 位，零扩展）
	TEST_AR_ORRI     11, rol.w, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFFFF, 0, 0x000000000000FFFF

	@@ [12] imm=15：0x0001 ⇒ 0x8000
	TEST_AR_ORRI     12, rol.w, rd5, 0x0000000000000000, rd6, 0x0000000000000001, 15, 0x0000000000008000

	@@ [13] rd0 作源 C ⇒ 0
	TEST_AR_ORRI     13, rol.w, rd5, 0x0000000000000000, rd0, 0x0000000000000000, 7, 0x0000000000000000

	@@ [14] 目的=源C（原地）：rd9 = rol.w(rd9=0x1234, imm=4) ⇒ 0x2341
	TEST_AR_ORRI     14, rol.w, rd9, 0x0000000000001234, rd9, 0x0000000000001234, 4, 0x0000000000002341

	@@ [15] 目的=源C（原地）：rd9 = rol.w(rd9=0x1234, imm=8) ⇒ 0x3412
	TEST_AR_ORRI     15, rol.w, rd9, 0x0000000000001234, rd9, 0x0000000000001234, 8, 0x0000000000003412

	@@ [16] 目的=源C（原地）：rd9 = rol.w(rd9=0x0001, imm=1) ⇒ 0x0002
	TEST_AR_ORRI     16, rol.w, rd9, 0x0000000000000001, rd9, 0x0000000000000001, 1, 0x0000000000000002

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ [17] （原 YAML 并入）legality rol.w orri: immu6=16 > W-1=15 -> ILLI (encode_sbz)
	TEST_FAULT_ALU_ORRI 17, rol.w, ILLI, rd1, rd2, 16

	@@ [18] （原 YAML 并入）legality rol.w: dest rdHB=rd0 -> ILLI (dst_rd0)
	TEST_FAULT_ALU_ORRI 18, rol.w, ILLI, rd0, rd2, 0

	@@ [19] immu6 = 16 > 15 ⇒ ILLI（`encode_sbz`）
	TEST_FAULT_ALU_ORRI 19, rol.w, ILLI, rd1, rd2, 16

	@@ [20] immu6 = 63 > 15 ⇒ ILLI（`encode_sbz`）
	TEST_FAULT_ALU_ORRI 20, rol.w, ILLI, rd1, rd2, 63

	__TEST_SECTIONS
