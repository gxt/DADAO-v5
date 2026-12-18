# m24-qemu-003: linux-user 线程 clone 初始化 ra0

**模块**：qemu
**项目里程碑**：M24
**依赖**：`m24-spec-004`（线程栈 MemRAS 口径，spec-first）
**可并行分片**：否（QEMU linux-user clone 路径单组件）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #20（中高，待裁）：`sim/qemu/patches/linux-user/dadao/target_cpu.h.patch` 的 `cpu_clone_regs_child` 对 clone 子线程仅按 Linux 语义设置 `rb1 = newsp`、`rd8 = 0`，没有按 DADAO 线程栈 MemRAS 规则初始化子线程 `ra0`。用户 2026-12-18 裁定：**在线程栈分配时分配 MemRAS，位于栈顶下方 64 KiB，随 `sp_top` 随机化**；并同步修订 spec（`m24-spec-004`）。

按 `m24-spec-004`，本任务实现 QEMU linux-user 侧：当 `clone` 为子线程提供新栈（按 spec 明确 `CLONE_THREAD`/带 `newsp` 路径与 `sp_top` 换算）时，子线程初始 `ra0` 应为 `RACNT = 0`、`MRPTR = sp_top - 8`、`ra0[63:54] = 0`，并确保 `sp_top - 8` 槽为 0（若 musl 新栈 mapping 零填则已满足，仍需按契约核对/不破坏）；fork 子进程仍复制父 `ra` 全部寄存器，父线程 `ra0` 不变。线程栈 MemRAS 64 KiB 区间由线程栈分配器（`m24-toolchain-002`）映射，qemu-user 只需正确维护 `ra0` 初值/guest 行为，不替 guest 映射额外内存（除非 spec 明确）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh qemu m24-qemu-003` 建私有源树，修改 `linux-user/dadao/target_cpu.h`（`cpu_clone_regs_child` 或相应 `do_fork`/clone 路径，按实际代码位置）实现线程子 `ra0` 初始化；用 `sdd/flow/make_patch.py` 重导出补丁（禁手改 `.patch`；`series` 条目按实际），更新 `sim/qemu/changelog.md`（只写事实）。
2. 私有构建 `qemu-dadao`/`qemu-system-dadao`（不写共享源/构建树），用用户态线程探针（QEMU user；可配合 `m24-toolchain-002` 的 musl 线程栈 MemRAS）验证：子线程 `ra0.MRPTR = sp_top-8`、`RACNT=0`、顶槽 0、父线程 `ra0` 不变、fork 子仍继承父 `ra`、随机化下 MemRAS 随 `sp_top`；若 musl 任务未就绪，可用最小汇编或现有 clone 测试验证 `cpu_clone_regs_child` 结果并记录联调待办。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：撤掉/改错线程子 `ra0` 初始化，对应探针必须红，还原重建后回绿。

## 验收标准

1. QEMU linux-user 对带新栈子线程的 `ra0` 初始化符合 spec；fork/父线程/`CLONE_SETTLS` 等既有行为不回归；真实构建与运行证据留档。
2. 补丁由私有树 `make_patch` 导出、非手改，`series`/补丁一致、私有源根 `check-patch-tree` 0 problem、E1 clean/base+1；`check-component-changelog`/`check-index-blobs`/`check-qemu-forms` rc=0。
3. 至少 1 路注入红→还原→重建回绿，md5 对账；无共享源/构建树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `sim/qemu/patches/linux-user/dadao/target_cpu.h.patch`（及必要的同组件补丁/changelog/测试/本任务书）；不改 spec/contracts/LLVM/gem5/内核/RTL/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树/构建树；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：通过运行期证据目录内的 `run.sh`：默认段 34/34 PASS（rc=0）、注入段 45/45 PASS（rc=0）；失败原因：无。`make -k check` rc=2，失败目标逐行归因见「遗留问题」。
**修改文件**：`sim/qemu/patches/linux-user/dadao/target_cpu.h.patch`（私有源树 `make_patch.py` 重导出）、`sim/qemu/changelog.md`、本任务书。
**验收结果**：私有源树 `check-patch-tree` 0 problem、`--source-state qemu` `content=OK`（base+1 clean）；`make_patch` 1 written、复跑 0 written；私有 `qemu-dadao`/`qemu-system-dadao` 构建 rc=0；探针 O0/O2 各 7 项 OK、0 BUG、`DONE fails=0`：带新栈 `CLONE_THREAD` 子线程 `ra0.MRPTR=(sp_top-8)&48 位`、`RACNT=0`、`ra0[63:54]=0`、`ra1..ra63=0`、`sp_top-8` 槽 0（含预填非零被清零）、`sp_top` 16B 对齐且随线程栈变化、`CLONE_SETTLS` 生效、父线程 `ra0` 不变、fork 与非线程带新栈 `clone` 全量继承父 `ra`（`FORK`/`NONTHREAD OK`）；既有回归 `check_gpf_fragment` 2/2、`check_ptw_oob` 2/2、`check_pi_futex` 27/27、`user_mode_smoke` 94/94 均 rc=0；注入 I1（`sp_top` 偏移改 0x10000）O0/O2 探针红→`cp`+md5 还原→重建回绿，I2（撤顶槽零写）O2 探针红（预填槽用例）→还原→重建回绿；`check_component_changelog`/`check_index_blobs`/`check_qemu_forms`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check` rc=0；主工作树执行拒绝 rc=2；变更集=未提交∪`$BASE..HEAD` 恰为上述 3 文件。
**新发现/坑**：① 任务 worktree 无 `.cache` 镜像，`private_source.sh` 需临时借主工作树 `.cache` 软链（用完删除）；② musl `pthread_attr_getstack` 返回的 `base+size` 是 MemRAS 下沿（`sp_top-0x10000`），`sp_top=base+size+0x10000`，`pthread_join` 后线程栈已 unmap，顶槽须在 worker 内读取；③ 观察子线程初始 `ra` 须用裸 syscall clone 汇编在 `call` 前读取（否则 `call` 推栈使 `RACNT=1`），`__clone` 测试需等 CTID 清零再 unmap 线程栈；④ 无 MemRAS 的旧 libc 线程栈不保证 `sp_top-8` 有映射，顶槽零写按页可写尽力执行、不替 guest 映射。
**遗留问题**：`make -k check` rc=2，4 个失败目标逐行归因：① `check-patch-tree` 2 problem = qemu `linux-user/dadao/target_cpu.h` ⑥/⑨（本任务分支补丁未 replay 共享源，合并后 `replay_source.sh qemu` 消除）；② `check-isa-coverage`（2 项 `toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}` 与主工作树逐行同因）；③ `check-cfx-aliases`（`DADAO-12` 行号偏移 1 行，与主工作树同因）；④ `check-temp-dirs`（5 个他任务陈旧临时目录，与主工作树同因）；均不在本任务 3 文件变更集；其余 L1 全绿。无其它未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

- **审查范围**：私有源树 `linux-user/dadao/target_cpu.h`（导出补丁）、`sim/qemu/changelog.md`、探针与证据脚本（运行期证据目录内 `run.sh`/`poc/probe.c`）。
- **逻辑/边界**：`newsp != 0 && (flags & CLONE_THREAD)` 才初始化新线程 `ra`；`sp_top=newsp+0x10010`（64 KiB MemRAS + 16B `func`/`arg` 槽，与 `DADAO-21 §3.5`/`contract-abi §2.4` 一致）；`ra0=(sp_top-8)&0x0000FFFFFFFFFFFF` 使 `RACNT=0`、`ra0[63:54]=0`；`ra1..ra63=0`、`ras_base=0`；`sp_top-8` 槽按 `mmap_lock`+`page_check_range(PAGE_WRITE)` 写大端 0；fork/vfork/非 `CLONE_THREAD`（含带新栈 `CLONE_VFORK`）与 `CLONE_SETTLS` 原逻辑不变，父 `ra` 只读不改。`newsp` 是否为 0 与 16B 对齐由 libc 约定保证；cputlb user-mode 写用新建 `new_cpu` 的 `env`，实测生效。
- **设计/惯例**：复用 `cpu_stq_be_data`/`page_check_range`/`mmap_lock`；引入 `<sched.h>` 取 `CLONE_THREAD`、`exec/mmap-lock.h` 取锁声明；未改函数签名、未引入外部依赖、未动共享源/构建/安装根。
- **注释/出处**：新增注释仅规范/合约名称指针、槽语义与边界事实，无 `§数字`、任务号、日期、人名或辩解型句子；`git diff --check` rc=0。
- **防造假**：基线私有构建先跑探针红（5 BUG、`rc=1`）；修复后 O0/O2 7 OK/0 BUG；探针期望独立取自 spec/ABI（不读 QEMU 实现）；两路注入独立 phase 目录、注入前后 `git diff`/md5 变化、`cp`+md5 还原（无 `git checkout/restore/stash`）、还原后私有源 clean 并重建回绿；证据脚本默认/注入 phase 目录独立、主工作树拒绝 rc=2、变更集现场派生。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 顶槽零写 `page_check_range` 与 store 间无 mmap 锁，并发 unmap 可致宿主访问失效 | ✅已修 | 用 `mmap_lock()`/`mmap_unlock()` 包住检查与写并 include `exec/mmap-lock.h`；私有源 amend 后 `make_patch.py` 重导出 | 私有源 `check-patch-tree`/source-state rc=0；探针 O0/O2 7 OK/0 BUG；注入 I2 红→还原回绿 |
| F2 探针在 `pthread_join` 后读线程 MemRAS 顶槽（已 unmap）触发 SIGSEGV；`__clone` 后立即 `munmap` 与子线程函数尾声竞态 | ✅已修 | 顶槽读取移入 pthread worker；`__clone` 加 `CLONE_CHILD_CLEARTID` 等 CTID 清零后再 `munmap` | 默认段探针 O0/O2 `rc=0`/`DONE fails=0`；注入段 45/45 |
| F3 探针 `CLONE_PATH` 断言 `SP == newsp`，编译器函数帧会再下移 16B | ✅已修 | 按既有口径校 `sp` 落在 `newsp` 下方窗口内，保留 `MRPTR`/`RACNT=1` 精确断言 | O0/O2 `CLONE_PATH ... racnt=1 OK` |

**判决**：通过；所有 finding 已修，状态置「待验收」。

### 第 1 轮 architect 提交与文件集审核

- **档位**：`WIP:`（reviewer 尚未验收，状态 `待验收`）。
- **文件集对账**：变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=fd67d69aa4f2129bafe19eacb4017fe2409c31d4` = merge-base，HEAD=`f3789b284205aa0ce3b430af045b5e91dc86a654`，`$BASE..HEAD` 为 changelog+patch 2 文件，加未提交本任务书共 3 文件）恰为完成区「修改文件」声明 3 文件：`sim/qemu/changelog.md`、`sim/qemu/patches/linux-user/dadao/target_cpu.h.patch`、本任务书；无漏提/多提/越界、无未跟踪文件。补丁为 `make_patch.py` 重导出格式（`new file mode` + index hash 更新 `73b6113→5dad689` + `@@ -0,0 +1,79 @@`），非手改；`sim/qemu/series` 72 行不变（`target_cpu.h.patch` 仍在第 21 行，`git diff` 空）。`check_manifests_guard.py` rc=0 PASS（`sim/.manifests.toml` 无文件登记，受改文件不在受管清单）。
- **提交**：engineer 文件提交 `f3789b284205aa0ce3b430af045b5e91dc86a654`（2 文件，+45/-2）；本任务书提交见下一提交。未 merge master、未 push、未删 worktree、未改主工作树台账。

### 第 1 轮 reviewer 验收

**审查范围**：私有源树 `linux-user/dadao/target_cpu.h`（导出补丁）、`sim/qemu/changelog.md`、本任务书；运行期证据目录内 `run.sh`（默认/注入段）与 `poc/probe.c`。
**变更集**：`BASE=$(git merge-base HEAD master)`=fd67d69aa…、HEAD=b3eb2c396…，`git diff --name-only $BASE..HEAD` 与 `git status --porcelain -uall` 恰为声明 3 文件；`sim/qemu/series` 72 行、`git diff master -- sim/qemu/series` 空；`git diff --check` rc=0。
**重跑（真实输出/退出码）**：
- 运行期证据目录内 `run.sh --default`：rc=0，`checks=34 failed_checks=0`；`run.sh --inject`：rc=0，`checks=45 failed_checks=0`；主工作树执行 `run.sh --default`：rc=2（`refusing to run in the main worktree`）。
- 私有源根（以 `DADAO_SOURCE_ROOT` 指向）`check_patch_tree.py`：rc=0，`14 patch set(s), 553 patches OK`；`--source-state qemu`：rc=0，`OK HEAD=cb2d4d819c52 count=1 clean=True expected=1 content=OK`；`make_patch.py qemu --source <私有源>`：rc=0，`0 written`。
- 探针 O0/O2：`DONE fails=0`、7 OK/0 BUG；`check_gpf_fragment` 2/2、`check_ptw_oob` 2/2、`check_pi_futex` 27/27、`user_mode_smoke` 94/94，均 rc=0（计数取自本次重跑日志）。
- 门控独立重跑：`check_component_changelog`/`check_index_blobs`/`check_qemu_forms`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0。
- `make -k check`：rc=2，失败 4 目标：`check-patch-tree` 2 problem（qemu `target_cpu.h` 断言⑥/⑨，分支补丁未 replay 共享源，合并后消除）、`check-isa-coverage`（`llvm-isa-backend-matrix.{tsv,md}` 与真源不一致）、`check-cfx-aliases`（DADAO-12 行号 465→464）、`check-temp-dirs`（5 个他任务陈旧目录）。主工作树基线 `make -k check`：rc=2，失败 3 目标（isa-coverage/cfx-aliases/temp-dirs），错误集与任务树逐行相同；多出 check-patch-tree 1 项属分支补丁与共享源差异，非代码缺陷。
**独立注入（非 I1/I2 注入点）**：
- A：`if (newsp && (flags & CLONE_THREAD))` 改为 `if (newsp)` → `run.sh --default` rc=1，探针 O0/O2 rc=124（超时）、6/7 OK、无 DONE → 红；`cp`+md5 还原（md5 `ead6747348d19d926426b3e3bd465ef7` 相等）→ 重建回绿 rc=0。
- B：`ra0 = mrptr` 改为 `ra0 = mrptr | (1ULL << 56)`（高 16 位非零）→ `run.sh --default` rc=1，探针 O0/O2 rc=1、4 OK、3 BUG（T1/T2/RANDOMIZED）、`DONE fails=3` → 红；`cp`+md5 还原（md5 相等）→ 重建回绿 rc=0。
**约束核验**：仅改 3 文件、无 spec/contracts/LLVM/gem5/内核/RTL/userland、无版本号升级；补丁与私有源逐字节一致（diff rc=0）、`series` 72 不变、非手改；共享源/构建树未写；注释仅规范指针/不变量/边界事实，无任务号/日期/辩解句；`check_task_number_refs --check` 0 hits；任务书无运行期/宿主路径。
**finding**：F-A 任务书 architect 记录「BASE=fd67d69aa…= HEAD」笔误（HEAD=b3eb2c396…，BASE=merge-base）；属文档级小错，按 6.5 处置，不阻断。另：审查期间 master 由 fd67d69aa 前进至 e3c1c0455（他任务合并），BASE 不变、与本任务 3 文件无交集，合并时按规则 rebase。
**判决**：Accepted。

### 交叉复核（/complete 步骤 2.5，architect）

- **结论**：复核确认第 1 轮 reviewer 判决 **Accepted** 成立，无遗漏关键验收项、无约束违反、判决不过严/不过松。
- **关键核验（独立重查）**：`HEAD=b3eb2c396…`、`BASE=$(git merge-base HEAD master)=fd67d69aa…`、`git diff --name-only $BASE..HEAD` 与 `git status --porcelain -uall` 恰为声明 3 文件；`git diff --check` rc=0；补丁为 `make_patch.py` 重导出（`new file mode` + index `73b6113→5dad689` + `@@ -0,0 +1,79 @@`），非手改；`sim/qemu/series` 72 行不变（`target_cpu.h.patch` 在第 21 行，`git diff master -- sim/qemu/series` 空）。补丁 `ra0` 三路语义与 `spec/DADAO-21「线程栈与 MemRAS」` 逐项对照：`sp_top = newsp + 0x10010`、`ra0 = (sp_top-8) & 0x0000FFFFFFFFFFFF`（`RACNT=0`、`ra0[63:54]=0`、`MRPTR=sp_top-8`）、`ra1..ra63=0`、`ras_base=0`、`sp_top-8` 槽在 `mmap_lock` + `page_check_range(PAGE_WRITE)` 下写大端 0；fork/vfork/非 `CLONE_THREAD` clone 与 `CLONE_SETTLS`/父线程路径未改。`SimRISC-00` 位布局确认 `ra0[53:48]=RACNT`、`ra0[63:54]=SBZ`，48 位掩码正确。补丁无任务号、注释仅规范指针/不变量/边界事实；`check_task_number_refs`/`check_knowledge_refs` 门控已由 reviewer 独立重跑 rc=0。版本未升（spec 0.9.5，本任务 3 文件不含 spec）。提交号 `f3789b284…`/`b3eb2c396…` 经 `git cat-file -t` 确认真实存在。
- **F-A 处置**：已最小修正 architect 记录措辞——`BASE=fd67d69aa…=HEAD，$BASE..HEAD 空` 改为 `BASE=fd67d69aa…=merge-base，HEAD=f3789b284…，$BASE..HEAD 为 changelog+patch 2 文件，加未提交本任务书共 3 文件`；不改既有事实/实现代码/其它记录。
- **提交**：本任务书（含 reviewer Accepted 记录 + F-A 修正 + 本条交叉复核）显式 staging 提交到分支 `m24-qemu-003`；未 `git add -A`、未 push、未合并 master、未删 worktree、未改主工作树台账。
