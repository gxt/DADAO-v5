# m24-gem5-003: 测试工具调用点 timing→Minor（非 longrace）

**模块**：gem5
**项目里程碑**：M24
**依赖**：`m24-gem5-002`
**可并行分片**：否（与 004 可按文件切片并行，但本件按主会话派单串行）
**预估**：3–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

m24-gem5-002 已验证 Minor 通过原 TimingSimpleCPU 测试面。本任务把**非 longrace** 的测试/工具调用点从 `--cpu-type timing` 切到 `--cpu-type minor`，实现「原 timing 位置换 Minor」；`TimingSimpleCPU` 类与 gem5 配置分支暂保留到 m24-gem5-005 再删（保证可回退/对照）。longrace 相关文件留给 m24-gem5-004。

## 目标 / 范围

1. `Makefile`：`check-arch-smoke-gem5` 目标内的 `--cpu-type timing` → `--cpu-type minor`，help/注释/日志文案同步（不改 gate 结构、不改 L2/L3 成员集合）。
2. `tdd/tools/l2_run.py`：gem5-FS 轮转轴 `atomic/timing` → `atomic/minor`（含 `_split_rotation`、字段名 `timing_ids`→`minor_ids`、`--cpu-type` 传参、self-test 名称/断言、docstring）。
3. `tdd/tools/l3_run.py`：variant `fs-timing` → `fs-minor`、cell `gem5-fs-timing` → `gem5-fs-minor`、`cpu = minor`、`SUITE`/`CARRIERS`/`sample` 列表与 self-test 全量同步。
4. `tdd/tools/s1_measure.py`：`fs-timing` → `fs-minor`，重测 `fs-minor` 代表耗时更新 `tdd/data/cost-model.yaml` 的 variant 键/值与 applicability/reason（不得把 timing 数值仅改名照抄；保留 `fs-atomic` 项）。
5. `tdd/fuzz/legs/gem5.py`、`tdd/fuzz/run.py`：`CPU_TYPE = "minor"`，更新注释/help（删「timing store 单条完成」旧理由；Minor SE 依赖 m21-gem5-019 的 pending-store 可见性，须实跑验证）。
6. `tdd/shared/signature.py`：`_with_cycle_table`（当前只为 timing 自动补 `--cycle-table`）在 gem5 仍要求 cycle table 的过渡期须覆盖 `minor` 以使 l2/l3/s1 不红；m24-gem5-005 删 gem5 周期表时再移除该 helper 与调用（本任务保留最小过渡）。
7. `tdd/arch/common/platform.py`、`tdd/ee-tiny/run_inst_tiny.py`、`tdd/ee-user/run_ansibench_user.py`、`tdd/tools/parity/qemu_gem5_shim.py`、`tdd/arch/PLAN.md` 等仅更新 timing 示例/注释/默认说明为 minor。
8. **不改** `tdd/tools/longrace*`（m24-gem5-004）；不删 `sim/gem5/patches/**`（m24-gem5-005）；不改 `caselist`/剔除策略。

## 验收标准

1. 切换前先以 Minor 跑目标代表集确认通过（承接 m24-gem5-002 证据并新增本任务切换后实跑）：
   - `make check-arch-smoke-gem5` rc=0（Minor，含 cache 用例）；
   - `tdd/tools/l2_run.py --self-test` rc=0；`tdd/tools/l3_run.py --self-test` rc=0；实际抽样运行 L2 gem5-FS（Minor 单元）与 L3 `gem5-fs-minor` 代表例 rc=0；
   - fuzz gem5 腿代表例 Minor rc=0 且 trace 比较 PASS；
   - `s1_measure.py` 的 `fs-minor` 测量命令可跑通并写入/更新 cost-model 对应项（或给出等值实测与披露）。
2. 全仓 `grep`：`tdd/tools/{l2_run,l3_run,s1_measure}.py`、`Makefile`、`tdd/arch/common/platform.py`、`tdd/fuzz/legs/gem5.py`、`tdd/shared/signature.py`、`tdd/ee-tiny/run_inst_tiny.py`、`tdd/tools/parity/qemu_gem5_shim.py` 中 `--cpu-type timing` / `fs-timing` / `timing_ids`（相对本次范围）0 残留（历史注释/`changelog.md` 除外）。
3. 偏差处理：若切换后任一代表用例 FAIL，立刻修复（若涉及 `sim/gem5/patches/**` 则单写者串行，必要时回写 m24-gem5-002 证据）；不得跳过/放宽断言。
4. 相关门控：`check_task_number_refs.py --check` 0 命中；受管目录（如 `.manifests.toml` 覆盖或新增文件）同批更新且 `check-manifests-guard` rc=0；`check-knowledge-refs`、`check-dirs`、`check-run-artifacts` rc=0；`make check` 记录（既有基线红按基线红口径 diff 归因）。
5. 证据脚本落运行期证据目录 `run.sh`：正例 rc=0、可达 FAIL 注入（如把某工具切回 timing 或删 minor 参数 ⇒ 对应检查红）、`cp`+md5 还原、变更集 = 未提交 ∪ `$BASE..HEAD`、主工作树执行 rc=2。
6. 完成区 ≤30 行、无运行期/宿主绝对路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改上述非 longrace 工具/配置/数据/文档文件 + 本任务书；不碰 `tdd/tools/longrace*`、`sim/gem5/patches/**`（如需修偏差单写者串行并披露）、`sdd/spec/`、`sdd/contracts/`。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
