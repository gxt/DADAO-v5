# m19-chipyard-042: chipyard Tiny 仿真 `cfxtrap_deny_cfxperm` 挂起定位（030/036 交互）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-030`、`m19-chipyard-036`、`m19-chipyard-029`（v9 基线）
**可并行分片**：是（先只读/A-B；修复前不与 038/039/041 同文件）
**预估**：2–4 h
**档位**：大改（若需修 RTL/固件，复核 ≤60 min）
**状态**：待开始
**派发条件**：无（先分析；修 RTL 前与 038/039/041 串行）

## 背景（ISS-m19-008）

merged master（030 semihosting 单形态 + 036 rearm 复位态）的 chipyard Tiny 仿真：

- `cfxtrap_deny_cfxperm` 单独跑 **rc=1**、`no SYS_EXIT line`、8,000,001 cycles 后 `TestDriver $stop`
- 同镜像在**板上**（015 rearm 275/275）PASS
- 029 v9 分支与「master+030/036、不带 029 delta」的基线 sim **同镜像同失败**（readback fnv1a64 `46560853…`）⇒ 非 029 回归
- 疑点：036 的 hmon 入口自复位/`+0x78` 请求字 与 030 的 mailbox semihosting 交互

## 目标

1. 在 029 私有/共享 sim 上复现；用 A/B 隔离：master、去掉 036、去掉 030、036+030；确认引入点。
2. 定位到具体 RTL/固件交互（hmon 入口钩子、请求字、cfx 掩码、mailbox 应答/时序）。
3. 最小修复（不得改 ABI/契约语义）；若改固件/BootROM，按流程重建 canonical/共享 sim。
4. 回归：`cfxtrap_deny_cfxperm` PASS、`cfxreg_deny`/`escape_ciii` 链、58/58、`check_tiny_hmon` 306、`check-idl` 275；必要时板级复测 13 例。
5. 关闭 `ISS-m19-008`；结论写任务书（≤30 行）。

## 验收（逐条贴真实 rc/输出）

1. A/B 表（4 组合）与引入点；修复前后 rc/cycles/console。
2. **可达 FAIL**：去掉修复 ⇒ 挂起重现；还原回绿。
3. 回归全套；若改固件附 canonical md5 / sim 重建。
4. 不改 spec 正文/不升版本号/不提交 git；完成区 ≤30 行。

## 约束

独立 worktree + 私有源树；先只读分析，修 RTL 前与 038/039/041 串行；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。
