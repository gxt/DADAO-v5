# m22-linux-005: Wuqing Vast FPGA 启动 Linux 到 busybox shell

**模块**：linux
**项目里程碑**：M22
**依赖**：`m22-chipyard-023`、`m22-chipyard-024`、`m22-testcases-010`、`m22-linux-003`、`m22-linux-004` 均已合入 master
**可并行分片**：否（Wuqing FPGA bit 板上/运行期单写者）
**预估**：8–16 h
**档位**：大改（板级 Linux bring-up + 证据，复核 ≤90 min）
**状态**：待开始
**派发条件**：无

## 背景

- Wuming Vast 已通过 `m22-linux-001/002/003/004` 打通「TSI→DDR 装载 + Linux BootROM + semihost 宿主通道 + minifs 外部 initramfs + busybox shell」；Wuqing Vast 在 023/024/010 后应复用同一套 Linux 镜像、minifs、BootROM、semihost ABI 和板级工具，只换 Wuqing core 配置。
- 重点风险是 Wuqing 在 Vast/Linux 下的实机行为：用户态定时器中断入口/`GewuFile` 异步边界、I/D cache + PTW/页表维护与 semihosting D-cache clean、TSI/DDR 大流装载、S/U 模式切换及 `cfx_cache` supv 权限；这些需要 Wuqing 新 bit 上板实测，不能只用 Wuming 结果替代。
- 当前 master 已交付 Wuqing Vast 50 MHz bit：md5 `a0d2203e7f7ed5f6fcdc307007f36eed` / payload `befe1d0d37d7` / 8,977,892 B（50 MHz 核组 WNS +1.925、全设计 +0.126、0 failing）；024 板上已过 Linux k0 marker、Vast semihost script（`semihost-vast\n!hello\nOK\n` rc=0）、`arch-power-001`、`arch-hmon-001`。`tdd/unit/host/board_linux_run.py` 的 `wuqing` profile 当前 `bit_md5=None`（交本任务填 pin）；`fpga_linux_shell.py --core wuqing` 当前缺默认 bit 报 rc=2，支持 `--bit/--expect-bit-md5` 显式传入。

## 目标

1. **复用 Linux 镜像/宿主链**：使用 003 的外部 initramfs 内核 + minifs（完整 busybox 425 applets，不 fork/裁剪）与 `bootrom.vast.linux.fpga.img`；通过 TSI 将 kernel/minifs/boot info 装入 DDR、放核，跑 `power → hmon_k0 → smon_k0 → Wuqing kernel` 到 `/init` → busybox shell；不新建第二镜像链/minifs 配置，默认只写装载（记录 wall time 在 6–25 min 口径内）。
2. **Wuqing FPGA Linux 启动**：基于 024 Wuqing Vast 50 MHz bit（或本任务为修 Wuqing 特定 RTL 缺陷重建的 bit，须记录 md5/payload/WNS/资源）；板上新 attempt（Board 锁）看到 `/init` 挂载、`busybox --install`、`dadao#`/shell；执行最小固定脚本（如 `echo ...; exit 7` 或与 003 相同）并收到 guest 退出码；交互式 shell 喂一行命令看到回显/输出。
2a. **显式可查看的 Wuqing Linux+交互式 shell 命令**：接通 `tdd/unit/host/fpga_linux_shell.py --core wuqing` 与 `make fpga-linux-shell CORE=wuqing`（复用 004 的脚本/Makefile 目标与 Board 锁/TSI/semihost 交互实现）；与 004 一致，入口在**主控机**运行，经 ssh/scp 驱动 `fire` 上的 Vivado Lab/`dadao_tsi_host`，主控机终端经 `ssh -tt` 进入 guest `/bin/sh`；`--print-plan` 打印 Wuqing bit md5/payload、image/initramfs、主控机侧命令/scp staging/fire 侧 program+host 命令/Board 锁/remote+tty；真实本地 tty 能进入 Wuqing guest `/bin/sh` 交互执行并退出返回码；README/Makefile help 同时列出 `CORE=wuming` 与 `CORE=wuqing` 两条显式命令及 `--print-plan`/`--help` 用法。
3. **跨平台参照**：同一 vmlinux+minifs 镜像在 QEMU/gem5 Vast 跑相同命令（既有 003 已证明同一 ABI；本任务确认 Wuqing 镜像未分叉、记录 QEMU/gem5 参照输出/rc）。
4. **失败语义/可达 FAIL**：坏/截断 initramfs、坏 boot info、旧/未绑定 Wuqing bit 等至少两路失败/注入（红→`cp`+md5 还原→绿）；板上失败保留日志/JSON。
5. **Wuqing 特定缺陷处置**：如板上暴露 Wuqing 异步中断/cache/PTW/semihost 组合缺陷，最小修复并回归；涉及共享 Gewu 语义/接口改动转 023 或停下请示，不改 ISA/ABI/sdd 语义；若需重建 bit 记录新 bit 绑定。
6. **基本命令/交互回归与显式入口**：至少固定脚本命令（echo/exit 码、至少覆盖 004 的最小命令集或调用 004 runner 的 Wuqing 参数）与交互式 shell 冒烟；验证 `fpga_linux_shell.py --core wuqing --print-plan` 与 `make fpga-linux-shell CORE=wuqing` 的可见输出，并完成一次真实本地 tty 交互会话（transcript/rc）；完整命令集若由 004 runner 覆盖则贴 rc/输出（可把 Wuqing 选择参数加入 runner 的最小改动）。
7. **证据/门控**：运行期证据目录内 `run.sh` 覆盖镜像/bit 绑定、板上 boot/脚本/交互/失败语义、门控、注入；9 门控+manifests rc=0；更新相关 README/doc/changelog 最小事实；完成区 ≤30 行、不写运行期路径；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. 镜像/bit：复用 003 vmlinux/minifs 的 md5/大小；Wuqing bit md5/payload/大小（本地=板端）、WNS/TNS/资源；若重建 bit 给原因/差异。
2. 板上：boot 日志 `/init → busybox sh`、shell 提示符、固定脚本输出/guest rc、交互 transcript、装载 wall time；所有记录 bit md5 绑定。
3. QEMU/gem5 同镜像参照输出/rc；坏 boot info/截断 initramfs 失败语义；至少一路注入红→还原绿。
4. 基本命令/交互回归（004 runner 或本任务最小集）rc/输出；`make fpga-linux-shell CORE=wuqing`/`--print-plan`/真实 tty 交互证据；门控+manifests rc=0；完成区≤30 行、无运行期路径、不提交 git；变更集对账与遗留。

## 约束

- 独立 worktree；chipyard 若需改补丁用 `tools/infra/private_source.sh chipyard m22-linux-005` + `make_patch`；不提交 git。
- 不改 `sdd/spec`/`sdd/contracts` 语义与版本；不改 guest ABI/minifs busybox 全量口径；不新增第二 FPGA config（唯一 WuqingVastFPGAConfig 由 024 提供；若需临时 boot payload 仅用于诊断，不作为第二 config）。
- 板级按 `Process-07`：JTAG 烧录可远程自动，上下电/拔插/复位须用户确认；Board 锁；server208/fire 与其他任务串行；临时目录 `/tmp/opencode/m22-linux-005/`。
- 新文件落点沿现有 `tdd/unit/host/`、`kernel/tools/linux/`、`Makefile` 的 `fpga-linux-shell` 目标或 004 runner；完成区不写运行期路径。

## 待裁定

- 若 Wuqing Linux 启动必须改共享 BootROM/semihost ABI 或 add 新平台差异，先停下说明，不私自改契约；板上若需降频/改容量按既有口径请示。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
