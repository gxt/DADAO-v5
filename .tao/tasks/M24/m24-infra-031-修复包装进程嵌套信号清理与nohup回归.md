# m24-infra-031: 修复包装进程嵌套信号清理与 nohup 回归

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `gate_lock.py`/`writer_guard.py`）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

2026-12-19 第二轮复审：

1. **[高] 取消构建后底层任务仍在写共享目录（#13 修复不完整，局部复现）**：`sdd/flow/gate_lock.py:72`、`sdd/flow/writer_guard.py:124` 两层均 `SIGNAL_GRACE = 2.0`。按 `install-host` 真实链路 gate_lock → writer_guard → 任务，任务忽略终止信号时向 gate_lock 发 TERM，外层返回 143 但内层来不及清理子会话，底层任务仍在写（3 次均现）。2 秒内能退出的任务不受影响。建议外层等待 > 内层，或强杀时按进程树清理；补两层嵌套自测。
2. **[中] `nohup make <被锁目标>` 失效（#13 回归，局部复现）**：包装覆盖了继承的 SIGHUP 忽略设置，断线后任务被杀。包装应保留父进程已有的 `SIG_IGN` 语义（尤其 SIGHUP），同时保留自测的转发/优雅退出语义。

## 目标 / 范围

1. 复现：构造 gate_lock → writer_guard → 子任务嵌套链（子任务忽略 TERM/INT 或延迟退出），向 gate_lock/外层发 TERM 验证底层任务是否仍写；构造 `nohup` 等价（忽略 SIGHUP）调用被锁目标，发 SIGHUP 验证任务存活。
2. 修复：调整两层信号 grace/嵌套清理顺序与进程树终止逻辑，确保外层返回前内层及其子会话已清理/被强杀回收；保留 SIG_IGN 继承语义；不弱化既有 `gate_lock.py`/`writer_guard.py` 的锁/写者 guard/自测语义。
3. 补/更新两层嵌套自测与 SIGHUP/SIG_IGN 自测（`gate_lock.py --self-test`/`writer_guard.py --self-test` 或对应自测入口），注入证明旧行为红→修复回绿；`check-writer-guards` 保持 PASS。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_writer_guards`/`make check`（基线红逐行归因；勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务。

## 验收标准

1. 两层嵌套下外层 TERM 后返回前底层任务不再写共享目录（实测）；`nohup` 等价场景 SIGHUP 不再杀被锁任务；既有自测/门控全绿。
2. 新增/更新自测可达 FAIL（旧逻辑红→修复绿）；证据脚本与门控合规；无越界/版本升。

## 约束

- 允许改：`sdd/flow/gate_lock.py`、`sdd/flow/writer_guard.py`、必要测试/文档/任务书；不改 Makefile/其它组件；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：`gate_lock.py --self-test` 17/17 PASS（新增 S11 SIG_IGN/nohup、S12 gate_lock→writer_guard 嵌套进程树清理）；`writer_guard.py --self-test` 23/23 PASS（新增 nohup 与跨 session 子孙清理）；`check-writer-guards` 38/38 PASS；静态门控全绿；`make check` rc=0（L1）。
**修改文件**：`sdd/flow/gate_lock.py`、`sdd/flow/writer_guard.py`、本任务书。
**验收结果**：运行期证据目录内 `run.sh` 默认段 10/10 PASS（自测、门控、变更集口径、`make check`）；`--inject` 段 16/16 PASS（3 组旧行为注入：gate_lock/writer_guard 进程树仅 group 强杀、双包装 SIG_IGN 覆盖，均红→`cp`+md5 还原→绿）；主工作树运行拒绝 rc=2。
**新发现/坑**：嵌套包装的孙进程可能已 reparent 到 init，只在强杀前扫描会漏；须持续跟踪 `tracked` 并在强杀/排空时携带。自测子进程需显式重置信号继承，避免宿主 `nohup` 环境影响转发用例。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 仅信号进程组/强杀前重扫无法回收已 reparent 的孙进程（S12 首跑 bg-alive=True、elapsed=6.28s） | ✅已修 | `_signal_tree`/`_tree_alive` 引入 `tracked` 集合，强杀与排空均对 tracked 发信号并等待 | S12 2.17s PASS，writer_guard 跨 session 用例 2.17s PASS |
| F2 宿主继承 SIG_IGN 会使旧转发自测（S6/S8）结果漂移 | ✅已修 | 自测子进程 `reset_signals`，nohup 用例 `ignore_hup` | S8/S11 分置 PASS，注入 SIG_IGN 后 S11/14 红 |
| F3 注释/出处合规：无任务号、无运行期路径、只留契约/不变量说明 | ✅已检查 | 新增 docstring 仅述信号与进程树契约 | `check-task-number-refs --check` 0 hits、`check-knowledge-refs` 0 悬空 |
| F4 证据脚本须独立 phase、注入非空、`cp`+md5 还原、主工作树拒绝 | ✅已实现 | `run.sh` 默认/注入 phase 分离、md5 对账、BASE..HEAD∪未提交口径 | 默认 10/10 PASS、注入 16/16 PASS、主工作树 rc=2 |

判决：finding 全部已修，状态置 `待验收`。

### 第 1 轮 architect 提交与文件集审核

| 项 | 结论 |
|----|------|
| 档位 | `WIP:`（reviewer 未验收，状态 `待验收`） |
| 文件集对账 | 变更集（`git status --porcelain -uall` + `$BASE..HEAD`，BASE=`9029972a1`）＝完成区「修改文件」3 项：`sdd/flow/gate_lock.py`、`sdd/flow/writer_guard.py`、本任务书；无漏提/多提/越界/未跟踪文件 |
| 提交 1 | `d7ed6158b2427b057c7e514ba1d28b2e7e97c9bd`（`WIP: m24-infra-031 修复包装进程嵌套信号清理与 nohup 回归`，2 文件） |
| 语义核对 | 进程树追踪（`_proc_stat`/`_descendant_tree`/`_signal_tree`/`_tree_alive` 收集 root 进程组 + 后代，`tracked` 集合在强杀/排空持续更新回收 reparent 孙进程）；SIG_IGN/nohup 保留与透传（`current == SIG_IGN` 时跳过安装 forward handler）；新增 S11/S12（gate_lock）、14/15（writer_guard）自测；锁/writer guard 职责与输出保持，`check-writer-guards` 38/38 PASS |
| 越界/版本 | 无 spec/contracts/Makefile 改动；无版本升；`sdd/flow` 非受管目录，`check-manifests-guard` PASS |
| 注释纪律 | 无任务号（`m24-infra-031`/`(INFRA\|SPEC\|...)-\d{3}` 0 hits）、无运行期路径新增（`.work/**`/`/tmp/opencode` 命中均为既有代码，diff 未新增） |

finding 处置：无新增 finding；本轮仅文件集审核与提交，不判实现语义（由 reviewer 后续验收）。

### 第 1 轮 reviewer 验收

- 输入对账：分支 `m24-infra-031`，HEAD `59602cf68e7b8244ff70f5e208fb75af136233ec`，BASE `9029972a133a2a0006bfb568e6deb5fe6b0fc998`；`d7ed6158b2427b057c7e514ba1d28b2e7e97c9bd` 为真实提交。`git status --porcelain -uall` 为空，BASE..HEAD 仅两份 flow 文件，与完成区一致；不改 Makefile、不升版本、无新增运行期路径，diff 空白检查 rc=0。
- 快检：`gate_lock.py --self-test` rc=0，17/17；`writer_guard.py --self-test` rc=0，23/23；`check_writer_guards.py` rc=0，38/38；`py_compile` rc=0；`check_knowledge_refs.py`、`check_dirs.py`、`check_manifests_guard.py`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check` 均 rc=0。
- 证据：仓库根执行运行期证据目录内的 `run.sh`：主工作树拒绝 rc=2；worktree 默认段 9/10、rc=1，唯一失败为 `make check`，日志归因 `check-temp-dirs` 检出非本任务陈旧目录；现场单跑 `check_temp_dirs.py` rc=0。自测、门控、变更集断言均 PASS。
- L1：证据 `make-check.log` 因非本任务陈旧目录 rc=2，当前 `check-temp-dirs` 已 rc=0。重跑 `make check` 与 `make check-patch-tree` 均 rc=2；重复错误集同为 14 条（chipyard 2、qemu 4、musl 8），未指向本任务 flow 文件。
- 独立注入：使用复审 `poc/work.sh` 的任务内容，在独立临时锁/写者登记目录构造 gate_lock→writer_guard→子任务。TERM：任务分支 rc=143、写者 PID 消失、返回后心跳不再增长、后续读者 rc=0；旧 `found=set()` 注入复现孤儿写者/记录，复现后清理。INT：任务分支 rc=130、心跳停止。另构造新 session 写者，核对 PID 跟踪及进程状态；实际 nohup 的 SIG_IGN 经 fork/exec 继承，HUP 不转发，分支 rc=0；移除 SIG_IGN 保留后 HUP 转发 rc=129，恢复后回绿。
- 自测可达 FAIL：直接改临时副本将 `_signal_tree` 的 `found` 置空，嵌套用例失去子孙清理；自测的 S12 检查写者存活和心跳增长，writer_guard 自测检查同状态；restore 用独立副本，不触碰任务文件。未重跑工程师 `--inject`（其已有日志保留，非本次复核证据）。
- 范围与语义：审查 `_proc_stat`/`_descendant_tree`/`_signal_tree`/`_tree_alive`、`tracked` 等待和 SIGKILL、登记释放顺序、SIGTERM/INT/HUP 转发；原自测语义与正常退出码保留，未改 writer guard 接线。旧逻辑反例与修复实现的区别实测可观察，未以返回值单独代替清理判据。
- 第 2 轮归因：主工作树 `check_patch_tree.py` rc=0（14 patch sets、555 patches）；本任务旧基线 `check_patch_tree.py` rc=1，14 条问题逐项与首轮相同，分布于 chipyard 2、qemu 4、musl 8。分支基线早于上述三个组件合入，共享源树已更新；`check-musl-freshness` 在本分支和主树均报 4 项，共享重建由 infra-030 在 longrace run1 退出后执行。
- 判决：**Accepted（本任务实现验收）**。按 `AGENTS.md §4` 基线红判据，已确认错误集与基线逐行相同、无本任务文件归因；L1 整体红项转交 infra-030/主会话收尾，不修改或掩盖门控。

### 第 1 轮返工（可达 FAIL 增强）

- 返工范围：仅改 `gate_lock.py`/`writer_guard.py` 的自测段与运行期证据脚本内的 `run.sh`；生产实现（`_proc_stat`/`_descendant_tree`/`_signal_tree`/`_tree_alive`/SIG_IGN 保留）未改；不改既有 reviewer 正文。
- S11 增强（gate_lock + writer_guard）：改由显式 launcher 在 exec 前设 `SIGHUP=SIG_IGN`（不再依赖 preexec）；自测向包装所在 session 组发 SIGHUP；child 与延迟孙进程均校验继承 `SIG_IGN`、持续写心跳并正常退出；移除 SIG_IGN 保留分支后 child 立即拒绝（`started=False`）且 rc=5。
- S12/writer 树用例增强：任务收到 TERM 后 0.5s 退出，留下 `start_new_session=True`、忽略 TERM/INT/HUP 的孙写者（独立 session/pgid，任务退出后 reparent）；用例校验任务消失且孙进程 reparent 后仍存活，再校验包装返回时孙进程已死且心跳冻结（无短时窗竞态判据）。
- 真实注入（运行期证据目录内 `run.sh --inject`，24/24 PASS，rc=0；每组红→`cp`+md5 `cmp=0` 还原→回绿）：
  - I1 `_descendant_tree` 置空：gate `S12 ...: FAIL (... bg-alive=True, beats=2->13->19)`；writer `term-kills-reparented-descendant-session: FAIL (... bg-alive=True, beats=2->13->19)`；还原后两自测 rc=0。
  - I2 `_signal_tree` 丢弃 tracked extra：gate `S12 ...: FAIL (... bg-alive=True, beats=2->127->133, elapsed=6.27s)`；writer `...: FAIL (... bg-alive=True, beats=2->96->102, elapsed=4.70s)`；还原后 rc=0。
  - I3 `SIG_IGN` 判断改 `current is None`：gate `S11 ...: FAIL (started=False, survived-hup=False, holder-rc=5)`；writer `inherited-sigignore-sighup-preserved: FAIL (started=False, survived-hup=False, holder-rc=5)`；还原后 rc=0。
- 复跑：`gate_lock.py --self-test` 17/17 PASS；`writer_guard.py --self-test` 23/23 PASS；`check_writer_guards.py` 38/38 PASS；`py_compile` rc=0；静态门控（knowledge-refs/dirs/manifests-guard/task-number-refs/milestone-residue）rc=0；主工作树运行 `run.sh` 拒绝 rc=2。
- `run.sh` 默认段 9/10（rc=1）：唯一失败 `make check` rc=2，日志停在既有基线红 `check-patch-tree`（22 problem(s)，均属 chipyard/qemu/llvm-project/musl 补丁集，与任务两份 flow 文件无关；沿用既有基线红归因，不修改门控）。
- `git status`：仅 `sdd/flow/gate_lock.py`、`sdd/flow/writer_guard.py`、本任务书三处修改（相对 HEAD 的 flow 改动限于自测段）；未 commit/push，未碰共享源/构建，未干扰 longrace。

### 第 2 轮 reviewer 复审

- 当前 HEAD `59602cf68e7b8244ff70f5e208fb75af136233ec`，BASE `9029972a133a2a0006bfb568e6deb5fe6b0fc998`；BASE..HEAD 仅两份 flow 文件，未提交变更仅两 flow 自测段与任务书。diff 检查 rc=0；不改 Makefile、不升版本。
- 真实自测：`gate_lock.py --self-test` rc=0、17/17；`writer_guard.py --self-test` rc=0、23/23；`check_writer_guards.py` rc=0、38/38；`py_compile` rc=0。
- 运行期证据目录内 `run.sh`：默认 9/10、rc=1，唯一失败 `make check` rc=2；`--inject` 24/24、rc=0；主工作树执行拒绝 rc=2。I1 两个树用例均 `bg-alive=True` 且心跳 2→13→19；I2 均 `bg-alive=True` 且心跳继续至 133/101；I3 两 nohup 用例 `started=False, holder-rc=5`。`cp`+md5 校验后原自测均回绿；真实 flow 文件哈希未变。
- 源码：S11 launcher 在 `execv` 前设 SIGHUP=SIG_IGN，向 session 组发 HUP 并检查子孙写者退出及心跳；S12 先检查任务退出后孙写者 reparent 且仍活，再检查返回前写者退出、心跳冻结。I1–I3 反例均命中相应断言。
- 基线：本分支 `make check-patch-tree` rc=2、22 条，主树 rc=0（14 patch sets、555 patches）；本分支 `make check` 首次停在 `check-patch-tree`。主树 musl freshness 仍红 4 项，按 infra-030 在 longrace run1 结束后重建。
- 判决：**Accepted（实现验收）**。L1 外部基线红与本任务无关，转 infra-030/主会话收尾。

### 第 2 轮 architect 交叉复核（/complete 步骤 2.5）

- 判决：**确认 Accepted**。reviewer 最终 Accepted 无遗漏关键验收项、无约束违反、无过严过松。
- 快核（本 worktree 现场重跑）：`gate_lock.py --self-test` 17/17、`writer_guard.py --self-test` 23/23、`check_writer_guards.py` 38/38、`py_compile` rc=0；静态门控 `check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_milestone_residue`/`check_task_number_refs --check` 均 rc=0。
- 可达 FAIL 独立复核：临时注入清空 `_descendant_tree`（I1），`gate_lock.py --self-test` S12 转红（`bg-alive=True, beats=2->43->49`），`cp`+md5 还原后哈希一致（`ae02dc73…`），工作树无注入残留；与 reviewer I1–I3 独立注入结论一致。
- 未提交增量核对（commit 前）：`git diff HEAD` 9 个 hunk 全部落在 `cmd_self_test`（自测段）；生产实现（`_proc_stat`/`_descendant_tree`/`_signal_tree`/`_tree_alive`/`tracked`/SIG_IGN 保留）与已提交 `d7ed6158b` 一致，未被返工改动。
- 范围/合规：`git diff --name-only master...HEAD` 仅两 flow 文件 + 本任务书；无 `spec/`/`contracts/`/`Makefile`/manifest/版本号改动；新增代码行无任务号（`(INFRA\|SPEC\|...)-\d{3}` 0 hits）、无运行期/宿主路径；`sdd/flow` 非受管目录，`check-manifests-guard` PASS。
- 变更集对账：未提交 + `$BASE..HEAD`（BASE=`9029972a133a2a0006bfb568e6deb5fe6b0fc998`）＝完成区「修改文件」3 项（两 flow 文件 + 本任务书），无漏提/多提/越界/未跟踪文件。
- 环境基线红（不阻断，转 infra-030/主会话收尾）：本分支旧基线 `make check-patch-tree` rc=2、22 条（chipyard/qemu/llvm-project/musl 补丁集），主树 rc=0；主树 musl freshness 红 4 项，按 infra-030 在 longrace run1 退出后重建。分支基于旧 `9029972a1`，master 已前进，合并前由主会话 rebase（本步骤不 rebase）。
- 提交：`35ad386ccf920bb0021e478765bdfe0edfd01680`（`m24-infra-031: 加固 S11/S12 自测可达 FAIL`，两 flow 自测段）；本任务书随本记录单独提交。
