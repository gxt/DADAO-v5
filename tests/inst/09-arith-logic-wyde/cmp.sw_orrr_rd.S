@@ id：cmp.sw_orrr_rd.S — cmp.sw orrr
@@ 语义：rdHB ← 有符号比较(s16(rdHC[15:0]), s16(rdHD[15:0]))：< ⇒ −1（64 位全 1）、== ⇒ 0、> ⇒ 1
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ [1] （原 YAML 并入）encoding: word matches opcodes.yaml mask/value, fields legal, no ILLI
	.dd.t32	0x42AC1000
	__CHECK_RD   1, rd1, 0x0000000000000000

	@@ [2] （原 YAML 并入）cmp.sw: rd2=0xa, rd3=0x14, bits=16, signed=True
	set.rd	rd2, 0x000000000000000A
	set.rd	rd3, 0x0000000000000014
	.dd.t32	0x42AC1083
	__CHECK_RD   2, rd1, 0xFFFFFFFFFFFFFFFF

	@@ [3] 最大寄存器字段：rd63 = cmp(rd1, rd2)，0x8000(−32768) < 1 ⇒ −1（有符号）
	set.rd	rd1, 0x0000000000008000
	set.rd	rd2, 0x0000000000000001
	.dd.t32	0x42AFF042
	__CHECK_RD   3, rd63, 0xFFFFFFFFFFFFFFFF

	@@ [4] 1 < 2 ⇒ −1
	TEST_AR_ORRR     4, cmp.sw, rd5, 0x0000000000000000, rd6, 0x0000000000000001, rd7, 0x0000000000000002, 0xFFFFFFFFFFFFFFFF

	@@ [5] 5 == 5 ⇒ 0
	TEST_AR_ORRR     5, cmp.sw, rd5, 0x0000000000000000, rd6, 0x0000000000000005, rd7, 0x0000000000000005, 0x0000000000000000

	@@ [6] 9 > 2 ⇒ 1
	TEST_AR_ORRR     6, cmp.sw, rd5, 0x0000000000000000, rd6, 0x0000000000000009, rd7, 0x0000000000000002, 0x0000000000000001

	@@ [7] 0xFFFF(−1) < 0 ⇒ −1（有符号上界）
	TEST_AR_ORRR     7, cmp.sw, rd5, 0x0000000000000000, rd6, 0x000000000000FFFF, rd7, 0x0000000000000000, 0xFFFFFFFFFFFFFFFF

	@@ [8] 0x8000(−32768) < 0x7FFF ⇒ −1
	TEST_AR_ORRR     8, cmp.sw, rd5, 0x0000000000000000, rd6, 0x0000000000008000, rd7, 0x0000000000007FFF, 0xFFFFFFFFFFFFFFFF

	@@ [9] 0x7FFF > 0xFFFF(−1) ⇒ 1
	TEST_AR_ORRR     9, cmp.sw, rd5, 0x0000000000000000, rd6, 0x0000000000007FFF, rd7, 0x000000000000FFFF, 0x0000000000000001

	@@ [10] 源高位不参与：低 16 位 0xFFFF(−1) vs 0 ⇒ −1
	TEST_AR_ORRR     10, cmp.sw, rd5, 0x0000000000000000, rd6, 0x0000FFFFFFFFFFFF, rd7, 0x0000000000000000, 0xFFFFFFFFFFFFFFFF

	@@ [11] rd0 作源 C：0 > 0xFFFF(−1) ⇒ 1
	TEST_AR_ORRR     11, cmp.sw, rd5, 0x0000000000000000, rd0, 0x0000000000000000, rd7, 0x000000000000FFFF, 0x0000000000000001

	@@ [12] 两源都是 rd0 ⇒ 0
	TEST_AR_ORRR     12, cmp.sw, rd5, 0x0000000000000000, rd0, 0x0000000000000000, rd0, 0x0000000000000000, 0x0000000000000000

	@@ [13] 目的=源C（原地）：rd9 = cmp(rd9=5, 9) ⇒ −1
	TEST_AR_ORRR     13, cmp.sw, rd9, 0x0000000000000005, rd9, 0x0000000000000005, rd8, 0x0000000000000009, 0xFFFFFFFFFFFFFFFF

	@@ [14] 目的=源D（原地）：rd9 = cmp(5, rd9=9) ⇒ 1
	TEST_AR_ORRR     14, cmp.sw, rd9, 0x0000000000000009, rd8, 0x0000000000000005, rd9, 0x0000000000000009, 0xFFFFFFFFFFFFFFFF

	@@ [15] 两源同名 ⇒ 0
	TEST_AR_ORRR     15, cmp.sw, rd5, 0x0000000000000000, rd10, 0x0000000000008000, rd10, 0x0000000000008000, 0x0000000000000000

	@@ [16] 孤立 D=rd0：cmp(0x7FFF, 0) ⇒ 有符号比较 +1（D 源口读出 0）
	TEST_AR_ORRR     16, cmp.sw, rd5, 0x0000000000000000, rd6, 0x0000000000007FFF, rd0, 0x0000000000000000, 0x0000000000000001

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ [17] （原 YAML 并入）legality cmp.sw: dest=rd0/rb0 → ILLI (dst_rd0)
	TEST_FAULT_ALU3     17, cmp.sw, ILLI, rd0, rd0, rd0

	@@ [18] dst_rd0：目的 rd0 ⇒ ILLI（`dst_rd0`）
	TEST_FAULT_ALU3     18, cmp.sw, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
