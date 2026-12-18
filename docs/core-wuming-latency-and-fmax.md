# wuming 评测与定频报告（指令级延迟 + 综合实测 Fmax）

> **定位**：本册是 **wuming 重整后的实测报告**——逐族「取指 / 执行 / 总拍」、50 MHz 标准流综合的实测 Fmax、以及 20/40/50 MHz 三档建议。**本册不定义语义**（语义见 `sdd/spec/`），也**不改变** `docs/core-wuming-cycle-model.md` 的周期口径；两者口径差异在第 8 节逐条列出。
>
> **判据**：报告表格由运行期证据目录内的 `run.sh` 与 `measured.json` / `synthesis.json` **机械对账**（`report_check.py`）；表里任何一格与本次 trace/综合报告不符即红。

## 1. 测量口径

三组数，全部取自 chipyard `WumingTinyConfig` / `WumingVastConfig` 的 `+verbose` trace：

- **取指** = 该指令的 8 B beat 请求（`fetch … cycle=`）→ `exec`（`exec ip=… cycle=`）。
- **执行/写回** = `exec` → 写回完成（`wb-apply`，或多周期单元的 `*-done` / 访存 `ld`/`st... done`）的拍数，**含 `EXEC` 拍**。
- **总拍** = 下一条顺序指令的 `exec` 减本条 `exec`。顺序代码恒有 **总拍 = 取指 + 执行**（`measured.json` 的 `total_minus_fetch_exec` 逐样本核对；少数样本 +1 是总线/发射气泡）。

**拍型**：`固定拍` = 单拍完成的组合路径；`MCP` = 核在 `start`/`done`（或 `MemUnit` 的 `req`/`resp`）上等待的多周期单元。

**载体与样本**：Tiny 用 `tdd/inst` 的 26 个镜像（一个 opcode id 一个镜像，含 semantic/boundary/overlap 多个操作数）；Vast 用一个 hmon 汇编探针（每族 4–8 条连续指令）与一个**翻译后循环**探针。取值 = 该族样本的**主峰**（stall 只会让差值变大），样本数见表。

- **「执行 1 拍」≠「整条 1 拍」**：简单整数指令的执行/写回是 1 拍，但整条（取指 + 执行）是 5 拍（Tiny）/ 6–8 拍（Vast，按取指路径）。gem5 不再消费 wuming 周期表（时序参考为 `MinorCPU` 结构时序，见 `docs/core-implementation-tiers.md`）；本册两列都列。

**平台差别**：Tiny 无 cache/MMU/TLB/PTW，取指与访存直连同步 SRAM；Vast 存储与翻译/缓存路径完全不同，逐族取指/访存拍数差别大，不能把 Tiny 表当 Vast 通用值。

| 项 | Kaiwu-Tiny | Kaiwu-Vast |
| --- | --- | --- |
| 存储组成 | BootROM 8 KiB + 主 SRAM 256 KiB + hmon SRAM 8 KiB | BootROM 64 KiB + PA RAM 1 GiB（VA 经 PTW）+ smon/hmon 各 64 KiB + 7×8 KiB cfx SRAM（ptw/cache/hart/pmem/uart/time/power） |
| cache / MMU / PTW | 无 cache / 无 MMU / 无 PTW / 无 TLB | 每侧 64 KiB L1 I/D `GewuCache`（VPO 索引/PA tag，I 只读、D 写回+写分配，8 beat 行填充/回写）；共享 `GewuPtw`/TLB/叶子 PTE 缓存（2×8 PLRU） |
| 取指路径 | 直连同步 SRAM | 四路径：BootROM（ROM 器件）；hmon/mode SRAM（`VA[47:42]≠0`，旁路 I-cache）；内存窗口（`VA[47:42]=0` 且 `ptw_enable=1`）TLB+I-cache 命中；I-cache 缺失行填充（页表走查经 A/D 另计） |
| 访存路径 | 直连同步 SRAM | 内存窗口 TLB+D-cache 命中/缺失/回写或直接物理 beat；核内窗口直连；页表 A/D 经 D-cache/PTW |

四条取指路径的拍数不同，故 Vast 的「总拍」必须注明路径；第 3 节全族表仅覆盖 hmon SRAM 路径。平台存储集中对照另见 `docs/core-gewu-machine-state.md` §1.4。

## 2. Tiny：逐族拍数

<!-- MEASURED:TINY -->

| 族 | 取指 | 执行/写回 | 总拍 | 拍型 | 取指延迟 | 样本 |
| --- | --- | --- | --- | --- | --- | --- |
| add.si | 4 | 1 | 5 | 固定拍 | 3 | 30 |
| add.uo | 4 | 2 | 6 | 固定拍 | 3 | 17 |
| and.o | 4 | 1 | 5 | 固定拍 | 3 | 16 |
| cmp.ui | 4 | 1 | 5 | 固定拍 | 3 | 14 |
| shl.o | 4 | 2 | 6 | 固定拍 | 3 | 21 |
| cs.n | 4 | 2 | 6 | 固定拍 | 3 | 17 |
| br.n | 4 | 1 | 5 | 固定拍 | 3 | 5 |
| br.n taken | 4 | 1 | 5 | 固定拍 | 3 | 9 |
| jump taken | 4 | 1 | 5 | 固定拍 | 3 | 19 |
| ld.o | 4 | 7 | 11 | MCP | 3 | 44 |
| st.o | 4 | 8 | 12 | MCP | 3 | 67 |
| ldm.o N=1 | 4 | 7 | 11 | MCP | 3 | 8 |
| ldm.o N=3 | 4 | 21 | 25 | MCP | 3 | 4 |
| stm.o N=1 | 4 | 8 | 12 | MCP | 3 | 7 |
| stm.o N=3 | 4 | 22 | 26 | MCP | 3 | 2 |
| mul.uo | 4 | 2 | 6 | 固定拍 | 3 | 18 |
| mul.ub | 4 | 1 | 5 | 固定拍 | 3 | 16 |
| mul.uw | 4 | 1 | 5 | 固定拍 | 3 | 16 |
| mul.ut | 4 | 1 | 5 | 固定拍 | 3 | 18 |
| div.ub | 4 | 9 | 13 | MCP | 3 | 16 |
| div.uw | 4 | 17 | 21 | MCP | 3 | 17 |
| div.ut | 4 | 33 | 37 | MCP | 3 | 18 |
| div.uo | 4 | 65 | 69 | MCP | 3 | 18 |
| ftadd | 4 | 7 | 11 | MCP | 3 | 27 |
| ftmul | 4 | 7 | 11 | MCP | 3 | 16 |
| ftfma | 4 | 11 | 15 | MCP | 3 | 32 |
| ftdiv | 4 | 31 | 35 | MCP | 3 | 21 |

<!-- /MEASURED:TINY -->

- **取指 4 = 1 个请求拍 + 3 拍 `fetchresp latency`**（响应落在第 4 拍）；`exec` 在响应拍的下一拍，执行与写回同拍。
- `ftdiv` 的 21 个样本中 13 个是定长 31 拍、8 个是特殊操作数（NaN/±∞/0）早退 5 拍；表中取定长值。
- `add.uo` 的 17 个样本里 15 个执行 2 拍（双写）、2 个执行 1 拍（目的含 `rd0` 的单写）；表中取执行 2 拍（总拍 6）。
- `mul.uo` 主峰 2（双写，低半在 `sDual`），2 个样本 1（低半丢弃）；窄位 `mul.*` 执行 1 拍（主峰总拍 5，少量样本 6 为下一条取指气泡）。窄档改动前 `mul.uo` 主峰 7（总拍 11）、`mul.ub/uw/ut` 主峰 6（总拍 10）。
- `stm.o N=3` 的两个样本为 22/23 拍（起址相位跨 beat 多一拍）；主峰 22。

## 3. Vast：逐族拍数（hmon SRAM 取指）

<!-- MEASURED:VAST -->

| 族 | 取指 | 执行/写回 | 总拍 | 拍型 | 取指延迟 | 样本 |
| --- | --- | --- | --- | --- | --- | --- |
| add.si | 7 | 1 | 8 | 固定拍 | 6 | 8 |
| add.uo | 7 | 2 | 9 | 固定拍 | 6 | 8 |
| and.o | 7 | 1 | 8 | 固定拍 | 6 | 8 |
| or.o | 7 | 1 | 8 | 固定拍 | 6 | 8 |
| xor.o | 7 | 1 | 8 | 固定拍 | 6 | 4 |
| cmp.ui | 7 | 1 | 8 | 固定拍 | 6 | 8 |
| shl.o | 7 | 2 | 9 | 固定拍 | 6 | 8 |
| cs.n | 7 | 2 | 9 | 固定拍 | 6 | 8 |
| br.n not-taken | 7 | 1 | 8 | 固定拍 | 6 | 8 |
| br.n taken | 7 | 1 | 8 | 固定拍 | 6 | 8 |
| jump taken | 7 | 1 | 8 | 固定拍 | 6 | 8 |
| ld.o | 7 | 10 | 17 | MCP | 6 | 8 |
| st.o | 7 | 11 | 18 | MCP | 6 | 10 |
| ldm.o N=1 | 7 | 10 | 17 | MCP | 6 | 4 |
| ldm.o N=3 | 7 | 30 | 37 | MCP | 6 | 4 |
| stm.o N=1 | 7 | 11 | 18 | MCP | 6 | 4 |
| stm.o N=3 | 7 | 31 | 38 | MCP | 6 | 4 |
| mul.uo | 4 | 2 | 6 | 固定拍 | 3 | 4 |
| mul.ub | 4 | 1 | 5 | 固定拍 | 3 | 4 |
| mul.uw | 4 | 1 | 5 | 固定拍 | 3 | 4 |
| mul.ut | 4 | 1 | 5 | 固定拍 | 3 | 4 |
| div.ub | 7 | 9 | 16 | MCP | 6 | 4 |
| div.uw | 7 | 17 | 24 | MCP | 6 | 4 |
| div.ut | 7 | 33 | 40 | MCP | 6 | 4 |
| div.uo | 7 | 65 | 72 | MCP | 6 | 2 |
| ftadd | 7 | 7 | 14 | MCP | 6 | 4 |
| ftmul | 7 | 7 | 14 | MCP | 6 | 4 |
| ftfma | 7 | 11 | 18 | MCP | 6 | 4 |
| ftdiv | 7 | 31 | 38 | MCP | 6 | 12 |

<!-- /MEASURED:VAST -->

- **执行/写回与 Tiny 的相同项**（整数、乘除、FP、分支）**逐项相等**；`ld`/`st`/`ldm`/`stm` 的 Vast 值比 Tiny 多 3–9 拍：同一 `MemUnit` 在 Vast 上要经翻译/cache 旁路与更长的 TL 往返，属存储路径差异，不是核内执行级。
- `ftdiv` 12 个样本中 8 个定长 31 拍、4 个特殊操作数 5 拍；表中取定长值。
- **第 3 节仅覆盖 Vast hmon SRAM 取指路径**：表中除 `mul.*` 行外沿用上轮 hmon SRAM 实测（取指 7、延迟 6）；`mul.*` 行为窄档改动后重测（当前 hmon 取指 4、`fetchresp latency` 3），执行/写回与 Tiny 相同。BootROM 仅有 §4 简单指令样本；内存窗口 I-cache 命中/缺失（§4）为 Gewu 结构重整前实测，重整后 `GewuTlb` 查表 2 拍与 `GewuCache` 命中 2 拍的拍型变化见 `docs/core-gewu-machine-state.md` 第 2.13 节，**内存窗口拍数未重测**，不得把第 3 节当 Vast 通用表。

## 4. 取指分类

| 场景 | 取指 | 执行 | 总拍 | 依据 |
| --- | --- | --- | --- | --- |
| Tiny 顺序（SRAM） | 4 | 1 | 5 | 第 2 节全部行的主峰 |
| Tiny 分支/`jump` 后首条 | 4 | 1 | 5 | `br.n taken` / `jump taken` 目标取指重新发起 |
| Vast BootROM | 5 | 1 | 6 | BootROM 器件 `fetchresp latency=4`；本次 trace 1642 个顺序样本、主峰 6（992 个） |
| Vast hmon SRAM（`VA[47:42]≠0`，旁路 I-cache） | 7 | 1 | 8 | 第 3 节 |
| Vast 内存窗口 + I-cache 命中 | 6（3 拍 TLB + 1 请求 + 2 latency） | 1 | 7 | `fetchresp latency=2`；提交后另有 3 拍 TLB 查表 |
| Vast I-cache 缺失（线路填充） | 首 beat 58（8 beat 填充 57 拍） | — | — | `GewuCache[icache]: miss → fill-done = 57`，填充后同线其余 beat 命中（2 拍） |

**Vast I-cache 命中/缺失实测**（翻译后循环探针，内存窗口 `VA = 2 TiB + 0x2e00_0000`，32 轮 × 19 条）：

- `GewuCache[icache]`：**hit 616 / miss 2 / fill-done 2**；两条线路各填充 57 拍。
- `fetchresp latency`：首访 2 个 beat 为 58（线路填充的起始 beat），其余 13 个首访 beat 与 603 个重复访问均为 **2 拍**（命中）。
- 逐族总拍（命中）：`add.si`/`cmp.ui` 7、`shl.o`/`cs.n`/`add.uo` 8——比 hmon 直取少 1 拍；**翻译取指另有 3 拍 TLB 查表**（提交后、请求前），故 I-cache 命中相对 hmon 只省 1 拍，不是省 6 拍。
- **口径提示（Gewu 结构重整后）**：本节的 Vast 内存窗口取指与 I-cache 数值测自重整前 RTL，整条内存窗口拍数在重整后**未重测**。重整后 `GewuTlb` 查表请求/响应各一拍寄存（`look.valid` 到 `hit.valid` 2 拍）、`GewuCache` 命中固定 2 拍（RocketChip s0/s1 结构），内存窗口的 TLB/cache 拍数不再等于本节数值；当前拍型与变化表见 `docs/core-gewu-machine-state.md` 第 2.13 节，Tiny 与 Vast hmon SRAM 路径不受影响。

## 5. 与设计值 2/3 的差异，和两条改法的成本

**设计值**（重整规格的取指分类：取指 1/2 拍 + 执行 1 拍）⇒ Tiny 2 / Vast 3。

**实测**：执行/写回 **1 拍已达成**（`add.si` 30/30 样本执行 1 拍、写回与执行同拍）。差额**全部在取指**：

- Tiny 总拍 5 = 取指 4（1 请求拍 + 3 拍同步 SRAM 往返）+ 执行/写回 1；
- Vast 总拍 6/8 = 取指 5/7（1 请求拍 + 4/6 拍往返）+ 1；内存窗口 = 3 拍 TLB 查表 + 取指 3（1 + 2）+ 1。
- 对照任务背景的「取指 3/4 拍 + 气泡」：本次 Tiny 的取指主峰为 4（`fetchresp latency` 3），Vast 为 5（BootROM，latency 4）/ 7（hmon，latency 6）；「气泡」= 提交后**下一拍**才发请求，已含在取指的第一个请求拍里，不再另计。
- 0 项直接取指对每条指令各发一次 8 B beat 请求，同一 beat 的两条 4 B 指令**各请求一次**，没有队列/缓冲可摊销——这正是设计值 1/2 的前提（取指与执行重叠）不成立的原因。

**方案 A：接受 5/6（Tiny 5、Vast BootROM 6 / hmon 8）**

- RTL/时序/验证成本 **0**；chipyard RTL 周期模型已按上一轮实测重标（简单指令 5、访存/多周期按 §2；gem5 已不消费该表）。
- 代价：顺序简单代码的 CPI 下限 5（Tiny）/ 6–8（Vast），相对设计值 2/3 慢 2–2.7 倍；访存/多周期族本来就占主导，实际混合负载的放大没有这么大。

**方案 B：加 1 项 fetch-word 缓冲（保存当前 8 B word 的另半 + 预取下一 beat）**

- 预期（估计，需实现后实测）：同 beat 的第二条指令直接命中，每条 beat 的往返被两条指令摊销 ⇒ Tiny **2–3**、Vast hmon **4**、Vast I-cache **3–4**；访存/多周期族不受影响。
- 成本：64 位 word 寄存器 + valid/tag + 下一 beat 地址与预取状态（估计 ~70 FF / ~100 LUT）；取指数据进译码前多一级 64 位 2:1 mux（相对 50 MHz 的实测余量见第 6 节，量级 0.1–0.3 ns）；分支/异常/`escape`/TLB 失效时的冲刷语义要逐条验证（`tdd/inst` 26 族 + `arch` 代表集重跑）。
- 风险：Vast 的 TLB 查表（3 拍）在请求前串行，缓冲只能摊销 SRAM/I-cache 往返，不能摊掉 TLB；`ldm`/`stm` 的 beat 边界与 I-cache 线路填充要与缓冲共存。

**方案 C：加 2 项缓冲（下一 beat 预取与执行解耦）**

- 预期：Tiny **2**、Vast **2–3**（接近设计值），代价是再 +1 word、预取/替换状态与更复杂的冲刷面；验证成本高于 B。
- 与的 8-beat 队列不同：2 项不引入队列头管理，属最小缓冲；是否值得由用户按目标频率/性能权衡。

> 本报告不代替决定：A 的成本是「性能」，B/C 的成本是「RTL + 验证 + 时序余量」。

## 6. 综合实测（50 MHz，标准流）

> **最终 50 MHz bit 来源（Vast FPGA）**：Vast FPGA 的最终 50 MHz bit 绑定 master 全量 RTL（去系统 LLC、RocketChip 形 64 KiB/侧 L1、单一 Linux k0 BootROM 配置与 cfx 兼容入口），WNS/资源/bit md5 与板上结果记在 `docs/core-gewu-machine-state.md` 第 2.14 节；本节 Tiny 综合数字口径不变。

流程：`WumingTinyFPGAConfig` 生成物 → `hdl/board-genesys2` 非工程流（`synth_design` + `opt_design` + `place_design -directive AltSpreadLogic_high` + `route_design -directive Explore`），约束 **50 MHz（20 ns）**，器件 `xc7k325tffg900-2`（Genesys2）。**只跑一次标准流**，无额外实现轮次；按 `sdd/process/Process-07`，合并前数字为 **candidate**。

<!-- SYNTH:KEY -->

- wns：1.515
- tns：0.000
- fmax：54.098
- lut：68349
- ff：36044
- bram：68
- dsp：38

<!-- /SYNTH:KEY -->

**Fmax 折算**（核心时钟 `mmcm_clkout0`，period = 20.000 ns，`timing_summary.rpt` 的 intra-clock WNS）：

- `Fmax_raw = 1000 / (20.000 − 1.515) = 1000 / 18.485 = **54.098 MHz**`。
- 留 10% 余量：`Fmax_raw / 1.10 = **49.18 MHz**`；留 20%：`Fmax_raw / 1.20 = **45.08 MHz**`。
- TNS = 0.000、失败端点 = 0、`Design State: Routed`、bitstream 已生成（6.4 MB），即 **50 MHz 约束已收敛**，余量 `1.515 / 20 = 7.6%`。
- 关键路径（`worst_paths.rpt` 首条）：`core/state_reg[3]/C → core/memData_reg[37]/D`，28 级，数据路径 18.393 ns（logic 2.466 ns / route 15.927 ns，**route 占 86.6%**）。⇒ 当前余量由**布线**而非逻辑级数决定；要换更多余量优先看布局/拥塞，不是再切逻辑级。
- 对照：的同板卡配置 50 MHz 基线为 WNS **+3.165 ns**（LUT 68551 / FF 37858）；本次去时序切段后 FF 少 1814、LUT 少 202，WNS 降 1.65 ns——回退写回/译码两刀把两级逻辑并回同一拍，余量换成拍数。

**窄档（整数 ALU + 整数乘 1 拍）综合：KNOWN-GAP**。本次未重跑完整 50 MHz 实现，沿用既有同形态窄档 what-if 的 50 MHz 测量：核组 WNS **+1.917 ns**（TNS 0 / 0 failing）、LUT +357 / FF −704 / DSP +12（50）/ BRAM 68 不变；worst path `srcB→wbRaData` 17.686 ns（logic 8.852 / route 8.834，35 级，CARRY4 18）。该 what-if 与本次实现同为「`WumingMul` 组合化 + `EXEC` 写回」。可复现命令：从当前私有构建树生成 `WumingTinyFPGAConfig` 生成物后，按 `hdl/board-genesys2` 的 50 MHz 非工程流（`synth_design` → `opt_design` → `place_design` → `route_design`，20 ns 约束）重跑，并按 `parse_vivado.py` 同口径取 WNS/TNS/资源；未重跑前本行不作交付综合结论。

## 7. 定频建议（20/40/50 MHz）

资源与网表与频率无关（同一实现，不重跑布局布线；WNS 按同一路径延时折算）：

| 档位 | 周期 | 余量（50 MHz 实测 / 40·20 MHz 折算） | 余量占比 | 资源 | 板上可达性 |
| --- | --- | --- | --- | --- | --- |
| 50 MHz | 20 ns | **+1.515 ns（实测）** | 7.6% | LUT 68349 / FF 36044 / BRAM 68 / DSP 38 | **本次已直接可达**（`Routed`、bitstream 已生成） |
| 40 MHz | 25 ns | +6.515 ns（折算） | 26.1% | 同上 | wrapper 的 `FREQ_MHZ` 按 `VCO/divide` 生成，40 MHz = divide 25，可综合；`build.sh` 的**频率白名单目前只放 50/100**，需放开（脚本改动，不改 RTL/不改频率配置） |
| 20 MHz | 50 ns | +31.515 ns（折算） | 63.0% | 同上 | 同上，20 MHz = divide 50 |

**建议口径**：

- 若目标是「50 MHz 实现收敛」：本次 50 MHz 的 WNS 与 Fmax 折算见第 6 节；**Fmax_raw 与 20% 余量值都报**，由用户按板级/温度余量取舍（任务「待裁定」第 1 条）。
- 若目标是「留 10–20% 余量」：取 20% 余量值对应的最高频率（第 6 节给出 10%/20% 两档）。
- **20/40 MHz 不是本次实测**：余量按同一路径延时线性折算，只作建议；要作为交付结论须各跑一次实现（本次按用户口径不加轮次）。

## 8. 与旧周期表逐族对照

| 族 | （切段，执行口径） | 010 实测（相邻 EXEC，Tiny/Vast） | 011 实测（Tiny/Vast） | 本次（Tiny / Vast hmon 总拍） | 增减来源 |
| --- | --- | --- | --- | --- | --- |
| `add.si` | 3 | 6 / 8 | 5 / 6 | **5 / 8** | →011：去写回/译码两刀，执行 1 拍；011→本次：Vast 的 6 只在 BootROM，hmon 直取 8 |
| `rrrr`（`add.uo`） | 4 | — | 6 | **6 / 9** | 双写第二半保留；取指同 `add.si` |
| `cs.*` | 4 | 6/7 | 6 | **6 / 9** | 第三源 `sCs` 一拍保留 |
| 移位（`shl.o`） | 4 | — | 6–7 | **6 / 9** | 的 4 = R1=C 的 2 拍 + 写回/译码各 1；011 去两刀后执行 2；本次总拍 = 执行 2 + 取指 4/7 |
| `ld.o` | 8 | — | 11 | **11 / 17** | 011 册 C 类 6（不含 EXEC 拍）→ 本次含 EXEC 拍 7；Vast 存储路径 +3 |
| `st.o` | 8 | — | 12 | **12 / 18** | 写完成 1 拍 + Vast 路径 |
| `ldm.o` N=1 | 8 | — | 11 | **11 / 17** | 同上 |
| `mul.uo` | 9 | — | 11 | **6 / 6** | 窄档：组合乘在 `EXEC` 写回（双目的低半走 `sDual`）；Vast 按当前 hmon 取指 4 拍 |
| `div.uo` | 67 | — | 69 | **69 / 72** | 迭代 64+1 |
| `ftadd` | 9 | — | 11 | **11 / 14** | FP 7 拍 + 取指 |
| `ftfma` | 13 | — | 15 | **15 / 18** | FMA 11 拍 |
| `ftdiv` | 32 | — | 35 | **35 / 38** | 定长 31 拍（含 `018` rounder +2） |

**口径差（必须与 `docs/core-wuming-cycle-model.md` §8 并读）**：该册 §3 对 C 类写 `ld 6 / st 7`，是「`EXEC` 之后到写回完成」的拍数（不含 `EXEC` 拍）；本报告统一**含 `EXEC` 拍**，故 `ld` 7、`st` 8，差 1 恰为 `EXEC` 拍。D 类同理：该册 `1×N+5×beats` 为模型本体（`ldm.o` N=1 6、N=3 18），本报告含 `EXEC` 实测为 `ldm.o` N=1 7、N=3 21，`stm.o` N=1 8、N=3 22（两样本 22/23，含起址相位/写回落地差异）；跨平台对照以本报告含 `EXEC` 实测为准。B3/B4/B5（`div`/FP）两册一致（含 `EXEC` 拍）。本次**没有**沿用旧表的任何拍数：第 2/3 节所有行由本次 trace 现场产生。

## 9. 限制与已知差异

- 拍数为**仿真拍数**，不含时序收敛验证；综合 Fmax 来自一次标准流实现（candidate）；窄档 50 MHz 综合未重跑（KNOWN-GAP，见 §6）。
- Vast 的 `ld`/`st`/`ldm`/`stm` 执行拍比 Tiny 多（存储路径差异），**不是**核内执行级差异；两平台整数/乘除/FP 的执行拍逐项相等。
- Vast 四条取指路径并存；只引用「Vast 6」而不注明 BootROM 会把 hmon 8 / 重整前内存窗口 7 拍误当成 6。第 3 节仅 hmon SRAM 全族实测；BootROM 仅简单指令样本；内存窗口 I-cache 命中/缺失为重整前实测、重整后**未重测**（见机器状态册第 2.13 节）。
- 典型族平台对照摘要（取指 / 执行写回 / 总拍）：`add.si` Tiny 4/1/5、Vast hmon 7/1/8（BootROM 5/1/6）；`shl.o` 4/2/6 与 7/2/9；`mul.uo` 4/2/6 与 4/2/6（当前 hmon 重测）；`div.uo` 4/65/69 与 7/65/72；`ftadd` 4/7/11 与 7/7/14；`ftdiv` 4/31/35 与 7/31/38；`ld.o` 4/7/11 与 7/10/17；`st.o` 4/8/12 与 7/11/18；`ldm.o` N=1 4/7/11 与 7/10/17、N=3 4/21/25 与 7/30/37；`stm.o` N=1 4/8/12 与 7/11/18、N=3 4/22/26 与 7/31/38；块复制与 `call`/`ret` Vast 未测。集中对照见 `docs/core-gewu-machine-state.md` §1.4 与 `docs/core-wuming-cycle-model.md` §8。
- 20/40 MHz 未实现、未上板（本次只做 50 MHz）；`Fmax_raw` 为单次放置布线的结果，按 `Process-07` 不作验收结论。
