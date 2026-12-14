@@ id：shl.w_orrr_rd.S — shl.w orrr
@@ 语义：rdHB ← 零扩展16(rdHC[15:0] << rdHD[3:0])；移位量取 rdHD 低 4 位，结果零扩展
@@ 清单：清单字段见 tdd/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tdd/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tdd/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ [1] （原 YAML 并入）encoding: word matches opcodes.yaml mask/value, fields legal, no ILLI
	.dd.t32	0x42401000
	__CHECK_RD   1, rd1, 0x0000000000000000

	@@ [2] （原 YAML 并入）shl.w: rd2(src)=0xf0f0f0f0f0f0f0f, rd3(shamt)=2, N=15
	set.rd	rd2, 0x0F0F0F0F0F0F0F0F
	set.rd	rd3, 0x0000000000000002
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x42401083
	__CHECK_RD   2, rd1, 0x0000000000003C3C

	@@ [3] （原 YAML 并入）boundary shl.w: rd2(src)=0xf0f0f0f0f0f0f0f, rd3(shamt)=15=N, N=15
	set.rd	rd2, 0x0F0F0F0F0F0F0F0F
	set.rd	rd3, 0x000000000000000F
	set.rd	rd1, 0x0000000000000000
	.dd.t32	0x42401083
	__CHECK_RD   3, rd1, 0x0000000000008000

	@@ [4] 最大寄存器字段：rd63 = rd1 << rd2[3:0]，1 << 4 = 0x10
	set.rd	rd1, 0x0000000000000001
	set.rd	rd2, 0x0000000000000004
	.dd.t32	0x4243F042
	__CHECK_RD   4, rd63, 0x0000000000000010

	@@ [5] 0x1234 << 4 = 0x2340
	TEST_AR_ORRR     5, shl.w, rd5, 0x0000000000000000, rd6, 0x0000000000001234, rd7, 0x0000000000000004, 0x0000000000002340

	@@ [6] 0x00FF << 8 = 0xFF00（移入高半字节）
	TEST_AR_ORRR     6, shl.w, rd5, 0x0000000000000000, rd6, 0x00000000000000FF, rd7, 0x0000000000000008, 0x000000000000FF00

	@@ [7] 0x0100 << 4 = 0x1000
	TEST_AR_ORRR     7, shl.w, rd5, 0x0000000000000000, rd6, 0x0000000000000100, rd7, 0x0000000000000004, 0x0000000000001000

	@@ [8] shamt=0 ⇒ 原值（低 16 位，零扩展）
	TEST_AR_ORRR     8, shl.w, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFFFF, rd7, 0x0000000000000000, 0x000000000000FFFF

	@@ [9] shamt=16 只取 rdHD[3:0] = 0 ⇒ 原值（不触发 ILLI）
	TEST_AR_ORRR     9, shl.w, rd5, 0x0000000000000000, rd6, 0x0000000000000F0F, rd7, 0x0000000000000010, 0x0000000000000F0F

	@@ [10] shamt=15：1 << 15 = 0x8000
	TEST_AR_ORRR     10, shl.w, rd5, 0x0000000000000000, rd6, 0x0000000000000001, rd7, 0x000000000000000F, 0x0000000000008000

	@@ [11] 0x8000 << 1 ⇒ 0（移出 16 位窗口）
	TEST_AR_ORRR     11, shl.w, rd5, 0x0000000000000000, rd6, 0x0000000000008000, rd7, 0x0000000000000001, 0x0000000000000000

	@@ [12] 0x7FFF << 1 = 0xFFFE
	TEST_AR_ORRR     12, shl.w, rd5, 0x0000000000000000, rd6, 0x0000000000007FFF, rd7, 0x0000000000000001, 0x000000000000FFFE

	@@ [13] rd0 作源 C ⇒ 0
	TEST_AR_ORRR     13, shl.w, rd5, 0x0000000000000000, rd0, 0x0000000000000000, rd7, 0x0000000000000005, 0x0000000000000000

	@@ [14] rd0 作源 D（shamt = 0）⇒ 原值
	TEST_AR_ORRR     14, shl.w, rd5, 0x0000000000000000, rd6, 0x0000000000001234, rd0, 0x0000000000000000, 0x0000000000001234

	@@ [15] 目的=源C（原地）：rd9 = rd9(3) << 2 = 0x0C
	TEST_AR_ORRR     15, shl.w, rd9, 0x0000000000000003, rd9, 0x0000000000000003, rd8, 0x0000000000000002, 0x000000000000000C

	@@ [16] 目的=源D（原地）：rd9 = 3 << rd9[3:0]=4 ⇒ 0x30
	TEST_AR_ORRR     16, shl.w, rd9, 0x0000000000000004, rd8, 0x0000000000000003, rd9, 0x0000000000000004, 0x0000000000000030

	@@ [17] 两源同名：3 << 3 = 0x18
	TEST_AR_ORRR     17, shl.w, rd5, 0x0000000000000000, rd10, 0x0000000000000003, rd10, 0x0000000000000003, 0x0000000000000018

	@@ [18] 全 1 源 @ 最大移位量 15：低 16 位全 1 << 15 = 0x8000，移出位丢弃、结果零扩展 ⇒ 0x0000000000008000
	@@   手算：rdHC[15:0] = 0xFFFF；0xFFFF << 15（16 位内）= 0x8000；高 48 位为零
	TEST_AR_ORRR     18, shl.w, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFFFF, rd7, 0x000000000000000F, 0x0000000000008000

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ [19] （原 YAML 并入）legality shl.w: dest=rd0/rb0 → ILLI (dst_rd0)
	TEST_FAULT_ALU3     19, shl.w, ILLI, rd0, rd0, rd0

	@@ [20] dst_rd0：目的 rd0 ⇒ ILLI（`dst_rd0`）
	TEST_FAULT_ALU3     20, shl.w, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
