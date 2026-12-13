# m22-gem5-004: Vast FS Minor 时序/周期口径与门控接入

**模块**：gem5
**项目里程碑**：M22
**依赖**：`m22-gem5-003`（已验证：Vast FS Minor 功能对拍通过）
**可并行分片**：否（`sim/gem5` 单写者）
**预估**：8–16 h
**档位**：中改（模型口径 + 门控，复核 ≤40 min）
**状态**：待开始
**派发条件**：`m22-gem5-003` 已验证

## 背景

- `ADR-0068` D5①：Minor 走两阶段 on，访存类表值清零（避免 LSQ 真实往返 + 表值双重计费）；D5② 仍待用户确认（非访存表值是否继续 `extraExecLatency`）。
- `fs.py` 目前对 `--cpu-type minor --wuming-cycles` 显式拒绝（钩子是 TimingSimple 的 `advanceInst`）；Minor 的周期只能来自流水线/LSQ 本身的 `numCycles`。
- Vast×Minor 尚未进入 L2/L3 的 gem5 采样（当前只有 `gem5-fs-timing` 等）。

## 目标

1. 周期口径：确认 Minor×Vast 下访存类表值已清零；非访存表值按 D5② 的既有默认（不新增裁定）处理；输出 `numCycles`、每指令比值与分布，不设逐拍阈值。
2. 与 RTL 的对照：同一组代表用例，给 Vast Minor / Vast RTL 的每指令或每循环拍数**比值**；只报告，不把 gem5 数字当频率判据（D6）。
3. 门控接入：把 Vast FS Minor 接入 L2/L3 的 gem5 采样单元（或明确的按需目标，不进 L2/L3 时写明理由）；更新 `sim/gem5/README.md` 与相关脚本。
4. 文档：`ADR-0068` D4 修订已含 Vast；本件只补 D5② 的现状说明（不替用户裁定）。
5. 可达 FAIL ≥1 路：把访存类表值恢复为非零 ⇒ 周期比值出现双重计费（断言红）；还原后绿（`cp`+md5）。
6. 门控：gem5 补丁集/门控 rc=0；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. 周期口径：清零开关/钩子的实际路径；`numCycles`/每指令比值样本（≥3 个用例）。
2. 对照：Vast Minor vs Vast RTL 的比值与分布；说明不是逐拍相等判据。
3. 门控：L2/L3 采样单元或按需目标的命令与 rc；README 更新位置。
4. 可达 FAIL（见目标 5），注入/还原 `cp`+md5。
5. 不回归：Vast Atomic/Tiny Minor 的既有单元不变。
6. 门控 rc=0；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；gem5 用 `private_source.sh gem5 m22-gem5-004`；补丁只 `make_patch`。
- 不改 ISA/ABI/spec/contracts；不改 RTL；不设逐拍阈值；不替用户确认 D5②。
- `m22-chipyard-011` 已重标 `sdd/data/wuming-cycles.yaml`；本任务须确认 gem5 的 C++ 周期表（若消费该 YAML）同步重生成，避免 011 遗留的旧表。
- 代码/注释不新增任务号；完成区不写运行期路径。

## 待裁定

- Vast FS Minor 是否进 L2/L3 常驻采样，还是只做按需目标（取决于运行时长）；默认先进按需目标，给出耗时数据。
- D5② 非访存表值口径仍待用户确认，本件只记录现状。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
