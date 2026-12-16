# 讨论项

> **维护规则（2026-11-13 立；用户 2026-11-19、2026-11-29 重申）**：本文件**只记未裁决项**。裁定一旦落成 `sdd/spec/`、ADR、任务书、`AGENTS.md` 或 `docs/DDLN/`，**从本文件删除**（git 历史可回溯）——该迁的迁、无保留价值的直接删；过程快照、已完成任务的方案叙述、过期队列状态一律不留。issue 一律进 `issues-*.yaml`，本文件不复述。
>
> **组织**：顶部的 `##` 节（M22 / M23 / M24 / 跨里程碑待裁事项 / 任务号清理等）只放**已立册里程碑的未裁项、跨里程碑待裁事项与技术口径**（任务状态见台账）；`# 待立册` 只放**尚未立册的方向**——已批准但没立任务书的，当天必须转任务或删；裁定/约束分别进 AGENTS、任务书、台账，不在此重复。
>
> 标记：**待裁** = 需用户拍板；**待办** = 方向已定、只差执行；**暂缓** = 用户明确要求以后再说。

## 跨里程碑待裁事项（待其它会话收尾）

> 来源：`m21-chipyard-062`（已随 M21 归档，见 `.tao/archive/M21/chipyard/m21-chipyard-062-wuqing-cycle-model文档.md`「待裁定」与「遗留问题」）；M21 归档提交 `03f069af100205230041468819f2fb9337ac02a9`。两项均未改 RTL / 未改生成器，以下为交接收尾依据。

- **【待裁】`WuqingMdu` 的 FP 加减乘等待误用 `fpDivLatency`（`fpAddMulLatency=9` 未使用）**
  - **代码位置**：`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingMdu.scala.patch` 的 `fpWait`：非浅层、非 FMA 的 FP 操作取 `fpLat = Mux(ib.isFo, fpDivFo, fpDivFt)`；`fpAddMulLatency = 9` 仅声明、未参与等待计数。
  - **实测证据**（最终 275 镜像 `WuqingTinyTraceConfig`，见 `docs/core-wuqing-cycle-model.md` §2.5）：`ftadd`/`ftsub`/`ftmul` `first_write` 最小 34（中位 36，n=25/18/15）；`foadd`/`fosub`/`fomul` 最小 63（中位 65，n=26/18/15）；与 `ftdiv`/`fodiv` 同值；wuming 模型 B4 的 FP 加减乘为 7。
  - **待裁选项**：A. 修 RTL：FP 加减乘改走独立/预期等待参数，重跑 275 镜像重标并同步 `docs/core-wuqing-cycle-model.md` §2/§2.5/§3/附录 与 `docs/core-wuqing-microarch.md` §1.3/§7（chipyard 组件补丁走私有树/replay/重建）；B. 接受当前实现为口径，仅保留 §2.5 已知偏差说明与文档口径；C. 其它（由用户指定）。不得从 gem5/QEMU 反填周期、不改 `sdd/` 语义/版本号。
  - **当前状态**：待用户裁定；RTL 未改，周期模型册按现实现记录。
- **【待办/口径】`docs/gem5-minor-cycle-layering.md` 机器生成块 wuqing 行仍输出旧文案「未标定」**
  - **现状**：`sim/tools/gem5/gen_wuming_cycles.py` 第 1403 行仍产出 ``- `wuqing` 层：**未标定**（RTL 未建，`ADR-0069`）``；M21 已产出独立周期模型 `docs/core-wuqing-cycle-model.md`。`m21-chipyard-062` 因范围约束未改 `sim/` 生成器，仅在 `docs/gem5-minor-cycle-layering.md` §1 表格行改为指向 `docs/core-wuqing-cycle-model.md`，并在机器生成块后（第 99 行）加注说明；`docs/README.md` 已登记新册。
  - **待办**：立任务/并入后续整理同步 `gen_wuming_cycles.py` 的 wuqing 状态文案并重生成 `docs/gem5-minor-cycle-layering.md` 生成块（让生成块不再与 §1 指针矛盾），保持 Minor 口径不变、不新增/不借用拍数，重生成后校验生成器 `--check` 与生成块锚点。
  - **当前状态**：待用户裁定是否单独立任务；生成器未改。

## M22（Gewu cfx 完善 + RTL/FPGA 验证 → Linux）

> 已立册 `milestones-m22.md`；**2026-12-09 重定**（取代 2026-12-07 的 FPGA-Vast 边界）：先把 Gewu 的 cfx 逐一完善，再在 RTL 与 FPGA 上分别验证各 cfx，最后启动 Linux。**现阶段不从 TSI 改为 UART（保留 TSI）**。本节只留未裁技术项。

**顺序**：① 盘点（六列对账）→ ② 逐 cfx 完善（寄存器/异常/中断/权限/复位）→ ③ RTL 验证（chipyard，补 fail-closed 承载）→ ④ FPGA 验证（Vast FPGA 配置带 TSI + 板级 cfx runner）→ ⑤ DDR/MIG 独立阶段 → ⑥ Linux 启动（终态）。

**暂挂**：wuming 回正轨（1 拍运算等）——`m22-chipyard-001` 已测（窄档 50M +1.917 可行；中/宽约 20–21 MHz），范围仍待裁；1 拍与 100 MHz 不能同时成立（切段前 25.6 ns ≈ 39 MHz）。

**范围**：Vast cfx 0/2/3/4/5/15/32/61/62/63 + Tiny cfx3/63。

**待议（立任务前定）**：

- **盘点口径与落点**：六列（spec / RTL / QEMU / gem5 / `tdd/arch` / 板级）怎么记、落哪个文件；已知漂移：`tdd/arch/time` 仍写 cfxha 34 而 sdd/spec/RTL 是 62。
- **每 cfx「完善」判据**：寄存器面/异常/中断/权限/复位，spec-first；`cfx_uart` 的寄存器表（见下）与 `cfx_time` 编号先修。
- **RTL 验证载体**：`tdd/arch` 的 RTL driver 目前只覆盖 cfx4/5/15/32/34/63（cfx61 缺），需补齐清单与 fail-closed 例外。
- **FPGA 验证载体**：Vast FPGA 配置带 TSI（M19 `WithUARTTSIClient` 先例）、板级 cfx runner（复用 M19）、U/S/H 载体落点（umon VA / smon / hmon）。
- **DDR/MIG**：N36 A/B（见下）；DDR 阶段验收点 = `cfx_ptw`/`cfx_cache`/`cfx_pmem` 过 DDR。
- **BootROM 去 image index table（用户 2026-12-09）**：Tiny/Vast 都删除表；hmon/smon 不用固定偏移/大小，`objcopy` 生成 flat binary、8 字节对齐拼接，实际偏移/大小构建期写入代码（defsym/常量头）；`m22-spec-001`（sdd/spec/ADR）→ `m22-testcases-001`（生成链/固件/回归）串行。
- **Linux 启动深度**：到用户态（`dadao#` + 执行命令）还是含 rootfs；rootfs 是否归 M23（userland 已立册）。

**Gewu 边界与重构链（用户 2026-12-12 裁定）**：Gewu 拥有**机器控制状态与 cfx 实现**——cfx 寄存器、模式/异常控制、TLB/cache/LLC 内容与维护（clean/invalid/flush）、cfx 总线外设（pmem/time/uart/blk/llc）；核只保留**程序可见状态与执行时序**（PC、四组寄存器、FP/RAS、访存与执行）。数组物理上实例化在 tile 内、数据通路直连核，外设经各自总线端口；Gewu 不驱 PC/冲刷。重构链（`m22-chipyard-004` 合入后串行）：`m22-chipyard-005`（写口 CE 扇出 probe，结果交 006/010）→ `m22-chipyard-013`（chipyard 配置拆分：Wuming 配置类独立成 `WumingConfigs.scala`）→ `m22-chipyard-006`（Gewu + wuming 重整规格）→ `007`（GewuPtw）→ `008`（GewuCache）→ `009`（Gewu 外设）→ `010`（wuming 重整 A：删 8-beat、`rd` 3R2W、访存 MemUnit MCP）→ `011`（重整 B：去 M21 切段、简单指令执行 1 拍、乘除/FP 走 MCP）→ `012`（指令级延迟 + 实测 Fmax + 定频建议）。**定频在 `012` 之后按实测决定**（20/40/50 只作候选），`m22-fpga-003`（40 MHz 基线）已作废。**已裁（2026-12-12）**：取指 **0 项（无缓冲、每指令直接取指，Tiny 2 / Vast 3 拍/条）**；`cs.n/z/p` 先读条件再读被选源（2 拍），`cs.eq/ne` 先同拍读两个条件再读源（2 拍；源与条件重合时 1 拍）；`rd`/`rf` 均 **2R1W**（`rrrr` 仅两个目的都非 `rd0` 时多一拍；`ftfma` 三源读 +1 拍）；`MemUnit` **stall 到 `resp`**；`GewuUart`/`GewuBlk`/`GewuLlc` 本期**只定义端口**（TSI 可加载 kernel+initramfs，约 6–25 分钟，用户接受）；`ADR-0069` D3 **就地修订**（已改）。**gem5 Minor 的 FS Vast（2026-12-13 用户裁定）**：拆三件串行——`m22-gem5-002`（`DadaoNodeMinorCPU` + `DadaoNodeMMU`、`fs.py` 允许 `--profile vast --cpu-type minor`、最小冒烟）→ `003`（Vast 功能对拍：PTW `translateTiming`、`ldm/stm` 两阶段、store 在途可见性、cfx5 维护/cfx_pmem）→ `004`（Minor 周期口径：访存表值清零、与 RTL 比值报告、L2/L3 按需门控）。`ADR-0068` D4 已就地修订（Vast FS 纳入本期），D2/D5② 仍待确认。
**板上频率（2026-12-14 用户裁定）**：M22 剩余 cfx testcases（007/008/009）统一用 **50 MHz**；**板上测试通过即接受，不纠结 WNS/理论余量**（Vast 50 MHz 时序估计 WNS −2 级，仍以板上实测为准；测试失败再商讨 40/20）。 **007/008/009 可并行**（用户 2026-12-14）；板级共用 `fire`，靠 `.dadao/board.lock` 串行；若 008/009 改 RTL 则各自需匹配 RTL 的 bit。`012` 的 2/3 口径（Tiny 5 / Vast 8）**未加 fetch-word 缓冲**；是否另立缓冲任务仍待用户后续决定。
**Gewu 结构重整（用户 2026-12-14 裁定）**：借鉴 RocketChip 结构重整 Gewu 内部（加寄存/流水/MCP 均可照搬 Rocket）；针对 Vast 50 MHz 最差路径 `gewu/ptbr→walker→ad→cache→core memData` 21.613 ns（−1.92）与 `ip→gewu/trapNum CE` −1.90。链：`m22-chipyard-015`（规格）→`016`（PTW）→`017`（Cache s1/s2）→`018`（File/Pmem/Time/外设+核接入）→`019`（50 MHz 综合+板上）；与 testcases 007/008/009 并行。
**PTE 缓存（2026-12-12 定）**：Tiny 无 PTW/无缓存；Vast 的 `GewuPtw` 有独立 PTE 缓存（2 组 × 8 路、PLRU、只叶子 PTE）；**本项目没有 Rocket L2TLB**（无 non-leaf `pte_cache`/多级结构）。**待裁**：`cfx_time` 时间源（核 cycle vs 专用计数器；现实现为核 cycle）。

- **前端/IBuf（用户 2026-12-06 记录）**：Vast 将带 **ICache（256/512 KiB）**；届时可借鉴 Rocket `IBuf` 的形态——**浅 fetch-word 缓冲 + 计数/valid + 单写口**，替代 Tiny 当前的「8 项宽寄存器队列 + 全局 CE」。Tiny 无 cache，仍保留深队列；当前 100 MHz 的 CE 锥（`d_cfxHa → qData/qBeat/CE`，900+ 扇出）先用 **per-entry CE**（方案 A）收敛，不改微架构。
- **存储划分（用户 2026-11-19 纠正）**：Vast **不设主 SRAM**——主存就是 DDR3（PA RAM 从 2 GiB 缩到 **1 GiB**），BootROM 从 4 MiB 缩到 **64 KiB**；片上 SRAM 只给各 cfx 使用（合计约 **512 KiB**）；此外要加 **TLB + cache**（256 或 512 KiB）。
- **BRAM 记账**：BootROM 64 KiB = 16 块；cfx SRAM 512 KiB = 128 块；cache 256 KiB = 64 块 ⇒ 208/445（47%）；cache 512 KiB = 128 块 ⇒ 272/445（61%）。余量还要容纳核（~2 万 LUT）、**MIG**（DDR3 控制器 + FIFO）、UART、调试。
- **地址图改造（原条目不编号；是否立 ADR 待详细讨论）**：`m16-chipyard-007` 已把 Vast 的 PA RAM `[0,2 GiB)` 从 AXI4 + `SimDRAM` 改为 **TileLink 从端口**（理由：`+loadmem` 同时喂 fesvr；TL→AXI 单拍写会触发 ToAXI4 计数断言），RISC-V 外设移出/去掉（Vast 侧已无 debug/UART），`+loadmem` 改为双窗口装载（实测 9 段、7925/7925 字回读一致）。改动本身照现状保留；是否立 ADR 及 D1–D3（PA RAM 接入方式 / 外设取舍 / `+loadmem` 双窗口契约）等你得空讨论后再定。
- **N36 待裁：Vast 的 DDR 怎么接**（用户 2026-11-20「今天不讨论」）：
  - 现状：仿真侧核心看到的是 **TileLink 从端口**（`m16-chipyard-007`），PA RAM 已从 AXI4+`SimDRAM` 改 TL（理由：`+loadmem` 同时喂 fesvr、TL→AXI 单拍写触发 ToAXI4 断言）；
  - 上板约束：Genesys2 的 DDR3 只能经 **MIG**（AXI4 slave）⇒ 必然要有一段 TL→AXI4；
  - 两条候选（未裁）：A = 核心保持 TL、桥放 FPGA harness（`TLToAXI4` + 位宽/burst 适配 → MIG），核与仿真同构；B = 核心改回 AXI4（与 `m16-chipyard-007` 结论冲突）；
  - 若选 A 还需定：DDR 映射 PA `[0,1 GiB)`、MIG UI 位宽（32/64）与时钟比、outstanding 深度、DMA 是否共用端口、板上加载通道（UART/JTAG/Flash）。

- **`cfx_uart` 寄存器表（Vast；原条目不编号）**：开启已定（Vast 实现 `cfx61`，Tiny 不实现）。
  2026-12-04 审计：开启决定已落地——Vast 实现 `cfx61`（UART32/33 + `cg16` 中断面）、Tiny 不实现；`exist=1` 与矩阵一致；物理 USB-UART 归 TSI，Tiny 不实例化 `cfx_uart`，无复用冲突。

  - **仍成立**：`DADAO-12 §4.10` 对 UART32/33 只写「参照硬件协议」，**无寄存器字段/波特率/status 定义**，也没有对应的 UART 契约。Linux 驱动已迁（`m20-linux-001`），但 spec 正文仍空。需补寄存器表并考虑是否新立 UART 契约。

## 代码/工具里的任务号是否清理（**待裁**；用户 2026-12-07 提出）

**现象**：全仓约 5046 处任务号（`m19-/m20-/m21-<module>-NNN`）。分布：`.tao/tasks` 2776、`.tao/knowledge` 795（含台账/issue，属审计链）；`components/**/*.patch` **391**、`tools/**` **352**（105 文件）、`tdd/**` **440**、`components/*/changelog.md` **155**、`docs` 49、`fpga` 22、`adr` 16。

**由来**：上一轮 `m20-infra-022` 只清了数字章节引用（`§5.x`），规则里明确排除 `.patch` 源注释；任务号从未清理，且 M19 每个任务都按惯例在代码/脚本里加 `m19-chipyard-0NN: 为什么`。`2026-12-07` 的 M21 重编号把 23 个号在 86 个文件里全部改写，正是这种耦��的代价。

**两种价值**：`.tao`（任务书/台账/issue/changelog）里的号是**审计链**，可追责回溯；代码/工具注释里的号只是**出处装饰**，读者打不开任务书，删掉只留"为什么/坑"更好。

**候选方案**：
- A（建议）：清掉装饰性任务号（patch 391 + tools 352 + docs 49 + fpga 22 ≈ 814 处），保留 `.tao/**`、changelog、tests 的审计数据；并加一条门控（`check-comment-refs` 扩展或 L1 断言）禁止代码/工具注释再写任务号。
- B：只加门控，存量不动。
- C：连 changelog/tests 也清（不建议，切断审计链）。

**注意**：`tdd/**` 的多数是审计数据（如 `kernel/tests/unit/linux/suite/ltp/suite.yaml` 81 处记录"用例为何排除/已知失败"），不能盲删；裸三位数字（全仓 7257 处）混有字节数/地址/寄存器号，禁止脚本盲替。

## M23（userland）

> 已立册 `milestones-m23.md`（边界：组装层 + QEMU/gem5 可启动 rootfs；minifs 已迁入 `userland/images/minifs`；rootfs 用 Buildroot；只读 erofs + tmpfs overlay；user 模式宿主目录直挂；Vast 走 SD + `cfx_blk`（cfxha 33），FPGA 通道后置）。本节只留未裁技术项；**立任务前逐个裁定，不预先拆全链任务**。

- **派发顺序（用户 2026-12-13）**：`m23-sdd-001`（在跑）→ `m23-infra-005` → `m23-tdd-001`，**三者依次完成前不派发其它任务**；完成后再恢复暂停队列。依赖已在任务书写明：`infra-005` 等 `sdd-001` 合入，`tdd-001` 等前两者合入。
- **Buildroot 接入**：版本/下载源/补丁树归属/rootfs 形态已定（`ADR-0071` D1–D6，2026-12-10；Buildroot 2025.02.20 LTS @ GitLab，补丁树落 `userland/buildroot`，busybox 已迁 `userland/busybox`）；剩余实现风险 = 大端 custom arch + clang/musl 外部工具链的探测/包装适配（`m23-userland-002` 内先做最小验证）。
- **rootfs init 形态与 overlay**：busybox init + inittab，还是沿用 `/init` 脚本；`/tmp`、`/var` 的 tmpfs overlay 结构（单 overlay vs 分挂）。
- **内核新配置**：`EROFS`、`OVERLAY_FS` 与 `cfx_blk` 驱动的最小配置集（内核源树已含 erofs；宿主当前无 `mkfs.erofs`）。
- **`cfx_blk` 落 spec 的机械细节**：rc 编号、错误位名、命令字编码、DMA/D-cache 条款并入 `§4.8` 的写法；随 `m23-spec-001` 草案化确认（已定口径见台账）。

## 顶层 `tools/` 去留与 infra 归层（**待裁**；用户 2026-12-13 提出）

- 事实：`tools/` 现场只剩 `infra/`（71 个门控与基础脚本，`Makefile` 91 处、29 个 Python 导入、约 90 个活文件引用）与在迁的 `host/`（`m23-hdl-002` → `hdl/host`）。
- 用户目标：不再保留顶层 `tools/`；但 infra 作为底层设施/门控的“方法论归类”尚未定。候选：顶层 `infra/`（与 sdd/tdd 平级，需把 AGENTS 三分界补成四分界）、顶层 `ci/`（偏流水线）、`sdd/infra`（sdd 同时装规范与工程代码）、保持 `tools/infra`。
- 待裁附带：是否增设「关键脚本 `--help` 冒烟」门控。`m23-kernel-002` 发现两类入口 `ImportError`（`build_musl` 迁移后）在 `make check` 全绿时仍静默失效；候选为对固定清单的脚本跑 `--help`/最小导入，或并入 L1。
- 约束提醒：`.tao/infra` 不可行（隐藏目录名不是合法 Python 包名，29 处 `from tools.infra` 导入会失效）。未定前不建任务、不动目录。

## `tdd/arch/cfx-coverage` 快照语义是否刷新（**待裁**；2026-12-13 `m23-tdd-003` 发现）

- 该矩阵自称「历史快照，基线 `ebee64362`」；`m23-tdd-003` 只把旧路径/行号改成现树可解析，状态与备注未动。
- 现场偏差：11 个 Vast `board=missing` 格因 `WumingVastFPGAConfig`/`board_cfx_run.py` 落地已过时；2 条 `absent` 证据（`arch-hmon`、`board_common vast`）基线后已落地。
- 待裁：① 保持纯历史快照（现状，只在头部标注过期）；② 另立任务按当前树刷新语义（状态/汇总会变，快照基线需改）；③ 改为「持续矩阵」并由门控定期重算（成本最高）。

## M24（仓库整理）

> 已立册 `milestones-m24.md`；本节只登记待立任务与实施口径，任务状态见台账。

- **gem5 `TimingSimpleCPU` 清退（用户 2026-12-16 新口径，已拆任务）**
  - **裁定**：`AtomicSimpleCPU` 继续承担功能测试；原 `TimingSimpleCPU` 位置（含 longrun）改为 `MinorCPU`（Tiny/Vast FS、Vast SE 已支持）。gem5 内不再维护 `wuming-cycle` 相关内容。清退逐步进行，每步先确认 Minor 通过原 timing 负责的测试用例，偏差立刻修复。longrace 超时不做其它改动，只把 gem5 timeout 拉长到与 RTL 相同（32400 s）。
  - **任务链（`milestones-m24.md`）**：`m24-gem5-002`（Minor 测试面验证与偏差修复）→ `m24-gem5-003`（非 longrace 工具切 Minor）/ `m24-gem5-004`（longrace 切 Minor + gem5 超时同 RTL）→ `m24-gem5-005`（删 gem5 TimingSimpleCPU + wuming-cycle 补丁/配置）→ `m24-gem5-006`（退役 wuming-cycle 工具与文档/ADR 收尾、最终门控）。
  - **移交（不得直接删掉）**：异步中断进入窗口（`arch-hart-003/004`）与 gem5 侧 cache 填充覆盖须由 Minor 或 RTL 用例承接（004 前的验证须逐项确认）；`sdd/data/wuming-cycles.yaml` 保留为 RTL/历史口径，gem5 不再消费。

# 待立册

> 两类：**方向**（还缺里程碑或前置条件）与**待立任务**（已定方向/已批准，只差任务书）。
> **2026-12-04 起**：「待立任务」不再常驻——已定事项当场立册；确有短暂中间态时写在本节，**当天必须转任务或删**。

## 方向（等里程碑）

### cfx_blk + SD 卡

- **现状**：`cfx_blk`（cfxha 33）规范已定（`DADAO-12` 0.8.5-rc：INFO/READ/WRITE/FLUSH、自带 DMA、`cg16` 中断面、可移除介质语义）；QEMU/gem5 有设备后端与最小用例；RTL 侧 `GewuBlk` 本期只定端口；**SD 卡物理通道尚未实现**——M23 首期 rootfs 只要求在 QEMU/gem5（user 模式 + Vast）验证，FPGA SD 物理通道后置。
- **待立册范围（候选）**：SD 协议/控制器实现落点（设备侧命令/响应/CRC/重试，host 控制器与 DMA 通道）；板级载体（Genesys2 SD 引脚/时钟/电压、bitstream 与固件装载）；镜像制作与写入（rootfs/erofs 放 SD、LBA/分区/扇区大小）；与 Vast Linux `cfx_blk` 驱动的端到端验证（挂载、只读/写保护、可移除介质）。
- **待定**：协议栈放哪一层（`GewuBlk` 端口后是硬件 SD 控制器还是 FPGA 逻辑/软核）；与 TSI 及其它加载通道的关系；`ERR_CODE` 请求/介质错误映射；板上验证载体与运行期证据；是否先用 QEMU/gem5 的 SD 后端做等价校验。
- **前置**：M22 GewuBlk/外设重构落地；M23 rootfs 形态（erofs + tmpfs overlay）与 `cfx_blk` 驱动口径冻结。

### cfx_llc + coherence manager

- **现状**：`cfx_llc` 已从规范删除（`DADAO-12` 0.8.1：删除 LLC 管理章，原 33/34 归 reserved；33 后分给 `cfx_blk`）；当前每核缓存 `cfx_cache`（cfxha 5）按 PA 维护、per-hart，跨核一致性留待多核阶段。M22 记录 Gewu 拥有 cache/LLC 内容与维护（clean/invalid/flush），`GewuLlc` 本期只定端口；Vast 还规划 ICache（256/512 KiB）。
- **待立册范围（候选）**：重新定义 LLC 资源（编号/作用域/寄存器面/维护命令与失效范围）；coherence manager（snoop/directory 或软件维护模型、与每核缓存交互、DMA/设备一致性、迁移与失效）；多核/SMP 边界（Vast 多核、TLB shootdown 与 LLC 失效）；`DADAO-12` / `DADAO-22` SBI 规范与 ADR 修订（旧 `cfx_llc` 小节已删，需重新落点）。
- **待定**：编号分配（33/34 已被占用或归 reserved，是否启用 34–60 保留区）；一致性策略（硬件自动 vs 软件显式维护，及其对现有 `fence`/缓存维护语义的影响）；LLC 容量/组相联/切片与存储预算；验证载体（RTL/FPGA/gem5 Minor 的多核支持）；是否与多核启动/虚拟化任务合链。
- **前置**：多核/SMP 需求冻结；M22 Gewu 结构重整与外设端口落地。

### 架构符合性测试套件（参考 `riscv-arch-test` / ACT）

- **参考对象**：`riscv-arch-test`（ACT）——每条指令一组自检用例，结果写进固定**签名区**，与参考签名比对；用例用统一宏表达，天然适配「换一个核就重跑」。
- **为什么单列**：IDL reference model + `tdd/inst` 能测语义，但**缺一个「规范符合性」的对外可交付物**；ACT 的形态是现成模板。
- **不能照搬**：ACT 的用例是 RISC-V 指令与 RISC-V 陷阱/CSR 模型，与 DADAO（四组寄存器、16 位立即数分片、`rd0/rb0`、cg/cfx 模型）全不同 ⇒ **只借方法论与框架形态**，用例须从 `sdd/data/opcodes.yaml` + `sdd/spec/SimRISC-*` 重新派生。
- **待定**：① 覆盖口径（全 263 id 还是按册分层）；② 签名格式与存放位置；③ 比对组合（IDL/QEMU/RTL 谁做 golden）；④ 与 `tdd/inst/**` 的分工（避免两套向量重复维护）。

### 乱序处理器核（gem5-o3 / chipyard wuxing）

- **当前状态**：O3 与 `wuxing` 均未开始；gem5 O3 的访存两阶段与 `ADR-0057` 的 bundle 续跑模型需重新评估。
- **开启条件**：`wuxing` RTL 可用。
- **待定**：乱序下每指令延迟钩子是否还成立（钩子假设顺序退休），或改为对拍式建模。

### 向量支持

- **当前状态**： spec 与 encode 层尚未定义向量扩展。
- **主要目标（用户 2026-11-19）**：支持各类密码算法（国密 SM 系、ZUC、FIPS 系等）——分组密码、杂凑、流密码、大数模运算的数据并行部分。
- **立项时需补**：先由 spec 定义（长度/掩码/寄存器组语义），再谈编码、`.idl` operation、测试向量与差分（三方能力矩阵）。
- **测试向量候选（待评估）**：CAVP（NIST 的已知答案 KAT，覆盖标准算法）；开源实现交叉 oracle（GmSSL、Tongsuo 自带向量）；Wycheproof（Google，重点是**畸形输入/拒绝路径**，补 CAVP 只有「正确答案」的缺口）。
- **候选用途（未裁定）**：① 密码/PQC（含 NTT 蝶形）；② 内存搬移（`memcpy`/`memset`/页清零/`uaccess`）；③ 窄整数点积；④ 字符串与位操作；⑤ 端序转换（本核大端）；⑥ 数据库类过滤与 compress；⑦ 浮点向量（二期）。
- **立项时必须同时定的三件**：① **状态保存**——向量寄存器组是否进 `switch_to` 与信号帧、是否惰性保存；② **ABI**——caller/callee-saved 划分（需立 ADR）；③ **异常语义**——部分生效、越界 lane、非对齐访问的 fault 口径逐条进 spec。
- **评价要点**：两类向量来源都只覆盖**算法结果**，不覆盖**向量 ISA 自身**（编码/掩码/越界/原子性）——后者仍须自建（一能力一向量）。Wycheproof 多落在算法 API 的输入校验层，用处是等密码库跑起来后验「拒绝路径」。

### SBI 的设计与开发（里程碑号待用户定）

- **裁定（用户 2026-11-24）**：新增里程碑「SBI（主管系统二进制接口）的设计与开发」，**参考 OpenSBI**；**号位由用户安排**。
- **现状**：`sdd/spec/DADAO-22-SBI`（0.8.0-rc）已给出调用约定与 umon/jmon、smon、`cfx_ptw`、`cfx_cache`、`cfx_hart`、`cfx_llc`、`cfx_pmem`、`cfx_time`、`cfx_uart` 各节，但**只有规范 + 最小探针**；仓库无独立固件层实现，OpenSBI 仅出现在 chipyard 子模块锁与只读参考 `.cache/refs/vivado-risc-v`，**未作为 `components/` 组件接入**。
- **首期范围（用户 2026-11-24 二次裁定）**：**先做扩展层，不做独立固件**——按 `DADAO-22-SBI` 把各核芯功能扩展的调用语义逐条做实，挂在现有 monitor/探针路径上验证；不做 M-mode 固件、不改引导链、不 fork OpenSBI（只作设计参考）。
- **缩小后仍需裁定**：① 扩展优先级顺序（建议先 `cfx_time`/`cfx_uart`/`cfx_pmem`，再 `cfx_hart`/`cfx_ptw`/`cfx_cache`/`cfx_llc`）；② 每扩展的验收平台（QEMU 单平台先行，还是三方一致）；③ 与 RISC-V SBI 扩展清单的取舍。
- **立册前仍要定**（缩小后仍悬置）：① 参考方式（fork OpenSBI / 只借分层 / 混合）；② 与 RISC-V SBI 扩展清单的关系；③ 目标平台与形态（QEMU / gem5 FS / chipyard RTL / Genesys2；tiny 与 vast 是否同源）；④ 与现有 hmon/smon 的关系（替换/并存/分阶段）；⑤ 交付与验收判据；⑥ 是否新增 `components/opensbi`（锁 + 补丁集 + `.cache` 镜像 + 节点 synced）与许可记录。
- **另挂**：只有测试专用 provider，生产 provider、`DONE/ERROR` W1C、`WAIT` 属 Linux 集成阶段（原 N9，挂本方向，不再按旧里程碑表述）。

