# m20-infra-025: ABI 类型宽度审计（64 位优先）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（只读盘点，不改任何代码）
**可并行分片**：是（linux+musl+picolibc / llvm / qemu+gem5 三组）
**预估**：4–6 h（三组盘点 + 汇总）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

DADAO **原生 64 位**（`spec/DADAO-21 §2.1`：`long`/指针/`size_t` 均 8B；§2.2：聚合体至少 8B 对齐）。多个模块存在「同一类型有 16/32/64 变体，却缺省/补丁选了 16 或 32」的 ABI 偏差；SysV IPC `ipc_perm.mode`（16 vs 32）只是其中一例。

要求**统一盘点**，产出逐项可回溯的审计表，**由用户逐项裁定「改/不改」后**再另立实现任务；本任务不改任何代码。

## 范围（盘点清单与三组分工）

### 待盘点类型清单（统一口径：原生 64 位，long/指针/size_t = 8B，聚合 ≥8B 对齐）

- **基础整数/偏移**：`mode_t` `uid_t` `gid_t` `dev_t` `ino_t` `off_t` `nlink_t` `blkcnt_t` `blksize_t` `pid_t` `id_t` `key_t` `time_t` `clock_t` `clockid_t` `suseconds_t` `useconds_t` `size_t` `ssize_t` `ptrdiff_t` `intptr_t` `uintptr_t` `intmax_t` `uintmax_t` `wchar_t` `wint_t` `socklen_t` `sa_family_t` `rlim_t`
- **ABI 承重结构体**：`stat`/`statfs`/`statvfs` 家族、`dirent`、`termios`/`winsize`、`sigset_t`/`sigaction`/`siginfo_t`/`ucontext_t`/`mcontext_t`、`sockaddr` 家族（`in`/`in6`/`un`/`storage`）、`msghdr`/`cmsghdr`/`iovec`/`timeval`/`timespec`/`itimerval`、`rusage`/`rlimit`/`utsname`/`sysinfo`、SysV IPC 系列（`ipc_perm`/`semid_ds`/`shmid_ds`/`msqid_ds`/`sembuf`…）、`pollfd`/`epoll_event`/`eventfd`…

> 上表为盘点基线；各组件另有同型「多宽度变体」一律纳入。

### 三组分工（文件/组件不重叠，可并行）

| 组 | 组件/模块 | 盘点对象 |
| --- | --- | --- |
| A | linux + musl + picolibc | 内核 `arch/dadao`/uapi 头、libc 类型定义（`termios`/`sigset`/`ucontext`/`sockaddr`/`msghdr`/`iovec`/`rusage`/`rlimit`/`stat`/`dirent`/`ipc`/时钟等）——ABI 真源 |
| B | llvm | clang 内置类型（`intptr_t`/`intmax_t`/`wchar_t`/`size_t`…）、compiler-rt、CodeGen 对 ABI 承重类型宽度/对齐的假设 |
| C | qemu + gem5 | linux-user 目标结构体布局镜像（`sockaddr`/`stat`/`iovec`/`rusage`/`ipc`/`termios`… 的 syscall 参数/结果结构体）——须与内核一致 |

## 交付物（统一表 + 三档分类）

一张统一表，列：`模块 | 文件:行 | 类型/字段 | 当前宽度 | 变体(16/32/64) | 64 位候选 | 影响面 | 证据`。

每项按三档归类：

- **确定出错**：16/32/64 变体已存在，但缺省/补丁选了窄宽度（如 `ipc_perm.mode` 16 vs 32）。
- **仅潜在**：当前选择与 64 位口径不符，但无显式变体 / 未观察到不一致。
- **已一致**：已是 64 位，无需改。

每项附「改成 64 位的代价」：改哪些文件 / 是否动已交付 ABI（动则破坏 ABI，需版本升级 + 重新链接）/ 是否需同步 qemu/gem5/内核。

## 验收

1. 统一表逐项可回溯到源码（`文件:行` + 证据）；`grep`/AST 证据可复现（命令/脚本落运行期证据目录）。
2. 不改任何代码：本任务是盘点；用户对每项给出「改/不改」后才另立实现任务。
3. 三组结果汇总为一张表；任务书完成区只写结论 + 证据路径（≤30 行），明细落运行期证据目录。
4. 三档归类口径明确，每项「改成 64 位的代价」完整（改哪些文件 / 是否动已交付 ABI / 是否同步 qemu/gem5/内核）。

## 约束

- 只读：不写共享源树、不改组件补丁、不改任何源码/头文件/生成产物。
- 证据落运行期证据目录（不入库）；任务书不写运行期具体路径。
- 不提交 git 实现代码；本任务仅任务书入库（盘点结论留在运行期目录，待用户裁定后另立实现任务）。
- 号段 `ISS-m20-660`–`669`。
- 独立 worktree（分支 `m20-infra-025`）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待实现后追加）
