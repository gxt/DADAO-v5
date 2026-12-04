@@ id：shl.w_orri_rd.S — shl.w orri
@@ 语义：rdHB ← 零扩展16(rdHC[15:0] << immu6)；移出 16 位窗口的位静默丢弃，结果零扩展
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ [1] （原 YAML 并入）encoding: word matches opcodes.yaml mask/value, fields legal, no ILLI
	.dd.t32	0x42601001
	__CHECK_RD   1, rd1, 0x0000000000000000

	@@ [2] （原 YAML 并入）shl.w orri: rd2(src)=0xf0f0f0f0f0f0f0f, immu6=2, N=15
	set.rd	rd2, 0x0F0F0F0F0F0F0F0F
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x42601082
	__CHECK_RD   2, rd1, 0x0000000000003C3C

	@@ [3] （原 YAML 并入）boundary shl.w orri: rd2(src)=0xf0f0f0f0f0f0f0f, immu6=15=N, N=15
	set.rd	rd2, 0x0F0F0F0F0F0F0F0F
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x4260108F
	__CHECK_RD   3, rd1, 0x0000000000008000

	@@ [4] 最大寄存器字段：rd63 = rd1 << 15，1 ⇒ 0x8000
	set.rd	rd1, 0x0000000000000001
	.dd.t32	0x4263F04F
	__CHECK_RD   4, rd63, 0x0000000000008000

	@@ [5] 0x1234 << 4 = 0x2340
	TEST_AR_ORRI     5, shl.w, rd5, 0x0000000000000000, rd6, 0x0000000000001234, 4, 0x0000000000002340

	@@ [6] 0x00FF << 8 = 0xFF00
	TEST_AR_ORRI     6, shl.w, rd5, 0x0000000000000000, rd6, 0x00000000000000FF, 8, 0x000000000000FF00

	@@ [7] imm=0 ⇒ 原值（低 16 位，零扩展）
	TEST_AR_ORRI     7, shl.w, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFFFF, 0, 0x000000000000FFFF

	@@ [8] imm=1：0x8000 << 1 ⇒ 0（移出 16 位窗口）
	TEST_AR_ORRI     8, shl.w, rd5, 0x0000000000000000, rd6, 0x0000000000008000, 1, 0x0000000000000000

	@@ [9] imm=15：0xFFFF << 15 ⇒ 0x8000
	TEST_AR_ORRI     9, shl.w, rd5, 0x0000000000000000, rd6, 0x000000000000FFFF, 15, 0x0000000000008000

	@@ [10] 源高位不参与：低 16 位 1 << 4 = 0x10
	TEST_AR_ORRI     10, shl.w, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFF0001, 4, 0x0000000000000010

	@@ [11] rd0 作源 C ⇒ 0
	TEST_AR_ORRI     11, shl.w, rd5, 0x0000000000000000, rd0, 0x0000000000000000, 5, 0x0000000000000000

	@@ [12] 目的=源C（原地）：rd9 = rd9(0x0003) << 2 = 0x000C
	TEST_AR_ORRI     12, shl.w, rd9, 0x0000000000000003, rd9, 0x0000000000000003, 2, 0x000000000000000C

	@@ [13] 目的=源C（原地）：rd9 = rd9(0x00FF) << 8 = 0xFF00
	TEST_AR_ORRI     13, shl.w, rd9, 0x00000000000000FF, rd9, 0x00000000000000FF, 8, 0x000000000000FF00

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ [14] （原 YAML 并入）legality shl.w: dest=rd0/rb0 → ILLI (dst_rd0)
	TEST_FAULT_ALU_ORRI 14, shl.w, ILLI, rd0, rd0, 0

	@@ [15] immu6 = 16 > 15 ⇒ ILLI（`encode_sbz`）
	TEST_FAULT_ALU_ORRI 15, shl.w, ILLI, rd1, rd2, 16

	@@ [16] immu6 = 63 > 15 ⇒ ILLI（`encode_sbz`）
	TEST_FAULT_ALU_ORRI 16, shl.w, ILLI, rd1, rd2, 63

	@@ [17] dst_rd0：目的 rd0 ⇒ ILLI（`dst_rd0`）
	TEST_FAULT_ALU_ORRI 17, shl.w, ILLI, rd0, rd6, 1

	__TEST_SECTIONS
