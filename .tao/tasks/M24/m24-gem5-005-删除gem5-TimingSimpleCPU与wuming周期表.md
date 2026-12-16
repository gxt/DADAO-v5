# m24-gem5-005: 删除 gem5 TimingSimpleCPU 与 wuming-cycle 维护

**模块**：gem5
**项目里程碑**：M24
**依赖**：`m24-gem5-003`、`m24-gem5-004`
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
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

（无。`sdd/data/wuming-cycles.yaml` 未删、未迁移，由 m24-gem5-006 裁定去留。）

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 86/86 PASS、rc=0（patch/export/static、build、decode、选项拒绝、SE/FS Atomic+Minor 代表集、L2/L3/longrace 自检与代表例、门控、变更集、主工作树拒绝）；`--inject` 段 18/18 PASS、rc=0（I1 恢复 fs.py timing 选项⇒选项拒绝检查红；I2 恢复 `wuming_latency.hh` 引用⇒重建红、`cp`+md5 还原重建回绿且 SE Minor 冒烟 PASS；I3 恢复 `--cycle-table` 调用⇒调用点残留检查红；均 `cp`+md5 还原）。`make -k check` rc=2 唯一失败为共享树 `check-patch-tree`（共享源树未重放新补丁集；私有源根 118 patches / 0 problem），其余 L1 全绿。
**修改文件**：`sim/gem5/patches/**`（改 10、删 6）、`sim/gem5/series`（124→118）、`sim/gem5/changelog.md`、`sim/tools/gem5/check_minor_cycles.py`、`tdd/shared/signature.py`、`tdd/arch/common/platform.py`、`tdd/fuzz/legs/gem5.py`、`tdd/fuzz/run.py`、`tdd/fuzz/test_gem5_leg.py`、`tdd/tools/longrace_matrix.py`、`tdd/tools/longrace_sched.py`、`Makefile`；本任务书。
**验收结果**：私有源树 build rc=0（`gem5.opt` md5 `d0df8b6ce156cc65d6c192098d467d33`）；`check-patch-tree`（私有源根）118 patches / 0 problem、`--source-state gem5` clean content=OK；`make_patch` 二次导出 `0 written, 118 unchanged`；`make check-gem5-decode`（私有源）rc=0（263/263+391/391+30/30+2/2）；`series` 与补丁集合一一对应；patches/series 中 TimingSimpleCPU/DadaoTimingSimpleCPU/enable_wuming_cycles/extraExecLatency/wuming_latency/wuming_cycles/--wuming-cycles/--cycle-table 0 命中，无 timing.cc/timing.hh 补丁；SE libc `functional/basename` Atomic/Minor pass（guest stdout/stderr 相同，Atomic 新旧逐字节同）；FS Tiny inst 5 镜像 Atomic/Minor PASS 且签名逐字节相同；FS Tiny hmon Atomic 304 checks/64 records（新旧 `hmon_results.bin` 逐字节同）；FS Vast `arch-hart-003`/`arch-ptw-002` Atomic/Minor PASS 且签名相同、Atomic 新旧逐字节同；`--cpu-type timing`/`--cycle-table`/`--wuming-cycles` 均被 argparse 拒绝（rc=2）；L2/L3/longrace self-test、preflight 09 Minor、fuzz gem5 代表例、`check_minor_cycles` 代表例 rc=0；门控 `check-component-changelog`/`check-index-blobs`/`check-manifests-guard`/`check-knowledge-refs`/`check-dirs`/`check_task_number_refs.py --check` rc=0；主工作树执行 rc=2。
**新发现/坑**：共享 gem5 源树仍为旧补丁集（124 patch），合入后需主会话 `replay_source.sh gem5` + 重建 + `install-host`，否则直接跑 L2/L3/共享门控会因旧 `fs.py` 仍要求 `--cycle-table` 而红；本任务证据用私有源树/私有 gem5 验证。`check_minor_cycles.py` 的审计表参数改名 `--table`（`Makefile` 同步 `MINOR_AUDIT_TABLE`），gem5 调用不再传周期表；wuming-cycle 工具退役与 `check_minor_cycles` 数据源由 m24-gem5-006 处理。
**遗留问题**：`sim/gem5/README.md` / `gem5-diff-vs-other-isas.md` / `docs/` 及 `sim/tools/gem5/{compare_chipyard,check_swym,check_swym_atomic,gen_wuming_cycles}.py` 仍含旧 TimingSimpleCPU/wuming-cycle 描述或调用，属 m24-gem5-006 工具/文档退役范围；共享 gem5 源树重放/重建/`install-host` 由主会话合入后执行。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 补丁/配置仍含 TimingSimpleCPU 或 wuming-cycle 消费 | ✅已修 | 私有源树删类/分支/选项/生成表/钩子，`make_patch` 重导出 118 patch、series 同步 | patches/series 禁用词 0；timing 补丁 0；`check-patch-tree`（私有源）0 problem |
| F2 Minor/FS 时延仍依赖周期表 | ✅已修 | se.py/fs.py 用显式常量 MEM/XBAR/BEAT=4/2/8，保留 `--mem-latency/--xbar-latency/--beat-bytes` 覆盖，不读 YAML | SE/FS Minor 代表集无周期表参数 PASS；`--cycle-table` 被拒绝 rc=2 |
| F3 调用点残留 `--cycle-table`/`--wuming-cycles`/`DADAO_WUMING_CYCLE_TABLE`/`CYCLE_TABLE` | ✅已修 | signature/platform/fuzz/longrace/check_minor_cycles/Makefile 清传参与环境；audit 参数改名 `--table` | 调用点 grep 0；自检与代表例 rc=0 |
| F4 删 timing 后 Atomic 行为或 Minor 路径回归 | ✅已修 | 保留 Atomic 路径、`twoPhaseAccess`/`initiateAcc`/`completeAcc` 两阶段 LSQ；仅删 wuming-cycle 钩子 | Atomic 新旧 SE/FS 输出与签名逐字节同；Minor SE/FS 代表集 PASS |
| F5 证据脚本可达 FAIL、独立 phase、`cp`+md5、变更集与主工作树保护 | ✅已修 | `run.sh` 默认/注入独立 phase；I1/I2/I3 注入均预期红并 `cp`+md5 还原；变更集并集校验；主工作树 rc=2 | 默认段与 `--inject` 段 rc=0；主工作树 rc=2 |

判决：全部 finding 已处置；默认段 86/86、注入段 18/18 均 rc=0；状态置 `待验收`。

## 审阅记录

#### 第 1 轮 reviewer 验收

**重跑记录**（命令均在任务 worktree 根执行；证据脚本 = 运行期证据目录内的 `run.sh`）：

- `git show --stat 855bbe55b` = 28 文件（10 改补丁 + 6 删补丁 + series + changelog + check_minor_cycles + 6 tdd 调用点 + Makefile + 任务书）；`git status --porcelain -uall` 空；变更集 = 未提交 ∪ `$BASE..HEAD` = 28 文件，与 `expected-files.txt` EQUAL。
- `series` 118 条与磁盘补丁集合一一对应（118/118/unique 118）；`grep -rnE 'TimingSimpleCPU|DadaoTimingSimpleCPU|enable_wuming_cycles|extraExecLatency|wuming_latency|wuming_cycles|--wuming-cycles|--cycle-table' sim/gem5/patches sim/gem5/series` = 0 命中；`find sim/gem5/patches -name 'timing.cc.patch' -o -name 'timing.hh.patch' -o -name 'wuming_*'` = 0。
- `make_patch.py gem5 --source <私有源树>` 幂等：`0 written, 118 unchanged`，rc=0。
- `check_patch_tree.py`（私有源根）：14 patch sets / 547 patches OK，rc=0；`--source-state gem5`：`OK HEAD=81fa8de45640 count=1 clean=True expected=1 content=OK`，rc=0。
- `make check-gem5-decode`（私有源）：`summary: positive 263/263, negative 391/391, legality 30/30, legacy 2/2, failures 0`，rc=0。
- 门控：`check-component-changelog` PASS rc=0；`check-index-blobs` 400 new-file OK rc=0；`check-manifests-guard` PASS rc=0；`check-knowledge-refs` PASS rc=0；`check-dirs` PASS rc=0；`check_task_number_refs.py --check` PASS rc=0。
- 运行期证据脚本默认段：`checks=86 failed_checks=0 elapsed=241s`，rc=0（patch/export/static、build、decode、选项拒绝、SE/FS Atomic+Minor 代表集、Atomic 新旧逐字节同、L2/L3/longrace 自检、preflight 09、fuzz、check_minor_cycles、门控、变更集、主工作树 rc=2）。
- 运行期证据脚本注入段：`checks=18 failed_checks=0 elapsed=27s`，rc=0（I1 恢复 fs.py timing 选项⇒选项拒绝红→还原回绿；I2 恢复 wuming_latency.hh 引用⇒重建红→还原重建回绿+SE Minor 冒烟 PASS；I3 恢复 --cycle-table 调用⇒残留检查红→还原回绿；均 cp+md5 还原）。
- 主工作树执行证据脚本：rc=2 + `refusing to run in the main worktree`。
- `make check -k` rc=2：3 项失败——`check-patch-tree` 26 problems（共享源树未 replay 新补丁集，属预期，主会话合并后 replay）；`check-milestones-fresh` R1 `m24-chipyard-002` 未列入台账（与本任务无关）；`check-temp-dirs` `m24-gem5-004-review` 陈旧临时目录（与本任务无关）。其余 L1 全绿。
- 全仓 live grep `--cycle-table`/`--wuming-cycles`/`DADAO_WUMING_CYCLE_TABLE`/`CYCLE_TABLE`：命中仅 changelog 历史、README/docs 文档、`.tao/archive` 历史、`sim/tools/gem5/{compare_chipyard,check_swym_atomic}.py`（任务书遗留问题明确归 m24-gem5-006 退役范围）。

**约束核验**：补丁经私有树 `make_patch` 导出非手改（幂等 0 written）✅；`series` 118 与磁盘双向一致、无已删补丁引用 ✅；`se.py`/`fs.py` choices 仅 atomic/minor、访存时延默认常量 4/2/8 + 显式 CLI 覆盖、未读 wuming-cycles.yaml ✅；保留 Minor 两阶段路径（`twoPhaseAccess`/`initiateAcc`/`completeAcc`）与 Atomic 同步路径 ✅；无 `timing.cc/hh` 补丁 ✅；未改 `sdd/spec`/`sdd/contracts` ✅；调用点清 cycle-table/wuming 传参 ✅；`--cpu-type timing`/`--cycle-table`/`--wuming-cycles` 均被 argparse 拒绝 rc=2 ✅；Atomic 新旧输出逐字节同 ✅；Minor SE/FS Tiny/Vast 冒烟 PASS ✅；证据脚本正例/反例、主工作树 rc=2 ✅；完成区 ≤30 行、无运行期/宿主路径 ✅。

**判决**：**Accepted**。默认段 86/86、注入段 18/18 均 rc=0；`make check -k` 唯一与本任务相关的失败为共享源树 `check-patch-tree`（预期，主会话合并后 replay）；其余两项失败与本任务无关。
