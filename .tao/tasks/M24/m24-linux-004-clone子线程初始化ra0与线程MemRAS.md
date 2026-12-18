# m24-linux-004: clone 子线程初始化 ra0 与线程 MemRAS

**模块**：linux
**项目里程碑**：M24
**依赖**：`m24-spec-004`（线程栈 MemRAS 口径，spec-first）
**可并行分片**：否（内核 `copy_thread`/clone 单组件；与其它 linux 任务串行）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #20（中高，待裁）：`kernel/linux/patches/arch/dadao/kernel/process.c.patch:276` 的 `copy_thread()` 对带新栈的 clone 子任务只设置 `rb1 = newsp`，没有为新线程设置 `ra0`/MemRAS 初值。用户 2026-12-18 裁定：**在线程栈分配时分配 MemRAS，位于栈顶下方 64 KiB，随 `sp_top` 随机化**；并同步修订 spec（`m24-spec-004`）。

按 `m24-spec-004` 的职责划分，本任务实现内核侧：
- 对于以新栈创建的子线程（`clone`/`copy_thread` 带 `newsp` 的线程路径；按 spec 明确 `sp_top` 与 `newsp` 的关系及是否区分 `CLONE_THREAD`/`CLONE_VM`），把子线程 `ra0` 初始化为 `RACNT = 0`、`MRPTR = sp_top - 8`、`ra0[63:54] = 0`，并保证 `sp_top - 8` 槽为 0（MemRAS 无效条目，供 `RACNT==0` 的 `ret` 判 `RASUF`）；
- 父线程 `ra0` 不变；fork 子进程仍复制父进程全部 `ra` 寄存器（既有规则）；内核自身 `ra0 = 0` 不变；
- 线程栈 MemRAS 区由线程栈分配器（musl `m24-toolchain-002`）负责映射/保留；内核不替用户分配该内存，但在 `clone` 新栈线程路径按 spec 设置子 `ra0`（若 `newsp` 已由 `__clone` 减去预留槽，按 spec 定义的 `sp_top` 对齐/偏移换算，禁止猜误差 8/16 字节）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh linux m24-linux-004` 建私有源树，修改 `arch/dadao/kernel/process.c`（`copy_thread`）及必要时相关架构头/测试，实现上述内核侧 `ra0` 初始化/边界处理；用 `sdd/flow/make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `kernel/linux/changelog.md`。
2. 在不写共享源/构建树前提下重建私有 K6/K5 内核，验证：
   - 新线程（pthread_create / raw clone 带新栈）子线程 `ra0` 初值符合 spec，`MRPTR = sp_top-8`、`RACNT=0`、顶槽 0；
   - fork 子进程仍继承父 `ra` 寄存器；内核模式/父线程 `ra0` 不被污染；
   - 在 `m24-toolchain-002` 就绪时可联调线程栈与 MemRAS 分配；若依赖未就绪，先以现有 musl + 内存布局探针验证 `ra0`/top 槽/边界计算，并记录联调待办。
3. 如现有测试载体适合，扩展 `kernel/tests/unit/linux/m18_pthread_probe.py` 或相应 probe 覆盖 `ra0`/MemRAS 初值；新增文件若在受管目录须同批登记 `kernel/.manifests.toml`；若仅靠运行期证据脚本，至少保留可失败断言。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：撤掉/改错 `ra0` 初始化或 top 槽处理，对应探针/回归必须红，还原重建后回绿。

## 验收标准

1. 内核 `copy_thread` 对带新栈子线程的 `ra0` 初始化与 spec 完全一致（含 `sp_top`/`newsp` 换算、top 槽 0、父线程/内核/fork 不回归）；真实构建与运行证据留档。
2. 补丁由私有树 `make_patch` 导出，私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs` rc=0。
3. 至少 1 路注入红→还原→重建回绿，md5 对账；无共享源/构建树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `kernel/linux/patches/arch/dadao/kernel/process.c.patch`（及必要同组件补丁/changelog/测试/本任务书）；不改 spec/contracts/QEMU/gem5/RTL/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 私有树 `private_source.sh linux m24-linux-004`；不写共享源/构建树；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh --default` 46/46 rc=0；`run.sh --inject` 54/54 rc=0；主工作树拒绝 rc=2。m18 pthread/raw clone 探针 57/57 PASS（1/1 boots）。失败原因：无。
**修改文件**：`kernel/linux/patches/arch/dadao/kernel/process.c.patch`（私有源树 `make_patch.py` 重导出）、`kernel/linux/changelog.md`、`kernel/tests/unit/linux/m18_pthread_probe.py`、本任务书。
**验收结果**：
- 实现：`copy_thread()` 对带新栈 `CLONE_THREAD` 子线程按 `sp_top = newsp + 0x10010` 设 `ra0 = sp_top - 8`（RACNT=0、`[63:54]=0`）、清 `ra1..ra63`、顶槽尽力写 0（映射属线程栈分配器职责，无映射不拒 clone）；`newsp` 非 16 字节对齐或 `sp_top > TASK_SIZE` 返回 `-EINVAL`；fork/无新栈/非 `CLONE_THREAD`（含新栈 `CLONE_VM`）继承父 `ra`，父线程与内核 `ra0` 不变。
- 探针（私有 K6 构建）：pthread 5 线程 `MRPTR == sp_top-8`、顶槽 0、高 10 位 0、4 线程 `sp_top` 互异、父线程 `ra0` 不变；raw clone 子 `ra0`/`ra1..ra63`/顶槽零写/父不变、fork 继承父 `ra`、非线程 clone 沿用父 `ra` 且不改栈顶槽、非对齐 `-EINVAL`。
- 注入（独立 phase）：改错 `sp_top` 偏移、撤顶槽零写、去掉 `CLONE_THREAD` 边界各使对应探针红；`cp`+md5 还原（md5 一致）、私有源 clean、重建后绿。
- 补丁/门控：私有源根 `check-patch-tree` 0 problem（14 patch set/553 patches）、`--source-state linux` `count=1 clean=True content=OK`；`make_patch` 0 written/112 unchanged；`series` 双向一致；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check` rc=0；`make check` rc=2，既有红 `check-cfx-aliases`/`check-isa-coverage`/`check-milestones-fresh`/`check-run-artifacts`/`check-temp-dirs` 逐项与分叉点基线 diff 为空（本任务 0 命中）。
- 变更集 = 未提交 ∪ `$BASE..HEAD` 恰 4 文件；无共享源/构建树写入。
**新发现/坑**：① 既有 raw clone 探针的子栈未按新 ABI 预留 MemRAS；内核顶槽零写按「有映射即写、无映射不拒」处理（映射属线程栈分配器职责），避免旧探针回归。② `CLONE_CHILD_CLEARTID` 指向 32 位 `int`，大端下探针 tid 字须用 `unsigned int`（用 `unsigned long` 会读到高半字未被清）。③ `pthread_getattr_np` 的 stackaddr = `sp_top - 0x10000`，`stackaddr + size + 0x10000` 即 `sp_top`。
**遗留问题**：无未完成项。备注：额外尝试进程初始上下文 `memras_probe.py` 时私有构建缺 busybox 产物（需先 `build-busybox`）rc=2；不属本任务门控，未重试，已继续以 `m18_pthread_probe.py` 与 L1 门控收口。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`copy_thread()` 新栈 `CLONE_THREAD` 的 `ra`/MemRAS 初始化与 `-EINVAL` 边界、顶槽零写策略；`m18_pthread_probe.py` 的 pthread/raw clone 探针与判据；证据脚本默认/注入/门控/变更集/主工作树拒绝。

- 逻辑正确性：`sp_top = newsp + 0x10010`、`ra0 = sp_top - 8`（`TASK_SIZE` 校验保证高位为 0、RACNT=0）、`ra1..ra63` 清零、fork/无新栈/非 `CLONE_THREAD` 继承父 `ra` 均与 `DADAO-21`/`contract-abi` 一致；父线程仅读不改。
- 设计与惯例：复用 `put_user`/既有私有源/`make_patch.py`；未引入外部依赖、未改函数签名、未动其他组件或 spec。
- 注释/出处：新增注释仅留 ABI 约定、`sp_top` 换算式与映射职责边界；无任务号/日期/人名/辩解句；`check_task_number_refs --check` rc=0。
- 防造假：构建/探针/三路注入/门控均真实运行；注入段 diff 非空、md5 变化、`cp`+md5 还原、私有源 clean；默认/注入 phase 目录与 tag 独立；证据脚本无 `tee` 吞码。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 探针 `raw_res.ctid` 用 `unsigned long`，大端下内核 32 位清零只写高半字，`ctid` 读到仍为 1 | ✅已修 | 改 `unsigned int ctid`；`raw_wait` 增加 `wait_ctid` 参数（fork 不要求清 tid） | 三路探针 `wait=1`；默认/注入段全绿 |
| F2 探针魔法 clone 标志与未用字段 `arg.ra0/expect_mrptr` | ✅已修 | 改用 `CLONE_VM/FS/FILES/SIGHAND/THREAD/SYSVSEM/CHILD_CLEARTID` 具名位；删未用字段、局部化 `expect_mrptr` | `python3 -m py_compile` rc=0；默认段 46/46、注入段 54/54 |
| F3 证据脚本 `raw-thread` 断言检索的是 guest 专有文本（探针日志只含判据行）、`make check` 归因受并发合并/计数行影响 | ✅已修 | 改断言检索探针判据行；里程碑/临时目录归因改为现场重跑当前+基线；run-artifacts 计数行归一化 | `run.sh --default` 46/46 rc=0、`--inject` 54/54 rc=0 |

**判决**：finding 全部已修；无未修 finding，状态置「待验收」。

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（reviewer 尚未验收，任务状态「待验收」）。
**提交 1**：`0ff4c3838c860bad9c8978d33e18b6d2ed7e175c`（`WIP: m24-linux-004 clone 子线程初始化 ra0 与线程 MemRAS`，3 文件：process.c.patch / changelog.md / m18_pthread_probe.py）。
**文件集对账**：变更集 = 未提交 ∪ `$BASE..HEAD`（BASE=`956e5dfc3`）恰 4 文件，与完成区「修改文件」逐项一致，全部在任务范围（约束段）内；无越界、无漏提、无多提、无 untracked 文件。`series` 112 行不变、`process.c.patch` 位置（第 84 行）不变；补丁为 `make_patch.py` 重导出（index `974164c2a`→`b32f2faed`、917→951 行），非手改。受管目录 `kernel/.manifests.toml` 本次仅改既有文件（无增/删/改名），无需改清单；`check_manifests_guard.py` PASS rc=0。
**finding 处置**：本次文件集审核无新增 finding；engineer 自审 F1–F3 均已修复并复验（见上轮）。

### 第 1 轮 reviewer 验收

**重跑记录**：
- 仓库根执行运行期证据目录内的 `run.sh --default`：`==== SUMMARY: PASS=46 FAIL=0 ====`，rc=0；`run.sh --inject`：`==== SUMMARY: PASS=54 FAIL=0 ====`，rc=0；主工作树执行同脚本：`run.sh: refusing to run in the main worktree`，rc=2。
- 过程注记：reviewer 首次运行因自建 `.out` 日志名触发 `check-run-artifacts:own-log-names`，非交付物缺陷；改为合规 `.log` 后重跑 46/46 rc=0。
- `m18_pthread_probe.py --tag default`：`57/57 checks passed`、`m18_pthread_probe: PASS (1/1 boots)`，rc=0；私有 K6 构建日志/EXIT 均落运行期日志目录。
- 私有源根 `check-patch-tree`：`14 patch set(s), 553 patches OK`，rc=0；`--source-state linux`：`count=1 clean=True expected=1 content=OK`，rc=0；`make_patch.py`：`0 written, 112 unchanged`，rc=0；私有源 `git status --porcelain` 空。
- `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check` 均 rc=0；`make check` rc=2，既有红 5 项与分叉点基线 diff 为空、本任务 0 命中。

**约束核验**：变更集=未提交 ∪ `$BASE..HEAD` 恰 4 文件（process.c.patch/changelog/m18_pthread_probe.py/本任务书），与完成区一致；提交号 `0ff4c3838c860bad9c8978d33e18b6d2ed7e175c`/`69c6459d77e08f19f9e1d5be74800235b46441a3` 存在；`series` 112 不变、补丁 `make_patch` 重导出非手改、受管清单 PASS、版本未升、spec/contracts/QEMU/gem5/RTL/userland 未改；任务书无运行期/宿主路径，新增注释无任务号/日期/辩解句。

**独立注入**（不沿用 engineer 三路）：对 `copy_thread()` 的 `childregs->ra[0] = sp_top - 8` 改为 `= sp_top`，`cp`+md5 备份/还原；md5 `9399bf20b37e3f73b30db807d30afbe9` → `6ab256a1af9ed99627e5c5b9c41cfb38` → `9399bf20b37e3f73b30db807d30afbe9`；重建后 `--tag reviewer-ra0` rc=1，`raw-thread mrptr == sp_top - 8`/`ra0 == sp_top - 8` FAIL、`m18_pthread_probe: FAIL (11 check(s) across 1 boot(s))`；还原后 `--tag reviewer-ra0-restore` rc=0、`PASS (1/1 boots)`，私有源 clean。

**finding**：
- F1（非阻断）：探针 `raw-thread news == sp_top - 0x10010` 为探针自算式自比（非内核判据），核心 `mrptr`/`ra0`/顶槽/`ra1..63`/父不变判据均非恒真且三路+独立注入均红；建议后续删该冗余项。
- F2（非阻断覆盖）：探针未构造 `sp_top > TASK_SIZE` 反例；代码 `newsp > TASK_SIZE - 0x10010` 已核对，建议后续补边界用例。

**判决**：Accepted（无阻断 finding；主会话可改「已验证」）。

### 第 1 轮交叉复核（architect /complete 步骤 2.5）

**判决**：复核确认 **Accepted**，无新增阻断 finding。

**关键核验**：
- `copy_thread()` 三路语义与 spec `DADAO-21` §「线程栈与 MemRAS」逐条一致：带新栈 `CLONE_THREAD` 按 `sp_top = newsp + 0x10010`（`__clone` 在 MemRAS 之下预留 16 字节 func/arg 槽）设 `ra[0] = sp_top - 8`（RACNT=0、`[63:54]=0`）、`memset` 清 `ra[1..63]`、`put_user(0, sp_top-8)` 顶槽；fork/无新栈/非 `CLONE_THREAD`（含新栈 `CLONE_VM`）沿用父 `ra`（`*childregs = *regs` 复制，仅 `CLONE_THREAD` 分支改 `ra`），父线程与内核 `ra0` 不变——与 spec §419 边界一致。
- `TASK_SIZE = _AC(1,UL)<<41`（`asm/page.h.patch:35`），`sp_top ≤ TASK_SIZE` ⇒ `ra[0] < 2^48`，MRPTR（48 位）可容、RACNT=0、`[63:54]=0` 自洽；`newsp & 15` 对齐校验与 spec §415 一致（`0x10010` 为 16 倍数，newsp 对齐 ⇒ sp_top 对齐）。
- 头文件齐备（`uaccess.h`/`string.h`/`asm/page.h` 已在 include 表）；`pt_regs.ra[64]` 确认（`asm/ptrace.h.patch:87`）；`series` 112 行不变、process.c 第 84 行；补丁 index `974164c2a`→`b32f2faed`、917→951 行，符合 `make_patch.py` 重导出。
- 完成区 10 行 ≤30；无运行期/宿主路径；版本未升；spec/contracts/QEMU/gem5/RTL/userland 未改；提交号 `0ff4c3838c860bad9c8978d33e18b6d2ed7e175c`/`69c6459d77e08f19f9e1d5be74800235b46441a3` 真实存在。

**非阻断项处置**：F1（`news` 自比冗余）、F2（缺 `sp_top > TASK_SIZE` 反例）均非阻断，代码已人工核对正确，留后续清理/补用例，不阻塞本任务收尾。
