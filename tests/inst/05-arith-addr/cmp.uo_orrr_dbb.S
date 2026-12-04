@@ id：cmp.uo_orrr_dbb.S — cmp.uo orrr
@@ 语义：rdHB ← 无符号比较(rbHC, rbHD) 的 -1 / 0 / 1（小于 / 等于 / 大于） **整 64 位**参与比较（bits[63:48] 参与），不是只比低 48 位；结果写满 64 位
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rb` 拼常量（被测指令不参与造初值）、期望内联；目的在 rd ⇒ `__CHECK_RD`

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/05-arith-addr/05-arith-addr.inc"

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 规范编码字 0x40C85187（opc/ha | rd5 | rb6 | rb7）直接执行：钉住 mask/value
	set.rb	rb6, 0x0000000000000005
	set.rb	rb7, 0x0000000000000007
	.dd.t32	0x40C85187
	__CHECK_RD          1, rd5, 0xFFFFFFFFFFFFFFFF

	@@ 字段边界：目的/两源都是最大寄存器（0x40CBFFFF = rd63 | rb63 | rb63）
	set.rb	rb63, 0x0000000000000000
	.dd.t32	0x40CBFFFF
	__CHECK_RD          2, rd63, 0x0000000000000000

	@@ ---- semantic ----
	@@ 0xA < 0x14 ⇒ -1
	TEST_AR_DBB         3, cmp.uo, rd5, rb6, 0x000000000000000A, rb7, 0x0000000000000014, 0xFFFFFFFFFFFFFFFF

	@@ 相等 ⇒ 0
	TEST_AR_DBB         4, cmp.uo, rd5, rb6, 0x0123456789ABCDEF, rb7, 0x0123456789ABCDEF, 0x0000000000000000

	@@ 大于 ⇒ 1
	TEST_AR_DBB         5, cmp.uo, rd5, rb6, 0x0000000000000021, rb7, 0x0000000000000020, 0x0000000000000001

	@@ ---- boundary ----
	@@ bits[63:48] 参与的大数边界：0x0000FFFF.. < 0x0001_0000_0000_0000
	@@（只比低 48 位会判「相等 0」⇒ 本用例区分 64 位 / 48 位比较口径）
	TEST_AR_DBB         6, cmp.uo, rd5, rb6, 0x0000FFFFFFFFFFFF, rb7, 0x0001000000000000, 0xFFFFFFFFFFFFFFFF

	@@ 反向：0x0001_0000_0000_0000 > 0x0000FFFF.. ⇒ 1
	TEST_AR_DBB         7, cmp.uo, rd5, rb6, 0x0001000000000000, rb7, 0x0000FFFFFFFFFFFF, 0x0000000000000001

	@@ **无符号**：bit63 置位的值是更大的数（INT64_MIN > INT64_MAX 的无符号解读）
	TEST_AR_DBB         8, cmp.uo, rd5, rb6, 0x8000000000000000, rb7, 0x7FFFFFFFFFFFFFFF, 0x0000000000000001

	@@ 同上反向 ⇒ -1
	TEST_AR_DBB         9, cmp.uo, rd5, rb6, 0x7FFFFFFFFFFFFFFF, rb7, 0x8000000000000000, 0xFFFFFFFFFFFFFFFF

	@@ 全 1 > 0 ⇒ 1
	TEST_AR_DBB        10, cmp.uo, rd5, rb6, 0xFFFFFFFFFFFFFFFF, rb7, 0x0000000000000000, 0x0000000000000001

	@@ 0 < 全 1 ⇒ -1（结果 -1 写满 64 位）
	TEST_AR_DBB        11, cmp.uo, rd5, rb6, 0x0000000000000000, rb7, 0xFFFFFFFFFFFFFFFF, 0xFFFFFFFFFFFFFFFF

	@@ ---- overlap ----
	@@ 两源为同一寄存器（源 C = 源 D）⇒ 必相等 ⇒ 0
	TEST_AR_DBB        12, cmp.uo, rd5, rb63, 0x8000000000000000, rb63, 0x8000000000000000, 0x0000000000000000

	@@ 两源为同值不同寄存器 ⇒ 0
	TEST_AR_DBB        13, cmp.uo, rd5, rb6, 0x0000FFFFFFFFFFFF, rb7, 0x0000FFFFFFFFFFFF, 0x0000000000000000

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ dst_rd0：目的 rd0 ⇒ ILLI（单目的指令丢弃唯一结果无语义）
	TEST_FAULT_DBB      14, cmp.uo, ILLI, rd0, rb6, rb7

	__TEST_SECTIONS
