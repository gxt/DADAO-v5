# m20-infra-014: 全型号 inst/arch 扫描（时间账 + 缺口清单）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（用现成 runner 与已构建模拟器；节点就绪 `m20-infra-013` 可并行，不影响本件在 907 主控机起步）
**可并行分片**：是（按型号 × corpus；同一机器上串行跑型号，内部并行）
**预估**：4–8 h（夜间跑）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：主控机起步；节点就绪后可按型号迁移

## 背景（用户 2026-11-30 夜间指示）

用户要求：**把 gem5 / chipyard 所有型号的 `tests/inst` 与 `tests/arch` 都跑一遍**，看**是否有遗漏**，并**记录时间**，作为下一步 L2/L3 抽样配额的依据。这不是门控任务：**只测量、只登记，不修实现、不改期望**。

现状（现码）：

- `tests/ee-tiny/run_inst_tiny.py`：支持 `--platforms {chipyard,qemu,gem5}`；`--gem5-args` 可透传（用于 `--cpu-type`）；`--chipyard` 指定仿真器路径（Tiny/Vast 两个二进制）；超时默认 gem5 300 s、chipyard 900 s；`--json-out` 可落逐例数据；
- `tests/arch/run_arch.py`：`--platforms {qemu,gem5,chipyard}`，`--level smoke|full|all`；`PLATFORMS = ("qemu","gem5","chipyard")`；
- 型号：gem5 FS `atomic` / `timing`；chipyard `WumingTinyConfig` / `WumingVastConfig`（Vast 在节点上尚缺，见 `m20-infra-013`）；
- 规模：`tests/inst` 274 镜像（14 册；链例/故障链 645 例）；`tests/arch` 45 例。

## 目标

1. **逐型号 × 逐 corpus 全量跑**（不做抽样，这是本件与 L3 的区别）：
   - `qemu`（基线，用于对照，可只跑一次）；
   - `gem5`：`atomic`、`timing` 两个 CPU 型号；
   - `chipyard`：`WumingTinyConfig`、`WumingVastConfig` 两个型号；
   - corpus：`tests/inst`（274）、`tests/arch`（45，`--level all`）。
2. **记录时间**：每个（型号 × corpus）给总墙钟；每例给单例耗时（或至少 min/median/max + 超时数）；输出 JSON/表格（`--json-out` 优先）。
3. **缺口清单**：逐型号列出**跑不了 / 超时 / 结果不一致**的用例，并给第一现场证据（console 尾、rc、错误行）。「跑不了」必须区分「运行器未接线」与「模型能力缺失」。
4. **结论**：给出「哪一型号在 inst/arch 上有系统性缺口」的判断，以及每型号每轮可负担的抽样条数建议（用实测中位耗时算）。

## 验收（逐条贴真实 rc/输出）

1. 五个「型号（含 qemu 基线）× 2 corpus」的组合全部有结果行；缺任何一格必须写「为何没跑」并给证据，禁止留空。
2. 每格贴：总墙钟、例数、pass/fail/timeout 数、单例耗时分布（min/median/max）。
3. 缺口清单逐条：型号、用例 id、现象、首现场证据行（≤3 行/条）。
4. **枚举对账**：`tests/inst` 实际枚举 274、`tests/arch` 45；每格的「跑了 N 例」与枚举之差必须解释（排除/超时/崩溃分开计）。
5. 计时口径写明：并发数、是否受其它任务干扰（记录跑前 `loadavg` 与 `memory`）；chipyard 并发单独限 8。
6. 不改任何测试/期望/组件；`git status` 只允许任务书与新增报告/数据文件。
7. 证据 `run.sh`（可重跑单格）。

## 约束

独立 worktree（分支 = `m20-infra-014`）；不提交 git；不改 `components/**`、spec/契约、测试期望；发现真缺陷**只登记**（新 issue 用 `ISS-m20-150`–`159`），不自作主张修；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；跑批用 `JOBS=48`（chipyard 单格并发 8），>10 min 必须后台 + PID/日志；跑前查磁盘与负载。
