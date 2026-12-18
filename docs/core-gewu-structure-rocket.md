# Gewu 结构重整规格（Rocket 对齐）

> **定位**：本册是 Gewu 内部结构重整的设计底稿（讲义稿），回答「模块边界怎么寄存、哪些操作走固定拍流水、哪些走 MCP、Rocket 的对应结构是什么」。功能分块、接口语义、ISA 与契约值不变；语义仍以 `sdd/spec/` 与 `sdd/contracts/` 为准，冲突时阻断实现并走变更流程。
>
> **状态**：规格稿。文档中的寄存器/队列名是目标形状；现有 RTL 的类名/状态名只用于对账，不表示已实现。拍数凡标「预算」者为设计上限，实测由实现任务回填。
>
> **门控**：模块覆盖表、断点表、拆分任务表与同步章节表由 `docs/check_gewu_rocket_structure.py` 与 RTL 补丁树、`docs/core-gewu-machine-state.md` 现场对账；证据脚本可注入「删模块行 / 删断点行」反例。
>
> **设计口径**：用户裁定借鉴 RocketChip 的结构设计重整 Gewu 内部；Gewu 的功能分块不变，重点是模块边界的寄存、队列、流水与 MCP 形态。涉及结构变化的默认以 Rocket 形态为准，需用户确认处统一列在第 8 节。
>
> **平台范围与存储前提**：本册结构重整与实测最差路径针对 **Kaiwu-Vast**（BootROM 64 KiB + PA RAM 1 GiB + smon/hmon 各 64 KiB + 7×8 KiB cfx SRAM；每侧 64 KiB L1 I/D `GewuCache`；共享 `GewuPtw`/TLB/叶子 PTE 缓存 2×8 PLRU；PA RAM 经 PTW）。Kaiwu-Tiny 无 cache / MMU / PTW / TLB（BootROM 8 KiB + 主 SRAM 256 KiB + hmon SRAM 8 KiB，取指/访存直连 SRAM），不经过本册的 PTW/TLB/cache 路径，本册结构结论不改变 Tiny 语义与 Tiny 拍数口径。两平台存储与拍数集中对照见 `docs/core-gewu-machine-state.md` §1.4、`docs/core-wuming-latency-and-fmax.md` 与 `docs/core-wuqing-microarch.md` 附录 F。

## 1. 问题与实测断点

Vast 50 MHz 约束（20 ns）下，Gewu 现有 RTL 的最差路径落在跨模块组合锥上，不是 MCP 等待：PTW walker / A-D / 维护虽有 FSM，但模块边界没有寄存，walker 组合输出直喂 A-D 与 cache 地址，cache 的 tag/refill 组合结果又直回核的 `memData` 多路选择。两条实测最差路径是：

1. **路径 P1**：`core/gewu/ptbr_reg[7]` → `ptw/walker`（leafPte/l1Hit/sentPa）→ `ptw/ad/reqWdata` → `memUnit/dcache/writeback/maint`（reqAddr/tagStore）→ `dcache/refill` → `core/ras/memData` → `core/memData_reg[50]`；data path **21.613 ns**（logic **3.807 ns**、route **17.806 ns**，route 占 **82.4%**），20 ns 约束下 slack **−1.917 ns**。
2. **路径 P2**：`core/ip_reg[45]` → `core/gewu/trapNum_7_reg[*]/CE`；slack **−1.904 ns**。

两条路径的共同形态是「架构状态/核内事件 → Gewu 的寄存器输入 → 同拍完成阵列比较、引擎启动、计数更新或响应输出」。重整的原则是：**每个跨模块边界都有寄存点或显式握手，跨模块组合除纯读译码外不再存在**；Rocket 的 `s1_req`/`s2_req`、`mem_resp_valid`/`mem_resp_data`、`Decoupled`/`Valid` 引擎端口与 `CSRFile` 的寄存提交就是对应参照。

## 2. 两条实测最差路径的断点表

下表按实测端点逐跨界点给出「现状为什么是组合」「加哪一拍/哪个寄存器」「为什么这么切」。寄存器/队列名为目标名称，实现任务可按本工程命名习惯落地，但不得取消边界。

<!-- GEWU-BREAKPOINTS-BEGIN -->
### 路径 P1：ptbr_reg → walker → TlbAd → GewuCache → refill → memData_reg

实测（20 ns 约束）：data path **21.613 ns**，logic **3.807 ns**，route **17.806 ns**（82.4%），slack **−1.917 ns**。端点：起点 `core/gewu/ptbr_reg[7]`，终点 `core/memData_reg[50]`，中途经过 `ptw/walker`、`ptw/ad`、`memUnit/dcache/writeback/maint`、`dcache/refill` 与 `core/ras/memData`。

| 序号 | 跨界起点 → 跨界终点 | 现状（组合/未寄存） | 断点（加哪一拍/哪个寄存器） | 为什么 |
| --- | --- | --- | --- | --- |
| P1-1 | `GewuFile.ptbr_reg` → `GewuWalker` 请求上下文 | `GewuWalker` 的 `l1PaNow` 由 `io.ptbr` 与 `io.req.va` 直接拼接相加；`asid`/`runMode` 也直达 walker 与 PTE 缓存；`ptbr` 可被 cfx 写在任意拍改变，组合锥从该寄存器一直穿到 walk 输出与页表端口 | 在 `GewuWalker` 接受 `start` 时把 `ptbr`/`asid`/`runMode`/`va`/`isFetch`/`isWrite` 捕获到 `walkCtx` 寄存器（对照 `PTW.scala` 的 `r_req`、`r_pte` 与状态寄存）；L1/L2 地址只从 `walkCtx` 寄存器计算 | 把架构寄存器与走查数据通路的边界固定在一拍上；`ptbr` 写提交后下一拍才可能进入走查，避免 PTBR 写口的同拍扇出直贯 cache |
| P1-2 | `GewuWalker`（leaf/PTE 命中/响应） → `GewuTlbAd` 与 `GewuPtw` 页表端口仲裁 | `GewuPtw` 用 `walk.req.valid` 或 `ad.req.valid` 组合选择 `io.mem.req.bits`；walker 在 `sL1Req`/`sL2Req` 状态下直接以 `l1PaNow`/`l2PaReg` 驱动 `mem.req.addr`；A-D 引擎的 `reqWdata` 由 `cur`/`aPend`/`dPend` 组合生成；walker 的 `l1Hit`/`l1PaNow` 与 A-D 起点共享组合锥 | walker 出口加 `memReq` 寄存/1 项 `Queue`（`Decoupled` 请求寄存器，对照 `PTW.scala` 的 `s_req`/`s_wait` 与 `io.mem.req` Decoupled）；walker 的 PTE 命中与叶子判定在寄存级完成（见 P1-3 与第 3.2 节）；`GewuTlbAd` 增加独立寄存的读/写请求（`adGetReq`/`adPutReq`，含 `ptePa`/`wdata`/`wmask`，在 `start` 时捕获）；`GewuPtw` 只在寄存请求上做仲裁（对照 `HellaCacheArbiter` 的 Decoupled 仲裁形态），walk 响应加 `memRespValid`/`memRespData` 寄存器（对照 `PTW.scala` 的 `mem_resp_valid`/`mem_resp_data`） | 断掉「`ptbr` → walker 组合 → A-D 数据/地址 → 仲裁 → cache」整条链；把 `request` 与 `response` 都变成寄存器到寄存器的半拍边界 |
| P1-3 | `GewuTlbAd` / `GewuWalker` 的 `mem.req` → `WumingMemUnit.ptw` → `GewuCache.ptw.req` | `GewuCache` 的 `takeBits` 直接从 `io.ptw.req.bits`/`io.core.req.bits` 组合选择；`ownReadSet` 直接由 `takeBits.vaddr` 形成阵列读组索引；`reqAddr`/`reqVAddr`/`reqWrite`/`reqWdata`/`reqMask` 在做 `reqPtw` 判断的同拍写入；`getOk`/`putOk` 在 `sLook`/`sEvictWait` 由寄存的 `reqAddr`/`reqLineBase` 求值（不在 `takeBits` 组合锥内）；PTE 请求与核数据请求共用同一组合入口 | `GewuCache` 的 `core` 与 `ptw` 请求入口各加接收寄存器（按 Rocket `NBDcache.scala` 的 `s1_valid = RegNext(req.fire)`、`s1_req = Reg(new HellaCacheReq)`；`ICache.scala` 的 `s1_valid`、`s1_vaddr = RegEnable(...)`）：`s1Req`/`s1Valid` 寄存 PA、VA、write、wdata、wmask、requester 位；阵列/tag 读与 `getOk`/`putOk` 只由 `s1` 寄存器驱动；`WumingMemUnit.ptw` 边界不再把 `GewuPtw.mem.req.bits` 直连 cache | 截断实测路径中 `ptw/ad/reqWdata` 进入 `memUnit/dcache` 的入口；使 `GewuCache` 阵列读组索引与 tag 比较的起点是寄存器而非上游 walker/A-D 的组合结果 |
| P1-4 | `GewuCache` 请求/查找 → `GewuCacheArray` 与 `GewuCacheWriteback`/`GewuCacheMaint`/`GewuCacheRefill` 启动 | `sLook` 中 `hitLine = array.io.read.lines(hitWay)`、`victimLine = array.io.read.lines(victimWay)` 为组合读结果，脏受害者直接作为 `writeback.start.bits.line` 送引擎；`maint.io.start.bits := io.maint.cmd.bits` 与 `takeCmd` 同拍；`refill.io.start.bits := reqLineBase` 虽取自地址寄存器，但启动条件来自 `sLook` 的组合 `anyHit`/`victim`；引擎的 `done`/`line` 又组合回 cache 响应与写阵列 | `GewuCache` 按 Rocket 两级形态落地：`s1`（接受拍/阵列与 tag 读）→ `s2`（tag 比较、命中/缺失判定、数据选择与响应寄存器）；`s2Req`/`s2Hit` 等寄存器（对照 `NBDcache.scala` 的 `s2_valid`/`s2_req`、`ICache.scala` 的 `s2_valid`/`s2_hit`）；`GewuCacheWriteback`/`GewuCacheRefill`/`GewuCacheMaint` 各自用 `Decoupled` 请求口与寄存 `start` 捕获（请求寄存器 + `done`/`error`/`line` 输出寄存器）；`maint.cmd` 先进入命令寄存器再启动扫描；受害者行先锁入 `victimLine` 寄存器再启动写回；引擎输出只来自寄存器（对照 Rocket 的 `MSHR`、`ProbeUnit`、`release`、`writeback` 独立请求/响应边界） | 消除 `array.io.read` → 引擎启动/阵列写口 → 引擎 `done` → cache 响应之间的同拍组合回路；使 refill/writeback/maint 的启动条件与数据都过一拍寄存 |
| P1-5 | `GewuCacheRefill`（及写回/维护的响应） → `WumingMemUnit.resp` | `GewuCache` 的 `respond` 在状态拍内组合驱动 `io.core.resp`/`io.ptw.resp`；`refill.io.line` 为引擎内部寄存器，但 `finalBuf` 在 `sFillWait` 同拍经 `writeArray` 与 `respond` 组合回核；`WumingMemUnit` 的 `io.resp.valid` 由 `cacheResp` 等到组合汇聚、`io.resp.bits.data := cacheData` 直接取自 `GewuCache` 组合端口；`resp.valid` 与 `WumingMemUnit` 状态机同拍驱动 `memData` 更新 | 在 `GewuCache` 加响应寄存级（`respValid`/`respData`/`respError`/`respRequester`；Rocket 的 `cache_resp`/`mshrs.io.resp` 本身是寄存状态驱动的组合 `Wire`，本工程在端口再加一级寄存以断跨模块路径）：`s2`/填充完成拍先写响应寄存器，下一拍输出；`WumingMemUnit` 再加一层边界寄存器（`respValidR`/`respDataR`/`respErrorR`，见 P1-6），cache 的 `io.core.resp`/`io.ptw.resp` 不得直接组合到核或 `memData` | 实测路径中 `dcache/refill` 之后紧接 `core/ras/memData`；响应寄存是最后一道跨模块边界，保证 refill 数据只以寄存器值到达核 |
| P1-6 | `WumingMemUnit.resp` / `core/ras/memData` → `core.memData_reg` | `WumingCore` 中 `memUnit.io.resp.bits.data` 直接名为 `dataRespBeat`，`memData := dataRespBeat` 在同拍条件（`sMwait`）下写入；同时 `memData` 的 D 端多路选择还包括 `ras.io.oldest` 与写回/溢出/打包分支；核内状态与 `WumingMemUnit.resp` 组合进入 `memData_reg` 的 D/CE | `memData`（地址序 beat）只从 `WumingMemUnit` 的寄存响应（`respDataR`/`respErrorR`/`respValidR`）捕获；`WumingMemUnit` 的 `req` 在接收时全额寄存（现有 `reqAddr`/`reqVAddr`/... 保持），`resp` 与 `exc` 均在输出寄存器后给核；核侧 `dataRespBeat` 改为寄存响应字段，`ras.io.oldest` 保持寄存器输出并在寄存后与此响应数据选择；`memData` 的 D 端选择由寄存状态控制，不从 cache/PTW 组合直连 | 直达路径终点 `core/memData_reg[50]`；把「存储响应 → `memData` 捕获」变成寄存器到寄存器的捕获，同时保留单 outstanding、stall 到 `resp` 的语义 |

### 路径 P2：ip_reg → excp → trapNum CE

实测（20 ns 约束）：slack **−1.904 ns**。端点：起点 `core/ip_reg[45]`，终点 `core/gewu/trapNum_7_reg[*]/CE`；同族路径还包括同一异常入口锥驱动的 `syncNum`/帧寄存器与 `escape` 出口。

| 序号 | 跨界起点 → 跨界终点 | 现状（组合/未寄存） | 断点（加哪一拍/哪个寄存器） | 为什么 |
| --- | --- | --- | --- | --- |
| P2-1 | `core/ip_reg`（及核内异常判定锥） → `GewuFile.io.excp` / `io.escape` 输入 | 核在异常/`trap`/`escape` 判定拍用组合逻辑从 `ip` 与指令/地址窗口/对齐检查得到 `excpValid`/`excpCause`/`excpCauseIp`/`excpTargetSel`/`excpTargetHa`/`excpInfo`，直接驱动 `GewuFile` 输入；`escape.valid`/`escape.legalLat` 也由核组合事件直接进入 | 在核到 `GewuFile` 的事件边界加寄存请求：`GewuFile` 增加 `excpReq`/`escapeReq` 输入寄存器（valid + 全部 payload，接受拍捕获），或改用 `Decoupled` 请求：核拉高 `excp.valid` 后由 `GewuFile` 的 `excp.ready` 接受，核在 `accepted`/`redirect.valid` 前保持事件；`ip`/指令状态不再同拍直达 `GewuFile`（对照 `CSR.scala` 中 `io.exception`/`io.trap_return` 在时钟沿提交到 `reg_mepc`/`reg_mstatus` 等寄存，`CSRDecodeIO` 只做读译码） | 把实测起点 `core/ip_reg[45]` 的源锥截在事件边界；异常事件成为可握手的单拍请求，避免 `ip` 的地址判定锥与 Gewu 的帧/计数器写使能同拍串接 |
| P2-2 | `GewuFile` 的 `io.excp` → 每 cfx 的 `trapNum`/`syncNum` CE 与异常帧寄存器 | 当前 `GewuFile` 在 `io.excp.valid` 的同拍直接 `when(io.excp.valid && entryHa === e.c.id)` 更新 `trapNum`/`syncNum` 与 `prev*`/`cause*`/`escape*` 帧；`entryHa`、`cause(0)`、`entryVector` 以及帧字段都参与同拍组合；`io.excp.causeIp` 与帧寄存器 `prevIp`/`escapeIp` 同拍写入 | `GewuFile` 用寄存后的 `excpR` 事件驱动提交：`excpValidR`/`excpCauseR`/`excpCauseIpR`/`excpTargetSelR`/`excpTargetHaR`/`excpInfoR` 在接受拍寄存；下一拍 `trapNum`/`syncNum` 的 CE、`prevMode`/`prevCfx`/`prevIp`/`causeId`/`causeInfo`/`escape*` 帧写、post-entry mode 与 mask 更新都由这些寄存器或寄存译码出的 one-hot 使能驱动；计数器 CE 只依赖寄存事件位与寄存的 cfx 匹配结果 | 直接切断 `ip → 异常入口组合 → trapNum_7_reg[*]/CE`；`trapNum`/`syncNum` 是每 cfx 的 64 位计数器，CE 扇出大，必须由寄存事件驱动而不是同拍核事件组合 |
| P2-3 | `GewuFile` 的 `escape`/计数/帧 → `redirect` 输出与核重定向 | `io.redirect.valid := io.excp.valid` 或 `escapeOk`；`redirect.target/cause/causeIp/info/isEscape` 由 `io.excp.*`、`escapeOk`、`entryVector` 组合选择；`escapeNum` 的 CE 依赖 `escapeOk && curCfx === ...`；`escape` 合法性与 `escape.valid` 同拍进帧/计数器；核在同一拍用 `redirect` 重定向 | `redirect` 改为寄存输出（`redirectValidR`/`redirectTargetR`/`redirectCauseR`/`redirectCauseIpR`/`redirectInfoR`/`redirectIsEscapeR`），在 `excpR` 提交拍后的下一拍或提交拍的输出寄存器给出；`escape` 合法性/`escapeOk` 先在输入寄存器判定，`escapeNum` CE 与 `redirect.isEscape` 从寄存结果驱动；核只在 `redirect.valid` 的寄存拍重定向并继续取指（异常入口本身要等取指往返，多 1 拍不改变架构可见结果） | 断掉 `ip → escape/异常 → redirect` 的同拍组合回到核；给软件可见的异常/`escape` 语义一个明确提交拍，计数器、帧和重定向输出同源但均为寄存值 |

<!-- GEWU-BREAKPOINTS-END -->

## 3. 逐模块对照 Rocket

只读参考限定在 Rocket 的 `NBDcache.scala`、`ICache.scala`、`PTW.scala`、`TLB.scala`、`CSR.scala`（只写文件名与结构名，不复制代码）。Rocket 中所有跨模块请求都落在 `Decoupled`/`Valid` 边界，核心的数据与翻译通路都在 `s1`/`s2` 或 `Decoupled`/`Valid` 寄存边界之后；Gewu 按同一形态重整内部，但不引入核流水级、不改变 Gewu 的功能边界与契约语义。

### 3.1 `GewuCache`

- **Rocket 对照**：`NBDcache.scala` 的 `s1_valid = RegNext(io.cpu.req.fire)`、`s1_req = Reg(new HellaCacheReq)`、`s2_valid = RegNext(...)`、`s2_req`、`s3_req`；tag/data 阵列在 `s1`/`s2` 读与比较，响应经寄存器返回；缺失/填充走 `MSHR`（`s_refill_req`/`s_refill_resp`）与 `refill` 接口；probe/release 走 `ProbeUnit` 与 `s_release`；写回走 `s_writeback_req`/`s_writeback_resp`。`ICache.scala` 的 `s0_valid`/`s1_valid`/`s1_vaddr = RegEnable(...)`/`s1_tag_hit`/`s2_valid`/`s2_hit` 与 `refill_valid`/`refill_one_beat`/`refill_done`/`refill_paddr`/`refill_vaddr`/`refill_tag`/`refill_idx` 给出更直接的两级读/比较/响应骨架。
- **目标形态**：`core` 与 `ptw` 两个请求口均先进入 `s1_req` 寄存器（`s1_valid`、`s1_req` 保存 `addr`/`vaddr`/`write`/`wdata`/`wmask` 与 requester 位），`s1` 用 VPO 索引阵列并组合读 tag、同步读 line RAM，`s2` 做 PA tag 比较、命中/缺失判定、数据选择与响应寄存；`core.resp`/`ptw.resp` 由响应寄存器输出，不再从 `sLook` 组合直出。`GewuCacheRefill`、`GewuCacheWriteback`、`GewuCacheMaint` 各自拥有独立请求寄存器/队列（`start` 捕获行基址/行数据/维护命令）与 `done`/`error`/`line` 响应寄存器，`GewuCache` 在寄存器层对三个引擎与 TileLink A/D 通道仲裁（对照 Rocket 的 `MSHR`/`ProbeUnit`/`release`/`writeback` 责任分离）。wuming 保持单 outstanding、单读口/单写口/单填充，不引入 MSHR 多 outstanding。
- **需用户确认**：是否落地完整 Rocket 两级 `s1/s2`（不是只加输入输出寄存器）。完整两级会把命中拍数从现有固定 3 拍变为 3 或 4 拍（取决于响应是否再加一寄存级），由实现实测回填；本册默认按 Rocket 两级，但命中拍数变化需用户确认。

### 3.2 `GewuPtw`、`GewuWalker`、`GewuTlb`、`GewuTlbAd`、`GewuTlbCmd`

- **Rocket 对照**：
  - `PTW.scala`：`PTW` 的 `s_ready`/`s_req`/`s_wait1`/`s_wait2`/`s_wait3`、`r_req`、`r_req_dest`、`r_pte`、`mem_resp_valid = RegNext(io.mem.resp.valid)`、`mem_resp_data = RegNext(io.mem.resp.bits.data)`、`resp_valid` 寄存；`io.mem.req` 为 `Decoupled`，由 `state === s_req` 驱动；`makePTECache` 的 `PseudoLRU`；`L2TLB` 的 `L2TLBEntry`、`SetAssocLRU(..., "plru")`、`l2_plru`、`r_valid_vec_q`/`r_l2_plru_way` 与 `s2_valid`/`s2_rdata`/`s2_hit` 寄存命中判断。
  - `TLB.scala`：`TLB` 的 `TLBEntry`、`sectored_entries`、`superpage_entries`、`special_entry`、`SetAssocLRU`/`PseudoLRU`、`replacementEntry`（无效优先）、`r_refill_tag`/`r_superpage_repl_addr`、`io.ptw.req` 为 `Decoupled`、`io.ptw.resp` 为 `Valid`、`do_refill` 在 `io.ptw.resp.valid` 拍写条目。
- **`GewuWalker`**：`start` 接受时捕获 `walkCtx`（`ptbr`/`asid`/`runMode`/`va`/`isFetch`/`isWrite`）；L1/L2 地址从 `walkCtx` 寄存器与已寄存的 `pte` 计算，不再用活的 `io.ptbr`。PTE 缓存保持 **2 组 × 8 路 = 16 项、PLRU、只缓存叶子 PTE、按 PTE 物理地址索引、项存 PTE 原值**；组织形态借鉴 Rocket `L2TLB` 的 set-assoc + PLRU（Rocket 默认 `nL2TLBEntries=0`/`nL2TLBWays=1`；`2×8` 为本工程几何），但**不**引入 Rocket 的 non-leaf `pte_cache`、两阶段翻译或多级/分片结构，命中判断放在寄存级（L1/L2 地址寄存后读 tag/PLRU，下一拍比较得到 `pteHit` 与数据，再进入叶子判定）。`mem.req` 出口加请求寄存器或 1 项 `Queue`，`mem.resp` 加响应寄存器；`done`/`busy` 仍为 MCP 握手（单次 walk、最多 2 次 PTE 读；PTE 缓存命中不读内存，但仍走寄存级并计入 walk MCP 的拍数）。
- **`GewuTlb`**：条目、匹配键、A/D 本地/挂起位、替换（普通页 PLRU、超页 `PseudoLRU`、无效优先）语义不变；`look` 请求在读译码前加寄存边界（由 `GewuPtw` 的已寄存请求或显式 `lookReq` 寄存器驱动），`hit`/`fault`/`pa`/`detail` 在寄存级输出给 Ptw 顶层；`touch` / `fillQuery` / `fillCommit` / `victim` 也只在寄存事件拍操作。查表本身组合 Cam 但请求与响应均经寄存边界，给核的翻译结果由 `GewuPtw.resp` 寄存器输出。
- **`GewuTlbAd`**：把 PTE 读与 A/D 回写拆成各自独立的 `Decoupled` 请求（Get 请求寄存器与 Put 请求寄存器各自捕获地址/`wdata`/`wmask`，写数据在请求捕获拍从 `cur` 与 `aPend`/`dPend` 计算并寄存）；`done`/`fault`/`pa` 寄存输出；写回失败保留条目与挂起位并报 `PTWACCERR` 不变（`contract-tlb` TLB-15/TLB-16/TLB-37）。`reqWdata` 不再由 walker/victim 组合路径直达 cache。
- **`GewuTlbCmd`**：`start` 捕获命令、地址、长度与范围译码到寄存器；`probe`/`clear`/`kill` 与 `wb` 等待按寄存扫描索引推进；`done`/`error`/`errorAddr` 寄存输出；对外仍是写指令同步完成（`contract-tlb` TLB-37），内部为 MCP 扫描，不向软件暴露 busy/done。
- **`GewuPtw` 顶层**：只作已寄存请求/响应的仲裁器（walk 优先、A-D 次之，对照 Rocket `HellaCacheArbiter` 的请求通道仲裁）；`req`/`cmd` 入口寄存器或握手捕获，`resp`/`cmdDone` 从寄存器输出；`ptbr`/`asid`/`runMode` 到 walker 只在 `start` 时进入 `walkCtx` 寄存器。
- **需用户确认**：PTE 读与 A-D 回写是否共用 `GewuCache` 的同一请求队列（Rocket PTW 经 `HellaCache` 同口）。本册默认按 Rocket 形态：walker 与 A-D 在 `GewuPtw` 内各自有独立 `Decoupled` 请求寄存器，仲裁后经同一个 `GewuCache.ptw` 寄存请求口入 cache；若用户要求两条完全独立队列，则 cache 的 `ptw` 口需增加第二请求寄存器/仲裁级，拍数与资源相应增加。

### 3.3 `GewuFile`

- **Rocket 对照**：`CSR.scala` 的 `CSRFile` 以 `read_mapping` 组合读出寄存器值，`CSRDecodeIO` 做译码/权限；`reg_mstatus`、`reg_mepc`、`reg_mcause` 等在时钟沿提交；异常/中断入口由 `io.exception`、`pending_interrupts` 与 `m_interrupts`/`s_interrupts`/`vs_interrupts` 选择后在寄存状态中更新，`io.trap_return` 等控制输出与寄存状态同步。
- **目标形态**：`GewuFile` 的寄存器读保持组合（`addr.ha/cg/rc` → `rdata`/`readOk`/`writeOk`，与 `read_mapping` 同形），写提交保持 1 拍；但所有跨到核/计数器的副作用必须寄存或握手：
  - `excp`：输入事件先寄存（或 `Decoupled` 握手），`excpR` 下一拍提交 `runMode`/`curCfx`/`prev*`/`cause*`/`escape*` 帧、`trapNum`/`syncNum` CE 与 post-entry mask；`causeIp`/`ip` 不再与核的组合异常锥同拍到达帧寄存器。
  - `escape`：`escape` 合法性与 `escapeOk` 先在寄存输入上判定，`escapeNum` CE、`escape*` 恢复与 `redirect.isEscape` 由寄存结果驱动。
  - `redirect`：`redirect.valid/target/cause/causeIp/info/isEscape` 由寄存输出级给出；核以该寄存拍作为提交/重定向点。
  - `intr`：每源 `pending`/`mask`/`ack` 仍为寄存；`intr.valid`/`frame`/`vector`/`causeIp` 由寄存源状态驱动，`intr.ack` 走握手/寄存接受，异步进入的计数器/帧更新在寄存拍提交；外设中断事件在进入 pending 前经同步/寄存级（见第 3.4 节）。
- **需用户确认**：异常/`escape` 入口由同拍提交改为寄存握手会多 1 拍才给出 `redirect`，对架构语义无影响（向量取指本来要等待），但需用户确认该延迟口径；`cfx2rd`/`cfx2rc` 的首期组合读 + 核写回口径不变（见 `docs/core-gewu-machine-state.md` 附录 A）。

### 3.4 `GewuPmem`、`GewuTime`、`GewuUart`、`GewuBlk`、`GewuLlc`

- **Rocket 对照**：`CSR.scala` 的寄存器面读组合、写在时钟沿提交；`reg_cycle`/`reg_instret` 是自由运行计数器寄存器；中断 pending/mask 为寄存状态（`reg_mip`/`interrupts`）。Rocket 的 TileLink 客户端与从设备边界统一使用 `Decoupled` A/D 通道与 `Valid` 响应；外设输出与中断状态在寄存器后参与合并。
- **`GewuPmem`**：`start`/`src`/`dst`/`size`/`dir` 与 `GewuFile` 命令寄存器之间加寄存/握手边界（`GewuFile` 的命令输出寄存，`GewuPmem` 在 `start` 接受拍捕获 `srcR`/`dstR`/`sizeR`/`idx`）；`busy`/`done`/`error` 全部从寄存器输出（保持单拍 `done`/`error` 脉冲、`BUSY` 期间写忽略、`DONE/ERROR` W1C 语义）；TileLink A 通道只由寄存状态驱动，D 通道响应先入寄存器再推进状态。搬运仍是 MCP（按 `size` 正比），不参与 cache 一致性。
- **`GewuTime`**：`timeValue` 从计数寄存器输出（可选再加输出寄存边界），`cfx_time`/`cfx_hart cycle` 通过 `GewuFile` 组合读计数器寄存器；tick 源定为核 cycle（`GewuTimeCoreCycle`），`GewuTimeDivider(n)` 仅保留为参数化备选、任何配置不启用。无 MCP，计数固定每拍加 1。
- **`GewuUart`（预留）**：端口仍为 `exist`/`regs[2][64]`/`regsWrite*`/`irqMask`/`irqPending`/`irqAck`/`irqEvent`；目标形态为寄存器写经寄存提交、`regs`/`irqMask` 寄存输出、平台中断事件先经同步/寄存级再进 `GewuFile` pending（跨时钟域同步留在平台外设壳，不在 Gewu 核心内建异步 FIFO）；数据面 TX/RX 本期不实现，仍只定义端口/参数。
- **`GewuBlk`（预留）**：`exists`/几何/命令/状态/中断端口不变；目标形态为 `cmdOp`/`start` 与地址/长度经命令寄存器 + `Decoupled`/握手捕获，`busy`/`done`/`error`/`errCode` 寄存输出，`irqEvent` 同步/寄存后进 pending；实现时状态机按 `sIdle`/`sInfo`/`sRead`/`sWrite`/`sFlush`/`sDone`，搬运为 MCP；本期仍只定义端口/参数与布局常量，不实现数据面。
- **`GewuLlc`（预留）**：`maint` 改为 `Decoupled`/`Valid` 边界（`valid`/`op`/`addr`/`size` 入寄存器，`done` 寄存输出），`stat` 的命中/缺失/回写计数为寄存计数；无 `cfx` 映射，维护/统计按 LLC 行操作（MCP，预算不设固定值）；本期仍只定义端口/参数。

### 3.5 核侧 `WumingMemUnit` / LSU 与 Gewu 的边界

- **Rocket 对照**：`NBDcache.scala` 的 `io.cpu.req`/`resp` 与 `HellaCache` 请求/响应接口（`Decoupled`/`Valid`）；`ICache.scala` 的 `req`/`resp` Valid 与 `s1`/`s2` 流水；`HellaCacheArbiter` 式请求仲裁。核侧只持有程序可见状态（`ip`、寄存器、异常/重定向决策），访存请求与响应全部经 `WumingMemUnit` 的寄存边界。
- **`WumingMemUnit`**：`req` 已是 `Flipped(Decoupled)` 并在 `sIdle` 捕获到 `reqAddr`/`reqVAddr`/`reqWrite`/`reqWdata`/`reqWmask`/`reqCached`；目标是在响应侧增加寄存级（`respValidR`/`respDataR`/`respErrorR`，`excValidR`/`excCauseR`/`excInfoR`），使 `io.resp`、`io.exc` 不再由 `GewuCache.resp` 或直接 TileLink D 通道组合驱动；`dmem`/`ptw`/`maint` 的仲裁与路由以寄存状态和寄存请求为准；仍保持单 outstanding、`gnt` 只表示接收、`resp.valid` 才是完成、stall 到 `resp` 的语义（`docs/core-gewu-machine-state.md` 第 6 节）。
- **核 LSU 与 `memData`**：`WumingCore` 的 `memData`（地址序 beat）、`memBeat`、`memElem`、`memMask`、`memBeatValid` 等保持寄存器；`memData` 只从 `WumingMemUnit` 的寄存响应捕获（`dataRespBeat` 为寄存响应字段），不从 `GewuCache`/PTW 组合直连；`WumingRas` 的 `oldest` 本身是寄存器输出，`memData := ras.io.oldest` 的写回/溢出路径与访存响应路径在寄存拍选择；`ip` 进入异常/`escape` 事件前按 P2 边界寄存或握手，`redirect` 从 `GewuFile` 寄存输出到核。

### 3.6 模块覆盖与结论表（机器可读）

下表列出 Gewu 现有模块、预留外设壳与核侧接入模块；每行给出端口/寄存边界、流水/拍型与 MCP 结论。模块集合与 `dadao-gewu` 补丁树的实际 `Module` 定义（含 `WumingMemUnit`）对账。

<!-- GEWU-STRUCTURE-MODULES-BEGIN -->
| 模块 | 层 | Rocket 对应结构 | 端口与寄存边界 | 流水/拍型 | MCP 结论 |
| --- | --- | --- | --- | --- | --- |
| `GewuFile` | Gewu 寄存器面 | `CSR.scala` 的 `CSRFile`/`CSRDecodeIO`/`read_mapping` 与异常/中断寄存提交 | 组合读地址/数据、`wEn`/`wdata` 寄存提交；`excp`/`escape` 输入寄存或 `Decoupled` 握手；`redirect`/`intr` 寄存输出；`ptw`/`cache`/`pmem`/`time` 寄存器面输出寄存 | 固定拍：读 1 拍、写提交 1 拍；异常/`escape` 入口经寄存提交多 1 拍 | 无长 MCP；异步进入/异常进入按 1 拍寄存提交 |
| `GewuTlb` | Gewu 翻译 | `TLB.scala` 的 `TLBEntry`/`sectored_entries`/`superpage_entries`/`SetAssocLRU`/`PseudoLRU`/`replacementEntry` | `look` 由寄存请求驱动；`hit`/`fault`/`pa`/`detail` 寄存输出给 `GewuPtw`；`touch`/`fillQuery`/`fillCommit`/`victim` 只在寄存事件拍操作；条目与 A/D 本地/挂起位为寄存器 | 固定拍：查表 1 拍 + 边界寄存；填充/置位 1 拍 | 无 MCP（A/D 回写交给 `GewuTlbAd`） |
| `GewuWalker` | Gewu 走查 | `PTW.scala` 的 `PTW` 状态机、`r_req`/`r_pte`、`mem_resp_valid`/`mem_resp_data`、`s_req`/`s_wait` 与 `L2TLB` 的 `SetAssocLRU` 形态 | `start` 捕获 `walkCtx`（`ptbr`/`asid`/`runMode`/`va`/`isFetch`/`isWrite`）；L1/L2 地址从寄存器算；PTE 缓存 2×8 PLRU 只叶子，命中判断在寄存级；`mem.req` 出口寄存/1 项 Queue；`mem.resp` 与 `done` 寄存 | 走查为 MCP：最多 2 次 PTE 读；PTE 缓存命中在寄存级且不读内存，仍属走查多拍 | MCP（`start`/`busy`/`done`，单发） |
| `GewuPtw` | Gewu 翻译顶层 | `PTW.scala` 的 `PTW` 请求响应外壳与 `HellaCacheArbiter` 式 `Decoupled` 仲裁 | `req`/`cmd` 寄存或握手接受；walker/A-D 的 `mem.req` 只在寄存请求上仲裁；`resp`/`cmdDone` 寄存输出；`ptbr`/`asid`/`runMode` 只在 `start` 进入 `walkCtx` | 固定拍查表（命中）或走查 MCP（缺失）；维护命令走 `GewuTlbCmd` | MCP（走查/维护按子引擎；顶层只仲裁） |
| `GewuTlbAd` | Gewu 翻译子引擎 | `PTW.scala` 的 PTE `Decoupled` 读请求与 `mem_resp_*` 寄存响应（Rocket PTW 只做 PTE 读；A/D 写回语义按本工程契约，作为独立请求） | `start` 捕获 `ptePa`/`aPend`/`dPend`/`kind`/`op`；Get 与 Put 各自独立请求寄存器（捕获 `wdata`/`wmask`）；`mem.resp` 寄存；`done`/`fault`/`pa` 寄存输出 | 多拍 MCP：两次 8 B 总线动作，读 PTE + 写回，按 `start`/`done` 推进 | MCP（读改写原子 OR；失败保留条目与挂起位） |
| `GewuTlbCmd` | Gewu 维护 | `TLB.scala` 的 SFENCE/失效扫描（`s_wait_invalidate` 与条目 zap 的请求/响应形态） | `start` 捕获命令/范围/地址/长度；`probe`/`clear`/`kill` 按寄存索引推进；`wb` 等待 `GewuTlbAd` 寄存完成；`done`/`error`/`errorAddr` 寄存输出 | 扫描每项一拍 + 命中脏项等一次 A/D 回写；对外同步完成 | MCP（内部多拍扫描，外部无 busy/done） |
| `GewuCache` | Gewu 缓存顶层 | `NBDcache.scala` 的 `s1_valid`/`s1_req`/`s2_req` 与 `ICache.scala` 的 `s1_vaddr`/`s1_tag_hit`/`s2_hit`；`MSHR`/`ProbeUnit`/`release`/`writeback` 分离 | `core`/`ptw` 请求各入 `s1_req` 寄存器；`s1` 阵列/tag 读、`s2` 比较与数据选择；`core.resp`/`ptw.resp` 寄存输出；`maint.cmd` 寄存接受；refill/writeback/maint 请求与 done 均寄存；TL A/D 由寄存状态驱动 | 固定拍命中流水（s1 接受/阵列读 → s2 比较/响应，建议 3 拍、加响应寄存时 4 拍，实现后实测）；缺失转 MCP 填充 | 命中固定拍；缺失/回写/维护为 MCP（单 outstanding 阻塞） |
| `GewuCacheArray` | Gewu 缓存子引擎 | `NBDcache.scala` 的 tag/data 阵列与 `ICache.scala` 的 tag/data 读口、`PseudoLRU` 替换 | 读口 `en`/`set` 只由 `s1_req` 寄存器驱动；tag 寄存器堆组合读、line RAM 同步读；写口/tagWrite 由寄存后的填充/写回/维护控制；`victim` 在 `s2` 采样并寄存 | 阵列读固定 1 拍（tag 组合读、line RAM 1 拍）；无独立 MCP | 无 MCP（服务缓存请求与引擎） |
| `GewuCacheRefill` | Gewu 缓存子引擎 | `NBDcache.scala` 的 `MSHR` 填充 `s_refill_req`/`s_refill_resp` 与 `ICache.scala` 的 `refill_valid`/`refill_one_beat`/`refill_done` | `start` 寄存捕获行基址；TL A 通道请求由寄存状态发出；每拍 D 响应先入行缓冲寄存器；`done`/`error`/`line` 寄存输出；行数据只在 `done` 寄存拍写阵列 | 8 beat 行填充（MCP，含总线延迟） | MCP（`start`/`done`，失败不分配行） |
| `GewuCacheWriteback` | Gewu 缓存子引擎 | `NBDcache.scala` 的 `s_writeback_req`/`s_writeback_resp` 与 `release` 写回通道 | `start` 寄存捕获行基址与行数据；TL A 请求由寄存状态发出；D 响应寄存；`done`/`error` 寄存输出 | 8 beat 行回写（MCP，含总线延迟） | MCP（失败保留行与脏位并报错） |
| `GewuCacheMaint` | Gewu 缓存子引擎 | `NBDcache.scala` 的 probe/release/meta 操作与 `ICache.scala` 的失效/维护动作（Rocket `CSR.scala` 的 `flush` 控制由核发起） | `maint.cmd` 寄存接受；`arr.read`/`arr.tagWrite` 由寄存扫描索引驱动；单行/区间/全部三档；脏项写回经寄存 `wb.start`/`wb.done`；`done`/`error`/`errorAddr` 寄存输出 | 单行 2 拍查表 + 必要时 8 beat 回写；扫描每项 2 拍；对外同步完成 | MCP（内部多拍扫描/回写，外部无 busy/done） |
| `GewuPmem` | Gewu 外设 | `CSR.scala` 的寄存器/状态提交与 `TileLink` 主口 `Decoupled` A/D 通道 | `GewuFile` 命令输出寄存、`GewuPmem` 在 `start` 捕获 `src/dst/size/idx`；TL A 由寄存状态发出、D 响应寄存；`busy`/`done`/`error` 寄存输出 | 多拍 MCP：每 8 B 目标 beat 一次读 + 按需源 beat 读 + 一次写，随 `size` 线性增长 | MCP（`start`/`busy`/`done`/`error`；不参与 cache 一致性） |
| `GewuTime` | Gewu 时间基 | `CSR.scala` 的 `reg_cycle`/`reg_instret` 自由运行计数寄存器 | `timeValue` 从计数寄存器输出；`GewuFile` 组合读计数器寄存器；tick 源 = 核 cycle（`GewuTimeCoreCycle`；`GewuTimeDivider` 备选未启用） | 固定拍：每核时钟加 1；无 compare/中断 | 无 MCP |
| `GewuUart` | Gewu 外设（预留） | `CSR.scala` 的寄存器面与中断 pending/mask 寄存、Rocket 外设 `Decoupled`/`Valid` 端口形态 | 端口 `exist`/`regs[2][64]`/`regsWrite*`/`irqMask`/`irqPending`/`irqAck`/`irqEvent`；写提交与输出寄存，`irqEvent` 同步/寄存后进 pending；TX/RX 不实现 | 寄存器读写固定 1 拍；数据面本期无 | 无 MCP（纯寄存器+中断壳，预留） |
| `GewuBlk` | Gewu 外设（预留） | `CSR.scala` 的寄存器面与中断 pending/mask 寄存、Rocket 外设 `Decoupled`/`Valid` DMA 端口形态 | `GewuBlkIO` 与 `GewuBlkLayout` 现有端口；命令/地址/长度寄存捕获，`busy`/`done`/`error`/`errCode` 寄存输出，`irqEvent` 同步后再进 pending；数据面不实现 | 寄存器 1 拍；实现时扇区传输为 MCP（`sIdle`/`sInfo`/`sRead`/`sWrite`/`sFlush`/`sDone`） | 本期无；实现时为 MCP（预留） |
| `GewuLlc` | Gewu 系统 LLC（预留） | `CSR.scala` 的寄存状态/中断合并形态与 TileLink `Decoupled`/`Valid` 维护端口 | `GewuLlcIO` 的 `maint.valid/op/addr/size/done` 与 `stat.*`；目标为 `Decoupled`/`Valid` 维护输入与寄存 `done`/统计计数；无 cfx | 按 LLC 行操作，预算不设固定值 | MCP（按行维护，预算由系统缓存参数定；本期只定义） |
| `WumingMemUnit` | 核侧接入 | `NBDcache.scala` 的 `io.cpu.req`/`resp` 与 `HellaCache` 请求/响应寄存边界 | `req` 在 `sIdle` 全额寄存；`resp`/`exc` 增加输出寄存器；`dmem`/`ptw`/`maint` 仲裁以寄存状态驱动；仍单 outstanding | 直接 beat 与 cache 请求均为多拍等待；请求/响应经寄存级 | MCP（`req`/`resp`，`gnt` 只表示接收，stall 到 `resp`） |
| `WumingCore` | 核与 LSU | `ICache.scala`/`NBDcache.scala` 的请求响应寄存与 `CSR.scala` 的异常/重定向提交口径 | `memData`/`memBeat`/`memElem`/`memMask` 为寄存器；`memData` 只从 `WumingMemUnit` 寄存响应捕获；`ip` 异常/`escape` 事件到 `GewuFile` 寄存/握手；`redirect` 从 `GewuFile` 寄存输出消费 | 取指固定拍；简单指令执行 1 拍；访存为 `WumingMemUnit` MCP；异常/重定向多 1 拍寄存提交 | 核内简单指令无 MCP；访存与乘除/FP 由各自 MCP 承担 |
<!-- GEWU-STRUCTURE-MODULES-END -->

## 4. MCP 与固定拍流水口径

- **固定拍流水**：请求在时钟沿进入 `s1` 寄存器，随后阵列/组合查表、tag 比较/数据选择与响应寄存按固定拍推进；周期数由结构决定，不因数据值变化（只有端口忙时 stall）。属于此类：寄存器/cfx 读（1 拍组合）、TLB 查表（1 拍组合 + 寄存边界）、cache 命中（s1 接受/阵列读 → s2 比较/响应，建议固定 3 拍或加响应寄存 4 拍，实现后实测回填）、PTE 缓存的 tag/PLRU 命中判断（寄存级 1 拍，仍是 walk MCP 的一部分）、`GewuTime` 计数。
- **MCP**：多周期操作有 `start`/`busy`/`done`（或 `Decoupled` 请求 + `resp.valid`），调用方在完成判据前不假设结果；内部 FSM 可以多拍，但每个跨模块请求/响应都有寄存或队列。属于此类：PTW walk（最多 2 次 PTE 读，PTE 缓存命中仍属 walk 多拍但省略内存读）、TLB 填充/A-D 回写（`GewuTlbAd` 2 次总线动作）、TLB 维护命令（内部多拍扫描、对外同步完成）、cache 缺失/refill（8 beat）、dirty 写回（8 beat）、缓存维护（单行/区间/全部扫描 + 可选回写）、`GewuPmem` DMA、`WumingMemUnit` 访存等待、实现后的 `GewuBlk` 扇区传输与 `GewuLlc` 行维护。
- **口径边界**：`Gewu` 在架构上仍不是核的流水级（`ADR-0069` D3 不变）；本节新增的是 Gewu 内部的寄存级/队列与引擎端口形态。维护命令对软件保持「写指令同步完成、无 busy/done」，内部可以多拍（`contract-cache` CACHE-24、`contract-tlb` TLB-37）。单 outstanding / 单填充 / 单 walk 的 wuming 约束不变，wuqing/wuxing 参数面只保留目标能力位，不因本次结构改变而扩展实现。

### 4.1 与既有规格/实现的差异

| 基线 | 既有口径/实现事实 | 本册重整目标（差异） |
| --- | --- | --- |
| 006 规格（`docs/core-gewu-machine-state.md`） | `Gewu` 非流水级；cache 命中固定 3 拍；PTE 缓存 2×8 PLRU、只叶子；walk 经 `GewuPtw` 仲裁页表端口；维护同步完成；`MemUnit` stall 到 `resp` | 保持功能边界与语义、维护同步完成与单 outstanding；新增模块内部 `s1/s2` 寄存、引擎请求/响应寄存、TLB 查表寄存边界、PTE 缓存命中寄存级、`GewuFile` 副作用寄存/握手、外设输出寄存与中断同步、`MemUnit.resp` 寄存；cache 命中拍数允许按结构实测（建议 3–4 拍）并在实现任务回填 |
| 007 PTW 拆分实现（`GewuTlb`/`GewuWalker`/`GewuTlbCmd`/`GewuTlbAd`/`GewuPtw`） | walker 的 `l1PaNow` 直接由活的 `io.ptbr` 计算；`mem.req` 由 `sL1Req`/`sL2Req` 组合驱动；PTE 缓存 `l1Hit`/`l2Hit` 由该组合地址查；`GewuTlbAd.mem.req` 的 `wdata` 由 `orValue(cur,...)` 组合生成；`GewuPtw` 组合 mux walker/A-D；`GewuPtw.req`/`resp` 已有寄存 | walker 加 `walkCtx` 寄存器；PTE 缓存查 tag/PLRU 与命中判断分寄存级；walker 出口加 `memReq` 寄存/Queue，A-D 的 Get/Put 独立请求寄存器，walker/A-D 的 `mem.resp` 寄存；`GewuTlb` 查表请求/响应寄存边界；`GewuPtw` 仅仲裁寄存请求；PTE 读与 A-D 是否共用 cache 队列列入第 8 节待确认 |
| 008 Cache 拆分实现（`GewuCache`/`GewuCacheArray`/`Refill`/`Writeback`/`Maint`） | 命中固定 3 拍（`sIdle`/`sLook`/`sResp`）；`takePtw`/`takeCore` 接受后把 `takeBits` 组合写入 `reqAddr` 等，`ownReadSet` 用 `takeBits.vaddr`；`array.io.read.set` 由该组合量直接驱动；`victimLine`/`refill.line` 组合回写阵列与响应；`maint.io.start.bits := io.maint.cmd.bits` 同拍；`writeback.start.bits.line` 来自组合 `victimLine`；`respond` 在状态拍组合输出 `io.core.resp`/`io.ptw.resp` | 加 `s1_req`/`s1_valid` 接收寄存器与 `s2` 比较/响应寄存器；阵列/tag 读只由 `s1` 寄存器驱动；响应再寄存；`Refill`/`Writeback`/`Maint` 各自 `Decoupled` 请求与寄存 `done`/`line`/`error`；维护命令先寄存再扫描；没有从 `ptw`/`core` 请求或引擎输出到核 `memData` 的组合直连 |
| 009 外设搬迁实现（`GewuPmem`/`GewuTime`/`GewuUart`/`GewuBlk`/`GewuLlc`/`WumingMemUnit`/核） | `GewuPmem` 的 `start`/`src`/`dst`/`size`/`dir` 从 `GewuFile` 寄存器直入，`busy`/`done`/`error` 为寄存器/脉冲（`donePulse`/`errPulse`）；`GewuTime.timeValue` 直接输出计数寄存器；`GewuUart`/`GewuBlk`/`GewuLlc` 只定义 IO/参数/布局；`WumingMemUnit` 的 `resp`/`exc` 由 cache/直接 TL 响应组合驱动；核 `memData := dataRespBeat` 同拍捕获；`GewuFile` 的 `trapNum`/`syncNum` CE 与帧写由核 `io.excp.valid` 同拍驱动；`redirect` 组合输出 | 外设命令/状态加寄存或 `Decoupled`/`Valid` 边界，输出寄存；中断事件同步/寄存后进 pending；`WumingMemUnit.resp`/`exc` 寄存输出；`memData` 从寄存响应捕获；`GewuFile` 异常/`escape` 输入寄存或握手、计数器 CE/帧/`redirect` 从寄存事件驱动；时间源参数化与已定核 cycle 口径不变 |

## 5. 拆分任务与回归判据

依赖链：规格件（本册） → **016**（PTW） → **017**（Cache） → **018**（其余模块与核接入） → **019**（时序与板上）。016/017/018 同属 `dadao-gewu` 补丁集，单写者串行；019 做综合/板上回归。

<!-- GEWU-SPLIT-BEGIN -->
| 任务 | 依赖 | 范围 | 验收要点 | 可达 FAIL |
| --- | --- | --- | --- | --- |
| 016 PTW 重整 | 规格件（本册） | `GewuWalker`/`GewuTlbAd`/`GewuTlbCmd`/`GewuTlb`/`GewuPtw`：`walkCtx` 寄存、PTE 缓存命中寄存级（仍 2×8 PLRU 只叶子）、walker/A-D `mem.req` 寄存或 Queue、独立 `Decoupled` 请求、TLB 查表寄存边界、响应寄存 | 结构寄存器/Queue 位置与端口有 grep 证明无 `ptbr→walker→cache` 组合直连；`run_arch --cfx 4` 22/22、`--cfx 5` 不回退、Tiny/TinyFPGA 等价；`run.sh`/`--inject` rc=0；记录资源与时序；同步机器状态文档 PTW 章节；不改 sdd/契约 | 可达 FAIL ≥2 路：去掉 walker 出口寄存恢复组合直连 ⇒ 结构/路径断言红或时序重现跨界路径；`flush`→`invalid` ⇒ 用例红；`cp`+md5 还原后绿 |
| 017 Cache 重整 | 016 | `GewuCache`/`GewuCacheArray`/`Refill`/`Writeback`/`Maint`：`s1_req` 寄存 → 阵列/tag 读 → `s2` 比较/响应；`resp` 寄存回核；三引擎各自请求/响应寄存与仲裁；PTW 页表请求口寄存/队列；`memData` 不从 cache/PTW 组合直连 | 结构：s1/s2 寄存器与引擎队列/仲裁位置有 grep 证明无 PTW/cache→core 组合直连；`run_arch --cfx 5`（3 PASS + 1 GAP）与 `--cfx 4` 不回退、arch-cache 全量 RTL、Tiny/TinyFPGA 等价；记录命中拍数、资源与时序；`run.sh`/`--inject` rc=0；同步机器状态文档 Cache 章节；不改 sdd/契约 | 可达 FAIL ≥2 路：tag 比较改用 VA ⇒ 错误命中；`invalidate` 改成 `flush` ⇒ 维护用例红；可选取掉 `s1_req` 寄存 ⇒ 结构断言红；`cp`+md5 还原后绿 |
| 018 其余模块与核接入 | 017 | `GewuFile` 副作用出口寄存/握手（`trapNum`/`syncNum` CE、异常帧、`ip`）；`GewuPmem`/`GewuTime`/`GewuUart`/`GewuBlk`/`GewuLlc` 的 `Decoupled`/`Valid` 边界、输出寄存、中断同步；`WumingMemUnit`/LSU 请求响应寄存、`memData` 来自寄存响应 | 结构：各模块寄存/握手位置与 grep 证明无跨界组合直连；`run_arch --cfx 4/5/32/62/15`、`tdd/inst` 代表集、Tiny/TinyFPGA 等价、gem5/QEMU 不受影响；记录资源与时序；`run.sh`/`--inject` rc=0；同步机器状态文档对应章节；不改 sdd/契约、不改时间源裁定 | 可达 FAIL ≥2 路：去掉 `trapNum` 出口寄存或恢复 `ip` 直连 CE ⇒ 结构/路径断言红；越界不置 `PA_FAULT` 或 `DONE` 不置位 ⇒ 用例红；`cp`+md5 还原后绿 |
| 019 时序与板上回归 | 018 | 重整后 RTL 的 50 MHz 标准流综合/实现；生成 50 MHz bit；在板上跑代表集 `cfx5`、`cfx32`（pmem DMA）、`cfx4`（ptw）、`cfx62`/`cfx15` 及 smon/umon 链（可用时）；回填拍数变化到机器状态/周期文档 | 综合 `EXIT=0`/FLOW_OK（或保留失败记录）、WNS/TNS/失败端点/资源/bit 大小与 md5、两条原最差路径对比；板上新 bit、新 attempt 逐项 PASS/失败现场与签名；拍数变化回填位置；门控 rc=0；不加实现轮次 | 可达 FAIL ≥1 路：板上/综合证据的 bit 与 RTL 不绑定（用旧 bit）⇒ 证据检查红；换新 bit 后绿 |
<!-- GEWU-SPLIT-END -->

## 6. 与 `docs/core-gewu-machine-state.md` 的同步章节清单

下表同时是**与现有 `docs/core-gewu-machine-state.md` 的差异与同步章节清单**：逐行给出该册需要随本次结构重整同步的章节、具体差异/同步点与同步方向；未列的语义结论（寄存器编码、TLB/cache/DMA/时间源口径、三核参数等）不改。同步时逐章改写端口/状态/拍数/对账表，不把本册结构当成新语义。

<!-- GEWU-SYNC-BEGIN -->
| 章节 | 需同步点 | 方向 |
| --- | --- | --- |
| 1.3 不归 Gewu | 保留「Gewu 非流水级 / 不驱 PC 与冲刷」；补一句「内部可有寄存级/队列，不作为核流水级」 | 保留语义，补结构口径 |
| 2.1 公共约定 | 补「跨模块边界全部寄存或 Decoupled/Valid 握手；MCP 与固定拍流水的分层见结构规格」 | 补约定 |
| 2.2 GewuFile | 端口/状态补 `excp`/`escape` 输入寄存或握手、计数器 CE 与帧写从寄存事件提交、`redirect` 寄存输出；读保持组合 | 改端口与状态说明 |
| 2.3 GewuTlb | 查表请求/响应寄存边界，命中输出寄存给 `GewuPtw`；条目/A-D 语义不变 | 改端口与拍型 |
| 2.4 GewuWalker | `start` 捕获 `walkCtx`；PTE 缓存命中有寄存级（仍 2×8 PLRU 只叶子、无 Rocket L2TLB 多级/非叶子）；`mem.req` 寄存/Queue 与 `mem.resp` 寄存；MCP 预算拍数待实现回填 | 改端口、状态与拍数 |
| 2.5 GewuTlbCmd | 命令捕获/扫描索引/`done`/`error` 寄存输出；仍同步完成、内部 MCP | 改端口与拍型 |
| 2.6 GewuPtw 顶层 | 仲裁只发生在寄存请求上；`req`/`cmd` 接受与 `resp`/`cmdDone` 寄存；PTE 读与 A-D 共口待确认 | 改顶层连接说明 |
| 2.7 GewuCache | 改为 `s1_req` 寄存 → 阵列/tag 读 → `s2` 比较/响应；`resp` 寄存回核；命中拍数按实现回填（允许 3→3/4 拍）；保留 VPO 索引/PA tag 与单 outstanding | 改结构、端口与拍数 |
| 2.8 子引擎 | `GewuCacheArray`/`GewuCacheRefill`/`GewuCacheWriteback`/`GewuCacheMaint`/`GewuTlbAd` 各加寄存请求/响应边界；状态列表按实现更新 | 改端口、状态与 MCP |
| 2.9 GewuLlc | 维护端口 `Decoupled`/`Valid` 与寄存 `done`/统计；仍无 cfx、只定义不实现 | 改预留端口口径 |
| 2.10 GewuPmem | 命令输出寄存、`start` 捕获、TL 请求/响应寄存、`busy`/`done`/`error` 寄存；DMA 一致性与 MCP 语义不变 | 改端口与拍型 |
| 2.11 GewuTime | `timeValue` 从计数寄存器输出；tick 源参数化与已定核 cycle 口径（`GewuTimeCoreCycle`，`GewuTimeDivider` 仅备选未启用）不改 | 仅补输出寄存口径 |
| 2.12 GewuUart / GewuBlk / GewuLlc（预留） | 补目标输出寄存、命令握手与中断同步级；本期仍只定义端口/参数，不实现数据面 | 改预留形态说明 |
| 3. 三核参数面 | 参数与目标能力位不变；备注 wuming 单 outstanding 的寄存实现不扩展 MSHR/多 walk | 备注，不改参数表 |
| 6. 访存与 MemUnit | `WumingMemUnit` `req` 寄存、`resp`/`exc` 增加输出寄存；`memData` 从寄存响应捕获；cache 命中拍数按实现回填；stall 到 `resp` 不变 | 改端口、拍数表与实现事实 |
| 8. flush/冲刷术语 | 维护命令仍同步完成（内部可 MCP 多拍）；术语表不改，补一句「缓存/PTW 内部维护为 MCP」 | 补口径 |
| 11.3 RTL 现状对账（机器可读） | 按实现更新模块状态机符号/新寄存器；新模块状态或符号加入对账表 | 改机器可读对账表 |
| 11.4 现状事实 | 增列 `s1_req`/`s2_req`、`walkCtx`、PTE 缓存命中寄存、引擎寄存请求/响应、`resp` 寄存、`excp`/`escape` 寄存提交、`memData` 来自寄存响应等事实 | 增事实行 |
| 13. 讲义大纲（章节级） | 加「Rocket 结构对齐与寄存/MCP 边界」章，并把 PTW/Cache/外设/核接入的断点与同步章节写入讲义 | 扩充讲义大纲 |
<!-- GEWU-SYNC-END -->

## 7. 讲义大纲（章节级）

1. **为什么用 Rocket 的寄存/流水形态作参考**：两条实测最差路径的成因；Gewu 功能边界不变与内部结构重整的界线；Rocket 的 `s1/s2`、`Decoupled`/`Valid`、寄存提交作为参照。
2. **两条实测最差路径与断点方法**：`ptbr_reg → walker → TlbAd → GewuCache → refill → memData_reg` 与 `ip_reg → excp → trapNum CE`；逐跨界点「加哪一拍/哪个寄存器/为什么」；路由占比与切分顺序。
3. **`GewuCache`：两级读/比较/响应与独立引擎**：`s1_req`/`s2`、阵列/tag 读、`resp` 寄存；refill/writeback/maint 各自请求寄存器与仲裁；单 outstanding 与命中拍数取舍。
4. **`GewuPtw`：走查上下文、页表端口与 PTE 缓存**：`walkCtx` 寄存；walker 出口 Queue 与 A-D 独立 `Decoupled` 请求；TLB 查表寄存边界；PTE 缓存 2×8 PLRU 只叶子与寄存级命中；与 Rocket L2TLB 的异同边界。
5. **`GewuFile`：组合读与寄存副作用**：寄存器读译码；异常/`escape` 输入寄存或握手；计数器 CE/帧/`redirect` 提交；异步中断 pending/ack 同步。
6. **外设与时间模块**：`GewuPmem`/`GewuTime`/`GewuUart`/`GewuBlk`/`GewuLlc` 的 `Decoupled`/`Valid`、输出寄存、中断同步；DMA 一致性与时间源（核 cycle）边界。
7. **核侧接入：`WumingMemUnit`/LSU 与 `memData`**：请求/响应全寄存；`memData` 捕获来自寄存响应；`ras/memData` 路径与 `ip` 异常事件边界。
8. **MCP 与固定拍流水口径**：哪些是固定拍（cache 命中、TLB 查表、寄存器读、计数），哪些是 MCP（walk、fill、writeback、maint、A/D 回写、DMA、访存）；同步完成维护命令的内部多拍边界；与既有规格/实现的差异。
9. **拆分实施与回归判据**：PTW（016）→ Cache（017）→ 其余模块与核接入（018）→ 时序与板上（019）；每件验收、回归集与可达 FAIL。
10. **验证、对账与证据**：模块覆盖/断点/同步/拆分对账；反例注入与 `cp`+md5 还原；门控与拍数回填。
11. **待裁定与风险**：Cache 两级 vs 只加边界；PTW 页表请求队列共用形态；寄存边界带来的拍数与资源代价。

## 8. 待用户确认（继承与新增）

1. **GewuCache 流水形态（规格待裁定）**：是否引入与 Rocket 相同的两级 `s1/s2` 流水，还是只加请求/响应寄存边界（wuming 单 outstanding 下不出多请求）。本册默认按 Rocket 两级形态设计；只加边界可少 0–1 拍命中延迟，但跨模块组合锥的切断深度较浅。需用户确认后由 017 落地。
2. **GewuPtw 的 PTE 读 / A-D 是否共用 GewuCache 同一请求队列（规格待裁定）**：Rocket PTW 经 `HellaCache` 同口；本册默认 walker 与 A-D 各自独立 `Decoupled` 请求、在 `GewuPtw` 仲裁后共用 `GewuCache.ptw` 寄存请求口。若要求两条独立队列，需增加 cache 侧第二请求寄存器/仲裁级。
3. **结构重整的拍数后果（需确认，非语义变更）**：cache 命中从固定 3 拍可能变为 3–4 拍（由实现实测）；PTW walk、TLB 查表、A-D 回写、维护命令、`WumingMemUnit` 访问与异常/`escape` 入口分别增加寄存边界拍数。请确认接受这些延迟以换取跨模块路径切断与 50 MHz 收敛；本册不改变 `docs/core-gewu-machine-state.md` 的既有语义口径与已定时间源口径（核 cycle）。
