# 项目里程碑

> **项目里程碑 = M22**（M22 台账的唯一断言；`check-milestones-fresh` 按本断言把任务号路由到本页）

> **本页只维护 M22 任务台账**：历史任务见 `.tao/archive/`；当前讨论/规划见 `.tao/knowledge/discussing.md`。

> **M22 定位（用户 2026-12-09 重定，**取代** 2026-12-07 的「FPGA-Vast + wuming 回正轨」边界）**：**先把 Gewu 的 cfx 逐一完善，再在 RTL 与 FPGA 上分别验证各 cfx，最后启动 Linux**。
> **顺序（用户 2026-12-09 裁定）**：
> ① **阶段 0 盘点**：每个 cfx × {spec、RTL/Gewu、QEMU、gem5、`tdd/arch` 载体、板级} 六列对账，产出缺口清单与验证矩阵（只读）。
> ② **阶段 1 Gewu cfx 完善**：逐 cfx 补寄存器面、异常/子原因、中断面、复位与权限语义；每件配 `tdd/arch` 用例与门控。
> ③ **阶段 2 RTL 验证**：每个 cfx 在 chipyard 仿真跑通（补齐目前 fail-closed 的 RTL 承载）。
> ④ **阶段 3 FPGA 验证**：新增 Vast FPGA 配置**带 TSI**（保留 TSI），复用 M19 裸机 runner，每个 cfx 上板、签名回传；Tiny 的 hmon/power 继续保留。
> ⑤ **阶段 4 DDR/MIG（独立阶段）**：PA RAM 后端接入；验收点是 `cfx_ptw`/`cfx_cache`/`cfx_pmem` 过 DDR 的访问与 DMA 正确。
> ⑥ **阶段 5 Linux 启动（终态）**：在「cfx 全过 + DDR 通」之上启动 Linux。
> **已作废的旧边界**：SD 引导 + 物理 UART、不保留 TSI、rootfs 后置等 2026-12-07 裁定**作废**；**现阶段不从 TSI 改为 UART**（用户 2026-12-09）。
> **暂挂**：wuming 回正轨（1 拍运算、`ld/st`/cfx 就绪握手）——`m22-chipyard-001` 的测量结论保留，范围仍待裁。
> **范围**：Vast 的 cfx 0/2/3/4/5/15/32/61/62/63 + Tiny 的 cfx3/cfx63。
> **前置**：M19 Tiny 板级流程与 runner（已归档）；M20 Vast 地址图与 10 SRAM；M21 时序结论。

本页分三张**任务表**，**表位置 = 任务状态**（不另设状态列）：

| 表 | 收录 | 列 |
| --- | --- | --- |
| 待开始（未开工） | 尚未派单的 `待开始` | `编号` / `预估时间` / `一句改动` |
| 进行中（已派单） | 已派单未合并：`待开始`（实现中）、`待验收`、`待返工` | `编号` / `派单时间` / `预估时间` / `一句改动` |
| 已验证 | `已验证` | `编号` / `完成时间` / `一句改动` |

## 待开始（未开工）

| 编号 | 预估时间 | 一句改动 |
| --- | --- | --- |

## 进行中（已派单：待开始 / 待验收 / 待返工）

| 编号 | 派单时间 | 预估时间 | 一句改动 |
| --- | --- | --- | --- |

## 已验证

| 编号 | 完成时间 | 一句改动 |
| --- | --- | --- |
| m22-linux-005 | 2026-12-17 17:09 | Wuqing Vast FPGA 启动 Linux 到 busybox shell（20/20/exit7、真 tty rc7）+ CORE=wuqing 显式入口；修 SEMI rd8 冒险新 bit de5bffea |
| m22-testcases-010 | 2026-12-17 08:37 | Wuqing Vast RTL 三平台验证 59 PASS/41 GAP/0 FAIL + inst 50/50；power 三模式承载，注入/门控绿 |
| m22-chipyard-024 | 2026-12-17 07:50 | Wuqing Vast 唯一 FPGA config + 50MHz bit（WNS 核组+1.925/全+0.126）+ 板上 marker/semihost/arch 冒烟 PASS |
| m22-chipyard-023 | 2026-12-17 04:25 | Wuqing Vast 核心接入：VM/TLB/PTW + 64KiB L1/Gewu Vast 面；elab/structure/smoke/Tiny 7/7 PASS |
| m22-linux-004 | 2026-12-17 01:40 | FPGA Linux 基本命令板级回归 + 显式交互 shell 入口（wuming 20/20、真 tty rc=7、--print-plan/Make 目标；wuqing 待 005 接通） |
| m22-linux-003 | 2026-12-16 23:42 | minifs 外部 initramfs + 50MHz Linux bit（RTL 异步入口修复/cfx_cache 权限）：板上 shell/交互/坏镜像全 PASS |
| m22-chipyard-022 | 2026-12-16 12:45 | smon_k0 DMA 竞态修复：旧 3/60 0xC5→新 60/60；新 bit 核组 +0.535，板 semihost/marker/cfx5/registry 全 PASS |
| m22-linux-002 | 2026-12-16 08:18 | Vast FPGA semihosting 宿主通道：guest ABI 不变，hmon 邮箱+TSI；QEMU/gem5/FPGA 输出一致，新 bit 全绿 |
| m22-chipyard-021 | 2026-12-16 03:33 | Vast 去系统 LLC + L1 按 RocketChip 结构 64 KiB（命中 2 拍）；新 bit 核组 +0.528，板 Linux/cfx 全 PASS |
| m22-linux-001 | 2026-12-15 20:55 | FPGA Linux TSI→DDR 装载与 k0 启动链：host DDR 窗口/boot info/独立 BootROM，板上 marker/8 MiB PASS |
| m22-chipyard-020 | 2026-12-15 10:15 | 最终 50 MHz bit：全设计 WNS +0.134、核组 +0.694；板上 cfx5 + registry 14/14 PASS |
| m22-testcases-009 | 2026-12-15 08:10 | cfx0 umon：arch-umon-011/012/013；板上 umon+ddr PASS（019 bit 50M）；cfx02_regs 入脚本 |
| m22-testcases-008 | 2026-12-15 08:05 | cfx2 smon：arch-smon-001/002 两平台；板上 11/11 PASS（含 ddr）；019 bit 50M |
| m22-chipyard-019 | 2026-12-15 07:50 | Gewu 重整后：50M 核组 WNS +0.249/0 failing（原 −1.9 路径已断）；板上 cfx5/9 例 PASS |
| m22-testcases-007 | 2026-12-15 07:40 | cfx32 pmem：dma_src/dst 64 位；RTL 4 case 两平台、板上 pmem+ddr 50M PASS（板过即接受） |
| m22-chipyard-018 | 2026-12-15 03:26 | GewuFile/Pmem/Time/外设边界 + 核接入寄存（断 ip→trapNum）；50M 核组 WNS +5.028（synth） |
| m22-chipyard-017 | 2026-12-15 01:15 | GewuCache 重整：s1/s2 + 引擎独立队列；命中 4 拍；50M 核组 WNS +5.225（synth） |
| m22-chipyard-016 | 2026-12-15 00:15 | GewuPtw 重整：walkCtx/请求响应寄存、PTE 命中寄存级、A-D 独立请求；arch-ptw 22/22 |
| m22-chipyard-015 | 2026-12-14 22:40 | Gewu 结构重整规格（Rocket 对齐）：17 模块对照 + P1 六断点/P2 三断点 + 016–019 拆分 |
| m22-chipyard-012 | 2026-12-14 04:58 | 评测定频：Tiny 简单 5 拍/Vast hmon 8；50M WNS +1.515、Fmax 54.1；建议 40M |
| m22-gem5-004 | 2026-12-14 02:56 | Minor 时序口径：访存表值清零、C++ 表按 011 YAML 重生成；比值 1.13–1.17 |
| m22-chipyard-011 | 2026-12-14 02:30 | 去 M21 切段：执行/写回 1 拍；整条 Tiny 5/Vast 6（取指 3/4+气泡），2/3 待裁 |
| m22-gem5-003 | 2026-12-13 23:50 | Vast FS Minor 对拍：arch 27/28（1 KNOWN-DIFF D3）、inst 50/50；修在途 store/PTW/cfx 维护 |
| m22-chipyard-010 | 2026-12-13 21:35 | wuming 重整 A：去 8-beat、2R1W、MemUnit MCP；实测 6/8 拍，去切段归 011 |
| m22-gem5-002 | 2026-12-13 21:25 | Vast FS Minor 类/配置：DadaoNodeMinorCPU+NodeMMU；冒烟 rc=42 与 Atomic 一致 |
| m22-chipyard-009 | 2026-12-13 18:05 | Gewu 外设：pmem/time 迁入 gewu、中断一根线；RTL 全绿，板级/综合 KNOWN-GAP |
| m22-chipyard-008 | 2026-12-13 09:45 | GewuCache 拆分：阵列/refill/写回/维护进 gewu，固定 3 拍；RTL 全绿、板级/综合 KNOWN-GAP |
| m22-chipyard-007 | 2026-12-13 01:50 | GewuPtw：TLB/walker/维护/A-D 进 gewu，Vast PTE 缓存 2×8 只叶子；arch-ptw 22/22 |
| m22-gem5-001 | 2026-12-12 23:50 | DadaoNodeTlb 改树形 PLRU（8 路/4 超页、无效优先）；淘汰页探针 4/2，cfx4 22/22 签到一致 |
| m22-chipyard-014 | 2026-12-12 22:35 | 规格按裁定更新：取指 0 项、cs 两情形、rd/rf 2R1W、stall；PTE 缓存按机型 |
| m22-chipyard-006 | 2026-12-12 21:35 | Gewu 机器状态 + wuming 重整规格：取指 0/1/2/8-beat 拍数、rd 3R2W、MemUnit MCP、搬运清单、ADR 草案 |
| m22-chipyard-013 | 2026-12-12 20:58 | chipyard 配置拆分：Wuming 配置类独立成 WumingConfigs.scala，Tiny/Vast 生成物 md5 逐项一致 |
| m22-chipyard-005 | 2026-12-12 20:14 | 写口 CE 扇出 probe：不热（regfile 端点 0 条，最小余量 +7.3 ns），不改 RTL；结果交 006/010 |
| m22-chipyard-004 | 2026-12-12 19:35 | VIPT 请求与 TLB 并行（−2 拍）+ PTW 仲裁修复（cfx4 22/22）；50M WNS +0.150、板上 cfx5/ptw PASS |
| m22-chipyard-003 | 2026-12-11 23:28 | cfx5 前置：L1 16 KiB/VPO、LLC 256 KiB、单写口 lineStore；50M WNS +0.120、板上 cache_exist=0x3 |
| m22-testcases-006 | 2026-12-11 16:21 | cfx4 ptw：RTL 22 case 两平台、板上 32 槽签名 256B 逐字节 + DMA 播种页表 + TLB/A-D/PTWFAULT |
| m22-fpga-002 | 2026-12-11 14:07 | Vast DDR3/MIG：50M WNS +0.177、LUT 166k/BRAM 257；板上 PA 读写 0 差异 + pmem DMA 双向 + 越界拒绝 |
| m22-chipyard-002 | 2026-12-10 22:33 | Vast ExtMem+SimDRAM：MEM_AXI4/TLToAXI4、+loadmem_be 大端装载、PA 越界拒绝；Tiny 不变 |
| m22-infra-001 | 2026-12-10 20:42 | fesvr 独立补丁树：自建 libfesvr 大端（dual-endian + EM_DADAO），真实二进制绑自建库；Tiny 不变 |
| m22-testcases-005 | 2026-12-10 18:40 | cfx15 hart：RTL 4 case 两平台逐字节、板上 2/2（异步进入/escape/lr-sc）；DIV-17 白名单 |
| m22-testcases-004 | 2026-12-10 16:42 | cfx62 time：RTL 三模式逐字节、板上 3/3 关系判据、34→62 订正 33 处；原始读数落盘 |
| m22-testcases-003 | 2026-12-10 14:42 | cfx3 hmon：RTL 27/12 槽两平台逐字节、板上 4/4 + HALTED 3/3（marker）；board_cfx_run 注册表化 |
| m22-testcases-002 | 2026-12-10 11:49 | cfx63 power：RTL 2/2 逐字节、板上 5/5（power_ctrl/HALTED/重烧恢复）；board_cfx_run 通用入口 |
| m22-fpga-001 | 2026-12-10 09:25 | Vast FPGA 平台铺路：withDcache=false 出 50 MHz bit（WNS +1.427）+ 板上冒烟 PASS；平台先上板 |
| m22-testcases-001 | 2026-12-09 17:02 | BootROM 无表生成链：objcopy flat + 8 字节对齐 + defsym 段常量；power/hmon/smon 与三平台回归 |
| m22-spec-001 | 2026-12-09 15:01 | BootROM 去 image index table：Tiny/Vast flat 段、8 字节对齐、偏移/大小构建期写入代码（spec+ADR） |
| m22-integ-001 | 2026-12-09 07:41 | Gewu cfx 六列盘点：72 行 57/13/2；Vast 板级 10 项全缺、cfx61 无 RTL 载体；缺口 G1–G9 |
| m22-chipyard-001 | 2026-12-08 03:04 | 回正轨测量：整数+乘 1 拍 50M +1.917 可行；FP 1 拍 50/25M 不可收敛（约 20–21 MHz），供范围裁定 |

## 本批说明

- **本册已按 2026-12-09 新定位重写**：旧「FPGA-Vast（SD/UART/Linux）」边界作废；`m22-chipyard-001` 属暂挂的 wuming 回正轨输入，保留在已验证表。
- **首批任务尚未建**：阶段 0 盘点是后续所有拆任务的输入；盘点落点与判据见 `discussing.md`「M22 技术待议」。
- **依赖**：阶段 0 → 阶段 1（逐 cfx）→ 阶段 2（RTL）；阶段 3（FPGA）依赖阶段 2 与 Vast FPGA 配置；阶段 4（DDR）与 cfx 主线解耦，但 Linux 启动依赖两者；阶段 5 最后。
