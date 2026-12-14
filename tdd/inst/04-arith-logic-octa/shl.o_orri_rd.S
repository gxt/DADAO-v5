@@ id：shl.o_orri_rd.S — shl.o orri
@@ 语义：rdHB ← rdHC << immu6（左移，低位补零）；immu6 = 0..63
@@ 清单：清单字段见 tdd/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tdd/inst/inventory.md
@@ 初值用 `set.rd`（set.zw/set.ow/or.w/andn.w 拼常量，被测指令不参与造初值）、期望内联

	.include "tdd/inst/macros/inst_test.inc"
	.include "tdd/inst/04-arith-logic-octa/04-arith-logic-octa.inc"

	__TEST_BEGIN

	@@ rd5 = rd6 << 2 的规范编码字直接执行（钉 mask/value）
	@@ 规范编码字 0x40605182（opc<<24 | ha<<18 | rd5<<12 | rd6<<6 | immu6）
	set.rd	rd5, 0xFFFFFFFFFFFFFFFF
	set.rd	rd6, 0x0F0F0F0F0F0F0F0F
	.dd.t32	0x40605182
	__CHECK_RD   1, rd5, 0x3C3C3C3C3C3C3C3C

	@@ 最高寄存器作目的（rd63）+ 最大立即数 63 的编码字（字段边界）
	@@ 规范编码字 0x4063F07F（opc<<24 | ha<<18 | rd63<<12 | rd1<<6 | immu6）
	set.rd	rd63, 0xFFFFFFFFFFFFFFFF
	set.rd	rd1, 0x0000000000000001
	.dd.t32	0x4063F07F
	__CHECK_RD   2, rd63, 0x8000000000000000

	@@ 移位量 2（YAML semantic 例）
	TEST_AR_ORRI         3, shl.o, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0F0F0F0F0F0F0F0F, 2, 0x3C3C3C3C3C3C3C3C

	@@ 移位量 0 合法 ⇒ 原值不变（不触发 ILLI）
	TEST_AR_ORRI         4, shl.o, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0F0F0F0F0F0F0F0F, 0, 0x0F0F0F0F0F0F0F0F

	@@ 左移溢出：0x8000000000000000 << 1 ⇒ 0
	TEST_AR_ORRI         5, shl.o, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x8000000000000000, 1, 0x0000000000000000

	@@ 逐 nibble 值 << 4 ⇒ 每半字节左邻（低位补零）
	TEST_AR_ORRI         6, shl.o, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0123456789ABCDEF, 4, 0x123456789ABCDEF0

	@@ rd0 作源 C（读出 0）：0 << 5 = 0
	TEST_AR_ORRI         7, shl.o, rd5, 0xFFFFFFFFFFFFFFFF, rd0, 0x0000000000000000, 5, 0x0000000000000000

	@@ 移位量 63（YAML boundary 例）：1 << 63 = 0x8000000000000000
	TEST_AR_ORRI         8, shl.o, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000001, 63, 0x8000000000000000

	@@ 移位量 32：低半搬到高半
	TEST_AR_ORRI         9, shl.o, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x00000000FFFFFFFF, 32, 0xFFFFFFFF00000000

	@@ 移位量 1：max << 1 只丢最高位
	TEST_AR_ORRI        10, shl.o, rd5, 0x0000000000000000, rd6, 0xFFFFFFFFFFFFFFFF, 1, 0xFFFFFFFFFFFFFFFE

	@@ 移位量 31：1 << 31 = 0x80000000（低半最高位）
	TEST_AR_ORRI        11, shl.o, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000001, 31, 0x0000000080000000

	@@ 目的=源C（原地）
	TEST_AR_ORRI        12, shl.o, rd9, 0x0123456789ABCDEF, rd9, 0x0123456789ABCDEF, 8, 0x23456789ABCDEF00

	@@ 全 1 左移 63 位：仅保留最低位到 bit63，其余全 0（0xFFFF...FFFF << 63 = 0x8000...0000）
	TEST_AR_ORRI        13, shl.o, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0xFFFFFFFFFFFFFFFF, 63, 0x8000000000000000

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ dst_rd0：目的 rd0 ⇒ ILLI
	TEST_FAULT_ALU_ORRI 14, shl.o, ILLI, rd0, rd6, 2

	__TEST_SECTIONS
