# m21-chipyard-036: wuqing ID 译码/操作数选择第二拍（`idSecondCycle`）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-034`/`035`（同组件串行；本件会改拍数，须在 034/035 的时序数据之后）
**可并行分片**：否（`WuqingId`/`WuqingCore`/`WuqingBuses` 单写者）
**预估**：16–24 h（含 2 次 100 MHz P&R 余量 + S12–S18 重标定）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景

100 MHz 边界实测（同 032 dcp）：

- **ID 译码→`srcA` 选择**（`ibuf/head_inst → id2ex_srcA`）：**14.398 ns**（−4.606，23 级，route 89.6%）；
- ID 读口本身（`rf → id2ex_srcA`）只有 **7.034 ns**（+3.044）⇒ 超预算的是**译码结果 → 操作数选择 mux**这一段，不是寄存器堆。
- `WuqingParams.idSecondCycle` 目前是 `require(!idSecondCycle && !wbSecondCycle)` 守卫的**占位、未实现**（032 未置位）。

**wuming 有同类切法**（`m21-chipyard-008`）：把 `sExec` 的单周期「取指+译码+操作数读」拆成两拍，切点在**寄存器堆读**，让读地址/高扇出网变成寄存输出；实测 100 MHz −13.991 → −10.590，**全族 +1 拍**。wuming 是单发射状态机，wuqing 是 7 级流水，实现方式不同但“切点选在译码/读口之间”可直接借。

## 目标（本件只做这一件事）

实现 `idSecondCycle`：在 ID 内插一个寄存级，把**译码**与**操作数选择/读口**分开，让 `ibuf → 译码` 与 `译码 → srcA/srcB/srcC` 各占一拍；**全族 +1 拍**，并重标 S12–S18。

## 范围

1. `WuqingParams`：`idSecondCycle` 从占位改成真实开关（`true` 时启用 ID 第二拍）。
2. `WuqingId`/`WuqingCore`：新增 ID 子级寄存器（译码控制包、立即数、读口索引），第二拍做读口/前推/冒险判定；保持异常优先级与 scoreboard 语义。
3. 重标 S12–S18：按 032 的 275 镜像 trace 方法重测，写清各族 +1（或按实现的实际增量），更新 `docs/core-wuqing-microarch.md` §6.3/§1.3（若参数不变则不升版本号）。
4. **不改**其他级（EX/MEM/WB/前端）的时序与语义。

## 验收

1. 功能：275/275（签名槽+退出码，golden=wuming RTL）、031 trace 40/40；`cs.*`/`sc.*`/control-flow 代表例不回归。
2. **周期表**：S12–S18 全部重测；给出「+1 前后」逐项对照；275 的 cycle 报告与 `contracts/wuming-cycles.yaml`（若涉及）一致；文档回填与实测逐项一致。
3. 100 MHz 重新 P&R（同 flow），边界 probe 五组；记录 WNS/delay。
4. **族换源统计**：ID 译码族是否消失/换源；top-100 起始/终点。
5. 注入：关掉第二拍（`idSecondCycle=false`）⇒ 时序断言/探针 FAIL；`cp`+md5 还原回绿。
6. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 chipyard patches + `docs/core-wuqing-microarch.md` + 任务书；不改 `spec/`/`contracts/`；不提交/不 push。
7. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-008-译码操作数读切段.md`（wuming 的切法与周期表）；
- `docs/core-wuqing-microarch.md` §6.2/§6.3、§1.3（`idSecondCycle` 占位说明）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **pass=34 fail=0**（`run.sh --inject` **pass=9 fail=0**）；275/275 签名槽（golden=wuming RTL）+ 40/40 逐字段 trace + 44 例 `cs.*`/`sc.*`/control-flow 逐例 PASS；同镜像 A/B（单拍/两拍/`cp`+md5 还原三份独立重建）：**seq 0 EX/retire 275/275 各 +1**、应用窗口退休流（条数 103262、pc/insn）逐镜像相同、S12–S18 **20/20** 且 `families` 断言值全等（单拍/还原 vs 两拍）；S18 的 N=8 report-only 点列有 ±1.5 中位噪声、斜率不变；`compare_cycles` 的 gap 直方图：control-prev **6520 个 +1** / `other_prev` 中 88819 个 0（`other_prev` 共 92582，据 gap 直方图推得重定向惩罚 4→5），boot/轮询环另有少量 ±1/±n。
**修改文件**：`components/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingId.scala.patch`、`.../WuqingParams.scala.patch`、`.../chipyard/src/main/scala/config/DadaoConfigs.scala.patch`、`components/chipyard/changelog.md`、`docs/core-wuqing-microarch.md`、本任务书；运行期证据脚本与日志在运行期证据目录。
**验收结果**：
- 实现：`WuqingId` 新增 `d1Valid`/`d1Ctrl`/`d1Ip`/`d1Inst`/`d1Imm`/`d1Exc` 寄存级（ID1 译码、ID2 读口/前传/scoreboard；第三源仍在 ID2 的 `second` 拍），**每条指令都经 ID1→ID2（全族 ID 延迟 +1）**；`idSecondCycle` 默认 false、Tiny 配置置 true，单拍模式原样保留。
- 100 MHz（同 flow，server208 6550 s）：WNS **−3.729** / TNS −35165.941；LUT **99688** / FF **47602**；worst `id2ex_imm_reg[1] → mdu/fpSlow/remFt/rmagZ_reg[20]/CE` 13.096 ns（27 级，属 035 已有的多周期单元锥）。
- 边界 probe：g6 `ibuf/head_inst → id2ex_srcA` **无路径**（单拍注入版 13.404 ns / −3.59）；g7 `d1Ctrl→id2ex_srcA` **11.342 ns**、g8 `ibuf→d1Ctrl` **11.398 ns**（两半仍 >10 ns，如实记录）；g1 10.346 / g2 10.688 / g3 4.777 / g4 8.922 / g5 12.155。
- 族换源：top-100 起始 `head_inst` **36→0**，本件起始 `id2ex_imm`=100、终点 `rmagZ`47/`rem`31/`sigZ`12…；同一 probe 在 035 报告上命中 36/100（可达 FAIL）。
- 注入：单拍版 WNS −4.084 / TNS −50457.566、LUT 101886 / FF 47581，g6 13.404 ns 存在（g7/g8 无端点）；`cp`+md5 还原后配置 md5 回 `bdb86303…`、重建 `WuqingId.sv` 与主 P&R 载荷逐字节相同（`f97f42c5…`）。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` chipyard base+1 clean content=OK、changelog/index-blobs/knowledge rc=0；`spec/`/`contracts/`/`.tao/contracts/` 0 改；未提交/未 push。
**新发现/坑**：① 流水级只加**延迟 1 拍**（seq0 +1、应用窗口退休流不变），相对 S12–S18 不变；把「全族 +1」按 wuming FSM 的逐族 gap 去量会不成立——本件按任务书「或按实现的实际增量」记实测。② 新增 ID 级也参与冲刷 ⇒ 取指重定向惩罚实测 +1（4→5，6520 个 +1 gap），boot/轮询环按时序的迭代差使绝对拍数不能逐指令对齐（故 A/B 断言改为 seq0+1 + 退休流 + gap 归属，直方图落证据）。③ 切开后两半各 ~11.4 ns（不是 032 记录的 7.034 ns 读口口径），仍 >10 ns；原 14.398 ns 单锥已消失。④ 单拍/两拍两份 RTL 的 `tests/inst` 执行流（退休 pc/insn 与条数）逐镜像相同，功能等价。⑤ `synth_off` 的还原 md5 检查原误指 `WuqingCore.v`（实际生成 `WuqingId.sv`），已修脚本并用独立 `restored-gen.log` 现场对账。⑥ `run.sh` 的 `ab-restored-vs-true`/`ab-s12-*`/`ab-fail.count` 读静态 `.EXIT` 不随重跑重算（reviewer 已独立复算底层比较，均相等），建议纳入现算（reviewer F4）。
**遗留问题**：ID 两半（g7 11.342 / g8 11.398 ns）仍 >10 ns、本件 100 MHz WNS 仍 <0（任务不要求 ≥0，且新 worst 在 mdu/fpSlow 族）；`wbSecondCycle` 仍是占位；50 MHz 未重跑（任务只要求 100 MHz）；S18 窄元素 >2× 与 §6.3 既登记一致，未在本件改。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：自主逐行审查（全局 `subagent_depth=1`）。审查对象 = `WuqingId.scala` 的两级控制/读口/scoreboard、`WuqingParams` 的开关、`DadaoConfigs` 的置位、`probe.tcl` 的 ID 组与 A/B 证据脚本。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 ID2 与 ID1 重叠时，同拍「消费旧指令 + 接收新指令」的 `d1Valid` 覆盖顺序 | ✅已修 | 把 ID2 advance 块放在 ID1 accept 之前，accept 最后写（Chisel later-connect 胜） | 275/275 + 40/40；单拍/两拍/还原三份重建功能全等 |
| F2 把 `rawOf/readValue/z 口` 从 live `dec` 改为 `cSel`/`ipNow` 是否改变单拍语义 | ✅已验 | 单拍时 `cSel = Mux(second, ctrlReg, dec)`、`ipNow` 同旧；phase1 仅 `dstOld/busyB` 组合值变化且不在输出锥上 | 单拍版 275/275 与 wuming golden 全等；A/B `families` 全等 |
| F3 绝对拍数不能按「每指令 +1」断言（boot/轮询环按时序迭代、重定向惩罚 +1） | ✅已修（证据口径） | `compare_cycles.py` 改为 seq0 +1 + 退休流（pc/insn/条数）+ gap 归属直方图；新增 `cycle_attrib.py` 区分 control-prev | A/B 275/275 seq0+1、窗口流 103262 相同；control-prev 6520 个 +1、其他 88819 个 0 |
| F4 「全族 +1」按 wuming 逐族 gap 量不成立（流水级只加延迟） | ✅如实记录 | 完成区/§6.3 写明「延迟 +1、吞吐不变、相对 S12–S18 20/20 不变」，按任务书「或按实现的实际增量」 | 单拍 vs 两拍 `first_write`/`gap` 断言值全等；S18 斜率不变 |
| F5 g7/g8 两半各 ~11.4 ns，仍超 10 ns | ❌不修（任务不要求 ≥0；切段目标已达成） | 无；记录在 §6.3 与完成区「遗留」 | g6 无路径；g7 11.342 / g8 11.398 < 单拍 13.404 |
| F6 `synth_off.sh` 还原 md5 检查误指 `WuqingCore.v`（实际 `WuqingId.sv`），且缺文件仍报 FAIL=0 | ✅已修（脚本）+现场对账 | 改指 `WuqingId.sv` 并缺文件置 FAIL；新增 `restored-gen.log` | 还原 `WuqingId.sv` 与主 P&R 载荷 md5 均 `f97f42c5…` |
| F7 两处 RTL 模式与配置开关的耦合（默认 false + Tiny true + 注入 false） | ✅已验 | `require` 只留 `wbSecondCycle`；`WuqingTinyBaseConfig` 显式 true | 参数 dump `idSecondCycle=1`；注入版 13.404 ns、还原回绿 |

**判决**：F1–F4、F6–F7 已修/已验；F5 为如实披露的真实测量缺口（切段本身已达成，WNS 不要求 ≥0）。任务状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**方式**：只读复核 + 独立重跑 + 独立注入（`cp`+md5 备份，未用 `git checkout`/`restore`）。以下均为我在仓库根执行运行期证据目录内 `run.sh`（默认段与 `--inject`）的**真实输出**。

**重跑记录**
1. 主工作树守卫实跑：`run.sh: refusing to run in the main worktree` ⇒ `rc=2`（ISS-left-019 确认拒绝）。
2. 默认段两轮（首跑 + 注入还原后复跑）均 `rc=0`、`=== summary: pass=34 fail=0 ===`，关键行：
   - `signature images=275 failures=0`（golden=wuming RTL）；`trace 40/0`；`target …0 failed`（44）；`S12-S18 checks=20 failed=0`
   - `compare_cycles: images=275 seq0+1=275 window_retired=103262`
   - `TIMING 100MHz WNS=-3.729 TNS=-35165.941 LUT=99688 FF=47602`
   - probe：`g6 no_path`、`g7 11.342`、`g8 11.398`、baseline `13.404`；g1 10.346 / g2 10.688 / g3 4.777 / g4 8.922 / g5 12.155
   - `top-100 start id2ex_imm=100`；`ibuf head→ID CE hits=0`（同一 probe 打 035 报告 `hits=36 expect=36 rc=0` ⇒ 断言可达 FAIL）
   - 6 条 gate rc=0（`13 patch set(s), 536 patches OK`、`chipyard … clean=True content=OK`、knowledge/changelog/index PASS、`spec|contracts` 范围空）
3. `run.sh --inject` ⇒ `rc=0 pass=9 fail=0`：`WNS=-4.084`、`g6 13.404`、配置 md5 双侧 `bdb86303…`、注入网表 `0:169`、还原物==P&R 载荷。
4. **独立注入**：`cp` 备份配置（`bdb86303…`）→ `idSecondCycle true→false`（`5878d871…`）→ `make verilog`/`make` `rc=0`、生成物 `6b1e95d6…`、`d1Ctrl=0` → 重跑**同一** `run.sh` ⇒ **`rc=1`，`pass=30 fail=4`**：`FAIL: cycle A/B: false -> true seq-0 +1 (expected=0 actual=1)`（`seq0+1=0`、`exec delta histogram {0: 103262}`、`window_span_delta=0`）+ 3 条 gate FAIL（注入使源树 dirty，预期）→ `cp` 还原 `bdb86303…`、重建 `f97f42c5…`/`d1Ctrl=169` → 同脚本 `rc=0 pass=34 fail=0`。
5. 独立复算（不采信完成区）：`cycle_attrib.py` ⇒ `ctrl_prev … 1:6520`、`other_prev … 0:88819`；`compare-275-off/restored` 均 `275 / []`；`calib-restored == calib-275`（2804278 拍）、`s12-18-off/restored` 的 asserted families 与 `s12-18` 全等、`calib-off != calib-275`（注入确有效）；直读原始 rpt：worst `id2ex_imm_reg[1]/C → mdu/fpSlow/remFt/rmagZ_reg[20]/CE 13.096 ns / 27 级`，035 参照报告 worst `id2ex_ip → mdu/fpSlow 13.311 / −3.656`、`head_inst` 起始 36。

**周期口径（重点 1）**：`first_write`（EX→WB）与 S12–S18 都是**同一指令的相对距离**，ID 加拍对两者整体平移 ⇒「相对 20/20 不变」与「每条都经 ID1→`d1*`→ID2、全族 ID 延迟 +1」并存（第三源在两种模式下都另加 `second` 拍，结构同构）。绝对拍数只在 `seq 0` 必为 +1，其后每遇一次重定向再 +1（control-prev 6520 个 +1 ⇒ 惩罚 4→5），boot/轮询环按迭代漂移 ⇒ 改用「seq0 +1 + 应用窗口退休流 + gap 直方图」是**正确口径而非放宽**（功能等价另有 275/275 双模式 vs wuming golden 兜底）。三份独立重建为真：off/restored 均 275/275 零失败、restored 与 true calib 逐项相等、配置与生成物 `cp`+md5 复核一致、生成物与 P&R 载荷同值。

**约束核验**：`git status -uall` = 6 文件逐项对账（`spec/`/`contracts/`/`.tao/contracts/` 0 改、无其它组件改动）；完成区 14 行 ≤30、新增行无运行期目录与宿主绝对路径；HEAD 仍基线 `405284ab5`、无远端分支（未提交未 push）；§6.3/§5.4/§1.3 回填与我直读的 rpt/probe/family **逐项一致**；`require` 只留 `wbSecondCycle`、默认 false + Tiny 置 true；**验收前/后快照与 6 文件 md5 全等**（我的注入只落在私有构建树，已 `cp`+md5 还原并复跑回绿）。

**finding（文档级/证据脚本弱化点，不阻断，交 architect 收尾改）**：① 完成区与 §6.3「其他 88819 个 0」易读成"其余全为 0"——`other_prev` 共 92582、0 占 88819（±1/±n 噪声已披露），建议写「`other_prev` 中 88819 个为 0」；②「实测惩罚 4→5」实由 gap 直方图推得（基线 4 来自 032 §5.4），建议改「据 gap 直方图推得」；③ 台账中本任务仍在「待开始（未开工）」、进行中表为空（无派单时间），收尾需同步；④ `run.sh` 的 `ab-restored-vs-true`/`ab-s12-*`/`ab-fail.count` 读静态 `.EXIT` 不随重跑重算（我已独立复算底层比较，均相等），建议纳入现算。

**判决：Accepted** —— 验收命令块在我自己的重跑下全绿、独立注入红→还原回绿、约束无违反；①–④ 为文档级/证据脚本弱化点，按规则不阻断。

**下一步判断（结论供 architect，不改台账）**：037（WB 入队 A/B）**不建议**作下一步首选。本件 top-100 **100/100 全是 `id2ex_imm → mdu/fpSlow`（rem/rmagZ CE）族**，035 已是同族（worst 13.311/−3.656），036 后仍是唯一 worst（13.096/−3.729）⇒ WNS 由该多周期单元锥决定，与 ID/WB 均无关；ID 切段是指名任务的边界锥修复（原 14.398 ns 单锥确已消失），但对 WNS 无净贡献（−3.656→−3.729 略差，属切段后重布线）。建议先立一件「mdu/fpSlow CE 锥」的扇出/放置或切段任务（可复用本件 probe 法），037 顺延；ID 两半 11.3/11.4 ns 与 g5 12.155 为次一级目标。
