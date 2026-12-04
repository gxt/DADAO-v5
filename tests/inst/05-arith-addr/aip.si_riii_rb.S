@@ id：aip.si_riii_rb.S — aip.si riii
@@ 语义：rbHA ← IP + (SX(imms18) << 12)；**IP = 该指令自身地址**（`rb0` 读出值，非下一条、 无 ±4 修正项、低位不清零）；立即数单位为 4 KiB 块、有符号 ⇒ 可达 ±512 MiB 汇编层操作数按**字节**书写（`imms30`，须为 4096 整数倍；编码层 imms18 = 字节 >> 12）； 全 64 位结果（不截断；仅当以结果访存时取 [47:0]）
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 目的在 RB ⇒ 实测经同组 `st.o` 落到 SCRATCH（rb29 指）再 `__CHECK_MEM`

	.include "tests/inst/macros/inst_test.inc"
	.include "tests/inst/05-arith-addr/05-arith-addr.inc"

	__TEST_BEGIN

	@@ 目的旧值（overlap 例：aip.si 只写不读，旧值必须被完整覆盖）
	set.rb	rb14, 0xDEADBEEFCAFEF00D

	@@ aip.si 槽位区（ENTRY+0x200 起，每槽 4 B）：jump 跳过 `.org` 填充的零字
	jump	[rb0, __aip_block]
	.org	0x200
__aip_block:
	.dd.t32	0x5A140000        @@ 槽 0 → 点 1：编码字，rb5 / imms18 = 0
	aip.si	rb63, 536866816   @@ 槽 1 → 点 2：字段边界 rb63 + s18 上界（+131071 块）
	aip.si	rb6, 0            @@ 槽 2 → 点 3：IP = 自身地址（非下一条）
	aip.si	rb7, 4096         @@ 槽 3 → 点 4：+1 块（<<12，不是 <<2）
	aip.si	rb8, -4096        @@ 槽 4 → 点 5：-1 块（有符号）
	aip.si	rb9, 8192         @@ 槽 5 → 点 6：+2 块
	aip.si	rb10, 536866816   @@ 槽 6 → 点 7：s18 上界
	aip.si	rb11, -536870912  @@ 槽 7 → 点 8：s18 下界
	aip.si	rb13, 4096        @@ 槽 8 → 点 9：IP 低位不清零（段内偏移 0x220 ⇒ IP 低 12 位 = 0x320）
	aip.si	rb12, 0           @@ 槽 9（同目的连写：前值被覆盖）
	aip.si	rb12, 4096        @@ 槽 10 → 点 10：最终值
	aip.si	rb14, -4096       @@ 槽 11 → 点 11：覆盖槽外装载的旧值

	@@ ---- encoding ----
	st.o	rb5, [rb29, 0]
	__CHECK_MEM         1, SCRATCH, 0, (ENTRY + 0x200)
	st.o	rb63, [rb29, 0]
	__CHECK_MEM         2, SCRATCH, 0, (ENTRY + 0x204 + 0x1FFFF000)

	@@ ---- semantic ----
	@@ imms18 = 0 ⇒ 结果 = 该指令自身地址（若按「下一条 = IP+4」或「页对齐」口径 ⇒ 点号非零）
	st.o	rb6, [rb29, 0]
	__CHECK_MEM         3, SCRATCH, 0, (ENTRY + 0x208)

	@@ +1 个 4 KiB 块（若误作 <<2 得 ENTRY+0x20C+0x4 ⇒ 点号非零）
	st.o	rb7, [rb29, 0]
	__CHECK_MEM         4, SCRATCH, 0, (ENTRY + 0x20C + 0x1000)

	@@ -1 个 4 KiB 块（imms18 有符号、符号扩展后 <<12）
	st.o	rb8, [rb29, 0]
	__CHECK_MEM         5, SCRATCH, 0, (ENTRY + 0x210 - 0x1000)

	@@ +2 个块：偏移随立即数线性增长
	st.o	rb9, [rb29, 0]
	__CHECK_MEM         6, SCRATCH, 0, (ENTRY + 0x214 + 0x2000)

	@@ ---- boundary ----
	@@ imms18 上界 +131071（= +0x1FFFF000，±512 MiB 上界方向）
	st.o	rb10, [rb29, 0]
	__CHECK_MEM         7, SCRATCH, 0, (ENTRY + 0x218 + 0x1FFFF000)

	@@ imms18 下界 -131072（= -0x20000000，±512 MiB 下界方向）
	st.o	rb11, [rb29, 0]
	__CHECK_MEM         8, SCRATCH, 0, (ENTRY + 0x21C - 0x20000000)

	@@ IP 低位**不清零**（auipc 式）：本槽段内偏移 = 0x220（IP 低 12 位 = 0x320），结果保留该低位
	st.o	rb13, [rb29, 0]
	__CHECK_MEM         9, SCRATCH, 0, (ENTRY + 0x220 + 0x1000)

	@@ ---- overlap ----
	@@ 同目的连写：槽 9/10 都写 rb12，最终值 = 槽 10 的结果（后者覆盖前者）
	st.o	rb12, [rb29, 0]
	__CHECK_MEM        10, SCRATCH, 0, (ENTRY + 0x228 + 0x1000)

	@@ 目的只写：装载的旧值（0xDEADBEEFCAFEF00D）被完整覆盖
	st.o	rb14, [rb29, 0]
	__CHECK_MEM        11, SCRATCH, 0, (ENTRY + 0x22C - 0x1000)

	__TEST_END

	@@ ---- fault（同镜像故障链：异常不返回到被测指令之后）----

	@@ dst_rb0：目的 rb0 ⇒ ILLI（rb0 读出为当前 IP、只读）
	TEST_FAULT_RB_SI    12, aip.si, ILLI, rb0, 0

	__TEST_SECTIONS
