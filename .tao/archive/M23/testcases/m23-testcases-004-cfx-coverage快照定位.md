# m23-testcases-004: cfx-coverage 快照定位与收口

**模块**：testcases
**项目里程碑**：M23
**依赖**：`m23-spec-004`（Vast 范围已对齐）
**可并行分片**：否（单快照 + 说明）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`tests/arch/cfx-coverage.{md,tsv}` 是 `m22-integ-001` 的**只读盘点快照**（文件头写「基线 master `ebee64362`（2026-12-09）；只读盘点」）。其 evidence 列仍含旧文本 `contract-see §3:56` 的 `cfx0/1/2/3/63`，与当前契约（`cfx0/2/3/63` + cfx33）不符。它不在自动门控中，但读者可能误把它当当前状态。

## 目标（先判定、再最小收口）

1. **定位**：全仓 grep 谁引用 `tests/arch/cfx-coverage.{md,tsv}`（README/知识/门控/任务书），判断它是「历史快照」还是「当前盘点」。
2. 按判定二选一：
   - **A（优先，若确为历史快照）**：在两文件头部加一行「**历史快照，基线 `ebee64362`；不代表当前状态；当前以 `tests/data/cfx/cfx-register-matrix.tsv` / `contract-see §3` 为准**」，并固定基线 hash；不重写 evidence（不改写历史）。
   - **B（若确有文档把它当当前状态）**：按 `m22-integ-001` 的同一方法对当前 master 重生成 md/tsv（6 列 × 12 cfx，现场派生行数与证据），并把 `contract-see §3` 当前范围纳入；重生成须给可达 FAIL 注入。
3. 不改 spec/契约/矩阵数据；不新增 L1 门控。

## 验收标准

1. 给出引用清单（文件:行）与判定依据；按 A/B 落地。
2. 若 A：两文件头部有历史快照声明 + 基线 hash；`grep` 确认无门控/文档把它当当前状态；`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
3. 若 B：md/tsv 行数现场派生一致、每条 evidence 引用命中、注入错行号 ⇒ 红并还原；旧 `cfx0/1/2/3/63` 串 0 处。
4. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tests/arch/cfx-coverage.{md,tsv}`（及必要的说明引用）；不 commit/push；临时目录为任务专属临时目录。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` rc=0（PASS=10/10）：md/tsv 快照声明、基线 commit 存在且为 HEAD 祖先、无门控/文档当前引用、TSV 头/72 行=12×6/状态合法、证据行相对创建 commit `aca873869` 仅 +1 行（0 删除）；`run.sh --inject` rc=0（删声明⇒`md-snapshot-decl` FAIL；改 evidence 行号⇒`evidence-untouched` FAIL；`cp`+md5 还原后 10/10 回绿）。`make check-tasks/check-knowledge-refs/check-dirs/check-tests-index/check-no-residue` 均 rc=0。
**修改文件**：`tests/arch/cfx-coverage.md`、`tests/arch/cfx-coverage.tsv`；本任务书（状态/完成区/自审）。
**验收结果**：引用清单（`git grep cfx-coverage`）仅 `.tao/tasks/**`（历史任务）、`.tao/knowledge/milestones-m23.md` 及 `cfx-coverage.md` 自指 `cfx-coverage.tsv`；`Makefile`/`docs/`/`tools/`/`tests/arch/README.md` 0 命中 ⇒ 判定为**历史快照**，选 A。两文件头部已加历史快照声明 + 基线 `ebee64362`；evidence 未改写（与创建 commit 逐行比对仅新增声明行）。§3 旧串按快照语义保留，当前以矩阵/契约为准。
**新发现/坑**：① 文件头原「基线 ebee64362；只读盘点」不足以阻止误读，需显式「不代表当前状态」；② `check-cfx-coverage` 目标在现 `Makefile` 已不存在（仅见于历史任务完成区），当前无自动门控引用本快照；③ TSV 首行改 `#` 注释后 header 移至第 2 行，旧运行期解析器（不跳 `#`）会失配，但仓库内无消费者，按注释行惯例处理。
**遗留问题**：无（A 方案无需对当前 master 重生成；如需「当前盘点」应另立任务，不在快照上改写）。

## 审阅记录

#### 第 1 轮 engineer 自审

- 逐行审查改动：md/tsv 各仅头部新增 1 行，未改 evidence/spec/契约/矩阵；文件头 ROOT/MAIN 守卫自检。
- 判定依据：`git grep` 全仓引用仅任务书/知识台账/自指；`Makefile`、`docs/`、`tools/`、`tests/arch/README.md` 无引用 ⇒ 历史快照，选 A。
- 证据脚本 10 项断言均可达 FAIL；`--inject` 两路（删声明、改 evidence 行号）实测红→`cp`+md5 还原→绿。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| md 原头仅「基线+只读盘点」，易被当当前状态 | ✅已修 | 加「历史快照…不代表当前状态」行 | `run.sh` md-snapshot-decl PASS |
| tsv 无历史声明 | ✅已修 | 首行加 `#` 快照注释（header 移至第 2 行） | `run.sh` tsv-snapshot-decl PASS；`check-tests-index` rc=0 |
| evidence 可能被顺手改写 | ✅已防 | 不改 evidence；脚本比对创建 commit 仅 +1/0 | `run.sh` evidence-untouched PASS；`--inject` 改写即 FAIL |
| 是否有门控/文档把快照当当前状态 | ✅已核 | 全仓 `git grep` + `Makefile` 直查 | no-current-state-ref / makefile-no-ref PASS |

#### 第 1 轮 reviewer 验收

- **重跑（运行期证据目录内 `run.sh`）**：默认段 `rc=0`、`RESULT: PASS (10 checks)`，10 条断言逐条 PASS；`--inject` 段 `rc=0`：删 md 声明 ⇒ `FAIL md-snapshot-decl actual=0 rc=1`（并连带 `evidence-untouched md=none`），改 tsv evidence 行号 ⇒ `FAIL evidence-untouched tsv=2/1`，`cp`+md5 还原后复跑全绿 `RESULT: PASS (inject->red->restore->green)`；注入/默认分写 `logs/inj`、`logs/main` 两目录。在主工作树执行 ⇒ `run.sh: refusing to run in the main worktree` `rc=2`（仓库根判据守卫生效）。
- **独立注入（reviewer 自做，非采信）**：`cp` 备份 + 记 md5 后改 tsv 首行声明 ⇒ 重跑 `FAIL tsv-snapshot-decl actual=# 历史快照（注入测试） rc=1`、`RESULT: FAIL (1 failed / 10 checks)` `rc=1`；`cp` 还原 ⇒ md5 与注入前逐行 `MD5-MATCH`，`git status --porcelain -uall` 干净，重跑 10/10 `rc=0`。
- **判定 A 独立复现**：`git grep -l cfx-coverage` 仅 8 个历史任务书 + `.tao/knowledge/milestones-m23.md`（仅台账任务名行）+ `cfx-coverage.md` 自指；`Makefile`/`docs`/`tools`/`tests/arch/README.md` 0 命中（grep rc=1），`Makefile` 无 `check-cfx-coverage` ⇒ 无门控/文档把快照当当前状态，选 A 成立。
- **改动核验**：`git diff --numstat aca873869 -- tests/arch/cfx-coverage.{md,tsv}` = `1/0` 与 `1/0`（创建 commit `aca873869 m22-integ-001 合入`，evidence/数据一字未改）；两文件头部各 1 行声明含基线 `ebee64362`，`git merge-base --is-ancestor ebee64362 HEAD` rc=0；tsv header 在第 2 行、7 列制表符行，72 行 = 12×6 现场派生（脚本内 live 计数，非写死）。
- **门控**：`make check-tasks / check-knowledge-refs / check-dirs / check-tests-index / check-no-residue` 均 `rc=0`；本记录写入后复跑 `check-knowledge-refs`、`check-tasks` 仍 `rc=0`。
- **文件集/提交**：工作树 `git status --porcelain -uall` 干净；`6152a7b1c`（3 files）+ `1a7e498ad`（任务书留痕）与完成区「修改文件」3 项逐项一致，无越界；`git ls-remote origin refs/heads/m23-testcases-004` 空 ⇒ 未 push；未改 spec/契约/矩阵、未新增 L1 门控。
- **finding（不阻断，文档级）**：① 任务书「约束」行含临时目录绝对路径（architect 建册原文，门控不判），建议收尾改措辞；② tsv header 移至第 2 行，仓库内确无消费者（`git grep cfx-coverage.tsv` 仅 md 自指），按注释行惯例已在完成区记录。
- **判决：Accepted** —— 验收命令块在 reviewer 重跑下全绿、注入红→还原回绿、判定 A 独立复现、硬约束（不改快照 evidence、不改 spec/契约/矩阵、不新增门控、临时目录限本任务目录）均守住。

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 最新判决未定，任务书状态 `待验收`）。
- 文件集对账：`git status -uall --short` 3 项（本任务书 + `tests/arch/cfx-coverage.md` + `.tsv`），与完成区「修改文件」逐项一致；无漏提/多提/越界。
- 抽核：`git diff --numstat` 两文件各 `1/0`（仅各 +1 行历史快照声明，evidence/数据未改）；基线 `ebee64362` 为 HEAD 祖先；引用清单仅历史任务书/台账/自指，`Makefile`/`docs`/`tools`/`tests/arch/README.md` 0 命中 ⇒ 判定 A 成立；`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-tests-index` 均 rc=0。
- 提交：`6152a7b1c`（`WIP: m23-testcases-004 cfx-coverage 标注历史快照`），3 files changed。

#### 验收后提交（architect）

- 交叉复核（只读）通过：numstat vs `aca873869` = `1/0`×2、基线 `ebee64362` 为 HEAD 祖先、引用清单仅历史任务书/台账/自指（`Makefile`/`docs`/`tools`/`tests/arch/README.md` grep rc=1）；F1 单处措辞已改（约束行删绝对路径 →「任务专属临时目录」）；判决 Accepted 合理，不改判。
- 提交：`13945fe55`（`m23-testcases-004: 第 1 轮验收记录（reviewer Accepted）`，含 reviewer 记录 + F1 措辞）。
