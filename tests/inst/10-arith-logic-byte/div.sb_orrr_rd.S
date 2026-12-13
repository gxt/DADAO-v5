@@ id：div.sb_orrr_rd.S — div.sb orrr
@@ 语义：rdHB ← sign_extend8(trunc(s8(rdHC[7:0]) / s8(rdHD[7:0])))，截断方向 = 向零（C99）， 结果写满 64 位；**除零与 INT8_MIN ÷ −1 走定值表**（不触发异常，`sdd/spec/SimRISC-04`）： 除零 ⇒ 0xFFFF_FFFF_FFFF_FFFF；−128 ÷ −1 ⇒ 0xFFFF_FFFF_FFFF_FF80
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ ---- encoding（规范编码字直接执行，钉 mask/value）----
	@@ 0x43E45187 = value | rd5<<12 | rd6<<6 | rd7：60 ÷ 7 = 8（截断）
	set.rd	rd5, 0xFFFFFFFFFFFFFFFF
	set.rd	rd6, 0x000000000000003C
	set.rd	rd7, 0x0000000000000007
	.dd.t32	0x43E45187
	__CHECK_RD   1, rd5, 0x0000000000000008

	@@ 0x43E7F042 = value | rd63<<12 | rd1<<6 | rd2（字段边界：最大目的号）：−128 ÷ 2 = −64
	set.rd	rd63, 0x0000000000000000
	set.rd	rd1, 0x0000000000000080
	set.rd	rd2, 0x0000000000000002
	.dd.t32	0x43E7F042
	__CHECK_RD   2, rd63, 0xFFFFFFFFFFFFFFC0

	@@ ---- semantic ----
	@@ −7 ÷ 2 = −3（向零截断，不是向下取整的 −4）
	TEST_AR_ORRR         3, div.sb, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x00000000000000F9, rd7, 0x0000000000000002, 0xFFFFFFFFFFFFFFFD

	@@ 7 ÷ −2 = −3（符号由两源异或决定）
	TEST_AR_ORRR         4, div.sb, rd5, 0x0000000000000000, rd6, 0x0000000000000007, rd7, 0x00000000000000FE, 0xFFFFFFFFFFFFFFFD

	@@ −7 ÷ −2 = 3（同号得正）
	TEST_AR_ORRR         5, div.sb, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x00000000000000F9, rd7, 0x00000000000000FE, 0x0000000000000003

	@@ 源的高 56 位不参与：0x...C0(−64) ÷ 8 = −8
	TEST_AR_ORRR         6, div.sb, rd5, 0x0000000000000000, rd6, 0x123456789ABCDEC0, rd7, 0x0000000000000008, 0xFFFFFFFFFFFFFFF8

	@@ 目的初值全 1 被完整覆盖：0 ÷ 1 = 0
	TEST_AR_ORRR         7, div.sb, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000000, rd7, 0x0000000000000001, 0x0000000000000000

	@@ ---- boundary ----
	@@ 除数为零 ⇒ 定值 0xFFFF_FFFF_FFFF_FFFF（不触发异常）
	TEST_AR_ORRR         8, div.sb, rd5, 0x0000000000000000, rd6, 0x123456789ABCDE12, rd7, 0x0000000000000000, 0xFFFFFFFFFFFFFFFF

	@@ −128 ÷ −1（INT8_MIN ÷ −1）⇒ 定值 0xFFFF_FFFF_FFFF_FF80
	TEST_AR_ORRR         9, div.sb, rd5, 0x0000000000000000, rd6, 0x0000000000000080, rd7, 0x00000000000000FF, 0xFFFFFFFFFFFFFF80

	@@ 0x7F ÷ 1 = 0x7F（最大正数）
	TEST_AR_ORRR        10, div.sb, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x000000000000007F, rd7, 0x0000000000000001, 0x000000000000007F

	@@ −128 ÷ 0x7F = −1（向零截断：−1.007 ⇒ −1）
	TEST_AR_ORRR        11, div.sb, rd5, 0x0000000000000000, rd6, 0x0000000000000080, rd7, 0x000000000000007F, 0xFFFFFFFFFFFFFFFF

	@@ −128 ÷ −128 = 1
	TEST_AR_ORRR        12, div.sb, rd5, 0x0000000000000000, rd6, 0x0000000000000080, rd7, 0x0000000000000080, 0x0000000000000001

	@@ ---- overlap ----
	@@ 目的 = 源 C（原地）：0x40 ÷ 8 = 8
	TEST_AR_ORRR        13, div.sb, rd9, 0x0000000000000040, rd9, 0x0000000000000040, rd10, 0x0000000000000008, 0x0000000000000008

	@@ rd0 作源 C（读出 0）：0 ÷ 1 = 0
	TEST_AR_ORRR        14, div.sb, rd5, 0xFFFFFFFFFFFFFFFF, rd0, 0x0000000000000000, rd7, 0x0000000000000001, 0x0000000000000000

	@@ ---- same source（同寄存器同值 c==d）----
	@@ 0x5A ÷ 0x5A = 1（同源同值，取非 0、非边界值 0x5A）
	TEST_AR_ORRR        15, div.sb, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x000000000000005A, rd6, 0x000000000000005A, 0x0000000000000001

	@@ [16] 孤立 D=rd0：rd0 作除数读出 0 ⇒ 除零定值全 1（sdd/spec/SimRISC-04 §1.4）
	TEST_AR_ORRR        16, div.sb, rd5, 0x0000000000000000, rd6, 0x123456789ABCDE12, rd0, 0x0000000000000000, 0xFFFFFFFFFFFFFFFF

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ legality（dst_rd0）：目的 rd0 ⇒ ILLI
	TEST_FAULT_ALU3     17, div.sb, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
