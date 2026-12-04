@@ id：add.si_riii_rb.S — add.si riii
@@ 语义：rbHA ← rbHA + SX(imms18)（二进制补码 64 位加法，目的兼源；全 64 位参与、结果完整保留） 加法本身**不做地址截断**；仅当以结果访存时取 rbHA[47:0] 为有效地址， rbHA[63:48] 是地址计算的高 16 位（= 地址溢出指示）⇒ 运算结果不截断，用例直接比 64 位 立即数有符号（imms18 ∈ [-131072, 131071]），故同一指令也隐含减法
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rb` 拼常量（被测指令不参与造初值）、期望内联； 目的在 RB ⇒ 实测经同组 `st.o` 落到 SCRATCH（rb29 指）再 `__CHECK_MEM`

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/05-arith-addr/05-arith-addr.inc"

@@ ---- 文件专用宏（m15-testcases-002 下沉；只被本文件使用）----
.macro TEST_AR_RB_SI pt, mnem, dst, init, imm, exp
	set.rb	\dst, \init
	\mnem	\dst, \imm
	st.o	\dst, [rb29, 0]
	__CHECK_MEM \pt, SCRATCH, 0, \exp
.endm

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 规范编码字 0x5B140001（opc | rb5 | imms18=1）直接执行：钉住 mask/value
	set.rb	rb5, 0x0000000000000000
	.dd.t32	0x5B140001
	st.o	rb5, [rb29, 0]
	__CHECK_MEM         1, SCRATCH, 0, 0x0000000000000001

	@@ 字段边界：目的 rb63 + imms18 上界 131071（0x5BFDFFFF = rb63 | 0x1FFFF）
	set.rb	rb63, 0x0000000000000000
	.dd.t32	0x5BFDFFFF
	st.o	rb63, [rb29, 0]
	__CHECK_MEM         2, SCRATCH, 0, 0x000000000001FFFF

	@@ ---- semantic ----
	@@ 正立即数：0x64 + 12345
	TEST_AR_RB_SI       3, add.si, rb5, 0x0000000000000064, 12345, 0x000000000000309D

	@@ 负立即数：-1 + (-1)
	TEST_AR_RB_SI       4, add.si, rb5, 0xFFFFFFFFFFFFFFFF, -1, 0xFFFFFFFFFFFFFFFE

	@@ imms18 = 0：原值不变
	TEST_AR_RB_SI       5, add.si, rb5, 0xDEADBEEFCAFEF00D, 0, 0xDEADBEEFCAFEF00D

	@@ ---- boundary ----
	@@ 进位出 2^64：全 1 + 1 = 0
	TEST_AR_RB_SI       6, add.si, rb6, 0xFFFFFFFFFFFFFFFF, 1, 0x0000000000000000

	@@ imms18 上界 131071：低 48 位内进位、高 16 位不变
	TEST_AR_RB_SI       7, add.si, rb6, 0x0000FFFF00000000, 131071, 0x0000FFFF0001FFFF

	@@ imms18 下界 -131072：0 + (-131072) ⇒ 符号扩展后为 0xFFFFFFFFFFFE0000
	TEST_AR_RB_SI       8, add.si, rb6, 0x0000000000000000, -131072, 0xFFFFFFFFFFFE0000

	@@ 地址溢出指示：低 48 位全 1 + 1 ⇒ bits[63:48] = 1（结果**不**截断到 48 位）
	TEST_AR_RB_SI       9, add.si, rb6, 0x0000FFFFFFFFFFFF, 1, 0x0001000000000000

	@@ 跨 bit47 借位（负数立即数）：0x0000800000000000 − 1
	TEST_AR_RB_SI      10, add.si, rb6, 0x0000800000000000, -1, 0x00007FFFFFFFFFFF

	@@ ---- overlap ----
	@@ 目的兼源（riii rb 的定义性质）：连加两次 +5 / -5 回到初值
	set.rb	rb7, 0x0000000000000100
	add.si	rb7, 5
	add.si	rb7, -5
	st.o	rb7, [rb29, 0]
	__CHECK_MEM        11, SCRATCH, 0, 0x0000000000000100

	@@ 连加两次移动地址：目的兼源、结果继续作源
	set.rb	rb8, 0x0000000000000000
	add.si	rb8, 7
	add.si	rb8, -3
	st.o	rb8, [rb29, 0]
	__CHECK_MEM        12, SCRATCH, 0, 0x0000000000000004

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ dst_rb0：目的 rb0 ⇒ ILLI（rb0 读出为当前 IP、只读）
	TEST_FAULT_RB_SI    13, add.si, ILLI, rb0, 1

	__TEST_SECTIONS
