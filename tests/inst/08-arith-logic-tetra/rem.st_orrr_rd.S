@@ id：rem.st_orrr_rd.S — rem.st orrr
@@ 语义：rdHB ← 符号扩展(rdHC[31:0] mod rdHD[31:0])；余数符号 = 被除数符号；除零 ⇒ 被除数（符号扩展）、INT32_MIN mod −1 ⇒ 0（定值，不抛异常）
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ [encoding 1] rd5 = rd6 mod rd7（7 mod 2 = 1）的规范编码字
	@@ 规范编码字 0x41EC5187（opc<<24 | ha<<18 | rd5<<12 | rd6<<6 | 7）
	set.rd	rd6, 0x0000000000000007
	set.rd	rd7, 0x0000000000000002
	.dd.t32	0x41EC5187
	__CHECK_RD   1, rd5, 0x0000000000000001

	@@ [encoding 2] 最高寄存器作目的（rd63）+ −7 mod 2 = −1 ⇒ 全 1
	@@ 规范编码字 0x41EFF042（opc<<24 | ha<<18 | rd63<<12 | rd1<<6 | 2）
	set.rd	rd1, 0x00000000FFFFFFF9
	set.rd	rd2, 0x0000000000000002
	.dd.t32	0x41EFF042
	__CHECK_RD   2, rd63, 0xFFFFFFFFFFFFFFFF

	@@ [3] 7 mod 2 = 1
	TEST_AR_ORRR        3, rem.st, rd5, 0x0000000000000000, rd6, 0x0000000000000007, rd7, 0x0000000000000002, 0x0000000000000001

	@@ [4] −7 mod 2 = −1 ⇒ 0xFFFFFFFFFFFFFFFF（符号随被除数）
	TEST_AR_ORRR        4, rem.st, rd5, 0x0000000000000000, rd6, 0x00000000FFFFFFF9, rd7, 0x0000000000000002, 0xFFFFFFFFFFFFFFFF

	@@ [5] 7 mod −2 = 1
	TEST_AR_ORRR        5, rem.st, rd5, 0x0000000000000000, rd6, 0x0000000000000007, rd7, 0x00000000FFFFFFFE, 0x0000000000000001

	@@ [6] −7 mod −2 = −1
	TEST_AR_ORRR        6, rem.st, rd5, 0x0000000000000000, rd6, 0x00000000FFFFFFF9, rd7, 0x00000000FFFFFFFE, 0xFFFFFFFFFFFFFFFF

	@@ [7] 源的高 32 位不参与：0xFFFFFFFF_FFFFFFF9 mod 2 = −1
	TEST_AR_ORRR        7, rem.st, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFFF9, rd7, 0x0000000000000002, 0xFFFFFFFFFFFFFFFF

	@@ [8] 除零 ⇒ 被除数（符号扩展，定值）
	TEST_AR_ORRR        8, rem.st, rd5, 0x0000000000000000, rd6, 0x00000000FFFFFFF9, rd7, 0x0000000000000000, 0xFFFFFFFFFFFFFFF9

	@@ [9] INT32_MIN mod −1 ⇒ 0（溢出定值）
	TEST_AR_ORRR        9, rem.st, rd5, 0x0000000000000000, rd6, 0x0000000080000000, rd7, 0x00000000FFFFFFFF, 0x0000000000000000

	@@ [10] INT32_MIN mod 1 ⇒ 0
	TEST_AR_ORRR       10, rem.st, rd5, 0x0000000000000000, rd6, 0x0000000080000000, rd7, 0x0000000000000001, 0x0000000000000000

	@@ [11] 5 mod 3 = 2
	TEST_AR_ORRR       11, rem.st, rd5, 0x0000000000000000, rd6, 0x0000000000000005, rd7, 0x0000000000000003, 0x0000000000000002

	@@ [12] 1 mod −1 = 0
	TEST_AR_ORRR       12, rem.st, rd5, 0x0000000000000000, rd6, 0x0000000000000001, rd7, 0x00000000FFFFFFFF, 0x0000000000000000

	@@ [13] rd0 作源：0 mod 5 = 0
	TEST_AR_ORRR       13, rem.st, rd5, 0x0000000000000000, rd0, 0x0000000000000000, rd7, 0x0000000000000005, 0x0000000000000000

	@@ [14] 源=目（原地）：rd9 = rd9 mod 4
	TEST_AR_ORRR       14, rem.st, rd9, 0x00000000FFFFFFF9, rd9, 0x00000000FFFFFFF9, rd10, 0x0000000000000004, 0xFFFFFFFFFFFFFFFD

	@@ [15] 目=源D（原地）：rd9 旧值 4 是除数
	TEST_AR_ORRR       15, rem.st, rd9, 0x0000000000000004, rd10, 0x00000000FFFFFFF9, rd9, 0x0000000000000004, 0xFFFFFFFFFFFFFFFD

	@@ [16] 两源同名：x mod x = 0
	TEST_AR_ORRR       16, rem.st, rd12, 0x0000000000000000, rd11, 0x0000000000000007, rd11, 0x0000000000000007, 0x0000000000000000

	@@ [17] （YAML semantic 并入）0x64 mod 7 = 2
	TEST_AR_ORRR       17, rem.st, rd5, 0x0000000000000000, rd6, 0x0000000000000064, rd7, 0x0000000000000007, 0x0000000000000002

	@@ [18] （YAML boundary 并入）0x80 mod 7 = 2
	TEST_AR_ORRR       18, rem.st, rd5, 0x0000000000000000, rd6, 0x0000000000000080, rd7, 0x0000000000000007, 0x0000000000000002

	@@ [19] （YAML semantic 并入）0x64 mod 0 ⇒ 0x64（除零定值 = 被除数）
	TEST_AR_ORRR       19, rem.st, rd5, 0x0000000000000000, rd6, 0x0000000000000064, rd7, 0x0000000000000000, 0x0000000000000064

	@@ [20] （YAML encoding 并入）rdhd=rd0 合法：0x64 mod 0（rd0 作除数）⇒ 0x64
	TEST_AR_ORRR       20, rem.st, rd5, 0x0000000000000001, rd6, 0x0000000000000064, rd0, 0x0000000000000000, 0x0000000000000064

	@@ [21] （YAML semantic 并入）INT32_MIN mod −1（源带高位垃圾）⇒ 0（溢出定值）
	TEST_AR_ORRR       21, rem.st, rd5, 0x0000000000000000, rd6, 0xFFFFFFFF80000000, rd7, 0xFFFFFFFFFFFFFFFF, 0x0000000000000000

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ [22] dst_rd0：目的 rd0 ⇒ ILLI
	TEST_FAULT_ALU3       22, rem.st, ILLI, rd0, rd6, rd7

	__TEST_SECTIONS
