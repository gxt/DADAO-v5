# m22-chipyard-006: Gewu 机器状态与 wuming 重整规格（讲义版底稿）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-004`（已验证）、`m22-chipyard-005`（写口 probe 结果，供端口面设计）
**可并行分片**：否（规格单写者；后续 RTL 链串行）
**预估**：16–24 h
**档位**：大改（规格/设计，复核 ≤60 min）
**状态**：已验证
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

共 7 项（与文档第 14 节 7 项、附录 A 7 项确认项分别计数）。

1. 8-beat 删除后取指：0 项直接（Tiny 2 / Vast 3 拍/条）、1 项无预取（1.5 / 2）、2 项双缓冲（稳态 1）、8-beat（稳态 1、分支跨 beat +7）；默认 1 项，目标稳态 1 时默认 2 项而非 8-beat。
2. 寄存器端口面：`rd` 3R2W + `rf` 3R1W（推荐）还是 2R1W + 多拍？第二写口 <200 LUT 是 `m22-chipyard-005` 的结构推算，由 `m22-chipyard-010` 落地后实测。
3. 访存 MCP 完成语义：核 stall 等待 vs `resp` 到达才继续；默认 stall（无流水，最简单）。
4. 时间基来源：核 cycle 还是 Gewu 全局计数器？默认 Gewu 全局计数器。
5. `GewuUart`/`GewuBlk`/`GewuLlc` 本期只定义端口与参数，还是要求实现？默认只定义，不实现。
6. ADR 修订就地改 `ADR-0069` D3，还是新立 ADR？默认就地改并保留修订记录。
7. 增补：`PTE` 缓存——wuming 默认 0 项；wuqing/wuxing 的 PTE 级 MSHR 是否本期只留参数。

## 完成区

**测试结果**：全绿。运行期证据目录内的 `run.sh` rc=0（doc 28 项 / refs 18 项 / recon 4 模块+9 类+8 事实 / gates 5 项，`SUMMARY: PASS`）；`run.sh --inject` rc=0（删 `sSrcWait`/`sCmdScan`/`sScanRead`/时基事实/8-beat 事实各 ⇒ recon 红 1；五次 `cp`+md5 还原后回绿）。
**修改文件**：`docs/core-gewu-machine-state.md`（新增，532 行）；本任务书。未改 RTL/spec/contracts/ADR，未提交 git。
**验收结果**：文档 14 节 + 附录 A；模块/状态对账：WumingPtw 18、WumingCache 18、WumingPmemDma 8、WumingCore 28，与组件补丁树逐项相等；类清单 9 个、现状事实 8 条均可 grep 命中；5 门控 rc=0。reviewer 5 条非阻断已修：`rrrr` 举例、Llc/Uart/Blk 端口表、物理实例化事实、待裁定 7/7/7、`sCmd*`→`sMaint*` 改名（对账归 `m22-chipyard-008`）。
**新发现/坑**：① 组件补丁树的 RTL 补丁是 new-file 全量行，可直接在仓库内对账，不必依赖运行期源码树；② `spec/DADAO-12` 已删除 `cfx_llc`，`GewuLlc` 只能定义系统 LLC sideband，不得映射成 cfx；③ 写口 probe 的 191 LUT 只是结构推算，第二 `rd` 写口须实测；④ 虚拟第 0 行（`rb0`/`rf0`）才是 regfile 时序热点。
**遗留问题**：待用户裁定 8-beat 后取指方案、rd 3R2W、rf 3R1W、MemUnit stall 语义、时间源、uart/blk/llc 本期范围；ADR-0069 D3 草案未置 Accepted。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 文档初稿用了节号符号与 `m22` 字样，违反「不写节号数字/任务号」 | ✅已修 | 改为「第 N 节」「本册重整后的形态」 | `run.sh` 的 `doc/forbidden-patterns` PASS |
| F2 对账只比状态符号，删「时基/8-beat」事实行不会红 | ✅已修 | `recon.py` 增必填事实清单与 9 个现状类检查；新增时基/8-beat 两条事实用例 | `inject/time-fact-recon-red rc=1`、`inject/fetch-fact-recon-red rc=1`、还原后均 `recon-green rc=0` |
| F3 注入只覆盖一条路径，证据脚本自检不足 | ✅已修 | `--inject` 拆 5 例（pmem/sCmd/sScan/时基/8-beat），各自备份、独立日志、md5 还原 | 5 例均 `changed`、`recon-red`、`restore-md5`、`recon-green` PASS |
| F4 对账两侧可能同源自比 | ✅已修 | doc 读表、RTL 读组件补丁的 `Enum`/`states(n)`，双向集合比较 | `WumingPtw 18/18`、`WumingCache 18/18`、`WumingPmemDma 8/8`、`WumingCore 28/28` |
| F5 范围与禁止项 | ✅已验 | 只新增文档与本任务书；未改 RTL/spec/contracts | `git status` 仅两文件；5 门控 rc=0 |
| F6 完成区/文档禁运行期路径 | ✅已验 | 文档与完成区不写运行期/宿主路径 | `doc/forbidden-patterns` PASS |

**判决**：F1–F6 已修/已验且有复验证据；文档对账双向可失败、注入/还原可复现；状态置 `待验收`。

### 第 2 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F7 第 4 节把「1 项无预取」误算为稳态 1；无预取时取指拍不执行，应为 Tiny 1.5 / Vast 2 | ✅已修 | 重写 4.2 为 4 类方案（0/1/2/8-beat），补算式与资源/分支代价；4.3/4.4、第 3 节、第 7 节稳态列、第 14 节第 1 条同步修正 | `run.sh` rc=0；`--inject` rc=0；文档 grep 无旧「1 项稳态 1」表述 |

**判决**：F7 已修；推荐改为「默认 1 项（1.5/2）；若目标稳态 1 选 2 项，不恢复 8-beat」；状态仍 `待验收`。

### 第 3 轮 engineer 自审（reviewer 非阻断项）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F8 §5.1/§7 把 `rrrr` 双目的举例写成 `add.o`/`sub.o`（二者是单目的） | ✅已修 | 改为 `add.uo`/`add.so`/`sub.uo`/`sub.so`/`mul.uo`/`mul.so`/`clmul.o`；计数与 3R2W 结论不变 | `grep add.o/sub.o` 无命中；`run.sh` rc=0 |
| F9 `GewuLlc`/`GewuUart`/`GewuBlk` 端口缺方向/位宽/握手 | ✅已修 | §2.9/§2.12 补端口表，并标「本期只定义端口，不实现」 | 文档检查 PASS |
| F10 缺「数组在 tile 内、数据通路直连核、外设经总线端口、Gewu 不驱 PC/冲刷」事实 | ✅已修 | §1.3 增物理实例化条目 | `doc/heading` 与存在性 PASS |
| F11 待裁定计数 §14=8、任务书=7、附录 A=7 | ✅已修 | §14 合并 `rf`、`PTE` 标增补为 7；任务书改 7；附录注明分别计数 | 两处 `^[0-9]+\.` 均为 7 |
| F12 目标 `sMaint*` 与现状 `sCmd*` 不同名 | ✅已修 | §2.7 加「迁移时改名，后续 cache 拆分任务按新名」；任务书注明对账归 `m22-chipyard-008` | 文档/任务书命中 |

**判决**：F8–F12 已修并复验；状态保持 `待验收`。

### 第 1 轮 reviewer 验收

**重跑（任务 worktree 仓库根亲跑，真实退出码）**
- 运行期证据目录内 `run.sh` → `SUMMARY: PASS failures=0`、**rc=0**（doc 28 项 / refs 18 项 / recon `WumingPtw 18=WumingCache 18=WumingPmemDma 8=WumingCore 28` 全 ok / 5 门控 `rc=0`）
- `run.sh --inject` → **rc=0**：5 路（pmem-state/cmd-state/scan-state/time-fact/fetch-fact）各 `changed` + `recon-red rc=1` + `restore-md5` + `recon-green rc=0`；文档 md5 还原 `087ef56c3a1f1b7d33086efc25aa925e`
- 主工作树执行 → `run.sh: refusing to run in the main worktree` **rc=2**（宿主绝对路径不入记录）
- **reviewer 独立注入（改被测 RTL 侧，非 engineer 自检）**：`WumingPtw.scala.patch` 的 Enum 行删 `sEvGet/sEvGetWait/sEvPut/sEvPutWait`（注入前 `cp` 备份 md5 `672e15f8333b1e4e53fdadf76753a3d7`）→ `run.sh` **rc=1**、`MISMATCH WumingPtw: doc-only=['sEvGet','sEvGetWait','sEvPut','sEvPutWait'] rtl-only=[]`、`SUMMARY: FAIL failures=2`；`cp` 还原 md5 相等 → `run.sh` **rc=0**，`git status` 仍仅 2 文件
- 独立 grep（不采信完成区）：`fetchDepth: Int = 8`、`timeValue := cycles`、`private val pmemDma: Option[WumingPmemDma]`、`sCmdScan`/`sScanRead`/`sHitWr`/`sPreWaitPa` 命中；9 类（`WumingPtw`/`WumingTlb`/`WumingTlbRules`/`WumingCache`/`WumingPmemDma`/`GewuFile`/`WumingRegFile`/`WumingRas`/`WumingFcsr`）全部命中

**取指 / 端口 / 对账复核结论**
- 取指：§4 四类方案自洽——0 项 2/3、1 项无预取 **1.5/2**、2 项双缓冲 **1**、8-beat **1** 且跨 beat 9（+7）；§4.2 明写「一个字供给 2 条 ≠ 吞吐 1 条/拍」，无「供给当吞吐」误算；§3 取指缓冲行、§7 稳态列（1.5/2 与 1）、§14 第 1 条与 §4 一致；第 7/270/359 行均标「设计值」
- 端口：`cs.*` 读 3（`cs.n/eq` 四操作数取 3 源）、`ftfma/fofma` 1 目的 + 3 源、`rrrr` 双目的一共 7 条 ⇒ rd 3R2W / rf 3R1W 计数成立；第二写口 191 LUT（63+64+64）标为**结构推算非实测**；`rb0 +1.184`、`rf0 +6.236`、CE 63/63/63 与 504、索引网 65/64/190/65、写口余量 +7.3 与 005 probe 逐项相同
- 归属：三类状态边界自洽，无一状态双归；TLB/cache/LLC/pmem/time/uart/blk 归属与用户裁定一致；§2.7 `ptw` 端口「固定优先级高于核请求」与 004 `takePtw` 优先事实一致；`spec/DADAO-12` 变更记录确已删 `cfx_llc`
- 引用：TLB-01/02/07/12/15/16/17/19/21/23/25/26/37、CACHE-01/02/05/09/15/16/17/19/20/21/24/25 逐条定位且语义相符；`contract-see` 五个条目名均存在；文档无 `§`（grep rc=1）

**约束核验**
- 变更集 = 未提交 2 文件（`docs/core-gewu-machine-state.md` 500 行 + 本任务书），与完成区「修改文件」逐项一致；`merge-base HEAD master` = HEAD ⇒ `$BASE..HEAD` 为空，未提交 ✓ 未改 RTL/spec/contracts（`.tao/adr/` status 空、ADR-0069 未动、未置 Accepted）✓
- 文档与完成区无任务号/运行期路径/家目录（grep rc=1）✓；完成区 7 行 ≤30 ✓；审阅记录本轮 ≤40 行 ✓
- 5 门控 rc=0 ✓；`check_task_number_refs --root .` report rc=0（`docs` 0 命中）✓；ADR 草案只在文档/任务书，D4/D5/D7 未改

**非阻断 finding（交 architect 收尾改，不返工）**
1. §5.1 来源族与 §7 第 345 行把 `rrrr` 双目的举例写成 `add.o`/`sub.o`：`add.o` 是 `orrr bbd`（写 `rb`）、`sub.o`(dbb) 单目的写 `rd`；合约的 rrrr 双目的为 `add.uo/add.so/sub.uo/sub.so/mul.uo/mul.so/clmul.o`。3 读/2 写计数与 3R2W 结论不变，但举例两处须改（ISA 事实笔误，按文档级处置；若 architect 判为 spec 语义阻断则为两词改动）
2. §2.9/§2.12 的 `GewuLlc`/`GewuUart`/`GewuBlk` 端口只有名与方向，缺位宽与握手（任务目标要求 名/方向/位宽/握手）
3. 裁定中「数组物理上实例化在 tile 内、数据通路直连核，外设经各自总线端口」未写入文档（无矛盾，缺一条边界事实）
4. §14 列 8 项待裁定（多 `rf` 端口、`PTE` 缓存），任务书 7 项 / 附录 A 待确认 7 项；任务书第 7 条「第二写口结构推算须复测」由 §5.2 承载未单列——计数口径差，非缺失
5. §2.7 目标状态 `sMaint*` 与现状 `sCmd*` 不同名，建议注明改名，免 008 对账漏项

**判决：Accepted** —— 验收命令块在 reviewer 亲跑下全绿（含独立注入 RTL → 红 → `cp` 还原 → 回绿），取指拍数、端口面、搬运对账、契约引用逐项复核无阻断；阻断项：无。
