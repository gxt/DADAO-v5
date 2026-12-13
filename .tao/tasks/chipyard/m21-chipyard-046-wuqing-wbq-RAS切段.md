# m21-chipyard-046: wuqing `wbq→MEM→RAS→auxData` 锥的 RTL 切段（+1 拍）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-037`（A/B 数据：Explore 臂 12.112/28、剩余结构 ~2.1 ns）
**可并行分片**：否（`WuqingMemory`/`WuqingId`/`WuqingRas` 单写者）
**预估**：8–12 h（含一次 100 MHz P&R + 重标 S12–S18）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（037 结论）

037 的 A/B 证明：放置能解释约 1 ns，**剩余 ~2.1 ns 是结构**。B 臂原始路径逐段实测（自 5.728 ns 起）：

- `wbq→mem` 1.40 ns、`mem→ras` 2.27 ns、**RAS 63:1 读 3.57 ns**、`mem` 尾段 4.89 ns；
- 锥总 12.112 ns / 28 级；切点在 **12.962 ns**（auxData/RAS 读口处）。

## 目标

按 037/reviewer 的首选切法：把 **ID `auxData` / RAS 63:1 读口**在 ID→MEM 边界寄存一档（即 +1 拍），把锥切成 **7.23 / 4.89 ns** 两段（均 <10 ns）；顺带评估 `pushEntry.data` 按源拆分（0 拍、只压尾段，单独不够，作低成本先行）。

- 切段会 **+1 拍**：必须按 036 口径显式重标 S12–S18，并在完成区给「+1 前后」逐项对照；
- 不改架构语义（RAS/前推/异常优先级不变）。

## 验收

- 先给路径逐段分解（037 B 臂原始 28 级），再实施；写清切点与拍数变化。
- 功能：275/275 + trace 40/40；RAS 专项（call/ret/FOLD/spill/RASOF/RASUF）、`ldm/stm`、`cs.*` 不回归。
- **周期**：S12–S18 重测，逐项给出「+1 前后」；同镜像 A/B（改前/改后/还原）验证每族一致 +1（或按实际增量）。
- 100 MHz P&R（同 flow），g1–g8 + 新键 `wbq→pushEntry`/`auxData→…`；与 canonical（当前 −1.614）比较；族换源统计。
- 注入：回退切段 ⇒ 锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；只改 chipyard patches + `docs/core-wuqing-microarch.md` + 任务书；不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。
- P&R/仿真后台 + 日志 + `*_EXIT`；一次收不了口写「进度/待续」。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-037-wuqing-WB入队AB.md` 的 A/B 数据与逐段；
- `.tao/tasks/chipyard/m21-chipyard-036-wuqing-ID第二拍.md` 的 +1 拍重标口径；
- `m21-chipyard-010` 的「压平 mux 无收益」负结论（本次对象不同，需按 probe 判）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **pass=53 fail=0**、`--inject` **pass=9 fail=0**；275/275 签名（golden=wuming RTL）+ 40/40 逐字段 trace + 44 例 `cs.*`/`sc.*`/control-flow + 96 例块复制/分类/ldm-stm/call-ret 专项（1713 检查点、321 故障槽）在改前/改后/还原三态全绿；S12–S18 20/20 且三态 asserted families 全等；同镜像 A/B **275/275 逐镜像零拍差**（exec delta `{0: 103262}`、gap `{0: 102987}`、合计 2804278 拍）。
**修改文件**：`components/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingMemory.scala.patch`、`components/chipyard/changelog.md`、`docs/core-wuqing-microarch.md`、本任务书；脚本/日志/载荷/两臂 dcp 在运行期证据目录。
**验收结果**：
- 逐段（037 B 臂 28 级）：`wbq→mem` 1.398 / `mem→ras` 2.266 / RAS 63:1 读出 3.570 / `mem` 尾段 4.654（+C→Q 0.224 = 12.112 ns）；切点 = RAS 读出（累加 12.487）⇒ 7.458 / 4.654 ns。
- 实现：`auxCaptured`（只在元素读出那一拍使能）+ `pushAuxKind`（push 下一拍取数），`startPush` 加 `auxKind`；读地址/push 握手/fire 拍不变 ⇒ **0 拍**。
- 100 MHz（canonical flow，server208，两臂同 flow 同载荷族）：改前 **WNS −2.960 / TNS −14939.604 / failing 22056 / LUT 100228 / FF 47642**；改后 **WNS −1.188 / TNS −1512.826 / failing 5284 / LUT 100307 / FF 47680**（ΔWNS +1.772、failing −76%）；canonical `b2dea79d4` 基线 −1.614 / −4843.060 / 10944（改后与之比 +0.426）。
- probe：改前 `wbq→pushEntry` **13.149 ns / 30 级**、`auxCaptured` 单元 0；改后 `auxCaptured→pushEntry` **无路径**、`wbq→auxCaptured` **10.138/17**、`auxCaptured→wbq data` **8.637/15**、残留 `wbq→pushEntry` **11.054/21** 与 `cur_*→pushEntry` **11.131/19**（窄 load 合并，未切）；g1–g8 两臂逐项落证据目录。
- 跨度：改后两段跨 **Y 174 / Y 95 行**、route **85.8% / 81.1%**（逻辑各 1.4–1.6 ns）⇒ 切完后剩余差距是放置/floorplan，不是门级深度。
- 族换源：改后 top-100 `wbq/entries_*→mem/pushEntry*` **8 → 0**；前四族 `cur_blkAddr→dData` 40 / `id2ex_ctrl_opWidth→pushEntry_data` 33 / `id2ex_ctrl_mem→mask_*` 25 / `cur_blkAddr→pushEntry_data` 2。
- 注入：回退到改前源 ⇒ 改前臂 `wbq→pushEntry` 13.149/30、`auxCaptured` 单元 0、捕获→push 与捕获→wbq 均无路径（切段断言全红）；`cp`+md5 还原后源 md5 回 `e42b9b60…`，生成网表 md5 `c37c46f6…` 与节点 P&R 载荷逐字节相同。
- 载荷：改前 `dd1a72aa2995`、改后 `7ad25505de48`，两臂**只差 `WuqingMemory.sv`**；改前与 037 的 `2b4fd590eeea` 仅 `GewuFile.sv` 一项不同；三份 trace 模拟器 md5 改前/还原同为 `8797fbe8…`、改后 `4f116452…`。
- 门控：私有树 `check-patch-tree` **0 problem（13 set / 540 patch）**、`--source-state` chipyard **base+1 clean content=OK**；changelog/index-blobs/knowledge/manifests rc=0；未改 `spec/`/`contracts/`/`.tao/contracts/`，未提交/未 push。
**新发现/坑**：① 辅助读口寄存必须**带使能**（只在该元素读出拍写），否则 push 等 `wbq` 时被下一次空读清零——自审发现的真实缺陷；② 切段后第二段落在 **`wbq` 条目 data**（push 在 fire 拍组合取数），`auxCaptured→pushEntry.data` 本该**无路径**（最初断言写反）；③ 切完两段都是**布线主导**（逻辑 1.4–1.6 ns、route 81–86%），`wb` 与 `ras` 纵跨 174 行 ⇒ RTL 切段之后还差放置/floorplan；④ 同网表不同放置样本 WNS 可差 1.3 ns（037 A 臂 −2.960 vs canonical −1.614），单次 P&R 只作 candidate；⑤ `make_patch.py` 用脚本自身路径推仓库根——从 `tools/infra/` 直接调会把补丁写进**主工作树**，必须从任务 worktree 调（已按存档内容 `cp` 还原主树并 md5 对账）。
**遗留问题**：① 窄 load 旧值合并锥未切（`io.auxData` 在响应拍组合，残留 `wbq→pushEntry` 11.054 / `cur_*→pushEntry` 11.131 ns）——需提前一拍读旧值（改 RMW 采样点）或 +1 拍，属独立任务；② 100 MHz 仍红（−1.188），剩余为 `cur_blkAddr→dData`（40 条 top-100）与 `wb↔ras` 174 行跨度，需 floorplan/放置或另立切段；③ 只测 100 MHz，50 MHz 未重跑。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：自主逐行审查（全局 `subagent_depth=1`）。对象 = `WuqingMemory` 的 `auxCaptured`/`pushAuxKind`/`startPush`/COPY/CLASSIFY/分类器接线、导出补丁、probe 与证据脚本、docs/changelog 回填。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `auxCaptured` 无条件赋值 ⇒ `wbq` 满时 push 等拍期间被下一次（空）读覆盖，块复制/分类可能推出错值 | ✅已修 | 捕获改为只在 COPY/CLASSIFY 读出拍使能 | 生成网表 `if (_GEN_18) auxCaptured <= auxVal`；275/40 与三态零拍差 |
| F2 分类器输入曾在 CLASSIFY 状态内驱动，push 在下一拍 ⇒ 读到 0 | ✅已修 | `classifier.io.in := auxCaptured` 常驱动、`isFo` 取 `cur.opWidth` | 网表 `pushAuxKind==2 ? classifier_out : …`；`ftcls`/`focls` 镜像通过 |
| F3 `pushAuxKind` 只在 fire 清 ⇒ flush / pending 推进后残留 | ✅已修 | flush 与 pending 分支一并清 0 | 网表三处 `pushAuxKind <= 2'h0` |
| F4 push 的 trace 打印 `pushEntry.data`（aux 拍是占位值） | ✅已修 | 改打 `io.wbqPush.bits.data` | 031 字段 trace 40/40 |
| F5 注释含解释性理由（「instead of …」「is the slowest cone」） | ✅已修 | 只留不变量与契约指针；保持行数以免网表 md5 漂移 | 改写后 `WuqingMemory.sv` md5 与 P&R 载荷一致 |
| F6 首次导出误写主工作树（`make_patch.py` 以自身路径推 ROOT） | ✅已修 | 从任务 worktree 调用导出；主树按存档内容 `cp` 还原并 md5 对账 | 主树 `git status` 干净；任务分支仅 1 个 patch 文件变化 |
| F7 `n2`（捕获→`pushEntry.data`）在本设计下应无路径，最初写成「必须存在」 | ✅已修 | 断言改「无路径」，新增 `n2b`（→`wbq` 条目 data）作第二段 | probe：`n2` NO_PATH、`n2b` 8.637 ns |
| F8 改前臂首次在 server207 因他会话争用久不收敛（overlap 反复 1e4→几十） | ⏸处置 | 迁到 server208（与改后同节点）重跑，日志/EXIT 落盘 | 运行期证据目录 `synth-pre.log` 与 `synth-pre.EXIT` |

**判决**：F1–F7 已修并复验；F8 属节点争用处置（迁节点重跑）。任务状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑（我自己的输出与退出码，非转述）**
- 仓库根执行运行期证据目录内的 `run.sh` ⇒ `=== summary: pass=53 fail=0 ===`、`EXIT=0`；同脚本 `--inject` ⇒ `pass=9 fail=0`、`EXIT=0`（含 ssh 取节点载荷 netlist md5 `c37c46f6…` 相等、源 md5 还原 `e42b9b60…`）。
- 在主工作树执行同一脚本 ⇒ `refusing to run in the main worktree`、`EXIT=2`（仓库根判据可达）。
- **独立注入①**：把 `phase-calib-post` 内一张镜像 calib 日志的 `trace-ex seq=0` cycle +1 ⇒ `FAIL: cycle A/B … (expected=0 actual=1)`、`EXIT=1`；**注入②**：给 `probe-post` 的 `n2_cap_push.rpt` 追加一行 `Data Path Delay` ⇒ `FAIL: probe: post n2 … (expected=no_path actual=path)`；两处 `cp`+md5 还原（md5 与注入前逐字节同）后重跑 ⇒ `pass=53 fail=0`、`EXIT=0`。
- 三份 calib md5 全等 `42590c77…`×3；`state-trace-*` 网表 post 含 `auxCaptured` 6 处、pre/restored 0 处，`sim` md5 pre=restored `8797fbe8…`、post `4f116452…` ⇒ 三份是真三态，不是同一份。
- 原始报告直读（不经 parse 脚本）：`timing_summary.rpt` pre −2.960/−14939.604/failing 22056、post −1.188/−1512.826/5284；`util_route.rpt` LUT 100228→100307、FF 47642→47680；`top200_paths.rpt` 我按 Slack 自行分块数前 100 条：`wbq/entries_→mem/pushEntry` pre **8** / post **0**；probe n1 10.138/17（route 85.8%，Y42–216 = 174 行）、n2b 8.637/15（Y70–165 = 95 行）、n3 post 11.054/21、n4 11.131/19、pre n3 13.149/30；`segments` 1.398/2.266/3.570/4.654 + C→Q 0.224 = 12.112，切点 12.487 ⇒ 7.458/4.654。
- 载荷：两份 manifest 只差 `WuqingMemory.sv` 一行（gen-collateral 318 中 317 同）；与 037 的 manifest（`2b4fd590eeea…`）只差 `GewuFile.sv`。
- 门控（脚本内，全部 rc=0）：changelog / index-blobs / knowledge / manifests、私有树 `check-patch-tree` 13 set·540 patch OK、`--source-state` chipyard `base+1 clean content=OK`、scope 三条（无 `spec/`·`contracts/`、无 chipyard 外组件、变更集 4 文件在范围内）。

**实现复核**：网表 `if (_GEN_18) auxCaptured <= auxVal`，`_GEN_18 = (state==3'h3 | state==3'h6) & ~pushValid` ⇒ 只在元素读出拍使能；`pushAuxKind` 在 flush / push 完成 / else 三处清 0，输出 `kind==2 ? classifier_out : kind==1 ? auxCaptured : pushEntry_data`；读地址、`pushValid`/`io.wbqPush.valid` 与 fire 拍的代码一行未动 ⇒ **0 拍是握手真实不变**，且 trace 点未改（无「采样点后移」空间），calib/S12–S18/275 三态同脚本同值。`auxVal` 的 `rd0/rb0/ra0` 合成随捕获一并进入 `auxCaptured`，分类器改吃 `auxCaptured`+`cur.opWidth`，push 拍取数不串拍。

**约束**：变更集 = 补丁 1 个 + changelog + docs + 本任务书，与完成区「修改文件」逐项一致；`spec/`/`contracts/`/`.tao/contracts/` 0 改；完成区 14 行（≤30）；任务书与完成区无运行期目录、临时目录、家目录、宿主绝对路径；分支 `master..HEAD` 为空且无 upstream（未提交未 push）；台账主仓行在「进行中」，`**状态**` = 待验收。

**findings**
- F-R1（文档级，须收尾提交改）：changelog 与 `docs/core-wuqing-microarch.md` 写「`auxCaptured` 在 `stm`/`ftcls`/`focls`/`crr` 读元素那一拍捕获」——网表使能只覆盖 **COPY（块复制 `rd2rd`/`rb2rb`/`rf2rf`）+ CLASSIFY（`ftcls`/`focls`）**；`stm`（BLOCKSTORE→BLK，只在请求拍用 `auxVal` 作写数）与 `crr`（`cfx2rc`/`cfx2rd`）从不写 `auxCaptured`。代码与测试均无问题，属描述错，建议改为「块复制与 `ftcls`/`focls`」。
- 残留 `wbq→pushEntry` 11.054/21 与 `cur_*→pushEntry` 11.131/19（窄 load 旧值合并，响应拍组合取 `io.auxData`）**建议单立任务**：改法是动 RMW 采样点或再 +1 拍，是另一处切法与另一轮 A/B；且它正是改后 WNS 的限制族（`cur_blkAddr→dData` 40 条 / worst −1.188），优先级应排在 floorplan 之前。头段 10.138 的 Y174 行、route 85.8% 归因放置成立，属 floorplan 任务。
- 节点载荷：server208 两个 P&R 载荷目录**暂不清理**——`run.sh --inject` 仍靠 ssh 核对 `7ad25505de48` 的 netlist md5；合并收尾时再删，删前先去掉该条 ssh 断言。

**判决：Accepted**（验收命令块在我自己的重跑下全绿、独立注入能红且还原回绿、硬约束无违反；F-R1 为文档级，交 architect 收尾修改）。
