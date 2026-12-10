# m20-gem5-029: gem5 SE 补 `setuid/setgid` 族（ISS-m20-803）

**模块**：gem5
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：1–2 h
**档位**：中改
**状态**：待开始
**执行环境**：本地

## 背景

`ISS-m20-803`：gem5 SE 未实现 DADAO 的 `setgid`(144)/`setuid`(146) 一族，静态 musl busybox（`CONFIG_FEATURE_SUID=y`）启动即 `gem5 fatal`，`sh`/`echo` 都不可用；`m20-testcases-069` 因此退化为自编最小静态 `sh`/`echo`。

DADAO 号（asm-generic，`qemu linux-user/dadao/syscall.tbl`）：`setgid` 144、`setuid` 146、`setresuid` 147、`setresgid` 149、`setgroups` 159、`getuid` 174、`getgid` 176（`geteuid`/`getegid` 同批核）。

## 范围

1. 在 `se_workload.cc` 实现 `setuid/setgid/setresuid/setresgid/setgroups`（以及必需的 `getuid/getgid/geteuid/getegid/getgroups`，若缺）；
2. 语义与 qemu-user 对齐：**用探针实测 qemu 的行为**再实现——至少覆盖
   - `setuid(getuid())` / `setgid(getgid())` ⇒ 0（busybox 降权路径）；
   - 设置为非当前值：qemu 的实际返回（EPERM？0？）——按实测对齐，不得臆造；
   - `setgroups(0, NULL)` 与越权参数；
3. 探针：qemu-user / gem5 SE / 宿主 oracle 三侧逐行一致（含 errno）；
4. 验收含 **busybox 真实运行**：`make build-busybox` 产物在 gem5 SE 下 `busybox sh -c 'echo hi'`、`busybox echo hi` 与 qemu 输出一致；若 busybox 仍因别的 syscall 失败，逐条列出（不在此任务强行补全）。

## 验收

- 探针三侧一致；`busybox sh/echo` gem5 与 qemu 输出一致且 rc=0；
- 3 个 libc 用例（`functional/popen|spawn|fcntl`）不回归；
- 证据 `run.sh` 正例 PASS + 注入（把新 syscall 改回 fatal ⇒ 探针红）FAIL + `cp`+md5 还原回绿；
- `check-patch-tree --source-state gem5`、`check-component-changelog`、`check-syscall-abi` PASS。

## 约束

组件补丁按 Process-01（私有树）；不改 `spec/`、契约、版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。
