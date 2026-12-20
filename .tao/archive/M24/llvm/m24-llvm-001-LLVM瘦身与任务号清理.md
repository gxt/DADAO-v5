# m24-llvm-001: LLVM 组件瘦身与任务号清理（toolchain/llvm-project）

**模块**：llvm
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否（同一组件补丁集）
**预估**：6–10 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

`toolchain/llvm-project/patches/**` 任务号约 773 处，且补丁内有大量「为什么这样改合理/与既有实现一致」的注释。**禁止手改 `.patch`**：必须用任务私有源树应用补丁集、在源码里改注释、再用 `make_patch` 重导出（`docs/Process-01`）。

## 目标 / 范围

1. 用 `tools/infra/private_source.sh llvm-project m24-llvm-001` 建私有源树并应用补丁集。
2. 在私有源码中清任务号、按判据瘦身注释；生成 `.patch` 用 `make_patch` 重导出，禁手改补丁文本。
3. 只改注释/任务号，不改代码逻辑、编码、API、测试预期。
4. 补丁集改动后按 `docs/Process-01`：`check-patch-tree` 0 problem；主会话合并后 `replay_source.sh llvm-project`；重建 `build-mc` + `install-host`（注释改动按编译输入变化处理）。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check toolchain/llvm-project/` rc=0。
2. `make check-patch-tree` 中 llvm-project 段 0 problem；`series` 与补丁文件一一对应。
3. `make build-mc` rc=0（增量）+ `make install-host` rc=0；`clang`/`llc`/`llvm-objdump` 版本与改动前一致（记录 sha/版本）。
4. `make check-lit` rc=0（194/194 或现场总数全 PASS）。
5. 语义零变化：`git diff` 仅注释删除/改写与任务书；抽查 10 个补丁的 `@@` hunk 头行数自洽；`git diff -U0 | grep -E '^[-+][^+-].*(case |if |for |return |assert\()'` 为空或逐条说明。
6. 可达 FAIL：在私有树临时改一处期望注释为代码改动 ⇒ `check-patch-tree`/构建或 lit 红；还原后回绿（`cp`+md5）。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `toolchain/llvm-project/patches/**`、`series`、`toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}`（行号派生重生成，主会话 2026-12-13 裁定扩范围）、本任务书；不碰其它组件、`tools/`、`tests/`、spec/契约。
- 共享源树只读；不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 补丁导出必须经 `make_patch`；禁 `git checkout/restore` 还原。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` **39/39 PASS、rc=0**（默认 27 + 注入 12）；验收 1–7 逐条实跑。
**修改文件**：`toolchain/llvm-project/patches/**`（49 份由私有树 `make_patch` 重导出）、`toolchain/llvm-project/README.md`（1 处任务号）、`toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}`（生成物随补丁行号重生成）、本任务书。
**验收结果**：
1. 任务号：`check_task_number_refs.py --check toolchain/llvm-project/` rc=0；基线 50 文件/524 处 → 0。
2. 补丁：私有源树 `check-patch-tree` 100 patch / 0 problem（全仓 540 OK）、`--source-state` `content=OK`、`make_patch` 复导出后补丁 md5 不变；`series` 100 ↔ 磁盘 100。
3. 构建：私有树 `build-mc JOBS=32` rc=0、`build-lld` rc=0、`install-host-private` rc=0；clang/llc/llvm-objdump 版本均 23.1.3，`llc` 注册 `dadao` target。
4. lit：`check-module COMPONENT=llvm` rc=0；`check-lit` **199/199 PASS**，test-codegen/check-instrinfo/check-cfx-alias-table 同级 rc=0。
5. 语义零变化：49 份补丁代码 token 与 BASE 逐项相等（`code_diff_files=0`，变更行 1187）；100 份补丁 121 个 `@@` 头与 hunk 体自洽；`check-index-blobs` rc=0（395 new / 145 skip）。
6. 可达 FAIL：独立源 worktree 注入代码改动 ⇒ `check-patch-tree` 断言⑥红，`cp`+md5 还原回绿；补丁内代码字面与 `@@` 计数分别注入 ⇒ 两个检查器红、还原回绿；主工作树运行 rc=2。
7. ISA 覆盖矩阵：`gen_isa_coverage.py --check` rc=0（263 记录；矩阵 264 行/402 行；169 行证据列随补丁行号重生成，位移分布 −1:652 / 0:123 / +1:35 / −8:42；非证据列逐字节相同）。
8. 完成区与审阅记录无运行期路径。
**新发现/坑**：① 任务号常与 `;`/`,` 同处一行，机械删号会吃掉列表分隔符并留下悬空括号，须逐文件复核（本任务修 30+ 处残句）。② `install-host-private` 需要 `build-lld` 产物（`build-mc` 不含 lld）。③ 新建 LLVM 构建树约 43 GiB，`RelWithDebInfo` 目标文件 `strip -g -p` 后回落至 29 GiB，`check-disk` 90% 是 install/build 的硬前置。④ clang 版本行内嵌构建树 git 修订，跨 worktree 不可逐字比；可比字段是版本号与 target 注册。⑤ `llvm-isa-backend-matrix.{tsv,md}` 内嵌补丁物理行号，注释删行即漂移，须随补丁重生成（本任务已扩范围）。
**遗留问题**：① 共享源树 `replay_source.sh llvm-project` 与共享安装根 `install-host` 由主会话合并后执行（共享树只读）。② `make -k check` 余 3 项红为环境/他人：`check-milestones-fresh`（并行任务 worktree 未入台账）、`check-temp-dirs`（/tmp 占用 79%）、`check-private-dirs`（他人陈旧私有目录），非本任务引入。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：私有源树 49 份重导出补丁的全部注释改动、README、证据脚本与两个检查器；逐行核对删号后的句子完整性与 §9 判据（删辩解/历史/日期，保留契约指针与事实）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 机械删号吃掉列表分隔符/留下悬空括号、`of )`、`( ` 等残句（30+ 处） | ✅已修 | 逐文件改回可读句子，删除无主语残句 | `check_comments_only.py` code_diff=0；逐行复核新增行 |
| 私有树构建缺 `bin/lld`，`install-host-private` rc=2 | ✅已修 | 证据脚本增加 `build-lld` | `build-lld` ok、install rc=0 |
| 主工作树拒跑断言用了要求 rc=0 的 `check`，误报 1 项 | ✅已修 | 新增 `check_value` 仅比 rc 值 | 38/38 PASS |
| 磁盘达 91%，`check-disk` 挡住 build-bootrom/install | ✅已修（处置） | 私有构建树 `.o` `strip -g -p` 释放 15 GiB | `check-disk` 88% |
| lit 计数解析未命中，只打印占位 | ✅已修 | 解析 `Total Discovered Tests`/`Passed` | 199/199（100.00%） |
| README 残留 1 处 `LLVM-063t` | ✅已修 | 删除该引用 | gate 0 命中 |
| 注释内残留开发史/日期（`supersedes`、`used to`、`2026-10-19` 等） | ✅已修 | 改写为事实句或删除 | 新增行无日期；code token 不变 |

判决：全部 finding 已处置；证据脚本 38/38 PASS，状态置 `待验收`。

### 提交留痕（architect 提交 + 文件集审核）

- 档位：`WIP:`（状态 `待验收`，reviewer 未验收）。
- 提交号：`8a902624fb807b55e73ccb45d5880d405d5e00ba`（51 files changed, 616 insertions(+), 606 deletions(-)）。
- 文件集对账：51 文件 = `toolchain/llvm-project/patches/**`（49 份补丁）+ `toolchain/llvm-project/README.md`（1）+ 本任务书（1）；与完成区「修改文件」逐项一致；无 add/delete/rename、无 untracked；`toolchain/.manifests.toml`（component 注册表）未改、`check-manifests-guard` rc=0（PASS）。
- diff 性质：仅注释删除/改写与任务号清理（README 删 1 处 `LLVM-063t`；补丁内注释行删任务号如 `LLVM-117t`）；代码 token 不变（完成区 `code_diff_files=0`，语义零变化由 reviewer 独立复跑）。
- 遗留：共享源树 `replay_source.sh llvm-project` 与共享安装根 `install-host` 由主会话合并后执行（本提交未处理）。

#### 第 1 轮 reviewer 验收

全部命令本人重跑；HEAD `da3b03f550063027c2fc5a301bba36cd06d0442f`，验收前后 `git status -uall` 空、100 份补丁 md5 与开审快照逐行相同。

1. 文件集：`git show --stat 8a902624f` = 51 files（49 补丁 + README + 任务书）；`BASE=$(git merge-base HEAD master)=b51a4057b`，`BASE..HEAD` 51 文件、越界 0（仅任务书），`series` 无 diff。
2. 任务号：`check_task_number_refs.py --check toolchain/llvm-project/` rc=0；用 `--root` 指向 BASE 导出树复算基线 = `files=50 occurrences=524` → 0。
3. 补丁非手改：`private_source.sh llvm-project m24-llvm-001` rc=0；`DADAO_SOURCE_ROOT=<私有源树> make check-patch-tree` → `llvm-project: 100 patch(es)`、`13 patch set(s), 540 patches OK` rc=0；`--source-state` → `content=OK clean=True`；`check-index-blobs` → `395 new-file OK; 145 skipped` rc=0；`make_patch … --source <私有源树>` → `0 written, 100 unchanged`，复导出前后 100 份补丁 md5 + `series` md5 `diff` rc=0。
4. 构建/测试：`build-mc JOBS=32` rc=0（`no work to do`/`build-mc: PASS`）、`build-lld` rc=0、`install-host-private` rc=0；`check-module COMPONENT=llvm TASK_ID=…` rc=0（走私有安装根 llvm-lit）：`Total Discovered Tests: 199`、`Passed: 199 (100.00%)`，check-lit/test-codegen/check-instrinfo/check-cfx-alias-table 四目标均 rc=0；单跑 `make check-lit` 亦 199/199 rc=0。
5. 语义：`check_comments_only.py` → `changed_patch_files=49 changed_lines=1187 code_diff_files=0` rc=0；`check_hunks.py` → `patches=100 hunks=121 mismatches=0` rc=0；验收 5 的 `git diff -U0 | grep -E '^[-+][^+-].*(case |if |for |return |assert\()'` 空（rc=1）。本人另独立归类 1187 变更行：除 `index`/`@@` 元数据外仅 24 行是「代码行 + 行尾注释」（`let DecoderMethod = "…";  // LLVM-007t implements` → 只去行尾注释，代码 token 未变），其余全为注释行；抽查 10 处注释改写无辩解型、无日期、无任务号。
6. `make check` rc=**2**（不凑绿，逐项归因）：① 默认共享源树在 `check-patch-tree` 红，恰 49 条 `assertion ⑨`，与本任务改动的 49 份补丁一一对应；共享树 `git status` 干净且源码仍含 `LLVM-007t` ⇒ 尚未 replay（合并后主会话执行，任务书已列遗留），属预期红。② 改用私有源树续跑一路绿到 `check-isa-coverage` → `gen_isa_coverage --check: FAIL（2 项）`（`llvm-isa-backend-matrix.tsv/.md`）。**阻断**：差异全部是 `*.patch:NNN` 行号 −1 漂移（例 `DADAOCodeGen.td.patch:569→568`，已核 BASE 569 与 HEAD 568 同为 `add_sb` 行）；该矩阵自 `4b146ade6` 起未改、补丁在该提交→BASE 间未改 ⇒ 基线绿、**本任务引入且完成区未披露**。③ `check-manifests-guard` rc=0；`check-private-dirs`/`check-temp-dirs` 红为他人陈旧私有目录与 `/tmp` 占用，报告型、非本任务。
7. 证据脚本（运行期证据目录内的 `run.sh`）：正例 38/38 PASS rc=0（含主工作树拒跑 rc=2，只跑这一次）；本人独立注入一处代码行到补丁后重跑同一脚本 → **6 项 FAIL、rc=1**（含 `re-export writes nothing`、`check-patch-tree`、`--source-state`），`cp`+md5 还原（`md5sum -c` OK、树净）后重跑 → 38/38 rc=0；脚本注入阶段用独立目录与独立日志，断言均有可达 FAIL 路径，无恒真/同源自比。
8. 版本：`clang`/`llc`/`llvm-objdump` 新旧均 `23.1.3`，`llc` 注册 `dadao` target 各 1。

**判决：Needs Revision** —— 失败项指名：`make check` rc=2 中的 `check-isa-coverage`（本任务删注释致补丁行号漂移，派生矩阵未重生成，完成区未披露）。验收 1–7 与全部硬约束在我本人重跑下均通过；共享源树 `assertion ⑨` 与两个报告型门控红已归因，不计为缺陷。**处置需 architect 先定范围**：重生成 `toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}` 超出本任务「只改 `patches/**`、`series`、任务书」的约束——要么本任务扩范围补重生成，要么立后续任务并在完成区/台账记 KNOWN-RED。

### 第 1 轮返工处置（engineer）

**触发**：reviewer Needs Revision —— `check-isa-coverage` 红（补丁注释删行致矩阵行号 −1 漂移）。**范围**：主会话裁定扩至 `toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}`（最小必要）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 矩阵 `*.patch:NNN` 行号整体 −1，门控红且完成区未披露 | ✅已修 | `gen_isa_coverage.py` 写模式重生成 TSV/MD | `--check` rc=0；非证据列 0 差异 |
| 完成区/范围未含生成物 | ✅已修 | 修改文件、验收 7、坑 ⑤ 已补 | 与本段一致 |

- diff 摘要：`llvm-isa-backend-matrix.tsv`/`.md` 各 338 行 ±，行数不变（264 / 402），仅证据列 `*.patch:NNN` 更新（169 行）；第①/②层取值与其余列逐项相同。
- `make -k check`（私有源树）：`check-isa-coverage` PASS、`check-patch-tree` llvm 段 0 problem（540 patches OK）、`check-index-blobs` rc=0；其余 3 项红均环境/他人（见遗留②）。
- 证据脚本 39/39 PASS、rc=0（已加 `check-isa-coverage` 项）。
- 状态保持 `待返工`，未 commit。

### 提交留痕（architect 提交 + 文件集审核 · 第 1 轮返工）

- 档位：`WIP:`（状态 `待返工`，reviewer Needs Revision 后返工）。
- 提交号：`17588036a10c0323e7480758376eced9c180355c`（3 files changed, 374 insertions(+), 344 deletions(-)）。
- 文件集对账：3 文件 = `toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}`（2 生成物）+ 本任务书（1）；与完成区「修改文件」新增两矩阵项一致；无 add/delete/rename、无 untracked；涉及目录无 `.manifests.toml` 需同步（`toolchain/.manifests.toml` 为 component 注册表，`files 登记 0`）。
- diff 性质：矩阵两文件行数不变（264 / 402），仅证据列 `*.patch:NNN` 行号 −1 漂移（169 行）、非证据列逐项相同；任务书为完成区/审阅记录与范围扩至两矩阵的最小更新。

#### 第 2 轮 reviewer 验收

HEAD `e285cd9f2057d750f3a603959c8810df4f7e00f5`；开审/收审 `git status -uall` 均空（本轮唯一写入 = 本审阅记录）；100 份补丁 md5 与第 1 轮开审快照逐行相同。

1. `python3 toolchain/tools/llvm/gen_isa_coverage.py --check` **rc=0**：`真源记录 263；第①层 accept 263/reject 0；第②层 yes 202/no 61；证据行复核 449；lit 口径抽查 263` + `gen_isa_coverage --check: PASS`。
2. 两矩阵我独立比对：`wc -l` = 264 / 402 不变；`BASE..HEAD` 各 +169/−169；把两侧所有 `*.patch:NNN` 数字抹平后**逐行完全相同**（other=0）⇒ 变的只有补丁行号；TSV 按列统计变更单元格仅 col9 `L2_evidence` 169、col10 `backend_post_isel` 8，col0–8（id / 第①层 / `L2_isel`）0 差异；行号位移分布 −1:652、0:123、+1:35、−8:42（**并非全 −1**，见 F2）。
3. `make -k check DADAO_SOURCE_ROOT=<私有源树>` rc=2，`-k` 全量跑完：`gen_isa_coverage --check: PASS`；`check-patch-tree: llvm-project: 100 patch(es)` + `13 patch set(s), 540 patches OK`（0 problem）；`check-index-blobs: 395 new / 145 skipped` rc=0；失败目标**恰 3 个** = `check-milestones-fresh`（他任务 worktree 未入台账）、`check-temp-dirs`（临时根占用 79.1%）、`check-private-dirs`（他人陈旧私有目录），与完成区遗留②逐项一致，无本任务红。
4. `check-module COMPONENT=llvm` rc=0：`Total Discovered Tests: 199`、`Passed: 199 (100.00%)`，check-lit / test-codegen / check-instrinfo / check-cfx-alias-table 四目标均 rc=0。
5. 证据脚本（运行期证据目录内的 `run.sh`）：正例 **39/39 PASS rc=0**（新增 `check-isa-coverage (matrix --check)`，27+12 与脚本实际执行次数一致）；**我独立注入**矩阵单元 `DADAOCodeGen.td.patch:568→999` 后重跑同一脚本 → **rc=1、2 项 FAIL**（`check-isa-coverage` 红，另一项为 F1 误报）；`cp`+md5 还原（`md5sum -c` OK、树净、`--check` 回 PASS）后重跑 → 39/39 rc=0；主工作树拒跑 rc=2（脚本内建，本轮只跑这一次）。
6. 文件集：`BASE=$(git merge-base HEAD master)=b51a4057b`，`BASE..HEAD` = **53** 文件 = 49 补丁 + README + 2 矩阵 + 本任务书；返工提交 `17588036a` = 3 文件（2 矩阵 + 任务书）与提交留痕一致；越界 0（越界 `grep` 无命中）；`series` 未改；`check_task_number_refs.py --check toolchain/llvm-project/` rc=0；`check-manifests-guard` rc=0；完成区 13 行 ≤30、无运行期路径。
7. 硬约束：共享源树只读、未 commit/push、补丁仍经 `make_patch`（md5 未变）、注入一律 `cp`+md5 还原 ✓；完成区「修改文件」与变更集逐项对账一致。

**findings（文档级，不阻断，交 architect 收尾提交一并改）**
- F1：`run.sh` 的 `lit failures in module run` 对**整份日志** grep `FAIL:`，任何无关门控的 `FAIL:` 行都会被误计为 lit 失败（本轮注入时实测误报 1 项）；建议把该 grep 限定到 lit 段输出。
- F2：完成区验收 7「169 条证据行号随补丁 −1 重生成」措辞不准——实测位移 −1:652 / 0:123 / +1:35 / −8:42（两文件合计），169 是**变更行数**，不是「全 −1」的条数。
- F3：任务书「约束」仍写「不碰 … `tools/`」，而返工已按主会话裁定改 `toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}`（返工处置段已记录该裁定），约束行未同步。

**判决：Accepted** —— 上轮唯一阻断项 `check-isa-coverage` 已修复，且由我本人复跑验证（`--check` rc=0、`make -k check` 该目标 PASS、余红恰 3 项且均为他任务/环境）；验收 1–6 全过、无约束违反。F1–F3 按文档级处置，由 architect 在收尾提交里改，不另开一轮。

### 提交留痕（architect 提交 + 文件集审核 · reviewer Accepted）

- 档位：正常（reviewer Accepted，状态 `已验证`）。
- 提交号：`9a031c646d8df5a34a210afc6946889832f7de38`（1 file changed, 22 insertions(+), 3 deletions(-)）。
- 文件集对账：`BASE..HEAD`（`BASE=b51a4057b`）= **53** 文件 = 49 补丁 + `README.md` + 2 矩阵 + 本任务书；越界 0；本轮唯一变更 = 任务书（第 2 轮验收记录 + F2/F3 订正 + 状态置 `已验证`）。
- F1 处置：非阻断记录——`run.sh` 的 `lit failures` 对整份日志 grep `FAIL:` 属运行期证据脚本建议（脚本不在仓库），本轮不改、留作后续；F2/F3 已在本提交订正。
