# m24-llvm-003: 修复帧指针函数 SP 之下保存 rb2 违反无 red zone

**模块**：llvm
**项目里程碑**：M24
**依赖**：`m24-llvm-002`（同组件串行；基于其 LLVM ABI 修复后 stacked）
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #18（中高，证据：核对；动手前先写能失败的测试/复现确认）：`toolchain/llvm-project/patches/llvm/lib/Target/DADAO/DADAOFrameLowering.cpp.patch:418-426,462-468`：带帧指针的函数在减小 SP 之前把 `rb2`（FP）保存到 `[entry SP - 8]` 等 SP 之下位置，违反 ABI `DADAO-21`“栈布局以 rb2 为界、移除 red zone/不采用 red zone”的约束（异步中断/信号帧在 SP 之下不留空间，会覆盖保存的 rb2）。修复方向：先减 SP 再保存；恢复时先读回再动 SP（同时保持现有 `m24-llvm-002` 栈对齐/VLA 修复不回归）。

## 目标 / 范围

1. 先构造能失败的复现/检查：用带 FP 的函数（检查汇编序言/尾声：`sub sp` 是否先于 `st.o rb2`，或运行时异步中断/保护页场景验证 SP 之下无保存写入）；记录修复前红证据。
2. 用 `sdd/flow/private_source.sh llvm-project m24-llvm-003`（基于包含同组件 m24-llvm-002 的私有树/分支）修改 `DADAOFrameLowering.cpp`（必要时 `DADAORegisterInfo`/相关测试），先减 SP 再保存 rb2、恢复先读回再动 SP；用 `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `toolchain/llvm-project/changelog.md`。
3. 私有工具链/安装根构建并验证：新增/扩展 lit/CodeGen 与 E2E 回归（序言/尾声汇编顺序断言 + 运行时探针），跑相关 CodeGen/E2E lit 与现有 `test-codegen`/门控；确认与 `m24-llvm-002` 的栈对齐/VLA 行为兼容（不回归 byval/align/vacx 复现）。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：恢复旧保存顺序，回归测试必须红；还原重建后回绿。

## 验收标准

1. 修复后带 FP 函数序言先减 SP 再保存 rb2（含对齐/VLA 路径），尾声先读回再动 SP；SP 之下无 red zone 保存；修复前红/修复后绿证据留档。
2. 新增/更新测试在私有工具链可失败可回绿；私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs` rc=0；既有 CodeGen/E2E 代表集不回归。
3. 至少 1 路注入红→还原→重建回绿，md5 对账；无共享源/构建/安装根写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `toolchain/llvm-project/patches/**`（私有树导出）、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/**`（必要回归与清单登记）、本任务书；不改 spec/contracts/QEMU/gem5/RTL/内核/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树/构建树/安装根；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段+注入段全绿（rc=0，fails=0）；新增/更新 4 个 lit 向量 4/4 通过，CodeGen+E2E 兼容 lit 全绿；完整 check-lit 205/206（仅既有基线红 `DADAO-MC :: data-directive-unique-set.s`）；`make check-module COMPONENT=llvm` 的 test-codegen 19/19、check-instrinfo 0 errors、check-cfx-alias-table rc=0，仅 check-lit 同一条基线红（已按行 diff 归因）。修复前复现红：`fp-save-order.ll`/`stack-realign.ll`/`stack-realign-vla.ll` 3 项失败，旧 llc 输出 `st.o rb2, [rb1, -8]` 先于 `add.si rb1, -16`。
**修改文件**：`toolchain/llvm-project/patches/llvm/lib/Target/DADAO/DADAOFrameLowering.cpp.patch`（私有树 `make_patch` 导出）、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/lit/CodeGen/DADAO/{fp-save-order,stack-realign,stack-realign-vla}.ll`、`toolchain/tests/unit/llvm/e2e/{fp_frame_e2e.c,lit/fp_frame_e2e.test}`、`toolchain/tests/unit/llvm/e2e/lit/{patchable_function_entry,patchable_entry_e2e}.test`、本任务书。
**验收结果**：
- 修复：FP 序言先 `emitAddImm rb1,-StackSize` 再存 rb2/rb63（simm12 外经 rb7 临时地址），尾声先读回 rb2/rb63 再 `rb2rb rbsp,rb2`/`rb2rb rb2,rb7`；对齐/VLA 路径与 `m24-llvm-002` 兼容（`abi_fixes.test`、`stack-realign*` 绿）。
- 门控：私有源根 `check_patch_tree.py` 0 problem（100 patches）、`--source-state llvm-project` content=OK clean=True count=1、`series` 100 一致；`check_index_blobs`/`check_component_changelog`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-tests-index` 全部 rc=0。
- `make check` rc=2 仅在 `check-patch-tree`（28 problems）：与主工作树基线（20 problems，全部 chipyard）逐行 diff：+6 为分支基线落后 master（qemu 2、musl 4，合并期消除）、+2 为本任务 llvm 补丁未在共享源 replay（合并期处理）；无其它红项。
- 注入：1 路恢复旧保存顺序（独立 phase），突变 md5 生效→重建 rc=0→`fp-save-order.ll`/`stack-realign.ll` lit 红 rc=1→`cp`+md5 还原（md5 一致）→重建 rc=0→lit 绿 rc=0；禁 git checkout/restore/stash。
- 证据脚本：默认段+注入段 rc=0、主工作树拒绝 rc=2、变更集=未提交∪`$BASE..HEAD` 仅声明文件（本任务书为第 10 项）；未写共享源/构建/安装根（check-module 共享 md5 全 PASS）。
**新发现/坑**：① 原 patchable-function-entry 两类 E2E 断言依赖 FP 序言首指令为 `st.o`，已同步改为 `add.si rb1, -` → `st.o`；② `private_source.sh` 需任务工作树具备 `.cache` 软链；③ 帧指针尾声恢复用调用者保存 RB 临时寄存器 rb7（非参数/返回寄存器）暂存旧 FP。
**遗留问题**：合并时主会话需 `replay_source.sh llvm-project`、刷新共享安装根并重跑 `make check`；私有源/构建/安装根留供复核重跑证据脚本，验收后清理。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：`DADAOFrameLowering.cpp`（私有源导出补丁）、changelog、新增/更新 lit 与 E2E 测试、证据脚本；逐项按 `AGENTS.md` §9 复查注释。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 大帧（StackSize>2048）时保存偏移 `StackSize-8` 超出 `st.o` simm12 编码范围，直接生成会截断/非法 | ✅已修 | 超 simm12 时先 `rb2rb rb7, rb1` + `emitAddImm` 构造槽地址再 `st.o [rb7,0]/[rb7,-8]` | `fp-save-order.ll` 的 `large_fp` 断言与 E2E `check_big`（3000B）O0/O2 通过；注入红→还原绿 |
| 尾声若先 `rb2rb rbsp,rb2` 抬 SP 再读 FP/BP，读取落在 SP 之下，异步帧可覆盖 | ✅已修 | 先 `ld.o rb7,[rb2,-8]`（及 `ld.o rb63,[rb2,-16]`）再抬 SP、最后 `rb2rb rb2,rb7` | `fp-save-order.ll`/`stack-realign*.ll` 顺序断言；`fp_frame_e2e.test` O0/O2 |
| `rb7` 硬编码为临时寄存器是否与调用约定/参数冲突 | ❌不修（已核） | 未改；`contract-abi.md` 参数为 rb16–rb31、返回为 rb8–rb15，rb7 为 caller-saved 临时，序言/尾声无 live-in | `check-instrinfo`/lit/E2E 全过；`rb7` 仅用于本函数序言/尾声且无调用者保留义务 |
| 既有 `patchable_function_entry`/`patchable_entry_e2e` E2E 断言 sled 后紧跟 `st.o`（旧序），新序后误红 | ✅已修 | 测试断言改为 `swym→add.si rb1, -→st.o`，覆盖 N1/N2/N4/PF/SLOT | 完整 check-lit 205/206，仅剩既有基线红 `data-directive-unique-set.s` |
| 证据脚本首版缺 phase 默认目录、注入末尾替换误命中 `determineFrameLayout` 的 `if (hasFP(MF))`、check-module 基线红期望串错配 | ✅已修 | 建 `PH_DEFAULT`；尾声替换从 `emitEpilogue` 之后定位；基线红按实际失败集字符串比对 | 运行期证据目录内的 `run.sh` 重跑 rc=0（`SUMMARY fails=0`）；主工作树 rc=2 |
| 注释复查（任务号/日期/辩解型/复述语义/契约 §号） | ✅已核 | 新注释仅留契约指针（`contract-abi.md` no red zone）与事实；changelog 按审计链保留任务号 | `check_task_number_refs --check` rc=0；`check_milestone_residue --check` rc=0 |
| 变更集/还原纪律/独立 phase | ✅已核 | 变更集=`未提交 ∪ $BASE..HEAD`；注入用独立 `inj-save-order`/`restore-save-order` phase；还原 `cp`+md5，禁 git checkout/restore/stash | `run.sh` 变更集 `count=9 bad=0`（另加本任务书共 10 项）；注入 md5 前后一致 |

判决：全部可修项已修，证据脚本默认+注入 rc=0，状态置 `待验收`。

### 第 1 轮 architect 提交 + 文件集审核

- **档位**：`WIP:`（状态 `待验收`，reviewer 尚未验收）。
- **文件集对账**：`git status --porcelain -uall` 实际变更集 10 项 == 完成区「修改文件」10 项（`DADAOFrameLowering.cpp.patch`、`changelog.md`、`fp-save-order.ll`、`stack-realign.ll`、`stack-realign-vla.ll`、`fp_frame_e2e.c`、`fp_frame_e2e.test`、`patchable_function_entry.test`、`patchable_entry_e2e.test`、本任务书），无漏提/多提/越界。
- **补丁非手改**：`series` 100 行未变（git 未跟踪变更）；patch 头/体为 `make_patch` 全文件导出形态，序言先减 SP、尾声先读回（经 rb7 临时）与背景一致。
- **受管清单**：`check_manifests_guard.py` PASS（清单 10 / 受检目录 10）；`toolchain/.manifests.toml` 为 component 元数据清单、无 files/subdirs 双向约束；新增测试文件不涉及清单登记。
- **其它**：新/改测试文件与 patch 无任务号引用（grep 无匹配）；changelog 仅审计链保留任务号。
- **提交 1**：`957482f8487a5f60a610fc0b77e4e0e0f988d3c3`（engineer 9 文件）。
- **提交 2**：见本记录提交（任务书）。

### 第 1 轮 reviewer 验收

**变更集对账**（未提交 ∪ `$BASE..HEAD`，BASE=`217ae5d56`）：10 项 == 完成区「修改文件」10 项，无漏/多/越界；`series` 100 行未变、md5 `b4466f93…` 与基线一致；patch 文件 md5 `121970d2…` 全程未变（非手改）。
**提交号核对**：`957482f84…`、`1a640122f…`、`217ae5d56…` 均 `git cat-file -t` = commit；HEAD=`1a640122fc7956f2c55e9b02cb023b56dc020774`。
**私有源/构建/安装根**：`check_patch_tree.py` 0 problem（551 patches OK，llvm 段 100）；`--source-state llvm-project` content=OK clean=True count=1 expected=1；`make_patch.py` 幂等（0 written, 100 unchanged）；`run.sh --default` rc=0（`SUMMARY fails=0`）；主工作树执行 `run.sh --default` rc=2（refusing to run in the main worktree）。
**门控**：`check_index_blobs` rc=0（403 new-file patches OK）、`check_component_changelog` rc=0（12 文件×4 断言）、`check_knowledge_refs` rc=0（0 具体 `.work/` 引用）、`check_dirs` rc=0、`check_manifests_guard` rc=0（清单 10）、`check_task_number_refs --check` rc=0（0 hits）、`check_milestone_residue --check` rc=0（0 hits）、`check-tests-index` rc=0（519 条）。
**测试**：新增/改动 lit 4 向量 4/4 PASS（`fp-save-order.ll`/`stack-realign.ll`/`stack-realign-vla.ll`/`fp_frame_e2e.test`）；CodeGen+E2E 兼容 lit 109/109 PASS；完整 check-lit 205/206（仅既有基线红 `DADAO-MC :: data-directive-unique-set.s`，逐行归因）；patchable 两类 E2E 断言更新后 2/2 PASS；`make check-module COMPONENT=llvm` rc=2 仅 check-lit 基线红（test-codegen 19/19、check-instrinfo 0 errors、check-cfx-alias-table rc=0）。
**make check**：rc=2，12 problems（chipyard 2 + qemu 2 + gem5 2 + llvm-project 2 + musl 4）—— 逐行 diff 归因：本分支基线 `217ae5d56` 落后 master（master 已合入 m24-chipyard-006/m24-qemu-004/m24-gem5-008/m24-toolchain-002 的补丁），合并期由 `replay_source.sh` 消除；无本任务新增问题。
**独立注入**（不沿用 engineer 注入点）：私有源 `DADAOFrameLowering.cpp` 的 `FPSaveSlotOffset` 常量 `-8` → `+8`（保存槽地址翻转），`cp`+md5 备份 `80e1ceb3…`；重建 ninja rc=0（1m14s）→ lit 红 rc=1（`fp-save-order.ll` CHECK-NEXT `st.o rb2, [rb1, 8]` 未找到、`fp_frame_e2e.test` exit status 11）→ `cp`+md5 还原 `80e1ceb3…` 一致 → 重建 ninja rc=0（59.9s）→ lit 绿 rc=0（`fp-save-order.ll`/`stack-realign.ll`/`stack-realign-vla.ll`/`fp_frame_e2e.test` 全 PASS）。未用 `git checkout/restore/stash`。
**技术核对**：序言先 `emitAddImm rb1,-StackSize`（补丁行 445）再 `st.o rb2/rb63`（行 455/462/477/483）；大帧（>simm12）用 `rb7` 临时地址（行 475）无 simm12 溢出；尾声先 `ld.o rb7,[rb2,-8]`/`ld.o rb63,[rb2,-16]`（行 548/553）再 `rb2rb rbsp,rb2`/`rb2rb rb2,rb7`（行 569）；`rb7` 为 caller-saved 临时（contract-abi §1.3 rb4–rb7 temporary）；无 red zone 语义与 `contract-abi.md` §6.2「不采用 red zone」一致。
**注释复查**：新增/改动文件无任务号/日期/辩解句/复述语义；patchable 断言改动为期望值同步（非弱化）。
**工作区快照**：写入前 `git status --porcelain -uall` = 0 项；写入后仅本任务书（审阅记录）；目标文件 md5 全程一致。
**判决**：Accepted —— 验收标准 1–5 全过，约束无违反，注入红→还原→回绿闭环成立。

### 交叉复核（architect，第 1 轮）

- **结论**：确认 reviewer 第 1 轮 Accepted 判决成立，验收标准 1–5 全覆盖、约束无违反、无关键验收项遗漏，判决不过严不过松。
- **变更集对账**：`git diff master...HEAD --name-status` 恰 10 项 == 完成区「修改文件」10 项（patch、changelog、4 lit + 2 E2E 源/脚本、3 CodeGen lit、本任务书），无漏/多/越界；未提交仅本任务书（reviewer 记录）。
- **技术复核**：序言先 `emitAddImm rb1,-StackSize`（行 445）再 `st.o rb2/rb63`（小帧以 SP 为基址 `[rb1,StackSize-8/-16]`、大帧经 rb7 临时地址 `[rb7,0]`/`[rb7,-8]`；simm12 判定 `isInt<12>(StackSize-8)` 边界正确，`add.si` 走 imms18 无 2064 截断）；尾声先 `ld.o rb7,[rb2,-8]`/`ld.o rb63,[rb2,-16]` 再 `rb2rb rb1,rb2`/`rb2rb rb2,rb7`；`rb7` 为 caller-saved temporary（contract-abi rb4–rb7 temporary、`No` callee-saved），序言/尾声无 live-in。
- **约束复核**：`series` 100 行未变（`git diff master...HEAD -- toolchain/llvm-project/series` 空）；补丁为 `make_patch` 全文件导出形态（`new file mode 100644`、571→601 行），非手改；spec/contracts/data 零改动（无版本升）；完成区 12 行 ≤30；无 `.work/`/运行期/宿主具体路径；changelog 仅审计链保留任务号，测试/补丁无任务号引用。
- **提交号复核**：`957482f84…`/`1a640122f…`/`217ae5d56…` 均 `git cat-file -t`=commit。
- **make check 归因复核**：master 领先本分支 ~30 commit（含 m24-chipyard-006/m24-qemu-004/m24-gem5-009/m24-toolchain-002/003 等），12 problems 属基线落后、合并期 `replay_source.sh` 消除，无本任务新增红。

结论：Accepted，交叉复核通过。
