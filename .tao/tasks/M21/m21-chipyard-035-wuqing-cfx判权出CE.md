# m21-chipyard-035: wuqing cfx/例外判权移出 ID 的 CE（借 wuming 020/021）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-034`（RAS 读口收敛；同组件串行）
**可并行分片**：否（`WuqingCore`/`WuqingId`/`WuqingExecute` 单写者）
**预估**：6–8 h（含一次 100 MHz P&R ≈ 83 min）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景

100 MHz 边界实测（`m21-chipyard-032` 的 dcp）：

- `ras/entries_1_reg[3] → id2ex_ip_reg/CE`：**13.613 ns**（−4.246，30 级，route 86%）；
- 路径后段：MEM 例外脉冲 → `id/_mem_io_cfxAddr` → `id/ctrlReg_cfxHa` → **`gewu/id2ex_cfxPerm`** → `ntag` CE。

根因（实测改写，非「ID→Gewu→ID 组合环」）：`WuqingId` 的 `inReady` 不含 `cfxPermDenied`、`cfxHa` 不回吃 permDenied，故「`id.io.cfxPermDenied` 组合驱动 ID 发射」不成立。真实机制是 `gewu.permDenied → mem.excpValid → flushYoung → ex.mcFlush → ex.in.ready → id.outReady → idFire → CE`——`mcFlush` 本意只掐多周期单元的**发射**（`mc.valid`），却误挂在 EX 接受门 `io.in.ready` 上，把例外脉冲锥进 ID 的 CE。

**wuming 有同类结论**（`m21-chipyard-020/021`）：`curCfx→pfBeatV/CE` 78→0、semihost 第三操作数 `sDec`→`sExec`，做法都是**把 cfx 比较/判权从 CE 或组合路径上移走**（改成寄存/后移一级），而不是压平逻辑。

## 目标（本件只做这一件事）

把 **`mcFlush` 从 EX 接受门 `io.in.ready` 摘掉**（只留在多周期发射门 `mc.valid`），使 `id2ex` 的使能/CE 不再依赖例外冲刷脉冲；**不改拍数**（判权仍在 EX 同拍判、`mc.valid` 仍带 `mcFlush` 保证同拍发射被 kill）。

## 范围

1. `WuqingCore`/`WuqingExecute`：把 `mcFlush` 从 EX 接受门 `io.in.ready` 摘掉（只留在多周期发射门 `mc.valid`）。
2. **不搬 cfx 判权**（`cfx2rd` 判权保持在 EX 判，`id.io.cfxPermDenied` 仍打进 `id2ex`）：搬到 EX/MEM 复算要第二个 Gewu 读口（`gewu.io.addr` 由 ID 读与 MEM 写共用、`cfx2rd_crrr_cfx.S` 18 组背靠背 `cfx2rd`）⇒ 必加拍，违反「周期不变」。
3. 保持 `cfx2rd`/`cfx2rc`/`trap`/`escape` 的异常语义与优先级（`CFXPERM` 与 `CFXESC`/`CFXREG` 不得混同，§5.5）。

## 验收

1. 功能：275/275（签名槽+退出码）、031 trace 40/40；cfx 专项（`trap_ciii_cfx`、`cfxtrap_deny`、`cfx2rd`/`cfx2rc`、`escape_ciii_cfx`、未实现 cfx 的 trap/escape）逐条 PASS。
2. **周期不变**：S12–S18 与 032 逐项一致（`cfx2rd` gap 3 等），275 cycle 不整体 +1。
3. 100 MHz 重新 P&R（同 flow），用 032 同款边界 probe 五组；记录 WNS/delay，**不要求本件 ≥0**。
4. **族换源统计**：`ras→id2ex CE` 是否消失/换源，top-100 起始/终点统计。
5. 注入：把判权改回 ID 组合（或去掉 EX 拒绝分支）⇒ 功能/时序断言 FAIL；`cp`+md5 还原回绿。
6. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 chipyard patches + 任务书；不改 `spec/`/`contracts/`；不提交/不 push。
7. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-020-*.md`、`m21-chipyard-021-*.md`（wuming 的 CE 族处置）；
- `docs/core-wuqing-microarch.md` §5.5（精确异常三段切）、§8（Gewu 边界，`ADR-0053`）。

## 完成区

**测试结果**：275/275 签名槽（golden = wuming RTL）+ 40/40 逐字段 trace + cfx 7/7（`cfx2rd`/`cfx2rc`/`trap`/`escape`/`cfxreg` deny/`cfxtrap` deny/`fence` 逐条 PASS）；**周期不变**：同镜像 A/B（撤掉本件那一行重建 vs 本件 vs `cp`+md5 还原重建）三份 per-id 标定逐 id 相等（合计 2772506 拍、0 镜像不同）；S12–S18 20/20 且其 JSON 与 034 逐项相同。
**修改文件**：`components/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingExecute.scala.patch`、`components/chipyard/changelog.md`、本任务书。
**验收结果**：
- 100 MHz（同 flow：synth=default / place=AltSpreadLogic_high / route=Default）：WNS **−3.656** / TNS −42738.77（034 −4.189 / −53370.383；032 −5.303 / −82103.805）；LUT 101844 / FF 47615（034 100523 / 47677）。worst = `id2ex_ip → mdu/fpSlow/remFo/rmagZ/D` 13.311 ns（39 级）。
- 五组边界 probe（本件 delay/slack ← 034 ← 032）：g1 `ras→id2ex CE` **10.416/−0.978** ← 12.413/−2.715 ← 13.613/−4.246；g2 `ras→ntag CE` **9.841/−0.426** ← 13.297/−3.476 ← 14.756/−5.303；g3 `id2ex→mem/cur` 5.614/4.455 ← 5.113/4.425 ← 5.221/4.212；g4 `mem/cur→mem/res` 8.250/1.423 ← 8.568/1.091 ← 8.309/1.397；g5 `mem/res→pushEntry` 11.823/−1.798 ← 11.991/−2.281 ← 13.477/−3.537。
- 族换源：034 的 top-100 是 `id2ex_ctrl_dst0` 起始 100 条、终点全 `ntag*`（经 `gewu.permDenied → mem.excpValid → ex.in.ready → idFire`）；本件 top-100 起始 `id2ex_ip`=62 / `head_inst`=36 / `id2ex_inst`=2，终点 `rmagZ`=33 / `rem`=13 / `ntag_3_34`=9 / `i`=8 / `mbZ`=5…。机械判据：`gewu.permDenied → core/(ntag_|id2ex_)` 命中 **0/100**（034 100/100，同一 probe 在旧报告上可 FAIL）、`ex.in.ready` 全域 **0/100**（034 100/100）；`permDenied` 仍见 62/100，但全部落在多周期单元**发射**门（`mc.valid` → `mdu/fpSlow/*_reg`），**结构必需**（同拍发射逃 kill 仅 RTL 论证；275 例不覆盖该情形、reviewer 独立注入功能仍绿）。
- 注入（`cp`+md5 还原、无 git 还原）：① 把判权放回 ID 发射（`inReady && !(cfx2rd && gewu.permDenied)`）⇒ `cfxreg_deny_cfxperm` 200k 拍断言 rc=255、签名 0 字节 RED → 还原重建 → GREEN；② 把 `!io.mcFlush` 放回 EX 接受门 ⇒ 源级不变量 RED → 还原 GREEN。
- 门控：私有树 `check-patch-tree` **0 problem**（13 patch set(s), 536 patches OK）、`--source-state` chipyard `HEAD=aae90451b949 count=1 clean=True content=OK`；`check-component-changelog` / `check-index-blobs` / `check-knowledge-refs` rc=0；`spec/`、`contracts/` 0 改；未提交、未 push。
**新发现/坑**：① 与 034 的 `calib-275.json` **不能**逐字节比——`m24-testcases-*` 改了 `tests/inst`、`m23-toolchain-001` 换了 toolchain，275 镜像 ELF 已变（034 合计 2769567 拍 vs 本件 2772506 拍），故周期改用同镜像 A/B 证。② 032/034 记的「permDenied → ntag CE」真实机制是 `permDenied/trapDenied → mem.excpValid → flushYoung → ex.mcFlush → ex.in.ready → id.outReady → idFire → CE`：`mcFlush` 本意只掐多周期单元的**发射**（`mc.valid`），挂在接受门上是误挂（本件即修此处）。③ 把 `cfx2rd` 判权搬到 EX/MEM 复算要第二个 Gewu 读口：`gewu.io.addr` 由 ID（读）与 MEM（写/判权）共用、ID 靠 `cfxPortBusy` 停等，且 `cfx2rd_crrr_cfx.S` 有 18 组背靠背 `cfx2rd` ⇒ 必加拍，违反「周期不变」；该结果本就随 `id2ex` 在 EX 判（§5.5 口径），不动。④ 新首族仍是 `permDenied → mcFlush → mc.valid` 的**发射**锥；要移走须重做 MDU kill/launch 握手（`issueFire` 与 `killValid` 同拍时新 op 会逃过 kill，见 `WuqingMdu` 用 `mulPend` 旧值判断）——单列任务。⑤ 私有树在运行期目录下被 git 忽略，`git status --porcelain` 不能作「注入已生效」证据，须用注入前后 md5 不等。⑥ 本件 100 MHz P&R 同 flow 同机用时 **2h02**（034 为 83 min），无重试/超时，仅记录。⑦ `run.sh` 的周期 A/B 断言读的是早先生成的静态 `ab-cycles.log`（不重跑 `ab_cycles.sh`），建议后续改判三份 calib md5 现场相等（reviewer F4）。
**遗留问题**：100 MHz WNS 仍 <0（−3.656；任务不要求 ≥0）；50 MHz 未重跑（任务只要求 100 MHz）；`docs/core-wuqing-microarch.md` §6.3 的 032/034 时序数未回改（本任务只改组件+任务书）；`cfx2rd` 判权结果仍随 `id2ex` 到 EX 判定（见 ②/③，属设计口径而非缺陷）。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：自主逐行审查（全局 `subagent_depth=1`）。审查对象 = `WuqingExecute` 的唯一改动行 + `WuqingCore` 里 `mcFlush`/`mcFire`/`id2exValid` 的接受-清空关系。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 接受门去掉 `!mcFlush` 后，被杀的多周期指令可能启动并误写寄存器 | ✅已修（论证+仿真） | `mc.valid` 仍带 `&& !io.mcFlush`；`mcFlush == wbRedirect \|\| mem.flushYoung`，两者本拍都让核心清 `id2exValid` | 275/275 + 40/40；注入②能把「接受门带 mcFlush」判红 |
| F2 接受但被丢弃的 mdu 指令会多打一拍 `trace-ex`，可能破坏 40 例字段 trace | ✅已验（无需改） | — | 275 镜像 `trace-ex` 计数 == `trace-retire` 计数（537962/537962，0 镜像不等） |
| F3 旧版靠 `in.ready=false` 压住 `id.outReady`，新版是否漏压 | ✅已验 | — | 同拍 `mcFire`（`in.fire && sbSet`）把 `id.outReady` 压到 0，与旧版等价（两种写法 `idFire` 恒同） |
| F4 周期基线直接取 034 的标定文件 | ✅已修 | 改为同镜像 A/B（BASELINE/WITH-CHANGE/RESTORED 三份） | 三份逐 id 相等、0 镜像不同、合计同为 2772506 |
| F5 族断言原写「permDenied 全消失」 | ✅已修 | 改成 `permDenied → core/(ntag_\|id2ex_)`=0 与 `ex.in.ready`=0，其余只记录 | `run.sh` 28/28 PASS；旧报告上同 probe 100 命中（可达 FAIL） |
| F6 任务书 §范围 1「`id.io.cfxPermDenied` 直接驱动 ID 发射」与 RTL 不符 | ⏸披露（不修代码） | — | `WuqingId` 只有 `outCfxPermDenied := cfxPermDenied`（打进 `id2ex`），判权点在 EX；搬到别处需第二 Gewu 口（完成区 ③） |
| F7 私有树被 git 忽略，`git status` 不能证明「注入已生效」 | ✅已修 | 注入脚本改为比对注入前后 md5 | 注入日志打印 md5 变化与还原后 md5 |


#### 第 1 轮 reviewer 验收

**重跑（我自己的终端输出；命令在任务 worktree 根执行，运行期证据目录内的 `run.sh`）**

- 主树执行拒跑：`run.sh: refusing to run in the main worktree (…)`、`RC=2`（仓库根判据生效）。
- 默认：`run.sh` ⇒ `=== summary: pass=28 fail=0 ===`、`EXIT=0` —— 275/275 签名、40/40 trace、cfx 7/7、A/B 2/2、`CYCLE-TOTAL 2772506`、S12–S18 20/20 且与 032/034 同 md5、`TIMING … WNS=-3.656 TNS=-42738.77 LUT=101844 FF=47615`、族 4 项 0、门控 8 项 0。
- 注入复跑：`run.sh --inject` ⇒ `pass=1 fail=0`、`EXIT=0`；`inject-issuegate: RED … ['cfxreg_deny_cfxperm'] → restore GREEN`；`inject-mcflush: RED … (VIOLATED) → restore GREEN`，还原 md5 `79b3d062…` / `ec6e62f6…`。
- **独立注入（非 engineer 自检）**：去掉 `io.mc.valid` 的 `&& !io.mcFlush`（`cp`+md5 备份、无 git 还原）⇒ `run.sh` ⇒ `pass=25 fail=3`、`EXIT=1`（`check-patch-tree` rc=2、`check-source-state` rc=2、`content=OK` rc=1）；**功能面 275/275+40/40+7/7 仍绿**（见 F5）。还原 md5 `ec6e62f6…`=注入前、重建后 `run.sh` ⇒ `pass=28 fail=0`、`EXIT=0`。
- 快照对账：`git status --porcelain -uall` 前后均恰 3 行，三文件 md5 前后同 `405dbd16…`/`83a7f33e…`/`1c046d78…`；被测 `WuqingExecute.scala` `ec6e62f6…`、`WuqingId.scala` `79b3d062…` 与注入前一致；HEAD 仍 `6f0a81c63`。

**机制与安全性（逐行读 RTL，不采信叙述）**：`WuqingCore:227-230` flush 分支优先于 `idFire` ⇒ 同拍被接受的指令本拍必清 `id2exValid`（不存活）；`:345` 置 `nbusy` 在 `:373` 全清之前 ⇒ 忙位不泄漏；`WuqingId:263` flush 清 `second`、ibuf 由 redirect 重取。新旧唯一有别情形 `id2exValid && useMdu && flushYoung` 下 `mcFire = in.fire && sbSet = in.ready` ⇒ 新 `outReady = … && !mcFire ≡ 0 ≡` 旧值 ⇒ `idFire`/`seqReg`/`id2ex` 内容恒同（周期与签名不变可由此解释）。生成物 `WuqingExecute.sv:444` `io_mc_valid_0 = … & ~io_mcFlush` ⇒ 发射门仍带 mcFlush；`WuqingMdu:622/681` kill 读 `mulPend` 旧值、同拍发射必逃 kill ⇒ 该门**结构必需**。

**数字（我复算，非采信完成区）**：`timing_summary.rpt` 原文 `WNS -3.656 / TNS -42738.770`；五组 probe 原文 `Data Path Delay` 10.416/9.841/5.614/8.250/11.823、slack −0.978/−0.426/4.455/1.423/−1.798；族（自写脚本复算 top-100）：034 报告起始 `id2ex_ctrl_dst0`=100、终点全 `ntag_*`、`permDenied` 100、`ex.in.ready` 100；本件起始 `id2ex_ip`62/`head_inst`36/`id2ex_inst`2、`permDenied→core/(ntag_|id2ex_)`=0、`ex.in.ready`=0、`permDenied` 62 条 **62/62 经 `ex_io_mcFlush`**、终点全落 mdu 寄存器（rmagZ33/rem13/i8/mbZ5/passBitsZ3）；三份 calib md5 同 `9057d518…` 合计 2772506；`s12-18.json` 与 032/034 md5 同 `fc7078b9…`。
**034 calib 不可比（理由成立）**：034 基线 `3ba832d55`(12-11 18:54) 之后 `tests/inst` 63 文件、`toolchain/` 820 文件变更（`add.sb_orrr_rd.S` 已改），我逐 md5 比两套 images ⇒ **59/275 不同**。

**约束核验**：只改 3 文件（`git status -uall` 前后一致）；`spec/`、`contracts/` diff 为空；未提交、未 push（HEAD=基线、无新提交）；完成区 12 行 ≤30、grep `.work/|/tmp/|/home/|/mnt/|~` 无命中；任务书 `**状态**`=待验收；`check-knowledge-refs` rc=0。

**发现（不阻断本件，须 architect/主会话收尾处置）**：
- **F1（须 architect 改写任务书）**：§背景「ID→Gewu→ID 组合环」与 §范围 1「`id.io.cfxPermDenied` 驱动 ID 发射」在 RTL 不成立（`WuqingId:233` 的 `inReady` 不含该信号、`cfxHa` 不回吃 permDenied），本件实际修的是 `mcFlush` 误挂接受门 ⇒ 收尾时改写 §背景/§范围 1 并写明实际改动。
- **F2（须主会话修，阻断 /complete）**：台账 `m21-chipyard-035` 行仍在「待开始」⇒ `make check-milestones-fresh` FAIL（A1 表=待开始/册=待验收；R1 有 worktree 未移「进行中」；`m21-testcases-015` 同类）。台账单写者是主会话、派单时漏移，engineer 不可写。
- **F3**：`docs/core-wuqing-microarch.md §6.3` 仍为 032 数（034 亦未回改）⇒ 按既有惯例可接受，建议 M21 收尾统一回改。
- **F4**：`run.sh` 的周期 A/B 断言读的是早先生成的静态 `ab-cycles.log`（不重跑 `ab_cycles.sh`）⇒ 建议改判三份 calib md5 现场相等。
- **F5**：完成区④「功能必需」是 RTL 论证；我的独立注入显示 275 例不覆盖「同拍发射逃 kill」（功能仍绿）⇒ 措辞宜改「结构必需」或补一条定向用例。

**判决：Accepted** —— 验收 1–7 在我自己的重跑下全部通过（`run.sh` 28/28、`run.sh --inject` 1/1、独立注入 RED→还原 GREEN），约束无违反；F1–F5 交 architect/主会话收尾。
