@@ id：mul.uw_orrr_rd.S — mul.uw orrr
@@ 语义：rdHB ← 零扩展16(rdHC[15:0] × rdHD[15:0])；32 位积只留低 16 位（高位静默丢弃），结果零扩展
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ [1] （原 YAML 并入）encoding: word matches opcodes.yaml mask/value, fields legal, no ILLI
	.dd.t32	0x42C01000
	__CHECK_RD   1, rd1, 0x0000000000000000

	@@ [2] （原 YAML 并入）mul.uw: rd2=0x32, rd3=0x1e, bits=16
	set.rd	rd2, 0x0000000000000032
	set.rd	rd3, 0x000000000000001E
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x42C01083
	__CHECK_RD   2, rd1, 0x00000000000005DC

	@@ [3] （原 YAML 并入）boundary mul.uw: rd2=0x80, rd3=0x80
	set.rd	rd2, 0x0000000000000080
	set.rd	rd3, 0x0000000000000080
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x42C01083
	__CHECK_RD   3, rd1, 0x0000000000004000

	@@ [4] 最大寄存器字段：rd63 = rd1 × rd2，0x0100 × 0x0100 = 0x10000 ⇒ 低 16 位 0
	set.rd	rd1, 0x0000000000000100
	set.rd	rd2, 0x0000000000000100
	.dd.t32	0x42C3F042
	__CHECK_RD   4, rd63, 0x0000000000000000

	@@ [5] 300 × 200 = 60000 = 0xEA60（零扩展）
	TEST_AR_ORRR     5, mul.uw, rd5, 0x0000000000000000, rd6, 0x000000000000012C, rd7, 0x00000000000000C8, 0x000000000000EA60

	@@ [6] 5 × 7 = 35
	TEST_AR_ORRR     6, mul.uw, rd5, 0x0000000000000000, rd6, 0x0000000000000005, rd7, 0x0000000000000007, 0x0000000000000023

	@@ [7] 0xFFFF × 0xFFFF = 0xFFFE0001 ⇒ 低 16 位 1
	TEST_AR_ORRR     7, mul.uw, rd5, 0x0000000000000000, rd6, 0x000000000000FFFF, rd7, 0x000000000000FFFF, 0x0000000000000001

	@@ [8] 0x8000 × 2 = 0x10000 ⇒ 0
	TEST_AR_ORRR     8, mul.uw, rd5, 0x0000000000000000, rd6, 0x0000000000008000, rd7, 0x0000000000000002, 0x0000000000000000

	@@ [9] 0x7FFF × 2 = 0xFFFE
	TEST_AR_ORRR     9, mul.uw, rd5, 0x0000000000000000, rd6, 0x0000000000007FFF, rd7, 0x0000000000000002, 0x000000000000FFFE

	@@ [10] 0xFFFF × 0x8000 ⇒ 低 16 位 0x8000
	TEST_AR_ORRR     10, mul.uw, rd5, 0x0000000000000000, rd6, 0x000000000000FFFF, rd7, 0x0000000000008000, 0x0000000000008000

	@@ [11] 源高位不参与：低 16 位 2 × 3 = 6
	TEST_AR_ORRR     11, mul.uw, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFF0002, rd7, 0x0000000000000003, 0x0000000000000006

	@@ [12] rd0 作源 C ⇒ 0
	TEST_AR_ORRR     12, mul.uw, rd5, 0x0000000000000000, rd0, 0x0000000000000000, rd7, 0x000000000000FFFF, 0x0000000000000000

	@@ [13] rd0 作源 D ⇒ 0
	TEST_AR_ORRR     13, mul.uw, rd5, 0x0000000000000000, rd6, 0x000000000000FFFF, rd0, 0x0000000000000000, 0x0000000000000000

	@@ [14] 目的=源C（原地）：rd9 = 3 × 5 = 15
	TEST_AR_ORRR     14, mul.uw, rd9, 0x0000000000000003, rd9, 0x0000000000000003, rd8, 0x0000000000000005, 0x000000000000000F

	@@ [15] 目的=源D（原地）：rd9 = 3 × rd9(5) = 15
	TEST_AR_ORRR     15, mul.uw, rd9, 0x0000000000000005, rd8, 0x0000000000000003, rd9, 0x0000000000000005, 0x000000000000000F

	@@ [16] 两源同名：0x0101 × 0x0101 = 0x10201 ⇒ 0x0201
	TEST_AR_ORRR     16, mul.uw, rd5, 0x0000000000000000, rd10, 0x0000000000000101, rd10, 0x0000000000000101, 0x0000000000000201

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ [17] （原 YAML 并入）legality mul.uw: dest=rd0/rb0 → ILLI (dst_rd0)
	TEST_FAULT_ALU3     17, mul.uw, ILLI, rd0, rd0, rd0

	@@ [18] dst_rd0：目的 rd0 ⇒ ILLI（`dst_rd0`）
	TEST_FAULT_ALU3     18, mul.uw, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
