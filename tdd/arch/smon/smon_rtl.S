@@ smon_rtl.S — `cfx_smon`（cfxha 2）RTL/板级探针（hmon → smon 进入链）
@@
@@ 由 chipyard 固定 BootROM / FPGA BootROM 以 **cfx_power/hypv** 交付到
@@ `hmon + 0x2000`：先 `trap cfx_hmon` 进入 hmon（hypv，源 cfx = 3），在 hmon
@@ 里为 cfx_smon / cfx_hmon / cfx_hart / cfx_ptw / cfx_pmem 写 supv 行来源
@@ 掩码与 `cg3 rc12 = 0x8`，把共享 S 探针与异常处理拷进 smon SRAM
@@ （`+0x2000` / `+0x2800`），写 `cfx_smon` hypv 行 `switch_run_mode = 2`、
@@ `excp_vector = SMON_ENTRY`，再 `trap cfx_smon` 进入 S 态（源 cfx = 2）。
@@
@@ 汇编期 `--defsym`：`SMON_CASE=1|2`、`TBOARD=1`（板上写 EXIT_BLOCK 后自锁）
@@ 或 `0`（仿真 `SIG_DUMP + SYS_EXIT`）；几何/模式/PTE 常量来自
@@ `smon_oracle.defsyms()`（与 QEMU/gem5 驱动同一来源）。

	.include "tdd/shared/asm/signature.inc"

	.equ	BOOT_EXITB, HMON_BASE + 0x0030

@@ 打开一个 cfx 的 supv 行（cg2 rc0..rc3 清源位 2/3；cg3 rc12 = 0x8 整组开放）。
.macro	OPEN_SUPV name, mask
	set.rd	rd7, \mask
	cfx2rd	\name, cg2, rc0, rd6
	and.o	rd6, rd6, rd7
	cfx2rc	\name, cg2, rc0, rd6
	cfx2rd	\name, cg2, rc1, rd6
	and.o	rd6, rd6, rd7
	cfx2rc	\name, cg2, rc1, rd6
	cfx2rd	\name, cg2, rc2, rd6
	and.o	rd6, rd6, rd7
	cfx2rc	\name, cg2, rc2, rd6
	cfx2rd	\name, cg2, rc3, rd6
	and.o	rd6, rd6, rd7
	cfx2rc	\name, cg2, rc3, rd6
	set.rd	rd6, 8
	cfx2rc	\name, cg3, rc12, rd6
.endm

@@ 从 hmon 源段把 \count octas 拷到 \dst。
.macro	COPY octas, src, dst
	set.rb	rb4, \src
	rb2rd	rd20, rb4, 1
	set.rb	rb5, \dst
	set.rd	rd21, \octas
__cp_lp_\@:
	ld.o	rd22, [rb4, 0]
	st.o	rd22, [rb5, 0]
	add.si	rb4, 8
	add.si	rb5, 8
	add.si	rd21, -1
	br.nz	{rd21}?, [rb0, __cp_lp_\@]
.endm

	.text
	.globl	_start
_start:
	@@ power -> hmon：hypv 向量指向本文件的 hmon_setup，switch = hypv。
	set.rb	rb28, hmon_setup
	rb2rd	rd28, rb28, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd28
	set.rd	rd28, 3
	cfx2rc	cfx_hmon, cg3, rc14, rd28
	trap	cfx_hmon, 0
	jump	[rb0, boot_fail]

hmon_setup:
	@@ hmon（cfx_hmon/hypv，源 cfx = 3）：打开 S 态访问所需的 supv 行。
	OPEN_SUPV cfx_smon, 0xFFFFFFFFFFFFFFF3
	OPEN_SUPV cfx_hmon, 0x7FFFFFFFFFFFFFF2
	OPEN_SUPV cfx_hart, 0xFFFFFFFFFFFFFFF3
	OPEN_SUPV cfx_ptw, 0xFFFFFFFFFFFFFFF3
	OPEN_SUPV cfx_pmem, 0xFFFFFFFFFFFFFFF3

	@@ 拷共享 S 探针（0x800 B）与异常处理（0x400 B）。
	COPY	256, s_probe_start, SMON_ENTRY
	COPY	128, s_handler_start, SMON_HND

	@@ cfx_smon hypv 行：switch = supv(2)、vector = SMON_ENTRY；trap cfx_smon。
	set.rd	rd6, 2
	cfx2rc	cfx_smon, cg3, rc14, rd6
	set.rd	rd6, SMON_ENTRY
	cfx2rc	cfx_smon, cg3, rc15, rd6
	@@ 记录 S 探针返回点（escape cfx_smon 回到 hmon 窗口 supv 的 resume 标号）。
	set.rb	rb2, rtl_after_smon
	rb2rd	rd6, rb2, 1
	set.rb	rb4, SMON_RET
	st.o	rd6, [rb4, 0]
	trap	cfx_smon, 0
	jump	[rb0, boot_fail]

rtl_after_smon:
	@@ escape cfx_smon 返回 hmon 窗口（supv）：仿真输出签名 + SYS_EXIT，板上写
	@@ EXIT_BLOCK 后自锁（槽已由 S 探针写到 HMON_SIG）。
.if	TBOARD
	set.rb	rb16, BOOT_EXITB
	set.rd	rd6, 0x20026
	st.o	rd6, [rb16, 0]
	st.o	rd0, [rb16, 8]
__rtl_board_spin:
	jump	[rb0, __rtl_board_spin]
.else
	.if	SMON_CASE == 1
	SIG_DUMP SMON_SIG, 34
	.else
	SIG_DUMP SMON_SIG, 11
	.endif
	set.rb	rb16, BOOT_EXITB
	set.rd	rd6, 0x20026
	st.o	rd6, [rb16, 0]
	st.o	rd0, [rb16, 8]
	set.zw	rd16, wp0, 0x18
	trap	cfx_hmon, 0x3FF18
	swym	0
.endif

boot_fail:
	set.rb	rb16, BOOT_EXITB
	set.rd	rd6, 0x20026
	st.o	rd6, [rb16, 0]
	set.rd	rd6, 126
	st.o	rd6, [rb16, 8]
.if	TBOARD
__boot_spin:
	jump	[rb0, __boot_spin]
.else
	set.zw	rd16, wp0, 0x18
	trap	cfx_hmon, 0x3FF18
	swym	0
.endif

	.balign	8
	.include "tdd/arch/smon/smon_probe.inc"
