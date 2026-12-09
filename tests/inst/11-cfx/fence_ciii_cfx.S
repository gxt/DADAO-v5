@@ id：fence_ciii_cfx.S — fence ciii
@@ 语义：约束本 hart 对所选 cfx 资源域的访问顺序；`cfx0` = all cfx（不是只作用 umon）， `cfx1`–`cfx63` = 指定 cfx；`immu18 = hb[17:12] | pred[11:6] | succ[5:0]`， `pred = succ = 0` 是合法 no-op。异常规则：`hb ≠ 0` ⇒ ILLI；cfxha 为 reserved （6–14、16–31、34–60）⇒ ILLI；正常屏障不产生异常（`spec/SimRISC-11`）。
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 合法的 fence 不得改架构状态 ⇒ 每例预置 rd5 并核其不变；屏障的**排序/可见性**在 Tiny 上不可观测（单 hart、无 DMA/异步观测点）⇒ 只覆盖编码/合法性/无副作用（GAP）
@@ 0.8.1 起 spec/QEMU/gem5/chipyard 统一 reserved 集 `6–14、16–31、34–60`（`m20-qemu-001`/`m20-gem5-005`/`m20-chipyard-002`）；`cfx61` 为 uart、`cfx62` 为 time、`cfx63` 为 power，均合法。故链例用 0/15/62/63 与保留编号 （6/7/14/19/35），故障例覆盖 6/7/14/19/34（含 34–60 保留带的首号）。

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN
	set.rb rb20, HMON_DATA_BASE
	set.rb rb21, TEST_PAD
	st.o	rb21, [rb20, HMON_FRAME_RETURN]  @@ 任何意外异常 ⇒ 故障落点（fail-fast）

	@@ ---- encoding：规范编码字 0x79000000（cfx0 = all cfx，pred = succ = 0 = no-op）----
	set.rd	rd5, 0x0123456789ABCDEF
	.dd.t32	0x79000000
	__CHECK_RD   1, rd5, 0x0123456789ABCDEF

	@@ ---- encoding：0x79FC0FFF（cfx63 = power，immu18 = 0x0FFF 上界，hb = 0）----
	set.rd	rd5, 0x0123456789ABCDEF
	.dd.t32	0x79FC0FFF
	__CHECK_RD   2, rd5, 0x0123456789ABCDEF

	@@ ---- semantic：pred/succ 六类访问掩码的各组合（cfx0 = all cfx）----
	set.rd	rd5, 0x0123456789ABCDEF
	fence	cfx0, 0x041                     @@ cr → cr
	__CHECK_RD   3, rd5, 0x0123456789ABCDEF
	fence	cfx0, 0x082                     @@ cw → cw
	__CHECK_RD   4, rd5, 0x0123456789ABCDEF
	fence	cfx0, 0x108                     @@ ci → co
	__CHECK_RD   5, rd5, 0x0123456789ABCDEF
	fence	cfx0, 0x420                     @@ mr → mw
	__CHECK_RD   6, rd5, 0x0123456789ABCDEF
	fence	cfx0, 0x810                     @@ mw → mr
	__CHECK_RD   7, rd5, 0x0123456789ABCDEF
	fence	cfx0, 0x430                     @@ acquire（mr → mr|mw）
	__CHECK_RD   8, rd5, 0x0123456789ABCDEF
	fence	cfx0, 0xC20                     @@ release（mr|mw → mw）
	__CHECK_RD   9, rd5, 0x0123456789ABCDEF
	fence	cfx0, 0xFFF                     @@ 全六位 pred|succ
	__CHECK_RD  10, rd5, 0x0123456789ABCDEF

	@@ ---- semantic：指定资源域（cfx15 = hart、cfx62 = uart；均为已分配编号）----
	set.rd	rd5, 0x0123456789ABCDEF
	fence	cfx_hart, 0x082
	__CHECK_RD  11, rd5, 0x0123456789ABCDEF
	fence	cfx_uart, 0x430
	__CHECK_RD  12, rd5, 0x0123456789ABCDEF

	@@ ---- semantic：cfx63（power）的 cfx memory W→W（同一 immu18 在不同资源域）----
	set.rd	rd5, 0x0123456789ABCDEF
	fence	cfx_power, 0x082
	__CHECK_RD  13, rd5, 0x0123456789ABCDEF

	@@ ---- semantic：cfx + 系统内存混合（cr|mr → cw|mw，pred/succ 同时跨两轴）----
	set.rd	rd5, 0x0123456789ABCDEF
	fence	cfx0, 0x462
	__CHECK_RD  14, rd5, 0x0123456789ABCDEF

	__TEST_END

	@@ ---- 故障例：hb ≠ 0（immu18[17:12] SBZ）⇒ ILLI ----
	TEST_FAULT_ENC  15, ILLI, 0x79001000, rb12, TEST_DATA, rd11, 0   @@ hb = 1
	TEST_FAULT_ENC  16, ILLI, 0x7903F000, rb12, TEST_DATA, rd11, 0   @@ hb = 63（上界）

	@@ ---- 故障例：reserved cfxha（6 / 7 / 14 / 19 / 34）⇒ ILLI ----
	TEST_FAULT_ENC  17, ILLI, 0x79180000, rb12, TEST_DATA, rd11, 0
	TEST_FAULT_ENC  18, ILLI, 0x791C0000, rb12, TEST_DATA, rd11, 0
	TEST_FAULT_ENC  19, ILLI, 0x79380000, rb12, TEST_DATA, rd11, 0
	TEST_FAULT_ENC  20, ILLI, 0x794C0000, rb12, TEST_DATA, rd11, 0
	TEST_FAULT_ENC  21, ILLI, 0x79880000, rb12, TEST_DATA, rd11, 0

	__TEST_SECTIONS
