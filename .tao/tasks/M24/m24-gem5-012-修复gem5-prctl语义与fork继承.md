# m24-gem5-012: 修复 gem5 prctl 语义与 fork 继承

**模块**：gem5
**项目里程碑**：M24
**依赖**：第三轮复审报告第 2 节第 3 项；`m24-gem5-011`（已合入 prctl 子集/LR 清除修复）
**可并行分片**：否（共享 gem5 补丁与测试）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

第三轮复审发现（低）：gem5 `se_workload.cc` 的 `prctl` 模型两处与 Linux 不同：
1. `PR_SET_DUMPABLE` 接受 `arg2 == 2`，Linux 只接受 0 和 1（其余返回 `-EINVAL`）；
2. fork 子进程继承了 `pdeathsig` 与 `childSubreaper`，Linux 不继承（`PR_SET_PDEATHSIG` 在 fork 子进程清零，`PR_SET_CHILD_SUBREAPER` 不被 fork/clone 子进程继承；请核实各 clone/线程/execve 路径的 Linux 语义并只修正确路径，不改 execve 保留语义等合法行为）。

## 目标 / 范围

1. 修复 `sim/gem5/patches/src/arch/dadao/se_workload.cc.patch`（及必要 `process.hh.patch`）：
   - `PR_SET_DUMPABLE` 只接受 0/1，其余 `-EINVAL`；`PR_GET_DUMPABLE` 一致；
   - fork 子进程不继承 `pdeathsig`/`childSubreaper`（初始化清零/false）；核实 clone 线程/进程与 execve 的语义边界，按 Linux 规则处理；不改变其他 prctl 既有子集行为。
2. 新增/扩展现有 gem5 SE 探针/测试（覆盖 `PR_SET_DUMPABLE 2` 返回 `-EINVAL`、0/1 成功；fork 后 `PR_GET_PDEATHSIG`/`PR_GET_CHILD_SUBREAPER` 不继承；必要时 execve 保留对照），期望值独立派生；补丁经 `make_patch` 重导出、`series` 不变、版本不升。
3. 私有源/构建验证 gem5（不写共享源/共享安装根；私有源构建，真实日志/EXIT）：重建 gem5 后运行新增/既有相关探针（独立注入至少 1 路：回退 dumpable 或继承字段→红灯→`cp`+md5 还原重建回绿；禁 git checkout/restore/stash）；门控 `check_patch_tree` 私有源口径、`check-gem5-*`/`make check`（L1；环境红逐行归因）。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主树拒绝 rc=2、变更集口径）；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不改 qemu/llvm/内核/其它组件；不 commit/push。

## 验收标准

1. `PR_SET_DUMPABLE` 0/1 成功、2/其他 `-EINVAL`；fork 子进程 `pdeathsig=0`、`childSubreaper=false`，相关既有 prctl 行为不回归；测试独立实跑通过且注入可达 FAIL→还原回绿。
2. 补丁经 `make_patch` 重导出、`series` 不变、私有源 `check_patch_tree` OK；门控/证据合规。
3. 无 spec/contracts/版本改动、无越界/共享根污染；完成区/自审格式合规。

## 约束

- 允许改：本任务书、`sim/gem5/patches/src/arch/dadao/se_workload.cc.patch`（及必要 gem5 补丁/测试）、`sim/gem5/changelog.md`、相关测试文件、运行期证据目录。
- 不写共享源/构建/安装根；不物理硬件操作；不 commit/push；临时目录按 `AGENTS.md §8`；勿用 `git checkout/restore/stash`/`git add -A`；日志命名规则。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
