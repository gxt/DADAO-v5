# ADR-0069: wuqing 顺序流水线微架构（参考 Rocket + Gewu 边界）

**状态**：Accepted（2026-12-10；D1–D5 全确认）
**日期**：2026-12-08
**关联**：`ADR-0068`（gem5 Minor 接入，D7 已确认 Minor/wuqing 共享规格）；`ADR-0053`（Gewu = cfx 寄存器堆，D1–D7）；`docs/core-implementation-tiers.md §2`（`dadao-wuqing` 顺序流水线 / 单发射）；`m21-chipyard-024`（wuqing 规格任务）。
**范围**：M21 的 **rtl-wuqing 线**（首期只面向 Tiny，无 cache/MMU——用户 2026-12-08 裁定）。

## Context（背景）

M21 两条线：gem5 Minor（结构时序参考）与 rtl-wuqing（真实 RTL 流水线）。`dadao-wuqing` 尚无 RTL（`core-implementation-tiers.md §2`），本 ADR 定其微架构口径。用户 2026-12-08 已拍板两条：① **Minor 与 wuqing = 共享规格 + 各自实现 + 比值对时序**；② **rtl-wuqing 参考 Rocket 流水线**（只结构参考，不复制代码）。

## Decision（决策）

- **D1 共享规格（已确认 2026-12-08；**2026-12-14 修订**）**：一份微架构规格同时约束 **Minor 配置**（gem5 参数）与 **wuqing RTL**（chipyard 参数），参数同源：**功能段数 / 发射宽度 / 旁路 / scoreboard / 分支惩罚 / SRAM 延迟 / 多周期单元延迟**。功能 golden = wuming RTL；Minor 只作结构时序参考，不承诺逐拍一致；最后比较每指令/每循环拍数的**比值与分布**，不设逐拍相等阈值。承载：`ADR-0068` D7 + `m21-chipyard-024` 的「与 Minor 参数同源表」。**2026-12-14 修订**：wuqing 按 Rocket 结构重整后，**拍数/周期（S5–S7、S12–S18）按新结构实测重新标定**，重标前标「待重标」、不得以旧值作门控通过依据；`sdd/data` 契约现场同值项 S8（SRAM 延迟 4）/S10（beat 宽度 8）同值同源保持；**S9/S11 判不同源（未对齐登记）**：Rocket `Frontend.scala` 没有 `fetch_beats`/`xbar_latency` 这两个核内参数；现场契约 `sdd/data/wuming-cycles.yaml` 的 `xbar_latency=2` 属 gem5 Minor `NoncoherentXBar` 的内存系统建模（wuqing RTL 未使用该值）、`fetch_beats=1` 属 wuming 去切段后直接取指口径，wuqing 用自身 outstanding fetch slot 结构参数 `fetchBeats`（`require>=2`，当前 8）；S9/S11 不作门控通过依据。
- **D2 流水线结构（参考 Rocket，已确认 2026-12-10；**2026-12-14 修订**）**：Rocket 式五功能段 **`Frontend（s0/s1/s2 + fq）→ IBuf → ID → EX → MEM → WB`**；ID **单拍**（取消 `idSecondCycle`/ID1-ID2）；所有指令经 `EX→MEM→WB` 寄存边界；`cs.*`/FMA 第三源采用 **ID 显式第三源读拍**（stall 1 拍，删除 `second` 重放，不扩读口）；三档前推 `EX/MEM/WB→ID` + 显式 `id_ex`/`id_mem`/`id_wb` 冒险 + scoreboard 置位在 WB；立即数生成在 EX（ILLI 合法性 ID 用指令位/指令字段判）；控制转移 EX 算、**MEM 重定向**；异常检测在 ID/EX/MEM/WB、**提交在 WB**；`wbq` 只作 WB 写口缓冲（提交点 WB）；MDU 统一写回队列 + WB 单一退休点；所有 Gewu 架构写（`trap`/`escape` 帧、`cfx2rc`）与异常提交统一到 WB（MEM 只检测传递），`cfx2rd` 读在 ID/EX（核已寄存 `addr` 同拍组合读，结果捕获到核寄存器）；RAS 保持架构状态（ID 读、EX 判、WB 更新，不做预测 RAS）；异步中断只在指令边界进入、不 flush/abort wbq。初版**关分支预测器**、**单发射宽度 1**（参数化，可扩多发射）。细节以 `docs/core-wuqing-microarch.md` §1/§2/§5 为准。
- **D3 Gewu 功能边界（按 `ADR-0053` D1–D7；2026-12-10 确认，**2026-12-12 修订**，**2026-12-14 修订**，**2026-12-15 修订**）**：**Gewu = cfx 寄存器堆 + 机器控制状态 + 判权/帧/escape/power/hmon + redirect 请求**，**非流水级**；机器状态包括 TLB 与维护、I/D cache 阵列与维护、系统 LLC sideband、pmem/blk DMA 与物理主口、时间基状态与接口（`GewuTime`，tick 源参数化）、外设寄存器/中断面。这些模块**物理实例化在 tile 内**、数据通路直连核；外设经各自总线端口。**核 = PC/取指/译码/执行/访存/写回/退休 + 四组寄存器 + RAS + FCSR + 冒险/冲刷**，译码留在核内；Gewu 不驱 PC/flush（`ADR-0053` D4）。核只发查表/访问/维护事件，收命中/完成/异常/重定向。**2026-12-14 修订**：**Gewu 架构写（`trap`/`escape` 帧、`cfx2rc`）与异常提交统一在 WB**，`cfx2rd` 读在 ID/EX；Gewu 内部按 M22 Gewu 结构重整（Rocket 对齐）执行，wuqing 不重复修改 Gewu。**2026-12-15 修订（用户裁定：Gewu 为多设计共用模块，对外接口简单一致、内部以 MCP/寄存为主，借鉴 RocketChip；现有 wuming 设计已跑通）**：wuqing 与 wuming 复用同一份 `dadao-gewu` 的 `GewuFile` 接口，不单为 wuqing 造私有 wrapper/接口；① `GewuFile` 读保持**组合读**（核已寄存 `addr.ha/cg/rc` → 同拍 `rdata`/`readOk`/`writeOk`/`permDenied`，结果捕获到核寄存器），写 `wEn`/`wdata` 为提交拍输入；长路径与内部操作由 Gewu 内部 MCP/寄存承担；② 单 `addr` 端口分级仲裁（ID/EX 的 cfx 读、WB 的 `cfx2rc`/异常/`escape` 写），核侧同拍冲突 stall/排序，不新增 Gewu 端口；③ `excp`/`escape` 输入经 Gewu 寄存提交，`redirect.valid/target/cause` 寄存输出，核在 WB 提交点发事件脉冲后进入 holding/等待状态（照 wuming `sRedir`），以 `gewu.io.redirect.valid` 为重定向输出，不在核内自算向量/帧；④ `intr.valid`（源 pending/mask 过滤后的寄存输出）/`intr.ack`/`intr.vector`/`intr.causeIp` 协议：核在指令边界满足 wbq 排空不变量后 ack/重定向，入口帧 ack 后一拍提交，源 pending 仅软件 ack 清；`swym`/边界不变量不变。保留：Gewu 非流水级、Gewu 架构写/异常在 WB 提交、长路径不跨模块组合直通、内部 MCP/寄存。
- **D4 频率（已确认 2026-12-10；**2026-12-14 修订**）**：**100 MHz 不作目标**；**50 MHz 也不是可接受的退化目标**（不得靠降频掩盖长路径）；**频率实测只作记录**，不作目标/降档判据。结构判据 = **跨模块/长组合锥一律寄存边界或 MCP**；Gewu 侧接口按复用接口分层（组合读终点核寄存器 + 寄存提交/输出 + 内部 MCP/寄存）对齐。旧保 50/冲 100 MHz 口径及 M19/WNS 数值仅作历史记录（见 `docs/core-wuqing-microarch.md` §6.4），不作本 ADR 目标。
- **D5 首期范围（已确认 2026-12-10）**：**wuqing 首期只面向 Tiny，无 cache/MMU**；SRAM 主存（8 KiB BootROM + 256 KiB SRAM + 8 KiB hmon，`contracts/machine.yaml`）。**含 FPU**（`rf` 组与 FP 运算单元，wuming 已实现）。

## Rationale（理由）

- **为什么参考 Rocket**：Rocket 是 chipyard 生态内成熟的顺序 5 级流水线（Sodor 血统），`core-implementation-tiers.md §2` 已点名「结构溯源：DADAO 参考实现的 5 级核（Sodor 血统，仅结构参考，不复制代码）」；借用其已收敛的流水线划分与冒险/旁路结构，避免重新设计一遍经典 5 级流水线。
- **为什么 Minor 与 wuqing 共享规格**：两条线各自对齐 wuming 后再互比，若参数不同源，比值对时序就失去可比性（`ADR-0068` D7）；同源规格让「Minor 结构时序 vs wuqing RTL」的比值能归因到微架构差异而非参数漂移。
- **为什么 Gewu 不驱 PC/flush**：`ADR-0053` D4 已定重定向责任归 core，防止组合环/双驱动；wuqing 同样遵守。
- **为什么译码留在核内**：`ADR-0053` D7 已定 decoder 不搬进 Gewu（cfx 指令类解码属指令集解码职责，每核不同）。

## 被否方案

- ① wuqing 自写一套与 Rocket 无关的全新流水线结构（浪费已收敛的经典 5 级划分，且增加「第三套流水线实现」）。
- ② 复制 Rocket 代码（违反「只结构参考、不复制代码」与 license/维护成本）。
- ③ Gewu 承载 PC/flush（`ADR-0053` D4 已否：组合环/双驱动）。
- ④ Minor 与 wuqing 各写各的规格（比值对时序失去可比性，`ADR-0068` D7 已否）。

## Consequences（影响）

- **正面**：wuqing 有明确微架构口径，与 Minor 同源、可与 wuming 比值对时序；Gewu 复用边界清晰（不重复实现 cfx 面）。
- **负面/约束**：五功能段流水线需处理 DADAO 特有写回队列（`rrrr` 双目的 + `ldm`/`stm` 多写回、RA 块写）与 2R1W/1R1W 端口压力；大端/分片立即数/RAS 架构状态的取指与译码路径需定制；Gewu 复用接口（组合读 + 寄存提交/`redirect` 等待 + 内部 MCP/寄存）与 WB 统一提交要求核侧增加等待/缓冲，周期与频率需按新结构实测重标。
- **不变**：`sdd/spec/`、`sdd/contracts/`、`sdd/data/`、`.tao/contracts/`、版本号零改动（本 ADR 不改语义）；Gewu 的 `ADR-0053` D1–D7 不变。

## 状态说明

2026-12-08 由架构师起草（触发：用户 2026-12-08 追加 4 条设计口径中的 Rocket 参考 + Gewu 边界两条）。D1 已确认（2026-12-08）；D2–D5 已确认（2026-12-10，按推荐口径）。全部确认 ⇒ `**状态**` 置 Accepted，`m21-chipyard-024`（wuqing 规格）可派。**2026-12-12 用户裁定**：Gewu 拥有机器控制状态与 cfx 实现（含 flush 与总线外设），数组实例化在 tile 内、数据通路直连核；据此就地修订 D3 措辞，D1/D2/D4/D5 不变。**RTL 实现链已拆（2026-12-10）**：`m21-chipyard-027`–`032`（骨架 → 前端/ID → EX/MEM/WB → FPU/scoreboard → 对拍 → 周期/时序），线性依赖、未派单（用户裁定「先拆链再派单」）。

**2026-12-14 用户裁定**：M21 目标重定为**清晰的流水线划分**（不再以 100 MHz 为目标；50 MHz 亦不作退化目标；频率只记录）；借鉴 RocketChip 流水线划分重整 wuqing。据此修订 D1（拍数/周期待新结构实测重标）、D2（Rocket 式五功能段 Frontend(s0/s1/s2+fq)→IBuf→ID→EX→MEM→WB、ID 单拍、第三源显式读拍、wbq 写口缓冲/WB 提交、MDU 统一写回+WB 退休、Gewu 写/异常统一 WB、RAS 架构状态、异步中断边界）、D3（Gewu 核侧接口口径与 WB 提交；后由 2026-12-15 裁定修订为复用 `GewuFile` 接口）、D4（100/50 MHz 非目标、结构判据=寄存/MCP、频率只记录）；D5 不变。旧时序切段 036/046 由后续 RTL 任务按新结构退出，040/041/042/044/048/047 保留，045 已归档；`sdd/spec|contracts|data` 零改动、不升版本号。规格正文见 `docs/core-wuqing-microarch.md`。**2026-12-14 返工修订（F1/F2）**：现场契约 `sdd/data/wuming-cycles.yaml` 为 `xbar_latency=2`/`fetch_beats=1`，与 wuqing 当前 `xbarLatency=4`/`fetchBeats=8` 不一致 ⇒ S9/S11 改登记「未对齐（不做门控通过依据）」，不带同源声明；原同源证据脚本随契约迁移不可运行（历史口径）。**2026-12-15 F1 按 Rocket 对照落实**：Rocket `Frontend.scala` 没有 `fetch_beats`/`xbar_latency` 这两个核内参数 ⇒ S9/S11 **判不同源（未对齐登记）**：`xbar_latency=2` 属 gem5 Minor `NoncoherentXBar` 内存系统建模（wuqing RTL 未使用），`fetch_beats=1` 属 wuming 去切段直接取指、wuqing 用自身 outstanding fetch slot 结构参数 `fetchBeats`（`require>=2`）；S8/S10 仍同值同源（4/8）。

**2026-12-15 用户裁定（Gewu 复用接口对齐）**：Gewu 是多设计共用模块，wuqing 与 wuming 复用同一份 `dadao-gewu`；对外接口简单一致（`GewuFile` 读保持组合读、写 `wEn`/`wdata` 提交拍输入、单 `addr` 端口分级仲裁、`excp`/`escape`/`intr` 寄存提交/输出协议），内部以 MCP/寄存为主，借鉴 RocketChip；现有设计在 wuming 已跑通，需要调整时同步修订，不单为 wuqing 造私有 wrapper/接口。据此修订 D3（Gewu 边界/接口复用口径，含核侧 holding/等待 `redirect.valid` 与 `intr.valid/ack` 协议；保留 Gewu 非流水级、Gewu 架构写/异常在 WB 提交、长路径不跨模块组合直通、内部 MCP/寄存）与 D2/D4 中 Gewu 接口表述；D1/D2/D4/D5 语义不动，D5 首期范围不变。规格正文见 `docs/core-wuqing-microarch.md` §1.2/§5.5.2/§5.6/§8。

逐条确认进度：

- D1 共享规格 —— ✅ 已确认（2026-12-08；2026-12-14 修订：拍数/周期按新结构重标，S8/S10 同值同源保持、S9/S11 不同源（未对齐登记））
- D2 流水线结构（Rocket）—— ✅ 已确认（2026-12-10；2026-12-14 修订：五功能段 Frontend→IBuf→ID→EX→MEM→WB、ID 单拍、显式第三源读拍、三档前推+显式冒险、wbq 写口缓冲/WB 提交、MDU 统一写回/WB 退休、Gewu 写/异常在 WB、RAS 架构状态；关 BP、单发射宽度 1）
- D3 Gewu 功能边界 —— ✅ 已确认（2026-12-10；2026-12-14 修订：Gewu 架构写/异常统一 WB，cfx2rd 读在 ID/EX；2026-12-15 修订：复用 `GewuFile` 组合读/单 `addr` 分级仲裁/`excp`/`escape`/`redirect` 寄存提交与输出/`intr` 协议，长路径与内部 MCP/寄存）
- D4 频率 —— ✅ 已确认（2026-12-10；2026-12-14 修订：100 MHz 不作目标、50 MHz 不作退化目标、频率只记录、结构判据=寄存/MCP）
- D5 首期范围 —— ✅ 已确认（2026-12-10：只 Tiny + 含 FPU）
