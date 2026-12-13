# m23-tdd-003: 更新 cfx 覆盖矩阵里的旧路径

**模块**：tdd
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`m22-integ-001` 的覆盖矩阵 `tdd/arch/cfx-coverage.md` 与机器可读副本 `tdd/arch/cfx-coverage.tsv` 仍用迁移前路径作证据：

- `components/chipyard/...`（现为 `hdl/chipyard/...`）；
- `fpga/README.md:3:WumingTinyFPGAConfig`（`fpga/README.md` 已并入 `hdl/README.md`）。

矩阵口径是「`文件:行号:锚点` 该行必须含锚点」或 `absent:文件:锚点`，因此这些证据按现状已不可解析。

## 目标

1. 逐条替换为现路径：`components/` → `hdl/`；`fpga/README.md` → `hdl/README.md`（锚点 `WumingTinyFPGAConfig` 现位于 `hdl/README.md:21`，以现场 `grep -n` 为准）。
2. 每处 `文件:行号:锚点` 都要**现场重算行号并确认该行含锚点**；若锚点内容已变到不满足「该行含锚点」，如实记录并修正（不得靠猜）。
3. `absent:文件:锚点` 条目改成新路径后，重跑一次「全文件 0 命中」确认仍 absent。
4. 矩阵语义（72 格、`implemented 57 / missing 13 / n-a 2` 汇总、状态列、备注列）不变；只改路径/行号与必要的一句迁移说明。
5. md 与 tsv 两份保持同口径逐行对应。
6. 不改 `tdd/arch` 其它文件、不改 `cfx` 语义。

## 验收标准（逐条贴真实 rc/输出）

1. `tdd/arch/cfx-coverage.md` 与 `.tsv` 内 `components/`、`fpga/` 0 命中。
2. 写一个一次性校验（可放运行期证据目录）逐条解析所有 `path:line:anchor` 与 `absent:path:anchor`，输出 `total / pass / fail`；fail 必须为 0，并贴完整输出。
3. md 与 tsv 的 72 行状态/证据集合逐行一致（脚本比对，贴结果）。
4. `make check`、`check-comment-refs`、`check-knowledge-refs`、`check-task-number-refs` rc=0。
5. 注入：把一处证据改回 `components/...` ⇒ 校验脚本报 fail（rc≠0）；`cp`+md5 还原回绿。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改这两个矩阵文件与本任务书；不改被引用的代码/文档。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-tdd-003/`。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` static+inject 9/9 PASS；三个 ref 门控 rc=0；`make check` rc=2（3 项外部 KNOWN-RED，见验收结果）。
**修改文件**：`tdd/arch/cfx-coverage.md`、`tdd/arch/cfx-coverage.tsv`、本任务书；运行期证据目录内的 `run.sh`/`validate.py`（不入库）。
**验收结果**：
- 两份文件 `components/`、`fpga/` 各 0 命中（4 项扫描 PASS）。
- 校验 `total_refs=485 pass=463 stale=22 fail=0`：tsv 120 + md 120 条 evidence 全部解析，另含旧路径扫描与 md/tsv 一致性；`stale=22` = 2 个基线后已落地的 `absent` 证据（`arch-hmon`、`board_common vast`）在基线 `ebee64362` 复核为 0 命中，按历史快照保留并单列，未冒充 pass。
- md/tsv 逐行一致：72 行 key/status/evidence-set/note 相同；汇总 implemented 57 / missing 13 / n-a 2；状态、备注与改前逐条相同（脚本比对 0 变化）。
- 注入 `hdl/...WumingParams.scala.patch:145:val umon` → `components/...:140:val umon`：校验 `fail=4` rc=1；`cp`+md5 还原后 `fail=0` rc=0（md5 `884eaa0a…`/`d0c5a28a…` 前后一致）。
- `make check-comment-refs`/`check-knowledge-refs`/`check-task-number-refs` rc=0；`make check` rc=2：`check-milestones-fresh`（本分支基线台账把 `m21-chipyard-040` 记「待开始」，master 已改「进行中」⇒ master PASS）、`check-temp-dirs`（5 个他任务陈旧临时目录，master 同 5 条逐行相同）、`check-private-dirs`（他任务陈旧私有目录，master 同一条）；三门控脚本/台账输入相对基线 `git diff` 为空，改动仅两份矩阵文件。
**新发现/坑**：① 基线后 M22 已落地 `arch-hmon-001/002`、`WumingVastFPGAConfig` 与 `board_cfx_run.py`，快照 11 个 missing 格及上述 2 条 absent 证据已过时；按约束不改状态/备注，需另立任务刷新语义。② `DadaoConfigs.scala.patch:WumingVastFPGAConfig` 现 0 命中是配置拆到 `WumingConfigs.scala.patch`，不代表能力缺失。③ `make check` 的 milestones 项随基线更新即绿；temp/private 需主会话清理他任务残留。④ KNOWN-RED：`make check` 现唯一红 = `check-test-artifacts`（`.dadao/tests/m22-gem5-002` 顶层未登记），master 同错误集逐行 diff 为空，属并发 `m22-gem5-002` 环境红；待 `m22-gem5-002` 合入后复跑应回绿。
**遗留问题**：`make check` 未全绿（3 项外部 KNOWN-RED，均在 master 复现或由本分支基线台账过期导致）；快照语义刷新不在本任务范围。

## 审阅记录

#### 第 1 轮 engineer 自审

- 逐条复核 120 条 tsv evidence（md 同集）：全部 `path:line:anchor` 命中当前行；spec 取 `### 4.x` 标题行，contract 取对应 bullet 行，gem5/qemu 取定义行；`tdd/arch/README.md:6` 锚点 `…/32/34/63` 已不存在，改为现文 `…/32/62/63`。
- `absent:` 逐条现场重跑：迁移后的 DadaoConfigs 条目确认 0 命中；2 个基线后已落地项按 `ebee64362` 复核为 0 命中，单列 stale。
- 状态/备注/72 格/汇总与改前逐条比对 0 变化；表头保留历史快照声明并加一句迁移说明。
- 无任务号/运行期路径；未引入依赖、未改其它文件；注入用独立备份 + md5，未用 git 还原。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 快照 absent 证据 2 项基线后失效 | ⏸延后 | 未改状态/备注；校验按基线 commit 复核并单列 stale | `stale=22` 输出 |
| `make check` 3 项外部 KNOWN-RED | ⏸延后 | 未动他任务残留/台账 | master 同错误集 diff=0 |
| spec/contract/gem5/qemu/tdd 行号漂移 | ✅已修 | 逐条现场重算 | `fail=0` |
| `tdd/arch/README.md:6` 锚点内容已变 | ✅已修 | `34`→`62` 按现文 | 校验 pass |

#### 第 1 轮 reviewer 验收

**重跑记录（全部在任务 worktree 仓库根执行，输出/退出码为本人实跑）**
1. 变更集：`BASE=$(git merge-base HEAD master)` = `08eae2db5129393e0f1aa1367efc340d7e3fe2a5`；`git diff --name-only $BASE HEAD` ∪ `git status -uall` = 任务书 + `tdd/arch/cfx-coverage.md` + `.tsv` 共 3 项，与完成区声明逐项一致；验收前后 `git status --porcelain -uall` 均为空。
2. `git diff $BASE..HEAD` 逐块审阅 + 脚本比对：72 行 key/status/note 差异 **0**；evidence 变化分类 = 行号重算 113、锚点漂移 6（`contract-see.md:56` 4 处、`tdd/arch/README.md:6` 2 处，旧锚现场 grep 均 0 命中）、路径迁移（`components/`→`hdl/`、`fpga/README.md`→`hdl/README.md`、`tools/chipyard/`→`hdl/tools/chipyard/`）；72 格与汇总 57/13/2 不变；仅多表头一句迁移说明。
3. 独立校验（reviewer 自写解析器，非 engineer 脚本）：旧路径 4 项扫描各 0 命中；`total_refs=480 fail=0`（ok 434 + absent-ok 24 + stale 22）；md/tsv 72 行 key/status/note/evidence-set/column 全等；`implemented=57 missing=13 n-a=2`；rc=0。
4. stale 2 条独立复核：基线提交中两文件位于迁移前路径，`arch-hmon` 与 `board_common.py` 的 `vast` 均 0 命中；当前各 2 命中 ⇒ 快照过时属实，单列未冒充 pass（与完成区 stale=22 同口径）。
5. `make check-comment-refs` / `check-knowledge-refs` / `check-task-number-refs` 独立重跑均 rc=0。
6. `make check`：本分支 rc=2，唯一红 = `check_test_artifacts: FAIL（.dadao/tests 顶层未归属 m22-gem5-002）`；在 master（主工作树）复现 rc=2，**FAIL/Error 行集合逐行 diff 为空**（各 4 行），PASS 数同为 2980，差异仅路径前缀与任务 worktree 白名单 WARN（`.longrace`/`.vscode`）⇒ 按基线红判据属并发任务 `m22-gem5-002` 的**环境红**，记 KNOWN-RED；未删他任务目录。
7. 独立注入（`cp`+md5 备份）：把一处 `hdl/…WumingParams.scala.patch:145:val umon` 改回 `components/…:140` ⇒ 我的校验 `fail=3 rc=1`（旧路径扫描 / md 与 tsv 不一致 / 条目不可解析三路同时红）；`cp` 还原 ⇒ `fail=0 rc=0`，md5 `884eaa0a…`/`d0c5a28a…` 与注入前一致，`git status` 空。
8. 复跑运行期证据目录内 `run.sh static` ⇒ `RESULT: PASS rc=0`；`run.sh inject` ⇒ 注入红 `fail=4 rc=1` → 还原绿 `fail=0 rc=0` ⇒ `RESULT: PASS rc=0`；同脚本在主工作树执行被拒 `refusing to run in the main worktree` rc=2（仓库根守卫有效）。

**约束核验**：只改 3 文件 ✓；未 commit/push（HEAD 仍为 architect WIP `caad9063f778ab95be879276dae14ca7f652da80`，验收前后未变）✓；未动 `.dadao/tests`/他任务产物 ✓；完成区 14 行 ≤30 ✓；无运行期/宿主绝对路径（`check-knowledge-refs` PASS）✓；任务号门控 PASS ✓。

**发现（不阻断）**：① 证据脚本 `gates`/`all` 段把 `make check` 期望 rc=0，在 `m22-gem5-002` 登记前必红（环境），建议该段按 KNOWN-RED 口径处理或待其合入后重跑。② 快照 11 个 missing 格 + 2 条 absent 已因基线后落地而过时，需另立任务刷新语义（完成区已登记）。

**判决：Accepted**（唯一红项在 master 同错误集逐行相同，属并发环境红，记 KNOWN-RED）。

#### 提交审计（architect）
- 档位：WIP（任务状态「待验收」，reviewer 未验收）。
- commit：`7a7f117c1`（WIP: m23-tdd-003 更新 cfx 覆盖矩阵旧路径；3 files，+148/-130）。
- 文件集对账：完成区「修改文件」3 项（任务书 + `tdd/arch/cfx-coverage.md` + `.tsv`）与 `git status -uall` 逐项一致，无漏提/多提/越界。
- diff 性质：仅路径迁移（`components/`→`hdl/`、`fpga/README.md`→`hdl/README.md`）+ 证据行号现场重算 + 一句迁移说明；状态/备注/72 格/汇总（57/13/2）与基线逐条比对 0 变化（脚本比对）；另含必要锚点漂移修正（`contract-see.md:56` 锚 `cfx0/1/2/3/63`→`cfx0/2/3/63`、`tdd/arch/README.md:6` 锚 `34`→`62`，均因目标行内容已变，属目标#2 授权）。
- 门控：validate.py 独立重跑 `total_refs=485 pass=463 stale=22 fail=0` rc=0；`check-comment-refs` rc=0（report-only）、`check-knowledge-refs` PASS、`check-task-number-refs` PASS；注入 `components/` ⇒ `fail=4` rc=1，`cp`+md5 还原（`884eaa0a`/`d0c5a28a`）⇒ `fail=0` rc=0。
- `make check`：rebase 后 rc=2，唯一失败 `check-test-artifacts`（`.dadao/tests/m22-gem5-002` 顶层未登记，属并发 `m22-gem5-002` 任务残留，与本任务无关——本分支 diff 不含 `.dadao/tests`/`manage_tests` 任何路径）；原 3 项 KNOWN-RED（milestones-fresh/temp/private）已全绿（milestones-fresh PASS、temp/private 单独重跑均 PASS）；`check-manifests-guard` PASS。
- rebase：master 已前进至 `08eae2db5`，本分支 fast-forward 后 HEAD 与 master 同点再落 WIP commit；`git merge-base --is-ancestor master HEAD` 成立。
