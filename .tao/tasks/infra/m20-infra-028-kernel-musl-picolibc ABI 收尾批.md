# m20-infra-028: kernel/musl/picolibc ABI 收尾批（D01/D02/D06）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-spec-013`（0.9.5 已合入）；musl 与 `m20-infra-024` 串行（等其合入后再派）
**可并行分片**：否（跨 kernel/musl/picolibc 三组件，共享 sysroot 与源树）
**预估**：1–1.5 天（参照 `m20-infra-024` 同类跨组件 ABI 对齐的派单→合入实测）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

0.9.5（`m20-spec-013` 已合入）后，kernel / musl / picolibc 三组件尚有三处 ABI 收尾：

- **D01 `MINSIGSTKSZ` kernel UAPI 2048 → 2376**：`include/uapi/asm-generic/signal.h` 的 `MINSIGSTKSZ=2048` 需改 2376（musl 已是 2376；qemu/gem5 侧由 `m20-infra-027` D19 处理）。含 `sigaltstack` 越界写回归：小栈被 rt_sigframe 越界写（musl 侧判据为 2375 拒 / 2376 收）。
- **D02 `ucontext_t` 对齐**：kernel `struct ucontext` = 2248 B（`uc_mcontext` = `struct sigcontext` = `user_regs_struct` 2048 + `__unused[4]` 32 = 2080 B）vs musl 2216 B（`uc_mcontext` = `mcontext_t` = 2048 B，缺 32 B 保留）。按 kernel 对齐，musl 补 32 B pad；`getcontext/setcontext` 与信号返回（`rt_sigreturn`）验证。
- **D06 picolibc `struct rusage` 32 B → 144 B**：kernel `struct rusage`（64 位）= 144 B（2×`timeval` + 14×`long`）；picolibc `libc/include/sys/resource.h` 目前只有 `ru_utime/ru_stime`（32 B）。扩到 144 B 并核 `getrusage` 不越界写。

## 范围（逐条）

### D01 MINSIGSTKSZ（kernel UAPI）

- kernel UAPI `MINSIGSTKSZ` 2048→2376（在 `arch/dadao/include/uapi/asm/signal.h` 覆写，或改 asm-generic 值并记录差异面）。
- `sigaltstack` 越界写回归：2375 拒 / 2376 收；小栈上投递 rt_sigframe 不越界写（对齐 musl 侧已有判据）。

### D02 ucontext_t（musl 补 pad）

- musl `arch/dadao/bits/signal.h` 的 `ucontext_t`（`uc_mcontext` 用 `mcontext_t` 2048 B）对齐 kernel 2248 B：补 32 B（即 `uc_mcontext` 用 `struct sigcontext` = `mcontext_t` + `__unused[4]`），使 `sizeof(ucontext_t)`=2248、`uc_mcontext` 偏移/大小与 kernel 一致。
- `getcontext/setcontext` 与信号返回（`rt_sigreturn` 恢复现场）验证。

### D06 picolibc rusage

- picolibc `struct rusage` 32 B → 144 B（对齐 kernel 64 位布局：`ru_utime/ru_stime` timeval + `ru_maxrss`…`ru_nivcsw` 14 个 `long`）。
- 核 `getrusage` 不越界（kernel 写 144 B，picolibc 结构 ≥144 B）。

## 验收

1. 每项（D01/D02/D06）有**可达 FAIL 注入**：注入「2048/2216/32B 旧值」⇒ 对应 qemu-system 用例红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
2. qemu-system 用例：D01 `sigaltstack` 边界（2375/2376）、D02 `getcontext/setcontext` + 信号返回、D06 `getrusage` 不越界。
3. 三组件结构大小/偏移现场数字：`sizeof`/`offsetof`（kernel ucontext_t 2248 / musl 2248 / picolibc rusage 144），逐条对照真源。
4. 不改 `spec/`/契约（0.9.5 已由 `m20-spec-013` 定）。

## 约束

- 独立 worktree（分支 `m20-infra-028`）；私有源树 `tools/infra/private_source.sh <c> <task-id>` + 私有 build；不写共享源树/安装根、不提交 git。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期具体路径。
- 号段 `ISS-m20-695`–`697`（D01/D02/D06 各登记 1 条；与 `m20-infra-027` 共用 `ISS-m20-690`–`699` 段）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
