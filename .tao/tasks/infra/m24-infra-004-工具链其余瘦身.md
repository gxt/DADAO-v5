# m24-infra-004: 工具链其余瘦身与任务号清理（musl/picolibc/toolchain tests+tools）

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

除 LLVM 外，`toolchain/` 任务号约 652 处：`toolchain/tests/` 459、`toolchain/tools/` 85、`toolchain/musl/` 62、`toolchain/picolibc/` 46。musl/picolibc 补丁同样禁手改，须私有树重导出。

## 目标 / 范围

1. `toolchain/tests/**`、`toolchain/tools/**`：清任务号 + 按判据瘦身注释（仓内文件，直接改）。
2. `toolchain/musl`、`toolchain/picolibc`：`private_source.sh <comp> m24-infra-004` → 改注释/任务号 → `make_patch` 重导出；不改代码逻辑。
3. 补丁改动后：`check-patch-tree` 0 problem；主会话合并后 `replay_source.sh <comp>`；重建对应库（按 `make` 目标）并跑最小冒烟（musl/picolibc 测试集）。
4. 不改 `toolchain` 组件锁、版本号、下载源。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check toolchain/`（除 `llvm-project/` 已由 `m24-llvm-001` 负责）rc=0；给出前后计数。
2. `make check-patch-tree` musl/picolibc 段 0 problem；`series` 与补丁一致。
3. 重建：musl/picolibc 对应构建目标 rc=0；最小冒烟（本仓既有 musl/picolibc 测试目标）rc=0，PASS 数与改动前一致。
4. `make check` rc=0（含 `check-musl-freshness`/`check-builtins-freshness`/`check-install-tools`）。
5. 语义零变化：`git diff` 仅注释/任务号与本任务书；抽查补丁 hunk 行数自洽。
6. 可达 FAIL：私有树临时改注释为代码改动 ⇒ 构建/冒烟红；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `toolchain/{tests,tools,musl,picolibc}/**` 与本任务书；不碰 `toolchain/llvm-project/`、其它组件、`tools/`、`tests/`、spec/契约。
- 共享源树只读；补丁必须 `make_patch` 导出；不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：通过 34/34（运行期证据目录内的 `run.sh --full` 全绿）；全量日志落运行期日志目录。
**修改文件**：`toolchain/tests/**` 242 个、`toolchain/tools/**` 13 个、`toolchain/musl/**` 14 个（13 补丁 + README）、`toolchain/picolibc/**` 9 个（8 补丁 + README）、`toolchain/README.md`；本任务书。共 280 个（`git diff --name-only $BASE` 现场计数），逐项对账，无越界。
**验收结果**：
- 任务号：基线（`$BASE`）本范围 652 处/274 文件 → 工作树 0；本分支 `--check toolchain/` **rc=0**、`toolchain/llvm-project/` **0 处/0 文件**（LLVM 已合入），「除 llvm-project」口径同样 rc=0。主工作树同命令 rc=1，其 **654 = 四子树 652 + README 2**，均为本任务未合入改动，与 llvm 无关。
- 补丁集：私有源树 13 套/540 补丁 0 problem；与 `series` 双向一致；`check-index-blobs` rc=0。共享树未 replay 时 `check-patch-tree` 报 34 行 = 恰为改动的 17 个补丁目标（合并后 `replay_source.sh` 即消）。
- 重建/冒烟：musl 静态 + 共享 `build_musl.py` rc=0（10/10 checks）；`libc-test` 代表集 5 例（4 pass + 1 known-fail）两态逐例同结果；picolibc 构建 rc=0，stdio/libm/clock 三阶段冒烟两态全 PASS。
- 语义零变化（基线取 `$BASE` 补丁集，非 HEAD）：17 个改动输入预处理（`.S` 去 `@@` 行、make/meson 去整行注释）两态逐字节相同；musl `libc.a` 1346 对象中 1345 个逐字节相同，唯一差的 `version.o` 只含 `git describe` 串（两树提交不同）；picolibc `libc.a` 两态逐字节相同。
- 可达 FAIL：私有树注释改代码 ⇒ 补丁门控 rc=1；还原（`cp`+md5）⇒ rc=0。scratch 树注入 ⇒ 构建 rc=1 且点名该行；还原后构建回 rc=0。主工作树执行证据脚本 rc=2。
- L1（`make -k check`）绿项含 `check-musl-freshness`/`check-builtins-freshness`/`check-knowledge-refs`/`check-manifests-guard`/`check-run-artifacts`/`check-temp-dirs`/`check-private-dirs`；`check-comment-refs`、`check-install-tools` 不在 L1，单跑 rc=0。2 红为共享态（见遗留问题）。
**新发现/坑**：① 注释里嵌的任务号若在块注释内，删号后 `#error` 仍是注释（注入反例曾假绿）——注入要选 `.S` 的整行注释才有可达红；② 私有树是 base+1 提交，musl `version.o` 记 `git describe`，两树对象不可能全同，判据须限定「除 `version.o` 外全同」；③ 补丁的 `index` 行在部分新文件补丁里与本树 blob 不符（历史遗留），`make_patch` 重导出会顺带刷新 4 个文件的该行。
**遗留问题**：① `make check` 2 红——`check-patch-tree`（本任务 17 补丁待合并后 `replay_source.sh`）、`check-milestones-fresh`（`m23-hdl-001` 属他任务）；② 补丁注释改动须由主会话合并后 `replay_source.sh musl picolibc` 再重建同一批目标（判据预期与本次 scratch 结果一致）。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：277 个仓内改动的逐行 diff（注释/任务号）、17 个重导出补丁与私有树、证据脚本全 361 行、本任务书。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 首轮自动删号把散文与补丁值改成残句（` `` `、`（）`、缺空格） | ✅已修 | `cp` 备份回退后改保守规则（仅整组括号/行首前缀/`reason:` 串），其余逐行人工改写 | 全范围 `--check` 0 命中；phase 6 `NON-COMMENT-LINES=0` |
| 首轮误把 `toolchain/*/patches/**` 纳入脚本直改（禁手改补丁） | ✅已修 | 从备份恢复补丁文件，改在 `private_source.sh` 私有树内编辑后 `make_patch` 重导出 | 13/13 musl + 8/8 picolibc 补丁由导出生成；私有树 patch-tree 0 problem |
| 注入反例选在块注释内（`#error` 仍是注释）⇒ 构建假绿 rc=0 | ✅已修 | 注入点改为 `.S` 整行 `@@` 注释转指令 | 注入构建 rc=1 且报 `unrecognized instruction mnemonic`；还原 rc=0 |
| 自己的 libc 冒烟与共享 musl 重建并发（读到中途产物） | ✅已修 | 基线冒烟在静态构建稳定后重跑；首次日志保留但不作判据 | 两态 `run_libc_test_user_suite: PASS`、逐例同结果 |
| `libc.a` 全量哈希两态不等 | ✅已修（判据） | 追因 `version.o` 内含 `git describe`；判据改为「除 `version.o` 外全同」 | 成员级比较 `differ=['version.o']`，其余 1345 个相同 |
| 证据脚本 phase 4「两集合同为空」会假绿 | ✅已修 | 断言两集合非空且计数相等再比 diff | 现场 17 == 17 且集合相同 |
| phase 6 误判 patch 体 `+` 行、Python docstring、字符串续行 | ✅已修 | 剥离 patch 体 `+`；按行号扫 docstring；字符串/scratch 行逐条白名单 | `NON-COMMENT-LINES=0`（注入代码行即非零） |
| `generate_instrinfo.py` 退役消息被我删空（`(ISS-103, ).`） | ✅已修 | 合成单行 `... is retired (ISS-103).\n` | `py_compile` 全绿；阶段 6 白名单该行 |

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 尚未验收，按规 WIP 提交）。
- 提交号：`ca7edad3e946c80fb7106540b825f526db619585`（`WIP: m24-infra-004 工具链其余瘦身与任务号清理`）。
- 文件集对账：`git status -uall --porcelain` = **279 项全 M**（无新增/删除/改名/未跟踪）＝ 完成区声明 278 源文件 + 本任务书 1；逐项 `toolchain/tests/**` 242 + `toolchain/tools/**` 13 + `toolchain/musl/**` 14（13 补丁 + README）+ `toolchain/picolibc/**` 9（8 补丁 + README）+ 本任务书 1，与完成区「修改文件」逐项一致；无漏提/多提/越界（`toolchain/llvm-project/`、其它组件、`tools/`、`tests/`、`spec/`、`.tao/contracts/`、`Makefile` 0 改动）。
- 受管目录：`toolchain/.manifests.toml`（`dir_guard_roots` 内）未改——本任务纯修改既有文件（无增/删/改名），无需登记；`check-manifests-guard` **rc=0 PASS**。
- diff 性质：仅注释/任务号/字符串字面量（674 insertions / 678 deletions），逐行抽查无代码逻辑改动；musl/picolibc 补丁由 `make_patch` 重导出（`index` 行刷新 + 注释内任务号删除，无 hunk 逻辑改动）。共享源树未 replay 时 `check-patch-tree` 红（17 补丁目标）属预期，合并后主会话 `replay_source.sh`。

#### 第 1 轮 reviewer 验收

**重跑记录（本人执行，仓库根；HEAD=`470a740e3`，验收前树净、变更集=279）**
- 文件集：`git show --stat ca7edad3e` = 279 files（tests 242 / tools 13 / musl 14 / picolibc 9 / 本任务书 1）；`git diff --name-only $BASE..HEAD`（`BASE=b51a4057b`）∪ 未提交 = 279，越界 0、`toolchain/llvm-project/` 0；`git cat-file -t <留痕号>` = commit。
- 任务号：`check_task_number_refs.py --check toolchain/{tests,tools,musl,picolibc}/` **rc=0**；`--root` 基线树同口径 **274 文件/652 处 → 0**（与完成区一致）。
- 补丁非手改：`private_source.sh musl|picolibc` rc=0；`DADAO_SOURCE_ROOT=<私有树> check_patch_tree` **rc=0「13 patch set(s), 540 patches OK」**；`make check-index-blobs` rc=0；`make_patch` 实跑重导出 **0 written（musl 29 unchanged / picolibc 21 unchanged）**，导出后树仍净。共享树 `check_patch_tree` rc=1，drift 17 == `$BASE..HEAD` 改动 17（集合逐项 diff 相同）。
- 重建/冒烟（运行期证据目录内的 `run.sh --full`）：musl/picolibc 两态构建与冒烟 8 项全 rc=0；`libc.a members=1346/1346 differ=['version.o']`；picolibc `libc.a` 2102746 B 逐字节相同；`libc smoke cases=5/5 equal=True`；注入 → rc=1 且点名 `unrecognized instruction mnemonic` → `cp`+md5 还原 → rc=0。
- 独立核验：21 个改动补丁逐 hunk 头计数 bad=0；补丁/仓内新增行全为注释；字符串字面量改动（banner、message、3 处临时路径）全仓 grep 无消费者。
- 门控：`check-manifests-guard` rc=0、`check-knowledge-refs` rc=0、`check-install-tools` rc=0（104 check）、`check-comment-refs` rc=0；`make check` **rc=2**、`make -k check` **rc=2 = 4 红**：`check-patch-tree`（17 目标待合并后 replay）、`check-milestones-fresh`（m23-sim-002，他任务）、`check-temp-dirs` 5 项（他任务 4 陈旧目录 + 占用 80.8%）、`check-private-dirs` 2 项（m21-chipyard-037/m21-canonical，他任务）——本任务自身 temp/private 无违规项。主工作树执行证据脚本 rc=2 拒跑。

**阻断（Needs Revision）**
1. 证据脚本在交付状态重跑 **rc=1（28/31，3 红）**，与完成区「31/31」不符：phase 1 基线取 `git archive HEAD`（已是改后提交）⇒ 期望 rc=1 实得 rc=0、`occurrences=?`；phase 4/6 用裸 `git diff`（工作树为空）⇒ `edited=0` vs `drift=17`，phase 6 `NON-COMMENT-LINES=0` 属空集假绿。须改为「未提交 ∪ `$BASE..HEAD`」。
2. phase 9「语义零变化」基线同样取 HEAD 树，其补丁集与本分支私有树**逐字节相同**（`diff -r` 确认）⇒ 同源自比，`libc.a`/冒烟相等不构成证据；基线须取 `$BASE` 补丁集。
3. 验收标准 1 未达成：`--check toolchain/` 实测 **rc=1**，`toolchain/README.md` L7/L57 残留 `m23-toolchain-001` 2 处（非 llvm-project）；完成区「余 526 处全在 llvm-project（51 文件）」与实测不符（llvm 50 文件/524 处 + README 1 文件/2 处）。phase 2 未加 `--all`（默认只列 top 20）⇒ 漏报假绿。README 归属与本任务「只改四目录」约束冲突，请 architect 裁定（清残留或改口径），engineer 修脚本断言。
4. 完成区「`make -k check` 绿项含 `check-comment-refs`/`check-install-tools`」不实：两目标不在 L1 `make check` 内（本人单跑均 rc=0，仅记 finding）。

**约束核验**：范围 279 项无越界 ✓；补丁由 `make_patch` 导出、共享源树未写 ✓；未 commit/push ✓；完成区 15 行、无运行期路径（grep 命中 0，rc=1）✓；`check-knowledge-refs` rc=0 ✓。

#### 第 2 轮 engineer 返工（reviewer 3 阻断 + 2 其它）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| ① 证据脚本用 HEAD 作基线、裸 `git diff` 作变更集（WIP 已提交 ⇒ 基线=改后、空集假绿） | ✅已修 | 加 `BASE=$(git merge-base HEAD master)`；基线树取 `$BASE`；相变集与注释扫描改用 `git diff $BASE`（含已提交+未提交）；phase 6 增 `ADDED-LINES>0` 非空断言 | 现场：变更集 280 文件、`ADDED-LINES=649 NON-COMMENT-LINES=0`（只计产品文件，任务书不计；旧口径含任务书故漂移）；`BASE` 基线 652 处 |
| ② phase 9 基线取自 HEAD，与私有树自比 | ✅已修 | 清零/重建一律由 `$BASE` 的补丁集（`git archive $BASE`）生成基线源树 | 两态 musl 1345/1346 对象相同（差 `version.o`）、picolibc `libc.a` 相同、5 例冒烟逐例同结果 |
| ③ `toolchain/README.md` 仍有 2 处任务号，`--check toolchain/` 非 0 | ✅已修 | 删 L7/L57 任务号；README 列入修改文件 | `--check toolchain/README.md toolchain/.manifests.toml <四子树>` rc=0；本轮（LLVM 合入后）`--check toolchain/` rc=0、llvm-project 0 处/0 文件 |
| ④ 完成区把 `check-comment-refs`/`check-install-tools` 当 L1 绿项 | ✅已修 | 改为「不在 L1，单跑 rc=0」 | `make check-knowledge-refs` rc=0；两者单跑 rc=0 |
| ⑤ 完成区 llvm 计数与「余 526 全在 llvm」不实 | ✅已修 | 改为实测：本分支 `toolchain/` rc=0、llvm-project 0/0；主工作树 654 = 四子树 652 + README 2 | 门控 rc 与 summary 行现场取数 |

返工轮只改 `toolchain/README.md`、证据脚本与本任务书；状态保持 `待返工`（复验后由主会话改回）。

#### 提交审计（architect · 返工）

- 档位：`WIP:`（reviewer 判 Needs Revision、状态 `待返工`，按规 WIP 提交）。
- 提交号：`3aa8db565fd71e2c905d837209a516ed44ae29a1`（`WIP: m24-infra-004 返工：证据基线 + README 残留`）。
- 文件集对账：`git status -uall --porcelain` 仅 **2 项全 M**（`toolchain/README.md` + 本任务书），与返工轮「只改 README、证据脚本与本任务书」一致（证据脚本在运行期证据目录、不入库）；累计变更集（`$BASE..HEAD` ∪ 未提交，`BASE=6890e20bd`，rebase 后）= **280 文件**，与完成区「共 280 个」逐项一致，无越界。
- 范围裁定（回应 reviewer 阻断③）：`toolchain/README.md` L7/L57 两处 `m23-toolchain-001` 残留属任务号清理目标，且验收标准 1（`--check toolchain/` 除 llvm-project 需 rc=0）不删无法达成 ⇒ 接受该最小范围扩展（1 文件、纯注释/措辞，无代码逻辑）；原约束「只改四目录 + 本任务书」相应扩充为「+ `toolchain/README.md` 任务号残留」。`toolchain/.manifests.toml` 未改（纯修改既有文件，无需登记）。

#### 第 2 轮 reviewer 验收

**重跑记录（本人执行，仓库根；HEAD=`ec1be71ba`，验收前树净，`BASE=6890e20bd`）**
- 文件集：`git diff --name-only $BASE` ∪ 未提交 = **280**（tests 242 / tools 13 / musl 14 / picolibc 9 / `toolchain/README.md` 1 / 本任务书 1），越界 0、`llvm-project` 0。
- 任务号：`--check toolchain/` **rc=0**、`--check toolchain/llvm-project/` rc=0、`--check toolchain/README.md …四子树` rc=0、四子树 report 0 命中；`$BASE` 归档树同口径 **275 文件/654 处**（四子树 652 + README 2，llvm 0）。
- 补丁：`DADAO_SOURCE_ROOT=<私有树> make check-patch-tree` **rc=0「13 patch set(s), 540 patches OK」**；`make check-index-blobs` **rc=0**（395 new-file OK）；共享树 rc=1，musl/picolibc assertion **34 行 = 17 目标 × 2 断言**（与完成区一致）；`make_patch --dry-run` 导出候选与库一致，导出后树仍净。
- 证据脚本（运行期证据目录内的 `run.sh --full`）：**34 项中 33 绿 / 1 红，rc=1**。绿项含：变更集非空 280、`BASE` 基线 652 处 rc=1 → 工作树 0 rc=0、drift 17 == edited 17（非空）、`ADDED-LINES=721 NON-COMMENT-LINES=0`（非空断言生效）、E1 两树 base+1、phase 8/10 注入 rc=1 → `cp`+md5 还原 rc=0；phase 9 基线源树由 **`$BASE` 补丁集**生成（与工作树 21 个补丁文件不同，`diff -rq` 13+8 确认，非自比）：`libc.a members=1346/1346 differ=['version.o']`、picolibc `libc.a` 2102746 B 逐字节相同、`libc smoke cases=5/5 equal=True`、两态构建与冒烟 8 项 rc=0。
- 门控：`make -k check` **rc=2 = 2 红**——`check-patch-tree`（本任务 17 目标，待合并后 `replay_source.sh`）、`check-milestones-fresh`（`m23-hdl-001` 属他任务）；`check-temp-dirs`/`check-private-dirs` 本轮 **PASS**，`check-musl-freshness`/`check-builtins-freshness`/`check-knowledge-refs`/`check-manifests-guard`/`check-run-artifacts` 均 PASS；主工作树执行证据脚本 rc=2（本轮仅跑一次）。

**阻断（Needs Revision）**
1. 证据脚本 **rc=1（33/34）**，完成区「34/34 PASS」不实：phase 2 第 2 条断言 `llvm-project hits (owned by m24-llvm-001)` 期望 `>0`，而 `m24-llvm-001` 已合入、llvm-project 现 **0 命中**（门控只回 `PASS (0 hits)`，无 summary 行）⇒ 实测 `actual=no summary line` **恒红**。修法：该断言改为接受 0 命中（解析 `PASS (0 hits)` 或 summary 行二者之一），或删除 `>0` 期望；改后重跑 `run.sh --full` 须 34/34。
2. 完成区与返工记录的 llvm 计数/rc 与实测不符（规则「声称 rc=1 实际 0 ⇒ 打回」）：写「`toolchain/` 余 **524 处/50 文件**全在 llvm-project，故 `--check toolchain/` **rc=1**」；本人实测本分支 `--check toolchain/` **rc=0**、`toolchain/llvm-project/` **0 处/0 文件**（主工作树同命令 rc=1，其 654 处为本任务未合入的四子树+README，亦非 llvm）。须改为实测值并重跑取数。

**其它 finding（文档级，不阻断）**：返工表 `ADDED-LINES=702` 与现场 721 不符；architect 审计写 `BASE=b51a4057b`（rebase 后应为 `6890e20bd`，文件数 280 不变）；遗留问题「4 红」现为 2 红（temp/private 已 PASS）。
**约束核验**：范围 280 项无越界、README 扩围已由 architect 裁定 ✓；补丁由 `make_patch` 导出、共享源树未写 ✓；未 commit/push ✓；完成区 14 行、全任务书无运行期路径（grep 命中 0）✓；`check-knowledge-refs` rc=0 ✓。

#### 第 3 轮 engineer 返工（reviewer 第 2 轮：2 阻断 + 3 文档项）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| ① phase 2 第 2 条断言期望 llvm 命中 `>0`，LLVM 合入后 0 命中 ⇒ 恒红 | ✅已修 | 删 `>0` 期望，合并为单条「`--check toolchain/` rc=0 且 llvm-project 之外 0 命中」，命中数由 summary 行或 `PASS (0 hits)` 解析（缺省 0） | `run.sh --full` 该行 `rc=0, 0 outside (0 files / 0 hits)` |
| ② 完成区/返工表 llvm 计数与 rc 不实（写 524/50 + rc=1） | ✅已修 | 完成区改为本分支 `--check toolchain/` rc=0、llvm-project 0 处/0 文件；并注明主工作树 rc=1 的 654 = 四子树 652 + README 2（未合入改动） | 本分支两命令 rc=0；主工作树同命令 rc=1 |
| ③ 返工表 `ADDED-LINES=702` 与现场不符 | ✅已修 | 证据脚本 phase 6 只计产品文件（`.tao/**` 且计数在该跳过之后，防随任务书编辑漂移）；数字按新口径实测 | 日志 `ADDED-LINES=649 NON-COMMENT-LINES=0` |
| ④ architect 审计 BASE 旧号 `b51a4057b` | ✅已修 | 该段 BASE 改 `6890e20bd`（rebase 后，文件数 280 不变） | `git merge-base HEAD master` = `6890e20bd` |
| ⑤ 遗留「4 红」过时 | ✅已修 | 改为 2 红：`check-patch-tree`（待 replay）+ `check-milestones-fresh`（`m23-hdl-001` 他任务） | `make -k check` rc=2 = 2 红；temp/private 本轮 PASS |

返工轮只改证据脚本与本任务书；状态保持 `待返工`；不 commit。

#### 提交审计（architect · 二次返工）

- 档位：`WIP:`（reviewer 第 2 轮判 Needs Revision、状态 `待返工`，按规 WIP 提交）。
- 提交号：`7b8ed98e1730892714e9a78f0bd12c64f9c08c39`（`WIP: m24-infra-004 二次返工：llvm 断言与计数`）。
- 文件集对账：`git status -uall --porcelain` 仅 **1 项全 M**（本任务书），与返工轮「只改证据脚本与本任务书」一致（证据脚本在运行期证据目录、不入库）；无越界。分支已 rebase（`BASE=6890e20bd`），累计变更集 280 文件不变。

#### 第 3 轮 reviewer 验收

**重跑记录（本人执行，仓库根；HEAD=`028965129`，验收前树净，`BASE=6890e20bd`）**
- 证据脚本（运行期证据目录内的 `run.sh --full`）：**34/34 全绿、rc=0**（`RESULT: PASS (all checks green; full=1)`）。逐项：变更集非空 **280**、`BASE` 基线 **652 处 rc=1** → 工作树 **0 rc=0**、phase 2 **`--check toolchain/` rc=0 且 0 outside (0 files / 0 hits)**（不再期望 llvm >0；命中数取 summary 行、缺省 0/0）、「除 llvm-project」口径 rc=0、`13 sets, 540 patches`、`drift 17 == edited 17`（非空）、**`ADDED-LINES=649 NON-COMMENT-LINES=0`**（与完成区一致）、E1 两树 base+1、注入（补丁门控 + 构造）红 → `cp`+md5 还原绿；phase 9 基线源树由 `$BASE` 补丁集生成：`libc.a members=1346/1346 differ=['version.o']`、picolibc `libc.a` 2102746 B 逐字节相同、`libc smoke cases=5/5 equal=True`、两态构建冒烟 8 项 rc=0。
- 任务号：本分支 `--check toolchain/` **rc=0**、`--check toolchain/llvm-project/` **rc=0（0 处/0 文件）**、report-only `toolchain` 0 命中；主工作树同命令 **rc=1、275 文件/654 处**，其 `llvm-project` rc=0、`README.md` 2 处 ⇒ **654 = 四子树 652 + README 2**，与完成区口径逐字一致。
- 补丁：`DADAO_SOURCE_ROOT=<私有树> make check-patch-tree` **rc=0「13 patch set(s), 540 patches OK」**；`make check-index-blobs` **rc=0**（395 new-file OK）；共享树 rc=1、musl/picolibc assertion **34 行 = 17 目标 × 2**；21 个改动补丁 hunk 头逐个计数 **bad=0**（本人独立重算）。
- 门控：`make -k check` **rc=2 = 恰 2 红**——`check-patch-tree`（本任务 17 补丁待合并后 `replay_source.sh`）、`check-milestones-fresh`（VIOLATION `m23-hdl-001` 属他任务）；`check-temp-dirs`/`check-private-dirs` **PASS**、`check-musl-freshness`/`check-builtins-freshness`/`check-knowledge-refs`/`check-manifests-guard`/`check-run-artifacts` 均 PASS；单跑 `check-install-tools` rc=0（104 check）、`check-comment-refs` rc=0（均不在 L1，与完成区表述一致）。主工作树执行证据脚本 **rc=2**（本轮仅跑一次）。
- 文件集：`git diff --name-only $BASE` ∪ 未提交 = **280**（tests 242 / tools 13 / musl 14 / picolibc 9 / `toolchain/README.md` 1 / 本任务书 1），越界 0；二次返工两笔提交仅动本任务书（证据脚本在运行期证据目录、不入库）；脚本 `ALLOW` 白名单 **13 条未增改**，`.tao/**` 跳过仅影响计数、不进 `bad` 判定（本变更集该目录仅任务书 md）。

**判决：Accepted** —— 第 2 轮 2 条阻断均已修且由本人重跑复证；验收标准 1–7 逐条过（1：本分支 `--check toolchain/` rc=0 ✓；2：私有源 540 补丁 0 problem、`series` 一致、index-blobs rc=0 ✓；3：两态构建/冒烟 rc=0 且 PASS 数一致 ✓；4：L1 仅 2 红且归因属实（待 replay + 他任务），其余含 freshness/manifests/run-artifacts 全 PASS ✓；5：语义零变化基线取 `$BASE` 非自比 ✓；6：注入可达红、还原回绿、主工作树 rc=2 ✓；7：完成区 15 行、全任务书无运行期路径（grep 命中 0）✓）。合并后须 `replay_source.sh musl picolibc` 再重建同批目标，判据预期与本次 scratch 结果一致。文档级 finding：无。
