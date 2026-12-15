# m21-chipyard-054: wuqing Gewu 复用接入与异步中断边界（架构写迁 WB）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-049`（规格 T1）、`057`（Gewu 复用接口规格）、`051`/`052`/`053`（主干/MEM/WB 提交边界）；M22 `m22-chipyard-015`/`018`/`019`（Gewu 结构重整已合入）；同组件串行
**可并行分片**：否（`WuqingCore`/`WuqingWriteback`/`WuqingMemory` 与 Gewu 接口）
**预估**：16–24 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树）

## 背景与口径

用户 2026-12-15 补充裁定：**Gewu 是多设计共用模块**，wuqing 与 wuming 都复用同一份 `dadao-gewu` 设计；**对外接口应简单一致**，内部以 **MCP/寄存为主**（满足不同频率需求），尽量借鉴 RocketChip 设计；现有设计虽在 wuming 已跑通，如需调整可同步修订（不单为 wuqing 改私有接口）。据此本件按 Gewu 现有 `GewuFile`/外设接口复用接入（与 wuming 同协议），不另做 wuqing 专用 wrapper，不复制 Gewu 状态；发现接口/内部冲突时登记并协调（可同步改 Gewu + wuming 回归）。

用户 2026-12-14 裁定 3A 与异步中断/Gewu 口径：

- **3A**：照 Rocket 将**所有 Gewu 架构写（`trap`/`escape` 帧、`cfx2rc`）与异常提交统一到 WB**；MEM 只检测与传递；`cfx2rd` 读保留在 ID/EX；端口仲裁规则重写。
- **Gewu 复用（2026-12-15 裁定修正）**：Gewu 由 M22（`m22-chipyard-015`–`019`）重整，内部以寄存/MCP 为主（PTW/cache/DMA 等），对外接口简单一致、wuming 已跑通。wuqing **复用同一 `GewuFile` 协议**（不另造 wrapper）：
  - `GewuFile` 读保持组合读（核已寄存的 `addr` → `rdata`/`readOk`/`writeOk`/`permDenied`，同拍捕获到核寄存器；cfx 读属短路径，不强制 MCP）；写 `wEn`/`wdata` 在提交拍给出（GewuFile 寄存/提交）；
  - `excp`/`escape` 输入经 Gewu 寄存提交，`redirect.valid/target/cause` 为寄存输出：核在 WB 提交点发事件脉冲后进入 **holding/等待状态**（照 wuming `sRedir`），以 `gewu.io.redirect.valid` 的重定向输出为准，不在核内自算向量/帧；
  - `intr.valid`（源 pending/mask 过滤、寄存输出）/`intr.ack`/`intr.vector`/`intr.causeIp`：核在指令边界采样、满足边界不变量后给 `intr.ack` 并重定向到 `intr.vector`；入口帧 ack 后一拍提交；源 pending 仅软件 ack 清；
  - 单 `addr` 端口（读/写共用）由核按级分时使用（ID/EX cfx 读、WB 的 `cfx2rc`/异常/escape 写），核侧同拍冲突 stall/排序，不新增 Gewu 端口；
  - Gewu 内部长路径一律 MCP/寄存；wuming 与 wuqing 共同复用；如需为共享性/频率同步调整 Gewu（及 wuming 回归），走协调任务，保持两核接口一致。
- **异步中断**：只在指令边界进入；**不打断/不 flush/不 abort wbq**（老条目 FIFO 排空不丢不乱）；边界前老指令全部提交（含多目的写排空、MDU 退休、store 完成）；只按 `seq` 杀年轻状态；`swym` 期间不取中断；源 pending 仅软件 ack 清除（`DADAO-12 §5.3/§5.4`）；Tiny 目前 `gewu.io.intr` 绑死 0，但结构与规格须支持。

## 053/057 接口挂点与约束（必须保持；来自 053 验收与 057 规格）

1. **Gewu 写口挂点**：Gewu 架构写（`trap`/`escape` 帧、`cfx2rc`）以 053 的 WB `commit/commitBusy`、`resMatch`、`rasConflict` 为挂点：WB 提交拍发事件/写使能；holding 期间保持 `mem.io.hold` 含 `commitBusy` 继续挡住 MEM；Gewu 写口仍受 WB 写口「每 bank 每拍一写」约束，不绕过。
2. `cfxPortBusy`/`cfxWriteBusy` 从 MEM 侧改由 WB 侧 pending 驱动（参照 `fcsrBusy`/`raPending` 模板），并补 owner-tag/早清类断言。
3. `flushYoung/killSeq` 现为 `wbRedirect ? wb.io.in.bits.seq : mem.io.ctrlRedirectSeq` 二选一；异步中断需**第三源**（队列/仲裁）；只按 `seq` 杀年轻、不得 drop 已提交 wbq 条目（`wbq.io.pop.ready` 恒真，holding 态仍逐拍排空，可作「中断不 flush wbq」断言基线）；需保持只杀 `isYounger`。
4. **Gewu 复用协议（057 已合入规格）**：
   - `GewuFile` 读保持组合读（核已寄存 addr → 同拍 rdata/readOk/writeOk/permDenied 捕获到核寄存器）；写 `wEn`/`wdata` 提交拍输入；
   - `excp`/`escape` 输入经 Gewu 寄存提交，`redirect.valid/target/cause` 为寄存输出：核在 WB 提交点发事件脉冲后进入 holding 等待（照 wuming `sRedir`），以 `gewu.io.redirect.valid` 为准，不在核内自算向量/帧；
   - `intr.valid/ack/vector/causeIp`：核在指令边界满足 wbq 排空不变量后 ack/重定向；入口帧 ack 后一拍提交；源 pending 仅软件 ack 清；`swym` 不取中断；
   - 单 `addr` 端口读/写共用，核按级分时仲裁/冲突 stall，不新增 Gewu 端口；不造 wuqing 私有 wrapper/不复制 Gewu 状态；Gewu 内部长路径 MCP/寄存；如需改 Gewu（共享接口/内部）须协调同步修订并回归 wuming，不单方面改私有接口。
5. **输入绑定**：改 `WuqingMemory`/`WuqingCore`/`WuqingWriteback` 后必须从交付源重建 verilog+SoC sim，证据生成 SV/elab 日志同步；`run.sh` 必须做私有树新构建 SV 与证据 SV 逐 md5 对账（禁同源自比）与新建 sim 实跑全部证据。
6. 051/052/053 约束继续守住：`in.ready` WB 空才接受、`curValid/curDstInfo` 覆盖、`ctrlRedirectValid` 被 `wbRedirect` 屏蔽、三子块边界/struct_check 保持；`WuqingPipeHarness` 可保编译。
7. Tiny 无异步源（`gewu.io.intr.valid` 恒 0），结构与断言须支持：用 bench/harness 注入 pending/valid 或参数化测试验证，不得只测 Tiny 绑死路径。

## 目标

1. wuqing 核侧按 Gewu 现有接口复用接入（与 wuming 同协议，不造私有 wrapper）：`cfx2rd` 组合读 + 核寄存器捕获、`cfx2rc`/写口提交、`trap`/`escape` 事件脉冲 + `redirect` 寄存等待、`intr.valid/ack/vector/causeIp` 异步进入、单 `addr` 端口分级仲裁/冲突 stall；核侧不复制 Gewu 状态、不依赖 Gewu 内部组合长路径。
2. Gewu 架构写与异常提交统一到 WB：MEM 只产出检测/请求信息并随流水传到 WB；WB 在提交拍发出事件/写使能，等待 Gewu 寄存输出/redirect（holding 状态）；提交/退休顺序与 wbq/写口一致；不出现 MEM 直接写 Gewu 的路径。
3. 异步中断边界实现：不变量（上述）落为 RTL 机制与断言；实现“停发射→老指令全部提交/排空→杀年轻→发 Gewu `intr.ack` 并按 Gewu 寄存协议重定向 handler”；`swym` 原子；pending/ack 语义；与同步异常/`escape` 共用提交边界。
4. 验证长路径不跨模块组合直连（Gewu 内部 MCP/寄存；核侧允许已寄存 addr 的同拍组合读捕获到核寄存器）；记录 LUT/FF 与路径统计（不作频率目标）。

## 验收

1. 275/275 签名 + 40/40 trace 零差；专项：`trap`/`escape`/`cfx2rd`/`cfx2rc`/`cfxreg`/`cfxperm`、同步异常、MCP 等待多拍、异步源 timer/UART/DMA/BLK（若平台源可用；至少 bench/定向注入 pending）、每拍相位来中断、多目的 wbq 排空中来中断、`swym` 期间中断、pending ack、MDU 在飞时中断/异常。
2. 断言：tag ≤ 提交界 wbq 条目永不丢/乱序；中断不 flush wbq；handler 进入前老指令已提交；年老/年轻 kill 正确；FCSR 不被年轻写；注入（中断 flush wbq、未排空进 handler、Gewu 接口违反寄存协议/长路径组合直连、MEM 写帧）逐条红；`cp`+md5 还原回绿。
3. 周期：逐镜像拍数记录（T7 重标）；功能零差硬判据；MCP 等待拍数按实测记录。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；不改 `sdd/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 chipyard wuqing 补丁（+ Gewu 补丁仅在 M22 已合入接口需要的最小适配，且不越 M22 范围）+ `docs/core-wuqing-microarch.md` + `changelog.md` + 任务书；不复制 Rocket 代码。
- 组件补丁私有树 `make_patch`；证据脚本运行期证据目录 `run.sh`；后台/日志/`*_EXIT`。

## 待裁定

- 无（2026-12-15 用户已裁定复用 Gewu 现有设计；若实现中发现必须调整 Gewu 接口/内部以兼容 wuqing 与 wuming，登记后由主会话协调同步修订，不单方面改私有接口）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 pass=47/fail=0：从交付源重建 `WuqingTinyTraceConfig`/`WuqingTinyAsyncConfig` 的 verilog+Verilator 默认目标 rc=0；input-binding 7 项 PASS（补丁=私有树 base..HEAD、证据源=交付源、两配置 SV 逐 md5 对账 mismatch=0、trace-id=0、新 sim 实跑）；`struct_check: checks=88 fail=0`；275/275 签名零差 + 40/40 逐字段 trace 零差；专项 memory 7 族 79 镜像全匹配；定向 WB 25 检查点、MEM 43 检查点、异步边界镜像 20 检查点（timer pending/valid/ack、13 次边界进入、每拍相位扫描、多目的 ldm wbq 排空、swym 原子、MDU 在飞、store 完成、单 addr 端口、同步异常+MDU）全绿；6 个 Gewu cfx/trap/escape 镜像签名 vs wuming golden 全等，`+trace-gewu` 每次 redirect 捕获自 Gewu 寄存输出且 holding ≥2 拍；拍数落 `cycle-record.json`（`total_instruction_spans=3501073`、`total_instructions=537623`、`mul_first_write_min=13`、`div_rem64_first_write_min=71`、`cfx2rd_gap_median=12.0`，report-only）。`run.sh --inject` pass=49/fail=0：6 路注入逐条红（中断 flush wbq→`interrupt taken with non-empty wbq`；未排空→`interrupt taken before older pipeline instructions committed`；Gewu 架构写留 MEM→`Gewu commit outside WB commit beat`；寄存协议→`redirect before Gewu registered redirect.valid`；MEM 写帧→`Gewu commit outside WB commit beat`；单口仲裁→`cfx pending without cfx WriteBusy`）并 `cp`+md5 还原回绿。
**修改文件**：`docs/core-wuqing-microarch.md`；`hdl/chipyard/changelog.md`；`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/Wuqing{Bench,Buses,Core,Execute,Id,Memory,Params,Writeback}.scala.patch`；`hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WuqingConfigs.scala.patch`；本任务书。
**验收结果**：交付源私有树重建 rc=0；input-binding 7 项 PASS（SV 对账 351/351 ×2 配置、patch-source-match checked=64 bad=0、证据源一致）；结构断言与监视器逐次仿真开启（`struct_check checks=88 fail=0`，SV 断言串在）；275/40/定向/专项全绿；6 路注入红并还原；门控 `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-manifests-guard` rc=0，私有树 `check-patch-tree`（13 补丁集 547 patches OK）与 `check-source-state`（chipyard base+1 clean content=OK）rc=0；`sdd/` 0 改；主仓库未提交/未 push（变更集 12 文件）。
**新发现/坑**：① Gewu `redirect.valid` 为单拍寄存输出，WB holding 必须在其到达拍捕获目标并同时清 `cfxPending`（早清断言曾命中）；② `swym` 原子需 MEM `SWYM` 状态且纳入 `curValid`，否则异步边界会在 swym 未完成时进入；③ Tiny 无异步源，测试用 `asyncIntrProfile`/`WuqingTinyAsyncConfig` 打开共享 Gewu `cfx_hart` timer 面（核补 `hart.timeValue/retire`），生产配置保持 `hart=None`；④ 注入 mem-frame 等多文件变更须成对恢复并避免用变异生成的 SV 做还原后结构检查（改基线快照检查+末尾重建）；建议沉淀：Gewu 复用协议、异步边界第三 kill 源与 swym 原子实现口径。
**遗留问题**：周期/偏置参数仍标待新结构实测重标（本件只 report-only 记录，T5/T7）；生产 Tiny 按约定无异步源，异步行为证据来自参数化测试剖面与定向镜像；**非阻断 finding 处置（记档，不返工）**：① `WuqingCore` 2 条（`!(wbRedirect && intrRedirect)`、`ack without intr.valid`）+ `WuqingWriteback`/`WuqingWbQueue` 4 条 kill（dropped non-young / retained young）按定义恒真（`pipeEmpty` 已含 `!wbRedirect`、`keep = !isYounger`），与 `ISS-m21-025`（053 恒真断言）同类，并入该 issue；② `async_cases_check.py` 的 `acks==13`、`checkpoint count==20` 是测试设计常量（非恒真、有可达 FAIL），后续可由 `async_cases.S` 段落现场导出。

## 审阅记录

#### 第 1 轮 engineer 自审
审查 `WuqingCore`/`WuqingWriteback`/`WuqingMemory`/`WuqingBuses`/`WuqingExecute`/`WuqingId`/`WuqingParams`/`WuqingBench`/`WuqingConfigs`、证据脚本与文档后的 finding 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 WB holding 首次实现未在 `redirectPulse` 清 `cfxPendingReg`，trap/cfx2rc/escape 触发 `WuqingWriteback: cfx pending cleared early` 断言 | ✅已修 | `redirectPulse` 同时清 `redirWaitR`/`redirGotR`/`cfxPendingReg` | trap/escape/cfx2rc/cfx2rd 定向镜像 rc=0、断言 0；275/40 零差 |
| F2 `swym` 原仅单拍、无原子等待，异步中断可在 `swym` 期间进入 | ✅已修 | `WuqingExecute` 标 `out.swym`；`WuqingMemory` 增 `SWYM` 状态（1+N 拍）并纳入 `curValid`；异步边界等 `pipeEmpty` | async 镜像 swym 检查点（causeIp≠swym_ip、后续结果一致）、`struct_check` 88 项 PASS |
| F3 MEM 仍保留 Gewu 端口/判权与事件，`MemToWb` 缺 cfx 载荷且含 MEM 预计算 redirectTarget，不符合 3A | ✅已修 | 删 `WuqingMemory`/`WuqingMemExcept` Gewu 端口；`MemToWb` 增 `cfx*`、去 `redirectAtWb/redirectTarget`；WB 加 `sCheck/sEvent` 提交+holding 与单口仲裁 | `struct_check: checks=88 fail=0`；275/40 零差；6 个 cfx/trap/escape 定向镜像签名全等 |
| F4 `WuqingCore`/`Memory`/`Id`/`Params` 头注释与附录 C/D 仍残留旧 MEM Gewu 写、二源 kill/`killHold` 描述 | ✅已修 | 注释改为 WB 提交/单口/异步边界口径，附录 C/D 指向附录 E；重导出补丁 | `doc_checks` PASS；`patch-source-match checked=64 bad=0`；`check-index-blobs` rc=0 |
| F5 证据脚本首版 input-binding 变量名错误、直接 cfx 镜像未对 wuming golden 对账、注入变异 `mem-write` 不可达/`mem-frame` 多文件还原误判/还原后用变异 SV 检查 | ✅已修 | 修 `NEW_GEN` 引用；加 `direct_cfx_check.py`；`mem-write` 注入改 `mem2wb` trap 写路径并加 exact-line 结构检查；`restore_only/restore_diff` 成对还原、恢复检查用基线快照、最终重建后 fresh struct_check | `run.sh` 默认段 47/0；`--inject` 6 路逐条红并 `cp`+md5 还原回绿（pass=49 fail=0） |
| F6 单 `addr` 端口/owner-tag/holding/异步边界断言可达 FAIL 与 `wbq` 序监视复核 | ✅已修 | 加 WB `redirGotR`/owner/端口状态断言、Core `intr` 五项/端口冲突/Gewu 提交拍断言、`wbq` push/pop 序监视；注入实测逐条触发对应 RTL assert | 6 路注入日志分别命中 `interrupt taken with non-empty wbq`、`interrupt taken before older pipeline instructions committed`、`Gewu commit outside WB commit beat`、`redirect before Gewu registered redirect.valid`、`Gewu commit outside WB commit beat`、`cfx pending without cfx WriteBusy` |

自审判决：全部 finding 已修，无未修项；任务状态 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（均在本 worktree 仓库根执行；证据 = 运行期证据目录内的 `run.sh`；日志 = 运行期日志目录内 `m21-chipyard-054-reviewer-{default,inject,inject2,restore}.log`，四份均我本人生成）
1. `run.sh` → **rc=0，`=== summary: pass=47 fail=0 ===`，`^FAIL` 0 行**；实测：`struct_check: checks=88 fail=0`、`compare_signatures: 275 images, 0 failing`、`trace_report: 40 cases, 0 failing`、`patch-source-match: checked=64 bad=0`、`sv-compare(main/async): fresh=351 evidence=351 mismatch=0`、非零 `trace-id` 0 处、`cycle_record: {"total_instruction_spans":3501073,"total_instructions":537623,"mul_first_write_min":13,"div_rem64_first_write_min":71,"cfx2rd_gap_median":12.0}`、WB `source checkpoint count 25`、MEM `43`、async `20`（`acks=13`、`min_hold=2`、`captured=20 pulses=20`）、专项 7 族 `matches golden` 合计 **79**、6 个 cfx 镜像签名 vs wuming golden 与 holding 逐个 PASS；与 engineer 留存日志做哈希归一 `diff` → **完全一致**。
2. `run.sh --inject` → **rc=0，`pass=49 fail=0`，`^FAIL` 0 行**；6 路注入红逐条命中 `interrupt taken with non-empty wbq` / `interrupt taken before older pipeline instructions committed` / `Gewu commit outside WB commit beat`(×2) / `redirect before Gewu registered redirect.valid` / `cfx pending without cfx WriteBusy`；还原 `source md5 equals baseline`、`diff name set unchanged`、`restored structural check green` 逐条 PASS；日志与 engineer 版本 diff 一致。
3. **独立注入（我自选，非 engineer 6 路）**：交付源 `WuqingCore` `id.io.cfxRdata := gewu.io.rdata` → `0.U`（注入前 `cp`+md5 `da33a416…` → 后 `3870a40d…`）⇒ 重跑**同一** `run.sh` → **rc=1，`pass=17 fail=30`**，红跨四层：input-binding（补丁≠私有树 / 证据源≠交付源 / SV 对账 mismatch）、定向 WB/MEM/async、6 个 cfx 镜像 `rc=255`+签名不符、`275`/专项/`40` trace 全 FAIL、`check-patch-tree`/`check-source-state` rc=2；⇒ `cp` 还原、md5 复等 `da33a416…` ⇒ 再跑同一 `run.sh` → **rc=0，`pass=47 fail=0`，`^FAIL` 0 行**（回绿）。证明 275/40/定向/门控层非恒真。
4. 主工作树执行 `run.sh` → **rc=2** + `refusing to run in the main worktree`；我自跑门控 `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-manifests-guard` **rc=0**；`check_task_number_refs.py --root .` → `PASS (0 hits)`；私有树 `check-patch-tree` → `13 patch set(s), 547 patches OK`、`check-source-state` → `chipyard: OK HEAD=596f35191952 count=1 clean=True content=OK`。

**约束核验**：变更集恰 12 文件、逐文件 md5 与开工快照 `md5sum -c` **12/OK**；`sdd/` 0 改、Gewu/wuming 补丁 0 改、`git diff --cached` 空、`git log master..HEAD` 空、`git ls-remote origin m21-chipyard-054` 空（未 push）、HEAD 仍 `bdb77a08b`、主仓 status 干净。Gewu 复用：直接接共享 `GewuFile`（`addr/wEn/excp/escape/intr` 全由 WB 驱动），无 wrapper、无状态复制；`cfx2rd` 保持 ID 组合读 + `id2ex` 捕获（`cfxHold` 按 `cfxPortBusy/cfxWriteBusy` stall）；单 `addr` 口 `gewuAddrEn = state===sCheck||sEvent`，`cfxPortBusy/cfxWriteBusy` = WB pending（`cfxPending`+`cfxOwnerSeq`）∪ `id2ex/ex2mem/mem.cur/mem2wb` 在途；`intr.ack := intrRedirect`、`causeIp := boundaryIpR`（边界后继），Gewu 侧 `intrAckFire`/`entryWindow` 使 `intr.valid` 落下、源 pending 只由 `cg16 rc18` 软件 ack 清 —— 与 057 协议一致。架构写迁 WB：`WuqingMemory`/`WuqingMemExcept` Gewu 端口/判权/事件全删（源侧 `memory-no-intr-sampling`、`core-no-mem-gewu-path` 与 SV 侧 `sv-memory-no-gewu-ports` 三断言过），`MemToWb` 增 `cfx*`、删 `redirectAtWb/redirectTarget`，`faultResult` 只带 `exc/excInfo`；WB `sIdle/sCheck/sEvent/sPush` 单提交拍，holding 等 Gewu 寄存 `redirect.valid` 后在 `state===sIdle && wbq.io.empty` 发单拍 redirect，`commitBusy` 含 `redirWaitR` 经 `mem.io.hold` 挡 MEM。异步边界：`pipeEmpty` 八项 + `intrIssueHold` 停发射 → 单拍 `ack` 并按 `intr.vector` 重定向；`flushYoung`/`killSeq` 第三源齐（`Mux(intrRedirect, boundarySeqR, …)`），不 flush wbq；`SWYM`（1+N 拍）入 `curValid`；`asyncIntrProfile` 默认 false、生产 `hart=None`（`elab-gewu-prod-no-hart: cfx=3,63` 过），仅 `WuqingTinyAsyncConfig` 开 `cfx_hart`。051/052/053 接口保持（275/40/专项零差）。完成区 7 行、无运行期路径、状态 `待验收`、第 1 轮自审在案；台账「进行中」行在案（派单 2026-12-15 15:09）。未提交、未 push、未改交付文件（除本审阅记录）。

**非阻断发现（记档，不返工）**：① `WuqingCore` 的 `assert(!(wbRedirect && intrRedirect))`、`assert(gewu.io.intr.valid, "…ack without intr.valid")`，以及 `WuqingWriteback`/`WuqingWbQueue` 的 kill「dropped non-young / retained young」四条，按定义恒真（`pipeEmpty` 已含 `!wbRedirect`；`keep = !isYounger`），与 `ISS-m21-025`（053 恒真断言，open/P3）同类，建议并入该 issue；② `async_cases_check.py` 的 `acks == 13`、`checkpoint count == 20` 是测试设计常量（可由 `async_cases.S` 段落现场导出），非恒真、有可达 FAIL。

**判决：Accepted**。快检查（门控、静态、输入绑定、脚本审阅、注入）全部由我本人重跑取证；长跑证据按「输入绑定 + 抽样 + 注入」核过，且额外做了全量重跑（输入绑定 7 项 PASS、SV 逐 md5 对账两配置 mismatch=0、新 sim 实跑全部证据）。

**055（新结构周期重标与参数回写）可派**，注意：① 重标基准只用 `WuqingTinyTraceConfig` 的 `cycle-record.json`（本次 report-only：spans=3501073 / inst=537623 / mul 13 / div 71 / `cfx2rd` gap median 12.0），**不得**把 `WuqingTinyAsyncConfig`（多 `cfx_hart`、核内 `archTime` 每拍自增）的拍数回写生产参数；② S12–S18 与重定向惩罚须按新结构重定：同步异常/escape 现为 `sCheck(1)+sEvent(1)+holding(≥2，等 Gewu 寄存 redirect)+wbq 排空+单拍 redirect`，旧 MEM 口径作废；③ `cfx2rd` gap 12 是单口仲裁/在途写 stall 的**中位实测**，回写须标为实测值并注明生产 Tiny 无异步源；④ 若 055 覆盖异步剖面，须显式标注 `asyncIntrProfile` 为测试专用、不入生产参数。
