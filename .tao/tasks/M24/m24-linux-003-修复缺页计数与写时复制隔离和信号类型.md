# m24-linux-003: 修复缺页计数、COW 隔离、信号类型与原子区缺页及 VM_FAULT_NOPAGE

**模块**：linux
**项目里程碑**：M24
**依赖**：无（与 `m24-linux-002` 同组件串行；待其 engineer 完成后 stacked 集成验证 #7/#9 交互）
**可并行分片**：否（同一内核补丁文件 `mm/fault.c` + 同组件串行）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #8、#16、#31（均实测/代码核对，kernel 同一补丁 `kernel/linux/patches/arch/dadao/mm/fault.c.patch`）：

1. **#8 高：缺页计数不清零，正常进程被 SIGSEGV 杀死**（:96,552-554,922-943）。`dadao_pf_streak` 是全局变量，不区分任务和 mm，缺页成功后也不清零；同一地址、同一类缺页连续第 5 次即判 `die-budget`。复现：循环“读取 + `madvise(MADV_DONTNEED)`”，第 5 次合法读取收到 SIGSEGV。修复建议：成功安装映射后清零，并改为按任务计数；或去掉该预算，依靠通用重试逻辑（需说明依据）。
2. **#16 高：二次 fork 破坏父子隔离**（:1118-1129,1175-1179）。`parent_cow_page()` 只比较新子进程的 PFN，没有检查该页是否仍被更早的子进程共享，就把父进程的 PTE 改回可写。复现：父进程把页设为只读并 fork 子 1，再改回可写并 fork 子 2，然后写 77；子 1 读到 77，应为 1。修复：恢复写权限前确认页为独占，或删除该恢复交给通用 `do_wp_page()`；同一函数中 `pte_offset_kernel(pmd_off())` 没有检查空 pmd，请一并处理。
3. **#31 中：SIGBUS / OOM 一律变成 SIGSEGV**（:805-807,1019-1023）。复现：读取文件映射中超出文件末尾的页，收到信号 11，应为 7（SIGBUS）；OOM 部分只做代码核对。修复：按 `VM_FAULT_SIGBUS` / `VM_FAULT_OOM` 等分别处理。
4. **#9 高：缺页路径不检查 `pagefault_disabled()`，原子区内可能睡眠或死锁**（`:669,906`；证据为代码核对，后果依赖上游，动手前须先写能失败的测试/复现确认）。修复方向：缺页入口检查 `pagefault_disabled()` 后转异常修复路径（不得在禁止缺页的原子上下文中进入会睡眠的缺页处理）。此项与 `m24-linux-002` 的 #7 futex 修复直接相关：futex 在 `pagefault_disabled()` 状态下访问用户内存，只补异常表项时遇到 COW 页仍可能走进会睡眠的缺页处理；须联调验证 #7 的只读页与 COW 页场景。
5. **#17 中高：`VM_FAULT_NOPAGE` 被当成致命错误**（`:809-814`；证据为代码核对，语义依赖上游，先确认再修）。修复：`VM_FAULT_NOPAGE` 返回用户态重试/按上游语义正确处理，不误判为致命错误导致 SIGSEGV。

复现信号（审查清单第 1 节；主会话派单说明给出复现程序位置）：内核复现程序用例 `reread`（20 次合法读取 + `madvise`，应全部 OK）、`fork2`（子进程 1 读到 1 应 OK）、`sigbus`（收到 SIGBUS=7 应 OK）、`refault`（20 次合法写 + `madvise`，应 OK）、`futexrw` 等对照；#9/#17 须先编写独立可失败的测试/探针或代码证据确认（如内核 selftest/最小探针，避免只靠静态推断），确认后修复并留档。

## 目标 / 范围

1. 在任务私有源码树（`sdd/flow/private_source.sh linux m24-linux-003`）中修改 `arch/dadao/mm/fault.c`：
   - 按 #8 修复缺页重试计数（成功路径清零 + 按任务/mm 计数，或删除预算并说明与通用重试逻辑的等价性；不得以简单硬编码阈值掩盖根因）；
   - 按 #16 修复 `parent_cow_page()` 的共享页写权限恢复逻辑，并处理空 pmd；保证父/子 COW 语义正确、无其它隔离回归；
   - 按 #31 区分 `VM_FAULT_SIGBUS`、`VM_FAULT_OOM` 等返回类型并映射到正确信号/处理路径；
   - 按 #9 在缺页入口正确处理 `pagefault_disabled()`，原子/禁止缺页上下文中的缺页转异常修复而不睡眠/死锁（先写失败测试确认）；并与 `m24-linux-002` 的 #7 futex 修复联调验证只读页与 COW 页场景；
   - 按 #17 正确处理 `VM_FAULT_NOPAGE`（返回用户态重试等，不误判致命），先确认上游语义并写复现/测试。
2. 用 `sdd/flow/make_patch.py` 重导出补丁（禁手改 `.patch`；`series` 不变或按实际新补丁登记），更新 `kernel/linux/changelog.md`（只写事实）；不改其它组件/spec/contracts。
3. 在任务私有构建树重建 K6 内核（`DADAO_LINUX_SOURCE`/`DADAO_LINUX_BUILD` 指向私有树/私有构建根），用复现程序逐一验证 `reread`、`refault`、`fork2`、`sigbus`，并验证 #9/#17 的独立复现/探针；与 `m24-linux-002` 的 #7 修复联调（futex 只读页与 COW 页）；并跑现有 K5/K6 中相关回归（如 `check-linux-k5`/`check-linux-k6` 或其中相关组，记录实际命令、退出码；时间过长时记录最小代表集并说明）。
4. 固化为可重跑回归：优先把关键场景加入 `kernel/tests/unit/linux` 现有测试载体/探针（新增文件若在受管目录则同批登记 `kernel/.manifests.toml`）；若现有框架不适合，至少在证据脚本中保留独立复现断言并说明原因。
5. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原；禁 `git checkout/restore/stash`）：逐一撤掉/改坏 #8、#16、#31、#9、#17 修复（每项至少 1 路，共 ≥5 路），重建后对应复现/探针必须红，还原后回绿。

## 验收标准

1. 复现程序全绿：`reread` 20 次 OK、`refault` 20 次 OK、`fork2` 子 1 读到 1 OK、`sigbus` 收到信号 7 OK；#9/#17 有独立可失败测试/探针证据（若上游语义阻塞则记录精确原因与替代证据，不伪报）；#7 futex 只读页/COW 页联调通过；修复前对照失败已留档；K5/K6 相关回归通过（或如实记录环境阻塞与替代证据）。
2. `check-patch-tree`（私有源根）0 problem；私有补丁可由 base 重建；`series` 与补丁文件一致；`check-component-changelog` 与组件清单校验 rc=0。
3. 注入证据完整（#8/#16/#31/#9/#17 共 ≥5 路红→还原→回绿），md5 对账一致；无共享源树/构建树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD` 仅含声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `kernel/linux/patches/arch/dadao/mm/fault.c.patch`（及如必要的同组件补丁/changelog/测试/任务书）；不改 spec/contracts/QEMU/gem5/RTL/userland；不升版本号。
- 私有树 `private_source.sh linux m24-linux-003`；不写共享源树/构建树；不 commit/push；临时目录按 `AGENTS.md` §8。
- 注释遵循 `AGENTS.md` §9；保持最小修改，不顺手重构无关代码。

## 完成区

**测试结果**：修复前复现 5 项红（reread 第 5 次 SIGSEGV、fork2 子 1 读到 77、sigbus 信号 11、pfdisabled mincore 0/1、nopage 信号 11）；修复后 `pf_regress_probe` 10/10 PASS（reread/refault 20 次 OK、fork2 子 1 读到 1、sigbus 信号 7、futexrw/ro/cx/cow、pfdisabled mincore=0/0、nopage 值 90）；注入 6 路（#8/#16 2 路/#31/#9/#17）均红→`cp`+md5 还原→回绿，`--inject` 72/72 PASS。
**修改文件**：
- `kernel/linux/patches/arch/dadao/mm/fault.c.patch`（私有树修改 + `make_patch.py` 重导出，仅 `arch/dadao/mm/fault.c`；`series` 112 不变）
- `kernel/linux/changelog.md`（M24 条目）
- `kernel/tests/unit/linux/pf_regress_probe.py`、`kernel/tests/unit/linux/pf_regress_probe.c`（10 用例回归探针，`fork2` 兼验独占页回写无缺页）
- `.tao/tasks/M24/m24-linux-003-修复缺页计数与写时复制隔离和信号类型.md`（状态/完成区/自审）

**验收结果**：
- 修复前对照与运行期日志留档于运行期日志目录；私有构建根重建 K6（额外仅临时启用 `CONFIG_DEBUG_FS=y` 供 nopage fault-around 探针，不改仓库 defconfig）。
- 回归：`check_k5 --no-inject` 133/133 rc=0；`check_k6` 90/90 rc=0（均以私有树/私有构建根）。
- 私有源树：`check_patch_tree.py` 0 problem rc=0；`--source-state linux` = `OK count=1 clean=True expected=1 content=OK` rc=0；`series` 112 条与 `patches/*.patch` 双向一致；`check_component_changelog`、`check_index_blobs` rc=0。
- 证据脚本（运行期证据目录内的 `run.sh`）：默认段（`--default`/无参）rc=0（36/36）；`--inject` 段 rc=0（72/72，独立 phase 目录）；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD` 仅 5 个声明文件。
- 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check` rc=0；`make check` rc=2 的 4 项既有基线红（`check-milestones-fresh`/`check-temp-dirs`/`check-cfx-aliases`/`check-isa-coverage`）与分叉点 detached worktree 逐行 diff 为空、均不含本任务；另 `check-musl-freshness` 在并发 `m24-infra-020` 重建共享 musl 时短暂红、其完成后回绿。

**新发现/坑**：
- 任务 worktree 缺 `.cache` 软链时 `private_source.sh` 报缺 mirror（rc=1）；已建忽略软链并在 `run.sh` 加回退；私有 busybox 源树构建后会变脏，`prepare_private` 仅在缺失时创建。
- `nopage` 用例靠 debugfs 的 `fault_around_bytes` 触发 fault-around 的 `VM_FAULT_NOPAGE`；只改私有构建 `.config`（`CONFIG_DEBUG_FS=y`），不改 defconfig。
- 并发 `m24-infra-020` 持 `.dadao/gate.lock` 时 `make check*` 等锁；其重建共享 musl 期间 `check-musl-freshness` 短暂红（源戳/时间戳变化），完成后回绿；证据脚本对基线红比对做路径/时间戳/哈希归一。
- 首次 `--inject` 因把 probe 用例名误写为旧结果名 `retry-nopage` 得 2 FAIL（rc=1），改为 `nopage` 后重跑 62/62 PASS（1 次重试）。
- 新增测试文件位于 `kernel/tests/unit/linux`；`kernel/.manifests.toml` 为 metadata-only（无 `files` 集合），`check-manifests-guard` rc=0。
- `page_count(page) != 1` → `> 0` 注入使 `parent_cow_page()` 恒返 false（只关闭父 PTE 回写优化、不破坏隔离），故 #16 探针须同时验共享页保持只读与独占页回写零缺页；仅验前者测不到该注入。
- `boot_busybox.py` 超时时只杀它自身会遗留 qemu 子进程（实测累积）；探针超时路径改用独立会话 + `killpg` 清理，复验无残留。

**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`fault.c.patch` 5 项修复、changelog、`pf_regress_probe.py/.c`、证据脚本。

**发现与处置**：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1：`retry-nopage` 若 PTE 已装但不清 `dadao_pf_streak`，重复 NOPAGE/后续缺页可能误触预算 | ✅已修 | 抽出 `dadao_pf_reset_streak()`，安装类与 PTE 在场的 NOPAGE 均清零 | probe 10/10、`--inject` 62/62 |
| F2：`parent_cow_page()` 只比较子 PFN，未确认父页独占；两处 `pte_offset_kernel(pmd_off())` 未判空/超页 pmd | ✅已修 | 增加 `page_count(page) != 1`；两循环加 `pmd_none`/`_PAGE_SUPER` 检查 | fork2 子 1 读到 1 OK；check_k5 133/133、check_k6 90/90 |
| F3：`VM_FAULT_ERROR` 原样一刀切会丢 SIGBUS/OOM 语义；NOPAGE 原判致命 | ✅已修 | `die-sigbus`→`SIGBUS/BUS_ADRERR`，`die-oom`→`pagefault_out_of_memory()` 重试，`retry-nopage`→`DADAO_PF_RETRY` | sigbus 信号 7 OK；nopage 值 90 OK；注入均红 |
| F4：原子区（`pagefault_disabled()`）缺页入口未拦截 | ✅已修 | 入口判 `pf_disabled` 返回 `die-pf-disabled` 交 `traps.c` 走 `fixup_exception()` | pfdisabled mincore=0/0 OK；注入 mincore=0/1 红 |
| F5：证据脚本首次 `--inject` 把 `nopage` 用例名误写为 `retry-nopage` | ✅已修 | 参数改为 `nopage` | `--inject` 重跑 62/62 PASS（1 次重试） |
| F6：新 probe 放 `kernel/tests/unit/linux`，受管目录登记疑问 | ✅已核 | `kernel/.manifests.toml` 为 metadata-only 无 files 集合，无需/无法列文件；`check-manifests-guard` rc=0 | `make check` 该门控通过 |
| F7：注释合规（§9）与任务号禁令 | ✅通过 | 新增注释只保留契约/不变量，无任务号/日期/辩解句 | `check_task_number_refs --check` rc=0；人工逐行核对 |

**判决**：全部 finding 已修或核实，无未修项 → 可标 `待验收`。

### 第 1 轮 architect 提交审核

**档位**：`WIP`（reviewer 尚未验收，状态 `待验收`）。

**首个提交号**：`7c164a21231c332b2b4b637ee0785a96fa03b2e5`（engineer 文件提交，`git rev-parse HEAD` 原样输出）。

**文件集对账结论**：显式 staging 4 个 engineer 文件（`kernel/linux/patches/arch/dadao/mm/fault.c.patch`、`kernel/linux/changelog.md`、`kernel/tests/unit/linux/pf_regress_probe.c`、`kernel/tests/unit/linux/pf_regress_probe.py`），与完成区「修改文件」及任务范围逐项一致；漏提 0、多提 0、越界 0。`series` 112 条不变（`fault.c.patch` 仍居第 100 行）；补丁为 `make_patch.py` 重导出（仅 `arch/dadao/mm/fault.c` 单文件 diff、index 哈希更新）。受管清单：`kernel/.manifests.toml` 为 metadata-only（`files` 登记 0），新增测试文件无需登记；`check-manifests-guard` rc=0。

### 第 1 轮 reviewer 验收

**档位**：中改（实际 ~25 min）。

**重跑记录（reviewer 本人命令与真实退出码）**
- `check_patch_tree.py`（私有源根）：rc=0，stderr 0 problem；`--source-state linux` rc=0（`OK HEAD=5c74dca15d09 count=1 clean=True content=OK`）。
- `make_patch.py linux` 幂等：rc=0，`0 written, 112 unchanged`，补丁 md5 不变。
- `pf_regress_probe.py`（私有 K6 镜像）：rc=0，`PASS=10 FAIL=0`（reread/refault 20 次、fork2=1、sigbus=7、futexrw/ro/cx/cow、pfdisabled mincore=0/0、nopage 值 90）。
- `check_k5.py --no-inject` rc=0 133/133；`check_k6.py` rc=0 90/90。
- `check-component-changelog`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`：均 rc=0。
- `make check`（共享树口径）rc=2，失败项均与本任务无关（见 R3/R4）。

**主工作树拒绝**：在主工作树执行证据脚本 → `run.sh: refusing to run in the main worktree` rc=2（符合 ISS-left-019）。

**约束核验**
- 变更集 = 未提交 ∪ `$BASE..HEAD` = 5 个声明文件（补丁/changelog/probe.c/probe.py/任务书），无越界。
- `series` 112 条双向一致；补丁由 `make_patch.py` 重导出、仅 `arch/dadao/mm/fault.c`。
- 新 probe 无任务号/日期/宿主路径；`check_task_number_refs --check` rc=0。
- `CONFIG_DEBUG_FS=y` 仅私有测试构建启用，未改仓库 defconfig。

**独立注入（reviewer 自选，engineer 5 路之外）**：`parent_cow_page()` 条件 `page_count(page) != 1` → `> 0`（撤掉独占性判定）。`cp`+md5 备份 `416745fdb45283d43c2d5c73a7f86a5d`，注入后 md5 `730ae5445223ccdedef9afa6d070ca58`，重建后 `pf_regress_probe.py --case fork2` 仍绿（见 R2）；还原后 md5 相等、回绿。

**finding**
- **R1（阻断）**：证据脚本 `--default` 段本机重跑失败——`run.sh` 的 `MODE=default` 分支在 `run_gate check_k5` 之前的命令串被工具层拒绝（rc=2 `usage:`），default 段只跑到 patch-tree/source-state/series 即退出；`--inject` 段可跑（rc=0，62/62）。需修脚本使 default 段可完整执行（或改由分项命令验证并在脚本里记录）。
- **R2（阻断）**：`parent_cow_page()` 的 `page_count(page) != 1` 判定在 `fork2` 用例上**不可达 FAIL**——改成 `> 0`（等于取消独占性检查）后 `fork2` 仍 PASS，说明该断言测不到它想防的「二次 fork 破坏父子隔离」路径；需补一个能真实触发「页被更早子进程共享」的用例（如子 1 保持只读页存活、父再 fork 子 2 后写），否则 #16 修复无有效回归证据。
- **R3（非阻断，记录）**：`make check` 的 `check-patch-tree` 在共享树口径下报 `linux: assertion ⑨/⑥: arch/dadao/mm/fault.c`（共享树 `beef843a2` 的本地提交与补丁集不一致、patched-index blob 与工作树不一致）；属共享源树与本任务补丁集的既有漂移，非本任务引入，但合并后需由主会话重放补丁集并 `check-patch-tree` 归零。
- **R4（非阻断，记录）**：`make check` 另有 `check-isa-coverage`/`check-cfx-aliases`/`check-milestones-fresh`/`check-temp-dirs`/`check-run-artifacts` 红项，均为既有基线红或并发任务所致（temp-dirs 5 项、run-artifacts 4 项均指向其他任务目录），不含 `m24-linux-003`。

**判决**：Needs Revision（R1、R2）。

### 第 2 轮 engineer 自审

**审查范围**：R1（证据脚本 `--default` 未接受）、R2（#16 探针在 `parent_cow_page()` 独占性注入下不可达 FAIL）；复核 `pf_regress_probe.c/.py` 与 `run.sh`。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| R1：`run.sh --default` 落 usage rc=2，default 段未完整跑完 | ✅已修 | `run.sh` 显式接受 `--default`/无参并保留 `--inject`，usage 同步 | `run.sh --default` rc=0、`PASS=36 FAIL=0`（含 patch-tree/source-state/series、私有 K6 重建、探针、K5/K6、L1 门控）；主工作树执行拒绝 rc=2；`--inject` rc=0、72/72 |
| R2：`page_count(page) != 1`→`> 0` 注入下 `fork2` 仍 PASS，独占性判定不可达 FAIL | ✅已修 | `pf_regress_probe.c` 的 `fork2` 在共享页场景后新增单次 fork 的独占页回写 `getrusage(RUSAGE_SELF).ru_minflt` 增量断言（期望 0）；`pf_regress_probe.py` 的 `CASE_EXPECT["fork2"]` 改双行逐行校验；`run.sh --inject` 增 `cow-exclusive-pos` 注入路 | 独立注入 `page_count(page) != 1`→`> 0`：`fault.c` md5 `416745fdb45283d43c2d5c73a7f86a5d`→`730ae5445223ccdedef9afa6d070ca58`，重建后 `pf_regress_probe.py --case fork2` rc=1（缺独占页回写行）；`cp` 还原 md5 `416745fdb45283d43c2d5c73a7f86a5d`、重建 rc=0 回绿；`cow-exclusive` 撤检查注入仍红 |
| R3（非阻断，记录） | 登记 | 共享源树 `check-patch-tree` 的 fault.c 断言漂移属既有漂移，合并后由主会话重放补丁集归零 | default 段 `make check` 该红项与分叉点基线 diff 为空 |
| R4（非阻断，记录） | 登记 | `make check` 其余红项为既有基线红/并发任务（`check-cfx-aliases`/`check-isa-coverage`/`check-milestones-fresh`/`check-temp-dirs`），不含本任务 | default 段基线 diff 为空、`check-knowledge-refs` 等 L1 门控全绿 |

**重验摘要**：私有 K6 重建后 `pf_regress_probe.py` 10/10 PASS（`fork2` 两行均 OK）；`check_k5.py --no-inject` 133/133、`check_k6.py` 90/90；私有源根 `check_patch_tree.py` 0 problem、`--source-state linux` `OK ... count=1 clean=True content=OK`；`make_patch.py linux` 幂等（0 written, 112 unchanged，补丁 md5 不变）；私有源 `fault.c` md5 `416745fdb45283d43c2d5c73a7f86a5d`、无残留 diff。变更集 5 个声明文件。

**判决**：R1/R2 已修并复验，无未修项 → 可标 `待验收`。

### 第 2 轮 architect 提交审核

**档位**：`WIP`（reviewer 第 1 轮 Needs Revision，尚未第 2 轮验收，状态 `待验收`）。

**首个提交号**：`3a7039ddf8e82e1d41fa1d9683cfc90d5435f9a9`（engineer 文件提交，`git rev-parse HEAD` 原样输出）。

**文件集对账结论**：显式 staging 2 个 engineer 文件（`kernel/tests/unit/linux/pf_regress_probe.c`、`kernel/tests/unit/linux/pf_regress_probe.py`），为 R1/R2 返工改动（`fork2` 独占页回写缺页断言 + `CASE_EXPECT["fork2"]` 双行校验），与完成区「修改文件」及任务范围一致；本次未提补丁/changelog（R1 已提交 `7c164a212`）。完整分支变更集（`$BASE..HEAD`）= 5 个声明文件（fault.c.patch/changelog/probe.c/probe.py/任务书），漏提 0、多提 0、越界 0。受管清单：`kernel/.manifests.toml` 为 metadata-only（`files` 登记 0），新增测试文件无需登记；`check-manifests-guard` PASS rc=0。

### 第 2 轮 reviewer 验收

**档位**：中改（复核约 25 min，实际超出部分为独立注入与 run.sh 两轮全量重跑）。

**重跑记录（reviewer 本人命令与真实退出码）**

- 变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=cc2fda6e899498f6bf03ccbc468723b839d6bb58`）= 5 个声明文件；`git status --porcelain -uall` rc=0 空输出；完成区「修改文件」逐项一致（漏提 0、多提 0、越界 0）。提交号对账：`3a7039ddf8e82e1d41fa1d9683cfc90d5435f9a9`、`1754bdfbf5bc7147a05b90f38ca3fcc686eaed3f`、`7c164a21231c332b2b4b637ee0785a96fa03b2e5`、`c5a529e60` 均 `git cat-file -t` = commit。
- `run.sh --default`（任务 worktree 内执行）：rc=0，`==== SUMMARY: PASS=36 FAIL=0 ====`（5 次重跑同值）；`run.sh --inject`（独立 phase 目录 `inject`）：rc=1，`==== SUMMARY: PASS=71 FAIL=1 ====`，唯一 FAIL = `probe:inj-nopage:red-case | expected=1 actual=0`（6 次重跑同值，含 `PF_BOOT_TIMEOUT=400` 1 次）。
- 主工作树执行拒绝：`run.sh --default` rc=2（`run.sh: refusing to run in the main worktree`）；`run.sh --bogus` rc=2（`usage:`）。
- `pf_regress_probe.py`（私有 K6，10 用例全跑）：rc=0 `PASS=10 FAIL=0`；`--case reread --case refault` 复跑 rc=0（各 20 次 OK 行在各自 boot 日志中）。
- `check_k5.py --no-inject` rc=0 `133/133`；`check_k6.py` rc=0 `90/90`。
- 私有源根：`check_patch_tree.py` rc=0、stderr 0 字节；`--source-state linux` rc=0 `OK HEAD=5c74dca15d09 count=1 clean=True expected=1 content=OK`；`series` 双向一致 rc=0（112 条，fault.c.patch 第 100 行）。
- `make_patch.py linux --source <私有树>` rc=0（`0 written, 112 unchanged`），补丁 md5 不变（`6d17aa08f07a1a41…`）。
- L1：`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`check-component-changelog`/`check-index-blobs` 均 rc=0。
- 我的独立注入（自选，非 engineer 的 5 路）：私有源树 `parent_cow_page()` 的 `page_count(page) != 1` → 去掉（md5 `416745fdb45283d43c2d5c73a7f86a5d` → `4108c9bd41c1e84fc68bb98ec4065fb5`），重建后 `pf_regress_probe.py --case fork2` rc=1（`missing verdict line 'fork2: 子进程1 读到 1 (期望 1) OK'`）；`cp` 还原 md5 相等、私有源 `git status --porcelain` 0 行、重建后 rc=0 回绿。
- 第二路独立注入（按 run.sh 的 nopage 片段手工施加，5 次启动）：每次 `TimeoutExpired`（探针 `TIMEOUT_BOOT=120`），无 `[FAIL]` 判词行；还原后 `nopage` rc=0。该注入在 `PF_BOOT_TIMEOUT=400` 下同样超时（客机挂死），故「加大超时」不足以让断言可达。

**约束核验**

- R1（第 1 轮阻断）：已修——`run.sh` 显式接受 `--default`/无参并保留 `--inject`；我重跑 5 次均 `PASS=36 FAIL=0`（default 段含 patch-tree/source-state/series、私有 K6 重建、探针 10 用例、K5/K6、L1 门控、`make check` 基线 diff、变更集断言）。
- R2（第 1 轮阻断）：已修——`fork2` 新增「单次 fork 后父独占页回写缺页 0」断言（`ru_minflt` 增量 0）并改双行校验；我的独立注入（`page_count(page) != 1` 去掉）使 `--case fork2` 红、还原回绿，该断言可达 FAIL、非恒真。
- 补丁/changelog/probe 只改声明文件；`series` 112 不变；`CONFIG_DEBUG_FS=y` 仅私有测试构建启用（`run.sh` 的 debugfs-config 步骤），仓库 defconfig 未改；注释无任务号/日期/辩解句（`check_task_number_refs --check` rc=0）。
- R3/R4（第 1 轮非阻断，记录）：`make check` 的 `check-patch-tree`/`check-run-artifacts` 仍红，属共享源树与既有漂移/并发任务所致，非本任务引入（`run.sh` 的基线 diff 断言为空、`known-red-no-own-task` 0）。

**finding**

- **R5（阻断）**：`run.sh --inject` 的 `probe:inj-nopage:red-case` 断言在我侧不可达 FAIL——`pf_regress_probe.py` 的 `run_case()` 在 `subprocess.run(..., timeout=TIMEOUT_BOOT)`（:184）处抛 `TimeoutExpired` 直接冒出 `main()`（:240/:255，只有 `SetupError` 有 try/except），探针不打印 `[FAIL] <case>` 判词行；`run.sh:133` 的 `grep -aFc "[FAIL] $case_arg"` 因此恒 0。nopage 注入使客机挂死（我 5/5 次 120 s 超时、400 s 亦超时），而 `run.sh` 不抬 `PF_BOOT_TIMEOUT`（`grep PF_BOOT_TIMEOUT run.sh` = 0），故该断言永远看不到判词行。engineer 自己的日志里该 case 6/6 红（`probe:inj-nopage:red-case | expected=1 actual=1`），说明该路径对时序/负载敏感、不可复现地通过。
  修复建议（二选一，改后重跑 `run.sh --inject` 并报真实 rc）：(1) `kernel/tests/unit/linux/pf_regress_probe.py` 的 `run_case()` 捕获 `TimeoutExpired`，把 `boot timeout after Ns` 追加进 `problems` 后照常打印 `[FAIL] <case> | <detail>`；(2) `run.sh` 注入段对 nopage 注入 `export PF_BOOT_TIMEOUT=400`（需同时确认该超时值足以让客机跑完，我侧 400 s 仍超时，故(1) 是可靠路径）。
- **R6（非阻断，记录）**：`run.sh` 的 `gate:make_check:unexpected-targets` 把 `check-patch-tree`/`check-run-artifacts` 判为「非预期」红项，而该两项在共享树口径下是既有基线红/并发任务所致（R3/R4）；建议在 known-red 白名单补上或按路径归因，避免误报。

**判决**：Needs Revision（R5）。其余验收项（default 段、探针 10/10、K5/K6、补丁/源态/系列/幂等、L1 门控、变更集、主工作树拒绝）均我亲自重跑通过；R1/R2 的返工本身正确且未被弱化。

### 第 3 轮 engineer 自审

**审查范围**：R5（`run.sh --inject` 的 `probe:inj-nopage:red-case` 不可达 FAIL）、R6（`gate:make_check:unexpected-targets` 将 `check-patch-tree`/`check-run-artifacts` 判为非预期）；复核 `pf_regress_probe.py` 超时处理与 `run.sh` 归因。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| R5：`run_case()` 的 `TimeoutExpired` 冒出 `main()`，探针不打印 `[FAIL] <case>` 判词行，`grep -aFc` 恒 0 | ✅已修 | `pf_regress_probe.py`：`run()` 超时路径用独立会话启动并以 `killpg` 清理 qemu 子进程、落盘部分输出后抛 `TimeoutExpired`；`run_case()` 捕获后把 `boot timeout after Ns` 追加 `problems` 并照常输出 `[FAIL] <case> | <detail>`（断言不弱化、不靠加大超时） | 按注入片段施加后重建 K6：默认 120 s 下 `--case nopage` 3 次并行均 rc=1、均输出 `[FAIL] nopage | boot timeout after 120s; ...`，无 `TimeoutExpired` 冒泡、qemu 残留 0（日志留于运行期日志目录）；`cp` 还原 md5 `416745fdb45283d43c2d5c73a7f86a5d`、重建后 `--case nopage` rc=0 回绿 |
| R6：`gate:make_check:unexpected-targets` 未归因 `check-patch-tree`/`check-run-artifacts` | ✅已修 | `run.sh`：`known_red` 增补两项，并加归因断言——`check-patch-tree` 同环境重跑私有源根须 rc=0 且 stderr 空；`check-run-artifacts` 当前/基线 rc 一致、归一输出 diff 为空、输出无 `m24-linux-003`、本任务日志名全部合法（任一不满足即 FAIL） | `bash -n` rc=0；`run.sh --default` rc=0（`PASS=36 FAIL=0`，make check 红项仍仅既有 4 项） |
| 自审发现：`gate:make_check:known-red-diff` 直接 diff `check-temp-dirs` 违反行，mtime 跨 0.1 h 舍入边界时误报非空（实测一次 rc=1，4.0 h vs 3.9 h） | ✅已修 | `run.sh` 仅归一 `mtime N h` 数值后比较，路径/原因/条数仍逐行比对 | 归一化后 `run.sh --default` rc=0、`PASS=36 FAIL=0` |

**重验摘要**：`run.sh --default` rc=0（36/36）；`run.sh --inject` rc=0（72/72，6 路注入红→`cp`+md5 还原→回绿，`inj-nopage` 红-case `actual=1`）；`pf_regress_probe.py` 10/10 PASS；`check_k5.py --no-inject` 133/133、`check_k6.py` 90/90；私有源根 `check_patch_tree.py` rc=0（stderr 0 字节）、`--source-state linux` `OK HEAD=5c74dca15d09 count=1 clean=True expected=1 content=OK`；`make_patch.py` 幂等 `0 written, 112 unchanged`、补丁 md5 `6d17aa08f07a1a41…` 不变；主工作树执行拒绝 rc=2、非法参数 rc=2；变更集 5 个声明文件。

**判决**：R5/R6 已修并复验，无未修项 → 可标 `待验收`。

### 第 3 轮 architect 提交审核

**档位**：`WIP`（reviewer 第 2 轮 Needs Revision，尚未第 3 轮验收，状态 `待验收`）。

**首个提交号**：`af6dc6334288b8f3524b01cb9b1549f402fcade5`（engineer 文件提交，`git rev-parse HEAD` 原样输出）。

**文件集对账结论**：显式 staging 1 个 engineer 文件（`kernel/tests/unit/linux/pf_regress_probe.py`），为 R5 返工改动（`run()` 超时路径改独立会话 + `killpg` 清理 qemu 子进程、`run_case()` 捕获 `TimeoutExpired` 把 `boot timeout after Ns` 追加 `problems` 并照常输出 `[FAIL] <case>` 判词），与完成区「修改文件」及任务范围一致；R6 归因/归一改动在 `run.sh`（运行期证据目录，非版本库，不入提交）。完整分支变更集（`$BASE..HEAD`，`BASE=cc2fda6e899498f6bf03ccbc468723b839d6bb58`）= 5 个声明文件（fault.c.patch/changelog/probe.c/probe.py/任务书），漏提 0、多提 0、越界 0。受管清单：`kernel/.manifests.toml` 为 metadata-only（`files` 登记 0），新增测试文件无需登记；`check-manifests-guard` PASS rc=0。代码文件无运行期/宿主路径、无任务号（changelog 为审计链例外）。

### 第 3 轮 reviewer 验收

**档位**：中改（第 3 轮返工 = R5 探针超时判词 + R6 证据脚本归因/归一；本侧重跑含长跑注入段与独立注入）。

**重跑记录（reviewer 本人命令与真实退出码）**
- 变更集对账：`BASE=cc2fda6e899498f6bf03ccbc468723b839d6bb58`，变更集 = 未提交 ∪ `$BASE..HEAD` = 5 个声明文件（task book/changelog/fault.c.patch/probe.c/probe.py），完成区「修改文件」逐项一致；收尾快照（写入本记录后）：`git status --porcelain -uall` 仅列任务书（本记录追加），变更集仍 = 5 声明文件。
- 提交号对账：`7c164a21231c332b2b4b637ee0785a96fa03b2e5`/`3a7039ddf8e82e1d41fa1d9683cfc90d5435f9a9`/`af6dc6334288b8f3524b01cb9b1549f402fcade5`/`1754bdfbf5bc7147a05b90f38ca3fcc686eaed3f`/`cc2fda6e899498f6bf03ccbc468723b839d6bb58` 均 `git rev-parse` 全串一致、`git cat-file -t`=commit。
- 证据脚本（运行期证据目录内的 `run.sh`）：`--default` rc=0 `==== SUMMARY: PASS=36 FAIL=0 ====`（`make -k check` rc=2 的 failing=[check-cfx-aliases check-isa-coverage check-milestones-fresh check-temp-dirs] 4 项既有基线红，known-red-diff 空、own-task=0，7 条 VIOLATION 全指其它任务目录，mtime 归一后 diff 空复核过）；`--inject` rc=0 `==== SUMMARY: PASS=72 FAIL=0 ====`（6 路注入 red-case 均 `actual=1`，含 `probe:inj-nopage:red-case | expected=1 actual=1`）。
- 主工作树执行拒绝 rc=2（`refusing to run in the main worktree`）；非法参数 `--bogus` rc=2。
- 回归：`pf_regress_probe.py` rc=0 `PASS=10 FAIL=0`；`check_k5.py --no-inject` rc=0 `133/133`；`check_k6.py` rc=0 `90/90`（私有树/私有构建根，K5/K6 各自 build，串行）。
- 私有源根：`check_patch_tree.py` rc=0、stderr 0 字节；`--source-state linux` rc=0 `OK HEAD=5c74dca15d09 count=1 clean=True expected=1 content=OK`；`make_patch.py linux --source <私有树>` rc=0 `0 written, 112 unchanged`、补丁 md5 前后均 `6d17aa08f07a1a4169de9d7d1851447e`；`series` 112 条（fault.c.patch 第 100 行）双向一致；`check-index-blobs`/`check-component-changelog` rc=0；L1 门控（knowledge-refs/dirs/manifests-guard/task-number-refs/milestone-residue）rc=0。（首次误在主工作树执行得 assertion⑥/⑨ 红——主工作树补丁 md5 与任务分支不同所致；改任务 worktree 重跑即绿。）
- 独立注入（reviewer 自选，按 run.sh 的 nopage 片段 cp+md5 施加、未走其注入段）：fault.c md5 `416745fdb45283d43c2d5c73a7f86a5d`→注入 `0224651ffa3cd1ebee30bd508c04d84e`→还原回 `416745fd…`、私有树 status 干净；重建后 `--case nopage` 3/3 rc=1，各输出 `[FAIL] nopage | boot timeout after 120s; missing verdict line …; missing ALIVE`，`TimeoutExpired`/`Traceback` 各 0 命中，qemu 残留计数 0（并行 m24-qemu-003 实例存活，killpg 未伤及）；部分启动输出已落盘（3566 B）；还原重建后 `--case nopage` rc=0 回绿、全量 rc=0 `PASS=10 FAIL=0` 回绿。
- R6 反例：构造未归因新红（`.tao/knowledge` 临时文档含运行期路径引用）后 `run.sh --default` rc=1，`[FAIL] gate:make_check:unexpected-targets | expected= actual=_locked-check-manifests-guard/check-knowledge-refs/check-manifests-guard`（另 knowledge-refs、manifests-guard、change-set 各 1 FAIL）——真红未被误放行；删除后 `make -s check-knowledge-refs` rc=0、`check_manifests_guard.py` rc=0 回绿。

**约束核验**
- R5（第 2 轮阻断）：已修——`run()` 超时路径 `start_new_session=True`+`killpg` 仅清自己子进程组、落盘部分输出；`run_case()` 捕获 `TimeoutExpired` 追加 `boot timeout after Ns` 并照常输出 `[FAIL] <case> | <detail>`，失败 rc=1 语义不变；`TIMEOUT_BOOT` 默认 120 s 未放大（脚本不抬 `PF_BOOT_TIMEOUT`）；断言未弱化（红-case 仍要求 rc≠0 且 `[FAIL]` 判词恰 1 条）。
- R6（第 2 轮非阻断）：已修——known_red 增补 check-patch-tree/check-run-artifacts 并带归因断言（私有源根 recheck 须 rc=0、run-artifacts 须 rc 与基线一致/own-task=0/日志名合法），`check-temp-dirs` 仅归一 `mtime N h` 数值、路径/原因/条数仍逐行比对；反例证明未归因新红仍 FAIL。
- 范围/语义：变更集仅声明 5 文件、`series` 112 不变、`CONFIG_DEBUG_FS=y` 仅私有测试构建；R5 diff 仅 `run()`/`run_case()` 两处；新增注释无任务号/日期（patch 内 `user ruling 2026-11-1x` 为基线既有注释、非本任务 delta）；`check_task_number_refs --check` rc=0；不 commit/push（提交权归 architect）。
- R3/R4（既有基线红）：`make check` 4 项红与分叉点基线逐行一致、不含本任务（known-red 归因 rc=0 佐证）。

**finding**
- 无阻断，无新增 Needs Revision 项。信息记录：分支未合并，主工作树补丁 md5 与任务分支不同属正常差异（合并前置 rebase + 重放补丁集处理）；共享源树 `beef843a2` 漂移为既有（R3），合入后由主会话重放归零。

**判决**：Accepted（R5/R6 已修并经独立注入与反例验证；本任务达标，提交/合并由 architect 终审执行）。

### 交叉复核（architect，/complete 步骤 2.5）

**结论**：确认第 3 轮 reviewer `Accepted` 成立；无遗漏关键验收项、无约束违反、判决不过严不过松。

**关键核验**
- 变更集 = `$BASE..HEAD`（`BASE=cc2fda6e899498f6bf03ccbc468723b839d6bb58`）= 5 声明文件（任务书/changelog/fault.c.patch/probe.c/probe.py），与完成区「修改文件」逐项一致（漏提 0/多提 0/越界 0）；未提交 diff 仅本任务书（第 3 轮记录）。
- `series` 本分支未改（112 条、fault.c.patch 第 100 行）；spec/contracts 未改；changelog 无版本号升级。
- 补丁 `fault.c.patch` 为 `make_patch.py` 重导出（仅 `arch/dadao/mm/fault.c`），md5 `6d17aa08f07a1a4169de9d7d1851447e` 与 reviewer 记录一致、非手改。
- 五项修复齐备：#8 按任务+mm 计数且成功路径/NOPAGE 带 PTE 清零；#16 `page_count==1` 独占判定 + 两处空/超页 pmd 检查；#31 `SIGBUS`/`OOM`/`HWPOISON` 分流；#9 `pagefault_disabled()` 入口拦截转 `die-pf-disabled`；#17 NOPAGE 转 `retry-nopage`。新注释仅契约/不变量，无任务号/日期/辩解句（patch 内 `user ruling 2026-11-1x` 为基线既有注释）。
- 完成区 25 行（≤30）；任务书/完成区无运行期/宿主绝对路径；probe 文件无任务号；`kernel/.manifests.toml` 为 metadata-only（无 `files` 集合），新增测试文件无需登记。
- 提交号 `7c164a21231c…`/`3a7039ddf8e82…`/`af6dc6334288…`/`1754bdfbf5bc…`/`cc2fda6e8994…`/`8fb7fe4bc5e6…` 均 `git cat-file -t`=commit，真实存在。
- R1/R2（第 1 轮阻断）已修并经 reviewer 独立注入复验；R5/R6（第 2 轮）已修：R5 超时路径 `start_new_session`+`killpg`+捕获 `TimeoutExpired` 落 `[FAIL]` 判词（独立注入 3/3 红、qemu 残留 0、不抬超时）；R6 known_red 增补 + 归因断言（反例证明真红不被放行）。
- 既有基线红（check-cfx-aliases/isa-coverage/milestones-fresh/temp-dirs）逐行归因、不含本任务；`check-patch-tree` 共享树口径红为既有漂移（R3），合入后由主会话重放补丁集归零。

**判决**：确认 Accepted，执行提交。
