# m23-infra-005: `.tao/tasks/` 改为按里程碑分子目录

**模块**：infra
**项目里程碑**：M23
**依赖**：`m23-sdd-001`（在途；会改 `AGENTS.md`/`docs/**`/`.opencode/**`，且其任务书在本任务迁移范围内）
**可并行分片**：否（全仓任务书路径）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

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
