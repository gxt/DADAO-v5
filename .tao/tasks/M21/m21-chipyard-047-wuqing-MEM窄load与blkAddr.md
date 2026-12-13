# m21-chipyard-047: wuqing MEM 窄 load 旧值合并 + `cur_blkAddr` 族

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-046`（数据来源）
**可并行分片**：否（`WuqingMemory` 单写者）
**预估**：8–12 h（含一次 100 MHz P&R）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（046 后实测）

046 把 `wbq→pushEntry` 主锥切掉（8→0）后，100 MHz 改后 **−1.188**（candidate；046 合并后的 canonical 为 **−0.405**，master `e2aeb4d7e`），剩余两组：

1. **窄 load 旧值合并锥**：`wbq→pushEntry` **11.054/21**、`cur_*→pushEntry` **11.131/19**；成因是响应拍组合取 `io.auxData`（RMW 旧值）——要改采样点或再 +1 拍。
2. **`cur_blkAddr→dData` 族**：top-100 里 **40 条**，是改后 WNS 的实际限制族（`id2ex_ctrl_opWidth→pushEntry_data` 33、`id2ex_ctrl_mem→mask_*` 25 也在同域）。

## 目标

先分解两组，按“对 WNS 的贡献”选一个最小切法先做；另一组在完成区登记顺延：

- A（RMW 旧值）：把窄 load 的旧值采样点提前一拍（或显式 +1 拍），切掉 11.054/11.131；
- B（`cur_blkAddr` 族）：`blkAddr`/`opWidth`/`mem` 控制在上游寄存或降扇出，先 probe 确认是否门级深度还是放置。

## 验收

- 两组各给 20–30 级分解与贡献（top-100 条数、WNS 限制者）。
- 选定组的实现与理由；未选组写清顺延原因。
- 功能：275/275 + trace 40/40；窄 load/`ldm`/`stm`、块复制/分类、`cs.*` 不回归（三态）。
- 周期：同镜像 A/B 逐镜像相等；若选 A 的 +1 拍，显式重标 S12–S18。
- 100 MHz P&R（同 flow），g1–g8 + 新键；与 canonical **−0.405** 比较；族换源统计。
- 注入：回退改动 ⇒ 锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；只改 `hdl/chipyard/{patches/**,series,changelog.md}` + `docs/core-wuqing-microarch.md` + 任务书；不改 `sdd/spec/`/`sdd/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。
- P&R/仿真后台 + 日志 + `*_EXIT`；一次收不了口写「进度/待续」。

## 参考（只读）

- `m21-chipyard-046` 的完成区、probe 与 `segments.py`；
- `m21-chipyard-037` 的 A/B 与 `m21-chipyard-010` 的负结论。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 pass=53 fail=0、`--inject` pass=10 fail=0；275/275 签名（golden=wuming RTL）+ 40/40 逐字段 trace + 44 例 `cs.*`/`sc.*`/control-flow + 96 例 ldm/stm/块复制/分类/RAS（1713 检查点、321 故障槽）在 pre/post/还原三态全绿；S12–S18 20/20 且三态 asserted families 全等；同镜像 A/B **275/275 逐镜像零拍差**（exec `{0: 103262}`、gap `{0: 102987}`、合计 2804278 拍）。
**修改文件**：`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingMemory.scala.patch`、`hdl/chipyard/changelog.md`、`docs/core-wuqing-microarch.md`、本任务书；脚本/日志/三臂 dcp/四份模拟器在运行期证据目录。
**验收结果**：
- 两组分解（canonical −0.405 的 routed dcp）：B 族 = `blkIdx→dData` 24 条（10.385 ns / 21 级）+ `cur_blkAddr→dData` 1 条（10.181），三段 **4.040**（地址加法器 + 读地址选择）/ **3.552**（RF 63:1 读出）/ **2.570**（`auxVal→dData`）；A 组 = `wbq→pushEntry` 9.611、`mem/cur→pushEntry` 9.565（+0.42/+0.30，不违反），`opWidth→pushEntry` 10.108（−0.095）属 EX 控制扇出。046 AltSpread 放置把 B 族换成 `cur_blkAddr→dData` 40 条（11.240 / 19）。
- 选型 **B**：`auxIdx` 去对齐比较器（`when(store)` 移出 `!aligned`）+ load 请求 `wdata=0`，**0 拍**；A 顺延（canonical 下不违反；`rf` 辅助读口无 WB 旁路，提前采样会读旧值）。
- 100 MHz（032/044 flow）：pre **−1.188** / −1512.826 / 5284 → post **−0.424** / −185.507 / 1610，LUT 100307→100280、FF 47680→47699；ΔWNS **+0.764**、failing **−69%**。canonical −0.405 属 M19 flow（runtimeoptimized/Explore），postc 同 flow 复测 **WNS +0.011 / failing 0**（100 MHz 达标）。
- probe：`b1` 11.240/19→**7.337/6**、`b2` 11.131/19→**无路径**、`b4` 11.216/19→**9.798/18**（离开 top-100）；`a1` 8.634、`a2` 9.118。族换源 top-100 `cur_blkAddr→dData` **40→0**；新 worst `mrptrReg→sourceMask` 47（−0.406）/`mrptrReg→nbusy` 31（−0.394）/`id2ex_ctrl_opWidth→pushEntry_data` 10（−0.424）。
- 注入：源回退 ⇒ 重导出 `WuqingMemory.sv` 回 pre md5 `c37c46f6…`、该臂族 40 条与 11.240 ns 重现；`cp`+md5 还原回 post `3180a69a…`，与节点载荷逐字节相同。
- 门控：私有树 `check-patch-tree` **0 problem（13 set / 544 patch）**、`--source-state` chipyard **base+1 clean content=OK**；changelog/index-blobs/knowledge/manifests rc=0；未改 `sdd/spec/`/`sdd/contracts/`，未提交/未 push。
**新发现/坑**：① 该族不是地址/移位锥，而是**辅助读口选择器吃到对齐比较器**（Chisel 末尾连接把 `aligned` 并进 `auxIdx`）；② canonical −0.405 与两臂**不同 flow**（M19 runtimeoptimized/Explore vs 032/044 default/Default），直接对比会把 flow 差算成 RTL 差；③ `rf` 辅助读口无 WB 旁路 ⇒ 窄 load 旧值只能在响应拍取；④ 同载荷跨节点（server208 / zzx202 16 线程）P&R 逐位复现（pre 与 046 post 臂数字全等）。
**遗留问题**：① 窄 load 旧值合并未切（改后 8.634/9.118 ns，非限制者）；② 新 WNS −0.424 由 `mrptrReg→sourceMask/nbusy` 与 `opWidth→pushEntry_data`（EX 控制扇出）限制，已不在 MEM；③ 只测 100 MHz。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：自主逐行审查（全局 `subagent_depth=1`）。对象 = `WuqingMemory` 的 BLK 请求改造、`auxIdx`/`wdata` 网表、导出补丁、证据脚本与 docs/changelog 回填。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 走 `store` 的 `auxGrp/auxIdx` 移出对齐分支后，MALIGN 拍也驱动读地址（原先为 0） | ✅已修（确认无影响） | 读值只在 `otherwise` 的请求拍使用；MALIGN 走 `raiseFault` 不读 `auxVal` | 网表 `auxIdx` 选择器不含 `aligned`；275/40 三态全绿 |
| F2 load 请求 `wdata=0` 改动 `dbgReqWdata`（原先为 `auxVal`） | ✅已修（确认无消费者） | 仅 `WuqingBench` 端口引出，trace 不打印/不解析 | `rg dbgReqWdata` 仅 IO 连接；40/40 trace 与 golden 相等 |
| F3 首次 `savefpga post` 与 post Verilog 构建并发执行，生成物缺 `*.top.mems.v`（318→317 文件） | ✅已修 | 杀掉交叠的 sim 链，串行重建 post 后重存，载荷 318+1 | 两臂 payload manifest 仅差 `WuqingMemory.sv` |
| F4 `run.sh --inject` 的节点写死 zzx202（post 载荷在 server207）⇒ ssh 校验 missing | ✅已修 | `POST_NODE` 变量（默认 server207） | 注入段 `staged P&R payload netlist md5` PASS |
| F5 默认段「pre 携带 blkIdx 族」判据写死 blkIdx（该放置族源是 `cur_blkAddr`） | ✅已修 | 判据改 `blkIdx+cur_blkAddr` 之和 | 复跑默认段该条 PASS |
| F6 `build.sh` 的 `sim` 目标不存在（应为 `default`）、sim 存档名用 `state-$tag` 与 run_func 期望不符 | ✅已修 | 目标映射 `sim→default`、存档改 `state-trace-*` | 四份模拟器构建 rc=0、还原态 md5 与 pre 相同 |
| F7 注释含辩解句（「folding it … puts the address adder on the read path」） | ✅已修 | 只留约束「`auxIdx` 不得依赖 `aligned`」 | 重导出补丁 716 行；网表逻辑未变 |
| F8 canonical −0.405 与两臂**不是同一 flow**（M19 的 runtimeoptimized/Explore vs 032/044 的 default/Default），直接比会把 flow 差算成 RTL 差 | ✅已修 | 增加 `postc` 臂（同 M19 flow 复测）：**WNS +0.011 / failing 0**（100 MHz 达标）；run.sh 里 canonical 只作报告、同 flow 的 postc 才做判据 | 运行期 `timing-postc.json` |

**判决**：F1–F8 已修并复验，任务状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**方式**：只读独立复核——重跑运行期证据目录内的 `run.sh`（默认段与 `--inject` 段）、独立重建功能证据、两处独立反例注入；命令均在任务 worktree 执行。

**重跑记录（我自己的输出与退出码）**
- `run.sh` → `=== summary: pass=53 fail=0 ===`，`EXIT=0`。关键行（逐条核对完成区数字）：三态 `signature 275/275`、`trace 40/40`、`target 44/44`、`S12-S18 20/20`；`NAMED 96 ok=96 checkpoints=1713 fault_slots=321`；`cycle A/B exec {0: 103262} gap {0: 102987}`、`CYCLE-TOTAL post=2804278`、`same_families: equal`；`TIMING pre −1.188/−1512.826/5284`、`post −0.424/−185.507/1610`、`postc 0.011/0.0/0`；`FAMILY pre cur_blkAddr→dData=40 / post=0`、新 worst `mrptrReg→sourceMask 47 (−0.406)`、`→nbusy 31 (−0.394)`、`opWidth→pushEntry_data 10 (−0.424)`；五道门控 rc=0。
- `run.sh --inject` → `pass=10 fail=0`，`EXIT=0`：回退源 `bed4851b…` → 重导出网表 `c37c46f6…`＝记录 pre 臂；还原源 `a24c1350…`、post 网表 `3180a69a…`、节点载荷 md5 一致。
- 独立功能重建（pre/post 两臂各 275 图 + 40 例 trace，输出落审查临时目录）：`compare_signatures: 275 images, 0 failing`×2、`target_cases: 44 cases … 0 failed`×2、`trace_report: 40 cases, 0 failing`、`diff_cycles … expect=0 images=275 matched=275`；named 96 例全绿，另抽 20 例（ldm3 / stm3 / 块复制 cs6 / classify2 / 窄 load4 / lr+sc2）全部 `rc=0 且 checkpoints>0`。
- 独立注入①（源/网表层，改被测产物）：把 `when(store){auxGrp,auxIdx}` 移回 `!aligned` 分支（保留 wdata Mux）→ 网表 md5 `76d36bf6…`（≠pre≠post），`auxIdx` 选择器回到 `_GEN_35 = ~_GEN_31 | (|_GEN_32) | ~store`，对齐 AND-reduce 重新进入读地址锥（根因复现）。
- 独立注入②（断言层，重跑同一脚本）：post 臂 top-100 报告换成 pre 臂 → `FAIL: family: post top-100 MEM aux-read family count (blkIdx+cur_blkAddr) (expected=0 actual=40)`，`=== summary: pass=49 fail=4 ===`，`EXIT=1`（另 3 条 FAIL 是注入期私有树脏/多余文件触发的 patch-tree、source-state，非脚本恒真）。
- 还原回绿：`cp` 回源 `a24c1350…`、回报告 `70a38b73…`（md5 对账，注入备份已删）→ `run.sh` `pass=53 fail=0` `EXIT=0`、`run.sh --inject` `pass=10 fail=0`；重导出 post 网表 `3180a69a…`，gen-collateral 369 文件与记录 post 快照逐字节相同。
- 实现核对：补丁抽出正文 md5 `a24c1350…`＝运行期源；pre/post 网表 `reqValid = _GEN_31 & ~(|_GEN_32) | _GEN_20` 逐字相同（fire/握手未动）；pre `auxIdx` 含 `(|_GEN_32)`、post 不含；load `wdata=0` 唯一消费者是 `WuqingCore` 的 `Mux(dReq.we, putBits, getBits)` 与无消费者的 `dbgReqWdata`；辅助读口 `io.auxData` 无 WB 旁路（`WuqingId` 只给操作数 `readValue` 旁路）。
- 输入绑定：两臂 vivado 日志 `synth=default|runtimeoptimized / place=AltSpreadLogic_high / route=Default|Explore`、`FREQ_MHZ=100`（postc 与 canonical 逐项同）；节点载荷 `post/postc=3180a69a…`、`pre=c37c46f6…`；载荷清单两臂 324 行仅差 `WuqingMemory.sv`；`check-patch-tree` 13 set/544 patch OK、`--source-state` content=OK；主工作树执行 `run.sh`/`build.sh`/`run_func.sh`/`synth.sh` 均 `rc=2` 拒绝。

**约束核验**：变更集＝未提交 ∪ `$BASE..HEAD`，恰 4 文件（本任务书、`docs/core-wuqing-microarch.md`、`hdl/chipyard/changelog.md`、`WuqingMemory.scala.patch`），`sdd/spec`/`sdd/contracts` 0 改；HEAD 仍 `4f19296fd`、无 upstream、未提交未 push；完成区 13 行、全文无运行期路径；新增注释仅「`auxIdx` 不得依赖 `aligned`」「load 不带写数」两句契约、无任务号（`check_task_number_refs` 0 hits）；快照对账：验收前后 `git status --porcelain -uall` 同为上述 4 行。

**判决：Accepted**。0 拍、族 40→0、pre/post/postc 三组数字、275/40/44/96 与 1713 检查点均由我独立复现，未发现凑绿或越界。遗留交 architect：① A 组顺延合理——canonical 下 +0.42/+0.30 不违反、切后 a1/a2 8.634/9.118 <10 ns，且辅助读口无旁路、提前采样需 +1 拍或语义窗口，按任务书「另一组登记顺延」另立；② 新 worst `mrptrReg→sourceMask/nbusy` 47/31 与 `opWidth→pushEntry_data` 10（−0.424，032/044 flow）不在 MEM，建议另立或并入既有 timing 候选，并把「047 合并后 canonical 同 flow 复测」列为合并后必做；`postc +0.011` 按单次 P&R 只作 100 MHz candidate（余量 11 ps、044 实测同载荷不同放置可差 1.2 ns），合并后复测确认。
