@@ id：cfxtrap_deny_cfxperm.S — cfxtrap 来源掩码拒绝 ⇒ CFXPERM（`spec/DADAO-12`）
@@ 语义：`cg3 rc0`（hypv `cfxtrap` 来源 mask）限制 `trap`/`escape` 的控制转移到该 cfx； 位索引 = 源 cfx（= 当前 `inner_cfx_code`）、0=允许、1=屏蔽，访问自身 cfx 只绕过 cfx 轴。 拒绝 ⇒ 当前运行模式 monitor（hypv ⇒ cfx_hmon）的 `CFXPERM`（cause one-hot `1<<7`）+ 扁平位图（D3）：只置 `CFXPERM`（`1<<7`），`[63:32]` 全 0（旧 `[39]` 已删）； `cause_info` = **触发指令地址**（与 `excp_cause_ip` 同值， 规范条款的刻意统一），不是指令编码——本文件与 `cfxreg_deny_cfxperm.S` 是同一口径的两个载体， `cfxtrap` 一侧的实现早于 `cfxreg`（本任务只为权限轴补齐 `cfxreg`/`cfxexe`），此例作对照。
@@ 清单：清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md
@@ 跨 `cfx2rc`（置位）与 `trap`（被拒）与异常进入，无单一 opcode 身份； 索引 id = `inst-11-cfx-007`（非 id 载体，`check_tests_index.NON_ID_CARRIERS` 登记）。
@@ 应用跑在 `cfx_power(63)`（`spec/Kaiwu`）；hmon 的 hypv `cfxtrap` mask 复位值 `0x7FFF_FFFF_FFFF_FFF7`（`spec/DADAO-13`）⇒ bit63 = 0（允许 power），bit3 = 0（自身，恒忽略）。
@@ 拒绝后的 cause_id / cause_ip / cause_info 由**平台固件** hmon 的「保存-跳转」写进 hmon 数据页 `+0x00/+0x08/+0x10`（`spec/Kaiwu`；`HMON_FRAME_*`），本文件的落点块（`.org 0x880`）逐项核对； 触发指令地址用 `aip.si` 运行期派生（期望不写死 `.text` 偏移）。
@@ 检查点 1–3 = cfxtrap mask 读/改/读回；4 = `trap` 未被拒（落点 cause_id≠`1<<7` 或指令未触发，均为 `SYS_EXIT(4)`；该槽记录 cause_id）；5 = 收尾回写 mask 未生效（`__CHECK_RD 5` ⇒ `SYS_EXIT(5)`）
@@ bit63 置 1 只挡 `trap`/`escape` 控制转移（`cfxtrap` 轴）；`cfx2rd`/`cfx2rc` 受 `cfxreg`（cg3 rc2）管、其 bit63 仍为 0 ⇒ 读写仍允许（readback：置位后 `0xFFFF_FFFF_FFFF_FFF7`、写回后 `0x7FFF_FFFF_FFFF_FFF7`）。`m19-chipyard-030` 起 semihosting 不再走仿真短路，收尾 `trap cfx_hmon` 同样受 `cfxtrap` 约束 ⇒ 本例必须在拒绝断言后恢复掩码才能 dump/退出（见 `__cfxtrap_done` 后的复位块）。
@@ IDL/QEMU/ gem5/RTL 都在全运行模式判权（含 hypv，`trap` 目标查 `<mode>_cfxtrap`）， `CFXPERM` 的 `cause_info` 都是触发指令地址（已修；`DIV-07` 已关闭）。

	.include "tests/inst/macros/inst_test.inc"

	__TEST_BEGIN
	set.rb rb20, HMON_DATA_BASE
	set.rb rb21, TEST_PAD
	st.o	rb21, [rb20, HMON_FRAME_RETURN]              @@ 任何意外异常 ⇒ 标准故障落点（fail-fast）

	@@ ---- semantic：hmon 的 hypv cfxtrap mask 复位值（bit63=0 / bit3=0，`spec/DADAO-13`）----
	cfx2rd	cfx_hmon, cg3, rc0, rd5
	__CHECK_RD   1, rd5, 0x7FFFFFFFFFFFFFF7

	@@ ---- semantic：RW —— 清 bit0（源 cfx0）后读回，再写回复位值并读回 ----
	set.rd	rd5, 0x7FFFFFFFFFFFFFF6
	cfx2rc	cfx_hmon, cg3, rc0, rd5
	cfx2rd	cfx_hmon, cg3, rc0, rd6
	__CHECK_RD   2, rd6, 0x7FFFFFFFFFFFFFF6
	set.rd	rd5, 0x7FFFFFFFFFFFFFF7
	cfx2rc	cfx_hmon, cg3, rc0, rd5
	cfx2rd	cfx_hmon, cg3, rc0, rd6
	__CHECK_RD   3, rd6, 0x7FFFFFFFFFFFFFF7

	@@ ---- 拒绝路径：hmon 的 hypv cfxtrap mask 的 bit63（源 cfx = 应用所在的 cfx_power 63）
	@@   置 1（此刻 bit63=0 ⇒ 本指令本身仍被允许），再 trap cfx_hmon ⇒ CFXPERM ----
	set.rd	rd5, 0xFFFFFFFFFFFFFFF7
	cfx2rc	cfx_hmon, cg3, rc0, rd5
	set.rb rb21, (ENTRY + 0x880)
	st.o	rb21, [rb20, HMON_FRAME_RETURN]  @@ 落点 = 本文件的权限检查块
	aip.si	rb25, 0                        @@ rb25 = 本指令地址；+8 = 下面 trap 的地址
	add.si	rb25, 8
	trap	cfx_hmon, 0x10                  @@ 被 cfxtrap 来源掩码拒绝 ⇒ CFXPERM
	__EXIT	4                              @@ 未拒绝 ⇒ 判红（检查点 4）

	@@ ---- 拒绝路径落点：cause_id = 1<<7（`CFXPERM`，无子原因）；cause_ip = cause_info = 指令地址 ----
	.org	0x880
	__CHECK_MEM 4, HMON_DATA_BASE, HMON_FRAME_CAUSE_ID, 0x0000000000000080
	rb2rd	{rd22:rd22}, {rb25:rb25}            @@ 运行期派生的触发指令地址
	set.rb rb21, (HMON_DATA_BASE + HMON_FRAME_CAUSE_IP)
	ld.o	rd21, [rb21, 0]
	br.eq	{rd22, rd21}?, [rb0, __cfxtrap_ip]
	__EXIT	4                              @@ cause_ip ≠ 指令地址 ⇒ 判红
__cfxtrap_ip:
	set.rb rb21, (HMON_DATA_BASE + HMON_FRAME_CAUSE_INFO)
	ld.o	rd21, [rb21, 0]
	br.eq	{rd22, rd21}?, [rb0, __cfxtrap_done]
	__EXIT	4                              @@ cause_info ≠ 指令地址（如写成指令编码）⇒ 判红
__cfxtrap_done:
	@@ ---- 收尾前恢复 hmon 的 hypv cfxtrap mask（bit63=0，允许 power→hmon）----
	@@ 本例只置了 cfxtrap 轴；cfxreg 轴仍允许本写（写回回读见 `__CHECK_RD 5`）。
	@@ m19-chipyard-030 起 semihosting 走真实 trap：不恢复则收尾 dump 的 trap 被拒 ⇒ 死循环。
	set.rd	rd5, 0x7FFFFFFFFFFFFFF7
	cfx2rc	cfx_hmon, cg3, rc0, rd5
	cfx2rd	cfx_hmon, cg3, rc0, rd6
	__CHECK_RD   5, rd6, 0x7FFFFFFFFFFFFFF7
	__TEST_END

	__TEST_SECTIONS
