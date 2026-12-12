---
description: Complete a finished task - review code and update memory/knowledge - 任务收尾
agent: build
---

# /complete $ARGUMENTS — 任务收尾

任务执行完成后，进行代码 review 并更新 memory 和知识库，完成整个任务生命周期。

## 前置条件

- 任务已完成执行（工程师已填完成区，状态为 `待验收` 或 `待返工`）
- 若任务尚未执行完成，先 `/dispatch` 下发执行
- **逐任务收尾，禁止积压**：多个任务同时待收尾时，**逐个** `/complete`，不得合并为一次补做
- **待验收前先对齐 master**（2026-12-04 `m20-integ-013` 实证）：engineer 置 `待验收` 前必须 `git merge master` 并重跑验收门控；工作树脏导致 merge 被拒时（禁 stash/checkout），用 `git archive master <未触碰组件目录> | tar -x -C <仓库根>` 同步共享树已前进的未触碰组件，并在完成区「修改文件」披露（squash 后 no-op）。否则 `check-patch-tree` 会因他人合入而红，白跑一轮复核。
- **任务书写法前置**：完成区与审阅记录都不得含运行期具体路径；收尾前跑 `make check-knowledge-refs`（红 ⇒ 先改措辞，不得等 reviewer 打回）。

## 执行步骤

### 0. 定位交互目录

按 `.tao/README.md`「交互目录 `$TAO_ROOT` 定位」确定 `$TAO_ROOT`。

### 1. 找到并读取任务文件

在 `$TAO_ROOT/tasks/` 中递归搜索 `$ARGUMENTS*.md`（搜索模式 `$TAO_ROOT/tasks/**/$ARGUMENTS*.md`）。

**若匹配到 `m` 里程碑标记文件**：不执行验收，提示用户这是里程碑标记、无需 `/complete`。

**找到文件后，先检查 `**执行环境**` 字段是否含 `远端`**：
- 若是远端任务，**必须先从远端拉取最新版本**，再读取，否则读到的是发出时的旧版本（完成区为空）。
- 拉取命令从 `$TAO_ROOT/knowledge/registry.md`（若存在）的 dispatch 路由规则中反推：push 命令 `scp [-P port] <file> user@host:remote_path` → pull 命令 `scp [-P port] user@host:remote_path/<file> <local_file>`；若该文件不存在，请用户提供 pull 命令。
- 拉取失败时报错，不继续。
- 拉取成功后，后续步骤（验收、知识沉淀）在**本地**完成。

读取任务文件的 **完成区**（`## 完成区` / `## 执行结果` / `## 结论` 等）。
若任务文件没有完成区内容（仍是模板占位），说明结果还没写回，提示用户。

### 2. 调起审查者验证

若任务有代码改动，**先调起 `reviewer` 子代理独立验证**，再更新 memory：

- **同一任务同一时刻只允许一个 reviewer**；先查任务书最新审阅记录与已有 reviewer session，已有则复用。
- **若任务文件的最新一轮 reviewer 验收子区已有 Accepted 判决，则跳过本步骤**（已审查过）
- HEAD/提交变化只向**原 reviewer session** 追加 follow-up，不新建 reviewer；provider 异常按「子代理返回异常处理」重试原 session。
- 用 `task` 工具调起 `reviewer` 子代理（**subagent_type**：`reviewer`，模型 = mimo/mimo-v2.5-pro），让它读取任务文件并重跑验收命令
- 审查者判决 **Needs Revision** → 告知用户，将状态改为 `待返工`，不继续写 memory（等返工）
- 审查者判决 **Accepted** → 进入「交叉复核」步骤

### 2.5 交叉复核（双模型相互验证）

> 即使 §2 因「已有 Accepted」跳过，本步骤**仍必须执行**（否则失去双模型互验）。

调起 `architect` 子代理（模型 = deepseek/deepseek-flash）**复核 reviewer 的验收判决**：

- 对照规划任务文件与实际实现/产出，检查 reviewer 验收是否遗漏关键验收项、约束是否有违反、判决是否过严或过松
- architect 返回复核意见（确认 Accepted / 提出补充发现）

主会话**汇总 reviewer 验收与 architect 复核**，生成统一验收报告：

- 两份独立意见的共识与分歧
- 最终判决：Accepted（进入 memory 更新）/ Needs Revision（改 `待返工`）
- 统一报告要点写入任务文件审阅记录与 `.tao/knowledge/`（reviewer 已自行落盘其「reviewer 验收」记录，主会话**只写统一报告与最终判决**，不重复写 reviewer 记录）

> 若 architect 复核发现补充问题且 reviewer 已 Accepted：以复核意见为准，判 Needs Revision 或要求 reviewer 补充验收。

### 3. 判断需要更新哪些文件

对照完成区内容（尤其工程师在"新发现/坑"字段记录的沉淀建议），逐一检查。**知识库更新由本命令统一执行，工程师不直接写知识库。** 任务部分完成时也必须更新 memory 反映当前状态，不要因为"任务未完成"而跳过更新。

**A. `$TAO_ROOT/knowledge/MEMORY.md`（纯指针页）**
- MEMORY.md **只做导航、不承载事实**；若任务结论改变了项目状态/进展，更新 `$TAO_ROOT/knowledge/milestones.md`「当前进度」（见 E）

**B. project_*.md 文件**
- 若任务涉及某个活跃项目，找到对应的 `knowledge/project_*.md` 并更新进展/状态

**C. 规则 / 经验 / 待裁定（按效力分三处，`lessons.md` 已退役）**
- **可执行规则**（"必须做 / 禁止做 + 可机械判"）⇒ 写 `AGENTS.md`（每条 ≤2 行 + 门控名 / 指针）
- **可复用经验/判据**（讲得清、可教学）⇒ 写 `docs/DDLN/Y-研发流程` 对应分册（不写仓库路径/任务号）
- **尚未定案的口径** ⇒ 写 `$TAO_ROOT/knowledge/discussing.md`「规则修订待办」；**不另建 `feedback_*.md`**，细节进运行期日志目录

**D. 知识库文件**（`$TAO_ROOT/knowledge/`）
- 若任务包含新的技术结论，检查知识库是否需要新增章节
- 知识库更新较重，若结论确定才写；若还有后续验证，先写 memory 即可

**E. 任务台账（`milestones.md`）**
- 若任务对仓库代码有实质改动，在 `$TAO_ROOT/knowledge/milestones.md` 的**三分表**（**表位置即状态**，无状态列）中维护该任务行：「待开始（未开工）」`| 编号 | 预估时间 | 一句改动 |`、「进行中（已派单：待开始 / 待验收 / 待返工）」`| 编号 | 派单时间 | 预估时间 | 一句改动 |`、「已验证」`| 编号 | 完成时间 | 一句改动 |`；**派单即**把行从「待开始」移入「进行中」并填派单时间（`YYYY-MM-DD HH:MM`；`待开始` 状态留「进行中」表表示已派单、实现中）；任务状态变化时把行**移到**对应表（`待验收`/`待返工` 留在进行中；`已验证` → 已验证并填完成时间 `YYYY-MM-DD HH:MM`，不带 `（登记）`）；**每格单行**（不换行），一句改动只留摘要，**细节指针到任务书**；无对应行则追加

| 有新发现 | 推翻旧结论 | 操作 |
|---------|----------|------|
| 是 | 否 | 追加到现有 memory 文件 |
| 是 | 是 | 更新现有记录，标注旧结论已过时 |
| 否（复现已知结论） | — | 无需写 memory，告知用户 |
| 纯调研、无决策 | — | 视内容决定：若有可复用的技术细节则写知识库 |

### 4. 执行更新（必须在讨论之前完成）

**无论用户是否附加"讨论"参数，memory/MD 更新必须先执行，不能跳过。**
"讨论"是在更新完成后额外进行的，不是替代更新。

直接更新文件，**不要等用户确认**。更新后列出修改了哪些文件、改了什么，再进行讨论。

若改动较多（超过 3 个文件），先列出清单让用户确认再写。

### 5. 收尾提交（分支 → 落地 master → push；2026-10-06 起）

见 `AGENTS.md`「任务收尾·分支—提交—push」（**单一真源**）；本步骤只列项目侧要点：

- 确认任务书 `**状态**` 已是 `已验证`；由主会话将本任务**开工分支** `git merge --squash <branch> && git commit`（信息含任务编号 + 「已验证」）**一次性落地 `master`**，随后删分支。
- **本次关闭/新增 issue ⇒ 重跑计数基线**（`ISS-m20-058`）：`python3 tools/infra/check_issues.py --update` 后随改动一起提交（`manifests/issues-counts.lock.toml`）；合并冲突时按**合并后**台账重算（口径见 `docs/Process-07 §5a`）。
- **合并即重放（共享源树不变量）**：落地 `master` 后，对本次改过 `components/<c>/patches` 的组件逐个跑 `tools/infra/replay_source.sh <c>`，让共享 `.work/source/<c>` 收敛到新补丁集；重放失败不继续收尾（不得让共享树停在「二进制对、补丁不对」）。
- 再 `git push`（FF，本任务提交已落地）；**只推送本任务的提交**；**已 push 的提交不得改写历史**（只能追加）。
- push 前核对 `git show --stat` 的文件集与任务书「修改文件」声明一致（可复用 architect 的审核结论）。
- 收尾最后核对：**已按队列派出下一件，或说明为何停**（队列续链归主会话，见 `AGENTS.md`「命令与任务执行纪律」）。
- **清理任务目录**：状态 `已验证` 且分支已合入后，确认证据/日志已复制到主工作树 `.work/evidence`、`.work/log`，再删除任务 worktree 内 `.work/` 与 `/tmp/opencode/<任务ID>/`；共享 `.work/source`、`.work/build` 不得删除，任务不得各建一套。收尾再跑一次 `make clean-stale-tmp`（dry-run 看候选）与 `make clean-stale-tmp APPLY=1`；并检查 `*.inj-bak` 与孤儿模拟器进程（只看自己的 PID/进程组）。
- **清理后门控**：`make check-temp-dirs check-private-dirs` 必须绿——两者在 L1 **只报告不删除**，残留仍在就说明收尾没删干净；新写 `.work/log/` 文件名同时受 `check-run-artifacts` 约束（`<任务号>-<用途>.(log|json|txt)` 或 `check-<name>.log`）。

## 注意

- `$TAO_ROOT/knowledge/MEMORY.md` 为**纯指针页**（≤20 行）；**只做导航**，任何事实以真源为准、不写入（复制必漂移）
- 知识库章节号从现有最大章节号 +1 递增
- 不写代码细节进 memory（代码在仓库里，memory 只写结论和规律）
- 不写临时路径、临时文件名进 memory
- 任务文件**只允许**更新 `**状态**` 字段（`待验收`→`已验证`；判 Needs Revision 时→`待返工`）；**不得改写**完成区与审阅记录的既有内容（须追加者只追加）。
