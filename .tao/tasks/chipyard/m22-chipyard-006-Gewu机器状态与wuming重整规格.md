# m22-chipyard-006: Gewu 机器状态与 wuming 重整规格（讲义版底稿）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-004`（已验证）、`m22-chipyard-005`（写口 probe 结果，供端口面设计）
**可并行分片**：否（规格单写者；后续 RTL 链串行）
**预估**：16–24 h
**档位**：大改（规格/设计，复核 ≤60 min）
**状态**：待开始
**派发条件**：`m22-chipyard-004` 合入且 `m22-chipyard-005` Accepted 后派单

## 背景

- `ADR-0053` D7 只把 cfx 的「状态与判权/分发」搬进 Gewu；`ADR-0069` D3 进一步规定「PTW/cache 数组是核状态，Gewu 只有寄存器面」。
- 用户 2026-12-12 裁定：**Gewu 拥有 cfx 的语义与实现，包括 flush 与总线外设**；核只保留程序可见状态与执行时序。机器状态 = cfx 寄存器、模式/异常控制、TLB/cache/LLC 内容与维护、cfx 外设（uart/blk/pmem/time/llc）。
- 现状与上述不一致，已确认的搬运点：
  - `WumingPmemDma` 在 `WumingCore` 内，带 TileLink 主口；
  - `cfx_time` 的时基直接取核的 `cycles`；
  - TLB 维护命令在 `WumingPtw` 的 `sCmd*`；
  - cache 维护在 `WumingCache` 的 `sCmd*`/`sScan*`；
  - `cfx_uart` 只有地址窗口、未实现（按既定范围跳过）；TSI over UART 是宿主调试链路，不属 cfx。
- 讲义需求：**功能划分清晰优先于拍数**；复杂操作走 MCP；功能验证频率初定 40 MHz（不足可 20 MHz）。
- **用户 2026-12-12 追加裁定**：先对 wuming 重新整理和评测，确定**简单指令的实际执行延迟**，再定频率；Tiny/Vast 的**存储相关单独划拍**；**8-beat 取指单元删除**；考虑 `rd` 寄存器组 **3R2W**（`cs.*` 3 读、`rrrr` 2 写）。`m22-fpga-003`（40 MHz 定频）因此作废，不在定频前立。

## 目标

1. 产出设计文档（讲义底稿）：
   - **状态清单与归属**：程序可见（架构）状态 vs 机器控制状态；逐项引 `spec/Kaiwu-测试机运行环境.md`、`spec/DADAO-12`/`DADAO-13`、`contracts/contract-tlb.md`、`contracts/contract-cache.md`、`contracts/contract-see.md`（写名称 + 条目号）。
   - **模块划分与接口**：`GewuFile`、`GewuTlb`、`GewuWalker`、`GewuTlbCmd`、`GewuCache`、`GewuLlc`、`GewuPmem`、`GewuTime`、`GewuUart`/`GewuBlk`（预留）。每项列：端口（名/方向/位宽/握手）、状态机状态、MCP 拍数预算、参数。
   - **三核参数面**：wuming（顺序、单访问、walk 阻塞、无 PTE 缓存）、wuqing（流水、每拍查表、I/D 两请求者、≤2 outstanding）、wuxing（乱序、多 outstanding、PTE 级 MSHR、推测）。只定义参数与能力位，不实现。
   - **flush/冲刷术语表**：维护命令 `clean`/`invalid`/`flush` × 范围 `all`/`VA`/`range` × `ASID_ANY`/`G`；流水用「冲刷/redirect」。引 `contract-tlb` TLB-17/19/21/23/37、`contract-cache` CACHE-09/19/20/24。
   - **DMA 与一致性**：`cfx_pmem`/`cfx_blk` 为物理主口、不参与 cache 一致性；软件须在 DMA 前后做 `cfx5` clean/invalidate；给出测试序列。
   - **中断与时间基**：外设中断收敛为一根线 + pending/mask；`cfx_time`/`cfx_hart cycle` 单一时间源（仿真 cycle / FPGA 计数器可配）。
   - **搬运清单**：当前类/文件 → 目标类/文件（`WumingPtw` → `GewuTlb`/`GewuWalker`/`GewuTlbCmd`；`WumingCache` → `GewuCache` + 子引擎；`WumingPmemDma` → `GewuPmem`；`cfx_time` 时基；删除 `sHitWr` 与 `pre/pa/preAbort/preCancel`）。
   - **讲义大纲**：章节级（状态与归属、模块与接口、MCP、维护命令、外设、三核差异）。
2. 产出 `ADR-0069` D3 措辞修订草案（不置 Accepted，等用户逐条确认）；D4/D5/D7 不变。
3. **wuming 取指结构**：删除 8-beat 队列；对比两种方案并选一：
   - 直接取指：每条指令一次取指（Tiny 同步 SRAM 1 拍；Vast I-cache 查表 2 拍）；
   - 1 项 fetch-word 寄存器（8 B = 2 条 4 B 指令，非队列）：摊薄取指但不含预取。
   给出 Tiny/Vast 的简单指令拍数、分支后首条取指代价、资源差异。
4. **访存单独划拍**：定义 `MemUnit` 的 MCP 接口（`req`/`gnt`/`resp`，含异常/越界）；Tiny 接 SRAM、Vast 接 `GewuCache`，两侧同构；`ld/st` 不计入「简单指令」拍数，等待为显式 MCP。
5. **寄存器堆端口面**：逐指令统计最大读/写数（`cs.*` 3 个 `rd` 读、`rrrr` 2 个 `rd` 写、`ftfma`/`fofma` 3 个 `rf` 读、`ldm`/`ra2rd` 多写）；评估 `rd` 3R2W、`rf` 3R1W、`rb` 2R1W、`ra` 1R1W 的资源/时序，与「2R1W + 多拍」方案对比；写明 `rd0`/`rb0`/`rf0`/`ra0` 特例的端口处理。
6. **简单指令定义与拍数表**：简单指令 = 取指 + 执行（不含访存、乘除、FP、系统/cfx）；逐族给出 Tiny/Vast 拍数（含 MCP 的除外），作为评测基线。
7. **评测与定频方法**：指令级 trace（相邻指令进入 EXEC 的拍差、整条指令拍数）+ 综合 Fmax；频率候选 40/20/50 MHz，**先测后定**，不以预设频率反推拍数。
8. 搬运清单逐项与仓库现状对账（grep 类名/状态名），说明新归属；不得遗漏。
9. **可达 FAIL ≥1 路**：规格的模块/状态清单与 RTL 实际清单不一致（如漏 `sCmd*`/`sScan*`/`pmem`/时基/8-beat）⇒ 对账检查红；补回后绿。

## 验收（逐条贴真实 rc/输出）

1. 文档完成；每条结论有 spec/contract 引用（名称 + 条目号，不写 `§数字`）。
2. 三核参数表完整；每模块端口/状态/MCP 预算齐全。
3. 取指方案对比（直接取指 vs 1 项 fetch-word）与 Tiny/Vast 简单指令拍数表。
4. 寄存器端口统计（逐族最大读写数）+ `rd` 3R2W 评估（资源/时序/特例）。
5. 评测与定频方案：trace 指标、综合指标、频率决策流程。
6. 搬运清单对账：贴 `grep` 结果与逐项映射。
7. ADR 草案文本 + 待确认项清单。
8. 可达 FAIL 证据（注入：删掉一处搬运项 ⇒ 对账红；还原 ⇒ 绿，`cp`+md5）。
9. 门控（按接入项）：`check-knowledge-refs`、`check-dirs`、`check-index-blobs`、`check-no-residue`、`check-tasks` rc=0。
10. 不改 RTL；不改 `spec/`/`contracts/` 版本号；不提交 git；完成区 ≤30 行。

## 约束

- 文档只写事实与契约；禁辩解型注释、禁任务号（`.tao/**` 审计链除外）。
- 不写运行期路径、家目录、宿主绝对路径。
- 文档落 `docs/core-gewu-machine-state.md`（与 `docs/core-wuming-cycle-model.md`、`docs/core-wuqing-microarch.md` 同层）；讲义正文不在本任务。
- 独立 `git worktree`（分支 = 任务号）；本任务只改文档与 `.tao/tasks/**`/台账。

## 待裁定

- `GewuUart`/`GewuBlk`/`GewuLlc` 本期只定义端口与参数，还是要求实现？默认只定义，不实现。
- ADR 修订就地改 `ADR-0069` D3，还是新立 ADR？默认就地改并保留修订记录。
- 时间基来源：核 cycle 还是 Gewu 全局计数器？默认 Gewu 全局计数器。
- 8-beat 删除后，Vast 取指是「直接 2 拍」还是「1 项 fetch-word 摊薄」？默认给两方案数据，由规格推荐、用户裁定。
- `rd` 端口：3R2W 还是 2R1W + 多拍？默认按资源/时序评估后推荐 3R2W（低频优先）；`rf` 同步评估 3R1W。
- 访存 MCP 的完成语义：核 stall 等待 vs `resp` 到达才继续；默认 stall（无流水，最简单）。
- `rd` 第二写口「<200 LUT、50 MHz 无新增关键路径」是 `m22-chipyard-005` 的**结构推算**（191 LUT），规格中须标为待实测，由 `m22-chipyard-010` 落地后复测端口资源/时序。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
