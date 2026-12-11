@@ id：cmp.sb_orrr_rd.S — cmp.sb orrr
@@ 语义：两源按 8 位**有符号**比较；结果 −1/0/+1 **写满 64 位** （−1 ⇒ 0xFFFF_FFFF_FFFF_FFFF、0 ⇒ 0、+1 ⇒ 1）
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ ---- encoding（规范编码字直接执行，钉 mask/value）----
	@@ 0x43AC5187 = value | rd5<<12 | rd6<<6 | rd7：6 < 7 ⇒ −1
	set.rd	rd5, 0x0000000000000000
	set.rd	rd6, 0x0000000000000006
	set.rd	rd7, 0x0000000000000007
	.dd.t32	0x43AC5187
	__CHECK_RD   1, rd5, 0xFFFFFFFFFFFFFFFF

	@@ 0x43AFF042 = value | rd63<<12 | rd1<<6 | rd2（字段边界：最大目的号）：127 > −128 ⇒ +1
	set.rd	rd63, 0xFFFFFFFFFFFFFFFF
	set.rd	rd1, 0x000000000000007F
	set.rd	rd2, 0x0000000000000080
	.dd.t32	0x43AFF042
	__CHECK_RD   2, rd63, 0x0000000000000001

	@@ ---- semantic ----
	@@ 0xFF(−1) < 0x01(+1)：有符号视角
	TEST_AR_ORRR         3, cmp.sb, rd5, 0x0000000000000001, rd6, 0x00000000000000FF, rd7, 0x0000000000000001, 0xFFFFFFFFFFFFFFFF

	@@ 0x80(−128) < 0x7F(127)：边界对
	TEST_AR_ORRR         4, cmp.sb, rd5, 0x0000000000000001, rd6, 0x0000000000000080, rd7, 0x000000000000007F, 0xFFFFFFFFFFFFFFFF

	@@ 0x7F(127) > 0x80(−128)：与无符号视角相反
	TEST_AR_ORRR         5, cmp.sb, rd5, 0x0000000000000001, rd6, 0x000000000000007F, rd7, 0x0000000000000080, 0x0000000000000001

	@@ 相等 ⇒ 0（且目的初值全 1 被完整覆盖）
	TEST_AR_ORRR         6, cmp.sb, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x00000000000000AA, rd7, 0x00000000000000AA, 0x0000000000000000

	@@ ---- boundary ----
	@@ 源的高 56 位不参与：0x...FF 与 1 按低 8 位比 ⇒ −1 < 1
	TEST_AR_ORRR         7, cmp.sb, rd5, 0x0000000000000000, rd6, 0x123456789ABCDEFF, rd7, 0x0000000000000001, 0xFFFFFFFFFFFFFFFF

	@@ −1 写满 64 位（目的初值 0，结果全是 1）
	TEST_AR_ORRR         8, cmp.sb, rd5, 0x0000000000000000, rd6, 0x0000000000000000, rd7, 0x0000000000000001, 0xFFFFFFFFFFFFFFFF

	@@ +1 写满 64 位（目的初值全 1 被覆盖）
	TEST_AR_ORRR         9, cmp.sb, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000002, rd7, 0x0000000000000001, 0x0000000000000001

	@@ 0x00(0) 与 0xFF(−1)：0 > −1
	TEST_AR_ORRR        10, cmp.sb, rd5, 0x0000000000000001, rd6, 0x0000000000000000, rd7, 0x00000000000000FF, 0x0000000000000001

	@@ ---- overlap ----
	@@ 目的 = 源 C（原地）：0xFE(−2) < 0xFF(−1) ⇒ −1
	TEST_AR_ORRR        11, cmp.sb, rd9, 0x00000000000000FE, rd9, 0x00000000000000FE, rd10, 0x00000000000000FF, 0xFFFFFFFFFFFFFFFF

	@@ 两源同名 ⇒ 相等 ⇒ 0
	TEST_AR_ORRR        12, cmp.sb, rd5, 0xFFFFFFFFFFFFFFFF, rd11, 0x0000000000000080, rd11, 0x0000000000000080, 0x0000000000000000

	@@ rd0 作源 C（读出 0）：0 < 1 ⇒ −1
	TEST_AR_ORRR        13, cmp.sb, rd5, 0xFFFFFFFFFFFFFFFF, rd0, 0x0000000000000000, rd7, 0x0000000000000001, 0xFFFFFFFFFFFFFFFF

	@@ rd0 作源 C（读出 0）：0 > −1 ⇒ +1
	TEST_AR_ORRR        14, cmp.sb, rd5, 0x0000000000000000, rd0, 0x0000000000000000, rd7, 0x00000000000000FF, 0x0000000000000001

	@@ [15] 孤立 D=rd0：cmp(−1, 0) ⇒ 有符号 −1（写满 64 位）
	TEST_AR_ORRR        15, cmp.sb, rd5, 0x0000000000000000, rd6, 0x00000000000000FF, rd0, 0x0000000000000000, 0xFFFFFFFFFFFFFFFF

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ legality（dst_rd0）：目的 rd0 ⇒ ILLI
	TEST_FAULT_ALU3     16, cmp.sb, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
