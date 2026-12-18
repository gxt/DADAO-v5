# m24-gem5-009: SE 线程 clone 初始化 ra0 与 MemRAS

**模块**：gem5
**项目里程碑**：M24
**依赖**：`m24-spec-004`（线程栈 MemRAS 口径，spec-first）
**可并行分片**：否（gem5 SE clone 路径单组件）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #20（中高，待裁）：`sim/gem5/patches/src/arch/dadao/se_workload.cc.patch` 的 `doCloneThread`（CLONE_THREAD）与 `doClone` 当前把父线程 `ra0..ra63` 整组复制到子线程，仅有 `rb1 = newsp`/`rd8 = 0`，没有为使用新栈的子线程按 DADAO 线程栈 MemRAS 规则重新初始化 `ra0`。用户 2026-12-18 裁定：**在线程栈分配时分配 MemRAS，位于栈顶下方 64 KiB，随 `sp_top` 随机化**；并同步修订 spec（`m24-spec-004`）。

按 `m24-spec-004`，本任务实现 gem5 SE 侧：当 `clone` 为子线程提供新栈（按 spec 明确 `CLONE_THREAD`/带 `newsp` 路径与 `sp_top` 换算）时，子线程初始 `ra0` 为 `RACNT = 0`、`MRPTR = sp_top - 8`、`ra0[63:54] = 0`，并确保 `sp_top - 8` 槽为 0（若 musl 新栈映射零填则已满足，需核对/不破坏）；fork 子进程仍复制父 `ra` 全部寄存器，父线程 `ra0` 不变；`ra1..ra63` 对新线程按规范初始（全 0/递归计数 0）。线程栈 MemRAS 64 KiB 区间由线程栈分配器（`m24-toolchain-002`）映射，gem5 SE 不替 guest 分配内存，仅维护架构状态。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh gem5 m24-gem5-009` 建私有源树，修改 `src/arch/dadao/se_workload.cc` 的 `doCloneThread`/`doClone` 对应路径，实现新线程 `ra`（尤其 `ra0`）初始化与 `sp_top` 换算；用 `sdd/flow/make_patch.py` 重导出补丁（禁手改 `.patch`；`series` 按实际），更新 `sim/gem5/changelog.md`。
2. 私有构建 `gem5.opt`（不写共享源/构建树），用用户态线程探针（gem5 SE；可配合 `m24-toolchain-002` 的 musl 线程栈 MemRAS）验证：子线程 `ra0.MRPTR = sp_top-8`、`RACNT=0`、顶槽 0、`ra1..ra63` 初值、父线程 `ra0` 不变、fork 子继承父 `ra`、随机化下 MemRAS 随 `sp_top`；若 musl 任务未就绪，可用最小程序/现有 clone 路径探针验证子 `ra` 状态并记录联调待办。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：撤掉/改错线程子 `ra0` 初始化，对应探针必须红，还原重建后回绿。

## 验收标准

1. gem5 SE 对带新栈子线程的 `ra0`/`ra` 初始化符合 spec；fork/父线程/`CLONE_SETTLS` 等既有行为不回归；真实构建与运行证据留档。
2. 补丁由私有树 `make_patch` 导出、非手改，`series`/补丁一致、私有源根 `check-patch-tree` 0 problem、E1 clean/base+1；`check-component-changelog`/`check-index-blobs`/`check-gem5-decode`/`check_b6` 等可执行项 rc=0。
3. 至少 1 路注入红→还原→重建回绿，md5 对账；无共享源/构建树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `sim/gem5/patches/src/arch/dadao/se_workload.cc.patch`（及必要的同组件补丁/changelog/测试/本任务书）；不改 spec/contracts/LLVM/QEMU/内核/RTL/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树/构建树；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：通过全部门控与探针；失败原因：无。运行期证据目录内的 `run.sh` 默认段 32/32 rc=0（含重建 139 s，末次复跑 28 s），注入段 39/39 rc=0（483 s）；`make -k check` rc=2，失败项逐行归因见遗留问题。
**修改文件**：`sim/gem5/patches/src/arch/dadao/se_workload.cc.patch`、`sim/gem5/changelog.md`、本任务书。
**验收结果**：
- 私有源树 `build_gem5.py --jobs 32` rc=0；探针 O0/O2 在私有 gem5 SE 均 `DONE fails=0`（T1/T2 `ra0=(sp_top-8)&(2^48-1)`、`RACNT=0`、`ra1..ra63=0`、`sp_top-8` 槽 0、父 `ra0` 不变、`CLONE_SETTLS` 生效、musl `__clone` 路径 `MRPTR` 正确且调用后 `RACNT=1`、两处不同 `sp_top` 的 MRPTR 随动、fork 与非线程 clone 继承父 `ra`）。
- 注入（独立 phase）：I1 改错 `sp_top` 偏移（`0x10000`）⇒ O0/O2 探针 `rc≠0` 且 T1 `BUG`；I2 撤顶槽零写 ⇒ 预填槽用例 T2 `BUG`；均 `cp`+md5 还原、私有源 clean、重建后 O0/O2 回绿。
- 补丁由私有树 `make_patch` 重导出（1 written/117 unchanged，二次导出 0 written），`series` 118 不变；私有源根 `check-patch-tree`（14 patch set/551 patches OK）、`--source-state gem5` content=OK、`check-index-blobs`、`check-component-changelog`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs --check`、`check_milestone_residue --check` 均 rc=0。
- `check-gem5-decode`（263/263+391/391+30/30+2/2）、`check_b6`（30/30，failures 0）rc=0；证据脚本主工作树执行拒绝 rc=2，变更集=未提交∪`$BASE..HEAD` 恰为上述 3 文件。
**新发现/坑**：① `m24-toolchain-002` 未合入前旧 musl 线程栈未在顶端预留 64 KiB，`newsp` 反推的 `sp_top-8` 可能无 guest VMA；`doCloneThread` 的顶槽零写按 VMA 尽力写 0（有映射即覆盖为 0，无 VMA 不令 clone 失败，避免现有 pthread 行为回归），合入 musl 后 ABI 槽必有映射。② 探针直接观察 clone trap 后首指令处 RA（避免 `call` 推栈污染初始 `RACNT`），并用 musl `__clone` 路径覆盖调用后 `RACNT=1`；O0 需 `always_inline` 读 `ra0`。③ `make -k check` 既有基线红：`check-patch-tree` 24 problem = chipyard 20 + qemu 2（分支基线旧于 master）+ gem5 2（本任务补丁待合并 replay，私有源根 0 problem）；`check-isa-coverage` 2 项（`toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}`）、`check-cfx-aliases` 1 行（`DADAO-12` 行号偏移）、`check-milestones-fresh` 3 项（`m24-linux-003`/`m24-spec-006`/`m24-spec-007` R1）、`check-temp-dirs` 5 项（他任务陈旧临时目录），均不在本任务变更集；其余 L1 通过。
**遗留问题**：与 `m24-toolchain-002` 的线程栈 MemRAS 分配联调（真实 `pthread_create`/自定义栈线程）待其合入后按同一探针与 SE libc 线程代表例验证；其余无未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`doCloneThread` 新栈线程 RA/RegRAS 初始化与线程 MemRAS 顶槽处理（`sp_top=newsp+0x10010`、`MRPTR` 48 位、`ra1..ra63` 清零、隐藏环基复位、`sp_top-8` 槽零写、不再复制父 RA）；`doClone` fork/非线程 clone 父 RA 继承不变；探针断言与证据脚本注入/还原/变更集/主工作树拒绝。

- 逻辑正确性：公式与 spec DADAO-21/contract-abi 一致；父线程 RA 仅读不改；fork 与非 `CLONE_THREAD`（含带新栈 `CLONE_VM|CLONE_VFORK`）路径未触碰；`CLONE_SETTLS` 保持原逻辑；探针覆盖 `RACNT=0`、`ra1..ra63=0`、顶槽 0、父 RA、fork/非线程继承与两处 `sp_top` 随动。
- 设计与惯例：复用 `writeGuestBlob`/`setRasBase`/`intReg` 既有接口；未引入外部依赖、未改函数签名、未动其它组件与 spec。
- 注释/纯度：新增注释仅留 ABI 约定、槽语义与无 VMA 边界事实，无任务号/日期/人名/辩解句；`git diff --check` rc=0、`check_task_number_refs --check` rc=0。
- 防造假：构建/探针/注入/门控均真实运行；注入前 diff 非空且 md5 变化，`cp`+md5 还原后私有源 clean；默认/注入 phase 目录独立；证据脚本无 `tee` 吞码。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 顶槽零写用复用上下文 `ctc`，其 TLB 可能陈旧 | ✅已修 | 改用同地址空间父上下文 `tc` 调 `writeGuestBlob`，重新提交私有源并重导出补丁 | 私有源根 `check-patch-tree`/source-state rc=0；默认段探针 O0/O2 rc=0 |
| F2 O0 下探针未内联 `get_ra0`，`call` 推栈使 `CLONE_PATH` 读到 `RACNT=2` 误红 | ✅已修 | `get_ra0`/`get_sp` 加 `always_inline` | O0/O2 `CLONE_PATH ... racnt=1 OK`；默认段 32/32 |
| F3 注入脚本 `not green` 断言期望值写反，且 I2 目标仍引用 `ctc` | ✅已修 | 期望改为 grep 计数 0；I2 目标同步为 `tc` | `--inject` 39/39 rc=0（483 s，I1/I2 红→还原绿） |
| F4 证据脚本未用参数 `pfx` | ✅已修 | 去掉未用参数并同步调用 | `bash -n` rc=0；默认段 32/32 |

**判决**：通过；finding 全部已修，状态置「待验收」。

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（reviewer 尚未验收，状态待验收）。
**提交 1（3 文件）**：`66431dd7237240f5f0d7092aef2785113f3eaa56`（`WIP: m24-gem5-009 SE 线程 clone 初始化 ra0 与 MemRAS`）。
**文件集对账结论**：
- 变更集 = 完成区「修改文件」3 项，逐项一致：`sim/gem5/patches/src/arch/dadao/se_workload.cc.patch`、`sim/gem5/changelog.md`、本任务书；无漏提/多提/越界；`.work`/`.dadao` 为主工作树软链，私有源/私有构建/运行期 `run.sh` 非版本库跟踪、不入提交。
- `sim/gem5/series` 未变（118，`se_workload.cc` 第 86 行）；补丁为私有树 `make_patch` 重导出（new file mode、index 哈希与行数 8717→8729 更新），非手改。
- 受管目录：`sim/.manifests.toml` 为组件清单（`files 登记 0`，无文件级枚举）；本次仅改已跟踪文件（无新增/删除/改名），`check-manifests-guard` PASS rc=0。
- 附带门控：`check_task_number_refs --check` rc=0、`git diff --check` rc=0。

### 第 1 轮 reviewer 验收

**审查范围**：`sim/gem5/patches/src/arch/dadao/se_workload.cc.patch` 的 `doCloneThread` 新栈线程 RA/RegRAS 初始化（`sp_top=newsp+0x10010`、`ra0=(sp_top-8)&(2^48-1)`、`ra1..ra63=0`、`setRasBase(0)`、`sp_top-8` 槽零写）与 `doClone` fork/非线程 clone 父 RA 继承边界；证据脚本 `run.sh`、探针 `poc/probe.c`、补丁导出与门控；按 §2 B 档（输入绑定+抽样+注入）核长跑证据，未重跑全量注入段。

**重跑记录**（均在任务 worktree 内执行，仓库根相对路径；`run.sh` 为运行期证据目录内的 `run.sh`）：
- `bash 运行期证据目录内的 run.sh --default` ⇒ `rc=0`，`checks=32 failed_checks=0 elapsed=33s`（32 项 CHECK PASS、0 FAIL，现场重跑非转述）。
- `bash 运行期证据目录内的 run.sh --inject` 未重跑（483 s 全量注入段按 §2 B 档交夜间）；`run.sh --default` 段内已含私有树 `build_gem5.py --jobs 32`（`rc=0`、`gem5.opt` 存在）、`make_patch` 0 written（幂等）、私有源根 `check-patch-tree`（14 patch set / 551 patches OK）、`--source-state gem5` `HEAD=06e0c1a066c2 count=1 clean=True expected=1 content=OK`、探针 O0/O2 各 `rc=0` 且 6 行 OK/0 BUG/DONE fails=0、变更集 EQUAL、主工作树拒绝 `rc=2`。
- 主工作树拒绝（§证据脚本仓库根判据）：在主工作树内执行运行期证据目录内的 `run.sh --default` ⇒ `run.sh: refusing to run in the main worktree (...)`，`rc=2`。
- 独立重跑门控：`check_index_blobs` rc=0（403 new-file OK）、`check_component_changelog` rc=0（12 文件×4 断言）、`check_knowledge_refs` rc=0（0 具体 `.work/**` 引用）、`check_dirs` rc=0、`check_manifests_guard` rc=0（双向集合+sha256 全符）、`check_task_number_refs.py --check` rc=0（0 hits）、`check_milestone_residue.py --check` rc=0（0 命中）、`check_run_artifacts` rc=0（A3 11315 new file 0 illegal）、`git diff --check` rc=0；`check_decode` rc=0、`check_b6` rc=0（`OK`）。
- 版本号未升：DADAO-21 仍 0.9.5、contract-abi 仍 0.9.5；`sim/gem5/series` 无 diff（118 不变）。
- 变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=217ae5d56b16207080c53f499b63775119797aba`）= 完成区「修改文件」3 项，逐项一致；提交号 `66431dd72…`/`86e289215…` `git cat-file -t` 均为 `commit`；注释抽检无任务号/日期/辩解句；补丁新增行无任务号/日期/辩解句。

**独立注入（不复用 engineer 的 I1/I2；`cp`+md5 备份还原，未用 `git checkout/restore/stash`）**：
- RV1：改错 `ra0` 的 MRPTR 计算 `(spTop - 8) & Mask48` → `(spTop - 0x10) & Mask48`。注入前 `md5=9a5374c4a34bc81e9871b565d71e70ac`；注入后 `d85b0fb19b928929b5a4e8a6bf68cd22`（`git diff` 1 文件 1 行）。重建 `build_gem5.py --jobs 32` rc=0；探针 O0/O2 均 `rc=1`、`T1/T2/RANDOMIZED/CLONE_PATH` 4 行 `BUG`、`DONE fails=4`（FORK/NONTHREAD 仍 OK，证明只打 `ra0` 路径）。
- 还原：`cp` 回备份，`md5=9a5374c4a34bc81e9871b565d71e70ac` 与注入前备份相等、`git status --porcelain` 0 行；重建 rc=0；O0/O2 探针 `rc=0`、6 行 OK、0 BUG、`DONE fails=0`，回绿。
- 备注：审查过程中一次中间备份快照被自己的脚本覆盖，导致 `restore` 一度误报 DIFF；已改用补丁文件重放（rm 目标文件 + `git apply` 该补丁）+ md5 比对恢复 `9a5374c4…`，源树 clean，属审查侧操作失误，非交付物缺陷。

**技术核对（spec-first）**：`sp_top = newsp + 0x10010`（= 64 KiB MemRAS + 16 B func/arg 槽，16 B 对齐）与 `contract-abi`「`sp_top` 与 `newsp` 换算」逐字一致；`ra0` = `RACNT=0`、`MRPTR=sp_top-8`、`ra0[63:54]=0`、`ra1..ra63=0`、`setRasBase(0)`、`sp_top-8` 槽写 0（`SETranslatingPortProxy` 默认 `NextPage` 分配语义，与 `writeGuestBlob` 的 `copy_to_user` 注释一致）；`CLONE_SETTLS` 分支保持原逻辑未动；fork/`CLONE_VM|CLONE_VFORK` 等 `CLONE_THREAD` 不置位路径走 `doClone` 原分支复制父 RA，符合 DADAO-21「与 fork/非线程 clone 的边界」。

**约束核验**：只改 `sim/gem5/patches/src/arch/dadao/se_workload.cc.patch` + `sim/gem5/changelog.md` + 本任务书 ✓；不改 spec/contracts/LLVM/QEMU/内核/RTL/userland ✓；不升版本号 ✓；不 commit/push ✓（提交权归 architect）；未写共享源/构建树（共享 gem5 树 `git status` 0 行，且共享树 `se_workload.cc` blob 仍为本任务前版本）✓；临时文件按 `AGENTS.md` §8 落任务私有目录/证据目录 ✓；证据脚本默认段与注入段 phase 目录独立（`run-default`/`run-inj`）✓。

**finding（非阻断）**：F-R1 `make -k check` 在任务 worktree 内 `check-patch-tree` 28 problem（chipyard 20 + qemu 2 + gem5 2 + musl 4）——与完成区「24 problem = chipyard 20 + qemu 2 + gem5 2」不符，且 musl 4 项（`pthread_attr_setstack.c`/`pthread_create.c`/`pthread_arch.h`）未见于完成区；共享树另有 `--source-state gem5` `content=FAIL`（`HEAD=d5101addd792`，blob `f7ad0ed` 为本任务前版本，与共享树一致）。这些均属**他任务/共享树状态**，不在本任务变更集（本任务只改 gem5 补丁+changelog+任务书），且私有源根 `check-patch-tree`/`--source-state` 0 problem；判 Accepted 但在收尾提交前请 architect 复核共享树 replay 与他任务对齐。

**判决：Accepted**（快检查全量重跑 + 长跑证据按 §2 B 档输入绑定/抽样/注入全过；独立注入红→还原→回绿已验；约束无违反）。遗留：`m24-toolchain-002` 合入后的 musl 线程栈 MemRAS 联调（真实 `pthread_create`/自定义栈线程），已在完成区「遗留问题」登记，不阻断本任务。

### 第 1 轮 architect 交叉复核（/complete 步骤 2.5）

**结论**：维持 reviewer `Accepted`。逐项对 `contract-abi`/`DADAO-21 §3.5` 复核 `doCloneThread` 新栈线程 `ra` 初始化：`sp_top=newsp+0x10010`（`ThreadCloneStackOffset=0x10010`）、`ra0=(sp_top-8)&(2^48-1)`（`Mask48` 零掉 `[63:48]` ⇒ `RACNT=0`、`MRPTR=sp_top-8`、`[63:54]` SBZ=0、高 16 位 0）、`ra1..ra63=0`、`childIsa->setRasBase(0)`、`sp_top-8` 槽写 0；`doClone` 的 fork/非 `CLONE_THREAD`（含带新栈 `CLONE_VM|CLONE_VFORK`）路径仍整组复制父 `RaBase` 并复制 `rasBase`，`CLONE_SETTLS` 原逻辑保留，均符合边界契约。

**核验**：`git diff master...HEAD` 变更集恰为 3 文件（`se_workload.cc.patch`/`changelog.md`/本任务书），与完成区「修改文件」逐项一致；版本号未升、`sim/gem5/series` 118 不变（`se_workload.cc` 第 86 行）；完成区 9 行 ≤30；无运行期/宿主路径；补丁新增注释仅 ABI 约定/边界事实，无任务号/日期/辩解句；`sim/.manifests.toml` 为组件清单（无文件级枚举），仅改已跟踪文件，无新增/删除/改名，`check-manifests-guard` 无游离清单。

**F-R1/F-R2 处置**：确认非阻断、仅记录——共享树 `check-patch-tree` 28 problem（chipyard 20+qemu 2+gem5 2+musl 4）与 `--source-state gem5 content=FAIL` 均属并发他任务未合入 / 本任务补丁未 replay 的共享树状态，不在本任务文件集；私有源根 `check-patch-tree`/`--source-state` 0 problem 已由 reviewer 与完成区双重印证。合并时由主会话 `replay_source.sh gem5` 后复核共享树，不阻断本任务。
