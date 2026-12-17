# m23-tdd-005: 按当前树刷新 `tdd/arch/cfx-coverage` 覆盖矩阵语义

**模块**：tdd
**项目里程碑**：M23
**依赖**：无（只改 `tdd/arch/cfx-coverage.{md,tsv}`；用户 2026-12-17 裁定选②：另立任务按当前树刷新）
**可并行分片**：否
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**依据**：`m23-tdd-003` 完成区「新发现/坑」+ `discussing.md` 待裁项（用户裁定选②）

## 背景

`tdd/arch/cfx-coverage.md` / `.tsv` 是 `m22-integ-001` 的 12 个「cfx×平台」× 6 列 = 72 格覆盖矩阵，自称历史快照基线 `ebee64362`。`m23-tdd-003` 只把旧路径/行号改成当前树可解析，状态与备注未动。现场已知过时项：

- 11 个 Vast `board=missing` 格：`WumingVastFPGAConfig`、`board_cfx_run.py` 等已在基线后落地；
- 2 条 `absent` 证据失效：`absent:tdd/arch.yaml:arch-hmon`（M22 已加 `arch-hmon-001/002`）、`absent:tdd/unit/host/board_common.py:vast`（Vast profile 已落地）；
- 汇总 `implemented 57 / missing 13 / n-a 2` 随之需重算。

## 目标

1. 按矩阵自身口径（`文件:行号:锚点` / `absent:文件:锚点`、状态只允许 `implemented`/`missing`/`n-a`、6 列 `spec/rtl/qemu/gem5/tests-arch/board`）对**当前树**逐格复核 72 格：
   - 每条 evidence 现场重算路径/行号并确认该行含锚点；`absent:` 重跑全文件 0 命中确认；
   - 状态按现场证据更新（如 Vast `board` 已落地 ⇒ `implemented`，备注同步；不得无证据改状态）；
   - `tests-arch` / `qemu` / `gem5` 列同样按现状复核，不只看 board。
2. md 与 tsv 72 行逐行一致（key/status/evidence/note）；表头汇总按现场重算；基线声明改为本次刷新所用 commit（或写「刷新至 <commit>」），保留历史演变说明。
3. 不改 `tdd/arch` 其它文件、不改被测代码/规范/契约；发现新的真实缺口（仍 missing）如实记录。

## 验收标准（逐条贴真实 rc/输出）

1. 一次性校验脚本（放运行期证据目录）逐条解析全部 evidence（`path:line:anchor` 与 `absent:path:anchor`），输出 `total / pass / fail / absent-ok`，**fail=0**；md/tsv 72 行 key/status/evidence/note 全等；汇总 `implemented/missing/n-a` 与现场统计相等。
2. 对每个状态变更格给「基线状态 → 现值 + 证据」摘要（逐条，不靠印象）。
3. `make check`、`check-comment-refs`、`check-knowledge-refs`、`check-task-number-refs` rc=0（环境红按基线行 diff 证明）。
4. 注入：把一条 evidence 锚点/行号改坏 ⇒ 校验 fail rc≠0；改回 `absent` 失效项 ⇒ 校验 fail；`cp`+md5 还原回绿。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tdd/arch/cfx-coverage.md`、`tdd/arch/cfx-coverage.tsv` 与本任务书；不改其它文件。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-tdd-005/`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
