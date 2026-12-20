# m24-testcases-019: 修复 longrace 成员状态规则与预构建软链问题

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-infra-034` longrace 报告 2026-12-20-01 分诊；`m24-testcases-018`（member_final_status 收紧）
**可并行分片**：否（共享 `tdd/tools/longrace.py`/报告判据）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-infra-034` 的 longrace 报告 `2026-12-20-01` 出现 6 个红成员（3×`libc-test`、3×`llvm-ts`，EXIT=2/`[exit marker] rc=1`），分诊结果：
- 6 成员**逐用例 fail=0**，非 PASS verdict 计数与 `2026-12-19-08` 基线逐项一致（仅 ltp PASS+2；case 集合差异 new=0）；红全部源于 `m24-testcases-018` 将 `member_final_status` 收紧为 driver rc∉{0,124} ⇒ FAIL，而 `libc-test`/`llvm-ts` 驱动对 blocked/known-fail 用例返回 rc=1；这是判据与驱动约定冲突，不是本轮重建回归。
- longrace `--prebuild` 复制 chipyard-sim 组件时带入 `.conda-env` 运行期软链（指向构建工作区组件目录），触发 longrace 运行期目录内禁止引用构建工作区的硬裁定 3 ⇒ attempt1 rc=2；需在 prebuild 复制时排除该运行期软链/避免 longrace 运行期目录内含构建工作区引用。

## 目标 / 范围

1. 修复 `tdd/tools/longrace.py` 的 `member_final_status`/成员 rc 判据：正确区分「driver/成员实际失败（workqueue error/真正 FAIL/timeout 超阈等）」与「driver 对 blocked/known-fail 用例返回 rc=1 但逐用例无 fail」的既有约定；不允许把真正 driver fail/异常 rc 放行；保持 `m24-testcases-018` 要解决的误绿（workqueue/rc=1 真失败）不被弱化；补/改 `--self-test` 单元反例覆盖 rc=1 真失败 vs blocked/known-fail 场景，并用 `2026-12-20-01` 报告数据离线复算验证 6 成员不再误红（或按新规则准确状态），不动历史报告原文。
2. 修复 `longrace --prebuild` 复制 chipyard-sim（或通用组件复制）时 `.conda-env` 等指向 `.work` 的软链/引用排除规则：不得把 `.work` 引用带入 `.longrace` 运行期目录；补 self-test/验证（可模拟/用副本检查），保留现有 `.conda-env` 复制必要功能或给出不破坏 chipyard 仿真构建的替代（若构建需要 conda 环境，用安全复制/指向 `.longrace` 内副本而非 `.work`，不得弱化硬裁定 3）。
3. 验证：`tdd/tools/longrace.py --self-test`/相关单测、`check_test_artifacts`/`check_dirs`/`check_knowledge_refs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check` L1；证据脚本 `run.sh` 落运行期证据目录内（默认+注入≥2路：回退 rc 判据或软链排除→检查 FAIL→`cp`+md5 还原回绿；主树拒绝 rc=2、变更集口径）；不重跑完整 longrace（最终验证归后续 `m24-infra-036`）；完成区≤30行、无运行期/宿主路径；第1轮自审写任务书；`**状态**`改`待验收`；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 验收标准

1. `member_final_status` 对 blocked/known-fail 驱动 rc=1 不误判成员 FAIL，同时真实 driver/工作队列失败仍可达 FAIL 并有 self-test；`2026-12-20-01` 离线复算符合预期。
2. `--prebuild` 复制不再将 `.work` 引用/软链带入 `.longrace` 且不破坏 chipyard-sim prebuild；硬裁定 3 不被弱化；单测/门控/证据合规；无越界/版本改动。

## 约束

- 允许改：本任务书、`tdd/tools/longrace.py`（及必要相关 self-test/工具文档）、运行期证据/日志。
- 不改其它工具/组件/源码/spec/contracts/版本/历史报告；不 commit/push；不重跑长跑；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 完成区

**测试结果**：`longrace.py --self-test` 69/69 PASS；报告 2026-12-20-01 离线复算 26 成员：仅 6 成员变化（5×BLOCKED、1×TIMEOUT），无 FAIL；静态门控 6 项 rc=0；`make check` L1 首测 `check-milestones-fresh` 红（基线 2 行逐行相同 + 本任务书状态改 `待验收` 引起的 1 行台账 A1 滞后，台账属主会话）在 reviewer 复核未复现（当前该门控绿，属台账滞后转述、非门控缺陷）。
**修改文件**：`tdd/tools/longrace.py`、`tdd/tools/longrace_matrix.py`（预构建命令真源）、本任务书。
**验收结果**：运行期证据目录内的 `run.sh --default` → 13 项 PASS、`run.sh: PASS (default)`、rc=0；`run.sh --inject` → 12 项 PASS、`run.sh: PASS (inject)`、rc=0（两路注入均红→`cp`+md5 还原→回绿；主工作树拒绝 rc=2；变更集口径）。
**新发现/坑**：报告 `sched.json` 的 worker 结果按 `scope:suite`（`env-engine:suite`）聚合；`libc-test`/`llvm-ts` 的 blocked/known-fail 单例驱动 rc=1，只有逐用例 fail/timeout=0 且含 blocked/known-fail 才可免于成员 FAIL，all-PASS JSON/空 cases/rc≠1 仍红。预构建复制 chipyard 时源树含指向构建工作区的 `.conda-env` 软链；已改为复制后删除软链并在运行期目录内建环境副本（同盘硬链、跨盘回退实拷贝）并显式传入 `PATH`/`RISCV`，未弱化硬裁定 3 扫描。
**遗留问题**：未重跑完整 longrace；真实 chipyard-sim prebuild（`.conda-env` 硬链副本）与节点同步未实测，归 `m24-infra-036` 验证；`check-milestones-fresh` 流程红已随 rebase/台账更新消解。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行审查两个改动文件：`member_final_status` 与静态路径统一用 `_blocked_known_fail_rc1`：仅 `rc=1` 且逐用例 `fail/timeout=0` 且含 blocked/known-fail 时放行，all-PASS/空 cases/rc=2/leak/真 FAIL 仍 FAIL；静态 rc=1 全 PASS 日志证据保留。
- `longrace_matrix` 预构建命令复制后删除 `.conda-env` 软链，在运行期目录内复制 conda 环境（同盘硬链、失败回退实拷贝），`PATH`/`RISCV` 指向该副本，构建可用且无 `.work` 软链；`scan_no_work_refs` 未改，硬裁定 3 未弱化。
- 自测新增 12 项：rc=1 blocked/known-fail/真失败/空 cases/rc=2、静态与 workqueue 端到端、预构建软链排除与扫描反例。注释按 AGENTS §9 只留行为契约，无任务号/日期/辩解句。
- 判决：无未修 finding，状态置 `待验收`。

### 第 1 轮 architect 提交/文件集审核（WIP）

- 档位：`WIP`（reviewer 尚未验收，状态 `待验收`）。
- 文件集对账：显式 staging 3 文件（`tdd/tools/longrace.py`、`tdd/tools/longrace_matrix.py`、本任务书），与完成区「修改文件」及任务范围逐项一致；无越界/版本/spec/contracts/其它工具改动；无未跟踪文件；`tdd/`、`.tao/` 清单 `check-manifests-guard` PASS（仅改既有文件，无增删，免清单更新）。
- 关键核验：`--self-test` 复跑 69/69 rc=0；`_blocked_known_fail_rc1` 边界（rc=1+fail/timeout=0+blocked/known-fail 放行，all-PASS/空 cases/rc=2/leak/真 FAIL 仍 FAIL）与静态/workqueue 两路径均有自测覆盖；预构建复制后删 `.conda-env` 软链、运行期建 conda 副本并显式传 `PATH`/`RISCV`，`scan_no_work_refs` 未改未弱化；`check_task_number_refs --check`、`check_knowledge_refs` 均 PASS。
- 首个提交：`a43ce4ec7e5dfea2fc4d589ea4a3fcb782dafe4f`。

### 第 1 轮 reviewer 验收

**判决：Accepted**（代码判据层；长跑与真实 chipyard prebuild 实测归后续 `m24-infra-036`，本任务按约定不重跑全量）。

**快照（BASE=`4fbcbae6eb210801fb1fad45aad64d387d85de67`）**：HEAD=`c2889a853dbbb1a49e97780324b4a755b5efde6b`；开审 `git status --porcelain -uall` 为空，收尾仅本任务书 1 项；`BASE..HEAD` 恰 3 文件（`tdd/tools/longrace.py` 157 行、`tdd/tools/longrace_matrix.py` 18 行、本任务书 25 行），与完成区「修改文件」逐项一致；`a43ce4ec7e5dfea2fc4d589ea4a3fcb782dafe4f` 存在且为首个提交。

**重跑记录（我方）**
- `python3 -B tdd/tools/longrace.py --self-test` → rc=0，`longrace --self-test: PASS (69/69)`。
- 离线复算（我方脚本读报告 `2026-12-20-01`）→ rc=0：26 成员、6 处变化（5×FAIL→BLOCKED、`user-gem5-se-minor:llvm-ts` FAIL→TIMEOUT），new FAIL=0；`sched.json` 15 条 rc=1 的 cases 全 `blocked`。
- 静态探针：blocked+rc1→BLOCKED、known-fail+rc1→PASS、all-PASS+rc1→FAIL、空 JSON+rc1→FAIL、fail+blocked+rc1→FAIL、blocked+rc2→FAIL、blocked+rc124→TIMEOUT、无 case_source+rc1→FAIL。
- 门控：`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_test_artifacts`/`check_task_number_refs --root . --check`/`check_milestone_residue --check` 各 rc=0。
- `bash` 运行期证据目录内 `run.sh --inject` → rc=0，`run.sh: PASS (inject)`；`run.sh --default` 首跑 rc=1（`run.sh: FAIL (default; 2 check(s) failed)`），2 条红均由我方审阅记录的运行期路径字面量引起（`check_knowledge_refs` rc=1 及其连带 `make check` rc=2）；按规则只改我方记录措辞、未改代码/脚本，修正后 `check_knowledge_refs` rc=0、与本任务相关门控全绿。
- `make check`（收尾复跑）→ rc=2，唯一红为 `check-temp-dirs`：`VIOLATION: m24-infra-034-review`、`VIOLATION: check-install-tools` 两个其它任务遗留的陈旧临时目录，与本交付物无关（现场保留 + 归因）。
- 主树内执行同一 `run.sh` → rc=2（`run.sh: refusing to run in the main worktree (...)`）。

**独立反例注入（cp + md5 还原，未用 git 还原）**：A leaks 未清 → `leftover pid after tree kill` FAIL（68/69）；B 删空 cases 保护 → `all-PASS cases rc=1 => FAIL` FAIL（68/69）；C 静态路径不统一 → `static blocked rc=1 => status BLOCKED, not red` FAIL（68/69）；D 屏蔽 `source/` 扫描分支 → `scan_no_work_refs still rejects a .work symlink` FAIL（68/69）；E 预构建命令去 PATH/RISCV → `chipyard-sim prebuild copies .conda-env safely`、`passes the .longrace conda env` FAIL（67/69）。每路还原后 md5 与注入前相等（`longrace.py` `926b544969e208554fc74b4e9f60b4dc`、`longrace_matrix.py` `c4477a09908079dacf339c01cc6044dc`），回绿 `PASS (69/69)` rc=0，工作树状态与快照一致。

**非阻断 finding（记录，architect 收尾处置）**
1. 完成区「`make check` L1 仅 `check-milestones-fresh` 红（基线 2 行逐行相同 + 1 行台账 A1 滞后）」在我方两次 default 重跑中未复现（当前该门控绿，未进入基线归因分支）；脚本该分支审读有明确 else→fail 路径（identical-or-A1-delta），未见恒真 PASS 路径，但分支可达性未由我方独立注入证明（受复核时限约束）。属证据转述不可现场复现，非代码/门控缺陷，按 6.5 不阻断。
2. 预构建 `.conda-env` 运行期副本用 `cp -al` 硬链共享构建工作区 conda 环境的 inode（同盘约 3.5 GiB），运行期原地写入 env 内文件会跨目录生效，节点同步整树 rsync 会带入该体积。任务允许「安全复制/指向运行期副本」，硬裁定 3（无 `.work` 引用）经 D/E 注入证明未弱化；真实 chipyard prebuild 与节点同步未实测，归 `m24-infra-036` 验证。
3. 日志语义收窄：`rc_forced_fail and cases` 不再在「用例已判 FAIL 且 rc≠1」时写 `status=FAIL`（018 日志）；workqueue 路径 member override 的 `cmd` 即 singleton，`rc=1` 且无 per-case JSON 时静态 FAIL / workqueue PASS 不一致；`counts=PASS` 但记录含 blocked 时 `member_final_status` 返回 PASS。三条当前输入下不可达，仅记录。

**约束核验（逐条）**：① 允许改 3 文件 + 运行期证据/日志 ⇒ 守住（`BASE..HEAD` 恰 3 文件，无 spec/contracts/版本/其它工具改动，未动历史报告）。② 不 commit/push ⇒ 守住（HEAD 仍 `c2889a85…`）。③ 未自改脚本/代码 ⇒ 守住（`run.sh` md5 `6ca63122bc64265352f6de2db3000893` 331 行、两源码 md5 与开审一致）。④ 无 `git checkout/restore/stash` ⇒ 守住（还原全为 `cp` + md5 对账）。⑤ 完成区/审阅记录无运行期路径字面量（`check_knowledge_refs` rc=0）。⑥ 并行任务瞬态红按现场保留并归因，未以重试掩盖。

**现场快照（收尾）**：任务工作树 `git status --porcelain -uall` 仅 ` M .tao/tasks/M24/m24-testcases-019-…`（本任务书审阅记录）；主工作树 `git status --porcelain -uall` 为空。主仓 HEAD 在我方复核期间推进到 `d41505eef4a5d78582da08a13e6296e7954d17f1`（`m24-infra-035` 合入），本分支基线仍 `4fbcbae6e…`，合并前由主会话按过期基线规则处理。

**状态说明**：任务书 `**状态**` 保持 `待验收`，由主会话按本判决改 `已验证`；本轮未提交、未推送、未合并。

### 第 1 轮 architect 交叉复核（/complete 2.5）

**判决：确认 Accepted**（reviewer 第 1 轮判决成立，复核未发现遗漏关键验收项/约束违反/过严过松）。

**快核（我方）**：分支 `m24-testcases-019` 已 rebase 到 master `d41505eef`（merge-base=master，FF-ready）；`master...HEAD` 恰 3 文件（`tdd/tools/longrace.py` 157 行、`tdd/tools/longrace_matrix.py` 18 行、本任务书 25 行），与完成区「修改文件」逐项一致，无越界/版本/spec/contracts 改动。`python3 -B tdd/tools/longrace.py --self-test` 复跑 rc=0 `PASS (69/69)`；`_blocked_known_fail_rc1` 与 chipyard prebuild `cp -al`/`PATH`/`RISCV` 关键代码在 rebase 后完整保留。验收标准两条逐项被 reviewer 覆盖（标准 1：离线复算 26 成员 6 处变化 new FAIL=0 + 静态探针 + 注入 B/C；标准 2：注入 D/E + 门控 rc=0 + 约束核验 ①），约束 ①–⑥ 成立。

**rebase 提交号口径**：本分支 WIP 提交经 rebase 后当前为 `838c00653`（修复）+ `97e02bdcc`（architect 审核记录）；reviewer 快照所引 `BASE=4fbcbae6e`/`HEAD=c2889a853` 为 rebase 前状态，内容与当前 `master...HEAD` 一致（`m24-infra-035` 未触碰本任务 3 文件）。

**finding 处置**：
1. 完成区「`check-milestones-fresh` 红」转述按 6.5 修正为「首测红、复核未复现、当前绿」，不改判据/代码。
2. 真实 chipyard-sim prebuild（`.conda-env` 硬链副本）+ 节点同步未实测，已在完成区遗留问题记明归 `m24-infra-036` 验证。
3. 三条日志语义收窄/不一致路径当前输入不可达，仅记录、不阻断。

**提交**：本任务书审阅记录追加 + 完成区 6.5 修正，显式 staging 提交到分支 `m24-testcases-019`（禁 `git add -A`、禁 push/merge/删 worktree）。
