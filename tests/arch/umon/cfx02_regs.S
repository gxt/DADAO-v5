@@ cfx02_regs.S — `cfx_umon`（cfx0）/`cfx_smon`（cfx2）**寄存器面 + 两轴权限**
@@ RTL 探针（`m16-chipyard-019`；布局按 `ADR-0065`/`ADR-0066` 重派生，
@@ ISS-m20-301）
@@
@@ 目的：只覆盖 `DADAO-12` §3.4–§3.8 的寄存器文件语义与 `cfxreg` 轴的权限
@@ 判定，不测 U/S 模式进入路由（`m16-chipyard-020`）、不测异步中断、不测
@@ cfx0/cfx2 的内部空间访问。所有实测值经 `__REC` 写进结果缓冲，由
@@ `check_cfx02_regs.py` 从 `spec/` 与 `.tao/contracts/` 现场派生的期望逐条
@@ 比对；本文件只按规范字段摆放地址/数据，不当判据。
@@
@@ 覆盖（`DADAO-12` §3.1–§3.8、`ADR-0065`、`contract-see`）：
@@   A cfx0 模式行：cg2 rc0 同步 mask 复位、cg1 rc14 switch_run_mode 复位、
@@     cg2 rc15 excp_vector 复位与「写丢低 2 位」
@@   B 四个同步 mask 互相独立：写 cg0 rc2 后 cg3 rc2 仍为复位值
@@   C cfx0 cg3 行（rc12 deleg 复位与 bit3 恒 1）
@@   D cfx0 同步现场 cg4 rc0–rc5、出口意图 cg5 rc0–rc3、配置/计数
@@     cg7 rc0/rc2–rc6 与 scratch 窗口 rc63/rc62、monitor 异步掩码 cg15 rc2
@@   E cfx0 cg6 十六块空间描述（无内部空间 ⇒ 16 块全 exists=0）
@@   F cfx2：cg3 rc0/rc14/rc15、cg0 rc14、cg3 rc12、cg7 rc0/rc6、scratch
@@     rc63、cg15 rc2，cg6 十六块（块 0 = 64 KiB SRAM，其余 exists=0）
@@   G/G' CFXREG：保留 rc（cg0 rc4/rc9、cg4 rc7、cg5 rc4/rc6、cg7 rc7、
@@     cg8 rc1/rc2、cg3 rc4）、写 HW-RO（cg4 rc0）、写只读 cg6
@@
@@ 两轴掩码的**存储面**（cg0-cg3 rc0-3 四个独立同步 mask、cg3 rc12 deleg）由本
@@ 探针覆盖；其**强制判定**（CFXPERM）不在本任务启用：Vast 的 BootROM 以
@@ `cfx_power` 交付本体，探针先一次性 `trap cfx_hmon` 进入 hmon（源 63 被 hmon
@@ 复位 mask 允许），此后源 cfx = 3 被 `cfx0`/`cfx2` 的复位 mask 允许；判定随
@@ `m16-chipyard-020` 的 U/S 进入链落地（见任务书「遗留问题」）。
@@
@@ 故障观察：固件 hmon 把 `excp_cause_id`/`excp_cause_info` 存在
@@ hmon 数据页 +0x00/+0x10，并从 +0x18 取回落点（`machine-tiny.inc` 的
@@ `HMON_FRAME_*`）。每个故障例先把回落点设成自己的 resume；程序入口先把
@@ +0x18 指向 `abort` ⇒ 寄存器整体缺失时会以非零退出。
@@
@@ **只在 `WumingVastConfig` 上跑**：`Kaiwu-Tiny` 不实现 cfx0/cfx2。
@@ **只跑 hmon（hypv）模式**：020 未合入前没有 U/S 进入路由；smon/umon 模式
@@ 的排除原因见 `tests/arch/umon/README.md`。
@@
@@ 用法：
@@   llvm-mc --triple=dadao-unknown-elf -filetype=obj -I . cfx02_regs.S -o cfx02_regs.o
@@   ld.lld -T cfx02_regs.lds cfx02_regs.o -o cfx02_regs.elf

	.include "tests/inst/macros/inst_test.inc"

	.equ PATTERN64, 0x123456789ABCDEF0

	@@ Vast 测试机几何（`spec/Kaiwu` §1.1）：本体在 hmon SRAM 运行，
	@@ 结果缓冲 = hmon base + 0x1000、SYS_EXIT 参数块 = hmon base + 0x0030。
	@@ `inst_test.inc` 的 `machine-tiny.inc` 给的是 Tiny 主 SRAM 地址，
	@@ 在 Vast 上不可写（cfxha 63 的 SRAM 已迁到 0xffff_0000_0000）。
	.set	TEST_BUF, HMON_BASE + 0x1000
	.set	TEST_EXITB, HMON_BASE + 0x0030

	__TEST_BEGIN
	set.rb rb20, HMON_DATA_BASE
	set.rb rb20, HMON_DATA_BASE
	@@ 任何未预期异常都落到 abort（cfx0/cfx2 整体缺失时第一条访问即走这里）
	set.rb rb21, abort
	st.o	rb21, [rb20, HMON_FRAME_RETURN]

	@@ Vast 的 BootROM 以 `cfx_power`（源 cfx = 63）交付本体；`cfx_hmon` 的 hypv
	@@ 复位 mask 允许源 63（`0x7FFF…FFF7` 的 bit63 = 0），而 `cfx0`/`cfx2` 只允许源
	@@ `cfx_hmon`（bit3 = 0）。故先一次性 `trap cfx_hmon` 把本体交给 hmon（向量
	@@ 指向本标签、switch=hypv），进入后立刻把向量还给平台固件，后续故障例仍由
	@@ 固件按 `HMON_FRAME_RETURN` 返回。这样目标 monitor 的同步 mask 保持复位值。
	set.rb rb28, hmon_body
	rb2rd	rd28, rb28, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd28	@@ hypv 向量 = hmon_body
	set.rd	rd28, 3
	cfx2rc	cfx_hmon, cg3, rc14, rd28	@@ switch_run_mode = hypv
	trap	cfx_hmon, 0
hmon_body:
	set.rb rb28, HMON_BASE
	rb2rd	rd28, rb28, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd28	@@ 还给平台固件入口

	@@ ---- A. cfx0 模式行（rc14 switch / rc15 vector）----
	cfx2rd	cfx_umon, cg2, rc0, rd5		@@ supv 行 cfxtrap mask 复位
	__REC	rd5
	cfx2rd	cfx_umon, cg1, rc14, rd5		@@ jail 行 switch_run_mode 复位 = 2
	__REC	rd5
	cfx2rd	cfx_umon, cg2, rc15, rd5	@@ supv 行 excp_vector 复位 = 0
	__REC	rd5
	set.rd	rd6, 0x123456789ABCDEFF
	cfx2rc	cfx_umon, cg2, rc15, rd6	@@ 写向量：低 2 位丢弃
	cfx2rd	cfx_umon, cg2, rc15, rd5
	__REC	rd5

	@@ ---- B. 四个同步 mask 互相独立（写 cg0 rc2 不影响 cg3 rc2）----
	set.rd	rd6, PATTERN64
	cfx2rc	cfx_umon, cg0, rc2, rd6
	cfx2rd	cfx_umon, cg0, rc2, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg3, rc0, rd5		@@ hypv cfxtrap mask 复位
	__REC	rd5
	cfx2rd	cfx_umon, cg3, rc2, rd5		@@ hypv cfxreg mask 复位（未被上面写动）
	__REC	rd5

	@@ ---- C. cfx0 cg3 rc12 ----
	cfx2rd	cfx_umon, cg3, rc12, rd5		@@ 复位全 1
	__REC	rd5
	set.rd	rd6, 0
	cfx2rc	cfx_umon, cg3, rc12, rd6	@@ bit3 恒 1
	cfx2rd	cfx_umon, cg3, rc12, rd5
	__REC	rd5

	@@ ---- D. cfx0 同步现场 / 出口意图 / 配置与 scratch / 异步掩码 ----
	cfx2rd	cfx_umon, cg4, rc0, rd5		@@ prev_run_mode 复位
	__REC	rd5
	cfx2rd	cfx_umon, cg4, rc1, rd5		@@ prev_cfx_code 复位
	__REC	rd5
	cfx2rd	cfx_umon, cg4, rc2, rd5		@@ prev_intr_mask 复位
	__REC	rd5
	cfx2rd	cfx_umon, cg4, rc3, rd5		@@ excp_cause_ip 复位
	__REC	rd5
	cfx2rd	cfx_umon, cg4, rc4, rd5		@@ excp_cause_id 复位
	__REC	rd5
	cfx2rd	cfx_umon, cg4, rc5, rd5		@@ excp_cause_info 复位
	__REC	rd5
	cfx2rd	cfx_umon, cg5, rc0, rd5		@@ escape_run_mode 复位
	__REC	rd5
	cfx2rd	cfx_umon, cg5, rc1, rd5		@@ escape_cfx_code 复位
	__REC	rd5
	cfx2rd	cfx_umon, cg5, rc2, rd5		@@ escape_intr_mask 复位 = 全 1
	__REC	rd5
	cfx2rd	cfx_umon, cg5, rc3, rd5		@@ escape_ip 复位
	__REC	rd5
	cfx2rd	cfx_umon, cg7, rc0, rd5		@@ cfx_id = 0
	__REC	rd5
	cfx2rd	cfx_umon, cg7, rc2, rd5		@@ trap_num
	__REC	rd5
	cfx2rd	cfx_umon, cg7, rc3, rd5		@@ excp_sync_num
	__REC	rd5
	cfx2rd	cfx_umon, cg7, rc4, rd5		@@ excp_async_num
	__REC	rd5
	cfx2rd	cfx_umon, cg7, rc5, rd5		@@ escape_num
	__REC	rd5
	cfx2rd	cfx_umon, cg7, rc6, rd5		@@ scratch_regs_num（checker 只查 2..16）
	__REC	rd5
	set.rd	rd6, PATTERN64
	cfx2rc	cfx_umon, cg7, rc63, rd6		@@ scratch 窗口顶端
	cfx2rd	cfx_umon, cg7, rc63, rd5
	__REC	rd5
	set.rd	rd6, 0x0F1E2D3C4B5A6978
	cfx2rc	cfx_umon, cg7, rc62, rd6		@@ N=2 时另一个槽
	cfx2rd	cfx_umon, cg7, rc62, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg15, rc2, rd5		@@ 异步来源掩码复位 = 全 1
	__REC	rd5
	set.rd	rd6, PATTERN64
	cfx2rc	cfx_umon, cg15, rc2, rd6
	cfx2rd	cfx_umon, cg15, rc2, rd5
	__REC	rd5

	@@ ---- E. cfx0 cg6 十六块空间（全部 exists=0）----
	cfx2rd	cfx_umon, cg6, rc0, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc1, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc2, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc3, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc4, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc5, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc6, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc7, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc8, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc9, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc10, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc11, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc12, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc13, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc14, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc15, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc16, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc17, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc18, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc19, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc20, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc21, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc22, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc23, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc24, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc25, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc26, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc27, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc28, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc29, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc30, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc31, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc32, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc33, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc34, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc35, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc36, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc37, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc38, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc39, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc40, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc41, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc42, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc43, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc44, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc45, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc46, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc47, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc48, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc49, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc50, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc51, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc52, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc53, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc54, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc55, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc56, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc57, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc58, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc59, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc60, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc61, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc62, rd5
	__REC	rd5
	cfx2rd	cfx_umon, cg6, rc63, rd5
	__REC	rd5

	@@ ---- G. cfx0 CFXREG：保留 rc / 写 HW-RO / 写只读 cg6 ----
	.globl	f1_aip
f1_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	.globl	f1_fault
f1_fault:
	cfx2rd	cfx_umon, cg0, rc9, rd5		@@ cg0 rc9 保留
	.globl	f1_resume
f1_resume:
	ld.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	__REC	rd5

	.globl	f2_aip
f2_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	.globl	f2_fault
f2_fault:
	cfx2rd	cfx_umon, cg4, rc7, rd5		@@ cg4 rc7 保留
	.globl	f2_resume
f2_resume:
	ld.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	__REC	rd5

	.globl	f3_aip
f3_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	.globl	f3_fault
f3_fault:
	cfx2rc	cfx_umon, cg4, rc0, rd6		@@ 写 HW-RO prev_run_mode
	.globl	f3_resume
f3_resume:
	ld.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	__REC	rd5

	@@ `cg0`–`cg3 rc4` 自 D5 起不定义（保留，访问 ⇒ CFXREG）
	.globl	f6_aip
f6_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	.globl	f6_fault
f6_fault:
	cfx2rd	cfx_umon, cg0, rc4, rd5		@@ 模式行 rc4 保留
	.globl	f6_resume
f6_resume:
	ld.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	__REC	rd5

	.globl	f8_aip
f8_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	.globl	f8_fault
f8_fault:
	cfx2rd	cfx_umon, cg5, rc4, rd5		@@ 出口意图 rc4+ 保留
	.globl	f8_resume
f8_resume:
	ld.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	__REC	rd5

	.globl	f9_aip
f9_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	.globl	f9_fault
f9_fault:
	cfx2rc	cfx_umon, cg6, rc0, rd6		@@ cg6 全 RO，写 ⇒ CFXREG
	.globl	f9_resume
f9_resume:
	ld.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	__REC	rd5

	.globl	f10_aip
f10_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	.globl	f10_fault
f10_fault:
	cfx2rd	cfx_umon, cg7, rc7, rd5		@@ cg7 rc7–47 保留
	.globl	f10_resume
f10_resume:
	ld.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	__REC	rd5

	.globl	f11_aip
f11_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	.globl	f11_fault
f11_fault:
	cfx2rd	cfx_umon, cg8, rc1, rd5		@@ monitor 的 cg8 rc1 保留
	.globl	f11_resume
f11_resume:
	ld.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	__REC	rd5

	.globl	f13_aip
f13_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	.globl	f13_fault
f13_fault:
	cfx2rd	cfx_umon, cg3, rc13, rd5		@@ cg3 rc13 保留（rc12/14/15 之外）
	.globl	f13_resume
f13_resume:
	ld.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	__REC	rd5

	@@ cfx2 段之前把返回槽复位为 abort：cfx2 整体缺失时第一条访问即
	@@ CFXREG ⇒ 直接显式失败（否则会复用 f3 的回落点、回到 cfx2 段反复触发）。
	set.rb rb21, abort
	st.o	rb21, [rb20, HMON_FRAME_RETURN]

	@@ ---- F. cfx2 寄存器面 ----
	cfx2rd	cfx_smon, cg3, rc0, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg3, rc14, rd5		@@ hypv switch_run_mode = 3
	__REC	rd5
	cfx2rd	cfx_smon, cg3, rc15, rd5	@@ 向量复位 = smon SRAM 起始
	__REC	rd5
	cfx2rd	cfx_smon, cg0, rc14, rd5	@@ user switch_run_mode = 2
	__REC	rd5
	cfx2rd	cfx_smon, cg3, rc12, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg7, rc0, rd5		@@ cfx_id = 2
	__REC	rd5
	cfx2rd	cfx_smon, cg7, rc6, rd5		@@ scratch_regs_num
	__REC	rd5
	set.rd	rd6, PATTERN64
	cfx2rc	cfx_smon, cg7, rc63, rd6
	cfx2rd	cfx_smon, cg7, rc63, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg15, rc2, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc0, rd5		@@ 块 0：exists | SRAM
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc1, rd5		@@ 内部起始偏移
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc2, rd5		@@ 64 KiB
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc3, rd5		@@ R | W | X
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc4, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc5, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc6, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc7, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc8, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc9, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc10, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc11, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc12, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc13, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc14, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc15, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc16, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc17, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc18, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc19, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc20, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc21, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc22, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc23, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc24, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc25, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc26, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc27, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc28, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc29, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc30, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc31, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc32, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc33, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc34, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc35, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc36, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc37, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc38, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc39, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc40, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc41, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc42, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc43, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc44, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc45, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc46, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc47, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc48, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc49, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc50, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc51, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc52, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc53, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc54, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc55, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc56, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc57, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc58, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc59, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc60, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc61, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc62, rd5
	__REC	rd5
	cfx2rd	cfx_smon, cg6, rc63, rd5
	__REC	rd5

	@@ ---- G'. cfx2 CFXREG：保留 rc / 写只读 cg6 ----
	.globl	f4_aip
f4_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	.globl	f4_fault
f4_fault:
	cfx2rd	cfx_smon, cg5, rc6, rd5		@@ cg5 rc6 保留
	.globl	f4_resume
f4_resume:
	ld.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	__REC	rd5

	.globl	f5_aip
f5_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	.globl	f5_fault
f5_fault:
	cfx2rd	cfx_smon, cg8, rc2, rd5		@@ cg8 rc2 保留（monitor 只有 cg15）
	.globl	f5_resume
f5_resume:
	ld.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	__REC	rd5

	.globl	f7_aip
f7_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	.globl	f7_fault
f7_fault:
	cfx2rd	cfx_smon, cg3, rc4, rd5		@@ hypv 行 rc4 保留
	.globl	f7_resume
f7_resume:
	ld.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	__REC	rd5

	.globl	f12_aip
f12_aip:
	aip.si	rb21, 0
	add.si	rb21, 16
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
	.globl	f12_fault
f12_fault:
	cfx2rc	cfx_smon, cg6, rc0, rd6		@@ cg6 全 RO，写 ⇒ CFXREG
	.globl	f12_resume
f12_resume:
	ld.o	rd5, [rb20, HMON_FRAME_CAUSE_ID]
	__REC	rd5

	__TEST_END

	@@ 未预期异常（含 cfx0/cfx2 整体缺失）落点：显式失败，不是死循环
abort:
	__EXIT	126

	__TEST_SECTIONS
