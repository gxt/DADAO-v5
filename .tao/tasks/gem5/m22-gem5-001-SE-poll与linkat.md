# m22-gem5-001: SE `ppoll`/`pselect6` + `linkat`

**模块**：gem5
**项目里程碑**：M22
**依赖**：无（基于 M21 gem5 SE 基线；`m21-gem5-013` 的 SE MALIGN 已合入）
**可并行分片**：否（`se_workload.cc` 单写者）
**预估**：6–10 h（粗估）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树）

## 背景（现状证据）

gem5 SE 已实现 102 个 syscall（`components/gem5/patches/src/arch/dadao/se_workload.cc.patch`），**无 `poll`/`ppoll`/`select`/`pselect6`/`epoll_*`/`timerfd`/`signalfd`**；`linkat(37)` 未实现。M21 全量 libc-test 中 `functional/fcntl`（ppoll）、`functional/sem_open`、`regression/sem_close-unmap`（linkat）被 fatal。QEMU 侧全部支持（`linux-user/syscall.c`）。

**关键口径**：RISC-V 无 `SYS_poll`/`SYS_select`，musl 的 `poll()` → `ppoll(73)`、`select()` → `pselect6(72)`、`pause()` → `ppoll(0,0,0,0,0)`；`tools/qemu/check_syscall_abi.py` 已含这些号的 argmask 行，实现必须走 `SyscallArgs`。

## 范围

1. `ppoll(73)` + `pselect6(72)`：轮询 guest fd（pipe/socket/普通文件恒 ready），超时用事件队列/阻塞语义沿用 `SyscallRetryFault`，`sigmask` 临时替换与恢复。
2. `linkat(37)`：dirfd 相对 + `AT_SYMLINK_FOLLOW`/`AT_EMPTY_PATH` 按 Linux；host `link()`/`linkat`。

## 接口规范

- 输入：`se_workload.cc.patch`（syscall 表 + argmask）、`tools/qemu/check_syscall_abi.py`、`linux-user/syscall.c`（QEMU 参照）。
- 输出：`ppoll`/`pselect6`/`linkat` 实现 + 双引擎探针。
- 约束：走 `SyscallArgs`，不手写 argmask；不改 `spec/`、`contracts/`；只改 `components/gem5/patches/**`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. libc-test `functional/fcntl`、`functional/sem_open`、`regression/sem_close-unmap` 由 fatal 转 **pass**。
2. 新增双引擎探针（宿主 Linux oracle + qemu + gem5）：poll 超时/就绪/信号打断、`select` 等价、`linkat` 成功/`EEXIST`/`ENOENT`/跨目录。
3. 门控：`check-patch-tree`（私有树）0 problem、`check-gem5-decode` rc=0、`check_syscall_abi` 不漂。
4. **注入**：超时返回值错 / `linkat` 忽略 dirfd ⇒ 探针 FAIL；`cp`+md5 还原 ⇒ 回绿。
5. 不回归 M21 SE 基线（275 FS 与 libc 337）。

## 约束

只改 `components/gem5/patches/**` + `components/gem5/series`/`changelog.md`（按 gem5 组件流程）+ 本任务书；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：`epoll_*`/`timerfd`/`signalfd` 是否本期一并补（M21 未暴露需求），还是只补 `ppoll`/`pselect6`/`linkat` 三个真缺口——建议只补三个、其余登记待后续。

## 完成区

**测试结果**：gem5-SE static 三例 `functional/fcntl`、`functional/sem_open`、`regression/sem_close-unmap` 均 **pass**（qemu-user 同 3/3）。全量 337 例：pass 330 / fail 0 / known-fail 3 / blocked 4；4 个 blocked 均为超时（`clocale_mbfuncs`、`crypt`、`sscanf_long`、`string_memset`，240 s 限额、20 并发）。宽超时复跑：`string_memset`、`sscanf_long`、`crypt` 在 900 s 内转 pass；定向 14 例样本（fcntl/socket/ipc_sem/sem_init/sem_open/popen/spawn/pthread_cancel/basename/stat/fdopen/utime/sem_close-unmap/lseek-large）14/14 pass。原为 known-fail 的 `sem_open`、`sem_close-unmap` 转 pass（known-fail 5→3），无新增 fail。
**修改文件**：`components/gem5/patches/src/arch/dadao/se_workload.cc.patch`（+871 行：`ppoll`/`pselect6`/`linkat` + 就绪唤醒/信号唤醒修正）、`components/gem5/changelog.md`（M22 条）、本任务书；`components/gem5/series` 不变（120）。运行期证据目录内 `run.sh`、`probe_run.py`、`poll_linkat_probe.c`、`syscall_abi.py`、`libc-*.json`（探针与脚本按任务约束不落入 `components/**`）。
**验收结果**：运行期证据目录 `run.sh --probe` rc=0（20/20 检查）：同一静态探针在宿主 Linux oracle、`qemu-dadao`、gem5 SE 三侧 stdout **逐字节相同**（31 行、rc=0）。`run.sh --libc` rc=0；`run.sh --gates` rc=0（`check-patch-tree --source-state gem5` OK、全量 13 套 535 patches OK、`check-gem5-decode` rc=0、`check_syscall_abi` 私有树 86/86 与 plain gate 86/86）；`run.sh --inject` rc=0（超时完成返回 1、`linkat` 旧路径忽略 dirfd 两处注入各令探针 gem5 行变红，`cp`+md5 还原并重建后回绿）。
**新发现/坑**：① gem5 1 ps 时钟下无界 `ppoll` 若重执行 trap ≈1e8 次/100 µs（实测挂起），改为事件队列挂起（`SleepWaiter` 同路），就绪变化由 pipe/socket/close 钩子唤醒；② `queueThreadSignal` 原会唤醒被临时 sigmask 阻塞或默认可忽略（`SIGCHLD`/`SIGURG`/`SIGWINCH`/`SIGCONT`）信号下的挂起等待并留下旧 rd8，已按 `sig_handler_ignored` 口径修正；③ musl `pselect()` 传 compound literal，用户态看不到内核回写的剩余时间；④ `mkdtemp`/`symlink` 需 `getrandom`(278)/`symlinkat`(36)，不在本件范围，探针改用固定目录名、`AT_SYMLINK_FOLLOW` 用普通文件覆盖；⑤ 全量跑批工作目录放系统临时盘（16 G）会写满，改仓库盘并保留 JSON。
**遗留问题**：`functional/clocale_mbfuncs` 是纯性能长尾：900 s 单例超时；3600 s 限额下单例跑到 21.5 min 时仍 99.9% CPU 计算、无 guest 输出（未到限额，为收口主动终止），M21 三次全量基线（12-09 两次、12-10 一次）该例均 `blocked(180 s)`、仅 qemu pass（属既有性能长尾，非本任务回归）。该例不触 poll/linkat，归性能/时间预算而非语义回归，建议登记性能 issue 或以长超时单例复核。T1 按建议只补 `ppoll`/`pselect6`/`linkat` 三号，`epoll_*`/`timerfd`/`signalfd` 仍缺（M21 未暴露需求，未立桩）。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查方式**：逐行审查 `se_workload.cc` 新增的就绪判定、挂起/唤醒、sigmask 与 `linkat` 路径，重跑三引擎探针、libc 三例、全量 337 与门控；每个 finding 均以真实日志/复跑验证。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 无界 `ppoll`/`pselect6` 用 `SyscallRetryFault` 重执行 trap：gem5 1 ps 时钟下 100 µs 需 ≈1e8 次重试，探针在 `sig.ppoll_null` 挂起 20+ min | ✅已修 | 无界等待也改为事件队列挂起（无 timeout 事件），就绪由 `refreshPollWaiters()`、信号由 `interruptPoll()` 唤醒 | `run.sh --probe` 20/20 rc=0；gem5 三例 31 行与宿主/qemu 逐字节同 |
| F2 被临时 sigmask 阻塞的 `ppoll` 被信号“唤醒”：`queueThreadSignal` 无条件 `activate()`，ppoll 带着旧 rd8 返回且掩码未恢复（探针 `rc=-69312`、`still_blocked=1`） | ✅已修 | 新增 `signalInterruptsWait()`（SIG_IGN 与默认可忽略集不唤醒）并在 `queueThreadSignal` 检查 `pending & ~blocked` | 探针 `sig.ppoll_mask`/`sig.pselect_mask` 三侧一致（rc=0、mask 恢复、handler 已跑） |
| F3 探针 `select.ebadf` 用 fd 775：宿主内核按惰性 fd 表截断 n，三方都返回 0，断言不可达 | ✅已修 | 改用 `dup(0)+close` 的小 fd 并以其+1 为 n | `select.ebadf` 三侧 rc=-1/EBADF=9 一致 |
| F4 探针 `mkdtemp`→`getrandom`(278)、`symlink`→`symlinkat`(36) 未实现，gem5 fatal（范围外） | ✅已修 | 固定目录名；`AT_SYMLINK_FOLLOW` 用普通文件覆盖，symlink 语义断言移除（范围/任务书仅 linkat） | gem5 探针无 `syscall N not implemented`，三侧一致 |
| F5 全量 337 跑批工作目录写 `/tmp`（16 G tmpfs）写满，driver 死在 337/337 中途 | ✅已修 | 工作目录改仓库盘（运行期证据目录外的临时工作目录），JSON 副本保留入证据目录 | 全量完整 337/337，`closure_ok/classification_ok=True` |
| F6 `run.sh --libc` 用 `$?` 判三例：command substitution 后状态非 python rc，绿例被判 FAIL | ✅已修 | 显式 `local prc=$?` 后判 | `run.sh --libc` rc=0，qemu/gem5 两行 `pass/pass/pass` |
| F7 `pselect` 超时回写不可由 musl 用户态观察（compound literal） | ❌不修（口径） | 保留内核级回写（`finishPollWaiter`/EINTR 写剩余时间）；探针删除该断言 | `pselect` 三个 libc 用例与 select 等价断言全绿 |

#### 第 1 轮 reviewer 验收

**审查方式**：以下全部由本人在任务 worktree 根执行，判决只依据本人的真实输出与退出码。

1. 运行期证据目录内 `run.sh --gates` ⇒ **rc=0**：`check-patch-tree --source-state gem5: OK HEAD=7c646fa9206a count=1 clean=True content=OK`、`13 patch set(s), 535 patches OK`、`check-gem5-decode rc=0`、私有树 `86/86 checks passed`、plain gate `86/86`、`SUMMARY checks failed=0`。
2. `run.sh --probe` ⇒ **rc=0**、`[SUMMARY] checks=20 failed=0`，三侧各 31 行；本人另取宿主/qemu/gem5 三份 stdout `cmp` ⇒ **逐字节相同**（同一 md5），29 条观察 + 首尾标记齐、`missing=[]`。
3. `run.sh --libc` ⇒ **rc=0**，qemu 与 gem5-SE 均 `pass/pass/pass`（gem5 单例 2.1 s）。
4. `run.sh --inject` ⇒ **rc=0**（连跑两次结论一致）：注入 A `poll.timeout` host rc=0 → gem5 rc=1；注入 B `linkat.dirfd` host rc=0/errno0 → gem5 rc=1/errno2；两处 `restore md5` 与注入前相同，还原重建后 `restore probe green`、`SUMMARY checks failed=0`。
5. 本人用同一驱动独立**全量重跑 337 例**（跑前后 gem5 二进制 md5 一致）⇒ `pass 330 / fail 0 / known-fail 3 / blocked 4`、`closure_ok=True`、`classification_ok=True`，与完成区 JSON **逐例零差异**（blocked 恰为 clocale_mbfuncs/crypt/sscanf_long/string_memset 四例 240 s 超时）。
6. 定向 15 例（`ipc_msg`/`popen`/`spawn` 等前轮 fail 今 pass，加 `raise-race`、`pthread_cancel`(+points)、`pthread_cancel-sem_wait`、`pthread_exit-cancel`、`pthread_cond_wait-cancel_ignored`、`sigprocmask-internal`、`sigaltstack`、`sigreturn`、`statvfs`）⇒ **15/15 pass**（raise-race 23.4 s）⇒ `signalInterruptsWait`/`queueThreadSignal` 改动**无信号回归**。
7. S12/FS：用同一 gem5 二进制跑 M21 主判据（275 镜像、FS Tiny + Minor）⇒ **`275/275 镜像通过`**，275 records 全 ok、rc 0，墙钟 29 s ⇒ 无回归（完成区原未提 FS，本轮补跑闭环）。
8. `run.sh` 在主工作树执行 ⇒ `refusing to run in the main worktree`、**rc=2**（仓库根判据实测）。另 `make check-component-changelog`、`make check-knowledge-refs` ⇒ rc=0。

**clocale_mbfuncs 长尾**：本人 A/B 单例对比——同一份 ELF 在 M21 基线二进制与本任务二进制下**均** `timeout 420 s`、0 字节输出（两侧 rc=124）；M21 三次全量基线（12-09 两次、12-10 一次）该例均 `blocked(180 s)`，仅 qemu 侧 pass ⇒ 属既有性能长尾，**非本任务回归**。finding（非阻断）：完成区「12-10 atomic 基线为 pass」与在案证据不符，收尾时改措辞并按遗留段登记性能 issue。

**约束核验**：改动 = 本任务书 + `changelog.md` + 单个 `se_workload.cc.patch` 三文件（验收前后 `git status` 三行一致、4 文件 md5 逐一对账相同）；未触 `spec/`、`.tao/contracts/`、`components/gem5/series`（120 行未变）；完成区 7 行、自审 13 行在限长内；任务书 grep 无运行期路径；`git diff` 未见改门控/测试/断言；注入用独立 phase 目录，与默认探针段不共用。

**采信项**：工程师的 build1–6 与跑批原始日志仅抽验（全量结论已由本人独立重跑覆盖）；M21 基线 JSON 只抽验 counts 与 clocale 行。

**判决：Accepted** —— 验收命令在本人重跑下全部通过、约束无违反；附 1 条非阻断 finding（上段措辞）供 architect 收尾修正。
