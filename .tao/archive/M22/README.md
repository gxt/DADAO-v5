# M22 归档（Archive）

> **归档日期**：2026-12-17 ｜ **范围**：M22 里程碑（**2026-12-17 达成**）的全部任务书与相关记录
> **达成日口径**：该里程碑最后一个任务完成日 = 2026-12-17（`m22-linux-005`，17:09）
> **归档判据**：任务书字段 `**项目里程碑**：M22` 且状态 ∈ {`已验证`,`里程碑`}（**48** 册 = chipyard 24 / fpga 2 / gem5 4 / infra 1 / integ 1 / linux 5 / spec 1 / testcases 10）；任务流水冻结 **48** 条；`MEMORY.md` 纯 M22 行 0 行（混合行摘录入 §4）；`issues-*.yaml` 中 `closed_in: M22` 共 **1** 条。
> **自归档说明**：本归档由主会话直接执行，未立归档任务；因此流水表不含 `integ` 归档册。
> **说明**：本目录是**历史归档**，不再活跃；权威摘要见 `m22-retrospective.md`，后续路线见 `.tao/knowledge/milestones-m23.md`、`.tao/knowledge/milestones-m24.md`。

## 1 任务清单（48 个，按模块）

| 模块 | 数量 |
| --- | --- |
| chipyard | 24 |
| fpga | 2 |
| gem5 | 4 |
| infra | 1 |
| integ | 1 |
| linux | 5 |
| spec | 1 |
| testcases | 10 |

> 任务书位于同目录下模块子目录（`git mv` 保留 `R` rename 历史）。

## 2 任务流水（冻结）

> **冻结日期**：2026-12-17。48 条「已验证」行按活台账 `.tao/knowledge/milestones-m22.md`「已验证」表**原值**搬入（倒序同活册）。

| 编号 | 状态 | 完成时间 | 开始时间 | 实际运行时间 | 一句改动 |
| --- | --- | --- | --- | --- | --- |
| m22-linux-005 | 已验证 | 2026-12-17 17:09 | 2026-12-16 22:12 | 18 h 57 min | Wuqing Vast FPGA 启动 Linux 到 busybox shell（20/20/exit7、真 tty rc7）+ CORE=wuqing 显式入口；修 SEMI rd8 冒险新 bit de5bffea |
| m22-testcases-010 | 已验证 | 2026-12-17 08:37 | 2026-12-17 07:50 | 47 min | Wuqing Vast RTL 三平台验证 59 PASS/41 GAP/0 FAIL + inst 50/50；power 三模式承载，注入/门控绿 |
| m22-chipyard-024 | 已验证 | 2026-12-17 07:50 | 2026-12-17 04:33 | 3 h 17 min | Wuqing Vast 唯一 FPGA config + 50MHz bit（WNS 核组+1.925/全+0.126）+ 板上 marker/semihost/arch 冒烟 PASS |
| m22-chipyard-023 | 已验证 | 2026-12-17 04:25 | 2026-12-17 02:11 | 2 h 14 min | Wuqing Vast 核心接入：VM/TLB/PTW + 64KiB L1/Gewu Vast 面；elab/structure/smoke/Tiny 7/7 PASS |
| m22-linux-004 | 已验证 | 2026-12-17 01:40 | 2026-12-16 19:22 | 6 h 18 min | FPGA Linux 基本命令板级回归 + 显式交互 shell 入口（wuming 20/20、真 tty rc=7、--print-plan/Make 目标；wuqing 待 005 接通） |
| m22-linux-003 | 已验证 | 2026-12-16 23:42 | 2026-12-16 13:00 | 10 h 42 min | minifs 外部 initramfs + 50MHz Linux bit（RTL 异步入口修复/cfx_cache 权限）：板上 shell/交互/坏镜像全 PASS |
| m22-chipyard-022 | 已验证 | 2026-12-16 12:45 | 2026-12-16 08:22 | 4 h 23 min | smon_k0 DMA 竞态修复：旧 3/60 0xC5→新 60/60；新 bit 核组 +0.535，板 semihost/marker/cfx5/registry 全 PASS |
| m22-linux-002 | 已验证 | 2026-12-16 08:18 | 2026-12-16 00:47 | 7 h 31 min | Vast FPGA semihosting 宿主通道：guest ABI 不变，hmon 邮箱+TSI；QEMU/gem5/FPGA 输出一致，新 bit 全绿 |
| m22-chipyard-021 | 已验证 | 2026-12-16 03:33 | 2026-12-15 21:07 | 6 h 26 min | Vast 去系统 LLC + L1 按 RocketChip 结构 64 KiB（命中 2 拍）；新 bit 核组 +0.528，板 Linux/cfx 全 PASS |
| m22-linux-001 | 已验证 | 2026-12-15 20:55 | 2026-12-15 09:47 | 11 h 8 min | FPGA Linux TSI→DDR 装载与 k0 启动链：host DDR 窗口/boot info/独立 BootROM，板上 marker/8 MiB PASS |
| m22-chipyard-020 | 已验证 | 2026-12-15 10:15 | 2026-12-15 07:50 | 2 h 25 min | 最终 50 MHz bit：全设计 WNS +0.134、核组 +0.694；板上 cfx5 + registry 14/14 PASS |
| m22-testcases-009 | 已验证 | 2026-12-15 08:10 | 2026-12-14 20:24 | 11 h 46 min | cfx0 umon：arch-umon-011/012/013；板上 umon+ddr PASS（019 bit 50M）；cfx02_regs 入脚本 |
| m22-testcases-008 | 已验证 | 2026-12-15 08:05 | 2026-12-14 21:40 | 10 h 25 min | cfx2 smon：arch-smon-001/002 两平台；板上 11/11 PASS（含 ddr）；019 bit 50M |
| m22-chipyard-019 | 已验证 | 2026-12-15 07:50 | 2026-12-15 03:27 | 4 h 23 min | Gewu 重整后：50M 核组 WNS +0.249/0 failing（原 −1.9 路径已断）；板上 cfx5/9 例 PASS |
| m22-testcases-007 | 已验证 | 2026-12-15 07:40 | 2026-12-14 08:06 | 23 h 34 min | cfx32 pmem：dma_src/dst 64 位；RTL 4 case 两平台、板上 pmem+ddr 50M PASS（板过即接受） |
| m22-chipyard-018 | 已验证 | 2026-12-15 03:26 | 2026-12-15 02:11 | 1 h 15 min | GewuFile/Pmem/Time/外设边界 + 核接入寄存（断 ip→trapNum）；50M 核组 WNS +5.028（synth） |
| m22-chipyard-017 | 已验证 | 2026-12-15 01:15 | 2026-12-15 00:15 | 1 h | GewuCache 重整：s1/s2 + 引擎独立队列；命中 4 拍；50M 核组 WNS +5.225（synth） |
| m22-chipyard-016 | 已验证 | 2026-12-15 00:15 | 2026-12-14 22:41 | 1 h 34 min | GewuPtw 重整：walkCtx/请求响应寄存、PTE 命中寄存级、A-D 独立请求；arch-ptw 22/22 |
| m22-chipyard-015 | 已验证 | 2026-12-14 22:40 | 2026-12-14 22:09 | 31 min | Gewu 结构重整规格（Rocket 对齐）：17 模块对照 + P1 六断点/P2 三断点 + 016–019 拆分 |
| m22-chipyard-012 | 已验证 | 2026-12-14 04:58 | 2026-12-14 03:04 | 1 h 54 min | 评测定频：Tiny 简单 5 拍/Vast hmon 8；50M WNS +1.515、Fmax 54.1；建议 40M |
| m22-gem5-004 | 已验证 | 2026-12-14 02:56 | 2026-12-13 23:56 | 3 h | Minor 时序口径：访存表值清零、C++ 表按 011 YAML 重生成；比值 1.13–1.17 |
| m22-chipyard-011 | 已验证 | 2026-12-14 02:30 | 2026-12-13 22:17 | 4 h 13 min | 去 M21 切段：执行/写回 1 拍；整条 Tiny 5/Vast 6（取指 3/4+气泡），2/3 待裁 |
| m22-gem5-003 | 已验证 | 2026-12-13 23:50 | 2026-12-13 21:33 | 2 h 17 min | Vast FS Minor 对拍：arch 27/28（1 KNOWN-DIFF D3）、inst 50/50；修在途 store/PTW/cfx 维护 |
| m22-chipyard-010 | 已验证 | 2026-12-13 21:35 | 2026-12-13 18:39 | 2 h 56 min | wuming 重整 A：去 8-beat、2R1W、MemUnit MCP；实测 6/8 拍，去切段归 011 |
| m22-gem5-002 | 已验证 | 2026-12-13 21:25 | 2026-12-13 21:00 | 25 min | Vast FS Minor 类/配置：DadaoNodeMinorCPU+NodeMMU；冒烟 rc=42 与 Atomic 一致 |
| m22-chipyard-009 | 已验证 | 2026-12-13 18:05 | 2026-12-13 16:31 | 1 h 34 min | Gewu 外设：pmem/time 迁入 gewu、中断一根线；RTL 全绿，板级/综合 KNOWN-GAP |
| m22-chipyard-008 | 已验证 | 2026-12-13 09:45 | 2026-12-13 02:27 | 7 h 18 min | GewuCache 拆分：阵列/refill/写回/维护进 gewu，固定 3 拍；RTL 全绿、板级/综合 KNOWN-GAP |
| m22-chipyard-007 | 已验证 | 2026-12-13 01:50 | 2026-12-12 22:13 | 3 h 37 min | GewuPtw：TLB/walker/维护/A-D 进 gewu，Vast PTE 缓存 2×8 只叶子；arch-ptw 22/22 |
| m22-gem5-001 | 已验证 | 2026-12-12 23:50 | 2026-12-12 22:41 | 1 h 9 min | DadaoNodeTlb 改树形 PLRU（8 路/4 超页、无效优先）；淘汰页探针 4/2，cfx4 22/22 签到一致 |
| m22-chipyard-014 | 已验证 | 2026-12-12 22:35 | 2026-12-12 22:13 | 22 min | 规格按裁定更新：取指 0 项、cs 两情形、rd/rf 2R1W、stall；PTE 缓存按机型 |
| m22-chipyard-006 | 已验证 | 2026-12-12 21:35 | 2026-12-12 21:14 | 21 min | Gewu 机器状态 + wuming 重整规格：取指 0/1/2/8-beat 拍数、rd 3R2W、MemUnit MCP、搬运清单、ADR 草案 |
| m22-chipyard-013 | 已验证 | 2026-12-12 20:58 | 2026-12-12 20:17 | 41 min | chipyard 配置拆分：Wuming 配置类独立成 WumingConfigs.scala，Tiny/Vast 生成物 md5 逐项一致 |
| m22-chipyard-005 | 已验证 | 2026-12-12 20:14 | 2026-12-12 19:32 | 42 min | 写口 CE 扇出 probe：不热（regfile 端点 0 条，最小余量 +7.3 ns），不改 RTL；结果交 006/010 |
| m22-chipyard-004 | 已验证 | 2026-12-12 19:35 | 2026-12-12 08:40 | 10 h 55 min | VIPT 请求与 TLB 并行（−2 拍）+ PTW 仲裁修复（cfx4 22/22）；50M WNS +0.150、板上 cfx5/ptw PASS |
| m22-chipyard-003 | 已验证 | 2026-12-11 23:28 | 2026-12-11 16:24 | 7 h 4 min | cfx5 前置：L1 16 KiB/VPO、LLC 256 KiB、单写口 lineStore；50M WNS +0.120、板上 cache_exist=0x3 |
| m22-testcases-006 | 已验证 | 2026-12-11 16:21 | 2026-12-11 14:31 | 1 h 50 min | cfx4 ptw：RTL 22 case 两平台、板上 32 槽签名 256B 逐字节 + DMA 播种页表 + TLB/A-D/PTWFAULT |
| m22-fpga-002 | 已验证 | 2026-12-11 14:07 | 2026-12-10 22:43 | 15 h 24 min | Vast DDR3/MIG：50M WNS +0.177、LUT 166k/BRAM 257；板上 PA 读写 0 差异 + pmem DMA 双向 + 越界拒绝 |
| m22-chipyard-002 | 已验证 | 2026-12-10 22:33 | 2026-12-10 20:58 | 1 h 35 min | Vast ExtMem+SimDRAM：MEM_AXI4/TLToAXI4、+loadmem_be 大端装载、PA 越界拒绝；Tiny 不变 |
| m22-infra-001 | 已验证 | 2026-12-10 20:42 | 2026-12-10 20:06 | 36 min | fesvr 独立补丁树：自建 libfesvr 大端（dual-endian + EM_DADAO），真实二进制绑自建库；Tiny 不变 |
| m22-testcases-005 | 已验证 | 2026-12-10 18:40 | 2026-12-10 16:44 | 1 h 56 min | cfx15 hart：RTL 4 case 两平台逐字节、板上 2/2（异步进入/escape/lr-sc）；DIV-17 白名单 |
| m22-testcases-004 | 已验证 | 2026-12-10 16:42 | 2026-12-10 14:45 | 1 h 57 min | cfx62 time：RTL 三模式逐字节、板上 3/3 关系判据、34→62 订正 33 处；原始读数落盘 |
| m22-testcases-003 | 已验证 | 2026-12-10 14:42 | 2026-12-10 11:59 | 2 h 43 min | cfx3 hmon：RTL 27/12 槽两平台逐字节、板上 4/4 + HALTED 3/3（marker）；board_cfx_run 注册表化 |
| m22-testcases-002 | 已验证 | 2026-12-10 11:49 | 2026-12-10 09:30 | 2 h 19 min | cfx63 power：RTL 2/2 逐字节、板上 5/5（power_ctrl/HALTED/重烧恢复）；board_cfx_run 通用入口 |
| m22-fpga-001 | 已验证 | 2026-12-10 09:25 | 2026-12-09 08:07 | 1 天 1 h 18 min | Vast FPGA 平台铺路：withDcache=false 出 50 MHz bit（WNS +1.427）+ 板上冒烟 PASS；平台先上板 |
| m22-testcases-001 | 已验证 | 2026-12-09 17:02 | 2026-12-09 15:18 | 1 h 44 min | BootROM 无表生成链：objcopy flat + 8 字节对齐 + defsym 段常量；power/hmon/smon 与三平台回归 |
| m22-spec-001 | 已验证 | 2026-12-09 15:01 | 2026-12-09 14:51 | 10 min | BootROM 去 image index table：Tiny/Vast flat 段、8 字节对齐、偏移/大小构建期写入代码（spec+ADR） |
| m22-integ-001 | 已验证 | 2026-12-09 07:41 | 2026-12-09 07:26 | 15 min | Gewu cfx 六列盘点：72 行 57/13/2；Vast 板级 10 项全缺、cfx61 无 RTL 载体；缺口 G1–G9 |
| m22-chipyard-001 | 已验证 | 2026-12-08 03:04 | 2026-12-07 22:36 | 4 h 28 min | 回正轨测量：整数+乘 1 拍 50M +1.917 可行；FP 1 拍 50/25M 不可收敛（约 20–21 MHz），供范围裁定 |

## 3 终局证据

| 套件 | 结果 |
| --- | --- |
| Wuming Vast Linux 到 shell（`m22-linux-003`/`004`） | `vmlinux` md5 `61f85ccce2401f5cf2813445a8f0b226`（9,397,904 B）、minifs `77b655f6ebd3ed20710efa93173ff97e`（2,156,588 B / 425 applets）、bit md5 `d05fb2a58b29e40ed00bbd4e6115c6ef`；板上固定命令 **20/20 PASS**（guest exit 7，`total_write_s=938.11`），真实 tty 交互 rc=7；坏 initramfs/坏 boot info 失败语义 PASS |
| Wuqing Vast Linux 到 shell（`m22-chipyard-023`/`024`、`m22-testcases-010`、`m22-linux-005`） | Vast RTL 三平台 100 case-mode：59 一致 PASS / 41 GAP / 0 FAIL，`inst` 代表 50/50；唯一 `WuqingVastFPGAConfig` 50 MHz bit md5 `de5bffeafec4608bb76693b4bf80e262`（payload `65597914ade8`，50 MHz 核组 WNS +1.693 / TNS 0 / 0 failing；全设计/200 MHz MIG/AXI 组 WNS −0.182 / 11 failing 如实记录）；板上固定命令 20/20 PASS（guest exit 7，`total_write_s=936.96`），真实 tty 交互 rc=7；`CORE=wuming`/`CORE=wuqing` 显式入口与 `--print-plan` 可用 |
| 板上 cfx/DDR/启动链（`m22-testcases-001`–`009`、`m22-fpga-001`/`002`、`m22-linux-001`/`002`） | Vast cfx 0/2/3/4/5/15/32/61/62/63 逐项 RTL/板级验证与 QEMU/gem5 对照；DDR3/MIG PA 读写/DMA 与 Linux TSI→DDR 装载、k0 启动链、Vast FPGA semihosting（guest ABI 不变）均 PASS；`m22-chipyard-022` 修 smon DMA 竞态 |
| 收尾门控 | 48 册 `已验证`；`issues-m22` 1 条 `closed_in: M22`（`ISS-m22-001`）；`make check-archive` rc=0；`check-issues` / `check-knowledge-refs` / `check-manifests-guard` / `check-milestones-fresh` rc=0；discussing 已清 M22 历史项，未裁项转入 `## 跨里程碑待裁事项` / `M24`；`check-temp-dirs`/`check-private-dirs` PASS |
| L3 `make check-l3-report` | **未重跑**；最近报告仍为 M20 期 `2026-12-10T202319Z`，缺新增成员 `inst:gem5-fs-minor`/`arch:gem5-fs-minor`/`linux:k6-interactive`，按 M21 先例在归档 README 如实记录 |

## 4 MEMORY 摘录（M22 时期）

| 项目 | 状态 |
| --- | --- |
| M22 定位 | Gewu cfx 完善 + RTL/FPGA 验证 → Linux（2026-12-09 重定；保留 TSI，不做 TSI→UART；DDR 独立阶段；Linux 到用户态 shell 为终态） |
| M22 收口 | 48 任务全部「已验证」；`issues-m22.yaml` 1 条 closed（`closed_in: M22`），open 0；`ISS-m22-002`（semihost 邮箱占 hmon SRAM 保留区）转 M24 收尾记录于 `discussing.md` |
| 交付里程碑 | Vast 去系统 LLC + 64 KiB L1；DDR/MIG 与 TSI→DDR Linux 装载；Vast semihosting 宿主通道；Wuming/Wuqing Vast FPGA 启动 Linux 到 busybox shell 425 applets；唯一 `WumingVastFPGAConfig`/`WuqingVastFPGAConfig` 与 `bootrom.vast.linux.fpga.img` |
| 显式入口 | `make fpga-linux-shell CORE=wuming|wuqing` / `tdd/unit/host/fpga_linux_shell.py --core ... [--print-plan]`（主控机运行，ssh/scp 驱动 `fire`，真实 tty 交互）；固定命令回归 runner `board_linux_run.py` |
| 遗留/待裁 | 全设计/200 MHz MIG/AXI 组 WNS −0.182 / 11 failing 时序闭合；semihost 邮箱保留区偏离交 M24；wuming 回正轨 1 拍范围、`cfx_uart` 寄存器表/UART 契约、`cfx_time` 时间源、Vast 地址图 ADR 转入跨里程碑待裁事项；`cfx_blk` SD 物理通道等属待立册方向 |

## 5 指针

- 里程碑定义/达成：`.tao/knowledge/milestones-m22.md`（已随归档删除；历史见本目录）
- 里程碑回顾：本目录 `m22-retrospective.md`
- 关闭 issue 快照：本目录 `issues-closed.md`（1 条；`tools/infra/archive_issues.py --milestone M22 --verify` 可离线自检）
- 遗留台账：`.tao/knowledge/discussing.md`（当前无活 `issues-*.yaml` 分册；M24 未决项见 discussing）
- 归档规范与门控：`sdd/process/Process-04-里程碑归档规范.md`、`tools/infra/check_archive.py`
