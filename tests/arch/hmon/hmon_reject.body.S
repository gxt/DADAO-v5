@@ tests/arch/hmon/hmon_reject.body.S — `arch-hmon-002` 的测试 body（m22-testcases-003）
@@
@@ **只跑 hmon（hypv）**：本 case 逐条触发同步异常（`CFXREG`），而 step5 链在
@@ supv/user 下没有同步异常处理程序 ⇒ 只能在 hypv 跑；排除原因见
@@ `tests/arch/modes.yaml`。
@@
@@ 观测面（`DADAO-12` §3.4–§3.8 / §4.4）：保留 rc 的读、HW/RO 或只读寄存器的
@@ 写都必须 ⇒ `CFXREG`（cause_id = `1 << 2`，`contract-see`）：
@@
@@   槽 0  cfx_id（对照：被拒的访问不改变标识）
@@   槽 1  `cg3 rc4` 读（rc4–rc11 保留）
@@   槽 2  `cg3 rc13` 读（保留）
@@   槽 3  `cg3 rc16` 读（rc16–rc63 保留）
@@   槽 4  `cg4 rc6` 读（cg4 rc6–rc63 保留）
@@   槽 5  `cg4 rc0` 写（HW/RO，写 ⇒ CFXREG）
@@   槽 6  `cg5 rc4` 读（cg5 rc4–rc63 保留）
@@   槽 7  `cg6 rc0` 写（cg6 全部只读）
@@   槽 8  `cg7 rc7` 读（cg7 rc7–rc47 保留）
@@   槽 9  `cg15 rc3` 读（cfx_hmon 专有面保留）
@@   槽 10 `cg8 rc1` 读（cfx_hmon 专有面保留）
@@   槽 11 cfx_id（被拒的写没有改到标识）
@@
@@ 故障观察：QEMU 的 step5 hmon 把 `excp_cause_id` 写进 `FAULT_RECORD`
@@ （`machine-vast.inc`）并从 `cause_ip + 4` 复位；本 body 每例先清槽、触发、
@@ 再读槽（与 `tests/arch/time/time_reject.body.S` 同源）。
@@
@@ 寄存器约定：body 用 rd5/rd6、rb20（fault-record 基址）；环境保留 rb1 = 栈、
@@ rb6 = 退出例程、rb30 = 签名写指针。

	.include "machine-vast.inc"
	.include "signature.inc"

	.section .bodycode,"ax",@progbits
	.globl	test_body
test_body:
	SIG_BEGIN ENV_SIG_BUF, ENV_SIG_SLOTS
	set.rb	rb20, FAULT_RECORD

	@@ 槽 0：cfx_id（对照）
	cfx2rd	cfx_hmon, cg7, rc0, rd5
	SIGUPD	rd5

	@@ 槽 1：cg3 rc4（保留）读 ⇒ CFXREG
	st.o	rd0, [rb20, 0]
	cfx2rd	cfx_hmon, cg3, rc4, rd6
	ld.o	rd5, [rb20, 0]
	SIGUPD	rd5

	@@ 槽 2：cg3 rc13（保留）读
	st.o	rd0, [rb20, 0]
	cfx2rd	cfx_hmon, cg3, rc13, rd6
	ld.o	rd5, [rb20, 0]
	SIGUPD	rd5

	@@ 槽 3：cg3 rc16（保留上界）读
	st.o	rd0, [rb20, 0]
	cfx2rd	cfx_hmon, cg3, rc16, rd6
	ld.o	rd5, [rb20, 0]
	SIGUPD	rd5

	@@ 槽 4：cg4 rc6（保留）读
	st.o	rd0, [rb20, 0]
	cfx2rd	cfx_hmon, cg4, rc6, rd6
	ld.o	rd5, [rb20, 0]
	SIGUPD	rd5

	@@ 槽 5：cg4 rc0（HW/RO）写 ⇒ CFXREG
	st.o	rd0, [rb20, 0]
	set.rd	rd6, 0
	cfx2rc	cfx_hmon, cg4, rc0, rd6
	ld.o	rd5, [rb20, 0]
	SIGUPD	rd5

	@@ 槽 6：cg5 rc4（保留）读
	st.o	rd0, [rb20, 0]
	cfx2rd	cfx_hmon, cg5, rc4, rd6
	ld.o	rd5, [rb20, 0]
	SIGUPD	rd5

	@@ 槽 7：cg6 rc0（RO）写 ⇒ CFXREG
	st.o	rd0, [rb20, 0]
	set.rd	rd6, 0
	cfx2rc	cfx_hmon, cg6, rc0, rd6
	ld.o	rd5, [rb20, 0]
	SIGUPD	rd5

	@@ 槽 8：cg7 rc7（保留）读
	st.o	rd0, [rb20, 0]
	cfx2rd	cfx_hmon, cg7, rc7, rd6
	ld.o	rd5, [rb20, 0]
	SIGUPD	rd5

	@@ 槽 9：cg15 rc3（保留）读
	st.o	rd0, [rb20, 0]
	cfx2rd	cfx_hmon, cg15, rc3, rd6
	ld.o	rd5, [rb20, 0]
	SIGUPD	rd5

	@@ 槽 10：cg8 rc1（保留）读
	st.o	rd0, [rb20, 0]
	cfx2rd	cfx_hmon, cg8, rc1, rd6
	ld.o	rd5, [rb20, 0]
	SIGUPD	rd5

	@@ 槽 11：cfx_id 仍为 cfx_hmon
	cfx2rd	cfx_hmon, cg7, rc0, rd5
	SIGUPD	rd5

	@@ 收尾交给环境（rb6 = env_finish）
	jump	[rb6, rd0, 0]
