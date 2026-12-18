# wuqing 核微架构规格（Rocket 式五功能段流水线，参考 Rocket）

> **定位**：本册是 `dadao-wuqing`（`docs/core-implementation-tiers.md §2`「顺序流水线 / 单发射」）的**微架构规格**：Rocket 式五功能段流水线划分、DADAO 相对 Rocket 的结构差异、与 gem5 Minor 的**参数同源表**、结构判据与频率记录口径；Kaiwu-Tiny 与 Kaiwu-Vast 两套平台存储/流水口径见 §0 与附录 F。
> **真源关系**：指令**语义**以 `sdd/spec/SimRISC-0x`、`sdd/spec/DADAO-12` 为准；**wuqing 周期数值**以 `docs/core-wuqing-cycle-model.md` 为准（本册 §6.3 只保留摘要、§7 为与 Minor 的参数同源面；wuming 周期以 `docs/core-wuming-cycle-model.md` 与 `sdd/data` 契约为源）；cfx 归属以 `ADR-0053` 为准；本册只回答「wuqing 怎么搭、每级放什么、参数取什么值」，不改任何语义、不新增任何拍数，也不改 `sdd/spec/`、`sdd/contracts/`、`sdd/data/`。
> **状态**：**规格稿（早期阶段 Rocket 结构重整；ID/EX 主干、MEM 拆分、WB/wbq/MDU 与 Gewu 复用/异步中断边界实现回填见附录 B/C/D/E；新结构周期重标见 `docs/core-wuqing-cycle-model.md`（§6.3 摘要/§7 参数面））**。既有 RTL（040/041/042/044/047/048 的写口/杀停结构）保留，036（ID 第二拍）与 046（旧 `auxCaptured`）已退出（分别由 ID/EX 主干重整与 MEM 拆分落地；MEM 迭代器新的读响应寄存边界见附录 C），045 已归档。拍数与周期已按新结构实测重标（权威见 `docs/core-wuqing-cycle-model.md`；§6.3/§7 为摘要与同源面）；频率只作记录（§6.1）。
> **约束**：参考 Rocket 只作**结构**参考（`.cache/refs/**` 只读，不复制代码）；§1–§7 的度量与参数口径面向 **Kaiwu-Tiny**（无 cache / 无 MMU / 无 PTW / 无 TLB，8 KiB BootROM + 256 KiB 主 SRAM + 8 KiB hmon SRAM，SRAM 直连），含 FPU（`ADR-0069` D5），**不得把 §1–§7 的 Tiny 口径当作 Kaiwu-Vast 通用值**；Kaiwu-Vast（64 KiB BootROM + 1 GiB PA RAM + smon/hmon 各 64 KiB + 7×8 KiB cfx SRAM；每侧 64 KiB L1 I/D `GewuCache`；共享 `GewuPtw`/TLB/叶子 PTE 缓存）的接入见 §0 与附录 F，不改变 Tiny 口径与语义，且 Vast 无逐指令周期实测。
> **门控**：§7 的同源表由运行期证据目录内的 `run.sh` 做条文/对账检查；原同源数值门控脚本随契约迁至 `sdd/data` 已不可运行（历史口径，待恢复，不声称可运行）。现场契约值以 `sdd/data/wuming-cycles.yaml` 为准（`memory_system` 块）；§3 的差异清单逐条校核语义来源文件存在性。

## 0. 平台存储与口径（Kaiwu-Tiny / Kaiwu-Vast）

| 项 | Kaiwu-Tiny | Kaiwu-Vast |
| --- | --- | --- |
| 存储组成 | BootROM 8 KiB + 主 SRAM 256 KiB + hmon SRAM 8 KiB | BootROM 64 KiB + PA RAM 1 GiB（VA 经 PTW）+ smon/hmon 各 64 KiB + 7×8 KiB cfx SRAM（ptw/cache/hart/pmem/uart/time/power） |
| cache / MMU / PTW | 无 cache / 无 MMU / 无 PTW / 无 TLB | 每侧 64 KiB L1 I/D `GewuCache`（VPO 索引/PA tag，I 只读、D 写回+写分配，8 beat 行填充/回写）；共享 `GewuPtw`/TLB/叶子 PTE 缓存（2×8 PLRU） |
| 取指 / 访存 | Frontend `s0/s1/s2` + MEM 直连 SRAM（`sramLatency=4`；取指/访存共享 SRAM 端口仲裁）；无 `fence.i`/`sfence` 维护语义，`fence` 仅排空屏障 | 取指四路径（BootROM、hmon/mode SRAM 旁路、内存窗口 TLB+I-cache 命中、I-cache 缺失行填充，页表走查经 A/D）；访存 TLB+D-cache 命中/缺失/写回或直接物理 beat；核内窗口直连；共享 PTW 翻译/维护、DMA、cfx 面见附录 F |
| 流水/拍数影响 | §1–§7 的 `latency`/`gap`/S5–S18 均在此平台用 `WuqingTinyTraceConfig` 实测 | 取指/访存另加 TLB 查表、I/D cache 命中/缺失/行填充、PTW walk MCP 与同步维护；**无逐指令周期实测、不得套用 Tiny 周期**（`docs/core-wuqing-cycle-model.md` §0） |

- §1–§7 的 Tiny 流水（s1/s2 只做请求/响应寄存、无 ICache/TLB；MEM 单次访存直连 SRAM）与 Vast 接入（`WuqingVastFetch`/`WuqingVastMem`、`useVM`/`useCache` 分支）是两套 elaboration 期选择；读拍数前先看平台。
- 平台存储集中对照见 `docs/core-gewu-machine-state.md` §1.4；wuming 平台拍数对照见 `docs/core-wuming-cycle-model.md` §8 与 `docs/core-wuming-latency-and-fmax.md` §3/§9。

## 1. 总览

### 1.1 设计目标与已确认口径

- **目标口径（2026-12-14 用户裁定）**：以**清晰的流水线划分与结构设计**为目标，借鉴 RocketChip 的流水线划分与结构设计重整 wuqing；**100 MHz 不作本里程碑目标**，**50 MHz 也不是可接受的退化目标**（不得靠降频掩盖长路径）。**频率实测只作记录，不作降档目标**。
- **结构判据**：跨模块 / 长组合锥一律**寄存边界或 MCP**（MCP = 跨周期握手等待，等待期内相关阶段不前进；按 request/response 完成，不假设同拍组合返回）。Gewu 为多设计共用模块（wuqing 与 wuming 复用同一份 `dadao-gewu` 的 `GewuFile` 简单一致接口，不造私有 wrapper）：读保持**组合读**（核已寄存 `addr` → 同拍 `rdata`/`readOk`/`writeOk`/`permDenied`，终点为核寄存器），写 `wEn`/`wdata` 为提交拍输入；长路径与内部操作由 Gewu 内部 MCP/寄存承担；`excp`/`escape`/`redirect`/`intr` 按 Gewu 寄存提交/输出协议，核以 holding/边界状态等待。长路径不跨模块组合直通；wuqing 不重复修改 Gewu 内部实现。
- **D1 共享规格**（`ADR-0069` D1 / `ADR-0068` D7）：一份规格同时约束 **Minor 配置**（gem5 参数）与 **wuqing RTL**（chipyard 参数），同源项 = 功能段数 / 发射宽度 / 旁路 / scoreboard / 分支惩罚 / SRAM 延迟 / 多周期单元延迟 ⇒ 落地为 §7 的表；**wuqing 侧周期数值权威在 `docs/core-wuqing-cycle-model.md`**（本册 §6.3 只保留摘要、§7 为同源参数面，旧值仅 §6.4 历史、不作门控通过依据）。
- **D2 流水线结构**（`ADR-0069` D2）：Rocket 式五功能段 **Frontend（`s0/s1/s2 + fq`） → IBuf → ID → EX → MEM → WB**；ID **单拍**（取消旧 ID1/ID2 两拍机制）；所有指令经 **EX→MEM→WB** 寄存边界；初版**关分支预测器**、**单发射宽度 1**（参数化，可扩多发射）。
- **D3 Gewu 边界**（`ADR-0069` D3 / `ADR-0053` D1–D7）：**Gewu = cfx 寄存器堆 + 判权/帧/escape/power/hmon + 机器控制状态 + redirect 请求**，**不是流水级**；译码留在核内；Gewu **不驱 PC/flush**（核心驱）。Gewu 为多设计共用模块，wuqing/wuming 复用同一 `GewuFile` 接口（不新增 Gewu 端口）：读组合读（核已寄存 `addr` 同拍取 `rdata`/`readOk`/`writeOk`/`permDenied` 并捕获到核寄存器）、写 `wEn`/`wdata` 提交拍输入、单 `addr` 端口分级仲裁；`excp`/`escape` 输入经 Gewu 寄存提交，`redirect.valid/target/cause` 寄存输出，核以 holding/边界状态等待（照 wuming `sRedir`）；`intr.valid/ack/vector/causeIp` 按寄存协议；**Gewu 架构写（`trap`/`escape` 帧、`cfx2rc`）与异常提交统一在 WB**；`cfx2rd` 读在 ID/EX（核已寄存地址同拍组合读，结果捕获到核寄存器）。
- **D4 目标口径**（`ADR-0069` D4，2026-12-14 修订）：**100 MHz 不作目标、50 MHz 不作退化目标**；结构判据 = 跨模块/长组合锥寄存或 MCP；频率实测只记录。
- **D5 首期范围**（`ADR-0069` D5）：只 Tiny（无 cache / 无 MMU，SRAM 主存），**含 FPU**；周期与参数标定仍仅面向 Tiny，Kaiwu-Vast 接入（VM/TLB/PTW、I/D L1 cache）见附录 F，无 Vast 周期实测。

### 1.2 流水线骨架

五个功能段与前端子结构：

```
                  Frontend（s0 / s1 / s2 + fq）              ┌──────┐   ┌────┐   ┌────┐   ┌─────┐   ┌────┐
  reset/redirect ─▶ s0 ──▶ [s1] ──▶ [s2] ──▶ [fq 切字/大端] ─▶│ IBuf │──▶│ ID │──▶│ EX │──▶│ MEM │──▶│ WB │──▶ 提交/写口
  (WB/MEM)         取指请求   请求寄存   响应寄存   响应队列/重排   └──────┘   └────┘   └────┘   └─────┘   └────┘
                                                              │      │     │        │        │         │
                                                              │      │   读口/前推  单级组合  访存/迭代  唯一提交点
                                                              │      │   冒险/第三源  EX→MEM   异常检测   Gewu 提交/更新
```

- **功能段**：`Frontend(s0/s1/s2 + fq)` → `IBuf` → `ID` → `EX` → `MEM` → `WB`。**ID 单拍**（取消旧 ID1/ID2 两拍机制）；除第三源显式读拍（1 拍 stall）外，单条指令在 ID 只占 1 拍；**所有指令**（含分支、NOP、异常/中断入口）都经 `EX→MEM→WB` 寄存边界（不存在跳过 MEM 的直通路径）。
- **寄存器边界（全部）**：
  1. 前端内部：`s1` 请求寄存器（`s1_valid/s1_ip` 等）、`s2` 响应寄存器（`s2_valid/s2_pc/响应/错误`）、`fq` 响应队列（`ShiftQueue` 存储 + 指针）、`IBuf` 指令队列（入口条目 `{ip, inst, exc}`）。
  2. 级间：`id2ex`、`ex2mem`、`mem2wb` 三组寄存器总线。
  3. 写回与多周期：统一写回队列 / 写口缓冲 `wbq`（条目寄存器化，WB 写口唯一来源）；MDU 结果队列入口寄存；WB 提交到寄存器堆/RAS/ip 的输出整寄存，Gewu 走复用接口（组合读/寄存提交/寄存输出）。
  4. Gewu 端口：单 `addr` 端口分级仲裁（ID/EX cfx 读、WB 的 `cfx2rc`/异常/`escape` 写），核侧同拍冲突 stall/排序；读为核已寄存 `addr` 的同拍组合读，结果捕获到核寄存器；`excp`/`escape`/`redirect`/`intr` 按 Gewu 寄存提交/输出协议，长路径与内部操作由 Gewu 内部 MCP/寄存承担。
- **ID 显式第三源读拍（1A）**：`cs.*`（3 个 `rd` 源）与 FMA（3 个 `rf` 源）超出 2 读预算 ⇒ 该指令在 ID **stall 1 拍**，在第二拍显式读第三源；**删除 `second` 重放机制**（不重放第一拍、不扩寄存器堆读口）。其余指令 ID 单拍。
- **三档前推与显式冒险**：三档前推 `EX/MEM/WB → ID` + ID 显式 `id_ex` / `id_mem` / `id_wb` 冒险 + scoreboard 置位在 WB（§5.1）；`EX/MEM/WB` 结果只对**单结果指令**直接前推。
- **立即数与合法性**：**立即数生成在 EX**（`ImmGen`）；**ILLI 合法性在 ID 用指令位/译码字段判定**（不依赖 EX 的 `ImmGen` 输出，含合法性所需的立即数字段位）。
- **控制转移**：**EX 计算条件与目标**，结果寄存进 `ex2mem`，**由 MEM 发起重定向**（`ret` 的 MemRAS 目标在 MEM 读出，见 §2.4）；重定向只冲年轻指令。
- **异常**：只在 ID/EX/MEM/WB **检测**，**统一在 WB 提交**（携带候选逐级寄存，不在 MEM 成架构写）。
- **Gewu**：wuqing/wuming 复用同一 `GewuFile` 简单一致接口（读组合读、写 `wEn`/`wdata` 提交拍输入、单 `addr` 端口分级仲裁）；长操作与内部以 MCP/寄存承担；`excp`/`escape`/`redirect`/`intr` 按 Gewu 寄存提交/输出协议，核以 holding/边界状态等待（`excp`/`escape` 事件脉冲在 WB 提交点发出，`redirect.valid` 寄存输出）；Gewu 架构写（`trap`/`escape` 帧、`cfx2rc`）与异常/异步进入均在 WB 提交。
- **允许的跨级组合直通（穷举；其余跨级路径一律寄存或 MCP）**：
  1. `EX/MEM/WB` 已寄存结果与同拍 WB 排空值 → ID 前推 mux → `id2ex` 寄存器：三档前推的源选择，终点为寄存器，选择扇入按源数有界。
  2. `MEM` 控制转移判定/目标（来自 `ex2mem` 寄存）→ Frontend 的 `s0`/游标重载 mux：单层 mux 进入前端游标寄存器；重定向惩罚计入实测。
  3. `WB` 提交判定（异常/中断/escape 的提交寄存器输出）→ Frontend/IBuf/ID/EX/MEM 的 flush/kill 控制与 wbq 的 seq 过滤：控制广播，不带架构数据；只杀年轻，不冲老条目。
  4. ID/scoreboard/MCP 等待 → 上游 ready/stall 控制线：纯控制信号，数据路径仍在边界寄存器。
  5. `wbq` 队头（寄存器）→ WB 写口与 WB→ID 排空前推：单层选择，终点为寄存器堆写口或 `id2ex`。
  6. SRAM 取指/访存响应 → `s2` / MEM 响应寄存器：响应必须先入寄存器/队列，不得直通 ID/WB；MEM 辅助读口响应同样捕获到 MEM 寄存器后再供分类/打包/`resBuf` 写。
  7. 复用 `GewuFile` 简单一致接口：核已寄存 address（ID 读为 IBuf 队头寄存器经组合译码、WB 写为 `cur` 寄存器）的同拍组合读（终点核寄存器）允许；长操作由 Gewu 内部 MCP/寄存承担；`excp`/`escape`/`redirect`/`intr` 按 Gewu 寄存提交/输出协议，核以 holding/边界状态等待，不假设同拍返回。
  8. 各级异常检测 → 下一级级间寄存器（`id2ex`/`ex2mem`/`mem2wb`）：只携带候选，WB 之前不形成提交/重定向。

### 1.3 参数表（wuqing generator）

结构参数（保留；值为当前规格口径）：

| 参数 | 值/口径 | 作用 / 扩容口径 |
|---|---|---|
| `issueWidth` | 1 | 每拍发射指令数；扩 2/4 时同步扩 ID 读口组数与 IBuf 出队宽度（`ADR-0069` D2） |
| `bpEnable` | false | 初版关分支预测器；RAS 仍是**架构状态**，与预测器无关 |
| `fetchBeats` | 8 | wuqing 自身 outstanding fetch slot 数（`require(fetchBeats>=2)`），覆盖 SRAM 4 拍延迟，最多同时在飞 `fetchBeats` 个 beat；**不同源（未对齐登记）**：现场契约 `sdd/data/wuming-cycles.yaml` `memory_system.fetch_beats=1` 属 wuming 去切段后直接取指口径，Rocket `Frontend.scala` 没有 `fetch_beats` 这个核内参数；wuqing 用自身 outstanding slot 结构参数，不作门控通过依据 |
| `beatBytes` | 8 | 取指/访存总线 beat 宽度（同源 S10；与契约 `memory_system.beat_bytes=8` 同值） |
| `sramLatency` | 4 | SRAM 往返拍数（同源 S8；与契约 `memory_system.mem_latency=4` 同值；由前端 s1/s2 与响应队列吸收，不强行等于某级拍数） |
| `xbarLatency` | 4 | 互连三档延迟参数；**不同源（未对齐登记）**：历史契约 `sdd/data/wuming-cycles.yaml` `memory_system.xbar_latency=2` 是 gem5 Minor `NoncoherentXBar` 内存系统建模的保留来源值（gem5 现用显式常量 2）；Rocket 没有这个核内参数；wuqing RTL 当前未使用该值（仅参数 dump 打印），不作门控通过依据 |
| `wbqDepth` | 4 | 写回队列深度；`sbEntries = wbqDepth` |
| `rasDepth` | 63 | RegRAS 槽数（`ra1`–`ra63`，`sdd/spec/SimRISC-00 §2.4`） |
| `bpEnable` 之外的前端结构 | s0/s1/s2 + fq + IBuf | 见 §2.1；级间寄存器固定为 `id2ex`/`ex2mem`/`mem2wb` |

**废弃参数（仅历史说明）**：`idSecondCycle`、`wbSecondCycle` 已废弃，不再作为现行参数或配置开关；ID 单拍（第三源显式读拍除外），WB 不再需要第二拍占位。

**周期类参数（新结构实测重标，初值 = 参数/elaboration 打印；新实测与偏置见 `docs/core-wuqing-cycle-model.md`，§6.3 为摘要）**：

| 参数 | 初值 | 新结构实测与口径 |
|---|---|---|
| `mulLatency` / `divLatency` | 9 / 67 | 单元内部延迟不变；S13/S14 新实测 `first_write` 最小 13 / 71（偏置 +4：WB 单一提交 + wbq push/drain）；窄 `div` 8/16/32 位 15/23/39 |
| `fpDivLatency` / `fmaLatency` | (32, 61) / 13 | S15/S16 新实测 (34, 63) / 15（偏置 +2） |
| `fpAddMulLatency`（`WuqingMdu` 源码常量） | 9 | S16b 新实测 `first_write` 最小 11、latency 中位 13（偏置 +2；参数 = wuming B4 7 + wuqing 发射到结果寄存偏置 2） |
| `cfxLatency` | 12 | S17 新实测 `cfx2rd` `gap` 中位 12（`first_write` min 4/中位 11）；生产 Tiny 无异步源；含单 `addr` 端口仲裁/在途写 stall |
| `ldLatency` | 10 | S12 新实测 `ld.*` 逐样本 `first_write` 中位 10（46,593 样本，min 9；窄 `ld.*` 中位 12；`ld.o rb` 长上下文 18） |
| `blockModel` | (1, 6, 3) | S18 MEM 迭代器新模型 `1×N + 6×beats + 3`（8 B beat；窄元素按起址相位打包）；`ldm` 加 1 拍结果 push 偏置 |
| `redirectPenalty` | 12 | S5 新实测控制转移重定向 issue gap 中位 12（`br.*` 12、`jump` 14、`call` 13、`ret` 15）；同步异常/`escape` 另见 §5.5.1 与 `docs/core-wuqing-cycle-model.md`（§6.3 摘要） |
| `wbToIdBypass` / 三档前推延迟 | 1 | S6/S7 新实测：WB 路径依赖在写口排空后 1 拍发射；EX/MEM 前推依赖最小 issue gap 1 拍 |

> 历史参数初值与实测记录（旧 S12–S18/S5–S7）一律保留在 §6.4「历史记录」，只保留事实，不作门控/目标/判据。

## 2. 逐级划分

命名约定：`id2ex_*`/`ex2mem_*`/`mem2wb_*` 为级间总线寄存器；`ip` 为架构指令指针（= `rb0` 的读出内容，`sdd/spec/SimRISC-00 §2.2`）；每级入口/出口均为寄存器边界。

### 2.1 Frontend（`s0/s1/s2 + fq`）

- **结构**：
  - **s0（取指请求生成）**：持有取指游标，从 `resetVector`/重定向目标/顺序 `+4` 选择地址，向 SRAM 主存发 `beatBytes` 取指请求；无架构 IP 寄存器（架构 IP 随指令携带，W5）。`s0_valid` 表示可发请求（受 fq/IBuf 空间与 redirect/drain 反压）。
  - **s1（请求寄存）**：寄存请求地址/控制（`s1_ip`、`s1_valid`），隔离 s0 选择与上游请求发出。
  - **s2（响应寄存）**：寄存 SRAM 响应（`s2_ip`、数据、denied/corrupt 错误、`s2_valid`）；**不兼做切字/大端重排**。Tiny 无 ICache/TLB，s2 不查 TLB/cache；SRAM 4 拍响应由 outstanding slot 表 + source tag + `fq` 队列吸收（可同时在飞 `fetchBeats` 个 beat，响应按 tag 落槽，非顺序返回不乱序）。Kaiwu-Vast 的核内窗口直取/内存窗口 PTW+I-cache 分支见附录 F（`WuqingVastFetch`），不改变本节 Tiny 结构。
  - **fq（响应队列 + 切字/大端重排）**：响应队列（ShiftQueue 形态）保存 fetch beat；在队头按 `ip[2:0]` 选出 32 位指令字并完成**大端**字节重排（`sdd/spec/SimRISC-00 §3`：`bits[31:24]` 在最低地址），同时做 4 字节对齐检查（`ip[1:0] ≠ 0` ⇒ IALIGN）。**原 F2（s2）不再兼做切字职责**。
  - **IBuf**：位于 fq 之后、ID 之前的指令队列（每拍向 ID 供 1 条，`issueWidth=1`）；入口条目 `{ip, inst, exc}`；吸收取指抖动与 ID stall 反压；redirect 时清空。
- **入口/出口寄存器**：入口 = `ip` 游标（来自 WB/MEM 重定向或 `resetVector`/顺序推进）；出口 = `IBuf` 队头条目 `{ib_head_ip, ib_head_inst, ib_head_exc}`。
- **控制与 stall/flush/redirect**：
  - stall：`fq` 满反压 s2/s1/s0；`IBuf` 满反压 fq；ID stall 向上反压。
  - redirect/flush：控制转移重定向来自 **MEM**；异常/escape/异步中断重定向来自 **WB**；WB（更老）优先于 MEM。重定向清 `s1/s2/fq/IBuf` 的年轻条目、重载游标，并丢弃重定向前仍在飞的取指响应（按请求 tag drain，不重用未落地 slot）；`s0_valid` 受 `drain === 0` 门控，在飞旧响应未全部回收前不得发新请求（RTL 断言钉住）。
  - fetch 例外：`ip[1:0] ≠ 0` ⇒ IALIGN；总线 denied/corrupt ⇒ 作为取指候选随指令条目携带，由 ID/EX/MEM 检测、**在 WB 提交**。
- **与 Rocket 对应**：Rocket `Frontend` 的 `s0/s1/s2` + `fq`（ShiftQueue）取指流水与响应队列；Rocket 在 s1/s2 做 TLB/ICache 查询与预测器查询，wuqing 的 Tiny 无 cache/TLB，s1/s2 只做请求/响应寄存与错误登记；切字/大端重排放在 fq（DADAO 32 位指令 + 大端），IBuf 对应 Rocket `IBuf` 的「取指响应 → 指令缓冲」解耦角色（Rocket 的提取偏置/移位逻辑由 fq 承担）。

### 2.2 IBuf

- **职责**：吸收 fq 与 ID 之间的速率差，保存已切字/重排的指令条目并每拍向 ID 供 1 条（单发射）。
- **入口寄存器**：`fq` 输出条目 `{ip, inst, exc}`。
- **出口寄存器**：`IBuf` 队头 `{ib_head_ip, ib_head_inst, ib_head_exc}`。
- **控制信号**：`ib_full`（反压 fq）、`ib_empty`（ID 无输入）、`flush_all`（重定向清年轻条目；只清未进入 ID 的年轻指令）。
- **对应**：Rocket `IBuf` 的指令缓冲/1 条每拍供给语义（`require(decodeWidth == 1)` 与 `issueWidth=1` 同口径）；不做切字/重排（归 fq）。

### 2.3 ID（译码 + 寄存器读 + 冒险判定，单拍）

- **职责**：
  1. **译码**：`opc`（8 位）+ 可能的 `opx`（`ha`）→ 控制包 `ctrl`（ALU 操作码、位宽、符号性、8 种条件码、目的组/目的数、写使能、访存尺寸、控制转移类型、cfx 类别）；FP 形式译码在 ID 完成并随 `id2ex.fpInfo` 寄存。
  2. **ILLI 合法性**：`WuqingLaw` 等价逻辑在 ID 完成，只读**指令位/译码字段**（含合法性所需的立即数字段位），不依赖 EX 的 `ImmGen` 结果；随 `id2ex.lawIll` 寄存。**立即数生成在 EX**，ID 不生成执行用立即数值。
  3. **寄存器读**：四组按端口预算（`rd`/`rb`/`rf` 各 2 读、`ra` 1 读）；`rd0` 读 0、`rb0` 读**本条指令自己的 `id_ip`**（不是现场取指游标）、`rf0` 读 FCSR（`sdd/spec/SimRISC-00 §2.3.1`）、`ra0` 读出合成值 `RACNT‖MRPTR`（`sdd/spec/SimRISC-00 §2.4`）。
  4. **三档前推源收集**：从 EX/MEM/WB 的单结果与同拍 WB 写口排空值选择源（§5.1）；源选择优先级按程序序从年轻到老（EX > MEM > WB > 寄存器堆/特殊 0 号），只前推单结果指令；多目的与 MDU 结果不从此三档直接前推，走 WB 写口排空/WB→ID 前推或由 scoreboard 挡。
  5. **显式冒险判定**：检查 `id_ex` / `id_mem` / `id_wb` 的目的寄存器（RAW/WAW、load-use、FCSR、RA 等不可前推情形）与 scoreboard 忙位；命中且不可前推 ⇒ `id_stall`。
  6. **显式第三源读拍（1A）**：`cs.*`（3 个 `rd` 源）与 FMA（3 个 `rf` 源）在首拍读前两源并锁存控制/源值后，**stall 1 拍**在下一拍显式读第三源；**删除 `second` 重放机制**（不重放首拍、不扩 RF 读口）。第三源读拍由指令译码类别触发，不依赖冒险条件；其他指令 ID 单拍。
  7. **cfx2rd 读（复用 `GewuFile` 组合读）**：`cfx2rd` 的读地址由 `IBuf` 队头寄存器条目的指令字段经 ID 译码组合产生、驱动 Gewu `addr`（IBuf 队头即寄存源，无独立 ID 地址寄存器），同拍组合读 `rdata`/`readOk`/`writeOk`/`permDenied` 并捕获到 `id2ex` 核寄存器（终点核寄存器），结果随 `id2ex` 进入 EX/后续级；单 `addr` 端口与 WB 提交写冲突时在核侧 stall/排序，不新增 Gewu 端口。`cfx2rc`/`trap`/`escape` 的写数据/事件不在 ID 写 Gewu，由 EX/MEM 收集、WB 提交（`wEn`/`wdata` 提交拍输入）。
- **入口寄存器**：`ib_head_*`。
- **出口寄存器 `id2ex_*`**：`ip`、`inst`/`ctrl`、`fpInfo`、`srcA`、`srcB`、`srcC`（第三源，显式读拍捕获）、`dst[]`、`dst_grp`、`wb_cnt`、`exc_pre`（取指侧例外候选）、`law_ill`、`seq`（程序序 tag）、`cfx2rd` 读结果/权限（同拍组合读捕获到核寄存器后有效）。
- **控制信号**：`id_stall`（冒险 / scoreboard / 第三源读拍 / cfx 读捕获或单 `addr` 端口冲突等待 / 下游反压）、`flush_all`（重定向）；无 ID 第二拍，无 `second` 重放状态。
- **DADAO 要点**：`rb0` 作为当前指令地址必须随流水线携带（`id_ip`），不得读现场取指游标；`ra` 读的是已提交 RAS 架构状态，若有更老 RAS 更新未提交则按 §5.7 显式 stall。
- **与 Rocket 对应**：Rocket decode 级（`Decode`/`id_*`）的译码 + 读口 + `bypass_sources` + `id_ex/id_mem/id_wb` 冒险 + scoreboard 查询；Rocket 在 EX 做 `ImmGen`/操作数选择，wuqing 同样把立即数生成放 EX；DADAO 独有的第三源显式读拍与四组特殊 0 号/RA 语义为结构差异。

### 2.4 EX（执行，单级组合）

- **职责**：
  1. **立即数生成**：`ImmGen`（6 位分片重组 + 左移 2：`imms12`=`hc‖hd`、`imms18/immu18`=`hb‖hc‖hd`、`imms24`=`ha‖hb‖hc‖hd`、`immu6`=`hd`、`immu16`=`hb[3:0]‖hc‖hd`；`SimRISC-00 §3.1`、`SimRISC-06`、`SimRISC-03`）。
  2. **整数运算**：64 位加/减（`bbd`/`dbb`/`rrrr` 双结果）、逻辑、比较、移位/轮转/位操作、扩展。
  3. **地址生成**：`rb[47:0] + imms12`（访存基址取低 48 位，`ADR-0012` D8.7）；块形式地址/计数。
  4. **控制转移目标与条件**：`ip + (imms18<<2)`、`rbHA + rdHB + (imms12<<2)`，结果整 64 位写 `rb0`（提交时）、取 `rb0[47:0]` 作下一条地址（`sdd/spec/SimRISC-06`、`ADR-0012` D8.3）；8 种条件按数据值判定（无标志寄存器，`sdd/spec/SimRISC-00 §3.2`）。控制转移结果寄存到 `ex2mem`，**由 MEM 发起重定向**（EX 不直接 redirect；`ret` 的 MemRAS 目标在 MEM 读出）。
  5. **RAS 判定**：`call`/`ret` 的 C1–C3b / D1–D4b 合法性与压/弹类型判定（`sdd/spec/SimRISC-00 §2.4.1–2.4.2`），判定通过后产生 `rasOp` 随流水到 WB，由 WB 提交更新；EX 不写 RA。
  6. **MALIGN 与例外检测**：MALIGN（唯一吃操作数地址的例外检查）；`cfx2rd` 的权限/寄存器合法性结果选择；检测到的例外候选寄存到 `ex2mem`，**提交在 WB**。
  7. **MDU 发射**：`mul`/`div`/`fp`/`fpSlow`/FMA 经 request/ready 握手发射到统一写回队列/MDU（§5.3）；架构退休与 FCSR 副作用在 WB 提交。**MDU 发射判定与单元启动分拍**：发射握手拍在 `WuqingMdu` 捕获请求镜像 `busR` 与启动脉冲 `launchR`（寄存边界），下一拍从寄存镜像驱动 `imul`/`idiv`/`fpAdd`/`fpMul`/`fpFma`/`fpSlow` 的 `start`/操作数；单元内部延迟结构不变。
  8. **不做架构写**：EX 不写寄存器堆、RAS、ip、FCSR、Gewu。
- **入口寄存器**：`id2ex_*`（含 `law_ill`、`fp_info`、`srcC`、`seq`）。
- **出口寄存器 `ex2mem_*`**：`ip`、`seq`、`res`（单结果）、`dst[]`、`dst_grp`、`wb_cnt`、`mem_req{en,we,size,addr[47:0],st_data}`、控制转移 `{taken, target, is_ctrl}`、`ras_op`、`mdu_issue/tag`、`exc`（候选与优先级输入）、`cfx_cmd`/`cfx_*`（供 MEM 检测、WB 提交）、`fp_info`、`inst`/`ctrl`。
- **控制信号**：`ex_stall`（下游反压 / MDU 发射握手未就绪 / 结构与资源互锁）、`flush_all`（只由更老重定向/提交杀年轻；WB 优先于 MEM）。EX 自身不产生 redirect。
- **DADAO 要点**：源头读值已在 ID 捕获并经前推选择（`sdd/spec/SimRISC-04`「硬件先读全部源操作数再写结果」）；`rrrr` 双目的与源同寄存器时行为由 ID 捕获确定。
- **与 Rocket 对应**：Rocket execute 级（`ex_reg_*`）的 ALU/AGU/分支解析/例外候选生成；Rocket 的 `ImmGen` 与操作数 mux 在 EX 同构；Rocket `MulDiv`/FPU 改为 DADAO 多周期单元经统一写回队列；Rocket 支路在 MEM 重定向同构。

### 2.5 MEM（访存、迭代与异常传递）

- **职责**：
  1. **单次访存**（Rocket 式单次访存级）：`ld.*`/`st.*` 一次 SRAM 请求/响应（`sramLatency=4`，响应入寄存器）；按**大端**做字节车道选择与拼接；对齐检查失败 ⇒ MALIGN 候选；`lr`/`sc` 的「重读—比较—写」在同一条指令内完成（保留项 `resv{addr,width}` 1 条，单 hart，`ADR-0054` D1/D2）；`sc` 状态写回目的；`fence` 在 Tiny 作为**访存排空屏障**（等更老 store 完成、在飞访存清空、更老 wbq 条目排空；无 `fence.i`/`sfence` cache/TLB 语义）。
  2. **独立迭代器子块**：`ldm`/`stm` 多元素、块复制（`rd2rd`/`rb2rb`/`rf2rf`）、分类（`ftcls`/`focls`）由**独立子块**维护迭代状态（元素序号/beat）；每拍 1 元素或 1 beat，结果/写口条目按序送交 WB/WB 写口缓冲；**部分生效不造回滚**（`DADAO-12`）。迭代器与单次访存共享 SRAM 端口并仲裁，迭代期间该指令停留在 MEM。
  3. **异常检测与向 WB 传递**：MEM 只检测/收集例外候选与 Gewu 事件所需的寄存器信息（地址/权限/帧数据/escape 意图/`cfx2rc` 写数据），随 `mem2wb` **传递给 WB**；**MEM 不做 Gewu 架构写**——`trap`/`escape` 帧写与 `cfx2rc` 写 Gewu 一律在 WB 提交（§5.5/§8）。
  4. **`ret` MemRAS 目标处理（DADAO 语义，位置写清）**：EX 判定 `ret` 合法性与类型并产生 `rasOp`；当 `ret` 走 MemRAS（`MRPTR != 0` 且需读 MemRAS 条目，含 D4b 条目读取与递归计数判定）时，MemRAS 条目的**内存读取在 MEM 单次访存通路完成**，返回目标/计数在该处形成并寄存到 `mem2wb`；**控制转移重定向仍由 MEM 发起**（目标已在 MEM 得到，`ret` 的 RegRAS 目标已在 EX 算好随 `ex2mem` 带入）；RAS 架构状态（`RACNT`/`MRPTR`/条目）的提交更新在 WB。MemRAS 内存异常精确（压栈/弹栈未修改、IP 指回该 `ret`），异常候选交 WB 提交。
  5. **控制转移重定向**：MEM 依据 `ex2mem` 中已寄存的控制转移结果（EX 条件/目标）驱 `redirect` 到 Frontend；不成立的分支无重定向；重定向只杀年轻，老指令继续到 WB 提交；WB 提交的重定向优先于 MEM（WB 更老）。
- **入口寄存器**：`ex2mem_*`。
- **出口寄存器 `mem2wb_*`**：`ip`、`seq`、`wdata`、`dst[]`、`dst_grp`、`wb_en`、`exc`（候选/原因）、`cfx_commit`（`trap`/`escape`/`cfx2rc` 事件载荷）、`ras_op`、`next_ip`（控制转移目标/顺序）、`store_done`、`fence_done`。
- **控制信号**：`mem_stall`（SRAM 未响应 / 迭代器未完成 / fence 排空未完成）、`flush_all`（只杀年轻）、`redirect`（控制转移，来自 MEM；WB 提交重定向优先）。MEM 的例外检测结果不直接触发提交/杀停，登记随 `mem2wb` 去 WB。
- **DADAO 要点**：Tiny **无 cache / 无 PTW / 无 TLB**（`sdd/data/machine.yaml`：`tiny.capabilities.ptw=false`、`cache=false`），MEM 直连 SRAM：8 KiB BootROM + 256 KiB 主存 + 8 KiB hmon；`ldm`/`stm` 窄元素打包：按 8 B beat 打包/拆包迭代（每 beat 一次 SRAM 往返，`beats` 含起址相位；S18 模型 `1×N + 6×beats + 3` 见 `docs/core-wuqing-cycle-model.md`（§6.3 摘要/§7），实现回填见附录 C）。Kaiwu-Vast 的 MEM 经 PTW/TLB 与 D-cache 或直接物理 beat（§0、附录 F），拍数未测。
- **与 Rocket 对应**：Rocket memory 级（`mem_reg_*`）的单次访存/对齐/分支重定向与例外候选；Rocket 的 DCache/AMO/TLB 在 Tiny 下删除，换 SRAM 直连 + `lr`/`sc` + 多元素/块复制/分类独立迭代器；Rocket 的异常最终在 WB 提交，wuqing 同构且强化为所有 Gewu 架构写也在 WB。

### 2.6 WB（唯一提交/退休点）

- **职责（按程序序，唯一提交/退休点）**：
  1. **提交判定**：接收 `mem2wb` 指令记录与统一写回队列结果；按程序序决定是否提交（例外/中断/escape 等待处理、MDU 结果等待、fence 排空等待、Gewu 寄存提交/`redirect` 等待均使其 stall；无异常/无阻塞才退休）。
  2. **写口仲裁与 wbq**：`rd`/`rb`/`rf`/`ra` **每 bank 每拍 1 写**（端口结论）；**`wbq` 只作 WB 写口缓冲，不是提交点**；WB 写口只从 `wbq` 队头取条目落地；一条指令可能产生多目的（`rrrr` 2 个、`ldm` N 个、`ra2rd`/`rd2ra` 块写 N 个），在 WB 提交时按定义顺序拆成写口条目进入 wbq，摊成多拍落地。
  3. **特殊 0 号 / lane / `rf0` 读改写**：`rd0` 丢弃；`rb0` 不可作显式目的（由 `ip` 更新另路驱动）；`rf0` **掩码写**（只更 `[33:32]`/`[4:0]`，`sdd/spec/SimRISC-00 §2.3.1`）；`set.w`/`or.w`/`andn.w` 的 16 位 lane 读改写（`sdd/spec/SimRISC-03`）；窄 `ld.t/w/b` 与 `lr` 按 lane 掩码合并旧值。读改写（RMW）在 WB 写口按当前架构值（已按 FIFO 应用更老写）完成，保证写顺序（§5.2）。
  4. **RAS 更新**：`call`/`ret`/spill/fold/setTop 的 `rasOp` 在 WB 提交更新 RegRAS（63 槽环形缓冲 + 隐藏基准、`ra` 1R1W）与 `RACNT`/`MRPTR`（`sdd/spec/SimRISC-00 §2.4.3`、`ADR-0012` D7 第 5 条）；MemRAS 内存访问的数值效果在 MEM 完成，RAS 指针/计数/条目提交在 WB；`ra0` 访问按 §2.3 合成。
  5. **`ip` 更新与重定向**：提交时更新架构 `ip`（顺序 `ip+4` 或控制转移目标 64 位值）；控制转移重定向已由 MEM 发起，WB 提交确认；异常/escape/异步中断的 `redirect` 与 flush 在 WB 提交后发出。
  6. **Gewu 提交/寄存协议**：所有 Gewu 架构写（`trap` 帧、`escape` 帧/出口意图、`cfx2rc` 写）与异常提交经单 `addr` 端口/事件输入在 WB 完成；`excp`/`escape` 在 WB 提交点发事件脉冲，Gewu 寄存接受、下一拍提交帧/计数并寄存输出 `redirect.valid/target/cause`；核随后进入 holding/等待状态（照 wuming `sRedir`），以 `gewu.io.redirect.valid` 为重定向输出驱动 PC/flush，不在核内自算向量/帧（`ADR-0053` D4）；等待期 `wb_stall`，不得提前改架构状态。异步进入走 `intr.valid`/`intr.ack` 协议（§5.5.2）。
  7. **MDU 退休与 FCSR 副作用**：MDU 指令结果由统一写回队列送到 WB；其**架构退休/副作用统一在 WB commit 时发生**（单元完成时不直接成架构写）。FP 结果提交时把累计 `fflags` OR 进 FCSR sticky `[4:0]`（仅非丢弃提交执行）；普通 `rf0` 写按掩码提交（§5.3）。
  8. **scoreboard 置位/清位边界**：scoreboard 忙位在 **WB 提交**置位（对尚未落地/需排空的写目的，含多目的排空与已退休但写口未落地的目的），在对应写口条目**排空**时清位；被重定向杀死的年轻指令清自身忙位；更老条目忙位永不因年轻重定向清；同拍 WB 排空值经 WB→ID 前推可直接供给 ID。
- **入口寄存器**：`mem2wb_*` + 统一写回队列/`wbq` 条目 + Gewu 寄存输出（`redirect.valid/target/cause`、`intr.valid/vector`）捕获寄存。
- **出口寄存器**：写口 `{grp, idx, en, data, lane_mask}`（寄存后落寄存器堆/RAS）；`ip`（架构）；提交事件（Gewu `excp`/`escape`/`intr.ack` 事件脉冲与单 `addr` 写）；`redirect`/`flush` 输出。
- **控制信号**：`wb_stall`（Gewu 寄存提交/`redirect` 等待未完成 / 写口冲突 / wbq 满 / MDU 未完成 / fence 未排空 / RA 冲突）、`wb_commit`、`redirect`、`flush_all`。
- **DADAO 要点**：**写回队列是必需的**（多目的摊拍）；与 wuming 形态等价但由队列承担，而非 FSM 状态；WB 是唯一退休点，wbq 不作为提交点。
- **与 Rocket 对应**：Rocket writeback 级（`wb_reg_*`）的写回与 `take_pc_wb`（异常/CSR 重定向）；Rocket 在 WB 设置 scoreboard（`sboard.set`）并处理 CSRFile；wuqing 同构，但写回队列、RAS 架构状态、Gewu 寄存提交/`redirect` 等待（照 wuming `sRedir`）与全部 Gewu 架构写在 WB 是 DADAO 差异。

## 3. DADAO 差异清单（相对 Rocket，逐条溯源）

> 每条给出「语义来源」（`sdd/spec/` / `sdd/data/` / ADR）与「wuqing 结构影响」。**结构差异 ≠ 语义变更**：wuqing 不新增语义（`ADR-0069` 不变项）。

| ID | 差异 | 语义来源 | wuqing 结构影响 |
|---|---|---|---|
| W1 | 四组寄存器各 64×64 位，`rd`/`rb`/`rf` 为 **2R1W**、`ra` 为 **1R1W** | `sdd/spec/SimRISC-00 §2`；端口结论 | ID 读口按组独立；超预算按 +1 拍串行：`cs.*`（3 rd 读）、`rrrr` 双写、FMA（3 rf 读）。**第三源显式读拍（ID stall 1 拍）**，删除 `second` 重放，不扩读口；三档前推 EX/MEM/WB→ID 覆盖单结果 |
| W2 | `rd0` 恒 0 且写丢弃；`rb0` 只读 = IP；`rf0` = FCSR（掩码写 / sticky / ft 结果只写低 32 位）；`ra0` = `RACNT‖MRPTR` 合成 | `sdd/spec/SimRISC-00 §2.1–2.4`、`§2.3.1` | 四组各一个特殊 0 号旁路；`rf0` 与 `set.w`/窄 load 走 **WB 写口读改写**（FIFO 顺序保证旧值）；`ft` 窄写只改低 32 位（`SimRISC-07`） |
| W3 | `rrrr` 双目的：`rdHA` 高 64 / `rdHB` 低 64，二者不得同为 `rd0` 或同一寄存器 | `sdd/spec/SimRISC-04 §1.1/§1.4/§1.5` | EX 出双结果；WB 提交后拆 2 条写口条目经 wbq 排空（占 2 拍）；ID 用指令位判定 `rdHA==rdHB` ⇒ ILLI |
| W4 | `ldm`/`stm` 多元素：`{rdHA:rdHA+immu6-1}`，`immu6 ∈ 1..63`，`immu6=0` ⇒ ILLI | `sdd/spec/SimRISC-01 §1` | 最坏 63 个目的 ⇒ wbq 写口缓冲必需；MEM 独立迭代器子块每拍 1 元素/beat；多元素部分生效不造回滚（`DADAO-12`）；周期模型见 `docs/core-wuqing-cycle-model.md`（§7 S18） |
| W5 | **IP = 当前指令**：`rb0` 读出「正在执行的指令地址」，控制转移把 64 位结果写回 `rb0` 并取低 48 位作下一条地址；顺序 = `ip + 4`，无 ±4 偏置 | `sdd/spec/SimRISC-00 §2.2`；`sdd/spec/SimRISC-06` 首段；`ADR-0012` D8.3/D8.7 | `rb0` 由流水线携带的 `ip` 字段提供（非现场 PC 寄存器）；控制转移目标在 EX 算、**MEM 重定向**；架构 `ip` 更新在 WB 提交 |
| W6 | 取指/访存**大端**；指令恒 32 位、4 字节对齐（`ip[1:0]≠0` ⇒ IALIGN） | `sdd/spec/SimRISC-00 §3`；`sdd/spec/DADAO-21`（ABI 端序） | **fq** 做切字/大端重排（s2 不做切字）；MEM 按大端车道拼接；对齐例外候选检测后交 WB 提交 |
| W7 | 立即数**分片**：`imms12`/`imms18`/`immu18`/`imms24`/`immu6`/`immu16`（4+6+6）散在 `ha/hb/hc/hd` | `sdd/spec/SimRISC-00 §3.1`；`sdd/spec/SimRISC-03`（`rwii`） | **立即数生成在 EX**（独立组合在 EX 级内）；ILLI 合法性在 ID 用指令位/译码字段判；`set.w`/`or.w`/`andn.w` 目的兼源 ⇒ WB 写口读改写 |
| W8 | **RAS 是架构状态**：RegRAS 63 槽（`ra1`–`ra63`，`ra63` 为栈顶）+ MemRAS（`ra0.MRPTR`）；实现用**环形缓冲 + 隐藏基准** | `sdd/spec/SimRISC-00 §2.4`、`§2.4.1–2.4.3`；`ADR-0012` D7 第 5 条 | `ra` 组 1R1W + 隐藏 base；**ID 读 `ra`、EX 判 call/ret 合法性、WB 提交更新**；MemRAS 目标在 MEM 读取、重定向由 MEM 发起；不做取指侧预测 RAS，也不使用 BP 的推测 RAS；RA 块写与 RAS 提交显式 stall（§5.7） |
| W9 | Tiny **无 cache / 无 MMU / 无 PTW**，主存 = SRAM（8 KiB BootROM + 256 KiB + 8 KiB hmon）；Kaiwu-Vast 另为 PA RAM 1 GiB + PTW/TLB + 64 KiB/侧 L1 I/D + smon/hmon 各 64 KiB + 7×8 KiB cfx SRAM | `sdd/data/machine.yaml`（`tiny`/`vast.capabilities`、`bootrom`/`ram`/`cfx_sram`）；`ADR-0069` D5 | Frontend/MEM 直连 SRAM；无 I/D cache、无 TLB ⇒ 无 `fence.i`/`sfence` 语义，`fence` 只作排空屏障；SRAM 4 拍响应经 s1/s2 寄存 + slot/fq 队列吸收；访存代价实测见 `docs/core-wuqing-cycle-model.md`（§6.3 摘要）；Vast 接入见附录 F、无周期实测 |
| W10 | 多周期单元集合：整数乘（5 级 DSP48）、除/取余（迭代移位减）、FP 除/开方（`fpSlow`，rounder `split=2`）、FP 加减乘/FMA/转换 | `docs/core-wuming-cycle-model.md §5`；`sdd/spec/SimRISC-07` | EX 发射到**统一写回队列**；**WB 单一退休点**，MDU 架构退休/FCSR 副作用在 WB commit；单元内部延迟结构不变；新结构实测见 `docs/core-wuqing-cycle-model.md`（§7 S13–S16） |
| W11 | 首期**含 FPU**：`rf` 组 + FP 运算单元（含 FMA 三源） | `ADR-0069` D5；`sdd/spec/SimRISC-07`；`docs/core-wuming-cycle-model.md §3` | `rf` 2R1W ⇒ FMA 第三源走 ID 显式读拍（stall 1 拍，删除 `second` 重放）；`rf0` 掩码/`fflags` sticky 在 WB 非丢弃提交执行；`rf0` 作为源（qNaN）与状态寄存器双身份 |
| W12 | `cfx2rd`/`cfx2rc`：数据通路**只连 `rd` 组**；读写不存在/无权限的 cfx 寄存器 ⇒ CFXREG | `sdd/spec/SimRISC-11 §4`；`ADR-0053` D1–D3、D7 | 复用 `GewuFile` 接口：单 `addr` 端口分级仲裁（ID/EX cfx 读、WB 写），读为核已寄存 `addr` 的同拍组合读（`rdata`/`readOk`/`writeOk`/`permDenied` 捕获到核寄存器），冲突核侧 stall/排序；`cfx2rc`/`trap` 帧/`escape` 帧**统一在 WB 提交**；`excp`/`escape` 事件脉冲经 Gewu 寄存提交、`redirect.valid` 寄存输出等待；MEM 只检测/传递；长路径与内部 MCP/寄存（§8） |
| W13 | 原子 `lr`/`sc`：保留粒度 = 精确地址 + 访问宽度；单 hart 不实现「另一 hart 同址 store 清保留」；`lr` 的 `.t`/`.w`/`.b` 只写目的低 32/16/8 位（高位保持） | `sdd/spec/SimRISC-12 §1`；`ADR-0054` D1/D2 | 1 项保留寄存器；`sc` 在 MEM 单次访存内「重读—比较—写」；`lr` 走 WB 写口 lane 写（高位保持）；结果/状态在 WB 提交 |
| W14 | 异步中断边界与 Gewu 状态维护 | `sdd/spec/DADAO-12 §5.2–§5.4` | 只在指令边界（WB）进入；停发射并排空老指令（含 wbq 空、MDU 退休、store 完成）；不 flush/abort wbq；按 `seq` 只杀年轻；`swym` 不取中断；源 pending 只由软件 ack 清；入口走 `intr.valid`/`intr.ack` 寄存协议（边界满足 wbq 排空不变量后 ack，入口帧 ack 后一拍提交，以 `intr.vector` 重定向） |

## 4. 与 Rocket 的对应关系

### 4.1 级映射

| wuqing | Rocket（结构参考） | 对应说明 |
|---|---|---|
| Frontend（`s0/s1/s2 + fq`） | `Frontend`（`s0_valid`/`s1_pc`/`s2_pc` + `fq` ShiftQueue） | Rocket 在 s1/s2 做 TLB/ICache/预测器；wuqing Tiny 无 cache/TLB/预测器，s1/s2 只做请求/响应寄存；fq 做 32 位切字与大端重排（Rocket `IBuf` 的移位提取归 fq） |
| IBuf | `IBuf.scala` | 同为 1 条/拍向 decode 供指令（`require(decodeWidth == 1)`）与反压解耦；wuqing IBuf 保存已切字指令 |
| ID | decode 级（`Decode.scala`、`id_*`） | 译码 + 读口 + 三档前推源收集 + `id_ex/id_mem/id_wb` 冒险 + scoreboard 查询 + ILLI 合法性；第三源显式读拍 1 拍（Rocket 3 源 FMA 有独立端口/互锁，wuqing 不扩读口）；立即数生成不在 ID |
| EX | execute（`ex_reg_*`） | `ImmGen`/ALU/AGU/条件与目标/RAS 合法性/MALIGN/MDU 发射；`MulDiv`/FPU 换 DADAO 单元；不写架构状态；不产生 redirect |
| MEM | memory（`mem_reg_*`） | 单次访存 + 例外检测/传递 + 控制转移重定向；Rocket DCache/AMO/TLB 删除换 SRAM + `lr`/`sc` + 独立迭代器；**不做 Gewu 架构写** |
| WB | writeback（`wb_reg_*`） | 写口 + 唯一提交/退休点（`ip`/RAS/Gewu 寄存提交与 `redirect` 等待/异常/escape/异步进入）；scoreboard 置位在 WB；Rocket `take_pc_wb` 同构 |

### 4.2 保留 / 替换 / 删除 / 不能照搬

- **保留结构**：五功能段划分与级间寄存器；`fetch(s0/s1/s2 + fq) → IBuf → decode` 的解耦；三档前推 `EX/MEM/WB→ID` + 显式 `id_ex/id_mem/id_wb` 冒险 + scoreboard 置位 WB；load-use 互锁；控制转移 EX 算、MEM 重定向；异常检测在各级、提交在 WB；单写口提交（每 bank 1 写）。
- **替换**：`CSRFile` → **Gewu**（cfx 寄存器堆 + 判权/帧，`ADR-0053` D1/D6；wuqing/wuming 复用同一 `GewuFile` 接口：读保持组合读、写 `wEn`/`wdata` 提交拍输入、单 `addr` 端口分级仲裁，`excp`/`escape`/`redirect`/`intr` 寄存提交/输出，长路径与内部 MCP/寄存）；`FPU`（hardfloat）→ 保留算法结构，端口/延迟按 DADAO 口径（W11）；`MulDiv` → `WumingMul`（5 级 DSP48）/`WumingDiv`（迭代移位减）/`fpSlow`（W10），统一写回队列 + WB 退休。
- **删除**：ICache/DCache/PTW/TLB（Tiny 无 cache/MMU，W9）；BTB/预测器与推测 RAS（`bpEnable=false`，W8）；AMO 全套（`AMOALU`）→ 只留 `lr`/`sc` + 1 项保留（W13）；`fence.i`/`sfence` 的 cache/TLB 维护语义 → 只留排空屏障；ID 第二拍（ID1/ID2）与 `second` 重放机制删除。
- **DADAO 特有 / 不能照搬 Rocket 的地方**：
  - 多目的写回队列 wbq（`rrrr` 双目的、`ldm`/块复制 N 目的、RA 块写）——Rocket 每指令最多 1 目的，无此队列；
  - 统一 MDU 写回队列 + WB 单一退休点（Rocket `MulDiv` 在 EX 阻塞/重放）；
  - 显式第三源读拍（Rocket 读口结构不同，不照搬其端口）；
  - WB 写口读改写（`rf0` 掩码、16 位 lane、窄 load 合并）；
  - 32 位指令 + 大端切字/重排（Rocket 小端/可变长，不能照搬）；
  - 四组寄存器 0 号旁路与 `rb0=IP`、`ra` 架构 RAS（Rocket 无 RA 组与 MemRAS）；
  - Gewu 复用接口（组合读 + 寄存提交/`redirect` 等待 + 内部 MCP/寄存）与「Gewu 架构写/异常在 WB 提交」（Rocket CSRFile 在核内可同拍读写）。

## 5. 冒险、前推、scoreboard、wbq、异常与中断

### 5.1 寄存器端口、三档前推与显式冒险

- **读口预算**：`rd`/`rb`/`rf` 各 2 读、`ra` 1 读；`cs.*`（3 rd 源）与 FMA（3 rf 源）**在 ID 显式第三源读拍**（ID stall 1 拍），删除 `second` 重放机制，不扩读口。该 stall 与冒险 stall 独立计入 `id_stall`，不影响其他指令的 ID 单拍。
- **三档前推（EX/MEM/WB → ID）**：ID 源收集对**单结果指令**使用三档前推：年轻到老优先级 EX > MEM > WB > 寄存器堆/0 号旁路；同拍 WB 写口排空值也经 WB→ID 前推（1 拍可见）。前推源只取已经在级间寄存器中的结果值（EX 结果在 `ex2mem`/或 EX 级输出寄存，MEM 结果在 `mem2wb`，WB 结果在写口排空），不跨模块建立额外组合锥。
- **显式冒险**：ID 对以下情形做 `id_ex`/`id_mem`/`id_wb` 明确互锁（不可前推即 stall）：
  - RAW：源命中更老指令目的但该结果不能前推（load-use、MDU、多目的、cfx/RA/CSR/FCSR 等）；
  - WAW：更老未提交指令写同一目的（保证写顺序与程序序一致）；
  - load-use：`ld` 数据到 WB 写口/前推可用前停等；
  - 源为 FCSR（`rf0`）、RA 架构状态（`ra0`/RAS）等特殊状态时按 §5.7 与 scoreboard 规则停等。
- **scoreboard**：忙位表 `sb_busy[grp][idx]`（`sbEntries = wbqDepth`；按 4 bank 分层、每 bank 独立写口，索引一位热码可寄存）；ID 查询三个源，命中忙位且无三档前推/WB→ID 前推 ⇒ `id_stall`。**置位在 WB 提交**：指令在 WB 提交时为尚未落地的写目的置位（多目的排空、MDU 已退休但写口未落地的目的等）；**清位在对应写口条目排空时**；重定向杀死的年轻指令清自身忙位，老条目忙位不受年轻重定向影响（§5.2）。
- **写回顺序**：所有写口写按程序序经 wbq FIFO 落地，每 bank 每拍 1 写；WAW/RAW 由忙位 + `seq` tag 保证旧写先于新写；读改写在写口按序合并（§5.2）。

### 5.2 写回队列 `wbq` 定位与不变量

- **定位**：`wbq` 是 **WB 写口缓冲**，**不是提交点**；WB 是唯一提交/退休点。条目 = `{seq, grp, idx, data, lane_mask, kind}`；WB 写口**只从 wbq 队头取**；每 bank 每拍出 1 条。
- **FIFO 与同寄存器 WAW/RAW**：wbq 按程序序 FIFO；同一目的寄存器的多条写按程序序落地（旧写先落）；同寄存器 WAW/RAW 由忙位 + `seq` tag 判定，年轻依赖不得越过更老未落地写（除非 WB→ID 前推提供已落地新值）。
- **重定向与杀停**：同步异常/escape/中断重定向**只按 `seq` 杀年轻**（年轻条目过滤/丢弃/取消入队）；**老于边界的条目永不丢弃**，按 FIFO 继续排空。**异步中断不 flush/abort wbq**：不得整队列清空，只按边界 `seq` 处理年轻状态，老条目全部保留并按序排空（§5.5.2）。
- **读改写合并**：`rf0` 掩码写、`set.w`/`or.w`/`andn.w` 16 位 lane、窄 `ld.t/w/b` 旧值合并、`lr` lane 写均在 **WB 写口**对当前架构值做读改写；FIFO 顺序保证更早写已落地；需要旧值的指令源值在 ID 读取并经前推/互锁保证不读到过期值。
- **RA 块写与 RAS 提交显式 stall**：
  - `ra` 组写条目（软写 `raN`、`ra0` 指针/计数、RA 块写 `rd2ra`/`ra2rd`）经 wbq FIFO；**RAS 操作提交（`rasOp`）在 WB 需等待 wbq 中更老的 RA 写条目先排空**（显式 stall，不得越过更老 RA 写）；
  - 更老未提交 RAS 更新存在时，ID 读 RA/做 call/ret 判定按 §5.7 显式 stall，保证 EX 判定使用已提交 RAS 状态；
  - RA 块写（N 拍）与 RAS 提交顺序固定，不允许交错重排；RA 写与 RAS 提交冲突时以显式 stall 解决。
- **FIFO / 满**：`wbq` 满 ⇒ WB stall 反压全流水；无多目的时普通指令 1 条写口条目，`rrrr` 2 条，`ldm`/块复制/RA 块写最多 N 条（最大 63）；条目按定义顺序排空（如 `ldm` 递增寄存器序、`rrrr` 高/低半结果按定义序），语义由 `sdd/spec` 固定。
- **`fence`**：作为屏障等待更老 store/访存与 wbq 排空完成后再提交（Tiny 无 cache/TLB 维护）。

### 5.3 多周期单元（MDU）写回

- **发射判定与单元启动分拍（寄存边界）**：EX 的 `mc` request/ready 握手（含 `flush`/`mcOlderBusy`/`out.ready` 控制）只驱动 `WuqingMdu` 的发射请求寄存器 `busR`/`launchR`（发射握手拍捕获；`launchR` 为寄存启动脉冲）；单元 `start` 与操作数只看下一拍的寄存镜像（`lb = busR`），不从 MEM/WB 状态到多周期单元内部建立同拍组合路径。calibrated 等待计数覆盖该发射拍（各单元内部 `done` 相对等待计数有 ≥3 拍余量），指令级延迟与拍数不变。
- **统一写回队列**：`mul`/`div`/`fp`/`fpSlow`/FMA 共用一个**统一写回队列**仲裁（MDU 完成 → 统一队列/WB 仲裁）；WB 写口只从队列/WB 提交路径取结果；**单元内部延迟结构不变**。
- **WB 单一退休点**：MDU 指令的**架构退休与副作用统一在 WB commit 时发生**——单元完成时不直接成架构写，不直接改 `ip`/FCSR/寄存器组；结果先入队列，WB 按程序序取到对应 `seq` 的结果后才提交并拆出写口条目入 wbq。
- **FCSR sticky**：FP 结果的累计 `fflags` 只在**非丢弃提交**时 OR 进 FCSR `[4:0]`；正常 `rf0` 掩码写也只在提交时生效；被丢弃/杀死的年轻 MDU 结果不得改 FCSR。
- **kill 语义**：
  - 年轻杀（WB 提交重定向 / MEM 控制转移重定向）：只按 `seq` 丢弃更年轻 MDU 结果与写口条目，并释放其已占忙位/占位；不得影响更老结果；
  - 老完成：老于边界的 MDU 指令正常完成并经 WB 退休；
  - 单元可继续在后台运行到完成但结果无架构效果（被 tag 过滤）；不得以杀停泄漏忙位导致 ID 死锁。
  - WB 结果队列的 kill 过滤由独立期望计数与“杀后无年轻项”检查钉住；MDU 单元 kill 抑制年轻结果进入队列；年轻 FP 被丢弃后 FCSR flags 不变（定向例覆盖）。

### 5.4 控制转移与冲刷（BP off）

- **解析与重定向**：`br.*` 条件与目标、`jump`/`call` 目标在 **EX** 计算（`ret` 的 RegRAS 目标同）；控制转移结果寄存到 `ex2mem`，**由 MEM 发起 redirect** 到 Frontend 并冲刷年轻指令（Frontend s1/s2/fq/IBuf + ID/EX 中年轻条目）；`ret` 走 MemRAS 时目标在 MEM 读出并由 MEM 重定向（§2.5）。
- **优先级**：WB 提交产生的重定向/冲刷（异常/escape/异步中断）优先于 MEM 控制转移重定向（WB 指令更老）；同拍发生则 MEM 分支及其后年轻指令被冲掉。
- **无预测器**：`bpEnable=false`，初版顺序取指到控制转移解析；`br.*` 不成立 = 顺序路径无惩罚，无条件/成立跳转重定向；不做 RAS 推测。重定向惩罚（拍）按新结构实测标定（`docs/core-wuqing-cycle-model.md`，§7 S5：控制转移 issue gap 中位 12；`br.*` 12、`jump` 14、`call` 13、`ret` 15），构成 = 前端 s0/s1/s2/fq/IBuf 清空与重定向目标取指（跨 beat 另付取指缺失按 `sramLatency`）。
- **Minor 关系**：Minor 关预测器后同样是「顺序取指 + Execute 解析 + 冲刷」，但两侧惩罚与结构不同，只作比值报告不设逐拍相等阈值（S3/S5，`ADR-0068` D7）。

### 5.5 精确异常与异步中断

#### 5.5.1 同步精确异常

- **检测分级**：ID（ILLI/UNDI/保留编码等，用指令位/译码字段）、EX（MALIGN、RASOF/RASUF 等）、MEM（访存对齐/许可/地址窗口等及 `cfx` 访问权限/留存的检测结果、MemRAS 访存异常）、WB（提交前最终检查）——各级只检测并把候选与信息**寄存传递**到下一级，**最终优先级选择与提交在 WB**。
- **提交顺序**：WB 按程序序提交；异常提交前，所有老指令已完成提交（写口已排空/老 wbq 条目已按序落地或按精确语义完成）；异常指令本身不产生架构写（不写目的/RA/FCSR/Gewu 帧）；更年轻指令按 `seq` 全部杀死（Frontend/IBuf/ID/EX/MEM/队列）。
- **同步异常/`escape` 提交拍数（新结构实测口径）**：WB 提交路径 = `sCheck(1)+sEvent(1)+holding(≥2，等 Gewu 寄存 redirect)+wbq 排空+单拍 redirect`（旧 MEM 口径作废）；275 镜像实测 handler issue gap：`trap_ciii_cfx` 中位 20（n=847，min 18/max 25）、`escape_ciii_cfx` 中位 25（n=1228，min 18/max 25）；定向 `+trace-gewu=1` 实测 holding ≥2 拍（`docs/core-wuqing-cycle-model.md`；§7 S5）。
- **Gewu 异常提交**：`trap`/同步异常帧/`escape` 在 WB 提交点以事件脉冲（`excp`/`escape` 输入）声明；Gewu 寄存接受、下一拍提交帧/计数并寄存输出 `redirect.valid/target/cause`；核进入 holding/等待状态（照 wuming `sRedir`），以 `gewu.io.redirect.valid` 为重定向输出驱动 PC/flush，不在核内自算向量/帧；**MEM 只检测与传递，不做 Gewu 架构写**。
- **多元素访存例外**：`ldm`/`stm` 部分生效不造回滚（`DADAO-12`）；其余同步异常精确；多元素异常候选在 MEM 检测后在 WB 提交，已生效元素不回滚。

#### 5.5.2 异步中断边界不变量（用户裁定）

以下不变量为强制约束（`DADAO-12 §5.3/§5.4`）：

1. **只在指令边界进入**：异步中断仅在 **WB 提交点**的指令边界识别与进入；进入判定基于 Gewu 寄存输出的 `intr.valid`（源 pending/mask 过滤后）与 `intr.vector`/`intr.causeIp`，不在 ID/EX/MEM 投机取中断。
2. **不打断/不 flush/不 abort wbq**：进入前不整队列清空、不中止在队条目；老 wbq 条目**不丢不乱**，按 FIFO 排空；**异步进入不 flush wbq**。
3. **边界前老指令全部完成提交**：停发射新指令；等待所有老指令提交完成，包括**多目的写排空**、**MDU 退休**（结果到 WB 提交并落地）、**store 完成**（在飞访存/`fence` 排空）、老 `wbq` 条目全部排出、Gewu 老寄存器写提交完成。
4. **只按 `seq` 杀年轻在飞状态**：边界确定后，仅按 `seq` 杀年轻于边界且尚未提交的 Frontend/IBuf/ID/EX/MEM/队列/年轻写口条目；老于/等于边界的已提交状态一律保留。
5. **`swym` 期间不取中断**：`swym` 执行/等中断期间不进入异步中断；待达到指令边界（`swym` 之后/允许的边界）再判定。
6. **源 pending 只在软件 ack 清除**：源 `cg16 rc17` pending 置位/清除语义归 Gewu；**异步进入不清 pending**，只有软件写源 `cg16 rc18` ack（W1C）才清；`cfx_hart cg15 rc5` 是 pending 汇总（`DADAO-12 §5.3/§5.4`）。核侧只在 WB 提交软件 ack 写（经 Gewu 单 `addr` 写口，`wEn`/`wdata` 提交拍输入、Gewu 寄存提交）；不作硬件清 pending。
7. **入口协议（`intr.valid`/`intr.ack`）**：在指令边界满足上述 wbq 排空不变量后，核实 `intr.valid`（Gewu 寄存输出：源 pending/mask 过滤后）并给出 `intr.ack` 脉冲（`intr.causeIp` = 边界后继）；Gewu 在 ack 后一拍提交入口帧（`cfx_hart cg15` 入口记录/模式/向量/返回信息）；核以 `intr.vector` 发起 redirect/flush 到前端，并按 `seq` 清理年轻；等待期间 WB stall，不 flush/abort wbq。
8. **老指令结果可见**：异步进入返回点为边界后 `rb0`（被中断指令已提交，`call` 已写 `ra63`、`ret` 已弹栈等）；不重放被中断指令。

### 5.6 Gewu 复用接口边界

- **Gewu 非流水级与共用**：Gewu 是多设计共用模块（`dadao-gewu`）；wuqing 与 wuming 复用同一份 `GewuFile` 接口（对外简单一致、内部以 MCP/寄存为主，满足不同频率需求，借鉴 RocketChip），不单为 wuqing 造私有 wrapper/接口；现有设计在 wuming 已跑通，如需调整由共享接口同步修订（`ADR-0053` D1–D7、`ADR-0069` D3）。Gewu = cfx 寄存器堆 + 判权/帧/escape/power/hmon + 机器控制状态（TLB/cache 阵列与维护、系统 sideband、pmem/blk DMA、时间基、外设寄存器/中断面）+ redirect 请求，**非流水级**，物理实例化在 tile 内、数据通路直连核；译码留在 wuqing ID；Gewu 不驱 PC/flush。
- **cfx 组合读与提交拍写**：`GewuFile` 读保持**组合读**（`addr.ha/cg/rc` → 同拍 `rdata`/`readOk`/`writeOk`/`permDenied`；核先把地址寄存，读结果捕获到核寄存器，不得再跨级组合）；写 `wEn`/`wdata` 为提交拍输入（Gewu 寄存提交）。访存/长操作（PTW walk、cache 命中流水/refill、TLB A-D、PMA/DMA 等）由 Gewu 内部 MCP/寄存承担；长路径不跨模块组合直通。
- **单 `addr` 端口分级仲裁**：读/写共用同一 `addr` 端口；分级使用 = ID/EX 的 cfx 读（`cfx2rd`）、WB 的 `cfx2rc`/异常/`escape` 写；核侧同拍冲突 stall/排序，不新增 Gewu 端口。
- **`excp`/`escape` 与 `redirect`**：`excp`/`escape` 为提交拍事件脉冲输入，Gewu 寄存接受（`excpValidR`/`escapeValidR`）并在下一拍提交帧/计数器，同时寄存输出 `redirect.valid/target/cause/causeIp/info/isEscape`；核在 WB 提交点发事件脉冲后进入 holding/等待状态（照 wuming `sRedir`，`gewu.io.redirect.valid` 到达才取 `redirect.target` 重定向），不在核内自算向量/帧（对齐 `docs/core-gewu-structure-rocket.md §3.3`）。
- **异步中断协议**：`intr.valid` 为 Gewu 寄存输出（源 pending/mask 过滤后，含运行模式上限与 `entryWindow` 防重入）、`intr.ack` 为核输入、`intr.vector`/`intr.causeIp` 为接口载荷；核在指令边界满足 wbq 排空不变量后给 `intr.ack` 并以 `intr.vector` 重定向；入口帧由 Gewu 在 ack 后一拍提交；源 pending 仅软件 ack（W1C）清、硬件进入不清；`swym`/边界不变量不变（§5.5.2）。
- **Gewu 架构写/异常与提交**：`cfx2rc`、`trap` 帧、`escape` 帧/出口意图、同步异常与异步入口统一在 **WB 提交点**完成（写 `wEn`/`wdata` 或事件经单 `addr` 端口/事件接口分时，Gewu 寄存提交）；MEM 只检测与传递所需载荷，不做 Gewu 架构写。
- **权限/实现性检测**：`cfx` 访问权限/实现性由 Gewu 组合端口返回（`readOk`/`writeOk`/`permDenied`/`implemented`/`trapDenied`），核捕获到寄存器后于 WB 提交例外；ID 仍用指令字段判保留编码（ILLI）。
- **对齐**：Gewu 内部结构与端口按 Gewu 结构重整（Rocket 对齐）执行；wuqing 不重复修改 Gewu，按上述共享接口接核侧端口。cfx 语义（mask/pending/ack、进入/退出）以 `sdd/spec/DADAO-12 §5.3/§5.4` 与 Gewu 规格为准，本册不复制实现。

### 5.7 RAS（架构状态）

- **架构状态**：RegRAS 63 槽（`ra1`–`ra63`，`ra63` 栈顶）+ `RACNT` + `MRPTR` + MemRAS（`ra0.MRPTR` 指向的内存区）；`ra` 组 1R1W；实现 = 环形缓冲 + 隐藏基准（`sdd/spec/SimRISC-00 §2.4`、`§2.4.3`、`ADR-0012` D7 第 5 条）。
- **ID 读 `ra`**：ID 读 `ra` 数据与 `ra0` 合成值（`RACNT‖MRPTR`）；`ra` 是架构状态，ID 读到的必须是已提交状态——若存在更老未提交的 RAS 更新或 RA 写条目，按显式 `ras_busy`/`ra_busy` stall 等待 WB 提交/写口排空（§5.2）。
- **EX 判**：`call`/`ret` 的 C1–C3b / D1–D4b 合法性及压/弹类型在 EX 判定（使用 ID 捕获的 RA 状态/值），不合法产生 RASOF/RASUF 候选交 WB 提交；EX 不修改 RAS。
- **WB 提交更新**：`rasOp`（PUSH/FOLD/FOLDDEC/POP/SPILLPUSH/SETTOP）与 `RACNT`/`MRPTR` 更新只在 WB 提交执行；`ra` 条目写经 wbq/RA 写口按序落地；RA 块写（`rd2ra`/`ra2rd`）与 RAS 提交显式 stall（§5.2）。
- **MemRAS**：MemRAS 内存读写由 MEM 执行（与普通访存同一精确异常通路），目标读取在 MEM 形成并用于 MEM 重定向；`MRPTR`/`RACNT`/条目压弹提交在 WB。
- **不做预测 RAS**：不做 Rocket 取指侧预测 RAS，也不因 `bpEnable` 引入推测 RAS；`bpEnable` 仅影响分支预测器（初版 off）。

## 6. 结构判据与频率记录

### 6.1 频率口径（2026-12-14 用户裁定）

- **100 MHz 不作目标**；**50 MHz 也不是可接受的退化目标**；不得以降低频率掩盖长路径或作为结构验收条件。
- **频率实测只作记录**：后续结构收敛任务可以记录实测 WNS/TNS/资源与频率，但不以 100 MHz/50 MHz 作为本里程碑目标或达标判据，不设降档目标。
- 旧 100 MHz 预算、切段点与 50/100 MHz 实测结论全部移入 §6.4 历史记录，只保留事实，不作目标、判据或门控通过依据。

### 6.2 结构判据（可机械核对）

1. **跨模块/长组合锥一律寄存边界或 MCP**：核内模块（Frontend/IBuf/ID/EX/MEM/WB、MDU、寄存器堆、RAS、wbq、Gewu 接口）之间不得存在未列入 §1.2 的跨级组合数据直通；允许列表之外出现跨模块数据路径即结构违规。
2. **Gewu 复用接口分层**：允许列表第 7 条（核已寄存 `addr` 的同拍组合读，终点核寄存器）之外，Gewu 交互按寄存提交/输出协议（`excp`/`escape`/`redirect`/`intr`）或内部 MCP/寄存完成；不得用 Gewu 读结果、长路径响应或寄存协议构造跨模块组合弧。
3. **长锥拆法**：长选择锥/比较锥由寄存边界、状态机推进或 MCP 等待切分；不以降频、不依赖旧切段点作为判据。
4. **结构判据优先于时序数字**：若频率记录显示余量，仍须通过上述结构检查；若结构未满足，即使某次时序记录通过也不作达标。

### 6.3 新结构周期模型摘要（权威在 `docs/core-wuqing-cycle-model.md`）

本册只保留周期参数摘要与同源面引用；**周期数值、测量口径、逐 id 263 条实测与聚合 CPI 的权威在 `docs/core-wuqing-cycle-model.md`**，本册不重复维护第二份实测表，避免漂移。

- **275 镜像总计数**：总 span **3503093** 拍、解码指令 **537680**（263 个 id）；平均 CPI ≈ **6.515**（记录值，非阈值）。逐镜像 `n`/`span`/`CPI` 见运行期证据目录的 `cycle-record.json`。
- **重标口径**：只用 `WuqingTinyTraceConfig` 的 trace record 重标生产参数；`WuqingTinyAsyncConfig` 多 `cfx_hart` + 核内 `archTime` 每拍自增，其拍数不得回写生产参数；异步剖面由 `asyncIntrProfile` 参数化（默认 false，测试专用）。同步异常/`escape` 按 `sCheck(1)+sEvent(1)+holding(≥2)+wbq 排空+单拍 redirect` 计（旧 MEM 口径作废）。
- **S5–S18（含 S16b）摘要（参数初值 / 新实测 / 偏置；完整口径见新册 §2）**：
  - S5 `redirectPenalty` 12 / 12 / 0（控制转移 issue gap 中位 12；`br.*` 12、`jump` 14、`call` 13、`ret` 15；同步异常/`escape` handler gap `trap` 20 / `escape` 25）。
  - S6 `wbToIdBypass` 1 / 1 / 0；S7 EX/MEM→ID 三档前推 开 / 1 / —（`memToExBypass=false`）。
  - S12 `ldLatency` 10 / 10 / 0（`ld.*` 逐样本 `first_write` 中位 10；窄 `ld.*` 中位 12；`ld.o rb` 长上下文 18）。
  - S13 `mulLatency` 9 / 13 / +4；S14 `divLatency`/`rem` 67 / 71 / +4（窄 8/16/32 位 15/23/39）。
  - S15 `fpDivLatency` (32, 61) / (34, 63) / (+2, +2)；S16 `fmaLatency` 13 / 15 / +2；S16b `fpAddMulLatency` 9 / 11 / +2（`ftadd`/`ftsub`/`ftmul`、`foadd`/`fosub`/`fomul` `first_write` 最小 11，latency 中位 13）。
  - S17 `cfxLatency` 12 / 12 / 0（`cfx2rd` `gap` 中位 12；生产 Tiny 无异步源）。
  - S18 `blockModel` (1, 6, 3) / (1, 6, 3) / 0（`1×N + 6×beats + 3`；`ldm` +1 拍结果 push 偏置；窄元素按起址相位打包；最大 N 实测/模型 ≤1.04）。
- **结构偏置**：WB 单一提交点 + `wbq` 写口缓冲使 MDU/FP 结果 `first_write` 相对单元内部延迟多出整数 +4 / FP +2 拍；`ld` 上下文波动来自取指/访存共享 SRAM 端口仲裁；`cfx2rd` 由单 `addr` 端口仲裁/在途写 stall 构成；同步异常/`escape` 与异步边界见 §5.5。
- **参数口径**：FP 加减乘等待走独立 `fpAddMulLatency`（= wuming B4 7 + 发射到结果寄存偏置 2 = 9；新结构实测 `first_write` 最小 11、偏置 +2），FMA/DIV/ROOT/REM/浅层保持各自参数（新册 §2.5）。
- **历史**：旧 S12–S18/S5–S7 数值保留在 §6.4 仅作历史，不作目标/判据/门控通过依据。

### 6.4 历史记录（2026-12-14 重整前，保留事实，不作目标/判据）

> 以下内容为 2026-12-14 之前（F1/F2/IBuf/ID(单拍或双拍)/EX/MEM/WB 结构）的预算、切段点与实测记录，仅作历史事实保留。周期模型现行权威在 `docs/core-wuqing-cycle-model.md`，**本节周期历史以该册为准（历史仅历史）**；其中的频率目标、切段点、S12–S18 数值、写回偏置与通过结论**均不再作为本规格的目标、判据或门控通过依据**。

#### 6.4.1 引用（历史）

- **/ 实测基线**（合并树，同一组数字即当时的 `ADR-0069` D4 历史值）：**100 MHz WNS −1.569 / TNS −1277.536**，**50 MHz WNS +3.165 / TNS 0**；资源 **LUT 68551 / FF 37858 / BRAM36 64 / DSP 38**。
- **当时 100 MHz 最差路径**：`qHead_reg[0]/C → memData_reg[42]/D` **11.233 ns**（logic 2.752 / route 8.481 ≈ 75.5%，27 级 / CARRY4=3）——**队列头 → 操作数读 → memData** 族。
- **其后限制族**：`div/aAbs → wbRaData/D`（40 级 / 26 CARRY4，≈ −1.010）与 `state → wbRbData/D`（≈ −0.974）——都是「多周期 FSM 状态 → 写回 mux」的长选择锥。
- **历史结论**：当时 100 MHz 未达是**单时钟域组合路径**问题；旧 wuqing 每级之间有寄存器 ⇒ 同一锥被级间寄存切段。

#### 6.4.2 每级预算与切段点（历史）

| 级（历史） | 50 MHz（20 ns/级） | 100 MHz（10 ns/级） | 当时切段点 |
|---|---|---|---|
| F1 | 余量充裕 | PC 选择 + 取指请求（短） | 重定向 `npc` 在 WB 级寄存 |
| F2 | 余量充裕 | 字节重排 + 对齐检查 | 大端重排放在 F2 级内 |
| IBuf | 余量充裕 | 队列写/读口 | 队头读出与反压在级内 |
| ID | 余量充裕 | 译码 + 立即数拼装 + 4 组读口 4:1 选择 | 译码/操作数读切段（ID 第二拍曾实现并启用） |
| EX | 余量充裕 | ALU / 地址 / 条件 / 目标 | 写回级寄存；`rrrr` 双结果在写口摊 2 拍 |
| MEM | 余量充裕 | SRAM 往返 4 拍（每拍短） | 多元素迭代为状态推进 |
| WB | 余量充裕 | 写口仲裁 + 特殊 0 号 + RAS 更新 + Gewu 提交 | 写回 mux 重组；`wbq` 定长队列替代深选择锥 |
| 多周期单元 | — | mul 5 级 DSP48 / div 迭代 / fpSlow rounder `split=2` | `014`/`005`/`018` 历史实现 |

- **当时 50 MHz**：单级 ≤20 ns；实测 WNS **+0.645 ns**（0 failing），瓶颈是 `RAS 条目/指针 ↔ scoreboard 忙位` 互锁锥（route 占 91%）。
- **当时 100 MHz**：单级 ≤10 ns；风险集中在 ID（263 个 id 的译码 + 立即数分片 + 4 组读口）与 WB（写口仲裁 + 特殊 0 号 + RAS）；ID 第二拍曾启用，WB 第二拍（`wbSecondCycle`）是 `require(!…)` 守卫的占位。
- **历史口径**：当时 wuqing RTL 建起后由 + 时序任务实测 WNS（`synth=default / place=AltSpreadLogic_high / route=Default`）。

#### 6.4.3 实测标定与时序结果（2026-12-11 及后续，历史）

**测量面**：`WuqingTinyTraceConfig`（`traceField=true`）在 275 个 `tdd/inst` 镜像上跑 `+trace-field=1`；trace producer 记每条指令的 EX 入口拍（`trace-ex`）、写回排空拍（`trace-wr` 的 `cycle=`）与退休拍。三个历史度量（全部来自仿真，无设计值）：

- **`first_write`** = 该指令第一次写回排空拍 − EX 入口拍（issue → 结果可见，依赖指令在 ID 当拍经 WB→ID 旁路取到）；
- **`gap`** = 下一条顺序指令的 EX 拍 − 本条 EX 拍（只留 `next = ip+4` 且两侧都非控制转移的样本）；
- **`last_write`** = 最后一次排空拍 − EX 拍（多目的指令：写回队列每拍 1 写，≈ `first_write` + 目的数 − 1）。

**历史 S12–S18**（参数 = 当时 RTL elaboration 现场打印的 `WuqingCore: params`；实测 = 上述度量）：

| 同源项（历史） | 当时参数 | 历史实测 | 历史实测−参数 | 历史结论 |
|---|---|---|---|---|
| S12 `ldLatency` | 8 | 8（10 个 `ld.*` 的 per-id 中位，样本 7–10） | 0 | 一致 |
| S13 `mulLatency` | 9 | 11（8 个 `mul.*` 的 `first_write` 最小值） | +2 | 整数队列入队/出队偏置 |
| S14 `divLatency` | 67 | 69（`div.uo/so`、`rem.uo/so`；8/16/32 位分别 13/21/37） | +2 | 同上 |
| S15 `fpDivLatency` | 32 / 61 | 33 / 62（`ftdiv`+`ftroot` / `fodiv`+`foroot`） | +1 | FP 队列偏置 |
| S16 `fmaLatency` | 13 | 14（`ftfma`/`fofma`） | +1 | 同上 |
| S17 `cfxLatency` | 3 | `gap` 3（中位；`first_write` 2） | 0 / −1 | 参数对应依赖间距 |
| S18 `blockModel` | (1, 5, 2) | 每元素 1 + 每 beat 5、`n_base` 2；beats = N（每元素一拍） | 8 B 元素一致 | 窄元素 >2×（历史登记） |

- **当时队列偏置**是结构性常数：多周期单元结果先入写回队列再出队 ⇒ `first_write = 参数 + 偏置`（整数 +2、FP +1）；可复现口径 = 各族 `first_write` 最小值在 id 间一致（`mul.*` 8 个全为 11、`div`/`rem` 64 位 4 个全为 69、`div.ub/uw/ut` = 13/21/37、`ftdiv`/`ftroot` = 33、`fodiv`/`foroot` = 62、`ftfma`/`fofma` = 14）；per-id 的 `max` 可高 1–2 拍。
- **历史 S17**：`cfx2rd` 在 EX 当拍读 cfx、WB 写回（`first_write` 2），而依赖间距是 3 ⇒ 参数 3 对应 `gap`。
- **历史 S18**：`stm.o`（8 B 元素）实测 `gap = 6N + 2`（N = 1/2/3/5/8 ⇒ 8/14/20/32/50）；`ldm.o` 实测点 **8/15/22/36/58**（同 N）⇒ 每元素 +7、截距 1，`7N+2` 只作上界口径；8 B 元素下 beats = N，与 (1,5,2) 一致（实测/模型 1.07–1.18）。
- **历史窄元素多元素传送 >2×**：`ldm.sb`/`ldm.sw`/`ldm.ub`/`ldm.uw`/`stm.b`/`stm.w` 在最大 N 处实测/模型 = 2.83–4.27×；原因是当时 MEM 按每元素一次 SRAM 往返迭代，beats 实际 = N 而非 ⌈N·w/8⌉（新结构 MEM 独立迭代器子块实测见 `docs/core-wuqing-cycle-model.md` 与附录 C）。
- **历史与 Minor 的比值**（不设阈值，`ADR-0068` D7）：275 镜像逐镜像比「应用窗口内 CPI」（wuqing）对「Minor 全程 CPI」，按助记符聚成 223 族 ⇒ 比值中位 **0.558**（族中位范围 0.395–1.347；只有 `cfxreg` 1.02 与 `trap` 1.35 大于 1）。两侧窗口不同 ⇒ 异窗口参考值；Minor 全程 CPI 近似常数 16.000–16.071（与 wuqing 窗口 CPI 相关系数 −0.116）。代表族：`ld.o` 0.55、`st.o` 0.45、`ldm.o` 0.51、`stm.o` 0.54、`mul.uo` 0.49、`div.uo` 0.92、`ftdiv` 0.52、`ftfma` 0.40、`cfx2rd` 0.60。逐族数值在历史运行期证据的比值报告里。
- **历史回归**：同一补丁集的 `WuqingTinyTraceConfig` 复跑基线 —— 签名槽 275/275 全等（golden = `WumingTinyTraceConfig`）、40 例逐字段 trace 40/40。

**历史 50 / 100 MHz 时序与资源**（历史配置 `WuqingTinyFPGAConfig`，Genesys2 `xc7k325tffg900-2`，flow：`synth=default / place=AltSpreadLogic_high / route=Default`，100 MHz → server208、50 MHz → zzx202 并行；同一份 318 文件 netlist 载荷）：

| 历史档 | WNS / TNS | failing / total | LUT | FF | BRAM36（tile） | DSP | wall |
|---|---|---|---|---|---|---|---|
| 历史 50 MHz | **+0.645** / 0 | 0 / 133766 | 95183 | 47346 | 64（68） | 38 | 2596 s |
| 历史 100 MHz | **−5.303** / −82103.805 | 32495 / 133764 | 96654 | 47344 | 64（68） | 38 | 4968 s |

- **历史 wuqing 首版自身基线 = 上表 50 MHz 行**（WNS +0.645 / LUT 95183 / FF 47346 / BRAM36 64 / DSP 38）：当时迭代与它比；与 wuming 基线（LUT 68551 / FF 37858 / BRAM36 64 / DSP 38）多 39% LUT、25% FF，多出来的部分是四级流水寄存器 + scoreboard（4×64 忙位 + tag）+ 写回队列 + 263 id 的译码。
- **历史 50 MHz 达标但余量薄（+0.645 ns / 3.2%）**：最差 `ras/topPtr_reg[1]/C → ntag_3_24_reg[15]/CE` 18.532 ns（logic 1.68 / route 16.85 = 91%，28 级）；top-200 Setup 组 200 条全部是 `topPtr → 忙位 tag CE` 族，Recovery 组 200 条中 194 条源为复位同步链 `sync_0_reg_rep__1/C`（`rst_sync` 仅 6 条：CLR 5 + PRE 1），同属异步复位恢复路径。当时瓶颈是 RAS 指针/条目 ↔ scoreboard 忙位互锁组合锥（route 主导）。
- **历史 100 MHz 未达（−5.303 ns）**：最差 `ras/entries_1_reg[3]/C → ntag_3_41_reg[11]/CE` 14.756 ns（logic 1.92 / route 12.83 = 87%，30 级），其后同源族：`entries_1 → ntag_*` 81、`→ sigZ` 29、`→ remZ` 29、`→ xZ` 28、`→ rmagZ` 22、`→ rexpZ` 6、`→ step` 4、`→ signZ` 1。路径形状：RAS 条目读出（63:1）→ EX 的 call/fold 控制 → Gewu 权限判定 → MEM 例外脉冲 → `srcC` 组选择 → scoreboard 忙位 tag CE——一条跨 ID/EX/Gewu/MEM 的「例外-杀停互锁」锥。
- **历史切段点（按当时实测）**：① `ra` 组读（RAS 63:1 读出）在 ID→EX 边界寄存；② MEM 例外→scoreboard 忙位的杀停改在 WB 提交点；③ 若①②后仍不够再置 `idSecondCycle`（当时 032 未实现，后实现并启用）。

**历史 ID 第二拍（2026-12-12，已于 2026-12-14 新结构废弃）**：`WuqingTinyTraceConfig`/`WuqingTinyFPGAConfig` 曾置 `idSecondCycle=true`；ID1 = `ibuf/head → 译码 + 立即数`，ID2 = 读口/前推/scoreboard（第三源仍在 ID2 的 `second` 拍）。同镜像 A/B（关/开/`cp`+md5 还原三份独立重建，275 镜像）：

- **历史拍数与语义**：每条指令（含第三源族，两种模式下第三源都另多一拍）都必须经 ID1→ID2，故全族 ID 延迟一致 +1；`seq 0` 的 EX/retire 拍 275/275 +1；应用窗口退休流（pc/insn 与条数 103262）逐镜像相同；相对当时 S12–S18 20/20 不变（`ld` 8 / `mul` 11 / `div` 69 / `cfx2rd` gap 3 / `stm.o` 6N / `ldm.o` 7N）。
- **历史重定向**：取指重定向后 issue gap 6520 个 +1（新 ID 级也要冲；据 gap 直方图推得惩罚 4→5），未重定向的 88819 个 gap 为 0（`other_prev` 共 92582）。
- **历史 100 MHz**：WNS **−3.729** / TNS −35165.941（035 −3.656 / 034 −4.189 / 032 −5.303），LUT 99688 / FF 47602；worst `id2ex_imm → mdu/fpSlow/remFt/rmagZ` 13.096 ns。
- **历史边界 probe**：`ibuf/head_inst → id2ex_srcA` 无路径（单拍注入版 13.404 ns / slack −3.59）；切开后 g7 `d1Ctrl→id2ex_srcA` 11.342 ns、g8 `ibuf→d1Ctrl` 11.398 ns（两者仍 >10 ns）；g1 10.346 / g2 10.688 / g3 4.777 / g4 8.922 / g5 12.155。
- **历史族换源**：top-100 起始 `head_inst` 36→0；本件 top-100 起始 `id2ex_imm`=100、终点 `rmagZ`/`rem`/`sigZ`…（多周期单元锥）。ID 锥换源为 `ibuf→d1Ctrl` 与 `d1Ctrl→srcA` 两段各 ~11.4 ns。

**历史 MDU 启动门与 `fpSlow` CE 锥（2026-12-12）**：035/036 后 100 MHz top-100 100/100 是 `id2ex_imm_reg[1] → mdu/fpSlow/remFt/rmagZ_reg[20]/CE`（13.096 ns / 27 级，route 84.9%）。逐级分解（base 报告）四段：S1 `id2ex_imm → EX(gewu) res_exc/blkCopyOverlap 合法性与块重叠` 3.498 ns / 8 级；S2 EX→MEM 例外传播 5.344 ns / 15 级；S3 `flushYoung → mem/v1_i_4 (mc.valid)` 1.003 ns / 1 级；S4 `mc.valid → fpSlow/remFt start → state CE` 2.315 ns（含 1.789 ns 扇出）。⇒ 与舍入模式/imm 译码寄存无关，是发射门 `mc.valid` 吃 `mem.flushYoung` + 跨 EX/MEM/MDU 布线。

- **历史改动**：`WuqingExecute.io.mc.valid` 去掉 `!io.mcFlush`（只留 `!io.flush`）；`WuqingMdu` 的 kill 块补同拍发射 kill（`killValid && issueFire && isYounger(ib.seq, killSeq)` 置 `*Killed`、释放刚记目的忙位，单元照常启动后排空丢弃）。接受路径的 `flushYoung` 与 MC 发射同拍不可能（同一指令不能既进 MEM 又发射）；多周期 MEM 例外与更年轻发射同拍由同拍 kill 兜住。不改延迟/拍数。
- **历史 100 MHz**：WNS **−2.705** / TNS −14010.586（036 −3.729 / −35165.941），LUT 99919 / FF 47615；原 `id2ex_imm → fpSlow/remFt/rmagZ` 13.096 ns 消失，`g6` 同端点 7.364 ns / 14 级（+2.049）；新 worst `id2ex_ctrl_dst0 → mdu/busy_2_7/D` 12.374 ns（28 级）。top-100：起始 `id2ex_ctrl_dst0`=98 / `srcAIdx`=2，终点 `res_redirectTarget`=26 / `busy_*`；`id2ex_imm → fpSlow/remFt rmagZ` 47→0。
- **历史注入**（把 `!io.mcFlush` 加回，server207）：WNS −4.539、`g6` 13.681 ns 重现、top-100 `id2ex_ip`=98（→ fpSlow rem*/sigZ/rmagZ 族回来）；`cp`+md5 还原后生成 `WuqingExecute.sv` 与主 P&R 载荷逐字节相同。周期：同镜像 A/B（改前/改后/还原）275/275 逐镜像拍数相等（合计 2804278），S12–S18 与 036 逐项相同。

**历史 ILLI 合法性锥（`id2ex_ctrl_dst0 → mdu/busy_*` / `mem/res_redirectTarget`，2026-12-12）**：038 后 worst 是 `id2ex_ctrl_dst0_reg[1] → mdu/busy_2_7_reg/D` 12.374 ns / 28 级；top-100 起始 `dst0`=98、终点 `res_redirectTarget`=26 / `busy_*`≈58 / `nbusy`·`curCfx`·`id2ex CE`。逐级分解：**L1 `dst0 → res_exc`** 3.312 ns / 9 级（`d0+&blkCount`、`srcAIdx+&blkCount` 的 CARRY4 块范围与重叠比较）；**L2 `entryCause → cfxPermDenied`** 5.440 ns / 12 级（例外原因/优先级 → `excpValid`）；**L3 `entryPulse → fpKilled`** 1.728 ns / 5 级；**L4 `mdu/busy D`** 1.354 ns / 2 级。`res_redirectTarget` 端点 = 同一前缀 + 6.55 ns / 15 级的例外目标选择。⇒ 不是「目的索引译码 / busy 位写使能」锥，是 **EX 合法性 → MEM 例外 → {WB 结果, MDU kill} 同拍锥**。

- **历史改动**：ILLI 合法性整棵树搬到 ID（`WuqingLaw.ill(ctrl, imm, fpInfo)`——全部项只吃控制包、FP 形式译码与立即数，寄存器索引而非操作数），随 `id2ex` 寄存为 `law_ill`；FP 形式译码（`WuqingFpDecode`）同批移入 ID 寄存为 `id2ex.fpInfo`（EX 不再二次译码 `inst`）；`useMdu` 收敛为 `isMc && !law_ill && !isClassify`。EX 只剩 MALIGN 与原因优先级 mux。不改延迟/拍数。
- **历史 100 MHz**（同 flow，server208）：WNS **−1.734** / TNS −5222.694（038 −2.705 / −14010.586），LUT 100083 / FF 47710，failing 16888→9137；worst 换源 `id2ex_ip → mdu/busy_3_5/D` 11.595 ns / 33 级（`ip → callFold` 的 RAS 合法性 → 原因 → MEM 例外 → kill 同族）。probe：`n1 dst0→busy` 12.374→8.232、`n2 dst0→res_redirectTarget` 12.634→无路径、`n3 dst0→nbusy` 12.374→9.776、`n4 srcAIdx→pushEntry` 12.656→无路径；`i1 d1Ctrl→id2ex` 11.151→10.503、`i2 ibuf→d1Ctrl` 10.319→8.846；`g1` 10.711→11.002、`g2` 9.546→9.750、`g5` 10.814→11.382、`g6`–`g8`（fpSlow 族）无路径。族换源：top-100 起始 `dst0` 98→0、`srcAIdx` 2→0，改为 `ip`=97 / `ctrl_alu`=3（终点 `id2ex_srcA/srcC` 的 CE 为主）；`res_redirectTarget` 26→4。
- **历史注入**（把合法性树与 FP 译码放回 EX，server207）：WNS −2.705、worst `dst0→busy_2_7` 12.374 ns、`n1` 12.374 / `n2` 12.634 重现、top-100 `dst0`=98；`cp`+md5 还原回绿。
- **历史周期**：同镜像 A/B（改前/改后/还原三份独立重建）275/275 逐镜像拍数相等（合计 2804278，与 036/038 同），S12–S18 20/20 不变。
- **历史前提修正（同批）**：`idSecondCycle = true` 曾被配置改写在合并中丢掉（`WuqingTinyBaseConfig` 回到单拍 ID）；该条把该行按原文恢复。

**历史 RAS 例外杀停锥（`id2ex_ip → callFold → rasExc → kill`）**：039 后 worst 是 `id2ex_ip_reg[5] → mdu/busy_3_5_reg/D` 11.595 ns / 33 级（logic 2.290 / route 9.305 = 80.3%），top-10 有 8 条同族换成 `id2ex_ip → id2ex_*_reg/CE`（11.463 ns / 32 级），另有 `id2ex_ip → mem/res_*`（11.464 ns / 35 级）。逐级分解：**S1 `ip → callRetAddr`（`ip + 4`）11 级 / 1.352 ns**；**S2 `callRetAddr → callFold/rasExc` 4 级 / 1.620 ns**；**S3 `rasExc → MEM 例外派发（含 cfx 地址选择）` 7 级 / 2.682 ns**；**S4 `MEM → Gewu permDenied/entryPulse → MEM` 8 级 / 3.677 ns**；**S5 `excpValid → mdu.killValid → busy D` 3 级 / 2.040 ns**。⇒ 锥的形状是「EX 的 RAS 合法性 → MEM 例外脉冲 → Gewu 权限/入口 → 返回 MEM 的 `excpValid` → 杀停」，不是 RAS 读口或忙位译码。

- **历史改动**：①`ip + 4` 在 ID 计算并随 `id2ex.ipPlus4` 寄存，EX 的 `callFold` 比较、被压栈的返回地址与所有顺序 `nextIp` 共用；②MDU 杀停边界由 MEM 例外脉冲改为 WB 提交重定向（`killValid := wbRedirect`、`killSeq := wbSeq`）：MEM 例外仍在当拍冲掉 EX/ID 与 `id2exValid`，而被冲杀的指令必在下一拍带重定向提交，同拍仍在 `*Done` 的多周期单元由新增的入队门 `pushKilled` 丢弃；038 的同拍发射 kill 随之删除；③`id2ex` 载荷寄存器只由 `idFire` 使能（年轻指令由 `id2exValid` 丢弃），把 `mem.flushYoung` 移出该 CE。不改延迟/拍数。
- **历史候选否证**：A'「`rasExc` 整体在 ID 寄存」会读到早一拍的 RAS 状态——call/ret 与上一个 RAS 提交（WB）可同拍出现在 ID，折叠判定会错（`raBusy` 只挡 RA 写、不挡 RAS 操作提交），故只上移纯 `ip+4`；C「ID 侧 `d1Ctrl→srcA` 单独寄存」会改流水 (+1 拍) 且它不是本锥。
- **历史 100 MHz**（同 flow，server208）：WNS **−2.960** / TNS −14939.604（base −1.734 / −5222.694），LUT 100228 / FF 47642，failing 9137→22056。锥本身被切掉：probe `p1 ip→mdu/busy_*` 无路径（base 11.595 ns / 33 级）、`p2 ip→id2ex CE` 11.463→9.674（32→15 级）、`p3 ip→mem/res_*` 11.464→11.817（35→29 级）、`p5 ip→gewu entryPulse` 9.881→9.756（30→23 级）、`g1 ras→id2ex CE` 11.002→9.737（22→14 级）；族换源：top-100 起始 `id2ex_ip` 97→0。但整体 WNS 反而差 1.23 ns（未触及锥一起变慢），新 worst `wbq/entries_2_grp → mem/pushEntry_data` 13.149 ns / 30 级；同 flow 同载荷确定性（整体回退后 server207 重 P&R 与 base 逐项相同：WNS −1.734 / TNS −5222.694 / LUT 100083 / FF 47710），按 `Process-07 §5c` 只作 candidate，合并后由主会话重测。
- **历史注入**（三处改动整体回退，server207）：生成载荷回到 base 的 `4e18bbe5e954`，该载荷重 P&R 与 base 报告逐项相同、`p1` 11.595 ns / 33 级与 `p2` 11.463 ns 重现；`cp`+md5 还原后载荷回 `1c799c0eb36b`、run.sh 两段回绿。
- **历史周期**：同镜像 A/B（改前/改后/`cp`+md5 还原三份独立重建）275/275 逐镜像拍数相等（合计 2804278，与 036/038/039 同），S12–S18 20/20 不变；改后与还原两次独立构建的载荷相同。

**历史 canonical 时序摘记**：
- canonical（master `8fa93d6f3`，041 合入后，2026-12-14）：同 flow 100 MHz ⇒ WNS −0.220 / TNS −3.078 / failing 99 / LUT 88050 / FF 48171（`Design State: Routed`）——041 写口拆分 0 拍但本放置使 canonical 由 +0.054 退到 −0.220（`Process-07 §5c` candidate 对齐）；当时 100 MHz 需继续收敛。
- canonical（master `54b93f7f2`，048 合入后，2026-12-14）：同 flow 100 MHz ⇒ WNS +0.054 / TNS 0 / failing 0 / `Design State: Routed`，当时 100 MHz 达标；但余量仅 0.054 ns，未到上板判据 ≥ +0.5 ns。后续余量任务（041/045）与 FPGA 收口任务以此为基线。
- canonical（master `e6950f247`，047 合入后，2026-12-13）：同 flow 100 MHz ⇒ WNS −1.120 / TNS −1922.713 / failing 6323；worst `id2ex_ipPlus4_reg[26] → nbusy_3_10_reg/D` 10.949 ns（logic 1.395 / route 9.554，87%），即 core scoreboard 写口；047 的 candidate +0.011 未在 canonical 复现，属放置/锥换源；当时 100 MHz 收口落在 040/041/042 的写口结构整改上。
- canonical（master `e2aeb4d7e`，046 合入后，2026-12-13）：同 flow 重建 `WuqingTinyFPGAConfig`、server208 100 MHz ⇒ WNS −0.405 / TNS −26.766 / failing 202、`Design State: Routed`；距 100 MHz 仅 0.405 ns。后续以本条为比较基线。
- canonical（master `b2dea79d4`，044 合入后，2026-12-13）：从 master 补丁集重建 `WuqingTinyFPGAConfig`，server208 同 flow 100 MHz ⇒ WNS −1.614 / TNS −4843.060 / failing 10944、`Design State: Routed`。044 的 candidate −2.960 属单次放置响应（039 candidate 为 −1.734），官方口径取本条；后续任务以 canonical 为比较基线。

**历史 WB 入队锥与放置 A/B（`wbq/entries_* → mem/pushEntry_data`）**：044 之后 100 MHz 的 AltSpread candidate 臂 worst 是 `wbq/entries_2_grp_reg[1]/C → mem/pushEntry_data_reg[4]/D` 13.149 ns / 30 级（logic 2.711 / route 10.438 = 79.4%；canonical 同族 worst 11.638 ns）。路径形状：`wbq` 条目 → MEM `pushEntry.data` 选择（160/103 脚的 `_wb_io_rfGrp` / `res_redirectAtWb` 选择网）→ MEM `auxIdx` → RAS 63:1 条目读出（MUXF7/F8 + CARRY4 链）→ ID `auxData` 转发 mux → 回 MEM `pushEntry.data`，物理跨度 41×152 个 slice（X58–99、Y46–198，纵跨约 3 个时钟区）。同载荷（318 文件逐字节相同）两臂：A `AltSpreadLogic_high` / `Default` ⇒ 13.149 ns / 30 级、post-place 12.458 ns / 29 级、WNS −2.960 / TNS −14939.604；B `Explore` / `Default` ⇒ 12.112 ns / 28 级、post-place 11.630 ns、WNS −2.152 / −5028.091。B 把该锥压到 35×80 个 slice（Y198–278），`res_redirectAtWb` 网 0.649→0.124 ns ⇒ 放置解释约 1 ns；紧凑放置后仍有 28 级、route 9.53 ns、160+ 脚级（`_wb_io_rfGrp` 161→163）/ 129 脚的 mux 选择网不变 ⇒ 剩余约 2.1 ns 来自结构（mux 链深度 + 选择网扇出），须在 RTL 侧切。

**历史 MEM 辅助读口寄存（`wbq → pushEntry.data` 锥切段，2026-12-13）**：037 的 A/B 判「放置约 1 ns、剩余 ~2.1 ns 属结构」后，本件在 MEM 辅助读口的读出值上加一级寄存：`auxCaptured` 在块复制 `rd2rd`/`rb2rb`/`rf2rf` 与分类 `ftcls`/`focls` 读元素的那一拍捕获 `auxVal`（已含 `sdd/spec/SimRISC-00 §2.1-§2.4` 的 0 号寄存器合成，且只在该拍使能；`stm` 只在请求拍用 `auxVal` 作写数、`crr` 不写 `auxCaptured`），写回 push 在下一拍从它取数（`pushAuxKind` 选 `auxCaptured` 或分类器输出）。读地址、`wbq` push 握手与 fire 拍均未变 ⇒ 拍数与语义不变。逐段（037 B 臂 28 级，源 C→Q 0.224 ns 另计）：`wbq→mem` 1.398、`mem→ras` 2.266、RAS 63:1 条目读出 3.570、`mem` 尾段（`auxVal`→分类器→`pushEntry.data`）4.654，合计 12.112 ns；切点在 RAS 读出（累加 12.487 ns）⇒ 两段 7.458 / 4.654 ns。
- **历史 100 MHz**（canonical flow：synth=default / place=AltSpreadLogic_high / route=Default）：改前臂 WNS −2.960 / TNS −14939.604 / failing 22056 / LUT 100228 / FF 47642；改后臂 WNS −1.188 / TNS −1512.826 / failing 5284 / LUT 100307 / FF 47680（canonical `b2dea79d4` 基线 −1.614 / −4843.060 / 10944）。载荷：改前 `dd1a72aa2995`、改后 `7ad25505de48`，两臂只差 `WuqingMemory.sv`；改前与 037 B 臂 `2b4fd590eeea` 的 318 个网表文件中 317 个逐字节相同（唯一差异 `GewuFile.sv`）。
- **历史 probe（同一 `report_timing` 组）**：改前 `wbq→pushEntry` 13.149 ns / 30 级、`auxCaptured` 单元 0；改后 `auxCaptured→pushEntry` 无路径、`wbq→auxCaptured` 10.138 ns / 17 级、`auxCaptured→wbq 条目 data` 8.637 ns / 15 级；残留 `wbq→pushEntry` 11.054 ns / 21 级 与 `cur_*→pushEntry` 11.131 ns 属窄 load 旧值合并，本件未切。
- **历史跨度**：改后 `wbq→auxCaptured` 的单元跨 Y 174 行、`auxCaptured→wbq data` 跨 Y 95 行，两段都是布线主导（逻辑各 1.4–1.6 ns）。
- **历史族换源**：改后 top-100 起始 `wbq/entries_* → mem/pushEntry*` 8→0；改后 top-100 前四族 `cur_blkAddr→dData` 40（worst −1.188）、`id2ex_ctrl_opWidth→pushEntry_data` 33（−1.147）、`id2ex_ctrl_mem→mask_*` 25（−0.856）、`cur_blkAddr→pushEntry_data` 2（−1.094）。
- **历史周期/功能**：同镜像 A/B（改前/改后/`cp`+md5 还原三份独立重建）275/275 逐镜像零拍差（exec delta 直方图 `{0: 103262}`、issue gap `{0: 102987}`、合计 2804278 拍），S12–S18 20/20 且三份 asserted families 全等 ⇒ 本切法不需要重标周期表；275/275 签名 + 40/40 trace + 44 例 `cs.*`/`sc.*`/control-flow + 96 例 RAS/块复制/分类/ldm-stm/call-ret 专项（1713 检查点、321 故障槽）三态全绿。三份 trace 模拟器 md5：改前与还原同为 `8797fbe8…`（还原后逐字节复现改前）、改后 `4f116452…`。
- **历史负结论**：`pushEntry.data` 按源拆分（0 拍）只压尾段、单独不足（切点后尾段仅 8.637 ns）；`wbSecondCycle` 仍不需要。未决：窄 load 旧值合并锥（11.131 ns）与 `wb↔ras` 上百行的跨度要分开处置（前者改采样点或 +1 拍，后者是 floorplan/放置）。

**历史 MEM 块传送辅助读口（`auxIdx` 去对齐比较器，2026-12-13）**：046 后 100 MHz（032/044 flow）的 `cur_blkAddr→dData` 族（AltSpread candidate 40 条；canonical 放置换成 `blkIdx→dData` 24 条）是块传送请求的辅助读口地址：BLK 把 `auxGrp/auxIdx` 写在 `when(!aligned)` 的 `otherwise` 里，Chisel 末尾连接把 `aligned` 并进 `auxIdx` 的优先级选择器；读地址 → RF/RAS 63:1 读出 → `auxVal` → `memReq.wdata` → 核心 lane-swap/shift → `dData` 的锥因此从地址加法器起。canonical 放置 worst（`blkIdx→dData` 10.385 ns / 21 级，logic 1.856 / route 8.529）三段：MEM 前段 4.040、RF/RAS 63:1 读出 3.552、`auxVal→dData` 尾段 2.570。
- **历史改动**：① BLK 请求的 `when(store){auxGrp,auxIdx}` 移出 `!aligned` 分支；② 请求的 `wdata` 对非 store 置 0（`WuqingCore` 在 `we` 低时取 `getBits`，写数不进请求）。读地址取值、请求 fire 拍、`auxCaptured` 与 `stm` 的请求拍读均未变 ⇒ 0 拍。
- **历史 100 MHz**（032/044 flow；pre = zzx202 / post = server207，同载荷族）：pre WNS −1.188 / TNS −1512.826 / failing 5284（与 046 post 臂逐位相同）、post WNS −0.424 / TNS −185.507 / failing 1610，LUT 100307→100280、FF 47680→47699。ΔWNS +0.764、failing −69%、TNS −88%。canonical −0.405 是当时 flow（`synth=runtimeoptimized` / `route=Explore`）；同 flow 复测 postc（与 post 同载荷）⇒ WNS +0.011 / TNS 0 / failing 0（当时 100 MHz 达标）、LUT 102650 / FF 48125（canonical 102697 / 48122）。
- **历史 probe**：`b1 cur_blkAddr→dData` 11.240 ns / 19 级 → 7.337 ns / 6 级、`b2 cur_blkAddr→pushEntry_data` 11.131 / 19 → 无路径、`b4 blkIdx→dData` 11.216 / 19 → 9.798 / 18；`a1 wbq→pushEntry` 11.054→8.634、`a2 mem/cur→pushEntry` 11.131→9.118。
- **历史族换源**：top-100 `cur_blkAddr→dData` 40→0；新 worst 族 `mrptrReg→sourceMask` 47 条（−0.406）与 `mrptrReg→nbusy` 31（−0.394），再次 `id2ex_ctrl_opWidth→pushEntry_data` 10（−0.424，即 WNS）——都属 RAS 状态/EX 控制扇出，不在 MEM。
- **历史周期/功能**：同镜像 A/B（pre / post / `cp`+md5 还原三份独立重建，还原态模拟器 md5 与 pre 逐字节相同）275/275 逐镜像零拍差（exec `{0: 103262}`、gap `{0: 102987}`、合计 2804278 拍），S12–S18 20/20 且三态 asserted families 全等；275/275 签名 + 40/40 trace + 44 例 `cs.*`/`sc.*`/control-flow + 96 例 ldm/stm/块复制/分类/RAS（1713 检查点、321 故障槽）三态全绿。
- **历史注入**：源回退到 pre ⇒ 重导出的 `WuqingMemory.sv` md5 回到 `c37c46f6…`（pre 网表），pre 臂 `cur_blkAddr→dData` 40 条与 `b1` 11.240 ns 重现；`cp`+md5 还原回 post 网表 `3180a69a…`，与 P&R 载荷逐字节相同。
- **历史未选组（窄 load 旧值合并）**：`io.auxData` 在响应拍与 `loadValue` 合成 `pushEntry.data`；canonical 下 9.611 / 9.565 ns（slack +0.42/+0.30）不违反，032/044 flow 下的 11.054/11.131 属本件同一条读口锥（改后 8.634/9.118）。把采样点提前一拍会与 WB 写同拍读到旧值（`rf` 辅助读口无 WB 旁路），需 +1 拍或接受语义窗口 ⇒ 顺延另立。

**历史 scoreboard 写口按 bank 分层（2026-12-13）**：`nbusy`/`ntag` 原来是 5 条动态 `(grp, idx)` 写（置位 dst0/dst1/块区间、WB drain 清位、`cs.*` 条件为假的 EX 出口清位、重定向整清），每条在 4x64 位前共用一棵组/索引译码树。改成 4 个独立 bank 寄存器组、每组一个写口：`grp` 2→4 一位热码，目的索引在 ID2 预译码成 64 位一位热码（随 `d1Ctrl` 寄存；`lr` 预译码 `srcAIdx`），写口只做 `bank_en & idx_onehot`；`ntag` 的 32 位属主 tag 只写被选中 bank（不进组/索引译码）；三条清位与重定向整清同拆；块目的仍是按 bank 的区间比较。
- **历史实测**（032/044 flow，pre/post 同载荷对比，server207）：LUT 100280→94277（−6003）、FF 47699→47878（+179）、WNS −0.424→−0.653、TNS −185.5→−628.6、failing 1610→3725。
- **历史 flow**（当时 canonical flow）：postc 臂 WNS −0.847 / TNS −1723.371 / failing 6861 / LUT 97400 / FF 48248（canonical 是 Gewu 搬迁前网表的 +0.011 / 0；同 flow 对比 ⇒ 本放置下 −0.858），worst `id2ex_ipPlus4→res_redirectTarget/D` 10.732 ns / 28 级。
- **历史限制族**：仍是 RAS 状态 → EX 合法性 → MEM 例外 → 重定向整清 的杀停锥（pre 由 `mrptrReg` 发射：`→nbusy` 72 条、`→sourceMask` 76 条；post 换由 `topReg` 发射：`→escapeIp` 82、`→nbusy` 33、`→res_redirectTarget` 20）——写口译码从不在锥上，WNS 差 0.229 ns 是布局对网表扰动的响应（`Process-07 §5c` candidate），本放置下未见时序收益。
- **历史 probe**：`nbusy` D 端点 254→256、`ntag` CE 8128→8192；`p1 ras→nbusy` 10.484/21 级 → 10.658/22、`p3 id2ex→nbusy` 10.445/24 → 10.571/25、`p4 wb→nbusy` 9.981/16 → 9.819/11、`p5 mem→nbusy` 9.566/18 → 9.398/18、`p9 id2ex→ntag CE` 9.422/13 → 10.065/14、`g2 ras→ntag CE` 8.315/12 → 8.976/16；`ntag` 的 D 从 `ras`/`id`/`wb` 三组始终无路径（tag 数据只从 `seqReg` 写入）；top-100 里终点在 `nbusy/ntag` 的条数 31→19；g1–g8：6.761/8.976/6.111/6.886/9.951/无路径/9.915/9.380（pre 7.356/8.315/7.411/8.188/8.477/无路径/9.588/8.562）。
- **历史结论**：结构整改的收益是 LUT −6% 与「4 个 bank 各一写口、索引不进译码」，0 拍、S12–S18 不变；要动这条 WNS 需另立任务处理杀停锥本身。

**历史 RAS 写口按物理槽分层（2026-12-14）**：`WuqingRas.entries`（63×64）原来由 3 条动态 6 位索引写（PUSH/SPILL/SETTOP/FOLD 写 `topPtr`/`pushPtr`，软件 `raN` 写 `phys(wIdx)`）共用一棵 6→63 译码，译码网直接扇到 4032 个 CE（probe：`topPtr` 最大 `FLAT_PIN_COUNT` 34315，CE 由 63 条译码网驱动，D 是 4032 条逐位 mux 网）。改成每个物理槽一个独立写使能 `wrEn & wrOh(i)` + 一条共享 64 位写数据总线：`selTopOh` 是 `topPtr` 的一位热码寄存器（`topPtr` 的下一拍值在本拍已知，`pushPtr` 是它的循环左移 1 位），软写 `selWrOh` 由 WB 队列的下一拍队首（`WuqingWbQueue.popNext/countNext` → `WuqingWriteback.rasWEnNext/rasWIdxNext`）与 `topPtrNext` 预译码后寄存；FOLD 写数据取影子 `topReg ± (1<<48)`，不再 63:1 回读。
- **历史 probe**：`topPtr→entries CE` 7.723 ns / 4 级 → 无路径，`selTopOh→entries CE` 3.857 / 1 级、`selWrOh→entries CE` 3.667 / 1 级；`ras→entries D` 8.564 / 2 → 5.373 / 3、`wb→entries D` 9.629 / 2 → 9.230 / 2、`topReg→entries D`（FOLD 写数）无路径 → 5.373 / 3；entries D 网 4032 → 64、CE 网 63 不变；`topPtr` 最大 `FLAT_PIN_COUNT` 34315 → 129。g1–g8：g1 6.761→7.194、g2 8.976→7.989（16→13 级）、g3 6.111→4.984、g4 6.886→7.925、g5 9.951→8.886（19→15 级）、g6 两臂无路径、g7 9.915→9.557、g8 9.380→8.570。
- **历史 100 MHz**（032/044 flow，zzx202 12 线程；pre = 040 post 网表同 flow）：pre WNS −0.653 / TNS −628.626 / failing 3725 / LUT 94277 / FF 47878 → post WNS −0.586 / TNS −682.332 / failing 3495 / LUT 84063 / FF 47976 ⇒ LUT −10214（−10.8%）、FF +98、WNS +0.067。canonical 最新（flow，master 047 合入后）WNS −1.120 / failing 6323 / LUT 102694 / FF 48126；post 网表换到 flow（runtimeoptimized / AltSpreadLogic_high / Explore，与 canonical 同 flow）复测：WNS −0.245 / TNS −18.199 / failing 312 / LUT 87729 / FF 48314 ⇒ 同 flow 比 canonical +0.875、failing −95%、LUT −15k（当时 100 MHz 仍差 0.245 ns，属 candidate）。
- **历史族换源**：pre top-100 起点 95 条 `ras`（终点 Gewu/MEM/scoreboard，worst `topReg→nbusy_3_11/D` 10.658 ns / 22 级）；post top-100 起点 `mdu` 97 条 → `ntag_*` CE（worst `fpDone→ntag_2_17[23] CE` 10.574 ns / 23 级）；postc（flow）top-100 起点 96 条 `id2ex_ipPlus4 → nbusy`（worst 9.960 ns / 26 级）⇒ 写口译码族在两种 flow 的 top-100 都消失，限制族换源到 039/040/048 已记录的 scoreboard 写口/杀停锥。
- **历史功能/周期**：275/275 签名（golden = wuming RTL）+ 40/40 trace + RAS 专项 16 槽（三层 call/ret、软建 4 连弹、RACNT=0 写 ra62、两连 spill、FOLD@1+62 push+spill、D4b fill+62 push+spill、RASOF/RASUF、软写 ra63/62/0）在 post / 源回退 / `cp`+md5 还原三态全绿；同镜像 A/B 三态 275/275 逐镜像零拍差（exec `{0: 103262}`、gap `{0: 102987}`、合计 2804278，与 040 相同），S12–S18 20/20 且三份 `calib` 逐字节相同。注入：源回退 ⇒ `WuqingRas.sv` 回到 pre md5 `7980c573…`、载荷回 `958fc596834c`、「一位热码寄存器存在」断言红；`cp`+md5 还原 ⇒ 网表回到 `bb3e6cc7…`、载荷 `6cfe9cb278f0`、断言回绿。

**历史寄存器堆写口按 bank 拆分（2026-12-14）**：`WuqingRegFile.mem`（4 bank × 64 × 64 位，bank2 = RA 不可达）原由一条动态 `when(wEn && wGrp =/= 2) mem(wGrp)(wIdx) := wData` 写：2 位 `grp` + 6 位 `idx` 直接译码到 3×64 个槽的 CE（5 级 LUT，`entries_*_idx` 最大 `FLAT_PIN_COUNT` 109）。改成三个独立数组 `rdMem/rbMem/rfMem` + 写口 `wBankOh(4)`（`grp` 2→4 一位热码）/`wIdxOh(64)`（槽一位热码）/共享 `wData`；每 bank 的 CE 只做 `bankOh & idxOh`（1 级 LUT）。一位热码在 WB 入口（`WuqingWbQueue.popNext/countNext`，即下一拍队首）预译码后寄存一拍（`rfBankOhReg/rfIdxOhReg`，68 FF），预译码谓词与 `rfWe` 同口径（`ra`、`rd0`/`rb0` 丢弃，`rf0` 接受）；`WuqingCore`/`WuqingBench`/`WuqingIdHarness` 接线同步，bench/IdHarness 预置写口保留组合译码（`wbBankOh` 与 `wbEn` 同谓词 `wrEn && wrGrp=/=RA`）。0 拍。
- **历史 probe**（032/044 flow，pre = 048 post 网表）：`entries idx → 槽 CE` 8.378 ns / 5 级 / 源网 fanout 109 → `rfIdxOhReg → 槽 CE` 8.629 / 1 级 / fanout 2、`rfBankOhReg → 槽 CE` 9.535 / 1 级（route 主导：logic 0.31/0.30，route 8.32/9.23）；写数据 D 6.232/2 → 5.824/2；CE 引脚 12288、CE 网 192、D 网 192 两臂不变。结构判据：pre 的 6 位 idx 寄存器到 CE 有路径；post 的 `w1/w2` 目的端 12288 且均为 `NO_PATH`（非空集合），`rfIdxOhReg`/`rfBankOhReg` 到 CE 有路径。
- **历史 100 MHz**（032/044 flow，zzx202 12 线程；pre 与 048 post 逐位相同）：pre WNS −0.212 / TNS −0.983 / failing 7 / LUT 83854 / FF 47870 → post −0.431 / −42.965 / 323 / 84873 / 47839（ΔWNS −0.219、LUT +1019、FF −31）；postc（flow）−0.220 / −3.078 / 99 / 88050 / 48171（canonical +0.054 / 0 / 88012 / 48104 ⇒ 同 flow −0.274、LUT +38、FF +67）。
- **历史族换源**：pre top-100 起点 `id2ex_ipPlus4 → escapeIp` 35 条（worst +0.019）、`→id2ex_srcA` 13 条（−0.212）；post 换成 `topReg/mrptrReg → escapeIp/escapeIntrMask/trapNum`（RAS 状态→例外锥，worst −0.431）；postc 的 flow worst 是 `wbq/entries_2_grp → dData` −0.220，另有 `id2ex_ipPlus4→escape*`；写口译码族两 flow 都不在 top-100。
- **历史功能/周期/注入**：275/275 签名 + 40/40 trace + 21 检查点写回专项（rd/rb/rf 三 bank、`rf0` 掩码、`set.w`/`or.w` wyde lane、`rrrr` 双目的与 `rd0` 半丢弃、`ldm` 块写）在 post / 源回退 / `cp`+md5 还原三态全绿；同镜像 A/B 275/275 零拍差（exec `{0:103262}`、gap `{0:102987}`），S12–S18 20/20；还原态模拟器与 post 逐字节相同（`bc50f5b9…`），注入态与 pre 相同（`121db2d7…`）。注入：源回退 ⇒ `rfIdxOhReg` 标记 0、载荷回 `6bc0975b29d4`；`cp`+md5 还原 ⇒ 载荷 `b18ae5f1100a`、标记回 1。

**历史 MEM 例外杀停改 WB 提交 + wbq 按 tag 丢弃**：上一版切段后两 flow 的 100 MHz top-100 都落在杀停链：flow `id2ex_ipPlus4 → nbusy` 96 条（9.960 ns / 26 级），032/044 flow `mdu/fpDone → ntag_* CE` 97 条（10.574 ns / 23 级）。逐段（base routed 报告，源 Q→D 另计）：
- `id2ex_ipPlus4 → nbusy`：**S1** `ipPlus4 → callFold/rasExc` 0.94 ns / 4 CARRY4；**S2** `rasExc/res_exc → entryCauseR` 1.62 ns；**S3** `entryCauseR → gewu/cfxPermDenied` 4.38 ns；**S4** `permDenied → mem.excpValid → flushYoung` 0.92 ns；**S5** `flushYoung → id2exKill → nbusy D` 1.63 ns。
- `fpDone → ntag CE`：**T1** `fpDone → fpReady/entries tag mux` 1.16 ns；**T2** `tag` 减法比较 `pushKilled`（7 CARRY4）2.39 ns；**T3** `pushKilled → mdu.wbqPush.valid → wb.rf0Push/rf0InFlight` 1.00 ns；**T4** `rf0InFlight → ID sbBusy/outValid` 3.54 ns；**T5** `ID → ntag CE` 1.90 ns。
- **历史改动**：①MEM 例外只登记该指令的写回结果（`exc`/`redirectAtWb`/`curSeq`），删除 `WuqingMemory.flushYoung` 与 Core 的同拍杀停（`redirectPending`、`id2exKill` 的 MEM 项、`nbusy` 整清的 MEM 项、`ex.mcFlush`）；`id2exValid`/EX 接受只由 WB 提交重定向清。②`WuqingWriteback` 在 wbq 入队口按程序序 tag 丢弃：`wbq.push.valid = push.valid && !(redirectNow && isYounger(push.tag, commit.seq))`，重定向指令自身（含块传送的部分效果）保留。`WuqingMdu.pushKilled` 的比较不再挂在入队有效位（入队由 wbq 丢弃），只保留在 `fcsrWe`/`retired` 的副作用抑制上（`pushYoung`，队列接受被丢弃的 push，单元须自行压掉该结果的架构副作用）；`*Killed` 只做占位释放。③忙位释放在 WB drain（`ntag` 属主比较）与入队丢弃点，重定向 `nbusy` 整清留作兜底。`WuqingBench` 同步。0 拍。
- **历史实测（100 MHz，12 线程；pre = server207，post/postc = zzx202）**：032/044 flow（`synth=default`/`AltSpreadLogic_high`/`Default`）pre WNS −0.704 / TNS −351.919 / failing 1814 / LUT 83967 / FF 47775 → post WNS −0.212 / TNS −0.983 / failing 7 / LUT 83854 / FF 47870（ΔWNS +0.492、failing −99.6%）；flow（`runtimeoptimized`/`AltSpreadLogic_high`/`Explore`）postc WNS +0.054 / TNS 0 / failing 0 / LUT 88012 / FF 48104（canonical 最新 −0.245 / TNS −18.199 / failing 312 ⇒ 同 flow +0.299，当时 100 MHz 达标）。probe：`k1 ipPlus4→nbusy` 10.210（−0.350）→ 6.977（+2.959）、`k2 fpDone→ntag CE` 9.634（+0.071，pre 放置为 met）→ 9.771（+0.222）、`k3 ras→nbusy` 10.396→6.860、`k6 mem→nbusy` 9.334→7.673。
- **历史族换源**：pre 违例 top-100 起始是 RAS 状态/杀停族——当时文档上一版基线（zzx202）`fpDone → ntag` 97；本件 pre（server207）`racntReg → {escapeIntrMask 56, syncNum 12, escapeIp 10, nbusy 7, res_redirectTarget 5}` 96。post 的违例 top-100 里 `fpDone → ntag`、`nbusy`、`ntag` 终点全为 0（`fpDone→ntag` 只剩 +0.222 的非违例路径），换源到 `id2ex_ipPlus4_reg[3] → id2ex_srcA_reg[5]_rep/D` 9.834 ns / 19 级（−0.212）；postc 全设计 0 违例（pre 起始 `id2ex_ipPlus4 → nbusy` 96→0），新 worst `fbus/tsi2tl/addr → buffer RAMA_D1`（+0.054）。
- **历史功能/周期**：275/275 签名（golden = wuming RTL）+ 40/40 逐字段 trace + 44 例 `cs.*`/`sc.*`/control-flow + 96 例 ldm/stm/块复制/分类/RAS（1713 检查点、321 故障槽）+ `trap`/`escape`/`cfx2rd`/`cfx2rc` 5 例在 post / 源回退 / `cp`+md5 还原三态全绿；同镜像 A/B 275/275 逐镜像零拍差（exec `{0: 103262}`、gap `{0: 102987}`、末条退休拍合计 13061617），S12–S18 20/20 且三态 asserted families 全等，还原态模拟器与 post 逐字节相同。

### 6.5 新结构频率实测记录（2026-12-15，只作记录；非目标/非判据，历史事实口径）

> 本节记录 2026-12-14 流水结构重整后（050–054 合入、Gewu 共享接口复用）在 `WuqingTinyFPGAConfig`（生产 `traceField=false`）上的 50/100 MHz 实测。**100 MHz 不作目标、50 MHz 也不是可接受的退化目标**；频率实测**只作记录**，**非目标、非判据、无降档目标**，不以本节数字作为目标或通过阈值；重整前数字见 §6.4 历史对照，不作依据。运行期证据目录内的 `run.sh` 保存结构检查、输入绑定、路径分类、文档/状态核对与注入还原复验。

- **输入与流程**：交付补丁集私有树 `check-patch-tree` 13 补丁集/547 patches OK、`check-source-state` chipyard `base+1 clean=True content=OK`；从交付源重建 `WuqingTinyFPGAConfig` fresh gen-collateral（357 文件；321 payload 网表 + 版图壳体），elab 打印 `WuqingCore: params`/`WuqingGewu`；payload `06a5dd677657`（由 fresh gen + 版图壳体现场重算，与两频 P&R 日志一致）；flow = `synth=runtimeoptimized / place=AltSpreadLogic_high / route=Explore / threads=32`，50 MHz 节点 zzx202、100 MHz 节点 server208，报告均为路由后（`Design State: Routed`）；不重建 bit 上板。
- **资源与时序（只记录）**：50 MHz WNS `+1.832` / TNS `0.000` / failing `0/172646` / LUT `93923` / FF `62699` / BRAM36 `64`（tile `68`）/ DSP `38`；100 MHz WNS `-3.113` / TNS `-19627.555` / failing `27018/172764` / LUT `95732` / FF `62737` / BRAM36 `64`（tile `68`）/ DSP `38`。
- **top-100 路径族（按报告现场统计）**：50 MHz top-100 100/100 为同一族 `ex2mem_inst_reg → MEM 辅助读口（经 ID/RF/RAS 读口）→ WumingClassify/打包 → mem/resBuf_*_data_reg`（58 个按位/目的展开子族）；最差 18.079 ns（logic 2.847 / route 15.232 = 84.3%，30 级，slack `+1.832`），路径形如 `semiWindow` 等输入译码驱动 `auxGrp/auxIdx` 选择 → ID 辅助读口 → `auxVal` → 分类器/迭代打包 → `resBuf_*_data` 写。100 MHz top-100：91 条为 `ibuf/head_inst → ID 译码/四组读口/前推/第三源锁存` 的 42–43 级单拍 ID 长组合锥（36 条 43 级最差 slack `-3.113` / 12.350 ns；55 条 42 级 worst `-3.024`），另 3 条为脚本归 `Frontend 段内` 的 `head_inst → head_inst` 44 级长组合锥（worst `-2.907`，同样登记为结构问题，不计入 ID 段内 91 条）；5 条为上述 `ex2mem_cfx → mem/resBuf_*_data` 族（28 级 worst `-2.969` / 12.593 ns），1 条为 ID 段内经 RAS 读口的捕获路径 `head_inst → id/qValB`（25 级，12.404 ns，预算内级内组合）。
- **结构归类（对照 §1.2/附录 B/C 允许表）**：
  - **Gewu 边界**：`WuqingCore` 直接复用共享 `GewuFile`（无私有 wrapper、无复制状态），`id`/`wb` 读输出捕获到核寄存器（`id2ex`/`wb.chk*`/`redirTargetR`），`excp`/`escape` 经 Gewu 输入寄存器提交并寄存输出 `redirect`，`intr` 按寄存协议等待；静态结构检查 37/37 PASS。50 MHz 定向 probe：WB 寄存状态→Gewu 寄存器最差 12.541 ns（7 级，<15 ns），Gewu 寄存器→核捕获/内部寄存器最差 9.554 ns（7 级，<15 ns）；无 Gewu 组合直通/长路径。
  - **核级间**：`id2ex`/`ex2mem`/`mem2wb` 寄存边界存在，153 条模块输入赋值均落在 §1.2/附录 B/C 允许分类（含 Gewu 组合读捕获、MEM 辅助读口、MEM 重定向、WB 写口/前推回 ID、RAS 读口/影子、MDU/结果队列）；无未列入允许表的跨级组合数据直通；静态结构检查 PASS。
  - **top 路径归类与结构问题**：50 MHz top-100 全部为「跨模块（允许表 B2 辅助读口 + 分类器/结果缓冲写）」的 18.0–18.1 ns 长路径 ⇒ 按口径**归为结构问题（应寄存/MCP 缺失）**，不作通过/退化理由；100 MHz top-100 的 91 条 ID/IBuf 单拍 42–43 级与 3 条归 `Frontend 段内` 的 44 级 `head_inst → head_inst` 均为「级内组合（段内长组合锥）⇒ 结构问题」，5 条为同一 resBuf 结构问题，1 条为预算内级内组合；「MCP 等待」类在 top-100 无条目。**因此不宣称结构通过**：Gewu 边界与静态允许表检查 PASS，但上述近 50 MHz 长路径、ID 长组合锥登记为结构问题，待另立 RTL 修复任务（本件不改 RTL）。
- **MEM 辅助读口→resBuf 长锥修复后实测（只作记录；非目标/非判据，历史事实口径）**：目标长锥按寄存边界修复后重新从交付源重建 `WuqingTinyFPGAConfig` fresh gen-collateral 与两频 P&R；50/100 MHz 仍**只作记录**、**非目标/非判据**，50 MHz 也不是可接受的退化目标。
  - **锥分解（修复前基线 worst `ex2mem_inst_reg[11] → mem/resBuf_13_data_reg[8]`，18.079 ns / 30 级 / route 15.232 ns = 84.3%）**：

    | 段 | 路径/所属模块 | delay (ns) | 级数 |
    |---|---|---|---|
    | 1 | `ex2mem_inst` 的 `semiWindow` 译码 → `auxGrp/auxIdx` 选择（`WuqingMemory` 顶层） | 4.149 | 4 |
    | 2 | `auxGrp/auxIdx` → `WuqingId`/`WuqingRas`/`WuqingRegFile` 辅助读口 → `auxData`/`auxVal` 0 号合成 | 6.750 | 11 |
    | 3 | `auxVal` → `WumingClassify`/`placeBeat` → `iter.push.bits` | 5.508 | 14 |
    | 4 | `resBuf(resCount)` 写数据选择/扇出 → `mem/resBuf_*_data_reg` | 1.413 | 1 |
    | — | 合计（Q→D 17.820 + C→Q 0.259） | 18.079 | 30 |

  - **修复结构（寄存边界，+1 拍）**：`WuqingMemIter` 读口请求由寄存状态（`curR`/`elemCur`/`auxReady`）驱动，响应捕获到 `auxCaptured` 寄存器；分类/打包与 `resBuf` 写只取 `auxCaptured`，不再把 ID/RF/RAS 读口与 `WumingClassify`/`resBuf` 写在同拍串联；`stm`/块复制/分类首元素多 1 拍填充，`blockModel` 由 `(1, 6, 2)` 变 `(1, 6, 3)`（模型 `1×N + 6×beats + 3`），275 镜像总 span **3507716** 拍、解码指令 **537679**（S5–S17 实测不变，S18 见 §6.3）；`semi` 服务号读由 `semiPending` 在 `accept` 后一拍固定读 `rd16`，`ex2mem.inst` 的输入译码不再驱动辅助读口。
  - **输入绑定与两频记录（fresh gen-collateral、只记录）**：交付补丁集私有树 `check-patch-tree` 13 补丁集/547 patches OK、`check-source-state` chipyard `base+1 clean=True content=OK`；fresh `WuqingTinyFPGAConfig` payload `bc51e6cf9d57` 由 fresh gen + 版图壳体现场重算并与 50/100 MHz P&R 日志一致；报告均 `Design State: Routed`。50 MHz WNS `+1.578` / TNS `0.000` / failing `0/172806` / LUT `94036` / FF `62746` / BRAM36 `64`（tile `68`）/ DSP `38`；100 MHz WNS `-2.202` / TNS `-4745.034` / failing `7448/172984` / LUT `95979` / FF `62814` / BRAM36 `64`（tile `68`）/ DSP `38`。
  - **top-100 路径族与结构归类**：目标旧族（`ex2mem_* → mem/resBuf_*`）50 MHz top-100 **100/100 → 0/100**、100 MHz top-100 **5/100 → 0/100**，fresh 两频 top-100 均消失；新 `auxCaptured`/`auxReady` 寄存边界在两频 top-100 均未出现，无新跨模块组合长锥（定向注入恢复旧组合路径/去掉寄存边界时结构断言可达 FAIL）。50 MHz top-100 现为：92 条预存 `MEM 状态/ready/redirect → EX/MDU 发射门 → fpSlow 内部` 跨模块路径（27 级，worst 18.339 ns，logic 2.309 / route 16.030，归为应寄存/MCP 遗留长路径）——该族为**结构预存**（本变更集只动 `WuqingMemory`/`WuqingParams`、未碰 `Core`/`Execute`/`Mdu`），其 18.339 ns worst 属**本次 P&R 延迟上浮**（056 50M top-100 末位 17.485、无 fpSlow 行）；故 50 MHz WNS `+1.832→+1.578` 的归因是「目标旧族 100/100→0/100 消除后，worst 由旧族 18.079 换源为预存 MEM→MDU 18.339 的路由重排上浮」，非旧族仍存。4 条 WB `pushIdx → wbq entries`（2 级 route 主导）、3 条 WB 写口/前推回 ID（允许表）、1 条 ID 段内 RAS 读口（23 级，16.993 ns）；50 MHz 放松流下 top-100 延迟 17.39–18.34 ns（均 ≥15 ns，只记录）。100 MHz top-100 为：83 条 `head_inst → ID/IBuf/Frontend` 单拍 40–44 级长组合锥（ID/IBuf 段内 54 条、Frontend 段内 29 条；最差 slack `-2.202` / 11.479 ns，属 ID 单拍长锥、另案裁定/修复）与 17 条同一预存 `MEM→EX/MDU/fpSlow` 跨模块路径（worst `-2.12`）。**不宣称整体结构通过**：目标族已按结构判据消除且无新跨模块长锥，但预存 `MEM→EX/MDU/fpSlow` 应寄存/MCP 长路径、50 MHz route 主导近周期路径与 ID 单拍 42–44 级长锥仍登记另立。

- **MDU 发射判定与单元启动分拍修复后实测（只作记录；非目标/非判据，历史事实口径）**：修复前目标长锥 `mem/state_reg[1] → EX/MDU 发射门 → fpSlow/remFo/rmagZ_reg[43]`（基线 18.339 ns / 27 级 / logic 2.309 / route 16.030 = 87.4%，50 MHz WNS `+1.578`；target family `mem/state → fpSlow` 结构问题）逐段分解（Q→D 18.116 ns + C→Q 0.223 ns）：

  | 段 | 路径/所属模块 | delay (ns) | 级数 |
  |---|---|---|---|
  | 1 | `mem/state_reg` → `mem/single` 响应/重定向组合 `singleRedirect`（MEM 单次状态/响应/重定向） | 4.154 | 5 |
  | 2 | `singleRedirect` → Core `flushYoung`/`ready` → EX/MDU 发射门 `mc.valid`（跨模块控制线） | 4.322 | 3 |
  | 3 | `mc.valid` → `fpSlow` 启动/内部状态装入（`divPend`/`passBitsZ`/`busR_a` 等） | 3.146 | 2 |
  | 4 | `fpSlow` 内部数据通路（`maZ` → 6×CARRY4 → `rmagZ`） | 6.494 | 17 |
  | — | 合计（Q→D 18.116 + C→Q 0.223） | 18.339 | 27 |

  - **修复结构（寄存/MCP 边界，0 拍）**：`WuqingMdu` 在 `issueFire` 拍捕获请求镜像 `busR`（既有寄存器）与新增 `launchR`，下一拍从寄存镜像 `lb = busR` 驱动 `imul`/`idiv`/`fpAdd`/`fpMul`/`fpFma`/`fpSlow` 的 `start`/操作数，删除 `ub = Mux(issueFire, ib, busR)`；EX/MDU 发射判定（`mc.valid`/`mc.ready`/`mcOlderBusy`/`flush`/`out.ready`）只驱动 MDU 发射请求寄存器（`busR`/`launchR`/`*Pend`/`dst`/`seq`/`wait`），不再与单元启动同拍串联；`fpSlow` 单元内部延迟结构不变（不改 wuming/Gewu/`sdd/`）。各 MDU 单元内部 `done` 相对 calibrated 等待计数余量 ≥3 拍，发射寄存一拍由等待计数吸收 ⇒ 指令级延迟不变（**0 拍保持**）：275 镜像总 span **3507716** 拍、解码指令 **537679**，逐镜像周期与改前相等；S5–S18/参数/偏置不变（§6.3/§7）。
  - 输入绑定与两频记录（fresh gen-collateral、只记录）：交付补丁集私有树 `check-patch-tree` 13 补丁集/548 patches OK、`check-source-state` chipyard `base+1 clean=True content=OK`；fresh `WuqingTinyFPGAConfig` payload `54fedf24c251` 由 fresh gen + 版图壳体现场重算并与 50/100 MHz P&R 日志一致；报告均 `Design State: Routed`。50 MHz WNS `+2.401` / TNS `0.000` / failing `0/172895` / LUT `94067` / FF `62786` / BRAM36 `64`（tile `68`）/ DSP `38`；100 MHz WNS `-2.040` / TNS `-5517.903` / failing `9990/173042` / LUT `95727` / FF `62837` / BRAM36 `64`（tile `68`）/ DSP `38`。
  - **top-100 路径族与结构归类（修复后）**：目标族（`mem/state|wb/state → EX/MDU 发射门 → fpSlow`）50 MHz top-100 **0/100**、100 MHz top-100 **0/100**，两频消失；新 `launchR`/`busR` 寄存发射边界在两频 top-100 均未出现长路径，无新跨模块组合长锥。50 MHz top-100：10 条 WB 写口预译码寄存 `rfBankOhReg → id/rf/rdMem_* CE`（允许 WB 写口；最差 17.835 ns / 1 级 / route 17.569 ns = 98.5%，route 主导只记录）、26 条 RAS 读口/影子寄存器（`entries_0_idx → oldestReg`，最差 16.906 ns / 23 级）、51 条 ID 段内 + 13 条 Frontend 段内单拍组合（含 1 条预存 `head_inst → head_inst` 43 级 / 16.238 ns，归已登记 ID/Frontend 单拍长锥）；100 MHz top-100：87 条 ID 段内 + 13 条 Frontend 段内 `head_inst → ID/IBuf` 单拍（29–31 级，最差 `-2.040` / 11.908 ns / 31 级；属已取消 059/保留单拍口径，不在本件），均为 `head_inst` 起点的段内组合。**不宣称整体结构通过**：目标族已消除且无新跨模块长锥，但预存 ID/Frontend 单拍长锥与 50 MHz route 主导近周期路径仍登记另立。

## 7. 与 Minor 参数同源表（`ADR-0068` D7 落地）

> **读法**：`共享值` = 两侧都必须取的值（唯一约束）；`校验源` = 该值的现场来源。标「门控」的行由 §7.1 口径登记；标「设计」的行无独立数据源，由本册 §5 定义、不机械校验（显式 SKIP 并打印原因）。**wuqing 侧周期模型权威在 `docs/core-wuqing-cycle-model.md`**（新值、偏置与口径见该册；本册 §6.3 只保留摘要、§7.1 为同源参数面口径），旧值仅 §6.4 历史、不得以旧值作门控通过依据。
> **对齐状态**：S2 已对齐；S1 改为五功能段结构对应；**S8/S10 与契约同值同源（4/8）**；**S9/S11 不同源（未对齐登记）**（Rocket `Frontend.scala` 没有这两个核内参数；`sdd/data/wuming-cycles.yaml` 的 `xbar_latency=2` 属 Minor 内存系统建模、wuqing RTL 未使用，`fetch_beats=1` 属 wuming 去切段直接取指，wuqing 用自身 outstanding fetch slot 结构参数；不做门控通过依据）；S5–S7 设计/未对齐口径与 S12–S18 新结构实测见 `docs/core-wuqing-cycle-model.md` 与 §7.1/§7.2（旧值仅 §6.4 历史）。

| ID | 参数 | 共享值 | Minor（gem5）侧 | wuqing（RTL）侧 | 校验源 / 状态 |
|---|---|---|---|---|---|
| S1 | 流水功能段数 | 5 | 内建 5 段：fetch2/decode/execute/lsq/commit（原文档 fetch1/fetch2/decode/execute/lsq+commit 分段，按功能段计 5） | 5 功能段：Frontend(s0/s1/s2+fq)/ID/EX/MEM/WB；级间 `id2ex`/`ex2mem`/`mem2wb` 固定 | 门控：`ADR-0069` D2 的五功能段名单（结构对应，不要求分段边界相同） |
| S2 | 发射/提交宽度 | 1 | `decodeInputWidth`/`executeInputWidth`/`executeIssueLimit`/`executeCommitLimit` = 1 | `issueWidth = 1` | 门控：`ADR-0069` D2 + Minor 类补丁 + 现场 `config.ini` |
| S3 | 分支预测器 | off | `predictBranches = False` | `bpEnable = false` | 门控：`ADR-0069` D2 + Minor 类补丁 |
| S4 | 早发访存（issue before head） | off | `executeAllowEarlyMemoryIssue = False` | `earlyMemIssue = false` | 门控：Minor 类补丁 |
| S5 | 重定向惩罚（拍） | 12（控制转移；同步异常/escape 见新册） | 结构决定（`executeBranchDelay = 1` + 前端 4 级） | `redirectPenalty = 12`（新结构实测中位；`br.*` 12、`jump` 14、`call` 13、`ret` 15） | 设计/实测（§5.4、`docs/core-wuqing-cycle-model.md`），不作 Minor 同值门控 |
| S6 | 写回→ID 前推（拍） | 1 | `decodeToExecuteForwardDelay = 1` | `wbToIdBypass = 1`（实测 WB 路径依赖 1 拍；三档前推之一） | 设计/实测（§5.1、`docs/core-wuqing-cycle-model.md`） |
| S7 | EX/MEM→ID 前推 | 未对齐（见 §7.2） | Minor 无同源参数（依赖不发布 + 早发关闭） | 三档前推 `EX/MEM→ID`：**开**（实测相邻依赖最小 issue gap 1 拍；`memToExBypass=false`） | 设计/实测（§5.1、`docs/core-wuqing-cycle-model.md`）；登记未对齐，不作同值门控 |
| S8 | SRAM 往返延迟（拍） | 4 | `SimpleMemory.latency` ← 表 `mem_latency`（现场 4） | `sramLatency = 4` | 同值登记：`sdd/data/wuming-cycles.yaml` `memory_system.mem_latency=4`（`sram_round_trip=4`）+ 周期模型 §5 |
| S9 | 互连三档延迟（拍） | **不同源（未对齐登记）** | `NoncoherentXBar` frontend/forward/response ← 表 `xbar_latency`（现场 2，属 Minor 内存系统建模） | `xbarLatency = 4`（参数保留；wuqing RTL 未使用） | **不同源（未对齐登记，不做门控通过依据）**：Rocket `Frontend.scala` 没有该核内参数；`sdd/data/wuming-cycles.yaml` 的 `xbar_latency=2` 属 gem5 Minor `NoncoherentXBar` 内存系统建模；wuqing RTL 只在参数 dump 打印、逻辑未使用 |
| S10 | 总线 beat 宽度（B） | 8 | `NoncoherentXBar.width` ← 表 `beat_bytes`（现场 8） | `beatBytes = 8` | 同值登记：`sdd/data/wuming-cycles.yaml` `memory_system.beat_bytes=8` |
| S11 | 取指缓冲（beat） | **不同源（未对齐登记）** | `fetch1LineWidth` = 64 B 行 = 8×8 B | `fetchBeats = 8`（`require>=2`；wuqing 自身 outstanding fetch slot 结构参数） | **不同源（未对齐登记，不做门控通过依据）**：Rocket `Frontend.scala` 没有 `fetch_beats` 核内参数；`sdd/data/wuming-cycles.yaml` 的 `fetch_beats=1`（周期模型 §1 R5 亦为 1 beat）属 wuming 去切段后直接取指口径；wuqing 用自身 outstanding fetch slot 覆盖 SRAM 延迟 |
| S12 | 单次访存 `ld`（拍，标定上界） | 仅 wuqing 实测 10（Minor 表值 0，见 §7.1） | 表值 **0**（C/D/E 交 LSQ + 内存系统） | `ldLatency = 10`（新结构实测 `ld.*` 逐样本 `first_write` 中位 10） | 门控（仅 wuqing）：运行期实测 vs 参数/文档一致（新册/§7.1） |
| S13 | 整数乘（64 位，双目的） | 参数 9 / 实测 13（偏置 +4） | 非访存表值 9（RTL/契约历史分层口径；gem5 不消费） | `mulLatency = 9`（单元内部延迟不变；新结构实测 `first_write` 最小 13） | 门控：wuqing 实测=参数+偏置（新册）；Minor 侧不消费表值 |
| S14 | 整数除/取余（64 位） | 参数 67 / 实测 71（偏置 +4） | 非访存表值 67 | `divLatency = 67`（单元内部延迟不变；新结构实测 64 位最小 71，窄 8/16/32 位 15/23/39） | 门控：wuqing 实测=参数+偏置（新册）；Minor 侧不消费表值 |
| S15 | FP 除/开方（ft/fo，拍） | 参数 (32, 61) / 实测 (34, 63)（偏置 +2） | 非访存表值 32/61 | `fpDivLatency = (32, 61)`（单元内部延迟不变；新结构实测 ft 34、fo 63） | 门控：wuqing 实测=参数+偏置（新册）；Minor 侧不消费表值 |
| S16 | FP FMA（ft/fo） | 参数 13 / 实测 15（偏置 +2） | 非访存表值 13 | `fmaLatency = 13`（单元内部延迟不变；新结构实测 `first_write` 最小 15） | 门控：wuqing 实测=参数+偏置（新册）；Minor 侧不消费表值 |
| S16b | FP 加减乘（ft/fo） | 参数 9 / 实测 11（偏置 +2） | wuming B4 表值 7（wuqing 参数再加发射到结果寄存偏置 2） | `WuqingMdu` `fpAddMulLatency = 9`（源码常量；新结构实测 `first_write` 最小 11、latency 中位 13） | 门控：wuqing 实测=参数+偏置（新册）；Minor 侧不消费表值 |
| S17 | `cfx2rd`/`cfx2rc`（拍） | 仅 wuqing 实测 12（历史 Minor 分层表值 3） | 非访存表值 3 | `cfxLatency = 12`（新结构 `cfx2rd` `gap` 中位 12；`first_write` min 4/中位 11；生产 Tiny 无异步源；单 `addr` 端口/在途写 stall 口径） | 门控（仅 wuqing）：实测 vs 参数/文档一致（新册）；Minor 侧不消费表值 |
| S18 | 多元素块传送模型 | 仅 wuqing 模型 (1, 6, 3)（Minor 宏操作展开 N 次往返，表值 0） | 宏操作展开 N 次往返（表值 0） | `blockModel = (1, 6, 3)`：`stm` `1×N + 6×beats + 3`，`ldm` 加 1 拍结果 push 偏置；窄元素按 8 B beat 打包（`beats` 含起址相位） | 门控（仅 wuqing）：实测拟合 vs 参数/文档一致（新册） |

### 7.1 门控与一致性口径

- **仍作门控/同值登记的行**：S1（五功能段名单）、S2–S4（结构/宽度/预测器/早发）、**S8/S10**（`sdd/data/wuming-cycles.yaml` `memory_system` 的 `mem_latency=4`/`beat_bytes=8` 实际相等）、**S12–S18（含 S16b；wuqing 侧新结构重标门控）**：运行期证据目录内的 `run.sh` 从 275 镜像校准记录（`cycle-record` 与逐 id 校准统计）核对文档/参数/逐 id 覆盖 263 条一致：`WuqingParams` 源码默认值 = elaboration 打印 = §1.3/§7 文档值 = 新册 S 表值，逐 id 覆盖 263 条，总计数/CPI 与文档一致，偏置 = 实测−参数（旧值仅 §6.4 历史）；全量 trace 复算与 S5–S18（含 S16b）重标由复测任务承担。原同源数值门控脚本随契约迁至 `sdd/data` 已不可运行（历史口径，待恢复），当前不以「脚本可运行」作声明；门控恢复后逐行取 `共享值` 与 `校验源` 现场值比对并双侧打印。
- **未对齐行**：**S9/S11 不同源（未对齐登记）**：Rocket `Frontend.scala` 没有 `fetch_beats`/`xbar_latency` 这两个核内参数；`sdd/data/wuming-cycles.yaml` 的 `xbar_latency=2` 属 gem5 Minor `NoncoherentXBar` 内存系统建模（wuqing RTL 未使用该值）、`fetch_beats=1` 属 wuming 去切段后直接取指口径，wuqing 用自身 outstanding fetch slot 结构参数 `fetchBeats`（`require>=2`，当前 8）；**不做门控通过依据**，不带同源声明。S8/S10 仍同值同源（4/8）。另有 S5/S6/S7 设计/未对齐口径（S7 三档前推与 Minor 无同源参数，记入 §7.2）。
- **S12–S18 重标门控（已恢复）**：旧值不得作为门控通过依据；S12–S18（含 S16b）以 `docs/core-wuqing-cycle-model.md` 实测值为准，参数初值与结构偏置同批核对；`WuqingTinyAsyncConfig` 的异步测试剖面（`asyncIntrProfile`）拍数不入生产参数。
- **S1 口径修正**：五功能段计数（Frontend/ID/EX/MEM/WB）不再展开为旧 F1/F2/IBuf/ID/EX/MEM/WB 的 7 级寄存器点计数；前端 s0/s1/s2/fq/IBuf 属 Frontend 子结构 / 相邻缓冲，不以「级寄存器点」混算阶段数。
- **同源链范围（仅 S8/S10）**：Minor 侧的访存参数为 `configs/dadao/{se,fs}.py` 显式常量 `MEM_LATENCY=4`/`XBAR_LATENCY=2`/`BEAT_BYTES=8`（与 `sdd/data/wuming-cycles.yaml` 的 `memory_system` 块同值；gem5 不再读该表）；wuqing 侧 S8/S10 与其实际同值（`sramLatency=4`/`beatBytes=8`），按同值同源登记。**S9/S11 不同源（未对齐登记）**：Rocket 无这两个核内参数；`xbar_latency` 属 Minor 内存系统建模（wuqing RTL 未使用），`fetch_beats=1` 属 wuming 去切段直接取指、wuqing 用自身 outstanding slot 结构参数；不作同源声明、不作门控通过依据。
- **`load` 口径差**：Minor 的 C/D/E 表值必须为 **0**（`ADR-0068` D5①）；wuqing 的 `ldLatency` 是流水线标定上界 ⇒ S12 只约束 wuqing 一侧；Minor 侧的「表值 0」由 `docs/gem5-minor-cycle-layering.md` 单独断言（脚本检查该册的 `minor` 行确为 0）。
- **不设阈值**：同源只保证「参数同值」，不承诺逐拍相等（`ADR-0068` D7）；比值报告不设阈值。

### 7.2 未对齐项（登记，不在本件修）

> **S2 已对齐**：`DadaoMinorCPU` 把 `decodeInputWidth`/`executeInputWidth`/`executeIssueLimit`/`executeCommitLimit` 显式设 1（`sim/gem5/patches/src/arch/dadao/DadaoCPU.py.patch`）；同源断言 = 该任务证据脚本比对补丁文本 + Minor 现场 `m5out/config.ini` 四值（回改上游默认 2 ⇒ FAIL）。取指宽度不动：`fetch1LineWidth` 计字节（S11），不是每拍指令数。
- **S5/S6/S7（旁路与分支惩罚）**：Minor 无独立参数逐项对应（其前推/惩罚由 Minor 结构决定，`decodeToExecuteForwardDelay`/`executeBranchDelay` 亦为上游默认）⇒ 本册只作设计口径，不设门控；Minor 侧若要强制同口径需后续任务显式设定并补断言。wuqing 新结构的三档前推（EX/MEM/WB→ID）超出 Minor 同源参数，S7 记为未对齐、不作同值要求。
- **S1（结构对应、非逐边界等价）**：Minor 侧 5 功能段为 fetch2/decode/execute/lsq/commit；wuqing 侧 5 功能段为 Frontend/ID/EX/MEM/WB（Frontend 内含 s0/s1/s2+fq，IBuf 为相邻缓冲）；两侧功能段数同为 5，但分段边界与内部子结构不同，S1 只作结构对应、不要求逐段同构。
- **S9/S11（不同源，未对齐登记）**：Rocket `Frontend.scala` 没有 `fetch_beats`/`xbar_latency` 这两个核内参数；`sdd/data/wuming-cycles.yaml` `memory_system` 保留为 RTL/契约侧历史值（`xbar_latency: 2`、`fetch_beats: 1`，2026-12-14 `be901712c` 去切段合入后；`docs/core-wuming-cycle-model.md §1 R5` 亦为取指缓冲 1 beat；gem5 不再消费该表，Minor 以 `configs/dadao/{se,fs}.py` 显式常量 4/2/8 承载）：`xbar_latency=2` 属历史 gem5 Minor `NoncoherentXBar` 内存系统建模（wuqing 参数 `xbarLatency=4` 只在参数 dump 打印、RTL 未使用），`fetch_beats=1` 属 wuming 去切段后直接取指口径，wuqing 用自身 outstanding fetch slot 结构参数 `fetchBeats=8`（`require>=2`，覆盖 SRAM 4 拍延迟）。**判不同源（未对齐登记）**，不作门控通过依据；S8/S10 仍同值同源（4/8）。
- **原同源证据脚本**：契约迁至 `sdd/data/wuming-cycles.yaml` 后原同源证据脚本已不可运行（历史口径，待恢复）；本册不声称存在可运行的同源数值脚本，当前文档对账以 `run.sh` 条文检查为准，现场数值对照 `sdd/data/wuming-cycles.yaml`。
- **S12–S18（含 S16b；wuqing 侧已按新结构实测重标）**：新值、偏置与口径见 `docs/core-wuqing-cycle-model.md` 与 §7.1；§6.4 的历史实测与偏置仅历史参考，**不得以旧值作判据或门控通过依据**。S9/S11 不同源登记保持。
- **S13–S17（Minor 侧为历史分层口径）**：`docs/gem5-minor-cycle-layering.md` 的 T1 分层只作 RTL/契约侧历史口径；gem5 已不再维护/消费 wuming-cycle（2026-12-16 用户裁定：旧时序 CPU、逐指令时延钩子与生成的 C++ 表已删除，Minor 运行期只计结构时序与内存系统），S13–S17 的 Minor 侧表值不构成运行期标定或逐拍等价断言。wuqing 侧 S13–S17 新结构实测值见 `docs/core-wuqing-cycle-model.md`。

## 8. Gewu 边界与 cfx 指令

- **归属与边界**：cfx 寄存器堆 + 判权/帧/escape/power/hmon + 机器控制状态 + `redirect` 请求在 **Gewu**；PC/取指/译码/执行/访存/写回/退休/四组寄存器/RAS/冒险/冲刷在 **wuqing**（`ADR-0053` D1–D7、`ADR-0069` D3）。**Gewu 非流水级**，不驱 PC/flush。
- **复用同一接口**：Gewu 是多设计共用模块，wuqing 与 wuming 复用同一份 `dadao-gewu` 的 `GewuFile` 接口（对外简单一致、内部以 MCP/寄存为主，借鉴 RocketChip）；不单为 wuqing 造私有 wrapper/接口，现有 wuming 设计已跑通，调整同步修订。
- **cfx 组合读 + 提交拍写**：读保持**组合读**（核已寄存 `addr.ha/cg/rc` → 同拍 `rdata`/`readOk`/`writeOk`/`permDenied`，结果捕获到核寄存器）；写 `wEn`/`wdata` 为提交拍输入（Gewu 寄存提交）；`cfx2rd` 读在 ID/EX（同拍组合读捕获），`rd` 写回在 WB 提交。
- **单 `addr` 端口分级仲裁**：读/写共用单一 `addr` 端口；ID/EX 的 cfx 读与 WB 的 `cfx2rc`/异常/`escape` 写按级分时使用，核侧同拍冲突 stall/排序；不新增 Gewu 多端口。
- **`excp`/`escape` 与 `redirect`**：`excp`/`escape` 为提交拍事件脉冲（`excp.valid`/`escape.valid` + payload），Gewu 寄存接受并在下一拍提交帧/计数；`redirect.valid/target/cause/causeIp/info/isEscape` 为寄存输出；核在 WB 提交点发事件脉冲后进入 holding/等待状态（照 wuming `sRedir`），以 `gewu.io.redirect.valid` 为重定向输出驱动 PC/flush，不在核内自算向量/帧（`ADR-0053` D4）。
- **异步中断协议**：`intr.valid`（源 pending/mask 过滤后的寄存输出）/`intr.ack`（核输入）/`intr.vector`/`intr.causeIp`；核在指令边界满足 wbq 排空不变量后 ack 并以 `intr.vector` 重定向，入口帧由 Gewu 在 ack 后一拍提交；源 pending 仅软件 ack（W1C）清、硬件进入不清；`swym`/边界不变量不变（§5.5.2）。
- **Gewu 架构写/异常提交统一在 WB**：`trap` 帧写、`escape` 出口意图、`cfx2rc` 写与同步异常提交、异步中断入口均在 **WB 提交点**经单 `addr` 端口/事件接口完成（Gewu 寄存提交）；**MEM 只检测与传递**（不做 Gewu 架构写）；写 `rd` 在 WB 提交。
- **长路径与内部**：长路径不跨模块组合直通；访存/长操作（PTW walk、cache 命中流水/refill、TLB A-D、PMA/DMA 等）由 Gewu 内部 MCP/寄存承担；Gewu 内部按 Gewu 结构重整（Rocket 对齐）的模块边界/寄存/MCP 规格执行；本册只定核侧接口口径，不复制 Gewu 内部实现，也不重复修改 Gewu。
- **译码不搬**：cfx 指令类解码留在 wuqing 的 ID（`ADR-0053` D7）。
- **异步中断与 pending/ack**：源 mask/pending/ack 归 Gewu 与 `sdd/spec/DADAO-12 §5.3/§5.4`；核侧只在 WB 提交软件 ack 写（经单 `addr` 写口、Gewu 寄存提交）；源 pending 只在软件 ack 清除，硬件异步进入不清 pending；异步入口不 flush/abort wbq，按 §5.5.2 不变量执行。

## 9. 未决项与后续任务

1. **规格重整（本件）**：Rocket 式五功能段规格与 ADR 同步（2026-12-14）；`sdd/` 零改动、不升版本号。
2. **RTL 重构链（T2–T6，后续任务）**：按本册 §1/§2/§5 实施：五功能段骨架（Frontend s0/s1/s2+fq + IBuf/ID 单拍/EX/MEM/WB）、ID 第三源显式读拍（删除 `second`）、三档前推 + 显式冒险 + scoreboard 置位 WB、wbq 写口缓冲/读改写/RA stall/精确杀停、MDU 统一写回队列 + WB 单一退休点、Gewu 复用接口（组合读/单 `addr` 仲裁/寄存提交/`redirect` 等待/`intr` 协议）与「Gewu 架构写/异常统一 WB」、异步中断边界不变量、RAS 架构状态（ID 读/EX 判/WB 更新）。旧时序切段处置：保留 040/041/042（写口拆分）、044/048（杀停改 WB/wbq tag）、047；**036（ID 第二拍）与 046（`auxCaptured`）已退出**（分别由 ID/EX 主干重整与 MEM 拆分落地）；045 已归档。
3. **周期与结构参数重标（T5/T7，已完成）**：S5–S18、重定向惩罚、前推/冒险延迟、wbq/MDU 偏置与 Gewu 复用接口往返已按新结构实测重标（权威见 `docs/core-wuqing-cycle-model.md`；§6.3 摘要/§7）；旧值仅 §6.4 历史、不作门控/判据。
4. **频率记录**：结构收敛后记录频率/资源实测（100 MHz 与 50 MHz 均不作目标/退化目标/达标判据）；频率只记录，不降档。
5. **多发射扩容**：`issueWidth > 1` 需扩 ID 读口组数、IBuf 出队宽度与 S2 同步（`ADR-0069` D2 的「参数化可扩」）。
6. **历史条目**：旧 ID 第二拍（ID1/ID2）与旧 WB 第二拍已废弃并移入 §6.4 历史记录，不再作为现行机制或未决项。

## 附录 A. 2026-12-14 裁定落实追溯表

> 可机械核对：每行「可核对术语」由证据脚本在规格/ADR 中逐项检索；缺失即 FAIL。

| 裁定 | 落实位置 | 可核对术语 |
|---|---|---|
| 五功能段 Rocket 式；ID 单拍；所有指令经 EX→MEM→WB | §1.2、§2.1–§2.6、`ADR-0069` D2 | `Frontend(s0/s1/s2 + fq)`、`IBuf`、`ID`、`EX`、`MEM`、`WB`、`id2ex`、`ex2mem`、`mem2wb`、`ID 单拍` |
| 1A 第三源显式读拍（ID stall 1 拍），删除 `second` 重放，不扩读口 | §1.2、§2.3、§5.1、W1、W11 | `显式第三源读拍`、`stall 1 拍`、`删除 second 重放`（或等价「删除 `second` 重放机制」）、`不扩寄存器堆读口` |
| 2A wbq 只作 WB 写口缓冲，提交点 WB；多目的/MDU 经 WB 写口排空/WB→ID 前推/scoreboard；写顺序/精确重定向/读改写/RA stall 不变量 | §1.1、§2.6、§5.1、§5.2、W3/W4 | `wbq`、`写口缓冲`、`不是提交点`、`WB 是唯一提交/退休点`、`WB→ID 前推`、`读改写`、`RA 块写与 RAS 提交显式 stall` |
| 3A 所有 Gewu 架构写（trap/escape 帧、cfx2rc）与异常提交统一到 WB；MEM 只检测传递；cfx2rd 读在 ID/EX（核已寄存 `addr` 同拍组合读，结果捕获到核寄存器）；`excp`/`escape` 寄存提交、`redirect.valid` 寄存输出/核 holding 等待；`intr.valid/ack/vector/causeIp` 协议；单 `addr` 端口分级仲裁 | §2.4、§2.6、§5.5、§5.6、§8、W12 | `Gewu 架构写`、`统一在 WB`、`MEM 只检测与传递`、`cfx2rd`、`ID/EX`、`组合读`、`redirect.valid`、`sRedir`、`intr.valid`、`单 addr` |
| 4A MDU 统一写回队列 + WB 单一退休点；FCSR sticky 非丢弃提交；单元延迟结构不变 | §2.6、§5.3、W10 | `统一写回队列`、`WB 单一退休点`（或 `单一退休点`）、`FFlags`/`fflags`、`非丢弃提交`、`单元内部延迟结构不变` |
| 5A RAS 保持 DADAO 架构状态（ID 读、EX 判、WB 更新），不做预测 RAS | §2.3、§2.4、§5.7、W8 | `ID 读 ra`、`EX 判`、`WB 提交更新`、`不做预测 RAS`、`MemRAS` |
| 6A 保留 040/041/042/044/048/047；036/046 已退出；045 归档 | 顶部状态、§9 第 2 条 | `036`、`046`、`045`、`保留 040/041/042`、`044/048`、`047` |
| 7 `sdd/spec`、`sdd/contracts`、`sdd/data` 零改动、不升版本；只改规格+ADR | 顶部真源关系、§9 第 1 条、`ADR-0069` Consequences | `sdd/spec/`、`sdd/contracts/`、`sdd/data/`、`不升版本号` |
| 8 异步中断边界不变量：只在指令边界、停发射排空老指令（含 wbq 空/MDU/store）、不 flush/abort wbq、按 seq 只杀年轻、swym 不取、pending 只 ack 清 | §5.5.2、§8、W14 | `只在指令边界进入`、`不 flush/不 abort wbq`、`不丢不乱`、`按 seq 只杀年轻`、`swym`、`源 pending 只在软件 ack 清除` |
| 9 频率：100 MHz 不作目标、50 MHz 不作退化目标；结构判据=寄存/MCP；Gewu 复用接口（组合读+寄存提交/输出，长路径内部 MCP/寄存）；频率只记录 | §1.1、§6.1、§6.2、§7.1、§8 | `100 MHz 不作目标`、`50 MHz 也不是可接受的退化目标`、`跨模块/长组合锥一律寄存边界或 MCP`、`GewuFile`、`频率实测只作记录` |
| 与 Rocket 不冲突项：立即数在 EX、ILLI 合法性 ID 用指令位判、三档前推+显式冒险+scoreboard 置位 WB、控制转移 EX 算/MEM 重定向、异常检测各级/WB 提交 | §1.2、§2.3–§2.6、§5.1、§5.4、§5.5、`ADR-0069` D2 | `ImmGen`、`ILLI 合法性在 ID`、`EX/MEM/WB → ID`、`id_ex`/`id_mem`/`id_wb`、`scoreboard 置位在 WB`、`EX 计算`、`由 MEM 发起重定向`、`提交在 WB` |

## 附录 B. T3 实现偏差回填（ID/EX/MEM 主干与冒险）

> 本节记录 ID/EX/MEM 主干与冒险重整（RTL 落地）相对 §1–§5 规格的实现细节与已登记直通；不改变 §1–§5 的语义口径。

- **级间边界**：显式 `id2ex`（ID→EX）与 `ex2mem`（EX→MEM）寄存器；`mem2wb`（MEM→WB）寄存器位于 `WuqingMemory` 内（`mem2wbValid`/`mem2wb`），所有指令经 EX→MEM→WB；`WuqingCore` 参数 dump 增列 `id2ex,ex2mem,mem2wb`。
- **ID 单拍与第三源**：`WuqingId` 每拍读 A/B 两源（`cs.*`/FMA 外）并完成显式冒险；`cs.*`/FMA 首拍锁存控制/源值/ILLI/FP 形式/目的描述子并强制进入 1 拍 `thirdPhase`，下一拍只从 port0 读第三源并发射，不重放首拍。`WuqingCtrl` 增加 `srcAValid`/`srcBValid`/`srcCValid`，区分源字段 4（缺省）与真实寄存器 4。删除 `idSecondCycle`/`wbSecondCycle` 参数与配置、ID1/ID2 寄存级与 `second` 重放。
- **立即数与合法性**：`WuqingDecode.imm(inst, ctrl)` 在 `WuqingExecute` 内组合生成执行立即数；`WuqingLaw.ill(c, inst, fpInfo)` 在 ID 直接读指令位（`hd`/`hc`/`hb`/`w18`）和译码字段判 ILLI/UNDI，不依赖 EX 的立即数结果。
- **三档前推与显式冒险**：EX 档（`byPassExA/B/C/DstOld`）在 ID 只记录标签，下一拍在 EX 从 `ex2mem.res0` 取值（不跨 ID→EX 组合直读 EX 输出）；MEM 档在 ID 直接取 `ex2mem.res0`；WB 档在 ID 取 `mem2wbBits.res0`；同拍 WB 写口排空值经 `wbEn/wbGrp/wbIdx/wbData` 直取。仅单结果普通写直接前推；多目的、MDU、load、cfx、RAS/FCSR、CND、RA 走 `idExHazard`/`idMemHazard`/`idWbHazard`/`idSboardHazard`/`idLoadUse` 显式冒险或 scoreboard。WAW 覆盖 EX/MEM/MEM-cur/WB 目的重叠；Memory 暴露 `curValid`/`curDstInfo` 覆盖多周期 MEM 在途目的（含 `PUSH` 且 `pushAfter != IDLE`）。
- **scoreboard 边界**：忙位在 WB 提交（`when(wb.io.commit && wbDst.en)`）按单目的/双目的/块范围置位；`ndrained` 以属主 tag 记录非 busy 槽的排空（配合 `alreadyLanded`/`drainingNow` 避免块传送提前排空元素重复置位并处理同拍 drain）；清位在 WB 写口排空（沿用 041 的 bank/槽一位热码 `rfBankOh`/`rfIdxOh`）与 RAS 写口排空；MDU 忙位与 `nbusy` 按三个语义源查询。保留 040/042 的 bank/一位热码写口结构与 041 的 RegFile 写口结构。
- **控制转移与 MEM 重定向**：EX 计算 `exRedirect`/`nextIp` 并寄存进 `ex2mem`；Memory 在接受拍顶部对 `ib.exRedirect` 统一置 `ctrlRedirectValid`/`ctrlRedirectTarget := ib.nextIp`（覆盖 C3b SPILLPUSH call 路径）；`ret` 的 MemRAS 目标在 MEM 响应拍得到后重定向，并补 push ret 目的写条目；WB 提交重定向优先于 MEM，`flushYoung` 同时清 `id2ex`/`ex2mem`/ID/EX 与前端年轻标记。
- **互锁补充与异常**：`cfx2rd` 在 `cfxWriteBusy`（`id2ex`/`ex2mem` 存在 `CFX2RC`/`TRAP`/`ESCAPE`）时 stall，避免 Gewu 写前读旧值；多周期发射等待 `mcOlderBusy`（更老 EX/MEM/MEM-cur 指令未提交）以保程序序；异常检测分布保持 ID（ILLI/UNDI）/EX（MALIGN、RAS 等）/MEM（访存/帧相关）/WB 提交，Gewu 事件仍按现有接口收集。
- **跨级组合直通（已登记允许表）**：除下列路径外无跨级组合数据直通；各项来源均为级间/状态寄存器：
  1. ID 读 Gewu 组合读（`cfx2rd` 的 `addr` 由 IBuf 队头寄存器经 ID 译码组合驱动，结果同拍捕获到核寄存器/`id2ex`）；
  2. MEM 辅助读口（`mem.io.auxGrp/auxIdx` 由 Memory 状态/`cur`/`elemCur`/`auxReady` 寄存组合驱动 ID/RF/RAS 组合读，读回响应捕获到 MEM 的 `auxCaptured` 寄存器；分类/打包/`resBuf` 写在下一拍从捕获寄存器取值，不再当拍直入分类器/结果缓冲；`semiPending` 固定读 `rd16`）；
  3. MEM 重定向（`ex2mem` 寄存 → MEM 组合 `ctrlRedirectValid` → Frontend/ID/EX 清年轻与游标重载）；
  4. WB 写口同拍排空回 ID（`mem2wb` 寄存 → WB 写口 `rfWe/rfData` → ID `wbData`，源为 `mem2wb` 寄存）；
  5. 现有 MDU 发射/写回队列与 `ras` 影子/读口（队列与影子寄存输出），不新增跨模块数据弧；
  6. Memory 多周期在途目的 `mem.io.curValid/curDstInfo → ID`（`cur`/`state` 寄存，用于 RAW/WAW/load-use 冒险与 WAW 重叠）；
  7. FCSR 串行化 `ex.io.rf0InFlight ← rf0Older`、`ex.io.fpBusy ← fpOlder`（`WuqingCore` 由 `ex2mem`/`mem2wb`/`mem.cur` 的 `dstInfo.fcsr`/rf0 目的命中与 `nbusy[RF][0]` 组合串行化；`wb.io.rf0Push/rf0Pending` 未接 Core）。

## 附录 C. MEM 拆分（单次访存 / 迭代器 / 异常汇总）实现回填

- **结构**：`WuqingMemory` 顶层只做指令接受、SRAM 端口共享、`wbqPush` 流与 `mem2wb` 寄存边界；内含三个子块：
  - `WuqingMemSingle`（单次访存级）：`sIdle/sReq/sWait/sFence` 四态；`ld.*`/`st.*`/`lr`/`sc`/spill push/`ra0` MemRAS/`fence`；`sReq` 拍发请求并捕获 `reqAddr/reqSize/reqWe`，`sWait` 拍在寄存边界消费响应；一项 `{addr,width}` 保留（`lr` 成功设，`sc`/异常清）；大端车道、自然对齐、`lr` 引擎宽度保持、MemRAS D4b 目标与 `ret` 目的写条目、spill `MRPTR` 更新、`fence` 等 `wbqEmpty`。
  - `WuqingMemIter`（迭代器子块）：`itIdle/itCopy/itClassify/itAlign/itGather/itReq/itWait/itLdPush`；`ldm`/`stm` 按 8 B beat 请求（`beatAddr` 拍对齐，`beatWdata/beatMask/beatRdata` 寄存），`ldm` 拆包每拍 1 元素、`stm` 打包每拍 1 元素后整 beat Put（`wmask` 显式字节掩码）；窄元素按起址相位跨 beat，`beats = ceil((addr%8 + N·w)/8)`；块复制与 `ftcls`/`focls` 直接 aux 组合读 → 每拍 1 元素 push；部分生效：fault 前已成功 beat 的元素保留，故障 `info` = 失败 beat 首个元素地址（`beatFirstAddr`）。
  - `WuqingMemExcept`（异常检测/汇总）：组合汇总 EX 例外候选与响应拍访存/`RASUF` 故障，仅输出 `faultCause/faultInfo`；Gewu 端口、判权/帧与架构写已统一迁到 WB（见附录 E），MEM 只随 `mem2wb` 传递载荷。
- **辅助读口寄存器边界**：052 退出旧 `auxCaptured` 切段寄存器与 `pushAuxKind`，辅助读口曾按当前元素/单次响应拍组合驱动 `auxGrp/auxIdx`、读回值直接用于 push/合并（0 号寄存器合成在顶层 `auxVal`，`rf0` 在 ID 读口返回 FCSR）。随后在迭代器读口加寄存边界：请求由 MEM 迭代器寄存状态（`curR`/`elemCur`/`auxReady`）驱动 ID/RF/RAS 组合读，响应捕获到 `auxCaptured`（`auxReady` 使能）；下一拍分类/打包与 `resBuf` 写只取 `auxCaptured`，读口不再同拍直入分类器/结果缓冲；`stm`/块复制/分类首元素多 1 拍填充（`blockModel` 的 `n_base` 由 2 变 3）。`semi` 的服务号读改在 `accept` 后一拍由 `semiPending` 固定读 `rd16`（寄存判定），`ex2mem.inst` 的选择不再驱动辅助读口。
- **接口约束保持**：`io.in.ready = state===IDLE && !mem2wbValid && !io.hold`；`curValid` 覆盖 `state===SINGLE/ITER/PUSH/SWYM`；`ctrlRedirectValid` 仍为接受拍/`ret` MemRAS 响应拍组合脉冲并在 Core 被 `wbRedirect` 屏蔽；Gewu 端口已按附录 E 迁至 WB（MEM 不再有 Gewu 连线）。
- **Core 数据口**：`WuqingMemReq.wmask≠0` 时使用显式字节掩码（打包 beat Put），`wmask=0` 保持按 `size/addr` 推导的旧掩码。
- **S18 新实测记录**（`retire − exec` 占用拍；新模型 `1·N + 6·ceil(N·w/8) + 3` 取相位 0 严格口径，S18 参数与实测已回填 `docs/core-wuqing-cycle-model.md`（§6.3 摘要）/§7）：`stm.*` 残差中位 0（`stm.b` N=1/8 中位 10/17、`stm.o` N=1/2 中位 10/17）；`ldm.*` 同式加 1 拍结果 push 偏置（残差中位 +1）；最大 N 实测/模型比：`ldm.sb` 1.03×、其余 ≤1.03×（均在 2× 阈值内；旧逐元素实现同口径 2.8–4.3×）。

## 附录 D. T5 实现回填（WB 提交边界 / wbq 写口缓冲 / MDU 统一写回）

- **WB 唯一提交/退休点**：`WuqingWriteback` 在 `sIdle` 接收 `mem2wb` 记录；提交条件 = MDU 记录在 WB 结果队列有同 `seq` 结果 + 无未排空 RA 写 + 未处于写流；提交拍统一更新架构 `ip`、同步异常/`redirect`、RAS 指针/条目、FP `fflags`（`rf0[4:0]` sticky OR）并发 `commit`/trace-retire。所有架构写条目只在提交后由 WB 的 `sPush` 流按序送入 `wbq`（每拍 1 条），`wbq` 只作 WB 写口缓冲、不是提交点；`WuqingMemory` 的 `resBuf[0..63]` 保存多目的条目，WB 通过索引口在提交后流式取用，`mem2wb.wrCount` 给出条目数。
- **多目的与部分生效**：`rrrr` 2 目的、`ldm`/块复制/分类/`ra2rd`/`rd2ra` 最多 63 目的均按定义顺序进入 `resBuf` 后由 WB 排空；`ldm` 中途故障时已装入 `resBuf` 的元素仍随故障指令提交流出（`DADAO-12` 部分生效），其余精确异常不产生写条目（`faultResult` 清 `dstInfo`/`wrCount`）。`MEM` 的 `PUSH` 态只用于 `rrrr` 第二目的落缓冲，`curValid/curDstInfo` 覆盖 `SINGLE/ITER/PUSH`。
- **wbq 条目与写口读改写**：`WuqingWbEntry = {seq, grp, idx, data, mask, kind}`（`kind = WRITE/MASK/OR/ANDN`），按程序序 FIFO 移位；写口每拍只取队头一条，选通译码在上一拍由 `popNext/countNext` 预译码并寄存（保留 041 的 bank/槽一位热码），每 bank 每拍最多 1 写。写口从当前架构值读改写：`rf` 旧值来自新增只读口，`ra` 旧值来自 RAS 读口，`rf0` 旧值为 FCSR；`MASK` 合并 `(old & ~mask) | (data & mask)`，`OR`/`ANDN` 按位运算，`rf0` 再套可写位掩码 `[33:32]|[4:0]`。`EX` 对 `set.w`/`or.w`/`andn.w` 输出 `wrKind/wrMask/wrData`；`MEM` 对窄 `ld.*rf`/`ldm.*rf`/`lr` lane 与 `MDU` 对 `ft`（低 32 位）输出 `MASK` 条目；`st.o`/`ld.o` 等整写为 `WRITE`。
- **显式 kill/drop 接口**：`WuqingCore` 生成 `flushYoung` 与 `killSeq` 送入 WB 与 MDU（附录 E 将 `flushYoung` 增为 MEM/WB 重定向与异步中断三源、`killSeq` 取 WB `redirectSeq`/异步边界 `boundarySeq`/MEM `ctrlRedirectSeq`；本附录的历史二源/`killHold` 描述以附录 E 为准）。WB 在 `sPush` 入 `wbq` 处按 `seq` 只丢弃严格年轻的条目（`pushYoung`），自身与更老条目保留。`WuqingWbQueue` 无 `flush` 口，`killValid/killSeq` 只对 `isYounger` 条目过滤并压缩保留更老 FIFO 顺序。WB 的 MDU 结果队列同样只按 `seq` 丢弃年轻结果；MDU 单元只杀年轻在飞操作。`wbq` 监视器用独立期望计数检查保留/丢弃计数（`nextCount` 与独立 young 计数对账，杀错/漏杀/多杀即不齐），WB 结果队列用独立期望计数与“杀后无年轻项”检查 kill 过滤，并检查 FIFO 倒序、写口预译码匹配、RA 同拍双写与忙位非属主清除/早清（RTL `assert`，每次仿真开启）。
- **MDU 统一写回**：EX 在发出 `mc` 的同时把 MDU 指令记录送入 `EX→MEM→WB`（`mdu=true` 标记）；`WuqingMemory` 仅把该记录透传到 `mem2wb`（不产生写条目），WB 按程序序等到 WB 统一结果队列中的同 `seq` 完成结果后才提交。MDU 单元在完成时只把结果写入 `WuqingMduResult`（`{seq, fp, fflags, nWr, wr0, wr1}`）交给 WB 结果队列，不直接写寄存器堆/FCSR；WB 提交拍才更新 `ip`、scoreboard 与 FCSR sticky `fflags`，并把 `wr0/wr1` 经 `wbq` 写口落地。MDU 发射判定与单元启动分拍：`issueFire` 拍捕获请求镜像 `busR` 与启动脉冲 `launchR`，下一拍由 `lb = busR` 驱动 `imul`/`idiv`/`fpAdd`/`fpMul`/`fpFma`/`fpSlow` 的 `start` 与操作数（见 §2.4/§5.3），使 `fpSlow` 等组合输出选择在长延迟期间不随 EX 下一指令变化；单元内部延迟/算法结构不变。一次只允许一个 MDU 指令在途（`ex.mcOlderBusy` 检查 ex2mem/mem2wb 的 mdu 记录与 WB 结果队列/写流），支持“老 MDU 完成后退休”与“年轻 MDU 被更老 redirect 杀停”。
- **RAS 显式 stall 与 FCSR 串行**：`WuqingWbQueue` 输出 `raCount`/`rf0Count`；WB 对带 RAS 操作的提交以 `rasConflict = isRasOp && raCount != 0` 显式 stall，直到队列中所有更老 RA 写排空（Core 的 `rasBusy` 同步纳入 `wb.io.raPending`）；`WB` 提交的 RAS 操作与队列 RA 写口互斥并断言。ID 新增显式 `fcsrBusy`（来自已提交 rf0 忙位、在途 rf0 目的与 FP `dstInfo.fcsr`）阻止 rf0 源/写者与 FP 指令乱序；WB 的 `rf0` 写与 FP `fflags` 提交不同拍并断言。
- **scoreboard 边界**：`nbusy/ntag` 在 WB 提交对全部目的（单/双/块区间，经 `WuqingDst.drop` 过滤）置位，只在 WB 写口或 RAS 写口排空且 `seq` 属主匹配时清位；去掉 `ndrained`/`alreadyLanded` 兜底（提交前不排空）与 MDU 影子忙位表；RTL 断言检查清位属主匹配、无属主排空与未到排空早清。
- **051/052 接口约束保持**：`io.in.ready = state===IDLE && !mem2wbValid && !io.hold`（`hold` 含 WB `commitBusy`/`redirWaitR`）；`curValid` 覆盖 `SINGLE/ITER/PUSH/SWYM`；`ctrlRedirectValid` 保持接受拍/`ret` MemRAS 响应拍组合脉冲并新增 `ctrlRedirectSeq`，Core 侧仍被 `wbRedirect` 屏蔽（并增异步边界源）；`WuqingMemory` 三子块边界与 `struct_check` 的 `memory-*` 断言同步；Gewu 端口已按附录 E 迁 WB、MEM 不再有 Gewu 连线。
- **周期**：本附录结构改动后的逐镜像拍数写运行期记录；S12–S18/重定向惩罚等已按新结构实测重标（权威见 `docs/core-wuqing-cycle-model.md`；§6.3 摘要/§7），旧值仅 §6.4 历史。

## 附录 E. T6 实现回填（Gewu 复用接口 / 架构写迁 WB / 异步中断边界）

- **Gewu 复用接入（核侧）**：`WuqingCore` 直接实例化共享 `GewuFile`，无私有 wrapper、不复制 Gewu 状态；读保持组合读，`cfx2rd` 在 ID 由 IBuf 队头寄存器指令字段译码驱动 `addr`，同拍 `rdata`/`readOk`/`permDenied` 捕获到 `id2ex` 寄存器（读在 ID/EX）。写与事件统一在 **WB 提交点**：`WuqingWriteback` 以 `sIdle/sCheck/sEvent/sPush` 状态推进，`sCheck` 用 WB 寄存器 `cur` 驱动 `addr`（及 `escape.ha`）并捕获 `implemented/writeOk/permDenied/trapDenied/escapeLegal/curCfx/monitorHa` 到 WB 寄存器；`sEvent` 用捕获结果在同一提交拍驱动 `wEn/wdata`（`cfx2rc`）或 `excp`/`escape` 事件脉冲并更新 `io.commit`/trace-retire；`cfx2rc` 写与异常/`escape` 目标的判定在位域上与 Gewu 输出对齐（`trap` ✓/拒绝/未实现、`escape` 合法/非法、`cfx2rc` 写权限/寄存器合法性），核内不再自算向量或帧。
- **单 `addr` 端口分级仲裁**：ID/EX 的 `cfx2rd` 读与 WB 的提交检查/写分时共用同一 `addr` 端口。WB 在 `sCheck/sEvent` 持端口（`gewuAddrEn`，地址来自 WB 寄存器 `cur`），`sIdle` 看到待检查/事件记录时提前置 `cfxPortBusy` 阻止 ID 发 `cfx2rd`；`cfxWriteBusy` 由 WB pending（`cfxPending` + 入队态）与在途 cfx 写/事件指令（`id2ex`/`ex2mem`/`mem.cur`/`mem2wb`）合成，`cfx2rd` 在忙时 stall；WB 对 pending 记 `cfxOwnerSeq` 并在 owner tag 不符、早清、非 `sEvent` 提交/事件、同拍双 Gewu 提交等情形断言；Core 另断言 ID `cfx2rd` 发射与 WB 端口占用不同拍、Gewu 写/事件只出现在 WB `commit` 拍。
- **`excp`/`escape` 寄存提交与 holding 等待**：WB 在 `sEvent` 发出 `excp.valid`/`escape.valid` 后置 `redirWaitR` 进入 holding；`sEvent` 事件拍即提交/退休（trace-retire 同拍，`commitExc` 取自 commit 记录而非核内预计算目标）；`redirect.valid/target` 以 Gewu 寄存输出为准，WB 在 `redirWaitR && gewuRedirectValid` 时把目标/转向序捕获到 WB 寄存器（`redirGotR`/`redirTargetR`），再在写流完成、`state==sIdle` 且 `wbq` 排空后给出单拍 `redirectValid/redirectTarget/redirectSeq`；`holding` 期间 `commitBusy` 含 `redirWaitR`，经 `mem.io.hold` 挡住 MEM，`wbq` 写口仍每拍排空（`pop.ready` 恒真，由结构检查钉住）。`WuqingWriteback` 的 `+trace-gewu` 报告 `gw-commit`/`gw-redirect`/`gw-redirect-pulse` 与 holding 拍数（report-only）。
- **MEM 只检测/传递**：`WuqingMemExcept` 仅汇总 EX 例外候选与单次/迭代子块故障，不再输出 Gewu 端口；`WuqingMemory` 无 Gewu 读写/事件连线，`MemToWb` 透传 cfx 指令字段（`cfx/cfxHa/cfxCg/cfxRc/cfxWdata/cfxInfo`）、异常候选/信息与 `nextIp`；`trap/escape/cfx2rc` 作为普通记录到 WB 提交点判定，MEM 不做 Gewu 架构写。`MemToWb` 不含 `redirectTarget`（异常/escape 目标只来自 Gewu 寄存 redirect）；`faultResult` 只携带 `exc/excInfo`。
- **异步中断边界**：`WuqingCore` 在 WB 提交边界实现异步进入状态机：`intr.valid`（Gewu 寄存输出）到来时置 `intrStopR` 并门控 ID 发射（`intrIssueHold`），等待 `pipeEmpty`（`id2ex/ex2mem/mem.cur/mem2wb` 空、`wb.commitBusy` 与 `mduPending` 假、`wbq` 空、无同步重定向）；满足后在 `intrRedirect` 单拍拉 `gewu.io.intr.ack`（`causeIp` = 边界后继 `boundaryIpR`）并把前端/IBuf/ID/EX/MEM 重定向到 `intr.vector`（`flushYoung` 第三源），按 `boundarySeqR` 只杀年轻（`killSeq` 三选一：WB redirect、异步边界、MEM control redirect）；`boundaryIpR/boundarySeqR` 在 WB 提交与 redirect 拍更新。异步进入不 flush/abort wbq（断言 `intr taken with non-empty wbq`、WB 写口每拍排空），只杀 `isYounger` 条目，源 pending 不清（仅软件 `cfx2rc` ack 清）；`intr.ack` 后 Gewu 下一拍提交入口帧，核以 `intr.vector` 重定向 handler。所有老指令（含多目的写排空、MDU 退休、store 完成、Gewu 老写提交）在边界前提交/排空；断言覆盖未排空、WB 忙、MDU 在飞、非空 wbq 各情形（`pipeEmpty` 含 `!wbRedirect`，同步重定向优先）。
- **`swym` 原子**：指令译码/EX 标出 `swym`；MEM 新增 `SWYM` 状态（`swymLeft = immu12`，`swym 0` 当拍完成，`swym N` 占 `1+N` 拍），`curValid` 覆盖 `SWYM`，因此异步边界等待 `swym` 完成并提交后才进入；`swym` 不在取中断窗口内。
- **Gewu 异步测试剖面（参数化）**：`WuqingParams.asyncIntrProfile`（默认 false；生产 `Tiny/TinyTrace/TinyFPGA` 不打开）为仿真测试加入 `cfx_hart`（cfxha 15）与 `GewuFile` 的 `hart` 面，由核内测试时间计数驱动 `hart.timeValue` 并以 `wb.commit && !commitExc` 计退休，使共享 Gewu 的 timer source / `cg16` pending-mask-ack / `cg15` 入口帧 / `intr.valid-ack-vector` 真实路径在 Tiny 上可被覆盖；生产 Tiny 仍 `hart=None`（`intr.valid` 恒 0），结构/断言一致支持。测试剖面配置为 `WuqingTinyAsyncConfig`。
- **结构判据与断言**：`struct_check` 覆盖 Gewu 无 MEM 写/事件端口、WB 提交/捕获/holding/owner 断言、Core 单口仲裁与 async 边界断言、`swym` 状态、生产配置无 hart 面、生成 SV 的断言串与端口缺失；RTL `assert` 覆盖 wbq 杀/序/计数、push/pop FIFO 序、holding 长于 Gewu 寄存输出（`redirect before Gewu registered redirect.valid`）、Gewu 提交只在 WB commit 拍、cfx pending owner/早清、中断边界不变量、MDU/FCSR/RAS/scoreboard 边界。周期/等待拍数按新结构实测重标（权威见 `docs/core-wuqing-cycle-model.md`；§6.3 摘要/§7）。

## 附录 F. Kaiwu-Vast 接入（实现回填）

- **平台口径（Tiny / Vast 两套存储与流水）**：Tiny 无 cache / 无 MMU / 无 PTW / 无 TLB，8 KiB BootROM + 256 KiB 主 SRAM + 8 KiB hmon SRAM，Frontend/MEM 直连 SRAM（§1–§7 的流水与 `latency`/`gap`/S5–S18 仅在此平台实测）。Vast 为 64 KiB BootROM + 1 GiB PA RAM（VA 经 PTW）+ smon/hmon 各 64 KiB + 7×8 KiB cfx SRAM（ptw/cache/hart/pmem/uart/time/power），每侧 64 KiB L1 I/D `GewuCache`（VPO 索引/PA tag，I 只读、D 写回+写分配，8 beat 行填充/回写），共享 `GewuPtw`/TLB/叶子 PTE 缓存（2×8 PLRU、只叶子）；取指走 `WuqingVastFetch` 四路径（核内窗口直连；内存窗口 `useVM=1` 时经 `GewuPtw` 翻译后走 `useCache=1` 的 64 KiB I-cache 或直接物理 beat），访存走 `WuqingVastMem`（核内窗口直连 Get/Put；内存窗口经 PTW 后走 D-cache 写回+写分配或直接物理 beat；页表 A/D 经 D-cache/PTW），单一 TileLink A/D 仲裁器串行化直连 beat 与缓存/PTW 访问。**拍数影响**：Vast 取指/访存另加 TLB 查表、I/D cache 命中/缺失与 8 beat 行填充/回写、PTW walk MCP、同步维护命令扫描/回写；这些拍数在 Vast **未做逐指令周期实测**，`docs/core-wuqing-cycle-model.md` 的 Tiny 数值不得外推或套用为 Vast 值。

- **参数面（`WuqingParams`）**：`useVM` 选择翻译窗口（`cfx_ptw`），`useCache` 选择 I/D L1（`cfx_cache`）；Tiny 配置要求两者为 false（`WuqingTinyBaseConfig` 配置期 `require`），Kaiwu-Vast 两者为 true。`WuqingParams` 增加 Vast 核内窗口地址（smon/ptw/cache/hart/pmem/uart/time/power 基址/大小）、PA RAM 窗口、`timeTickSource` 与 `semiHostDirect`；`WuqingVastParams` 构造 Vast 的 load 窗口表（smon/hmon，入口 `+0x2000`）、只读窗口（BootROM/7 个 8 KiB cfx 窗口与 power SRAM）、PA RAM 与 direct semihosting。缺省无地址默认值，缺失即 elaborate 失败。
- **配置基座（`WuqingConfigs.scala`）**：`WuqingVastBaseConfig(withPaRam, bootROMImage)` 统一仿真与 FPGA 的 Vast SoC 形状：`WithDadaoVastAddressMap(withPaRam)`、`WithDadaoIncoherentCoherence`（无系统 LLC）、`WithDadaoNoAtomicNoInterrupts`（无 TL 原子/CLINT/PLIC，与 Wuqing Tiny 同口径）、`WithNoUART`/`WithNoDebug`/`WithNoBusErrorDevices`/`WithSerialTLTiedOff`/`WithNoBootAddrReg`/`WithNoCustomBootPin`、`WuqingVastParams` 与 `AbstractConfig`。`WuqingVastConfig` 取 `withPaRam = true` 与 `bootrom.vast.img`（仿真基线）；唯一 `WuqingVastFPGAConfig` 取 `WithDadaoFPGA50MHz` + `WithUARTTSIClient(115200)` + `withPaRam = true` + `bootrom.vast.linux.fpga.img`（板上无第二 FPGA/Linux 配置或第二 BootROM 镜像）。无中断源时 `Subsystem.scala` 向 `ibus` 接常量 0 的 `NullIntSource` 以满足 PLIC-less 中断总线的 sink 绑定。`WuqingTinyConfig`/`WuqingTinyTraceConfig`/`WuqingTinyAsyncConfig`/`WuqingTinyFPGAConfig` 保持 Tiny 参数与地址图。测试入口：`chipyard_engine` 对 `WuqingVast` 前缀选择 `+wuming_loadmem=`，`run_arch.py --chipyard-config WuqingVastConfig`（或 `--chipyard-sim`）选择 Wuqing Vast 仿真器。
- **FPGA 位流与板上最小启动**：唯一 `WuqingVastFPGAConfig` 在 server208 全实现（synth runtimeoptimized/place ExtraTimingOpt/route RuntimeOptimized，payload `befe1d0d37d7`，9323 s，FLOW_OK）：50 MHz 核组 WNS `+1.925`/TNS 0/0 failing（373857 端点，最差 `timeGen/count_reg[0]→core/ras/selWrOh_reg[45]` 17.775 ns/39 级），全设计 WNS `+0.126`/TNS 0/0 failing（404291 端点，最差在 200 MHz `clk_pll_i` MIG/AXI 组），LUT 154349/FF 136430/BRAM 205/DSP 38，DRC 0 error/0 critical；bit 8,977,892 B md5 `a0d2203e7f7ed5f6fcdc307007f36eed`。板上同一 bit（板端 md5 一致、PROGRAM OK）：Linux k0 marker（`power→hmon_k0→smon_k0→kernel`）PASS、Vast semihost script PASS、`arch-power-001`/`arch-hmon-001` cfx PASS。
- **直连 semihost 的 `rd8` 目的声明（Linux 启动修复）**：Vast `trap cfx_hmon, 0x3FF00` 在 MEM SEMI 状态把标量写回 `rd8`；`WuqingId` 与 `WuqingExecute` 必须把 `rd8` 声明为非 single 目的（`dstInfo.en/grp0=RD/idx0=8`），否则紧跟其后的 `rd8` 消费者（Linux `dadao_semihost_readc` 的 `trap; cmp.si rd4, rd8, 0`）在 SEMI 应答前锁存旧值，busybox 行编辑把全部输入渲染为 `?`。最小修复（仅 `WuqingId`/`WuqingExecute`/`WuqingCore` 三处声明与实例化传参，不改共享 Gewu/ABI/BootROM/镜像）后重出唯一 `WuqingVastFPGAConfig` 50 MHz bit（payload `65597914ade8`/manifest `65597914ade83a6b7e3cc523e845e044`，server208，synth runtimeoptimized/place ExtraTimingOpt/route RuntimeOptimized，8903 s，EXIT 0/FLOW_OK）：50 MHz 核组 WNS `+1.693`/TNS 0/0 failing（373846 端点）；全设计/200 MHz 组 WNS `−0.182`/TNS `−1.186`/11 failing（全部 `clk_pll_i` MIG/AXI，50 MHz 口径按板上通过接受）；LUT 154647/FF 136420/BRAM 205/DSP 38，DRC 0 error/0 critical；bit 8,950,608 B md5 `de5bffeafec4608bb76693b4bf80e262`。板上同一新 bit（板端 md5 一致、PROGRAM OK）：`trap; cmp rd8` 探测由旧 bit 的 `R10-FAIL`（exit 0xE3）转为 `R10-OK`（rc 0）；复用外部 initramfs 内核（`61f85c…`）+ minifs（`77b655…`，425 applets）启动到 `/init → busybox sh`，固定命令套件 20/20 PASS（guest exit 7，load 936.96 s / wall 1785.04 s），真实 tty 交互 shell（`echo DADAO-LINUX-SHELL-OK` 回显/输出、`exit 7` rc=7），截断 initramfs（`INITRAMFS-FORMAT`、0 TSI writes、未放核）与坏 boot info（smon 拒绝、`wait_rc=3`）均按失败语义；同一镜像 QEMU/gem5 参照 rc=7 且 post-`/init` 101 B 相等。
- **Gewu cfx 面（`WuqingGewuParams`）**：Tiny 保持 cfx3（hmon）/cfx63（power）；Vast 增加 cfx0 umon、cfx2 smon、cfx4 ptw、cfx5 cache（`cache_exist` 由 `useCache` 决定）、cfx15 hart、cfx32 pmem、cfx61 uart、cfx62 time，并启用 `powerCtrl`/`power` SRAM 第二块与 `modeEntry`（两轴判权/模式进入路由）；cfx33（blk）按现有 FPGA 范围不实现，访问为 `CFXREG`。`GewuPtw`、`GewuCache`、`GewuPmem`、`GewuTime` 实例与寄存器行使用共享 `dadao-gewu` 接口。
- **核内取指（`WuqingVastFetch`）**：`addr[47:42] != 0` 的核内窗口按 specWindows 直连取指 TileLink Get（与 Tiny 同口径）；内存窗口按 `cfx_ptw_enable` 决定 CFXMEM（0）或进入共享 `GewuPtw` 翻译（1），再经 I-cache（64 KiB/侧、只读、PA tag）或（`useCache=false`）直接物理 beat。翻译/缓存错按 `CFXMEM` 或 `PTWFAULT`+detail 作为精确取指候选随条目进入流水线并在 WB 提交；`IALIGN` 仍由 fq 产生。
- **核内访存（`WuqingVastMem`）**：MEM 的 `memReq/memResp` 保持单请求/单响应；核内窗口直连数据 TileLink Get/Put（`wmask`/大端车道同 Tiny）；内存窗口经 `GewuPtw` 翻译并按 PA RAM/BootROM 后备与 manager 能力检查；`useCache=true` 时翻译后 beat 走 D-cache（64 KiB/侧、写回+写分配、PTW 第二请求口、页表 A/D 同经 D-cache），`useCache=false` 时走直接物理 beat。单一 TileLink A/D 仲裁器串行化直接 beat 与缓存/PTW 访问；故障带 `cause`（`CFXMEM`/`PTWFAULT`）、`info`（VA，或 `PTWACCERR` 的 PTE PA）与 `ptwDetail` 返回 `WuqingMemory`，单次与迭代器均按 WB 精确提交（块传输保持部分生效与首个失败元素信息）。
- **共享 PTW/缓存维护/写即执行**：核只实例化一个 `GewuPtw`；取指翻译、访存翻译与 `cfx_ptw_tlb_control` 经核内单请求仲裁器共享（TLB command 优先于翻译请求）。`cfx_cache_ctrl` 由 WB 写即执行状态（`sCmd`）在写提交前顺序跑 I 侧后 D 侧维护（`cache_enable` 为 0 的侧 no-op，I `clean` no-op；`op=none`/侧不选为无条件 no-op）；`cfx_ptw_tlb_control` 的 `none` 不产生命令，范围/操作数非法按 `CFXREG` 在写提交前拒绝；维护/写回失败按 `PTWFAULT`+`PTWACCERR` 精确报告。维护指令完成后重定向前移至下一条指令并刷新前端预取，保证 I 侧失效后重新取指与后续访存顺序。
- **Vast 异常/模式/异步与 semihost**：Vast 的 `trap`/`escape` 在 WB 按 `modeEntry` 路由：未实现（非保留）`trap` 报 `CFXREG`、保留 `cfxha` 在 ID 报 `ILLI`、掩码拒绝报 `CFXPERM`，合法 `trap` 以目标 cfx 为入口；`escape` 非法报 `CFXESC` 进入当前 cfx。`PTWFAULT` 的 16 位 detail 在异常提交拍同步写入 `cfx_ptw cg8 rc4`。异步中断在指令边界（`olderDrained`：WB/MEM 老指令与 `wbq`/MDU 排空后）取在最早未提交指令前，杀年轻 ID/EX/MEM 项并清访存保留标记；`intr.ack` 同拍提交入口帧/模式（共享 `GewuFile`）。Vast 的 `trap cfx_hmon, 0x3FFxx` 走 direct semihosting 请求/应答（`rd16` 服务号、`rb16` 参数块、`rd8` 返回值），不进入 trap 向量；`cfx_power` 的 `power_ctrl` 事件结束仿真；`cfx_pmem` DMA 在 tile 由 `GewuPmem` 引擎执行，`GewuTime` 同源提供 `cfx_time`/`cfx_hart cycle`，`cfx_uart` 仅寄存器面。
- **Tiny 不回归**：`WuqingParams` 的 Tiny 配置与 `WuqingTiny*` 配置保持原地址图/窗口/无缓存路径；Vast 分支全部由 `useVM`/`useCache` elaboration 期选择，Tiny 生成物仅新增端口/故障字段与 `cfx2` trace 行，行为与既有 Tiny 用例兼容。
