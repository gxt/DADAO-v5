@@ id：add.uw_orrr_rd.S — add.uw orrr
@@ 语义：rdHB ← 零扩展16(rdHC[15:0] + rdHD[15:0])；源只取低 16 位，16 位和的高位静默丢弃，结果零扩展写满 64 位
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ [1] （原 YAML 并入）encoding: word matches opcodes.yaml mask/value, fields legal, no ILLI
	.dd.t32	0x42801000
	__CHECK_RD   1, rd1, 0x0000000000000000

	@@ [2] （原 YAML 并入）add.uw: rd2=0x32, rd3=0x1e, bits=16
	set.rd	rd2, 0x0000000000000032
	set.rd	rd3, 0x000000000000001E
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x42801083
	__CHECK_RD   2, rd1, 0x0000000000000050

	@@ [3] （原 YAML 并入）boundary add.uw: rd2=0x80, rd3=0x80
	set.rd	rd2, 0x0000000000000080
	set.rd	rd3, 0x0000000000000080
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x42801083
	__CHECK_RD   3, rd1, 0x0000000000000100

	@@ [4] 最大寄存器字段：rd63 = rd1 + rd2，0x1234 + 0xFFFF ⇒ 0x1233（进位丢弃）
	set.rd	rd1, 0x0000000000001234
	set.rd	rd2, 0x000000000000FFFF
	.dd.t32	0x4283F042
	__CHECK_RD   4, rd63, 0x0000000000001233

	@@ [5] 0x1234 + 0x00F0 = 0x1324（零扩展）
	TEST_AR_ORRR     5, add.uw, rd5, 0x0000000000000000, rd6, 0x0000000000001234, rd7, 0x00000000000000F0, 0x0000000000001324

	@@ [6] 源高位不参与：低 16 位 0x1234 + 0x0002 = 0x1236
	TEST_AR_ORRR     6, add.uw, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFF1234, rd7, 0x00000000FFFF0002, 0x0000000000001236

	@@ [7] 0xFFFF + 1 ⇒ 0x10000 截到 16 位 = 0（进位丢弃）
	TEST_AR_ORRR     7, add.uw, rd5, 0x0000000000000000, rd6, 0x000000000000FFFF, rd7, 0x0000000000000001, 0x0000000000000000

	@@ [8] 0xFFFF + 0xFFFF ⇒ 0x1FFFE ⇒ 0xFFFE
	TEST_AR_ORRR     8, add.uw, rd5, 0x0000000000000000, rd6, 0x000000000000FFFF, rd7, 0x000000000000FFFF, 0x000000000000FFFE

	@@ [9] 0x7FFF + 0x7FFF ⇒ 0xFFFE（无符号不回绕）
	TEST_AR_ORRR     9, add.uw, rd5, 0x0000000000000000, rd6, 0x0000000000007FFF, rd7, 0x0000000000007FFF, 0x000000000000FFFE

	@@ [10] rd0 作源 C（读出 0）：0 + 0xFFFF = 0xFFFF
	TEST_AR_ORRR     10, add.uw, rd5, 0x0000000000000000, rd0, 0x0000000000000000, rd7, 0x000000000000FFFF, 0x000000000000FFFF

	@@ [11] rd0 作源 D：0x1234 + 0 = 0x1234
	TEST_AR_ORRR     11, add.uw, rd5, 0x0000000000000000, rd6, 0x0000000000001234, rd0, 0x0000000000000000, 0x0000000000001234

	@@ [12] 目的=源C（原地）：rd9 = rd9 + 3，0x0005 + 3 = 8
	TEST_AR_ORRR     12, add.uw, rd9, 0x0000000000000005, rd9, 0x0000000000000005, rd8, 0x0000000000000003, 0x0000000000000008

	@@ [13] 目的=源D（原地）：rd9 = 2 + rd9，2 + 7 = 9
	TEST_AR_ORRR     13, add.uw, rd9, 0x0000000000000007, rd8, 0x0000000000000002, rd9, 0x0000000000000007, 0x0000000000000009

	@@ [14] 两源同名：0x8000 + 0x8000 ⇒ 0x10000 ⇒ 0
	TEST_AR_ORRR     14, add.uw, rd5, 0x0000000000000000, rd10, 0x0000000000008000, rd10, 0x0000000000008000, 0x0000000000000000

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ [15] （原 YAML 并入）legality add.uw: dest=rd0/rb0 → ILLI (dst_rd0)
	TEST_FAULT_ALU3     15, add.uw, ILLI, rd0, rd0, rd0

	@@ [16] dst_rd0：目的 rd0 ⇒ ILLI（`dst_rd0`）
	TEST_FAULT_ALU3     16, add.uw, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
