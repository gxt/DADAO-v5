# m21-chipyard-034: wuqing RAS 读口收敛（借 wuming 的方案）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-032`（时序基线/边界 probe 方法）、wuming `m19-chipyard-027`（方案来源，已归档）
**可并行分片**：否（`WuqingRas`/`WuqingCore`/`WuqingExecute` 单写者）
**预估**：6–10 h（含一次 100 MHz P&R ≈ 83 min）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（100 MHz 边界实测，`m21-chipyard-032` 的 dcp 上复测）

wuqing 100 MHz 最差路径是 **RAS 读 → scoreboard/CE**：

- `ras/entries_1_reg[3] → ntag_3_41_reg[11]/CE`：**14.756 ns**（−5.303，30 级，route 87%）；
- `ras/entries_1_reg[3] → id2ex_ip_reg/CE`：**13.613 ns**（−4.246）；
- 形状：`entries(topPtr)`（63:1 mux）→ `WuqingExecute.callFold`（`callRetAddr === topAddr`，48 位 CARRY4）→ RAS 例外 → MEM 例外脉冲 → 回灌 ID 的 `cfxHa/cfxAddr` → Gewu 判权 → `ntag` CE。

**wuming 已解决过同一类问题**（`m19-chipyard-027`，已归档）：把 `ra` 收敛为 **1 读 1 写**，去掉 `raTopData`/`raOldestData` 两个专用 tap（原 1025 负载/网、约 2×1024 LUT、386 条 tap 网），改用**影子寄存器**：

- `topReg` = 逻辑 `ra63`；`prevTop` = 逻辑 `ra62`（POP 时恢复栈顶，避免同拍组合读）；`oldestReg` 仅 spill 用；
- 指数折算（模 63）移出读数据路径；
- 效果：tap 网 386→0、LUT −1606；周期 **+0**；但 100 MHz 当时仍 −4.526（属放置主导，见 `m19-retrospective` 教训）。

## 目标（本件只做这一件事）

把上述 **RAS 读口收敛**移植到 wuqing：`WuqingRas` 的 `io.top := entries(topPtr)` 改成**寄存的 `topReg`/`prevTop`/`oldestReg`**，`ra` 保持 1 读 1 写；**不改拍数、不改功能语义**。

## 范围

1. `WuqingRas`：新增 `topReg`/`prevTop`/`oldestReg` 影子；PUSH/FOLD/DEC/REFILL/SPILL/POP 的写入值已知时更新影子；软件写 `ra63`/`ra62` 走写透传（同 wuming）；`io.top` 由 `topReg` 驱动，`oldest` 由 `oldestReg`（`racnt==0` 时为 0）。
2. `WuqingExecute.callFold` 用寄存后的 top（不再吃 63:1 mux 输出）；`racnt` 语义不变。
3. 移除任何 `entries(topPtr)` 之类的组合读 tap；确认综合后 `_ras_io_top` 不再是 63:1 mux 源（或扇出显著下降）。
4. 不改 `WuqingRas` 的架构语义（RASOF/RASUF 精确异常、`ra0` 指针、spill/fill 行为）。

## 验收（每条要真实输出）

1. **功能不回归**：`tests/inst` 275/275（签名槽 + 退出码，golden=wuming RTL）、031 的 trace 40/40；RAS 专项（`call/ret`、FOLD、spill/fill、RASOF/RASUF、软写 `ra63/ra62/ra0`）逐条 PASS。
2. **周期不变**：S12–S18 复测与 032 逐项一致（尤其 `cfx2rd` gap 3、`ld` 8、`mul` 11、`div` 69）；275 的 cycle 报告不整体 +1。
3. **时序**：100 MHz 重新 P&R（同 flow：`synth=default / place=AltSpreadLogic_high / route=Default`），用与 032 相同的边界 probe 出 `ras→id2ex CE` / `ras→ntag` / `id2ex→mem/cur` / `mem/cur→mem/res` / `mem/res→pushEntry` 五组；**记录** WNS 与五组 delay，不要求本件达到 ≥0。
4. **族是否换源**：按 `m19-retrospective` 教训，必须报「原族是否消失、是否换源继续出现」（附 top-100 起始/终点统计），不能只报 WNS。
5. **可达 FAIL**：注入（去掉 `prevTop` 的 POP 恢复 / 不更新 `topReg`）⇒ 功能或时序断言红；`cp`+md5 还原 ⇒ 回绿。
6. 门控：`check-patch-tree`（私有树）0 problem、`--source-state` base+1 clean content=OK、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs` rc=0。
7. 只改 `components/chipyard/{patches/**,series,changelog.md}` + 任务书；不改 `spec/`/`contracts/`；不提交/不 push。
8. 完成区 ≤30 行、无运行期路径；`**状态**` 改 `待验收`。

## 参考（wuming，只读）

- `.tao/archive/M19/chipyard/m19-chipyard-027-RAS读口收敛.md`（方案与实测）；
- `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingRegFile.scala.patch` 的 `topReg`/`prevTop`/`oldestReg` 实现（**结构参考，不复制代码**）。

## 完成区

**测试结果**：运行期证据目录 `run.sh` 默认段 **pass=23 fail=0**、`--inject` **pass=1 fail=0**（两路 RTL 注入均 RED，`cp`+md5 还原重建后 GREEN）。功能：275/275 签名槽（golden=`WumingTinyTraceConfig`，非同源自比）+ 40/40 逐字段 trace；275 镜像逐镜像末拍与 032 **逐项相同**（合计 13028063），`calib-275.json` 与 032 逐字节相同（`ld` 8 / `mul` 11 / `div` 69 / `div.ub/uw/ut` 13/21/37 / `cfx2rd` gap 3 / `ft` 33 / `fo` 62 / `fma` 14 / `stm.o` 6N / `ldm.o` 7N）；RAS 专项 16 槽（三层嵌套 call/ret、软建 4 连弹、RACNT=0 写 ra62、两连 spill、FOLD@RACNT=1+62 push+spill、D4b fill+62 push+spill、RASOF/RASUF、软写 ra63/ra62/ra0）逐条 PASS；`call_iiii_ra`/`call_rrii_ra`/`ret_riii_ra` 等 9 个 RAS 相关镜像 rc=0 且签名全等。
**修改文件**：`components/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingRas.scala.patch`、`components/chipyard/changelog.md`、本任务书。
**验收结果**：
- 功能/门控：275/275 + 40/40 + 16/16 全 PASS；私有树 `check-patch-tree` **0 problem**（13 patch set(s), 536 patches OK）、`--source-state` chipyard **HEAD=e60f2453df83 count=1 clean=True content=OK**；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs` rc=0；`spec/`/`contracts/` 0 改。
- 周期：**不变**（逐镜像末拍合计 13028063 = 032，`calib-275.json` 与 032 逐字节相同；S12–S18 20/20）。
- 时序（100 MHz，同 flow synth=default/place=AltSpreadLogic_high/route=Default）：WNS **-4.189** / TNS **-53370.383**（032 −5.303 / −82103.805）；LUT **100523** / FF **47677**（032 96654 / 47344）。五组边界 probe（本件 / 032）：g1_ras_id2exCE 12.413 ns / slack -2.715；g2_ras_ntag 13.297 ns / slack -3.476；g3_id2ex_memcur 5.113 ns / slack 4.425；g4_memcur_memres 8.568 ns / slack 1.091；g5_memres_push 11.991 ns / slack -2.281；032 同 probe：g1_ras_id2exCE 13.613 ns / slack -4.246；g2_ras_ntag 14.756 ns / slack -5.303；g3_id2ex_memcur 5.221 ns / slack 4.212；g4_memcur_memres 8.309 ns / slack 1.397；g5_memres_push 13.477 ns / slack -3.537。
- 族换源：top-100 起始 base id2ex_ctrl_dst0=100，终点 base ntag_1_42=22, ntag_1_43=19, ntag_3_41=19, ntag_3_43=16, ntag_1_6=12, ntag_0_6=4；原 `entries_1` 起始族在 top-100 **消失**（0 条），换源为 `id2ex_ctrl_dst0` 起始。
- 结构：`io.top = topReg`、`io.bottom = oldestReg`；原 `entries(topPtr)`/`entries(phys(64-RACNT))` 两个组合 tap 删除；三个 refresh 读口只在影子寄存器 D 侧，不在 EX 的 call/fold→例外→Gewu→scoreboard CE 锥上；影子 192 FF；`_ras_io_top` 每个 bit 的 `FLAT_PIN_COUNT` 由 **66→6**，driver 由 63:1 mux 变为 `topReg_reg/Q`（FDRE）。
**新发现/坑**：① wuqing 的 `ra` 架构操作数口本就是 **2R1W**（r0=ID srcA/srcC、r1=MEM aux），与 wuming 的 1R1W 不同；本刀删的是 RAS 的 top/bottom 两个组合 tap，未新增架构读口（任务书的「1 读 1 写」按 wuming 措辞，已在自审 F6 披露）。② 共享一个 3 路 refresh 地址 mux 的写法在 Vivado `default` 综合的 Timing Optimization 阶段 **>70 min 未出结果**（已 kill，日志留证）；改为每影子一个独立 refresh 读后综合正常（见时序）；这是本件选择「3 个独立读」的原因，不是语义需要。③ 边界 probe 的 `g1/g2` 基线数（13.613/14.756 ns）与 032 报告逐位吻合，证明 probe 口径与 032 同款。④ post-route LUT **100523** / FF **47677**（032 96654 / 47344；综合阶段 100476 / 47675）⇒ 三个独立 refresh 读口多约 3.9k LUT（+4%）/ +333 FF；本件优先保证「综合可完成 + top/bottom 离开 EX 路径」，面积代价已披露，任务未设面积阈值。
**遗留问题**：100 MHz WNS 仍为负（任务书不要求 ≥0）；50 MHz 未重跑（任务只要求 100 MHz）；`docs/core-wuqing-microarch.md` §6.3 的 032 时序数未回改（本任务只改组件+任务书）；wuqing 的 `ra` 架构操作数口保持 2R1W（F6）。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：`WuqingRas.scala` 的 diff（影子更新/refresh 读口/写透传）、`ras_probe.S` 的 16 个检查点与故障链、`run.sh`/`run_func.sh`/`inject_check.sh`、P&R 报告与 probe 报告、完成区数字。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `prevTop` 单影子不能覆盖连弹 ≥2（POP 后下一个 `ra62` 未知） | ✅已修 | POP 提交拍经 refresh 读口 `entries(physOf(popPtr,62))` 寄存新 `ra62`；`topReg := prevTop` | 探针 4 连弹（case2）与三层嵌套 call/ret（case1）16 槽 PASS；注入去 POP 恢复 ⇒ RED |
| F2 `oldestReg` 在 SPILL 后须滑到旧 `ra2` | ✅已修 | SPILL 提交拍 refresh `physOf(pushPtr,1)` 寄存新 bottom | 探针两连 spill 槽 9/10 = `{1,DDDD}`/`{1,EEEE}` |
| F3 FOLD@RACNT==1 时 top 与 bottom 同槽，只更新 top 会漏 bottom | ✅已修 | fold/foldDec 且 `racntReg==1` 时 `oldestNext := topNext` | 探针 case5（FOLD@1+62 push+spill）槽 13 = `{2,0x1204}` |
| F4 SETTOP（D4b fill）后 bottom 应为新 top | ✅已修 | `setTop` 分支 `oldestNext := io.setTopData` | 探针 case6（D4b fill+62 push+spill）槽 14 = `{2,0x1600}` |
| F5 软写 `ra62` 在 RACNT==0 时若不转发，后续 POP 取错 | ✅已修 | top/prev 写透传不设 RACNT 门控（只 oldest 按 RACNT 门控） | 探针 case3（RACNT=0 写 ra62，RACNT=2 两弹）槽 5/6 PASS |
| F6 任务书写「ra 1 读 1 写」，wuqing 架构操作数口是 r0/r1（2R1W） | ❌不修（结构固有，不在本刀） | 无：r0=ID srcA/srcC、r1=MEM aux（`WuqingCore` 接线），合并会改语义/拍数；本刀删的是 RAS 的 top/bottom 两个组合 tap；refresh 读口在影子 D 侧，不是架构操作数读口 | `WuqingRas` 无 `io.top := entries(...)`；`WuqingCore` 的 r0/r1 接线未动；top-100 换源见完成区 |
| F7 探针 case4 着陆块曾放在 0x1020，call target 0x1008 落空 | ✅已修 | `.org 0x1020` → `0x1008` | 16 槽 probe 两 sim 全 PASS（compare 0 failing） |
| F9 共享 3 路 refresh 地址 mux 在 Vivado `default` 综合 Timing Optimization 阶段 >70 min 无输出 | ✅已修 | 改为每影子一个独立 refresh 读（`popRefreshData`/`spillRefreshData`/`racntRefreshData`）；语义等价，三个读都在影子 D 侧 | 失败现场已保留在运行期证据目录；split 版 275/40/16 全 PASS；split 综合（本件 P&R）见完成区 |
| F8 首次 private tree 缺 `.conda-env/.sbt/.ivy2`，build 失败 | ✅已处置 | 建只读软链并在 `.git/info/exclude` 排除；不影响 patch/源树 | `build-*.EXIT=0`；`check-patch-tree --source-state` clean=True content=OK |

**判决**：F1–F5、F7–F9 已修/已处置并有复验；F6 为任务措辞与 wuqing 既有 2R1W 结构的差异，如实披露并给出「本刀删除两 tap、未新增读口」的证据；状态置 `待验收`。


#### 第 1 轮 reviewer 验收

**重跑（以下全是我自己的命令与真实输出，不采信完成区转述）**
- 运行期证据目录内的 `run.sh`（在任务 worktree 执行）⇒ `=== summary: pass=23 fail=0 ===`、`RUN_RC=0`；同一脚本在主工作树实跑 ⇒ `run.sh: refusing to run in the main worktree`、`rc=2`（`inject_check.sh` 同样 `rc=2`，ISS-left-019 我亲自验过）。
- 我重跑前后 7 项产物 md5 全等：`calib-275 8b9db117…`、`compare-275 5433d88c…`、`s12-18 fc7078b9…`、`timing-100 81441f48…`、`probe-new 663741d6…`、`family 39116571…`、`ras/compare 2272dbb6…`。
- 功能：`compare-275.json` `images=275 failures=[]`（脚本逐图比 **rc + 签名字节数 + 逐槽**，非只比槽）；`report.json` `cases_total=40 cases_failed=0`；`s12-18.log` 20 条 `rc=0`、`grep -c 'rc=1'`=0；RAS 探针 `rc=0 bytes=128 checkpoints=16`，wuqing/wuming 16 槽逐槽相等。
- 周期：`cmp calib-275.json ../m21-chipyard-032/calib-275.json` ⇒ 逐字节相同；`s12-18.json` 与 032 md5 相同；我另独立重算「275 镜像末拍」（每镜像最后一条 `trace-retire cycle=`）⇒ 034 与 032 **逐镜像 0 处不等、合计均 13028063**。
- 时序（我从原始报告重算）：`timing_summary.rpt` ⇒ WNS **-4.189**、TNS **-53370.383**、failing 29273/134738、`mmcm_clkout0` 10.000 ns；`util_route.rpt` ⇒ LUT **100523**、FF **47677**（032：96654/47344 ⇒ **+3869/+333**）；`util_synth.rpt` LUT 100476 / FF 47675；`Design State : Routed`。
- 边界 probe：我重跑 `probe_new.sh`（server208 开 `out/routed.dcp`，`PROBE_DONE`、`EXIT=0`）⇒ 新 `probe-new.json` 与 engineer 版 md5 全等：g1 12.413 / g2 13.297 / g3 5.113 / g4 8.568 / g5 11.991，源点 `core/ras/topReg_reg[59]/C`。032 所用 `probe.tcl`（server207）与本件仅差一层 `catch` 包裹，五组 pattern 与 `report_timing` 参数全同 ⇒ 口径可比。
- 族换源：`grep -c entries_ synth-100/out/top200_paths.rpt` ⇒ **0**（032 起始族 `entries_1` = 100/100）；top-100 起始 `id2ex_ctrl_dst0`=100、终点全为 `ntag_*`；`core/ras/_ras_io_top[*]` 的 `FLAT_PIN_COUNT` 66→5/6/7（48 个为 6）、driver `topReg_reg/Q`（FDRE）。
- 注入（**独立**，不沿用脚本内置两路）：`prevNext := popRefreshData` → `prevNext := prevTop`（`count==1` 断言过）⇒ 重建 ⇒ `rc=255 bytes=0 签名字节数 0 ≠ 128` **RED**；`cp` 还原 `md5 e314c999090c60f13b4925c4b0d35b17` 相等 ⇒ 重建 ⇒ `rc=0 bytes=128` **GREEN**、`compare_signatures: 1 images, 0 failing`。
- 门控（我重跑）：`check-patch-tree` ⇒ `13 patch set(s), 536 patches OK`；`--source-state` ⇒ `chipyard: OK HEAD=e60f2453df83 count=1 clean=True expected=1 content=OK`；changelog/index/knowledge 均 `PASS`、rc=0。

**约束核验**：交付 `WuqingRas.scala.patch` 抽出的 229 行 md5 `e314c999…`（`git hash-object` = `beee7407…`，与 patch `index` 行一致）＝私有树被测文件＝注入还原后文件 ⇒「交付=被测」；影子更新条件我逐条读过——`setRacnt` 只与 `SETTOP` 同拍（`WuqingMemory` 仅 `pushBack` 置位）、push/pop 的 RACNT ±1 不改最旧槽物理下标、`ra0` 软写走 `racntRefreshData`，未发现 `topReg/prevTop/oldestReg` 会陈旧的路径，`ra` 仍 2R1W（r0/r1 接线未动）；`git status -uall` 只有 3 个文件、`spec/`/`contracts/` 0 改、HEAD=基线 `3ba832d55` 无 ahead（未提交/未 push）；完成区 10 行、任务书与新增 changelog 条目均无运行期目录/宿主绝对路径；`synth-50` 不存在 ⇒「50 MHz 未重跑」如实；`synth.sh` 与 032 仅差注释/路径/`--keep`，`--synth-dir default --place-dir AltSpreadLogic_high --route-dir Default` 两件相同。

**披露核验**：`+3869 LUT` 由两份 `util_route.rpt` 实算得出；「共享 mux >70 min 未出结果」有硬证据——节点 payload `78a9eada1292` 19:07:04 起、`logs/seconds_100mhz.txt` = **4957 s（82.6 min）**、`vivado_100mhz.EXIT` = 143、`out/` 空、stdout 末行停在 `Start Timing Optimization`。

**判决：Accepted**（无阻断项）。非阻断 finding：`run.sh --inject` 段我未复跑，其内置两路注入已由我的独立注入覆盖等价断言。
