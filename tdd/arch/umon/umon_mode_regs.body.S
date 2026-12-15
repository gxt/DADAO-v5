@@ tdd/arch/umon/umon_mode_regs.body.S — `arch-umon-011` 的测试 body
@@
@@ **代表迁移**：本文件只放「测什么」，运行模式环境在
@@ `tdd/arch/common/env-{hmon,smon,umon}/env.S`（进入模式、栈、异常向量、退出、
@@ 签名区）。同一份 body 在三种模式下各跑一次，签名流（除无模式相关槽外）必须
@@ 逐槽一致；实际运行模式由驱动从 QEMU `-d cpu` 的 `MODE:` 现场核对，不由 body
@@ 自述。
@@
@@ 观测面（只读 cfx_umon 自身寄存器，两轴权限的 cfx 轴被「自身」绕过，
@@ 因此与运行模式无关；期望值由驱动现场从 `sdd/spec/` + `sdd/contracts/` 派生）：
@@
@@   槽 0 `cfx_umon.cg7.rc62` 写 0x0123456789ABCDEF 后回读（暂存寄存器 RW）
@@   槽 1 `cfx_umon.cg15.rc2` 异步来源掩码初值全 1（`contract-see`）
@@   槽 2 `cfx_umon.cg7.rc0` cfx_id（= cfxha，`DADAO-12`；cfx_umon = 0）
@@   槽 3 `cfx_umon.cg7.rc63` 第二个暂存寄存器写后回读（暂存寄存器至少 2）
@@   槽 4..7 `cfx_umon.cg6.rc0..3` space[0] 的 desc/start/size/attr
@@         （`cfx0` 没有内部空间 ⇒ 全 0；`sdd/spec/Kaiwu`、`DADAO-12`）
@@   槽 8..11 user 模式行（`cg0`）四类同步来源 mask 初值
@@   槽 12/13 user 行 switch_run_mode 写读、excp_vector 写丢低 2 位
@@   槽 14/15 jail 模式行（`cg1`）switch/vector 初值
@@   槽 16 `cg5.rc2`（escape_intr_mask）初值全 1
@@   槽 17 `cg6.rc60`（第 16 块 desc）= 0
@@   槽 18/19 user 行 cfxmem mask 写后读回 + 还原后读回
@@
@@ body 结束时跳到环境给的退出例程（`rb6`）；签名区由环境定义
@@ （`ENV_SIG_BUF` / `ENV_SIG_SLOTS`，驱动按 profile 传入）。

	.include "signature.inc"

	.section .bodycode,"ax",@progbits
	.globl	test_body
test_body:
	SIG_BEGIN ENV_SIG_BUF, ENV_SIG_SLOTS

	@@ 槽 0：暂存寄存器写后回读
	set.rd	rd6, 0x0123456789ABCDEF
	cfx2rc	cfx_umon, cg7, rc62, rd6
	cfx2rd	cfx_umon, cg7, rc62, rd5
	SIGUPD	rd5

	@@ 槽 1：当前模式 monitor 的 async_intr_mask（cg15 rc2，初值全 1）
	cfx2rd	cfx_umon, cg15, rc2, rd5
	SIGUPD	rd5

	@@ 槽 2：cfx_id（cg7 rc0，= cfxha；`DADAO-12` 的 cfxha 表）
	cfx2rd	cfx_umon, cg7, rc0, rd5
	SIGUPD	rd5

	@@ 槽 3：第二个暂存寄存器 cg7.rc63 写后回读（个数至少 2，`DADAO-12`）
	set.rd	rd6, 0xFEDCBA9876543210
	cfx2rc	cfx_umon, cg7, rc63, rd6
	cfx2rd	cfx_umon, cg7, rc63, rd5
	SIGUPD	rd5

	@@ 槽 4..7：cfx0 无内部空间 ⇒ cg6 块 0 四字段全 0
	cfx2rd	cfx_umon, cg6, rc0, rd5
	SIGUPD	rd5
	cfx2rd	cfx_umon, cg6, rc1, rd5
	SIGUPD	rd5
	cfx2rd	cfx_umon, cg6, rc2, rd5
	SIGUPD	rd5
	cfx2rd	cfx_umon, cg6, rc3, rd5
	SIGUPD	rd5

	@@ 槽 8..11：user 模式行（cg0）四类来源 mask 初值（`DADAO-12`）
	cfx2rd	cfx_umon, cg0, rc0, rd5
	SIGUPD	rd5
	cfx2rd	cfx_umon, cg0, rc1, rd5
	SIGUPD	rd5
	cfx2rd	cfx_umon, cg0, rc2, rd5
	SIGUPD	rd5
	cfx2rd	cfx_umon, cg0, rc3, rd5
	SIGUPD	rd5

	@@ 槽 12：user switch_run_mode 可写（写 3 读回 3，随后还原原值）
	cfx2rd	cfx_umon, cg0, rc14, rd7
	set.rd	rd6, 3
	cfx2rc	cfx_umon, cg0, rc14, rd6
	cfx2rd	cfx_umon, cg0, rc14, rd5
	SIGUPD	rd5
	cfx2rc	cfx_umon, cg0, rc14, rd7

	@@ 槽 13：user excp_vector 写丢低 2 位（写后读回；随后还原）
	cfx2rd	cfx_umon, cg0, rc15, rd7
	set.rd	rd6, 0x000056789ABCDEFF
	cfx2rc	cfx_umon, cg0, rc15, rd6
	cfx2rd	cfx_umon, cg0, rc15, rd5
	SIGUPD	rd5
	cfx2rc	cfx_umon, cg0, rc15, rd7

	@@ 槽 14/15：jail 模式行（cg1）switch/vector 初值（`DADAO-12`）
	cfx2rd	cfx_umon, cg1, rc14, rd5
	SIGUPD	rd5
	cfx2rd	cfx_umon, cg1, rc15, rd5
	SIGUPD	rd5

	@@ 槽 16：共享面 cg5 rc2（escape_intr_mask 复位全 1）
	cfx2rd	cfx_umon, cg5, rc2, rd5
	SIGUPD	rd5

	@@ 槽 17：cg6 第 16 块（rc60）desc 读 0（cfx0 无内部空间）
	cfx2rd	cfx_umon, cg6, rc60, rd5
	SIGUPD	rd5

	@@ 槽 18：user 模式行 mask 存储面（写模式后读回；随后还原并核对）
	cfx2rd	cfx_umon, cg0, rc0, rd7
	set.rd	rd6, 0x0F1E2D3C4B5A6978
	cfx2rc	cfx_umon, cg0, rc0, rd6
	cfx2rd	cfx_umon, cg0, rc0, rd5
	SIGUPD	rd5
	cfx2rc	cfx_umon, cg0, rc0, rd7
	cfx2rd	cfx_umon, cg0, rc0, rd5
	SIGUPD	rd5

	@@ 收尾交给环境（rb6 = env_finish；签名输出与 SYS_EXIT 在 .envtail）
	jump	[rb6, rd0, 0]
