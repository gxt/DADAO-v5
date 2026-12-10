@@ tests/arch/hmon/hmon.body.S — `arch-hmon-001` 的测试 body（cfx_hmon，m22-testcases-003）
@@
@@ **只放「测什么」**：运行模式环境（进入 hmon/hypv、栈、签名输出、退出）在
@@ `tests/arch/common/env-hmon/env.S`。本 case 只跑 hmon（hypv），QEMU 与 RTL
@@ 两个承载共用同一槽序与期望（`hmon_oracle.py`）。
@@
@@ 观测面（`DADAO-12` §4.4 / §3.4–§3.8、`spec/Kaiwu`「hmon SRAM」）：
@@
@@   槽 0  `cg7 rc0` cfx_id = cfx_hmon 的 cfxha（契约 cfxha 表）
@@   槽 1..4 `cg6 rc0..rc3` 块 0（hmon 自持 64 KiB SRAM 的 desc/start/size/attr）
@@   槽 5..6 `cg6 rc4` / `cg6 rc60` 空块（块 1 / 块 15）desc = 0
@@   槽 7  `cg3 rc15` hypv 向量落在 hmon SRAM 窗口内（原值存 rd14）
@@   槽 8  `cg3 rc14` switch_run_mode 初值 = 3（hypv）
@@   槽 9  `cg3 rc12` cg_reg_deleg 初值全 1
@@   槽 10 `cg15 rc2` async_intr_mask 初值全 1（`DADAO-12` §4.4）
@@   槽 11..12 `cg7 rc63` / `rc62` 暂存寄存器写后回读（N ∈ 2..16 ⇒ 窗口覆盖）
@@   槽 13 `cg3 rc15` 写入低 2 位非 0 的地址 ⇒ 读回低 2 位为 0
@@   槽 14 `cg3 rc15` 写回保存的原值后的读回差 = 0（还原）
@@   槽 15..20 **保存-跳转**：一次受控 `CFXREG`（读 `cg3 rc4` 保留 rc）进入
@@          hmon 向量后，`cg4 rc4` 原因 = CFXREG、`cg4 rc0` 异常前模式 = hypv、
@@          `cg4 rc3` 原因 IP 归一化到故障指令、`cg4 rc5` 触发指令字、
@@          `cg7 rc3` sync 次数 +1、`cg7 rc5` escape 次数 +1
@@   槽 21 `cg3 rc0` 初值 = hmon 自身 `0x7FFF_FFFF_FFFF_FFF7`
@@   槽 22..25 `cg3 rc0..rc3` 四类同步 mask 写哨兵后读回
@@   槽 26 写回规范初值后 `cg3 rc2` 的读回（还原）
@@
@@ 注：不读 `cg4 rc1`（异常前 cfx）——QEMU 以 cfx_hmon 交付、RTL 以 cfx_power
@@ 交付，该值随启动链而变，不属本 cfx 语义；`cg7 rc1`（version）/`rc6`（N）是
@@ HW 值，规范不冻结。
@@
@@ 寄存器约定：body 用 rd5/rd6、rd10–rd15、rb2（环境保留 rb1 = 栈、
@@ rb6 = 退出例程、rb30 = 签名写指针）。
@@
@@ 故障观察：QEMU 的 step5 hmon 把非 boot-magic 的同步故障写进
@@ `FAULT_RECORD` 并从 `cause_ip + 4` 复位（`tests/ee-vast/hmon_vast.S`）；
@@ 本 body 的受控故障直接读 `cg4` 现场寄存器，两平台一致。

	.include "signature.inc"

	.section .bodycode,"ax",@progbits
	.globl	test_body
test_body:
	SIG_BEGIN ENV_SIG_BUF, ENV_SIG_SLOTS

	@@ 槽 0：cfx_id
	cfx2rd	cfx_hmon, cg7, rc0, rd5
	SIGUPD	rd5

	@@ 槽 1..4：cg6 块 0（hmon 自持 SRAM）
	cfx2rd	cfx_hmon, cg6, rc0, rd5
	SIGUPD	rd5
	cfx2rd	cfx_hmon, cg6, rc1, rd5
	SIGUPD	rd5
	cfx2rd	cfx_hmon, cg6, rc2, rd5
	SIGUPD	rd5
	cfx2rd	cfx_hmon, cg6, rc3, rd5
	SIGUPD	rd5

	@@ 槽 5..6：空块（块 1 与块 15）
	cfx2rd	cfx_hmon, cg6, rc4, rd5
	SIGUPD	rd5
	cfx2rd	cfx_hmon, cg6, rc60, rd5
	SIGUPD	rd5

	@@ 槽 7：hypv 向量必须落在 hmon SRAM 窗口内（原值存 rd14 供还原）
	cfx2rd	cfx_hmon, cg3, rc15, rd14
	set.rd	rd7, HMON_SRAM_BASE
	sub.uo	{rd0, rd6}, rd14, rd7
	set.rd	rd7, HMON_SRAM_SIZE
	cmp.uo	rd8, rd6, rd7		@@ -1 ⇔ offset < size
	set.rd	rd7, -1
	cmp.uo	rd9, rd8, rd7		@@ 0 ⇔ 在窗口内
	set.rd	rd5, 1
	br.z	{rd9}?, [rb0, vec_in_sram_rec]
	set.rd	rd5, 0
vec_in_sram_rec:
	SIGUPD	rd5
	cfx2rd	cfx_hmon, cg3, rc14, rd5
	SIGUPD	rd5
	cfx2rd	cfx_hmon, cg3, rc12, rd5
	SIGUPD	rd5
	cfx2rd	cfx_hmon, cg15, rc2, rd5
	SIGUPD	rd5

	@@ 槽 11..12：暂存寄存器 rc63 / rc62 写后回读
	set.rd	rd6, HMON_SCRATCH_A
	cfx2rc	cfx_hmon, cg7, rc63, rd6
	cfx2rd	cfx_hmon, cg7, rc63, rd5
	SIGUPD	rd5
	set.rd	rd6, HMON_SCRATCH_B
	cfx2rc	cfx_hmon, cg7, rc62, rd6
	cfx2rd	cfx_hmon, cg7, rc62, rd5
	SIGUPD	rd5

	@@ 槽 13：向量写入忽略低 2 位
	set.rd	rd6, HMON_VEC_WRITE
	cfx2rc	cfx_hmon, cg3, rc15, rd6
	cfx2rd	cfx_hmon, cg3, rc15, rd5
	SIGUPD	rd5

	@@ 槽 14：还原到保存的原值后，读回差 = 0
	cfx2rc	cfx_hmon, cg3, rc15, rd14
	cfx2rd	cfx_hmon, cg3, rc15, rd5
	sub.uo	{rd0, rd5}, rd5, rd14
	SIGUPD	rd5

	@@ 保存-跳转：先记 sync/escape 计数，再触发受控 CFXREG
	cfx2rd	cfx_hmon, cg7, rc3, rd10
	cfx2rd	cfx_hmon, cg7, rc5, rd11
	set.rb	rb2, sj_fault
	rb2rd	rd15, rb2, 1		@@ rd15 = 故障指令地址（下一条）
sj_fault:
	cfx2rd	cfx_hmon, cg3, rc4, rd6	@@ 保留 rc ⇒ CFXREG，进 hmon 向量
sj_after:

	@@ 槽 15：原因 = CFXREG
	cfx2rd	cfx_hmon, cg4, rc4, rd5
	SIGUPD	rd5

	@@ 槽 16：异常前运行模式 = hypv
	cfx2rd	cfx_hmon, cg4, rc0, rd5
	SIGUPD	rd5

	@@ 槽 17：原因 IP 归一化到故障指令（差 = 0）
	cfx2rd	cfx_hmon, cg4, rc3, rd5
	sub.uo	{rd0, rd5}, rd5, rd15
	SIGUPD	rd5

	@@ 槽 18：cause_info = 触发指令字
	cfx2rd	cfx_hmon, cg4, rc5, rd5
	SIGUPD	rd5

	@@ 槽 19：sync 次数 +1
	cfx2rd	cfx_hmon, cg7, rc3, rd12
	sub.uo	{rd0, rd5}, rd12, rd10
	SIGUPD	rd5

	@@ 槽 20：escape 次数 +1
	cfx2rd	cfx_hmon, cg7, rc5, rd13
	sub.uo	{rd0, rd5}, rd13, rd11
	SIGUPD	rd5

	@@ 槽 20：cg3 rc0 初值（hmon 自身 0x7FFF_FFFF_FFFF_FFF7）
	cfx2rd	cfx_hmon, cg3, rc0, rd5
	SIGUPD	rd5

	@@ 槽 21..24：四类同步 mask 写哨兵后读回
	set.rd	rd6, HMON_PAT0
	cfx2rc	cfx_hmon, cg3, rc0, rd6
	cfx2rd	cfx_hmon, cg3, rc0, rd5
	SIGUPD	rd5
	set.rd	rd6, HMON_PAT1
	cfx2rc	cfx_hmon, cg3, rc1, rd6
	cfx2rd	cfx_hmon, cg3, rc1, rd5
	SIGUPD	rd5
	set.rd	rd6, HMON_PAT2
	cfx2rc	cfx_hmon, cg3, rc2, rd6
	cfx2rd	cfx_hmon, cg3, rc2, rd5
	SIGUPD	rd5
	set.rd	rd6, HMON_PAT3
	cfx2rc	cfx_hmon, cg3, rc3, rd6
	cfx2rd	cfx_hmon, cg3, rc3, rd5
	SIGUPD	rd5

	@@ 写回规范初值（bit3/bit63 = 0）并复核 cg3 rc2
	set.rd	rd6, HMON_MASK_INIT
	cfx2rc	cfx_hmon, cg3, rc0, rd6
	cfx2rc	cfx_hmon, cg3, rc1, rd6
	cfx2rc	cfx_hmon, cg3, rc2, rd6
	cfx2rc	cfx_hmon, cg3, rc3, rd6
	cfx2rd	cfx_hmon, cg3, rc2, rd5
	SIGUPD	rd5

	@@ 收尾交给环境（rb6 = env_finish）
	jump	[rb6, rd0, 0]
