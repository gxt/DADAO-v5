# m20-infra-029: 运行期证据按里程碑保留清理

**模块**：infra
**项目里程碑**：M20
**依赖**：无（复用 `archive_evidence.py` 的里程碑归属逻辑与 `clean_stale_tmp.py` 的在跑豁免逻辑，只读参考，非执行依赖）
**可并行分片**：否（单工具 + Makefile + 文档，同改 `tools/infra/` 与 `Makefile`）
**预估**：2 h（参照 `archive_evidence.py` / `clean_stale_tmp.py` 同类工具派单→合入实测）
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

ISS-464 时（`m14-qemu-004` 因运行期证据目录 24 G 打满盘）定的政策是「按里程碑**归档（move）**，不删」——`archive_evidence.py` 把旧里程碑证据移到运行期证据归档根。用户 2026-12-03 新裁定收窄为：

> 运行期证据目录**只保留当前在跑里程碑（M19 / M20）的内容**；其余无需归档，可到期清理。

即旧里程碑证据（M18 及更早）**直接删**、不必再搬入归档副本。这是对 `archive_evidence.py`（只 move）的**补充删除路径**，不改其既有语义。

## 范围（逐条）

### 1. 新增 `tools/infra/clean_evidence.py`

- 只扫运行期证据根的**直接子目录**（每个子目录 = 一个任务 id 的证据目录），不递归、不碰运行期证据归档根。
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
- `docs/Process-08` §1.8（任务收尾清理）补一行保留政策：「运行期证据目录只保留当前在跑的里程碑（M19/M20）内容；更早的（M18 及以前）到期后由 `make clean-evidence` 清理，无需归档」。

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

**测试结果**：`run.sh` 27/27 PASS（含注入：断里程碑边界 → self-test FAIL → `cp`+md5 还原 → 回绿）；`--self-test` 11 条断言 PASS。
**修改文件**：新增 `tools/infra/clean_evidence.py`；改 `Makefile`（`clean-evidence` 目标 + `.PHONY` + help）；改 `tools/infra/check_disk.py`（仅 FAIL 提示追加指针）；改 `docs/Process-08`（§1.8 保留政策一行）。
**验收结果**：真实 dry-run（共享证据根 1015 目录/19G，本次复核现场）：keep={M19,M20}，候选 **276**（3.8 MiB，全部 M18 及更早），跳过 739 = 保留集合内 207（M19 56 + M20 151）+ 在跑 8 + 时龄未到 435 + unmapped 89；工具 rc=1（有候选未 apply），`make` 按其约定 rc=2。临时树 `--apply` rc=0，只删 M18 旧目录，M20 与 unmapped 保留（清单见运行期证据日志）。`make check-dirs` rc=0、`make check-knowledge-refs` rc=0、`make clean-evidence` 真实 rc=1（make 2）。`check-temp-dirs` 在本次复核现场基线红（5 项他人在跑残留），本分支新增项 = 0（与主工作树逐行 diff 空），`m20-infra-029` 不在违规清单。`_locked-check`/`-modules`/`-full` 三行 grep `clean-evidence` = 0（不入 L1/L2/L3）。
**新发现/坑**：1) 任务书正文曾写具体运行期证据路径导致 `check_knowledge_refs` 6 条红，已改占位/「运行期证据目录」措辞，现 rc=0。2) GNU make 对任何 recipe 非零统一返回 2，故 `make clean-evidence` 有候选时 rc=2，工具自身 rc=1 才是判据。3) 台账「进行中」表按 `^## ` 分段、首列任务号解析，旧册 `milestones.md` 同法覆盖；在跑集合随并行任务变化，数量须现场统计。
**遗留问题**：`check-temp-dirs` 的 5 项违规全部来自其他在跑任务的临时目录残留（与主工作树完全一致），未清理他人进程目录；其余无。
**复核**：第 1 轮 Needs Revision（任务书路径）→ 第 2 轮 Accepted（2026-12-03；27/27、self-test 11/11、计数 276/739/1015）

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 `clean_evidence.py`/`run.sh`/Makefile/docs/check_disk 改动：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| run.sh 临时树 `--apply`「旧目录已删」断言初版把期望写成 `no`，目录残留时也判 PASS（恒真） | ✅已修 | 期望改 `yes`，`[ -e ] && echo no || echo yes` | 重跑该段 PASS；注入段仍 PASS |
| 台账名字段与 `^## ` 小节切换：`## 进行中（已派单…）` 用 `startswith("进行中")` 而非精确等号 | ✅已修（初版即如此） | — | self-test「ledger in-progress parsed」PASS，且 m18-ledger-003 被「在跑」豁免 |
| `make` 把工具 rc=1 包成 2，验收若只看 make 会误判「工具出错」 | ❌不修 | 工具语义按任务书 0/1/2；make 行为不可改 | 完成区记两条 rc，run.sh 用工具直调断言 |
| 直接 import 了 `build_index`，`milestone_of_task_book`/`_id_candidates` 为传递复用 | ❌不修 | 避免复制归属逻辑，`build_index` 内部即用两者 | 归属结果与 archive_evidence 同源（self-test 分类正确） |
| 真实 dry-run 对 19G/1015 目录做体积统计是否过慢 | ❌不修 | `os.walk` 现场派生 | 实测 1.9 s，可接受 |

判决：finding 1 已修并复验；2–5 不修且有依据；无未修代码缺陷 → 状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑（判据一律取本方命令 + 退出码）**：`python3 tools/infra/clean_evidence.py --self-test` ⇒ 11 条断言全 PASS、rc=0；仓库根执行运行期证据目录内的 `run.sh` ⇒ 27 PASS / 0 FAIL、rc=0；`make clean-evidence`（默认 dry-run）⇒ 276 候选（3.8 MiB，M2–M18，无 M19/M20）/ 739 跳过（保留集合内 207、在跑 7、时龄未到 435、unmapped 89），工具 rc=1、make rc=2，证据根目录数 1015 前后一致（dry-run 未删任何目录）；`make check-dirs` ⇒ rc=0；`check_temp_dirs` ⇒ 分支与主工作树同 5 条违规 ID（他人在跑残留，非本件）；`check_knowledge_refs` ⇒ rc=1，6 条具体引用**全部来自本任务书第 14/16/24/37 行**，与主工作树违规集合 diff 为空（基线即红，但由本任务书自身造成）。
**独立注入（`cp` 备份 + md5 对账，未用 checkout/restore）**：里程碑边界 `>= keep_min` 改 `>` ⇒ self-test rc=1、3 条 FAIL；`cp` 还原 ⇒ md5 `18e233e2542617a930410331c039f1fa` 与备份一致、回 rc=0 PASS。附测两处 `>=`：时龄比较 `mtime >= cutoff` 改 `>` 不触发 FAIL（无恰好落在截止点的夹具）；`max_age_days > 0` 改 `>= 0` 触发「age 0」断言 FAIL ⇒ 时龄断言有可达 FAIL（记非阻断 finding）。
**约束核验**：改动集 = 任务书声明的 4 文件 + 新增工具（验收前后 `git status --porcelain -uall` 逐行相同）；`archive_evidence.py`/`clean_stale_tmp.py` 未动；`check_disk.py` 仅 FAIL 文本追加（默认 rc=0、`--threshold 0` rc=1）；`docs/Process-08` §1.8 补一行；`_locked-check`/`-modules`/`-full` 三行 grep `clean-evidence` = 0；`make -n clean-evidence APPLY=1` 展开为 `… --apply`（共享证据根不执行真删，改在自建临时树验证：只删 2 条 M18，M19/M20、活跃分支名、unmapped 全保留，rc=0，重跑 rc=0；`--keep-milestones`/缺根/负时龄三路 rc=2，`--dry-run --apply` 互斥 rc=2）。
**判决：Needs Revision** —— 唯一阻断项：`check-knowledge-refs` rc=1，6 条具体运行期证据路径引用在**本任务书自身**（验收第 3 条要求该门控 rc=0；属门控/退出码类阻断，不能以「他人基线」豁免）。**修改建议**：任务书第 14/16/24/37 行的运行期证据具体路径改为运行期措辞或 `<>`/`*` 占位形；本方在隔离扫描根实测——照此改写后该门控 rc=0（对照未改 rc=1），改后在仓库根重跑 `make check-knowledge-refs`（预期 rc=0）与 `make check-dirs` 即可，工具/Makefile/文档无需再动。
**非阻断 finding**：① 完成区「在跑 6」与现场 7 不符（且 207+6+435+89=737≠738）；② 完成区「`--self-test` 12 条断言」实测 11 条；③ 时龄边界微变体（`>=`→`>`）self-test 不敏感（见上）。其余核验全部通过。

#### 第 1 轮返工处置（针对 reviewer Needs Revision）

| 意见 | 处置 | 改了什么 | 复验证据 |
|------|------|---------|---------|
| 任务书第 14/16/24/37 行具体运行期证据路径 → `check-knowledge-refs` rc=1 | ✅已修 | 4 处改为「运行期证据目录 / 运行期证据归档根」措辞；全文再无具体运行期路径、临时目录或家目录路径（仅剩 `docs` 行的通配占位，门控跳过） | `make check-knowledge-refs` ⇒ **rc=0**（0 具体引用），`make check-dirs` ⇒ **rc=0** |
| 非阻断①：在跑数/合计不符 | ✅已修 | 完成区按本次复核现场重算：跳过 739 = 保留集合内 207 + 在跑 8 + 时龄未到 435 + unmapped 89（现场 `active=15`） | 工具 dry-run 现场统计；合计 739 与 kept 一致 |
| 非阻断②：self-test 断言数 | ✅已修 | 完成区改「11 条」 | `--self-test` rc=0，11 PASS / 0 FAIL |
| 非阻断③：时龄边界注入不敏感 | ⏸延后 | 不改夹具；reviewer 已用 `max_age_days > 0`→`>= 0` 变体证明该断言有可达 FAIL | 见上条 reviewer 记录 |

#### 第 2 轮 reviewer 验收

**重跑（本方命令 + 退出码）**：`make check-knowledge-refs` ⇒ **rc=0**（`结果: PASS (0 具体 ... 引用; 0 悬空小节级互指…)`）；`make check-dirs` ⇒ **rc=0**；`python3 tools/infra/clean_evidence.py --self-test` ⇒ rc=0、**11 PASS / 0 FAIL**；仓库根执行运行期证据目录内的 `run.sh` ⇒ **rc=0、27 PASS / 0 FAIL**；`make clean-evidence`（默认 dry-run）⇒ 工具 rc=1、make rc=2。
**计数现场核对（与完成区逐项一致）**：候选 **276**（3.8 MiB；DEL 里程碑 M2–M18，M19/M20 命中 0）；跳过 **739** = 保留集合内 **207**（M19 56 + M20 151）+ 在跑 **8** + 时龄未到 **435** + unmapped **89**；证据根目录 **1015** = 276+739；self-test 断言 **11**（完成区已由 12 订正为 11）。
**路径与改动核验**：任务书全文仅剩通配 `.work/**` 一处（门控跳过），无具体运行期证据路径、临时目录、家目录路径；返工只动任务书措辞，`clean_evidence.py` md5 `18e233e2542617a930410331c039f1fa` 与第 1 轮一致（工具未变），改动集仍 = 声明的 4 文件 + 新增工具。
**第 1 轮 3 项非阻断 finding**：①② 已按现场订正；③ 延后且已有可达 FAIL 证据，不阻断。
**判决：Accepted** —— 上轮唯一阻断项已修，验收命令块在本方重跑下全部通过、约束无违反；`check-temp-dirs` 仍为他人在跑残留的基线红（本分支新增项 0），不属本件。
