# m23-testcases-004: cfx-coverage 快照定位与收口

**模块**：testcases
**项目里程碑**：M23
**依赖**：`m23-spec-004`（Vast 范围已对齐）
**可并行分片**：否（单快照 + 说明）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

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

- 只改 `tests/arch/cfx-coverage.{md,tsv}`（及必要的说明引用）；不 commit/push；临时目录 `/tmp/opencode/m23-testcases-004/`。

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
