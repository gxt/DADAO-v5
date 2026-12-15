# m21-gem5-019: Minor-SE 半主机参数块读不到前序 store（ISS-m21-021）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-010`（FS 读方向 pending-store overlay 基线）、`m21-gem5-014`（FS 写方向）、`m21-gem5-012`（SE 侧 retry 机制参考）；与 `m21-chipyard-058` 不同组件，可并行
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：8–12 h（含重建与对拍）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树）

## 背景（ISS-m21-021 事实）

`m22-testcases-014`（fuzz gem5 腿）实证：同一 ELF 在 `--cpu-type minor` 下 `SYS_WRITE` 输出 0 B、`SYS_EXIT` 码恒 0；`--cpu-type timing` 下同一 ELF 输出 24 B / rc=122 正常。组件补丁自述 semihosting **pending-store overlay 只覆盖 FS，SE 侧未做**：SE 半主机在 `DadaoInst::execute()` 经 functional `PortProxy` 读参数块/缓冲区，看不到 Minor store buffer 中尚未提交的 store（`SYS_WRITE` 缓冲区为空；`SYS_EXIT` code 读 0）。与 `ISS-m21-001`（FS 读方向）同源，但 SE 读方向此前无 issue；`ISS-m21-016` 记了 SE 写方向未门控/重复辅助。

`tdd/fuzz` gem5 腿目前暂用 `timing` 规避；本任务修复 Minor-SE 侧语义，使 fuzz gem5 腿可在 Minor 下正常对拍，不阻断现有 fuzz 基线。

## 目标

1. 复现并定位：在私有 gem5 树复现 `--cpu-type minor` SE 半主机读参数块看不到前序 store（`SYS_WRITE`/`SYS_EXIT` 最小例 + fuzz 腿代表例）；标出 read/write 方向缺口与现有 FS overlay 的复用点。
2. 修复方案（最小、Spec-first，不改 ISA/契约语义）：
   - 优先在 SE 半主机访问 guest 内存前做 pending-store overlay（复用/对齐 FS 读方向机制；必要时补写方向与 retry，避免读旧值/丢值）；
   - 处理与 `DadaoMinorCPU`/LSQ 的交互（serialize/retry/overlay 时机），保证 `SYS_EXIT` code、参数块、缓冲区读写正确；
   - 顺带评估 `ISS-m21-016` 的同源项（两套 pending-store 辅助重复、SE 写方向未门控、field trace retry 丢记录）：可在本件最小收敛/登记，不扩大为无关重构。
3. 回归：Minor SE 修复后与 atomic/timing 语义一致；FS 275 Minor 不回归；不改 `sdd/`/`contracts/`；不改 `tdd/fuzz` 现有判据（如有必要只增 minor 腿可选）。

## 验收

1. 最小复现由红转绿：同一 ELF `--cpu-type minor` 的 `SYS_WRITE` 输出字节/QEMU golden 一致、`SYS_EXIT` code 正确；fuzz gem5 腿代表例（含 ISS-021 触发例）Minor 与 QEMU/Golden 一致，不再是 0 B/0。
2. 回归：`--cpu-type atomic/timing/minor` 三 CPU 对代表集一致；FS 275 Minor 不回归（或清楚列出基线 vs 修复差异，含 known-diff 口径）；`m21-gem5-010/012/014` 已修场景不回退。
3. 注入：关闭 SE overlay/改回旧读 ⇒ 最小例或断言红；`cp`+md5 还原并重建 ⇒ 回绿（真实输出/退出码）。
4. 门控：私有 gem5 树 `check-patch-tree --source-state gem5` OK、全量 patch-tree 0 problem、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`sdd/` 零改动；未提交/未 push；完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
5. 证据固定运行期证据目录 `run.sh`（含复现/回归/注入/门控）、日志与 `*_EXIT`；长跑后台；构建按 gem5 现有流程。

## 约束

- 只改 `sim/gem5/patches/**` + `sim/gem5/series`（如需）+ `sim/gem5/changelog.md` + 任务书；不改 `sdd/`、`tdd/` 语义（必要时只加测试脚本/证据）；不提交/不 push。
- 组件补丁用私有 gem5 树重建与导出（`tools/infra/private_source.sh gem5 m21-gem5-019` 或现行等价入口；共享树只读）；`cp`+md5 还原。
- 不改 Minor 流水线/LAZY 语义，不做无关重构；不动 `ISS-m21-016` 以外问题。
- 完成任务后关闭/更新 `ISS-m21-021`（及若一并解决的 `ISS-m21-016`）需按流程用证据确认，不凭记忆关闭。

## 待裁定

- 无（如修复必须改 `DadaoMinorCPU` 结构/契约语义导致大改，写本段由主会话转用户，不擅自扩 scope）。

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
