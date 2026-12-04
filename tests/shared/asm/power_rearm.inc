@@ power_rearm.inc — FPGA 多放核（m19-chipyard-025 / spec/Kaiwu §5.5、§6.2.1）
@@
@@ runtime（crt0 / semihost_tohost 终端出口）完成 SYS_EXIT 并落定结果后，回
@@ 放核轮询等待下一例：把 `rb3` 置为 `POWER_REARM_MAGIC`，再跳到复位向量
@@ `RESET_PC`。cfx_power 在 `_start` 的第一条比较 `rb3`（硬件复位值 0）：
@@   * 不等于 magic ⇒ **首次放核**：照常校验镜像表，随后接受「VERSION==1 且
@@     MAILBOX==magic」（仿真 loader 可在 CPU 启动前预写握手，故首次不要求撤销边沿）；
@@   * 等于 magic ⇒ **一例返回后的再次放核**：重新校验镜像表后，先等 MAILBOX
@@     非 magic（宿主撤销边沿），才接受其后重写的 magic 作为下一次提交。
@@ 这样仿真（首次、预写握手）与板级（多次、撤销边沿）都满足 spec，且
@@ 「不撤销 MAILBOX ⇒ 第二例不启动」仍成立。
.ifndef	POWER_REARM_MAGIC
	.equ	POWER_REARM_MAGIC, 0x524541524d	@@ "REARM"（48 位，非 0）
.endif
