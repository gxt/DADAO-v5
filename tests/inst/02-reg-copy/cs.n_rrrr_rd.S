@@ id：cs.n_rrrr_rd.S — cs.n rrrr
@@ 语义：rdHA 为负 ⇒ rdHB = rdHC；否则 rdHB = rdHD（rdHC/rdHD 只读，未被选中侧不写）
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ **条件寄存器与目的同名**的快照语义按 C-27 仍 deferred（`inventory.md`）⇒ 目的不与 条件/候选同名；**条件寄存器与源同名**由 overlap 点覆盖（spec「先判断、再赋值」 ⇒ 读后写序确定，不涉及 C-27 快照问题）

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/02-reg-copy/02-reg-copy.inc"

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 最高几个寄存器作条件/目的/候选（字段边界）
	TEST_CS1           1, cs.n, rd63, -1, rd62, 0x1111111111111111, rd61, 0x2222222222222222, rd60, 0x3333333333333333, 0x2222222222222222
	@@ 规范编码字（rdHA=rd5, rdHB=rd6, rdHC=rd7, rdHD=rd8）直接执行：钉住 mask/value
	set.rd	rd5, -1
	set.rd	rd6, 0x1111111111111111
	set.rd	rd7, 0x2222222222222222
	set.rd	rd8, 0x3333333333333333
	.dd.t32	0x601461C8
	__CHECK_RD          2, rd6, 0x2222222222222222

	@@ ---- semantic ----
	@@ 条件为负 ⇒ 取 rdHC
	set.rd	rd1, -1
	set.rd	rd2, 0x1111111111111111
	set.rd	rd3, 0xAAAAAAAAAAAAAAAA
	set.rd	rd5, 0xBBBBBBBBBBBBBBBB
	cs.n	{rd1}?, rd2, rd3, rd5
	__VERIFY_RD         3, rd5, 0xBBBBBBBBBBBBBBBB
	__CHECK_RD          3, rd2, 0xAAAAAAAAAAAAAAAA
	@@ 条件为零 ⇒ 取 rdHD
	TEST_CS1           4, cs.n, rd1, 0, rd2, 0x1111111111111111, rd3, 0xAAAAAAAAAAAAAAAA, rd5, 0xBBBBBBBBBBBBBBBB, 0xBBBBBBBBBBBBBBBB
	@@ 条件为正 ⇒ 取 rdHD
	TEST_CS1           5, cs.n, rd1, 1, rd2, 0x1111111111111111, rd3, 0xAAAAAAAAAAAAAAAA, rd5, 0xBBBBBBBBBBBBBBBB, 0xBBBBBBBBBBBBBBBB
	@@ 条件为最小负数 ⇒ 取 rdHC
	TEST_CS1           6, cs.n, rd1, 0x8000000000000000, rd2, 0x1111111111111111, rd3, 0xAAAAAAAAAAAAAAAA, rd5, 0xBBBBBBBBBBBBBBBB, 0xAAAAAAAAAAAAAAAA

	@@ ---- legality / boundary ----
	@@ 条件寄存器 rd0（硬连零，读出 0）⇒ 非负 ⇒ 取 rdHD
	TEST_CS1           7, cs.n, rd0, 0, rd2, 0x1111111111111111, rd3, 0xAAAAAAAAAAAAAAAA, rd5, 0xBBBBBBBBBBBBBBBB, 0xBBBBBBBBBBBBBBBB
	@@ 条件为最大正数 ⇒ 取 rdHD
	TEST_CS1           8, cs.n, rd1, 0x7FFFFFFFFFFFFFFF, rd2, 0x1111111111111111, rd3, 0xAAAAAAAAAAAAAAAA, rd5, 0xBBBBBBBBBBBBBBBB, 0xBBBBBBBBBBBBBBBB
	@@ 条件为 -2（负数，非最小）⇒ 取 rdHC
	TEST_CS1           9, cs.n, rd1, 0xFFFFFFFFFFFFFFFE, rd2, 0x1111111111111111, rd3, 0xAAAAAAAAAAAAAAAA, rd5, 0xBBBBBBBBBBBBBBBB, 0xAAAAAAAAAAAAAAAA
	@@ 两侧候选为零 / 全一（照搬位型，不做符号解释）
	TEST_CS1          10, cs.n, rd1, -1, rd2, 0x1111111111111111, rd3, 0x0000000000000000, rd5, 0xBBBBBBBBBBBBBBBB, 0x0000000000000000
	TEST_CS1          11, cs.n, rd1, 0, rd2, 0x1111111111111111, rd3, 0xAAAAAAAAAAAAAAAA, rd5, 0xFFFFFFFFFFFFFFFF, 0xFFFFFFFFFFFFFFFF
	@@ 两侧候选同值 ⇒ 两支结果一致
	TEST_CS1          12, cs.n, rd1, -1, rd2, 0x1111111111111111, rd3, 0x5555555555555555, rd5, 0x5555555555555555, 0x5555555555555555
	@@ 目的初值恰等于「未选中侧」⇒ 仍按条件选中侧改写（选择而非「相等则保持」）
	TEST_CS1          13, cs.n, rd1, -1, rd2, 0xBBBBBBBBBBBBBBBB, rd3, 0xAAAAAAAAAAAAAAAA, rd5, 0xBBBBBBBBBBBBBBBB, 0xAAAAAAAAAAAAAAAA

	@@ ---- overlap ----
	@@ 条件/候选/目的互不同名（C-27 之外的路径）：未选中侧（rdHC）不得被改写
	set.rd	rd1, 0
	set.rd	rd2, 0x1111222233334444
	set.rd	rd3, 0x000000000000AAAA
	set.rd	rd5, 0x000000000000BBBB
	cs.n	{rd1}?, rd2, rd3, rd5
	__VERIFY_RD        14, rd3, 0x000000000000AAAA
	__CHECK_RD         14, rd2, 0x000000000000BBBB
	@@ 条件寄存器 = 源 rdHC 别名（spec 先判断再赋值）：条件为负 ⇒ 目的 = 同一源，源不被改写
	set.rd	rd3, 0xFFFFFFFFFFFFFFFF
	set.rd	rd2, 0x1111222233334444
	set.rd	rd5, 0x000000000000BBBB
	cs.n	{rd3}?, rd2, rd3, rd5
	__VERIFY_RD        15, rd3, 0xFFFFFFFFFFFFFFFF
	__VERIFY_RD        15, rd5, 0x000000000000BBBB
	__CHECK_RD         15, rd2, 0xFFFFFFFFFFFFFFFF

	@@ ---- same-source ----
	@@ 两源同寄存器同值（rd3 == rd3）：条件为负 ⇒ 取 rdHC ⇒ 目的 = 0xDDDD...
	TEST_CS1          16, cs.n, rd1, -1, rd2, 0x1111111111111111, rd3, 0xDDDDDDDDDDDDDDDD, rd3, 0xDDDDDDDDDDDDDDDD, 0xDDDDDDDDDDDDDDDD

	@@ ---- rd0 作源（不成立侧 rdHD）----
	@@ 条件非负（不成立）、rdHD = rd0（硬连零）⇒ 目的被写 0（测 rdHD 读出 0）
	TEST_CS1          17, cs.n, rd1, 1, rd2, 0x1111111111111111, rd3, 0xAAAAAAAAAAAAAAAA, rd0, 0, 0x0000000000000000

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----
	@@ 目的 rd0 ⇒ ILLI（dst_rd0；汇编器对 cs.* 放行该编码）
	TEST_FAULT_CS         18, cs.n, rd0, ILLI, rd1, rd3, rd4

	__TEST_SECTIONS
