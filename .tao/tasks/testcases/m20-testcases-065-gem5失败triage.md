# m20-testcases-065: gem5 失败用例 triage（arch 7 / libc 21 / llvm 6）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：是（只读分析）
**预估**：2–3 h
**档位**：中改（先判断后修）
**状态**：待验收
**执行环境**：本地

## 背景（第六轮 2026-12-07）

第六轮 gem5 侧失败（非超时）：

- `vast:gem5-fs:arch`：7 FAIL（qemu 同批 50/50 PASS）；
- `user:gem5-se-atomic:libc-test`：7 FAIL；`user:gem5-se-timing:libc-test`：14 FAIL；
- `user:gem5-se-atomic/timing:llvm-ts`：各 3 FAIL。

同轮 `gem5` 的 inst（275/275）、embench（38/38）是绿的，说明不是 gem5 整体坏了。

## 任务（**先判断，不修**）

1. 逐类抽样（arch 7 全看；libc 各取 5；llvm 各取 3）取日志与失败原因，归类为：
   - **平台能力缺口**（gem5 未实现/未承载某特性，如 hmon/umon、原子、TLS、信号语义）；
   - **用例期望问题**（期望值与 qemu/RTL 不同，或与 spec 不符）；
   - **gem5 缺陷**（同一特性在 qemu 通过、gem5 结果错且可归因到 gem5 实现）。
2. 给出**判定表**：case / 平台 / 现象 / 归类 / 依据（日志行/代码位置）/ 建议（修 gem5 / 改用例 / 标 not-applicable）。
3. 对「平台能力缺口」给出是否属于既有 issue/任务（查 `issues-*.yaml` 与 `milestones`），避免重复立项。

## 验收

- 判定表覆盖全部 34 个 FAIL（或说明为何合并同类）；
- 每类至少 1 条**可复现命令 + 关键输出**；
- 结论写进任务书 ≤30 行；**不修代码**（修由后续任务按判定表派单）；
- 证据脚本「运行期证据目录内 `run.sh`」正例 PASS。

## 约束

只读分析为主；不改 `spec/`、契约、版本号；日志 `<任务ID>-<purpose>.log`；不提交 git。

## 判定方法

- **覆盖**：第六轮 `cases.tsv` 中 `engine~gem5 && verdict_norm=FAIL` 的 34 行；逐 case 日志按 sched item 从执行节点取回（运行期证据目录 `logs/`，34 份），arch 另取每 case 的 `arch.json.<case>`（`artifacts/`）。同 case 的 atomic/timing 两条腿分别成行（所以 34 = arch 7 + libc 21 + llvm 6）。
- **三类判据**：
  - `D`（gem5 缺陷）：同一 ELF 在 **qemu**（或 gem5 另一 CPU/cache 配置）下结果正确，差异可落到 gem5 实现代码；
  - `E`（用例期望/夹具）：失败由**门控预算**或 **oracle 形态**造成，换预算/oracle 即绿，不需要改 gem5；
  - `G`（平台能力缺口）：gem5/guest-root 明确未承载（如 guest root 无 DADAO `/bin/echo`），qemu 之所以过是把宿主 ELF 交给宿主内核。
- **反例不可达标者**：`lemon` 无任何引擎能给出可判结果（qemu 被单流 digest 挡、gem5 atomic 3600 s 超时、gem5 timing 0 B），按 E 记（oracle 形态），并把「gem5 timing 0 B」列为待查。
- 全部复现都在**执行节点**、任务自己的运行期目录里做；每类留一条命令+输出到 `repro/r1..r6`（离线 gate 逐条 grep 断言）。

## 判定表（34）

归类：`D`=gem5 缺陷，`E`=用例期望/夹具，`G`=平台能力缺口。`依据`列里的 `repro/rN` 指运行期证据目录内的同名日志。

| 平台成员 | case | 现象 | 归类 | 依据 | 建议 |
| --- | --- | --- | --- | --- | --- |
| vast:gem5-fs:arch | arch-cache-001 | rc=-2，wall 10.33 s（per-case 10 s 预算被杀，签名未判） | E | cases.tsv wall=10.33 s；arch/platform_timeout gem5=10（run_arch.py:539）；同命令 --timeout 120 ⇒ PASS rc=0（repro/r1） | 把 arch 载体的 gem5 单例预算调到 ≥60 s，不修改期望（4 条在 120 s 下全 PASS） |
| vast:gem5-fs:arch | arch-cache-004 | rc=-2，wall 10.55 s（per-case 10 s 预算） | E | 同 cache-001 | 同 cache-001 |
| vast:gem5-fs:arch | arch-cache-003 | rc=-2，wall 10.38 s（per-case 10 s 预算） | E | 同 cache-001 | 同 cache-001 |
| vast:gem5-fs:arch | arch-cache-002 | rc=-2，wall 10.56 s（per-case 10 s 预算） | E | 同 cache-001：3 轮 wall 10.33–10.56 s，均正好越过 10 s；--timeout 120 ⇒ PASS（repro/r1b） | 同 cache-001 |
| vast:gem5-fs:arch | arch-pmem-001 | 签名全 0（48 槽）：DMA 全未完成、寄存器读回 0；guest exit 0 | D | repro/r2：同一 ELF，timing+caches=on ⇒ 全 0（GEM5_EXIT_CAUSE=semi）；timing+caches=off ⇒ 正确签名；atomic+caches=on ⇒ PASS（48 槽） | 修 gem5 FS timing+D-cache 与 cfx_pmem DMA 的一致性（DMA 走 functional 访问绕过 D-cache，guest 读到旧值/0） |
| vast:gem5-fs:arch | arch-pmem-003 | umon 签名全 0（26 槽） | D | 同 001：atomic+caches=on PASS；timing 红 | 同 arch-pmem-001 |
| vast:gem5-fs:arch | arch-pmem-002 | smon 签名全 0（10 槽） | D | 同 001：atomic+caches=on PASS（repro 现场）；timing 红；3 轮同现象 | 同 arch-pmem-001 |
| user:gem5-se-atomic:libc-test | functional/stat | st_uid==geteuid() 失败：0 vs 1000 | D | repro/r4：同一文件 qemu size=6167 uid=1000 nlink=1；gem5 size=17592186044416 uid=0 nlink=4294967297000 ⇒ 布局错位 8 B；gem5 se_workload.cc.patch:314-328 仍是 128 B/32-bit nlink，kernel uapi stat.h 是 144 B/64-bit nlink（abi 0.9.5） | 按 kernel uapi 重写 packGuestStat 偏移/长度（144 B，nlink@24 uid@32 size@56 mtime@104），补 stat/fstat/newfstatat 回归 |
| user:gem5-se-atomic:libc-test | functional/popen | popen("echo hello") errno=8 (ENOEXEC) | G | 逐 case 日志；tset_matrix_user.py GEM5_ONLY_FAIL owner=environment；qemu 把宿主 /bin/echo 交给宿主内核执行，gem5 不能加载宿主 ELF | guest root 补 DADAO /bin/sh、echo（新任务）或标 not-applicable |
| user:gem5-se-atomic:libc-test | functional/spawn | posix_spawnp("echo") got 8 (ENOEXEC) | G | 同上（tset_matrix GEM5_ONLY_FAIL 已登记） | 同上 |
| user:gem5-se-atomic:libc-test | regression/daemon-failure | dup2(fdout,1) 返回 EMFILE（No file descriptors available） | D | repro/r5b：宿主 ulimit -n=1024；gem5 doDup3 先 ::dup(sim_fd) 再关目标槽，宿主 fd 表被 guest 填满后 ::dup 直接 EMFILE；qemu 用宿主 dup2 不占新 fd ⇒ qemu PASS | doDup3/dup2 改为宿主 dup2（或先释放目标槽再 dup） |
| user:gem5-se-atomic:libc-test | functional/utime | utime 后 st_mtim.tv_sec==0 失败，实测 1796644166（=运行时刻） | D | 同 stat：guest 读 mtime@104，gem5 把 ctime 写在 104；utimensat 本身已生效（repro/r5 与 stat 同源） | 同 functional/stat（同一 packer 修复） |
| user:gem5-se-atomic:libc-test | functional/vfork | execl 失败：Exec format error | G | 同上（vfork 本身成功，失败在 exec /bin/echo） | 同上 |
| user:gem5-se-atomic:libc-test | regression/execle-env | execle 失败：Exec format error | G | 同上 | 同上 |
| user:gem5-se-timing:libc-test | functional/fcntl | status==0 failed: lock failed to work | D | repro/r3：num-threads=1 时 fork 返回 EAGAIN，父进程 waitpid 失败、status 未初始化；--num-threads 64 ⇒ gem5 abort TimingSimpleCPU::completeIfetch 断言（timing.cc:837） | 修 gem5 SE timing 的 fork 子进程执行（completeIfetch 断言）；修后 timing 用 --num-threads 64 |
| user:gem5-se-timing:libc-test | regression/pthread_exit-dtor | fork 失败：EAGAIN | D | repro：t64 ⇒ timing.cc:837 断言（实测） | 同 fcntl |
| user:gem5-se-timing:libc-test | functional/ipc_shm | fork 失败：Resource temporarily unavailable (EAGAIN) | D | repro/r3：se.py timing 默认 --num-threads 1（patches/configs/dadao/se.py.patch:230），fork 无空闲 ThreadContext ⇒ allocGuestFd/clone 返回 EAGAIN；--num-threads 64 后改红为 gem5 timing 断言/ENOEXEC | 同 fcntl（根因是 timing 不能跑 fork 子进程） |
| user:gem5-se-timing:libc-test | functional/stat | st_uid 0 vs 1000 | D | 同 atomic functional/stat（与 CPU 模式无关） | 同 functional/stat |
| user:gem5-se-timing:libc-test | regression/pthread_cond-smasher | phase 0，0 threads inside，等待超时 | E | repro/r3：--num-threads 64 ⇒ PASS（线程本身可用，只是默认 1 个 ThreadContext 建不了线程） | 给 timing 成员 --num-threads 64（或用例声明），不涉及 gem5 代码 |
| user:gem5-se-timing:libc-test | functional/popen | popen 失败 errno=11 (EAGAIN)；--num-threads 64 后 errno=8 (ENOEXEC) | G | repro/r3：t1 的 EAGAIN 是 timing 默认单 context 的遮蔽；t64 后与 atomic 完全相同的 ENOEXEC（无 DADAO /bin/echo）⇒ 最终缺口在 guest root | guest root 补 DADAO /bin/echo（同 atomic popen）；顺带把 timing 成员 --num-threads 提到 ≥64 |
| user:gem5-se-timing:libc-test | functional/vfork | vfork 失败：EAGAIN | D | repro/r3：t64 ⇒ gem5 timing 断言（timing.cc:837，实测） | 同 fcntl |
| user:gem5-se-timing:libc-test | functional/utime | st_mtim.tv_sec==0 失败，实测当前时刻 | D | 同 atomic functional/utime | 同 functional/stat |
| user:gem5-se-timing:libc-test | functional/ipc_msg | fork 失败：EAGAIN | D | repro：--num-threads 64 ⇒ BLOCKED，sim.log=timing.cc:837 断言（实测） | 同 fcntl |
| user:gem5-se-timing:libc-test | regression/execle-env | execle 失败：Exec format error | G | 与 CPU 模式无关（exec 在 fork 之前失败） | 同 atomic execle-env |
| user:gem5-se-timing:libc-test | regression/fflush-exit | fork 失败：EAGAIN | D | repro/r3：t64 ⇒ BLOCKED + timing.cc:837 断言（实测） | 同 fcntl |
| user:gem5-se-timing:libc-test | regression/daemon-failure | fork 失败：EAGAIN | D | 同 ipc_msg（同一 fork 签名；daemon-failure t64 已实测同断言） | 同 fcntl |
| user:gem5-se-timing:libc-test | functional/spawn | posix_spawnp got 11 (EAGAIN)；t64 后 got 8 (ENOEXEC) | G | 同 popen：t64 后 got 8 | 同 popen |
| user:gem5-se-timing:libc-test | functional/ipc_sem | fork 失败：EAGAIN | D | 同 ipc_msg（同 fork 签名；ipc_sem t64 已实测同断言） | 同 fcntl |
| user:gem5-se-atomic:llvm-ts | MultiSource/Applications/d | exit=1，md5 不符；stderr=syntax error 'grammar.g' line 1 | D | repro/r4+r6：d 的 buf_read 用 fstat.st_size 定长，guest 读到 16 TB，截成 int=0 ⇒ 空缓冲区；qemu 同 ELF 解析成功 rc=0 | 同 functional/stat（stat 布局修复后此例应回绿） |
| user:gem5-se-atomic:llvm-ts | MultiSource/Benchmarks/Prolangs-C/unix-smail | exit=69，stdout 与参考同、退出码不同 | G | GEM5_ONLY_FAIL 已登记：deliver() 经 popen 调 /bin/lmail、/bin/smail；guest root 无 DADAO mailer，gem5 不能跑宿主 ELF（qemu 能） | 同 guest root 工具缺口（或标 not-applicable） |
| user:gem5-se-atomic:llvm-ts | MultiSource/Benchmarks/FreeBench/pcompress2 | exit=139 (0x8B=CFX11/RASUF)，stdout 0 B（qemu 82292 B） | D | repro/r6：3 轮 + 本机复现 139；qemu 同 ELF rc=0 且 82292 B；源码无 setjmp/fork/信号 ⇒ gem5 RA 环欠载误判，待定位到 PC | 另立 gem5 任务：定位 RASUF 的触发指令（-d cpu 窗口） |
| user:gem5-se-timing:llvm-ts | MultiSource/Benchmarks/Prolangs-C/unix-smail | 同 atomic unix-smail | G | 同 atomic | 同上 |
| user:gem5-se-timing:llvm-ts | MultiSource/Applications/d | 同 atomic d | D | 同 atomic d | 同 functional/stat |
| user:gem5-se-timing:llvm-ts | MultiSource/Applications/lemon | exit=0，两通道 0 B，md5 不符 | E | 参考是上游单流 digest；qemu 双通道 34 MB+740 B 被 blocked（不可拆）；gem5 atomic 3600 s 超时；gem5 timing 0 B/exit 0 ⇒ 无引擎可判 | 先定 oracle 形态（该例登记 unsplittable 或改单通道采集），再查 gem5 timing 0 B 是否同 stat 缺陷 |

## 每类可复现命令 + 关键输出

命令里的 `$GEM5`/`$SEPY` 指 `make build-gem5` 的 gem5.opt 与 `configs/dadao/se.py` 运行期落点；`$R` 指任务自己的运行期目录；全部在节点仓库根执行。

### E：arch-cache-001 的 10 s 单例预算

```sh
PARITY_GEM5_ARGS="--cpu-type timing" python3 tests/arch/run_arch.py \
  --platforms gem5 --level all --cache-model off --work-dir $R/cache-001 \
  --gem5 "$GEM5" --gem5-config "$SEPY" --case arch-cache-001 --mode hmon
# 追加 --timeout 120 再跑一次
```

关键输出（`repro/r1`、`r1b`）：默认 `FAIL gem5 arch-cache-001 rc=-2 载体 rc=-2（见 run.log）`、wall 10.33 s；`--timeout 120` ⇒ `PASS gem5 arch-cache-001 rc=0`、`单平台 gem5：仅对照 expected（21 槽）`；cache-002/003/004 同样在 120 s 下 PASS（12/16/15 槽）。签名本身正确，只是被 10 s 预算截断。

### D-1：gem5 SE `struct stat` 仍是 0.9.5 前布局

同一文件、同一 cwd，用同一个 3 行探针（open/fstat/printf）在 qemu 与 gem5 上跑：

关键输出（`repro/r4`、`r5`）：

```
qemu-dadao : size=6167            uid=1000 nlink=1
gem5 SE    : size=17592186044416  uid=0    nlink=4294967297000
```

`17592186044416 = 4096 << 32`：guest 读 `st_size@56`，gem5 把 `st_blksize` 写在 56；`uid@32` 读到的 rdev 低半=0。代码位置：`components/gem5/patches/src/arch/dadao/se_workload.cc.patch:314-328`（GuestStatSize=128、Nlink@20、Uid@24…）vs `components/linux/patches/arch/dadao/include/uapi/asm/stat.h.patch:42`（nlink 64 位、uid@32、size@56、mtime@104，sizeof=144）。连带 `functional/stat`（uid）、`functional/utime`（mtime 读到 ctime=当前时刻 1796644166）、`llvm-ts d`（buf_read 用 st_size，int 截成 0 ⇒ 空 grammar）。

### D-2：gem5 SE timing 不能跑 fork 子进程（默认 1 个 context）

```sh
DADAO_GEM5_SE_SIM_ARGS="--cpu-type timing --cycle-table $PWD/contracts/wuming-cycles.yaml" \
  python3 tests/ee-user/run_libc_test_user.py --link-mode static --engine gem5-se \
  --jobs 1 --json-out $R/popen.json --filter '^functional/popen$' \
  --timeout 300 --gem5-timeout 300 --work-dir $R/popen
# 再以 --num-threads 64 加进 DADAO_GEM5_SE_SIM_ARGS 跑 popen / fflush-exit / pthread_cond-smasher
```

关键输出（`repro/r3`）：

```
num-threads=1 : popen errno = 11 (EAGAIN)；pthread_cond-smasher "phase 0 (0 threads inside)" 超时
num-threads=64: popen errno = 8（转成环境缺口 ENOEXEC）；pthread_cond-smasher PASS
                 fflush-exit / fcntl / ipc_msg / vfork / pthread_exit-dtor ⇒ rc=-6
                 sim.log: TimingSimpleCPU::completeIfetch ... Assertion `_status == IcacheWaitResponse' failed (timing.cc:837)
```

即：默认 1 个 ThreadContext 把 fork 变成 EAGAIN（11 个 timing FAIL 的直接现象）；给足 context 后暴露真正的 gem5 缺陷——timing CPU 在 fork 子进程首次取指时断言 abort。`fcntl` 的 "lock failed to work" 也是同一路径（fork 失败 ⇒ waitpid ECHILD ⇒ status 未初始化）。

### D-3：gem5 FS timing + D-cache 与 cfx_pmem DMA 不一致

```sh
PARITY_GEM5_ARGS="--cpu-type timing" python3 tests/arch/run_arch.py \
  --platforms gem5 --level all --work-dir $R/pmem --gem5 "$GEM5" \
  --gem5-config "$SEPY" --case arch-pmem-001 --mode hmon
# 对照：同命令 --cpu-type atomic；以及同 ELF 手工走 shim，-machine 带/不带 cache-model=on
```

关键输出（`repro/r2`）：同 ELF、同判据下

```
timing + caches=on  ⇒ 签名全 0（DMA 全未完成），guest 仍 exit 0
timing + caches=off ⇒ 签名首两槽 00..02 / 0123456789abcdef（正确）
atomic + caches=on  ⇒ PASS（48/48 槽）
```

`cfx_pmem` 用例在 `tests/arch/modes.yaml` 明确声明 `cache_model: "on"`，所以 LR 跑法就是「timing + caches on」；DMA 的 functional 访问与 D-cache 不同步 ⇒ 见 0。002/003 同因（atomic 分别 PASS 10/26 槽）。

### D-4：`dup2` 在 fd 表满时多要一个宿主 fd

```sh
DADAO_GEM5_SE_SIM_ARGS="--cpu-type atomic" python3 tests/ee-user/run_libc_test_user.py \
  --link-mode static --engine gem5-se --jobs 1 --json-out $R/daemon.json \
  --filter '^regression/daemon-failure$' --timeout 300 --gem5-timeout 300 --work-dir $R/daemon
# 再用 strace -f -e trace=dup,dup2,openat 抓同一条 run_cmd
```

关键输出（`repro/r5`、`r5b`）：`daemon-failure.c:47 failed to dup pipe fd ...: No file descriptors available`；strace 里 `dup(9) = -1 EMFILE`。用例 `t_fdfill()` 故意填满 fd 表（宿主软限 1024），`doDup3` 先 `::dup(sim_fd)` 拿新宿主 fd 再关目标槽 ⇒ 必然 EMFILE；Linux/qemu 的 dup2 原地替换，不占新 fd。

### D-5：pcompress2 在 gem5 上取到 CFX11（RASUF）

关键输出（`repro/r6`）：gem5 atomic `exit=139 (0x8B=CFX11/RASUF)`、stdout 0 B；qemu 同 ELF `rc=0`、82292 B。3 轮 + 本机复现一致；源码无 setjmp/fork/信号，RA 环欠载触发点待 `-d cpu` 窗口定位。

### G：guest root 没有 DADAO `/bin/echo`（popen/spawn/vfork/execle-env/unix-smail）

关键输出（`repro/r6` 与逐 case 日志）：gem5 `popen errno=8`、`posix_spawnp got 8`、`execle: Exec format error`、`unix-smail exit=69`；同 ELF/同 cwd 下 qemu-user 全部 PASS（`unix-smail` 靠把宿主 `/bin/lmail`、`/bin/smail` 交给宿主内核）。`tests/ee-user/tset_matrix_user.py` 的 `GEM5_ONLY_FAIL` 已按 `owner=environment, issue=None` 登记这 5 例。

## 与既有 issue/任务对账（避免重复立项）

- **stat 布局（6 行：stat/utime ×2 模式、d ×2 模式）**：`issues-m20.yaml`/`issues-m19.yaml` 与 `milestones-m20.md` 均无对应条目（最接近的 ISS-367/362 是 llvm 输出拼接，已关闭且无关）⇒ 需新立 1 条 gem5 issue。
- **timing fork 断言（8 行）**：ISS-m20-154（已关闭）是「timing 退出 125 / 模式未观测」，ISS-m20-701（已关闭）是 cycle 窗口；本次是 `completeIfetch` 断言 + 默认 `--num-threads 1`，**无既有条目** ⇒ 新立。
- **dup2 EMFILE（1 行）**：ISS-m20-692（已关闭）是 setsockopt 换序，无关 ⇒ 新立（可与 fd/dup 族合并）。
- **pmem timing+caches（3 行）**：ISS-m20-420（已关闭）是 PTW 写回绕过 D-cache；本条是 DMA 与 D-cache 一致性，代码路径不同 ⇒ 新立，引用 420 作同类。
- **pcompress2 RASUF（1 行）**：ISS-367（已关闭）结论是输出拼接顺序；本次是机器故障 0x8B ⇒ 新立。
- **cache 10 s 预算（4 行）+ timing 线程 context（1 行，cond-smasher）**：源头是 `m20-qemu-011` 的 `platform_timeout`（gem5:10）与 `patches/configs/dadao/se.py.patch:230` 的 timing 默认 1 context；均无 open 条目 ⇒ 属 fixture 调整，不必立 gem5 issue。
- **guest root 工具（9 行：4 atomic + 3 timing + 2 unix-smail）**：`tset_matrix_user.py::GEM5_ONLY_FAIL`（`owner=environment`, `issue=None`）+ `GEM5-025t` 遗留①已登记；**无 open issue/任务** ⇒ 若要转绿需新立「guest-root DADAO 工具（sh/echo/mailer）」任务，否则标 not-applicable。
- **lemon（1 行）**：runner 已按设计把单流 digest + 双通道判为 blocked（`run_llvm_ts_user.py:2756`），无 issue ⇒ 先在测试侧定 oracle 形态。

## 结论（≤30 行）

1. 34 = arch 7 + libc 21 + llvm 6；按根因只有 **9 个独立缺陷/口径（D 5 / E 3 / G 1）**，不需要 34 个任务。
2. **arch-cache-001..004（E，4 行）**：签名正确，纯粹是 gem5 单例预算 10 s < 实测 10.33–10.56 s；调到 120 s 全绿。建议把 arch 载体 gem5 预算提到 ≥60 s。
3. **arch-pmem-001..003（D，3 行）**：同 ELF 下 `atomic+caches` PASS、`timing+no-caches` PASS、`timing+caches` 全 0 ⇒ gem5 FS timing+D-cache 与 cfx_pmem DMA 不一致（DMA 走 functional 访问绕过 cache）。
4. **gem5 SE `struct stat` 布局过期（D，6 行）**：gem5 仍按 128 B/32-bit nlink 打包，kernel uapi 已 144 B/64-bit nlink（abi 0.9.5）；实测 size=4096<<32、uid=0。连带 stat、utime、`d`（buf_read 用 st_size）。
5. **gem5 SE timing 跑不了 fork（D，8 行）**：默认 `--num-threads 1` 把 fork 变成 EAGAIN；给到 64 context 后 fcntl/ipc_msg/ipc_sem/vfork/pthread_exit-dtor/fflush-exit/daemon-failure 均实测 `TimingSimpleCPU::completeIfetch` 断言（timing.cc:837）。线程例 cond-smasher 在 64 下 PASS ⇒ 那 1 行只是 context 配置（E）；popen/spawn 在 64 下退成 ENOEXEC ⇒ 归 G。
6. **dup2 多要宿主 fd（D，1 行）**：`t_fdfill` 填满后 `doDup3` 的 `::dup` 返回 EMFILE；Linux/qemu 的 dup2 不占新 fd。
7. **pcompress2 CFX11/RASUF（D，1 行）**：qemu 同 ELF 正常输出 82292 B，gem5 机器故障 0x8B；待定位 PC。
8. **guest root 无 DADAO `/bin/echo`（G，9 行）**：popen/spawn/vfork/execle-env（4+1）+ unix-smail（2）同源，已在 `tset_matrix_user.py` 按 environment 登记，无 issue；qemu 过是因为执行宿主 ELF。
9. **lemon（E，1 行）**：参考是单流 digest，qemu 双通道不可拆 ⇒ blocked；gem5 atomic 3600 s 超时、timing 0 B/exit 0；先定 oracle 形态（gem5 timing 0 B 待查，疑与 stat 同源）。
10. **去重结论**：`issues-m20.yaml`/`milestones-m20.md` 里没有上述 5 个 gem5 缺陷的 open 条目（最近的 154/367/420/692 均已关闭且不同根因）⇒ 可安全按判定表新立 5 个 gem5 issue（stat 布局 / timing fork / dup2 / pmem caches / pcompress2）+ 2 个 fixture 项（cache 预算、timing context）；guest-root 工具缺口（G）按 not-applicable 或单独立项，由用户裁定。
11. **不修代码**：本任务只交判定表、复现与去重；修复按上表派单（stat 布局与 dup2 可合并为「gem5 SE ABI/fd 收口」一件，timing fork 与 pmem caches 各一件）。
12. 证据：离线 gate 全绿；`--inject` 三种注入（删行/非法归类/case 集合不符）均转红；`--nodes` 现场复跑 stat 探针与 cache 预算翻转均得到预期值。

## 完成区

**测试结果**：证据脚本默认 25/25 PASS、`--inject` 3/3 PASS、`--nodes` 现场 4/4 PASS（见下方复验输出）。
**修改文件**：`.tao/tasks/testcases/m20-testcases-065-gem5失败triage.md`（本文件：判定表/复现/结论/完成区/审阅记录）。运行期证据目录另有 `run.sh`、`triage.tsv`、`gen_triage.py`、`extract_task_table.py`、`logs/`（34）、`artifacts/`（7）、`repro/`（r1、r1b、r2–r6、live-*）、`m20-testcases-065-{offline,inject,nodes}.log`。
**验收结果**：`run.sh`（从任务工作树根执行）→ `SUMMARY: PASS`（25 项逐条 PASS：34 行覆盖 + 集合相等 + 任务表 34 行与 triage.tsv 逐格一致 + 结论 12 行 ≤30 + 每类 repro 关键串在盘）；`run.sh --inject` → 3 个变异均 `gate red as expected`（删行 33 行、非法归类 1 行、case 改名集合 differs）；`run.sh --nodes` 现场 4/4：qemu size==host size(1181)、gem5 uid=0、gem5 size=17592186044416、cache-001 `FAIL@10s → PASS@120s`；在主工作树里执行 ⇒ `refusing to run in the main worktree` rc=2（不落任何产物）。
**新发现/坑**：① gem5 SE 打包 stat 的偏移/长度自 `m20-infra-026`（nlink 加宽 0.9.5）后未跟改，128 B vs 144 B；② timing 默认 `--num-threads 1` 把「fork 不能跑」伪装成应用层 EAGAIN，给足 context 才暴露 `completeIfetch` 断言；③ `doDup3` 用 `::dup` 而非宿主 `dup2`，fd 表满时行为与 Linux 不同；④ pmem 用例在 `modes.yaml` 声明 `cache_model: on`，LR 的 `--cache-model off` 对它无效，因此实际一直在 timing+caches 下跑；⑤ arch 的 10 s 预算是 `m20-qemu-011` 的表值，cache 组这类重例刚好越界；⑥ 证据脚本必须从**任务工作树根**跑，cwd 在 `.work` 软链内会解析到主树并被拒（rc=2，符合 ISS-left-019）。
**遗留问题**：① pcompress2 的 RASUF 触发 PC 未定位（需 `-d cpu` 窗口，建议随新 issue 做）；② lemon 的 gem5 timing 0 B/exit 0 未定因（oracle 形态确定后再查）；③ 判定表里 5 个 gem5 缺陷的去重结论已写入 §对账，但**未立项**（按任务约束不修）；④ `--nodes` 复跑依赖 ics150 在线与节点仓库已同步。

## 审阅记录 → 第 1 轮 engineer 自审

**审查方式**：自主逐行（只读分析，无代码改动）；逐条核对「判定表行 ↔ cases.tsv 行 ↔ 日志文件 ↔ 复现日志关键串」，并用 `run.sh` 的注入/现场模式做独立复核。

| 检查点 | 结论 |
| --- | --- |
| 34 行覆盖与集合相等 | `triage.tsv` 与 cases.tsv 的 (member,case) 集合逐项相等，`run.sh` 直接比 set，非计数 |
| 归类可达性 | D 每条都有「同 ELF 换引擎/换配置」对照（qemu 或 gem5 atomic/无 cache）；E 每条都有「换预算/oracle」对照；G 有 qemu 对照 |
| 证据可追溯 | 34 份逐 case 日志在 `logs/`，arch 另有 `arch.json.<case>`；代码位置给到 patch 文件行号（se_workload/stat.h/se.py） |
| 计数口径 | 报告数 34 由 cases.tsv 现场派生（`count_fail`），未写死在脚本断言之外；类别计数现场 `awk` |
| 反例门控 | 删行 ⇒ 覆盖检查红；非法归类 ⇒ class 检查红；case 改名 ⇒ 集合检查红；均在被改副本上做，未动正本 |
| 断言可失败性 | 每类 repro 关键串均来自真实运行；`--nodes` 现场复跑（stat 探针/cache 翻转）可独立重现 |
| 副作用 | 节点侧只写任务自己的运行期目录（`.longrace` 下按任务号建子目录）；主树 0 行；不提交 git |

finding 处置：

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 初稿把 pmem 红因写成「`--cache-model off` 未透传」 | ✅已修 | 核对 `modes.yaml`：pmem 显式 `cache_model: on`，platform.py 会透传 case 值 | `repro/r2` 的四组合对照（atomic/timing × caches on/off） |
| F2 初稿把 popen/spawn timing 记为 D | ✅已修 | 先用 `--num-threads 64` 把「fork 不能跑」与「无 DADAO echo」拆开：popen/spawn 在 64 下退成 ENOEXEC（改回 G），cond-smasher 在 64 下 PASS（改 E），其余 fork 例 64 下断言（保持 D） | `repro/r3` + 现场补测 ipc_sem/daemon 的 t64 断言 |
| F6 初稿把 14 个 timing 例一刀切成「11 行 D」 | ✅已修 | 逐个用 t64 复跑后重分：D 8（fork 子进程断言）/ E 1（cond-smasher 仅 context 数）/ G 3（popen、spawn、execle-env） | t64 实测：fcntl/ipc_msg/ipc_sem/vfork/pthread_exit-dtor/fflush-exit/daemon-failure 均 `completeIfetch` 断言；cond-smasher PASS；popen/spawn errno=8 |
| F3 `fcntl` 初判「文件锁未实现」 | ✅已修 | 核对 libc-test 源码：fork 失败 ⇒ waitpid ECHILD ⇒ status 未初始化；归类改 D | `repro/r3`（t1 现象 + t64 断言） |
| F4 `--nodes` 的 argv 探针与 outdir 复用 | ✅已修 | 探针改 argv 路径、每次 `rm -rf m5` | 现场 4 项全 PASS |
| F5 脚本首版用 `tee` 且 `rc=$?` 取不到 gate 结果 | ✅已修 | 改重定向 + `rc=$fail` | 离线/注入/现场三模式实跑 |

**判决**：无未修 finding，任务状态置 `待验收`。

## 审阅记录 → 第 1 轮 reviewer 验收

**重跑（全部本人执行，原样输出/退出码）**

- `run.sh`（任务工作树根）→ 25 条 `PASS`、`SUMMARY: PASS`，rc=0。
- `run.sh --inject` → drop-row `rows 34→33`、bad-class `bad class=1`、set-mismatch `set differs`，三者 `gate red as expected (rc=1)`、`inject summary: PASS`，rc=0。
- 主工作树执行 → `run.sh: refusing to run in the main worktree (/mnt/tao/DADAO-v5)`，rc=2。
- **独立注入**：`cp triage.tsv .preinject`（md5 `4b6d26cafa4b5beb9786f09da05c316b`）→ `sed -i 5d` 删 arch-pmem-001 → rc=1、3 条 FAIL → `cp` 还原，md5 相等、复跑回绿（未用 git checkout）。

**覆盖与计数**：cases.tsv 现场 `engine~gem5 && verdict_norm=FAIL`=34（arch 7 / libc 21 / llvm 6；attempt 全 1、timeout 全 0）。本人 awk 抽任务书判定表 34 行 vs cases.tsv → `SETS_IDENTICAL`；D/E/G=**19/6/9**，任务书与 triage.tsv class 列逐行 `IDENTICAL`（D=3 pmem+6 stat+8 fork+1 dup2+1 pcompress2；E=4 cache+1 cond-smasher+1 lemon；G=9），与结论「D5/E3/G1 根因」自洽。

**抽样复现（本人跑，不采信）**

- **stat 布局**：本地重建 3 行探针 → `qemu: size=1181 uid=1000 nlink=1` / `gem5: size=17592186044416 uid=0 nlink=4294967297000`（与完成区逐字同）。源码：`se_workload.cc.patch:314-330` =128 B、Nlink@20(32b)、Uid@24、Size@48、Blksize@56(写 32b BE)、Mtime@88、Ctime@104；`arch/dadao/include/uapi/asm/stat.h` =144 B、nlink@24(64b)、uid@32、size@56、mtime@104。BE 推算 `4096<<32=17592186044416`、`1000<<32|1000=4294967297000`、uid←rdev=0、mtime@104←ctime ⇒ 三个观测值与「128 B / 32-bit nlink」错位**完全自洽**。
- **timing fork**：自建 fork 探针 `--num-threads 1` ⇒ `fork errno = 11`；`--num-threads 64` ⇒ `src/cpu/simple/timing.cc:837: void gem5::TimingSimpleCPU::completeIfetch(...): Assertion '_status == IcacheWaitResponse' failed.`（rc=134）。
- **doDup3**：`se_workload.cc.patch:1778-1801` 先 `int sim_fd = ::dup(host_entry->getSimFD()); if (sim_fd<0) return -errno;` **之后**才 `closeFDEntry(new_fd)` ⇒ fd 表满时 `::dup` 先 EMFILE（r5b `dup(9) = -1 EMFILE` 佐证）；Linux dup2 原地替换不占新 fd ⇒ 归因成立。

**E 类**：`run_arch.py:539` `platform_timeout={"qemu":10,"gem5":10,"chipyard":600}`；round 4 条 cache 行 wall 10.33/10.38/10.55/10.56 s、rc=-2、attempt=1，长跑命令未传 `--timeout` ⇒ 走 10 s 默认。**本人本机复跑 arch-cache-001 默认预算 PASS（wall 7.13 s、21 槽）** ⇒ 预算卡线/负载敏感、非 gem5 缺陷，E 成立；FAIL@10s→PASS@120s 翻转见 `repro/live-arch-cache.log`（ics150 现场）。cond-smasher：`se.py.patch:229-230` `args.num_threads = 1 if timing else 64` 属实，r3 t64 ⇒ PASS。

**G 类**：`tset_matrix_user.py:110-159` `GEM5_ONLY_FAIL` 中 `owner="environment", issue=None` 恰 5 条（popen/spawn/vfork/execle-env/unix-smail）。本人复现同一 `popen.elf`：`qemu-dadao` ⇒ `popen ok: hello` rc=0；gem5 SE atomic ⇒ `popen failed errno=8 (Exec format error)`。

**issue 对账**：`issues-m20.yaml` 199 条 + `issues-m19.yaml` 20 条**全 `status: closed`（open=0）**；`milestones-m20.md` 进行中 6 件无一覆盖 5 根因。逐条核被引条目 154（timing 退出 125/模式未观测）、701（timing 异步 jump 窗口）、692（setsockopt 换序）、420（node_tlb writePteOr 绕 D-cache）、ISS-367（pcompress2 输出拼接）均 closed 且根因不同 ⇒ **5 个根因确无 open issue**；`m20-infra-059` 只改 `longrace_sched.PLATFORM_CASE_TIMEOUT_S`，不碰 `run_arch.platform_timeout`，无重复立项。

**范围**：`git diff --stat master...HEAD` 空；任务 worktree `git status` 仅任务书 1 行；无 `spec/`、契约、版本号改动；未提交 git。主树快照对账：验收前 0 行 → 验收后 1 行 `M .tao/tasks/infra/m20-infra-060-报告一致性修复.md`（mtime 20:20:14，属并发会话 060，非本任务、非本人注入）。

**分类点名**：逐条核 34 行，**未发现错分**。两处口径已复核可接受：timing `popen`/`spawn` 现象是 t1 EAGAIN、按**残余根因**归 G（t64 实测 errno=8）；timing `vfork` t64 实测撞断言故归 D（与 atomic vfork 归 G 不矛盾，t64 未走到 exec）。`pcompress2` 机制「RA 环欠载」本人未复现，但表内已标「待定位 PC」，按「qemu 同 ELF rc=0/82292 B + gem5 机器故障 CFX11(0x8B)」立 issue 成立。

**findings（文档级，按 §6.5 不阻断）**

- **F1 数字笔误**：arch-cache-002 行写「**3 轮** wall 10.33–10.56 s」——实为 attempt=1 的 **4 条不同 case**（10.33/10.38/10.55/10.56，分处 ics170/ics180/server207×2），并无「3 轮」。
- **F2 措辞（会误导后续派单）**：G 类依据「guest root 无 DADAO /bin/echo」——G 类 9 行全是 **SE**，SE 的 `-L` root（`work_dir/<mode>/root`）只有 `lib/`、`loader_args` 只 redirect `/lib`，故 `/bin/sh` 落到宿主 x86 ELF，该句在 SE 语境成立；但仓内 Linux initramfs（`.work/build/linux/initramfs/initramfs.cpio`）实有 `bin/echo`、`bin/sh`，**FS 语境不成立**。建议列应写「SE guest root 未挂 /bin + gem5 SE 无宿主 ELF 回退」，否则会去改 FS rootfs。
- **F3 证据未落盘**：`ipc_sem`、`daemon-failure`(timing) 标「t64 已实测同断言」但 `repro/` 未留现场（r3 只有 fflush-exit 的 BLOCKED+断言）；结论 §5 的 8 行枚举漏 `ipc_shm`（表内 D）。
- **F4 未复现**：arch-cache FAIL@10s 本机不复现（7.13 s 即 PASS），翻转证据仅 `repro/live-arch-cache.log` + cases.tsv；属负载敏感，不影响 E 结论。

**判决**：**Accepted**。34 条覆盖、D/E/G 19/6/9 一致、三条关键判断独立复现、`run.sh` 25/25 + 注入 3/3 + 主树 rc=2、5 根因无 open issue、范围无越界；F1–F4 交 architect 在收尾提交里顺手改，不返工。
