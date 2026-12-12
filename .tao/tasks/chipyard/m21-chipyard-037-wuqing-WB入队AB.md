# m21-chipyard-037: wuqing WB 入队先做扇出/放置 A/B（再决定是否动结构）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-034`/`035`/`036`（同组件串行；本件以它们的时序数据决定是否还必要）
**可并行分片**：否（chipyard 单写者）
**预估**：4–8 h（A/B 两臂 P&R；若只做 A/B 不加 RTL）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景

100 MHz 边界实测（同 032 dcp）：

- **WB 入队**（`mem/res_redirectAtWb_reg → mem/pushEntry_data_reg`）：**13.477 ns**（−3.537，27 级，route 81.7%）。
- `m21-chipyard-010` 的**负结论**（wuming）：写回 mux 压平无时序收益（50M −0.058、100M −0.372、LUT +374）——瓶颈在**扇出/放置**，不在逻辑深度。因此本件**先 A/B，不先改 RTL**。

## 目标

先回答“这 13.477 ns 是逻辑还是放置造成的”：

1. 统计该锥的高扇出网（`redirectAtWb`、`pushEntry` 相关，`FLAT_PIN_COUNT`，不是 `FANOUT`）与 LUT 级数；
2. 同载荷 A/B 两臂（同 RTL，仅 place/route directive 或 floorplan 不同）：
   - A：`place=AltSpreadLogic_high / route=Default`（032 基线）；
   - B：`place=Explore` 或指定区域约束（把 wb/mem 与 ras/scoreboard 分区），其余同 A。
3. 只在 A/B 证明“放置不是主因”时，才进入 RTL 方案（`redirectAtWb` 提前寄存 / pushEntry 数据 mux 拆分 / `wbSecondCycle`），并作为**同一件的第二阶段**单独复测。

## 验收

1. A/B 两臂各一份 routed 报告：WNS/TNS、同族 delay/级数/route 占比、post-place 值；两臂同一 payload（manifest md5 相同）。
2. 高扇出网清单（`FLAT_PIN_COUNT`）与逻辑级数；给出“逻辑 vs 放置”结论。
3. 若做 RTL：功能 275/275 + trace 40/40；周期不变（除非显式加 `wbSecondCycle`，那要按 036 的口径重标）；100 MHz 复测 + 边界 probe 五组 + 族换源统计。
4. 注入（若 RTL）：回退改动 ⇒ FAIL，`cp`+md5 还原回绿。
5. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 chipyard patches + `docs/core-wuqing-microarch.md` + 任务书；不改 `spec/`/`contracts/`；不提交/不 push。
6. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-010-写回mux重组.md`（负结论与实测）；
- `.tao/archive/M19/m19-retrospective.md`（directive 不可互加、单次放置随机 ±0.2–0.9 ns）；
- `m21-chipyard-032` 的 100 MHz 报告与 `report_timing` probe 脚本。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **pass=24 fail=0**、`--inject` **pass=9 fail=0**（三段注入各自「检出→`cp`+md5 还原→回绿」）；主工作树调用 **rc=2** 且不落产物。功能/周期未复跑——本件未改 RTL（见验收结果末条）。
**修改文件**：`docs/core-wuqing-microarch.md`（新增 WB 入队锥 A/B 段）、本任务书；报告/脚本/日志/两臂 dcps 在运行期证据目录。
**验收结果**：
- 同载荷：两臂 `payload=2b4fd590eeea`，`payload.manifest` 逐字节相同（324 行，318 个可综合网表文件）；100 MHz、同一节点、threads=8、仅 place directive 不同。
- A（`AltSpreadLogic_high`/`Default`）：routed 锥 **13.149 ns / 30 级**（logic 2.711 / route 10.438 = 79.4%）；post-place 12.458 ns / 29 级（WNS −2.269 / TNS −6505.688）；routed WNS **−2.960** / TNS −14939.604 / failing 22056，LUT 100228 / FF 47642；路径跨度 X58–99、Y46–198（41×152）。
- B（`Explore`/`Default`）：routed 锥 **12.112 ns / 28 级**（logic 2.579 / route 9.533 = 78.7%）；post-place 11.630 ns / 28 级（WNS −1.674 / TNS −5394.705）；routed WNS **−2.152** / TNS −5028.091 / failing 11384，LUT 99871 / FF 47663；跨度 X79–114、Y198–278（35×80）。Δ(B−A)：锥 −1.037 ns、级数 −2、route −0.905 ns、WNS +0.808。
- 高扇出网（`FLAT_PIN_COUNT`，锥内）：A `mem/_wb_io_rfGrp` **161**（报告 fo 160）、`mem/res_redirectAtWb_reg_1` **104**（103）、`ras/pushEntry_data[15]_i_46_n_0` **129**（128）；B 同三网 163/104/129。全设计 ≥24 脚的网现场 21235/21271（首位为时钟 ~49298）。
- 结论（逻辑 vs 放置）：Explore 把该锥压到 80 行（152→80）且 `res_redirectAtWb` 网 0.649→0.124 ns，锥/WNS 各改善 ~1.0/0.81 ns ⇒ **放置可解释约 1 ns，不是主因**；紧凑放置后仍 28 级、route 9.53 ns、160+ 脚级（`_wb_io_rfGrp` 161→163）/ 129 脚数据选择网不变 ⇒ 剩余 2.1 ns 来自**结构**（`wbq → MEM pushEntry.data → MEM auxIdx → RAS 63:1 读出 → ID auxData → MEM` 的 mux 链 + 选择网扇出）。
- 锥形状：30 级 = 5 CARRY4 + 15 LUT6 + 4 LUT4 + 1 LUT5 + 2 LUT2 + 1 LUT3 + MUXF7/8；模块跳转（B 臂）`wb→mem→ras→mem→core`（A 臂 30 级为 7 段，末尾 `core→mem→core`）。
- RTL 第二阶段**未实施**：本件按 4–8 h「只做 A/B」口径；候选（ID auxData/RAS 读口寄存、`pushEntry.data` 按源拆分、`wbSecondCycle`）会改拍数并需 275/40 + 100 MHz 复测，见遗留。
- 门控：私有树 `check-patch-tree` **0 problem（13 set / 538 patch）**、`--source-state` chipyard **base+1 clean content=OK**；changelog/index-blobs/knowledge/manifests/tasks/run-artifacts rc=0；`check-milestones-fresh` **rc=2**（台账 037 仍列「待开始」但已有 worktree，属主会话派单登记）；`check-private-dirs`/`check-temp-dirs` 仅列他任务陈旧目录，本件不在其列。变更集 = docs + 本任务书；未改 `spec/`/`contracts/`/`.tao/contracts/`，未提交/未 push；节点载荷目录已清、无残留 Vivado。
- **ISS-m21-022**：本件未触碰 `pushKilled` 门，定向用例未补，issue 继续持有。
**新发现/坑**：① 两臂并行**不能共用节点载荷子目录**（同 id 下 out/logs 互相覆盖）——按臂加目录后缀；② 同 flow/同载荷在不同节点、不同线程数下仍**逐项复现** 044 的 A 臂数字（13.149/30、−2.960/−14939.604、LUT 100228/FF 47642），实现确定性成立；③ 放置改善集中在**扇出选择网**（`res_redirectAtWb` 0.649→0.124）与跨度（152→80 行），160 脚级数据选择网不变；④ 2025.1 对 routed net 取 `FANOUT` 为空，`FLAT_PIN_COUNT` 可取且锥内 ≈ fo+1；⑤ 私有树首次 `make verilog` 若残留在跑的 sbt 会编译出坏 metabuild（`not found: object $<hash>`），须先清 `project/target` 并确认无并发 sbt。
**遗留问题**：① **RTL 第二阶段**：候选与代价——ID `auxData`/RAS 读口寄存 +1 拍（改重定向时序）；`pushEntry.data` mux 按源拆分 0 拍（m21-chipyard-010 对同类不同对象的 `w0DataLog` 族曾判无收益）；`wbSecondCycle` 改拍数（按 036 口径重标）；需 275/275 + trace 40/40 + 100 MHz 复测；② `check-milestones-fresh` 的 R1（037 台账行未移「进行中」）由主会话修正；③ `ISS-m21-022` 零覆盖仍挂；④ 两臂报告均为 `candidate`（`Process-07 §5c`），合并后以 canonical 复测为准。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：自主逐行审查（全局 `subagent_depth=1`）。对象 = 两臂报告与 `run.sh`/`cone_path.py`/`ab_report.py`、载荷身份、注入与还原链、docs 新增段、变更集与门控。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 两臂并行共用同一节点载荷子目录 ⇒ out/logs 互相覆盖 | ✅已修 | `build.sh` 加 `--remote-suffix`，`synth.sh` 传 `-A/-B` | 两臂分目录运行；载荷 id 与 manifest 相同 |
| F2 同一 sbt 树上有两个 `make verilog`（前者孤儿进程未死）⇒ metabuild 编译出 `$<hash>` 错误 | ✅已修 | 按精确 PID 杀孤儿；清 `project/target`、补共享 `.sbt`/`.ivy2` 后重建 | `EXIT=0`；318 文件与 044 基线逐字节相同 |
| F3 首次直接 `make verilog` 缺 sbt boot 缓存 ⇒ 联网拉取 | ✅已修 | 从共享树只读拷贝 `.sbt`/`.ivy2` | 二次构建无拉取、`EXIT=0` |
| F4 `ab_report.py` 从拼接日志取 directive 时命中被回显的模板行（`${place_directive}`） | ✅已修 | 跳过 `#`/`${` 行，取实际输出行 | A/B `place_dir` 分别显示正确值 |
| F5 锥内 `FANOUT` 属性为空 ⇒ 交叉引用解析报错/漏项 | ✅已修 | 解析允许空 FANOUT，以 `FLAT_PIN_COUNT` 为主 | 锥内 161/104/129 三网命中 |
| F6 `run.sh` 的一致性失败只置 rc、不计 FAIL ⇒ 注入 phase 判「未检出」（假绿） | ✅已修 | injection 在子 shell 跑 `check_all`，以 rc+期望 FAIL 行判定；默认段把 rc 并入退出码 | `--inject` 9/9 全绿；注入 `Logic Levels` 改动被检出 |
| F7 `Design State : Placed` 与实际 `Fully Placed` 不匹配 | ✅已修 | 断言放宽为 `.*Placed` | 两臂 post-place 断言通过 |
| F8 台账 037 仍列「待开始」而 worktree 已存在（`check-milestones-fresh` R1） | ⏸主会话 | 不动台账（只有主会话可写） | 完成区遗留② |

**判决**：F1–F7 已修并复验（默认 24/0、注入 9/0、主工作树 rc=2）；F8 属主会话台账登记。任务状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（均在 worktree 根执行、退出码取 `$?`；证据一律指「仓库根运行期证据目录」）：
- 运行期证据目录内 `run.sh` ⇒ `== summary: pass=24 fail=0`、**EXIT=0**；`run.sh --inject` ⇒ `pass=9 fail=0`、**EXIT=0**，三段各自「检出 → `cp`+md5 还原 → 回绿」，还原 md5 与改前相等。
- 主工作树执行同一 `run.sh` ⇒ `refusing to run in the main worktree`、**EXIT=2**，主树 `git status --porcelain -uall` 仍为空（未落产物）。
- **独立注入**（非 engineer 自检）：`sed` 改 A 臂 `cone_routed.rpt` 的 `Source:` 行 ⇒ `FAIL: cone src is wbq/entries_* (actual=…wbq/OTHER_reg[1]/C)`、**EXIT=1**；`cp` 还原后 md5 `15154d9a09f028e938bf11c5a3009872` 相等、复跑回绿 **EXIT=0**。
- 注入残留：`--inject` 前后对证据目录 **75 个文件**全量 md5 快照 `diff` ⇒ 无差异（注入的自建检查日志只落任务专属临时目录，未复用默认段结果目录，不构成 ISS-m20-161 的「结果互写」）。
- 数据复算（直读两臂原始 `timing_summary.rpt`/`cone_*`/`util_route.rpt`，不看 JSON）：A 13.149/30（logic 2.711 / route 10.438）、post-place 12.458/29（−2.269 / −6505.688）、routed −2.960 / −14939.604 / failing 22056、LUT 100228 / FF 47642；B 12.112/28（2.579 / 9.533）、post-place 11.630/28（−1.674 / −5394.705）、−2.152 / −5028.091 / 11384、LUT 99871 / FF 47663；Δ锥 −1.037、级 −2、route −0.905、WNS +0.808 **全部对上**。
- 跨度我按 `SLICE_X*Y*` 现场取 min/max：A 58–99 × 46–198 = **41×152**、B 79–114 × 198–278 = **35×80**；`res_redirectAtWb` 网 0.649→0.124；`FLAT_PIN_COUNT` A 161/104/129、B 163/104/129；两臂 pin 清单行数 21235/21271、最小值 24、首位 49298 ⇒ 与完成区一致。
- 同载荷：两臂 manifest md5 同为 `2b4fd590eeea89bb18d89aadaf1b68c1`（324 行）；日志 directive `place=AltSpreadLogic_high` vs `place=Explore`、`freq=100MHz threads=8`、`Design State : Routed`。
- 门控：`check-knowledge-refs`/`check-component-changelog`/`check-index-blobs`/`check-tasks`/`check-run-artifacts`/`check-manifests-guard`/`check-worktree-links` **rc=0**；`check-milestones-fresh` **rc=2**（A1+R1，与完成区声明一致）；`check-private-dirs`/`check-temp-dirs` rc=2 只列他任务陈旧目录，本件不在其列。
- 验收 5 按**私有源树**口径复现：`make check-patch-tree DADAO_SOURCE_ROOT=<本任务私有源树>` ⇒ `13 patch set(s), 538 patches OK`、**rc=0**；`make check-source-state DADAO_SOURCE_ROOT=…` ⇒ `chipyard: OK … count=1 clean=True expected=1 content=OK`、**rc=0**。⚠ 用**共享**源树跑同命令为 **22 problem**（01:50 `71f77641e` 合入把共享源树 replay 到 master 补丁集、本分支 HEAD 仍 `b2dea79d4`），主仓同命令 rc=0 ⇒ 过期基线，合并前须 rebase，**非本件改动引起**。
- 节点：`ssh <节点> ls -d <本件 payload 目录>` ⇒ `No such file or directory`；`pgrep -c vivado` ⇒ `0`（载荷已清、无残留）。

**约束核验**：变更集 = 2 文件（`docs/core-wuqing-microarch.md` + 本任务书），与完成区「修改文件」逐项一致；`spec/`/`contracts/`/`.tao/contracts/` **0 改**；HEAD 仍 = merge-base `b2dea79d4`、无远端 037 分支 ⇒ 未提交/未 push；完成区 16 行 ≤30、engineer 自审 16 行 ≤40；任务书与本记录无 `.work/**`、无宿主绝对路径；`**状态**` 仍 `待验收`（改终态归主会话）；证据脚本以 cwd 推仓库根并拒绝主工作树（rc=2 已验）、覆盖计数现场派生、变更集断言未用裸 `git status`。

**发现（文档级/出处类，不阻断，交 architect 收尾修订）**：
- F1 「161/129 脚选择网不变」：B 臂锥内 rfGrp 是 `mem/_wb_io_rfGrp[0]`=**163**（161 是 A 臂的 `[1]`），完成区上一行已正确写 163 ⇒ 改「160+ 脚级不变」或「161/163」。
- F2 完成区「模块跳转 `wb→mem→ras→mem→core`」是 **B** 臂 hops；A（30 级）实为 7 段（末尾 `…core→mem→core`）。
- F3 遗留① 把 `pushEntry.data` 按源拆分标为「010 曾判无收益」：010 改的是 WumingCore 写回选择级（`w0DataLog` 族），对象不同 ⇒ 加「同类不同对象」限定。
- F4 docs 新段「044 之后 100 MHz 的新 worst 是 …13.149 ns」：紧邻上一条 bullet 的 canonical 同族 worst 为 **11.638 ns**（`entries_0_grp_reg[0]/C → pushEntry_data_reg[7]/D`）⇒ 限定为「AltSpread candidate 臂」。
- F5 `netlist-044.md5` 无生成出处（证据内无脚本、044 证据目录无同名文件、节点 payload 已清）⇒「318 文件与 044 逐字节相同」我**无法独立复核**；两臂同载荷这一验收判据已直接验证，且私有源树 `content=OK` ⇒ 载荷 = `b2dea79d4` 补丁集，方向成立，补一行出处即可。
- F6 验收 5 字面「只改 chipyard patches + 任务书」未列 docs（044 同款条款明确列了 `docs/core-wuqing-microarch.md`）⇒ 收尾补上该字样。

**结论合理性**：B 臂原始路径逐段切分（数据通路自 5.728 ns 起）：wbq→mem 选择 **1.40**、mem→ras **2.27**、RAS 63:1 读 **3.57**、mem 尾段（ID `auxData` + pushEntry mux + CARRY4）**4.89** ns；路径确含 `_mem_io_auxIdx`/`_ras_io_r1Data`/`_id_io_auxData`/MUXF7+F8；Explore 使跨度 152→80 行、`res_redirectAtWb` 0.649→0.124，却只换 route −0.905 ⇒「放置约 1 ns、剩余 ~2.1 ns 属结构」与 30/28 级清单一致。

**RTL 第二阶段建议（供 architect，不动台账）**：**单立任务**（037 预估 4–8 h 已用尽，第二阶段需 275/40 + 100 MHz 复测 + 边界 probe，估 8–12 h）。按本件数据排序：**首选 ID `auxData`/RAS 读口寄存 +1 拍**——切点在 12.962 ns 处，两段 7.23 / 4.89 ns 均 <10 ns，是唯一能一次关掉 100 MHz 的切法；`pushEntry.data` 按源拆分（0 拍）只压尾段 ~4.9 ns，**单独不够**，可作低成本先行项；`wbSecondCycle` 切在 wbq 出口、第二段仍 12.1 ns，**单独不够**（除非与前两者组合）。代价：+1 拍须按 036 口径显式重标，而验收 3 目前只豁免 `wbSecondCycle`，立任务时先把口径写清。

**判决：Accepted** —— 验收命令块在我的重跑下全绿、数据逐项复算一致、约束无违反；F1–F6 属文档级/出处类，按裁决不另开一轮。
