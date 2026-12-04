@@ id：pseudo_set.rb_reg.S — 伪指令 `set.rb rbHA, rs`（寄存器源；无 opcode 身份，`00-isa-design` 册）
@@ 语义：`spec/Toolchain-01`（`set.rb rb, rs` → `rd2rb`/`rb2rb`） + `spec/SimRISC-02`（块复制**保持 64 位二进制不变**；源/目的范围不得重叠）。
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md

	.include "tests/inst/macros/inst_test.inc"

@@ ---- 文件专用宏（m15-testcases-004 整例宏化；只被本文件使用）----
@@ **一行 = 一整条用例**：点号是该行第 1 个实参，宏体末尾的 `__CHECK_MEM` 用 `\pt`
@@   作失败点号并记录实测值 ⇒ 「失败点号 = 用例序号」在文件里逐行可见
@@   （门控 `check-inst-macro-scope` S6/S7/S8 机械判：宏体恰 1 处断言且点号引用 `\pt`、
@@   一行用例行恰展开 1 个检查点、正文不得再有裸 `__CHECK_*`）。
@@ 参数 = 点号, 源寄存器, 目的寄存器, 源值[, 目的旧值]（源与目的不同名 ⇒ 「不同名」口径）。
@@   `old` 只在「旧值被整体覆盖」例传（先按 `set.rd` + `rd2rb` 铺旧值再覆盖——
@@   旧值**不经被测的 `set.rb`** 铺，否则「少写高位」的坏实现会让断言退化恒真）。
.macro __PT_SET_RB_RD pt, src, dst, val, old
	.ifnb	\old
	set.rd	rd15, \old
	rd2rb	{\dst}, {rd15}
	.endif
	set.rd	\src, \val
	set.rb	\dst, \src
	st.o	\dst, [rb29, 0]
	__CHECK_MEM	\pt, SCRATCH, 0, \val
.endm

.macro __PT_SET_RB_RB pt, src, dst, val
	set.rb	\src, \val
	set.rb	\dst, \src
	st.o	\dst, [rb29, 0]
	__CHECK_MEM	\pt, SCRATCH, 0, \val
.endm

@@ 源为 rd0（硬连零）：只读、读出 0 ⇒ 整 64 位写 0；不装载（写 rd0 会 ILLI）。
.macro __PT_SET_RB_RD0 pt, dst
	set.rb	\dst, rd0
	st.o	\dst, [rb29, 0]
	__CHECK_MEM	\pt, SCRATCH, 0, 0x0
.endm

	__TEST_BEGIN

	@@ ---- semantic：rd2rb（源值高半非零）----
	__PT_SET_RB_RD	1, rd5, rb5, 0xDEADBEEFCAFEBABE
	__PT_SET_RB_RD	2, rd6, rb6, 0x0123456789ABCDEF
	@@ 高 32 全 1、低 32 全 0
	__PT_SET_RB_RD	3, rd7, rb7, 0xFFFFFFFF00000000
	@@ 只有 wp1
	__PT_SET_RB_RD	4, rd8, rb8, 0x00000000CAFE0000
	@@ 只有 wp0
	__PT_SET_RB_RD	5, rd9, rb9, 0x000000000000BABE
	@@ 只有 wp3
	__PT_SET_RB_RD	6, rd10, rb10, 0xDEAD000000000000
	@@ 只有 wp2
	__PT_SET_RB_RD	7, rd11, rb11, 0x0000BEEF00000000
	@@ rd0 恒 0 ⇒ 整 64 位写 0（源 rd0 合法：只读、读出 0）
	__PT_SET_RB_RD0	8, rb12

	@@ ---- semantic：rb2rb（源值高半非零）----
	__PT_SET_RB_RB	9, rb25, rb13, 0xDEADBEEFCAFEBABE
	__PT_SET_RB_RB	10, rb25, rb14, 0xFEDCBA9876543210
	@@ 只有 wp3
	__PT_SET_RB_RB	11, rb25, rb15, 0xDEAD000000000000
	@@ 只有 wp2
	__PT_SET_RB_RB	12, rb25, rb16, 0x0000BEEF00000000
	@@ 只有 wp1
	__PT_SET_RB_RB	13, rb25, rb17, 0x00000000CAFE0000
	@@ 只有 wp0
	__PT_SET_RB_RB	14, rb25, rb18, 0x000000000000BABE
	@@ 全 1
	__PT_SET_RB_RB	15, rb25, rb19, 0xFFFFFFFFFFFFFFFF
	@@ 稀疏位：bit63 + bit0
	__PT_SET_RB_RB	16, rb25, rb19, 0x8000000000000001

	@@ ---- boundary：目的寄存器字段上界 rb63（两种源各一例）----
	__PT_SET_RB_RD	17, rd12, rb63, 0x0000FFFF00000000
	__PT_SET_RB_RB	18, rb25, rb63, 0xA5A55A5A0F0FF0F0
	@@ 低 32 位全 1、高 32 位全 0（wp1+wp0）
	__PT_SET_RB_RD	19, rd13, rb26, 0x00000000FFFFFFFF

	@@ ---- overlap：源/目的同名不合法（mreg_range_overlap）⇒ 用例一律不同名；
	@@   此处断言「目的旧值（高半非零）被整体覆盖」----
	__PT_SET_RB_RD	20, rd14, rb31, 0x0000000000000001, 0xFFFFFFFFFFFFFFFF

	__TEST_END

	__TEST_SECTIONS
