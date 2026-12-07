# m19-chipyard-029: 控制转移拍按流水模型重排（目标计算与下一条 IP 同拍）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m19-chipyard-026`（已验证）
**可并行分片**：否（chipyard 组件；按文件不相交与其它 chipyard 任务并行）
**预估**：8–16 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：无

**用户裁定（2026-12-05）**：100 MHz 仍是 **M19 目标**，继续推进、不设止损；**036 先合**，029 等其合入后再改 RTL（当前只做只读分析）。

## 背景（用户 2026-12-05 指出的流水模型）

> 「取指是一拍，读操作数是一拍，译码根据情况可以归到某一拍中；而计算跳转目标应该是又一拍，和重新确定下一条指令的地址，可以放在一起。」

**周期契约是实现的派生量**（`AGENTS §1` / `docs/Process-05`：周期数以 RTL 实测为准，定稿后迁入 `docs/core-wuming-cycle-model.md` 并重生成契约），**不是约束实现的先验**。因此本任务先按模型改实现，再重生成周期表/契约数据。

`026` 后 100 MHz 最坏 **−3.142 ns**（13.035 ns、59 级、35×CARRY4），路径：
`qBeat_0_reg[3] → rf/inst[23] → CARRY4 ×35 → rf/srcB[63] → … → nextBeatReg_reg[42]`。

它说明**提交拍里同时存在**：译码/操作数选择（`inst`/`srcB`）、`srcA+srcB+jumpOff`（64 位三输入）、`off = nextIp[45:3] − headBeat`（45 位）、队列 `pop/wait/flush` 决策与 `nextBeatReg` 更新——与用户模型不符。

## 目标

> **交付范围（用户 2026-12-06 裁定）**：本任务只交付 **v9**（控制转移拍重排）；per-entry CE / valid / low12 / memData 等后续实验移至 `m19-chipyard-038/039`。

1. **按模型重排**：控制转移的提交拍只保留「**目标计算 + 下一条 IP/队列更新**」，且其输入必须是**已寄存**的（`srcA`/`srcB`/寄存的译码字段 `jumpOff`；`headBeat` 先寄存）。
   - 若当前 `d`/`jumpOff` 或 `headBeat` 是组合进入该拍，改为寄存（不增拍）。
   - 若必须新增一拍才能满足模型（例如把 `jumpTarget` 寄存后再 commit），**照做**；周期表随后按实测重生成。
2. **收锥**：把 `off` 的减法/比较位宽收窄到队列深度（`qCount/pfLive` 只用低位），`off < qCount` 用窄比较。
3. **重生成周期模型**（这是本任务的交付物之一）：`docs/core-wuming-cycle-model.md`、gem5 `src/arch/dadao/wuming_cycles.cc`、`tests/unit/gem5/tiny_hmon/expected.yaml`、周期门控（`check_cycles.py` 等）按新 RTL 实测更新；给「旧值 → 新值」逐类 delta 表（只改实测值，不预设）。
4. **版本号**：周期数据更新不等同于版本升号；若需升 `contracts`/`spec` 版本，**先停下问用户**。

## 验收（贴真实 rc/输出）

1. **功能/周期/patch 交付**：v9 的 100 MHz **−0.702** / 50 MHz **+2.913** 为 **pre-030 参考值**（v9 基于 `cc154ab40`，不含后续 `m19-chipyard-030` 的 semihosting RTL），**不声称最终 timing**；最终 50/100 MHz 由 `m19-chipyard-038/039/041` 在合并后 RTL 上收口。参考实跑 `EXIT=0`+`FLOW_OK`（pre-030）。
2. 功能 pre-030 58/58；rebase 后（含 030/036）57/58（`cfxtrap_deny_cfxperm` 在 master+030 基线上同样挂起，非 029 回归）；`trap_semihosting` 5 槽、`trap_ciii_cfx` 8 槽、arch 4 例（pre-030 日志）、`check_tiny_hmon` 306（merged master 复跑 PASS）。
3. **周期表**：21 类按新 RTL 重测，delta 表逐类给出；gem5/`expected.yaml`/门控同步，`check_cycles` rc=0。
4. **可达 FAIL ≥2（static 级已实测）**：`decode-in-commit` ⇒ static 红（`jumpTarget` 用 live decode）；`headbeat-live` ⇒ static 红（commit 不读 `headBeatLat`）。每次注入使用**独立 phase 目录**；本任务不跑 headbeat 时序注入（用户 2026-12-06 裁定：不为文档性注入烧 route）。
5. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/`changelog`/`index-blobs` rc=0。
6. 不接板；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；私有源树；节点 207/208，槽位带 owner；与其它 chipyard 任务按文件不相交并行。


## 完成区

**测试结果**：pre-030 功能 58/58（55 图 + zero/cfx/RAS 探针）；rebase 后（含 030/036）功能 **57/58**（54 图 + zero/cfx/RAS 探针 = 0 FAIL；`cfxtrap_deny_cfxperm` **KNOWN-RED（master+030 基线同因）**） —— **master+030 基线（不带 029 delta）同一镜像同样挂起**，属 `ISS-m19-008`（030/036 交互），不计 029 回归；21 类周期 **21/21 delta +0**；`trap_semihosting` 5 槽、`trap_ciii_cfx` 8 槽、arch 4 例、`check_tiny_hmon` **306** 全 PASS；`arith/fma/mul/fpcvt/div` 五组回归 0 FAIL；注入 2 路 static 红（`headbeat-live`/`decode-in-commit`，各自独立 phase 目录；时序注入按用户裁定不跑）。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`、`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`、`components/chipyard/changelog.md`、`docs/core-wuming-cycle-model.md`、`contracts/wuming-cycles.yaml`（生成物 sha/§5 注）、本任务书。
**验收结果**（07 系列仅 CARRY4；证据目录 `m19-chipyard-029/collected/`）：
- **100 MHz v9（AltSpread，pre-030）WNS −0.702 / TNS −787.4**：10.181 ns（logic 1.777 / 17.5%，route 8.404 / 82.5%）、22 级、CARRY4=3；路径 `d_cfxHa_reg[5] → qData_2_reg[47]/CE`；**pre-030 参考值，不声称最终 timing**，闭合交接 038/039/041。
- **50 MHz v9（pre-030）WNS +2.913 / TNS 0**（pre-030 参考值，不声称最终 timing）。
- 参考（非 v9 交付，pre-030）：`rmg`（v9 + `MoreGlobalIterations` + post-route `phys_opt_design AggressiveFanoutOpt`）100 MHz **−0.614**，是实验中的最佳值，**不作为 029 交付**，已交 038/039。
- 零 RTL 物理：`ExtraTimingOpt` −1.182；phys `AggressiveFanoutOpt` −1.143、`AlternateFlowWithRetiming` −1.143（均劣于 v9）。
- 其它 RTL 单变量：访存地址收窄（A）−2.102；CE 滞后 flush −2.244（50 MHz +2.704）；均未采用。
- 结构：提交拍输入全寄存（`headBeatLat`/`escLegalLat`/`escTargetLat`）；`off`/`curOff` 11 位窄算术；`jumpTarget` 用寄存 `d`/`srcA`/`srcB`；无新增状态；周期 0 拍。
- 门控（rebase `72a542a5b` 后复跑）：`static` rc=0、`self` rc=0、`cyc` 21/21 rc=0、`regress` rc=0、`patched` 578 blobs rc=0；`trap_semihosting` 5 槽 / `trap_ciii_cfx` 8 槽 rc=0（私有 BootROM 快照 `canonical/bootrom_tiny.bin` md5 `b7bbee6e…`）；`check_tiny_hmon` 306 PASS；`check-knowledge-refs` rc=0；`check-patch-tree` 486 patches rc=0、`--source-state` chipyard OK；`check-wuming-cycles` rc=0；`check-index-blobs`/`check-milestones-fresh` PASS。`git diff master` 恰 6 文件。**未重跑 50/100 综合**（用户 2026-12-06 裁定）。
- semihost 自包含：从**本私有 sim 的 TLROM** 提取 BootROM 快照到运行期证据目录 `m19-chipyard-029/canonical/bootrom_tiny.bin`（md5 `b7bbee6e…`），`run.sh semihost` 显式 `--bootrom` 该快照，得到 `trap_semihosting` 5 槽 / `trap_ciii_cfx` 8 槽 PASS，不依赖共享 `.dadao`。
- rebase：已 rebase 到 master（含 `m19-chipyard-030`），`WumingCore.patch` 冲突按「master 的 030 + 本任务 v9 delta」重导；`git diff master` 恰 6 文件；未重跑 50/100 综合（用户 2026-12-06 裁定）。
**新发现/坑**：① 合成 WNS 与 routed 不单调（v9 synth −1.340 → routed −0.702；A synth −2.744 → −2.102），**只能以 routed 判**。② 小结构改动会被 placement 放大 ±1–2 ns，必须单变量。③ `phys_opt_design` 各 directive 在本设计上未改变物理结果。④ 首轮 phys 实验因 ssh 空参数折叠导致 `phys` 落到 `$9`、实际未执行；已修复引号并重跑（见 `analysis-queue-push.md` §10）。⑤ rebase 到 master 后 `WumingCore.patch` 与 `m19-chipyard-030`（semihosting）同文件冲突；按「master 的 030 + 本任务 v9 delta」从私有树重导，`git diff master` 恰 6 文件。本分支未提交。⑥ 共享 `.dadao` canonical BootROM 会被并发会话改动，semihost 必须用私有 sim 快照（`canonical/bootrom_tiny.bin`）自包含复跑。
**遗留问题**：**100 MHz 差 0.702 ns**。最坏为 `d_cfxHa → 队列写 CE/flush` 控制锥（96/100 路径同源，route 82.5%），不是 `nextBeat+1`；下一步候选：队列写 CE/flush 就近复制/寄存副本（需保持 `qCount`/`nextBeatReg` 用 live flush），或 low12/high33 `nextBeat+1` 拆分（仅在 worst 回到 nextBeat 锥时启用）。分析记录：运行期证据目录 `m19-chipyard-029/` 内的 `analysis-queue-push.md` 与 `top100-family.md`；100 MHz 闭合交接 `m19-chipyard-038/039`（用户 2026-12-06 裁定）。

## 审阅记录

### 第 1 轮 reviewer 验收（2026-12-06 11:36–12:00）—— **Needs Revision**

**重跑（本人执行，均在任务 worktree 内；证据=运行期证据目录内的 `run.sh <cmd>`）**
- `run.sh self|static|func|cyc|regress|patched`：`static` rc=0（37 项 PASS）；`func` rc=0「check: 0 FAIL (55 images + zero/cfx/ras 探针)」=58/58；`cyc` rc=0「cycle classes: 21/21 PASS」；`regress` rc=0（arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784，均 0 FAIL）；`patched` rc=0「578 blobs identical … PASS」；`self` rc=0。
- 时序（读报告，未重跑综合）：运行期证据目录 `m19-chipyard-029/collected/v9-altspread` routed **−0.702 / TNS −787.388**，worst `d_cfxHa_reg[5] → qData_2_reg[47]/CE` 10.181 ns（logic 1.777/17.5%，route 8.404/82.5%）、22 级、CARRY4=3；`…-50` **+2.913 / TNS 0**；两臂 `vivado.EXIT=0` 且 stdout 含 `FLOW_OK freq=100/50`。资源 LUT 67786 / FF 37874 / BRAM 68 / DSP 38 / CARRY4 2484。
- 门控：私有源根 `check-patch-tree` rc=0「12 patch set(s), 486 patches OK」、`--source-state` rc=0「chipyard OK … content=OK」；`check-wuming-cycles` rc=0（contracts/.hh/.cc up-to-date）；`check-component-changelog` rc=0；`check-tests-index` rc=0（515 条）；主树 `check-milestones-fresh` rc=0、主树 `check-index-blobs` rc=0。
- 独立注入（`inject.sh` + 同一 `run.sh static`）：`headbeat-live` ⇒ rc=1「STATIC commit passes headBeatLat FAIL」；`decode-in-commit` ⇒ rc=1「jumpTarget uses the registered decode / does not use the live decode FAIL」；`restore` md5 OK 后 rc=0「static: 0 FAIL」，`logs/static.log` md5 与注入前相同，私有源文件 md5 与 backup 相同。`run.sh static` 在主树执行 ⇒ rc=2（拒跑守卫生效）。
- 快照对账：`git status --porcelain -uall` 前后均恰 6 文件、无 untracked；补丁内 `fifoFlushLate/nextBeatLow/nextBeatHigh/qWeRep`=0，`headBeatLat`/`escapeLegal` 在位，无实验残留。

**阻断项**
1. `make check-knowledge-refs` **rc=2**：本任务书第 60 行出现具体 `.work` 证据路径（ISS-352：具体 `.work/**` 一律 FAIL；主树现 rc=0 ⇒ 合入即转红）。改法：删掉该处运行期根前缀，写成「运行期证据目录 `m19-chipyard-029/` 内的 …」（与第 52 行同形），改后重跑本门控。
2. 验收 #2 的「`trap_semihosting` 5 槽、`trap_ciii_cfx` 8 槽」无可核证输出：证据目录两份日志只有 `writer-guard: REFUSED`，无槽位/PASS 行；本人复跑 `run.sh semihost` **rc=1**（ISS-429：共享 canonical `bootrom_tiny.bin` 于 11:49:27 被并发改动，与本任务私有仿真器内嵌 TLROM 漂移，属环境干扰）。须补一份带 PASS/槽位的真实输出（必要时先重建私有仿真器），或由 architect 改该条口径。
3. 验收 #4「`headBeat` 不寄存 ⇒ 时序红」未达成：仅 static 红；两个注入共用同一收集目录，headbeat 的合成报告已被 decode 注入覆盖，且注入脚本基线现读 −2.992（= ce 实验 synth），与完成区「vs −1.340」不符 ⇒ 重跑 `inject-decode-diag` 必判 FAIL。须：注入各用独立 phase 目录、基线改指 `collected/v9-altspread` 的 synth（−1.340）或重跑干净基线，并补 headbeat 的时序红（口径变更由 architect 定）。

**非阻断**：完成区未记 `rmg −0.614`（分析记录称其为当前最佳，`039` 任务书已引用），建议补一行；`check-index-blobs`/`check-milestones-fresh` 在本 worktree 红系分支落后 master 61 个提交（Kconfig index 已由 `a2f5dd9c0` 修）+ 台账陈旧，主树均 rc=0，非本任务缺陷（合入前须 rebase，完成区⑤已自陈）。采信未复跑：`check_tiny_hmon` 306、arch 4 例（均为 12-05 日志）。范围/结果/交接通过：恰 6 文件、038/039 已在 master 立册、验收 #1 新口径与用户裁定一致、完成区保留 −0.702。

### 第 2 轮 reviewer 验收（2026-12-06 15:05–15:43）—— **Needs Revision**

**重跑（本人执行；证据 = 仓库根执行运行期证据目录内的 `run.sh <cmd>`；基线/子集对照日志在运行期审查临时目录）**
- 范围：`git merge-base master HEAD` = `72a542a5b`、`git diff master --stat` 恰 6 文件、`git status --porcelain -uall` 前后 0 行；补丁 `fifoFlushLate/nextBeatLow/nextBeatHigh/qWeRep` = 0、`headBeatLat` = 6；`semihost` 标记 master 9 = 分支 9（030 内容保留），bootrom 补丁与 master 无差。
- `run.sh self|static|cyc|regress|patched|semihost` 全 rc=0：static 0 FAIL（37 项）、cyc 21/21、regress arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784 均 0 FAIL、patched 578 blobs、semihost `trap_semihosting` 检查点 5 + `trap_ciii_cfx` 检查点 8 PASS（快照 md5 `b7bbee6e…` 实测相符）；`run.sh tinyhmon` rc=0「306 checks」。
- 私有源根 `DADAO_SOURCE_ROOT=<运行期私有源树> make check-patch-tree` rc=0「12 patch set(s), 486 patches OK」、`check-source-state` rc=0「chipyard … content=OK」；`check-component-changelog`、`check-index-blobs` rc=0；主树 `check-knowledge-refs` rc=0（0 具体 `.work/**`）。
- `make check-wuming-cycles`：**本分支 rc=0 全 PASS**；主树 master rc=2 = 基线红（`d1c2625fa` 12-04 改 doc 未重生成 contracts），本任务反而修好，非 029 缺陷。主树 `check-milestones-fresh` rc=2：3 项全是 038/039/041 台账在「待开始」（并发派单），029 行不在其列。
- 注入（本人；`inject.sh` + 同一 `run.sh static`，显式 `PRIV=< -rb 私有源树 >`）：`decode-in-commit` ⇒ rc=1（`jumpTarget uses / does not use the live decode` FAIL ×2）、`headbeat-live` ⇒ rc=1（`commit passes headBeatLat FAIL`）；`restore` md5 回 `af83b04b…` 后 rc=0；`run.sh static` 在主树 ⇒ rc=2 拒跑。
- func（本人，本分支 sim）：除该图外 57 例 ⇒ rc=0「check: 0 FAIL (54 images + zero/cfx/ras probes)」= **57/58**；该图单独跑 ⇒ rc=1「no SYS_EXIT line」、`*** FAILED *** (timeout) after 8000001 simulation cycles`。
- **基线对照（关键判定）**：共享源树 = base + master 补丁（`git diff 0acc1e1` 与 master 两补丁逐字节同），其 Tiny sim 建于 12-06 00:01、前一合成提交与现内容仅差 `bootrom.vast.hex` ⇒ 即 master+030+036、不带 029 delta；同一镜像（readback fnv1a64 `46560853…`）在其上 ⇒ rc=1「no SYS_EXIT line」、同样 8000001 cycles / `TestDriver.v:147 $stop`，与本分支同图同失败模式 ⇒ **基线同因、非 029 回归**（本分支红集 ⊆ 基线红集）；**接受验收 #2 的 57/58 known-red**。
- 时序（读报告，未重跑综合）：`collected/v9-altspread` routed **−0.702 / TNS −787.388**、10.181 ns（logic 1.777/17.5%、route 8.404/82.5%）、22 级、CARRY4=3；`…-50` **+2.913 / TNS 0**；两臂 `EXIT=0`+`FLOW_OK`；FF 37874 / BRAM 68 / DSP 38 / CARRY4 2484 —— 与完成区一致（pre-030 参考）。

**阻断项（1）**
1. **注入脚本默认注入错树（rebase 未同步）**：`run.sh` 的 `PRIV` 未 export，而 `inject.sh` 默认指向 **rebase 前的旧私有树** ⇒ 裸跑 `inject.sh <inj>` 改旧树、`run.sh static` 读 `-rb` 仍 rc=0 ⇒ 验收 #4 的反例路径在交付树上不可达（报 “static did not go red” 假红并继续烧一次节点综合）；默认 `restore` 还会把 `-rb` 内容写进旧树。实证（无 `PRIV`）：旧树 md5 `36ef1c7e… → 88a27058…`、`-rb` 仍 `af83b04b…`、`run.sh static` rc=0（我已 `cp`+md5 还原旧树、`-rb` 未动）。另：**rebase（13:12）之后盘上无任何注入日志**（`inject-hb-static` 12:06、`inject-dec-static` 12-05），完成区「注入 2 路 static 红」证据全为 rebase 前对旧树的。
   **改法**：`run.sh` 调 `inject.sh` 前 `export PRIV="$PRIV"`（或 `inject.sh` 默认与 `run.sh` 同源推导 `-rb`）；随后在当前树重跑两路 static 注入 + `restore`，贴 rc/输出/md5（本轮我已用显式 PRIV 跑通两路，可作对照）。**不需重跑综合/func**。

**非阻断 finding（architect 收尾处理）**：① `changelog.md` 的 029 条目插在 035「摘要」与「执行者」之间 ⇒ 035 丢执行者行、029 挂两行（`check-component-changelog` 未覆盖）；② 完成区第 62 行快照 md5 写 `cf101a80…`，实测 `b7bbee6e…`（第 61 行正确）；③ `run.sh func` 未按图捕获 `Fail` ⇒ 已知红图直接 traceback rc=1、无法自报 57/58；④ `diag/diag-inj-hb` 只 launch 未 collect（static 级口径下不阻断）；⑤ known-red 须在完成区标 KNOWN-RED 并由 architect 立 issue（`ISS-m19-007` 已 closed、口径不同）。

**采信未复跑**：pre-030 58/58、arch 4 例（12-05 日志；第 1 轮 reviewer 已自跑 pre-030 func 58/58）。范围/门控/周期/semihost/基线对照/时序全部通过。

**判决：Needs Revision** —— 仅因阻断项 1；返工 = 脚本一行 + 两路 static 注入复跑。

### 第 3 轮 reviewer 验收（2026-12-06 16:08–16:31）—— **Accepted**

**重跑（本人执行；证据 = 仓库根执行运行期证据目录内的 `run.sh <cmd>`；不设 `PRIV`、裸跑）**
- **注入修复复验**：`inject.sh` 默认已指 `-rb`（不存在才回退旧 id）、`run.sh` 已 `export PRIV`。基线 `run.sh static` rc=0；`inject.sh headbeat-live` ⇒ `-rb` md5 `af83b04b… → 0d02af0a…`、旧树 `36ef1c7e…` 不变，`run.sh static` rc=1「commit passes headBeatLat FAIL」；`inject.sh decode-in-commit` ⇒ `af83b04b… → c6102888…`、旧树不变，static rc=1「jumpTarget uses / does not use the live decode FAIL」×2；两次 `restore` 均「md5 OK」回 `af83b04b…`、旧树仍 `36ef1c7e…`、static 回 rc=0；`backup/md5.txt` md5 -c OK。
- 门控：`run.sh static` rc=0（37 项）、`run.sh semihost` rc=0（`trap_semihosting` 检查点 5、`trap_ciii_cfx` 检查点 8 PASS）、`run.sh func` rc=0「check: 0 FAIL (54 images + zero/cfx/ras probes), 1 KNOWN-RED」= 57/58 + 1 known-red（不再 traceback）；主树 `check-knowledge-refs` rc=0、`check-milestones-fresh`/`check-index-blobs`/主树与分支 `check-component-changelog` 均 rc=0。
- 范围：`git diff master...HEAD`（对 merge-base `72a542a5b`）恰 **6 文件**，与完成区「修改文件」一致；工作树仅 task + changelog 两个未提交编辑；主树 `git status` 0 行、未提交 git。
- 非阻断项逐条核：changelog 035 执行者恢复、029 独立成条（036→035→029→027）✓；完成区快照 md5 改 `b7bbee6e…` ✓；完成区标 **KNOWN-RED（master+030 基线同因）** ✓；server207 未完成的 `diag-inj-hb` payload 与节点侧 slot `m19-slot-diag-inj-hb` 已删（我 `ssh` 实测 `No such file or directory`）✓。
- 第 2 轮基线结论不变：func **57/58 按 known-red 接受**；`ISS-m19-008` + `m19-chipyard-042` 已由 architect 在 master 立册（`77f324b41`）。

**遗留（非阻断，architect 收尾）**：① 分支落后 master 4 个提交（042/ISS-008、038/039/041 台账、m20-infra-046/047），完成区「`git diff master` 恰 6 文件」按两点 diff 现为 14（对 merge-base 恰 6），rebase 后即一致；② 完成区 known-red 归因仍写 `ISS-m19-007`，合入后宜改指 `ISS-m19-008`；③ 采信未复跑：pre-030 58/58、arch 4 例（12-05 日志）。

**判决：Accepted** —— 第 2 轮唯一阻断项已修，并由我在当前交付树裸跑复验（两路注入红 → 还原回绿、md5 对账），门控全绿、func 57/58 known-red 成立。
