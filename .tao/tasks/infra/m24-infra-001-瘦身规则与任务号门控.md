# m24-infra-001: 瘦身规则与任务号门控（注释判据 + 子代理规则修订）

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（共享 AGENTS / 子代理文档）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-12 要求对代码与文档瘦身，重点三条：① 清代码/工具里的任务号；② 压缩「解释代码为什么合理」的注释（这类注释会成为下一个 AI 的借口）；③ 按发现的问题修订 AGENTS 与子代理规则。discussing 里 2026-12-07 的任务号清理项据此定案：**代码/工具/测试/文档正文都清**，审计链只保留在 `.tao/**` 与组件 `changelog.md`。

M24 执行中已暴露、需固化的规则缺口：证据脚本变更集用裸 `git status`（002 返工）、留痕 commit 号手写笔误（003/006）、运行期日志目录的文件名不合规（check-run-artifacts）、新台账未登记 `.manifests.toml`、陈旧临时目录、审阅记录写运行期路径。

## 目标 / 范围

1. **AGENTS.md**
   - 新增「注释规范」：禁止辩解型/合理型注释（如「这样更合理/已够用/与 X 一致/以后可…」）、复述代码语义的注释、出处装饰（任务号/人名/日期）；只保留：外部契约/规范指针（按名称，不写数字章节）、不变量与前置/后置条件、非显然的硬件/ABI/端序/对齐约束、踩坑**事实**（一句，含触发条件）、安全/许可约束。
   - 明确**任务号禁令**：代码/工具/测试/文档正文内不得出现 `mNN-<module>-NNN` 与 `(INFRA|SPEC|TESTCASES|LLVM|QEMU|INTEG|GEM5|USERLAND|LINUX|GOLDEN)-NNN`；审计链只留 `.tao/**` 与组件 `changelog.md`。
   - 固化 M24 发现：证据脚本变更集 = 未提交 ∪ `$BASE..HEAD`（禁裸 `git status`）；留痕 commit 号必须取自 `git rev-parse HEAD`；运行期日志目录的 basename 必须带任务号；新增受管目录文件须登记 `.manifests.toml`；临时目录收尾必清（`make check` 含 `check-temp-dirs`）；「禁止运行期路径」扩到**审阅记录**。
2. **子代理/命令文档**：同步修订 `.opencode/agents/{architect,engineer,reviewer}.md` 与 `.opencode/commands/{dispatch,complete}.md`，把上述条目落到各自职责（architect 提交号/文件集/受管目录；engineer 证据脚本/日志名/注释判据；reviewer 独立注入变更集/复核 commit 号/注释判据；dispatch 预检受管目录与宏；complete 清临时目录与门控）。
3. **任务号门控脚本**：新增 `tools/infra/check_task_number_refs.py`
   - 扫描 `toolchain/ sim/ kernel/ components/ userland/ firmware/ tools/ tests/ docs/ fpga/ contracts/ manifests/ idl/ spec/` 文本文件，排除 `.tao/**`、`**/changelog.md`、`.git/.work/.cache/**`、二进制；
   - 默认 report-only（打印按目录计数与样例），`--check` 命中即 rc=1；支持 `--root`；
   - 自带 `--self-test`（注入命中/豁免/二进制跳过三类，须可达 FAIL）；
   - **暂不接入 L1**（`m24-infra-005` 收尾时再接入）。
4. 脚本/文档本身不得写任务号装饰。

## 验收标准（逐条贴真实 rc / 输出）

1. `python3 tools/infra/check_task_number_refs.py` rc=0（report-only，给出各目录命中数；当前应 ≈5200）。
2. `python3 tools/infra/check_task_number_refs.py --check` rc=1 且命中有样例（证明门控可达 FAIL）；`--self-test` 全 PASS。
3. `git diff` 仅 AGENTS、3 个 agents、2 个 commands、新脚本；无其它模块代码改动。
4. `make check` rc=0；`check-comment-refs`、`check-knowledge-refs`、`check-milestones-fresh` 均 rc=0。
5. 证据脚本固定写「运行期证据目录内的 `run.sh`」：正例 PASS、注入（根目录临时放一个含 `m20-foo-001` 的文本）⇒ `--check` FAIL、删除后回绿；主工作树执行 rc=2 拒跑。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 AGENTS.md、`.opencode/agents/*.md`、`.opencode/commands/*.md`、新门控脚本、本任务书；不改业务代码/补丁/测试向量。
- 不改 spec/契约版本号；不改既有门控语义。
- 不 commit、不 push；完成区与审阅记录都不写运行期路径；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：通过 23/23（运行期证据目录内的 `run.sh` 全绿）；门控 `--self-test` 26/26 PASS；`make check` rc=0；3 个关联 L1 门控均 rc=0。
**修改文件**：AGENTS.md；.opencode/agents/{architect,engineer,reviewer}.md；.opencode/commands/{dispatch,complete}.md；tools/infra/check_task_number_refs.py（新增）；manifests/issues-counts.lock.toml（越界披露，见遗留问题）；本任务书。（返工轮只改门控脚本与本任务书。）
**验收结果**：
- report-only rc=0：14 个扫描根共 1370 文件 / 7451 处（现代形 4848 + 大写遗留 2603）；分目录计数见运行期日志目录。
- `--check` rc=1 且给出样例；`--check --all` 中 `docs/fp-oracle-design.md` 命中 5 处，含 `GOLDEN-001t..004t`（返工前漏报，见新发现）。`--self-test` rc=0、26/26 PASS（注入/豁免/二进制/空树/缺根/GOLDEN 分支）。
- 仓库注入（docs 下临时文本）⇒ `--check` rc=1 并点名该文件；删除后命中消失、总数回到基线 7451；临时树注入 ⇒ rc=1、删除 ⇒ rc=0。
- 变更集（未提交 ∪ `$BASE..HEAD`）== 任务范围 9 路径；变更文件在门控下命中 0；主工作树执行证据脚本 rc=2 拒跑。
- `check-comment-refs` / `check-knowledge-refs` / `check-milestones-fresh` 均 rc=0；`make check` rc=0（L1 全绿，`check-temp-dirs` 当次 PASS）。
**新发现/坑**：旧式大写前缀表漏 `GOLDEN`，`docs/fp-oracle-design.md` 的 `GOLDEN-001t..004t` 曾漏报；补齐前进表后总数 7447→7451（+4 全来自该文件），该文件命中 1→5（另 1 条为既有 `SPEC-087t`），自测加 GOLDEN 注入/还原断言。全仓大写前缀实测另有 LLVM/TESTCASES/QEMU/SPEC/INFRA/GEM5/INTEG；`ISS` 是 issue 号、IEEE/SHA/AVX/DL/ML 是标准名，均不得加入。存量任务号 7451 处，后续清理分片按此量而非任务书估计；仓库级「回绿」不可达（基线本有命中），证据用「回基线 + 临时树回绿」双段证明；`.work/log/**` 新文件命名门控覆盖子目录，本任务日志名 `<任务号>-<用途>.log` 合规；master 在 `aab49b786` 加 issue 未随之更新计数基线，导致 L1 基线红。
**遗留问题**：① 越界披露：`manifests/issues-counts.lock.toml` 2 行（open 16→17、total 20→21）为修 master 既有 L1 红所必需（`check_issues.py --update` 生成），否则本任务「`make check` rc=0」不可达；请主会话/architect 裁定是否随本任务提交；② 新门控按任务书暂不接 L1，全仓 `--check` 仍 rc=1，由瘦身批收尾任务接入；③ 任务书 `**状态**` 已置 `待验收`。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：新门控脚本全文件（正则/扫描/汇总/自测/退出码）、AGENTS 与 3 个 agents + 2 个 commands 的新增段、证据脚本、本任务书改动。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 门控 TOTAL 把「命中行数」当「出现次数」，与分目录计数口径不一致 | ✅已修 | `_hits` 每行返回匹配数，`scan` 按出现次数汇总；自测核 roots 求和 == total，并加「一行两个 id 记 2 处」断言 | self-test 24/24 PASS；TOTAL 7447 == 分目录求和 |
| 仓库级注入后无法「回绿」（基线本有命中，`--check` 恒 rc=1） | ✅已修 | 证据脚本拆两段：仓库注入→rc=1→删除→总数回基线；临时树注入→rc=1→删除→rc=0 | 证据脚本 5/5b 全 PASS |
| 注入文件不在报告前 20 条时被误判「未点名」 | ✅已修 | 注入段改用 `--check --all` 并精确匹配 `HIT <path>:` | 注入段 PASS |
| 任务书原文的日志目录具体路径触发 `check-knowledge-refs`（基线红，rc≠0） | ✅已修 | 任务书两处改「运行期日志目录」；AGENTS 新条用 `.work/log/**` 通配形 | `make check-knowledge-refs` rc=0 |
| 自测「缺根」分支写法绕（遍历空目录） | ✅已修 | 直接删空扫描根再断言 rc=2 | self-test 缺根分支 PASS |
| 门控样本 id 若写成字面量会让脚本自命中 | ✅已核 | 样本全部拼接构造；`--all` 报告中本脚本 0 命中 | 变更文件命中 0 |
| master 既有 issues 计数漂移使 `make check` 在基线即红 | ✅已修（越界，已披露） | `check_issues.py --update`，仅 2 行计数 | `make check` rc=0（L1 全绿） |
| 新脚本 docstring 含「为什么要清」的辩解式句子 | ✅已修 | 删理由句，只留规则指针 + 范围 + 模式 | 重跑 `--self-test`/`make check` 全绿 |

判决：全部 finding 已处置；证据脚本与 L1 均绿，状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（全部本人执行、取被检命令自身 rc；不采信完成区/自审叙述。分析文件：AGENTS.md、3 个 agents、2 个 commands、新门控脚本全 289 行、证据脚本全 159 行、本任务书、issues 计数锁。验收前后 md5 9 项逐项相同、`git status --porcelain -uall` 为空、HEAD 实测 `3b165fa8d18a6040a1fab43558a445e15a5e8fc5` 未动）：
1. `python3 tools/infra/check_task_number_refs.py` → **rc=0**；14 根 1370 文件 / 7447 处；分目录求和 1176+750+794+661+103+41+1384+1970+362+35+25+17+126+3 = 7447 == TOTAL。
2. `--check` → **rc=1**，样例首条 `tests/data/m12-016-embench-picolibc.json: 276`；`--self-test` → **rc=0**，`[PASS]` 24 / `[FAIL]` 0。
3. `--root` 指向 14 根齐全的运行期临时树 → 默认 rc=0；写入含 `m20-foo-001` 的 `docs/inj.md` → rc=1 且点名；`rm` 后 → rc=0。
4. 仓内注入 `docs/zz-reviewer-probe.md` → `--check --all` **rc=1**、点名该文件、TOTAL 7447→7448；`rm`（新增文件）后 TOTAL 回 7447、`git status -uall` 空。
5. `make check-comment-refs` / `check-knowledge-refs` / `check-milestones-fresh` → **rc=0**；`check-issues` 非 make 目标，改跑 `python3 tools/infra/check_issues.py` → **rc=0**（17 open / 4 closed / 21 total），与台账独立 `grep -c` 现场计数 21 / 17 / 4 一致。
6. 主工作树执行运行期证据目录内的 `run.sh` → 打印 `refusing to run in the main worktree`、**rc=2**（本轮仅此一次；主工作树其余命令未跑）。
7. `make check` → **rc=2**，唯一红项 `check-temp-dirs`（其后的 `check-private-dirs` 单跑 rc=0）。根因：共享临时根内**他任务**遗留的 FPGA 暂存目录（Vivado 产物、13:34 创建、无进程占用、非任何 worktree、全仓 grep 无引用）于 15:34:41 跨过 2 h 阈值——engineer 自跑日志 15:33:35 该项为 `陈旧 0 个` + `repository checks (L1): PASS`，两份 L1 日志除该段外逐段一致（4293 vs 4282 行）；该门控只扫共享临时根、与本任务 9 个改动文件无因果 ⇒ **环境红，不按交付物缺陷归因**（违规目录全名见 `make check-temp-dirs` 输出）。

**逐条核验 · 文档**：AGENTS 新增 §9 = 五类保留 + 三类禁止齐全；任务号禁令两种形 + `.tao/**` 与组件 changelog 豁免写全；6 条 M24 发现逐条落位（`$BASE` 变更集 / `git rev-parse HEAD` 留痕 / 日志 basename / 受管目录 / 收尾清临时目录 / 运行期路径扩到审阅记录）；5 份子代理与命令文档分工对得上（architect 提交号+文件集+受管目录、engineer 证据脚本+日志名+注释判据、reviewer 变更集+复核 commit 号+注释判据、dispatch 预检⑤、complete 清理后门控）。与既有「被引用材料」「完成区路径禁令」属收紧、不重复不矛盾；`.work/log/**` 为通配形，`check-knowledge-refs` 明文跳过。

**逐条核验 · 脚本**：14 扫描根与任务书逐字一致；豁免（`.tao` 不在根内 / `changelog.md` / `.git|.work|.cache` / NUL 二进制）一致；样本 id 全部拼接构造、`--all` 中本脚本 0 命中；`--self-test` 全为精确计数或 rc 断言，把 `MODERN_RE` 改坏的**副本**跑（交付物未动，md5 仍 `fa6e0249c73c44a9692225cb013cebcf`）→ rc=1、18 个 `[FAIL]`，证明真能失败。设计缺口（非阻断，供 architect 定夺）：禁令前缀表无 `GOLDEN`，`docs/fp-oracle-design.md` 的 `GOLDEN-001t..004t` 漏报；`USERLAND`/`LINUX` 两前缀全仓 0 命中；2 位/1 位遗留形与单数字里程碑形全仓 0 存在，无其它漏报。抽查 `spec/`、`contracts/`、`idl/` 命中样例均为真任务号引用，无误报。

**文件集**：`git show --stat 3b165fa8d` = 9 项，与现场按「未提交 ∪ `git merge-base HEAD master`..HEAD」求得的 9 项逐项相等；`manifests/issues-counts.lock.toml` 仅 `open 16→17`、`total 20→21` 两行，且与台账实测一致（越界已披露）；无业务代码/补丁/测试向量/spec 改动；变更文件在门控下 0 命中。完成区 12 行 ≤30、无具体运行期路径；其引用的提交实存（`git cat-file -t` = commit）且确为「加 issue 未更新计数基线」；4848+2599=7447 复算一致。

**约束核验**：不 commit / 不 push ✓（HEAD 未动）· 只改 9 文件 ✓ · spec/契约版本号未动 ✓ · 既有门控语义未动 ✓ · 无运行期具体路径 ✓ · 本记录写入后已重跑 `make check-knowledge-refs` → rc=0 ✓。

**判决：Accepted**。finding ① 环境红（`check-temp-dirs`，他任务遗留暂存目录跨 2 h 阈值）——建议 architect 待其属主清理或确认无主后重跑 `make check` 取绿再合并；finding ② 禁令前缀表漏 `GOLDEN`（spec 层缺口，非本次实现缺陷）。未重跑项：证据脚本全量 `run.sh` 正例段（按验收指令本轮只跑「主工作树拒跑」一条），其 24/24 结论仅采信为 engineer 自审记录、不作我的判据。

#### 第 2 轮 engineer 返工（reviewer finding 处置）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| ② 大写前缀表漏 `GOLDEN`，`GOLDEN-001t..004t` 漏报 | ✅已修 | 前进表补 `GOLDEN`（与现有 9 前缀同写法）；`--self-test` 增 GOLDEN 注入→命中→还原用例 | 该文件命中 1→5（4 条 GOLDEN）；总数 7447→7451（+4）；self-test 26 PASS / 0 FAIL |
| ① `check-temp-dirs` 环境红 | ✅本轮复跑绿（不作重试凑绿） | 无代码改动：先查 `check-temp-dirs` 现场（陈旧 0 个、占用 9.7%，无新遗留），再跑 `make check` | `make check-temp-dirs` rc=0；`make check` rc=0（全绿） |

返工轮改动仅门控脚本 + 本任务书；状态保持 `待验收`。

#### 第 2 轮 reviewer 验收

**重跑记录**（全部本人执行、取被检命令自身 rc；不采信完成区/返工区叙述）：
1. `git show --stat 90e6df37a` → **仅 2 项**：本任务书 + `tools/infra/check_task_number_refs.py`；现场按「未提交 ∪ `git merge-base HEAD master`..HEAD」求变更集 = **9 项**，与第 1 轮同集；AGENTS.md、3 个 agents、2 个 commands 的 md5 与第 1 轮逐项相同（`8f1b2178…` / `2f37a0d3…` / `807f9cf8…` / `05c047e3…` / `8f5e01c8…` / `fa647b4a…`），无越界。
2. report-only → **rc=0**，TOTAL **7451**（`docs` 362→366，+4）；分目录求和 1176+750+794+661+103+41+1384+1970+366+35+25+17+126+3 = 7451 == TOTAL。
3. `--self-test` → **rc=0**，`[PASS]` **26** / `[FAIL]` 0（第 1 轮 24 + GOLDEN 注入/还原 2 条）。
4. **GOLDEN 命中证据**：`--all` 中 `HIT docs/fp-oracle-design.md: 5`（首条样例 L3 既有 `SPEC-087t`）；独立 `grep -c 'GOLDEN-00[0-9]t'` 该文件 = **4**（L81–84）；7447+4 = **7451** 闭合；变更文件在门控下 **0 命中**。
5. **新用例可达 FAIL**：把 `LEGACY_RE` 里的 `GOLDEN` 从**副本**去掉 → `--self-test` **rc=1**、`[FAIL] GOLDEN injection: expected 3, got 2`；改坏副本 `--all` 中 GOLDEN 命中 0（反向印证）。交付物未被我改动，md5 仍 `63eea2a23fa98b7df37bea24ddc65caf`。
6. `make check` → **rc=0**（4293 行，`repository checks (L1): PASS`）；`check-temp-dirs` 现场 `直接子目录 3` / `陈旧 0 个` / `陈旧大文件 0 个` —— 第 1 轮那条他任务遗留暂存目录已不在，本轮**无环境红、未重试凑绿**。
7. `make check-comment-refs` / `check-knowledge-refs` / `check-milestones-fresh` → **rc=0**；`python3 tools/infra/check_issues.py` → **rc=0**（17 open / 4 closed / 21 total）。
8. 全仓 `--check` → **rc=1**：**预期状态**，任务书目标 3「暂不接入 L1（`m24-infra-005` 收尾时再接入）」与遗留问题 ②「全仓 `--check` 仍 rc=1，由瘦身批收尾任务接入」均在册，非缺陷。
9. 主工作树执行运行期证据目录内的 `run.sh` → `refusing to run in the main worktree`、**rc=2**（本轮仅此一次；主工作树 status 与第 1 轮同为另 2 项既有改动，未被我写入）。
10. 文件集/基线：`manifests/issues-counts.lock.toml` md5 `7cb603e4…` 与第 1 轮相同、`3b165fa8d..90e6df37a` 对其 diff **0 行**，仍为已接受的 16→17 / 20→21 基线修复；完成区 12 行 ≤30、返工记录 7 行 ≤40、均无具体运行期路径；验收前后 8 项交付文件 md5 未变，HEAD 实测 `90e6df37a713d8c375e0a1aa80a1024374280356`。

**残留（须 architect 处置，不阻断本轮）**：门控前缀表已含 `GOLDEN`，但 **AGENTS.md §9 任务号禁令（第 126 行）与本任务书目标 1（第 22 行）的枚举仍是 9 前缀、未含 `GOLDEN`** ⇒ 规则书与门控不一致。按本轮复验指令（返工 commit 仅脚本 + 任务书）AGENTS 不在返工范围，故不打回；**请 architect 在 `m24-infra-005` 把门控接入 L1 之前同步该枚举（1 行）**，否则依 AGENTS 行事会留下 `GOLDEN-00Nt` 而 L1 会红。

**判决：Accepted**。第 1 轮两条 finding 均由本人复跑关闭（① `make check` rc=0、`check-temp-dirs` 陈旧 0；② `GOLDEN-001t..004t` 4 条命中并点名该文件、总数 7451），6 条验收标准与全部约束在本人重跑下通过；残留 1 条已点名移交 architect。
