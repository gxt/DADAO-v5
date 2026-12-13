@@ id：pseudo_set.fo_imm64.S — 伪指令 `set.fo rfHA, imm64`（立即数源；无 opcode 身份，`00-isa-design` 册）
@@ 语义：`sdd/spec/Toolchain-01`（`set.fo rf, imm64` → `rd2rf rf, rd0`（恒 0，清零目的） + 对每个非零 wyde 的 `set.w rf, wpN, <wyde>`；**`set.fo rf, 0` ⇒ 仅 1 条 `rd2rf`**） + `sdd/spec/SimRISC-03`（双精 1.0 的四条 `set.w` 示例与「加载零 → `rd2rf {rf1}, {rd0}`」示例）。
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 目的在 rf ⇒ `rf2rd` 跨组读回完整 64 位再 `__CHECK_RD`（不是被测伪指令）；初值经 `set.rd` + `rd2rf` 装配（**不用** `set.fo`/`set.ft`；否则「只写低 32」的坏实现 会把旧值也写窄，`imm=0` 的清零断言与「旧值被覆盖」断言都退化恒真）。

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN

	@@ ---- semantic：整 64 位 + imm=0 特例 ----
	@@ imm=0 ⇒ `rd2rf rd0` 单项：旧值（全 1）整 64 位清零
	set.rd	rd20, 0xFFFFFFFFFFFFFFFF
	rd2rf	{rf1:rf1}, {rd20:rd20}
	set.fo	rf1, 0
	rf2rd	{rd21:rd21}, {rf1:rf1}
	__CHECK_RD           1, rd21, 0x0000000000000000
	@@ 双精 1.0 = 0x3FF0000000000000（spec 示例：wp3 一条 + 其余零 wyde）
	set.rd	rd20, 0x0000000000000000
	rd2rf	{rf2:rf2}, {rd20:rd20}
	set.fo	rf2, 0x3FF0000000000000
	rf2rd	{rd21:rd21}, {rf2:rf2}
	__CHECK_RD           2, rd21, 0x3FF0000000000000
	@@ 全 1（四个 wyde 全 0xFFFF）
	set.rd	rd20, 0x0000000000000000
	rd2rf	{rf3:rf3}, {rd20:rd20}
	set.fo	rf3, 0xFFFFFFFFFFFFFFFF
	rf2rd	{rd21:rd21}, {rf3:rf3}
	__CHECK_RD           3, rd21, 0xFFFFFFFFFFFFFFFF
	@@ 高 32 位被立即数覆盖为 0（与 `set.ft` 的窄写对照：`set.fo` 写满 64 位）
	set.rd	rd20, 0xFFFFFFFFFFFFFFFF
	rd2rf	{rf4:rf4}, {rd20:rd20}
	set.fo	rf4, 0x00000000FFFFFFFF
	rf2rd	{rd21:rd21}, {rf4:rf4}
	__CHECK_RD           4, rd21, 0x00000000FFFFFFFF
	@@ 四 wyde 互异
	set.rd	rd20, 0x0000000000000000
	rd2rf	{rf5:rf5}, {rd20:rd20}
	set.fo	rf5, 0x0123456789ABCDEF
	rf2rd	{rd21:rd21}, {rf5:rf5}
	__CHECK_RD           5, rd21, 0x0123456789ABCDEF
	@@ 只有 bit63
	set.rd	rd20, 0x0000000000000000
	rd2rf	{rf6:rf6}, {rd20:rd20}
	set.fo	rf6, 0x8000000000000000
	rf2rd	{rd21:rd21}, {rf6:rf6}
	__CHECK_RD           6, rd21, 0x8000000000000000
	@@ 只有 bit0
	set.rd	rd20, 0xA5A55A5A0F0FF0F0
	rd2rf	{rf7:rf7}, {rd20:rd20}
	set.fo	rf7, 0x0000000000000001
	rf2rd	{rd21:rd21}, {rf7:rf7}
	__CHECK_RD           7, rd21, 0x0000000000000001
	@@ 交替掩码
	set.rd	rd20, 0x0000000000000000
	rd2rf	{rf8:rf8}, {rd20:rd20}
	set.fo	rf8, 0xA5A55A5A0F0FF0F0
	rf2rd	{rd21:rd21}, {rf8:rf8}
	__CHECK_RD           8, rd21, 0xA5A55A5A0F0FF0F0

	@@ ---- boundary：单/双 wyde 边界、qNaN 位型、寄存器字段上界 ----
	@@ 只有 wp3 非零
	set.rd	rd20, 0x0000000000000000
	rd2rf	{rf9:rf9}, {rd20:rd20}
	set.fo	rf9, 0xFFFF000000000000
	rf2rd	{rd21:rd21}, {rf9:rf9}
	__CHECK_RD           9, rd21, 0xFFFF000000000000
	@@ 中间两个 wyde 全 1、两侧全 0
	set.rd	rd20, 0xFFFFFFFFFFFFFFFF
	rd2rf	{rf10:rf10}, {rd20:rd20}
	set.fo	rf10, 0x0000FFFFFFFF0000
	rf2rd	{rd21:rd21}, {rf10:rf10}
	__CHECK_RD          10, rd21, 0x0000FFFFFFFF0000
	@@ quiet NaN 位型（指数全 1、尾数最高位 1、符号 0；位型逐位保留）
	set.rd	rd20, 0x0000000000000000
	rd2rf	{rf11:rf11}, {rd20:rd20}
	set.fo	rf11, 0x7FF8000000000000
	rf2rd	{rd21:rd21}, {rf11:rf11}
	__CHECK_RD          11, rd21, 0x7FF8000000000000
	@@ 负零位型
	set.rd	rd20, 0xFFFFFFFFFFFFFFFF
	rd2rf	{rf12:rf12}, {rd20:rd20}
	set.fo	rf12, 0x8000000000000000
	rf2rd	{rd21:rd21}, {rf12:rf12}
	__CHECK_RD          12, rd21, 0x8000000000000000
	@@ 四 wyde 互异（另一组）
	set.rd	rd20, 0x0000000000000000
	rd2rf	{rf13:rf13}, {rd20:rd20}
	set.fo	rf13, 0xDEADBEEFCAFEBABE
	rf2rd	{rd21:rd21}, {rf13:rf13}
	__CHECK_RD          13, rd21, 0xDEADBEEFCAFEBABE
	@@ 目的寄存器字段上界 rf63
	set.rd	rd20, 0x0123456789ABCDEF
	rd2rf	{rf63:rf63}, {rd20:rd20}
	set.fo	rf63, 0x00000000FFFFFFFF
	rf2rd	{rd21:rd21}, {rf63:rf63}
	__CHECK_RD          14, rd21, 0x00000000FFFFFFFF

	@@ ---- overlap：imm=0 的破坏性（旧值非零、含高半 ⇒ 必须整 64 位清零）----
	set.rd	rd20, 0x0123456789ABCDEF
	rd2rf	{rf2:rf2}, {rd20:rd20}
	set.fo	rf2, 0
	rf2rd	{rd21:rd21}, {rf2:rf2}
	__CHECK_RD          15, rd21, 0x0000000000000000

	__TEST_END

	__TEST_SECTIONS
