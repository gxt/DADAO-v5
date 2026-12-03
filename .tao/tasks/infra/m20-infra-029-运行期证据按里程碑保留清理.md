# m20-infra-029: 运行期证据按里程碑保留清理

**模块**：infra
**项目里程碑**：M20
**依赖**：无（复用 `archive_evidence.py` 的里程碑归属逻辑与 `clean_stale_tmp.py` 的在跑豁免逻辑，只读参考，非执行依赖）
**可并行分片**：否（单工具 + Makefile + 文档，同改 `tools/infra/` 与 `Makefile`）
**预估**：2 h（参照 `archive_evidence.py` / `clean_stale_tmp.py` 同类工具派单→合入实测）
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

ISS-464 时（`m14-qemu-004` 因 `.work/evidence` 24 G 打满盘）定的政策是「按里程碑**归档（move）**，不删」——`archive_evidence.py` 把旧里程碑证据移到 `.work/evidence-archive/`。用户 2026-12-03 新裁定收窄为：

> `.work/evidence` **只保留当前在跑里程碑（M19 / M20）的内容**；其余无需归档，可到期清理。

即旧里程碑证据（M18 及更早）**直接删**、不必再搬入归档副本。这是对 `archive_evidence.py`（只 move）的**补充删除路径**，不改其既有语义。

## 范围（逐条）

### 1. 新增 `tools/infra/clean_evidence.py`

- 只扫 `.work/evidence/` 的**直接子目录**（每个子目录 = 一个任务 id 的证据目录），不递归、不碰 `.work/evidence-archive/`。
- **里程碑归属**：复用 `archive_evidence.py` 的 `build_index()` / `milestone_of_task_book()` / `_id_candidates()`（读任务书 `**项目里程碑**` 字段，任务号前缀匹配），不另起一套；无任务书（unmapped）→ **fail-closed 保留并报告**（与 `archive_evidence.py` 一致）。
- **保留集合**：默认 `{M19, M20}`；`--keep-milestones M19,M20`（逗号分隔，逐项须 `M\d+`）。清理边界 = 保留集合的**最小里程碑号**，即**只清理 `< min(保留集合)` 的里程碑**（默认 → 只清 M18 及更早）。
- **到期**：只删 mtime 早于 `--max-age-days`（默认 7）的目录；`--max-age-days 0` = 不设时龄（所有旧里程碑目录均可删）。
- **在跑豁免（无条件保留）**：目录名（或其 `任务号-后缀` 前缀）命中 `git worktree list --porcelain` 的活跃分支名，或命中台账 `milestones-m*.md`「进行中」名单里的任务号（复用 `clean_stale_tmp.py` 的 `active_branches()` 思路 + 解析台账进行中段）。
- **输出**：将删 / 跳过清单（跳过附原因：保留集合内 / 时龄未到 / 在跑 / unmapped）与各自体积（`du` 现场派生，不写死）。
- **参数**：`--dry-run`（默认）、`--apply`、`--max-age-days`、`--keep-milestones`、`--evidence-root` / `--tasks-root` / `--ledger-root`（供临时树自测）、`--self-test`。
- **退出码**：0 = 无候选或已清理；1 = 有候选但未 `--apply`（便于人判断，对齐 `clean_stale_tmp.py`）；2 = setup 错误（缺 evidence 根 / `--keep-milestones` 格式错）。

### 2. Makefile + 文档

- `Makefile` 加 `clean-evidence` 目标：默认 dry-run（只报告），`APPLY=1` 才真删；**不入** L1（`_locked-check`）/ L2（`check-modules`）/ L3（`check-full`）。
- `check-disk` 提示引用：`check_disk.py` 的 FAIL 提示行（`clean before scheduling jobs`）追加 `make clean-evidence` 指针；**退出码语义不变**。
- `docs/Process-08` §1.8（任务收尾清理）补一行保留政策：「`.work/evidence` 只保留当前在跑的里程碑（M19/M20）内容；更早的（M18 及以前）到期后由 `make clean-evidence` 清理，无需归档」。

### 3. 自测 / 注入（`--self-test`，临时树）

- 造旧（M18、mtime 旧）、新（M20，保留集合内）、在跑（活跃 worktree 名 / 台账进行中）三类目录 + 一个 unmapped 目录。
- 断言：`--dry-run` 分类正确（旧 → 候选删除；新 → 保留集合内跳过；在跑 → 豁免；unmapped → 保留报告）；`--apply` 真删只删旧、在跑目录保留；`--max-age-days 0` 边界（时龄未到的旧目录在默认 7 天下跳过、`0` 下可删）。每条断言可达 FAIL。

## 验收

1. `make clean-evidence`（默认 dry-run）真实输出：列出将删 / 跳过清单与体积、rc 正确；`make clean-evidence APPLY=1` 在临时树/注入下真删只删旧（贴真实 rc）。
2. `python3 tools/infra/clean_evidence.py --self-test` rc=0（注入 → FAIL → 还原 → 回绿真实输出）。
3. `make check-temp-dirs check-dirs check-knowledge-refs` rc=0；新增工具不改这些门控语义，`check-knowledge-refs` 不因新文件新增 `.work/**` 引用而红。
4. `make clean-evidence` 目标**不在** `_locked-check` / `check-modules` / `check-full` 依赖链里（grep 核对）。
5. 不改 `archive_evidence.py`、`clean_stale_tmp.py`、`check_disk.py` 的既有语义（`check_disk.py` 仅提示文本追加）。

## 约束

- 独立 worktree（分支 `m20-infra-029`）；只动任务列出的文件（新增 `tools/infra/clean_evidence.py`、改 `Makefile`、`docs/Process-08`、`tools/infra/check_disk.py` 提示行）；**不提交 git**（由 architect 收尾显式 staging 提交）。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行、无运行期具体路径。
- 号段 `ISS-m20-710`–`719`。
- 工具默认 dry-run、不误删（fail-closed：unmapped 保留、在跑豁免、边界只删更早里程碑）。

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
