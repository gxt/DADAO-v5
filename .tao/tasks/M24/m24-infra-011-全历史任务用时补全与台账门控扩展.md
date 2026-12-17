# m24-infra-011: 全历史任务用时补全与台账/归档/门控扩展

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `.tao/knowledge/`、`.tao/archive/` 与门控）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-17 要求：根据 `.work/evidence` 和其它日志目录，尽量补全**每个任务**的开始时间、结束时间和实际运行时间；进行中/已验证表格增加相关列，`.tao/archive/` 每个里程碑 `README.md` 也增加相关列；很多历史记录可通过 `git log` 时间戳预估，尽量不要空着；同步更新 `check-milestones-fresh` 的表格式校验。

已核查：`.work/evidence` / `.work/log` 覆盖不全或存在旧残留 mtime（如 `m24-chipyard-002` 目录含 12-13 旧文件，实际任务 12-16），不能单靠 mtime；应以 **git 历史（任务书创建/派单 commit、合入/完成时间）为主**，evidence/log 时间窗口仅作辅助（须过滤落在 `[任务书创建, 完成时间]` 外的脏 mtime）。

## 目标 / 范围

### 1. 列格式（用户授权更新表格式）

- **进行中**表（`milestones-m23.md` / `milestones-m24.md`）：
  `| 编号 | 派单时间 | 开始时间 | 预估时间 | 一句改动 |`（新增 `开始时间`；进行中尚无结束/实际用时，不填）。
- **已验证**表（`milestones-m23.md` / `milestones-m24.md`）：
  `| 编号 | 完成时间 | 开始时间 | 实际运行时间 | 一句改动 |`（`完成时间` 即结束时间；新增 `开始时间`、`实际运行时间`）。
- **归档 README**（M7–M22 有任务流水表）：
  `| 编号 | 状态 | 完成时间 | 开始时间 | 实际运行时间 | 一句改动 |`（保留原 完成时间/状态/一句改动 值不变；新增 开始时间、实际运行时间）。
- **归档 README（M1–M6）**无既有逐任务流水表（仅 changelog/台账快照）：新增「任务流水（时间回溯补录）」表，列同 M7+ 扩展列，覆盖该里程碑归档任务书（与 `check_archive` 流水 ID/状态约束一致），表前注明时间为 `git log` 回溯预估；保留原节内容不重写。
- 所有时间格式 `YYYY-MM-DD HH:MM`；`实际运行时间` 格式：`N min`（<60 min）、`H h M min`（或 `H h`，<24 h）、`D 天 H h`（可带 `M min`）；必须等于 `完成时间 − 开始时间`（分钟粒度）。

### 2. 时间回溯规则（全部行尽量不空）

- **开始时间**（优先级）：
  1. `.work/evidence/<task>` 目录 birth time / 最早有效文件 mtime、`.work/log/<task>*` 最早 mtime 中落在 `[创建, 完成]`（进行中则 `[创建, 现在]`）内的最早值；
  2. git log 中该任务的派单/立任务 commit 时间（subject 含任务号且含 `派`/`立`/`派单`，不含 `合入`；batch commit 含多个号时同样匹配）；
  3. 最早 git 提交时间：`git log --follow --format=%cI -- <任务书路径>` 最老一条（任务书创建/原名迁移前）；
  4. 仍无 ⇒ 用可得的邻近时间并在任务书「新发现」披露（不得留空；实在无源标 `—` 须列清单）。
- **结束时间**：活台账/归档 M7–M22 已有 `完成时间` 原值保留；M1–M6 用 git log 中该任务相关最终提交时间预估（优先 subject 含任务号且含 `合入`/`已验证`/`完成` 的最后一条；否则任务书最后一次相关提交，排除归档搬迁提交），表注说明预估。
- **实际运行时间**：`完成时间 − 开始时间` 现场计算（不得手写不一致）；若预估导致 start > end，回退/校正并逐条记录，不得静默负数。
- 数据生成过程落运行期证据目录（可保留生成脚本），不要手改 1400+ 行导致错位；生成后机械校验行数、ID 集合、状态、排序、列数、≥0 时长与算术一致。

### 3. 门控更新

- `tools/infra/check_milestones_fresh.py`：
  - 更新 `TODO_HEADER`（不变）、`WIP_HEADER`、`DONE_HEADER`、`CELL_NAMES`、宽度、行解析、A5 格式、A4 排序（仍按完成时间）、输出文案/docstring/usage；
  - 校验：WIP `开始时间` 格式 `YYYY-MM-DD HH:MM`；DONE `开始时间` 同格式、`实际运行时间` 格式合法且等于 `完成时间 − 开始时间`（分钟精度，≥0）；缺列/错格/时间格式/时长不符均可达 FAIL；
  - 更新 `--self-test` 全部 fixture（BASE_MS/R1_MS 等）与注入用例，新增可达 FAIL 注入（开始时间非法、时长格式非法、时长与完成−开始不等），`--self-test` rc=0；
  - 相关 `check_archive.py`：确保归档新增列后仍 PASS；如必要同步其自检 fixture/列校验（不破坏既有 13 类注入）。
- 同步 `sdd/process/Process-04-里程碑归档规范.md`（流水表列表述与模板样本列）与 `sdd/process/Process-07-门控分层规范.md`（`check-milestones-fresh` 门控描述中的列格式/新校验）；台账头部「表/列」说明同步。
- 门控还需注意：`milestones-m24.md` 中 `m24-testcases-012` 为进行中行（补开始时间）；`m24-infra-011` 自身进行中行也补开始时间；`milestones-m23.md` 的进行中行同样补。

### 4. 验收标准

1. 行覆盖：活台账（M23/M24 全部行）+ 归档 README M7–M22 全部流水行 + M1–M6 新表全部归档任务书均有 `开始时间`/`实际运行时间`（或对进行中行有开始时间）；逐表行数与 git/盘面任务书 ID 集合现场对账一致；不空列（确实无源清单披露）。
2. 格式/算术：所有新增列格式合规、`完成时间 − 开始时间 == 实际运行时间` 全场校验 0 不符；排序（A4 倒序）保持；`check-milestones-fresh` 两本活台账 PASS；`make check-archive` PASS；`check_milestones_fresh.py --self-test` PASS（含新增注入）；`check_archive.py --self-test` PASS。
3. 证据脚本落运行期证据目录 `run.sh`：默认段含 gate self-test / 活台账校验 / archive 校验 / 全量列格式与算术核对 / 生成幂等或核对 / 注入反例（改一处时长或列头 ⇒ 门控红）/ `cp`+md5 还原 / 主工作树拒绝 rc=2 / 变更集 = 未提交 ∪ `$BASE..HEAD`。
4. 相关 L1 门控 `make check` rc=0（含 `check-milestones-fresh`、`check-archive`、`check-knowledge-refs`、`check-manifests-guard`、`check-dirs`、`check_task_number_refs.py --check`）；若存在并行任务基线红逐行归因。
5. 完成区 ≤30 行、无运行期/宿主绝对路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 允许改：`tools/infra/check_milestones_fresh.py`、`tools/infra/check_archive.py`（如必要）、`.tao/knowledge/milestones-m23.md`、`milestones-m24.md`、`.tao/archive/M*/README.md`、`sdd/process/Process-04`/`Process-07` 相关列格式描述 + 本任务书；不改任务书/测试数据/代码其它文件；不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 不改归档任务书本体；不改任务编号/状态/完成时间原值（M1–M6 新表除外）。
- 生成数据必须从 git log/evidence/log 现场可得，禁止凭记忆/手写编造；确实无源的少量条目在任务书披露。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
