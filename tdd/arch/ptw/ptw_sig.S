@@ ptw_sig.S — cfx4 的 RTL 签名承载
@@
@@ 目的：把 24 条
@@ `arch-ptw-*` 中的 cfx4 语义搬到
@@ `WumingVastConfig` 上跑，并与 QEMU/gem5 的**同一组**数据地址/PTE 值对齐
@@ ⇒ 已接线签名流（`arch-ptw-002/006/007`）可以逐字节比较。
@@
@@ 几何与期望值全部来自 `gen_ptw_sig_tables.py`（页表/PTE/magic/cause 编码/
@@ 签名槽），本文件不含手算的索引或位号；QEMU 侧的同一组值由
@@ `ptw_carrier_tlb.py` 给出，`gen_ptw_sig_tables.py --selfcheck` 与
@@ `expected.yaml` 双向核对。
@@
@@ 运行模式：chipyard 的固定 BootROM（`sdd/spec/Kaiwu`）把测试体交付为
@@ `cfx_hmon` + `hypv`，所以 PTE 的 HSJU 取 H=1（`0x8`），与 QEMU 载体的
@@ `pte_leaf(hsju=0x8)` 相同。H/S/U 三模式见 `tdd/arch/ptw/README.md`：
@@ smon/umon 的进入链不在 RTL 的 step5 测试路径里（`tdd/ee-vast/README.md`），
@@ 由 `modes.yaml` 显式排除并登记原因。
@@
@@ 布局（与 `ptw_carrier_tlb.py` 的 QEMU 场景同一组 PA/VA）：
@@   PT_L1  0x3FF0_0000  L1（L1[0] → L2；L1[0x1001] 映射 PA 0.5–1 GiB）
@@   PT_L2  0x3FF2_0000  L2（L2[i] 由 case 决定，见生成器）
@@   PT_L1B 0x3FF4_0000  第二张 L1（case 008：换 PTBR 不隐含失效）
@@   DA/DB/DC/DD = 0x2000_0000/0x2100_0000/0x2200_0000/0x2300_0000
@@   数据由探针在运行期经 VA = PA + 2 TiB 写入（超页 L1[0x1001]）。
@@
@@ 用例选择：`llvm-mc --defsym PTW_CASE=<n>`（1..13、15 与 16..27，编号 = case 号
@@ 001–013 / 015 / 016–027）。014 已删（ADWBFAIL，用户 2026-11-25 裁定）。
@@ 026/027 = 页表 PTE PA 越出 PA RAM/BootROM 窗口（L1/L2）：PTWFAULT +
@@ `cfx_ptw cg8 rc4` PTWACCERR，`cause_info` = 失败 PTE 的物理地址。
@@
@@ 015：触发指令的 IP 落在**内存窗口页**（`VA[47:42] = 0`、
@@ `ptw_enable = 1`）⇒ `ILLI` 的 `cause_info` = 触发指令的 32 位编码（非 0、非访存
@@ 地址）。stub 由镜像装到 PA `STUB_PA`（`.ptstub` 段，`+loadmem` 的 PA 窗口），
@@ 经 `L1[0x1001]` 的 512 MiB 超页映射成 `STUB_VA` 后取指执行；触发方式 =
@@ `trap` 到 reserved `cfxha`（`sdd/spec/DADAO-12`），编码由 `sdd/data/opcodes.yaml`
@@ 现场派生（`ILLI_TRAP_WORD`）。同一次运行还对同一站点做对比面：reserved cfx 的
@@ 普通 `ld` ⇒ `CFXMEM`、`cause_info` = 访存地址。
@@
@@ 016–021 = 超页 / 小页缺失：`sdd/spec/DADAO-12` 的
@@ 第 2/3/5 级触发条件 × {数据, 取指}。几何（SPF/GPF 选位、尺寸、要清的片段位）
@@ 由 `ptw_geometry` 从 spec 派生、经生成器落到 `PTW_*`/`PTE_*` 符号。
@@
@@ 024/025 = 普通页 GPF 片段 warm→missing：同一 64 KiB 页先访问存在片段 1
@@ （填翻译缓存），再访问/取指缺失片段 2（非最低位）；缺失访问两次都须触发
@@ `PTWFAULT` + `MISSDGPF`/`MISSIGPF`，存在片段随后仍可用。取指 stub 与缺失
@@ 片段 guard 在 `.ptda`/`.ptda_m` 段（PA = DA + 片段偏移，经 L2 映射取指）。
@@
@@ PTW 故障口径（0.8.1）：`excp_cause_id` 恒为 `PTWFAULT`（`1<<15`），细节在
@@ `cfx_ptw cg8 rc4`（16 位 one-hot）——本文件对每个故障都同时核对两者。
@@ 只有 002/006/007/013 写签名流（与 QEMU/gem5 逐槽比较）；其余 case 由
@@ guest 内断言判（`SYS_EXIT(点号)` ⇒ 红），签名流为 0 槽（与 QEMU 的空流一致）。
@@
@@ 故障观察：chipyard 的固定 BootROM 是 Tiny 固件（`tdd/ee-tiny/
@@ cfx_hmon_tiny.S`）⇒ cause_id/cause_ip/cause_info 写在 hmon 数据页的
@@ +0x00/+0x08/+0x10，返回地址从 +0x18 取（`machine-tiny.inc` 的 `HMON_FRAME_*`）。
@@ `ARM_FAULT` 先清槽再写返回点，落点读回 cause —— 不靠残留值。

	.ifndef	PTW_CASE
	.equ	PTW_CASE, 2
	.endif

	.include "tdd/inst/macros/inst_test.inc"

	@@ Vast 64 KiB mode SRAM 布局：覆盖 `inst_test.inc` 的 Tiny
	@@ 固定地址（`ENTRY`/`TEST_BUF`/`TEST_EXITB` 来自 machine-tiny.inc）。
	.set	TEST_BUF,   0x0fff00001000
	.set	TEST_EXITB, 0x0fff00000030
	.set	TEST_PAD,   0x0fff00006000
	.set	TEST_DATA,  0x0fff00007800
	.include "tdd/shared/asm/perm_hypv.inc"
	.include "ptw_sig_tables.inc"

@@ ---------------------------------------------------------------------------
@@ 文件专用宏
@@ ---------------------------------------------------------------------------
.macro	LDV rd, va
	set.rb	rb4, \va
	ld.o	\rd, [rb4, 0]
.endm

.macro	STV rd, va
	set.rb	rb4, \va
	st.o	\rd, [rb4, 0]
.endm

@@ 改 L2[idx]（表页经 VA = PA + 2 TiB 访问）
.macro	EDIT_L2 idx, pte
	set.rb	rb6, VA_BASE + PT_L2
	set.rd	rd7, \pte
	st.o	rd7, [rb6, 8 * (\idx)]
.endm

@@ 改 L1[idx]（超页用例：L1[1] 换超页 PTE）
.macro	EDIT_L1 idx, pte
	set.rb	rb6, VA_BASE + PT_L1
	set.rd	rd7, \pte
	st.o	rd7, [rb6, 8 * (\idx)]
.endm

@@ 读 L2[idx]（回读 PTE）
.macro	READ_L2 rd, idx
	set.rb	rb6, VA_BASE + PT_L2
	ld.o	\rd, [rb6, 8 * (\idx)]
.endm

.macro	INVAL_ALL
	set.rd	rd6, CTL_INVALID_ALL
	cfx2rc	cfx_ptw, cg12, rc0, rd6
.endm

.macro	TLB_START va
	set.rd	rd6, \va
	cfx2rc	cfx_ptw, cg12, rc2, rd6
.endm

.macro	TLB_SIZE sz
	set.rd	rd6, \sz
	cfx2rc	cfx_ptw, cg12, rc3, rd6
.endm

.macro	TLB_CTL val
	set.rd	rd6, \val
	cfx2rc	cfx_ptw, cg12, rc0, rd6
.endm

@@ 清 cause 槽 + 写返回点；故障（或正常执行）后都落到 resume 标签
.macro	ARM_FAULT resume
	st.o	rd0, [rb20, HMON_FRAME_CAUSE_ID]
	st.o	rd0, [rb20, HMON_FRAME_CAUSE_INFO]
	set.rb	rb21, \resume
	st.o	rb21, [rb20, HMON_FRAME_RETURN]
.endm

.macro	READ_CAUSE rd
	ld.o	\rd, [rb20, HMON_FRAME_CAUSE_ID]
.endm

.macro	READ_INFO rd
	ld.o	\rd, [rb20, HMON_FRAME_CAUSE_INFO]
.endm

.macro	READ_IP rd
	ld.o	\rd, [rb20, HMON_FRAME_CAUSE_IP]
.endm

@@ PTW 细节位（`cfx_ptw cg8 rc4`）
.macro	READ_DETAIL rd
	cfx2rd	cfx_ptw, cg8, rc4, \rd
.endm

@@ 022/023：把当前同步帧（`cg4 rc0`–`rc5` +
@@ `cg5 rc0`–`rc3`）抄到 `[rb]`。`DADAO-12`；嵌套时这是软件
@@ 快照（「异常嵌套由软件解决」——硬件只有单帧）。
.macro	FRAME_SAVE rb
	cfx2rd	cfx_hmon, cg4, rc0, rd21
	st.o	rd21, [\rb, 0x00]
	cfx2rd	cfx_hmon, cg4, rc1, rd21
	st.o	rd21, [\rb, 0x08]
	cfx2rd	cfx_hmon, cg4, rc2, rd21
	st.o	rd21, [\rb, 0x18]
	cfx2rd	cfx_hmon, cg4, rc3, rd21
	st.o	rd21, [\rb, 0x10]
	cfx2rd	cfx_hmon, cg4, rc4, rd21
	st.o	rd21, [\rb, 0x20]
	cfx2rd	cfx_hmon, cg4, rc5, rd21
	st.o	rd21, [\rb, 0x28]
	cfx2rd	cfx_hmon, cg5, rc0, rd21
	st.o	rd21, [\rb, 0x30]
	cfx2rd	cfx_hmon, cg5, rc1, rd21
	st.o	rd21, [\rb, 0x38]
	cfx2rd	cfx_hmon, cg5, rc2, rd21
	st.o	rd21, [\rb, 0x48]
	cfx2rd	cfx_hmon, cg5, rc3, rd21
	st.o	rd21, [\rb, 0x40]
.endm

@@ 022/023：monitor 异常帧的记录区（`FRAME_REC` = VA 0x2_0000，由生成器按
@@ L2[2] → `FRAME_PA` 映射；与 QEMU/gem5 载体同址）与 `cg15 rc2` 的探针值。
	.set	FRAME_MASK, 0x5A
	@@ 语义（进入即屏蔽）：内层进入前的 hmon 掩码 = 外层进入后置的全 1
	.set	FRAME_MASK_ENTRY, 0xFFFFFFFFFFFFFFFF
	@@ 交付时 body 的当前 cfx（`excp_prev_cfx_code` 的期望）：chipyard 的固定
	@@ BootROM 以 **cfx_power(63)/hypv** 交付测试体（`tdd/shared/asm/
	@@ perm_hypv.inc` 头注释；`sdd/spec/Kaiwu` 的复位 cfx = cfx_power）。
	.set	DELIVERY_CFX, 63

__TEST_BEGIN
	@@ 测试侧两轴放行（`DIV-07` 关闭后 hypv 也判权；body 以 cfx_power 交付）
	PERM_MON_OPEN perm_mon
	set.rb	rb20, HMON_DATA_BASE	@@ 固定固件 hmon 的 cause 槽/返回槽

	@@ 页表在镜像里预置（PT_L1/PT_L1B/PT_L2），这里只装 PTBR/开 PTW/清 TLB。
	set.rd	rd6, PT_L1
	cfx2rc	cfx_ptw, cg9, rc0, rd6
	set.rd	rd6, 1
	cfx2rc	cfx_ptw, cg8, rc8, rd6
	INVAL_ALL

	@@ 数据页（经 VA = PA + 2 TiB 写入；与 QEMU 载体的 magic 相同）
	set.rd	rd5, MARK1
	STV	rd5, VA_DA
	set.rd	rd5, MARK2
	STV	rd5, VA_DB
	set.rd	rd5, MARK3
	STV	rd5, VA_DC
	set.rd	rd5, MARK4
	STV	rd5, VA_DD

.if PTW_CASE == 1
	@@ ---- 001：首次访问缺页步进+填充，第二次命中 ----
	LDV	rd5, 0
	__VERIFY_RD	1, rd5, MARK1
	LDV	rd6, 0
	__VERIFY_RD	2, rd6, MARK1
	__EXIT	0

.elseif PTW_CASE == 2
	@@ ---- 002：命中不重读 PTE（改 PPN 后仍读旧 PA）----
	SIG_BEGIN	TEST_BUF, 3
	LDV	rd5, 0
	__VERIFY_RD	4, rd5, MARK1
	SIGUPD	rd5
	EDIT_L2	0, PTE_DB_A0D0
	LDV	rd6, 0
	__VERIFY_RD	5, rd6, MARK1
	SIGUPD	rd6
	READ_L2	rd7, 0
	__VERIFY_RD	6, rd7, PTE_DB_A0D0
	SIGUPD	rd7
	SIG_DUMP	TEST_BUF, 3
	__EXIT	0

.elseif PTW_CASE == 3
	@@ ---- 003：invalid + scope=VA 只删包含 start 的条目 ----
	LDV	rd5, 0
	__VERIFY_RD	8, rd5, MARK1
	LDV	rd6, VA1
	__VERIFY_RD	9, rd6, MARK2
	EDIT_L2	0, PTE_DC_A0D0
	EDIT_L2	1, PTE_DD		@@ 若重走页表会读到 MARK4
	TLB_START	0x40			@@ 落在 X 页内（非页首）
	TLB_CTL	CTL_INVALID_VA
	LDV	rd5, 0
	__VERIFY_RD	10, rd5, MARK3
	LDV	rd6, VA1
	__VERIFY_RD	11, rd6, MARK2
	__EXIT	0

.elseif PTW_CASE == 4
	@@ ---- 004：invalid + range 只失效相交者；range&&size=0 / scope=11 ⇒ CFXREG ----
	LDV	rd5, 0
	__VERIFY_RD	12, rd5, MARK1
	LDV	rd6, VA1
	__VERIFY_RD	13, rd6, MARK2
	EDIT_L2	0, PTE_DC_A0D0
	EDIT_L2	1, PTE_DD		@@ 若重走页表会读到 MARK4
	TLB_START	0x8000			@@ 区间 [0x8000,0x10000) 只与 X 相交
	TLB_SIZE	0x8000
	TLB_CTL	CTL_INVALID_RANGE
	LDV	rd5, 0
	__VERIFY_RD	14, rd5, MARK3
	LDV	rd6, VA1
	__VERIFY_RD	15, rd6, MARK2
	@@ range && size = 0 ⇒ CFXREG（TLB-24）
	ARM_FAULT	c4a_ok
	TLB_START	0
	TLB_SIZE	0
c4a_fault:
	TLB_CTL	CTL_INVALID_RANGE_NOANY
c4a_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	16, rd5, CAUSE_CFXREG
	@@ scope = 11（保留）⇒ CFXREG
	ARM_FAULT	c4b_ok
c4b_fault:
	TLB_CTL	CTL_INVALID_RESERVED
c4b_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	17, rd5, CAUSE_CFXREG
	@@ scope = all 忽略 start/size：先把两页重新填上，再用垃圾 start/size
	EDIT_L2	0, PTE_DA_A0D0
	EDIT_L2	1, PTE_DB_A0D0
	INVAL_ALL
	LDV	rd5, 0
	__VERIFY_RD	18, rd5, MARK1
	LDV	rd6, VA1
	__VERIFY_RD	19, rd6, MARK2
	EDIT_L2	0, PTE_DC_A0D0
	EDIT_L2	1, PTE_DD
	TLB_START	0x3ffffffff000
	TLB_SIZE	0x1000
	TLB_CTL	CTL_INVALID_ALL
	LDV	rd5, 0
	__VERIFY_RD	20, rd5, MARK3
	LDV	rd6, VA1
	__VERIFY_RD	21, rd6, MARK4
	__EXIT	0

.elseif PTW_CASE == 5
	@@ ---- 005：ASID_ANY / G ----
	LDV	rd5, 0
	__VERIFY_RD	18, rd5, MARK1
	LDV	rd6, VA1
	__VERIFY_RD	19, rd6, MARK2
	EDIT_L2	0, PTE_DC_A0D0
	EDIT_L2	1, PTE_DB_G_NEW
	@@ (a) ASID_ANY = 0：G=0 的条目删、G=1 的保留
	TLB_CTL	CTL_INVALID_ALL_NOANY
	LDV	rd5, 0
	__VERIFY_RD	20, rd5, MARK3
	LDV	rd6, VA1
	__VERIFY_RD	21, rd6, MARK2
	@@ (b) ASID_ANY = 1：两者都删
	TLB_CTL	CTL_INVALID_ALL
	LDV	rd5, 0
	__VERIFY_RD	22, rd5, MARK3
	LDV	rd6, VA1
	__VERIFY_RD	23, rd6, MARK4
	@@ (c) G 跨 ASID：ASID 0 填 G 条目，ASID 1 仍命中
	EDIT_L2	0, PTE_DA_A0D0
	EDIT_L2	1, PTE_DB_G
	TLB_CTL	CTL_INVALID_ALL
	LDV	rd6, VA1
	__VERIFY_RD	24, rd6, MARK2
	set.rd	rd6, 1
	cfx2rc	cfx_ptw, cg12, rc1, rd6		@@ tlb_asid = 1
	EDIT_L2	0, PTE_DC_A0D0
	LDV	rd6, VA1
	__VERIFY_RD	25, rd6, MARK2
	LDV	rd5, 0
	__VERIFY_RD	26, rd5, MARK3
	__EXIT	0

.elseif PTW_CASE == 6
	@@ ---- 006：clean 原子 OR 回写 A/D 且保留条目；invalid 不回写且删除 ----
	SIG_BEGIN	TEST_BUF, 3
	LDV	rd5, 0
	__VERIFY_RD	28, rd5, MARK1
	READ_L2	rd6, 0
	__VERIFY_RD	29, rd6, PTE_DA_A0D0
	SIGUPD	rd6
	@@ store 让 D 挂起（访问本身不回写；clean 才 OR 回写 A/D）
	set.rd	rd5, MARK4
	STV	rd5, 0
	TLB_START	0
	TLB_CTL	CTL_CLEAN_VA
	READ_L2	rd6, 0
	__VERIFY_RD	30, rd6, PTE_DA_A1D1
	SIGUPD	rd6
	@@ clean 保留条目：改 L2 后仍读旧 PA 的数据（DA 已是 MARK4）
	EDIT_L2	0, PTE_DC_A0D0
	LDV	rd6, 0
	__VERIFY_RD	31, rd6, MARK4
	@@ invalid 不回写 A/D：对 Y 做 store（D 挂起）后 invalid
	set.rd	rd5, MARK4
	STV	rd5, VA1
	TLB_START	VA1
	TLB_CTL	CTL_INVALID_VA
	READ_L2	rd6, 1
	__VERIFY_RD	32, rd6, PTE_DB_A0D0
	SIGUPD	rd6
	EDIT_L2	1, PTE_DC_A0D0
	LDV	rd6, VA1
	__VERIFY_RD	33, rd6, MARK3
	SIG_DUMP	TEST_BUF, 3
	__EXIT	0

.elseif PTW_CASE == 7
	@@ ---- 007：flush 回写 A/D 并删除（ADWBFAIL 不做用例，DIV-04）----
	SIG_BEGIN	TEST_BUF, 2
	LDV	rd5, 0
	__VERIFY_RD	36, rd5, MARK1
	set.rd	rd5, MARK3
	STV	rd5, 0
	TLB_START	0
	TLB_CTL	CTL_FLUSH_VA
	READ_L2	rd6, 0
	__VERIFY_RD	37, rd6, PTE_DA_A1D1
	SIGUPD	rd6
	EDIT_L2	0, PTE_DB_A0D0
	LDV	rd6, 0
	__VERIFY_RD	38, rd6, MARK2
	SIGUPD	rd6
	SIG_DUMP	TEST_BUF, 2
	__EXIT	0

.elseif PTW_CASE == 8
	@@ ---- 008：写 PTBR（同值/异值）、ASID、ptw_enable=1 均不隐含失效 ----
	LDV	rd5, 0
	__VERIFY_RD	40, rd5, MARK1
	@@ 同值 PTBR
	set.rd	rd6, PT_L1
	cfx2rc	cfx_ptw, cg9, rc0, rd6
	LDV	rd5, 0
	__VERIFY_RD	41, rd5, MARK1
	@@ 异值 PTBR：若失效会重走 L1B ⇒ 读到 DB 的 MARK2
	set.rd	rd6, PT_L1B
	cfx2rc	cfx_ptw, cg9, rc0, rd6
	LDV	rd5, 0
	__VERIFY_RD	42, rd5, MARK1
	@@ ASID / ptw_enable 写
	set.rd	rd6, 0
	cfx2rc	cfx_ptw, cg12, rc1, rd6
	LDV	rd5, 0
	__VERIFY_RD	43, rd5, MARK1
	set.rd	rd6, 1
	cfx2rc	cfx_ptw, cg8, rc8, rd6
	LDV	rd5, 0
	__VERIFY_RD	44, rd5, MARK1
	@@ 显式 invalid 才让 PTBR 生效
	INVAL_ALL
	LDV	rd6, 0
	__VERIFY_RD	45, rd6, MARK2
	__EXIT	0

.elseif PTW_CASE == 9
	@@ ---- 009：ptw_enable=0 ⇒ 只置 CFXMEM（无高位位图）+ info=访存地址；TLB 旁路 ----
	LDV	rd5, 0
	__VERIFY_RD	46, rd5, MARK1
	set.rd	rd6, 0
	cfx2rc	cfx_ptw, cg8, rc8, rd6		@@ PTW off
	ARM_FAULT	c9_ok
c9_fault:
	LDV	rd5, 0
c9_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	47, rd5, CAUSE_CFXMEM
	READ_INFO	rd6
	__VERIFY_RD	48, rd6, 0
	set.rd	rd6, 1
	cfx2rc	cfx_ptw, cg8, rc8, rd6
	INVAL_ALL
	__EXIT	0

.elseif PTW_CASE == 10
	@@ ---- 010：页表未映射 ⇒ PTWFAULT + MISSDGP（数据）/ MISSIGP（取指） ----
	ARM_FAULT	c10a_ok
c10a_fault:
	LDV	rd5, VA1
c10a_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	50, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	51, rd6, PTW_MISSDGP
	READ_INFO	rd6
	__VERIFY_RD	52, rd6, VA1
	@@ 取指
	ARM_FAULT	c10b_ok
	set.rb	rb4, VA1
	set.rd	rd6, 0
c10b_fault:
	jump	[rb4, rd6, 0]
c10b_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	53, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	54, rd6, PTW_MISSIGP
	READ_INFO	rd6
	__VERIFY_RD	55, rd6, VA1
	__EXIT	0

.elseif PTW_CASE == 11
	@@ ---- 011：W=0/R=0/X=0/HSJU 缺 H ⇒ PTWFAULT + NWPERM/NRPERM/NXPERM/NHPERM ----
	EDIT_L2	0, PTE_W0
	INVAL_ALL
	ARM_FAULT	c11a_ok
c11a_fault:
	set.rd	rd5, MARK2
	STV	rd5, 0
c11a_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	56, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	57, rd6, PTW_NWPERM
	EDIT_L2	0, PTE_R0
	INVAL_ALL
	ARM_FAULT	c11b_ok
c11b_fault:
	LDV	rd5, 0
c11b_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	58, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	59, rd6, PTW_NRPERM
	EDIT_L2	0, PTE_X0
	INVAL_ALL
	ARM_FAULT	c11c_ok
	set.rb	rb4, 0
	set.rd	rd6, 0
c11c_fault:
	jump	[rb4, rd6, 0]
c11c_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	60, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	61, rd6, PTW_NXPERM
	EDIT_L2	0, PTE_H0
	INVAL_ALL
	ARM_FAULT	c11d_ok
c11d_fault:
	LDV	rd5, 0
c11d_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	62, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	63, rd6, PTW_NHPERM
	__EXIT	0

.elseif PTW_CASE == 12
	@@ ---- 012：改 PTE 不失效仍读旧页；invalid+VA 后才生效 ----
	LDV	rd5, 0
	__VERIFY_RD	58, rd5, MARK1
	EDIT_L2	0, PTE_DB_A0D0
	LDV	rd5, 0
	__VERIFY_RD	59, rd5, MARK1
	TLB_START	0
	TLB_CTL	CTL_INVALID_VA
	LDV	rd6, 0
	__VERIFY_RD	60, rd6, MARK2
	__EXIT	0

.elseif PTW_CASE == 13
	@@ ---- 013：cfx 空间旁路（cfx_pmem SRAM 窗口）+ 保留 cfx ⇒ CFXMEM ----
	@@ 判据（`DADAO-12`、`TLB-40`）：`addr[47:42] != 0` 的 cfx 内部
	@@ 空间不经 PTW/TLB ⇒ 页表全零也能访问 `cfx_pmem` 的 SRAM 窗口；保留 cfx
	@@ 的普通 ld 只置 `CFXMEM`（低位 cause），`cause_info` = 访问地址。
	@@ 与 QEMU 载体 `arch-ptw-013` 的签名流同序：窗口写后回读、cause_id、cause_info。
	SIG_BEGIN	TEST_BUF, 3

	@@ 页表整表清零（PT_L1B）后 PTBR 指过去：PTW 开着也没有任何映射
	set.rb	rb6, VA_BASE + PT_L1B
	set.rd	rd7, 0
	st.o	rd7, [rb6, 0]
	st.o	rd7, [rb6, 8]
	st.o	rd7, [rb6, 16]
	st.o	rd7, [rb6, 24]
	INVAL_ALL
	set.rd	rd6, PT_L1B
	cfx2rc	cfx_ptw, cg9, rc0, rd6

	@@ cfx_pmem SRAM 窗口：写 MARK1、读回（不经页表）
	set.rd	rd5, MARK1
	STV	rd5, PMEM_SRAM
	LDV	rd6, PMEM_SRAM
	__VERIFY_RD	2, rd6, MARK1
	@@ 先记录回读值（槽 0 = MARK1）；`INVAL_ALL` 会覆写 rd6（`CTL_INVALID_ALL`）
	SIGUPD	rd6

	@@ 还原恒等表：签名区/后续访存都靠它
	set.rd	rd6, PT_L1
	cfx2rc	cfx_ptw, cg9, rc0, rd6
	INVAL_ALL

	@@ 保留 cfx 的普通 ld ⇒ CFXMEM（低位 cause 1<<1），cause_info = 访问地址
	ARM_FAULT	c13_ok
c13_fault:
	LDV	rd5, RESERVED_CFX
c13_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	3, rd5, CAUSE_CFXMEM
	SIGUPD	rd5
	READ_INFO	rd6
	__VERIFY_RD	4, rd6, RESERVED_CFX
	SIGUPD	rd6
	SIG_DUMP	TEST_BUF, 3
	__EXIT	0

.elseif PTW_CASE == 15
	@@ ---- 015：内存窗口页（VA[47:42]=0、ptw_enable=1）内的 ILLI ----
	.set	PTW_HAVE_STUB, 1	@@ 下文 `.ptstub` 段的开关（与分派条件同一处）
	@@ 判据（`sdd/spec/DADAO-12`、`contract-see`、
	@@ `sdd/data/opcodes.yaml`）：reserved cfxha 的 `trap` ⇒
	@@ `ILLI`，`cause_info` = 该 `trap` 的 32 位编码（非 0、非访存地址），
	@@ `cause_ip` = 窗口内的指令地址；同一站点 reserved cfx 的普通 `ld` ⇒
	@@ `CFXMEM`、`cause_info` = 访存地址（对比面）。
	@@
	@@ 前提：PTW 开着（置位后到此从未关过；rc8 = `ptw_enable`）
	cfx2rd	cfx_ptw, cg8, rc8, rd5
	__VERIFY_RD	1, rd5, 1
	@@ (a) ILLI：跳到窗口页的 stub 首指令
	ARM_FAULT	c15_illi_ok
	set.rb	rb5, STUB_VA
	set.rd	rd6, 0
c15_illi_fault:
	jump	[rb5, rd6, 0]
c15_illi_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	2, rd5, CAUSE_ILLI
	READ_INFO	rd6
	__VERIFY_RD	3, rd6, ILLI_TRAP_WORD
	READ_IP		rd6
	__VERIFY_RD	4, rd6, STUB_VA
	@@ (b) 对比面：同一窗口页里对 reserved cfx 的普通 ld ⇒ CFXMEM + 访存地址
	set.rb	rb4, RESERVED_CFX
	ARM_FAULT	c15_mem_ok
	set.rb	rb5, STUB_VA + STUB_LD_OFF
	set.rd	rd6, 0
c15_mem_fault:
	jump	[rb5, rd6, 0]
c15_mem_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	5, rd5, CAUSE_CFXMEM
	READ_INFO	rd6
	__VERIFY_RD	6, rd6, RESERVED_CFX
	@@ `cause_ip` = 触发指令（stub 里的 `ld.o`）地址，不是 EA
	READ_IP		rd6
	__VERIFY_RD	7, rd6, STUB_VA + STUB_LD_OFF
	__EXIT	0

.elseif PTW_CASE == 16
	@@ ---- 016：数据读超页缺失（L1 P=0、SP=1）⇒ MISSDSP ----
	EDIT_L1	SS_L1, PTE_SUPER_MISS
	INVAL_ALL
	ARM_FAULT	c16_ok
c16_fault:
	LDV	rd5, VA_SS
c16_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	1, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	2, rd6, PTW_MISSDSP
	READ_INFO	rd6
	__VERIFY_RD	3, rd6, VA_SS
	__EXIT	0

.elseif PTW_CASE == 17
	@@ ---- 017：数据读超页小页缺失（SPF 选中位=0）⇒ MISSDSPF ----
	EDIT_L1	SS_L1, PTE_SUPER_FRAG_MISS
	INVAL_ALL
	ARM_FAULT	c17_ok
c17_fault:
	LDV	rd5, VA_SS
c17_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	1, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	2, rd6, PTW_MISSDSPF
	READ_INFO	rd6
	__VERIFY_RD	3, rd6, VA_SS
	__EXIT	0

.elseif PTW_CASE == 18
	@@ ---- 018：数据读普通页小页缺失（L2 GPF 选中位=0）⇒ MISSDGPF ----
	@@ L2[0] 由生成器预置为 PTE_DA_GPF_MISS；PTBR 已指向 PT_L1、TLB 已清。
	ARM_FAULT	c18_ok
c18_fault:
	LDV	rd5, VA_PF
c18_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	1, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	2, rd6, PTW_MISSDGPF
	READ_INFO	rd6
	__VERIFY_RD	3, rd6, VA_PF
	__EXIT	0

.elseif PTW_CASE == 19
	@@ ---- 019：取指超页缺失（L1 P=0、SP=1）⇒ MISSISP ----
	EDIT_L1	SS_L1, PTE_SUPER_MISS
	INVAL_ALL
	ARM_FAULT	c19_ok
	set.rb	rb4, VA_SS
	set.rd	rd6, 0
c19_fault:
	jump	[rb4, rd6, 0]
c19_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	1, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	2, rd6, PTW_MISSISP
	READ_INFO	rd6
	__VERIFY_RD	3, rd6, VA_SS
	__EXIT	0

.elseif PTW_CASE == 20
	@@ ---- 020：取指超页小页缺失（SPF 选中位=0）⇒ MISSISPF ----
	EDIT_L1	SS_L1, PTE_SUPER_FRAG_MISS
	INVAL_ALL
	ARM_FAULT	c20_ok
	set.rb	rb4, VA_SS
	set.rd	rd6, 0
c20_fault:
	jump	[rb4, rd6, 0]
c20_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	1, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	2, rd6, PTW_MISSISPF
	READ_INFO	rd6
	__VERIFY_RD	3, rd6, VA_SS
	__EXIT	0

.elseif PTW_CASE == 21
	@@ ---- 021：取指普通页小页缺失（L2 GPF 选中位=0）⇒ MISSIGPF ----
	ARM_FAULT	c21_ok
	set.rb	rb4, VA_PF
	set.rd	rd6, 0
c21_fault:
	jump	[rb4, rd6, 0]
c21_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	1, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	2, rd6, PTW_MISSIGPF
	READ_INFO	rd6
	__VERIFY_RD	3, rd6, VA_PF
	__EXIT	0

.elseif PTW_CASE == 22
	@@ ---- 022：monitor 连续进入两次（MALIGN 后 ILLI）----
	@@ 判据：`sdd/spec/DADAO-12` 第 3/4 步（计数 + cg4/cg5 入口记录/出口意图）、
	@@ （`escape` 取 cg5 rc3、cg7 rc5 递增）。自装 cfx_hmon 的 hypv 向量
	@@ （当前 cfx = 3 ⇒ self 写），处理程序按 cause 选记录槽后 `escape` 回
	@@ `cause_ip + 4`。记录区与 QEMU/gem5 载体同址（VA 0x2_0000 → PA 0x2700_0000）。
	set.rb	rb7, FRAME_REC
	@@ 基线：cfx_hmon cg7 rc2/rc3/rc5 与 cg15 rc2
	cfx2rd	cfx_hmon, cg7, rc2, rd21
	st.o	rd21, [rb7, 0x200]
	cfx2rd	cfx_hmon, cg7, rc3, rd21
	st.o	rd21, [rb7, 0x208]
	cfx2rd	cfx_hmon, cg7, rc5, rd21
	st.o	rd21, [rb7, 0x210]
	cfx2rd	cfx_hmon, cg15, rc2, rd21
	st.o	rd21, [rb7, 0x218]
	set.rd	rd21, FRAME_MASK
	cfx2rc	cfx_hmon, cg15, rc2, rd21
	set.rb	rb8, frame_hnd22
	rb2rd	rd21, rb8, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd21	@@ hypv 向量 = 本 case 的处理程序
	@@ 第一次：8 字节读地址未自然对齐 ⇒ MALIGN（`SimRISC-01`；CFXMEM 的
	@@ cause_ip 已由本文件 015 的对比面断言）
	set.rb	rb8, FRAME_REC
c22_fault1:
	ld.o	rd5, [rb8, 1]
	@@ 第二次：`trap` 到 reserved cfxha（6 = 保留集合最小值）⇒ ILLI（一））
c22_fault2:
	trap	cfx6, 0x0123
	set.rb	rb7, FRAME_REC			@@ 处理程序用过 rb7（槽），重新装载
	@@ ---- 第一次帧（cg4 rc0–rc5 + cg5 rc0–rc3）----
	__VERIFY_MEM	1, FRAME_REC, 0x00, 3
	__VERIFY_MEM	2, FRAME_REC, 0x08, DELIVERY_CFX
	__VERIFY_MEM	3, FRAME_REC, 0x10, c22_fault1
	__VERIFY_MEM	4, FRAME_REC, 0x18, FRAME_MASK
	__VERIFY_MEM	5, FRAME_REC, 0x20, CAUSE_MALIGN
	__VERIFY_MEM	6, FRAME_REC, 0x28, FRAME_REC + 1
	__VERIFY_MEM	7, FRAME_REC, 0x30, 3
	__VERIFY_MEM	8, FRAME_REC, 0x38, DELIVERY_CFX
	__VERIFY_MEM	9, FRAME_REC, 0x40, c22_fault1
	__VERIFY_MEM	10, FRAME_REC, 0x48, FRAME_MASK
	@@ ---- 第二次帧 ----
	__VERIFY_MEM	11, FRAME_REC + 0x80, 0x00, 3
	__VERIFY_MEM	12, FRAME_REC + 0x80, 0x08, DELIVERY_CFX
	__VERIFY_MEM	13, FRAME_REC + 0x80, 0x10, c22_fault2
	__VERIFY_MEM	14, FRAME_REC + 0x80, 0x18, FRAME_MASK
	__VERIFY_MEM	15, FRAME_REC + 0x80, 0x20, CAUSE_ILLI
	__VERIFY_MEM	16, FRAME_REC + 0x80, 0x30, 3
	__VERIFY_MEM	17, FRAME_REC + 0x80, 0x38, DELIVERY_CFX
	__VERIFY_MEM	18, FRAME_REC + 0x80, 0x40, c22_fault2
	@@ ---- 计数：两次 cause 均 ≠ CFXTRAP（MALIGN；reserved trap 归 ILLI）⇒
	@@ excp_sync_num +2；trap_num 不变；escape +2 ----
	cfx2rd	cfx_hmon, cg7, rc3, rd21
	ld.o	rd22, [rb7, 0x208]
	add.si	rd22, 2
	__VERIFY_EQ_RD	19, rd21, rd22
	cfx2rd	cfx_hmon, cg7, rc2, rd21
	ld.o	rd22, [rb7, 0x200]
	__VERIFY_EQ_RD	20, rd21, rd22
	cfx2rd	cfx_hmon, cg7, rc5, rd21
	ld.o	rd22, [rb7, 0x210]
	add.si	rd22, 2
	__VERIFY_EQ_RD	21, rd21, rd22
	@@ 还原 monitor 的 cg15 rc2 与固件入口向量
	ld.o	rd21, [rb7, 0x218]
	cfx2rc	cfx_hmon, cg15, rc2, rd21
	set.rb	rb8, HMON_BASE
	rb2rd	rd21, rb8, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd21
	__EXIT	0

.elseif PTW_CASE == 23
	@@ ---- 023：嵌套进入（外层 PTWFAULT，处理程序中触发内层 CFXTRAP）----
	@@ 判据：单帧 + 「异常嵌套由软件解决」（软件快照、LIFO 恢复）、
	@@ 逐层 `escape`。处理程序可重入：按 cause_id 区分内外层。
	set.rb	rb7, FRAME_REC
	cfx2rd	cfx_hmon, cg7, rc2, rd21
	st.o	rd21, [rb7, 0x200]
	cfx2rd	cfx_hmon, cg7, rc3, rd21
	st.o	rd21, [rb7, 0x208]
	cfx2rd	cfx_hmon, cg7, rc5, rd21
	st.o	rd21, [rb7, 0x210]
	cfx2rd	cfx_hmon, cg15, rc2, rd21
	st.o	rd21, [rb7, 0x218]
	set.rd	rd21, FRAME_MASK
	cfx2rc	cfx_hmon, cg15, rc2, rd21
	set.rb	rb8, frame_hnd23
	rb2rd	rd21, rb8, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd21
	@@ 外层：未映射 VA1 的数据读 ⇒ PTWFAULT
	set.rb	rb8, VA1
c23_fault:
	ld.o	rd5, [rb8, 0]
	set.rb	rb7, FRAME_REC			@@ 处理程序用过 rb7，重新装载
	@@ 回到 body 的见证（外层 `escape` 的落点 = c23_fault + 4）
	set.rd	rd21, 1
	st.o	rd21, [rb7, 0x300]
	@@ ---- 外层快照（处理程序在触发内层前抄下）----
	__VERIFY_MEM	1, FRAME_REC, 0x00, 3
	__VERIFY_MEM	2, FRAME_REC, 0x08, DELIVERY_CFX
	__VERIFY_MEM	3, FRAME_REC, 0x10, c23_fault
	__VERIFY_MEM	4, FRAME_REC, 0x18, FRAME_MASK
	__VERIFY_MEM	5, FRAME_REC, 0x20, CAUSE_PTWFAULT
	__VERIFY_MEM	6, FRAME_REC, 0x28, VA1
	__VERIFY_MEM	7, FRAME_REC, 0x30, 3
	__VERIFY_MEM	8, FRAME_REC, 0x38, DELIVERY_CFX
	__VERIFY_MEM	9, FRAME_REC, 0x40, c23_fault
	@@ ---- 硬件只有单帧：body 看到的 cg4 是内层（CFXTRAP）的现场 ----
	cfx2rd	cfx_hmon, cg4, rc4, rd21
	__VERIFY_RD	10, rd21, CAUSE_CFXTRAP
	cfx2rd	cfx_hmon, cg4, rc3, rd21
	__VERIFY_RD	11, rd21, h23_trap
	@@ ---- 计数：外层同步 +1、内层 trap +1、逐层 escape +2 ----
	cfx2rd	cfx_hmon, cg7, rc3, rd21
	ld.o	rd22, [rb7, 0x208]
	add.si	rd22, 1
	__VERIFY_EQ_RD	12, rd21, rd22
	cfx2rd	cfx_hmon, cg7, rc2, rd21
	ld.o	rd22, [rb7, 0x200]
	add.si	rd22, 1
	__VERIFY_EQ_RD	13, rd21, rd22
	cfx2rd	cfx_hmon, cg7, rc5, rd21
	ld.o	rd22, [rb7, 0x210]
	add.si	rd22, 2
	__VERIFY_EQ_RD	14, rd21, rd22
	@@ ---- 无帧丢失：外层落点被真正执行 ----
	__VERIFY_MEM	15, FRAME_REC, 0x300, 1
	ld.o	rd21, [rb7, 0x218]
	cfx2rc	cfx_hmon, cg15, rc2, rd21
	set.rb	rb8, HMON_BASE
	rb2rd	rd21, rb8, 1
	cfx2rc	cfx_hmon, cg3, rc15, rd21
	__EXIT	0

.elseif PTW_CASE == 24
	@@ ---- 024：数据 warm→missing 普通页小页缺失 ----
	@@ L2[0] 由生成器预置为 PTE_DA_GPF_WARM_MISS（仅缺失片段 2）。
	set.rd	rd5, MARK1
	STV	rd5, VA_DA_PW		@@ 存在片段 1 的 marker
	@@ 预热：存在片段 1 正常读（不触发异常）
	ARM_FAULT	c24_warm_after
	LDV	rd5, VA_PW
c24_warm_after:
	READ_CAUSE	rd6
	__VERIFY_RD	1, rd6, 0
	__VERIFY_RD	2, rd5, MARK1
	@@ 第一次读缺失片段 2 ⇒ PTWFAULT + MISSDGPF + info/ip
	ARM_FAULT	c24_miss1_after
	set.rb	rb4, VA_PM
c24_miss1:
	ld.o	rd6, [rb4, 0]
c24_miss1_after:
	READ_CAUSE	rd5
	__VERIFY_RD	3, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	4, rd6, PTW_MISSDGPF
	READ_INFO	rd6
	__VERIFY_RD	5, rd6, VA_PM
	READ_IP		rd6
	__VERIFY_RD	6, rd6, c24_miss1
	@@ 第二次读缺失片段 2 仍须触发
	ARM_FAULT	c24_miss2_after
	set.rb	rb4, VA_PM
c24_miss2:
	ld.o	rd6, [rb4, 0]
c24_miss2_after:
	READ_CAUSE	rd5
	__VERIFY_RD	7, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	8, rd6, PTW_MISSDGPF
	READ_INFO	rd6
	__VERIFY_RD	9, rd6, VA_PM
	READ_IP		rd6
	__VERIFY_RD	10, rd6, c24_miss2
	@@ 故障后存在片段 1 仍可读
	ARM_FAULT	c24_warm2_after
	LDV	rd6, VA_PW
c24_warm2_after:
	READ_CAUSE	rd5
	__VERIFY_RD	11, rd5, 0
	__VERIFY_RD	12, rd6, MARK1
	__EXIT	0

.elseif PTW_CASE == 25
	.set	PTW_HAVE_DA, 1		@@ 下文 `.ptda`/`.ptda_m` 段的开关
	@@ ---- 025：取指 warm→missing 普通页小页缺失 ----
	@@ `.ptda` 的首 stub 预热存在片段 1、写 DB 后跳到缺失片段 2；
	@@ `.ptda` 的第二 stub（+0x100）写 DB 后经 rb6 返回；`.ptda_m` 是缺失片段
	@@ guard（被错取即 `__EXIT 0x41`）。
	ARM_FAULT	c25_fault_after
	set.rb	rb8, VA_PW
	set.rd	rd6, 0
c25_jump1:
	jump	[rb8, rd6, 0]
c25_fault_after:
	READ_CAUSE	rd5
	__VERIFY_RD	1, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	2, rd6, PTW_MISSIGPF
	READ_INFO	rd6
	__VERIFY_RD	3, rd6, VA_PM
	READ_IP		rd6
	__VERIFY_RD	4, rd6, VA_PM
	@@ 预热片段已执行（DB 写入 MARK1）
	set.rb	rb8, VA_DB
	ld.o	rd6, [rb8, 0]
	__VERIFY_RD	5, rd6, MARK1
	@@ 故障后存在片段 1 仍可执行：取同片段第二个 stub 并返回 body
	ARM_FAULT	c25_warm2_after
	set.rb	rb8, VA_PW2
	set.rd	rd6, 0
	set.rb	rb6, c25_warm2_after
c25_jump2:
	jump	[rb8, rd6, 0]
c25_warm2_after:
	READ_CAUSE	rd5
	__VERIFY_RD	6, rd5, 0
	set.rb	rb8, VA_DB
	ld.o	rd6, [rb8, 0]
	__VERIFY_RD	7, rd6, MARK2
	__EXIT	0

.elseif PTW_CASE == 26
	@@ ---- 026：L1 PTE 物理地址越出 PA RAM/BootROM 窗口 ----
	@@ PTBR 指向窗外的 L1 基址；VA 的 L1 索引使失败 PTE PA = OOB_L1_PTE_PA。
	set.rd	rd6, OOB_PTBR
	cfx2rc	cfx_ptw, cg9, rc0, rd6
	INVAL_ALL
	ARM_FAULT	c26_ok
	set.rb	rb4, OOB_L1_VA
c26_fault:
	ld.o	rd5, [rb4, 0]
c26_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	1, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	2, rd6, PTW_PTWACCERR
	READ_INFO	rd6
	__VERIFY_RD	3, rd6, OOB_L1_PTE_PA
	READ_IP		rd6
	__VERIFY_RD	4, rd6, c26_fault
	__EXIT	0

.elseif PTW_CASE == 27
	@@ ---- 027：L2 PTE 物理地址越出 PA RAM/BootROM 窗口 ----
	@@ L1[0] 指向窗外的 L2 表基址；VA 的 L2 索引使失败 PTE PA = OOB_L2_PTE_PA。
	EDIT_L1	0, PTE_OOB_L2_TABLE
	INVAL_ALL
	ARM_FAULT	c27_ok
	set.rb	rb4, OOB_L2_VA
c27_fault:
	ld.o	rd5, [rb4, 0]
c27_ok:
	READ_CAUSE	rd5
	__VERIFY_RD	1, rd5, CAUSE_PTWFAULT
	READ_DETAIL	rd6
	__VERIFY_RD	2, rd6, PTW_PTWACCERR
	READ_INFO	rd6
	__VERIFY_RD	3, rd6, OOB_L2_PTE_PA
	READ_IP		rd6
	__VERIFY_RD	4, rd6, c27_fault
	__EXIT	0

.else
	.error	"PTW_CASE must be 1..13, 15..27"
.endif

	@@ 015 的 stub：镜像装到 PA `STUB_PA`（`.ptstub` 段），经超页映射成
	@@ `STUB_VA` 后**取指**执行；两条触发指令各 4 字节（`SimRISC-00` 定长指令），
	@@ 偏移由标号差给出（不写死 4）。
	.section .ptstub, "ax"
.ifdef PTW_HAVE_STUB
stub_base:
	trap	cfx6, 0			@@ +0：reserved cfxha ⇒ ILLI，info = 本指令编码
stub_ld:
	ld.o	rd5, [rb4, 0]		@@ +4：reserved cfx 的普通 ld ⇒ CFXMEM
	__EXIT	0x41			@@ +8：两条都没触发 ⇒ 判红
	.equ	STUB_LD_OFF, stub_ld - stub_base
.endif
	.text

	@@ 024/025 的 warm→missing 取指 stub（PA = DA + 片段偏移）
	.section .ptda, "ax"
.ifdef PTW_HAVE_DA
ptw_warm_frag:
	set.rb	rb4, VA_DB
	set.rd	rd5, MARK1
	st.o	rd5, [rb4, 0]
	set.rb	rb4, VA_PM
	set.rd	rd5, 0
	jump	[rb4, rd5, 0]		@@ 预热后跳到缺失片段 ⇒ fetch fault
	.org	0x100
ptw_warm2_frag:
	set.rb	rb4, VA_DB
	set.rd	rd5, MARK2
	st.o	rd5, [rb4, 0]
	jump	[rb6, rd0, 0]		@@ 返回 body 的 c25_warm2_after
.endif
	.section .ptda_m, "ax"
.ifdef PTW_HAVE_DA
ptw_miss_guard:
	__EXIT	0x41			@@ 缺失片段被错取 ⇒ 判红
.endif
	.text

	@@ 放行块（cfx_hmon/hypv 下把 cfx_ptw 的 hypv 源掩码打开）
	.balign 4
perm_mon:
	PERM_OPEN	cfx_ptw
	PERM_MON_CLOSE

	@@ ------------------------------------------------------------------
	@@ 022/023 的处理程序（自装在 cfx_hmon 的 hypv 向量上；只经异常进入）
	@@ ------------------------------------------------------------------
	.balign	4
frame_hnd22:
	cfx2rd	cfx_hmon, cg4, rc4, rd20	@@ cause_id
	set.rd	rd21, CAUSE_ILLI
	xor.o	rd22, rd20, rd21
	set.rb	rb7, FRAME_REC			@@ MALIGN 槽
	br.nz	{rd22}?, [rb0, 1f]
	set.rb	rb7, FRAME_REC + 0x80		@@ ILLI 槽
1:
	FRAME_SAVE rb7
	cfx2rd	cfx_hmon, cg4, rc3, rd21	@@ cause_ip
	add.si	rd21, 4
	cfx2rc	cfx_hmon, cg5, rc3, rd21
	escape	cfx_hmon
	swym	0

	.balign	4
frame_hnd23:
	cfx2rd	cfx_hmon, cg4, rc4, rd20
	set.rd	rd21, CAUSE_CFXTRAP
	xor.o	rd22, rd20, rd21
	br.z	{rd22}?, [rb0, h23_inner]	@@ 内层 = CFXTRAP
	@@ 外层：先快照，再触发内层
	set.rb	rb7, FRAME_REC
	FRAME_SAVE rb7
h23_trap:
	trap	cfx_hmon, 0x0123		@@ 内层进入（CFXTRAP）
	@@ 内层已逐层 `escape` 回到此处：证明返回精确 + escape 计数
	cfx2rd	cfx_hmon, cg7, rc5, rd21
	ld.o	rd22, [rb7, 0x210]
	add.si	rd22, 1
	__VERIFY_EQ_RD	1, rd21, rd22
	@@ 恢复外层出口意图（rc3 = cause_ip + 4）并返回 body
	ld.o	rd21, [rb7, 0x30]
	cfx2rc	cfx_hmon, cg5, rc0, rd21
	ld.o	rd21, [rb7, 0x38]
	cfx2rc	cfx_hmon, cg5, rc1, rd21
	ld.o	rd21, [rb7, 0x48]
	cfx2rc	cfx_hmon, cg5, rc2, rd21
	ld.o	rd21, [rb7, 0x40]
	add.si	rd21, 4
	cfx2rc	cfx_hmon, cg5, rc3, rd21
	escape	cfx_hmon
	swym	0
h23_inner:
	@@ 内层帧（第二次进入覆盖了 cg4/cg5）
	cfx2rd	cfx_hmon, cg4, rc0, rd21
	__VERIFY_RD	2, rd21, 3
	cfx2rd	cfx_hmon, cg4, rc1, rd21
	__VERIFY_RD	3, rd21, 3
	cfx2rd	cfx_hmon, cg4, rc3, rd21
	__VERIFY_RD	4, rd21, h23_trap
	cfx2rd	cfx_hmon, cg4, rc2, rd21
	__VERIFY_RD	5, rd21, FRAME_MASK_ENTRY
	cfx2rd	cfx_hmon, cg5, rc3, rd21
	__VERIFY_RD	6, rd21, h23_trap
	@@ 内层返回只改 rc3：cg5 rc0/rc1/rc2 仍是入口复制值（prev mode/prev
	@@ cfx/prev mask），保持当前 cfx = monitor。写外层 rc1 会让内层 `escape`
	@@ 提前回到 body 的 cfx（cfx_power 交付时即 CFXESC）。
	set.rb	rb8, h23_trap + 4
	rb2rd	rd21, rb8, 1
	cfx2rc	cfx_hmon, cg5, rc3, rd21
	escape	cfx_hmon
	swym	0
