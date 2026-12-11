# m23-llvm-007: 重新生成 ISA 覆盖矩阵证据行（m23-llvm-006 后）

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-llvm-006`（`DADAOISelDAGToDAG.cpp.patch` 行号位移）
**可并行分片**：否（生成物单点）
**预估**：1 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`m23-llvm-006` 修改了 `components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOISelDAGToDAG.cpp.patch`（新增 PIC 分支），补丁内物理行号整体后移。`tools/llvm/llvm-isa-backend-matrix.{md,tsv}` 里记录的是**补丁物理行号**（如 `isel-cpp:DADAOISelDAGToDAG.cpp.patch:861:br_nz_rb`），未同步导致 L1 `check-isa-coverage` 失败：

```
-| `br.nz_riii_rb` | ... | isel-cpp:DADAOISelDAGToDAG.cpp.patch:861:br_nz_rb |
+| `br.nz_riii_rb` | ... | isel-cpp:DADAOISelDAGToDAG.cpp.patch:883:br_nz_rb |
gen_isa_coverage --check: FAIL（2 项）
make[1]: *** [Makefile:2279: check-isa-coverage] Error 1
```

## 目标

1. 在任务 worktree 内运行生成器重新派生矩阵（`python3 tools/llvm/gen_isa_coverage.py`，默认写 `tools/llvm/llvm-isa-backend-matrix.{tsv,md}`），确认 `python3 tools/llvm/gen_isa_coverage.py --check` rc=0。
2. 逐条核对 diff：应只有因行号位移产生的**证据行号**变化（如 861→883、860→882 等），不得有层取值（accept/reject、yes/no）或记录增删的语义变化；若出现语义变化 ⇒ 停下报告。
3. 提交生成物（md + tsv），不改补丁/不改脚本/不改 `contracts/opcodes.yaml`。

## 验收标准（逐条贴真实 rc/输出）

1. `gen_isa_coverage.py --check` rc=0，输出 `PASS`（贴“真源记录 263；第①层 …；第②层 …；证据行复核 …”整行）。
2. `git diff --stat` 仅 2 个生成物；`git diff` 逐条列出变化行，确认只有行号且新旧行号与补丁实际行对应（可 `sed -n '<new>p'` 抽验 2 条）。
3. `check-isa-coverage`（`make check-isa-coverage`）rc=0。
4. `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tools/llvm/llvm-isa-backend-matrix.{tsv,md}` 与本任务书；不改 `components/`、`contracts/`、脚本。
- 不 commit、不 push；临时文件落运行期临时目录。

## 完成区

**测试结果**：证据脚本 6 个阶段 / 17 项断言全部 PASS，失败 0；`--check` PASS、`make check-isa-coverage` rc=0。
**修改文件**：`tools/llvm/llvm-isa-backend-matrix.tsv`、`tools/llvm/llvm-isa-backend-matrix.md`（生成器重派生）、本任务书。
**验收结果**：
- `python3 tools/llvm/gen_isa_coverage.py` rc=0；`--check` rc=0，整行：`gen_isa_coverage --check: 真源记录 263；第①层 accept 263/reject 0；第②层 yes 202/no 61；证据行复核 449；lit 口径抽查 263` + `PASS`。
- `git diff --stat`：tsv 34+/34-、md 34+/34-；共 34 行/文件变化，全部是 `isel-cpp:DADAOISelDAGToDAG.cpp.patch:<行号>` 的 +22 位移（m23-llvm-006 插入 22 行）；非证据列、263 条记录、id 集合、accept/reject、yes/no 全部不变，证据条数与 anchor 不变，其他补丁源位移均为 0。
- 抽验（行号变化的 isel-cpp ref，run.sh 现场取）：`587→609` 第 609 行 `+ CurDAG->getMachineNode(DADAO::add_o_bbd, ...)`；`861→883` 第 883 行 `+ : DADAO::br_nz_rb;`；另对 49 条 isel-cpp 证据 ref 全量回读 anchor 均命中。
- 门控：`check-isa-coverage`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 均 rc=0。
- 证据脚本：运行期证据目录内的 `run.sh`，基线固定取本任务派单 commit `a7b1c6f7b`、变更集 = `$BASE..HEAD` ∪ 未提交（显式并集），`base.{tsv,md}` 取 `$BASE` 快照；注入 A（accept→reject）与注入 B（883→861）均预期 FAIL，`cp`+md5 还原后回绿（md5 对账一致）。
**新发现/坑**：① `--check` 的 FAIL 明细被 `difflib` 输出 `[:12]` 截断（`gen_isa_coverage.py` 内 `diff=...[:12]`），只示前 12 行；真实漂移 34 行/文件，判定漂移量须以 `git diff` 为准，勿据 FAIL 输出断定「仅 2 处」。② 证据脚本若用裸 `git status` + `HEAD` 基线，WIP 提交后 `HEAD` == 工作树 ⇒ 阶段 2–4 恒 FAIL（`F5`）；固定派单 commit 后自检可复现。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查面**：2 个生成物（机械重派生）+ 本任务书 + 证据脚本 `run.sh`。逐项核对：

- 生成物 diff：34 行/文件，全部落在第 10 列 `L2_evidence`（及同列 MD 单元格）；非证据列逐列比对全同；263 条记录、id 顺序、accept/reject（263/0）、yes/no（202/61）全同；证据 token 数与 anchor 全同，位移集合 = `{isel-cpp:+22, 其余:0}`，与 m23-llvm-006 插入 22 行（补丁头 `@@ -0,0 +1,941`→`963`，插入 hunk 在物理 390 行处）一致。
- 行号真实性：对 49 条 `isel-cpp:DADAOISelDAGToDAG.cpp.patch:N:anchor` 全量回读补丁第 N 行均含 anchor；抽验 `587→609`、`861→883` 见完成区。
- 越界：`git status -uall` 仅 3 个路径（2 生成物 + 本任务书），`components/`、`contracts/`、脚本零改动；未 commit。
- 证据脚本：头部主工作树/非 git 守卫实测 rc=2（主工作树 `refusing to run`、非 git `fatal: not a git repository`）；默认段 `runN` 与注入段 `runN-inj` 目录隔离，注入日志不覆盖默认段现场；还原用 `cp` 备份 + md5 对账（未用 git 还原）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 run.sh 语义扫描含恒真断言（`... or True`），违反「禁恒真」 | ✅已修 | 改为「记录 id 集合相等」断言 | 阶段 3 PASS，失败项 0 |
| F2 抽验取「变更行的首个 isel-cpp ref」，可能命中未变化的行号（曾取到未变的 167） | ✅已修 | 新旧 token 成对比较，只取行号变化者 | 抽验输出 `587→609`、`861→883` |
| F3 完成区初稿抽验写 `883p/916p`，与脚本现场取值不一致 | ✅已修 | 按脚本实取 609/883 改写 | 完成区第 3 条 |
| F4 `--check` FAIL 输出 `[:12]` 截断，易误判漂移规模 | ❌不修（脚本不在本任务范围） | 无 | 记入「新发现/坑」 |

**判决**：F1–F3 已修并复验，F4 属范围外且已登记；无未修 finding ⇒ 状态置「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录**（全部在任务 worktree 仓根、相对路径执行；均本人实跑）：

- `python3 tools/llvm/gen_isa_coverage.py --check` → `gen_isa_coverage --check: 真源记录 263；第①层 accept 263/reject 0；第②层 yes 202/no 61；证据行复核 449；lit 口径抽查 263` + `gen_isa_coverage --check: PASS`，**rc=0**。
- `make check-isa-coverage` **rc=0**；`make check-tasks` **rc=0**（报告型：① 漏收尾 1 = 本任务「待验收」，预期）；`make check-knowledge-refs` **rc=0**（PASS，0 具体 `.work/**` 引用、0 悬空）；`make check-dirs` **rc=0**（PASS）。
- 独立全量重算（自写比对脚本，落在运行期临时目录）：基线固定取任务基线 commit vs 分支头，tsv 263 条记录、id 顺序一致；**仅 `L2_evidence` 列 34 行变化**，非证据列逐列全同；证据 token 449=449，kind/file/anchor 形状全同；位移集合 = `DADAOISelDAGToDAG.cpp.patch:+22 ×39`、其余全部 0；全量 anchor 回读**新增 miss=0**；插入点核算：006 插入在补丁物理 397 行处，旧行号 ≤399 不位移、≥400 位移 +22，实测 0 位移旧行号最大 375、+22 旧行号最小 494 ⇒ 阈值自洽。
- 抽验 `sed -n '<n>p'`：`883p` → `+ : DADAO::br_nz_rb;`、`609p` → `+ CurDAG->getMachineNode(DADAO::add_o_bbd, ...)`；另抽 4 对旧行号均不含 anchor、新行号均含：`861→883 br_nz_rb`、`587→609 add_o_bbd`、`860→882 br_z_rb`、`846→868 cmp_uo_dbb`、`804→826 fence`、`744→766 call_iiii`。
- 独立注入（本人执行，非采信自审）：把 tsv 中 `…DADAOISelDAGToDAG.cpp.patch:883:br_nz_rb` 改回 `861` → `--check` **FAIL rc=1**（明细 1 项，diff 指向该行）；`cp` 备份回 + `md5sum -c` 两文件 OK → `--check` **回 PASS rc=0**；注入前后 `git status --porcelain -uall` 均为空，快照逐行对账一致。
- 越界核验：`git diff --name-only <基线>..HEAD` = 2 生成物 + 本任务书；`components/`、`contracts/`、`gen_isa_coverage.py`、`Makefile` 零改动；未 commit、未 push。

**阻断 finding**：

- **F5 证据脚本基线口径违规，交付态不可复现**：重跑运行期证据目录内的 `run.sh` → **rc=1，4 项 FAIL**：阶段 2「变更文件集合（期望 3 项，实际=空）」「生成物不全在变更集」、阶段 3 `AssertionError: TSV 无变化（空注入/未生成）`、阶段 4 `AssertionError: 不足 2 条行号变化的可抽验记录: []`。根因：变更集用**裸 `git status`**、基线用 **`git show HEAD:`**，违反 AGENTS §4「变更集 = 未提交 ∪ `$BASE..HEAD`（禁裸 git status）」与「基线取分叉点或固定 commit、禁取当前 HEAD」；WIP 提交后 `HEAD` == 工作树 ⇒ 恒无差异，阶段 2–4 在交付态**永远 FAIL**（不是假绿，但证据链已断）。修法：`$BASE` 固定取本任务基线 commit，变更集改 `git diff --name-only $BASE..HEAD` ∪ 未提交，`base.{tsv,md}` 改 `git show $BASE:<file>`；按本次全量比对结果（34 行、位移集合、抽验命中）修后应全绿。脚本其余面合格：注入 A（accept→reject）与注入 B（883→861）均实测 FAIL、还原 md5 对账回绿、`runN` 与 `runN-inj` 目录隔离、无恒真断言。
- 非阻断：任务书约束段写死了临时目录绝对路径（architect 建册时即存在，非本次改动），建议措辞改「运行期临时目录」。

**判决**：**Needs Revision**——仅 F5（证据脚本基线口径，属「门控/退出码」类阻断）；4 项验收命令与全部产物正确性核验在本人重跑下均通过，返工范围限于 `run.sh` 基线口径，不涉及生成物。

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 未验收）。
- 对账：`git status -uall --short` = 3 项（2 生成物 + 本任务书），与完成区「修改文件」逐项一致；无越界、无额外文件。
- diff 性质：md/tsv 各 34 行/文件变更，机械化核验**全部**为 `isel-cpp:DADAOISelDAGToDAG.cpp.patch:<行号>` 的 **+22 位移**；非证据列（id/mnemonic/format/scope/td_def/L1_*/L2_isel/backend_post_isel）逐列与 HEAD 全同；记录数 263、id 顺序、accept 263/reject 0、yes 202/no 61 全同。
- 抽验：`sed -n '883p'` = `DADAO::br_nz_rb`、`sed -n '609p'` = `DADAO::add_o_bbd`，旧行号 861/587 为无关内容，坐实位移。
- 门控：`--check` rc=0、`make check-isa-coverage` rc=0、`check-tasks` rc=0（报告型：本任务「待验收」为预期）、`check-knowledge-refs` rc=0、`check-dirs` rc=0。
- 提交：`dc0979045`（本分支，未 push）。

#### 第 2 轮 engineer 自审（F5 返工）

返工范围仅 `run.sh`（生成物、实现、补丁零改动）。逐点核对：

- 基线：`BASE=a7b1c6f7b` 固定常量（派单 commit），三道守卫——`cat-file -e $BASE^{commit}`、`merge-base --is-ancestor $BASE HEAD`、`git log -1 --format=%s $BASE | grep -q m23-llvm-007`；任一不过 rc=2，**无** `HEAD~1`/`HEAD` 回退路径。
- 变更集：`git diff --name-only "$BASE"..HEAD`（落 `committed.txt`）与 `git status -uall --porcelain` 的未提交部分（落 `uncommitted.txt`）显式 `sort -u` 并集，两段均打印；新增「`$BASE..HEAD` 非空」断言。
- 快照：`git show "$BASE:$TSV"` / `"$BASE:$MD"`，失败显式计入 FAIL；语义扫描/抽验均以 `$BASE` 快照为左值。
- 可失败性实测（脚本副本，非交付脚本）：把 BASE 换成本任务前的 `a315e801a` ⇒ rc=2「不是本任务派单 commit」；换成 `HEAD` ⇒ 5 项 FAIL（变更集仅任务书、`HEAD..HEAD` 为空、生成物缺失、语义/抽验 rc=1）——正是 F5 形态，证明该断言可达 FAIL、非恒真。
- 绿跑：6 阶段 / 17 断言全 PASS，失败 0；注入 A（accept→reject）rc=1、注入 B（883→861）rc=1，`cp`+md5 还原后两文件 md5 与基线一致、`--check` rc=0。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F5 证据脚本基线口径（裸 `git status` + `git show HEAD:`，WIP 提交后恒 FAIL） | ✅已修 | 固定 `BASE=a7b1c6f7b` + 三守卫；变更集改并集；快照改 `git show $BASE:` | 绿跑 rc=0（17/17）；错 BASE rc=2；`BASE=HEAD` 副本 5 FAIL |
| 非阻断：任务书约束段写死临时目录绝对路径 | ✅已修 | 改「运行期临时目录」措辞 | 本文件 §约束 |

**判决**：F5 已修并复验（含可失败性反证），无非阻断遗留 ⇒ 状态保持「待验收」。

#### 第 2 轮 reviewer 验收（F5 返工复核）

**静态核**（读运行期证据目录内 `run.sh` 全 188 行）：`BASE=a7b1c6f7b` 为固定常量 + 三道守卫（`cat-file -e $BASE^{commit}` / `merge-base --is-ancestor $BASE HEAD` / 题名含 `m23-llvm-007`），任一不过 rc=2；变更集 = `git diff --name-only "$BASE"..HEAD`（`committed.txt`）∪ `git status -uall --porcelain` 未提交段（`uncommitted.txt`），`sort -u` 并集；`base.{tsv,md}` = `git show "$BASE":<file>`；**无** `git show HEAD:`、无 `HEAD~1` 回退；`git status` 只作未提交段，不单独判变更集。断言 15→17（新增「`$BASE..HEAD` 非空」「BASE 快照非空」），无弱化、无恒真。

**重跑记录**（本人实跑，仓根相对路径）：

- 绿跑 `bash …/run.sh` → **rc=0，17 PASS / 0 FAIL，`ALL CHECKS PASSED`**；阶段 2 现场打印：未提交 = 本任务书 1 项、`a7b1c6f7b..HEAD` = 3 项（2 生成物 + 本任务书），并集去重后仍 **3 项**，与 `want.txt` 逐项相等；阶段 3 `changed_tsv_rows=34 changed_md_rows=34 shifts=[… ('isel-cpp', 0), ('isel-cpp', 22) …]`；阶段 4 抽验 `587→609 add_o_bbd`、`861→883 br_nz_rb` 均命中。
- 脚本内注入自检（同一跑）：注入 A（accept→reject）**rc=1** 且输出含 FAIL；注入 B（883→861）**rc=1**；两次 `cp` 还原后 md5 对账一致、`--check` **rc=0**；`run8` 与 `run8-inj` 目录隔离。
- 我自己的独立注入（非采信脚本）：tsv `883→861` → `--check` **rc=1**（FAIL 1 项）；`cp` 备份回 + `md5sum -c` 两文件 OK → `--check` **rc=0**；生成物 md5 与第 1 轮注入前一致（md `e7b2ef34…`、tsv `4549aa20…`），`git status -uall` 仅本任务书。
- **反证（我用脚本副本，未动交付脚本）**：`BASE=HEAD` ⇒ **rc=1，5 项 FAIL**（变更集仅任务书、`HEAD..HEAD` 为空、生成物不全、语义扫描 rc=1 `TSV 无变化`、抽验 rc=1 `不足 2 条`）；`BASE=a315e801a` ⇒ **rc=2**「不是本任务派单 commit」。⇒ 断言可达 FAIL、非恒真。
- 门控：`gen_isa_coverage.py --check` **rc=0**（整行 `真源记录 263；第①层 accept 263/reject 0；第②层 yes 202/no 61；证据行复核 449；lit 口径抽查 263` + `PASS`）；`make check-isa-coverage` **rc=0**；`make check-tasks` **rc=0**（报告型 ①=本任务「待验收」，预期）；`make check-knowledge-refs` **rc=0**；`make check-dirs` **rc=0**。
- 越界：`git status -uall` = 仅本任务书；生成物、`components/`、`contracts/`、`gen_isa_coverage.py`、`Makefile` 与 HEAD 逐字节一致；HEAD 仍 `462e2cead`，未 commit、未 push。

**finding**：无阻断项；F5 已闭环，上轮非阻断（约束段临时目录措辞）已改。残留提示：`check-tasks` 报「完成区已填但状态待验收」为收尾 `/complete` 前的预期报告型输出，不阻断。

**判决**：**Accepted**——返工后证据脚本在我本人重跑下全绿且反证可达 FAIL，4 项验收命令与产物正确性全部通过，约束无违反。
