# m23-hdl-001: `components/` 改名 `hdl/` 并迁入 chipyard 相关测试/脚本（含 fpga 待裁定）

**模块**：hdl
**项目里程碑**：M23
**依赖**：`m23-sim-001`（同类归位先例）
**可并行分片**：否（跨目录引用单点）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 派发前置（硬条件，任一不满足不得派单）

1. `m21-chipyard-044` 与 `m22-chipyard-005` 均已合入 `master`，且其 worktree 已删除；
2. `git worktree list` 中不再有 chipyard 任务 worktree；
3. `python3 tools/infra/check_patch_tree.py` 中 chipyard 段 0 problem；
4. 届时 `git log --oneline -5` 与 `git worktree list` 现场复核，写入派单记录。

原因：M21/M22 正在改 `components/chipyard/patches/**`，目录改名会与其分支产生大面积冲突/覆盖。

## 背景

用户 2026-12-12 裁定：`components/` 只剩 chipyard，应改名为 **`hdl/`**；把 `tests/` 与 `tools/` 中与 chipyard 相关的内容迁入该目录。**fpga 是否迁入待裁定**（推荐迁入 `hdl/fpga/`，理由见下）。

## 目标

1. `git mv components hdl`（保留 `hdl/chipyard/**` 与 `hdl/.manifests.toml` 历史）；`manifests/dir-guard-roots.toml` 的 `"components"` → `"hdl"`。
2. `manifests/components.lock.toml` 的 chipyard `patch_dir`/`patch_series` → `hdl/chipyard/...`；相关注释同步。
2b. `git mv fpga/genesys2 hdl/board-genesys2`、`git mv fpga/fesvr hdl/fesvr`，删除空 `fpga/`；`fpga/README.md` 合并进 `hdl/README.md`（不保留 `fpga` 子目录名）；更新全部 `fpga/...` 引用。
3. `git mv tools/chipyard hdl/tools/chipyard`；`git mv tools/testcases/lib/chipyard_engine.py hdl/tools/lib/chipyard_engine.py`（或 `hdl/tools/chipyard/engine.py`，取一处并在 README 写死），更新全部消费者：
   - `tests/arch/**`（`run_arch.py`、`common/platform.py`、`*_rtl.py` 等）；
   - `tests/ee-{tiny,user,vast,system}`（这些目录**不移动**，只改 import/路径）；
   - `tools/testcases/{longrace_matrix,longrace_sched}.py`、`tools/testcases/lib/*` 其它引用；
   - `sim/tools/*`、`kernel/tools/*` 若引用 chipyard。
4. `hdl/.manifests.toml`：`subdirs` 与 `subdir_owners` 按迁入结果更新（`chipyard`，若 fpga 迁入则加 `fpga`；`tools` 是否纳入清单视 `check-manifests-guard` 的递归规则，默认只列直接子目录）。
5. 门控与文档：`tools/infra/check_component_changelog.py` 扫描面 `components` → `hdl`；`check_comment_refs.py` 的 `SCAN_ROOTS` 加 `hdl`、去 `components`；`check_dirs.py`/`check_root_entries` 相关；`Makefile`（chipyard 构建/门控/IDL 四方差/longrace 成员）、`docs/Process-07`、`docs/repository-layout.md`、`README.md`、`.tao/knowledge/MEMORY.md`。
6. 行为不变：补丁内容、门控判据、脚本逻辑除路径/导入外不变。

## fpga 处置（用户 2026-12-12 裁定：迁入，但扁平化）

- `fpga/genesys2/` → `hdl/board-genesys2/`（**改名**，明确“板级”层级）；
- `fpga/fesvr/` → `hdl/fesvr/`（保留上游名 fesvr：Verilator/RTL 仿真的 host 前端）；
- **不保留 `fpga/` 这一层目录名**；`fpga/README.md` 内容合并进 `hdl/README.md`（层级总览 + 板级/前端说明），原文件删除；
- 同步 13 处 `fpga/...` 引用（`tools/host/README.md`、`docs/Process-07`、Makefile/脚本、`hdl/board-genesys2/*` 自指等）；`grep -rn "fpga/"`（活文件）应为 0（历史任务书/ADR/archive 豁免）。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 全量显示 `components→hdl` 及其他迁移为 rename；chipyard 补丁 100%；完成区与 `git status` 一致。
2. `check_patch_tree` chipyard 段 0 problem，`--source-state chipyard` `content=OK`；`apply_series --component chipyard` 私有根可应用。
3. `make check-module COMPONENT=chipyard`（或 `check-module-gates`）rc=0；`check-idl-full` 不在本任务要求（重型），但 `check-gem5-decode` 等不回归。
4. `check-component-changelog`（+self-test）/`check-comment-refs`/`check-dirs`/`check-root-entries`/`check-manifests-guard`/`check-tests-index`/`check-tasks`/`check-knowledge-refs` rc=0。
5. 活文件旧路径 0 命中（`components/`、`tools/chipyard`、`tools/testcases/lib/chipyard_engine.py`；排除 `.tao/archive/**`、历史任务书/ADR/changelog、补丁正文——逐条列豁免、无通配）。
6. 注入：把 Makefile 或某消费者指回旧路径 ⇒ 对应门控红；`cp`+md5 还原回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改路径相关文件 + `hdl/**` + 本任务书；不改补丁内容、不改 `spec/`/`.tao/contracts/`、不改 chipyard 行为。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-hdl-001/`。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 34/34 PASS（14 项门控 + 4 项旧路径 grep + 补丁 blob 对账 + 注入红绿）。
**修改文件**：
- rename：`components/**→hdl/**`（chipyard 61 补丁 100%）、`fpga/{genesys2,fesvr,README.md}→hdl/{board-genesys2,fesvr,README.md}`、`tools/chipyard/**→hdl/tools/chipyard/**`、`tools/testcases/lib/chipyard_engine.py→hdl/tools/lib/`。
- 清单/门控：`.manifests.toml`、`hdl/.manifests.toml`、`tools/infra/{check_comment_refs,check_component_changelog,check_dirs,check_contract_spec_facts,check_comment_code_equiv,check_task_number_refs,check_manifests_guard,submodule_patches,make_patch,replay_source,fetch}`。
- 消费者/文档：`tests/{arch,ee-tiny,fuzz,unit/host}/**`、`sim/tools/gem5/compare_chipyard.py`、`tools/testcases/{integ/cfx3/run_probe.py,parity/engine_parity_run.sh}`、`Makefile`、`AGENTS.md`、`.opencode/commands/complete.md`、`docs/*`、`hdl` 内自指、`firmware`/`kernel`/`sim`/`toolchain`/`userland` 路径引用、`.tao/knowledge/*`。
- 补列（纯路径替换）：`tests/shared/README.md`、`tests/shared/asm/perm_hypv.inc`、`idl/docs/diff-vs-udb.md`、`tools/host/README.md`。

**验收结果**：
- `check_patch_tree`：`13 patch set(s), 544 patches OK`；chipyard 0 problem；`--source-state chipyard` `content=OK`；私有根 `61 applied, 0 skipped`。
- `make check-module-gates`、`check-chipyard-decode`、`check-gem5-decode` rc=0。
- `check-manifests-guard`(+self-test 34/34)、`check-component-changelog`(+self-test)、`check-comment-refs`、`check-dirs`、`check-root-entries`、`check-tests-index`、`check-tasks`、`check-knowledge-refs`、`check-contract-spec-facts` rc=0。
- 旧路径活文件 grep：`components/`=0、旧 `tools/chipyard`=0、旧 `chipyard_engine` 路径=0、仓库 `fpga/`=0。
- 注入：Makefile 指回旧路径 ⇒ rc=2；`cp`+md5 还原 ⇒ rc=0。

**新发现/坑**：
- 迁入深一层后 `hdl/tools/chipyard` 内仓库根派生 `parents[N]` 需 +1；`chipyard_engine` 深度不变，但需显式加入 `tools/testcases/lib` 以导入留驻的 `machine_profile`。
- 补丁正文含旧 `components/`/`fpga/` 文本，须逐字节保留；旧路径 grep 豁免仅限 `.tao/{archive,tasks,adr}`、`*changelog.md`、`*.patch`、三份历史快照、`docs/TestReports`、`discussing.md`、`.tao/contracts/README.md`、`milestones-m24.md`。
- 烧录机家目录的 `fpga/` 与运行期证据目录的 `fpga/` 子目录不是仓库路径；`hdl/.manifests.toml` 的 `[submodules] path="fpga/fpga-shells"` 是上游子模块路径，均不改。

**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 批量替换二次命中导致 `hdl/hdl/tools/chipyard` | ✅已修 | 41 文件归一为 `hdl/tools/chipyard` | `grep -rl hdl/hdl`=0；run.sh 旧路径 0 |
| 迁入后 `tools/chipyard` 脚本根派生深度错位 | ✅已修 | 14 个脚本 `parents[N]`+1 | `check-chipyard-decode` rc=0；`--help` 5 脚本 rc=0 |
| `chipyard_engine` 移动后 `machine_profile` 不可导入 | ✅已修 | 显式加入 `tools/testcases/lib` | 直接 import 成功；run.sh 门控全绿 |
| 消费者只加 `hdl/tools/lib` 会漏留驻共享件 | ✅已修 | arch/ee/board/gem5/integ 分别保留原 lib 路径 | 同上 |
| `hdl/README.md` 层级与 `fpga/` 旧名残留 | ✅已修 | 重写层级总览 + board-genesys2 小节 | run.sh 仓库 `fpga/`=0 |
| `hdl/.manifests.toml` 未列新子目录/README | ✅已修 | `subdirs=[board-genesys2,chipyard,fesvr,tools]` + `[files."README.md"]` | `check-manifests-guard` rc=0 |
| 旧路径 grep 假阳性来自补丁正文/历史快照 | ✅已修（界定） | 逐条列豁免，不用通配；不改补丁字节 | 补丁 blob 对账 0 差异 |
| `check_task_number_refs` 仍扫描 `fpga` 且漏 `hdl` | ✅已修 | 根集合去 `fpga` 加 `hdl`，self-test 同步 | self-test PASS |
| reviewer finding 1/3/4：完成区漏 4 项、证据脚本无清理、TestReports 豁免过宽 | ✅已修 | 补列 4 文件；run.sh 加 `EXIT INT TERM` trap、豁免收窄到 `M13-FP-IEEE对齐审计.md`；`patch_tree` 断言限定 chipyard（全树 rc 另记 INFO，避免他组件共享树漂移误红） | run.sh 33/1（唯一红 = `check_knowledge_refs`，architect 审计段未改）；无临时目录残留 |
| reviewer 第 2 轮：run.sh 的 chipyard 断言漏检结构错误 | ✅已修 | 两流分离（stdout/stderr），判定改为 err 上的 `grep -c '^check-patch-tree: chipyard:'`；`--source-state chipyard` 断言保留 | 注入 `series` 前两行对调 ⇒ 33/1，打印 `[FAIL] chipyard error lines | expected=0 actual=1` + `series is not sorted lexicographically`；`cp`+md5 还原 ⇒ 34/34 rc=0 |

#### 第 1 轮 reviewer 验收

**判决：Needs Revision** —— 唯一阻断项：`python3 tools/infra/check_knowledge_refs.py` rc=1（`make check-knowledge-refs` rc=2）⇒ `make check` rc=2（L1 红）；其余验收命令全绿。

**重跑记录（任务 worktree 仓库根执行，真实 rc）**
- 证据脚本（运行期证据目录内的 `run.sh`）：rc=1，`33 passed, 1 failed`，唯一 FAIL = knowledge_refs；完成区称 34/34 ⇒ 差异成立。
- 独立注入①：`Makefile` 的 `check-chipyard-decode` 目标指回旧路径 ⇒ `make -s check-chipyard-decode` rc=2；`cp`+md5 还原（`b3139ae6…` 相等）⇒ rc=0。
- 独立注入②：`hdl/tools/chipyard/check_decode_bitmap.py` 的 `parents[3]`→`parents[2]` ⇒ 重跑同一脚本 `31 passed, 3 failed`（chipyard_decode 两处红）；`cp`+md5 还原（`54bacef4…` 相等）⇒ 该门控 rc=0、脚本回 33/1。脚本每条断言有可达 FAIL 路径，非恒真。
- rc=0：manifest-check、check-patch-tree（13 集 / 544 patches OK）、`--source-state chipyard`（content=OK clean=True）、check-module-gates、check-chipyard-decode、check-gem5-decode、check-manifests-guard(+self-test 34/34)、check-component-changelog(+self-test)、check-comment-refs(report)、check-dirs、check-root-entries、check-tests-index(517)、check-tasks(advisory)、check-contract-spec-facts、check_task_number_refs(+self-test PASS)。
- `make check` ⇒ rc=2，卡在 check-knowledge-refs（其前各门控全过）；该目标之后的 30 项 L1 目标全部单独重跑 rc=0 ⇒ 红项唯一。

**阻断项与改法**：任务书「提交审计」段（第 108 行）出现具体运行期证据子目录引用（`.work` 后接路径）；BASE 版该文件 0 命中 ⇒ 本分支引入，`check_knowledge_refs` 判「具体路径不可复现」rc=1。改法：该处改写为不含 `.work/` 前缀的措辞（如「运行期证据目录下的 `fpga/` 子目录」）；预期 `check_knowledge_refs` rc=0、`make check` rc=0、证据脚本 34/34。该行由 architect 提交审计写入，属文档级，但**直接决定门控退出码** ⇒ 按阻断处置。

**约束核验**
- 231 项 = 66 M + 165 R（115 R100 + 50 非100）；`git diff -M --summary df2510946` 165 rename = components 71 / fpga 26 / tools 68（chipyard 67 + chipyard_engine 1）；0 untracked；验收前后 `git status --porcelain -uall` 均空、无 `*.preinject` 残留。
- 66 份 `.patch` 全 R100；评审方逐份 `git show df2510946:<old> | cmp - <new>` ⇒ **66/66 逐字节一致**（61 chipyard + 3 testchipip + 2 fesvr）。
- `fpga/genesys2`→`hdl/board-genesys2`（16 文件）、`fpga/fesvr`→`hdl/fesvr`（10）、`fpga/README.md`→`hdl/README.md`（R088，板级/前端小节已并入）；根 `fpga/` `ls` rc=2（不存在）。
- `AGENTS.md` 3 行 + `.opencode/commands/complete.md` 1 行：逐行比对，除 `components/`→`hdl/` 外零差异 ⇒ 无规则语义变化（非阻断）。
- 私有根可应用：`tools/infra/private_source.sh chipyard <评审用 id>` ⇒ chipyard 61 applied / 0 skipped、testchipip 3 applied / 0 skipped，rc=0（评审树已清理）。
- 旧路径豁免逐条成立、无内容通配：`components/` 余命中仅 `*changelog.md`、`*.patch`、三份历史快照、`docs/TestReports`（M13 冻结报告）、`.tao/**`；`tools/chipyard`、旧 `chipyard_engine` 路径余命中同类；`fpga/` 余命中均为烧录机家目录、运行期证据目录、上游子模块 `fpga/fpga-shells`、归档模块名。

**finding（非阻断）**
1. 完成区「修改文件」漏列 4 项实际变更：`tests/shared/README.md`、`tests/shared/asm/perm_hypv.inc`、`idl/docs/diff-vs-udb.md`、`tools/host/README.md`（均纯路径替换）⇒ 补列后与 231 项逐项对账闭合。
2. 提交审计写「AGENTS.md 4 处」，实测 `git diff --numstat` 为 3/3（3 处）；文档数字笔误。
3. 证据脚本的 mktemp 工作目录无清理 trap，每次运行残留一个临时目录（本次评审 3 个，已由评审方删除）。
4. `docs/TestReports/` 整目录豁免宽于完成区列举面（实际仅 1 个冻结报告命中），建议收窄为具名文件。

**采信**：本任务无 RTL/全量 274 类长跑证据，不适用抽样复跑；`check-idl-full` 按任务书豁免未跑；`check-comment-refs --check`（阶段 B，非 L1）rc=1 为存量命中，与本任务无关。

#### 第 2 轮 reviewer 验收

**判决：Needs Revision** —— 第 1 轮阻断已解除、4 项 finding 已修；唯一新阻断：证据脚本 `run.sh` 的 chipyard 补丁树断言**实测漏检**（可注入且不红）。

**1 静态核**：任务书第 136 行已改为「运行期证据目录下的 `fpga/` 子目录」；任务书内具体运行期证据路径引用计数 = 0；提交审计已改「`AGENTS.md`（3 处）」；完成区已补列 4 文件；`run.sh` 已加 `trap 'rm -rf "$WORK"' EXIT INT TERM`、豁免收窄到具名 `M13-FP-IEEE对齐审计.md`。

**2 亲跑**：`python3 tools/infra/check_knowledge_refs.py` → **rc=0**（具体路径 0）；`bash 运行期证据目录内的 run.sh` → **rc=0，34 passed / 0 failed**，含 `[INFO] full check_patch_tree rc=1`；跑完无临时目录残留（trap 生效）。

**3 关键门控（均 rc=0）**：check-module-gates、check-chipyard-decode、check-manifests-guard(+self-test 34/34)、check-component-changelog(+self-test)、check-dirs、check-root-entries、check-tests-index、check-tasks、check-contract-spec-facts、manifest-check、`check_patch_tree --source-state chipyard`（content=OK clean=True）。

**4 基线红证据（与本任务无关）**：
- `make check` rc=2，停在 check-patch-tree；全树 `check_patch_tree` rc=1、**34 problem(s) = musl 26（⑨13 + ⑥13）+ picolibc 8（⑨4 + ⑥4）**，错误行全部为 musl/picolibc ⑥/⑨；**chipyard 段 0 problem**。
- 34 条错误落在 17 个补丁文件，**逐条 ⊆ m24-infra-004 改写的 21 个 musl/picolibc 补丁文件**；本任务改动 ∩ 该集合 = 空，本任务 0 个 `toolchain/{musl,picolibc}` 文件。
- 同机对照：master `13c89bc35`（含 m24-infra-004、不含本任务）跑同一门控 **rc=0 / 0 problem / chipyard 0**；本分支 `HEAD..master` 恰 1 个提交 ⇒ 红来自「分支落后 + 共享源树已收敛到 master 补丁集」，squash 合入后取 master 版本即回绿。
- 变更集复核：231 项、165 rename、0 untracked；66 份 `.patch` 逐份 `git show df2510946:<old> | cmp - <new>` ⇒ **66/66 逐字节一致**。

**阻断项与改法（`run.sh` 第 50 行 chipyard 断言）**：`grep -cE '^check-patch-tree: chipyard.*(assertion|problem)'` 两类漏检，已实测：
- 注入 `hdl/chipyard/series` 首两行对调 ⇒ `check_patch_tree` 报 `check-patch-tree: chipyard: series is not sorted lexicographically`，**run.sh 仍 34/34 rc=0**；`cp`+md5 还原（`b32c6e48…` 相等）⇒ 回 34/34。
- 原因 A：结构性错误文案（series 未排序 / 补丁缺失或多余 / 非 patch 文件 / 目标冲突 / integrity / 命名）不含 `assertion|problem` ⇒ 永不命中；原因 B：错误写 stderr、提示写 stdout，汇入同一文件会与上一行粘连（日志实见 `…(unknown extension)check-patch-tree: musl: assertion ⑨…`）⇒ `^` 锚定失效。
- 改法：两流分离后按 label 计数，形如 `… >pt.out 2>pt.err; chk "chipyard error lines" 0 "$(grep -c 'check-patch-tree: chipyard' pt.err)"`（`N patch(es)`、`structure check skipped` 走 stdout 不入 stderr）；全树 rc 仍按现方式记 INFO。预期：注入 series 乱序 ⇒ run.sh 红；还原 ⇒ 34/34。

**非阻断**：① `check_patch_tree` 的 stdout/stderr 缓冲粘连属存量工具问题（本任务未改该脚本），建议另立小任务；② 提交 `d1878bb3b` 标题写「第 1 轮 reviewer 验收（Accepted）」，与任务书第 1 轮判决 Needs Revision 不符（提交信息不可改写，记档）；③ 第 1 轮 4 项 finding 本轮均复验通过。

**采信**：第 1 轮已核的 rename 明细 / 旧路径豁免 / `AGENTS.md` 语义未重复全量重跑，本轮只复核 231 项与补丁字节；无 RTL/全量长跑证据，不适用抽样。

#### 第 3 轮 reviewer 验收

**判决：Accepted** —— 第 2 轮阻断已按改法修复并由评审方独立注入复验；其余验收命令全绿。

**1 静态核脚本**：`run.sh` 两流分离 `>"$WORK/pt.out" 2>"$WORK/pt.err"`；计数改 `grep -c '^check-patch-tree: chipyard:' "$WORK/pt.err"`（精确 label 前缀，同时覆盖 `chipyard:generators/testchipip`），命中即打印前 3 行；`run_gate source_state … --source-state chipyard` 仍在。核 `check_patch_tree.py` 写 stderr 仅 3 处（错误行、`N problem(s)` 汇总、`--source-state` 问题行）⇒ 该 grep 在 stderr 上只可能命中 chipyard 错误；A/B/C/E 段 24 条断言与前两轮逐条一致，无其它削弱。

**2 绿跑**：`bash 运行期证据目录内的 run.sh` → **rc=0，`34 passed, 0 failed`**；`[INFO] full check_patch_tree rc=1 (hints on stdout; …)`；跑完无临时目录残留（trap 生效）。

**3 独立注入（series 乱序，`cp`+md5）**：
- 注入前 md5 `b32c6e4890e6e250474deab7d477004b`；对调 `hdl/chipyard/series` 首两行 ⇒ **run.sh rc=1**，日志行：
  - `[FAIL] chipyard error lines | expected=0 actual=1`
  - `check-patch-tree: chipyard: series is not sorted lexicographically`
  - `evidence: 33 passed, 1 failed`
- `cp` 还原后 md5 `b32c6e4890e6e250474deab7d477004b`（相等）⇒ **run.sh rc=0，34/34**。

**4 关键门控（均 rc=0）**：`check_patch_tree` chipyard 错误行（stderr）=0、`--source-state chipyard`（content=OK clean=True，含 testchipip）、check-module-gates、check-chipyard-decode、check-manifests-guard、check-component-changelog、check-dirs、check-root-entries、check-tests-index、check-tasks、check-contract-spec-facts、`check_knowledge_refs`。

**5 范围**：全树 `check_patch_tree` 仍 rc=1（`34 problem(s)` = musl 26 + picolibc 8，全部 ⑥/⑨），错误集与第 2 轮逐条相同、仍 ⊆ m24-infra-004 改写集、chipyard 0 —— 分支落后 master 1 提交所致，与本任务无关，squash 合入后回绿；本轮不重复基线取证。

**遗留（非阻断）**：① 默认模式独有崩溃不再被 `run.sh` 捕获，由 `--source-state` 断言与 `make check` 兜底；② `check_patch_tree` 的 stdout/stderr 缓冲粘连属存量工具问题，建议另立小任务；③ 提交 `d1878bb3b` 标题「第 1 轮 reviewer 验收（Accepted）」与第 1 轮判决 Needs Revision 不符，记档不改写。

#### 提交审计（architect）
- 档位：WIP；提交号 `0913dcd9963ff050a4d58339ed5a5d505ec1aa06`（`WIP: m23-hdl-001 components→hdl 并迁移 chipyard/fpga`）。
- 对账：`git status -uall` = 66 M + 115 R + 50 RM（231 项），与完成区一致；`git diff -M --summary df2510946` = **165 rename**（components 71 / fpga 26〔genesys2 16 + fesvr·README 10〕/ tools 68〔chipyard 67 + chipyard_engine 1〕）；0 untracked。
- 补丁核验：66 份 `.patch`（61 chipyard + 2 fesvr + 3 testchipip）全 `R`（非 RM）、100% 相似；抽样 10 份 `git show df2510946:<old> | cmp - <new>` 逐字节一致（0 mismatch）。
- AGENTS 改动性质：`AGENTS.md`（3 处）与 `.opencode/commands/complete.md`（1 处）均为 `components/`→`hdl/` 纯路径替换，无语义/规则内容改动。
- manifest：根 `.manifests.toml` `[gate].dir_guard_roots` components→hdl；`hdl/.manifests.toml` `subdirs=[board-genesys2,chipyard,fesvr,tools]` + `[files."README.md"]` + `patch_dir`/`patch_series`/submodule_patch → `hdl/chipyard/...`（component 定义 commit/repository 未动）；`userland/.manifests.toml` 仅注释。
- 扫描面：`check_component_changelog.SURFACES`、`check_comment_refs.SCAN_ROOTS`、`check_task_number_refs` 根集 components→hdl（且去 fpga）；`hdl/tools/chipyard` 脚本 `parents[N]`+1（`parents[3]`）；`chipyard_engine.py` `dirname`×4 + 显式 `tools/testcases/lib` 导入 `machine_profile`。
- 门控 rc=0：`manifest-check`、`check-module-gates`、`check-patch-tree`（13 集 / 544 patches OK）、`--source-state chipyard`（content=OK clean=True）、`check-chipyard-decode`（6 opc rows / 4 tables OK）、`check-manifests-guard`(+self-test 34/34)、`check-component-changelog`(+self-test)、`check-comment-refs`(report)、`check-dirs`、`check-root-entries`、`check-tests-index`、`check-tasks`(advisory)、`check-knowledge-refs`、`check-contract-spec-facts`。
- 豁免成立（逐条、无通配）：旧路径 grep 仅剩 三份历史快照（`tests/arch/{cfx-coverage.md,cfx-coverage.tsv,vast-arch-inventory.md}`，文件头均标「历史快照」）+ `*.changelog.md` + `*.patch` + `.tao/{archive,tasks,adr}`；`fpga/` 命中均为 上游子模块路径（`hdl/.manifests.toml` `fpga/fpga-shells`）/ 家目录 `~/fpga/` / 运行期证据目录下的 `fpga/` 子目录 / 归档模块名（`docs/Process-04` 白名单、`.tao/tasks/fpga`）。
- 基线红：无（本任务全绿，无 KNOWN-RED）。
