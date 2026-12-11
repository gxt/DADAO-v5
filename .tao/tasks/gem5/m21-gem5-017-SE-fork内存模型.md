# m21-gem5-017: SE fork/exec 地址空间复制与 256 MiB 池

**模块**：gem5
**项目里程碑**：M21
**依赖**：无（与 `m21-gem5-016` 独立；基于 M21 gem5 SE 基线）
**可并行分片**：否（`se.py`/`mem_pool.cc`/`process.cc` 单写者）
**预估**：8–16 h（粗估）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树）

## 背景（现状证据）

`configs/dadao/se.py --mem-size` 默认 `256MiB`；`src/sim/mem_pool.cc` 的 `MemPool::allocate` 在池尽时 `fatal`；gem5 `Process::clone` 对非 `CLONE_VM` 逐页 `replicatePage`。musl 在 RISC-V 上 `vfork()` = `syscall(SYS_clone, SIGCHLD, 0)`（无 `SYS_fork`）⇒ 整地址空间复制 + 同一池 ⇒ `functional/vfork` OOM。M20 changelog 已记「`CLONE_VM` 非线程 fork 仍复制地址空间」。实测：256MiB 时 91 s OOM；抬到 1GiB 后 OOM 消失但 4+ 分钟未跑完（需真修，不是只调默认值）。

## 范围

1. 先做根因测量：每进程实际驻留页、fork 复制量、execve 新旧映像峰值。
2. 再选实现：惰性/COW 页复制、或按进程分池 + execve 复用、或 fork 后共享只读页；不追求改 QEMU 语义。

## 接口规范

- 输入：`configs/dadao/se.py`（`--mem-size`）、`src/sim/mem_pool.cc`（`MemPool`）、`src/sim/process.cc`（`clone`/`replicatePage`）。
- 输出：fork/exec 内存模型修复 + 峰值实测。
- 约束：不改 `spec/`、`contracts/`；只改 `components/gem5/patches/**`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `functional/vfork`（含 `/bin/sh -c` 子例）在默认 256MiB 下 **pass**。
2. 内存峰值现场实测并写入任务书。
3. `fork`/`execve`/`wait4` 既有探针（`GEM5-025t` 59/59）**不回归**。
4. **注入**：关掉 COW/分池 ⇒ OOM 或断言 FAIL；`cp`+md5 还原 ⇒ 回绿。
5. 不改 `spec/`、`contracts/`；M21 SE 基线不回归。

## 约束

只改 `components/gem5/patches/**` + `components/gem5/series`/`changelog.md` + 本任务书；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：COW 页复制 vs 按进程分池 vs fork 后共享只读页——三者取舍以根因测量定，优先「最小改动 + 不回归 GEM5-025t」；实现后写清最终选型与理由。

## 根因测量（现场实测，2026-12-11）

口径：默认 `--mem-size 256MiB`、`--num-threads 64`；`functional/vfork`（static，guest root 提供 DADAO `/bin/sh`）。复现命令见运行期证据目录内的 `run.sh`。

- **基线（master `615466906` 的 `gem5.opt`）**：FS Minor 下 vfork **85 s** 后 `src/sim/mem_pool.cc:100: fatal: Out of memory`，期间 **23 次 loader 进程创建**：每次 vfork 的子进程从程序入口重新执行并再次 vfork，形成 fork 链。同二进制 atomic 侧不 OOM（2.08 s 通过）。
- **每进程驻留页**：vfork 用例父子各 **7–8 页**（≤0.5 MiB，64 KiB/页：映像 4 页 + 初始栈/MemRAS/sigtramp 若干）。fork 时 `replicatePage` 对子进程 `initState()` 已映射的同一批 vaddr 复用**子进程自己的帧**（`alloc_page=false`），fork 前后 free 均为 267517952 B，**不新增帧**。
- **fork 复制量**：复制量只与已触达的私有页成正比。`execmem` 的 32 MiB 已触堆 = **512 页**，fork 前后 free 268435456→200409088 B。
- **execve 新旧映像**：vfork 子进程 exec `/bin/sh` 时新映像 8 页（free 267517952→267452416 B，净 +1 页，sh 比测试映像大 1 页）；**不带归还**的基线在 5 次 vfork+3 次 exec 后永久占用 **21 页**（1.3 MiB），`execmem` 每轮 exec 泄漏 512 页，第 5 轮即 OOM。
- **1 GiB**：同一基线二进制改 `--mem-size 1GiB` 后 **300 s 仍未见 OOM（rc=124 超时，24 次进程创建）**，只是把 fork 链拉长；不采用调默认值。
- **修复后**：vfork atomic 2.08 s / Minor 1.88 s，均 rc=0（5 fork + 3 exec），free 回到 268435456 B（**0 泄漏**）。峰值：vfork 面（libc ELF）**1.06 MiB**（出自 `final-vfork-{atomic,minor}` 插桩日志）、forkprobe（59 检查 + pipe/64 KiB 堆）**1.69 MiB**、`execmem` **64.875 MiB**（父 32.9 + fork 子拷贝 32.9）；三者末态均 **0 泄漏**。

**T1 选型（结论）**：不采用 COW / 按进程分池 / fork 后共享只读页。数据表明 fork 复制量与已触达页成正比、本用例 0 新增帧；真正的 OOM 是 in-order CPU 的 fork 链与 execve 不归还旧地址空间。COW 还须同时拦截 TLB 写与 syscall `copy_to_user` 的功能写路径（`SETranslatingPortProxy` 绕过 TLB）并给 `MemPool` 加物理页引用计数；只读共享还须在 mprotect 转可写时拆共享。改动面与回归风险均大于测量到的需求，因此取「修 fork 子进程首次取指 + execve 归还（复用池）」这一最小精确解。

## 完成区

**测试结果**：`forkprobe`（M11 `GEM5-025t` 同面重建，59 条命名断言）宿主 x86-64 / `qemu-dadao` / gem5 SE 三侧 **59/59** 且 stdout 逐字节相同；libc static `functional/vfork`（含 `/bin/sh -c`）、`popen`、`spawn`、`fcntl`、`regression/daemon-failure` 在 gem5 SE atomic 全 **pass**，`functional/vfork` 在 **FS Minor** 也 **pass**（修前 85 s OOM）；`execmem`（32 MiB 已触堆 + 8 轮 fork+exec）默认 256 MiB **pass**（修前第 5 轮 OOM）；M21 基线 **FS 275 Minor = 275/275**、**libc 337 atomic = pass 331 / fail 0 / known-fail 3 / blocked 3**（M21 为 330/0/3/4，多 1 pass 为 `string_memset`，无回归）。
**修改文件**：`components/gem5/patches/src/arch/dadao/{inst.cc.patch,se_workload.cc.patch}`（2 份重导出；`series` 120 不变）、`components/gem5/changelog.md`、本任务书；运行期证据目录内 `run.sh`、`probe/{forkprobe.c,execmem.c}`、`measure_mem.py`、`se_minor_wrapper.py`、`syscall_abi.py`（不落 `components/**`）。
**验收结果**：`run.sh` 默认 18/18、`--gates` 7/7、`--regress` 4/4、`--measure` 17/17、`--inject` 12/12；私有树 `build_gem5.py` rc=0；`check-patch-tree --source-state gem5` OK（HEAD=af7f83a count=1 clean content=OK）+ 全量 534 patches OK；`check-gem5-decode` rc=0；`check_syscall_abi` 私有树/门控各 86/86；`check-component-changelog` rc=0；`check-knowledge-refs` rc=0。峰值：vfork 面 **1.06 MiB**（出自 `final-vfork-{atomic,minor}` 插桩日志）、forkprobe **1.69 MiB**、execmem **64.875 MiB**（父 32.9 + fork 拷贝 32.9），末态均 0 泄漏。
**新发现/坑**：① Minor `activateContext` 对非 clone 线程立即 `wakeupFetch`，而 fork 子进程在 `initState()` 内就被激活（PC 尚未写）⇒ 子进程锁在陈旧 PC（0/入口），每次 vfork 再 fork 成链；须在 `initState()` 前标 `useForClone`；② 进程退出归还帧后 Minor 仍提交已越过的 trap 后继指令（帧已清零）⇒ `ILLI 0x0`，SE syscall trap 须 `IsSerializeAfter`+`IsNonSpeculative`（同 RISC-V ecall）；③ `execve` 从不归还旧地址空间（一次 vfork+exec 漏 21 页，`execmem` 每轮 512 页）；④ SE 未建模跨 fork 的 `MAP_SHARED` 页（探针改每进程计数）；⑤ M11 原 59/59 探针二进制未入库，按同一语义面重建并保持三引擎逐字节对照；⑥ 运行期 `forkprobe.c` 头注释仍称「输出 SUMMARY pass=59 fail=0」，实际驱动按 `^PASS`/`^FAIL` 计数、无该行（运行期文件不入库，登记即可）。
**遗留问题**：无。T1 已按测量定为「修 fork 子进程首次取指 + execve 归还（池复用）」；不采用 COW/按进程分池/只读共享的理由见「根因测量」段。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查方式**：逐行审查 3 处源码改动（`inst.cc` 的 trap 标志、`se_workload.cc` 的 clone 标记/`releaseAddressSpace`/execve 调用）与证据脚本；每条 finding 以真实重建/实跑复验。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `inst.cc` 初版按 CFXESC 的 `imms18` 取域，trap 的立即数字段名实为 `immu18`（取域失败恒 0，会把非 SE 的 `trap cfx0,X` 也串行化） | ✅已修 | 改用 `cfxha`+`immu18` 并要求两次 `fieldValue` 成功，仅 `cfxha==0 && immu18==0` 置 `IsSerializeAfter`/`IsNonSpeculative` | `check-gem5-decode` rc=0；forkprobe/三引擎 59/59 |
| F2 只加 `useForClone`（子进程首次取指正确）后，Minor 退出子进程时仍提交已越过的 trap 后继指令 ⇒ `ILLI 0x00000000` | ✅已修 | syscall trap 串行化（同上），in-order CPU 在 trap 提交前不取/不提交后继指令 | Minor vfork 5 fork+3 exec rc=0；forkprobe Minor 59/59 |
| F3 forkprobe 用 `MAP_SHARED` 共享计数，SE 未建模跨 fork 共享页 ⇒ 父进程 SUMMARY 只数到自己（47） | ✅已修 | 改为每进程计数；驱动统计 stdout 的 `^PASS`/`^FAIL` 行（子进程 `setvbuf` 无缓冲不丢行） | 宿主/qemu/gem5 三侧 59 PASS、0 FAIL、stdout 逐字节相同 |
| F4 forkprobe 父进程在子进程 ack 前打印 pid 检查，三引擎调度顺序不同导致 stdout 行序漂移 | ✅已修 | 父进程两条 pid 检查移到 `xread(ack)` 之后 | 宿主连跑 3 次 md5 相同；三引擎 `cmp` 相同 |
| F5 `run.sh --inject` 的还原断言仍在找已删除的 `SUMMARY` 行，误判 restore 失败 | ✅已修 | 改为统计 `^PASS`/`^FAIL` 行（59/0） | `--inject` 12/12 rc=0 |
| F6 `inject_mode` 用 `require_build build_probes provision_root` 只调用第一个函数 | ✅已修 | 拆成三行顺序调用 | `--inject` 探针/guest root 均就绪 |
| F7 `releaseAddressSpace` 在 `CLONE_VM` 兄弟仍存活时会误释放共享帧 | ✅已修 | 复用 `doExit` 原守卫：任一 live 进程共享 `pTable` 即返回；`doExit`/`doExecve` 共用该函数 | 全量 libc 337 的 pthread/fork 用例无 fail；`execmem`/`forkprobe` 绿 |
| F8 证据脚本缺峰值实测（只在一次性运行里做过） | ✅已修 | 新增 `measure_mem.py` + `--measure`：插入 MEMDBG → 重建 → 解析峰值 → `cp`+md5 还原 → 重建回绿 | `--measure` 17/17，峰值 1.69/64.88 MiB、leaked=0 |

**判决**：全部 finding 已修；实现/证据/门控均在本人重跑下通过，状态置「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录（命令与输出均为本人执行，workdir=任务树）**
- 运行期证据目录内 `run.sh`：默认 `SUMMARY: checks=18 failed=0` rc=0；`--gates` **7/7** rc=0（`check-patch-tree --source-state gem5` = `HEAD=af7f83a count=1 clean=True content=OK`、全量 `13 patch set(s), 534 patches OK`、`gen_decode_table --check`+`check_decode` rc=0、`check_syscall_abi` 私有/门控各 `86/86`、`check-component-changelog` rc=0）；`--regress` **4/4** rc=0（`FS images total=275 fail=0`；`libc 337: {'known-fail': 3, 'pass': 331, 'blocked': 3}`，blocked=clocale_mbfuncs/crypt/sscanf_long 各 300 s 超时）；`--measure` **17/17** rc=0（forkprobe 1.69 MiB×2、execmem `64.88MiB`、`leaked_pages=0`、`peak<70MiB`）；`--inject` **12/12** rc=0。合计 58 项 **0 FAIL**，与完成区各数字逐项对得上。
- forkprobe 三侧：host/qemu/gem5 各 `pass=59 fail=0`，`cmp` 相同且 md5 三侧一致（`d0a9e7fd…`）；探针源 `ck(` 共 59 处、59 个断言名唯一；`execmem` guest `execmem ok` rc=0。
- **根因（本人独立复现）**：基线二进制跑 FS Minor `functional/vfork` ⇒ **rc=1 / 85 s / 23 次 loader-进程创建 / `mem_pool.cc:100 fatal: Out of memory`**；修后同面仅 9 次创建（1 初始+5 fork+3 exec）。代码核对：`Process::initState()` 内 `tc->activate()` 先于 `doClone` 写子进程 PC，Minor `activateContext` 对非 clone 线程立即 `wakeupFetch`；`setUseForClone` 与 gem5 通用 `clone()`（`syscall_emul.hh`）同款，且 `SimpleThread::activate()` 对 Active 线程早退 ⇒ 无重复调度/删已排程事件。
- **独立注入（不复用脚本）**：删 `doExecve` 的 `releaseAddressSpace(process)` → 重建 rc=0 → `execmem` **rc=1 + `Out of memory`**；`cp`+md5 还原（`d988a1a8…` 复原）→ 重建 → `execmem ok` rc=0，私有树 `git status` 空。
- **性能**：`functional/vfork` atomic **2.08 s** / Minor **1.88 s**（rc=0、9 次创建）；SE 全量 337 = 307 s（含 3 例 300 s 超时）；Minor 下无 fork 的 syscall 密集 4 例 A/B（基线 vs 修复）单例 0.87/1.02/0.97 s 对 0.87/0.97/1.02 s ⇒ `IsSerializeAfter` 无可测代价；`isSerializeAfter/isNonSpeculative` 仅被 Minor/O3/checker 读取，AtomicSimpleCPU（SE 全量所用）不读 ⇒ 全量结构上不受影响；FS 275 Minor 全程 31 s、275/275。

**约束核验**：改动 = 2 补丁 + changelog + 任务书共 4 文件，`series` 120 行不变，`spec/`/`contracts/` 0 改动；完成区 8 行、自审 17 行；任务书与 changelog 无运行期路径；`make check-knowledge-refs` rc=0；`run.sh` 在主工作树实跑 **rc=2 拒绝**（仓库根判据）；私有树注入前后 `git status` 空，备份/还原走审查临时目录 + md5，未用 `checkout/restore`。

**判决：Accepted**（验收命令块在本人重跑下全绿、根因与修复均独立复现）。文档级 finding（交 architect 收尾改，不阻断）：① 「vfork 面 1.06 MiB（`--measure` 现场）」出处标错——`--measure` 的 vfork 两 tag 跑的是 forkprobe.elf（1.69 MiB×2），1.0625 MiB 实出自 `final-vfork-{atomic,minor}` 插桩日志（min free=267321344、clone begin==end、末 free=268435456，数值本身真实）；② 「pid 100→122」无在案产物，可核的是 23 次 loader 警告；③ vfork 计时写 3.7/2.1 s，本人实测 2.08/1.88 s；④ `forkprobe.c` 头注释仍称输出 `SUMMARY pass=59 fail=0`，实际无该行（驱动按 `^PASS`/`^FAIL` 计数）。
