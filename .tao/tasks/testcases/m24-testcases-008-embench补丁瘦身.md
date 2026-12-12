# m24-testcases-008: embench-iot 补丁瘦身与任务号清理

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否（同一组件补丁集）
**预估**：1 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

`tests/tset/embench/patches/**` 是 **embench-iot 组件补丁**（`patch_dir = tests/tset/embench/patches`，4 份 patch / series 4）。`m24-testcases-007` 按「不碰组件补丁」保留，剩余 2 处任务号（`examples/dadao/README.md.patch`、`boardsupport.c.patch` 的 `+` 行）。本任务用私有源树 + `make_patch` 重导出清理，避免手改补丁。

## 目标 / 范围

1. `private_source.sh embench-iot m24-testcases-008` 建私有源树并应用补丁集。
2. 在私有源码中清任务号（2 处）+ 按 `AGENTS.md §9` 瘦身这 4 份补丁涉及的注释；生成 `.patch` 用 `make_patch` 重导出，禁手改补丁文本。
3. 不改 embench 源码逻辑、构建选项、benchmark 清单、C 代码语义。
4. 补丁改动后：`check-patch-tree` embench-iot 段 0 problem；`series` 与补丁一一对应；主会话合并后 `replay_source.sh embench-iot`；跑 `make check-tset-embench-smoke`。

## 验收标准

1. `check_task_number_refs.py --check` 对 `tests/tset/embench/patches/**` 0 命中（可用临时扫描根/局部 grep 证明，并给前后计数）。
2. `make check-patch-tree` embench-iot 段 0 problem；`check-index-blobs` rc=0。
3. `make check-tset-embench-smoke` rc=0，PASS 数与改动前一致（记录命令与计数）。
4. 语义零变化：`git diff "$BASE"..HEAD`（并入未提交）仅 4 份 `.patch` 的注释行 + 本任务书；`git diff "$BASE"..HEAD -U0`（并入未提交）无 C/构建行变化；补丁 hunk 头行数自洽。
5. 可达 FAIL：私有树临时改一处注释为代码改动 ⇒ 构建/冒烟红；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
6. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `tests/tset/embench/patches/**`、`tests/tset/embench/series`（如需）与本任务书；不碰其它 `tests/**`、`tools/`、组件源码、Makefile。
- 共享源树只读；补丁必须 `make_patch` 导出；不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：6 项全部实跑，运行期证据目录内的 `run.sh` rc=0（17/17 CHECK PASS）。
1. 任务号：旧补丁 before=2 → 新补丁 after=0；`check_task_number_refs.py` 对 `tests/tset/embench/patches/**` 0 命中。
2. `check-patch-tree`（私有源树）rc=0，embench-iot 4 patch(es) / 0 problem；`check-index-blobs` rc=0。
3. `make check-tset-embench-smoke` rc=0，PASS=38 / fail=0；私有补丁全量驱动同为 38/38（基线 38/38）。
4. 语义零变化：基线 vs 新 38 个 ELF md5 全等；`git diff -U0` 仅注释/文档行。
5. 注入反例：md5.c 改一处字序 ⇒ 驱动 rc=1、fail=2/2；`cp`+md5 还原后 rc=0、2/2。
6. 本区 ≤30 行、无运行期路径。
**修改文件**：`tests/tset/embench/patches/examples/dadao/{README.md,boardsupport.c,boardsupport.h}.patch`、`tests/tset/embench/patches/src/md5sum/md5.c.patch`、本任务书；`series` 未变。
**验收结果**：`check-patch-tree` 末行 `13 patch set(s), 536 patches OK`；`check-index-blobs` 末行 `391 new-file patch(es) OK; 145 modification patch(es) skipped`；冒烟末行 `check-tset-embench-smoke: PASS`；任务号扫描 `before=2 after=0`；ELF 清单 `n=38` 两侧 `diff` 为空。
**新发现/坑**：① `private_source.sh` 从任务 worktree 解析 `.cache/<c>.git`，worktree 无 `.cache` 软链时须先补（忽略项，不入手）。② 预合并无法改共享源树，`check-patch-tree` 必须用 `DADAO_SOURCE_ROOT` 指向私有源树才 0 problem；合并后由 `replay_source.sh` 同步。③ 补丁文件 diff 的 Markdown 正文行不带注释标记，注释行检查器须按 `.md.patch` 放行正文。
**遗留问题**：主会话合并后须 `replay_source.sh embench-iot`（共享源树仍是旧补丁，预合并的 `check-patch-tree` 只在私有源树上为绿），随后跑 L2。
**返工记录**：按 reviewer finding 将 `comment-only-diff` 改为 `"$BASE"..HEAD` 并入未提交（与 `changed-set-scope` 同源），并加 `n>0` 非空断言；补丁工作树干净时重跑 17/17 PASS（n=91），临时改一处代码行 ⇒ 该检查 rc=1（n=98），`cp`+md5 还原后回绿；验收 4 口径同步。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| README 指向不存在的 `spec/Process-01…` | ✅已修 | 改指 `docs/Process-01…` | 文件存在；`run.sh` 注释行检查 rc=0 |
| “Each trigger” 表述不准确（三钩子含 init 打点） | ✅已修 | 改 “Each of the three hooks” | 重新 `make_patch`；ELF md5 不变 |
| 证据脚本把 `.md.patch` 正文误判为代码行 | ✅已修 | 检查器按 diff 目标 `.md.patch` 放行正文 | 自检反例仍红、正例回绿 |
| 是否误改 C 语义 | ✅已验 | 仅注释行；无逻辑改动 | 基线/新 38 个 ELF md5 全等；注入反例能红 |

#### 第 1 轮 reviewer 验收

**重跑记录**（全部本人执行，仓库根；`BASE=$(git merge-base HEAD master)` = `12cac75b993c…`；HEAD `84ef86a92`，树净）

1. 文件集：`git show --stat 84ef86a92` = 5 项（4 patch + 本任务书）；`series` 在 `BASE..HEAD` 无 diff；变更集（未提交 ∪ `BASE..HEAD`）恰 = 该 5 文件，无越界。
2. 任务号：`BASE` 版 4 份补丁按现代/旧大写/pre-post 三规则 grep = 2（`TESTCASES-039t` ×2）；HEAD 版 = 0；`check_task_number_refs.py --root . --all` 对 `tests/tset/embench/patches/` HIT = 0。
3. 补丁非手改：`python3 tools/infra/make_patch.py embench-iot --source <私有树>` → `0 written, 4 unchanged`；重导出后 `git status` 空，4 patch + `series` 的 md5 与注入前备份逐个相等。
4. 运行期证据目录内的 `run.sh`（任务 worktree）rc=0、17 CHECK PASS / 0 FAIL：`base=38 new=38 fail=0/0`、ELF `n=38 rc=0`、`smoke pass=38 fail=0`、`inject-red rc=1 pass=0 fail=2`、`inject-green rc=0 pass=2`、`changed-set-scope` = 5 文件。
5. 主工作树执行同一 `run.sh` → `refusing to run in the main worktree`，rc=2（按约定仅跑 1 次）。
6. 独立注入（reviewer 自做，非 engineer 自检）：向 `patches/src/md5sum/md5.c.patch` 的 `+ msg[new_len]…` 行加 1 个代码字节（未提交）→ 同一 `run.sh` rc=1、`RESULT: FAIL`，其中 `comment-only-diff FAIL (rc=1)`、`check-patch-tree FAIL (rc=2)`；`cp`+md5 还原 → md5 与备份相等、`git status` 空 → 复跑 rc=0、17 PASS。
7. 本人直跑：`DADAO_SOURCE_ROOT=<私有树> make check-patch-tree` rc=0，末行 `13 patch set(s), 536 patches OK`、`embench-iot: 4 patch(es)`、`problem` 0 处；`make check-index-blobs` rc=0，末行 `391 new-file patch(es) OK; 145 modification patch(es) skipped`；`make check-tset-embench-smoke` rc=0，gate 计数 `pass=38 fail=0`，日志末行 `check-tset-embench-smoke: PASS`。
8. 语义与结构独立判读：`git diff $BASE..HEAD -U0 -- tests/tset/embench/patches` 共 91 行，按 `comment_only` 口径非注释/文档行 = 0；4 份补丁内层 `@@` 头行数与实际行数全等（`BASE`、`HEAD` 双侧脚本计数均一致）；无 C 逻辑、构建选项、benchmark 清单改动。
9. `make check-knowledge-refs` rc=0（本记录写入后重跑）。

**约束核验**：范围仅 4 patch + 本任务书 ✓；`series` 未变 ✓；补丁由 `make_patch` 导出、非手改 ✓；共享源树未写 ✓；补丁内无任务号/日期/人名出处装饰 ✓；完成区 13 行 ≤30 行 ✓；未 commit、未 push ✓。

**判决：Accepted**

**finding（非阻断，交 architect 收尾改）**：`run.sh` 的 `comment-only-diff` 取 `git diff -U0 -- tests/tset/embench/patches`（工作树 vs `HEAD`），交付态（已提交、树净）恒为空 ⇒ 复核重跑时该断言空转；本次注入已证其可达 FAIL（未提交代码行 ⇒ rc=1）。建议与同脚本 `changed-set-scope` 同源，改 `git diff -U0 "$BASE"..HEAD`（本任务书验收 4 的 `git diff -U0` 口径同改）。语义零变化已由 38/38 ELF md5 全等 + 第 8 条独立覆盖，不阻断。

#### 返工记录（第 1 轮 reviewer finding）

- 修改：运行期证据脚本 `comment-only-diff` 取 `git diff -U0 "$BASE"..HEAD` 并入未提交（与 `changed-set-scope` 同源），并增 `n>0` 非空断言；任务书验收 4 口径同步。
- 正例：补丁工作树干净时重跑 rc=0、17/17 CHECK PASS，`comment-only-diff n=91 rc=0`。
- 反例：临时将 `md5.c.patch` 一行改为代码 `bits_len ^ 0` ⇒ `comment-only-diff` rc=1（n=98）；`cp`+md5 还原后 md5 相等、该文件 `git status` 空，复跑 17/17 PASS。
