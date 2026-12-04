@@ semihost_tohost.inc — Kaiwu-Tiny 板上 semihosting 客户端（方案 A，M19）
@@
@@ 规范：spec/Kaiwu §6.4（tohost/fromhost 结果通道与参数块协议）、
@@       .tao/contracts/contract-semihosting.md §2/§3/§4（调用约定与服务表）。
@@
@@ 为什么需要它：仿真平台（QEMU/gem5/chipyard DPI）在译码阶段短路 semihosting
@@ `trap`（immu18[17:8] == 0x3FF），根本不会进入 cfx 向量；板上没有该 DPI 通路，
@@ 故板上运行时改为直接写 `tohost`（方案 A，用户 2026-12-03 裁定）。
@@
@@ 两条路并存、按**编译期开关**选择：定义 `DADAO_SEMIHOST_TOHOST=1` 时本文件
@@ 产出 tohost 客户端（`__semi_tohost`）并由调用点改走它；未定义时本文件
@@ **不产码**，调用点保持原 trap 路径 ⇒ 仿真默认镜像逐字节不变。
@@ 调用方须先 `.include "tests/shared/asm/machine-tiny.inc"`（`RAM_BASE`/`RAM_SIZE`）。
@@
@@ 调用约定（与 trap 路径同一 ABI，contract-semihosting §2）：
@@   * 输入：`rd16` = 服务号、`rb16` = 参数（块指针；SYS_WRITEC/SYS_WRITE0 为字符/
@@     字符串指针；无参数服务为 0）；
@@   * 输出：`rd8` = 服务返回值；非法指针不发起请求，直接返回 -1；
@@   * **除 `rd8` 外，调用前后 `rd0:rd63`/`rb0:rb63` 全等**（含 `rb1` = SP）：
@@     客户端正文只用 `rd4`/`rd5`/`rd6` + `rb4`/`rb5`/`rb6`（工作寄存器）与
@@     `rb7`（返回点）；调用点桩保存/恢复这 7 个寄存器（`rd8` 是返回值，不保存）。
@@     这是与仿真 `trap` 路径的**严格等价**要求（trap 不碰任何寄存器）：板上
@@     semihosting 是库函数，不得让调用方看到寄存器差（`m19-fpga-009` 暴露）。
@@
@@ **进入方式不依赖 RAS，且调用点必须保持 1 条指令**（`ISS-549` + `m19-testcases-016`）：
@@   * 板上 `call` 会在 RASOF 故障链把 RegRAS 打满（`RACNT == 63`、`MRPTR == 0`）后
@@     再触发一次 RASOF ⇒ 客户端永远进不去；
@@   * 同时，`tests/inst` 的 IP 派生用例（`aip.si`/`rb2rb rb0`）要求**板级镜像与
@@     仿真镜像的调用方 `.text` 逐字节同布局**；`trap` 只有 1 条指令，任何多指令
@@     入口都会把后续代码整体后移（实测：010 的 4 条入口 = 每处 +12 B，
@@     `st.o_rrii_rb` 第 118 字节偏差 0xA8 = 14 × 12 B）。故调用点只产 **1 条
@@     `jump`**（4 B，与 `trap` 同宽），保存/恢复桩全部下沉到本文件的
@@     `.text.semihost_tohost` 段 —— 该段在 `*(.text)` **之后**，不移动调用方代码。
@@   * 每处调用点的桩：先把调用方 `rb7` 存进本桩相邻的 8 B 槽（PC 相对
@@     `[rb0, slot]`，同段标签差由汇编器折成常量偏移），用 `rb7` 暂作暂存区基址
@@     逐寄存器 `st.o` 保存 `rd4/rd5/rd6/rb4/rb5/rb6`；再 `set.rb rb7, <桩返回点>`
@@     并 `jump __semi_tohost`；返回时反向 `ld.o` 恢复 6 个寄存器 + `rb7`，
@@     最后 `jump [rb0, <调用点下一句>]`（PC 相对，不需要寄存器持目标）。
@@   * 客户端以 `jump [rb7, rd0, 0]` 返回桩返回点。
@@
@@ **保存区**：本段内紧跟正文的 64 B 私有区 `.Lsemi_scratch`（8 B 对齐；
@@ 7 × 8 B 使用 + 8 B 余量）。**不使用调用方 SP**：`tests/inst` 镜像不复位
@@ `rb1`（复位值 0；无任何用例设它，`crt0_tiny_picolibc.S` 头注释明确
@@ 「nothing sets rb1」），若按 `[SP, ...]` 存取会写到地址 0 ⇒ CFXMEM；
@@ 本实现的桩全程不读写 `rb1` ⇒ **SP 前后不变**、也不依赖调用者。
@@ 保存区不落在调用方任何数据、签名区或 `.testdata` 上（在校内 `.text` 段内）。
@@ **不支持重入**：保存区单份；handler 里再调 semihosting 会覆盖外层保存帧。
@@ 当前 guest 单请求在途、无嵌套调用。
@@ 为什么不「先清 / 恢复 RAS 再 `call`」：`RACNT` 是**只读状态**（没有指令能写回），
@@ `ra0` 只能设 `MRPTR`；想清空满栈只能逐次 `ret`，而那会弹掉用例自己的返回链、
@@ 且无法证明「清完再 call 不再 RASOF」。直接跳转完全不碰 `ra0`/`ra63` 与栈内容，
@@ 既不依赖也不破坏用例的 RAS 现场 ⇒ 更安全。
@@ `trap` 路径（仿真默认）不经过本文件，逐字节不变。
@@ tohost 命令字（§6.4，大端 64 位）：
@@   device[63:56] = 0xFF、cmd[55:48] = 0、payload[47:0] = 参数块绝对地址
@@   （Tiny 主 SRAM `MAIN_SRAM_BASE + 0x0140`）。
@@ 参数块（`+0x0140`–`+0x017F`，8 × 64 位）：word0 = 服务号，word1–7 = 参数。
@@ 请求/完成：填块 → 写 tohost → 轮询 fromhost != 0 → 读 word0 作返回值 →
@@ 清 fromhost（单请求在途，下一请求前必须归零）。
@@
@@ 客户端侧 SRAM 白名单（§6.2.1 TSI 白名单的 guest 侧对应物）：
@@   * 字符串指针（`SYS_WRITEC`/`SYS_WRITE0`）必须落在
@@     `[MAIN_SRAM_BASE, MAIN_SRAM_BASE + 0x40000)`；
@@   * 块指针必须 8 B 对齐且块尾 `ptr + 56` 不越过 SRAM 上界；
@@   * 违反 ⇒ 不写 tohost、返回 -1（不得把越界地址交给宿主）。

.ifdef DADAO_SEMIHOST_TOHOST

	.include "tests/shared/asm/power_rearm.inc"

	.equ SEMI_TOHOST_OFF,    0x110
	.equ SEMI_FROMHOST_OFF,  0x118
	.equ SEMI_PARAM_OFF,     0x140
	.equ SEMI_SRAM_END,      RAM_BASE + RAM_SIZE

@@ 调用点只产 1 条 `jump`（与 `trap` 同宽，保持调用方 `.text` 布局与仿真镜像一致）；
@@ 保存/恢复与返回点都在本段内的每调用点桩里完成，**逐寄存器 st.o/ld.o**：
@@   * 暂存区 = 本段内紧跟正文的 64 B 私有区 `.Lsemi_scratch`（8 B 对齐），
@@     不依赖 SP、不依赖调用者；桩用 `rb7` 暂作基址逐寄存器存取；
@@     保存集 = 客户端全部工作寄存器（rd4/rd5/rd6 + rb4/rb5/rb6 + 返回点 rb7）；
@@   * 返回点放 **rb7**（在保存集内）：调用方 rb7 先存进本桩相邻的 8 B 槽
@@     （PC 相对 `[rb0, slot]`，同段标签差由汇编器折成常量偏移），最后恢复；
@@   * 不使用 `stm.o`/`ldm.o`：其偏移字段是 **rd 寄存器**（`[rbHB, rdHC]`），
@@     不能带立即数；`[rb0, sym - .]` 直接写被汇编器拒绝（no relocation form）。
@@     实测若改用 `.set K, sym - .` 折成绝对偏移，桩距暂存区超过 imms12
@@     （最大用例 70 个桩 ≈ 8 KiB）⇒ 汇编报越界；故用「基址寄存器 + 0..56
@@     小立即数」的等价写法（基址仍是符号 `set.rb`，非硬编码绝对地址）。
@@ 限制：暂存区单份 ⇒ 客户端**不支持重入**（handler 里再调 semihosting 会覆盖
@@ 外层保存帧）；当前 guest 单请求在途，无嵌套调用。
@@ 保存/恢复用 `.set K, <符号> - .` 折成的**绝对偏移**（`.set` 不占空间，
@@ `.` = 下一条指令地址；同段标签差由汇编器折成常量，实测 3 条连续 store 得
@@ 16/12/8）；每条指令前各自 `.set` 一次。偏移超出 `st.o/ld.o` 的 imms12
@@ （-2048..+2047）时汇编器直接报 "out of range"，不做任何兜底。
@@ 调用点只产 1 条 `jump`（与 `trap` 同宽，保持调用方 `.text` 布局与仿真镜像一致）。
.macro SEMI_TOHOST
	jump	[rb0, .Lsemi_stub_\@]
	.pushsection .text.semihost_tohost, "ax"
.Lsemi_stub_\@:
	.set	K, .Lsemi_scratch +  0 - .
	st.o	rd4, [rb0, K]
	.set	K, .Lsemi_scratch +  8 - .
	st.o	rd5, [rb0, K]
	.set	K, .Lsemi_scratch + 16 - .
	st.o	rd6, [rb0, K]
	.set	K, .Lsemi_scratch + 24 - .
	st.o	rb4, [rb0, K]
	.set	K, .Lsemi_scratch + 32 - .
	st.o	rb5, [rb0, K]
	.set	K, .Lsemi_scratch + 40 - .
	st.o	rb6, [rb0, K]
	.set	K, .Lsemi_slot_\@ - .
	st.o	rb7, [rb0, K]
	set.rb	rb7, .Lsemi_done_\@
	jump	[rb0, __semi_tohost]
.Lsemi_done_\@:
	.set	K, .Lsemi_scratch +  0 - .
	ld.o	rd4, [rb0, K]
	.set	K, .Lsemi_scratch +  8 - .
	ld.o	rd5, [rb0, K]
	.set	K, .Lsemi_scratch + 16 - .
	ld.o	rd6, [rb0, K]
	.set	K, .Lsemi_scratch + 24 - .
	ld.o	rb4, [rb0, K]
	.set	K, .Lsemi_scratch + 32 - .
	ld.o	rb5, [rb0, K]
	.set	K, .Lsemi_scratch + 40 - .
	ld.o	rb6, [rb0, K]
	.set	K, .Lsemi_slot_\@ - .
	ld.o	rb7, [rb0, K]
	jump	[rb0, .Lsemi_ret_\@]
	.p2align 3
.Lsemi_slot_\@:
	.space	8, 0
	.popsection
.Lsemi_ret_\@:
.endm

@@ 终端出口专用（`__EXIT`/`__pad_fail`/crt0 收尾）：所有调用点的后继都是同一句
@@ `swym 0`，故共用一个出口桩（省掉每检查点一份桩，避免 70+ 桩把 `.text`
@@ 顶过 0x4000 窗口）。语义与 `SEMI_TOHOST` 相同：保存/恢复 7 个寄存器后停机。
.macro SEMI_TOHOST_EXIT
	jump	[rb0, __semi_exit]
.endm

	.section .text.semihost_tohost, "ax"
	.globl	__semi_tohost
	.type	__semi_tohost, @function

@@ 工作寄存器只有 rd4:rd7 / rb4:rb7（rd8 = 返回值）；`rb7` = 返回点（只读，不写）。
@@ 输入 `rd16`（服务号）/`rb16`（参数）只读，入口搬到 `rd6`/`rb5` 后使用。
__semi_tohost:
	rd2rd	{rd6:rd6}, {rd16:rd16}
	rb2rb	{rb5:rb5}, {rb16:rb16}

	@@ rb4 = 主 SRAM 基址；参数块固定在其 +0x140。
	set.rb	rb4, RAM_BASE

	@@ 先清参数块 word1–word7，再写 word0 = 服务号（word0 最后写，
	@@ 保证宿主看不到「半个请求」；tohost 尚未非 0，宿主不会读）。
	st.o	rd0, [rb4, SEMI_PARAM_OFF + 0x08]
	st.o	rd0, [rb4, SEMI_PARAM_OFF + 0x10]
	st.o	rd0, [rb4, SEMI_PARAM_OFF + 0x18]
	st.o	rd0, [rb4, SEMI_PARAM_OFF + 0x20]
	st.o	rd0, [rb4, SEMI_PARAM_OFF + 0x28]
	st.o	rd0, [rb4, SEMI_PARAM_OFF + 0x30]
	st.o	rd0, [rb4, SEMI_PARAM_OFF + 0x38]
	st.o	rd6, [rb4, SEMI_PARAM_OFF]

	@@ SYS_WRITEC(0x03) / SYS_WRITE0(0x04)：参数是字符/字符串指针，
	@@ 直接放 word1（不经块拷贝）；仅做 SRAM 范围检查（不要求 8 B 对齐）。
	set.zw	rd5, wp0, 0x0003
	cmp.uo	rd4, rd6, rd5
	br.z	{rd4}?, [rb0, __semi_direct]
	set.zw	rd5, wp0, 0x0004
	cmp.uo	rd4, rd6, rd5
	br.z	{rd4}?, [rb0, __semi_direct]

.ifdef DADAO_SEMIHOST_OUTPUT_BLOCK
	@@ 输出块服务（contract §3）：SYS_HEAPINFO(0x16) / SYS_ELAPSED(0x30)
	@@ 的 ABI 参数是**调用方输出块地址**，不是块内容；把 rb5 原值放 word1，
	@@ 由宿主按地址写回结果。与块服务同一白名单：8 B 对齐、ptr + 块大小
	@@ （HEAPINFO 32 B / ELAPSED 8 B）不越过 SRAM 上界；不合法 ⇒ `__semi_bad`
	@@ （返回 -1、不发请求），与同文件其它非法参数一致。
	@@ 只在应用构建（定义 DADAO_SEMIHOST_OUTPUT_BLOCK=1）时汇编，
	@@ tests/inst 板级镜像逐字节不变。
	set.zw	rd5, wp0, 0x0016
	cmp.uo	rd4, rd6, rd5
	br.z	{rd4}?, [rb0, __semi_out32]
	set.zw	rd5, wp0, 0x0030
	cmp.uo	rd4, rd6, rd5
	br.z	{rd4}?, [rb0, __semi_out8]
.endif

	@@ 其余服务：rb5 == 0 ⇒ 无参数（ABI 规定无参数服务的参数寄存器为 0）。
	rb2rd	{rd5:rd5}, {rb5:rb5}
	cmp.uo	rd4, rd5, rd0
	br.z	{rd4}?, [rb0, __semi_send]

	@@ 块指针白名单：8 B 对齐、块尾 ptr+56 不越过 SRAM 上界。
	set.zw	rd4, wp0, 0x0007
	and.o	rd4, rd5, rd4
	br.nz	{rd4}?, [rb0, __semi_bad]
	cmp.uo	rd4, rb5, rb4
	br.n	{rd4}?, [rb0, __semi_bad]
	set.rb	rb6, SEMI_SRAM_END - 56
	cmp.uo	rd4, rb5, rb6
	br.p	{rd4}?, [rb0, __semi_bad]

	@@ 块参数 word[0..6] → 参数块 word[1..7]（服务号已在 word0）。
	ld.o	rd5, [rb5, 0x00]
	st.o	rd5, [rb4, SEMI_PARAM_OFF + 0x08]
	ld.o	rd5, [rb5, 0x08]
	st.o	rd5, [rb4, SEMI_PARAM_OFF + 0x10]
	ld.o	rd5, [rb5, 0x10]
	st.o	rd5, [rb4, SEMI_PARAM_OFF + 0x18]
	ld.o	rd5, [rb5, 0x18]
	st.o	rd5, [rb4, SEMI_PARAM_OFF + 0x20]
	ld.o	rd5, [rb5, 0x20]
	st.o	rd5, [rb4, SEMI_PARAM_OFF + 0x28]
	ld.o	rd5, [rb5, 0x28]
	st.o	rd5, [rb4, SEMI_PARAM_OFF + 0x30]
	ld.o	rd5, [rb5, 0x30]
	st.o	rd5, [rb4, SEMI_PARAM_OFF + 0x38]
	jump	[rb0, __semi_send]

__semi_direct:
	@@ 字符串指针：base <= ptr < SRAM_END。
	cmp.uo	rd4, rb5, rb4
	br.n	{rd4}?, [rb0, __semi_bad]
	set.rb	rb6, SEMI_SRAM_END
	cmp.uo	rd4, rb5, rb6
	br.p	{rd4}?, [rb0, __semi_bad]
	br.z	{rd4}?, [rb0, __semi_bad]
	st.o	rb5, [rb4, SEMI_PARAM_OFF + 0x08]
	jump	[rb0, __semi_send]

__semi_bad:
	@@ guest 侧白名单拒绝：不发请求、不污染 tohost，返回 -1。
	set.rd	rd8, -1
	jump	[rb7, rd0, 0]

.ifdef DADAO_SEMIHOST_OUTPUT_BLOCK
@@ 输出块检查（只在应用构建汇编）：rb6 = SRAM_END - 块大小。
__semi_out32:
	set.rb	rb6, SEMI_SRAM_END - 32
	jump	[rb0, __semi_outcheck]
__semi_out8:
	set.rb	rb6, SEMI_SRAM_END - 8
__semi_outcheck:
	rb2rd	{rd5:rd5}, {rb5:rb5}
	@@ 8 B 对齐。
	set.zw	rd4, wp0, 0x0007
	and.o	rd4, rd5, rd4
	br.nz	{rd4}?, [rb0, __semi_bad]
	@@ base <= ptr。
	rb2rd	{rd6:rd6}, {rb4:rb4}
	cmp.uo	rd4, rd5, rd6
	br.n	{rd4}?, [rb0, __semi_bad]
	@@ ptr <= SRAM_END - size（含等于：ptr + size == END 合法）。
	rb2rd	{rd6:rd6}, {rb6:rb6}
	cmp.uo	rd4, rd5, rd6
	br.p	{rd4}?, [rb0, __semi_bad]
	st.o	rb5, [rb4, SEMI_PARAM_OFF + 0x08]
	jump	[rb0, __semi_send]
.endif

__semi_send:
	@@ 命令字：device=0xFF | cmd=0 | payload=SRAM_BASE+0x140。
	set.rd	rd6, 0xff00ffffff000140
	st.o	rd6, [rb4, SEMI_TOHOST_OFF]

__semi_poll:
	ld.o	rd6, [rb4, SEMI_FROMHOST_OFF]
	br.z	{rd6}?, [rb0, __semi_poll]

	@@ 完成：返回值在参数块 word0；清 fromhost 交给下一请求。
	ld.o	rd8, [rb4, SEMI_PARAM_OFF]
	st.o	rd0, [rb4, SEMI_FROMHOST_OFF]
	jump	[rb7, rd0, 0]

	.size	__semi_tohost, . - __semi_tohost

@@ 终端出口桩（`SEMI_TOHOST_EXIT` 的唯一入口）：保存/恢复调用方寄存器。
@@ M19 多放核（m19-chipyard-025 / spec §5.5）：SYS_EXIT 已完成（EXIT_BLOCK 与
@@ 控制台在请求内落定、宿主已应答），**回放核轮询**等下一例而非永久停机；
@@ 经复位向量重入 power stub（表只读，重新校验无副作用）。
@@ 与每调用点桩共用 `.Lsemi_scratch`（单请求在途，不可重入）。
__semi_exit:
	.set	K, .Lsemi_scratch +  0 - .
	st.o	rd4, [rb0, K]
	.set	K, .Lsemi_scratch +  8 - .
	st.o	rd5, [rb0, K]
	.set	K, .Lsemi_scratch + 16 - .
	st.o	rd6, [rb0, K]
	.set	K, .Lsemi_scratch + 24 - .
	st.o	rb4, [rb0, K]
	.set	K, .Lsemi_scratch + 32 - .
	st.o	rb5, [rb0, K]
	.set	K, .Lsemi_scratch + 40 - .
	st.o	rb6, [rb0, K]
	.set	K, .Lsemi_exit_slot - .
	st.o	rb7, [rb0, K]
	set.rb	rb7, .Lsemi_exit_done
	jump	[rb0, __semi_tohost]
.Lsemi_exit_done:
	.set	K, .Lsemi_scratch +  0 - .
	ld.o	rd4, [rb0, K]
	.set	K, .Lsemi_scratch +  8 - .
	ld.o	rd5, [rb0, K]
	.set	K, .Lsemi_scratch + 16 - .
	ld.o	rd6, [rb0, K]
	.set	K, .Lsemi_scratch + 24 - .
	ld.o	rb4, [rb0, K]
	.set	K, .Lsemi_scratch + 32 - .
	ld.o	rb5, [rb0, K]
	.set	K, .Lsemi_scratch + 40 - .
	ld.o	rb6, [rb0, K]
	.set	K, .Lsemi_exit_slot - .
	ld.o	rb7, [rb0, K]
	set.rb	rb3, POWER_REARM_MAGIC
	set.rb	rb2, RESET_PC
	jump	[rb2, rd0, 0]
	.p2align 3
.Lsemi_exit_slot:
	.space	8, 0

@@ 64 B 私有暂存区（8 B 对齐；紧跟客户端正文；所有调用点共用）。
	@@ 位置在 `.text` 镜像段内、加载到 SRAM ⇒ 可写。
	.balign	8
.Lsemi_scratch:
	.space	64, 0

.endif
