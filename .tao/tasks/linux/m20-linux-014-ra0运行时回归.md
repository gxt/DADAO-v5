# m20-linux-014: ra0/MemRAS 运行时回归（专用 selftest 镜像）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-013`（内核 asm 已完成：rd2/rd3 退出、switch_to 汇编化、`ra0` 入口清零/出口恢复；本件只补运行时证据）
**可并行分片**：否（同一内核测试镜像/配置面）
**预估**：1–2 天
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（内核私有树 + qemu Vast）

## 背景

`m20-linux-013` 已把内核 `ra0` 处理做完：

- `head.S _start` 置 `ra0=0`；
- trap/async 入口在保存用户 `ra0` 到帧后 `rd2ra ra0, rd0, 1` 清内核 `RACNT/MRPTR`；
- 出口从帧恢复用户 `ra0`；
- `RASOF`/`RASUF` cause 已定义，supv 下进 `cfx_smon`，现有 `dadao_die` 打印 cause/ip。

但**没有运行时证据**证明：

1. 用户用 `rd2ra` 把 `MRPTR` 指到自己的缓冲区后，内核调用不会把 RAS 条目写进用户内存；
2. 内核深度 >63 时确实以 `RASOF` 进 `cfx_smon`，且诊断可定位。

`m20-linux-013` 按用户“代码先做、测试另立任务”的裁定把这两项移交本件。

## 用户待确认（先问再动）

新增 `CONFIG_DADAO_RA0_SELFTEST`（默认 `n`，仅测试镜像 `y`）会进入 `check-config-pins` 的全量 `CONFIG_DADAO_*` 扫描，需要同步 `tools/linux/config_pins.py` 与门控切片。**未经用户确认不得新增 CONFIG 符号**。若用户不同意，退化为“在现有 `CONFIG_DADAO_K4_SWITCH_SELFTEST` 镜像里加一个不改变既有断言的末端相位”，并在任务书写明。

## 目标

### A. 用户 MRPTR 不进内核

- 专用 selftest 镜像里，用户脚本在用户数据页填 pattern，执行 `rd2ra ra0, <rd 指向该页>, 1` 设 `MRPTR != 0`；
- 触发一次足够深的内核调用（若普通 syscall 深度不足 63，用本件 B 的 test-only 深递归入口）；
- 返回用户后断言：① syscall 结果正确；② 用户缓冲区 pattern **逐字节未变**；③ 入口保存用户 `ra0` 后，内核 live `ra0 == 0`（在 C 之前/最早 handler 记录一次）。

### B. 内核深度 >63 ⇒ RASOF

- 加 test-only 深递归（`CONFIG_DADAO_RA0_SELFTEST` 门控，不进生产路径），递归到 64；
- 断言：进入 `cfx_smon`（`prev_mode=2` 或等价）；诊断含 `RASOF`（1<<10）与 `cause_ip`；不静默、不写用户缓冲区；
- 若现有 `dadao_die` 输出足够，就解析该行；不足则加最小专门诊断（仍只在 selftest 配置下编译）。

## 验收

- 新 L2 目标（如 `check-linux-ra0`）基线 **rc=0**；
- 注入：去掉入口 `rd2ra ra0, rd0, 1` 的清零（或让入口保留用户 MRPTR）⇒ 目标 **红**；`cp`+md5 还原 ⇒ **绿**；
- `check-config-pins`、`check-linux-k0/k2/k5/k6` 不回归；新 CONFIG 默认 `n` 时生产镜像字节不变；
- 证据 `run.sh`；不改生产路径语义、不改 spec/契约/引擎/RTL。

## 约束

- 独立 worktree（分支 `m20-linux-014`）；不提交 git；私有 linux 源树 + `make_patch` 导出；还原 `cp`+md5；完成区 ≤30 行、无运行期路径。
- 新增 CONFIG 符号/`config_pins.py` 改动须用户先确认；号段 `ISS-m20-520`–`529`。
