@@ id：br.ne_rrii_rd.S — br.ne rrii
@@ 语义：rdHA != rdHB（**整 64 位**不等）⇒ 跳转；目标 = rb0 + (SX(imms12) << 2) （64 位计算，结果写回 rb0，取低 48 位为下一条地址）；不成立 ⇒ 顺序执行 rb0 + 4
@@ 清单：清单字段见 tdd/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tdd/inst/inventory.md
@@ 条件寄存器用 `set.rd` 拼常量（被测分支不参与造初值）、期望内联；跳转/不跳由 rd24 的 1/0 标记判（`TEST_BR2`）；跳转**距离与落点地址**用 `.org` 钉住的槽位 + `__LAND_IP`（`aip.si` 取 IP）核，期望写 `ENTRY + <字面偏移>`

	.include "tdd/inst/macros/inst_test.inc"
	.include "tdd/inst/06-control-flow/06-control-flow.inc"

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 点 1：规范编码字 0x6F042002（rd1 = 0x42 ≠ rd2 = 0x99）⇒ 成立 ⇒ 跳过紧随的 4 B
	set.rd	rd1, 0x42
	set.rd	rd2, 0x99
	set.rd	rd24, 0
	.dd.t32	0x6F042002
	add.si	rd24, 1
	__CHECK_RD          1, rd24, 0

	@@ 点 2：字段边界（rdha = rdhb = rd63，最大寄存器号）⇒ 同一寄存器 ⇒ **不**成立 ⇒ 执行 4 B
	set.rd	rd63, 0x42
	set.rd	rd24, 0
	.dd.t32	0x6FFFF002
	add.si	rd24, 1
	__CHECK_RD          2, rd24, 1

	@@ ---- semantic ----
	@@ 不等 ⇒ 跳转（标记 1）
	TEST_BR2            3, br.ne, rd5, 0x0000000000000042, rd6, 0x0000000000000099, 1

	@@ 相等 ⇒ 不跳（标记 0）
	TEST_BR2            4, br.ne, rd5, 0x0000000000000042, rd6, 0x0000000000000042, 0

	@@ rd0（硬连零）与非零 ⇒ 不相等 ⇒ 跳转
	TEST_BR2            5, br.ne, rd0, 0x0000000000000000, rd6, 0xDEADBEEFCAFEF00D, 1

	@@ 两源都是 rd0 ⇒ 相等 ⇒ 不跳
	TEST_BR2            6, br.ne, rd0, 0x0000000000000000, rd0, 0x0000000000000000, 0

	@@ 整 64 位比较：低 32 位相同、高 32 位不同 ⇒ 不等 ⇒ 跳转（只比低半会误判「相等」）
	TEST_BR2            7, br.ne, rd5, 0x0000000000000042, rd6, 0x8000000000000042, 1

	@@ ---- overlap ----
	@@ 两源同名（同一寄存器与自己比）⇒ 恒相等 ⇒ 不跳
	TEST_BR2            8, br.ne, rd5, 0x0123456789ABCDEF, rd5, 0x0000000000000000, 0

	@@ 两源都是 rd0：另点复核（rd0 只读、读出恒 0）
	TEST_BR2            9, br.ne, rd0, 0xFFFFFFFFFFFFFFFF, rd0, 0x0000000000000000, 0

	@@ ---- boundary：跳转距离（`.org` 钉住槽位；零填充只被 jump/分支跨过）----
	set.rd	rd5, 0x42
	set.rd	rd6, 0x99
	set.rd	rd24, 0
	jump	[rb0, __d_f1]
	.org	0x800
__d_b1:                                  @@ 0x800：后向字面量分支的落点
	__PREP_LAND_JUMP	__d_ck_b
	.org	0xC00
__d_f1:                                  @@ 0xC00：+0x800 ⇒ 落点 0x1400
	br.ne	{rd5, rd6}?, [rb0, 0x800]
	add.si	rd24, 1
	.org	0xC20
__d_b2:                                  @@ 0xC20：-0x420 ⇒ 落点 0x800
	br.ne	{rd5, rd6}?, [rb0, -0x420]
	add.si	rd24, 1
	.org	0xC40
__d_f3:                                  @@ 0xC40：+0xEC0 ⇒ 落点 0x1B00（.text 近尾）
	br.ne	{rd5, rd6}?, [rb0, 0xEC0]
	add.si	rd24, 1
	.org	0x1400
__d_l1:                                  @@ 0x1400：第一例落点
	__PREP_LAND_JUMP	__d_ck_f
__d_ck_f:
	__CHECK_RD         10, rd24, (ENTRY + 0x1400)
	jump	[rb0, __d_b2]
__d_ck_b:
	__CHECK_RD         11, rd24, (ENTRY + 0x800)
	jump	[rb0, __d_f3]
	.org	0x1B00
__d_l3:                                  @@ 0x1B00：大距离落点
	__PREP_LAND_JUMP	__d_ck_l
	.org	0x1B20
__d_ck_l:
	__CHECK_RD         12, rd24, (ENTRY + 0x1B00)

	@@ ---- boundary：最大编码偏移（imms12 = -2048 ~ +2047 ⇒ 字节 -8192 / +8188，即 -0x2000 / +0x1FFC）----
	@@ 后向：0x3C10 - 0x2000 ⇒ 落点 0x1C10；前向：0x1C00 + 0x1FFC ⇒ 落点 0x3BFC
	set.rd	rd5, 0x42
	set.rd	rd6, 0x99
	set.rd	rd24, 0
	jump	[rb0, __m_b]
	.org	0x1C00
__m_f:
	br.ne	{rd5, rd6}?, [rb0, 0x1FFC]
	.org	0x1C10
__m_b_land:
	__PREP_LAND_JUMP	__m_ck_b
	.org	0x3BFC
__m_f_land:
	__PREP_LAND_JUMP	__m_ck_f
	.org	0x3C10
__m_b:
	br.ne	{rd5, rd6}?, [rb0, -0x2000]
	.org	0x3C20
__m_ck_b:
	__CHECK_RD         13, rd24, (ENTRY + 0x1C10)
	jump	[rb0, __m_f]
__m_ck_f:
	__CHECK_RD         14, rd24, (ENTRY + 0x3BFC)

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ 目标落在紧随的保留编码字（零字，非代码）⇒ 取指读到保留编码 ⇒ UNDI
	TEST_FAULT_BR2      15, br.ne, rd5, 0x42, rd6, 0x99, UNDI, __rsvd15
__rsvd15:
	.dd.t32	0

	__TEST_SECTIONS
