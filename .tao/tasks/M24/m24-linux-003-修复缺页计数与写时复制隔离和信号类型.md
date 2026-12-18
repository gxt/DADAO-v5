# m24-linux-003: 修复缺页计数、COW 隔离、信号类型与原子区缺页及 VM_FAULT_NOPAGE

**模块**：linux
**项目里程碑**：M24
**依赖**：无（与 `m24-linux-002` 同组件串行；待其 engineer 完成后 stacked 集成验证 #7/#9 交互）
**可并行分片**：否（同一内核补丁文件 `mm/fault.c` + 同组件串行）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）
