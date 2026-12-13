# m23-tdd-003: 更新 cfx 覆盖矩阵里的旧路径

**模块**：tdd
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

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
