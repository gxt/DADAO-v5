# m24-spec-018: 同步 DD-F003 的 -multiple-to-single 旧「尚未实现」状态

**模块**：spec
**项目里程碑**：M24
**依赖**：`m24-spec-017`（Toolchain-01 §8 改册）与 `m24-spec-014/015`（旧口径同步）发现的 DDLN 残留
**可并行分片**：否（单文档）
**预估**：15 min
**档位**：小改（≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-spec-017` reviewer 审查时发现 `docs/DDLN/F-编译工具/DD-F003-编译工具--汇编器与MC层.md` 第 140 行仍写 `-multiple-to-single`「本项目的这一选项尚未实现，属已知缺口」。实际 LLVM 补丁已实现该选项（默认关闭、启用时四条拒绝规则；`sdd/spec/Toolchain-02-工具链约定.md §4.2` 与 `sdd/contracts/contract-asm.md §8/§11` 为现行口径，`m24-spec-014` 已同步）。按用户 2026-12-20 规则「若发现新问题，立任务修复」，立此最小同步任务。

## 目标 / 范围

1. 修改 `docs/DDLN/F-编译工具/DD-F003-编译工具--汇编器与MC层.md` 第 7 节「当前状态」行（及同节如有明显旧口径残留）：改为现行事实——已实现 `llvm-mc -multiple-to-single` 选项、默认关闭、启用时展开为同助记符单寄存器指令并遵守四条拒绝规则（`rb0` 基址/偏移寄存器 `rd0`/偏移寄存器落在被访问寄存器区间内/`ldm.*` 基址落在写入目的寄存器区间内），指向 `sdd/spec/Toolchain-02-工具链约定.md §4.2` / `sdd/contracts/contract-asm.md §8`；不新增任务号/日期等装饰（DDLN 为对外讲义，保持原有风格；可保留「为什么需要」语义）。
2. 验证与证据：grep 该文档无旧「尚未实现/已知缺口」（针对该选项）；运行期证据目录 `run.sh` 默认+注入（回退旧句→文本断言/检查 FAIL→`cp`+md5 还原回绿；主树拒绝 rc=2、变更集口径）；门控 `check_knowledge_refs`/`check_manifests_guard`（如 docs 受管则核清单）/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check` L1 rc=0；完成区≤30行、无运行期/宿主路径；第 1 轮自审写任务书、`**状态**` 改 `待验收`；不 commit/push；仅改任务书 + 该 DD-F003 文档（若发现其它同文件残留须最小同步并披露）；不跑长跑/板测/构建/硬件；临时目录与日志命名按 `AGENTS.md §8`；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock`。

## 验收标准

1. DD-F003 该选项状态与 `Toolchain-02 §4.2`/`contract-asm §8/§11` 一致、无「尚未实现」旧口径、无装饰违规；文档风格/其他节未破坏。
2. 证据默认+注入（FAIL→还原回绿）、门控/L1 合规、变更集仅允许文件、完成区/自审合规。

## 约束

- 允许改：本任务书、`docs/DDLN/F-编译工具/DD-F003-编译工具--汇编器与MC层.md`、运行期证据/日志（不入库）。
- 不 commit/push/merge；不改 spec/contracts/代码/补丁/版本/清单（除非该 docs 目录受管且确需同步清单，须如实说明）；不跑长跑/板测/硬件；临时目录按 `AGENTS.md §8`；日志命名规则。

## 完成区

**测试结果**：通过 12/12；失败原因：无（注入阶段的文本断言按预期 FAIL 后还原回绿）。
**修改文件**：`docs/DDLN/F-编译工具/DD-F003-编译工具--汇编器与MC层.md`（§7「当前状态」行）、本任务书。
**验收结果**：运行期证据目录内的 `run.sh` 默认段 rc=0：`wording-pointer-structure` rc=0（§7 含「已实现、默认关闭」、同助记符展开、四条拒绝规则与 `sdd/spec/Toolchain-02-工具链约定.md` §4.2 / `sdd/contracts/contract-asm.md` §8 指针，全文无「尚未实现/已知缺口」、无任务号/日期装饰）；`check_knowledge_refs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check` L1 均 rc=0；变更集仅本任务书与 DD-F003 两文件，`sdd/`、`toolchain/`、`*.patch`、`*.manifests.toml` 零改动（docs 不在 `dir_guard_roots`，无需清单同步）。注入段（独立 phase 目录与日志 tag）：将 §7 旧句回退 ⇒ `wording-pointer-structure` rc=1（`VIOLATION[old-status-doc]` 等 10 项）⇒ `cp`+md5 还原（前后 md5 一致）回绿 rc=0。
**新发现/坑**：
- 注入「回退到 HEAD 旧句」时 `git diff --name-only` 为空（注入结果恰等于分支基线内容），不能用作「注入非空」判据；应改为与 `cp` 备份做 `cmp` 比对。
- 任务分支基于立册 commit，主会话派单后会再推进一只改台账的 master commit ⇒ 任务树跑 `make check` 的 `check-milestones-fresh` 会红（台账「待开始」+ 有 worktree）；`git merge --ff-only master` 即可（保留未提交改动），不得用 `git checkout`/`stash`。
**遗留问题**：无。任务树已快进到派单 commit `ada564780e890569e0e4a29ceb541ab5b75f1aac`（与 master 对齐，未产生新 commit）。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行复查 DD-F003 §7 改动：只替换「当前状态」一行，其余节/背景知识/key points 未动；语义与 `Toolchain-02 §4.2`、`contract-asm §8` 一致；无任务号/日期/辩解型注释，保持 DDLN 对外讲义风格；全文件无其他同口径残留。
- 复查证据脚本：每条断言有可达 FAIL（注入段实测 10 条 VIOLATION）；主工作树拒绝 rc=2；变更集 `BASE..HEAD` ∪ 未提交；日志 basename 合规；还原用 `cp`+md5。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 任务分支基于立册 commit，`make check` 的 `check-milestones-fresh` 报 R1（台账「待开始」+ 有 worktree） | ✅已修 | `git merge --ff-only master` 快进到派单 commit（保留未提交改动） | 重跑 `make check` rc=0 |
| 注入段「注入非空」用 `git diff --name-only`，回退到 HEAD 旧句时恒为空（假 FAIL） | ✅已修 | 改为 `cmp -s` 备份 vs 当前文件判非空 | 注入段 `inject-old-status-injected` PASS |
| 注入段期望 marker 写 `old-status`，实际报 `VIOLATION[old-status-doc]`（grep 未命中） | ✅已修 | marker 改为 `old-status-doc` | 注入段 `inject-old-status-wording` PASS |
| 首跑变更集缺任务书（完成区尚未写入） | ✅已修 | 写入完成区后重跑 | 最终 `change-set` PASS（count:2 required:2） |

### 第 1 轮 architect 提交 / 文件集审核

- **档位**：`WIP:`（reviewer 尚未验收，状态 `待验收`）。
- **提交号**：`5f716ef1cbe74096261804c4167d9ac865ed2aac`（engineer 文件，2 文件）。
- **文件集对账**：显式 staging 2 文件（本任务书 + DD-F003 文档）与完成区「修改文件」逐项一致；无未暂存/未跟踪残留；无越界（`sdd/`、`toolchain/`、`*.patch`、`*.manifests.toml`、代码、版本号均零改动；`.tao/.manifests.toml` 为受管根清单但本次仅内容编辑既存文件，`check-manifests-guard` PASS）。
- **语义核验**：DD-F003 §7 改动与 `Toolchain-02 §4.2`（L64–65）四条拒绝规则、`contract-asm §8`（L214–216「已实现、默认关闭」）逐条一致；全文件旧「尚未实现/已知缺口/未实现」0 命中；无任务号/日期装饰；仅改「当前状态」一行，其余节未动。
- **格式核验**：完成区 10 行（≤30）；无运行期/宿主路径；`check_task_number_refs --check` rc=0、`check_knowledge_refs` PASS、`check-manifests-guard` PASS。
- **分支基线**：master 仍为 `ada564780e890569e0e4a29ceb541ab5b75f1aac`，分支 `5f716ef1c` 干净叠加其上（`merge-base --is-ancestor master HEAD` 成立）；合并前主会话按需 rebase。
- **finding**：无阻断项，无需修正。

### 第 1 轮 reviewer 验收

**结论**：Accepted（fast check 全量重跑 + 独立反例注入全过；未跑长跑/板测）。

**审阅对象**：本任务书（完成区/审阅记录）、DD-F003 全文与 §7 改动行、`sdd/spec/Toolchain-02-工具链约定.md` §4.2、`sdd/contracts/contract-asm.md` §8/§11、`sdd/flow/check_*.py`、运行期证据目录内的 `run.sh`（脚本逐条审：变更集取未提交 ∪ `$BASE..HEAD`、主树拒绝、注入段独立 phase 目录与日志 tag、还原 `cp`+md5，每条断言有可达 FAIL）。

**变更集核对**（`$BASE` = master `ada564780e890569e0e4a29ceb541ab5b75f1aac`）
- `git diff --name-only $BASE..HEAD` = 2 文件（任务书 + DD-F003）；`git status --porcelain -uall` 空 ⇒ 未提交 ∪ `$BASE..HEAD` 与完成区「修改文件」逐项一致，无越界。
- 提交号逐个核验：`git cat-file -t 5f716ef1cbe74096261804c4167d9ac865ed2aac` = commit（2 文件）；`git cat-file -t 54243e08be09235e300cd4b0cca5d513dc140c81` = commit（仅任务书审阅记录）；`git rev-parse HEAD` = `54243e08be09235e300cd4b0cca5d513dc140c81`，`git rev-parse master` = `ada564780e890569e0e4a29ceb541ab5b75f1aac`，`git merge-base HEAD master` = `ada564780…`（master 为祖先）。
- 无 spec/contracts/代码/补丁/版本/清单改动：`sdd/`、`toolchain/`、`*.patch`、`*.manifests.toml` 零改动；`dir_guard_roots` 不含 `docs`，docs 无 `.manifests.toml`，无需清单同步。

**语义与格式核验**
- 四条拒绝规则逐条对上真源：Toolchain-02 §4.2（L64–65）与 contract-asm §8（L214–216）同为「`rb0` 作基址 / 偏移寄存器 `rd0` / 偏移寄存器落在被访问寄存器区间内 / `ldm.*` 基址落在被写入的目的寄存器区间内」；「已实现、默认关闭」「展开为同助记符的单寄存器指令序列」与 §4.2、§8、§11（L250）一致；指针 `§4.2`、`§8` 可定位。
- 全文 `grep -nE "尚未实现|已知缺口|未实现"` rc=1（0 命中）；广义扫描仅余 L135「不支持多寄存器指令的实现」（讲目标实现、非本选项状态）；`multiple-to-single` 仅存要点行与 §7 标题/正文。
- 改动仅 1 行（1 insertion / 1 deletion），其余节/要点未动；改动行无任务号/日期装饰；完成区 9 行（≤30）、无运行期/宿主路径。

**重跑记录（仓库根执行运行期证据目录内的 `run.sh`）**
- 用 `bash` 直跑 default+inject：rc=0，12/12 PASS（change-set count:2、out-of-scope empty、wording-pointer-structure 0、check_knowledge_refs 0、check_manifests_guard 0、check_task_number_refs 0、check_milestone_residue 0、make_check_L1 0、inject-old-status-injected changed、inject-old-status-wording nonzero、restore-md5 `5903643295c9b09887912e7a28291663`、restore-green 0）；日志 tag `gates-default`/`inject-old-status`/`make-check` 三段独立。
- 独立复跑：`check_knowledge_refs` rc=0、`check_manifests_guard` rc=0、`check_task_number_refs --check` rc=0、`check_milestone_residue --check` rc=0、`make check` L1 rc=0。
- 主树拒绝：在主工作树跑同一脚本 ⇒ `run.sh: refusing to run in the main worktree`，rc=2。

**独立反例注入（reviewer 自选点位，非 engineer 点位）**
- `cp -p` 备份 + md5 `5903643295c9b09887912e7a28291663`；把 §7「`ldm.*` 基址落在被写入的目的寄存器区间内」改 1 词为「被读取的目的寄存器区间内」（md5 变 `75c1ed596c96572d040abe909f296c43`）。
- 重跑同一 `run.sh` ⇒ rc=1，`FAIL check=wording-pointer-structure expected=0 actual=1`，日志 `VIOLATION[sec7-rule-ldm-base]: §7 missing rule wording: `ldm.*` 基址落在被写入的目的寄存器区间内`（脚本自带注入段因锚点不再匹配另报 3 项 FAIL，属连带，不替代本点位）。
- `cp -p` 还原，md5 复核 `5903643295c9b09887912e7a28291663` 相等、`git status --porcelain -uall` 空；重跑同一 `run.sh` ⇒ rc=0 回绿（12/12）。

**约束核验**：允许改 2 文件 ✅；不 commit/push/merge ✅（本轮仅追加本审阅记录）；不改 spec/contracts/代码/补丁/版本/清单 ✅；不跑长跑/板测/硬件 ✅；未用 `git add -A`/`checkout/restore/stash` ✅（还原用 `cp`+md5）；证据脚本审计通过（本轮注入实测 4 项 FAIL、engineer 注入段 10 项 VIOLATION，覆盖计数现场统计）。

**finding（非阻断，交 architect 收尾）**：`docs/DDLN/Z-发展历程/DD-Z003…` L57 仍把 `-multiple-to-single` 列在「汇编器遗留收口」旧清单，属另一文件的旧叙事，超出本任务书允许改动范围，未动。

**判决**：Accepted（fast check 全量重跑 + 输入绑定 + 独立注入全过；无阻断项）。

### 第 1 轮 交叉复核 / 提交前审核（architect）

**结论**：维持 Accepted，交叉复核无阻断项。

**关键核验**：
- 变更集：`git diff --name-only master...HEAD` = 2 文件（任务书 + DD-F003），未提交仅任务书审阅记录；`merge-base HEAD master` = `ada564780e890569e0e4a29ceb541ab5b75f1aac`（master 为祖先，干净叠加，无需 rebase）。
- 语义：DD-F003 §7 改动行（L140）四条拒绝规则与 `Toolchain-02 §4.2`、`contract-asm §8` 一致；全文 `grep -nE "尚未实现|已知缺口|未实现"` 0 命中。
- 门控快核：`check_task_number_refs --check` rc=0、`check-manifests-guard` PASS、`check_knowledge_refs` PASS（未重跑 `run.sh`/`make check` L1，以 reviewer 全量重跑记录为准）。

**finding 处置**：reviewer 非阻断 finding 属实——`docs/DDLN/Z-发展历程/DD-Z003-发展历程--用AI编程-v5.md` L57 将 `-multiple-to-single` 列入「汇编器遗留收口」旧清单，属**发展历程历史叙事**（记录当时的遗留状态，非现行口径声明），超出本任务书允许改动范围，维持不改、不另立任务。

**注记**：本任务 `**状态**` 与主台账终态由主会话在 `/complete` 收尾时一并置为 `已验证`；本次仅提交审阅记录，不 merge/push/replay/删 worktree/改主台账。
