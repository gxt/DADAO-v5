# m20-infra-027: qemu/gem5 ABI 非破坏批（D16–D20）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（实现无前置；但 qemu/gem5 与 `m20-infra-024` 同组件，串行——024 合入后再派）
**可并行分片**：否（跨 qemu/gem5 两组件，共享 sysroot 与信号/套接字测试面；如需按组件拆 shard 由主会话另定）
**预估**：1–1.5 天（参照 `m20-infra-024` 同类跨组件 ABI 对齐的派单→合入实测）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

ABI 类型宽度审计（`m20-infra-025`）与 0.9.5 口径收尾后，qemu-user / gem5 SE 仍有五处与内核 / musl **不一致**但**非破坏性**（不动 spec/契约，只对齐结构布局与端序）的偏差：

- **D16 `sigaction.sa_mask` 偏移**：内核 `k_sigaction`（musl `src/internal/ksigaction.h`，`SA_RESTORER` 下）= `{handler@0, flags@8, restorer@16, mask[2]@24}`（40 B，`mask` 为 16 B sigset）。qemu-user 与 gem5 SE 均按 `{handler@0, flags@8, mask@16}` 建结构（缺 `restorer` 槽、`mask` 提前 8 B）。后果：handler 期间的屏蔽集（`sa_mask`）读错偏移、`sigaction(..., &old)` 写回 `old.sa_mask` 位置错、`restorer` 槽被 `mask` 写坏。
- **D17 `sin6_scope_id` 端序**：`sin6_scope_id` 是 32 位字段（`abi_uint`）。qemu `host_to_target_sockaddr()` 用 `tswap16`（错误，应为 `tswap32`，与 `target_to_host_sockaddr()` 一致）；gem5 `sockaddrToGuest()/sockaddrToHost()` 未对 32 位字段做端序转换。
- **D18 `getsockopt/setsockopt` 非 timeval 选项**：`SO_ERROR/SO_TYPE/SO_SNDBUF/SO_PEERCRED/linger` 等非 `timeval` 选项缺 host↔guest 转换（字节序/位宽），qemu 与 gem5 同改。
- **D19 `MINSIGSTKSZ` 2048 → 2376**：qemu generic `TARGET_MINSIGSTKSZ=2048`（`linux-user/generic/signal.h`）与 gem5 SE 侧最小栈常量需改 2376（musl 已是 2376；kernel UAPI 由 `m20-infra-028` D01 处理）。
- **D20 qemu `target_shminfo` 补 `__unused[4]`**：内核 `struct shminfo64`（`include/uapi/asm-generic/shmbuf.h`）尾含 `__unused1..4` 四个 `unsigned long`；qemu `linux-user/syscall.c` 的 `struct target_shminfo` 只 5 字段（40 B），`host_to_target_shminfo` 写不满内核真实结构（72 B）。

## 范围（逐条）

### D16 sigaction.sa_mask（qemu-user + gem5 SE）

- **qemu-user**：`linux-user/dadao/` 的 `target_sigaction` 结构（或其 generic 路径）改为 `{handler@0, flags@8, restorer@16, mask[2]@24}`，总 40 B；`do_sigaction`/`setup_rt_frame` 读 `ka->mask`、写回 `old.sa_mask` 均按新偏移。
- **gem5 SE**：`src/arch/dadao/se_workload.cc` 的 `GuestSigactionMask` 16→24、`GuestSigactionSize` 32→40，rt_sigaction 读写 `mask` 按新偏移；`src/arch/dadao/process.hh` 的 `SignalDisposition` 与注释同步。
- **测试**：① handler 期间屏蔽集正确（投递后屏蔽 `sa_mask` 内信号）；② `sigaction(sig, NULL, &old)` 的 `old.sa_mask` 读回正确；③ `restorer` 槽不被 `mask` 写坏（`SA_RESTORER` 标志 + `restorer` 指针保持）。

### D17 sin6_scope_id（qemu + gem5）

- **qemu**：`linux-user/syscall.c` `host_to_target_sockaddr()` 的 `sin6_scope_id` `tswap16`→`tswap32`。
- **gem5**：`src/arch/dadao/se_workload.cc` `sockaddrToGuest()/sockaddrToHost()` 对 `sin6_scope_id`（32 位）补端序转换。

### D18 getsockopt/setsockopt 非 timeval 选项（qemu + gem5）

- 非 `timeval` 选项（`SO_ERROR/SO_TYPE/SO_SNDBUF/SO_PEERCRED/linger` 等）host↔guest 转换：字节序 + 位宽（`int` 32 位、`struct linger` 等）与内核一致；qemu `do_getsockopt/do_setsockopt`、gem5 `getsockopt/setsockopt` dispatch 同改。

### D19 MINSIGSTKSZ（qemu/gem5 侧）

- qemu `linux-user/dadao/target_signal.h` 覆写 `TARGET_MINSIGSTKSZ=2376`（不沿用 generic 2048）。
- gem5 SE 侧最小栈常量（若存在 `MINSIGSTKSZ`/altstack 最小栈检查）改 2376。

### D20 qemu target_shminfo

- `linux-user/syscall.c` `struct target_shminfo` 补 4 个 `abi_ulong` 尾字段（对齐内核 `shminfo64` 的 `__unused1..4`），`host_to_target_shminfo` 相应处理尾字段（清零/保留），使结构大小与内核一致。

## 验收

1. 每项（D16–D20）有**可达 FAIL 注入**：注入「旧结构/旧偏移/tswap16/缺 __unused」⇒ 对应 qemu-user / qemu-system / gem5 SE 代表用例红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
2. 代表用例：qemu-user 与 qemu-system（D16/D18/D19 信号与套接字用例）、gem5 SE（D16/D17/D18 对应用例 + verdict 日志）。
3. 结构大小/偏移给出现场数字（`sizeof`/`offsetof` 输出），与内核/musl 真源对照。
4. 不改 `spec/` / 契约。

## 约束

- 独立 worktree（分支 `m20-infra-027`）；私有源树 `tools/infra/private_source.sh <c> <task-id>` + 私有 build；不写共享源树/安装根、不提交 git。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期具体路径。
- 号段 `ISS-m20-690`–`694`（D16–D20 各登记 1 条；与 `m20-infra-028` 共用 `ISS-m20-690`–`699` 段）。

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
