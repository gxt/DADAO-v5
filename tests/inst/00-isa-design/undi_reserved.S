@@ id：undi_reserved.S — 保留编码（QFC 空白格）的 UNDI 断言（无 opcode 身份，`00-isa-design` 册）
@@ 语义：QFC 主表的空白单元格 = 保留编码 ⇒ 译码即 UNDI（`sdd/spec/SimRISC-00`； `sdd/data/legality_rules.yaml` 的 `undefined_encoding`）；不是「未实现」也不是 NOP。
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN
	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ op=0x08 整行 reserved（ha=0x01，非全零）
	TEST_FAULT_ENC        1, UNDI, 0x08040001, rb3, TEST_DATA, rd19, 0

	@@ op=0x1B 单格空白（同行的 0x18/0x19/0x1A 是合法 st.*）
	TEST_FAULT_ENC        2, UNDI, 0x1B040001, rb3, TEST_DATA, rd19, 0

	@@ op=0x58 单格空白（同行 0x59/0x5A/0x5B 等为合法指令）
	TEST_FAULT_ENC        3, UNDI, 0x58040001, rb3, TEST_DATA, rd19, 0

	__TEST_SECTIONS
