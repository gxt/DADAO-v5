# m24-infra-008: 删除 containers/ 与开发容器目标

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-12：`containers` 目录可以删除。现目录只有 `containers/.gitkeep` 与 `containers/dev/Dockerfile`，被 `Makefile` 的 `docker-image`/`docker-shell` 与 `docs/repository-layout.md` 引用；开发实际都在主控机 native 路径，容器定义已无入口。

## 目标 / 范围

1. 删除 `containers/` 整个目录（含 `.gitkeep`、`dev/Dockerfile`）。
2. `Makefile`：删 `docker-image`、`docker-shell` 两个目标、`.PHONY` 条目、帮助文本、`DOCKER_TAG` 变量（确认无其它引用）。
3. `docs/repository-layout.md`：删 `containers/` 行；全仓非归档文档/脚本 grep `containers/`、`docker-image`、`docker-shell`、`DOCKER_TAG` 应为 0（`.tao/archive/**` 历史不改）。
4. `tools/infra/doctor.py` 原样保留（它只探测 docker 可用性，不依赖该目录）。
5. 不改 `.gitignore`、其它 Makefile 目标、CI/脚本。

## 验收标准

1. `git status` 显示 `containers/` 两个文件删除 + Makefile/docs 修改；无其它改动。
2. `make -n docker-image`、`make -n docker-shell` 均 `No rule to make target`（rc=2）。
3. 全仓（除 `.tao/archive/**`）grep `containers/|docker-image|docker-shell|DOCKER_TAG` = 0。
4. `make doctor` rc=0（docker 缺失时仍按 native 路径 PASS，行为不变）。
5. `make check` rc=0（`check-root-entries`/`check-dirs`/`check-manifests-guard` 绿）。
6. 证据脚本写「运行期证据目录内的 `run.sh`」：删除前后 grep/`make -n` 对比、主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `containers/**`（删除）、`Makefile`、`docs/repository-layout.md`、本任务书。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` rc=0，全项 PASS（A–K：目录/历史删除、引用、`make -n`、doctor、check、变更集、主工作树、四组注入 H/I/J/K）；`make check` rc=0（22:05 时点；22:13 后因并发 m22-chipyard worktree 未入台账而红，见审阅记录）；`make doctor` rc=0（native 路径 PASS）。
**修改文件**：`Makefile`（删 `DOCKER_TAG`、两目标、`.PHONY` 条目、两行帮助）；`docs/repository-layout.md`（删 `containers/` 行）；删除 `containers/.gitkeep`、`containers/dev/Dockerfile`；本任务书。
**验收结果**：A 段按提交态无关口径：目录不存在、`git diff --name-status $BASE HEAD -- containers` 恰 2 条 `D`、`git ls-tree -r HEAD --name-only containers` 空；`make -n docker-image`/`docker-shell` 均 `No rule to make target`（rc=2）；`.tao` 外引用 0 行，`.tao` 内任务书 15 行 + 台账 1 行（脚本 B 段现场统计并断言仅这两处路径）；变更集与白名单逐行相同（5 项）；主工作树执行 rc=2；注入 4 组（H/I/J/K）均「注入→FAIL→还原→回绿」：文档重加 `containers/` 引用（grep 1 行）、Makefile 重加 `docker-shell` 目标（`make -n` rc=0）、临时重建 `containers/.gitkeep`（目录存在判据变红）、临时克隆中恢复 `containers/` 并提交（D 计数 0、HEAD 树 2 条）；各组均做 md5 还原对账。
**新发现/坑**：① 「全仓除归档 grep=0」不可达——任务书自身与 `milestones-m24.md` 台账行按设计保留被删名（台账只由主会话写），证据脚本口径定为 `.tao` 外 0、`.tao` 内仅这两处记录面；② 删除已提交后 `git ls-files --deleted` 恒 0，判删除须对 `$BASE..HEAD` 取 `--name-status` 并对 HEAD 树取 `ls-tree`，不得依赖未提交态；③ `check-patch-tree` 断言⑥/⑨读共享源树，分支基线落后于 master 时必红（本任务前后遇 gem5/chipyard 两次重导出），须先同步 master 再跑 L1，且用主工作树同刻同目标结果区分归因。
**遗留问题**：① `make check` 在 22:13 后因并发 `m22-chipyard-007/014` worktree 未入台账而红（错误集与 BASE 逐行相同、本任务未改台账），待其同步后复跑；② `WIP:` 提交由 architect 按提交权创建（engineer 不提交）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `containers-tracked-deletions` 首版用 `git ls-files containers` 期望 0，未 stage 时恒为 2 ⇒ 断言不可达 PASS | ✅已修 | 改判 `git ls-files --deleted containers` = 2，工作树侧用 `[ ! -e containers ]` | 证据脚本 A 段两条 PASS |
| `.tao` 扫描未排除 `archive`，历史文件产生 120 行噪声、掩盖真实残留 | ✅已修 | `scan_tao` 加 `':!.tao/archive'` 路径排除 | `.tao` 内仅任务书/台账命中，allowlist 断言 PASS |
| 首轮完成区/自审误写进主工作树任务书（本任务 worktree 无该改动） | ✅已修 | 用 worktree 原件 `cp` 回主工作树（`git status` 归零），改写落在本 worktree | 主工作树 `git status --porcelain -uall` 空；变更集含本任务书 |
| `make check` 复跑红：`check-patch-tree` gem5 116 problem（⑥/⑨） | ✅已修 | 基线过期（master 已被 m24-gem5-001 前移并重导出 gem5 补丁）；`git merge --ff-only master` 快进同步 | 复跑 `make check` rc=0，证据脚本全项 PASS |
| 注入阶段与默认段共用目录/文件名 | ✅已修 | 注入段独立 phase 目录（`-inj/run1`）与独立 basename | 注入/还原各 1 份日志，默认段现场保留 |
| `make doctor` 仍打印 container/docker 探测行 | ❌不修 | 任务要求 `tools/infra/doctor.py` 原样保留；其只探测 docker 可用性、不依赖已删目录 | `make doctor` rc=0，PASS 判据仍为 native 路径 |

#### 第 1 轮 reviewer 验收

**重跑（HEAD=`3255f6d5832ba30ccd70642cb1f979db6f6ff32e`，BASE=`4701dcec2e97da90044a19ea3c5c42539a4f4277`，全部本人执行，不采信完成区）**
- `git show --stat 3255f6d5832ba30ccd70642cb1f979db6f6ff32e` = 5 项（M 本任务书 / Makefile / `docs/repository-layout.md`，D `containers/.gitkeep` / `containers/dev/Dockerfile`）；变更集（未提交 ∪ `BASE..HEAD`）实测同为这 5 项，`git status --porcelain -uall` 空，三文件 md5 与验收前快照一致 ⇒ 无越界改动。
- `make -n docker-image` → `No rule to make target 'docker-image'. Stop.` rc=2；`docker-shell` 同 rc=2。`DOCKER_TAG` 全仓命中 5 行（`.tao/archive` 1 + 本任务书 4），`.tao` 外 `git grep -nE 'containers/|docker-image|docker-shell|DOCKER_TAG' -- . ':!.tao'` = 0 行 rc=1；`.tao` 内（排除 archive）12 行 = 本任务书 11 + `milestones-m24.md` 1，均记录面。
- `make doctor` rc=0（`doctor: PASS (native build path available)`）。`[ ! -e containers ]` rc=0；`containers/` 目录不存在。
- **运行期证据目录内的 `run.sh`：rc=1，`RESULT: FAIL`** —— `[FAIL] containers-tracked-deletions: expected=2 actual=0`、`[FAIL] make-check-rc: expected=0 actual=2`；其余 16 条 PASS（B/C/D/F/G 段 + H/I 两组「注入→FAIL→还原→回绿」，含独立 phase 目录、md5 还原校验）。
- 主工作树拒跑（脚本 G 段，本轮唯一一次）：`refusing to run in the main worktree`，rc=2。脚本以 cwd 推根并比对 `git worktree list` 首项 ✓。
- **本人独立注入**（非采信脚本）：`cp` 备份 Makefile（md5 `9f8cb6bd31c4cfaad55c252e00a5fde2`）→ 追加 `docker-shell:` 目标 → `make -n docker-shell` rc=0（FAIL 路径可达）→ `cp` 还原 → md5 回等 → rc=2。
- `make check` rc=2：`check-patch-tree: 3 problem(s)`（chipyard ⑨×2 + ⑥×1，`WumingConfigs.scala`/`DadaoConfigs.scala`），其后约 70 个检查（含任务书点名的 `check-dirs`/`check-root-entries`/`check-manifests-guard`）未执行。**基线同红**：在 BASE 临时树跑同一目标得**逐行相同**的 3 条 assertion、rc=2；master tip 同一目标 rc=0 ⇒ 与本任务改动无关。根因 = master 于本 HEAD 之后前移（`f2c01e2e865618644d7dbef6e9228afe7528451a` 重导出 chipyard 补丁），本分支基线过期且已分叉（`git merge-base --is-ancestor master HEAD` rc=1）。

**约束核验**：只改上述 5 项 ✓；未动 `.gitignore`/其它 Makefile 目标/CI ✓；`tools/infra/doctor.py` 原样保留 ✓；证据脚本注入段用独立 phase 目录 ✓；`**状态**` 仍为「待验收」（终态由主会话改）。

**判决：Needs Revision**
1. **证据脚本 A 段断言与交付终态不兼容**：删除已提交进 HEAD ⇒ `git ls-files --deleted containers` 恒 0，写死的 `expected=2` 必然 FAIL（本轮 rc=1 即此因）。属「写死计数且被门控读取」⇒ 阻断。改法：换与提交状态无关的现场派生口径 —— `git diff --name-status $BASE HEAD -- containers` 恰 2 条 `D` **且** `git ls-tree -r HEAD --name-only containers` 为 0（`$BASE=$(git merge-base HEAD master)`）。
2. **验收标准 5 在验收时点不成立**：`make check` rc=2。错误集与基线逐行相同 ⇒ 判基线红，但完成区须按基线红判据补 **KNOWN-RED + issue**；口径二选一由 architect 裁定：(a) 任务分支同步 master 后重跑 `make check` 取 rc=0；(b) 修订验收标准 5 为「当前错误集与基线逐行相同」。engineer 所述 `--ff-only` 现已失效（分叉）。
3. 文档级（不阻断，architect 收尾改）：完成区称 `.tao` 内「任务书 8 行 + 台账 1 行」，实测任务书 11 行 + 台账 1 行 = 12 行（allowlist 按路径前缀豁免，断言不受影响）。
4. 待 architect 确认：HEAD 存在 `WIP:` 提交（21:07:47），而本任务约束写「不 commit」；git 身份无法区分执行主体，非 architect 本人所为则需说明。

#### 第 2 轮 reviewer 验收

**重跑（HEAD=`fc16e7466087599251de92b9b0f194d7ad8600de`，BASE=`ad3df2f8b10687505574868467775649ad564f08`，已 rebase，全部本人执行）**
- **A 段新口径（上轮阻断 1，已修）**：`git grep 'ls-files'` = 0 命中（不再依赖未提交态）；本人独立复算三条 —— `[ ! -e containers ]` rc=0、`git diff --name-status $BASE HEAD -- containers` 恰 2 条 `D`、`git ls-tree -r HEAD --name-only containers` 计数 0，全中。
- 变更集（未提交 ∪ `BASE..HEAD`）= 恰 5 项，`git status` 空；`make -n docker-image`/`docker-shell` 均 `No rule to make target` rc=2；`.tao` 外 grep = 0 行，`.tao` 内任务书 **15** + 台账 **1**（与完成区一致）；`make doctor` rc=0。
- **全量 `run.sh`：rc=1，`RESULT: FAIL`** —— 28 条 PASS、1 条 `[FAIL] make-check-rc: expected=0 actual=2`；A/B/C/D/F/G/H/I/J/K 段全 PASS（含 G 段主工作树拒跑 rc=2，本轮唯一一次）。
- **本人独立注入**（非采信脚本）：确认 `containers` 原为 ABSENT → 用 `git show <BASE>:<path>` 恢复两个文件 → `git status` 出现 2 项 untracked → 重跑 `run.sh` ⇒ `[FAIL] containers-dir-absent: expected=0 actual=1`（A 段可达 FAIL）⇒ 还原（脚本 J 段 `rm -rf containers` 清除，本人复核 ABSENT + `git status` 空）⇒ 重跑 ⇒ A 段回 PASS。
- **`make check` 本人重跑 rc=2**（上轮阻断 2）：`check-milestones-fresh` 报 2 条 —— `R1: ## 待开始（未开工）L32 m22-chipyard-007: 有 worktree 但台账在「待开始」`、`R1: m22-chipyard-014: 有 worktree 但未列入「进行中」/「已验证」表`，`结果: FAIL (2 项)`。**基线同红**：BASE 临时树跑同一目标得**逐行相同**的 2 条、rc=2；`git diff $BASE HEAD -- .tao/knowledge/` 空 ⇒ 本任务未动台账。根因 = 并发会话在本人首轮 `git worktree list`（5 项）之后新建 m22-chipyard-007/014 两个 worktree 而台账未移表，属运行期并发状态，非交付物缺陷。重试 3 次（22:13 / 22:16 / 22:18）错误集均逐行相同、rc=2，未凑绿。
- 因 make 在 `check-milestones-fresh` 处中止，其后子检查改单独跑，**均 rc=0**：`check-run-artifacts`、`check-temp-dirs`、`check-private-dirs`、`check-archive`、`check-no-residue`、`check-manifests-guard`、`check-dirs`、`check-root-entries`（含 `check-patch-tree` 已在序列内通过）。

**约束核验**：变更集仍 5 项、无越界 ✓；`doctor.py` 未动 ✓；证据脚本注入段独立 phase 目录 ✓；`**状态**` 仍「待验收」（终态由主会话改）；本人未 commit、未 push，临时树与 `/tmp` 注入痕迹已清理并 md5 对账。

**判决：Accepted**（工程师达标；architect 仍需终审并按基线红判据处置下述 KNOWN-RED）
1. 上轮阻断 1（A 段写死计数）已按建议口径修复并经本人注入验证可达 FAIL；上轮阻断 2（分支基线过期）已 rebase 解决，`check-patch-tree` 转绿。
2. **KNOWN-RED（环境，并发）**：`make check` rc=2，错误集与 BASE 逐行相同，根因是 m22-chipyard-007/014 台账未移表（主会话/该会话职责，本任务禁改台账）。请 architect 收尾时记 KNOWN-RED + issue，或等该台账同步后复跑取 rc=0。
3. 文档级（不阻断，architect 收尾改）：完成区称「注入 5 组」，脚本实际注入段为 4 组（H/I/J/K），所列第 5 项是「各组 md5 还原」（非注入）；另完成区「`run.sh` rc=0 / `make check` rc=0」是其 22:05–22:09 时点的事实（当时 m22-chipyard worktree 尚未创建），与本人 22:13 起实测的 rc=1/rc=2 不同，以本人重跑为准。

### 第 2 轮 engineer 自审（返工）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| reviewer 阻断 1：A 段 `git ls-files --deleted containers` 在删除已提交后恒 0，`expected=2` 必红 | ✅已修 | A 段改现场派生：`git diff --name-status $BASE HEAD -- containers` 恰 2 条 `D`、`git ls-tree -r HEAD --name-only containers` 空、目录不存在 | run.sh A 段 3 条 PASS；注入 J（临时重建文件）与 K（临时克隆恢复并提交）分别使目录判据、`D`/HEAD 树判据变红，还原后回绿 |
| reviewer 阻断 2：验收时点 `make check` rc=2（基线分叉） | ✅已修 | 分支已 rebase 到 master（HEAD `ce58f6292`，BASE `ad3df2f8b`），本轮重跑取 rc=0 | 证据脚本 E 段 PASS；check 日志末行 `repository checks (L1): PASS` |
| reviewer 文档项：完成区 `.tao` 行数写死 8，实测不符 | ✅已修 | 改为现场统计实测值（任务书 15 + 台账 1 = 16），并让脚本 B 段打印该计数 | 脚本输出 `tao-hits: task-book=15 ledger=1` |
| 自审：K 段首版引用未定义的 `$HEAD` 变量，被 `set -u` 中断（rc=1） | ✅已修 | 引入 `HEAD_SHA=$(git rev-parse HEAD)` 并全程使用 | 复跑 rc=0，K 段 4 条 PASS |
| reviewer 待确认：HEAD 含 `WIP:` 提交 | ⏸延后 | 非 engineer 本轮所为（主会话创建），本轮未提交 | 完成区「遗留问题」登记 |

