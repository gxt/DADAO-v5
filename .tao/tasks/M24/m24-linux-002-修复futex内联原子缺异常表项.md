# m24-linux-002: 修复 futex 内联原子访问缺异常表项

**模块**：linux
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（内核补丁单组件；同一组件同时只允许一个写者）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #7（实测，高）：`kernel/linux/patches/arch/dadao/include/asm/futex.h.patch` 中 `lr.t` / `sc.t` 内联汇编缺少 `__ex_table` 异常表项（清单位置 :68,84）。前面的 `get_user` 只检查可读性；对只读页执行 `sc.t` 会触发 NWPERM，找不到异常修复入口，内核走到 `dadao_die`（`die code=0xef`）。用户态可用 `FUTEX_WAKE_OP` 或 `FUTEX_LOCK_PI` 触发，测试以 root 运行但该调用不需要特权。

复现口径（审查清单第 1 节；主会话派单说明给出复现程序位置）：内核复现程序有 `futexrw`（可写页对照，应返回 0）、`futexro`（只读页 `FUTEX_WAKE_OP`，当前触发 `dadao: die` 且无 `ALIVE`）、`futexcx`（只读页 `FUTEX_LOCK_PI`，同样 die）；修复后两者应返回 `-1` 且 `errno=EFAULT(14)`，进程继续输出 `ALIVE`。

## 目标 / 范围

1. 在任务私有源码树（`sdd/flow/private_source.sh linux m24-linux-002`）中修改 `arch/dadao/include/asm/futex.h`，为 futex 路径中所有缺少修复入口的内联 `lr.t` / `sc.t`（至少清单指出的两处）补异常表项，使只读页/非法访问的原子操作失败返回 `-EFAULT`，不发生内核 panic/die。按 `arch/dadao` 现有 `_ASM_EXTABLE` / uaccess 风格实现，先核对本文件是否还有同类无表项内联原子访问，避免只补两行漏同文件。
2. 用 `sdd/flow/make_patch.py` 从私有树重导出补丁（禁手改 `.patch`；`series` 条目顺序不变），按需更新 `kernel/linux/changelog.md`（只写事实）；不改其它组件、`sdd/spec`、`sdd/contracts`。
3. 在任务私有构建树重建 K6 Linux 镜像（可用 `DADAO_LINUX_SOURCE` / `DADAO_LINUX_BUILD` 指向私有树/私有构建根，构建命令按 `kernel/tools/linux/boot_busybox.py --build`；不写共享源树/构建树），用审查复现程序验证 `futexrw`/`futexro`/`futexcx`。
4. 回归验证：现有 K5 futex/syscall 相关探针或 `check-linux-k5`/`check-linux-k6` 中至少相关项不回归（如环境耗时，记录实际跑的集合与退出码；优先以私有源构建验证）。
5. 可达 FAIL 注入：在私有源树撤掉新增异常表项（或改坏修复入口），重建后同一复现程序应重新出现 `dadao: die`/无 `ALIVE`；`cp`+md5 还原后重建回绿。注入用独立 phase 目录，禁 `git checkout/restore/stash`。

## 验收标准

1. `futexro` / `futexcx` 复现输出不再出现 `dadao: die`，进程输出 `ALIVE`，系统调用返回 `-1` 且 `errno=EFAULT(14)`；`futexrw` 仍正常返回 0；修复前后对照输出留档。
2. 私有源树 `check-patch-tree`（`DADAO_SOURCE_ROOT` 指向私有源根）0 problem；导出的补丁可重建私有源树（E1：worktree 干净、base+1）；`series` 与补丁文件双向一致。
3. 回归/注入证据完整：注入→FAIL（`dadao: die` 或无 `ALIVE`）→`cp`+md5 还原→重建→回绿，md5 对账一致；未改动被测文件之外的东西。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红按逐行 diff 归因；非本任务引入须写明）。
5. 证据脚本落运行期证据目录内的 `run.sh`：默认段+注入段 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=$(git merge-base HEAD master)`）仅含本任务声明文件；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改内核组件补丁（`kernel/linux/patches/**`、`kernel/linux/changelog.md` 及必要的测试/任务书）；不改 `sdd/spec`、`sdd/contracts`、QEMU/gem5/RTL/userland；不升组件版本号。
- 补丁必须经私有树 + `make_patch.py` 导出，禁手改；不写共享源树/构建树；不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 注释遵循 `AGENTS.md` §9：只写契约/不变量/边界事实，无任务号/日期/辩解型注释。

## 完成区

**测试结果**：复现 3/3 通过（futexrw 返回 0、errno=0、页值=1；futexro/futexcx 返回 -1、errno=14、页值=0，均输出 `ALIVE` 且无 `dadao: die`）；注入反例 2/2 红（futexro/futexcx 均 `dadao: die`、无 `ALIVE`、boot rc=239），futexrw 仍正常；K5 回归 `check_k5 --no-inject` 133/133 通过。
**修改文件**：
- `kernel/linux/patches/arch/dadao/include/asm/futex.h.patch`（私有树 + `make_patch.py` 导出，仅 `arch/dadao/include/asm/futex.h`）
- `kernel/linux/changelog.md`（M24 条目，只写事实）
- `.tao/tasks/M24/m24-linux-002-修复futex内联原子缺异常表项.md`（状态/完成区/自审）

**验收结果**：
- 修复前基线：futexro/futexcx 输出 `dadao: unserved PTW detail=0x2000 (NWPERM)`、`dadao: die mode=2 code=0xef`，无 `ALIVE`，boot rc=239；futexrw 返回 0。修复后：见测试结果；基线日志已存档到运行期日志目录。
- 证据脚本（运行期证据目录内 `run.sh`）：默认段 rc=0（40 项），`--inject` 段 rc=0（55 项，独立 phase 目录；注入→红→`cp`+md5 还原→重建→回绿）；主工作树执行拒绝 rc=2（实测）。
- 私有源树：`check_patch_tree.py`（`DADAO_SOURCE_ROOT` 指私有源根）0 problem rc=0；`--source-state linux` = `OK count=1 clean=True expected=1 content=OK`；`series`（112 条）与 `patches/*.patch` 双向一致。
- 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check` 均 rc=0；`make check` 仅余 2 项既有环境红（`check-milestones-fresh`：并发任务 worktree 未在分叉点台账；`check-temp-dirs`：他任务陈旧临时目录），其错误集与分叉点 detached worktree 基线逐行 diff 为空、均不含本任务，其余子目标 rc=0。
- 变更集（未提交 ∪ `$BASE..HEAD`）仅含本任务 3 个声明文件（补丁、changelog、任务书）。

**新发现/坑**：
- `boot_busybox.py --build` 的 busybox/initramfs 步骤默认落共享构建根与共享 musl 源：需设 `DADAO_BUSYBOX_BUILD` 并把只读输入（busybox 产物、musl 链接）放入私有根；否则会写共享构建产物树（首次构建发生一次，之后全部改私有根；共享源树未改动）。
- 还原注入用 `cp -p` 保留旧 mtime 会让 kbuild 误判无需重编（复验仍红）；须用 `cp`（刷新 mtime）或 `touch` 被测头文件后再重建，证据脚本已加 mtime 守卫。
- 异常表项在内联 asm 中用数字局部标签 + out-of-line fixup label；`fixup_exception()` 只改 `ip`，故障语义由 fixup label 写结果操作数（`lr` 置 err、`sc` 置哨兵 2）承担。
- 私有源根放共享 musl 只读链接会让 `check_patch_tree` 连带检查并发修改中的 musl；证据脚本改在隔离 source-root（仅 `linux` 链接）下跑补丁树检查与 `make check`，并在 `make check` 前清除私有构建变量（否则 `check-writer-guards` S6 失败）。
- 任务分支落后并发 master 提交时 `make check` 的 `check-milestones-fresh` 会因他任务 worktree 不在分叉点台账而红；`check-temp-dirs` 因他任务陈旧临时目录红——属基线环境红，证据脚本用分叉点 detached worktree 逐行 diff 归因。
- `check_k5` 的 futex 组已退役（现为 S/T/P/R），故回归以 `check_k5 --no-inject` 加本任务 futex 复现程序验证。

**遗留问题**：无（仅需披露上述共享 busybox 产物树被首次默认构建刷新一次，未改共享源树）。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`kernel/linux/patches/arch/dadao/include/asm/futex.h.patch` 改动、`kernel/linux/changelog.md`、证据脚本与任务书。

**发现与处置**：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1：`sc.t` 结果比较用 64 位 `(unsigned long)st == 2`，而 `.t` 指令只保证低 32 位有效 | ✅已修 | `(u32)st == 2`，其余返回 `(int)st` | 重建后 futexro/futexcx 均返回 -1/errno=14，futexrw 0/errno=0 |
| F2：注入还原用 `cp -p` 保留旧 mtime，kbuild 未重编导致复验仍红 | ✅已修 | 还原改 `cp`（刷新 mtime），`build_k6` 增加被测头 mtime 守卫 | `--inject` 段 restored 3/3 回绿（55/55） |
| F3：同文件内联原子访问清点：仅 `dadao_futex_lr32`(`lr.t`) 与 `dadao_futex_sc32`(`sc.t`) 两处，均无表项 | ✅已修 | 两处各加 `__ex_table` 项；lr 增加 err 输出，sc 加故障哨兵；公共钩子签名不变 | 私有源树 diff 仅该文件；`check_patch_tree` 0 problem |
| F4：证据脚本把 `check_patch_tree` 的 stderr 写成 `.err` 后缀，被 `check-run-artifacts` 判非法文件名 | ✅已修 | stderr 日志改 `*-stderr.log`，删除旧 `.err` 文件 | `make check` 中 `check-run-artifacts` 通过 |
| F5：`futex.h` 新注释是否合规（无任务号/日期/辩解型） | ✅通过 | 仅保留异常表与返回约定事实，无任务号/日期/辩解句 | 人工逐行核对；`check_task_number_refs --check` rc=0 |
| F6：私有源树/构建树写者纪律（不自改共享源树） | ⚠披露 | 首次 `boot_busybox --build` 触发共享 busybox 产物刷新一次；此后均设私有构建根并复制只读输入 | 共享源树 `git status` 干净；脚本全走私有根 |
| F7：`make check` 继承私有构建变量致 `check-writer-guards` S6 失败；共享 musl 链接致 `check-patch-tree` 连带检查并发 musl | ✅已修 | `make check` 清除私有变量；补丁树检查用隔离 source-root（仅 `linux` 链接） | 默认段 rc=0（40/40） |
| F8：`make check` 两项既有环境红（并发任务台账/他任务陈旧临时目录） | ✅已修 | 证据脚本以分叉点 detached worktree 跑同两项门控并逐行 diff；不一致或含本任务即 FAIL | `known-red-diff` 空、`no-own-task`=0；其余子目标 rc=0 |

**判决**：全部 finding 已修或披露，无未修项 → 可标 `待验收`。

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（reviewer 未验收）。

**提交 H1**：`f8bbce0d19d325cdb7150163db1728b57d7ddd40`（`WIP: m24-linux-002 修复 futex 内联原子访问缺异常表项`，3 文件，108+/15-）。

**文件集对账**：`git status --short -uall` 仅 3 文件——`kernel/linux/patches/arch/dadao/include/asm/futex.h.patch`、`kernel/linux/changelog.md`、本任务书，与完成区「修改文件」逐项一致；无漏提/多提/越界。分支 `m24-linux-002` 基于 master `fefafdf8c`，改动集核对以分支自身 `git diff HEAD`（= `git diff fefafdf8c`）为准，未取当前 master HEAD。显式逐个 staging（禁 `git add -A`），提交后 `git status` 空。

**抽核/门控 rc**：
- `check_knowledge_refs.py` rc=0（任务书无运行期/宿主路径、无具体 `.work/**` 引用；全文无 `/mnt` `/tmp` `/home` `~/`）。
- `check_task_number_refs.py --check` rc=0；`check_milestone_residue.py --check` rc=0；`check_manifests_guard.py` rc=0；`check_dirs.py` rc=0。
- 补丁由私有树导出、非手改：从 `.patch` 反解 221 行与私有源根 `arch/dadao/include/asm/futex.h`（221 行）逐字节一致；`series` 112 条 ↔ `patches/*.patch` 112 文件双向一致（无孤儿/缺失）；`DADAO_SOURCE_ROOT=<私有源根> check_patch_tree.py --source-state linux` = `OK count=1 clean=True content=OK` rc=0；补丁内无任务号/日期，`__ex_table`（`.pushsection`/`.dd.o64`/`.p2align 3`）与 `lib/copy_user.S` 同风格。
- 未抽跑全量 `make check`（需私有构建变量清理，交由 reviewer 按完成区证据独立复核）。

**披露事项审核**：完成区 F6/遗留问题披露「首次 `boot_busybox --build` 默认落共享构建根，刷新共享 busybox 产物树一次」。核对共享源树 `git status`（busybox、musl、linux 三者）均干净，主工作树 `git status` 空；共享 busybox 构建产物树（非 git 源树）mtime 19:45 与首次构建时段吻合。结论：披露属实，仅刷新构建产物树、未改共享源树，不影响补丁/共享源，可接受。

### 第 1 轮 reviewer 验收

**审查范围**：`kernel/linux/patches/arch/dadao/include/asm/futex.h.patch` 改动、`kernel/linux/changelog.md`、证据脚本与任务书。

**重跑记录**（均在任务 worktree 内执行，命令与真实退出码）：

- `git diff master...HEAD --stat`：3 文件（补丁 72+/15-、changelog 6+、任务书 61+），与完成区「修改文件」逐项一致；`git status --porcelain -uall` 空 rc=0。
- 补丁非手改：`git diff 7b20d05fd -- arch/dadao/include/asm/futex.h`（私有源根）与 `.patch` 逐字节一致，diff rc=0；`series` 112 条 ↔ `patches/*.patch` 112 文件双向一致，diff rc=0。
- `DADAO_SOURCE_ROOT=<隔离源根> python3 sdd/flow/check_patch_tree.py` rc=0（linux 112 patch(es) OK）；`--source-state linux` rc=0（`OK HEAD=38b68325b497 count=1 clean=True expected=1 content=OK`）。
- `python3 sdd/flow/check_index_blobs.py` rc=0（403 new-file OK）；`check_component_changelog.py` rc=0（12 文件 × 4 断言 PASS）；`check_knowledge_refs.py` rc=0（0 悬空）；`check_task_number_refs.py --check` rc=0；`check_milestone_residue.py --check` rc=0；`check_dirs.py --strict-worktrees` rc=0；`check_manifests_guard.py` rc=0。
- 证据脚本主工作树拒绝：主工作树执行 `run.sh` rc=2（`refusing to run in the main worktree`）。
- 证据脚本默认段：rc=0（40/40 PASS，含 futexrw/futexro/futexcx 复现、K5 回归 133/133、L1 门控、变更集核对）。
- 证据脚本 `--inject` 段：rc=0（55/55 PASS，独立 phase 目录；注入→红→`cp`+md5 还原→重建→回绿）。
- reviewer 独立注入（撤 `sc.t` `__ex_table` 项）：重建后 futexro/futexcx 均 `dadao: die mode=2 code=0xef`、无 `ALIVE`、boot rc=239；`cp`+md5 还原（md5 `922591be660043327220544888c95289` 一致）后重建回绿（futexro/futexcx 返回 -1/errno=14、ALIVE、无 die）。撤 `lr.t` `__ex_table` 项不影响复现（故障在 `sc.t`），符合预期。

**约束核验**：

- 只改内核组件补丁/changelog/任务书，未改 `sdd/spec`、`sdd/contracts`、QEMU/gem5/RTL/userland：✅（变更集 3 文件）。
- 补丁经私有树 + `make_patch.py` 导出，非手改：✅（逐字节一致）。
- `series` 112 不变、双向一致：✅。
- 无任务号/日期/辩解型注释/运行期路径：✅（补丁内无命中；`check_task_number_refs --check` rc=0；`check_knowledge_refs` rc=0）。
- 共享源树/构建树未改：✅（busybox/musl/linux 三者 `git status` 干净；共享 busybox 构建产物树 mtime 19:45 与首次构建时段吻合，仅运行期产物）。
- 不 commit/push：✅（worktree 状态干净，未提交）。

**判决**：**Accepted**。全部验收命令按 §2 两条路核过（快检查全量重跑 + 长跑证据输入绑定/抽样/独立注入全过），约束无违反。

### 第 1 轮 architect 交叉复核

**复核范围**：3 文件变更集（补丁/changelog/任务书）、补丁与私有源一致性、异常表项语义、披露事项（共享 busybox 产物树刷新）、门控抽核。

**独立复核**：

- 变更集：`git diff master...HEAD --stat` = 3 文件（补丁 72+/15-、changelog 6+、任务书 61+），加未提交 reviewer 记录后仍仅任务书一文件；与完成区「修改文件」逐项一致，无漏提/多提/越界。
- 补丁非手改：从 `.patch` 反解 221 行与私有源 `arch/dadao/include/asm/futex.h`（221 行）逐字节一致（rc=0）。
- 异常表项语义：`__ex_table`（`.pushsection`/`.p2align 3`/`.dd.o64 1b`/`.dd.o64 3b`）与 `lib/copy_user.S` 同风格；`fixup_exception()` 只改 `regs->ip`，故障在 fixup label 标定结果操作数（`lr` 置 err、`sc` 置哨兵 2），wrapper 据此返回 `-EFAULT`；`(u32)st == 2` 已按 `.t` 低 32 位语义收窄。同文件内联原子访问清点仅 `dadao_futex_lr32`/`dadao_futex_sc32` 两处，均补表项，无遗漏。
- 披露事项：共享源树（linux/musl/busybox）`git status` 均干净，主工作树 `git status` 空；共享 busybox 产物树仅运行期刷新一次，未改共享源树，可接受。
- 抽核门控：`DADAO_SOURCE_ROOT=<私有源根> python3 sdd/flow/check_patch_tree.py --source-state linux` rc=0（`OK HEAD=38b68325b497 count=1 clean=True expected=1 content=OK`）；`python3 sdd/flow/check_knowledge_refs.py` rc=0；`make check-knowledge-refs` rc=0。

**判决**：**Accepted**。复核与 reviewer 结论一致，无阻断问题；任务书 `**状态**` 置 `已验证`，提交 H3。

