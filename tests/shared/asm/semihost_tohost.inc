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
@@   * 本函数只使用 caller-saved 寄存器（`rd4`–`rd7`、`rb4`/`rb6`、`rb17`），
@@     不使用也不破坏任何 callee-saved 寄存器。
@@
@@ **进入方式不依赖 RAS**（`ISS-549`）：板上 `call` 会在 RASOF 故障链把 RegRAS
@@ 打满（`RACNT == 63`、`MRPTR == 0`）后再触发一次 RASOF ⇒ 客户端永远进不去。
@@ 故板上路径改为「直接跳转 + 手工保存返回点」：
@@   * 调用点用 `SEMI_TOHOST` 宏：`set.rb rb17, <返回标签>`（符号地址 =
@@     `R_DADAO_ABS48` 固定 3 片，`Toolchain-01 §6.2.2`）+ `jump [rb0, __semi_tohost]`；
@@   * 客户端以 `jump [rb17, rd0, 0]` 返回；
@@   * `rb17` 是 caller-saved 临时寄存器：客户端只在返回时读它，调用点不得跨
@@     `SEMI_TOHOST` 依赖它。
@@ 为什么不「先清 / 恢复 RAS 再 `call`」：`RACNT` 是**只读状态**（没有指令能写回），
@@ `ra0` 只能设 `MRPTR`；想清空满栈只能逐次 `ret`，而那会弹掉用例自己的返回链、
@@ 且无法证明「清完再 call 不再 RASOF」。直接跳转完全不碰 `ra0`/`ra63` 与栈内容，
@@ 既不依赖也不破坏用例的 RAS 现场 ⇒ 更安全。
@@ `trap` 路径（仿真默认）不经过本文件，逐字节不变。
@@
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

	.equ SEMI_TOHOST_OFF,    0x110
	.equ SEMI_FROMHOST_OFF,  0x118
	.equ SEMI_PARAM_OFF,     0x140
	.equ SEMI_SRAM_END,      RAM_BASE + RAM_SIZE

@@ 进入客户端（不依赖 RAS）：返回点存 `rb17`，直接跳转；客户端用
@@ `jump [rb17, rd0, 0]` 回来。`rb17` 是 caller-saved 临时寄存器。
.macro SEMI_TOHOST
	set.rb	rb17, .Lsemi_ret_\@
	jump	[rb0, __semi_tohost]
.Lsemi_ret_\@:
.endm

	.section .text.semihost_tohost, "ax"
	.globl	__semi_tohost
	.type	__semi_tohost, @function

__semi_tohost:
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
	st.o	rd16, [rb4, SEMI_PARAM_OFF]

	@@ SYS_WRITEC(0x03) / SYS_WRITE0(0x04)：参数是字符/字符串指针，
	@@ 直接放 word1（不经块拷贝）；仅做 SRAM 范围检查（不要求 8 B 对齐）。
	set.zw	rd5, wp0, 0x0003
	cmp.uo	rd4, rd16, rd5
	br.z	{rd4}?, [rb0, __semi_direct]
	set.zw	rd5, wp0, 0x0004
	cmp.uo	rd4, rd16, rd5
	br.z	{rd4}?, [rb0, __semi_direct]

	@@ 其余服务：rb16 == 0 ⇒ 无参数（ABI 规定无参数服务的参数寄存器为 0）。
	rb2rd	{rd5:rd5}, {rb16:rb16}
	cmp.uo	rd4, rd5, rd0
	br.z	{rd4}?, [rb0, __semi_send]

	@@ 块指针白名单：8 B 对齐、块尾 ptr+56 不越过 SRAM 上界。
	set.zw	rd7, wp0, 0x0007
	and.o	rd4, rd5, rd7
	br.nz	{rd4}?, [rb0, __semi_bad]
	cmp.uo	rd4, rb16, rb4
	br.n	{rd4}?, [rb0, __semi_bad]
	set.rb	rb6, SEMI_SRAM_END - 56
	cmp.uo	rd4, rb16, rb6
	br.p	{rd4}?, [rb0, __semi_bad]

	@@ 块参数 word[0..6] → 参数块 word[1..7]（服务号已在 word0）。
	ld.o	rd6, [rb16, 0x00]
	st.o	rd6, [rb4, SEMI_PARAM_OFF + 0x08]
	ld.o	rd6, [rb16, 0x08]
	st.o	rd6, [rb4, SEMI_PARAM_OFF + 0x10]
	ld.o	rd6, [rb16, 0x10]
	st.o	rd6, [rb4, SEMI_PARAM_OFF + 0x18]
	ld.o	rd6, [rb16, 0x18]
	st.o	rd6, [rb4, SEMI_PARAM_OFF + 0x20]
	ld.o	rd6, [rb16, 0x20]
	st.o	rd6, [rb4, SEMI_PARAM_OFF + 0x28]
	ld.o	rd6, [rb16, 0x28]
	st.o	rd6, [rb4, SEMI_PARAM_OFF + 0x30]
	ld.o	rd6, [rb16, 0x30]
	st.o	rd6, [rb4, SEMI_PARAM_OFF + 0x38]
	jump	[rb0, __semi_send]

__semi_direct:
	@@ 字符串指针：base <= ptr < SRAM_END。
	cmp.uo	rd4, rb16, rb4
	br.n	{rd4}?, [rb0, __semi_bad]
	set.rb	rb6, SEMI_SRAM_END
	cmp.uo	rd4, rb16, rb6
	br.p	{rd4}?, [rb0, __semi_bad]
	br.z	{rd4}?, [rb0, __semi_bad]
	st.o	rb16, [rb4, SEMI_PARAM_OFF + 0x08]
	jump	[rb0, __semi_send]

__semi_bad:
	@@ guest 侧白名单拒绝：不发请求、不污染 tohost，返回 -1。
	set.rd	rd8, -1
	jump	[rb17, rd0, 0]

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
	jump	[rb17, rd0, 0]

	.size	__semi_tohost, . - __semi_tohost

.endif
