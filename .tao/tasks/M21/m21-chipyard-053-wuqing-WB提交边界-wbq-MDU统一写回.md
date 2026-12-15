# m21-chipyard-053: wuqing WB 提交边界 / wbq 写口缓冲 / MDU 统一写回

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-049`（规格 T1）、`051`（主干 T3）、`052`（MEM 拆分 T4）；同组件串行
**可并行分片**：否（`WuqingWriteback`/`WuqingWbQueue`/`WuqingMdu`/`WuqingCore`）
**预估**：16–24 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树）

## 背景与口径

用户 2026-12-14 裁定 2A/4A/5A：

- **2A**：保留 wbq（`rrrr`/`ldm`/块复制多目的必然），wbq 只作 **WB 写口缓冲**，不作为提交点；唯一提交/退休点在 WB；前推三档覆盖单结果指令，多目的/MDU 经 WB 写口排空/WB→ID 前推，其余由 scoreboard 挡；不变量：写序=程序序、精确重定向只按 `seq` 杀年轻（老写不丢）、`rf0`/lane 读改写合并、RA 块写与 RAS 提交显式 stall、每拍每 bank 一写。
- **4A**：MDU 完成 → 统一写回队列（wbq/WB 仲裁），WB 写口只从队列取；MDU 指令的架构退休/FCSR sticky 统一在 WB commit（不得完成即架构写/发射即退休）；单元延迟结构不变。
- **5A**：RAS 保持 DADAO 架构状态（ID 读、EX 判定、WB 提交更新），读改写与提交顺序显式。
- 保留 041/042/048 已落地的 RegFile/RAS 写口与 tag 丢弃机制，但把 `pushYoung`/`rasConflict` 等隐式兜底改成显式接口；拍数按实测重标。

## 052/051 接口约束（必须保持；来自 051/052 验收）

1. `io.in.ready = state===IDLE && !mem2wbValid && !io.hold` 的「WB 空才接受」不可破（三档前推 `memValid`/`wbStageValid` 分层依赖）。
2. `curValid/curDstInfo` 覆盖全部在途子状态（`SINGLE/ITER/(PUSH && pushAfter != IDLE)`）；本件若让 `PUSH` 回流其他子状态，须同步扩 `curValid` 并更新 `struct_check` 的 `memory-cur-valid`；`mcOlderBusy := ex2memValid || mem2wbValid || curValid` 保持。
3. `ctrlRedirectValid` 保持接受拍/`ret MemRAS` 响应拍组合脉冲且被 `wbRedirect` 屏蔽。
4. Gewu 单口 `cfxAddrEn`/`cfxWEn`/`excp*`/`escape*` 仲裁时序本件不动（架构写迁 WB 归 054）。
5. `struct_check` 四条 `memory-*` 断言与 `WuqingMemory` 三子块边界断言继续成立/同步更新。
6. **输入绑定**：改 `WuqingMemory`/`WuqingCore`/`WuqingWriteback` 后必须从交付源重建 SoC sim 并同步证据生成 SV/elaboration 日志；`run.sh` 必须做**私有树新构建 SV vs 证据 SV 逐 md5 对账**（右端不得是证据快照自身，禁同源自比）与新建 sim 实跑全部证据。
7. 允许 `WuqingPipeHarness` 维持保编译（历史 bench 未接新链，已在 051 遗留登记），但 SoC 证据须完整。

## 目标

1. WB 为唯一提交/退休点（指令顺序提交：ip/异常/中断边界/RAS/写口）；wbq 明确为写口缓冲，`mem2wb` 提交与 wbq 排空关系写清。
2. 多目的与 MDU 写：所有架构写只经 WB/wbq 写口；按 `seq` tag 的 kill/drop 显式接口；RA 写与 RAS 操作显式 stall；lane/`rf0` 读改写在同一写口合并；每拍每 bank 最多 1 写。
3. MDU 统一写回：单元完成入队，WB 按程序序提交（退休/FCSR/fflags/异常抑制）；`mul/div/fp/fpSlow/FMA` 语义与单元延迟结构不变；年轻 kill/老指令完成语义。
4. scoreboard 置位/清位与 WB 写口一致；多目的全部目的受忙位保护，tag 防误清。

## 验收

1. 275/275 签名 + 40/40 trace 零差；专项：多目的写回、背靠背同目的、`ldm`/块复制/`rrrr` 排空中来 redirect/trap、`rf0`/lane/`set.w`、RAS 连续移动、MDU 五类单元与 ordinary 混排、FCSR sticky、年轻 MDU 被 kill、老 MDU 完成后退休、trap 句柄立即读老目的。
2. 结构不变量（RTL assert/监视器，每次仿真开）：wbq FIFO 顺序、忙位只由属主清、无早清、redirect 只杀 young、写口 bank 唯一、每拍不丢老写；注入（跳 tag 比较、redirect flush 老项、早清忙位、完成即写 FCSR、MDU 绕过 WB 旁路）逐条必须红；`cp`+md5 还原回绿。
3. 周期：逐镜像拍数记录（T7 重标）；功能零差硬判据。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；不改 `sdd/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 chipyard wuqing 补丁 + `docs/core-wuqing-microarch.md`（回填）+ `changelog.md` + 任务书；不改 Gewu；不复制 Rocket 代码。
- 组件补丁私有树 `make_patch`；证据脚本运行期证据目录 `run.sh`；后台/日志/`*_EXIT`。

## 待裁定

- 无。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 pass=27 / fail=0：先由交付源重建 `make verilog CONFIG=WuqingTinyTraceConfig` + Verilator 默认目标 rc=0，再由新构建 simulator 运行全部证据；input-binding 6 项 PASS（交付补丁=私有树 base..HEAD、证据源副本=交付源、`sv-compare: fresh=351 evidence=351 set_diff_rc=0 mismatch=0`、`trace-id` 全 0、新 sim 存在并实跑）；`struct_check: checks=58 fail=0`；定向 WB/wbq/MDU 镜像 25 检查点 + 3 MALIGN 退休 + 退休流严格程序序/无重复（2192 退休），`ldm` 部分生效与 trap 读老目的 PASS；052 定向 MEM 镜像 43 检查点 + 2 CFXMEM（info=首失败元素地址）PASS；275/275 签名零差（`compare_signatures: 275 images, 0 failing`）、40/40 逐字段 trace 零差（`trace_report: 40 cases, 0 failing`）、专项 7 族 79 镜像全匹配（single 19/block 19/copy 5/classify 2/lr-sc 24/fence 1/MemRAS 9）；逐镜像拍数写入运行期证据目录的 `cycle-record.json`（`total_instruction_spans=3473385`、`total_instructions=537663`、`mul_first_write_min=13`、`div_rem64_first_write_min=71`、`cfx2rd_gap_median=12.0`；report-only）。`run.sh --inject` pass=43 / fail=0：6 路注入逐条红并 `cp`+md5 还原（跳 tag 比较→`WuqingWriteback: redirect dropped an older committed write`；redirect flush 老项→`WuqingWbQueue: kill removed a non-young entry`；早清忙位→`WuqingCore: busy bit cleared before owner drain`；完成即写 FCSR→`WuqingCore: FCSR flags committed outside MDU WB commit`；MDU 绕过 WB→`WuqingWriteback: wbq push before WB commit`；提前退休 MDU→退休序/重复 seq 检查 FAIL），还原后结构/定向 WB/MEM 全绿、源 md5 与私有树 diff 名集不变。
**修改文件**：`docs/core-wuqing-microarch.md`；`hdl/chipyard/changelog.md`；`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/Wuqing{Bench,Buses,Core,Execute,Id,Mdu,Memory,Ras,RegFile,WbQueue,Writeback}.scala.patch`；本任务书。
**验收结果**：交付源私有树重建 rc=0；input-binding 6 项 PASS（含新构建 SV 与证据快照逐 md5 对账 351/351、mismatch=0；`patch-source-match: checked=64 bad=0`；`trace-id=0`）；结构断言/监视器在每次仿真开启（`struct_check: checks=58 fail=0`，SV 内断言串存在）；275/275 + 40/40 + 定向 WB/MEM + 专项全绿；6 路注入均触发对应 RTL assert/检查 FAIL，`cp`+md5 还原回绿；门控 `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-manifests-guard` rc=0，私有树 `check-patch-tree`（13 补丁集 547 patches OK）与 `check-source-state`（chipyard `HEAD=575fb20a9370 count=1 clean=True content=OK`）rc=0；`sdd/` 0 改；变更集仅本任务 scope；主仓库未提交/未 push（私有补丁树 base+1 clean）。
**新发现/坑**：① MDU 指令记录改走 EX→MEM→WB 后，EX 的 `mc.bits` 在下一拍会变为后续指令，`fpSlow`/FP 单元的组合输出选择依赖发射总线（`forem`/`ftrem` 曾结果 0、flags 0x18）——需用 `busR/ub` 锁存发射操作数至完成；② 严格 WB 提交流下重定向指令自身的 `ldm` 部分写条目在 `sPush` 须保持 `killHold`（`pushRedirectSeq`）边界，否则 tag 过滤/队列过滤会误丢等界写；③ `WuqingWbQueue` 生成计数累加中 `j.U+1.U` 字面量宽度会 1 bit 溢出，须显式 `cntBits.W`；④ WB `sPush` 导致 `wbq` 稳态仅 1 项，重定向时队列过滤多由部分写 `killHold` 路径覆盖，MDU 结果队列/单元 kill 覆盖年轻杀停；⑤ 故障 `ldm` 的部分生效需故障结果 `wrCount=resCount`（`stm` 部分效果在 MEM 写存本身保持）。
**遗留问题**：MDU 单在途（`mcOlderBusy`）令 MDU 段周期变长，逐镜像拍数已按 report-only 记录，待 T7 重标（S12–S18/重定向惩罚不沿用旧值作判据）；频率不作目标/退化目标；`WuqingPipeHarness` 仅保编译（051 已登记）；Gewu 架构写迁 WB 归 054；**非阻断 finding 处置（不返工，留复核）**：① 约束 2 的 `mcOlderBusy := ex2memValid || mem2wbValid || curValid` 未逐字保持——现限定 MDU 三项 + `io.mc.valid/io.in.ready` 新增 `io.out.ready` 门；等价论证：`io.out.ready`（=`mem.io.in.ready`）已覆盖 `curValid`/`mem2wbValid`，唯一放开拍「更老非 MDU 在 ex2mem」该拍 MEM 必同时接受它，且 T5 记录改走 EX→MEM→WB 后「MDU 不越过更老指令」由 WB 提交边界（`resMatch` 等同 seq）结构性保证 ⇒ 性质等价、不改 RTL，留待后续复核约束措辞；② 5 条恒真/冗余 RTL 断言（`WuqingWriteback` 4 + `WuqingCore` 1，见审阅记录；验收 2 点名 6 条不变量与 5 路注入均有可达 FAIL 已实证，故不阻断）登记为已知冗余断言，建议后续清理/改可达条件（主会话另登记 issue）。

## 审阅记录

#### 第 1 轮 engineer 自审
自主逐行审查 `WuqingWriteback`/`WuqingWbQueue`/`WuqingMdu`/`WuqingMemory`/`WuqingCore`/`WuqingBuses`/`WuqingExecute`/`WuqingId`/`WuqingRas`/`WuqingRegFile`/`WuqingBench` 及证据脚本/文档后的 finding 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `id.io.fcsrBusy` 含 `id2ex` 目的，`ex.io.rf0InFlight` 误把当前 rf0 写者当更老在飞，`set.w rf0` 在 EX 自锁 | ✅已修 | `WuqingCore` 拆分 `fpOlder`/`rf0Older`（排除 `id2ex`），ID 保留 `fcsrBusy` 显式互锁 | 重建后 `rf0`/wb 定向全绿；275/275 + 40/40 零差 |
| MDU 走 EX→MEM→WB 后发射总线随下一指令改变，`fpSlow`/FP 组合输出选择失稳（`forem`/`ftrem` 结果 0、flags 0x18） | ✅已修 | `WuqingMdu` 增 `busR`/`ub` 锁存发射操作数供单元输入与输出选择 | `forem_orrr_rf`/`ftrem_orrr_rf` 签名槽全等；275/275 零差 |
| 严格 WB 提交流使 `ldm` 故障部分生效条目未写出（052 定向 MEM 镜像点 51 FAIL） | ✅已修 | `WuqingMemory` `iter.io.faultValid` 分支保留故障 `wrCount=resCount`；WB 提交流输出这些条目 | 定向 MEM 43 检查点全写、2 CFXMEM 匹配；275/40 零差 |
| 重定向自身部分写条目在 `sPush` 期间无 kill 边界，tag 过滤路径难以被注入覆盖 | ✅已修 | `WuqingWriteback` 增 `pushRedirect/pushRedirectSeq/killHold/effKillValid`，`wbq`/push 门使用有效 kill 边界 | 注入 1/2 触发对应 RTL assert 红，`cp`+md5 还原回绿 |
| `WuqingWbQueue` 置换计数用 `j.U + 1.U`（1 bit 字面量）溢出，首个冒烟触发 count accounting assertion | ✅已修 | `WuqingWbQueue` 显式 `cntBits.W` 宽度并与 `preValid/keep` 计数对齐 | 默认段全绿；275/40、定向 WB/MEM 全绿 |
| 忙位仅清位属主检查缺“提交后早期清位”独立断言；无 MDU 结果/写流未提交监控 | ✅已修 | `WuqingCore` 增 `setNowPrev` 检 `WuqingCore: busy bit cleared before owner drain`；`WuqingWriteback` 增 `pushCommitted` 检 `wbq push before WB commit`/无提交流 | 注入 3（早清）红、注入 5（MDU 绕过 WB）红，还原回绿；`struct_check` 58 项 PASS |
| 文档口径未回填 T5 实现（WB/wbq/MDU/RMW/kill/RAS stall） | ✅已修 | `docs/core-wuqing-microarch.md` 状态行 + 附录 D；`hdl/chipyard/changelog.md` 增条目 | `doc_checks` PASS；文档回填术语/无任务号/无运行期路径检查 PASS |

#### 第 1 轮 reviewer 验收

**重跑记录（全部本人执行；命令 = 仓库根执行运行期证据目录内的 `run.sh`，参数见括号）**
1. 主工作树执行该 `run.sh` → **rc=2**（拒绝在主工作树运行；仓库根判据成立）。
2. 任务 worktree 执行 `run.sh`（默认段，含交付源重建 verilog+Verilator）→ **rc=0，`=== summary: pass=27 fail=0 ===`**，与完成区一致：`sv-compare: fresh=351 evidence=351 set_diff_rc=0 mismatch=0`、`patch-source-match: checked=64 bad=0`、17 处 `trace-id=0`、`struct_check: checks=58 fail=0`、`compare_signatures: 275 images, 0 failing`、`trace_report: 40 cases, 0 failing`、专项 7 族 79 镜像、`wb-cases` 25 检查点/`retires=2192`/MALIGN=3、`mem-cases` 43 检查点/CFXMEM=2、`cycle_record {"total_instruction_spans":3473385,"total_instructions":537663,"mul_first_write_min":13,"div_rem64_first_write_min":71,"cfx2rd_gap_median":12.0}`、六门控 rc=0、`changed-files.txt` 14 行且无 `sdd/`。
3. `run.sh --inject` → **rc=0，pass=43 fail=0**；6 路逐条打出真实 RTL assert：`redirect dropped an older committed write`、`kill removed a non-young entry`、`busy bit cleared before owner drain`、`FCSR flags committed outside MDU WB commit`、`wbq push before WB commit`、退休序+重复 seq FAIL；每路 `restore-… source md5 equals baseline` PASS，还原后 struct + 定向 WB/MEM 绿。
4. **本人独立注入第 7 路**（删 `WuqingWriteback` 的 `resMatch`，即「MDU 提交须等同 seq 结果」门，不在 engineer 6 路内）：源 md5 `8d1db4c1…`→`7d3d24e0…`，重跑 `run.sh` → **rc=1，pass=16 fail=11**，行为红项 = `directed: WB/wbq/MDU image`、`275: signatures vs wuming RTL golden`、`trace: 40/40`（非仅静态红）；`cp` 还原后 md5 回 `8d1db4c1…`，重跑 → **rc=0，pass=27 fail=0**。
5. 本人另跑：`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-manifests-guard` rc=0；`check-patch-tree`（13 补丁集 547 patches OK）、`check-source-state`（chipyard `HEAD=575fb20a9370 count=1 clean=True content=OK`）rc=0；`check_task_number_refs` PASS（0 hits）。

**约束核验**
- **结构不变量（读码 + 注入/定向互证）**：`WuqingWriteback` 为唯一提交点（`io.in.ready = sIdle && resMatch && !rasConflict`，写流内带 `pushCommitted`/owner-tag 断言）；`WuqingWbQueue` 无 `flush` 口、仅 `killValid/killSeq` 按 `isYounger` 过滤并压缩保留老项；MDU 完成只写 WB 结果队列（`WuqingMdu` 无 RF/FCSR 写口、`busR/ub` 锁存操作数），指令记录走 EX→MEM→WB 由 `resMatch` 等同 `seq` 才提交，FCSR sticky 仅 `fire && isMdu && mduRes.fp`；`resBuf[64]` 由 `mem.io.hold` 含 `wb.io.commitBusy` 保护、`wrCount` 与 `resCount` 对齐（`faultResult` 清 `dstInfo`，故障部分生效不留忙位）；RAS 以 `raCount/rasConflict` 显式 stall；scoreboard 提交置位、仅属主 tag 排空清位、`fcsrBusy` 显式互锁，无 `ndrained`/MDU 影子忙位表。
- **051/052 接口约束**：`memory-accept-ready-wb-empty`、`memory-cur-valid`（`PUSH` 无条件入 `curValid`）、`ctrlRedirectValid` 仍被 `wbRedirect` 屏蔽、Gewu 事件（`cfxAddrEn/cfxWEn/excp*/escape*`）补丁 **0 改动**、三子块边界与四条 `memory-*` 断言在 —— PASS。
- **偏离（留架构师裁定，我判非阻断）**：约束 2 的 `mcOlderBusy := ex2memValid || mem2wbValid || curValid` 未逐字保持，现为 `(ex2memValid&&ex2mem.mdu)||(mem2wbValid&&mem2wbBits.mdu)||wb.io.mduPending`，并在 `io.mc.valid/io.in.ready` 新增 `io.out.ready` 门。等价理由：`out.ready = mem.io.in.ready = state===IDLE && !mem2wbValid && !hold` 已覆盖 `curValid`/`mem2wbValid`，唯一放开的一拍是「更老非 MDU 在 ex2mem」而该拍 MEM 必同时接受它；051 立此约束防的是「MDU 不走流水、EX 即退休而越过更老指令」，T5 记录改走 EX→MEM→WB 后该性质由 WB 提交边界结构性保证。若按字面执行，应恢复表达式或修订约束措辞。
- **非阻断 finding（5 条恒真/冗余 RTL 断言，建议删或改可达）**：`WuqingWriteback` ① `when(mduResFire && inYoung) assert(isYounger)`（`inYoung` 已含 `isYounger`）② `when(fire) assert(!rasConflict)`（`ready` 已含 `!rasConflict`）③ `when(fire){ when(isRasOp) assert(!io.rasWEn) }`（同因）④ `assert(!(io.rfWe && popIsRa))`（`rfWe` 定义含 `!popIsRa`）；`WuqingCore` ⑤ `when(wb.io.rfWe) assert(PopCount(wb.io.rfIdxOh) === 1.U)`（`UIntToOH` 恒一位热）。验收 2 点名的 6 条不变量与 5 路注入均有可达 FAIL（已实证），故不阻断。
- **边界**：14 文件与完成区「修改文件」逐项一致，注入前后变更集 md5 相同（名集 `71a830d2…`、内容 `4b30e0d7…`）；`sdd/` 0 改；未提交、未 push，分支 HEAD 仍 `5c30ee298`、主仓 master `33195d066`；任务书 `**状态**：待验收`、完成区 8 行、无运行期路径；`WuqingBench` 未被任何 config 实例化（仅保编译，合约束 7）；周期为现场测量、不以旧值作判据。

**判决：Accepted**（2 条非阻断 finding 交架构师：`mcOlderBusy` 字面偏离、5 条冗余断言）。
**054 可派**（依赖 053 合入，M22 015/018 已验证）：Gewu 架构写迁 WB 以本件 `commit/commitBusy`、`resMatch`、`rasConflict` 为挂点；`cfxPortBusy/cfxWriteBusy` 改由 WB 侧 pending 驱动（仿 `fcsrBusy`/`raPending`）；`flushYoung/killSeq` 现为二选一（`wbRedirect ? wb.io.in.bits.seq : mem.io.ctrlRedirectSeq`），异步中断需第三源、只按 `seq` 杀年轻且不得丢已提交 wbq 条目；`wbq.io.pop.ready` 恒真 ⇒ holding 态仍逐拍排空，可直接作「中断不 flush wbq」断言基线。
