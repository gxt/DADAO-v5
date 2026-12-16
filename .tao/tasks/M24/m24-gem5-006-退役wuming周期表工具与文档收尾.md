# m24-gem5-006: 退役 wuming-cycle 工具与文档/ADR 收尾

**模块**：gem5
**项目里程碑**：M24
**依赖**：`m24-gem5-005`
**可并行分片**：否
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

前序任务已把测试入口/ longrace 切到 Minor，并在 gem5 内删除 `TimingSimpleCPU` 与 wuming-cycle 消费。本任务完成仓库外围收尾：退役 gem5 侧 wuming-cycle 工具/文档口径、更新 ADR/知识/说明文档、清理引用与受管目录清单，跑最终门控并给出清退汇总。

## 现状更新（005/007 合入后）

- 005 已删除 gem5 `TimingSimpleCPU`、`--wuming-cycles`/`--cycle-table`/`--two-phase`、`extraExecLatency`/`wuming_latency`/`wuming_cycles.{hh,cc}` 补丁；访存时延默认常量 4/2/8；`sim/gem5/patches` 118、shared 已 replay/重建/install-host。
- 007 已同步 `gen_wuming_cycles.py` 的 wuqing 文案与 `docs/gem5-minor-cycle-layering.md` 生成块，并让生成器默认只生成/校验 YAML+docs（不再依赖 gem5 C++ 生成表）；`sdd/data/wuming-cycles.yaml` 仍在。
- 本任务只需完成外围工具/文档/ADR 退役与最终门控；不要重新引入 gem5 wuming-cycle 消费。

## 目标 / 范围

1. **工具退役**：处理仅服务 TimingSimpleCPU/wuming-cycle 的 `sim/tools/gem5/` 资产：
   - `compare_chipyard.py`、`check_swym_atomic.py`、`check_swym.py`、`swym_policy_test.cc`、`gen_wuming_cycles.py` 等逐一核对是否仍被门控/脚本引用；按「gem5 不再维护 wuming-cycle」裁定退役（删除或仅保留 RTL/契约侧生成所需部分，并同步 `.manifests.toml`）。
   - `sdd/data/wuming-cycles.yaml` 与 `docs/core-wuming-cycle-model.md`：保留为 RTL/历史口径或标注 gem5 不再消费（不删契约数据除非明确核到无引用且不违 `sdd/spec`/版本约束）；`gen_wuming_cycles.py` 若仅剩 YAML 生成用途，明确迁/留方案并保持可复现。
   - `sim/tools/gem5/check_minor_cycles.py` / `minor_cycle_audit.py` / `Makefile` `check-gem5-fs-minor`：改为不依赖 wuming-cycle 表的 Minor 周期报告（或若仍读表，须符合「gem5 不再维护 wuming-cycle」口径，明确数据来源）；保留功能可用。
2. **文档/ADR/口径**：
   - `sim/gem5/README.md`、`sim/gem5/gem5-diff-vs-other-isas.md`（标注历史/四组变两组）、`sim/gem5/changelog.md`；
   - `docs/gem5-minor-cycle-layering.md`、`docs/core-wuming-cycle-model.md`、`docs/core-wuqing-microarch.md`（S13–S17 引用）、`docs/TestReports/M17-wuming-timing.md`（历史报告标注/指引）、`README.md`、`tdd/arch/PLAN.md`、`tdd/ee-user/run_ansibench_user.py` 等残余 timing/wuming-cycle 口径；
   - `.tao/adr/adr-0057`、`adr-0068` 状态说明按用户 2026-12-16 裁定更新（标注被新裁定 supersede/范围变化；ADR decision 语义变更须用户确认的只写状态/说明，不擅改已 Accepted decision 语义）；
   - `.tao/knowledge/discussing.md` M24 timing 退役条：落成已完成任务/删除临时待办；`.tao/knowledge/MEMORY.md` 必要时同步。
3. **最终验证**：
   - 现场 `grep` 全仓 live 代码/脚本/配置：`--cpu-type timing`、`fs-timing`、`gem5-se-timing`、`user-gem5-se-timing`、`DadaoTimingSimpleCPU`、`TimingSimpleCPU` 仅允许出现在历史 `changelog.md`/归档文档/ADR 历史语境，不得有功能性调用；
   - 受管目录 `check-manifests-guard` 双向集合一致；`check_task_number_refs.py --check` 0 命中；`check-knowledge-refs`、`check-dirs`、`check-run-artifacts` rc=0；
   - `make check`（L1）记录结果；受影响 L2/按需门控（`check-arch-smoke-gem5`、`check-gem5-fs-minor`、longrace self-test 等）rc=0；如 `make check` 有基线红按 diff 口径归因。
   - 证据脚本落运行期证据目录 `run.sh`：正例 rc=0、至少 1 路可达 FAIL（例如恢复一处 timing 调用/文档失效引用 ⇒ 检查红）、`cp`+md5 还原、变更集 = 未提交 ∪ `$BASE..HEAD`、主工作树 rc=2。

## 验收标准

1. gem5 侧 wuming-cycle 工具/文档引用清零或按裁定明确保留并写清理由；无悬空门控目标/引用。
2. 受管目录清单与文件增删同批一致；文档链接/门控无红。
3. 最终验证全部 rc=0（`make check` 若遇环境基线红按基线红口径 diff 记录并披露）；证据脚本正例/反例/主工作树 rc=2。
4. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改工具/文档/ADR/knowledge 与必要 `.manifests.toml` + 本任务书；不改 `sdd/spec/`、`sdd/contracts/` 语义/版本号；不改 `sim/gem5/patches/**`（除非发现上一任务遗漏，须披露并单写者修复）。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 待裁定

（无；如需改 ADR decision 语义或 sdd 契约，写本段交用户。）

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
