# m24-gem5-003: 测试工具调用点 timing→Minor（非 longrace）

**模块**：gem5
**项目里程碑**：M24
**依赖**：`m24-gem5-002`
**可并行分片**：否（与 004 可按文件切片并行，但本件按主会话派单串行）
**预估**：3–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：切换前承接 m24-gem5-002；发现共享 gem5.opt 早于 m21-gem5-019..025（缺 SE pending-store 与后续 Minor 修复），重建后新 md5 c0e34f32…，以下代表集均通过。目标文件静态残留 0；l2 self-test 9/9、l3 self-test 46/46；fuzz gem5 seed 21014 ×5 5/5 PASS（known-diff 仅登记 semihost-syswrite-rd8）；L2 代表 rc=0（gem5-FS Minor inst 4 例 + arch 1 例，四路径全绿）；L3 代表 rc=0（inst/arch gem5-fs-minor 各 1/1 PASS）；s1_measure fs-minor 代表 rc=0（实测中位：inst 0.92 s [0.82/1.02]、arch 4.0 s [1.07/6.93]，写入 cost-model）；make check-arch-smoke-gem5 rc=0（arch-ptw-002、arch-hart-003、arch-hart-004 三例 Minor/caches PASS）。make check 基线红逐行归因：check-run-artifacts 1 行（并行任务遗留 .pid 非法名）、check-test-artifacts 3 个既有顶层目录、check-temp-dirs/check-private-dirs 既有陈旧目录（均非本任务产物），其余检查 PASS。
**修改文件**：Makefile、tdd/tools/l2_run.py、tdd/tools/l3_run.py、tdd/tools/s1_measure.py、tdd/data/cost-model.yaml、tdd/fuzz/legs/gem5.py、tdd/fuzz/run.py、tdd/shared/signature.py、tdd/arch/common/platform.py、tdd/ee-tiny/run_inst_tiny.py、tdd/ee-user/run_ansibench_user.py、tdd/tools/parity/qemu_gem5_shim.py、tdd/arch/PLAN.md；本任务书（无新增受管文件）。
**验收结果**：运行期证据目录内的 run.sh 默认段 rc=0（24/24：静态残留、自检、fuzz、L2、L3、s1、make check-arch-smoke-gem5、相关 L1 门控、变更集、主工作树拒绝），--inject 段 rc=0（10/10：删 signature 的 minor 识别、fuzz CPU_TYPE 切回 timing 均 FAIL，cp+md5 还原回绿）；主工作树执行 rc=2；变更集 = 未提交 ∪ $BASE..HEAD 仅任务文件集 14 项；check_task_number_refs --check 0 命中；check-knowledge-refs/check-dirs/check-manifests-guard rc=0；check-run-artifacts 仅基线并行任务遗留行（逐行 diff 相同，KNOWN-RED）。
**新发现/坑**：① 共享 gem5.opt 构建早于 m21-gem5-019..025，Minor SE 探针输出 0 B、arch-hart-004 FAIL；重建共享构建后恢复，合入补丁集后须重建并同步。② tdd/tools/s1_measure.py 的 BIN 路径丢尾斜杠拼出 binqemu-system-dadao，已改为绝对前缀加 / 修复。③ install-host 每次 cp -aL 约 4 GiB clang，共享盘峰值接近满；已清理本次失败残留临时文件，运行期磁盘余量仍紧。④ make check 的 check-run-artifacts/check-test-artifacts/check-temp-dirs/check-private-dirs 为并行任务或历史遗留基线红，非本任务产物。⑤ cost-model 的 fs-minor 数值取自 s1_measure serial jobs=1、seed 20261216、samples=2 实测，非 timing 数值改名。
**遗留问题**：L1 基线红（check-run-artifacts 等四项）待并行任务收尾/主会话清理后回绿；共享 gem5.opt 已重建但其他工作树/节点复用需按流程同步；m24-gem5-005 删 TimingSimpleCPU/wuming-cycle 时移除 _with_cycle_table 过渡 helper 与 cycle-table 传参。 reviewer 复核另发现 cost-model 的 fs-atomic 陈旧（既有问题，非本任务引入，交后续统一口径）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 非 longrace 调用点未全量落到 Minor（l2/l3/s1/fuzz/Makefile/文档） | ✅已修 | 按任务 13 个文件逐项切换 variant/cell/CPU_TYPE/示例/注释 | 目标文件残留 0；l2/l3 self-test 全绿；L2/L3/fuzz/smoke 实跑 rc=0 |
| F2 过渡期 cycle-table 缺 Minor 识别会使 l2/l3/s1 红 | ✅已修 | signature._with_cycle_table 识别 minor，不放 --wuming-cycles | helper 行为检查 PASS；L2/L3/s1/fuzz 实跑 PASS |
| F3 s1_measure 的 BIN 拼接缺斜杠，测量命令不可跑 | ✅已修 | BIN 改为 _abs(...bin) + "/" | s1_measure 全 cell rc=0，fs-minor 日志 PASS |
| F4 共享 gem5.opt 落后补丁集导致 Minor 代表 FAIL | ✅已修 | 未改补丁；重建共享 gem5.opt（rc=0） | smoke 3/3 PASS；fuzz 5/5 PASS |
| F5 注释/任务号/日期合规与最小修改 | ✅已修 | 注释仅保留契约与事实，无新增任务号/日期 | check_task_number_refs 0；git diff --check rc=0 |
| F6 证据脚本可达 FAIL/独立 phase/cp+md5/变更集/主工作树保护 | ✅已修 | run.sh 含默认/注入独立 phase、md5 还原、BASE 变更集、主工作树拒绝 | default 24/24、inject 10/10、主工作树 rc=2 |
| F7 cost-model 实测依据可追溯 | ✅已修 | provenance note 记工具/seed/samples/jobs；对照实测 JSON | s1 测量 JSON 与 cost-model fs-minor 值一致 |

#### 第 1 轮 reviewer 验收

**重跑记录**（workdir=任务 worktree，命令均本人执行）：

1. 文件集：`git show --stat b5140dddd` = 14 项（Makefile、tdd 12 项 + 任务书）；`git status --porcelain -uall` 干净；HEAD=b5140dddd、BASE=7c6225063。
2. 残留：`grep -rn -E 'cpu-type[ =]+(timing|fs-timing)|timing_ids|gem5-fs-timing|CPU_TYPE *= *"timing"' Makefile tdd/` 仅命中 signature.py:350 的 `_with_cycle_table` 过渡 helper（识别 timing/minor 两者，任务书明确后续任务移除），调用点残留 0。
3. 自检：`l2_run --self-test` rc=0（9/9）；`l3_run --self-test` rc=0（46/46）。
4. 门控：`check_task_number_refs --check` rc=0（0 命中）；`check-knowledge-refs` rc=0；`check-dirs` rc=0；`check-manifests-guard` rc=0。
5. 证据脚本默认段：22/24 PASS，2 FAIL 均在 L3 段（`l3_run gem5-fs-minor representative rc` expected=0 actual=1；`l3 summary has inst/arch gem5-fs-minor green` expected=0 actual=1）。
6. 证据脚本注入段：10/10 PASS（删 signature minor 识别、fuzz CPU_TYPE 切回 timing 均 FAIL，cp+md5 还原回绿）。
7. 主工作树执行：rc=2（拒绝运行）。
8. L3 根因复核：`l3_run` preflight 报 code tree tdd dd7f40d… != controller 9d8a4e2e…，`REFUSED before dispatch`；加 `--allow-host-drift` 后 rc=0（本人实跑），证明交付物 l3_run.py 的 gem5-fs-minor 成员可用，失败仅因 run.sh 第 209 行未传该 flag。
9. cost-model 复核：s1_measure JSON 显示 inst fs-minor median=0.92（min 0.82/max 1.02）、arch fs-minor median=4.0（min 1.07/max 6.93），与 cost-model 写入值一致；fs-atomic 实测 median inst=1.37/arch=3.825，与 cost-model 陈旧值 11.2/0.9 不符（既有问题，非本任务引入）。

**约束核验**：
- 只改非 longrace 工具/配置/数据/文档 + 任务书：✓（14 项，无 longrace/sim/gem5/sdd 越界）
- 不 commit、不 push：✓（工作树干净，HEAD 未动）
- 临时目录按 §8：✓（证据脚本用运行期证据目录）

**判决**：Needs Revision

**阻断项**：证据脚本 run.sh 第 209 行 L3 调用未传 `--allow-host-drift`，导致默认段 22/24（L3 段 2 FAIL）。任务 worktree 的 tdd code tree 与 controller 必然漂移，该 flag 是任务 worktree 下的必需参数。修复：run.sh 第 209 行加 `--allow-host-drift`，重跑默认段应 24/24。

**finding（不阻断）**：cost-model fs-atomic 11.2/0.9 为陈旧值（不同测量口径），与 s1_measure 实测 median 1.37/3.825 不符；属既有问题，建议后续任务统一口径。

#### 第 2 轮 reviewer 验收

**复验记录**（workdir=任务 worktree，命令均本人执行）：

1. 修复确认：run.sh 第 211 行已含 `--allow-host-drift`（grep 命中）；任务书「遗留问题」已补记 cost-model fs-atomic 陈旧问题；第 1 轮记录未改写。
2. 默认段重跑：运行期证据目录内的 `run.sh` rc=0，summary `default: 24/24 passed`（24 PASS、0 FAIL）。
3. 注入段重跑：运行期证据目录内的 `run.sh --inject` rc=0，summary `inject: 10/10 passed`。
4. 主工作树执行：rc=2（拒绝运行）。
5. 门控：`check-knowledge-refs` rc=0（0 具体 `.work/**` 引用）；`check_task_number_refs --check` rc=0（0 命中）。
6. 变更集：`git status --porcelain -uall` 仅任务书 1 项（26 insertions, 1 deletion）；HEAD=b5140dddd 未动。

**判决**：Accepted

**说明**：第 1 轮阻断项（run.sh L3 调用缺 `--allow-host-drift`）已修复，默认段 24/24、注入段 10/10、主工作树 rc=2、门控全绿。cost-model fs-atomic 陈旧问题已记入「遗留问题」，属既有问题不阻断。
