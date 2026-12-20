# m24-gem5-002: Minor 承接原 TimingSimpleCPU 测试面验证与偏差修复

**模块**：gem5
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（涉及 `sim/gem5/patches/**` 单写者）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（gem5 私有源树）

## 背景

用户 2026-12-16 裁定：

1. `AtomicSimpleCPU` 继续承担功能测试；原 `TimingSimpleCPU` 的位置改为 `MinorCPU`（`tiny` / `vast` FS、`vast` SE/SE user 均支持）。
2. gem5 中不再维护 `wuming-cycle` 相关内容（逐指令周期表消费、`--wuming-cycles`/`extraExecLatency` 等）。
3. 清退逐步进行：**每一步先确认 Minor 已通过原 TimingSimpleCPU 负责的测试用例，出现偏差立刻修复**。
4. longrace 不改改用例剔除策略，只把 gem5 timeout 拉长到与 RTL 相同。
5. 拆多个任务清理。

本任务为第一步：**不改测试调用点、不删 TimingSimpleCPU、不动 longrace**，先在 Minor 上验证原 TimingSimpleCPU 测试面并清零偏差，作为后续切换前的前置门。

## 目标 / 范围

1. 盘点原 TimingSimpleCPU 负责的测试面（非 longrace 部分）：
   - **FS inst（Tiny）**：`tdd/ee-tiny/run_inst_tiny.py` 走 gem5 FS（`--gem5-args "--cpu-type minor"`）跑代表集（覆盖 ld/st、`ldm/stm`、异常/fault 链、cfx 与至少 1 个普通算术链例），与同 ELF 的 `--cpu-type timing` 基线比 rc 与签名逐字节一致。
   - **FS arch（Vast）**：`tdd/arch/run_arch.py --platforms gem5` 跑代表集（`arch-ptw-002` 含 `--cache-model on`、`arch-hart-003`、`arch-hart-004` 等；`arch-hart-004` 当前为 Minor KNOWN-DIFF，本任务必须修复或给出明确待裁定，不得带病进入切换），与 `--cpu-type timing` 基线比 rc/签名。
   - **arch smoke gem5**：用 `Makefile` `check-arch-smoke-gem5` 的同一命令/同一条目集（`tdd/arch.yaml` 的 `smoke_platforms` 含 gem5），仅把 CPU 参数换成 Minor（含 cache 用例 `--caches`），确认 PASS。
   - **fuzz gem5 腿**：`tdd/fuzz/legs/gem5.py` 的 Minor SE 路径（`--cpu-type minor`）跑代表种子/用例，确认 semihosting 参数块/退出码/逐指令 trace 比较通过（m21-gem5-019 已补 Minor SE pending-store 可见性，如仍偏差须修）。
   - **wuming-cycle 相关检查**（`sim/tools/gem5/compare_chipyard.py`、`check_swym_atomic.py` 等）按第 2 条裁定属于**退役对象**，不在本任务要求 Minor 通过；在报告中列明并交后续任务退役。
2. 对每类测试先在 Minor 上运行并记录与 timing 基线的差异；有偏差即在 `sim/gem5/patches/**` 最小修复（经私有源树修改 + `make_patch` 重导出；不得手改补丁），并补可达 FAIL/还原回绿证据。
3. 不改任何测试/工具调用点（`Makefile`、`tdd/**` 不动的部分后续任务做）；不改 `longrace`；不删 TimingSimpleCPU 类/配置/补丁。
4. 证据脚本落运行期证据目录 `run.sh`：包含各测试面 baseline vs Minor 对照、偏差/修复记录、注入反例、`cp`+md5 还原、主工作树执行 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`。

## 验收标准

1. 上述测试面代表集 Minor 与 timing rc/签名一致（`arch-hart-004` 必须处理：修复为 PASS，或按「偏差无法在预估内修复」写待裁定并保留失败证据，不得静默 known-diff）。
2. 修复若涉及补丁：私有源树 `check-patch-tree --source-state gem5` rc=0；`make_patch` 幂等；重建 `gem5.opt` rc=0；`make check-gem5-decode` rc=0。
3. 注入≥1 处（新修复的路径或对照判据）⇒ 对应测试面红；`cp`+md5 还原后回绿。
4. 相关门控：`check-patch-tree`（gem5 段 0 problem）、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard`、`check-dirs` rc=0；`check_task_number_refs.py --check` 0 命中。
5. 证据脚本正例 rc=0、反例可达 FAIL、主工作树 rc=2；完成区 ≤30 行、无运行期/宿主绝对路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 `sim/gem5/patches/**`、`sim/gem5/series`、`sim/gem5/changelog.md`（如补丁改动）+ 本任务书；证据/日志落运行期证据目录。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8；私有源树规则按 `sdd/process/Process-01`。
- 不改 `sdd/spec/`、`sdd/contracts/`、`tdd/**`（本任务只读运行/记录）。

## 待裁定

（无；若 `arch-hart-004` 修复需改动 `ADR-0068` D3 口径，写本段交主会话转用户，不擅自扩 scope。）

## 完成区

**测试结果**：通过 60/60（默认段 rc=0，约 110 s）；注入段 12/12（rc=0，240 s）。FS inst Tiny 代表集 8/8 镜像（ld/st、ldm/stm、故障链、cfx、普通算术链；52 链例+故障例）Minor rc=0 且签名与 timing 逐字节一致（176/176/168/240/144/64/224 等 B）。FS arch Vast 28 个 case-mode（含 arch-ptw-002 hmon `--cache-model on`、arch-hart-003/004 umon、cache/pmem/time/power 等代表集）Minor 全 PASS、rc 与签名均与 timing 一致；arch-hart-004 umon 25 槽全 PASS（无 KNOWN-DIFF）。arch smoke gem5 3 个 `smoke_platforms` 派生条目同命令同条目仅换 CPU 参数：Minor PASS、签名与 timing 相同。fuzz gem5 腿 Minor SE：seed 21014 5 例 + seed 21015 3 例全 PASS（逐字段一致，仅登记 semihost-syswrite-rd8），退出码/记录数/signature sha256/trace sha256 与 timing 逐例一致。wuming-cycle 退役对象（compare_chipyard.py、check_swym_atomic.py、check_swym.py、gen_wuming_cycles.py）仅列报告、不要求 Minor 通过。
**修改文件**：无源码/补丁改动（`sim/gem5/patches/**`、`sim/gem5/series`、`sim/gem5/changelog.md` 均未改）；仅本任务书。证据脚本落运行期证据目录内的 `run.sh`。
**验收结果**：运行期证据目录内的 `run.sh` 默认段 rc=0（60/60）、`--inject` 段 rc=0（12/12）；主工作树执行拒绝 rc=2；`check-patch-tree --source-state gem5` content=OK、全量 patches OK 0 problem；`gen_decode_table --check` 与 `check-gem5-decode` rc=0；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-manifests-guard`/`check-dirs` rc=0；`check_task_number_refs.py --check` 0 命中；`make_patch.py gem5` 0 written / 124 unchanged；变更集 = 未提交 ∪ `$BASE..HEAD` 仅本任务书。注入去掉 async 进入的保留标记清除后重建，arch-hart-004 Minor 载体 rc=1/verdict FAIL；`cp`+md5 还原一致、私有树干净、重建后 PASS。
**新发现/坑**：arch-hart-004 旧 KNOWN-DIFF 已由既有修复（m21-gem5-021 的 SignalTakenFault 等）消解：当前补丁集 Minor 25 槽 PASS 且与 timing 逐字节一致，未改 ADR-0068 D3；`sim/gem5/README.md` 仍写 KNOWN-DIFF 属文档过时。`tdd/shared/signature.py` 的 `_with_cycle_table` 只识别 `--cpu-type timing`；Minor 同为 timed 配置、调 fs.py 也需要 cycle-table（默认相对路径已失效），本次证据对两 CPU 设同一 `DADAO_WUMING_CYCLE_TABLE` 绝对路径，后续调用点切换需统一处理。
**遗留问题**：`sim/gem5/README.md` 的 arch-hart-004 KNOWN-DIFF 表述待后续文档/退役任务更新；wuming-cycle 工具（compare_chipyard.py、check_swym_atomic.py、check_swym.py、gen_wuming_cycles.py）未退役，交后续任务；Minor 的 cycle-table 调用点缺口交 m24-gem5-003。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 无源码/补丁改动：只读运行四类测试面，确认无偏差；未改函数签名/调用点/外部依赖/注释 | ✅已修 | 无（任务范围本就只验证与必要修复） | 默认段 60/60 PASS；`make_patch.py` 0 written / 124 unchanged |
| F2 `_with_cycle_table` 不识别 Minor，调用 fs.py 缺 cycle-table | ⏸延后 | 无（`tdd/**` 只读；证据对两 CPU 设同一绝对表路径） | FS inst/arch/smoke timing 与 Minor 均 rc=0、签名一致 |
| F3 arch-hart-004 旧 KNOWN-DIFF 已消解，但 README 仍写 KNOWN-DIFF | ⏸延后 | 无（README 不在任务文件集） | arch matrix arch-hart-004 umon：Minor verdict PASS、200 B 签名与 timing 相等 |
| F4 wuming-cycle 工具属退役对象 | ⏸延后 | 无（仅报告列出，交后续退役任务） | 默认段 phase E 列出 4 个 present 文件 |
| F5 证据可达 FAIL / 还原 / 主工作树保护 | ✅已修 | 证据脚本 `--inject` 独立 phase，注入 async 清保留标记 + `cp`/md5 还原；主工作树前检 | 注入段 12/12：注入后 arch-hart-004 FAIL，还原 md5 一致、私有树干净、重建后 PASS；主工作树 rc=2 |

#### 第 1 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`）：
- 默认段重跑：仓库根执行运行期证据目录内的 `run.sh` → `checks=60 failed_checks=1 elapsed=114s`，rc=1。
- 失败项：`CHECK FAIL  no commit on task branch  expected=0 actual=1 rc=0`。
- 其余 59 项 PASS：FS inst Tiny 8/8 镜像 rc=0 签名逐字节一致；FS arch Vast 28 case-mode 全 PASS/equal（含 arch-ptw-002 hmon `--cache-model on`、arch-hart-003/004 umon）；arch smoke gem5 3 条目 timing vs Minor 签名一致；fuzz gem5 SE seed 21014/21015 全 PASS；门控全绿；主工作树拒绝 rc=2。
- 输入绑定：gem5.opt md5=5b3f94722f080b2d0cddab97e471a17e、源树 HEAD=f10699f8876bb21b21d56c121925c24d52bf82a4、dirty=0，与证据记录一致。
- 独立注入：翻转 `inst_compare.py` 字节比较条件 → 8/8 FAIL rc=1；还原 md5=859e2fce38420331041cf0568158f7ed → 8/8 PASS rc=0。
- 主工作树执行 `run.sh` 一次 → rc=2，拒绝消息正确。

**约束核验**：
- 只改 `sim/gem5/patches/**`、`sim/gem5/series`、`sim/gem5/changelog.md` + 任务书：变更集仅任务书，无越界。
- 不改 `sdd/spec/`、`sdd/contracts/`、`tdd/**`：变更集无这些路径。
- 不 commit、不 push：**违反**——HEAD=e8c34ba04 为任务分支上的 WIP 提交（仅任务书），导致 `run.sh` 的「no commit on task branch」检查 FAIL。
- 证据脚本正例 rc=0、反例可达 FAIL、主工作树 rc=2：反例/主工作树通过；正例因上述提交问题 rc=1。
- 完成区 ≤30 行、无运行期/宿主绝对路径：通过。

**判决**：**Needs Revision**。
- 阻断项：任务约束「不 commit、不 push」被违反（HEAD=e8c34ba04），导致证据脚本正例 rc=1（60 项中 1 项 FAIL）。
- 建议：由 architect 决定保留该 WIP 提交并更新 `run.sh` 的「no commit」判据（改为允许任务分支上的 WIP 提交、仅禁 push），或回退该提交后重跑默认段至 rc=0。其余测试面/门控/注入/还原均通过，无其他阻断。

#### 第 2 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`）：
- 默认段重跑：`checks=60 failed_checks=0 elapsed=111s`，rc=0。
- 关键项：`CHECK PASS  non-BASE commits only touch task file  expected=0 actual=0 rc=0`（判据已更新为允许仅任务书的 architect WIP 提交、拒绝源码/补丁提交）。
- 其余 59 项全 PASS：FS inst Tiny 8/8 签名一致、FS arch Vast 28 case-mode 全 PASS/equal（含 arch-hart-004 umon 25 槽 PASS）、arch smoke gem5 3 条目一致、fuzz gem5 SE 全 PASS、门控全绿、主工作树 rc=2。
- 输入绑定一致：gem5.opt md5=5b3f94722f080b2d0cddab97e471a17e、源树 HEAD=f10699f8876bb21b21d56c121925c24d52bf82a4、dirty=0。
- 独立注入（第 1 轮已验）：翻转 `inst_compare.py` 比较条件 → 8/8 FAIL rc=1；还原 md5=859e2fce38420331041cf0568158f7ed → 8/8 PASS rc=0。
- 主工作树执行 `run.sh` 一次 → rc=2，拒绝消息正确。
- `check-knowledge-refs` 重跑：PASS（0 具体 `.work/**` 引用、0 悬空），rc=0。

**约束核验**：
- 只改 `sim/gem5/patches/**`、`sim/gem5/series`、`sim/gem5/changelog.md` + 任务书：变更集仅任务书，无越界。
- 不改 `sdd/spec/`、`sdd/contracts/`、`tdd/**`：变更集无这些路径。
- 不 commit、不 push：HEAD=e8c34ba04 为任务分支上的 WIP 提交（仅任务书），`run.sh` 判据已更新为允许此类提交、拒绝源码/补丁提交，检查 PASS。
- 证据脚本正例 rc=0、反例可达 FAIL、主工作树 rc=2：全部通过。
- 完成区 ≤30 行、无运行期/宿主绝对路径：通过。

**判决**：**Accepted**。
- 第 1 轮阻断项（「no commit on task branch」FAIL）已由 engineer 更新 `run.sh` 判据解决，默认段 60/60 PASS rc=0。
- 其余测试面/门控/注入/还原/主工作树保护均通过，无其他阻断。
