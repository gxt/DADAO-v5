@@ id：pseudo_set.rb_imm.S — 伪指令 `set.rb rbHA, imm64`（立即数源；无 opcode 身份，`00-isa-design` 册）
@@ 语义：`sdd/spec/Toolchain-01`（`set.rb rb, imm64` → `set.zw`-rb + `or.w`-rb； **不补 `set.ow`-rb**（rb 无该变体））+ `sdd/spec/SimRISC-03`（wyde 级展开与「只能一条 `set.zw`」约束）+（rb 只有 `set.zw`/`or.w`/`andn.w`）。
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ ---- semantic ----
	@@ 0 ⇒ 一条 set.zw wp0, 0：其余 48 位清零
	set.rb	rb5, 0
	st.o	rb5, [rb29, 0]
	__CHECK_MEM          1, SCRATCH, 0, 0x0000000000000000
	@@ 只有 wp0（bits[15:0]）
	set.rb	rb5, 0x1234
	st.o	rb5, [rb29, 0]
	__CHECK_MEM          2, SCRATCH, 0, 0x0000000000001234
	@@ 只有 wp1（bits[31:16]）
	set.rb	rb6, 0x00000000CAFE0000
	st.o	rb6, [rb29, 0]
	__CHECK_MEM          3, SCRATCH, 0, 0x00000000CAFE0000
	@@ 只有 wp2（bits[47:32]）
	set.rb	rb6, 0x0000BEEF00000000
	st.o	rb6, [rb29, 0]
	__CHECK_MEM          4, SCRATCH, 0, 0x0000BEEF00000000
	@@ 只有 wp3（bits[63:48]）
	set.rb	rb6, 0xDEAD000000000000
	st.o	rb6, [rb29, 0]
	__CHECK_MEM          5, SCRATCH, 0, 0xDEAD000000000000
	@@ 48 位地址（spec 示例：set.zw wp2 + or.w wp1 + or.w wp0，共 3 条）
	set.rb	rb7, 0x123456789ABC
	st.o	rb7, [rb29, 0]
	__CHECK_MEM          6, SCRATCH, 0, 0x0000123456789ABC
	@@ 四 wyde 互异
	set.rb	rb7, 0xDEADBEEFCAFEBABE
	st.o	rb7, [rb29, 0]
	__CHECK_MEM          7, SCRATCH, 0, 0xDEADBEEFCAFEBABE
	@@ 高 32 全 1 + 低 32 互异（四个 wyde 全非零）：1 条种子 + 3 条 or.w 一条不漏
	@@   ⇒ 任一 wyde 漏写或被误清，此例必红
	set.rb	rb8, 0xFFFFFFFFCAFEBABE
	st.o	rb8, [rb29, 0]
	__CHECK_MEM          8, SCRATCH, 0, 0xFFFFFFFFCAFEBABE
	@@ 高 32 全 1、低 32 全 0（种子取 wp3，wp2 用 or.w 补全 1）
	set.rb	rb8, 0xFFFFFFFF00000000
	st.o	rb8, [rb29, 0]
	__CHECK_MEM          9, SCRATCH, 0, 0xFFFFFFFF00000000
	@@ 全 1（-1）：rb 无 set.ow ⇒ set.zw + 3×or.w（4 条）
	set.rb	rb9, -1
	st.o	rb9, [rb29, 0]
	__CHECK_MEM         10, SCRATCH, 0, 0xFFFFFFFFFFFFFFFF
	@@ 负小值 -42：位型 = 立即数的 64 位补码（高 48 位由 or.w 逐 wyde 置 1）
	set.rb	rb9, -42
	st.o	rb9, [rb29, 0]
	__CHECK_MEM         11, SCRATCH, 0, 0xFFFFFFFFFFFFFFD6
	@@ 负小值 -32768
	set.rb	rb10, -32768
	st.o	rb10, [rb29, 0]
	__CHECK_MEM         12, SCRATCH, 0, 0xFFFFFFFFFFFF8000
	@@ 稀疏位：bit63 + bit0
	set.rb	rb10, 0x8000000000000001
	st.o	rb10, [rb29, 0]
	__CHECK_MEM         13, SCRATCH, 0, 0x8000000000000001
	@@ 四 wyde 全非零的交替掩码
	set.rb	rb11, 0x0F0F0F0F0F0F0F0F
	st.o	rb11, [rb29, 0]
	__CHECK_MEM         14, SCRATCH, 0, 0x0F0F0F0F0F0F0F0F
	@@ 两半极性相反
	set.rb	rb11, 0xA5A55A5A0F0FF0F0
	st.o	rb11, [rb29, 0]
	__CHECK_MEM         15, SCRATCH, 0, 0xA5A55A5A0F0FF0F0

	@@ ---- boundary ----
	@@ wyde 交替全 1/全 0（wp3、wp1 为全 1；wp2、wp0 为全 0）
	set.rb	rb12, 0xFFFF0000FFFF0000
	st.o	rb12, [rb29, 0]
	__CHECK_MEM         16, SCRATCH, 0, 0xFFFF0000FFFF0000
	@@ 高位 wyde 全 0、低位 wyde 全 1（48 位地址上界形态）
	set.rb	rb12, 0x0000FFFF0000FFFF
	st.o	rb12, [rb29, 0]
	__CHECK_MEM         17, SCRATCH, 0, 0x0000FFFF0000FFFF
	@@ 目的寄存器字段上界 rb63 + 最小非零（bit0）
	set.rb	rb63, 1
	st.o	rb63, [rb29, 0]
	__CHECK_MEM         18, SCRATCH, 0, 0x0000000000000001

	@@ ---- overlap：目的旧值不影响结果（伪指令写满 64 位）----
	@@   旧值**不经被测伪指令**铺（`set.rd` + `rd2rb`；否则「少写高位」的坏实现会
	@@   把旧值也写成同一残缺值，断言退化恒真）
	set.rd	rd13, 0xA5A55A5A0F0FF0F0
	rd2rb	{rb13}, {rd13}
	set.rb	rb13, 0
	st.o	rb13, [rb29, 0]
	__CHECK_MEM         19, SCRATCH, 0, 0x0000000000000000
	set.rd	rd13, 0x0000000000000001
	rd2rb	{rb13}, {rd13}
	set.rb	rb13, 0xA5A55A5A0F0FF0F0
	st.o	rb13, [rb29, 0]
	__CHECK_MEM         20, SCRATCH, 0, 0xA5A55A5A0F0FF0F0

	__TEST_END

	__TEST_SECTIONS
