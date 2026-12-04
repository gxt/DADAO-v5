@@ id：sub.st_orrr_rd.S — sub.st orrr
@@ 语义：rdHB ← 符号扩展(rdHC[31:0] − rdHD[31:0])；借位静默丢弃
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ [encoding 1] rd5 = rd6 − rd7（5−3=2）的规范编码字
	@@ 规范编码字 0x41A45187（opc<<24 | ha<<18 | rd5<<12 | rd6<<6 | 7）
	set.rd	rd6, 0x0000000000000005
	set.rd	rd7, 0x0000000000000003
	.dd.t32	0x41A45187
	__CHECK_RD   1, rd5, 0x0000000000000002

	@@ [encoding 2] 最高寄存器作目的（rd63）+ 0 − 0x80000000 ⇒ 符号扩展为负
	@@ 规范编码字 0x41A7F042（opc<<24 | ha<<18 | rd63<<12 | rd1<<6 | 2）
	set.rd	rd1, 0x0000000000000000
	set.rd	rd2, 0x0000000080000000
	.dd.t32	0x41A7F042
	__CHECK_RD   2, rd63, 0xFFFFFFFF80000000

	@@ [3] 1 − 3 = −2 ⇒ 高位全 1
	TEST_AR_ORRR        3, sub.st, rd5, 0x0000000000000000, rd6, 0x0000000000000001, rd7, 0x0000000000000003, 0xFFFFFFFFFFFFFFFE

	@@ [4] −1 − 1 = −2
	TEST_AR_ORRR        4, sub.st, rd5, 0x0000000000000000, rd6, 0x00000000FFFFFFFF, rd7, 0x0000000000000001, 0xFFFFFFFFFFFFFFFE

	@@ [5] −1 − −1 = 0
	TEST_AR_ORRR        5, sub.st, rd5, 0x0000000000000000, rd6, 0x00000000FFFFFFFF, rd7, 0x00000000FFFFFFFF, 0x0000000000000000

	@@ [6] 源的高 32 位不参与：0xDEADBEEF_00000005 − 0x11111111_00000001 = 4
	TEST_AR_ORRR        6, sub.st, rd5, 0x0000000000000000, rd6, 0xDEADBEEF00000005, rd7, 0x1111111100000001, 0x0000000000000004

	@@ [7] 0 − 0x80000000 = 0x80000000 ⇒ 符号扩展（借位丢弃）
	TEST_AR_ORRR        7, sub.st, rd5, 0x0000000000000000, rd6, 0x0000000000000000, rd7, 0x0000000080000000, 0xFFFFFFFF80000000

	@@ [8] 0x80000000 − 1 = 0x7FFFFFFF（下界绕回上界）
	TEST_AR_ORRR        8, sub.st, rd5, 0x0000000000000000, rd6, 0x0000000080000000, rd7, 0x0000000000000001, 0x000000007FFFFFFF

	@@ [9] 0x7FFFFFFF − 0xFFFFFFFF = 0x80000000 ⇒ 符号扩展
	TEST_AR_ORRR        9, sub.st, rd5, 0x0000000000000000, rd6, 0x000000007FFFFFFF, rd7, 0x00000000FFFFFFFF, 0xFFFFFFFF80000000

	@@ [10] 上界：0x7FFFFFFF − 0 = 0x7FFFFFFF
	TEST_AR_ORRR       10, sub.st, rd5, 0x0000000000000000, rd6, 0x000000007FFFFFFF, rd7, 0x0000000000000000, 0x000000007FFFFFFF

	@@ [11] rd0 作源：0 − 5 = −5
	TEST_AR_ORRR       11, sub.st, rd5, 0x0000000000000000, rd0, 0x0000000000000000, rd7, 0x0000000000000005, 0xFFFFFFFFFFFFFFFB

	@@ [12] 源=目（原地）：rd9 = rd9 − 2
	TEST_AR_ORRR       12, sub.st, rd9, 0x00000000FFFFFFFF, rd9, 0x00000000FFFFFFFF, rd10, 0x0000000000000002, 0xFFFFFFFFFFFFFFFD

	@@ [13] 目=源D（原地）：rd9 旧值 2 是减数
	TEST_AR_ORRR       13, sub.st, rd9, 0x0000000000000002, rd10, 0x00000000FFFFFFFF, rd9, 0x0000000000000002, 0xFFFFFFFFFFFFFFFD

	@@ [14] 两源同名：x − x = 0
	TEST_AR_ORRR       14, sub.st, rd12, 0x0000000000000000, rd11, 0x000000007FFFFFFF, rd11, 0x000000007FFFFFFF, 0x0000000000000000

	@@ [15] （YAML semantic 并入）0x32 − 0x1E = 0x14
	TEST_AR_ORRR       15, sub.st, rd5, 0x0000000000000000, rd6, 0x0000000000000032, rd7, 0x000000000000001E, 0x0000000000000014

	@@ [16] （YAML boundary 并入）0x40 − 0x40 = 0
	TEST_AR_ORRR       16, sub.st, rd5, 0x0000000000000000, rd6, 0x0000000000000040, rd7, 0x0000000000000040, 0x0000000000000000

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ [17] dst_rd0：目的 rd0 ⇒ ILLI
	TEST_FAULT_ALU3       17, sub.st, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
