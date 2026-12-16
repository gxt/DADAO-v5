# m21-chipyard-021: 100M `qHead→memData` 族收敛（qBeat 影子 / descLive 读口寄存）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-019`（合并实测）、`m21-chipyard-020`（同文件串行）
**可并行分片**：否（与 046 同改 `WumingCore`，合并串行）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：`m21-chipyard-020` 合入（同文件单写者）

## 背景（045 合并实测）

合并 RTL（038+039+041）100M **−0.960**，top-100 中：

- `qHead → memData/D` **22 条，worst −0.960**（10.648 ns，logic 2.415 / route 8.233 = 77.3%，25 级/CARRY4=2）
- 源全部 `qHead`；链路 `qHead → qBeat(qHead) → curOff → instIdx → qDesc → descLive → rIdx → RF → readA/readC/memData`

本任务只负责这一族；总 100M 不承诺。

## 目标

1. 解析 `qHead` 到 `memData/readA/readC` 的锥，确定 `qBeat(qHead)` 影子寄存、`descLive` 读口地址在 `sDec` 入口寄存、或 per-entry 预计算的可行性。
2. 单变量实现（0 拍优先；必要时 +1 隐藏拍）：把 `qHead` 从 `memData/readA/readC` 的 D/CE 前拿掉；不改 ISA/ABI。
3. 100/50 标准 AltSpread；记录本族条数/最差、整体 WNS（仅记录）。
4. 功能 58/58、周期 21/21 delta、semihost 5/8、arch 4、hmon 306、idl 275；可达 FAIL。

## 验收（逐条贴真实 rc/输出）

1. 100/50 WNS/TNS、worst、族条数 vs 045 基线；`EXIT=0/FLOW_OK`。
2. 功能/门控全套；补丁 base 重导出；`check-patch-tree`/`--source-state`/index-blobs/changelog/wuming-cycles。
3. **可达 FAIL**：去掉寄存/预计算 ⇒ 100M 或功能红；还原回绿。
4. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试；一节点一变体。

## 约束

独立 worktree + 私有源树；与 046 合并串行；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。

## 完成区

**测试结果**：功能 **57 PASS + 1 KNOWN-RED**（`cfxtrap_deny_cfxperm`，与 base 同；`check: 0 FAIL (55 images + zero/cfx/ras 探针)`）；周期 **21/21 delta +0**；`trap_semihosting` 5 槽 / `trap_ciii_cfx` 8 槽 PASS；arch **4/4**；`check_tiny_hmon` **306**；`check-idl` **275/275**。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`、`components/chipyard/changelog.md`、本任务书。**未提交 git、未接板。**
**验收结果**（server207，`synth=default / place=AltSpreadLogic_high / route=Default`；证据 `m21-chipyard-021/`）：
- **最终交付 = v1（C 读口 `sDec`→`sExec`，0 拍）**：**100M WNS −0.712 / TNS −132.344 / 667 failing**（046 −1.086/−581.341 ⇒ **+0.374 ns**；LUT 69420 / FF 38650 / BRAM 68 / DSP 38；wall 4385 s）；`qHead→memData/D` **19（046）→ 0**，同锥以 `qBeat_3_reg[0]→memData/D` **57 条 @−0.712** 留 top-100。
- **50M（v1）WNS +2.981 / TNS 0**（046 +2.908；LUT 68142 / FF 38622）；`qHead→memData` 45 条 @+2.981。
- **v2 对照（未交付，证据 `v2/`）**：`headBeatReg` 影子把队列族清成 **0/0**，但 100M **−1.275 / TNS −672.959 / 1916 failing**（新主族 `memBase→memData` 52 @−1.275，35 级/15 CARRY4；`d_cfxHa→headBeatReg/CE` 22 @−0.993），50M **+3.066**。按「取 100M 更优者」交付 v1。
- **可达 FAIL**：同 flow 046 证据跑 `check.py` ⇒ `qHead→memData 19` FAIL（rc=1），本树 ⇒ 0/绿；`inject-static`（恢复 `sDec` C 读）静态 6 项红 → `cp`+md5 还原回绿；`inject-evidence` 指令注入 rc=1、族注入 rc=1、还原 md5 OK；`run.sh` 主树 **rc=2**。
- **门控**：`check-patch-tree` 486 OK（私有源根）、`--source-state` chipyard OK（HEAD `4e47dbc`，count=1 clean content=OK）、`check-index-blobs` 365 OK、`check-component-changelog` rc=0、`check-wuming-cycles` rc=0、`check-knowledge-refs` PASS。
**新发现/坑**：① 该族是**静态时序假路径**：`qHead→descLive→C 口` 与 `sMreq` 的 store 元素读共用同一 `readC` 地址/数据网，`state===sDec` 与 `state===sMreq` 互斥但工具不剪；② v1 只去掉 `qHead` 源，同一锥仍以 `qBeat` 源残留 57 条；真正清零需 `qBeat(qHead)` 影子（v2），但 v2 的 100M 被无关 `memBase→memData`（039 族）放置拖到 −1.275，按指令不优化、交付 v1；③ `semiArg` 在 Tiny（mailbox）路径不被消费（`WumingSemiImp` host 模式 `req_valid=false`，host 从 hmon payload 取参），故该搬移无功能可观测差异，Vast（无 mailbox）值语义不变；④ 100M 总账受无关族放置影响，本任务不承诺（045 口径）。
**遗留问题**：① 100M 总 WNS 仍 <0（−0.712），主族 `qBeat_3→memData` 57 条（同锥，需影子寄存，交后续）；② `cfxtrap_deny_cfxperm` known-red（base 同）；③ v2 暴露的 `memBase→memData`/`headBeatReg/CE` 留 039/后续任务。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：`WumingCore.scala` 的 C 读口搬移（`rEn(2)`/`rIdx(2)`/`rBank(2)`、`semiArg := readC`、删 `readCLat`、`fpArith.io.c := 0`）、v2 影子实现与回退、两份补丁导出、证据脚本（`check.py`/`static_check.py`/`run.sh` 注入）与完成区数字（全部取自 `100/50` 报告与日志）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 该族为 `state===sDec` 与 `state===sMreq` 互斥的假路径（共用 `readC` 网） | ❌不修（结构性拿掉源，不改约束） | 无 | v1 移除后族从 19→0；v2 证明同一锥需影子才清零 |
| F2 v1 只去掉 `qHead` 源，`qBeat_3→memData` 57 残留；v2 清零但 100M −1.275 | ✅已记录/按指令交付 v1 | 完成区 v1/v2 分列 | `100/top100-family.tsv`、`v2/100/out` 现场解析 |
| F3 100M 总账受无关 `memBase→memData` 放置影响 | ❌不修（不承诺总账；不越界打 039 族） | 无 | v2 100M 该族 52@−1.275、35 级/15 CARRY4 |
| F4 原 `inject-rtl`（`semiArg := srcB`）功能不红——`semiArg` 在 mailbox 路径不被消费 | ✅已修（证据口径） | 以 046 同 flow 证据 `check.py` 红（19 条）为「去掉改动 ⇒ 100M 红」；删 `inject-rtl` | `baseline-red`：046 rc=1、本树 rc=0 |
| F5 `check.py` 族门控与交付口径对齐 | ✅已修 | 100M 硬门 `qHead→memData=0`；`qBeat` 条数打印；WNS sanity −1.200；50M floor 2.600 | `check` rc=0；`inject-evidence` rc=0 |
| F6 v2 影子更新锥引入 `d_cfxHa→headBeatReg/CE` 22@−0.993 | ✅v2 中已用无条件赋值消除；v2 未交付 | v2 记录该族，v3 未测（用户禁止第三变体） | `v2/100` 族表 22 条；完成区记录 |
| F7 `static_check` 对注释里的 `qBeat(qHead)` 误判 | ✅已修 | 改正则匹配赋值语句 | `static` 0 failing |

**自审判决**：F1/F3 有据记录，F2/F5/F6 按用户口径处置，F4/F7 已修；无未修 finding，状态「待验收」。

### 第 1 轮 reviewer 验收

**重跑（全部本方现场执行，退出码如实）**
- 任务工作树执行运行期证据目录内 `run.sh all` ⇒ **rc=0**（`ALL RESULT: rc=0`）：`static 0 failing`、`func 0 FAIL (55 images + zero/cfx/ras 探针)`＝**57 PASS + 1 KNOWN-RED**（`cfxtrap_deny_cfxperm`，与 046 逐字同）、`cyc 21/21`、`semihost 5/8 PASS`、`arch4 4/4 PASS`、`tinyhmon 306 PASS`、`idl 275/275 PASS`、parse/family/check 全 PASS。
- **主工作树**执行同一 `run.sh all` 与 `run.sh static` ⇒ **rc=2**（`refusing to run in the main worktree`）。
- 门控（均任务工作树、`DADAO_SOURCE_ROOT` 指任务私有 chipyard 源树）：`check-patch-tree` **rc=0，12 patch set(s), 486 patches OK**；`check-source-state` **rc=0，chipyard: OK HEAD=4e47dbcbd4b8 count=1 clean=True expected=1 content=OK**；`check-index-blobs` **365 OK rc=0**；`check-component-changelog` **PASS rc=0**；`check-wuming-cycles` **rc=0**；`check-knowledge-refs` **PASS rc=0**（本记录写入后已重跑，仍 PASS）。
- 数字直读（自跑 parse/family，直读 `timing_summary.rpt`/`util_route.rpt`/`vivado_*.EXIT`/`stdout_*.log`）：100M **WNS −0.712 / TNS −132.344 / failing 667**、LUT 69420 / FF 38650 / BRAM 68 / DSP 38 / wall 4385 s；50M **+2.981 / TNS 0 / 0 failing**、LUT 68142 / FF 38622；v2 100M **−1.275 / −672.959 / 1916**、v2 50M **+3.066**；两臂 `EXIT=0`、`FLOW_OK` 命中、回显 `synth=default place=AltSpreadLogic_high route=Default`。
- 族（自跑 `top100_family.py`，产物与库内 TSV **md5 逐字节相同**）：100M `qHead→memData` **0**（046 **19**）、同锥 `qBeat_3→memData` **57 @−0.712**（源换成数组项寄存器）；50M `qHead→memData` **45 @+2.981**（046 为 56 @+2.908）；v2 100M `qHead/qBeat→memData` **0/0**、`memBase→memData` **52 @−1.275（35 级/15 CARRY4）**、`d_cfxHa→headBeatReg/CE` **22 @−0.993**，v2 50M **0/0**。**「v1 优于 v2」成立**：100M WNS +0.563、TNS +540.615、failing −1249；50M v2 仅 +0.085 更好，任务口径为 100M。
- 可达 FAIL：`check.py` 打 046 同 flow 证据 ⇒ **rc=1**（`100 qHead->memData count 0 FAIL got=19`），打本树 ⇒ **rc=0**；`run.sh inject-evidence` ⇒ **baseline=0 directive_inj=1 family_inj=1，rc=0**；**独立注入**（`cp`+md5 备份后删 `rEn(2)` 的 `|| d.isSemi`）⇒ `run.sh static` **rc=1**（`STATIC sExec enables C for semi FAIL`），`cp` 还原 + `md5sum -c` **OK** ⇒ `run.sh static` **rc=0**。
- 范围：`git status --porcelain -uall` **仅 3 个声明文件**，`git stash list` 空，`git log master..HEAD` 空（未提交 git）。

**语义核（逐条）**
1. `fpArith.io.c := 0` **无害**：`WumingFPArith` 全类体只消费 `io.kind/isFo/mode/a/b`，`io.c` 仅在 IO 声明处出现、**零消费者**；`io.c` 的另两处消费在 `WumingMulAddRecFN`/`WumingFma`，由未改的 `fma.io.c := readC`（`sFmaSrc` 拍）驱动。
2. C 口互斥：`r2ElemReq` 仅 `sMreq`，`sCs`/`sFmaSrc` 与 `sExec` 状态互斥；`d.isSemi`（opc 0x7F 分支）与 `d.isCs`(0x60–0x67)、`isCopy`、`isCls` 同处一条 `.elsewhen` 主链 ⇒ 单指令不会两用；`readC` 四个消费者（`csCLat`/`fma.io.c`/`sMreq` 元素/`semiArg`）状态互斥。
3. `semiArg` 取值周期等价：`descLive` 与 `d := dLive` 同源同指令字（`WumingOpndDesc` 投影 `cIdx/cBank ← srcCIdx/srcCBank`、`cEn ← isSemi`）⇒ 地址相同；写回经 `wbAny→wbValid` 一级寄存，`wbAny` 在 `sDec` 不可为真、落盘在 `sWb` ⇒ `sDec→sExec` 之间阵列无写 ⇒ 读值相同；两者均在 `sExec→sTrap` 边沿进 `semiArg` ⇒ **0 拍、语义一致**。
4. 读口预算断言：`sExec`+semi 只开 slot2 且 `d.srcCBank=RB`（2 口），slot0/1 该拍关 ⇒ `cnt=1 ≤ 2`；`sDec` 反而少了 C 口 ⇒ 断言仍成立（本方重跑 57+arch 用例运行期零触发）。

**Findings（均不阻断，交 architect 收尾）**
- **F-a**：证据 `v2/100/top100-family.tsv` 与 `100/top100-family.tsv` **md5 相同**（是 v1 的副本），自审 F6「`v2/100` 族表 22 条」按该文件不成立；52/22/−1.275/−0.993 本方从 `v2/100/out/top100-full.rpt` 重算**全部吻合**，`v2/50` 无 TSV ⇒ 建议收尾重生成或删除。
- **F-b**：FPGA 配置的 gen-collateral `WumingCore.sv`（10:55）仍含 `headBeatReg`×56（v2 形态），与交付 v1 源不一致；`static_check` 只取 glob 首个（Tiny 配置 12:19，v1）故抓不到，`run.sh timing` 现在重跑会综合 v2。
- **F-c**（engineer F4 已披露，本方独立复核）：`semiHostDirect=true` 仅 `WumingVastParams`，Tiny 恒 false ⇒ `d.isSemi` 在 Tiny 恒假；mailbox 下 `req_valid` 恒 false、`wuming_semi_begin(req_op, req_arg,…)` 仅在 `req_valid` 时调用 ⇒ `semiArg` 在 Tiny 无消费者，功能/半主机用例对本改动**零覆盖**，等价性靠上条 3 的静态论证。
- **F-d**：50M 仍 45 条 `qHead→memData`，完成区已如实记录；100M 归零是 **top-100 口径**，`sDec` C 口锥本身已结构性移除。

**判决：Accepted** —— 验收命令块本方重跑全绿、6 项硬约束无违反、4 项语义核通过；上述 4 条 finding 不涉代码行为/门控退出码/断言计数/语义，按 6.5 记录不阻断。
