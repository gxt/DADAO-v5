# m24-gem5-006: 退役 wuming-cycle 工具与文档/ADR 收尾

**模块**：gem5
**项目里程碑**：M24
**依赖**：`m24-gem5-005`
**可并行分片**：否
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：运行期证据目录内的 `run.sh` 默认段 rc=0（退役工具删除、live 代码/文档禁用词 0、生成器 `--check` rc=0 且 `--source` rc=2、Minor 周期报告正例 PASS/负例 rc=1、`check_minor_cycles` 代表例 PASS、L2/L3/longrace 4 个 self-test PASS、门控 rc=0、变更集一致、主工作树 rc=2）；`--inject` 段 rc=0（12/12：I1 注入 `--wuming-cycles` 扫描红、I2 改生成块 `--check` 红、I3 禁缺 `numCycles` 判据负例转绿；均 `cp`+md5 还原）。`make check-arch-smoke-gem5` rc=0（3 例 Minor PASS）、`make check-gem5-fs-minor` rc=0（3 例 PASS）、`gen_wuming_cycles.py --check` rc=0。`make -k check` rc=2 仅基线红：`check-milestones-fresh` 6 项（基线台账 005/007/002 行格式与覆盖）、`check-test-artifacts`（既有无归属目录 gem5-minor-cycles）、`check-temp-dirs`（4 个他任务陈旧目录）、`check-private-dirs`（2 个已验证任务陈旧私有目录），均与本任务无关。
**修改文件**：删 `sim/tools/gem5/{compare_chipyard.py,check_swym.py,check_swym_atomic.py,swym_policy_test.cc}`；改 `sim/tools/gem5/{gen_wuming_cycles.py,minor_cycle_audit.py,check_minor_cycles.py}`、`Makefile`、`sim/README.md`、`sim/gem5/{changelog.md,README.md,gem5-diff-vs-other-isas.md}`、`README.md`、`docs/{gem5-minor-cycle-layering.md,core-wuming-cycle-model.md,core-wuqing-microarch.md,core-wuqing-cycle-model.md,TestReports/M17-wuming-timing.md}`、`sdd/data/{README.md,wuming-cycles.yaml}`、`tdd/{arch.yaml,arch/PLAN.md,ee-user/run_libc_test_user.py}`、`.tao/adr/{adr-0057-gem5-timing-data-two-phase.md,adr-0068-gem5-minor-integration.md}`、`.tao/knowledge/{discussing.md,MEMORY.md}`；本任务书。
**验收结果**：退役工具无悬空引用；live 代码/脚本/配置无功能性 `--cpu-type timing`/`--wuming-cycles`/`--cycle-table`/`DadaoTimingSimpleCPU`/`TimingSimpleCPU`（历史 changelog/归档/ADR/M17 历史报告已标注）；`gen_wuming_cycles.py` 只产 YAML+分层册生成块且 `--check` 可复现；`minor_cycle_audit.py`/`check_minor_cycles.py`/`check-gem5-fs-minor` 不读周期表；`check-manifests-guard`/`check-knowledge-refs`/`check-dirs`/`check-run-artifacts`/`check-component-changelog`/`check_task_number_refs.py --check` rc=0；变更集 = 未提交 ∪ `$BASE..HEAD` 与本任务文件集一致（28 项）。
**新发现/坑**：① 修改 `docs/core-wuming-cycle-model.md` 顶部会改变行号并引起 YAML/分层块大 diff，把说明并入既有行可保持行号稳定；② `check-gem5-fs-minor` 写入共享测试根 `gem5-minor-cycles` 目录属既有基线红，非本任务新增归属；③ 建议沉淀：gem5 不再消费 wuming-cycle/YAML，周期模型仅留 RTL/契约历史口径；Minor 周期报告只读 stats/trace/RTL 输出。
**遗留问题**：无；`make -k check` 的基线红项属他任务/主会话清理范围（见测试结果），未动。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 删除 4 个旧工具后 README/TestReport/脚本引用悬空 | ✅已修 | 同步 `sim/gem5/README.md`、`docs/TestReports/M17-wuming-timing.md` 历史标注、changelog 与工具说明 | live 扫描 0 命中；`grep` 无 `compare_chipyard` 无效引用 |
| F2 Minor 工具仍读 wuming-cycle 表并做 C/D/E 清零审计 | ✅已修 | 重写 `minor_cycle_audit.py`/`check_minor_cycles.py`，`Makefile` 去 `MINOR_AUDIT_TABLE`/`--table` | 合成正例 rc=0、缺 `numCycles` 负例 rc=1；代表例 rc=0 |
| F3 `gen_wuming_cycles.py` 残留 C++ 输出/对标脚本注释 | ✅已修 | 删 `emit_hh`/`emit_cc`/`--source`/`CLASS_IDENT` 与旧注释，只产 YAML+分层册生成块 | `--check` rc=0；`--source` rc=2；重生成后 YAML 仅 4 行变化 |
| F4 文档/ADR/知识残留旧口径与 `arch-hart-004` KNOWN-DIFF | ✅已修 | 更新 README/PLAN/arch.yaml/微架构册/ADR 状态/`discussing.md`/`MEMORY.md`、删 discussing 已完成条 | live 文档扫描 0；`check-knowledge-refs` rc=0；ADR 2026-12-16 段存在 |
| F5 证据脚本需可达 FAIL、独立 phase、`cp`+md5、变更集/主工作树 | ✅已修 | `run.sh` 默认/`--inject` 独立 phase，I1–I3 三路注入均改行为并还原，变更集含任务书 | 默认段全 PASS、注入 12/12；主工作树 rc=2；变更集 28 项一致 |
| F6 I3 注入断言表述不清 | ✅已修 | 改为断言负例 rc 偏离必需值 1 | `--inject` 重跑 12/12 rc=0 |

### 第 1 轮 architect 提交与文件集审核

- 档位：`WIP:`（状态 `待验收`，reviewer 未验收）。
- 提交：`ec6b26c4b0a1874ff7071703457dfb7add13ef3a`（28 文件：24 改 + 4 删；310+/2294-）。
- 文件集对账：staged 28 项与完成区「修改文件」逐项一致，无越界、无漏提/多提、无未跟踪残留。
- 受管目录：删除/修改的 `sim/tools/gem5/*`、`sim/README.md`、`tdd/*`、`.tao/knowledge/{MEMORY.md,discussing.md}` 均未在对应 `.manifests.toml` 文件清单登记（`sim/`/`tdd/`/`.tao/` 清单仅组件/子树项，无 `[files]` 覆盖这些文件），故无清单需同批更新；`check-manifests-guard` 留 reviewer 复核。
- diff 性质：`sdd/data/wuming-cycles.yaml` 仅 `source_doc_sha256` 元数据 + 一处注释变更，数值/表体不变；`sdd/spec/`、`sdd/contracts/` 未改；ADR 仅状态/说明追加，未改已确认 Decision 语义。

#### 第 1 轮 reviewer 验收

**判决：Accepted**（2026-12-16 18:12；HEAD=`c3e89ad22`，BASE=`4746b4041`）

**文件集与约束核验**（全部本人重跑）：
- `git show --name-status ec6b26c4b` = 28 文件（24 M + 4 D：`compare_chipyard.py`/`check_swym_atomic.py`/`check_swym.py`/`swym_policy_test.cc`）；`c3e89ad22` 仅任务书 1 文件。变更集 = 未提交 ∪ `$BASE..HEAD` = 28 项，与完成区「修改文件」逐项一致，无越界。
- `sdd/spec/`、`sdd/contracts/`、`sim/gem5/patches/` 对 BASE 无 diff；`sdd/data/wuming-cycles.yaml` 解析值逐键相等（仅 `source_doc_sha256` + 1 行注释），`sha256sum docs/core-wuming-cycle-model.md` 与 YAML 一致。
- ADR-0057/0068 仅状态/说明追加，未改已确认 Decision 原文。
- 全仓 grep 删除工具名：仅历史 changelog/归档/M17 历史报告（已标注）与 RTL 侧 `hdl/tools/chipyard/swym/check_swym.py`（仍存在）命中，无悬空门控/脚本引用。
- `Makefile` 无 `MINOR_AUDIT_TABLE`/`--table`；`gen_wuming_cycles.py` 仅产 YAML+分层块，`--check` rc=0，`--source` rc=2；`minor_cycle_audit.py`/`check_minor_cycles.py` 不读周期表。

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`）：
- 默认段：`checks=41 failed_checks=0 elapsed=176s`，rc=0（含 4 个退役工具 absent、live 代码/文档禁用词 0、生成器 `--check` rc=0/`--source` rc=2、audit 正例 PASS/负例 rc=1、`check_minor_cycles` 代表例 PASS、l2/l3/longrace_sched/longrace self-test 全 PASS、6 个 L1 门控 rc=0、变更集 EQUAL、主工作树拒跑 rc=2）。
- 注入段：`checks=12 failed_checks=0 elapsed=2s`，rc=0（I1 注入 `--wuming-cycles` ⇒ 扫描红；I2 改生成块锚点 ⇒ `--check` rc=1；I3 禁 `numCycles` 判据 ⇒ 负例转绿；三路均 `cp`+md5 还原回绿）。
- `make check-arch-smoke-gem5` rc=0（3 例 Minor PASS）；`make check-gem5-fs-minor` rc=0（3 例 PASS）。
- 门控：`check_task_number_refs.py --check` rc=0、`check-knowledge-refs` rc=0、`check-dirs` rc=0、`check-manifests-guard` rc=0、`check-run-artifacts` rc=0、`check-component-changelog` rc=0。
- `make -k check` 基线红归因（非本任务引起）：`check-milestones-fresh` 6 项（3 行缺派单时间 + 3 个覆盖项，台账文件对 BASE 无 diff）；`check-test-artifacts` 1 项（`.dadao/tests/gem5-minor-cycles` 未归属目录，mtime 17:19 早于本任务）；`check-temp-dirs` 4 项、`check-private-dirs` 2 项（均他任务陈旧目录）。

**还原对账**：注入前后 `check_minor_cycles.py`/`minor_cycle_audit.py`/`docs/gem5-minor-cycle-layering.md` md5 一致（`610b5d1b…`/`ed3dfc14…`/`fc9cd69f…`）；`git status --porcelain -uall` 0 行；HEAD 未变。
