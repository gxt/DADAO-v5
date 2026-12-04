@@ id：cttz_orri_rd.S — cttz orri
@@ 语义：在有效位 `rdHC[hd:0]`（hd = immu6 = 有效位上界，0..63）内，从 bit 0 **向上**数末尾零 （到 bit hd 止）；`rdHC[63:hd+1]` 不参与运算；结果 ∈ 0..64 **写满 64 位**（高位置 0，值语义）
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联； 目的初值一律置全 1 ⇒ 若实现只写低位 / 不清高位，断言必红（fail-closed）

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/12-misc/12-misc.inc"

	__TEST_BEGIN

	@@ ---- encoding：规范编码字直接执行（rd5 ← cttz rd6, hd=7；编码 0x479C5187） ----
	@@! inputs: kind=enc word=0x479C5187 dst=rd5 src=rd6 v=0xF0 hd=7
	set.rd	rd5, 0xFFFFFFFFFFFFFFFF
	set.rd	rd6, 0x00000000000000F0
	.dd.t32	0x479C5187
	__CHECK_RD	1, rd5, 0x0000000000000004

	@@ ---- encoding：字段边界（rd63 作目的 + rd1 作源 + hd=63；编码 0x479FF07F）----
	@@! inputs: kind=enc word=0x479FF07F dst=rd63 src=rd1 v=0x1 hd=63
	set.rd	rd63, 0xFFFFFFFFFFFFFFFF
	set.rd	rd1, 0x0000000000000001
	.dd.t32	0x479FF07F
	__CHECK_RD	2, rd63, 0x0000000000000000

	@@ ---- semantic：全宽 64 位，仅 bit63=1 ⇒ 63 ----
	TEST_AR_ORRI	3, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x8000000000000000, 63, 0x000000000000003F

	@@ ---- semantic：宽 32（hd=31），仅 bit40=1 在有效位之外 ⇒ 定值 hd+1 = 32（按全 64 位会得 40）----
	TEST_AR_ORRI	4, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000010000000000, 31, 0x0000000000000020

	@@ ---- semantic：宽 64，首个 1 在 bit8 ⇒ 8 ----
	TEST_AR_ORRI	5, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000F00, 63, 0x0000000000000008

	@@ ---- semantic：宽 32，0xFFFFFF00 ⇒ 8 ----
	TEST_AR_ORRI	6, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x00000000FFFFFF00, 31, 0x0000000000000008

	@@ ---- semantic：宽 16（hd=15），0xFF00 ⇒ 8 ----
	TEST_AR_ORRI	7, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x000000000000FF00, 15, 0x0000000000000008

	@@ ---- semantic：宽 8（hd=7），0xF0 ⇒ bit0..3 全 0、bit4=1 ⇒ 4 ----
	TEST_AR_ORRI	8, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x00000000000000F0, 7, 0x0000000000000004

	@@ ---- boundary：hd=7，仅 bit12=1 在有效位之外 ⇒ 定值 8（按全 64 位会得 12）----
	TEST_AR_ORRI	9, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000001000, 7, 0x0000000000000008

	@@ ---- boundary：全 0 + hd=63 ⇒ 定值上界 64（规范明示，非 UB）----
	TEST_AR_ORRI	10, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000000, 63, 0x0000000000000040

	@@ ---- boundary：全 1 + hd=63 ⇒ 0 ----
	TEST_AR_ORRI	11, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0xFFFFFFFFFFFFFFFF, 63, 0x0000000000000000

	@@ ---- boundary：仅 bit0=1 ⇒ 0 ----
	TEST_AR_ORRI	12, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000001, 63, 0x0000000000000000

	@@ ---- boundary：hd=0（宽 1 位），bit0=0 ⇒ 定值 1 ----
	TEST_AR_ORRI	13, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000000, 0, 0x0000000000000001

	@@ ---- boundary：hd=0（宽 1 位），bit0=1 ⇒ 0 ----
	TEST_AR_ORRI	14, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000001, 0, 0x0000000000000000

	@@ ---- boundary：hd=62，仅 bit62=1 ⇒ 62（bit62 是有效位上界本身）----
	TEST_AR_ORRI	15, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x4000000000000000, 62, 0x000000000000003E

	@@ ---- boundary：高位清零（目的初值全 1，结果 5 写满 64 位）----
	TEST_AR_ORRI	16, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000020, 63, 0x0000000000000005

	@@ ---- legality：源 rdhc=rd0（读出 0）合法 ⇒ 定值 hd+1 = 8；不得触发 ILLI ----
	TEST_AR_ORRI	17, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd0, 0x0000000000000000, 7, 0x0000000000000008

	@@ ---- overlap：目的 = 源（原地运算，允许）----
	TEST_AR_ORRI	18, cttz, rd9, 0x0000000000000F00, rd9, 0x0000000000000F00, 11, 0x0000000000000008

	@@ ---- boundary：one-hot 2^1 + hd=63 ⇒ 1 ----
	TEST_AR_ORRI	19, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000002, 63, 0x0000000000000001

	@@ ---- boundary：one-hot 2^32 + hd=63 ⇒ 32 ----
	TEST_AR_ORRI	20, cttz, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000100000000, 63, 0x0000000000000020

	__TEST_END

	@@ ---- fault（同镜像故障链）----
	@@ fault 21：目的 rdhb = rd0 ⇒ ILLI（dst_rd0）
	TEST_FAULT_ALU_ORRI	21, cttz, ILLI, rd0, rd6, 63

	__TEST_SECTIONS
