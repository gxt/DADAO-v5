@@ id：mul.sw_orrr_rd.S — mul.sw orrr
@@ 语义：rdHB ← 符号扩展16(rdHC[15:0] × rdHD[15:0])；32 位积只留低 16 位，结果符号扩展
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ [1] （原 YAML 并入）encoding: word matches opcodes.yaml mask/value, fields legal, no ILLI
	.dd.t32	0x42C41000
	__CHECK_RD   1, rd1, 0x0000000000000000

	@@ [2] （原 YAML 并入）mul.sw: rd2=0x32, rd3=0x1e, bits=16
	set.rd	rd2, 0x0000000000000032
	set.rd	rd3, 0x000000000000001E
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x42C41083
	__CHECK_RD   2, rd1, 0x00000000000005DC

	@@ [3] （原 YAML 并入）boundary mul.sw: rd2=0x40, rd3=0x40
	set.rd	rd2, 0x0000000000000040
	set.rd	rd3, 0x0000000000000040
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x42C41083
	__CHECK_RD   3, rd1, 0x0000000000001000

	@@ [4] 最大寄存器字段：rd63 = rd1 × rd2，0x8000 × 0x8000 = 0x40000000 ⇒ 低 16 位 0
	set.rd	rd1, 0x0000000000008000
	set.rd	rd2, 0x0000000000008000
	.dd.t32	0x42C7F042
	__CHECK_RD   4, rd63, 0x0000000000000000

	@@ [5] 0x0032 × 0x001E = 0x05DC（正积符号扩展为同值）
	TEST_AR_ORRR     5, mul.sw, rd5, 0x0000000000000000, rd6, 0x0000000000000032, rd7, 0x000000000000001E, 0x00000000000005DC

	@@ [6] −1 × 5 = −5 ⇒ 64 位全 1 减 4
	TEST_AR_ORRR     6, mul.sw, rd5, 0x0000000000000000, rd6, 0x000000000000FFFF, rd7, 0x0000000000000005, 0xFFFFFFFFFFFFFFFB

	@@ [7] 0x7FFF × 2 = 0xFFFE ⇒ 符号扩展 −2
	TEST_AR_ORRR     7, mul.sw, rd5, 0x0000000000000000, rd6, 0x0000000000007FFF, rd7, 0x0000000000000002, 0xFFFFFFFFFFFFFFFE

	@@ [8] 0xFFFF × 0xFFFF = 1 ⇒ 1（负×负为正）
	TEST_AR_ORRR     8, mul.sw, rd5, 0x0000000000000000, rd6, 0x000000000000FFFF, rd7, 0x000000000000FFFF, 0x0000000000000001

	@@ [9] 0x8000 × 2 = 0x10000 ⇒ 0
	TEST_AR_ORRR     9, mul.sw, rd5, 0x0000000000000000, rd6, 0x0000000000008000, rd7, 0x0000000000000002, 0x0000000000000000

	@@ [10] −32768 × −1 = 32768 ⇒ 低 16 位 0x8000 ⇒ 符号扩展回 −32768
	TEST_AR_ORRR     10, mul.sw, rd5, 0x0000000000000000, rd6, 0x0000000000008000, rd7, 0x000000000000FFFF, 0xFFFFFFFFFFFF8000

	@@ [11] 源高位不参与：低 16 位 −2 × 3 = −6
	TEST_AR_ORRR     11, mul.sw, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFFFE, rd7, 0x0000000000000003, 0xFFFFFFFFFFFFFFFA

	@@ [12] rd0 作源 C ⇒ 0
	TEST_AR_ORRR     12, mul.sw, rd5, 0x0000000000000000, rd0, 0x0000000000000000, rd7, 0x000000000000FFFF, 0x0000000000000000

	@@ [13] rd0 作源 D ⇒ 0
	TEST_AR_ORRR     13, mul.sw, rd5, 0x0000000000000000, rd6, 0x000000000000FFFF, rd0, 0x0000000000000000, 0x0000000000000000

	@@ [14] 目的=源C（原地）：rd9 = −1 × 3 = −3
	TEST_AR_ORRR     14, mul.sw, rd9, 0x000000000000FFFF, rd9, 0x000000000000FFFF, rd8, 0x0000000000000003, 0xFFFFFFFFFFFFFFFD

	@@ [15] 目的=源D（原地）：rd9 = −1 × rd9(3) = −3
	TEST_AR_ORRR     15, mul.sw, rd9, 0x0000000000000003, rd8, 0x000000000000FFFF, rd9, 0x0000000000000003, 0xFFFFFFFFFFFFFFFD

	@@ [16] 两源同名：0x0101 × 0x0101 ⇒ 0x0201（正数不扩展符号）
	TEST_AR_ORRR     16, mul.sw, rd5, 0x0000000000000000, rd10, 0x0000000000000101, rd10, 0x0000000000000101, 0x0000000000000201

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ [17] （原 YAML 并入）legality mul.sw: dest=rd0/rb0 → ILLI (dst_rd0)
	TEST_FAULT_ALU3     17, mul.sw, ILLI, rd0, rd0, rd0

	@@ [18] dst_rd0：目的 rd0 ⇒ ILLI（`dst_rd0`）
	TEST_FAULT_ALU3     18, mul.sw, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
