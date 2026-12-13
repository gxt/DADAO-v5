@@ cfx_power_tiny.S — Kaiwu-Tiny cfx_power 启动 stub：按构建期常量把
@@ cfx_hmon_tiny flat 段装入 hmon SRAM 并移交，从而构建最初可用的执行环境
@@
@@ 规范：sdd/spec/Kaiwu（核内地址空间）/（BootROM 段拼接与构建期段常量）/
@@（Tiny 的 8 KiB BootROM 布局与 hmon 装载契约）/（主 SRAM 布局）。
@@ 位置：BootROM 镜像偏移 0（复位向量 0xffff_ffff_0000）；hmon 段紧随其后，
@@ 偏移与大小由 `build_tiny_bootrom.py` 以 HMON_OFF/HMON_SIZE 注入。
@@
@@ 顺序（「power 的装载与移交顺序」）：
@@   1. 读取构建期常量 HMON_OFF/HMON_SIZE（不解析任何表或镜像头）；
@@   2. 放核握手（VERSION/MAILBOX，「主 SRAM 布局」）：宿主 loader 先写 payload，再写
@@      `VERSION = 1`，最后提交 `MAILBOX`（低半 `0x0000ADAD` → 高半
@@      `0xDADA0000`）；power 只在 `VERSION == 1` 且 8 B `MAILBOX ==
@@      0xDADA_0000_0000_ADAD` 时才继续。任一不满足 ⇒ 原地轮询（无限等待：
@@      不设超时、不写 park、不复制、不进入 hmon/应用）；
@@   3. 逐 8 字节把 hmon 段（表项 size = 代码长度）复制到 hmon SRAM 起始；
@@      数据区（0x0C00–0x0CFF）与栈不在镜像段内，保持 SRAM 初值 0；
@@   4. 写 hmon 数据页 +0x18 的默认返回地址（= 本 trap 的下一条指令）；
@@   5. （Tiny 无 cache ⇒ 该批写入对同一 hart 的后续取指自然可见）
@@   6. （Tiny 的 switch_run_mode 写入被忽略、保存值保持 3；异常向量初值
@@      已等于 hmon SRAM 起始（sdd/spec/Kaiwu「同步异常进入 hmon」）⇒ 两者都不写）
@@   7. trap cfx_hmon, <boot_magic> 按 CFXTRAP 移交 hmon；
@@   8. hmon 按本 stub 写入的默认返回地址 escape 回本 stub；
@@   9. 跳固定应用入口 0xffff_ff00_2000（= ENTRY，第 9 步），不返回。
@@
@@ 寄存器约定：rb0 = 当前 IP（只读）；rd0 = 0。本 stub 不建栈、不做宿主调用。
@@ 只使用整数子集（ld.o/st.o/set.zw/set.rd/or.w/and.o/shr.uo/
@@ add.o/sub.o/cmp.uo/add.si/jump）+ br.*/cfx2rc/trap，以及 rb2rd（读当前 IP）。

	.include "tests/shared/asm/machine-tiny.inc"
	.include "tests/shared/asm/power_rearm.inc"

	.text
	@@ 与 `cfx_hmon_tiny.S` 的 HMON_SLOT_REARM 及构建器常量同值（hmon 数据页 +0x78）
	.equ	HMON_DATA_REARM, 0x78

@@ 构建期 hmon 段常量（sdd/spec/Kaiwu「BootROM 镜像的段拼接与构建期段常量」）：
@@ builder 以 --defsym 注入计算值；默认值让独立 assemble/link 仍可构建。
	.ifndef	HMON_OFF
	.equ	HMON_OFF, 0
	.endif
	.ifndef	HMON_SIZE
	.equ	HMON_SIZE, 0
	.endif
	.ifndef	HMON_TARGET
	.equ	HMON_TARGET, HMON_BASE
	.endif

	.globl	_start

_start:
	@@ ---- 多放核入口判别（sdd/spec/Kaiwu「停机」「主 SRAM 布局与放核握手」）----
	@@ runtime 完成一例后以 `rb3 = POWER_REARM_MAGIC` 跳到复位向量；硬件复位
	@@ 的 rb3 = 0。rd31 = 0/1 记录「本次是首次放核 / 一例返回后的再次放核」，
	@@ 供 power_wait 决定是否需要先观察 MAILBOX 撤销边沿。
	set.zw	rd31, wp0, 0x0000		@@ 默认：首次放核
	set.rb	rb2, POWER_REARM_MAGIC
	cmp.uo	rd9, rb3, rb2
	br.nz	{rd9}?, [rb0, power_start]	@@ 不是 rearm 魔数 ⇒ 保留 0
	@@ ---- rearm 恢复复位态（RF/RD/RB/RA + cfx 控制/权限）----------
	@@ 再次放核在架构上是**新的用户进程**：硬件复位初始化的可写状态必须由
	@@ 固件写回复位值（本 stub 是放核前唯一必执行的代码）。范围：RD/RB/RF 全零
	@@ （rf0 写 0 = RNE/无异常，只读 NaN 位由硬件固定）、ra0 的 RACNT/MRPTR 归零、
	@@ cfx_power 自身的 cg3/cg5 控制/权限/向量/异步掩码回复位值。SRAM/BootROM
	@@ 内容与宿主维护的 MAILBOX/EXIT_BLOCK/tohost/fromhost 不在此列
	@@ （sdd/spec/Kaiwu「停机」）；cg7 只读计数器无法写回，测试按入口基线取值。
	@@ hmon 的寄存器只能由 hmon 自己（自 cfx 访问）复位 ⇒ 本段在 hmon 数据页
	@@ +0x78 置请求字，hmon 入口钩子执行同样的复位。

	@@ RD 组全零；rd0 恒 0 且只读，跳过
	set.zw	rd1, wp0, 0
	set.zw	rd2, wp0, 0
	set.zw	rd3, wp0, 0
	set.zw	rd4, wp0, 0
	set.zw	rd5, wp0, 0
	set.zw	rd6, wp0, 0
	set.zw	rd7, wp0, 0
	set.zw	rd8, wp0, 0
	set.zw	rd9, wp0, 0
	set.zw	rd10, wp0, 0
	set.zw	rd11, wp0, 0
	set.zw	rd12, wp0, 0
	set.zw	rd13, wp0, 0
	set.zw	rd14, wp0, 0
	set.zw	rd15, wp0, 0
	set.zw	rd16, wp0, 0
	set.zw	rd17, wp0, 0
	set.zw	rd18, wp0, 0
	set.zw	rd19, wp0, 0
	set.zw	rd20, wp0, 0
	set.zw	rd21, wp0, 0
	set.zw	rd22, wp0, 0
	set.zw	rd23, wp0, 0
	set.zw	rd24, wp0, 0
	set.zw	rd25, wp0, 0
	set.zw	rd26, wp0, 0
	set.zw	rd27, wp0, 0
	set.zw	rd28, wp0, 0
	set.zw	rd29, wp0, 0
	set.zw	rd30, wp0, 0
	set.zw	rd31, wp0, 0
	set.zw	rd32, wp0, 0
	set.zw	rd33, wp0, 0
	set.zw	rd34, wp0, 0
	set.zw	rd35, wp0, 0
	set.zw	rd36, wp0, 0
	set.zw	rd37, wp0, 0
	set.zw	rd38, wp0, 0
	set.zw	rd39, wp0, 0
	set.zw	rd40, wp0, 0
	set.zw	rd41, wp0, 0
	set.zw	rd42, wp0, 0
	set.zw	rd43, wp0, 0
	set.zw	rd44, wp0, 0
	set.zw	rd45, wp0, 0
	set.zw	rd46, wp0, 0
	set.zw	rd47, wp0, 0
	set.zw	rd48, wp0, 0
	set.zw	rd49, wp0, 0
	set.zw	rd50, wp0, 0
	set.zw	rd51, wp0, 0
	set.zw	rd52, wp0, 0
	set.zw	rd53, wp0, 0
	set.zw	rd54, wp0, 0
	set.zw	rd55, wp0, 0
	set.zw	rd56, wp0, 0
	set.zw	rd57, wp0, 0
	set.zw	rd58, wp0, 0
	set.zw	rd59, wp0, 0
	set.zw	rd60, wp0, 0
	set.zw	rd61, wp0, 0
	set.zw	rd62, wp0, 0
	set.zw	rd63, wp0, 0

	@@ RB 组全零；rb0 读出即 IP，只读，跳过
	set.zw	rb1, wp0, 0
	set.zw	rb2, wp0, 0
	set.zw	rb3, wp0, 0
	set.zw	rb4, wp0, 0
	set.zw	rb5, wp0, 0
	set.zw	rb6, wp0, 0
	set.zw	rb7, wp0, 0
	set.zw	rb8, wp0, 0
	set.zw	rb9, wp0, 0
	set.zw	rb10, wp0, 0
	set.zw	rb11, wp0, 0
	set.zw	rb12, wp0, 0
	set.zw	rb13, wp0, 0
	set.zw	rb14, wp0, 0
	set.zw	rb15, wp0, 0
	set.zw	rb16, wp0, 0
	set.zw	rb17, wp0, 0
	set.zw	rb18, wp0, 0
	set.zw	rb19, wp0, 0
	set.zw	rb20, wp0, 0
	set.zw	rb21, wp0, 0
	set.zw	rb22, wp0, 0
	set.zw	rb23, wp0, 0
	set.zw	rb24, wp0, 0
	set.zw	rb25, wp0, 0
	set.zw	rb26, wp0, 0
	set.zw	rb27, wp0, 0
	set.zw	rb28, wp0, 0
	set.zw	rb29, wp0, 0
	set.zw	rb30, wp0, 0
	set.zw	rb31, wp0, 0
	set.zw	rb32, wp0, 0
	set.zw	rb33, wp0, 0
	set.zw	rb34, wp0, 0
	set.zw	rb35, wp0, 0
	set.zw	rb36, wp0, 0
	set.zw	rb37, wp0, 0
	set.zw	rb38, wp0, 0
	set.zw	rb39, wp0, 0
	set.zw	rb40, wp0, 0
	set.zw	rb41, wp0, 0
	set.zw	rb42, wp0, 0
	set.zw	rb43, wp0, 0
	set.zw	rb44, wp0, 0
	set.zw	rb45, wp0, 0
	set.zw	rb46, wp0, 0
	set.zw	rb47, wp0, 0
	set.zw	rb48, wp0, 0
	set.zw	rb49, wp0, 0
	set.zw	rb50, wp0, 0
	set.zw	rb51, wp0, 0
	set.zw	rb52, wp0, 0
	set.zw	rb53, wp0, 0
	set.zw	rb54, wp0, 0
	set.zw	rb55, wp0, 0
	set.zw	rb56, wp0, 0
	set.zw	rb57, wp0, 0
	set.zw	rb58, wp0, 0
	set.zw	rb59, wp0, 0
	set.zw	rb60, wp0, 0
	set.zw	rb61, wp0, 0
	set.zw	rb62, wp0, 0
	set.zw	rb63, wp0, 0

	@@ RF 组：rf0 的写只落舍入模式/异常状态（写 0 = 复位值 RNE/无异常），
	@@ 其余槽整 64 位清零（rd2rf rf, rd0）
	set.fo	rf0, 0
	set.fo	rf1, 0
	set.fo	rf2, 0
	set.fo	rf3, 0
	set.fo	rf4, 0
	set.fo	rf5, 0
	set.fo	rf6, 0
	set.fo	rf7, 0
	set.fo	rf8, 0
	set.fo	rf9, 0
	set.fo	rf10, 0
	set.fo	rf11, 0
	set.fo	rf12, 0
	set.fo	rf13, 0
	set.fo	rf14, 0
	set.fo	rf15, 0
	set.fo	rf16, 0
	set.fo	rf17, 0
	set.fo	rf18, 0
	set.fo	rf19, 0
	set.fo	rf20, 0
	set.fo	rf21, 0
	set.fo	rf22, 0
	set.fo	rf23, 0
	set.fo	rf24, 0
	set.fo	rf25, 0
	set.fo	rf26, 0
	set.fo	rf27, 0
	set.fo	rf28, 0
	set.fo	rf29, 0
	set.fo	rf30, 0
	set.fo	rf31, 0
	set.fo	rf32, 0
	set.fo	rf33, 0
	set.fo	rf34, 0
	set.fo	rf35, 0
	set.fo	rf36, 0
	set.fo	rf37, 0
	set.fo	rf38, 0
	set.fo	rf39, 0
	set.fo	rf40, 0
	set.fo	rf41, 0
	set.fo	rf42, 0
	set.fo	rf43, 0
	set.fo	rf44, 0
	set.fo	rf45, 0
	set.fo	rf46, 0
	set.fo	rf47, 0
	set.fo	rf48, 0
	set.fo	rf49, 0
	set.fo	rf50, 0
	set.fo	rf51, 0
	set.fo	rf52, 0
	set.fo	rf53, 0
	set.fo	rf54, 0
	set.fo	rf55, 0
	set.fo	rf56, 0
	set.fo	rf57, 0
	set.fo	rf58, 0
	set.fo	rf59, 0
	set.fo	rf60, 0
	set.fo	rf61, 0
	set.fo	rf62, 0
	set.fo	rf63, 0

	@@ ra0：RACNT = 0、MRPTR = 0（回归一个进程开始时的返回地址栈状态）
	rd2ra	{ra0}, {rd0}

	@@ cfx_power 自身：cg3 rc0-3 同步来源 mask = 0xFFFF_FFFF_FFFF_FFF7（复位值，
	@@ 自身位忽略）；rc12 deleg 全 1；rc14 switch = 3(hypv)；rc15 向量 = BootROM
	@@ 起始；cg5 出口意图回 0/0/全1/0（Tiny 的 cfx_power 不实现 cg15 rc2：
	@@ 那是 cfx0-cfx3 monitor 行，写它 ⇒ CFXREG，硬件复位也无该状态可复位）
	set.rd	rd63, 0xFFFFFFFFFFFFFFF7
	cfx2rc	cfx_power, cg3, rc0, rd63
	cfx2rc	cfx_power, cg3, rc1, rd63
	cfx2rc	cfx_power, cg3, rc2, rd63
	cfx2rc	cfx_power, cg3, rc3, rd63
	set.rd	rd63, -1
	cfx2rc	cfx_power, cg3, rc12, rd63
	set.zw	rd63, wp0, 0x0003
	cfx2rc	cfx_power, cg3, rc14, rd63
	set.rd	rd63, BOOTROM_BASE
	cfx2rc	cfx_power, cg3, rc15, rd63
	set.zw	rd63, wp0, 0x0000
	cfx2rc	cfx_power, cg5, rc0, rd63
	cfx2rc	cfx_power, cg5, rc1, rd63
	set.rd	rd63, -1
	cfx2rc	cfx_power, cg5, rc2, rd63
	set.zw	rd63, wp0, 0x0000
	cfx2rc	cfx_power, cg5, rc3, rd63


	@@ rd31 在 RD 组清零之后置位（clear 循环会写 rd31=0）
	set.zw	rd31, wp0, 0x0001		@@ 一例返回后的再次放核（power_wait 用）

power_start:
	@@ 构建期 hmon 段常量（sdd/spec/Kaiwu「BootROM 镜像的段拼接与构建期段常量」）：
	@@ builder 注入 HMON_OFF/HMON_SIZE；运行期不解析任何表或镜像头。
	set.zw	rd20, wp0, 0x0001		@@ 1（VERSION 判据）
	set.rb rb6, BOOTROM_BASE + HMON_OFF	@@ src = hmon flat segment
	set.rd rd3, HMON_SIZE			@@ length（8 字节对齐，构建器保证）

	@@ ---- 放核握手（sdd/spec/Kaiwu「主 SRAM 布局与放核握手」）：VERSION == 1
	@@ 且 MAILBOX == magic 才放核。
	@@ 写序由宿主 loader 保证（payload → VERSION=1 → MAILBOX 低半 → 高半）；
	@@ power 只比较两个完整 8 B 值，且在复制/进入 hmon/跳应用之前完成检查。
	@@ 未满足 ⇒ 原地轮询，无限等待：不设超时、不写 park 标记、不放核。
	@@
	@@ 多放核（sdd/spec/Kaiwu「停机」「主 SRAM 布局与放核握手」）：同一会话可多次放核。
	@@ 一例结束、runtime 返回本循环时，MAILBOX 仍是上一例的 magic；power 必须
	@@ **先观察到撤销边沿**（MAILBOX 非 magic，宿主清为全零）才接受下一次提交，
	@@ 否则会凭遗留 magic 立即重放同一例。
	@@ 首次放核（rd31==0；仿真 loader 可能在 CPU 启动前已预写 VERSION+MAILBOX）
	@@ 不要求撤销边沿，直接进待放核段；返回后的再次放核（rd31==1）先过撤销段。
	set.rb rb4, RAM_BASE			@@ 主 SRAM 基址（8 KiB 内可寻址）
	set.rd rd25, 0xdada00000000adad		@@ MAILBOX magic（大端 8 B）
	.globl	power_wait			@@ 证据/模型定位放核轮询入口
power_wait:
	cmp.uo	rd9, rd31, rd0			@@ rd31 == 0（首次放核）？
	br.z	{rd9}?, [rb0, power_arm]	@@ 是 ⇒ 不要求撤销边沿
power_disarm:
	ld.o	rd6, [rb4, 0x0100]		@@ MAILBOX（8 B）
	cmp.uo	rd9, rd6, rd25			@@ == 上一例的 magic？
	br.z	{rd9}?, [rb0, power_disarm]	@@ 是 ⇒ 等宿主撤销（非 magic）
	.globl	power_arm			@@ 证据/模型定位待放核循环
power_arm:
	ld.o	rd6, [rb4, 0x0000]		@@ VERSION（8 B）
	cmp.uo	rd9, rd6, rd20			@@ == 1？
	br.nz	{rd9}?, [rb0, power_arm]
	ld.o	rd6, [rb4, 0x0100]		@@ MAILBOX（8 B）
	cmp.uo	rd9, rd6, rd25			@@ == magic？
	br.nz	{rd9}?, [rb0, power_arm]

	@@ ---- 逐 8 字节复制 hmon 段：dst = hmon 段链接基址（sdd/spec/Kaiwu「Tiny 的
	@@ BootROM 布局与 hmon 装载契约」第 3 步）
	set.rb rb7, HMON_TARGET			@@ dst = hmon SRAM 入口
	shr.uo	rd5, rd3, 3			@@ 8 字节字数
power_copy:
	ld.o	rd6, [rb6, 0]
	st.o	rd6, [rb7, 0]
	add.si	rb6, 8
	add.si	rb7, 8
	add.si	rd5, -1
	br.nz	{rd5}?, [rb0, power_copy]

	@@ ---- hmon 默认返回地址：hmon 数据页 +0x18 = 本 trap 的下一条指令。
	@@ 数据页在 hmon SRAM 偏移 0x0C00（sdd/spec/Kaiwu「Tiny 的 BootROM 布局与 hmon
	@@ 装载契约」），超出 rb0 相对的单条 ld/st 立即数范围（`imms12`，
	@@ SimRISC-01「取数存数」）⇒ 用 set.rb 取数据页基址。
	@@ 先把两个 scratch 寄存器设成已知值：hmon 必须把它们保存在数据页、退出前
	@@ 恢复（cfx_hmon_tiny.S）；这些值同时是移交后自检的基准。
	set.rd	rd63, 0x0a0b000000000011	@@ hmon 必须保存/恢复的 rd63
	set.rb	rb63, 0x0000000000000b0b	@@ hmon 的第二个基址寄存器（原值）
	set.rb rb7, HMON_BASE + 0x0c00		@@ hmon 数据页基址

	@@ 再次放核时在 hmon 数据页 +0x78 置请求字，hmon 入口钩子据此把 hmon
	@@ 自己的 cfx 控制/权限/向量寄存器写回复位值（hmon 的寄存器只能由 hmon
	@@ 本身经「自 cfx 访问绕过 cfx 轴」写；power 在上一例置位 cfxreg/cfxtrap
	@@ 掩码后会被拒）。首次放核不置（硬件复位即复位值）。
	br.z	{rd31}?, [rb0, power_no_rearm_req]
	set.zw	rd12, wp0, 0x0001
	st.o	rd12, [rb7, HMON_DATA_REARM]
power_no_rearm_req:
	@@ rb2rd 读当前 IP（= 本指令地址 X）；布局 rb2rd(X)/add.si(X+4)/
	@@ st.o(X+8)/trap(X+12) ⇒ trap + 4 = X + 16。
	rb2rd	rd4, rb0, 1
	add.si	rd4, 16
	st.o	rd4, [rb7, 0x18]


	@@ ---- power -> hmon 移交（CFXTRAP）
	@@ 构建器按 --boot-magic 改写下面这条指令的 immu18。
	.globl	boot_magic_trap
boot_magic_trap:
	trap	cfx_hmon, 0x30001

	@@ ---- hmon escape 回到这里：先自检两个 scratch 寄存器已复原（否则 park），
	@@ 再跳固定应用入口（sdd/spec/Kaiwu「Tiny 的 BootROM 布局与 hmon 装载契约」第 9 步）
	set.rd	rd13, 0x0a0b000000000011
	cmp.uo	rd9, rd63, rd13
	br.nz	{rd9}?, [rb0, power_park]
	set.rb	rb13, 0x0000000000000b0b
	cmp.uo	rd9, rb63, rb13
	br.nz	{rd9}?, [rb0, power_park]
	set.zw	rd12, wp0, 0x0000		@@ 还原入口零态（首放核 rd12 同为 0）
	set.rb rb2, ENTRY
	jump	[rb2, rd0, 0]

power_park:
	@@ 失败语义（sdd/spec/Kaiwu「BootROM 镜像的段拼接与构建期段常量」）：停在
	@@ BootROM 的 park 循环
	jump	[rb0, rd0, 0]
