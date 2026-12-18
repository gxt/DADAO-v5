# Gewu 机器状态与 wuming 重整规格（讲义底稿）

> **定位**：本册定义「什么状态归 Gewu、什么状态归核」，给出 Gewu 各模块的端口/状态机/MCP 预算、三核参数面、wuming 取指与寄存器端口方案、访存 MCP、简单指令拍数、维护命令术语、DMA 一致性、中断/时间基、搬运清单与评测方法。它是讲义底稿，也是后续 RTL 拆分与 wuming 重整的设计输入。
>
> **真源关系**：语义（寄存器、异常、TLB、cache、时间、DMA）以 `sdd/spec/` 与 `sdd/contracts/` 为准；本册只回答「状态放在哪、模块怎么接、拍数怎么量」。与 `sdd/spec/` 或合约冲突时阻断实现，走变更流程，不在本册改写语义。
>
> **状态**：规格稿。模块名、参数名是目标形状；现有 RTL 的类名/状态名只用于对账，不表示已实现。拍数凡标「预算」者为设计上限，不是实测值；实测由评测任务回填。
>
> **平台口径**：Kaiwu-Tiny 与 Kaiwu-Vast 的存储组成、cache/PTW、取指/访存路径与实测拍数口径集中对照见 §1.4（Tiny 无 cache/MMU/PTW，8 KiB BootROM + 256 KiB 主 SRAM + 8 KiB hmon；Vast 64 KiB BootROM + 1 GiB PA RAM + smon/hmon 各 64 KiB + 7×8 KiB cfx SRAM + 每侧 64 KiB L1 I/D `GewuCache` + 共享 `GewuPtw`/TLB/叶子 PTE 缓存）；`wuqing` Vast 逐指令周期未测、不得外推。
>
> **门控**：本册的模块/状态清单与组件补丁树 RTL 的现场对账由运行期证据目录内的 `run.sh` 校核；文档存在性、引用条目与对账可注入反例。

## 1. 状态归属

### 1.1 三类状态

- **程序可见（架构）状态**：指令语义直接读写的状态——PC/IP、四组寄存器 `rd`/`rb`/`rf`/`ra`、RAS 指针与项、FCSR、cfx 寄存器行、异常帧与原因字段、TLB/cache 的软件可观测效果、时间读数。ISA 语义见 `sdd/spec/SimRISC-00`–`sdd/spec/SimRISC-12`；cfx 行语义见 `sdd/spec/DADAO-12-SEE-主管系统运行环境.md`「共有寄存器设计规范」「专有寄存器设计规范」与 `sdd/spec/DADAO-13-HEE-超管系统运行环境.md`「cg3 - hypv mode 寄存器」。
- **机器控制状态**：只由硬件维护、软件通过 cfx 维护命令或设备寄存器间接影响的状态——TLB 条目与 A/D 挂起位、cache 行/脏位/LRU、LLC 目录（`GewuLlc` 预留，不实例化）、DMA 引擎与完成状态、时间计数器、每源 pending/mask/ack、外设寄存器面。归属见 `contract-tlb` TLB-01/TLB-02、`contract-cache` CACHE-01/CACHE-05、`contract-see`「cfx_pmem DMA 控制/状态与中断面」「异步源接口（源侧 cg16 + monitor 掩码 cg15 rc2）」。
- **存储内容**：BootROM、核内 SRAM、PA RAM、PMEM SRAM、块设备介质。它们是机器存储，不是 Gewu 的内部状态；Gewu 只提供地址译码、访问端口与维护命令。

### 1.2 归属表

| 状态 | 归属 | 依据 |
| --- | --- | --- |
| PC/IP、取指/译码/执行/写回、流水冲刷与 redirect | 核 | `ADR-0053` D4（PC/flush 归核）；`sdd/spec/SimRISC-06` |
| `rd`/`rb`/`rf`/`ra` 四组寄存器、RAS、FCSR | 核 | `sdd/spec/SimRISC-00`「指令域说明」「压栈流程（call 指令）」；`sdd/spec/SimRISC-02`；`sdd/spec/SimRISC-07` |
| run mode、current/prev cfx、异常帧、`cause_id`/`cause_ip`/`cause_info`、`escape` 出口意图 | `GewuFile` | `sdd/spec/DADAO-12`「cg4 - 同步异常现场寄存器」「cg5 - 退出异常现场寄存器」「异常进入与异常退出」；`contract-see`「cfx 与权限」 |
| 各 cfx 的寄存器行与判权/分发 | `GewuFile` | `ADR-0053` D3；`sdd/spec/Kaiwu-测试机运行环境.md`「cfx 与权限」 |
| TLB 条目、匹配键、命中检查、填充、A/D、维护命令 | `GewuTlb`/`GewuWalker`/`GewuTlbCmd` | `contract-tlb` TLB-01/TLB-02/TLB-12/TLB-17/TLB-19/TLB-21/TLB-23/TLB-37 |
| I/D cache 阵列、填充、回写、维护命令 | `GewuCache` | `contract-cache` CACHE-01/CACHE-05/CACHE-09/CACHE-19/CACHE-20/CACHE-24 |
| 系统级 LLC 的维护/统计端口 | `GewuLlc`（预留，未实例化） | 无架构 `cfx_llc`：`sdd/spec/DADAO-12` 变更记录已删除 `cfx_llc`；Kaiwu-Tiny/Vast 均无系统 LLC（coherence root 为 pass-through `TLNameNode`），本模块只定义端口与参数 |
| `cfx_pmem` SRAM 寄存器面、DMA 引擎与完成状态 | `GewuFile` + `GewuPmem` | `sdd/spec/DADAO-12`「cfx_pmem - physical memory management」；`contract-see`「cfx_pmem DMA 控制/状态与中断面」 |
| `cfx_blk` 几何/命令/中断面 | `GewuFile` + `GewuBlk`（预留） | `sdd/spec/DADAO-12`「cfx_blk - block device」；`contract-see`「cfx_blk（cfxha 33，块设备）」 |
| 每源中断 pending/mask/ack、monitor 异步掩码、`cfx_hart` 异步帧 | `GewuFile` | `contract-see`「统一异步中断（测试机约定，hart-first）」「cfx_hart（cfxha 15，单 hart）」 |
| 时间基状态与接口（tick 源 = 核 cycle）、`cycle` 读数 | `GewuTime` + `GewuFile` | `sdd/spec/DADAO-12`「cfx_time - 全局时间计数器」「cfx_hart - hart management」；`contract-see`「cfx_hart（cfxha 15，单 hart）」 |
| UART32/UART33 寄存器面与中断面 | `GewuFile` + `GewuUart`（预留） | `sdd/spec/DADAO-12`「cfx_uart - uart」；`contract-see`「统一异步中断（测试机约定，hart-first）」 |

### 1.3 不归 Gewu

- **指令译码**：`trap`/`escape`/`cfx2rd`/`cfx2rc` 等 cfx 指令的译码留在核（`ADR-0053` D7）；Gewu 只接收已译码的 `(cfxha, cg, rc, write)` 与架构事件。
- **PC 与流水冲刷**：Gewu 只输出 `redirect.valid/target`；PC 更新与冲刷由核执行（`ADR-0053` D4）。
- **TSI over UART 与 semihosting 宿主通道**：是宿主调试/系统调用链路，不是 `cfx_uart`，不迁入 Gewu（`sdd/spec/Kaiwu-测试机运行环境.md`「semihosting」）。
- **BootROM/SRAM/PA RAM 的内容**：机器存储，不是 Gewu 状态；Gewu 只提供端口与维护命令。
- **物理实例化**：TLB/cache 数组与维护引擎实例化在 tile 内（`GewuLlc` 仅预留端口，不实例化数组），数据通路直连核；外设经各自总线端口接入；Gewu 只发 `redirect.valid/target`，不驱 PC/冲刷（`ADR-0053` D4）。Gewu 内部可有寄存级/队列与 `Decoupled`/`Valid` 边界，但不作为核的流水级。

### 1.4 平台存储与拍数口径（Kaiwu-Tiny / Kaiwu-Vast）

几何真源为 `sdd/data/machine.yaml` 与 `sdd/spec/Kaiwu-测试机运行环境.md`；两平台存储不同，取指/访存拍数差别大，读任何周期数字前先确认平台。

| 项 | Kaiwu-Tiny | Kaiwu-Vast |
| --- | --- | --- |
| 存储组成 | BootROM 8 KiB + 主 SRAM 256 KiB + hmon SRAM 8 KiB（48 位核内地址） | BootROM 64 KiB + PA RAM 1 GiB（VA 经 PTW）+ smon/hmon 各 64 KiB + 7×8 KiB cfx SRAM（ptw/cache/hart/pmem/uart/time/power） |
| cache / MMU / PTW / TLB | 无 cache / 无 MMU / 无 PTW / 无 TLB | 每侧 64 KiB L1 I/D `GewuCache`（VPO 索引/PA tag，I 只读、D 写回+写分配，8 beat 行填充/回写）；共享 `GewuPtw`/TLB/叶子 PTE 缓存（2×8 PLRU、只叶子） |
| 取指路径 | 直连同步 SRAM | 四路径：BootROM、hmon/mode SRAM 旁路（`VA[47:42]≠0`）、内存窗口 TLB+I-cache 命中、I-cache 缺失行填充；页表走查另经 A/D |
| 访存路径 | `MemUnit` 直连 SRAM beat | 内存窗口 TLB+D-cache 命中/缺失/写回或直接物理 beat；核内窗口直连；页表 A/D 经 D-cache/PTW |
| 系统 LLC | 无（coherence root 为 pass-through `TLNameNode`） | 无（同左） |

**测量配置与口径差**：

- Tiny 实测：`WumingTinyConfig`（`tdd/inst` 镜像）与 `WuqingTinyTraceConfig`（275 镜像）。`docs/core-wuming-cycle-model.md` §3 为执行/写回模型（C 类 `ld` 6 / `st` 7 为 `EXEC` 之后到写回完成，**不含 `EXEC` 拍**；D 类 `1×N+5×beats` 为模型本体）；`docs/core-wuming-latency-and-fmax.md` 的执行/写回与总拍**含 `EXEC` 拍**，故 `ld` 7 / `st` 8、`ldm.o` N=1 7、`stm.o` N=1 8，两册差 1 拍恰为 `EXEC`；B3/B4/B5（`div`/FP）两册一致（均含 `EXEC` 拍）。D 类逐样本以 latency 册含 `EXEC` 实测为准（`ldm.o` N=3 4 样本 21 拍、`stm.o` N=3 两样本 22/23 主峰 22）；cycle-model §3 模型值保留为执行模型与生成器输入。
- Vast 实测：`WumingVastConfig` 仅 **hmon SRAM 取指**探针覆盖全族（每族 4–8 条连续指令，取主峰）；`mul.*` 为当前重测（取指 4 拍、`fetchresp latency` 3）；BootROM 仅简单指令样本（取指 5、总拍 6）；内存窗口 I-cache 命中/缺失为 **Gewu 结构重整前**实测（取指 6、总拍 7、首 beat 缺失 58，命中 616/缺失 2、填充 57 拍×2 线），重整后 `GewuTlb` 查表 2 拍、`GewuCache` 命中 2 拍的拍型已变（§2.13），**内存窗口整条拍数未重测**，不得把重整前数值或 Tiny 表当 Vast 通用值。
- `wuqing` 的周期册 `docs/core-wuqing-cycle-model.md` 仅 `WuqingTinyTraceConfig` 实测，Kaiwu-Vast（PTW + L1 cache + PA RAM）**无逐指令周期实测、不得外推**；Vast 存储与流水行为见 `docs/core-wuqing-microarch.md` 附录 F。

**典型族对照（取指 / 执行写回 / 总拍；`core-wuming-latency-and-fmax.md` 含 `EXEC` 口径）**：

| 族 | Tiny（SRAM 直连） | Vast（hmon SRAM） | 其他路径 / 未测项 |
| --- | --- | --- | --- |
| `add.si` | 4 / 1 / 5 | 7 / 1 / 8 | BootROM 5 / 1 / 6；内存窗口 I-cache 命中 6 / 1 / 7（重整前，重整后未重测） |
| `shl.o` | 4 / 2 / 6 | 7 / 2 / 9 | 其他路径未测 |
| `mul.uw` | 4 / 1 / 5 | 4 / 1 / 5（当前 hmon 重测） | 未测 |
| `mul.uo` | 4 / 2 / 6 | 4 / 2 / 6（当前 hmon 重测） | 未测 |
| `div.uo` | 4 / 65 / 69 | 7 / 65 / 72 | 未测 |
| `ftadd` | 4 / 7 / 11 | 7 / 7 / 14 | 未测 |
| `ftfma` | 4 / 11 / 15 | 7 / 11 / 18 | 未测 |
| `ftdiv` | 4 / 31 / 35 | 7 / 31 / 38 | 未测 |
| `ld.o` | 4 / 7 / 11 | 7 / 10 / 17 | 其他路径未测 |
| `st.o` | 4 / 8 / 12 | 7 / 11 / 18 | 其他路径未测 |
| `ldm.o` N=1 / N=3 | 4 / 7 / 11；4 / 21 / 25 | 7 / 10 / 17；7 / 30 / 37 | N=8、其他路径未测 |
| `stm.o` N=1 / N=3 | 4 / 8 / 12；4 / 22 / 26 | 7 / 11 / 18；7 / 31 / 38 | N=8、其他路径未测 |
| 块复制（N=3）、`call`/`ret` | 块复制总拍 6–7；`call`/`ret` 5 | **未测** | 未测 |

- 两平台整数、乘除、FP、分支的**执行/写回逐项相等**；访存族（`ld`/`st`/`ldm`/`stm`）Vast 执行/写回比 Tiny 多 3–9 拍（存储路径差异，非核内执行级），整条另加取指差。
- Tiny/Vast 取指与访存路径的差异、测量配置与未测项详见 `docs/core-wuming-latency-and-fmax.md` §1–§4/§9，以及 `docs/core-wuming-cycle-model.md` §8。

## 2. Gewu 模块与接口

### 2.1 公共约定

- **MCP（multi-cycle operation）**：复杂操作走 `start`/`busy`/`done`（或 `valid`/`ready` + `resp.valid`）握手；核在 `done` 前不假设结果。**例外**：cfx 写指令（`cfx_ptw_tlb_control`、`cfx_cache_ctrl`、`cfx2rd`/`cfx2rc`）按合约**同步完成**——写指令返回即生效，Gewu 内部可以多拍执行，但不得对软件暴露 busy/done（`contract-tlb` TLB-37、`contract-cache` CACHE-24）。
- **时钟/复位**：Gewu 与核同钟同复位；跨时钟域（UART、块设备）由各自的外设壳处理，不在 Gewu 核心内引入异步 FIFO。
- **地址宽度**：VA 48 位（核内地址 `VA[47:42]` 选窗口）；PA 56 位（cache/TLB 维护与 DMA 用）；cfx 内部偏移 42 位。
- **顺序**：Gewu 默认单写者、单端口；多请求者（I/D TLB、wuqing 双请求）由顶层仲裁，参数化开启。
- **边界**：跨模块边界全部寄存或走 `Decoupled`/`Valid` 握手；异常/`escape`/异步进入在 GewuFile 输入寄存器后提交，外设中断事件经同步/寄存级再进 pending，MCP 与固定拍流水的分层见结构规格。

### 2.2 `GewuFile`

**职责**：cfx 寄存器堆、判权/帧/向量/`escape`/`power`/`hmon`、每源中断面、维护命令寄存器、外设寄存器面；只接受架构事件输入，不感知流水。

**端口**（宽度按 64 位数据面）：

| 端口 | 方向 | 宽度 | 握手/语义 |
| --- | --- | --- | --- |
| `addr.ha`/`addr.cg`/`addr.rc` | in | 6/6/6 | 组合读地址 |
| `wEn`/`wdata` | in | 1/64 | cfx 写提交（架构事件） |
| `rdata`/`readOk`/`writeOk` | out | 64/1/1 | 组合读数据、行存在、写合法 |
| `excp.valid`/`targetSel`/`targetHa`/`cause`/`causeIp`/`info` | in | 1/2/6/64/64/64 | 同步异常入口；输入先入 `excpR*` 寄存器，下一拍提交帧/计数器/`redirect` |
| `escape.valid`/`ha`/`legalLat` | in | 1/6/1 | `escape` 返回；输入先入 `escapeR` 寄存器，合法性与 `escapeCommit` 在寄存输入上判定 |
| `redirect.valid`/`target`/`cause`/`causeIp`/`info`/`isEscape` | out | 1/64/64/64/64/1 | 寄存输出（`redirectValidR` 等）；核以该寄存拍作为重定向点 |
| `intr.valid`/`frame`/`vector`/`causeIp`/`ack` | out/in | 1/64/64/64/1 | 异步源合并后的一次进入；`ack` 在接受拍寄存，帧/计数器/模式在寄存拍提交 |
| `ptw.*` | out/in | — | `enable`、`ptbr[39:0]`、`tlbAsid[15:0]`、`tlbAddrStart[41:0]`、`tlbAddrSize[63:0]`、`tlbControl`、`tlbControlData`、`faultValid/faultDetail[15:0]` |
| `cache.*` | out | — | `enable[1:0]`、`addrStart[55:0]`、`addrSize[63:0]`、`control`、`controlData[63:0]` |
| `pmem.*` | out/in | — | `cmd`（`Decoupled`：`src/dst[63:0]`、`size[29:0]`、`dir`，START 后寄存保持到接受）、`busy/done/error` |
| `hart.timeValue`/`hart.retire` | in | 64/1 | `cycle` 与 `insn` 读数源 |
| `time.timeValue` | in | 64 | `cfx_time_value` 读数源 |

**状态机**：无。读写是组合译码；写提交在事件拍更新状态；异常/`escape` 输入寄存一拍后提交帧、`trapNum`/`syncNum`/`escapeNum`/`asyncNum` 计数器、post-entry mask 与模式，`redirect` 为寄存输出；异步 `ack` 接受拍寄存后下一拍提交捕获组与计数；每源 pending/mask/ack 由寄存器保持。
**MCP 预算**：读/写 1 拍；`power` 动作 1 拍；异常/`escape` 入口经输入寄存器多 1 拍、`redirect` 输出寄存器再 1 拍，异步进入在 ack 寄存拍提交。
**参数**：`cfx: Seq[GewuCfxParams]`、`monitor`、`dataBits`、`modeBits`、`runModeReset`、`runCfxReset`、`hypvMode`、`ptw/cache/hart/time/uart/pmem` 的 `Option` 面。

### 2.3 `GewuTlb`

**职责**：I/D 两张一级 TLB（per-hart），匹配键（VA 页号 + ASID/G）、命中检查（SPF/GPF、HSJU、R/W/X）、条目的 A/D 本地位与挂起位、受害者选择（与 RocketChip 同构：普通页 `SetAssocLRU` 的 `plru`、超页 `PseudoLRU`，无效项优先）、A/D 原子 OR 回写引擎（`contract-tlb` TLB-12/TLB-15）。命中不重读 PTE（TLB-07）。

**端口**：

| 端口 | 方向 | 宽度 | 握手/语义 |
| --- | --- | --- | --- |
| `look.valid`/`look.va`/`look.isFetch`/`look.isWrite`/`look.asid`/`look.runMode` | in | 1/64/1/1/16/2 | 一拍 Valid 请求先入 `lookReqR` 寄存器；每侧一个实例或 `side` 选择 |
| `hit.valid`/`hit.hit`/`hit.pa`/`hit.fault`/`hit.detail`/`hit.idx` | out | 1/1/64/1/16/8 | 寄存级命中结果（`hitBitsR`，Valid 在查表比较后一拍给出） |
| `touch.valid`/`touch.idx`/`touch.isWrite` | in | 1/8/1 | 命中置 A/D（单拍） |
| `fill.valid`/`fill.va`/`fill.superpage`/`fill.pte`/`fill.ptePa`/`fill.asid`/`fill.aPend`/`fill.dPend` | in | 1/64/1/64/64/16/1/1 | 走查成功后的填充（单拍） |
| `victim.valid`/`victim.dirty`/`victim.idx`/`victim.pte`/`victim.ptePa` | out | 1/1/8/64/64 | 受害者；脏项由 A/D 引擎回写后再填充 |
| `cmd.probe`/`cmd.clear`/`cmd.kill` | in | 索引+编码 | 维护命令执行体（由 `GewuTlbCmd` 驱动）；A/D 回写端口在独立的 `GewuTlbAd` 上 |

**状态机**：查表无 FSM；请求先寄存到 `lookReqR`、比较结果寄存到 `hitBitsR`（请求/响应各一拍寄存边界，CAM 比较由寄存请求驱动）；命中/填充均由寄存事件拍更新条目。条目的原子 A/D 读改写是独立模块 `GewuTlbAd`（`sIdle`/`sGet`/`sGetWait`/`sPut`/`sPutWait`，失败保持条目并报 `PTWACCERR`），由 `GewuPtw` 启动；`GewuTlb` 只保存本地 A/D 位与挂起位。
**MCP 预算**：查表请求/响应寄存边界 2 拍（加组合 CAM）；填充 1 拍；A/D 回写每次 2 个 8 B 总线动作（读 PTE + 写回，Get/Put 请求与响应均寄存），失败即停。
**参数**：`nSets=2`、`nWays=8`、`nSuperEntries=4`、`nRequesters`（wuming=1，wuqing=2）。表内没有 D 位开关：I 表不建 D 状态，由 `isFetch` 选表。

### 2.4 `GewuWalker`

**职责**：两级页表走查（L1 超页/普通页、L2 普通页），按 `sdd/spec/DADAO-12`「超页的地址转换」「普通页的地址转换」的四步流程；只做走查与叶子判定，**不做淘汰写回**；每次 walk 单发。

**端口**：

| 端口 | 方向 | 宽度 | 握手/语义 |
| --- | --- | --- | --- |
| `start`/`busy`/`done` | in/out | 1 | MCP：`start` 单拍并在该拍捕获 `walkCtx`，`done` 单拍寄存输出 |
| `req.va`/`req.isFetch`/`req.isWrite` | in | 64/1/1 | 走查请求（`start` 拍捕获到 `walkCtx`） |
| `ptbr`/`asid`/`runMode` | in | 40/16/2 | 走查上下文（只在 `start` 拍进入 `walkCtx` 寄存器） |
| `resp.pa`/`resp.fault`/`resp.detail`/`resp.info` | out | 64/1/16/64 | 叶子结果/故障（`done` 寄存输出） |
| `mem.req`/`mem.resp` | out/in | 64 位 beat | PTE 读：`mem.req` 为寄存/1 项 Queue 的 Decoupled 输出；`mem.resp` 先入响应寄存器（`memRespValid`/`memRespData`/`memRespError`）再进等待态；经 `GewuPtw` 仲裁到 `GewuCache` 页表端口 |

**状态机**：`sIdle`、`sL1Addr`、`sL1Look`、`sL1Decide`、`sL1Wait`、`sLeafL1`、`sL2Look`、`sL2Decide`、`sL2Wait`、`sLeafL2`（共 10 态）；L1/L2 地址先写入 `addrReg`，下一拍从地址寄存器读 PTE 缓存 tag/PLRU 并把命中/数据寄存（`pteHitReg`/`pteDataReg`/`pteWayReg`），叶子判定只用寄存结果；超页在 `sLeafL1` 结束。
**MCP 预算**：最多 2 次 PTE 读；每次为一次 `GewuCache` 往返（命中固定 2 拍，miss 另加 8 beat 行填充）；PTE 缓存命中不读内存，但仍经 2 拍寄存级查 tag/PLRU 并计入 walk 多拍；不设固定总拍数，`done` 为唯一完成判据。
**参数**：`maxOutstandingWalks=1`（wuming）、`pteCacheEntries=16`（按机型：Kaiwu-Tiny 无 PTW/MMU ⇒ 无 PTE 缓存、参数不生效；Kaiwu-Vast 的 `GewuPtw` 为 2 组 × 8 路 = 16 项、PLRU、按叶子 PTE 物理地址索引、项存 PTE 原值，命令/硬件回写/条目淘汰使其失效；wuming/wuqing/wuxing 的核类型不改变该事实）、`paRamBase/paRamSize/romBase/romSize`。

**术语边界**：本项目**没有 Rocket 的 L2TLB**。这里的 PTE 缓存是一个独立的小缓存（Vast 默认 **2 组 × 8 路 = 16 项、PLRU**），只缓存**叶子 PTE**；不含 Rocket L2TLB 的 non-leaf `pte_cache`、多级/分片结构或三级 PTW 流水。

### 2.5 `GewuTlbCmd`

**职责**：执行 `cfx_ptw_tlb_control` 的 `clean`/`invalid`/`flush` × `all`/`VA`/`range` × `ASID_ANY`/`G`；按 I 表先、D 表后逐条目扫描；`clean` 回写保留、`invalid` 不写回删除、`flush` 回写后删除；条目级、首错即停、一条指令最多报一处失败（TLB-17/TLB-37）。

**端口**：

| 端口 | 方向 | 宽度 | 握手/语义 |
| --- | --- | --- | --- |
| `start`/`done`/`error`/`errorAddr` | in/out | 1/1/1/64 | 同步完成语义：`start` 捕获命令、地址、长度与 `rangeEnd` 译码到寄存器；`done`/`error`/`errorAddr` 寄存输出，在写指令返回前给出 |
| `op`/`scope`/`asidAny`/`startAddr`/`size` | in | 2/2/1/42/64 | 已由 `GewuFile` 编码检查，先寄存再扫描 |
| `probe`/`clear`/`kill` | out | 索引+条目 | 按寄存扫描索引（`side`/`idx`）驱动 `GewuTlb` |
| `wb`/`wbDone` | out/in | `GewuTlbAdReq`/`GewuTlbAdDone` | 脏项 A/D 回写交给共享的 `GewuTlbAd`；页表内存端口由 `GewuPtw` 仲裁 |

**状态机**：`sIdle`、`sScan`、`sWbWait`、`sDone`；命令先寄存再扫描，扫描索引按寄存状态推进。
**MCP 预算**：每条目 1 拍扫描；命中脏项时等一次 A/D 回写（2 个总线动作）；失败立即 `sDone`，条目保持、首错即停。
**参数**：无几何参数；条目数从 `GewuTlb` 读。

### 2.6 `GewuPtw` 顶层

**职责**：连接 `GewuFile.ptw` 寄存器面、`GewuTlb`（I/D）、`GewuWalker`、`GewuTlbCmd`，仲裁唯一的页表内存端口。

**端口**：核侧 `req`（`va`/`isFetch`/`isWrite`；入口捕获 `reqVa`/`reqFetch`/`reqWrite`/`reqAsid`/`reqRunMode`/`reqPtbr`）、`resp`（`pa`/`fault`/`detail`/`info`，寄存输出）、`cmd`/`cmdDone`（`cmd` 先入 `cmdPending`/`cmdReg` 寄存器，`cmdDone` 寄存输出）；内存侧 `mem.req`/`mem.resp`（只在寄存请求上仲裁：walker > A-D Get > A-D Put，经 `WumingMemUnit.ptw` 的请求/响应寄存边界连接 `GewuCache` 的 `ptw` 端口）。
**状态机**：`sIdle`、`sLookReq`、`sLookWait`、`sWalk`、`sFill`（TLB 查表经 `sLookReq` 发一拍请求、`sLookWait` 等寄存 `hit.valid`；miss 进 `sWalk` 等走查，脏受害者先经 `GewuTlbAd` 写回再在 `sFill` 填表）。
**MCP 预算**：查表经寄存边界（请求寄存器 + 响应寄存器）后应答；命中不读内存，走查完成（miss）或维护命令按 `GewuTlbCmd` / `GewuTlbAd`。
**参数**：`maxOutstandingWalks`、`pteCacheEntries`（按机型，见 2.4）、I/D 请求者数。

### 2.7 `GewuCache`

**职责**：I/D 两个实例（`GewuCache` 按参数实例化两次，不是两个类），64 KiB/侧（128 组 × 8 路 × 64 B，tagBits = 43），VPO 索引、PA tag（VIPT 结构，索引 + 行偏移 13 < 16 ⇒ 在 64 KiB 页内、无别名、无 ASID 依赖）；D 侧 write-back + write-allocate + 脏位，I 侧 read-only；维护 `clean`/`invalidate`/`flush` × `all`/单行/区间（`contract-cache` CACHE-19/CACHE-20/CACHE-24），I/D 选择留在核的 `cfx5` 定序器（CACHE-21 先 I 后 D，`cache_enable` 为 0 的一侧不下发）。

**端口**：

| 端口 | 方向 | 宽度 | 握手/语义 |
| --- | --- | --- | --- |
| `core.req` | in | Decoupled | `addr`(PA)/`vaddr`(VA)/`write`/`wdata`/`wmask`；先入 `s1_req` 寄存器（含 `requester` 位） |
| `core.resp` | out | Valid | `data`/`error`；寄存输出（`respValidR`/`respDataR`/`respErrorR`/`respPtwR`），单拍脉冲 |
| `ptw.req`/`ptw.resp` | in/out | Decoupled/Valid | 页表端口（优先级高于核请求：走查本身要用这个 cache）；响应同样来自响应寄存器 |
| `maint.cmd`/`maint.done`/`maint.error`/`maint.errorAddr` | in/out | Decoupled + 1/1/64 | 维护命令先入 `GewuCacheMaint` 的命令寄存器再扫描，同步完成（CACHE-24）；`done`/`error`/`errorAddr` 寄存输出 |
| `tl` | out | TileLink | 访存主口（PA）；A/D 通道由填充与回写引擎的寄存状态驱动并仲裁 |

**状态机**：`sIdle`、`sS1`、`sEvictStart`、`sEvictWait`、`sFillStart`、`sFillWait`、`sMaint`（7 态；命中在 `sS1` 比较/选路后直接写响应寄存器并回 `sIdle`，填充/维护子状态在引擎内）。`sIdle` 接受请求写入 `s1Req`/`s1Valid` 并把 VPO 组号同拍送阵列同步读；`sS1` 用 PA tag 比较/选路、命中写响应寄存器并在 store hit 合并写一个 beat；miss 在 `sS1` 锁存受害者路/tag 与（脏时的）整行，经 `sEvictStart`/`sFillStart` 以 `Decoupled` 握手启动引擎；填充按 D beat 流式写数据 bank，末拍后写 tag/valid/dirty/TrueLRU。
**MCP 预算**：命中**固定 2 拍**（接受拍 `sIdle` 发同步 SRAM 读 → `sS1` 比较/选路并写响应寄存器，下一拍 `resp.valid` 可见；store hit 在 `sS1` 写一个数据 beat），miss 另加 8 beat 行填充（脏受害者先锁存行数据再 8 beat 回写，填充/回写请求各经引擎请求寄存器）；维护单行先寄存命令，再读口 1 拍 + 判定 1 拍，必要时经寄存写回请求 8 beat 回写，扫描每项读 + 判定各 1 拍。
**参数**：`GewuCacheGeometry(sets=128, ways=8, lineBytes=64, writeBack/withDirty/readOnly, readPorts=1, writePorts=1, maxOutstandingMiss=1)`；只实现 1 读口/1 写口/1 未完成填充，其它取值在 elaboration 期显式失败。

### 2.8 子引擎

- **`GewuCacheArray`**：RocketChip 形 SRAM 阵列：tag `DescribedSRAM`（每组 8 路 × 43 bit）、8 个按 beat 分的 `DescribedSRAM` 数据 bank（每组 8 路 × 64 bit，单写口每次一个 beat）；valid/dirty 是 `UInt<1024>` 位图（I 侧无 dirty 位图）；替换为每组 28-bit 三角矩阵的 RocketChip `TrueLRU` `lruStates`（无效路优先）；读口 `en`/`set` 由接受拍（或维护扫描索引）驱动，命中/填充更新 `touch`；写口由填充流式 beat 与 store hit 共用，tag 写口承载填充/置脏/维护丢弃。
- **`GewuCacheRefill`**：按行 8 beat 填充（TileLink `Get`）；`Decoupled` 请求口先捕获行基址到请求寄存器；TL A 通道由寄存状态发出、每拍 D 响应既写入行缓冲寄存器又通过 `beat` 流式交给 cache 写对应数据 bank；`done`/`error`/`line` 为寄存输出。
- **`GewuCacheWriteback`**：脏行 8 beat 回写（TileLink `Put`）；`Decoupled` 请求口先捕获行基址与行数据到请求寄存器；失败保留行与脏位并报 `error`（`done`/`error` 寄存输出）。
- **`GewuCacheMaint`**：维护命令先捕获到命令寄存器再查表/扫描/判定；写回请求先锁存行数据/行基址再经 `Decoupled` 请求启动；`done`/`error`/`errorAddr` 寄存输出；`all`/单行/区间三档；I/D 选择在核的 `cfx5` 定序器；同步完成。
- **`GewuTlbAd`**：条目 A/D 原子 OR 回写；Get/Put 各自独立的寄存 Decoupled 请求（写数据在 Put 请求捕获拍由寄存读值与挂起位计算并寄存），响应先入寄存器，`done`/`fault`/`pa` 寄存输出；失败保持条目（TLB-16）。

### 2.9 `GewuLlc`

**职责**：LLC 的预留维护/统计端口，**未实例化**。Kaiwu-Tiny 与全部 Kaiwu-Vast profile 都不带系统 LLC（coherence root 为 pass-through `TLNameNode`，无 LLC 存储/控制设备）；本模块只在 `GewuPeripherals.scala` 定义 `GewuLlcParams` 与 `GewuLlcIO`（预留 sideband 维护 clean/invalidate 范围与命中/缺失计数），不实例化数据面、不进入 cfx 寄存器映射。**没有架构 cfx**：`sdd/spec/DADAO-12` 的变更记录已删除 `cfx_llc`。

**端口**（`GewuLlcIO`，本期只定义、不实现）：

| 端口 | 方向 | 宽度 | 握手/语义 |
| --- | --- | --- | --- |
| `maint` | in | `Flipped(Decoupled(GewuLlcMaintReq))` | 请求寄存器捕获 `op`（0=clean、1=invalidate、2=flush）/`addr[55:0]`/`size[63:0]` |
| `done` | out | 1 | 寄存输出，单拍完成 |
| `stat.hit`/`stat.miss`/`stat.writeback`/`stat.valid` | out | 32/32/32/1 | 寄存统计计数读数与有效位 |
**状态机**：无（由 LLC 自身状态机承担）。
**MCP 预算**：按 LLC 行操作，预算不设固定值；由系统缓存参数决定。
**参数**：`sets`/`ways`/`lineBytes`/`label`；本期只定义、不实现。

### 2.10 `GewuPmem`

**职责**：`cfx_pmem` 的字节搬运引擎（`GewuPmem.scala`），物理地址读写，不参与 cache 一致性；寄存器/状态判定在 `GewuFile`，引擎只做搬运。实例化在 tile 内（`WumingTile`），核只经 `io.pmem` 交出已校验命令并收回 `busy/done/error`；DMA 的 TileLink 主口不再由核持有。

**端口**：

| 端口 | 方向 | 宽度 | 握手/语义 |
| --- | --- | --- | --- |
| `start` | in | `Flipped(Decoupled(GewuPmemRequest))` | 单发；接受拍捕获 `src`/`dst`/`size`/`dir` |
| `busy`/`done`/`error` | out | 1 | 寄存输出；`done`/`error` 单拍 |
| `cmd.src`/`cmd.dst` | in | 64 | 原始寄存器值；CFX 侧取低 42 位、PA 侧取低 56 位 |
| `cmd.size` | in | 30 | `1..2^29` |
| `cmd.dir` | in | 1 | 0 = CFX→PA，1 = PA→CFX |
| `tl` | out | TileLink | 专用物理主口（`pmemMasterNode`）；A 由寄存状态驱动，D 响应先入 `respValidR`/`respDataR`/`respErrR` |

**状态机**：`sIdle`、`sDstReq`、`sDstWait`、`sByte`、`sSrcReq`、`sSrcWait`、`sPutReq`、`sPutWait`。
**MCP 预算**：每 8 B 目标 beat 一次读 + 按需源 beat 读 + 一次写；完成时间与 `size` 成正比；命令经 GewuFile 命令寄存器与 `Decoupled` 接受，D 响应各多 1 拍寄存。
**参数**：`GewuPmemEngineParams(sramBase, sramOffset)`；越界/只读区由 `GewuFile` 在 `START` 时判 `PA_RANGE`/`PA_FAULT`。

### 2.11 `GewuTime`

**职责**：时间基的状态与接口（`GewuTime.scala`）：`cfx_time cg10 rc1 time_value` 与 `cfx_hart cg8 rc4 cycle` 共用的自由运行计数器，实例化在 tile 内，`GewuFile` 只读它的 `timeValue`。核不再提供时间值（`WumingCore` 只保留 trace 用的本地拍计数），也不再直接驱动 `cfx_time`。无中断、无 compare；`time_freq` 为计数频率（Hz）。

**端口**：`timeValue`（out，64；来自计数寄存器 `count`）。
**状态机**：无；自由运行计数器。
**MCP 预算**：0（读数来自计数寄存器）。
**参数**：`GewuTimeParams(cfxId, freq, tickSource)`；最终时间源定为核 cycle：`tickSource = GewuTimeCoreCycle`（每核时钟 1 count）。`GewuTimeDivider(n)`（每 n 拍 1 count 的专用计数器）仅保留为参数化备选，任何配置不启用。两种取值都不改变 `time_freq`/1 count = 1 ns 的软件口径；单 hart 下 `cfx_time_value` 与 `cfx_hart cycle` 同源同基准，多核共享时间基准后续处理（第 10 节）。

### 2.12 `GewuUart` / `GewuBlk` / `GewuLlc`（预留）

`GewuPeripherals.scala` 定义三个外设的端口与参数；数据面不实现。`cfx_uart` 的寄存器面已在 `GewuFile`（`cg8`/`cg16`/`cg32`/`cg33`），`cfx_blk` 的 `cg8`/`cg15`/`cg16` 行号由 `GewuBlkLayout` 固定、寄存器行本身留到下期；`GewuLlc` 无架构 cfx。Tiny 不实例化任何一项，寄存器面仍按 CFXREG 处理。

| 类型 | 端口/参数 | 内容 |
| --- | --- | --- |
| `GewuUartIO` | `exist[1:0]`、`regs[2][64]`、`regsWrite*`、`irqMask/Pending/Ack/Event` | UART32/33 字与 `cg16` bit32/33 中断面；目标形态：写经寄存提交、`regs`/`irqMask` 寄存输出、`irqEvent` 先经同步/寄存级再进 pending |
| `GewuBlkParams` | `exists`、`sectorSize`、`totalSectors`、`flags`、`maxTransfer` | `INFO` 几何参数 |
| `GewuBlkIO` | `exists`、`sectorSize`、`totalSectorsLo/Hi`、`flags`、`maxTransfer`、`lbaLo/Hi`、`count`、`dmaAddr`、`cmdOp/start`、`busy/done/error/errCode`、`irqMask/Pending/Ack/Event` | `cg8`/`cg15`/`cg16` 端口；介质协议不在本模块；目标形态：命令/地址/长度经命令寄存器捕获，状态寄存输出，`irqEvent` 同步/寄存后进 pending |
| `GewuBlkLayout` | `cgInfo=8`、`cgCmd=15`、`cgIrq=16`、`rc*`/opcode/START 位 | `cfx_blk` 寄存器映射常量 |
| `GewuLlcParams`/`GewuLlcIO` | `sets/ways/lineBytes/label`；`maint`（`Flipped(Decoupled(GewuLlcMaintReq))`）/`done`/`stat.*` | LLC sideband 维护/统计（无 cfx，预留未实例化）；请求入寄存器、`done`/统计寄存输出 |

- **状态机**：本期无（预留）；实现时 `GewuUart` 无命令 FSM（纯寄存器 + 中断），`GewuBlk` 按 `sIdle`、`sInfo`、`sRead`、`sWrite`、`sFlush`、`sDone` 六态。
- **MCP 预算**：寄存器读写 1 拍；数据面按设备参数，本期不设。
- 两者都**没有**核内 SRAM 窗口（`cfx_blk` 的 `cg6` 16 块全 `exists=0`）；数据只经 DMA（`sdd/spec/DADAO-12`「cfx_blk - block device」）。

### 2.13 结构重整后的拍数变化（实现回填）

寄存器/握手边界重整不改变 ISA 语义与完成判据，但按边界数量改变固定拍与 MCP 延迟；下表是当前 RTL 的实际拍数后果（相对重整前）：

| 路径 | 重整前 | 重整后（当前 RTL） | 依据 |
| --- | --- | --- | --- |
| `GewuCache` 命中 | 固定 3 拍（`sIdle`/`sLook`/`sResp`） | 固定 **2 拍**（`sIdle` 接收并同拍发 SRAM 读 → `sS1` 比较/选路并寄存响应，`resp.valid` 下一拍可见） | `s1Req`/`s1Valid` 与响应寄存器（RocketChip s0/s1） |
| `GewuTlb` 查表命中 | 组合查表，同拍给 `hit` | `look.valid` 到 `hit.valid` **2 拍**（`lookReqR` 请求寄存 + `hitBitsR` 响应寄存）；`GewuPtw` 命中路径相应多 2 拍 | TLB 查表请求/响应各一拍寄存边界 |
| `GewuPtw` / `GewuWalker` / `GewuTlbAd` | walker 组合输出直喂 A-D/页表端口 | `walkCtx` 在 `start` 拍捕获；`GewuPtw` 请求上下文先寄存；walker 的 L1/L2 地址先入 `addrReg`，PTE 缓存 tag/PLRU 命中结果寄存（命中不读内存，仍计 2 拍查表）；walker `mem.req`/`mem.resp` 与 A-D Get/Put 各一拍寄存；MCP 总拍不设固定值 | 所有跨模块组合锥由寄存请求/响应替代 |
| `GewuFile` 异常/`escape` 入口 | 核事件同拍提交帧/计数器并组合输出 `redirect` | 输入寄存 1 拍 + `redirect` 输出寄存 1 拍；核在 `sRedir` 等 `redirect.valid`，相对同拍提交 **多 2 拍**；帧/计数器/redirect 同由寄存事件驱动 | 异常/`escape` 入口寄存与 `redirect` 寄存输出 |
| `WumingMemUnit` 访存响应 | `resp`/`memData` 可由 cache 组合直连 | 请求在 `sIdle` 寄存；`resp`/`exc` 由响应寄存级输出，`memData` 只在寄存响应拍捕获；D-cache 命中路径随 2 拍 cache 响应同步变化 | MemUnit 请求/响应寄存与 `dataRespBeat` |
| `GewuPmem` 命令发出 | `GewuFile` 寄存器直入引擎 | `START` 写后经 `pmemCmdValidR`/`pmemCmdR` 命令寄存器与 `Decoupled` 接受，DMA 启动多 1 拍；`busy`/`done`/`error` 寄存输出 | 命令/状态寄存边界 |

- **内存窗口取指未重测**：重整后 `GewuTlb` 查表 2 拍、`GewuCache` 命中 2 拍，内存窗口整条取指路径（TLB 查表 + I-cache 命中/缺失行填充 + 核侧请求/响应寄存）**未重测**；`docs/core-wuming-latency-and-fmax.md` §4 的 Vast 内存窗口拍数为重整前实测，不能直接当重整后口径；Tiny 与 Vast hmon SRAM 路径不受这些寄存边界影响（实测见 latency 册 §2/§3）。

### 2.14 最终 50 MHz bit（master 全量 RTL 绑定）

- 最终 bit 由 master 全量 RTL 生成：唯一 `WumingVastFPGAConfig`（去系统 LLC + 64 KiB/侧 RocketChip 形 L1 + Linux k0 BootROM 单一配置，含 DDR/MIG，50 MHz，route `RuntimeOptimized`，一次实现）。产物 `top_genesys2_vast_50mhz.bit`，8,958,444 B，md5 `904063c4181f694e96fd3b442d36befc`，payload `408f5eb70f70`（manifest md5 `408f5eb70f70db144fd3c380b53086e3`），实现耗时 7206 s。
- 时序/资源：50 MHz 核组 `mmcm_clkout0` WNS **+0.528 ns** / TNS 0 / 0 failing（304872 endpoints，Fmax 折算 51.36 MHz，10% 余量 46.69；最差路径 `core/gewu/runMode_reg[1]_rep/C → core/memData_reg[56]/D` 19.255 ns，logic 2.758 / route 16.497，37 级）；全设计 WNS **−0.067 ns** / TNS −0.102 / 4 failing（335304 endpoints，4 条端点全在 200 MHz `clk_pll_i` MIG/AXI 组，最差 `u_axi_dw/...aw.aw_pipe/m_payload_i_reg[45]/C → u_mig/...axi_mc_b_channel_0/bid_fifo_0/cnt_read_reg[0]/CE` slack −0.067）；LUT 127433 / FF 108870 / BRAM 205 / DSP 38。按用户口径板上通过即接受 50 MHz。
- 相对 020 bit（`6b712c8cefaec365e9280b78adf00557`，payload `4ea8c5f16f3d`，LUT 139873 / FF 126734 / BRAM 257 / DSP 38，核组 WNS +0.694 / 全设计 +0.134）的变化：LUT −12440、FF −17864、BRAM −52、DSP 0；核组 WNS +0.528，全设计 WNS −0.067（仅 200 MHz MIG/AXI 组 4 条端点）；bit 小 11260 B。RTL 差异为去系统 LLC、RocketChip 形 64 KiB L1（命中 2 拍）、TL 侧 `TLSourceShrinker` 源修复、SimDRAM 握手修复、单一 Linux BootROM 配置与 `hmon+0x2000` cfx_power/hypv 兼容入口。
- 板上（同一最终 bit，新 attempt）：cfx5 22 槽寄存器面探针 PASS（176 B 签名全等合约 oracle）；registry **14/14 PASS**（`arch-power-001/002`、`arch-hmon-001/002`、`arch-time-001/002`、`arch-hart-001/004`、`arch-ddr-001`、`arch-ptw-vast-001`、`arch-pmem-vast-001`、`arch-smon-001/002`、`arch-umon-vast-001`）；Linux k0 marker PASS（`marker_got == marker_want`，32 B boot info 前缀）；三次板级运行 bit md5 均 `904063c4…`。

## 3. 三核参数面

只定义参数与能力位，不实现。

| 能力 | wuming | wuqing | wuxing |
| --- | --- | --- | --- |
| 发射/顺序 | 顺序、单发射 | 顺序、五级流水、单发射 | 乱序、多发射 |
| 分支预测 | 无 | 初版无（参数可开） | 有 |
| 取指缓冲 | 0 项（无缓冲、每指令直接取指；已定） | F1/F2 + IBuf | 多队列 + 推测 |
| `tlbRequesters` | 1 | 2（I/D 各一） | 多（I/D + 预取） |
| TLB 查表 | 每访问一次、阻塞 | 每拍查表 | 每拍多查 |
| `walkBlocking` | true（核停在 `sXlate`） | false（walk 与执行重叠） | false |
| `maxOutstandingWalks` | 1 | 2 | 多 |
| `pteCacheEntries` | 16（Vast 2×8 PLRU；Tiny 无 PTW） | 16（Vast 2×8 PLRU） | 按机型（同左） |
| cache `maxOutstandingMiss` | 1 | 2 | 多（MSHR） |
| `maxOutstandingLoads` | 1 | 2 | 多 |
| `speculative` | false | false | true |
| 冲刷 | redirect 清空取指 | redirect 清空流水 | redirect + 推测回滚 |
| TLB 写口 | 单写 | 单写/双写参数 | 多写 |

**`pteCacheEntries` 按机型，不按核**：Kaiwu-Tiny 无 PTW/MMU ⇒ 无 PTE 缓存；Kaiwu-Vast 的 `GewuPtw` 需要 PTE 缓存（规模/组织由实现定，参数按 profile 生效）；wuming/wuqing/wuxing 的核类型不改变该事实。 本项目无 Rocket L2TLB；PTE 缓存只缓存叶子 PTE，规模为 Vast 默认 2 组 × 8 路。

**参数名**（目标）：`ooo`、`speculative`、`branchPredictor`、`fetchQueueDepth`、`tlbRequesters`、`walkBlocking`、`maxOutstandingWalks`、`pteCacheEntries`、`pteMshr`、`maxOutstandingLoads`、`maxOutstandingMiss`。wuming 的取值即本册其余各节的默认值（`pteCacheEntries` 按机型，见上）；wuqing/wuxing 只填参数，不改 `Gewu` 语义。

## 4. wuming 取指方案对比

### 4.1 口径

- **取指字** = 一个 8 B beat（含 2 条 4 B 指令）。`F_w` = 取指代价（含 1 拍请求 + `fetchresp latency`，即 `docs/core-wuming-latency-and-fmax.md` 的「取指」列）：Tiny 同步 SRAM 实测 **4 拍**（请求 1 + latency 3）；Vast hmon/mode SRAM 旧测 **7 拍**（当前 `mul.*` 重测 **4 拍**、latency 3）、BootROM **5 拍**（latency 4）、重整前内存窗口 I-cache 命中 **6 拍**（3 拍 TLB 查表 + 1 请求 + 2 latency；重整后整条拍数未重测，见 §1.4/§2.13；miss 的 8 beat 行填充属存储相关，另行划拍）。
- **执行** = 简单指令的执行/写回目标 **1 拍**（去时序切段后；见第 7 节）。
- **单条延迟** = 冷启动首条从开始取指到写回完成；**稳态吞吐** = 顺序流中相邻指令进入 EXEC 的平均拍差。
- **无重叠假设**：无预取/无缓冲时，取指拍与执行拍不重叠，按 `fetch → exec` 串行计数；只有 2 项双缓冲/8-beat 才把下一字的取指与当前字的执行重叠。
- 已定选 0 项直接取指：每条指令各自取指，不含缓冲与预取；分支/redirect 后首条按冷启动计。

### 4.2 四类方案（单条延迟 / 稳态 / 资源 / 分支代价）

| 方案 | Tiny 单条 / 稳态 | Vast 单条 / 稳态 | 资源 | 分支/redirect 后首条 |
| --- | --- | --- | --- | --- |
| **0 项：直接取指（每指令一次，已定）** | `F_w+1` / `F_w+1` = 5 / 5（实测相邻 EXEC 5–6） | `F_w+1` = 6–8（BootROM 6；hmon 旧 8、当前 `mul.*` 5–6） | 无额外寄存器；取指端口每指令一次 | 恒付 `F_w+1`：Tiny 5 / Vast 6–8 |
| 1 项 fetch-word，**无预取** | `(F_w+2)/2` = 3 / 3 | `(F_w+2)/2` = 3–4.5 / 3–4.5 | ≈64 FF + valid/tag 比较 + 1 个 2:1 旁路 | 目标同字：1；否则 `F_w+1` |
| 2 项双缓冲（浅缓冲，非队列） | `max(1, F_w/2)` = 2 | `max(1, F_w/2)` = 2–3.5 | 2×64 FF + 当前/下一字有效位 + 预取状态 | 目标在两字内：1；否则清两字并付 `F_w+1` |
| 8-beat 队列（对照） | 首条付一次需求取指 / **1** | 同 / **1** | 8×(beat+data+desc) + 预取状态 | 同 beat 2；跨 beat 9（历史实测，+7） |

**算式（无重叠）**：

- 0 项：每条都要重取同一个 8 B 字，`F_w+1`：Tiny 5、Vast 6–8 拍/条（实测相邻 EXEC Tiny 5–6 / Vast BootROM 6、hmon 8、当前 `mul.*` 5–6，含取指发射/管理器气泡）。
- 1 项无预取：2 条指令一个取指字，`(F_w+2)/2`：Tiny 3、Vast 3–4.5 拍/条。取指拍本身不执行，所以「一个字供给 2 条」不等于「吞吐 1 条/拍」。
- 2 项双缓冲：当前字执行时取下一字；稳态受 `max(1, F_w/2)` 限制（Tiny 2、Vast 2–3.5）。冷启动首条仍为 `F_w+1`。
- 8-beat 队列：预取在队列空位中提前完成，稳态 **1**；代价是队列/预取记账与分支跨 beat **+7**。

### 4.3 分支/redirect 后首条

- **0 项（已定）**：每条都重取，分支首条恒为 `F_w+1`：Tiny 5 / Vast 6–8（实测相邻 EXEC 5–6 / BootROM 6、hmon 8）。
- **1 项无预取**：目标落在当前 fetch-word（同 8 B）⇒ 首条执行 1 拍；否则付一个 `F_w+1`。
- **2 项双缓冲**：目标落在当前字或已预取的下一字 ⇒ 首条 1 拍；否则清两个字并付 `F_w+1`。
- **8-beat 队列**：同 beat 目标 2 拍、跨 beat 目标 9 拍（历史实测），且队列本身是复杂度来源。

### 4.4 数据与结论

- **已定选 0 项直接取指**：无缓冲、每指令直接取指；取指代价 `F_w` 实测 Tiny **4** / Vast hmon **7**（当前 `mul.*` 4）、BootROM **5**、重整前内存窗口 I-cache 命中 **6**（3 拍 TLB + 1 请求 + 2 latency；重整后未重测）拍，执行/写回 **1** 拍；单条相邻 EXEC 按取指代价 + 执行 1 拍计（详见 §1.4 与 `docs/core-wuming-latency-and-fmax.md`）。
- 1 项无预取、2 项双缓冲、8-beat 队列只作对照，不选；其拍数、资源与分支代价见 4.2/4.3 表。
- **实现回填**：取指状态机只有 `sFreq`（发一次 8 B beat 请求）与 `sFwait`（锁存响应、译码并读操作数），8-beat 队列、预取槽与 `fetchDepth` 已删；写回 mux 在 `sExec` 直接驱动寄存器堆写口。Tiny 的同步 SRAM 需求取指 `fetchresp latency` 实测 3 拍；Vast hmon/mode SRAM 旧测 6 拍（当前 `mul.*` 重测 3 拍、取指 4）、BootROM 4 拍、重整前内存窗口 I-cache 命中 2 拍（重整后未重测）；`add.si` 相邻 EXEC 按取指 + 执行 1 拍计（Tiny 5–6 / Vast BootROM 6、hmon 8）。执行/写回 1 拍已达成；2/3 的旧设计值假定取指 1/2 拍，与实测不符。
- 所有数字为**实测**（相邻 EXEC，含取指）或由实现常量给出的**可配**值；频率不由此表反推（见第 12 节）。

## 5. 寄存器端口面

### 5.1 逐族最大读/写数

| 寄存器组 | 同拍最大读 | 同拍最大写 | 来源族 |
| --- | --- | --- | --- |
| `rd` | 2 | 1 | `cs.n/z/p` 两次单读（条件 → 被选源）；`cs.eq/ne` 同拍读两个条件、再读源；`rrrr` 双目的（`add.uo`/`add.so`/`sub.uo`/`sub.so`/`mul.uo`/`mul.so`/`clmul.o`）两个目的各写一次 |
| `rb` | 2 | 1 | 双目地址/基址 + 目的基址 |
| `rf` | 2 | 1 | `ftfma`/`fofma` 三源分两次读；FP 双目 + 目的 |
| `ra` | 1 | 1 | `ret`/`call` 的操作数读 + RAS 写；MemRAS 的读写走访存 |

`cs.n/z/p` 没有同拍两读需求：先读条件寄存器，再读被选源，两次单读共 2 拍。`cs.eq/ne` 先同拍读两个条件，再读源：源与已读条件重合时不再读，1 拍完成；否则 2 拍。`rrrr` 的两个目的通常有一个是 `rd0`（写丢弃），1 拍完成；只有两个目的都非 `rd0` 时才用第二个写拍。

`ldm`/`stm` 与 `ra2rd`/`rd2ra` 的「多写」是**逐拍多目标**（每拍写 1 个寄存器），不是同拍多写口；`rrrr` 的第二个非 `rd0` 目的同样用第二个写拍，不增加写口。

### 5.2 端口方案评估

- **`rd` 2R1W（已定）**：同拍 2 读覆盖 `cs.eq/ne` 的两个条件；`cs.n/z/p` 用两次单读（条件、源）共 2 拍；`rrrr` 两个目的各写一次，通常一个为 `rd0` ⇒ 1 拍，两个都非 `rd0` ⇒ 2 拍。无额外读口与写口。
- **`rf` 2R1W（已定）**：`ftfma`/`fofma` 三源分两次读，执行多 1 拍；FMA 属多周期单元，这一拍并入其 MCP。
- **`rb` 2R1W**：与现状一致，足够。
- **`ra` 1R1W**：RAS 的 top/prev-top/oldest 已由 `WumingRas` 影子寄存器承担，操作数读口 1 个足够；`ra2rd`/`rd2ra` 逐拍写 1 个。

### 5.3 `rd0`/`rb0`/`rf0`/`ra0` 特例

- **`rd0`** = 常数 0：写丢弃；读返回 0。端口层用读数据旁路，不写数组。
- **`rb0`** = 当前 IP：每拍由核的组合 IP 驱动；写丢弃。**probe 事实**：虚拟第 0 行是真正的寄存器堆时序项（`rb0` 路径 slack 最小 +1.184 ns，且不在 top-100 的其他写口族里），不是写口扇出。
- **`rf0`** = FCSR：读返回 FCSR 字，写转成 FCSR 写掩码；虚拟第 0 行路径 slack +6.236 ns，宜给专用寄存器或寄存 D 输入。
- **`ra0`** = RACNT/MRPTR：由 `WumingRas` 持有，不在 `ra` 数组第 0 行。
- **probe 结论**（写口 CE 扇出，50 MHz routed checkpoint）：`rd`/`rb`/`ra` 各 63 个 CE 网、单网最大 65；`rf` 504 个网、单网最大 9；写口最小余量 +7.3 ns；regfile 端点不在 top-100；索引网 `wbRdIdx` 65 / `wbRbIdx` 64 / `wbRfIdx` 190 / `ras/wbRaEn` 65。⇒ 写口不热；**真正热点是虚拟第 0 行**。

## 6. 访存与 `MemUnit`

### 6.1 接口

`MemUnit` 是核与存储之间的唯一 MCP 接口；Tiny 接 SRAM 从口，Vast 接 `GewuCache` 的 `core` 端口，两侧同构。实现为 `wuming.common.WumingMemUnit`：它拥有数据 TileLink 端口与 D-cache（8 路 × 128 组 × 64 B，写回/写分配），核只驱动 `req` 并等待 `resp`；页表端口与维护命令由核的 `GewuPtw` 与 `cfx5` 序列器透传。

| 端口 | 方向 | 宽度 | 语义 |
| --- | --- | --- | --- |
| `req.valid`/`req.ready`（gnt） | out/in | 1 | 请求被接收 |
| `req.addr` | out | 64 | VA（映射窗口）或 PA（核内/物理访问） |
| `req.write` | out | 1 | 0=读，1=写 |
| `req.wdata`/`req.wmask` | out | 64/8 | 地址序 beat 与字节掩码 |
| `resp.valid` | in | 1 | 完成（寄存输出 `respValidR`） |
| `resp.data` | in | 64 | 地址序 beat（寄存输出 `respDataR`） |
| `resp.error` | in | 1 | 总线拒绝/损坏（寄存输出 `respErrorR`） |
| `exc.valid`/`exc.cause`/`exc.info` | out | 1/64/64 | 核内窗口/地址未 backing（`CFXMEM`，寄存输出 `excValidR`/`excCauseR`/`excInfoR`）；`MALIGN` 在发 `req` 前由核判定，`PTWFAULT` 由 PTW 返回 |

### 6.2 语义

- **stall 到 `resp`（已定）**：核发出 `req` 后 stall，直到 `resp` 到达才推进该访存；`ld/st` 的等待是显式 MCP，不混入「简单指令」拍数。这对应 wuming 的单访问、无流水形态；wuqing 用 `maxOutstandingLoads` 参数化。`MemUnit` 的 `req.ready` 是 `gnt`，`resp.valid` 是完成；核在 `sMreq` 等 `gnt`、在 `sMwait` 等 `resp`。
- **异常/越界**：发请求前做地址类判定（核内窗口、`ptw_enable`、PTE 权限），结果同时送 `req.addrOk`；不合法直接 `exc` 或由 `MemUnit` 回 `resp.error`，不产生总线请求。总线 `error` 在 `resp` 拍转成访存异常（`CFXMEM` 或对应 cause）。
- **完成判据**：`resp.valid`；`gnt` 只表示接收，不表示完成。`WumingMemUnit` 的 `req` 在 `sIdle` 全额寄存，`resp`/`exc` 由输出寄存器给出；核的 `memData` 只从寄存响应字段 `dataRespBeat` 捕获，不从 cache/PTW 组合直连。
- **Tiny/Vast 同构**：`MemUnit` 内部按地址窗口选择 SRAM 或 `GewuCache`；核不感知 cache 的 `pre/pa` 时序补丁。**行为差异**：Tiny 无 PTW/D-cache，取指与所有 beat 直连 SRAM；Vast 的 memory window 先过 `GewuPtw` 再进 `GewuCache`，core-internal 窗口仍直连总线，因此同一指令在 Vast 上可能多出翻译与查表拍。

### 6.3 MCP 拍数预算

| 路径 | 预算 | 说明 |
| --- | --- | --- |
| Tiny SRAM beat | 请求 1 + 响应 2 拍 + MemUnit 响应寄存 1 拍 | 同步 SRAM 的 TileLink 往返；宽度无关 |
| Vast D-cache 命中 | `GewuCache` 固定 2 拍（接受/阵列读 + `sS1` 比较与响应寄存）+ MemUnit 响应寄存 1 拍；不含 miss | 参数固定 |
| Vast D-cache miss | 命中预算 + 行填充（8 beat + PA 延迟） | 由 `GewuCache` 完成 |
| `ldm`/`stm` | 1×N + 5×beats | 固定偏置 0（写回/译码两刀已回退）；每 beat 5 拍 |

`ld/st`/`ldm`/`stm` 不计入第 7 节的简单指令表；它们的拍数由 `MemUnit` + 存储侧决定。

## 7. 简单指令定义与拍数表

**定义**：简单指令 = 取指 + 执行/写回，**不含**访存、除/余、FP、系统/cfx、RAS MemRAS。执行目标 1 拍（本册重整后的形态）；取指按第 4 节的 0 项直接取指。

| 指令族 | 取指延迟（Tiny / Vast BootROM；hmon 见 §1.4） | 执行 | 单条实测 Tiny / Vast（0 项；Vast 默认 BootROM，`mul.*` 用当前 hmon 重测） | 备注 |
| --- | --- | --- | --- | --- |
| 算术/逻辑/比较（`orrr`/`orri`/`add.si`/`set.*`/`ext.*`） | 3 / 4 | 1 | 5–6 / 6 | 执行/写回同拍 |
| 移位/轮转/位操作（`shl`/`shr`/`rol`/`rev`/`ctlz`/`ctpop`/`cttz`） | 3 / 4 | 2 | 6–7 / 7 | `sSlow` 执行 2 拍 |
| `cs.n/z/p` | 3 / 4 | 2 | 6–7 / 7 | 先读条件、再读被选源（两次单读） |
| `cs.eq/ne` | 3 / 4 | 1 或 2 | 5–7 / 6–7 | 同拍读两个条件再读源；源与条件重合时 1 拍 |
| `rrrr` 双目的（`add.uo`/`add.so`/`sub.uo`/`sub.so`/`mul.uo`/`mul.so`/`clmul.o`） | 3 / 4 | 1 或 2 | 5–7 / 6–7 | 两个目的都非 `rd0` 时写多一拍（通常一个为 `rd0`） |
| 条件分支 `br.*` | 3 / 4 | 1 | 5–6 / 6 | 跳转目标按 0 项直接取指（第 4.3 节） |
| `jump` | 3 / 4 | 1 | 5–6 / 6 | 目标按 0 项直接取指（第 4.3 节） |
| `fence` | 3 / 4 | 1 | 5–6 / 6 | 无写回 |
| `swym N` | 3 / 4 | 1+N | 5+N / 6+N | 执行期不取中断 |
| `call`/`ret`（RegRAS） | 3 / 4 | 1 | 5–6 / 6 | MemRAS 归访存，不在此表 |
| `rd2rd`/`rb2rb`/`rf2rf` 等块复制 | 3 / 4 | 1+N | 5+N / 6+N | 逐拍写 1 个 |
| 整数乘 `mul.*`（窄档） | 3 / 4 | 1（`mul.uo`/`mul.so` 双目的 2） | 5–6 / 5–6 | 组合 `WumingMul` 与 ALU 同在 `EXEC` 写回；双目的低半走 `sDual` |
| 除/余 `div.*`/`rem.*` | 不在此表 | 多周期 MCP | — | `WumingDiv` 迭代移位减（`W+1`，走 `start`/`done`） |
| FP 加减乘/FMA/转换/慢路径 | 不在此表 | 多周期 MCP | — | `ftfma`/`fofma` 三源在 2R1W 下读第三源多一拍 |
| `ld`/`st`/`ldm`/`stm` | 不在此表 | `MemUnit` MCP | — | 见第 6 节 |
| `trap`/`escape`/`cfx2rd`/`cfx2rc` | 不在此表 | 系统/cfx | — | 走 `GewuFile` 事件 |

> 单条 = 0 项直接取指下的相邻 EXEC 实测（含下一条的取指与执行）。取指延迟实测 Tiny 3（取指 4）/ Vast hmon 旧 6（取指 7；当前 `mul.*` 重测 3/4）、BootROM 4（取指 5）、重整前内存窗口 I-cache 命中 2（取指 6，含 3 拍 TLB；重整后未重测）；`add.si` 实测 Tiny 5–6 / Vast BootROM 6、hmon 8，`cs.*`/`rrrr` 相对简单指令 +1 拍，`shl` 等 +1（`sSlow`）。`ftfma`/`fofma` 在 2R1W 下多 1 拍。执行/写回 1 拍已达成；2/3 是取指 1/2 拍假设下的旧设计值，与实测不符。

## 8. flush/冲刷术语

- **维护命令**（`cfx_ptw_tlb_control` / `cfx_cache_ctrl`）：`clean`、`invalid`（TLB）/`invalidate`（cache）、`flush`。TLB 与 cache 的编码名不同，引用时按各自合约：`contract-tlb` TLB-19 的 `invalid`，`contract-cache` CACHE-09 的 `invalidate`。
- **范围**：`all`、`VA`（TLB）/`PA 单行`（cache）、`range`（TLB）/`PA 区间`（cache）。TLB 见 TLB-23；cache 见 CACHE-15/CACHE-16/CACHE-17。
- **ASID 维度**：`ASID_ANY = 1` 含 `G=1` 条目；`ASID_ANY = 0` 只处理 `G=0` 且 ASID 匹配的条目（TLB-25/TLB-26）。cache 以 PA 为键、**没有 ASID 维度**（CACHE-02）。
- **流水**：一律用「**冲刷 / redirect**」，不用 `flush` 指流水。`Gewu` 只发 `redirect.valid/target`；核负责清空取指/流水（`ADR-0053` D4）。
- **同步完成**：维护命令是写即执行，无 busy/done；TLB 的 `clean`/`flush` 回写失败在写指令上置 `PTWFAULT` + `PTWACCERR`，条目级首错即停（TLB-37）；cache 的唯一失败是非法编码的 `CFXREG`（CACHE-24/CACHE-25）。缓存/PTW 内部维护为 MCP，对外仍同步完成。

## 9. DMA 与一致性

- **主口**：`GewuPmem`（tile 内 `GewuPmem.scala`）与预留的 `GewuBlk` 各带**物理主口**，直接读写 PA；不经 D-cache，不 snoop、不自动写回/失效任何 cache 行，也不因 cache 残留副本改变传输或报异常。
- **软件职责（顺序固定）**：`PA→CFX`（DMA 读 PA）**`START` 前**对源 PA 区间 `clean`；`CFX→PA`（DMA 写 PA）在 `DONE` 且 `BUSY=0` **之后**对目标 PA 区间 `invalidate`；粒度按 PA 区间覆盖所有相交 cache 行。`BUSY=1` 期间 SRAM/目标区间内容无保证；`fence` 不等待 DMA，不能替代 `clean`/`invalidate`。
- **只读区**：DMA 读 BootROM 合法；写只读区（BootROM 或 zone 外 PA）在 `START` 时判 `ERR_CODE` 的 `PA_FAULT`，置 `ERROR`、传输不启动（`BUSY` 保持 0）。
- **`cfx_blk`**：与 `cfx_pmem` 同一套规则；`WRITE`（DMA 读 PA）前 `clean`，`READ`（DMA 写 PA）完成后 `invalidate`；`FLUSH` 只落介质，不替代 cache clean。
- **板上测试序列（`tdd/ee-vast/ddr_vast.S` / `arch-ddr-001`）**：
  1. CPU 写源/目标缓冲区；
  2. 对参与 PA 区间发 D 侧 `clean`；
  3. 写 `cg15`（`dma_src`/`dma_dst`/`dma_size`/`dma_ctrl.START`），`START` 时校验方向/长度/PA 可访问性；
  4. 轮询 `dma_status.BUSY`/`DONE`，或等 `cfx_pmem cg16 rc17` pending；`ERROR` 时读 `ERR_CODE` 并以 `cg16 rc18` ack；
  5. 对目标 PA 区间发 D 侧 `invalidate`；
  6. CPU 读回并逐字节比较（含首尾非对齐字节）；另跑 `CFX→PA` / `PA→CFX` 双向与 `PA ≥ 1 GiB` 越界拒绝各一次。
- 依据：`sdd/spec/DADAO-12`「cfx_pmem - physical memory management」的 DMA 一致性条款与「cfx_blk - block device」；`contract-see`「cfx_pmem DMA 与 D-cache 的一致性」/「cfx_pmem DMA 控制/状态与中断面」。

## 10. 中断与时间基

- **中断收敛**：TIMER（源 cfxha 15）、PMEM_DMA（32）、BLK（33）、UART（61）各自有 `cg16 rc16` mask / `rc17` pending / `rc18` ack；monitor 的 `cg15 rc2` 是运行模式掩码；所有源合并为**一次** `cfx_hart` 异步进入。核只看到一根线：`intr.valid`/`intr.vector`/`intr.ack`，不接每个外设的独立中断。
- **判定**：逐源 `(pending & ~源mask) != 0` 且当前运行模式 ≤ `cfx_hart cg15 rc14` 且当前 monitor `cg15 rc2[源cfxha] == 0`（timer 另需 `ENABLE=1`）；同一指令边界多源合并为一帧（`contract-see`「统一异步中断（测试机约定，hart-first）」）。
- **时间基（最终：核 cycle = `GewuTimeCoreCycle`）**：`cfx_time cg10 rc1 time_value` 与 `cfx_hart cg8 rc4 cycle` 共用 `GewuTime` 的计数器（tile 内实例化，`GewuFile` 只读 `timeValue`）；核不再直接驱动 `cfx_time`，也不持有架构时间状态（本地 `traceCycle` 只服务 trace/延迟测量）。
  - **核 cycle（`GewuTimeCoreCycle`）**：最终时间源，每核时钟 1 count；单 hart 下 `cfx_time_value` 与 `cfx_hart cycle` 同源同基准，多核共享时间基准后续处理。
  - **专用计数器（`GewuTimeDivider(n)`）**：参数化备选，仅保留接口，任何配置不启用（每 n 拍 1 count）。若启用会把时间状态与核时钟解耦，需要平台确定分频/`time_freq` 的对应关系，否则 1 count = 1 ns 的口径会漂移。
- **口径与依据**：最终时间源已定为核 cycle；`GewuTime` 内部保留 tick 源参数化（`GewuTimeTickSource`），`ADR-0069` D3 的「tick 源参数化」接口不变。测试机 1 count = 1 ns，`time_freq` 以 Hz 表示。

## 11. 搬运清单与 RTL 对账

### 11.1 当前 → 目标

| 现状（文件/类） | 目标（文件/类） | 说明 |
| --- | --- | --- |
| `WumingPtw`（`WumingPtw.scala`） | `GewuPtw` 顶层 + `GewuTlb` + `GewuWalker` + `GewuTlbCmd` | 查表/走查/维护分开；顶层只仲裁 |
| `WumingTlb` + `WumingTlbRules`（`WumingTlb.scala`） | `GewuTlb` + `GewuTlbRules` | I/D 两实例参数化；规则单副本 |
| `WumingCache`（`WumingCache.scala`，只剩转发注释） | `GewuCache` + `GewuCacheArray`/`GewuCacheRefill`/`GewuCacheWriteback`/`GewuCacheMaint` | 阵列/填充/回写/维护分开（已完成） |
| `WumingPmemDma`（已删除） | `GewuPmem`（`GewuPmem.scala`） | 字节搬运引擎与物理主口一起迁入 `dadao-gewu`，tile 实例化 |
| `WumingCore.cycles` 时基（已删除） | `GewuTime`（`GewuTime.scala`，tick 源 = 核 cycle） | 计数器归 tile；核只给 trace 拍号；来源见第 10 节 |
| `WumingCore.CacheMaint` | `GewuCacheMaint` | 维护序列从核内移出 |
| `WumingCore.pmemDma` 接线（已删除） | `GewuPmem` | 核只留 `io.pmem` 命令/状态线 |
| `WumingCache.sHitWr` 与 `hitWr*` | 删除（已完成） | 命中在 `sS1` 用寄存器响应、store hit 同拍写一个 beat，不再有 store-only 寄存级 |
| `WumingCache.pre`/`pa`/`preAbort`/`preCancel`/`sPreWaitPa` | 删除（已完成） | 提前查表补丁不进入 Gewu 接口 |
| `WumingPtw.sEv*`（淘汰写回） | `GewuTlb` 的 A/D 回写引擎 | 走查不做淘汰写回 |
| `WumingRegFile` / `WumingRas` / `WumingFcsr` | 留在核 | 端口面按第 5 节调整 |
| `GewuFile` | 保留，扩充外设端口 | 寄存器面不变；加 `GewuUart`/`GewuBlk`/`GewuLlc` 端口壳 |

### 11.2 删除项

- 8-beat 取指队列（`fetchDepth = 8` 及其 `qBeat`/`qData`/`qDesc`/预取状态）。
- `WumingCache` 的 `sHitWr` 状态与 `hitWrWay`/`hitWrBeat`/`hitWrData` 寄存器（已删）。
- `WumingCache` 的 `pre`/`pa` 输入、`preAbort`/`preCancel` 输出与 `sPreWaitPa` 状态（已删）。
- `WumingCore` 内联的 `pmemDma` 引擎；`cycles` 时基接线（已移除，时间源 = 核 cycle）。

### 11.3 RTL 现状对账（机器可读）

下列清单逐项与组件补丁树的 RTL 现场对账；证据脚本按同一张表提取状态符号，与 RTL 的 `Enum`/`states(n)` 逐项比较，任一侧多/少即 FAIL。

<!-- RTL-RECON-BEGIN -->
| 模块 | 源文件 | 类 | 状态机符号 |
| --- | --- | --- | --- |
| GewuPtw | GewuPtw.scala | GewuPtw | `sIdle` `sLookReq` `sLookWait` `sWalk` `sFill` |
| GewuTlbCmd | GewuTlbCmd.scala | GewuTlbCmd | `sIdle` `sScan` `sWbWait` `sDone` |
| GewuTlbAd | GewuPtw.scala | GewuTlbAd | `sIdle` `sGet` `sGetWait` `sPut` `sPutWait` |
| GewuWalker | GewuWalker.scala | GewuWalker | `sIdle` `sL1Addr` `sL1Look` `sL1Decide` `sL1Wait` `sLeafL1` `sL2Look` `sL2Decide` `sL2Wait` `sLeafL2` |
| GewuCache | GewuCache.scala | GewuCache | `sIdle` `sS1` `sEvictStart` `sEvictWait` `sFillStart` `sFillWait` `sMaint` |
| GewuCacheRefill | GewuCacheRefill.scala | GewuCacheRefill | `sIdle` `sReq` `sWait` |
| GewuCacheWriteback | GewuCacheWriteback.scala | GewuCacheWriteback | `sIdle` `sReq` `sWait` |
| GewuCacheMaint | GewuCacheMaint.scala | GewuCacheMaint | `sIdle` `sLineLook` `sLineDecide` `sLineWbStart` `sWbWait` `sScanRead` `sScanDecide` `sScanWbStart` `sScanWbWait` |
| GewuPmem | GewuPmem.scala | GewuPmem | `sIdle` `sDstReq` `sDstWait` `sByte` `sSrcReq` `sSrcWait` `sPutReq` `sPutWait` |
| GewuTime | GewuTime.scala | GewuTime | 无（自由运行计数器） |
| WumingCore | WumingCore.scala | WumingCore | `sIdle` `sFreq` `sFwait` `sExec` `sTrap` `sSemi` `sExc` `sMreq` `sMwait` `sSlow` `sCopy` `sCls` `sFpSlow` `sXlate` `sFault` `sHalt` `sSwym` `sDiv` `sFma` `sFpAdd` `sFpMul` `sFpCvt` `sCs` `sFmaSrc` `sDual` `sRedir` |
<!-- RTL-RECON-END -->

### 11.4 现状事实

| 事实 | RTL 证据符号 | 源文件 |
| --- | --- | --- |
| 直接取指（0 项，无队列/预取） | `sFreq` / `sFwait` / `demandBeat` | WumingCore.scala |
| 时基在 `GewuTime` | `class GewuTime` / `io.timeValue` | GewuTime.scala |
| DMA 在 tile（不在核） | `new GewuPmem` / `io.pmem` | WumingTile.scala |
| TLB 维护在 `GewuTlbCmd` | `sScan` / `sWbWait` | GewuTlbCmd.scala |
| cache 维护在 `GewuCacheMaint` | `sLineDecide` / `sScanDecide` / `sWbWait` | GewuCacheMaint.scala |
| TLB A/D 回写在 `GewuTlbAd` | `sGet` / `sPut` | GewuPtw.scala |
| 走查上下文寄存与 PTE 命中寄存级 | `walkCtx` / `addrReg` / `pteHitReg` / `pteDataReg` / `memReqValid` / `memRespValid` | GewuWalker.scala |
| TLB 查表请求/响应寄存边界 | `lookValidR` / `lookReqR` / `hitValidR` / `hitBitsR` | GewuTlb.scala |
| 页表请求/响应在 MemUnit 寄存 | `ptwReqValidR` / `ptwReqBitsR` / `ptwRespValidR` / `ptwRespBitsR` | WumingMemUnit.scala |
| PTE 缓存命中不读内存 | 寄存 `pteHitReg` 分支不调用 `enqueueGet`；`GewuWalker: pte-hit` | GewuWalker.scala |
| cache 维护从核内移出 | `maint.cmd` / `maint.done` | GewuCache.scala |
| cache 请求寄存、流式填充与响应寄存 | `s1Valid` / `s1Req` / `respValidR` / `respDataR` / `respPtwR`；`refill.io.beat` 逐拍写数据 bank | GewuCache.scala / GewuCacheRefill.scala |
| cache 阵列组织 | `DescribedSRAM` tag/8 data bank、`validBits`/`dirtyBits` `UInt<1024>`、`lruStates` TrueLRU `UInt<28>[128]` | GewuCache.scala |
| cache 引擎请求/响应寄存 | `refill`/`writeback` 的 `reqValid`/`reqBits`/`reqBase` 与 `done`/`line`；`maint` 的 `cmd`/`cmdPending`/`wbLine` | GewuCache.scala / GewuCacheRefill.scala / GewuCacheWriteback.scala / GewuCacheMaint.scala |
| cache 受害者行先锁存再写回 | `victimLine` / `wbBase` / `sEvictStart` | GewuCache.scala |
| 异常/`escape` 输入寄存后提交 | `excpValidR` / `excpCauseR` / `excpTargetSelR` / `escapeValidR` / `escapeHaR` / `escapeCommit` | GewuFile.scala |
| 异常/`escape` 提交驱动计数与帧 | `excpValidR` 驱动 `trapNum`/`syncNum` CE 与帧写；`escapeCommit` 驱动 `escapeNum` CE | GewuFile.scala |
| `redirect` 寄存输出 | `redirectValidR` / `redirectTargetR` / `redirectCauseR` / `redirectCauseIpR` / `redirectInfoR` / `redirectIsEscapeR` | GewuFile.scala |
| 异步进入在 ack 寄存拍提交 | `intrCommitR` / `intrFrameR` / `intrPrevModeR` / `intrSwitchR` | GewuFile.scala |
| MemUnit 请求寄存与响应寄存 | `reqAddr` / `reqVAddr` / ... 与 `respValidR` / `respDataR` / `respErrorR` / `excValidR` / `excCauseR` / `excInfoR` | WumingMemUnit.scala |
| 核侧 `memData` 来自寄存响应 | `dataRespBeat` ← `memUnit.io.resp.bits.data`；核 `sRedir` 消费 `gewu.io.redirect` | WumingCore.scala |
| pmem 命令寄存与引擎 `Decoupled` | `pmemCmdValidR` / `pmemCmdR`；`GewuPmem.start`（Flipped Decoupled）+ `respValidR` | GewuFile.scala / GewuPmem.scala |
| 预留 LLC 维护边界（不实例化；Kaiwu 无系统 LLC） | `GewuLlcIO.maint`（Flipped Decoupled）+ 寄存 `done` | GewuPeripherals.scala |

对照结论：TLB 与 cache 的阵列、填充/回写、维护命令已搬到 Gewu（`GewuTlb`/`GewuWalker`/`GewuTlbCmd`/`GewuTlbAd`/`GewuCache*`），核只留 `req`/`resp` 与 `cfx5` 定序器；DMA 引擎已迁为 tile 侧 `GewuPmem`，时间基已迁为 tile 侧 `GewuTime`，核只保留命令/状态线与 trace 拍号（时间源 = 核 cycle，第 10 节）。

## 12. 评测与定频方法

1. **指令级 trace**：在 RTL 打开每指令 `exec ip=… inst=… cycle=…` 观测点；取相邻两条 `exec` 的 `cycle=` 差，归给前一条；另记录「取指开始 → 写回完成」的整条拍数。Tiny/Vast 分开；每类至少 5 个操作数样本，取与取指无关的最小值（stall 只会让差值变大）。
2. **取指/执行分列**：trace 同时记录取指与执行分拍（0 项无 fetch-word）与 `MemUnit` 的 `req`→`resp` 拍数，避免把访存等待算进执行。
3. **综合 Fmax**：标准流实现后取 WNS；`Fmax_raw = 1/(period − WNS)`；同时报留 10–20% 余量的建议值与关键路径族。资源记录 LUT/FF/BRAM/DSP。
4. **频率决策**：20/40/50 MHz 只作候选；先测简单指令延迟与 Fmax，再由用户据报告定频。**不以预设频率反推拍数**。
5. **对照**：与重整前逐族对比，说明增减来自取指方案、端口面还是去时序切段；旧表不得静默沿用。

## 13. 讲义大纲（章节级）

1. 为什么要把机器状态搬进 Gewu（cfx 语义、复用、边界）
2. 状态归属：程序可见状态 vs 机器控制状态 vs 存储内容
3. Gewu 模块总览与接口约定（MCP、同步完成、redirect）
4. `GewuFile`：寄存器面、异常帧、判权、异步中断
5. `GewuTlb`/`GewuWalker`/`GewuTlbCmd`：匹配、走查、A/D、维护命令
6. `GewuCache`/`GewuLlc`：VIPT 结构、填充/回写、维护
7. `GewuPmem`/`GewuBlk`/`GewuUart`：物理主口、DMA 一致性、外设寄存器面
8. `GewuTime`：时间源定为核 cycle（`GewuTimeCoreCycle`；`GewuTimeDivider` 仅备选未启用）与 `cycle`/`time_value` 口径
9. 三核参数面：wuming/wuqing/wuxing 的能力位
10. wuming 重整：取指、寄存器端口、访存 MCP、简单指令拍数
11. 维护命令与流水冲刷：术语、范围、失败语义
12. 评测与定频：trace、Fmax、频率决策
13. 搬运清单与回归策略

## 14. 待裁定

共 7 项（与任务书「待裁定」7 项、附录 A 的 7 项确认项分别计数）；`rf` 并入端口面，`PTE` 标为增补。其中已定 7 项、待定 0 项。

1. **8-beat 删除后的取指（已定）**：选 0 项直接取指，无缓冲、每指令直接取指；实测相邻 EXEC Tiny 5–6 / Vast BootROM 6、hmon 8 拍/条（执行/写回 1 拍，取指代价 Tiny 4 / Vast hmon 旧 7 当前 `mul.*` 4 / BootROM 5 / 重整前内存窗口 6）。1 项无预取、2 项双缓冲、8-beat 队列只作对照。
2. **寄存器端口面（已定）**：`rd`/`rf` 均 2R1W；`cs.n/z/p` 两次单读共 2 拍，`cs.eq/ne` 源与条件重合时 1 拍、否则 2 拍，`rrrr` 两个目的都非 `rd0` 时多一拍，`ftfma`/`fofma` 三源读多一拍；见第 5 节。
3. **访存完成语义（已定）**：核 stall 到 `resp`；wuqing 用 `maxOutstandingLoads` 参数化。
4. **时间基来源（已定：核 cycle）**：`GewuTime` 的 `tickSource = GewuTimeCoreCycle`（每核时钟 1 count）；`GewuTimeDivider(n)`（专用计数器）仅保留为参数化备选，任何配置不启用；单 hart 下 `cfx_time_value` 与 `cfx_hart cycle` 同源同基准，多核共享时间基准后续处理。
5. **本期范围（已定）**：`GewuUart`/`GewuBlk`/`GewuLlc` 只定义端口与参数，不实现数据面。
6. **ADR 修订方式（已定）**：就地修订 `ADR-0069` D3 并保留修订记录。
7. **增补：`PTE` 缓存（已定）**：按机型——Kaiwu-Tiny 无 PTW/MMU ⇒ 无 PTE 缓存；Kaiwu-Vast 的 `GewuPtw` 有独立 PTE 缓存（**2 组 × 8 路、PLRU、只叶子 PTE**，**不是 Rocket L2TLB**，无 non-leaf `pte_cache`/多级结构）。wuming/wuqing/wuxing 的核类型不改变该事实。

## 附录 A：`ADR-0069` D3 措辞修订（已就地修订）

> 以下为修订文本与确认项；D3 已就地修订，D4/D5/D7 不变、不新增 ADR。

**D3（修订）Gewu 功能边界**：

> **Gewu = cfx 寄存器堆 + 机器状态 + 判权/帧/`escape`/`power`/`hmon` + `redirect` 请求**，**非流水级**。机器状态包括：TLB 条目与维护（`GewuTlb`/`GewuWalker`/`GewuTlbCmd`）、I/D cache 阵列与维护（`GewuCache`）、系统 LLC 的维护/统计端口（`GewuLlc`，预留未实例化，无架构 cfx）、`cfx_pmem`/`cfx_blk` 的 DMA 引擎与物理主口（`GewuPmem`/`GewuBlk`）、时间基状态与接口（`GewuTime`，tick 源参数化）、外设寄存器面与中断面（`GewuUart`、`GewuBlk`）。
>
> **核 = PC/取指/译码/执行/访存/写回/退休 + 四组寄存器 + RAS + FCSR + 冒险/冲刷**；译码留在核内；Gewu 不驱 PC/flush（D4 不变）；核只向 Gewu 发查表/访问/维护事件，接收命中/完成/异常/重定向请求。
>
> `cfx2rd`/`cfx2rc` 首期仍按组合读 + 由核写回（D3 原口径）；后续的 request/done 握手后置。

**待确认项**（以下 7 项为 D3 草案确认项，与第 14 节的 7 项规格裁定项分别计数，不重复）：

1. TLB/cache 阵列与维护从核完全移入 Gewu，是否接受核侧只剩「查表/访问请求 + 完成响应」两组端口？
2. `GewuCache` 的命中拍数允许回到 2–3 拍（不再追提前查表的 −2 拍）？
3. 维护命令仍保持「写指令同步完成」，Gewu 内部多拍但不向软件暴露 busy/done？
4. `GewuPmem`/`GewuBlk` 的物理主口不参与 cache 一致性，软件 `clean`/`invalidate` 责任写入规格？
5. 时间基（已定）：tick 源 = 核 cycle（`GewuTimeCoreCycle`；`GewuTimeDivider` 仅备选未启用）；Gewu 只拥有时间状态与接口。
6. `GewuUart`/`GewuBlk`/`GewuLlc` 本期只定义端口/参数，不实现数据面？
7. 修订就地写入 `ADR-0069` D3（保留修订记录），还是新立 ADR？
