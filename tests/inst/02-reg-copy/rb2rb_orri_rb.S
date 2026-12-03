@@ rb2rb_orri_rb.S — rb2rb {rbHB:rbHB+immu6-1}, {rbHC:rbHC+immu6-1}（orri, opc 0x40, ha 0x34）
@@ 大类：02-reg-copy（寄存器复制，`spec/SimRISC-02`）
@@ id：rb2rb_orri_rb　形式：orri　opc：0x40　mask：0xFFFC0000　value：0x40D00000
@@ 语义：rb[HB..HB+n-1] ← rb[HC..HC+n-1]，逐元素 64 位二进制不变（n = immu6，1..63）
@@ 合法性：目的起始为 rb0 ⇒ ILLI（rb0 = 当前 IP）；immu6=0 ⇒ ILLI；起始+immu6>64 ⇒ ILLI（两侧）；
@@   源/目的范围有任何交集 ⇒ ILLI（`mreg_range_overlap`，含完全重合）—— 寄存器组 64 个、
@@   两段非重叠 ⇒ 2n ≤ 64 ⇒ 同组复制最多 32 个元素（immu6 有效范围 1..63 不更紧）
@@ 数据块：`tests/inst/macros/inst_test.inc` 的 RDATA（装载源）/ SCRATCH（组实测落点，rb29 指）
@@ 链接布局：`tests/ee-tiny/tests_inst_tiny.lds`（全部册共用（00 + 01–12）；段地址由宏层 `inst_test.inc` 固定）
@@ 用例：encoding 2 / semantic 4 / boundary 5（链例 11 + 故障例 6）
@@ 失败点号 = 用例序号 = `SYS_EXIT` 参数（`spec/Kaiwu`）；故障例退出码 = `0xF0|异常位索引`
@@ 链例逐个检查点把实测 8 字节写入结果缓冲并逐字节打印 ⇒ 三方比较的是字节流

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/02-reg-copy/02-reg-copy.inc"

@@ ---- 文件专用宏（只被本文件使用）----
@@ 32 元素边界例的逐元素核对：目的 rb 经 `st.o` 落 SCRATCH（rb29 指）再比 MSTORE 数据单元；
@@   探针不借被测的复制指令（`st.o`/`ld.o` 与本文件的 `rb2rb` 无关），`__VERIFY_*` 不占点号。
.macro __VERIFY_RB_MSTORE pt, reg, off
	st.o	\reg, [rb29, 0]
	__VERIFY_MEM	\pt, MSTORE, \off, 0xC0DE0000000000A0 + ((\off) / 8)
.endm

	__TEST_BEGIN

	@@ ---- encoding ----
	@@ 最高两个寄存器作源/目的（字段边界）
	set.rb	rb62, 0x0123456789ABCDEF
	TEST_MOV1           1, rb2rb, rb63, rb62, 0x0123456789ABCDEF
	@@ 规范编码字（dst=rb5, src=rb6, immu6=1）直接执行：钉住 mask/value
	set.rb	rb6, 0x5555555555555555
	.dd.t32	0x40D05181
	st.o	rb5, [rb29, 0]
	__CHECK_MEM         2, SCRATCH, 0, 0x5555555555555555

	@@ ---- semantic ----
	set.rb	rb5, 0x1111111111111111
	TEST_MOV1           3, rb2rb, rb10, rb5, 0x1111111111111111
	set.rb	rb5, 0xFFFFFFFFFFFFFFFF
	set.rb	rb6, 0x8000000000000000
	rb2rb	{rb10:rb11}, {rb5:rb6}
	st.o	rb10, [rb29, 0]
	__VERIFY_MEM        4, SCRATCH, 0, 0xFFFFFFFFFFFFFFFF
	st.o	rb11, [rb29, 0]
	__CHECK_MEM         4, SCRATCH, 0, 0x8000000000000000
	set.rb	rb5, 0x0000000000000001
	set.rb	rb6, 0xFEDCBA9876543210
	set.rb	rb7, 0x7FFFFFFFFFFFFFFF
	rb2rb	{rb10:rb12}, {rb5:rb7}
	st.o	rb10, [rb29, 0]
	__VERIFY_MEM        5, SCRATCH, 0, 0x0000000000000001
	st.o	rb11, [rb29, 0]
	__VERIFY_MEM        5, SCRATCH, 0, 0xFEDCBA9876543210
	st.o	rb12, [rb29, 0]
	__CHECK_MEM         5, SCRATCH, 0, 0x7FFFFFFFFFFFFFFF
	@@ 多元素（7 个连续寄存器，值逐元素可辨）
	set.rb	rb5, 0x0000000000000000
	set.rb	rb6, 0x0000000000000001
	set.rb	rb7, 0x0000000000000002
	set.rb	rb8, 0x0000000000000003
	set.rb	rb9, 0x0000000000000004
	set.rb	rb10, 0x0000000000000005
	set.rb	rb11, 0x0000000000000006
	rb2rb	{rb12:rb18}, {rb5:rb11}
	st.o	rb12, [rb29, 0]
	__VERIFY_MEM        6, SCRATCH, 0, 0x0000000000000000
	st.o	rb15, [rb29, 0]
	__VERIFY_MEM        6, SCRATCH, 0, 0x0000000000000003
	st.o	rb18, [rb29, 0]
	__CHECK_MEM         6, SCRATCH, 0, 0x0000000000000006

	@@ ---- boundary ----
	@@ 目的恰在寄存器组顶端
	set.rb	rb60, 0x0F1E2D3C4B5A6978
	set.rb	rb61, 0xAAAAAAAAAAAAAAAA
	rb2rb	{rb62:rb63}, {rb60:rb61}
	st.o	rb62, [rb29, 0]
	__VERIFY_MEM        7, SCRATCH, 0, 0x0F1E2D3C4B5A6978
	st.o	rb63, [rb29, 0]
	__CHECK_MEM         7, SCRATCH, 0, 0xAAAAAAAAAAAAAAAA
	@@ 源恰在寄存器组顶端
	rb2rb	{rb60:rb61}, {rb62:rb63}
	st.o	rb60, [rb29, 0]
	__VERIFY_MEM        8, SCRATCH, 0, 0x0F1E2D3C4B5A6978
	st.o	rb61, [rb29, 0]
	__CHECK_MEM         8, SCRATCH, 0, 0xAAAAAAAAAAAAAAAA
	@@ 目的在源之前、两段相邻不相交（合法的另一侧）
	set.rb	rb8, 0x00000000FFFFFFFF
	set.rb	rb9, 0x000000000000FFFF
	rb2rb	{rb5:rb6}, {rb8:rb9}
	st.o	rb5, [rb29, 0]
	__VERIFY_MEM        9, SCRATCH, 0, 0x00000000FFFFFFFF
	st.o	rb6, [rb29, 0]
	__CHECK_MEM         9, SCRATCH, 0, 0x000000000000FFFF
	@@ 31 元素（非上限；同组不许重叠 ⇒ 2n ≤ 64 ⇒ n ≤ 32，最大例见下一条）；目的段含结果/落点寄存器，
	@@ 复制后先按原值重装 rb29（落点）与 rb30（结果缓冲写指针）再核对
	set.rb	rb37, 0xAAAAAAAAAAAAAAAA
	set.rb	rb62, 0x0123456789ABCDEF
	rb2rb	{rb1:rb31}, {rb32:rb62}
	set.rb rb29, SCRATCH
	set.rb rb30, TEST_BUF + (8 * __NCHECK)
	st.o	rb6, [rb29, 0]
	__VERIFY_MEM       10, SCRATCH, 0, 0xAAAAAAAAAAAAAAAA
	st.o	rb31, [rb29, 0]
	__CHECK_MEM        10, SCRATCH, 0, 0x0123456789ABCDEF
	@@ 最大合法元素个数 32（64 个寄存器、两段非重叠 ⇒ 2n ≤ 64 ⇒ n ≤ 32）：
	@@   源 {rb0:rb31}（rb0 = 当前指令 IP、只读、只能作源）、目的 {rb32:rb63} —— 唯一布局；
	@@   rb0 的读值不钉绝对地址：复制紧邻前用 `rb2rd` 捕获 IP，复制后核 rb32 == 捕获 + 4
	@@   （每条指令 4 字节）；源初值 = MSTORE 数据单元（rb1..rb11 ← 0..10、rb13..rb31 ← 12..30）
	set.rb	rb12, MSTORE
	ldm.o	{rb1:rb11}, [rb12, rd0]
	set.rb	rb12, MSTORE + 96
	ldm.o	{rb13:rb31}, [rb12, rd0]		@@ 目的段含保留寄存器 ⇒ 随后按原值重装 rb29/rb30
	set.rb	rb12, MSTORE			@@ rb12 自身作源值 = MSTORE 基址
	set.rb	rb29, SCRATCH			@@ 保留：实测落点（ldm 覆盖了它）
	set.rb	rb30, TEST_BUF + (8 * __NCHECK)	@@ 保留：结果缓冲写指针
	rb2rd	{rd22:rd22}, {rb0:rb0}			@@ 捕获本指令 IP（复制指令在其后 4 字节）
	rb2rb	{rb32:rb63}, {rb0:rb31}
	rb2rd	{rd23:rd23}, {rb32:rb32}
	add.si	rd22, 4
	__VERIFY_EQ_RD     11, rd22, rd23
	__VERIFY_RB_MSTORE 11, rb33, 0
	__VERIFY_RB_MSTORE 11, rb34, 8
	__VERIFY_RB_MSTORE 11, rb35, 16
	__VERIFY_RB_MSTORE 11, rb36, 24
	__VERIFY_RB_MSTORE 11, rb37, 32
	__VERIFY_RB_MSTORE 11, rb38, 40
	__VERIFY_RB_MSTORE 11, rb39, 48
	__VERIFY_RB_MSTORE 11, rb40, 56
	__VERIFY_RB_MSTORE 11, rb41, 64
	__VERIFY_RB_MSTORE 11, rb42, 72
	__VERIFY_RB_MSTORE 11, rb43, 80
	st.o	rb44, [rb29, 0]
	__VERIFY_MEM       11, SCRATCH, 0, MSTORE	@@ rb44 ← rb12 = MSTORE 基址
	__VERIFY_RB_MSTORE 11, rb45, 96
	__VERIFY_RB_MSTORE 11, rb46, 104
	__VERIFY_RB_MSTORE 11, rb47, 112
	__VERIFY_RB_MSTORE 11, rb48, 120
	__VERIFY_RB_MSTORE 11, rb49, 128
	__VERIFY_RB_MSTORE 11, rb50, 136
	__VERIFY_RB_MSTORE 11, rb51, 144
	__VERIFY_RB_MSTORE 11, rb52, 152
	__VERIFY_RB_MSTORE 11, rb53, 160
	__VERIFY_RB_MSTORE 11, rb54, 168
	__VERIFY_RB_MSTORE 11, rb55, 176
	__VERIFY_RB_MSTORE 11, rb56, 184
	__VERIFY_RB_MSTORE 11, rb57, 192
	__VERIFY_RB_MSTORE 11, rb58, 200
	__VERIFY_RB_MSTORE 11, rb59, 208
	__VERIFY_RB_MSTORE 11, rb60, 216
	st.o	rb61, [rb29, 0]
	__VERIFY_MEM       11, SCRATCH, 0, SCRATCH	@@ rb61 ← rb29 = SCRATCH 基址（保留寄存器，重装后的值）
	st.o	rb62, [rb29, 0]
	__VERIFY_MEM       11, SCRATCH, 0, TEST_BUF + (8 * __NCHECK)	@@ rb62 ← rb30 = 结果缓冲写指针
	st.o	rb63, [rb29, 0]
	__CHECK_MEM        11, SCRATCH, 0, 0xC0DE0000000000BE	@@ rb63 ← rb31 ← MSTORE[30]

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----
	@@ 目的 rb0 ⇒ ILLI（dst_rb0；汇编器对 rb2rb 放行该编码）
	TEST_FAULT_MOV        12, rb2rb, {rb0}, ILLI, {rb1}
	@@ immu6=0 ⇒ ILLI（mreg_zero；汇编器拒绝该编码，故用原始字）
	TEST_FAULT_ENC        13, ILLI, 0x40D010C0, rb3, TEST_DATA, rd19, 0x000
	@@ 目的起始 + immu6 = 65 > 64 ⇒ ILLI（mreg_range_overflow）
	TEST_FAULT_ENC        14, ILLI, 0x40D3F042, rb3, TEST_DATA, rd19, 0x000
	@@ 源起始 + immu6 = 65 > 64 ⇒ ILLI（mreg_range_overflow）
	TEST_FAULT_ENC        15, ILLI, 0x40D01FC2, rb3, TEST_DATA, rd19, 0x000
	@@ 源/目的范围部分交错（dst 3..4 / src 2..3）⇒ ILLI（mreg_range_overlap）
	TEST_FAULT_ENC        16, ILLI, 0x40D03082, rb3, TEST_DATA, rd19, 0x000
	@@ 源/目的范围完全重合（dst 3 / src 3）⇒ ILLI（含完全重合）
	TEST_FAULT_ENC        17, ILLI, 0x40D030C1, rb3, TEST_DATA, rd19, 0x000

	__TEST_SECTIONS
