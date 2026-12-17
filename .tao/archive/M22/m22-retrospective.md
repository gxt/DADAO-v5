# M22 里程碑回顾

> **达成日**：2026-12-17 ｜ **范围**：M22「Gewu cfx 完善 + RTL/FPGA 验证 → Linux」 ｜ **任务**：48 册全部「已验证」，`closed_in: M22` issue 1 条（`ISS-m22-001`），open issue 0

## 1 目标与结果

M22 的定位（用户 2026-12-09 重定）：先把 Gewu 的 cfx 逐一完善，再在 RTL 与 FPGA 上分别验证各 cfx，最后启动 Linux；**保留 TSI，不做 TSI→UART**；DDR/MIG 独立阶段；Linux 到用户态 busybox shell 为终态。

- **Gewu cfx 与结构**：Vast cfx `0/2/3/4/5/15/32/61/62/63` 逐项完成寄存器/异常/中断/权限/复位面，Tiny cfx `3/63` 保持；Gewu 机器状态/PTW/Cache/File/Pmem/Time/外设按 Rocket 结构重整，PTE 缓存 2×8 路只叶子 PTE，无 Rocket L2TLB；Vast 去系统 LLC（pass-through `WithDadaoIncoherentCoherence`），L1 I/D 改 RocketChip 形 64 KiB/侧（128×8×64 B、`DescribedSRAM`、TrueLRU、命中 2 拍）。
- **RTL/FPGA 验证**：Vast cfx 代表集在 chipyard/QEMU/gem5 三平台逐项对拍；Vast FPGA 唯一 `WumingVastFPGAConfig` 与 DDR3/MIG 接入、板级 runner 注册表化；板上 cfx 逐项通过（含 power/hmon/smon/umon/ptw/cache/hart/pmem/time）。
- **Linux 启动（终态）**：Wuming Vast 走通 `power → hmon_k0 → smon_k0 → kernel → /init → busybox sh`：外部 initramfs 内核（`vmlinux` `61f85ccc…`，9,397,904 B）+ minifs cpio（`77b655f6…`，2,156,588 B / 425 applets），TSI 装载到 DDR，Vast FPGA semihosting 宿主通道（guest ABI 不变），固定命令 20/20、真实 tty 交互 rc=7；最终 Wuming bit `d05fb2a5…`（payload `3d51bd1a8419`）。
- **Wuqing Vast 接入与 Linux**：`WuqingVastConfig` 放开 `useVM`/`useCache`，接共享 `GewuPtw`、两个 64 KiB `GewuCache`、`GewuPmem/Time` 与 Gewu Vast cfx 面；唯一 `WuqingVastFPGAConfig` 50 MHz bit `de5bffeafe…`（payload `65597914ade8`，50 MHz 核组 WNS +1.693 / 0 failing；全设计/200 MHz MIG/AXI 组 WNS −0.182 / 11 failing 如实记录）；修复 Wuqing Vast semihosting trap 的 `rd8` 目的寄存器冒险（`WuqingId`/`WuqingExecute`/`WuqingCore`），板上 Linux 固定命令 20/20、guest exit 7、真实 tty 交互 rc=7。
- **显式交互入口**：`make fpga-linux-shell CORE=wuming|wuqing` 与 `tdd/unit/host/fpga_linux_shell.py --core ...`（主控机运行，ssh/scp staging 到 `fire`、持 `.dadao/board.lock`、Vivado Lab 烧录 + `dadao_tsi_host --semihost-vast --semihost-interactive` + 本地 tty 桥）；`--print-plan` 可查看全部命令/路径/md5/锁/tty；固定命令回归 `board_linux_run.py` 覆盖 425 applet minifs。

## 2 关键决策、缺陷与修复（代表性）

- **硬件/软件边界**：Gewu 拥有机器控制状态与 cfx 实现（寄存器、模式/异常控制、TLB/cache/LLC 内容与维护、cfx 外设）；核只保留程序可见状态与执行时序；数组物理实例化在 tile 内，Gewu 不驱 PC/冲刷。
- **Wuming 重整**：取指 0 项直接取指（Tiny 2 / Vast 3 拍/条）、`rd`/`rf` 2R1W、`cs.n/z/p` 两拍、`MemUnit` stall 到 `resp`；实测定频后 M22 采用 50 MHz（板上测试通过即接受）。
- **缺陷修复**：`m22-chipyard-022` 修 `smon_k0_vast.S` 的 `cfx_pmem` DMA sticky DONE/ERROR/等待竞态（旧 bit semihost 3/60 0xC5 → 新 60/60）；`m22-linux-002` Vast FPGA semihosting 宿主通道（hmon SRAM 内部邮箱 + TSI `--semihost-vast`，guest ABI 不变）；`m22-linux-003` 修 RTL `GewuFile` 在同拍 `intr.valid && intr.ack` 更新 `runMode`/`curCfx`（避免用户态定时器中断入口首取指 `PTWFAULT`/`NUPERM`）、内核 `cfx_cache` D/I 维护/clean 与 `hmon_k0` 开放 `cfx_cache` supv 权限；`m22-linux-003` 固定 `CONFIG_LOCALVERSION_AUTO=n` + 空 `LOCALVERSION` 使镜像可复现；`m22-linux-005` 修 Wuqing Vast semihost trap 未声明 `rd8` 多周期目的（`WuqingId` 声明非 single `RD[8]`、`WuqingExecute(useVM)` 在 EX/MEM/WB 同口径声明、`WuqingCore` 接线），紧跟 trap 的 `cmp rr8` 探针旧 bit `R10-FAIL`（host_rc 0xE3）→ 新 bit `R10-OK`。
- **显式入口**：`CORE=wuqing` 复用 004 的脚本/Make 目标/Board 锁/TSI/semihost 交互实现；Wuming bit 冒充 Wuqing 被拒 rc=2。

## 3 终局证据

- **Wuming Vast Linux**：`vmlinux` `61f85ccc…`（fresh 重建一致）、minifs `77b655f6…`（425 applets）、bit `d05fb2a5…`/payload `3d51bd1a8419`；板上固定命令 20/20 PASS（exit 7，`total_write_s=938.11`，wall 1785–1836 s），真实 tty 交互 rc=7；QEMU/gem5 同镜像 15/15；证据 `run.sh` 默认/`--inject` rc=0。
- **Wuqing Vast RTL/Linux**：三平台 100 case-mode 59 一致 PASS / 41 GAP / 0 FAIL、`tdd/inst` 50/50；`WuqingVastFPGAConfig` bit `de5bffeafe…`/payload `65597914ade8`；板上固定命令 20/20 PASS（exit 7，`total_write_s=936.96`），真实 tty rc=7，QEMU/gem5 同镜像 15/15；`run.sh` 默认 122/122、`--inject` 五路红→绿；`--core wuqing --print-plan` rc=0。
- **收尾门控**：48 册 `已验证`；`check-archive` rc=0；`check-issues` / `check-knowledge-refs` / `check-manifests-guard` / `check-milestones-fresh` / `check-patch-tree` / `check-source-state` rc=0；`check-temp-dirs` / `check-private-dirs` PASS；`L3 make check-l3-report` 未重跑（M20 期报告缺新增成员行，按 M21 先例如实记录）。

## 4 遗留与待裁

- **semihost 内部邮箱占 hmon SRAM `0x1800–0x1828`（P3，原 `ISS-m22-002`，转 M24 收尾）**：`bio`/spec 布局表把 `0x1800–0x1FFF` 列为保留全零，属实现层偏离、未入规范；M24 裁定接受并登记/更新契约与 spec（升号须用户认可）或迁址重建 BootROM/bit。
- **全设计/200 MHz MIG/AXI 组 WNS −0.182 / TNS −1.186 / 11 failing**（Wuqing 新 bit；50 MHz 核组 +1.693 且板上通过）：时序闭合债务，建议另立任务处理。
- **跨里程碑待裁事项**：wuming 回正轨「1 拍运算」范围（窄档 50 MHz 可行、中/宽约 20–21 MHz）；`cfx_uart` 寄存器表与 UART 契约；`cfx_time` 时间源（核 cycle vs 专用计数器）；Vast 地址图是否立 ADR；`tdd/arch/cfx-coverage` 快照语义是否刷新。均见 `.tao/knowledge/discussing.md`。

## 5 指针

- 归档目录：`.tao/archive/M22/`（`README.md` / `m22-retrospective.md` / `issues-closed.md` / 8 个模块子目录共 48 册）
- 关闭 issue 快照：`.tao/archive/M22/issues-closed.md`（1 条：`ISS-m22-001`）
- 活台账：`.tao/knowledge/milestones-m23.md`、`.tao/knowledge/milestones-m24.md`
- 遗留/待裁：`.tao/knowledge/discussing.md`
