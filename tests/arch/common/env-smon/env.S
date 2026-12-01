@@ tests/arch/common/env-smon/env.S — smon（supv）运行模式环境（m16-testcases-015/017）
@@
@@ 进入：镜像由 step5 BootROM 的 hmon 阶段**直接跳转**交付（m16-testcases-017），
@@ 故环境在 ENTRY 处就以 **cfx_hmon（源 cfx = 3）**、hypv 运行；cfx_hmon 的 hypv
@@ 向量仍是固件入口 ⇒ body 的同步异常仍由 `hmon_fault` 记录并按 policy 恢复。
@@
@@ 降模式：把 **cfx_hmon** 的 hypv 行 `switch_run_mode` 写成 supv（2）、
@@ `excp_vector` 写成 `env_supv_entry`，再 `trap cfx_hmon, 0`（目标 = 自身 cfx
@@ ⇒ 源 cfx 保持 3）⇒ 硬件按该行切换运行模式，body 在 **supv** 运行，supv 的
@@ 当前模式监视器为 cfx_smon。
@@
@@ 异常：step5 测试链不装载 cfx_smon，故 supv 下的**同步异常不可依赖**（显式
@@ 限制，见 `README.md`「已知限制」）。body 显式 `trap cfx_umon, immu18` 走
@@ cfx_umon 的 supv 行，本环境把它指到 `env_supv_fault`（在 hypv 运行），记
@@ cause 后以 `0xE1` fail-closed。
@@
@@ 收尾：body 跳到 `rb6`（`.envtail` 的 `env_finish`）⇒ 用 **cfx_hmon 的 supv 行**
@@ 回到 hypv 的 `env_hypv_return`，在那里还原权限准备（supv 侧 `cg3` 恒拒，
@@ `cg_reg_deleg` 只能在 hypv 还原）、还原固件的 hypv 向量，再输出签名并退出。
@@
@@ 权限（见 `cfx_perm.inc`）：在**降模式之前**（仍 hypv）按 `cfx_access` 打开目标
@@ cfx 的 **supv 行**四类来源掩码与 `cg_reg_deleg`；未声明的 arch cfx 一律
@@ **收窄**（未声明访问 ⇒ `CFXPERM`）。回读不符 ⇒ `0xE2` fail-closed。
@@
@@ 故障处理程序取指（`m20-testcases-044`）：body/故障处理程序住在 cfx_hmon
@@ SRAM 时（ptw 载体两者都在；其它载体至少有 env 的 fail-closed 处理程序），
@@ 同步异常进入 cfx_smon（或 body 显式 `trap cfx_umon` 的回落）后当前 cfx 变
@@ 2/0，对 cfx_hmon 的取指/常量读（以及读它的 cg4 现场）要按 cfx_hmon 的
@@ supv/hypv 行判权 ⇒ 降模式前按模式清源 cfx 位（`_start` 的
@@ `ENV_OPEN_SRC_ROW`）。另外 fail-closed 处理程序在 hypv（当前 cfx = 0）写
@@ cfx_smon SRAM 的签名区 ⇒ 同时清 cfx_smon hypv 行的源位 0（`ENV_SMON_HV_MASK`）。
@@ 载体不再各自预置这些掩码。
@@
@@ 与 body 的契约：`rb1` = 栈指针，`rb6` = 退出例程地址。

	.include "machine-vast.inc"
	.include "signature.inc"

	.ifndef	ENV_SIG_BUF
	.equ	ENV_SIG_BUF,   0x0bff00001000
	.endif
	.ifndef	ENV_SIG_SLOTS
	.equ	ENV_SIG_SLOTS, 8
	.endif
	.ifndef	ENV_STACK
	.equ	ENV_STACK,     0x0bff00010000
	.endif
	.ifndef	ENV_BODY_SRC
	.equ	ENV_BODY_SRC,  ENTRY + 0x1000
	.endif
	.ifndef	ENV_TAIL
	.equ	ENV_TAIL,      ENTRY + 0x2000
	.endif

	@@ 签名区与栈在 cfx_smon SRAM（§2.1 表 cfx2 行）。supv 下源 cfx 仍是
	@@ cfx_hmon(3)，cfx2 的 supv 行必须允许源 cfx3，否则权限准备会把它当
	@@ 「未声明」收窄 ⇒ body 写签名区得 CFXPERM。按声明项打开/还原（范围仅
	@@ smon 自身 SRAM，不改 cfx_perm.inc 的缺省口径）。
	.ifndef	ENV_CFX_ACCESS_2
	.equ	ENV_CFX_ACCESS_2, 1
	.endif

	@@ 权限准备 / 收窄的宏与失败处理（依赖上面的 ENV_SIG_* 与 `-I` 传的 env 目录）
	.include "cfx_perm.inc"

	@@ cfx_hmon 的同步来源掩码复位值（hmon 自身：bit63 也为 0）
	.equ	ENV_HMON_MASK_RESET, 0x7FFFFFFFFFFFFFF7
	@@ 放行哪些源 cfx 位（0 = 允许；位索引 = 源 cfx）：supv 行/回落 = cfx_umon(0)
	@@ + cfx_smon(2)。撤掉放行（改 0）⇒ 故障处理程序取指被拒（CFXPERM/死循环），
	@@ 注入验证用它；驱动不传此符号。
	.equ	ENV_HMON_SRC_OPEN, 0x5
	.equ	ENV_HMON_MASK, (ENV_HMON_MASK_RESET & ~ENV_HMON_SRC_OPEN)
	@@ cfx_smon 的 hypv 行（cg3）复位值（普通 cfx：bit63 也是 1）；清源
	@@ cfx_umon(0)：env_supv_fault 在 hypv 跑（当前 cfx = 0）时要能写本 cfx 的
	@@ 签名区（cfx_smon SRAM，0x0bff_…）并 dump，否则 0xE1 路径自身死循环。
	.equ	ENV_SMON_HV_MASK, (0xFFFFFFFFFFFFFFF7 & ~0x1)

	@@ 清 <name> 的 cg<row> rc1–rc3 源位（cfxmem/cfxreg/cfxexe，`contract-see §3`；
	@@ `CFXPERM` 的 info 语义见 `§6.1`）并逐类回读校验。只在 hypv 执行（降模式
	@@ 之前）；失败复用 cfx_perm.inc 的 0xE2 fail-closed（rd11 = cfxha、rd12 = row/rc）。
.macro	ENV_OPEN_SRC_RC name, ha, row, idx, rc
	cfx2rd	\name, cg\row, \rc, rd6
	cmp.uo	rd10, rd6, rd5
	br.z	{rd10}?, [rb0, __src_ok_\@]
	set.rd	rd11, \ha
	set.rd	rd12, ((\row << 8) | \idx)
	jump	[rb0, env_perm_fail]
__src_ok_\@:
.endm

.macro	ENV_OPEN_SRC_ROW name, ha, row, mask
	set.rd	rd5, \mask
	cfx2rc	\name, cg\row, rc1, rd5
	cfx2rc	\name, cg\row, rc2, rd5
	cfx2rc	\name, cg\row, rc3, rd5
	ENV_OPEN_SRC_RC \name, \ha, \row, 1, rc1
	ENV_OPEN_SRC_RC \name, \ha, \row, 2, rc2
	ENV_OPEN_SRC_RC \name, \ha, \row, 3, rc3
.endm

	.section .envcode,"ax",@progbits
	.globl	_start
_start:
	set.rb	rb1, ENV_STACK

	@@ 故障处理程序取指/读常量：按模式清 cfx_hmon 的源位（行 2 = 处理程序在
	@@ supv 跑；行 3 = env 的 fail-closed 处理程序在 hypv 跑、源 cfx = cfx_umon）
	ENV_OPEN_SRC_ROW cfx_hmon, 3, 2, ENV_HMON_MASK
	ENV_OPEN_SRC_ROW cfx_hmon, 3, 3, ENV_HMON_MASK
	@@ fail-closed 处理程序写签名区/dump：目标 = cfx_smon，行 3、源 cfx = 0
	ENV_OPEN_SRC_ROW cfx_smon, 2, 3, ENV_SMON_HV_MASK

	@@ 保存固件的 cfx_hmon.hypv 向量：降模式会临时改成 env_supv_entry
	cfx2rd	cfx_hmon, cg3, rc15, rd5
	set.rb	rb7, ENV_PERM_VEC_SLOT
	st.o	rd5, [rb7, 0]

	@@ 权限准备（在 .envperm；row = 2 = supv 行，deleg = 1：supv 访问 cg 要它）
	set.rb	rb3, smon_vectors
	set.rb	rb9, env_perm_prep
	jump	[rb9, rd0, 0]

smon_vectors:
	@@ supv 下显式 trap cfx_umon 的回落：cfx_umon 的 supv 行 -> env_supv_fault
	set.rb	rb2, env_supv_fault
	rb2rd	rd6, rb2, 1
	cfx2rc	cfx_umon, cg2, rc15, rd6
	set.rd	rd6, 3
	cfx2rc	cfx_umon, cg2, rc14, rd6

	@@ 正常收尾：cfx_hmon 的 supv 行 -> env_hypv_return（回到 hypv 还原）
	set.rb	rb2, env_hypv_return
	rb2rd	rd6, rb2, 1
	cfx2rc	cfx_hmon, cg2, rc15, rd6
	set.rd	rd6, 3
	cfx2rc	cfx_hmon, cg2, rc14, rd6

	@@ hypv -> supv：cfx_hmon 的 hypv 行 switch_run_mode = 2、向量 = env_supv_entry
	set.rb	rb2, env_supv_entry
	rb2rd	rd6, rb2, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd6
	set.rd	rd6, 2
	cfx2rc	cfx_hmon, cg3, rc14, rd6
	trap	cfx_hmon, 0
	swym	0

env_supv_entry:
	set.rb	rb1, ENV_STACK
	set.rb	rb6, ENV_TAIL
	set.rb	rb2, ENV_BODY_SRC
	jump	[rb2, rd0, 0]

	@@ supv 下显式 trap 的回落（在 hypv 运行）：记 cause 并以 0xE1 fail-closed
env_supv_fault:
	SIG_BEGIN ENV_SIG_BUF, ENV_SIG_SLOTS
	cfx2rd	cfx_hmon, cg4, rc2, rd5
	SIGUPD	rd5
	SIG_DUMP_CHARS ENV_SIG_BUF, ENV_SIG_SLOTS
	set.rd	rd9, 0xE1
	jump	[rb0, env_exit_code]

	@@ 正常收尾（由 supv 经 cfx_hmon 的 supv 行回到 hypv）：还原后输出并退出
env_hypv_return:
	@@ 还原固件的 cfx_hmon.hypv 向量
	set.rb	rb7, ENV_PERM_VEC_SLOT
	ld.o	rd6, [rb7, 0]
	cfx2rc	cfx_hmon, cg3, rc15, rd6

	@@ 还原权限准备（在 hypv 才能写回 cg3 deleg；回读校验）
	set.rb	rb3, env_smon_dump
	set.rb	rb9, env_perm_restore
	jump	[rb9, rd0, 0]

env_smon_dump:
	SIG_DUMP_CHARS ENV_SIG_BUF, ENV_SIG_SLOTS
	set.rd	rd9, 0x0

	.globl	env_exit_code
env_exit_code:
	set.rb	rb16, EXIT_BLOCK
	set.rd	rd8, 0x00020026
	st.o	rd8, [rb16, 0]
	st.o	rd9, [rb16, 8]
	set.rd	rd16, 0x18
	trap	cfx_umon, 0x3FF00
	swym	0

	.section .envperm,"ax",@progbits
	.globl	env_perm_prep
env_perm_prep:
	ENV_PERM_PREP 2, 1
	jump	[rb3, rd0, 0]

	.globl	env_perm_restore
env_perm_restore:
	ENV_PERM_RESTORE_PREP 2, 1
	jump	[rb3, rd0, 0]

	.section .envtail,"ax",@progbits
	@@ body 跳到 rb6 后先回 hypv 收尾（本模式不拷贝 .envtail）
	.globl	env_finish
env_finish:
	trap	cfx_hmon, 0
	swym	0
