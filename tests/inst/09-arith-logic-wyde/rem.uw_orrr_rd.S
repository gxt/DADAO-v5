@@ id：rem.uw_orrr_rd.S — rem.uw orrr
@@ 语义：rdHB ← 零扩展16(rdHC[15:0] mod rdHD[15:0])；除零 ⇒ 被除数（零扩展，不抛异常）
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ [1] （原 YAML 并入）encoding: word matches opcodes.yaml mask/value, fields legal, no ILLI
	set.rd	rd1, 0x0000000000000001
	.dd.t32	0x42E81001
	__CHECK_RD   1, rd1, 0x0000000000000000

	@@ [2] （原 YAML 并入）rem.uw: rd2=0x64, rd3=0x7, bits=16
	set.rd	rd2, 0x0000000000000064
	set.rd	rd3, 0x0000000000000007
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x42E81083
	__CHECK_RD   2, rd1, 0x0000000000000002

	@@ [3] （原 YAML 并入）boundary rem.uw: rd2=0x64, rd3=0x7
	set.rd	rd2, 0x0000000000000064
	set.rd	rd3, 0x0000000000000007
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x42E81083
	__CHECK_RD   3, rd1, 0x0000000000000002

	@@ [4] （原 YAML 并入）encoding rem.uw: rdhd=rd0 (divisor=0) is legal, no ILLI
	set.rd	rd2, 0x0000000000000064
	set.rd	rd1, 0x0000000000000001
	.dd.t32	0x42E81080
	__CHECK_RD   4, rd1, 0x0000000000000064

	@@ [5] （原 YAML 并入）rem.uw rem-by-zero: rd2=0x64, rd0(divisor)=0 -> rd1=0x0000000000000064 (unsigned rem by zero defined value)
	set.rd	rd2, 0x0000000000000064
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x42E81080
	__CHECK_RD   5, rd1, 0x0000000000000064

	@@ [6] 最大寄存器字段：rd63 = rd1 rem rd2，0xFFFF rem 0x10 = 0x0F
	set.rd	rd1, 0x000000000000FFFF
	set.rd	rd2, 0x0000000000000010
	.dd.t32	0x42EBF042
	__CHECK_RD   6, rd63, 0x000000000000000F

	@@ [7] 0x1234 rem 0x0100 = 0x34
	TEST_AR_ORRR     7, rem.uw, rd5, 0x0000000000000000, rd6, 0x0000000000001234, rd7, 0x0000000000000100, 0x0000000000000034

	@@ [8] 0xFFFF rem 0xFFFF = 0
	TEST_AR_ORRR     8, rem.uw, rd5, 0x0000000000000000, rd6, 0x000000000000FFFF, rd7, 0x000000000000FFFF, 0x0000000000000000

	@@ [9] 0xFFFF rem 1 = 0
	TEST_AR_ORRR     9, rem.uw, rd5, 0x0000000000000000, rd6, 0x000000000000FFFF, rd7, 0x0000000000000001, 0x0000000000000000

	@@ [10] 1 rem 0xFFFF = 1（被除数小于除数）
	TEST_AR_ORRR     10, rem.uw, rd5, 0x0000000000000000, rd6, 0x0000000000000001, rd7, 0x000000000000FFFF, 0x0000000000000001

	@@ [11] 源高位不参与：低 16 位 100 rem 7 = 2
	TEST_AR_ORRR     11, rem.uw, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFF0064, rd7, 0x0000000000000007, 0x0000000000000002

	@@ [12] rd0 作源 C：0 rem 7 = 0
	TEST_AR_ORRR     12, rem.uw, rd5, 0x0000000000000000, rd0, 0x0000000000000000, rd7, 0x0000000000000007, 0x0000000000000000

	@@ [13] 被除数 0：0 rem 0xFFFF = 0
	TEST_AR_ORRR     13, rem.uw, rd5, 0x0000000000000000, rd6, 0x0000000000000000, rd7, 0x000000000000FFFF, 0x0000000000000000

	@@ [14] 目的=源C（原地）：rd9 = rd9(100) rem 7 = 2
	TEST_AR_ORRR     14, rem.uw, rd9, 0x0000000000000064, rd9, 0x0000000000000064, rd8, 0x0000000000000007, 0x0000000000000002

	@@ [15] 目的=源D（原地）：rd9 = 100 rem rd9(7) = 2
	TEST_AR_ORRR     15, rem.uw, rd9, 0x0000000000000007, rd8, 0x0000000000000064, rd9, 0x0000000000000007, 0x0000000000000002

	@@ [16] 两源同名：100 rem 100 = 0
	TEST_AR_ORRR     16, rem.uw, rd5, 0x0000000000000000, rd10, 0x0000000000000064, rd10, 0x0000000000000064, 0x0000000000000000

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ [17] （原 YAML 并入）legality rem.uw: dest=rd0/rb0 → ILLI (dst_rd0)
	TEST_FAULT_ALU3     17, rem.uw, ILLI, rd0, rd0, rd1

	@@ [18] dst_rd0：目的 rd0 ⇒ ILLI（`dst_rd0`）
	TEST_FAULT_ALU3     18, rem.uw, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
