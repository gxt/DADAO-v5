@@ cfx_hmon_tiny.S — Kaiwu-Tiny cfx3 hmon handler：最小「保存-跳转」算法
@@ （由 cfx_power_tiny 装入 hmon SRAM；两者共同构成最初可用的执行环境）
@@ （m13-integ-007；M19 数据槽迁到 spec 的 0x0C00 页：m19-testcases-005）
@@
@@ m19-chipyard-024（用户 2026-12-04 裁定 A）：板上 FPGA 配置关闭译码短路，
@@ `trap cfx_hmon, immu18[17:8]==0x3FF` 作为普通 `CFXTRAP` 进入本向量。
@@ 本 handler 在保存现场后判 `cause_id == 1<<0 (CFXTRAP)` 且
@@ `cause_info[17:8] == 0x3FF`：是 ⇒ 复用 `tests/shared/asm/semihost_tohost.inc`
@@ 的 `tohost` 客户端把服务转给宿主（服务号 `rd16`、参数指针 `rb16`、结果
@@ `rd8`），然后 `escape` 回 **`trap+4`**；否 ⇒ 原正常 trap 流程逐字不变。
@@ 仿真配置仍走译码短路，不到这里，因此该分支在仿真中是死代码。
@@
@@ 位置：BootROM 镜像偏移 0x0800–0x13FF（上限 3 KiB；m19-testcases-005）；
@@ 链接在 hmon SRAM 起始 0x0fff_0000_0000。段首即 hmon 入口 = 异常向量初值
@@ （DADAO-13），入口是一条跳往处理体的 `jump`（见下「代码布局」）。
@@
@@ 数据页（hmon SRAM 内偏移，spec「数据 0x0C00–0x0CFF，初值 0」；页内偏移
@@ 是固件/框架契约，构建器 `build_tiny_bootrom.py` 机械校验）：
@@   0xC00  +0x00  excp_cause_id   （hmon 写，测试框架读）
@@   0xC08  +0x08  excp_cause_ip   （hmon 写，测试框架读）
@@   0xC10  +0x10  excp_cause_info （hmon 写，测试框架读）
@@   0xC18  +0x18  异常返回地址    （power 写默认值，框架可覆盖；hmon 读）
@@   0xC20  +0x20  保存的 rd63 原值（hmon 写/读）
@@   0xC28  +0x28  保存的 rb63 原值（hmon 写/读）
@@   0xC30  +0x30  进入后 monitor 异步掩码（hmon 写）
@@   0xC38  +0x38  semihosting 临时：rb4 原值
@@   0xC40  +0x40  semihosting 临时：rb6 原值
@@   0xC48  +0x48  semihosting 临时：rd4 原值
@@   0xC50  +0x50  semihosting 临时：rd5 原值
@@   0xC58  +0x58  semihosting 临时：rd6 原值
@@   0xC60  +0x60  semihosting 临时：rd7 原值
@@   0xC68  +0x68  semihosting 临时：rb17 原值
@@   0xC70  +0x70  保存的 rd8 原值（tag 判定临时寄存器；正常 trap 恢复，semihosting 由结果覆盖）
@@ 数据页在代码区之外：BootROM 表项 size = 代码长度，power 只复制代码区
@@ （≤ 0x0C00），数据页保持 hmon SRAM 初值 0。
@@
@@ 为什么需要第二个基址寄存器（`rb63`）：
@@   `ld.o`/`st.o` 的基址只能取 RB 组、立即数是有符号 12 位（`imms12`，
@@   spec/SimRISC-01），而 `rb0` 读出即当前 IP ⇒ 单条 `rb0` 相对访存最多到
@@   `IP + 0x7FF`。数据页在 `0x0C00`，入口 `IP = 0x0000` ⇒ **rb0 一条指令到不了
@@   `0x0C00`**。故处理体用 `rb63` 作数据页基址（`HMON_BASE + 0x0C00`），页内
@@   偏移是小立即数；`rb63` 的原值也必须保存（应用经 hmon 处理异常后 `rb63`
@@   必须完好）。
@@
@@ 代码布局（为什么处理体从 0x500 开始）：
@@   `rb63` 的原值只能存进数据页，而写数据页又先要有基址寄存器 —— 引导必须
@@   用一条 `rb0` 相对存（`st.o rb63, [rb0, imm]`）。这条指令的地址 =
@@   `IP + imm`，故 `IP ≥ 0x0C00 − 0x7FF = 0x401` 才够得到数据页。处理体放在
@@   0x500（`imm = 0xC28 − 0x500 = 0x728`），入口用一条相对 `jump` 跳到它。
@@   0x004–0x0FF 是入口跳转后的间隙；0x100–0x4FF 放 tohost 转发客户端
@@   （`semihost_tohost.inc`，约 0.2 KiB）；0x500– 是处理体。两者由 lds 固定，
@@   不放可执行指令之外的内容，也不与数据页重叠。
@@
@@ 主处理代码（无任何策略判断）：
@@   存 rb63 原值 → `rb63 = 数据页基址` → 存 rd63 原值、保存 rd8（tag 判定临时）；
@@   读 cg4 rc4/rc3/rc5（cause_id / excp cause ip / cause_info）存 +0x00/+0x08/+0x10；
@@   **FPGA semihosting 分支**：CFXTRAP 且 cause_info[17:8]==0x3FF ⇒ 保存客户端
@@   会破坏的寄存器 → `SEMI_TOHOST`（`tohost` 协议）→ 恢复这些寄存器（rd8 保留
@@   服务结果）→ escape ip = cause_ip + 4 → 恢复 rd63/rb63 → `escape cfx_hmon`；
@@   否则（正常 trap）：读 cg15 rc2（进入后 monitor 异步掩码，全 1）存 +0x30；
@@   从 +0x18 取返回地址写入 **`cg5 rc3`**（出口意图 escape ip）；
@@   从 +0x20/+0x28 恢复 rd63/rb63（`rb63` 最后恢复，之后不再用基址）；
@@   `escape cfx_hmon`（m18-spec-007 /R3：只提供 cfxHA，返回点取 `cg5 rc2`）。
@@ 退出码与旧的分派策略都不在这里——它们是测试框架（应用）的职责。

	.include "tests/shared/asm/machine-tiny.inc"

	.equ	HMON_DATA,            0xC00	@@ 数据页起始（hmon SRAM 内偏移）
	.equ	HMON_SLOT_CAUSE_ID,   0x00
	.equ	HMON_SLOT_CAUSE_IP,   0x08
	.equ	HMON_SLOT_CAUSE_INFO, 0x10
	.equ	HMON_SLOT_RETURN,     0x18
	.equ	HMON_SLOT_RD63,       0x20
	.equ	HMON_SLOT_RB63,       0x28
	.equ	HMON_SLOT_ENTRY_MASK, 0x30	@@ 进入后 monitor cg15 rc2
	.equ	HMON_SLOT_RB4,        0x38	@@ semihosting 客户端现场
	.equ	HMON_SLOT_RB6,        0x40
	.equ	HMON_SLOT_RD4,        0x48
	.equ	HMON_SLOT_RD5,        0x50
	.equ	HMON_SLOT_RD6,        0x58
	.equ	HMON_SLOT_RD7,        0x60
	.equ	HMON_SLOT_RB17,       0x68
	.equ	HMON_SLOT_RD8,        0x70	@@ tag 判定临时；正常 trap 恢复
	.equ	HMON_SLOT_REARM,      0x78	@@ m19-chipyard-036 rearm 自复位请求（power 写 1）
	.equ	HMON_BODY,            0x500	@@ 处理体起始（见「代码布局」）

	@@ 板上 semihosting 客户端（方案 A，M19）：复用共享实现的 tohost 协议。
	.equ	DADAO_SEMIHOST_TOHOST, 1
	@@ m20-chipyard-021：转发器必须把 0x16/0x30 的参数当作**指针**放进
	@@ 参数块 word1（contract-semihosting「调用约定」/「服务表」：SYS_HEAPINFO/SYS_ELAPSED
	@@ 的 rb16 是调用方输出块地址，不是块内容），否则宿主按 ABI 把
	@@ word1 当指针写回，会写到 guest 的无关内存（实测：写坏 .rodata 里
	@@ 的文件名 ⇒ 后续 SYS_OPEN/REMOVE 报 ENOENT）。应用侧构建不受影响
	@@ （本文件只用于 hmon 镜像；开关名见共享客户端的
	@@ DADAO_SEMIHOST_OUTPUT_BLOCK，应用构建按需自行 -defsym）。
	.equ	DADAO_SEMIHOST_OUTPUT_BLOCK, 1
	.include "tests/shared/asm/semihost_tohost.inc"

	.section .text.entry, "ax"
	.globl	_start

_start:
	jump	[rb0, hmon_body]		@@ 0x000 入口 → 处理体（相对跳转）

	.section .text, "ax"
hmon_body:
	@@ 引导：用 rb0（= 本指令 IP = 0x500）相对存 rb63 原值到数据页 +0x28
	st.o	rb63, [rb0, (HMON_DATA + HMON_SLOT_RB63 - HMON_BODY)]	@@ 0x500 -> 0xC28
	set.rb	rb63, HMON_BASE + HMON_DATA	@@ 0x504/0x508 数据页基址
	st.o	rd63, [rb63, HMON_SLOT_RD63]	@@ 0xC20 存 rd63 原值
	st.o	rd8, [rb63, HMON_SLOT_RD8]	@@ 0xC70 存 rd8 原值（tag 判定会用它）

	@@ ---- m19-chipyard-036：rearm 复位态（hmon 自复位）------------------------
	@@ power 在 rearm 分支把数据页 +0x78 置 1；这里把 hmon 自己的 cfx 控制/权限/
	@@ 向量/异步掩码写回复位值。必须在分派前做：上一例可能把 hmon 的 cfxtrap/
	@@ cfxreg 掩码置位，power 侧写会被拒；而 hmon 访问自身 cfx 绕过 cfx 轴。
	@@ 只写本 profile 实现且 RW 的行（cg3 rc0-3/rc12/rc14/rc15、cg15 rc2）；
	@@ cg7 计数器（trap/sync/async/escape_num）与 cg4 入口记录是只读/HW 写，
	@@ 软件无法复位，测试按入口基线取值（见任务书「复位态定义」）。
	ld.o	rd63, [rb63, HMON_SLOT_REARM]
	set.zw	rd8, wp0, 0x0001
	cmp.uo	rd8, rd63, rd8
	br.nz	{rd8}?, [rb0, hmon_cfx_rearm_done]
	set.rd	rd63, 0x7FFFFFFFFFFFFFF7	@@ hmon 自身复位值（bit63=0 允许 power）
	cfx2rc	cfx_hmon, cg3, rc0, rd63
	cfx2rc	cfx_hmon, cg3, rc1, rd63
	cfx2rc	cfx_hmon, cg3, rc2, rd63
	cfx2rc	cfx_hmon, cg3, rc3, rd63
	set.rd	rd63, -1			@@ deleg = 全 1
	cfx2rc	cfx_hmon, cg3, rc12, rd63
	cfx2rc	cfx_hmon, cg15, rc2, rd63	@@ 异步掩码 = 全 1
	set.zw	rd63, wp0, 0x0003		@@ switch_run_mode = hypv
	cfx2rc	cfx_hmon, cg3, rc14, rd63
	set.rd	rd63, HMON_BASE		@@ hypv 向量 = hmon SRAM 起始
	cfx2rc	cfx_hmon, cg3, rc15, rd63
	set.zw	rd63, wp0, 0x0000		@@ 清请求字（随后 rd63 被 cause 读取覆盖）
	st.o	rd63, [rb63, HMON_SLOT_REARM]
hmon_cfx_rearm_done:
	cfx2rd	cfx_hmon, cg4, rc4, rd63	@@ cause_id（rc4）
	st.o	rd63, [rb63, HMON_SLOT_CAUSE_ID]	@@ 0xC00
	cfx2rd	cfx_hmon, cg4, rc3, rd63	@@ excp cause ip（rc3）
	st.o	rd63, [rb63, HMON_SLOT_CAUSE_IP]	@@ 0xC08
	cfx2rd	cfx_hmon, cg4, rc5, rd63	@@ cause_info（rc5）
	st.o	rd63, [rb63, HMON_SLOT_CAUSE_INFO]	@@ 0xC10

	@@ ---- FPGA semihosting 分支（m19-chipyard-024）----------------------
	@@ 只有 CFXTRAP（cause_id == 1<<0）且 immu18[17:8] == 0x3FF 才转发；
	@@ 其余 trap / ILLI / CFXREG 等仍走原正常路径。
	ld.o	rd63, [rb63, HMON_SLOT_CAUSE_ID]
	set.zw	rd8, wp0, 0x0001
	cmp.uo	rd8, rd63, rd8
	br.nz	{rd8}?, [rb0, hmon_normal]
	ld.o	rd63, [rb63, HMON_SLOT_CAUSE_INFO]
	set.zw	rd8, wp1, 0x0003
	or.w	rd8, wp0, 0xFF00		@@ rd8 = 0x0003_FF00
	and.o	rd8, rd63, rd8			@@ immu18[17:8] 掩码提取
	set.zw	rd63, wp1, 0x0003
	or.w	rd63, wp0, 0xFF00		@@ rd63 = 0x0003_FF00
	cmp.uo	rd8, rd8, rd63
	br.nz	{rd8}?, [rb0, hmon_normal]

	@@ 保存 tohost 客户端会破坏的 guest 寄存器；rd8 是 semihosting 结果寄存器，
	@@ 按 contract-semihosting 由返回覆盖，故不保存。
	st.o	rb4,  [rb63, HMON_SLOT_RB4]
	st.o	rb6,  [rb63, HMON_SLOT_RB6]
	st.o	rd4,  [rb63, HMON_SLOT_RD4]
	st.o	rd5,  [rb63, HMON_SLOT_RD5]
	st.o	rd6,  [rb63, HMON_SLOT_RD6]
	st.o	rd7,  [rb63, HMON_SLOT_RD7]
	st.o	rb17, [rb63, HMON_SLOT_RB17]

	SEMI_TOHOST				@@ rd16 服务号 / rb16 参数 → tohost；结果 rd8

	ld.o	rd4,  [rb63, HMON_SLOT_RD4]
	ld.o	rd5,  [rb63, HMON_SLOT_RD5]
	ld.o	rd6,  [rb63, HMON_SLOT_RD6]
	ld.o	rd7,  [rb63, HMON_SLOT_RD7]
	ld.o	rb4,  [rb63, HMON_SLOT_RB4]
	ld.o	rb6,  [rb63, HMON_SLOT_RB6]
	ld.o	rb17, [rb63, HMON_SLOT_RB17]

	@@ semihosting 直接前移 IP：回到 trap+4（不是故障重试的 cause_ip）
	ld.o	rd63, [rb63, HMON_SLOT_CAUSE_IP]
	add.si	rd63, 4
	cfx2rc	cfx_hmon, cg5, rc3, rd63
	ld.o	rd63, [rb63, HMON_SLOT_RD63]
	ld.o	rb63, [rb63, HMON_SLOT_RB63]
	escape	cfx_hmon

hmon_normal:
	cfx2rd	cfx_hmon, cg15, rc2, rd63	@@ 进入后 monitor 异步掩码
	st.o	rd63, [rb63, HMON_SLOT_ENTRY_MASK]	@@ 0xC30
	ld.o	rd8, [rb63, HMON_SLOT_RD8]	@@ 0xC70 恢复正常 trap 的 rd8
	ld.o	rd63, [rb63, HMON_SLOT_RETURN]	@@ 0xC18 返回地址
	cfx2rc	cfx_hmon, cg5, rc3, rd63	@@ escape ip <- 返回地址（rc3）
	ld.o	rd63, [rb63, HMON_SLOT_RD63]	@@ 0xC20 恢复 rd63
	ld.o	rb63, [rb63, HMON_SLOT_RB63]	@@ 0xC28 恢复 rb63（此后不再用基址）
	escape	cfx_hmon
