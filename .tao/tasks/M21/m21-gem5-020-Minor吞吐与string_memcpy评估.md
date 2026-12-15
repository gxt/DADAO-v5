# m21-gem5-020: Minor 吞吐评估（string_memcpy/--num-threads，ISS-m21-009）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-019`（同组件串行，合入后）；gem5 SE 基线（`m21-gem5-017`）
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：8–12 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树）

## 背景（ISS-m21-009）

`functional/string_memcpy` 在 64 上下文下 atomic 72 s vs Minor >180 s；已知记录为“并入 Minor `--num-threads`/吞吐评估，不单立缺陷”。需查明差距来自工作负载并行度/调度还是 Minor 流水线/内存模型，给出评估与最小修复/结论。

## 目标

1. 复现 `functional/string_memcpy`（与相关 64 线程用例）atomic vs Minor 的墙钟/模拟拍数/并发上下文；测量 `--num-threads` 与负载并行度的影响，定位差距来源（Minor 调度/fetch、内存系统、SE 锁/系统调用、统计口径等）。
2. 给出可复现的测量报告与结论；若为可修的结构性瓶颈，按最小改动修复并回归；若为预期行为/非缺陷，写清判据并关闭 issue（该处置需 reviewer/主会话确认）。
3. 不改 ISA/契约语义；不改 `sdd/`；只改 `sim/gem5/patches/**`（如需）+ `sim/gem5/series`/`changelog.md` + 任务书；测试/证据脚本落运行期证据目录。

## 验收

1. 复现基线（atomic 72 s / Minor >180 s 现场确认或用时说明）与根因定位表（墙钟/模拟拍数/上下文并发/线程参数）。
2. 若改代码：回归 gem5 SE/FS 代表集与既有吞吐探针不回退；注入（关修复/改回）⇒ 测量或断言红，`cp`+md5 还原绿；若不改代码：给出明确的“非缺陷/预期”证据与后续建议。
3. 门控：私有 gem5 树 `check-patch-tree --source-state gem5` OK、全量 patch-tree 0 problem、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`sdd/` 0 改；未提交/未 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据固定运行期证据目录 `run.sh`（含复现/测量/回归/注入/门控）、日志与 `*_EXIT`；长跑后台；构建按 gem5 现有流程。

## 约束

- 只改 `sim/gem5/patches/**` + `sim/gem5/series` + `sim/gem5/changelog.md` + 任务书；组件补丁私有树重建/导出；不提交/不 push。
- 测量口径明确（模拟拍数 vs 墙钟、线程数、主机负载）；不编造数字。

## 待裁定

- 无（若需要改 gem5 调度/内存默认参数且影响语义，写本段交主会话/用户）。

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
