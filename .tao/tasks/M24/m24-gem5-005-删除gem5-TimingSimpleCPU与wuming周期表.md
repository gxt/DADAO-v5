# m24-gem5-005: 删除 gem5 TimingSimpleCPU 与 wuming-cycle 维护

**模块**：gem5
**项目里程碑**：M24
**依赖**：`m24-gem5-003`、`m24-gem5-004`
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（gem5 私有源树）

## 背景

用户 2026-12-16 裁定：删除 `TimingSimpleCPU`（原位置已由 m24-gem5-003/004 切到 Minor），并且**不再在 gem5 中维护 wuming-cycle 相关内容**；`AtomicSimpleCPU` 继续承担功能测试。本任务清理 gem5 组件内的实现、配置、补丁与生成物；文档/工具退役与最终门控在 m24-gem5-006。

## 目标 / 范围

1. 在 gem5 私有源树（`tools/infra/private_source.sh gem5 <本任务号>`）中修改并 `make_patch` 重导出（禁手改补丁）：
   - `configs/dadao/se.py`：删除 `DadaoTimingSimpleCPU` 类与 `BaseTimingSimpleCPU` import；`--cpu-type` choices 收敛为 `atomic`/`minor`（删除 `timing`）；删除 timing 专属分支/校验/help；保留 `minor`（SE semihosting、semihost 参数、`--trace-field`、`--num-threads` 等）与 atomic 行为；
   - `configs/dadao/fs.py`：删除 timing 分支、`DadaoTimingSimpleCPU` import 与 `timing` 分支构造；`CPU_TYPES` 收敛为 `atomic`/`minor`；保留 Minor（Tiny/Vast）与 atomic 路径；
   - **wuming-cycle 清理**：删除 `--wuming-cycles`、`DadaoISA.enable_wuming_cycles`、`ISA::extraExecLatency` 钩子、`wuming_latency.hh` 与 `wuming_cycles.{hh,cc}` 生成表及其 patch（`src/arch/dadao/wuming_latency.hh.patch`、`wuming_cycles.cc.patch`、`wuming_cycles.hh.patch`、`src/arch/generic/isa.hh.patch` 等中仅服务该钩子的改动；`src/arch/dadao/{isa.cc,isa.hh,DadaoISA.py,inst.cc,inst.hh}` 中对应引用/注释/参数同步删，保留 Minor 所需的两阶段 LSQ 路径 `twoPhaseAccess` 与 `initiateAcc`/`completeAcc`）；删除 timing 专属 patch 文件 `src/cpu/simple/timing.cc.patch`、`timing.hh.patch`（`series` 由 `make_patch` 同步删除）；
   - `--cycle-table`/`wuming-cycles.yaml` 在 gem5 中的消费：移除逐指令周期表读取；Minor/FS 访存三时延改用既有显式 CLI（`--mem-latency`/`--xbar-latency`/`--beat-bytes`）或任务内明确的非 wuming-cycle 默认来源，**不得再读取 `sdd/data/wuming-cycles.yaml` 作为 gem5 运行依赖**；若必须新增/迁移 `sdd/data` 契约文件，写「待裁定」不擅改 `sdd/spec`/`sdd/contracts`/版本号；
   - 删除/改写补丁内所有 `TimingSimpleCPU`/timing 路径指涉（仅保留与架构无关、Minor 仍用的通用说明），补丁注释按 `AGENTS.md` §9。
2. **同步调用点清除 wuming-cycle 传参**（003/004 过渡期残留）：全仓清 `--cycle-table`/`--wuming-cycles`/`DADAO_WUMING_CYCLE_TABLE`/`CYCLE_TABLE` 在 gem5 调用路径中的传参/环境（至少 `tdd/shared/signature.py`（清 `_with_cycle_table`/`CYCLE_TABLE`）、`tdd/arch/common/platform.py`、`tdd/fuzz/legs/gem5.py`/`tdd/fuzz/run.py`、`tdd/tools/{l2_run,l3_run,s1_measure,longrace_matrix,longrace_sched}.py`、`Makefile` help 文案；`sim/tools/gem5/` 中仅调用 gem5 的命令一并核）；Minor/FS 访存三时延在 config 中用明确默认常量（说明与契约数据同值）或既有 `--mem-latency/--xbar-latency/--beat-bytes` 覆盖，**不再要求调用方传周期表**；保持 L2/L3/L1/longrace 自测与代表例可用（必要时同步 003/004 遗留的 `fs-minor` 路径验证）。
3. 重建 gem5（`make build-gem5` / 既有构建流程）并验证：Atomic 功能路径逐字节不变；Minor SE/FS Tiny/Vast 冒烟可用；`--cpu-type timing` 被 argparse 拒绝；`--wuming-cycles`/`--cycle-table` 等 timing/wuming-cycle 选项不存在或显式报错（按设计不留静默 no-op）。
4. 不改 `src/cpu/minor/**` 逻辑（除必要引用清理/注释）；不改 `sdd/spec/`、`sdd/contracts/`；`sdd/data/wuming-cycles.yaml` 是否保留为 RTL 口径由 m24-gem5-006 决定，本任务不删该数据文件。
5. 证据脚本落运行期证据目录 `run.sh`：补丁 tree/source-state、构建日志、Atomic/Minor 冒烟、`--cpu-type timing` 拒绝注入/反例、`cp`+md5 还原（私有树与重建）、调用点无 cycle-table 残留检查、主工作树 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`。

## 验收标准

1. `series` 与补丁文件集合一一对应，`check-patch-tree --source-state gem5` rc=0、全仓 patch-tree 0 problem；`make_patch` 幂等；`make check-gem5-decode` rc=0。
2. 现场 `grep -rn "TimingSimpleCPU\|DadaoTimingSimpleCPU\|enable_wuming_cycles\|extraExecLatency\|wuming_latency\|wuming_cycles\|--wuming-cycles\|--cycle-table" sim/gem5/patches sim/gem5/series` 0 命中（`changelog.md` 历史记录除外）；`sim/gem5/patches` 无 `timing.cc/timing.hh` 补丁。
3. 构建 rc=0；Atomic 冒烟（SE/FS 代表例）与 Minor 冒烟（SE、FS Tiny/Vast 代表例）PASS；移除 `TimingSimpleCPU` 后旧 `--cpu-type timing` 调用明确失败（非静默降级）。
4. 至少 1 路注入（如恢复 timing 分支/选项）⇒ 构建或冒烟/断言红；`cp`+md5 还原后回绿。
5. 门控：`check-component-changelog`（changelog 追加本任务事件）、`check-index-blobs`、`check-manifests-guard`、`check-knowledge-refs`、`check-dirs`、`check_task_number_refs.py --check` rc=0；`make check` 记录基线红归因。
6. 证据脚本正例/反例、主工作树 rc=2；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 允许改：`sim/gem5/**`（补丁经私有树导出）、`sim/tools/gem5/**`（仅 wuming-cycle/调用 gem5 传参必要清理，文档/工具退役主改在 006）、`tdd/**` 中 gem5 调用点传参（去 cycle-table/wuming-cycle）、`Makefile` 相关 help/调用 + 本任务书；不碰 `sdd/spec/`、`sdd/contracts/` 语义/版本号。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 待裁定

（若 Minor 访存时延默认源需迁移 `sdd/data` 或删除 `sdd/data/wuming-cycles.yaml`，写本段，不擅改。）

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
