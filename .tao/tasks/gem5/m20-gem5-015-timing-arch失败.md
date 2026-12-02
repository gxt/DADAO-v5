# m20-gem5-015: gem5 timing 模式 arch 系统性失败（ISS-154）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-gem5-014`（同组件单写者，等其完成/合并）
**可并行分片**：否
**预估**：1–2 天
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + 节点）

## 问题（ISS-154，P1）

gem5 **timing** 在 arch 上系统性失败：

- `arch-hart-001` slot 95 起 `expected 0x100ac4 actual 0xbad00002`（rc=1）；
- `arch-hart-002` smon/umon slot 32 起 `0xbad00002`/`0xdeadbeef`；
- `time-001/002`、`cache-001..004` 模拟器退出码 125 + “运行模式未观测到”；
- atomic 同用例通过；单例重跑 hart-001 复现 slot 95。

## 目标

1. 先定位 `0xbad00002`/`0xdeadbeef` 来源（timing 模式下某状态未初始化/异常路由/统计槽读取差异），区分“模型 bug”与“探针期望按 timing 口径过期”；给最小单例。
2. 修 gem5 timing 模型（不得用 SKIP/放宽期望掩盖）；若确属探针期望问题，按 spec 重派生 expected 并说明。
3. 复跑 timing 的 hart/time/cache 代表集；atomic 不回归；给真实 rc。
4. 注入：回退修复 ⇒ 原单例红；`cp`+md5 还原 ⇒ 绿。
5. 不改 spec/契约/RTL/linux/qemu；不改 `m20-gem5-012` 的长尾结论。

## 验收

- timing 代表集基线绿；至少一个原失败单例修前红/修后绿；
- `check-patch-tree`（私有树）gem5 段 0；私有树 base+1、`make_patch` 导出；不提交 git；证据 `run.sh`；完成区 ≤30 行。
- 证据含 `0xbad00002` 的根因与修复点。

## 约束

独立 worktree（分支 `m20-gem5-015`，等 gem5-014 合并后从 master 起）；私有 gem5 树；`cp`+md5；节点跑前查磁盘/负载；禁 `pkill -f`；号段 `ISS-m20-600`–`609`。
