# m21-gem5-021: QEMU/gem5 三例执行路径差异（ISS-m21-014）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-019`（同组件串行，合入后）
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树）

## 背景（ISS-m21-014）

QEMU 与 gem5 在 `pthread_cancel`、`pthread_cond_wait-cancel_ignored`、`raise-race` 三例执行路径差异未查（QEMU 退出 0 vs gem5 rc 135）；`m21-gem5-013` 修了 SE MALIGN 投 SIGBUS/BUS_ADRALN 后这 3 例出现已知差异，只登记未分析。

## 目标

1. 对三例逐例对照 QEMU/gem5（含 atomic/timing/minor）退出码、信号、stderr/日志、guest 路径；判断差异是 guest 合法实现相关行为、SE 模拟缺口、还是已知模型差异（`known-diff`/`known-fail` 判据）。
2. 若为 gem5 缺陷：最小修复（可能涉 SE signal/线程/信号投递/地址对齐/日志），保持既有 `m21-gem5-013/014` 修复与回归；若为合法差异：给出判据与 known-diff 登记建议，并按现行 `tdd/`/测试判据确认是否需要更新（不擅自改语义）。
3. 不改 ISA/契约语义；不改 `sdd/`。

## 验收

1. 三例根因/归类表（逐例：QEMU/gem5/atomic/timing/minor 退出码/信号/关键日志/结论），有现场命令与退出码证据。
2. 若改代码：回归代表集（含 SE signal/align 相关）不回归；注入（关修复）红/还原绿；若为 known-diff：给出与 QEMU/gem5 源码/规范一致的判据与登记。
3. 门控：私有 gem5 树 `check-patch-tree --source-state gem5` OK、全量 patch-tree 0 problem、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`sdd/` 0 改；未提交/未 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据固定运行期证据目录 `run.sh`（复现/对照/回归/注入/门控）、日志与 `*_EXIT`。

## 约束

- 只改 `sim/gem5/patches/**` + `sim/gem5/series` + `sim/gem5/changelog.md` + 任务书（测试/证据脚本在运行期证据目录）；不提交/不 push；组件补丁私有树重建/导出。
- 不改 `sdd/`、不改 guest 程序语义；结论以证据为准，不凭记忆。

## 待裁定

- 无（若归为 known-diff 且需改共享测试判据，写本段交主会话确定落点）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
