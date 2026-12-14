# m22-chipyard-015: Gewu 结构重整规格（Rocket 对齐）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-007`/`008`/`009`（已验证；Gewu 现有模块与接口）
**可并行分片**：是（只写文档，与 testcases 的板级/用例链并行）
**预估**：8–16 h
**档位**：中改（文档/设计，复核 ≤40 min）
**状态**：已验证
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

**测试结果**：通过 15/15（默认运行）+ 21/21（`--inject`），全 rc=0；运行期证据目录内的 `run.sh` 默认组全 PASS，`run.sh --inject` 四路注入（删 `GewuPmem` 模块行、删 P1-5 行、删 P2-2 行、删整段 P2）均 recon red rc=1，`cp`+md5 还原后 recon green rc=0。
**修改文件**：`docs/core-gewu-structure-rocket.md`（新增）、`docs/check_gewu_rocket_structure.py`（新增对账脚本）；本任务书。未改 RTL/`sdd/spec`/`sdd/contracts`；未提交 git。
**验收结果**：文档 8 节；模块覆盖表 18 行（RTL 派生 17 模块全含 + 核侧 `WumingCore`）；两条实测最差路径断点表（P1 六跨点、P2 三跨点，含 21.613 ns / 17.806 ns / −1.917 ns 与 1.904 ns）；MCP/固定拍与既有规格/007/008/009 差异表；016–019 拆分清单与分发可达 FAIL；机器状态册同步/差异 19 行；`recon` 输出 `SUMMARY: PASS failures=0`；门控 `check-knowledge-refs`、`check-dirs`、`check-no-residue`、`check-tasks` 均 rc=0；`check_task_number_refs --check` 对 docs 两文件 0 hits rc=0。
**新发现/坑**：① `GewuCache` 现状 `ownReadSet` 由组合 `takeBits.vaddr` 直驱阵列读组，`writeback.start.bits`/`maint.start.bits` 取组合 `victimLine`/命令端口，是 P1 后半段主因；② `GewuFile` 的 `trapNum`/`syncNum` CE 与帧写同拍由核 `io.excp.valid` 驱动、`redirect` 组合输出，是 P2 主因；③ 对账脚本从补丁树发现模块须按 `class` 声明且禁止跨下一个 `class` 关键字匹配（多行 `class X(` 参数表易把前置 `case class ...Params` 误配）；④ 表格单元内 `||` 会被 Markdown 表/对账列切分拆列，Python 表达式片段转写为「或」/拆分语句。
**遗留问题**：无未完成实现项；待用户确认 3 项见验收结果（Cache 是否完整两级 s1/s2、PTW PTE 读与 A-D 是否共用 cache 请求队列、寄存边界的拍数后果）；实现由 016–019 承接。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 断点表单元格含 `\|\|` 被列切分，P1-2/P1-5/P2-3 检查失败 | ✅已修 | 将表达式转写为「或」/拆分语句，保持 5 列结构 | `docs/check_gewu_rocket_structure.py` rc=0（P1 rows=6、P2 rows=3） |
| F2 多行 class 正则把 `GewuPmemEngineParams` 误识别为模块 | ✅已修 | 正则加 `(?!\bclass\b)` 禁止跨 class 声明；从补丁树派生 17 模块含预留外设壳 | `required=17 seen=18 missing=0` |
| F3 文档交叉引用写成第 10 节/第 3.3 节，实际为第 8 节/第 3.2 节 | ✅已修 | 两处改为第 8 节，P1-2 改为第 3.2 节 | `grep` 无旧交叉引用；recon rc=0 |
| F4 机器状态册差异清单未显式命名 | ✅已修 | 第 6 节表格前增「差异与同步章节清单」说明，19 行逐章给同步点 | recon `sync: rows=19` PASS |
| F5 范围/门控核验 | ✅已验 | 只新增 docs 两文件与改本任务书；未改 RTL/sdd/spec/contracts、未提交 | `run.sh` scope 两项 PASS；四门控 rc=0；`git status` 仅两新文件 | 
| F6 文档/脚本禁止项 | ✅已验 | 不写运行期/宿主路径、任务号、Rocket 源树路径；Rocket 只写文件名/结构名 | recon forbidden-patterns PASS；`check_task_number_refs --check` docs 0 hits rc=0 |

**判决**：F1–F4 已修，F5/F6 已验；recon 双向可失败（模块行与两条路径断点行均可注入红）；状态置 `待验收`。

### 第 1 轮 reviewer 验收

**重跑（任务 worktree 仓库根，全部为本人真实 rc/输出）**
- `python3 docs/check_gewu_rocket_structure.py` → **rc=0**，`SUMMARY: PASS failures=0`；note：`required=17 seen=18 missing=0`、`P1 rows=6 hops=6`、`P2 rows=3 hops=3`、`sync rows=19`、`split rows=4`。
- 运行期证据目录内的 `run.sh` → **rc=0**，`SUMMARY: failures=0 checks=15`（recon rc=0；`check-knowledge-refs`/`check-dirs`/`check-no-residue`/`check-tasks` 各 rc=0；scope 两项 PASS）。
- 同一 `run.sh --inject` → **rc=0**，`INJECT SUMMARY: failures=0 checks=21`；四路注入（删 `GewuPmem` 行 / 删 `P1-5` / 删 `P2-2` / 删整段 P2）均 rc=1 且命中诊断，`cp`+md5 还原后 rc=0，文档 md5 前后 `7ccb70203630cb60fa07ece96b5f6314` 相等。
- 独立注入 A（本人自选，非脚本四路）：删断点行 `P1-6` → **rc=1**（`ERROR: P1 missing breakpoint hop: WumingMemUnit -> memData_reg`），`cp`+md5 还原 → rc=0、md5 相等。
- 独立注入 B：向文档正文注入运行期路径与任务号 → **rc=1**（forbidden runtime work-tree path / task id），还原 → rc=0、md5 相等；前后 `git status --porcelain -uall` 快照逐行相同。
- `python3 tools/infra/check_task_number_refs.py --root . --check` → **rc=0**（0 hits）。
- 变更集对账：`BASE=$(git merge-base HEAD master)` 后 `$BASE..HEAD` 为空 ⇒ 变更集 = 未提交 3 项（本任务书 + `docs/` 两新文件），与完成区「修改文件」逐项一致；未提交 git；未触 `hdl/`、`sdd/`。

**Rocket 对照（亲读 `NBDcache/ICache/PTW/TLB/CSR.scala`）**：`s1_valid = RegNext(req.fire)`、`s1_req = Reg(HellaCacheReq)`、`s2_valid/s2_req/s3_req`；ICache `s1_vaddr = RegEnable`、`s2_hit = RegNext`、`refill_valid/one_beat/done/paddr/vaddr/tag/idx`、`resp` Valid；PTW `s_ready/s_req/s_wait1/s_wait2/s_wait3`、`r_req/r_req_dest/r_pte`、`mem_resp_valid/data = RegNext`、`resp_valid = RegNext`、`io.mem.req` Decoupled、L2TLB `L2TLBEntry`/`SetAssocLRU("plru")`/`r_valid_vec_q`/`r_l2_plru_way`/`s2_valid/s2_rdata/s2_hit`；TLB `sectored/superpage/special_entry`、`replacementEntry`（无效优先）、`TLBPTWIO.req` Decoupled、`resp` Valid、`do_refill`；CSR `read_mapping`/`CSRDecodeIO`/`reg_mstatus`/`reg_mepc`/`reg_mcause`/`io.exception`/`io.trap_return`/`pending_interrupts`/`m_interrupts`/`reg_cycle`/`reg_instret` —— 均属实。RTL 现状（`takeBits`/`ownReadSet`/`victimLine`/`maint.io.start.bits := io.maint.cmd.bits`/`respond` 组合出 `io.core.resp`/`io.resp.bits.data := cacheData`/`dataRespBeat`→`memData`/`trapNum` CE 与 `redirect` 同拍）逐条在补丁树核到。

**断点/模块覆盖**：P1 六跨点覆盖实测全链（含 `GewuCacheRefill→WumingMemUnit`、`WumingMemUnit→memData_reg`），P2 三跨点覆盖 `ip_reg→excp`、`excp→trapNum CE`、`escape→redirect`，每行均有寄存/Queue/握手方案与原因；模块表 18 行 = 补丁树 13 个 `extends Module` + 3 个预留壳 + `WumingMemUnit` + `WumingCore`（本人按 `class…extends Module` 独立派生复核一致、无遗漏）；同步表 19 行与机器状态册 19 个真实章名逐行对应；拆分表依赖与 016–019 任务书一致，`run_arch --cfx 4` 现场 22 条、`--cfx 5` 现场 4 条；待用户确认 3 项双向列选项、中立。

**判决：Accepted**（4 条非阻断 finding，按文档级处置，由 architect 在收尾提交改正，不另开返工轮）
- F-A 模块表 `GewuTlbAd` 行「`PTW.scala` 的 PTE `Decoupled` 读请求与**独立写回请求**」：`PTW.scala` 仅 `M_XRD` 读、无任何写回请求（`grep M_XWR` 0 命中）；改「`HellaCache` 的 Decoupled PTE 读请求 + 本工程独立 A/D 写回请求」。
- F-B §3.1「响应经寄存器返回 / `NBDcache.scala` 的响应寄存器」：命中 `cache_resp` 与缺失 `mshrs.io.resp` 均为寄存状态的 `Wire` 组合输出，Rocket 无命中响应寄存级；改「响应由 `s2`/FSM 寄存状态组合给出，Gewu 目标另加响应寄存（超出 Rocket 的加法）」。
- F-C §3.2「形态按 Rocket `L2TLB` 的 `2×8`/PLRU 组织」：Rocket `nL2TLBEntries=0`/`nL2TLBWays=1`（chipyard 512/1），无 2×8；2×8 是本工程 PTE 缓存几何，改写归属。
- F-D P1-3 现状「`getOk`/`putOk` 也由该组合地址求值」：`reqAddr`/`reqLineBase` 为 `RegInit`，`getOk`/`putOk` 在 `sLook`/`sEvictWait` 由寄存器求值，不在 `takeBits` 组合锥内；改「`ownReadSet` 用组合 `takeBits.vaddr`；`getOk`/`putOk` 由已捕获寄存器求值」。四条均不改变断点结论、门控/退出码、计数与契约语义。

**合并风险**：`git merge-base --is-ancestor master HEAD` → **rc=1**（master 领先 1 commit，仅改 `.tao/knowledge/milestones-m22.md`）；本任务 `docs/` 两文件为新增、与 master 无交集，任务书是已跟踪文件的未提交改动 ⇒ **合并前须先 rebase 到 master**；与并行分支（testcases 007/008/009）文件不相交，低风险。
