# m20-gem5-030: gem5 SE 补 `setreuid/setregid/setfsuid/setfsgid`（023 复核遗留）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-gem5-029`
**可并行分片**：否
**预估**：1–2 h
**档位**：中改
**状态**：待开始
**执行环境**：本地

## 背景

`m20-gem5-029` 补了 `setuid/setgid/setresuid/setresgid/setgroups`，busybox 已可运行。但 reviewer 指出 `setreuid/setregid/setfsuid/setfsgid`（143/145/148/150）以及 `getresuid/getresgid`（148/150? 见 asm-generic 表）仍在 argmask 无 dispatch，触发即 `fatal`。风险为真：musl 提供这些 wrapper，且 `faccessat(AT_EACCESS)` 在 ruid≠euid 时会发 `setregid/setreuid`；`check-syscall-abi` 检查 3 是单向（dispatch ⊆ 行），抓不到此缺口。

另：`getgroups(size, ptr)` 时 qemu 按 `gidsetsize*4` 锁整个缓冲、gem5 只写 `n*4`，极端边界（大 size + 指针靠近映射边界）qemu 会 EFAULT 而 gem5 成功——本任务一并处理。

## 范围

1. 按 asm-generic 表核对 143/145/148/150/151/152 等实际号，补齐 dispatch 与语义（继续以 qemu 实测为 oracle）；
2. `getgroups` 改为按 qemu 的 `gidsetsize*4` 锁/校验整个缓冲（与 029 的 24 行探针口径一致）；
3. 探针覆盖：`setreuid(-1,-1)`、`setreuid(ruid,ruid)`、越权、`setfsuid` 返回值语义（返回**旧** fsuid 而非 errno）、坏指针 EFAULT；
4. 回归 busybox + `functional/{popen,spawn,fcntl}`。

## 验收

- 三方差分一致；busybox 仍绿；`check-syscall-abi` 通过；
- 注入（改回 fatal）复现；证据 `run.sh` 正例 PASS + 注入 FAIL + `cp`+md5 还原回绿。

## 约束

Process-01 私有树；不改 spec/契约/版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。
