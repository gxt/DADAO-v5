# m22-chipyard-015: Gewu 结构重整规格（Rocket 对齐）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-007`/`008`/`009`（已验证；Gewu 现有模块与接口）
**可并行分片**：是（只写文档，与 testcases 的板级/用例链并行）
**预估**：8–16 h
**档位**：中改（文档/设计，复核 ≤40 min）
**状态**：待开始
**派发条件**：无

## 背景

Vast 50 MHz 综合的关键路径落在 Gewu 跨模块组合锥上（server207 对 `physopt` DCP 的 `report_timing`）：

- 最差：`core/gewu/ptbr_reg[7]` → `ptw/walker`（leafPte/l1Hit/sentPa）→ `ptw/ad/reqWdata` → `memUnit/dcache/writeback/maint`（reqAddr/tagStore）→ `dcache/refill` → `core/ras/memData` → `core/memData_reg[50]`，data path **21.613 ns**（logic 3.807 / route 17.806，route 82.4%），20 ns 约束下 slack ≈ **−1.92 ns**；
- 第二族：`core/ip_reg[45]` → `core/gewu/trapNum_7_reg[*]/CE`，slack ≈ **−1.90 ns**。

这些是**单拍组合路径**，不是 MCP 等待：PTW walker/维护/A-D 虽有 FSM，但模块边界没有寄存，walker 组合输出直喂 A/D、A/D 组合出 cache 地址、cache tag/refill 组合结果又直回核的 `memData` 多路选择。

用户 2026-12-14 裁定：**借鉴 RocketChip 的结构设计重新整理 Gewu 内部**；增加暂存或 MCP 都可以照搬 RocketChip。Gewu 的功能分块不变，重点是模块边界的寄存/流水/MCP 形态。

## 目标

1. 产出设计文档 `docs/core-gewu-structure-rocket.md`（讲义/设计底稿）：
   - **逐模块对照 Rocket**（只读参考 `rocket/NBDcache.scala`、`ICache.scala`、`PTW.scala`、`TLB.scala`、`CSR.scala`）：
     - `GewuCache`：Rocket s1/s2 形态——`req` 进 `s1_req` 寄存 → 阵列/tag 读 → `s2` 比较/响应；`resp` 寄存后回核；refill/writeback/maint 各自请求寄存器 + 仲裁；wuming 可保持单 outstanding，但端口/流水结构按 Rocket。
     - `GewuPtw`：`GewuWalker` 的 `mem.req` 出口加寄存器/Queue（Rocket `s_req`/`s_wait` 式）；PTE 读与 A/D 回写是各自独立 Decoupled 请求；`GewuTlb` 查表在寄存边界给核；PTE 缓存按 Rocket L2TLB 形态（2×8、PLRU、命中判断在寄存级，只叶子）。
     - `GewuFile`：寄存器读可组合，但跨到核/计数器的副作用（`trapNum`/`syncNum` CE、异常帧、`ip`）要寄存或握手。
     - `GewuPmem`/`GewuTime`/`GewuUart`/`GewuBlk`/`GewuLlc`：Decoupled/Valid 边界、输出寄存、中断同步。
     - 核侧 `WumingMemUnit`/LSU ↔ Gewu：req/resp 全寄存，`memData` 捕获来自寄存响应。
   - **关键路径断点表**：上面两条路径在每个模块边界应加哪一拍/哪个寄存器；
   - **MCP 口径**：哪些操作是 MCP（walker/refill/writeback/maint/pmem DMA），哪些是固定拍流水（cache hit、TLB 查表）；与 `006` 规格/`007`/`008`/`009` 实现差异对照；
   - **任务拆分与回归判据**：016（PTW）、017（Cache）、018（File/Pmem/Time/外设+核接入）、019（时序/板上），每件的验收与可达 FAIL；
   - **讲义大纲**（章节级）。
2. 对照 `docs/core-gewu-machine-state.md` 标出需同步的章节；不改语义/ISA/契约。
3. **可达 FAIL ≥1 路**：断点表漏掉上述两条最差路径中的任一条、或模块清单与 Gewu 现有模块不一致 ⇒ 文档对账检查红；补回后绿。

## 验收（逐条贴真实 rc/输出）

1. 文档完成；每条对照写 Rocket 文件/结构名（不写 `.work` 路径）。
2. 断点表覆盖两条实测最差路径的每个跨界点；每个 Gewu 模块有端口/寄存/流水/MCP 结论。
3. 拆分任务清单与依赖；与现有 `docs/core-gewu-machine-state.md` 的差异清单。
4. 可达 FAIL 证据（注入：删一条断点/模块 ⇒ 对账红；还原 ⇒ 绿，`cp`+md5）。
5. 门控：`check-knowledge-refs`、`check-dirs`、`check-no-residue`、`check-tasks` rc=0。
6. 不改 RTL/`sdd/spec`/`sdd/contracts`；不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；本任务只改 `docs/` 与任务书。
- 文档正文不写任务号；只写事实与契约；Rocket 仅作结构参考，不复制代码。
- 不替用户裁定时间源/缓冲等既有待定项；涉及结构变化的默认以 Rocket 形态为准并在文档标出需用户确认处。

## 待裁定

- GewuCache 是否引入与 Rocket 相同的两级（s1/s2）流水，还是只加寄存边界（wuming 单 outstanding 下不出多请求）。
- GewuPtw 的 PTE 读/A-D 是否共用 GewuCache 的同一请求队列（Rocket PTW 走 HellaCache 同口）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
