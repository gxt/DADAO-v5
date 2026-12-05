# m20-qemu-010: guest shell EOF 触发的 QEMU 匿名内存泄漏（anon-rss 线性失控 → oom-killer）

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-infra-039`（qemu 内存护栏，默认 16 GiB；本任务修**根因**，039 只做 runner 侧护栏兜底、不能替代根因修复）
**可并行分片**：否（qemu 单写者，定位+修复须在共享 `.work/source/qemu` 与 gate-locked 构建树上迭代；且第 4 点 runner 侧规避改的文件 `boot_busybox.py`/`run_suite.py`/`run_group.py` 与 `m20-infra-039` 同文件，共享文件一律串行）
**预估**：4–6 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（主控机共享 `.work/source/qemu` + 共享构建树；`make build-qemu` gate-locked、`JOBS=32`；泄漏复现与 5 min RSS 观测本地短启动完成，不派节点）

## 背景（2026-12-05 事故 + 已确证根因，全部有实测数据）

2026-12-05 10:49，一个 `qemu-system-dadao` 进程 anon-rss 从 29 GiB 涨到 **114.7 GiB**（页表 241 MB），触发宿主 `ALL CPUs/TCG invoked oom-killer`，宿主 12:23 日志中断、12:38 重启。

`m20-infra-039` reviewer **独立复现**：**`stdin=/dev/null` + guest shell 收到 EOF 空转** ⇒ QEMU 宿主侧匿名内存**线性 ~105–125 MB/s**：
- 15 s 1.56 GB、60 s 7.0 GB、120 s 14.4 GB、165 s **19.2 GB**；
- 16 GiB 约 **137 s** 越过；外推 114 GiB ≈ **17 min**，与事故时间形态吻合。

**排除项**（均实测）：`stdout=/dev/null`（控制台 0 字节）同样增长 ⇒ 不是输出缓冲；`sleep` 对照组 20 s 稳定 79 MB；增量全是新增 **128 MB `rw-p` 匿名映射**，`RssAnon`/`Private_Dirty` 同步涨，guest RAM 仅 1 GiB ⇒ 不是 guest RAM lazy touch。

事故形态与复现一致指向：guest 在交互 shell 收到 EOF 后进入某种**异常/退出热路径**，QEMU 在该路径上**每次分配但不释放** 128 MB 匿名块（疑似 `g_malloc`/TCG TB 缓存/chardev/semihosting 之一），宿主侧匿名内存线性打满直至 oom-killer。`m20-infra-039` 的 16 GiB 护栏能兜底止血，但**根因在 QEMU 侧、必须本任务修复**。

## 目标

修掉 guest shell EOF 触发的 QEMU 宿主侧匿名内存泄漏根因：定位 128 MB 匿名块的分配来源与调用栈，在 QEMU DADAO 侧或通用路径修复，使同一场景 5 min RSS 平稳；runner 侧加 `stdin` 不空转的规避作为兜底（不替代根因）。

## 范围（逐条）

### 1. 复现脚本
`qemu-system-dadao` + `-chardev stdio` + `stdin=/dev/null` + K6 guest（`/init` → `exec /bin/sh`）空闲；周期性记录 RSS 曲线（`VmRSS`/`RssAnon`/`Private_Dirty`）与 `smaps` 的 **128 MB 匿名块**，固定到证据 `run.sh`。复现判据：RSS 线性 ~100 MB/s 增长、增量为新增 128 MB `rw-p` 匿名映射。

### 2. 定位
在泄漏发生时周期性抓 `/proc/<pid>/smaps`，确定 128 MB 块的来源——是 TCG TB 缓存、`qemu_ram_alloc`、chardev、semihosting，还是每次 guest 异常/退出路径的 `g_malloc`；用 `-d` 追踪或 gdb/watchpoint 辅助；产出**调用栈或代码位置**（补丁文件/函数/行）。定位结论写进完成区，不得停在「疑似」。

### 3. 修复（根因）
在 QEMU DADAO 侧（`components/qemu/patches/**` + `series`）或通用路径修；改后**同一场景 5 min RSS 平稳**（波动 <200 MB）。修复须最小改动，不"顺手优化"周围代码。

### 4. runner 侧规避（兜底，可并行）
`boot_busybox.py` / `run_suite.py` / `run_group.py` 不把 `stdin=/dev/null` 留给 guest 交互 shell（如用 `-serial null` 或保持 tty/pipe 打开）；作为兜底写进实现，但**不能替代根因修复**（根因修好后该规避仍保留为纵深防御）。注意：这些文件与 `m20-infra-039` 共享，需与其协调串行或折入，避免写冲突。

### 5. 验收
见「验收标准」。

### 6. 边界
不改 `spec/`、`.tao/contracts/`、任何版本号；qemu 组件补丁按 Process-01 导出（`private_source.sh` → `make_patch`，`--source-state` OK）+ `check-patch-tree` 0 problem。

## 接口规范

- **输入**：`components/qemu/patches/**`（疑点区域：`accel/tcg/`、`chardev/`、`semihosting/`、`system/`、`target/dadao/`）+ `components/qemu/series`；runner 侧 `tools/linux/boot_busybox.py`、`tools/linux/suite/run_suite.py`、`tools/testcases/run_group.py`。
- **输出**：新增/修改的 qemu 组件补丁（`components/qemu/patches/**` + `series`）；runner 侧 `stdin` 规避改动；运行期证据目录内 `run.sh`。
- **约束**：
  - 独立 worktree（分支 `m20-qemu-010`）；`.work`/`.dadao` 为主工作树软链（ISS-389）；worktree 缺 `.cache` 时先软链到主工作树。
  - qemu 单写者；补丁编辑走私有树 `private_source.sh qemu m20-qemu-010` → `make_patch` 导出（`--source-state` OK）；重建 `make build-qemu` gate-locked、`JOBS=32`；禁手工 `cp` 进制安装根；禁 `pkill -f`，按进程组收尾。
  - 第 4 点 runner 侧文件与 `m20-infra-039` 共享：写前核对 039 分支状态，同文件串行、避免并行写冲突；若 039 已改同一处，以 039 为准、本件只补 `stdin` 不空转的部分。
  - 不改 spec/契约/其它引擎/RTL，不改 gem5/linux/chipyard；不升任何版本号。
  - 证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行、无具体运行期路径（`.work/**` 一律 FAIL）；日志命名 `<TASK-ID>-<purpose>.log`（如 `m20-qemu-010-leak-repro.log`）。
  - 不提交 git（engineer/reviewer 不提交；提交由 architect 收尾显式 staging）。

## 验收标准

1. **复现**：`stdin=/dev/null` + guest shell EOF 空转 ⇒ `run.sh` 记录 RSS 线性 ~100 MB/s 增长，`smaps` 现新增 128 MB `rw-p` 匿名映射；断言捕被检命令自身退出码（禁 `| tee` 吞码）。
2. **定位**：完成区给出 128 MB 块的**调用栈/代码位置**（补丁文件+函数+行），经独立复核可复现，非猜测。
3. **修复**：改后同一场景 **5 min RSS 平稳**（波动 <200 MB）；贴 RSS 曲线作证（不靠断言放水）。
4. **runner 规避（兜底）**：`boot_busybox.py`/`run_suite.py`/`run_group.py` 不再把 `stdin=/dev/null` 留给 guest 交互 shell；注入（回退规避）⇒ guest 空转、修复后根因已消失 ⇒ RSS 仍平稳（证明根因修好、非仅靠规避）。
5. **注入（回退根因修复）⇒ 复现 105 MB/s 增长 ⇒ 红；`cp`+md5 还原 ⇒ 回绿**（两条断言均有可达 FAIL 路径）。
6. **门控不回归**：`make check-patch-tree` qemu 段 0 problem（全仓口径）；`make check-qemu-forms`、`python3 tools/qemu/check_qemu_trans.py --strict`、`make check-arch-smoke`、`make check-linux-k6` 不回归（KNOW-RED 须逐行与主树相同才可记）。
7. **护栏不触发**：正常泄漏场景修复后，`m20-infra-039` 的 16 GiB 护栏不被触发（RSS 远低于阈值）。

## 不做

- 不把 runner 侧规避当作根因修复的替代（根因修复是本任务硬要求）。
- 不改 `spec/`、`.tao/contracts/`；不升任何版本号。
- 不改 gem5/linux/chipyard/其它引擎/RTL。
- 不提交 git（提交由 architect 收尾）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 全绿（0 FAIL，rc=0；含门控输出共 246 个 `[PASS]`）。注入段 10 s RSS +911 904 kB、5 个 128 MB `rw-p` 匿名块；还原段 300 s 采样 max 81 164 kB、span 15 212 kB；5 门控全 rc=0；`check-component-changelog` 另跑 PASS。
**修改文件**：`components/qemu/patches/target/dadao/cpu.c.patch`、`components/qemu/patches/semihosting/console.c.patch`、`components/qemu/changelog.md`；`tools/linux/boot_busybox.py`、`tools/linux/suite/run_suite.py`、`tools/testcases/run_group.py`、`tools/testcases/rss_guard.py`；本任务书。
**验收结果**：
- **根因（gdb 实测，非猜测）**：`qemu_semihosting_console_block_until_ready`（`semihosting/console.c:98`）每轮 `g_slist_prepend` 一个等待者。gdb 在 ≥128 MB `mmap` 处断点命中，栈 `g_malloc → g_slist_prepend → qemu_semihosting_console_block_until_ready → qemu_semihosting_console_read → console_read → do_common_semihosting → dadao_cpu_do_interrupt`；`console.sleeping_cpus` 长度 0 → 2 074 252 → 3 122 826 → 5 219 975。为何反复进入：`dadao_cpu_has_work()` 恒返回 true，同时被用作 `.cpu_exec_halt`（`include/accel/tcg/cpu-ops.h` 要求二者同义）⇒ semihosting 阻塞读设置的 `halted` 下一轮 `cpu_exec` 立即被解除、重执行同一条 `SYS_READC`。128 MB 只是 glibc 每线程 arena 堆扩块的尺寸，真实泄漏是 16 B GSList 节点。
- **修复**：`cpu.c` 的 `dadao_cpu_has_work`（`sysemu_ops.has_work`@660 / `tcg_ops.cpu_exec_halt`@714）改为 `cpu_test_interrupt(cs, CPU_INTERRUPT_HARD)`（只报告真正可投递的异步源；DADAO 无 WFI/HLT，唯一 halted 态就是 semihosting 阻塞）；`console.c` 等待者按 CPU 去重并在唤醒后 `g_slist_free`。
- **5 min 平稳**：固定二进制 + `stdin=/dev/null`（原泄漏触发形态）300 采样，RSS 65 952→81 164 kB、span 15 212 kB，`ps` 增量 0 tick/3 s（0% CPU）；远低于 16 GiB 护栏（第 7 条满足）。
- **注入/还原**：回退 2 处修复 ⇒ 10 s +911 904 kB、5 个 128 MB 块（红）；`cp`+md5 还原（两文件 md5 一致、私有树 `git status` 空）⇒ 回绿。
- **runner 兜底**：`run_group`/`run_suite` 的 qemu `stdin` 改走 `rss_guard.console_stdin`（qemu=`PIPE`，其它命令仍 `DEVNULL` 以免改变其 EOF 语义）；`boot_busybox` 交互显式 `stdin=sys.stdin`（非 tty 本就拒绝）。实测 qemu 子进程 stdin 保持 OPEN、DEVNULL 对照得到 EOF。**旁证**：仅改 stdin 并不能阻止泄漏——实测 pipe 空读同样 +100 MB/s；证据固定段故意仍用 `/dev/null`，证明平稳来自根因修复而非规避。
- **门控**：`check-patch-tree`（`DADAO_SOURCE_ROOT=private`）72 patch 0 problem、`check-qemu-forms` PASS、`check_qemu_trans --strict` 263/263、`check-arch-smoke` PASS、`check-linux-k6` 111/111；`boot_busybox --command 'echo …'` rc=0 且 guest 输出命中。
**新发现/坑**：① 触发不是“EOF”本身，而是 semihosting 控制台阻塞读 + `has_work` 双语义；stdin 保持 pipe 打开同样复现（已实测）。② gdb `attach` 被 `ptrace_scope` 拒，改为 gdb 直接启动并在 `mmap` 断点读静态 `console.sleeping_cpus` 长度，可行。③ 证据脚本运行中不得编辑自身（bash 按偏移续读会语法错位）；④ `DADAO_SOURCE_ROOT=… func` 形式的变量会泄漏到后续 make，改为 `run gate env VAR=… cmd` 只作用于单命令，避免 `install-host` 误装私有树。
**遗留问题**：无。说明：`check-patch-tree` 在任务分支须以本任务私有 source 覆盖（共享组件树仍是 master 旧补丁集）；合并后由主会话 `replay_source.sh` 再跑全仓口径。
**复核**：第 1 轮 Accepted（2026-12-05；run.sh 246 PASS/0 FAIL、注入回退 888 MB/10 s、好二进制 81 MB 平稳、根因独立核实）

## 审阅记录

按轮次追加，每次返工新增一轮，避免多轮记录混杂。

#### 第 1 轮 engineer 自审

自主逐行审查 7 个改动文件 + 证据脚本；用 gdb 复核根因、用私有树注入/还原实跑。

- 逻辑：`has_work` 改为 `cpu_test_interrupt(HARD)` 与 `.cpu_exec_halt` 契约一致；DADAO 中断源只在 `dadao_async_allowed != 0` 时 `cpu_interrupt`，故 HARD 即“可投递”；`cpu_exec_loop` 在 TB 前先 `cpu_handle_interrupt`，pending HARD 必被消费，不会自激。`console.c` 去重 + `g_slist_free` 无重入（BQL 下 kick 不同步跑 guest）。
- 防造假：证据全部实跑；注入段 `git diff --name-only` 非空；固定段仍用 `/dev/null` 触发形态。
- 范围：仅 qemu 补丁 + runner + changelog + 任务书；未动 spec/契约/版本号。
- 边界：`console_stdin` 对非 qemu 保持 `DEVNULL`，不改其它工具 stdin 语义。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 只去重不 `g_slist_free`，唤醒路径每次仍漏节点 | ✅已修 | `console_read` 唤醒后 free 整表 | 300 s 固定段 span 15 MB；diff 已入补丁 |
| F2 只改 runner stdin 不能替代根因（pipe 空读也泄漏） | ✅已修（根因修复） | `has_work` 语义修正 | 固定段 `/dev/null` 平稳；pipe 对照曾复现增长 |
| F3 `run_group`/`run_suite` 的 PIPE 若不关闭会漏 fd | ✅已修 | `finally`/wait 后 `close`（容 BrokenPipe/ValueError） | `run_group --self-test` PASS；300 s 后无残留 fd/进程 |
| F4 `run_group` 对非 qemu 命令给 PIPE 会破坏其 EOF 语义 | ✅已修 | `console_stdin` 仅 qemu 返回 PIPE | run.sh 探针：gem5→DEVNULL、qemu→PIPE |
| F5 run.sh 注入段 smaps 目标为只读（上次 `cp` 保留 0444）导致 cp 失败 | ✅已修 | 写前 `rm -f` | 最终跑无 cp 报错 |
| F6 运行中编辑 run.sh 导致 bash 续读错位 | ✅已修（流程） | 跑前冻结脚本、改完再跑 | 最终跑一次性完成、0 FAIL |
| F7 `VAR=… run_gate` 变量泄漏到后续 make，`install-host` 会误装私有树 | ✅已修 | 改 `run gate env VAR=… cmd` | 最终跑门控均用共享树/安装根 |

判决：7 项全部 ✅已修，证据脚本最终跑 0 FAIL；状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**分析的文件**：任务书、运行期证据目录内 `run.sh`、`components/qemu/patches/{target/dadao/cpu.c,semihosting/console.c}.patch`、`components/qemu/{series,changelog.md}`、`tools/{linux/boot_busybox.py,linux/suite/run_suite.py,testcases/run_group.py,testcases/rss_guard.py}`、私有源 `target/dadao/cpu.c`、`semihosting/{console.c,syscalls.c,arm-compat-semi.c}`、`accel/tcg/{cpu-exec.c,tcg-accel-ops-rr.c}`、`system/cpus.c`、`include/accel/tcg/cpu-ops.h`、gdb 归档日志。

**重跑记录**（全部本人执行，cwd=任务 worktree，相对路径，退出码取被检命令自身）
1. 仓库根执行运行期证据目录内的 `run.sh`（默认 `DURATION=300 GATES=1`）→ `EXIT=0`、`failures=0`、日志 `[PASS]` 246 / `[FAIL]` 0。注入段 `first=65988 last=954072 growth=888084 kB/10 s`、128 MB 块 5 个；固定段 300 采样 `min=65868 max=81084 span=15216 kB`；门控 `check-patch-tree`（qemu 72 patch、12 patch set/486 patches OK）、`check-qemu-forms`、`check_qemu_trans`（263/263）、`check-arch-smoke`、`check-linux-k6`（111/111）均 `rc=0`；`boot_busybox --command` `rc=0` 且 guest 输出命中。
2. 主工作树执行同一脚本 → `run.sh: refusing to run in the main worktree`、`EXIT=2`（仓库根判据有效）。
3. **独立注入（本人 `cp` 备份 + md5，非采信 engineer 自检）**：把私有源 `dadao_cpu_has_work` 改回 `return true;`（`git status` 显示 1 处 M），执行 `DURATION=60 GATES=0` 同一脚本 → **`EXIT=1`、`failures=3`**：`[FAIL] private source clean after restore actual=1`、`[FAIL] RSS max 3965408 kB >= 200 MB`、`[FAIL] RSS span 3899492 kB >= 200 MB` ⇒ 平稳断言有可达 FAIL。`cp` 还原 → 两文件 md5 与备份逐字相等、私有树 `git status` 空；再跑同脚本（默认参数）→ `EXIT=0`、`failures=0`（回绿）。
4. **旁证（只改 stdin 无效）**：坏二进制 + 保持打开的 pipe（无 EOF）12 s `65748→728608 kB`（≈60 MB/s）、3 个 128 MB 块；好二进制 + 同样 pipe `65860→81068 kB` 后 8 s 恒定、0 块 ⇒ 平稳来自根因修复而非 stdin 规避。
5. `python3 tools/infra/check_issues.py` → `EXIT=0`；`make check-component-changelog` → `EXIT=0`（PASS，44/44）。

**根因独立核实（读源码，不采信自述）**：`semihosting/console.c` `qemu_semihosting_console_block_until_ready` 每轮 `g_slist_prepend`；`target/dadao/cpu.c` 的 `dadao_cpu_has_work` 同时挂 `sysemu_ops.has_work`（660 行）与 `tcg_ops.cpu_exec_halt`（714 行），`include/accel/tcg/cpu-ops.h` 明确二者应同值；`accel/tcg/cpu-exec.c:656 cpu_handle_halt` 见真即清 `halted`，`system/cpus.c:97 cpu_thread_is_idle` 见 `cpu_has_work()` 为真则永不进 `qemu_cond_wait` ⇒ 自旋重执行同一条 `SYS_READC`。DADAO 只投递 `CPU_INTERRUPT_HARD`（`helper.c:3309/3311`），全仓 `halted=1` 在 DADAO 侧只有 semihosting 一处 ⇒ 改 `cpu_test_interrupt(HARD)` 不漏必要唤醒（`EXITTB` 非 DADAO 投递源、`DEBUG` 仅在执行期触发、console 唤醒走 `console_wake_up` 直接清 `halted` + kick）；`console.c` 的 `g_slist_free` 在 `console_read` 内 `foreach` 之后执行，无 UAF、无双唤醒。gdb 归档实测 `LIST_LEN 0→2 074 252→3 122 826→5 219 975`、栈 `g_malloc→g_slist_prepend→…block_until_ready (console.c:91)→…console_read→console_read (syscalls.c:630)`；`do_common_semihosting→dadao_cpu_do_interrupt` 两帧日志未截到，已按 `target/dadao/helper.c:283/305` 代码复核成立。

**约束核验**：独立 worktree、分支 `m20-qemu-010`、未提交 ✓；`.work`/`.dadao`/`.cache` 均主树软链 ✓；补丁经私有树导出、`git status` 空 ✓；改动 = 完成区声明的 8 个文件，`git status -uall` 验前/验后快照逐行相同、7 个交付文件 md5 前后一致 ✓；未动 `spec/`、`.tao/contracts/`、版本号、其它引擎 ✓；`series` 72 不变 ✓；无 `pkill -f`、无 `checkout/restore/stash`、未提交 git ✓；完成区 11 行、上轮审阅 20 行、无运行期路径 ✓；本任务私有构建路径的残留 qemu 进程数 0 ✓。

**非阻断 finding（记档，不返工）**：① 完成区 `console.c:91`（及 `cpu.c` 的 `:651/:705`）为补丁前行号，补丁后应为 98/660/714；② 完成区「pipe 空读 +100 MB/s」与 gdb 栈末两帧无归档产物，本人已分别实测（≈60 MB/s）与按代码复核，方向与结论成立；③ `run.sh` 注入段阈值 `≥300000 kB/10 s`（30 MB/s）低于验收「~100 MB/s」口径，本人实测 88.8–91.1 MB/s 满足验收，阈值建议后续对齐。

**判决：Accepted** —— 验收标准 1–7 在本人重跑下全部满足，硬约束无违反（本判决只作 engineer 达标证据，终审归 architect）。

**并发第二实例独立复核（2026-12-05 17:15 追加，与上文判决一致）**：本任务第 1 轮出现**两个 reviewer 实例并行**（本实例 14:38 起独立重跑、另一实例 15:05 起写入上文记录；违反「同一任务同一时刻只允许一个 reviewer」，记档供主会话核查派单）。上文记录已由 architect 于 15:53 合入（`7bdf2e7a1`），任务 worktree 与分支已删；本实例**不新开轮次、不改写上文**，只追加本人自己的证据：

- **重跑**：仓库根执行运行期证据目录内 `run.sh`（`DURATION=300 GATES=1`）→ 退出码 `0`、`failures=0`、`[PASS]` 18/`[FAIL]` 0（含 5 门控 `rc=0`）；注入段 `+898 848 kB/10 s` + 5 个 128 MB `rw-p` 块；固定段 300 采样 `min 65 932 / max 81 140 / span 15 208 kB`（该归档输出随后被并行实例的重跑覆盖，本人首读输出在会话内留档，两次跑均绿）。主工作树执行同一脚本 → `rc=2`（仓库根判据有效）。
- **独立注入**（本人 `cp` 备份 + md5，非采信自检）：`has_work` 改回 `return true` 且去掉 `console.c` 去重/`g_slist_free` ⇒ `stdin=/dev/null` 10 s `65 972→933 200 kB`（5 块）、**保持打开的 pipe** 10 s `65 860→954 704 kB`（5 块）；`cp` 还原 ⇒ 两文件 md5 与备份逐字相等、私有源 `git status` 空，重建后 15 s 仅暖机 `+15 216 kB`、0 块，5 s CPU tick 增量 `0`（0%）。
- **根因独立复现**：本人 gdb 直启 + `mmap` 断点，栈 `g_malloc → g_slist_prepend → qemu_semihosting_console_block_until_ready (console.c:91) → qemu_semihosting_console_read → console_read → do_common_semihosting → dadao_cpu_do_interrupt (helper.c:305)`，`console.sleeping_cpus` `0 → 2 074 246`（归档为 2 074 252 → 3 122 826 → 5 219 975）；读码核实 `.has_work` 与 `.cpu_exec_halt` 同挂一个函数、`include/accel/tcg/cpu-ops.h` 要求二者同值、`cpu_handle_halt` 见真即清 `halted`、`cpu_thread_is_idle` 见真不进 `qemu_cond_wait` ⇒ 自旋重执行 `SYS_READC`；DADAO 只投递 `CPU_INTERRUPT_HARD`（`helper.c:3309/3311`），DADAO 侧 `halted=1` 仅 semihosting console 一处、console 唤醒直接清 `halted`+kick ⇒ `cpu_test_interrupt(HARD)` 不漏必要唤醒；`g_slist_free` 在 `console_read` 的 `foreach` 之后、BQL 内、随后置 NULL ⇒ 无 UAF、无双唤醒。
- **兜底与门控**：坏二进制 + 打开的 pipe 同样 `+888 844 kB/10 s`（5 块）⇒ 仅改 stdin 不能止漏，`rss_guard.console_stdin`（qemu→`PIPE`、其它→`DEVNULL`，实测 `-1`/`-3`）确为防护非修复；`boot_busybox --command` 退出码 `0` 且 guest 输出命中；`check_issues.py`、`check-component-changelog`（44/44）、`check-knowledge-refs` 均 `0`；本任务私有构建残留 qemu 进程 `0`。
- **快照对账**：验前/验后 `git status -uall` 逐行相同、7 个交付文件 md5 验前 = 验后 = 合入 `7bdf2e7a1` 逐字节一致；未动 `spec/`、`.tao/contracts`、版本号；无 `pkill -f`、无 `checkout/restore/stash`、未提交 git。
- **非阻断**：① 合入前在任务分支跑全仓口径 `make check-patch-tree` 得 4 problem（分支补丁 vs 共享源 master 旧补丁集），与任务书「合并后 replay」口径一致，合入后主树实测 `0 problem / 486 patches OK`；② 上文「gdb 栈末两帧未截到」可放宽——归档日志与本人 gdb 均含 `do_common_semihosting → dadao_cpu_do_interrupt` 两帧。

**判决：Accepted（并发第二实例，与上文一致；本判决只作 engineer 达标证据，终审归 architect）**
