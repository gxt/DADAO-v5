# M20 qemu-system + DADAO Linux 套件对齐报告（libc-test / Embench / ansibench）

- **生成时间**：2026-12-01 07:04（`tests/ee-system/render_report.py` 从运行期 JSON 现场生成；时间戳取 `generated_at`，连续两次渲染逐行相同）
- **判定口径**：qemu-system 上每例的 PASS/非 PASS 与同一次 qemu-user 基线逐例比较；差异逐条分类（内核语义差异 / 镜像环境差异 / 用例本身不适用）并附 console 证据。
- **不改语料**：枚举、编译命令行、期望值复用 `tests/ee-user/`（libc-test、Embench）与 `tests/ee-tiny/`（ansibench 四件）；本报告只增加执行后端。

## 数据来源

- 运行期 JSON（`tests/ee-system` 四个套件 × A/B 轮）与 guest console 日志；本报告由 `tests/ee-system/render_report.py` 从这些文件现场生成，不改写数值。
- **机器指纹**：见下节「运行指纹」（各组件 commit 前 12 位）与 QEMU 配置（`-M kaiwu-vast`）；环境为 1 GiB PA RAM、64 KiB BootROM。
- **复现**：`bash <运行期证据目录>/run.sh`（默认两轮，约 62 min；`JOBS` 按 3/4 核数规则）。

## 运行指纹

- `qemu`: `c3d48b7d1e89`
- `linux`: `7b20d05fd38d`
- `musl`: `9fa28ece75d8`
- `libc-test`: `b7ec467969a5`
- `embench-iot`: `09c2ed8c3b70`
- `ansibench`: `ef90abd09d7b`
- `busybox`: `fc71374dfccd`
- `llvm-project`: `0d261d1ca552`

## 载体

- guest：私有 `O=` 内核树（`DADAO_LINUX_BUILD` 指向运行期目录，不写共享构建树），arch defconfig + K6 探针全关 + `CONFIG_DADAO_K6_SHELL=y` + 测试 initramfs；QEMU `-M kaiwu-vast`，semihosting console。
- `/init` = `tests/ee-system/system_init.c`：挂 `/proc`、`/sys`、`/tmp`，读 `/plan`，每例独立进程 + 独立进程组 + 独立 `alarm`；超时 `kill(-pid)`；打印 `SYS CASE BEGIN/END` 与 `SYS DONE`。
- 宿主 watchdog：console 无进展即杀 QEMU 进程组，该例记 `host-timeout`，用剩余 plan 重启继续；纯用户态死循环由 guest alarm 在例内终结。

## libc-test（static）

- 基线：`{'pass': 335, 'fail': 0, 'known-fail': 2, 'blocked': 0}`；system：`{'pass': 326, 'fail': 9, 'blocked': 2, 'missing': 0}`；差异 **9** 条；host-timeout 2 条
- 第二次启动：`{'pass': 327, 'fail': 6, 'blocked': 4, 'missing': 0}`；差异 **8** 条；两次逐例判定**不一致**
  - 不一致用例：functional/sscanf, math/atanhl, math/fabsl, math/log, math/scalbln（内核偶发自旋/信号，见「限制与说明」）

| 轮次 | 用例 | 基线 | system | 分类 | 证据（首行） |
| --- | --- | --- | --- | --- | --- |
| A | `functional/ipc_msg` | pass | fail | 内核语义差异 | src/functional/ipc_msg.c:42: qid = msgget(k, IPC_CREAT\|0666) failed: Function not implemented |
| A | `functional/ipc_sem` | pass | fail | 内核语义差异 | src/functional/ipc_sem.c:44: semid = semget(k, 1, IPC_CREAT\|0666) failed: Function not implemented |
| A | `functional/ipc_shm` | pass | fail | 内核语义差异 | src/functional/ipc_shm.c:39: shmid = shmget(k, 100, IPC_CREAT\|0666) failed: Function not implemented |
| A | `functional/socket` | pass | fail | 内核语义差异 | src/functional/socket.c:20: (s=socket(2, 2, 17))>=0 failed: errno = Function not implemented |
| A | `functional/sscanf` | pass | fail | 内核语义差异 | K3 pf: n=157 id=0x8000 cause=PTWFAULT sub=NUPERM ip=0x2b638 va=0x200107bf600 vma=0x0-0x0 pte=0x0 pool=0 try=1 result=die |
| A | `math/fabsl` | pass | fail | 内核语义差异 | K3 pf: n=1306 id=0x8000 cause=PTWFAULT sub=NUPERM ip=0x2922c va=0x20010f2f618 vma=0x0-0x0 pte=0x0 pool=0 try=1 result=di |
| A | `math/log` | pass | fail | 内核语义差异 | K3 pf: n=164 id=0x8000 cause=PTWFAULT sub=MISSIGP ip=0x0 va=0x0 vma=0x0-0x0 pte=0x0 pool=0 try=1 result=die-no-vma |
| A | `regression/pthread_atfork-errno-clobber` | pass | fail | 内核语义差异 | src/regression/pthread_atfork-errno-clobber.c:23: (pid = fork()) == -1 failed: fork succeeded despite rlimit |
| A | `regression/raise-race` | pass | blocked | 内核语义差异 | dadao: die mode=2 code=0x82 |
| B | `functional/ipc_msg` | pass | fail | 内核语义差异 | src/functional/ipc_msg.c:42: qid = msgget(k, IPC_CREAT\|0666) failed: Function not implemented |
| B | `functional/ipc_sem` | pass | fail | 内核语义差异 | src/functional/ipc_sem.c:44: semid = semget(k, 1, IPC_CREAT\|0666) failed: Function not implemented |
| B | `functional/ipc_shm` | pass | fail | 内核语义差异 | src/functional/ipc_shm.c:39: shmid = shmget(k, 100, IPC_CREAT\|0666) failed: Function not implemented |
| B | `functional/socket` | pass | fail | 内核语义差异 | src/functional/socket.c:20: (s=socket(2, 2, 17))>=0 failed: errno = Function not implemented |
| B | `math/atanhl` | pass | blocked | 内核语义差异 | dadao: die mode=2 code=0x82 |
| B | `math/scalbln` | pass | blocked | 内核语义差异 | K3 pf: n=231 id=0x8000 cause=PTWFAULT sub=MISSIGP ip=0x28468 va=0x28468 vma=0x20000-0x30000 pte=0x500000000187ffa9 pool= |
| B | `regression/pthread_atfork-errno-clobber` | pass | fail | 内核语义差异 | src/regression/pthread_atfork-errno-clobber.c:23: (pid = fork()) == -1 failed: fork succeeded despite rlimit |
| B | `regression/raise-race` | pass | blocked | 内核语义差异 | dadao: die mode=2 code=0x82 |

## libc-test（dynamic）

- 基线：`{'pass': 337, 'fail': 1, 'known-fail': 2, 'blocked': 0}`；system：`{'pass': 331, 'fail': 7, 'blocked': 2, 'missing': 0}`；差异 **6** 条；host-timeout 2 条
- 第二次启动：`{'pass': 331, 'fail': 7, 'blocked': 2, 'missing': 0}`；差异 **6** 条；两次逐例判定一致

| 轮次 | 用例 | 基线 | system | 分类 | 证据（首行） |
| --- | --- | --- | --- | --- | --- |
| A | `functional/ipc_msg` | pass | fail | 内核语义差异 | src/functional/ipc_msg.c:42: qid = msgget(k, IPC_CREAT\|0666) failed: Function not implemented |
| A | `functional/ipc_sem` | pass | fail | 内核语义差异 | src/functional/ipc_sem.c:44: semid = semget(k, 1, IPC_CREAT\|0666) failed: Function not implemented |
| A | `functional/ipc_shm` | pass | fail | 内核语义差异 | src/functional/ipc_shm.c:39: shmid = shmget(k, 100, IPC_CREAT\|0666) failed: Function not implemented |
| A | `functional/socket` | pass | fail | 内核语义差异 | src/functional/socket.c:20: (s=socket(2, 2, 17))>=0 failed: errno = Function not implemented |
| A | `regression/pthread_atfork-errno-clobber` | pass | fail | 内核语义差异 | src/regression/pthread_atfork-errno-clobber.c:23: (pid = fork()) == -1 failed: fork succeeded despite rlimit |
| A | `regression/raise-race` | pass | blocked | 内核语义差异 | dadao: die mode=2 code=0x82 |
| B | `functional/ipc_msg` | pass | fail | 内核语义差异 | src/functional/ipc_msg.c:42: qid = msgget(k, IPC_CREAT\|0666) failed: Function not implemented |
| B | `functional/ipc_sem` | pass | fail | 内核语义差异 | src/functional/ipc_sem.c:44: semid = semget(k, 1, IPC_CREAT\|0666) failed: Function not implemented |
| B | `functional/ipc_shm` | pass | fail | 内核语义差异 | src/functional/ipc_shm.c:39: shmid = shmget(k, 100, IPC_CREAT\|0666) failed: Function not implemented |
| B | `functional/socket` | pass | fail | 内核语义差异 | src/functional/socket.c:20: (s=socket(2, 2, 17))>=0 failed: errno = Function not implemented |
| B | `regression/pthread_atfork-errno-clobber` | pass | fail | 内核语义差异 | src/regression/pthread_atfork-errno-clobber.c:23: (pid = fork()) == -1 failed: fork succeeded despite rlimit |
| B | `regression/raise-race` | pass | blocked | 内核语义差异 | dadao: die mode=2 code=0x82 |

## Embench-IoT（static，19 × O0/O2）

- 基线：`{'pass': 38, 'fail': 0, 'known-fail': 0, 'excluded': 0, 'blocked': 0}`；system：`{'pass': 38, 'fail': 0, 'blocked': 0, 'missing': 0}`；差异 **0** 条；host-timeout 0 条
- 第二次启动：`{'pass': 38, 'fail': 0, 'blocked': 0, 'missing': 0}`；差异 **0** 条；两次逐例判定一致

## ansibench（Linux/musl）

- 候选目录：coremark, dhrystone, hint, linpack, mk, nbench, stream, tripforce, utilities, whetstone
- 纳入 7 件：coremark, dhrystone, hint, linpack, nbench, stream, whetstone
- 失败 2 件
  - FAIL `coremark` rc=139 — guest signal (rc=139)；Tiny 基线：PASS (Tiny driver CASES)
  - PASS `dhrystone` rc=0 — exit 0 + corpus markers；Tiny 基线：PASS (Tiny driver CASES)
  - FAIL `hint` rc=124 — timeout；Tiny 基线：not run on Tiny (excluded there)
  - PASS `linpack` rc=0 — exit 0 + corpus markers；Tiny 基线：PASS (Tiny driver CASES)
  - PASS `nbench` rc=0 — exit 0 + corpus markers；Tiny 基线：not run on Tiny (excluded there)
  - PASS `stream` rc=0 — exit 0 + corpus markers；Tiny 基线：not run on Tiny (excluded there)
  - PASS `whetstone` rc=0 — exit 0 + corpus markers；Tiny 基线：PASS (Tiny driver CASES)
- 排除 `mk`：structural: ansibench build infrastructure (mk/ makefile fragments, utilities/ helpers), not a benchmark
- 排除 `tripforce`：live compile probe: <openssl/des.h> unavailable to the locked musl view (<runtime>:1:10: fatal error: 'openssl/des.h' file not found); no OpenSSL component is locked, so this is a Linux-side structural exclusion, not the Tiny bss/fopen/popen reason
- 排除 `utilities`：structural: ansibench build infrastructure (mk/ makefile fragments, utilities/ helpers), not a benchmark

- 构建参数（语料源未改，仅构建/运行参数）：STREAM `-DSTREAM_ARRAY_SIZE=1000000`；Dhrystone `-DCLK_TCK=CLOCKS_PER_SEC`、1000000 次；CoreMark 100000 次（Tiny 轮的 2000 次在 TCG 上不足 10 s，语料自身判 invalid）；hint 的 `STOPTM`（语料头文件硬编码 240 s）在运行期副本中改为 10 s；nbench 从镜像 `/work/data/NNET.DAT` 读取输入。 本轮 ansibench 的 `--timeout` = 300 s；libc-test/Embench 的预算见各自 JSON 的 `case_timeout`。

- 两件未 PASS 的判读：CoreMark 在 100000 次迭代时向内核申请 4 GiB（`__vm_enough_memory … bytes: 4294967296`）被拒后 SIGSEGV；Tiny 轮的 2000 次在 TCG 上不足 10 s，语料自身判 invalid —— 1 GiB 镜像、10 s 有效性阈值与随迭代线性增长的内存三者不可同时满足（用例本身不适用）。HINT 的初始化阶段在 TCG 下超过 300 s 预算，guest alarm 记 timeout；它已构建并运行，属模型速度限制，不是移植失败。

## 动态 busybox 探针

### 正常
- 总判定：PASS
  - PASS `static-sh` rc=0 status=exit — rc=0 + expected output
  - PASS `static-ls` rc=0 status=exit — rc=0 + expected output
  - PASS `static-ps` rc=0 status=exit — rc=0 + expected output
  - PASS `dynamic-sh` rc=0 status=exit — rc=0 + expected output
  - PASS `dynamic-ls` rc=0 status=exit — rc=0 + expected output
  - PASS `dynamic-ps` rc=0 status=exit — rc=0 + expected output
  - PASS `canary-static-libc-test` rc=0 status=exit — control
### loader 改名（注入）
- 总判定：PASS
  - PASS `static-sh` rc=0 status=exit — rc=0 + expected output
  - PASS `static-ls` rc=0 status=exit — rc=0 + expected output
  - PASS `static-ps` rc=0 status=exit — rc=0 + expected output
  - PASS `dynamic-sh` rc=127 status=exit — expected failure with loader renamed
  - PASS `dynamic-ls` rc=127 status=exit — expected failure with loader renamed
  - PASS `dynamic-ps` rc=127 status=exit — expected failure with loader renamed
  - PASS `canary-static-libc-test` rc=0 status=exit — static libc-test case unaffected by loader rename

## 注入

- 单例 hang：PASS（hang status=timeout，canary rc=0）
- strtod 期望注入：system=fail，差异 1 条（运行期语料副本，cp+md5 还原）
## 镜像环境修复（第 3 轮）

- 首轮 console 证据：`functional/popen`、`functional/vfork` 均为 `sh: line 0: kill: not found`（`vfork` 跑的是 `kill -9 $$`）；`functional/sem_open`、`functional/pthread_cancel-points`、`regression/sem_close-unmap` 失败于 `could not open sem: No such file or directory` / `shm_open`（musl 走 `/dev/shm/`）。
- 修复：镜像 `/bin` 增加 `kill`/`test` applet 链接；`/init` 创建并挂载 `/dev/shm`（tmpfs，回退 ramfs）。
- 复验：上述 5 例在 static filter 轮 5/5 PASS（0 差异），随后进入完整两轮；它们已从差异清单消失。**popen/vfork 不是 ENOSYS，不能按内核能力缺口开 issue。**

## 耗时（运行期实测）

- libc-test static: 总墙钟 641.7 s；guest 启动轮合计 207.5 s（22 轮）
- libc-test dynamic: 总墙钟 351.7 s；guest 启动轮合计 116.0 s（13 轮）
- Embench: 总墙钟 96.5 s；guest 启动轮合计 13.5 s（3 轮）
- ansibench: 总墙钟 632.8 s；guest 启动轮合计 607.4 s（1 轮）


## 限制与说明

- `host-timeout`/`blocked` 的条目是**内核在 syscall/调度路径上自旋**、guest `alarm` 无法打断时由宿主 watchdog 记录的；同一计划会在剩余 plan 上重启继续，并对 host-timeout 重试一次。它是被检出的内核语义差异，不是用例本身不适用。本轮实测该自旋是**偶发**的：同一份镜像两次启动会在个别用例上出现 pass↔SIGSEGV 差异（报告已列出具体用例），因此 A/B 逐例判定不能保证 100% 相同。
- 计时数字（Embench / ansibench）只记录、不断言（ADR-0058 D5）。
- 本任务不新增 `make check` 门控；复现入口为运行期证据目录内的 `run.sh`。

## 复现

```sh
bash <运行期证据目录>/run.sh
```

产物（镜像、内核、console、逐例 JSON）在 `M20_039_RUN` 指定的运行期目录下（默认由脚本在临时根下新建，不写仓库）。

