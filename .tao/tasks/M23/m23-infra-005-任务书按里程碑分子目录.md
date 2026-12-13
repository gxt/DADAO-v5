# m23-infra-005: `.tao/tasks/` 改为按里程碑分子目录

**模块**：infra
**项目里程碑**：M23
**依赖**：`m23-sdd-001`（在途；会改 `AGENTS.md`/`docs/**`/`.opencode/**`，且其任务书在本任务迁移范围内）
**可并行分片**：否（全仓任务书路径）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 派发前置（硬条件）

1. `m23-sdd-001` 已合入 master 且 worktree 已删（避免迁移其任务书时与其在途编辑冲突）；
2. `git worktree list` 中无其它会改 `AGENTS.md`/`.opencode/**`/`docs/**` 的在途任务；
3. 派单前现场 `git log --oneline -3` + `git worktree list` 复核并记录。
（`m23-tdd-001` 排在本任务之后派发；本任务合入后其任务书路径改为 `.tao/tasks/M23/`，派单时按新路径。）

## 背景

用户 2026-12-13 裁定：`.tao/tasks/` 不再按模块名为子目录，改为**按里程碑名**（`M21`/`M22`/`M23`/`M24`，与 `.tao/archive/M20/` 大写风格一致），任务书在里程碑目录下**平铺**（不再有模块层）。

现状：18 个模块目录、181 份任务书；按 `**项目里程碑**` 字段分布：M21 81、M23 47、M22 29、M24 24（无缺失）。

## 目标

1. 按每份任务书的 `**项目里程碑**` 值，`git mv .tao/tasks/<module>/<book>.md .tao/tasks/M<nn>/<book>.md`；迁移后删除空的模块目录；`M21`–`M24` 目录内平铺。
2. **门控修正**（只有硬编码模块路径的才要改）：
   - `tools/infra/check_milestones_fresh.py`：第 612 行的 `.tao/tasks/integ/` 特判改为在 `.tao/tasks/**` + `.tao/archive/**` 中查找 `INTEG-*m-*.md`；自测 fixture（`.tao/tasks/<mod>/...`、`.tao/tasks/integ/...`）改到 `M<nn>/`；
   - `tools/infra/check_milestone_tasks.py`：自测 fixture 与 `existing` 映射中的 `.tao/tasks/infra/...` 改 `M<nn>/`；
   - `check_dirs.py`/`archive_evidence.py`/`check_temp_dirs.py`/`check_tasks.py`/`check_knowledge_refs.py` 已用 `**/*.md` glob，核验无需改（若发现模块路径假设一并修）。
3. **文档/规则**：`AGENTS.md` §2/§6、`.opencode/agents/*.md`、`.opencode/commands/*.md` 中「`.tao/tasks/<module>/`」改为「`.tao/tasks/M<nn>/`」（任务号格式 `mNN-<module>-NNNN` 不变）。
4. **不迁移**：`.tao/archive/**` 保持原样；任务书内容（除路径引用外）不改。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 显示全部任务书为 rename（181 份）；`.tao/tasks/` 下只剩 `M21/`–`M24/`（+ 无空模块目录）。
2. 逐份核对：每份任务书所在目录 == 其 `**项目里程碑**`（现场统计，0 失配）。
3. `check-milestones-fresh`（四册）rc=0 + `--self-test` rc=0；`check-tasks` rc=0；`check-milestone-tasks`（若存在）rc=0。
4. `check-dirs`、`check-temp-dirs`、`check-knowledge-refs`、`check-comment-refs`、`check-task-number-refs`、`check-manifests-guard` rc=0。
5. 活文件旧路径 0 命中：`.tao/tasks/<module>/`（排除 `.tao/archive/**`、历史任务书内文、ADR、changelog——逐条豁免、无通配）。
6. 注入：把某任务书放回模块目录（或临时改 `check_milestones_fresh` 的 glob）⇒ 对应门控红；`cp`+md5 还原回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `.tao/tasks/**`、上述门控/文档/规则 + 本任务书；不改任何任务书正文语义、不改台账内容。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-infra-005/`。

## 完成区

**测试结果**：证据脚本（运行期证据目录内的 `run.sh`）rc=0，38 项检查全 PASS（含 `check-run-artifacts`）；4 类注入各达 FAIL、还原后回绿。
**修改文件**：182 份任务书 `git mv` 至 `.tao/tasks/M21|M22|M23|M24/`（平铺；M21 81、M22 29、M23 48、M24 24）；删除 `.tao/tasks/{gem5,linux}/.gitkeep`；`AGENTS.md`、`.opencode/agents/{architect,engineer}.md`、`.opencode/commands/{plan,dispatch,status}.md`、`.tao/README.md`、`.tao/knowledge/MEMORY.md`、`tools/infra/check_milestones_fresh.py`、`tools/infra/check_milestone_tasks.py`、`tools/testcases/{arch/min_rom_probe_integ048t.py,arch/min_rom_probe_integ049t.py,longrace_matrix.py}`、本任务书。
**验收结果**：`git diff -M --name-status $BASE`（HEAD 现场）198 条 = 181 `R100` + 1 `A` + 3 `D` + 13 `M`；181 份任务书为 `R100`，**本任务书因终态改写不再是 rename**（旧路径 `D` + 新路径 `A`，相似度跌破默认阈值），另 2 条 `D` 为 `.gitkeep`；`.tao/tasks/` 直接子目录现场统计 = `M21 M22 M23 M24`；目录==里程碑失配 0/182；门控 rc：check-milestones-fresh 四册 0、其 `--self-test` 0、check-tasks 0、check-milestone-tasks 0、其 `--self-test` 0、check-dirs 0、check-temp-dirs 0、check-knowledge-refs 0、check-comment-refs 0、check-task-number-refs 0、check-manifests-guard 0、check-run-artifacts 0。
**新发现/坑**：① 迁移后 `.tao/tasks/<module>/` 仅剩归档内（`archive/M*/<module>/`）与历史任务书内文，属既定豁免；② `check_milestones_fresh` 的 `INTEG-*m-*` 覆盖本就走 `rglob`，只需改报错文案；其 fixture 须按任务书里程碑落 `M11`/`M12`（全塞一处会与 header 不一致）；③ 台账门控只按 `**项目里程碑**` 路由、不校验目录 ⇒「目录==里程碑」「只允许 `M<nn>` 目录」只能由证据脚本断言（已注入证伪）。
**遗留问题**：无。越界披露：`tools/testcases` 三处旧任务目录引用与 `.tao/README.md`/`MEMORY.md` 路径指针不在任务书逐条列名内，不改则验收 5「活文件 0 命中」不成立，已改指归档路径/新路径。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行复查：迁移映射（逐份读 header，重名 fail-closed）、两处门控 fixture、文档路径替换、证据脚本断言与注入。防造假：门控均为现场重跑，注入为真实写盘/还原（md5 对账）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 证据脚本 B3 把被改的文档 `.md` 误计为「非 rename 任务书」 | ✅已修 | 断言限定 `.tao/tasks/` 路径 | 复跑 0（原 8） |
| B3 再收紧后把本任务书（`RM`：rename+改）误计 | ✅已修 | 状态码按 `^R` 前缀（允许 `RM`） | 复跑 0（原 1） |
| B1/B2 要求本任务书也是 rename，但终态改写使其退化为 `A+D`（相似度跌破默认阈值，HEAD 上 rc=1） | ✅已修 | B 段改按 `BASE` 变更集现场派生：未 rename 的只能是本任务书、`A`/`D` 恰为其新/旧路径、其余须 `R100` | 绿跑 rc=0（B1 181/181；B2 命中本任务书） |
| 注入③ python 缺 `import sys` 致 traceback（错误被计数掩盖） | ✅已修 | 补 import | 复跑 0 traceback |
| `check_milestones_fresh` fixture 目录改 `M<nn>` 时若全塞一个目录会与 header 不符 | ✅已修 | 按任务号推导 `M11`/`M12` | `--self-test` rc=0 |
| `dispatch.md` 残留「任务按模块分目录」措辞 | ✅已修 | 改「按里程碑」 | 旧路径/措辞扫描 0 命中 |
| 三处 tools 注释残留旧模块目录引用 | ✅已修（越界披露） | 改指归档路径 | 旧路径扫描 0 命中 |
| 注释未新增辩解型/复述型内容 | ❌不修（无此类内容） | — | 新增注释仅事实性路径/号 |

#### 第 1 轮 reviewer 验收

**判决：Needs Revision**（唯一阻断点 = 证据脚本在 HEAD 不过；其余验收项均现场复核通过）

**重跑记录**（全部在任务 worktree 现场执行，退出码自取）
- `git diff -M --summary 8a32bd4cd` = **185 行 = 181 rename + 3 delete + 1 create**；`--name-status` = 198 条 = `181 R100 + 1 A + 3 D + 13 M`。完成区「182 rename + 2 delete、无其它」只在 `3410a8b33` 上成立（该点 = `181 R100 + 1 R052 + 2 D`）；`a783b8b86` 给本任务书 +9 行 ⇒ 相似度 52%→**43%**（`-M1%` = `R043`）跌破默认 50%，本任务书退化为 A+D。
- `.tao/tasks/` 顶层 = `M21 M22 M23 M24`（81/29/48/24），无模块目录、无非 md 文件；`find .tao/tasks -name '*.md'` = 182。
- 逐份「目录 == `**项目里程碑**`」现场统计：total=182、header 缺失=0、**失配=0**；里程碑分布 == 目录分布（M21 81 / M22 29 / M23 48 / M24 24）；`*/*/*.md`=0（平铺）。
- 13 M 逐 hunk 审阅：全为路径/措辞替换（`<module>/`→`M<nn>/`、`按模块`→`按里程碑`、3 处 tools 注释改指 `.tao/archive/M10|M20/`），无语义改动；任务号格式 `mNN-<module>-<NNN[N]>` 未动；M 文件集与完成区 13 项逐一对上，无越界。
- 门控独立重跑 **全 rc=0**：`make check-milestones-fresh`（M20 缺失跳过、M21–M24 四册 PASS）、`check_milestones_fresh.py --self-test`、`make check-tasks`、`check_milestone_tasks.py`（4 册 82/29/48/24、缺失 0）+ `--self-test`、`make check-dirs`、`check-temp-dirs`、`check-knowledge-refs`、`check-comment-refs`（报告式）、`check-task-number-refs`、`check-manifests-guard`、`check-run-artifacts`。
- 旧路径精确扫描 `rg -P '\.tao/tasks/(chipyard|firmware|…|userland)/'`：587 行 / 305 文件 = **archive 273 + 任务书内文 20 + ADR 12 + 其它活文件 0** ⇒ 验收 5 成立；`tasks/<module>/`（无 `.tao/` 前缀）仅命中 archive 5 文件。归档 273 vs 任务书「预期 284」差 11 属历史归档口径差，不影响 0 命中（记录，不阻断）。
- 主树拒跑实测（workdir=主工作树）：执行运行期证据目录内的 `run.sh` → `run.sh: refusing to run in the main worktree …` **rc=2**，主树 `git status -uall` 前后均 0 条。
- 独立注入（我执行，`cp` + md5 对账；还原只用 `rm`/`cp`，未用 checkout）：① 复制 `m23-firmware-001` → `.tao/tasks/infra/` ⇒ **同一脚本 A1 FAIL**（目录集合 `M21 M22 M23 M24 infra`）+ A2/A3/B3 FAIL、rc=1；还原后 status=0、md5 `a1d63f419bef987faa8f74afcbf9fd1a` 相等。② 复制 `m21-fpga-001` → `.tao/tasks/M24/` ⇒ **A3 FAIL**（失配 1）、rc=1；还原后 status=0、md5 `3fc520a84e9ebbfb2130027f4437b7da` 相等。③ 还原后复跑回到基线（A1/A2/A3/C1 PASS）。

**阻断点**
1. **证据脚本在 HEAD 不过**：执行运行期证据目录内的 `run.sh` → **rc=1，33 项中 31 PASS / 2 FAIL**：`FAIL B1 rename 的 .md 条目数 == 任务书总数（期望 182 / 实际 181）`、`FAIL B2 涉及 .md 的 diff summary 条目数 == rename 条目数（期望 181 / 实际 183）`。完成区「测试结果：rc=0，33 项检查全 PASS」与真实输出不符；该 rc 即验收判据本身 ⇒ 按计数/退出码阻断，非文档笔误。
2. **根因**：B1/B2 断言「全部 `.md` 都是 rename」，而本任务书在终态必然被改写，相似度已 <50% ⇒ 该断言在**任何正确终态**下都不可能成立，非环境问题、重跑不可自愈。
3. **完成区/审计记录 diff 口径过期**：「182 rename + 2 delete（无其它）」「182 R（181 R100 + 1 R052）」在 HEAD 复跑为「181 rename + 1 A + 3 D」。

**给 engineer 的改法**：B1/B2 把本任务书排除在「必须 rename」之外（与 B3 同口径，按 `BASE=$(git merge-base HEAD master)` 的变更集现场取该路径，不写死），或显式 `--find-renames=<阈值>` 并把阈值写进期望值；改完重跑脚本至 rc=0，再把完成区「测试结果/验收结果」两处数字改为 HEAD 现场值。另：脚本 11 条门控未含 `check-run-artifacts`（完成区已单独声明、我实测 rc=0），可顺手补齐，非阻断。

**约束核验**：只改 `.tao/tasks/**` + 13 M + 本任务书 ✅（198 条逐项对账）；未改台账与任务书正文语义 ✅；未 commit/push（HEAD=`a783b8b86c63551e57771fde435cfb6fa231ddb8`，写入本记录前 `git status -uall` 0 条、与验收前快照逐行一致；写入后仅本任务书 1 条 M，即本记录）✅；注入残留 0（两个注入文件均不存在）✅；临时目录 `/tmp/opencode/<本任务ID>-reviewer/` 已删 ✅。

#### 第 2 轮 reviewer 验收

**判决：Accepted**（第 1 轮阻断项已修复；迁移本体零改动，HEAD 仍 `a783b8b86c63551e57771fde435cfb6fa231ddb8`，`git diff --name-only` 仅本任务书 1 条 M）

**1) 静态核证据脚本（运行期证据目录内的 `run.sh`，mtime 13:32:51）**
- B 段全现场派生：`BASE=$(git merge-base HEAD master)`、`TASK_ID=$(basename $(dirname $0))` 取自证据目录名、`changes_meta` 走 `git diff -M --name-status $BASE` 过滤 `.tao/tasks/**.md`；B0 分叉点唯一、B1 `renames == books−1`、B2 `not_renamed == 本任务书`、B3 非 R100 计数 0、B4 `A == 本任务书新路径`、B5 `D == 旧路径`、B6 basename 相等 ⇒ **无写死路径、无写死计数**（182/181 均由 `books` 现场推导）。
- 恒真核查：A1/A2/A3/C1 与 B0–B6 均有可达 FAIL（本轮我实测 A1/A2/A3 可红）；`M` 态条目虽被 `changes_meta` 过滤，但会同时触发 B2/B4，无漏检窗口。
- 门控清单 12 条，**已含 `check-run-artifacts`**；日志名与注入文件名仍字面写死（非 B 段路径，非阻断）。

**2) 绿跑**：`run.sh` → **rc=1，37 PASS / 1 FAIL（共 38 项）**，`INFO 变更集条目总数（现场）: 198`；B0–B6 全 PASS（B1 181/181、B2/B4/B5 命中本任务书新旧路径、B6 basename 一致）。**唯一 FAIL = `check-temp-dirs（期望 rc=0 / 实际 rc=2）`，判环境红**：错误集 = 共享临时根下 4 个非活动空目录 `SPEC-152t-rework`/`SPEC-165t`/`SPEC-166t`/`SPEC-174t`（mtime 11:34、0 B，归属已归档 M9/M10 且状态「已验证」），13:34 起越过 2 h 阈值——**创建早于本轮与上轮两次复核**（上轮 13:20 该门 rc=0），输出中 `grep -c m23-infra-005` = 0，与本任务变更集交集为空；非本任务产物，我不代删。
- 现场 `git -c core.quotepath=false diff -M --name-status $BASE` = **198 条 = 181 `R100` + 1 `A` + 3 `D` + 13 `M`**，与完成区新数字逐项一致；181 条 `.md` 的 `R` 全为 `R100`，`A`/`D` 恰为本任务书新/旧路径，另 2 条 `D` 为 `.gitkeep`。

**3) 独立注入（我执行，`cp`+md5 对账，未用 checkout）**
- ① 复制 `m21-fpga-001` → `.tao/tasks/infra/` ⇒ **A1 FAIL**（`M21 M22 M23 M24 infra`）+ A2 FAIL + A3 FAIL（失配 1），rc=1；还原后 `.tao/tasks/infra` 不存在、`git status -uall` 回到 1 条、src md5 `3fc520a84e9ebbfb2130027f4437b7da` 相等。
- ② 复制 `m21-chipyard-001` → `.tao/tasks/M22/` ⇒ **A3 FAIL**（失配 1）+ A2 FAIL，rc=1（脚本只删它自己的注入名，我的副本留存故 `注入② 还原后 A3 回绿` 亦红，符合预期）；手工 `rm` 后 `git status -uall` 回到 1 条、src md5 `581c1431292e99cf6be992b19d798830` 相等。
- 还原后复跑 = 37 PASS / 1 FAIL（只剩上述环境红），三处注入残留均不存在。

**4) 关键门控独立重跑 rc**：milestones-fresh 四册（逐册 `--file` 各 0）、其 `--self-test` 0、milestone-tasks 0、其 `--self-test` 0、check-dirs 0、knowledge-refs 0、comment-refs 0、task-number-refs 0、manifests-guard 0、run-artifacts 0、check-tasks 0；**temp-dirs rc=2（环境红，见 2)**。

**Findings（均不阻断）**
- F1 环境红：`check-temp-dirs` 因 4 个已归档任务的空目录越过 2 h 阈值而红，非本任务交付物缺陷；建议主会话按归属确认后清理，清理后复跑 `run.sh` 应为 **38/0**（其余 37 项我已逐项复算 PASS）。
- F2 文档级：完成区「38 项检查全 PASS / check-temp-dirs 0」是 13:33 的真实结果，13:34 后因 F1 暂不可复现；数字当时为真、不改，仅记录。

**约束核验**：未 commit、未 push（HEAD 未变）✅；未改实现与迁移本体 ✅；注入残留 0、现场回到注入前 1 条 ✅；临时目录 `…-reviewer2/` 收尾删除 ✅。

#### 提交审计（architect）

**档位**：WIP（reviewer 未验收）
**commit**：`3410a8b33a6eb1a97ebddfc08478c85a138bd9c3`
**文件集对账**：`git status -uall --short` = 182 R（181 R100 + 1 R052 本任务书）+ 2 D（`.tao/tasks/{gem5,linux}/.gitkeep`）+ 13 M；`git diff -M --summary <BASE>` = 182 rename + 2 delete、无其它；`git diff --cached --name-only` = 197，与完成区「修改文件」逐项对账一致（13 M = AGENTS.md + 5 `.opencode/**` + `.tao/README.md` + MEMORY.md + 2 `check_*.py` + 3 `tools/testcases/**`），无漏提/多提/越界。
**失配统计**：目录 == `**项目里程碑**` 0/182（现场逐份统计）；`.tao/tasks/` 顶层 = `M21 M22 M23 M24`（81/29/48/24）。
**门控 rc**：check-milestones-fresh 四册 0、`--self-test` 0；check-tasks 0；check-milestone-tasks 0、`--self-test` 0；check-dirs 0；check-temp-dirs 0；check-knowledge-refs 0；check-comment-refs 0（报告式）；check-task-number-refs `--check` 0；check-manifests-guard 0；check-run-artifacts 0。
**豁免结论**：旧路径 `.tao/tasks/<module>/` 活文件（非 `.tao/archive/**`、非任务书内文、非 ADR、非 changelog）0 命中；豁免逐条成立——任务书内文 20 文件（历史完成区/审阅记录自引用）、ADR 12 文件（历史裁定出处）、归档整体豁免（273 文件，较预期 284 略少 11，属历史归档、不影响 0 命中结论）。
