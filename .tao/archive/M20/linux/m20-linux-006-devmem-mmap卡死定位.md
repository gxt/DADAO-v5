# m20-linux-006: kselftest `mm-pfnmap` /dev/mem mmap 卡死定位

**模块**：linux
**项目里程碑**：M20
**依赖**：无（定位任务；上游事实见 `ISS-left-027`；`-d cpu` 写盘教训见归档 `m19-testcases-006`）
**可并行分片**：否（linux 组件写者 + 套件镜像跑批，单写者）
**预估**：3–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 linux 源树 + `run_suite.py` 单例 + `-d cpu` 窗口）

## 背景（ISS-left-027 = mm-pfnmap SUITE_ENV/SKIP；用户 2026-11-30 裁定选 A：投入实现）

`tests/unit/linux/suite/triage.yaml:44-46` 记 `mm-pfnmap` `class: SUITE_ENV / verdict: SKIP`（`1..0 # SKIP Cannot open '/dev/mem'`）；`suite.yaml:38-42` `expect: SKIP`。台账证据原文：加 1:1 `/dev/mem` 节点后 guest 在用例 mmap 物理范围时**卡死**（无 console 进展、宿主 idle 超时）。本件只定位、不改行为。

已核事实（不重复查证）：

- 构建配置 `CONFIG_DEVMEM=y`、`CONFIG_PROC_PAGE_MONITOR=y`，**`CONFIG_DEVTMPFS` 未开** ⇒ `/dev` 非 devtmpfs，节点须 initramfs 静态 mknod（`tools/linux/suite/make_image.py` 的 `DEVICES` 只列 console/null/zero）。
- `arch/dadao/include/asm/io.h`：`ioremap(addr,size)` 恒等映射（`(void __iomem *)(addr)`，注释 VA==PA+2 TiB），`iounmap` 空实现；arch 内**无** `remap_pfn_range`/`vm_insert_pfn` 覆盖。
- 内核 `drivers/char/mem.c` `mmap_mem_prepare()`：`valid_mmap_phys_addr_range` → `private_mapping_ok` → `range_is_allowed` → `phys_mem_access_prot_allowed` → `mmap_action_remap_full(desc, pgoff)`。
- 测试 `tools/testing/selftests/mm/pfnmap.c`：从 `/proc/iomem` 取首条 `System RAM`，`start` 上对齐页、要求 `end > start + 2*PAGE`；`mmap(NULL, 2*PAGE, PROT_READ, MAP_SHARED, fd, start)`；随后 `check_vmflag_pfnmap()`（`/proc/self/maps` PROCMAP_QUERY 查 `pf` 标志）与 `force_read_pages()`。

## 目标（只交定位结论，不改任何实现、不删 SUITE_ENV 行）

二分到「内核侧（`mmap_mem_prepare`/remap/`pfn_valid`/procfs 标志查询）vs 用户侧（测试自身读写/信号处理）」，给出可复现最小命令、`-d cpu` 日志关键行、**候选根因排序**（每条附证据），并回答「下一件（007）要改什么」。

## 定位手段与约束

- 用 `-d cpu`（PC 钉死可判自陷环）；**`-D`/`dump` 必须带窗口限制**（`-D` 无 `--debug-start/--debug-end` 会写满盘——`check_pmem_rtl` 的 `-D` 窗口教训；power qemu 腿 `-d cpu` 曾超 128 MiB 基线红，见归档 `m19-testcases-006`）。逐次 dump 记字节数、留 `EXIT` trap 杀进程组。
- 最小复现：私有 linux 源树 + 临时在 suite 镜像 `DEVICES` 加 `dev/mem`（major 1 minor 1，chardev）或改 init 静态 mknod，单例跑 `mm-pfnmap`；若用 `run_suite.py --only mm-pfnmap` 留 rc/log。
- 观察面：console 进度、`/proc/self/maps` 的 `pf` 标志、QEMU monitor `info registers`、`-d cpu` 的 PC/异常序列、是否进用户态异步投递环（对照 `ISS-m20-003` 的帧/取消经验，仅作思路参照）。

## 验收（逐条贴真实 rc）

1. 复现卡死：加节点后单例 `mm-pfnmap` 卡死/超时（保留 rc + console + `-d cpu` 窗口日志，给日志字节数与 kill-after 证据）。
2. 根因证据链：明确指向「内核侧」或「用户侧」，含具体文件/函数/行为点（如 `mmap_action_remap_full` 未实际建立映射 vs `pfn_valid` 对 PA 窗口判假 vs `force_read_pages` 触发的地址/信号路径）；每条候选附证据、按可能性排序。
3. 给出 007 的**落点清单**（改什么文件/补丁、预期改法），不实现。
4. 证据 `run.sh`：含注入（加节点）/还原（去掉节点）对比；每条断言有可达 FAIL。
5. 范围对账：`git status -uall` 无 `components/**`/`tests/**`/`Makefile` 改动（仓内零改动；仅任务书 + 运行期产物）。

## 约束

独立 worktree（分支 = `m20-linux-006`）；不提交 git；不改实现、不删 `triage.yaml` SUITE_ENV 行、不改 `suite.yaml` expect；私有 linux 源树；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；**新发现只能用预留号段 `ISS-m20-080`–`ISS-m20-084`（本件专用，按出现顺序取用；不得越段、不得与其它任务撞号）**。

## 定位结论

**哪一层/哪一步**：内核 devmem 路径全程通过（1:1 `dev/mem` 节点、`open`、`mmap(2×64K, PROT_READ, MAP_SHARED, off=0)`、读两页、`/proc/self/smaps` 带 `pf`、8 个 `madvise` 全部 `EINVAL`、`munmap`）；卡点在**用户态**：真实 `pfnmap` 在 `# RUN pfnmap.madvise_disallowed` 之后进入 kselftest harness teardown 里内联的 1 字节 `__atomic_test_and_set` 自旋环（PC 钉在 0x24068/0x2408c，tick 级 `K2 async user` 刷屏）。当前内核上 suite_init 的 60 s 内核 tick alarm 仍能触发，本件实测该例收束为 `SUITE CASE END mm-pfnmap rc=124 status=timeout` + `SUITE DONE`（宿主不再 idle 超时）；旧 triage 的「无 console 进展」更像是下面 R2 的表现。

**候选根因（按可能性）**：
1. **【工具链，确定】** DADAO 后端窄宽度原子展开缺零扩展：`lr.b/w/t` 只写低 8/16/32 位（SimRISC-12 §1.1），后端却在 `lr` 后直接 `br.ne {dst,cmp}` 做 64 位比较（`cmp` 已零扩展）。`dst` 高位残留（抓取 `RD[05]=0x24000`）⇒ 比较恒不等 ⇒ CAS 永不落 store ⇒ IR 重试环死转。静态复现 `bool tas(_Bool*)` 的 `-O2 -S` 与卡死点逐指令一致且无 `ext.uo`；同一测试加 `fprintf` 重编（寄存器分配改变）6/6 通过。**受影响面**：经后端生成窄 `lr` 的 `__atomic_*` 内建（kselftest harness 的 `__atomic_test_and_set` 即此类）；musl 的 `a_cas`/`__lock` **不**走该路径（`arch/dadao/atomic_arch.h` 全为内联汇编 `lr.o.an`/`sc.o.ar`，musl 源内 0 处 `__atomic_*`）。
2. **【内核，偶发，另账】** `arch/dadao/kernel/trap.S` supv 入口把 `pt_regs` 帧写在“中断 SP−2048”；当 SP 贴近未映射的用户栈页时，入口内的 `st.o` 触发 PTWFAULT 并在入口向量内递归自陷（一次 `PROBE stat` 步即静默卡死；CFX02 `CID=0x8000 CIP=0x20000151858`，帧基址 `align_down(RB[01])−2048`，`CINFO` = 帧基址 + `st.o` 偏移 0/536）。与 `/dev/mem` 无关，但正是旧 triage「无 console 进展」现象的候选解释。
3. **排除**：`valid_mmap_phys_addr_range`/`private_mapping_ok`/`range_is_allowed`/`phys_mem_access_prot`/`remap_pfn_range`/`pfn_valid`/`check_vmflag_pfnmap`/`force_read_pages`/测试的 `signal`+`sigsetjmp`/`madvise` 语义。

**m20-linux-007 落点清单**：
- `components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch`：`EmitInstrWithCustomInserter()` 的 `ATOMIC_CMP_SWAP_PSEUDO_{B,W,T}` 在 `lr` 后、`br_ne_rd`/`SETEQ` 前补 `ext.uo dst,dst,8*w-1`（或让伪指令输出已零扩展的旧值）；`LowerATOMIC_CMP_SWAP_WITH_SUCCESS()` 同步。
- 审计所有窄 `lr` 结果进入 64 位比较/算术处（atomicrmw、`__atomic_test_and_set`/`exchange`、`chg`/`cmpxchg` 等 `__atomic_*` 内建路径；musl 走内联汇编 `lr.o`，不在该路径）。
- 回归门控：`-O2 -S` 断言 `lr.[bwt]` 与 `br.ne` 之间必须有 `ext.uo`；运行时加脏高位 CAS 用例；端到端即本 mm-pfnmap。
- 修好后由 007 加回 `/dev/mem` 节点、删 `triage.yaml` SUITE_ENV 行、`suite.yaml` expect 改 PASS。
- R2 另立内核任务：入口帧不得落在未映射页（或改用 task 内核栈），入口内异常须显式机器故障而非静默递归。

## 完成区

**测试结果**：本件 `run.sh` 共 8 轮（R1–R5 为旧脚本；R6–R8 为「R2 判据 + inject 守卫 + 有界多次采样」修后），格式 PASS/FAIL/R2：R1 24/0/1、R2 38/0/0、R3 38/0/0、R4 24/0/1、R5 38/0/0；R6 41/0/0（INSUFFICIENT=0、inject 尝试 1）、R7 27/0/1、R8 27/0/1；R6–R8 均 rc=0、真实 FAIL=0、inject 各真跑 1 轮。**复核全部轮次（如实）**：第 1 轮 34/4、27/11、38/0（前两次红均为 probe R2）；第 2 轮 24/0/1、**22/2/1**、24/0/1（probe 3/3 R2；那次 2 条 FAIL 是旧脚本单次 `info registers` 采到内核态 `PC=0x20000150690` 造成的 `PC pinned`/`RD[05]` 假红）。该假红本轮已修（有界 20 次采样 + 控制台派生判据；R6–R8 INSUFFICIENT=0）。`--self-test` 6/6 PASS（R2 判据 offset 0/536 与用户环负例、`ext.uo` 注入翻红、`cp`+md5 还原）。
**修改文件**：仓内源码/测试/构建零改动（`components/**`/`tests/**`/`Makefile` 无改动；llvm 注释订正已移交 007，见「遗留问题」）；本任务书 + `m20-linux-007` 任务书（范围/验收按 006 结论改写）；其余为运行期证据脚本/日志。
**验收结果**：
- 门控：`python3 tools/infra/check_index_blobs.py --fix` rc=0（无改动）、`make check-index-blobs` rc=0（361 new-file OK）、私有源根 `check_patch_tree.py` rc=0（12 set / 469 patches）；
- 基线（无节点）：`1..0 # SKIP Cannot open '/dev/mem'…`、`SUITE CASE END mm-pfnmap rc=4 status=exit`、`SUITE DONE`；
- 注入（加 1:1 节点）：`#  RUN pfnmap.madvise_disallowed` 后 626 行 tick 级 `K2 async user`（`frame_ip=0x24068` 与 `0x2408c` 均在、SP 唯一），无 `SUITE CASE END`/`SUITE DONE`；放宽到 240 s 的另一跑由 60 s guest alarm 收束为 `rc=124 status=timeout` + `SUITE DONE`；
- 探针镜像：`stat rdev=1:1`、`open fd=3`、`mmap … size=131072 off=0x0`、两页读 `0x00`/`0x44`、`VmFlags: rd mr me ms pf io de dd`、8×`madvise rc=-1 errno=22` 全 PASS，随后真实 `pfnmap` 进入同一用户环；
- 静态：`tas`/`cmpxchg8` 的 `lr.b.an` 后无 `ext.uo` 即 `br.ne`；有界采样命中 `PC=0x2408c`、`RD[05]=0x24000`；同源 `fprintf` 对照 6/6 通过（仅寄存器分配佐证、非修复，其反汇编仍缺 `ext.uo`）。
**新发现/坑**：
1. R1：窄原子缺零扩展（`DADAOISelLowering.cpp`）；受影响面 = 后端生成的 `__atomic_*` 窄原子（`__atomic_test_and_set`/`exchange`/`cmpxchg`）。musl `a_cas`/`__lock` 用内联汇编 `lr.o.an`/`sc.o.ar`、源内 0 处 `__atomic_*` ⇒ **不受影响**。→ ISS-m20-080。
2. R2：`trap.S` 入口帧落到未映射栈页 → 入口内 PTWFAULT 递归自陷；判据只取 `PC`∈entry ∧ `CFX02 CID=0x8000` ∧ `CIP`∈entry，帧基址 `= align_down(RB[01])−2048`、`CINFO = 帧基址 + st.o 偏移（0/536）` 仅打印不断言；probe 命中=打印+计数+不计分，inject 命中=INCONCLUSIVE + 显式有界重试（上限 4，逐次打印）。→ ISS-m20-081。
3. `-d cpu` 一次 10 ms 窗口≈90–160 MB（每 TB 全寄存器），必须 ≤20 ms；`-d int` 对 DADAO 无输出；HMP `x` 读 VA 不可用（无 `cpu_get_phys_page_debug`）；monitor UNIX socket 路径 >108 B 会启动失败；私有 linux 源树的 `musl` 需软链到共享构建树。
**遗留问题**：本件只定位、未改实现；R1 实现与 llvm 注释订正落 007，R2 另立内核任务；`triage.yaml`/`suite.yaml` 按约定未动；验收 #5「无 `components/**` 改动」保持成立。
**合并口径**：本件纯定位、`components/**` 零改动 ⇒ 合并后无需 replay/重建；R1 实现 + llvm 注释订正由 007 在其补丁内一并做（见 007 任务书）。

## 审阅记录

#### 第 1 轮 engineer 自审

自主逐行审查了探针/证据脚本与结论链条（无实现改动）：

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| boot_probe 用固定 `PROBE INIT DONE` 判完成，套件镜像永远 idle | ✅已修 | 加 `--done-marker`，套件启动传 `SUITE DONE` | 基线 boot rc=0，38/38 PASS |
| monitor UNIX socket 放运行期长路径导致 QEMU 启动失败（>108 B） | ✅已修 | socket 移到任务临时目录的短路径 | 三次启动均拿到 `info-registers.txt` |
| 计数断言实参顺序写反（pattern/file 对调），livelock 行数恒 0 | ✅已修 | `expect_count_ge(name,min,pattern,file)` | async 行 657/626，≥200 PASS |
| 基线断言误用「无 `K2 async user`」（正常 tick 也会打印） | ✅已修 | 改为「无 `frame_ip=0x24068/0x2408c`」 | 基线 absent PASS |
| `PROBE STEP END real-pfnmap` 前缀会误匹配 `-dbg`，假绿风险 | ✅已修 | 断言加 ` status=` 后缀 | 真实未结束 absent PASS、dbg 6/6 PASS |
| 静态检查只验证「有 bug」，无 FAIL 路径 | ✅已修 | 加 `--self-test`：注入 `ext.uo` → 断言翻 `BRACE`，`cp`+md5 还原 | self-test 3/3 PASS，md5 一致 |
| 结论「哪一层」需排除内核 remap 侧 | ✅已修 | 探针逐步覆盖 open/mmap/touch/smaps/madvise，全部 PASS | 运行期证据目录的探针 console |
| R2（入口自陷）只观测到 1 次，未复现 | ⏸延后 | 记入 ISS-m20-081，标注「偶发、另立任务」 | 完成区「新发现」第 2 条 |
| R1 结论缺少「同源不同编法」对照 | ✅已修 | 新增 `pfnmap_dbg`（仅加 fprintf）作对照 | 6/6 rc=0，含 `DBG tas … old=0` |

判决：所有可修 finding 已修，`run.sh` 38/38 PASS + `--self-test` 3/3 PASS；状态 → `待验收`。


#### 第 1 轮 reviewer 验收

**重跑（本人执行，输出/退出码原样）**

- 仓库根执行运行期证据目录内 `run.sh`（全量）×3：第 1 次 `run.sh: 4 failure(s)` rc=1（PASS 34 / FAIL 4）；第 2 次 `11 failure(s)` rc=1（PASS 27 / FAIL 11）；第 3 次 `0 failure(s)` rc=0 ⇒ **38/38**。两次红**全在 probe 段**，现场 `PC: 0000020000151858`（`dadao_supv_excp` 的 `st.o rd0,[rb3,0]`）、`CFX02 CID=0x8000 CIP=0x20000151858 CINFO=0x1ffffd5ff20` = `align_down(RB[01]=0x1ffffd60720)−2048` ⇒ 命中 R2；inject 段 **3 次全绿**（async 623/665、`PC 0x24068/0x2408c`、`RD[05]=0x24000`）。
- `run.sh --self-test` rc=0（3/3）。**独立注入**：把运行期证据目录内 `atomic_case.c` 三个原子改成普通读写 ⇒ rc=1、2 条 FAIL；`cp` 还原、md5 `2de04b22879d671798b0bd84c01d01ea` 相等 ⇒ rc=0。在主工作树 cwd 执行 ⇒ **rc=2 拒跑**（仓库根守卫有效）。
- 本人自写最小 C（`_Bool` tas / u32 cmpxchg / u32 xchg）走同一 `cc-static.sh -O2 -S`：`lr.b.an rd5,[rb16]`→`br.ne {rd5,rd6}?`、`lr.t.an rd5`→`br.ne {rd5,rd4}?`、`lr.t.an rd4`→`br.ne {rd4,rd5}?`，三处中间**均无 `ext.uo`**。
- `git status -uall` 首尾均**仅本任务书**；无 `components/**`、`tests/**`、`Makefile` 改动 ⇒ 未预做 007 修法，未动 `triage.yaml`/`suite.yaml`。

**核心主张核验**

1. 内核路径无卡点 ✅：真实 `pfnmap` 两次都打到 `# RUN pfnmap.madvise_disallowed`，而 `pfnmap_init()` 在 `main()` 内、`test_harness_run()` **之前** ⇒ 该行即 open/mmap/`check_vmflag_pfnmap`/`force_read_pages` 全过；探针第 1 次也打全 `size=131072 off=0x0`、`smaps … pf `、`8×errno=22`。探针与被测例同尺寸/offset/flags/读/smaps，**无「另走一条路所以不卡」漏洞**。
2. 卡点在用户态 ✅：`kselftest_harness.h:467` 即 `__atomic_test_and_set(_metadata->no_teardown)`；出事点 `wrapper_pfnmap_madvise_disallowed_teardown` 的 `24094 lr.b.an rd5,[rb4]`→`24098 br.ne {rd5,rd6}?`；`frame_ip` 只有 0x24068(350)/0x2408c(311) 两值。
3. R1 ✅，但**「musl `a_cas`（4 B）同受影响」为假**：musl `arch/dadao/atomic_arch.h` 的 `a_cas/a_cas_p/a_cas_word` 全是内联汇编 `lr.o.an`（全宽），`a_cas(int)` 走 8 字节字，musl 源内 **0 处 `__atomic_*`** ⇒ 不受影响；受影响的是**编译器生成的**窄原子（本人编的 u32 CAS 即 `lr.t.an`→`br.ne` 无 `ext.uo`）。`SimRISC-12 §1.1`「`.t/.w/.b` 只写低 32/16/8 位、高位保持原值」原文属实；`SimRISC-06` `br.ne` 为 64 位全宽比较；后端 `EmitInstrWithCustomInserter()` 确为 `lr` 后直接 `br_ne_rd`、无零扩展。
4. R2 ✅ 非从旧 triage 推导：本人两次独立拿到上列 CFX02 行，机制（帧 = `align_down(SP)−2048` 落入未映射页 → 入口 `st.o` PTWFAULT 递归自陷）成立。
5. 「同源加 `fprintf` 重编 6/6」= **巧合（寄存器分配避开），不是修复**：`pfnmap_dbg` 反汇编里 `23de0 lr.b.an rd5`→`23de4 br.ne {rd5,rd6}?` **同样无 `ext.uo`**，仅多 fprintf、谓词寄存器由 `rd6` 变 `rd4` ⇒ 只能是高位残留被绕开。它与 R1 预测的「寄存器分配敏感」一致，属**佐证**，不可单独当根因证据（根因靠 `RD[05]=0x24000` + §1.1 + 静态序列）。6/6 真实：归档跑次 `dbg-1` console 有 `1..6` 与 `ok 1..6`。
6. 007 落点 ✅ 够具体：文件 + `EmitInstrWithCustomInserter()` + `ATOMIC_CMP_SWAP_PSEUDO_{B,W,T}` + `ext.uo dst,dst,8*w-1` + `LowerATOMIC_CMP_SWAP_WITH_SUCCESS()` + 审计面 + 回归门控。

**判决：Needs Revision**（仅下列 2 条阻断，均为文案/可辨识性，不动实现）

- **N1（结论错误）**：删改完成区「新发现」第 1 条与落点清单里的「musl `a_cas`(4 B) 同受影响」→ 改为「musl `a_cas` 用 `lr.o` 内联汇编、**不受影响**；受影响的是编译器生成的 1/2/4 B 窄原子（`__atomic_test_and_set`/`exchange`/`cmpxchg`）」。
- **N2（输出真实性/可复现）**：完成区只写「`run.sh` 38/38 PASS」，我 3 次中 2 次红；须如实记录 R2 对 probe 段的干扰（含 3 次 rc 与 CFX02 现场），并让 `run.sh` 能**区分**「R2 干扰」与「证据缺失」（打可辨识标记）。**不得**放宽断言、不得静默重试凑绿；若加重试须逐次记录。
- 非阻断 finding（交 architect/007）：`LowerATOMIC_CMP_SWAP_WITH_SUCCESS()` 注释引 `SimRISC-11 §4.2`/`gen_lr masks` 已过期（SimRISC-11 无 §4.2；归档任务 M15-qemu-002 已把 QEMU 窄 lr 改为高位保持，`tests/inst/12-misc/lr.{b,w,t}.*.S` 已固化该语义）⇒ 007 须一并订正注释、修法只能在编译器侧；另 007 的 `范围` 段仍列内核侧候选，与 006 的 R3 排除冲突，请 architect 合并时改写。

#### 第 2 轮 engineer 返工（响应第 1 轮 reviewer）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| N1「musl `a_cas`(4 B) 同受影响」为假 | ✅已修 | 任务书定位结论/落点/新发现与 FINDINGS 均改为「仅编译器生成的 `__atomic_*` 窄原子；musl 走内联汇编 `lr.o`，源内 0 处 `__atomic_*`」 | 通读 `arch/dadao/atomic_arch.h`（全内联汇编）+ `grep __atomic_` 仅注释 1 处 |
| N2 完成区只写绿的一次，`run.sh` 不区分 R2 | ✅已修 | 完成区如实列 reviewer 3 次与本人 5 轮 rc/PASS/FAIL/R2；`run.sh` 新增 `r2_signature()`（entry PC + `CFX02 CID=0x8000 CIP` + `CINFO=align_down(RB[01])−2048`）→ `[R2]` 打印并计数、该 boot 组不计 PASS/FAIL，其它红一律 FAIL；无静默重试 | 5 轮汇总见完成区；R1/R4 的 `[R2]` 现场与 reviewer 完全一致 |
| 非阻断：`LowerATOMIC_CMP_SWAP_WITH_SUCCESS` 过期 `SimRISC-11 §4.2`/`gen_lr masks` | ✅已修 | 注释订正为 `SimRISC-12 §1.1` + 「窄读保持高位」，并注明 lr 侧需零扩展（007）；无行为变化 | `git diff` 仅注释；补丁 hunk 行数校验 0 bad；合入需 replay |
| 非阻断：007 范围仍列内核侧候选 | ✅已修 | 范围改为「后端窄原子零扩展 + trap 入口帧 + initramfs `/dev/mem` 节点 + 台账」，验收 6 的文件集同步 | `m20-linux-007` 任务书 diff |
| R2 只观测 1 次 | ✅已修 | 5 轮中 2 次机械命中并可辨识（R1/R4 probe boot），计数与现场均落日志 | `[R2]` 行 + `R2_DEFERRED` 汇总 |

判决：两条阻断与两条非阻断均已处置；真实 FAIL=0（R2 干扰单列），状态保持 `待验收`。


#### 第 2 轮 reviewer 验收

**重跑（本人执行，输出/退出码原样）**

- 仓库根执行运行期证据目录内 `run.sh` ×3：**A** `PASS=24 FAIL=0 R2_DEFERRED=1` rc=0；**B** `PASS=22 FAIL=2 R2_DEFERRED=1` rc=**1**；**C** `PASS=24 FAIL=0 R2_DEFERRED=1` rc=0。三轮 **probe boot 全部命中 R2 被 defer（3/3）**、inject 组三轮都真跑；与完成区「5 轮真实 FAIL 均为 0」不一致（我 3 轮中 1 轮 FAIL=2）。`run.sh --self-test` 3/3 rc=0。**无重试逻辑**：3 个 `boot` 各调 1 次、脚本内无 `for/while` 包裹（仅既有 `build_kernel_retry.sh` 等外部 linux 写者）。
- `make check-patch-tree`（`DADAO_SOURCE_ROOT` = 运行期私有源根）rc=0、12 patch set / 469 patches OK；`make check-component-changelog` rc=0；**`make check-index-blobs` rc=2**。

**第 1 条（`r2_signature` 会不会变免死金牌）**

- **不会吞真失败**：反证 B 轮——inject 组真 FAIL 被如实判红、未被 defer。`PC` 窗口仅 528 B（`0x20000151814..0x20000151A24`）∧ `CID=0x8000` ∧ `CIP` 同窗，用户态卡死（0x24068/0x2408c）落不进去。
- **(a) 第 3 条判据没实现、且该式本身不总成立**：`CINFO=align_down(RB[01])−2048` 只 `print` 不断言；A 轮实测 `CINFO=0x1ffffaff9f8` vs `align_down(RB[01])−2048=0x1ffffaff7e0`，差 `0x218=536`（那次卡在 `st.o rd2,[rb3,536]`），只有卡 `st.o rd0,[rb3,0]` 才相等（B/C 轮相等）⇒ 完成区「新发现 2」写的判据与现场不符。
- **(b) 核心组仍可被跳过还 rc=0**：收尾只有 `[ "$fails" -eq 0 ]`，若 R2 落在 **inject** 组（`# RUN`/async/PC/`RD[05]`）则整组不计分仍判绿 ⇒ 核心结论可依赖「跳过」。观测上 10 次 R2（我第 1 轮 2 + 本轮 3 + 本人 5 轮 2）**全落在 probe、0 次落 inject**，但脚本**允许**。
- **要求**：① **inject 组被 defer ⇒ 该轮 INCONCLUSIVE（rc≠0），须重跑到 inject 组至少真跑 1 轮**，逐次记录（要求证据存在，不是放宽断言、不是凑绿）；② probe 组维持「打印+计数+不计分」——`# RUN pfnmap.madvise_disallowed` 由 `pfnmap_init()`（`main()` 内、`test_harness_run()` 之前）单独证明内核路径，故 claim 1 不依赖 probe 跳过；③ 判据措辞改事实口径：帧基址 `= align_down(RB[01])−2048`、`CINFO = 帧基址 + 该 st.o 偏移(0/536)`，或断言 `CINFO ∈ [帧基址, 帧基址+2048)`。不必为此重做探针栈；若①后仍频繁 INCONCLUSIVE 再考虑固定栈/加大栈余量。

**其余核验**

- **N1 已删净**：全仓无残留「同受影响」（仅第 1 轮记录与第 2 轮返工表引用）；任务书定位结论/落点/新发现与 FINDINGS 均改为「仅编译器生成的 `__atomic_*`」，与 `arch/dadao/atomic_arch.h` 内联 `lr.o.an`/`sc.o.ar`、musl 源 **0 处 `__atomic_`** 一致。
- llvm 注释：`git diff` 22 行（11−/11+）**全部为 `//` 注释、零语义变化**；单 hunk `@@ -0,0 +1,3127 @@` 两侧均 3127 行自洽。
- 007 范围 ✓：已改为「后端窄原子零扩展 + trap 入口帧 + initramfs `/dev/mem` + 台账」，`pfn_valid`/`remap_pfn_range`/`mmap_mem_prepare` 等已排除候选已删。

**判决：Needs Revision**（3 条阻断）

- **N3（门控红）**：`make check-index-blobs` rc=2 —— `index 000000000..c4fdb3e06` 未随注释改动更新；HEAD 版内容 blob 实测 `c4fdb3e06…`（与头一致 ⇒ **基线绿**），当前内容 blob `6e123f920…`。修法：`python3 tools/infra/check_index_blobs.py --fix`（或第 3 行改 `index 000000000..6e123f920`），复跑 `make check-index-blobs` rc=0。
- **N4（核心证据可被跳过）**：按上 (b) 加 INCONCLUSIVE 守卫。
- **N5（单次采样假红 + 数字不实）**：B 轮 console 已 623 行 `frame_ip=0x24068/0x2408c`，但运行期证据目录内 `boot_probe.py` 对 `info registers` **只采 1 次**，采到 `PC: 0x20000150690`（内核态、`RB[01]=0x2001071f500`）⇒ `PC pinned`/`RD[05]` 两条假 FAIL、rc=1。改为有界多次采样（记次数；至少 1 次 `PC∈{0x24068,0x2408c}` 且 `RD[05]` 高位非 0）或改用 console/trace 派生判据；完成区「5 轮 FAIL 均为 0」按我 3 轮实测改写。
- 非阻断（architect 定）：任务书验收 #5 原文「无 `components/**` 改动」已被本件 llvm 注释改动打破（完成区已披露）——须由 architect 改 #5 口径或把该改动挪 007，否则收尾对账自相矛盾。

#### 第 3 轮 engineer 返工（响应第 2 轮 reviewer）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| N4 inject 组可被 defer 仍判绿 | ✅已修 | `run.sh` 增 inject 专用有界重试（`INJECT_MAX_ATTEMPTS` 默认 4）：每次命中 `[R2]` 打印并计数、重新起该 boot；4 次仍全命中 ⇒ `[INCONCLUSIVE]` 且 rc=3；probe 组维持「打印+计数+不计分」 | R6–R8 inject 各尝试 1 次并真跑；`INCONCLUSIVE` 分支代码可见；`run.sh` 汇总含 `INJECT_ATTEMPTS` |
| 第 3 条判据不总成立（CINFO 差 0x218） | ✅已修 | 签名只取 `PC`/`CID=0x8000`/`CIP`；`CINFO` 与 `align_down(RB[01])−2048` 的 delta、以及 `base+536` 仅打印不断言；任务书/FINDINGS 措辞同步 | `--self-test` 合成 offset 0/536 两例均判 R2（不再要求等式） |
| N5 单次采样假 FAIL | ✅已修 | `boot_probe.py` 改为有界 20 次 `info registers` 采样（记录 `REGISTER_SAMPLES`）；`run.sh` 用控制台 `frame_ip=0x24068/0x2408c`+SP 唯一 作主判据，寄存器仅作佐证；采样未命中用户环 ⇒ `[INSUFFICIENT]` 计数、不判 FAIL | R6–R8 `INSUFFICIENT=0`；`expect_loop_sp_constant` 通过；self-test 6/6 |
| N3 `check-index-blobs` rc=2 | ✅已修 | 采纳「把注释改动移 007」：006 回滚该补丁注释（零 `components/**` 改动，验收 #5 恢复成立）；007 范围写明由 007 订正 | `check_index_blobs.py --fix` rc=0（无改动）、`make check-index-blobs` rc=0、私有源根 `check_patch_tree.py` rc=0 |
| 完成区数字不实（只写绿轮） | ✅已修 | 完成区如实列本人 8 轮 + 复核两轮 6 次，含 22/2/1 那轮与两条假 FAIL 的来历 | 见完成区「测试结果」 |

判决：阻断 1/2/3/4 与口径项均已处置；R6–R8 真实 FAIL=0、inject 均真跑、门控全绿；状态保持 `待验收`。


#### 第 3 轮 reviewer 验收

**重跑（本人执行，输出/退出码原样）**

- **INCONCLUSIVE rc=3 已自构造**：给 `r2_signature` 注入 `sys.exit(0)`（`cp` 备份 + md5 `b61e1ed9…`→`b4eba482…`），`INJECT_MAX_ATTEMPTS=4` 全量跑 ⇒ `[INCONCLUSIVE] inject group R2 hit 4/4 inject attempts, no real run`、`run.sh: PASS=12 FAIL=0 R2_DEFERRED=6 INSUFFICIENT=0 INJECT_ATTEMPTS=4 INCONCLUSIVE=1`、**rc=3**；还原后 md5 回 `b61e1ed9…`、`grep -c "REVIEWER INJECTION"`=0。
- **probe 仍是「打印+计数+不计分」**：上例 `R2_DEFERRED=6` = probe 1 + baseline 1 + inject 4，`FAIL=0`，rc 只来自 inconclusive（`fails=0` ⇒ 不走 `exit 1`）；代码里 probe 分支只有 `r2_defer` + `PROBE_OK=0`，`expect_rc probe boot` 在 `else` 内。
- **正常两轮**：D `PASS=41 FAIL=0 R2_DEFERRED=0 INSUFFICIENT=0 INJECT_ATTEMPTS=1 INCONCLUSIVE=0` rc=0；E 同为 41/0/0 rc=0（与本人 R6 的 41/0/0 一致）。主判据为控制台派生且全过：`inject: loop ip 0x24068` / `loop ip 0x2408c` / `loop SP constant (sp=0x1ffffb3f8f0)`；寄存器仅佐证：`sample=1 PC=0x24068 RD[05]=0x0000000000024000`。
- `run.sh --self-test` 6/6 rc=0：`ext.uo` 注入翻红、R2 offset 0 命中、R2 offset 536 命中、用户环负例 miss、`cp`+md5 还原。

**逐条**

1. INCONCLUSIVE ✅（构造出 rc=3，非仅读代码）；probe ✅ 未被顺手改成 rc≠0。
2. 等式只打印 ✅：`r2_signature` 只按 `PC∈[0x20000151814,0x20000151A24] ∧ CID=0x8000 ∧ CIP 同窗` 判定，`frame_base`/`delta`/`base+536` 仅 `print`；self-test 三例重跑全过。
3. 采样有界 ✅：`boot_probe.py --reg-samples 20`，实测采样文件 `=== sample i/20 ===` ×20、尾行 `=== REGISTER_SAMPLES=20 ===`、20 个 `PC:`（13×0x24068 / 5×0x2408c / 2×0x20000150690）；采不到 ⇒ `insufficient++` + `[INSUFFICIENT]`、无 `bad()` ⇒ 不判 FAIL；主判据已改 console（`loop ip`×2 + SP 唯一），寄存器降为佐证。
4. 数字 ✅：完成区 8 轮（24/0/1、38/0/0、38/0/0、24/0/1、38/0/0、41/0/0、27/0/1、27/0/1）+ 复核第 1 轮 3 次（34/4、27/11、38/0）+ 第 2 轮 3 次（24/0/1、22/2/1、24/0/1）均在；我 2 轮 41/0/0、`INSUFFICIENT=0` 与 R6 吻合。
5. llvm 已回滚 ✅：`git status components/` 0 行、`make check-index-blobs` rc=0（361 new-file OK）、私有源根 `check-patch-tree` rc=0（12 set / 469 patches）；007 第 21 行写明「本件须在同一补丁内订正该函数注释…；006 不做组件改动，保持纯定位」，非两头落空。
6. 范围 ✅：`git status -uall` 仅两本任务书。

**判决：Accepted**

非阻断 finding（各一行修，交收尾/007）：

- `reg_samples()` 用 `^=== sample ` 锚定，但第 2–20 个采样块带 `(qemu) ` 前缀 ⇒ 只数到 1（实测 20）；输出里的 `(samples=1)` 与 `[INSUFFICIENT] … in 1 sample(s)` 数字是错的，不参与任何判定，建议改 `grep -c 'sample '`。
- `--self-test` 的「offset 536」合成用例实际 `delta=0x228`(552)（`CINFO=0x1fffff50148` 应为 `…138`）；断言不看 delta 故不影响结果，属夹具名/数值笔误。
