@@ id：sub.o_orrr_bbd.S — sub.o orrr
@@ 语义：rbHB ← rbHC − rdHD（二进制补码 64 位减法，全 64 位参与、结果完整保留 64 位） 减法本身**不做地址截断**；仅当以结果访存时硬件取 rbHB[47:0] 为有效地址， rbHB[63:48] 是地址计算的高 16 位（借位/欠落时为全 1）⇒ 运算结果不截断，用例直接比 64 位
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rb`（rb）/`set.rd`（rd）拼常量（被测指令不参与造初值）、期望内联； 目的在 RB ⇒ 实测经同组 `st.o` 落到 SCRATCH（rb29 指）再 `__CHECK_MEM`

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/05-arith-addr/05-arith-addr.inc"

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 规范编码字 0x40C45187（opc/ha | rb5 | rb6 | rd7）直接执行：钉住 mask/value
	set.rb	rb6, 0x0000000000000064
	set.rd	rd7, 0x000000000000001E
	.dd.t32	0x40C45187
	st.o	rb5, [rb29, 0]
	__CHECK_MEM         1, SCRATCH, 0, 0x0000000000000046

	@@ 字段边界：目的/源都是最大寄存器（0x40C7FFFF = rb63 | rb63 | rd63）
	set.rb	rb63, 0x8000000000000000
	set.rd	rd63, 0x8000000000000000
	.dd.t32	0x40C7FFFF
	st.o	rb63, [rb29, 0]
	__CHECK_MEM         2, SCRATCH, 0, 0x0000000000000000

	@@ ---- semantic ----
	@@ 大数 − 大数
	TEST_AR_BBD         3, sub.o, rb5, rb6, 0x0123456789ABCDEF, rd7, 0x0011223344556677, 0x0112233445566778

	@@ 借位：5 − 7 = -2
	TEST_AR_BBD         4, sub.o, rb5, rb6, 0x0000000000000005, rd7, 0x0000000000000007, 0xFFFFFFFFFFFFFFFE

	@@ 0 − 1 = 全 1
	TEST_AR_BBD         5, sub.o, rb5, rb6, 0x0000000000000000, rd7, 0x0000000000000001, 0xFFFFFFFFFFFFFFFF

	@@ rd0 作源（读出 0）：结果 = 被减数原值
	TEST_AR_BBD         6, sub.o, rb5, rb6, 0xDEADBEEFCAFEF00D, rd0, 0x0000000000000000, 0xDEADBEEFCAFEF00D

	@@ ---- boundary ----
	@@ INT64_MIN − INT64_MAX = 1（有符号最值对，全 64 位差）
	TEST_AR_BBD         7, sub.o, rb6, rb6, 0x8000000000000000, rd7, 0x7FFFFFFFFFFFFFFF, 0x0000000000000001

	@@ 2^48 − 1：低 48 位全 1、bits[63:48] 归 0（跨 48 位借位，结果不截断）
	TEST_AR_BBD         8, sub.o, rb6, rb6, 0x0001000000000000, rd7, 0x0000000000000001, 0x0000FFFFFFFFFFFF

	@@ 低 48 位借位后仍留 0x0000FFFF..：0x1_0000_0001 − 2
	TEST_AR_BBD         9, sub.o, rb6, rb6, 0x0001000000000001, rd7, 0x0000000000000002, 0x0000FFFFFFFFFFFF

	@@ 0 − 2^48：结果为负 ⇒ bits[63:48] 全 1
	TEST_AR_BBD        10, sub.o, rb6, rb6, 0x0000000000000000, rd7, 0x0001000000000000, 0xFFFF000000000000

	@@ 全 1（= -1）− INT64_MIN = INT64_MAX（有符号两端相减，结果按模 2^64）
	TEST_AR_BBD        11, sub.o, rb6, rb6, 0xFFFFFFFFFFFFFFFF, rd7, 0x8000000000000000, 0x7FFFFFFFFFFFFFFF

	@@ ---- overlap ----
	@@ 目的 = 源C（原地）
	TEST_AR_BBD        12, sub.o, rb5, rb5, 0x0000000000000100, rd7, 0x0000000000000001, 0x00000000000000FF

	@@ 目的 = 源C 且借位
	TEST_AR_BBD        13, sub.o, rb5, rb5, 0x0000000000000000, rd7, 0x0000000000000001, 0xFFFFFFFFFFFFFFFF

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ dst_rb0：目的 rb0 ⇒ ILLI（rb0 读出为当前 IP、只读）
	TEST_FAULT_BBD      14, sub.o, ILLI, rb0, rb6, rd7

	__TEST_SECTIONS
