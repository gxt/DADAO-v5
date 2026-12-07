# m19-chipyard-038: 100M 前端控制族收敛（per-entry CE / valid+!qFull）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m19-chipyard-029`（控制转移重排 v9，合入后作为 base）
**可并行分片**：否（与 `m19-chipyard-039` 同改 `WumingCore.scala.patch`，合并串行）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：`m19-chipyard-029` 合入

## 背景（用户 2026-12-06 裁定，方案 A）

029 v9 的 100 MHz 为 **WNS −0.702**、50 MHz +2.913；最坏路径是 **CE/控制锥**：

- `d_cfxHa_reg[5] → qData_2_reg[47]/CE`，10.181 ns（logic 1.777 / route 8.404 = **82.5%**），22 级、仅 3 个 CARRY4
- top-100 中 **96/100 同源**，端点为 `qData/qBeat/qDesc` 的写 CE
- 根因：`qData/qBeat/qDesc` 共约 900+ 触发器共享 `fifoPush && !fifoFlush`，且 flush 依赖译码字段与中断/flush 逻辑

## 范围边界（用户 2026-12-06）

038 只做队列写 CE/valid；**同步异常/异步中断入口族交 `m19-chipyard-041`**（+1 拍、先 mask），不要在 038 里混做。


> **数据口径（2026-12-06）**：029 v9 的 100M −0.702 / 50M +2.913 是 **pre-030** 参考值；本任务在**合并后的 RTL**（含 030）上重新测量，最终 timing 以本任务/后续测量为准。

## 目标

1. **方案 A：per-entry CE**（先做，语义零变化）
   - `CE(i) = fifoPush && !fifoFlush && (tail === i)`（或 one-hot tail 选择）
   - 900+ 扇出拆成 8×112；不改队列深度、不加 valid 位、不改状态机
2. **方案 B：`!qFull` + valid 位**（A 不足时）
   - `qBeat/qData` 在 tail 处按 `!qFull` 写（或 +1 项后无条件写），push 只置 `valid(tail)`、pop 清 `valid(head)`、flush 全清
   - 把 `d_cfxHa/flush` 从 CE 前面拿掉；读口按 valid 检查
3. **top-100 路径族统计**：按源族/目的族/CE-D/跨域、CARRY4、route 占比分类，给出 A/B 后下一族建议。
4. **本族收敛**：本任务只负责本族（CE 或 nextBeat/memData）；**总 100 MHz WNS ≥0 由 `m19-chipyard-044` 在合并后统一判定**；50 MHz 不退化（≥ +2.280）。
5. 若 A+B 仍差，记录下一族并交接（不得无界扩大本任务）。

## 验收（逐条贴真实 rc/输出）

> **验收修订（用户 2026-12-06）**：100 MHz 总目标不再由本任务承担（`m19-chipyard-044` 负责 038+039+041 合并后的总测量与 ≥0 判定）。本任务验收 = **本族收敛**：`d_cfxHa → qData/qBeat/CE` 不再是最坏族；记录本族 100/50 MHz WNS 与 top-100 中 CE 条数；**不要求**单独把总 WNS 推到 ≥0。A/B 结果已够，不再为总目标加新实验。

1. 本族收敛：100/50 MHz routed WNS/TNS，top-100 中 `qData/qBeat` CE 条数与最坏路径（源/目的/级数/CARRY4/route）；资源。
2. 功能：58/58、21 类 delta 表、`trap_semihosting` 5 槽、`trap_ciii_cfx` 8 槽、arch 4、`check_tiny_hmon` 306。
3. **可达 FAIL**：去掉本族修复（自由槽写/索引）⇒ 时序或功能红；还原回绿。
4. 周期表若变化按实测回填；`check_cycles` rc=0。
5. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/changelog/index-blobs rc=0。
6. 不接板、不提交 git、完成区 ≤30 行；**禁止** MoreGlobalIterations/长时盲试后端。

## 约束

独立 worktree + 私有源树；与 039 同文件，合并串行（同组件单写者）；证据脚本固定「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。

## 完成区

**测试结果**：功能 **57/57**（54 图 + zero/cfx/ras 探针，0 FAIL；`cfxtrap_deny_cfxperm` 在合并 RTL 为 known-red：本 B sim 与 v9 基线 sim（同私有树、无 B）都跑到 SYS_EXIT code=0，且签名同为比 oracle 多一个 `…0080` 槽；master 基线 sim 则 8M 拍超时（029 reviewer 实测）——非 B 引入，未改 RTL）；21 类周期 **21/21 +0**；`trap_semihosting` 5 槽 / `trap_ciii_cfx` 8 槽 PASS；arch **4/4** PASS（本任务私有 Vast sim，canonical BootROM guard OK）；`check_tiny_hmon` **306** PASS；`arith/fma/mul/fpcvt/div` 0 FAIL。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`、`components/chipyard/changelog.md`、本任务书。**未提交 git、未接板。**
**验收结果**（同 flow、同节点 server207，**Default place**（实测；非 AltSpread，与 023/026/029/039/041 的 AltSpread 数字不可直接比较）+ 默认 route；证据目录 `m19-chipyard-038/collected/`）：
- **本族收敛（交付 B：自由槽写 + `!qFull` 门）**：100 MHz top-100 中 `qData/qBeat` CE **0 条**、`d_cfxHa` 源仍 40 条但端点已变为 `nextBeatReg/D`（−1.824）；`d_cfxHa → qData/qBeat/CE` 不再出现。50 MHz 队列 CE 也 **0 条**（CE 端点是入口族 `trapNum/syncNum` 48 条）。
- **100 MHz：WNS −1.831 / TNS −1786.6**；worst `memElem_reg[4] → memData_reg[60]` 11.541 ns（logic 3.454 / route 8.087 = 70.1%），39 级，CARRY4=18；LUT 67,127 / FF 37,882 / BRAM36 64 / DSP 38。
- **50 MHz：WNS +2.420 / TNS 0**；worst `d_cfxHa_reg[3] → nextBeatReg_reg[42]/D` 17.235 ns（logic 2.857 / route 14.378 = 83.4%）；LUT 66,109 / FF 37,828。
- **对照**（同 flow）：A（per-entry CE + `dontTouch`）100 MHz −1.886；合并 RTL 基线（无 038 改动）**−1.897** 且 top-100 队列 CE 已为 0（030 后该族已离开 top-100）。**B 相对基线 +0.066 ns（放置噪声内）**，结构收益是把 900+ 触发器的 flush CE 拆掉。
- **可达 FAIL**：注入 `b-drop-write`（删自由槽写）⇒ static 红（2 条断言：variant 缺失）+ **功能红**（zero 探针无 SYS_EXIT）；`cp`+md5 还原后 sim md5 `13cfb3c4…` 前后相同、static 0 FAIL、3 图功能回绿。
- 门控：`static`/`func`/`cyc`/`regress`/`semihost` rc=0；`check-patch-tree` 486 patches rc=0、`check-source-state` chipyard OK（HEAD `857358c`，content=OK）、`check-index-blobs` rc=0、`check-wuming-cycles` rc=0、`check-component-changelog` PASS、`check-knowledge-refs` rc=0。`check-milestones-fresh` 在任务树红（分支台账落后 master：038/039/042 行），**主树 rc=0**，非本任务缺陷。
- 证据脚本 `m19-chipyard-038/run.sh`：主树执行 rc=2、非 git 目录 rc=2；`inject-check b-drop-write` 自检 rc=0（红→还原→绿）。
**新发现/坑**：① 030/036 后队列 CE 族在合并基线已退出 top-100（0 条），本任务实际收益是结构性 + 0.066 ns，不是总 WNS。② Vivado stub 缺 030 新增的 `FROMHOST/HOST_MODE/TOHOST` 参数与 `cycle` 端口，合成直接失败；已补运行期 `stubs/dpi_blackboxes.sv`（不入库）。③ 运行中编辑 `run.sh` 会让 bash 读到错位字节（两次语法错误）——证据脚本先冻结再跑。④ `cfxtrap_deny_cfxperm` 在合并 RTL 为 known-red：B 与 v9 基线 sim 输出逐字相同（多一个 `…0080` 槽），master 基线 sim 8M 拍超时；确认非 B 引入，issue 待立。
**遗留问题**：本任务不背 100 MHz 总目标（交 `m19-chipyard-044`）。剩余主族：`memElem → memData/srcA/srcB/lrOld`（38+22 条，交 `m19-chipyard-039`）、`d_cfxHa → nextBeatReg/D`（40 条，队列 push 决策）、50 MHz `ip → trapNum/syncNum/CE`（48 条，交 `m19-chipyard-041`）。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：`WumingCore.scala` 的队列写改动（私有树 `63bd7cdb…`）、导出补丁、changelog、证据脚本 `run.sh`/`inject.sh`/`static_check.py`/`family.py`、完成区数字（全部取自 `collected/{base,A,B,B50}` 的报告）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 Tiny 分支直接用 `pushWord` 而非 `pushData`，需证明二者在 push 拍等价 | ❌不修（有据） | 无 | `fetchRespData`（Tiny）= `addressOrder(imemD.data)`，`pushData` 的两个产生式同表达式；功能 57/57 + 21 类周期 0 |
| F2 Vast 分支 `qDataNow = pushData` 是否被验证 | ✅已验 | 无 | 私有树重建 `WumingVastConfig` sim（`cff737eb…`），arch 4/4 PASS（canonical hex guard OK） |
| F3 `run.sh static B` 明细写在 `static-B.log`、stdout 只有汇总，注入时红明细只留在函数输出 | ⏸延后（不影响判定） | 无 | 注入红的两条 FAIL 断言已在 `run.sh inject-check` 输出中；`logs/static-B.log` 保留绿明细 |
| F4 `func` 默认跳过 known-red 图，是否掩盖真实回归 | ✅已记录 | `--skip` 打印 `[KNOWN-RED]`，另设 `cfxtrap` 子命令复现挂起 | 首轮 A 跑在同一图崩溃（`no SYS_EXIT`）；B 的 `cfxtrap` 运行见 `logs/cfxtrap.log` |
| F5 合并基线只测了 100 MHz，未测 50 MHz | ❌不修（口径修订） | 无 | 用户 2026-12-06 修订：本任务只证书本族，总判定交 044；基线为额外参照 |
| F6 运行期 stub 补参数属流程件、未入库 | ✅已记录 | 完成区「新发现」② | 基线/ A/ B 三次合成都通过 `WumingSemi` 展开 |
| F7 任务树 `check-milestones-fresh` 红 | ❌不修（越界） | 无 | 主树同门控 rc=0；红项为分支台账落后（038/039/042 行），台账归主会话 |

**自审判决**：F2/F4/F6 已处置，F1/F5/F7 有据不修，F3 延后且不影响判定；无未修 finding，状态「待验收」。

### 第 1 轮 reviewer 验收（2026-12-06，全部本人独立重跑）

**重跑记录（命令 → 真实输出/退出码；证据 = 仓库根运行期证据目录内的 `run.sh` 与 `family.py`）**
1. 本族（只读原始报告，不重跑综合）：`family.py collected` 现场解析 —— B top-100 **CE 端点 0 条**、`qData/qBeat` 目的 0 条、`d_cfxHa` 源 40 条全部止于 `nextBeatReg/D`（worst −1.824）；A CE 14 条（pfBeatV 族）、base CE 0 条、B50 CE 48 条（trapNum 32 + syncNum 16）。`timing_route.rpt` 直读 WNS/TNS：A −1.886/−2290.084、B −1.831/−1786.567、B50 +2.420/0、base −1.897/−2776.329；B worst `memElem_reg[4]→memData_reg[60]` 11.541 ns、logic 3.454/route 8.087、39 级、CARRY4=18；资源 B LUT 67,127/FF 37,882/BRAM36 64/DSP 38、B50 66,109/37,828 —— 与完成区逐项一致。
2. 流程标记（直查 collected 原始文件）：A/B/B50 `vivado.EXIT=0` + `FLOW_OK` + `route_design done` 各 1 ⇒ **EXIT=0/FLOW_OK 成立**；**base 臂无 vivado.EXIT、无 FLOW_OK、无 routed.dcp**（stdout 止于 write_checkpoint，timing/util/top100 报告 19:45 已完整落盘 ⇒ −1.897 与 top-100 数据有效），见 F2。
3. 功能重跑：`run.sh func` rc=0「**57 PASS、0 FAIL、1 KNOWN-RED**（54 图 + 3 探针）」；`cyc` rc=0「**21/21 PASS**、delta +0」；`semihost` rc=0（`trap_semihosting` 检查点 **5**、`trap_ciii_cfx` 检查点 **8**，均 PASS）；`arch4` rc=0「**4/4 PASS**」（VAST_SIM 指本任务私有 Vast sim，与 run.json 记录一致）；`tinyhmon` rc=0「**check_tiny_hmon: PASS (306 checks)**」；`regress` rc=0（arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784，全 0 FAIL）。
4. known-red：B sim 与「无 B 的 v9 基线 sim」跑 `cfxtrap_deny_cfxperm` 输出**逐字同**（签名 md5 同 `ecb1f37a…`，均 `SYS_EXIT code=0`、5 槽含 `…0080`；039 侧 `knownred-base029` 第三次独立复现同签名，基线私有树与 029-rb 同 commit `f982123`）⇒ **逐字同、非本任务引入成立**；但比对用 oracle 为 12-04 冻结版（3 槽），042 合入后 expected 已是 5 槽 ⇒ 按现行用例该图匹配，见 F3。
5. 可达 FAIL：`run.sh inject-check b-drop-write` 本人重跑 **rc=0**（`static: 2 FAIL`（variant 断言）+ `tiny_probe.Fail: zero_regs: no SYS_EXIT line` 功能红 → 还原后 `static: 0 FAIL`、功能回绿、sim md5 `13cfb3c4…` 前后相同）；另做**独立手工注入**（不经 inject.sh，直接删自由槽写块）→ `run.sh static B` **rc=1（2 FAIL）** → `cp`+md5 还原 → **rc=0**、源 md5 `63bd7cdb…` 复原、backup `md5sum -c` OK。`run.sh` 主树 **rc=2**（拒跑）、任务树 **rc=0**、非 git 目录 **rc=2**。
6. 门控：主树 `check-patch-tree` **rc=0**「12 patch set(s), 486 patches OK」；任务树+私有源树 `check-patch-tree` **rc=0**「486 OK」、`check-source-state` chipyard **OK**（HEAD `857358c`、clean=True、content=OK）；`check-index-blobs` **rc=0**（365 new-file OK）；`check-component-changelog` **PASS**；`check-wuming-cycles` **rc=0**；任务树 `check-knowledge-refs` **rc=0**（本记录写入后复跑仍 rc=0）；主树 `check-milestones-fresh` **rc=0**；任务树 `check-milestones-fresh` **rc=2**（2 项均因分支台账停在「待开始」而任务书已「待验收」/有 worktree —— 分支落后，完成区已披露）。
7. 范围与快照：`git status` 恰 **3 文件**（任务书 / changelog / WumingCore 补丁），与完成区「修改文件」逐字一致；审查前后 3 文件 md5 对账，changelog 与补丁未被 reviewer 触碰；未提交 git、未接板、还原全程 `cp`+md5（未用 checkout/restore/stash）、无 MoreGlobalIterations/长时盲试、完成区 ≤30 行。

**采信未复跑项**：四臂 Vivado 原始运行（按派单口径只读报告、不重跑综合）；`stubs/dpi_blackboxes.sv` 补参数坑（仅核文件存在）；v9 基线跑的完整命令行（以签名逐字同 + 039 独立佐证替代）。

**findings（不阻断；F1–F3 须 architect 在收尾提交改正/注明）**
- **F1（必改）完成区与 changelog 写「AltSpread place」与实测不符**：四臂 stdout 均为 `Command: place_design`（无 `-directive`）、launch 回显 `place=Default`、collected 全树无 AltSpread 字样 ⇒ 实为 **Default place**（`launch FREQ TAG` 默认 PDIR 为空，`arm` 才带 AltSpread 默认）。收尾把完成区与 changelog 两处改为 Default place，并注明与 023/026/029/039/041 的 AltSpread 数字不可直接对比。
- **F2 base 臂缺收尾标记**：无 vivado.EXIT/FLOW_OK/routed.dcp（收集发生在 write_checkpoint 中途），报告完整故对照数字有效；收尾注明。
- **F3 known-red 口径**：「比 oracle 多一个 …0080 槽」仅对 12-04 冻结 oracle（3 槽）成立；042 后 expected 为 5 槽且 B sim 输出完全匹配 ⇒ 按现行用例为绿。逐字同/非本任务引入不受影响；收尾注明或改标。
- **F4** `run.sh flowcheck` 的 `FREQS="50 100"` 与 collected 目录名（A/B/B50/base）不符 ⇒ 恒红不可用（本次 EXIT/FLOW_OK 由直查原始文件完成）。
- **F5** run.sh 头注释称每臂 AltSpread，与 `launch` 实际默认不符（与 F1 同源）。
- **F6** 任务树默认 `check-patch-tree` rc=2（4 problem：共享源树已含 041/039、任务 patch 集停在 029）——分支落后所致、与 038 内容无关；主树与私有源树两口径均 rc=0。合入时 WumingCore/GewuFile 补丁与 master 冲突需人工串行解（任务书已预告合并串行，039 先例已验）。
- **F7**「030 后该族已离开 top-100」的归因与 place 变更混淆（base 在 Default 下同样 0 条；029 在 AltSpread 下 96/100），收尾宜改写为「本 flow 下 base 亦 0 条，归因未隔离」。
- 环境（非 038）：主树 `check-knowledge-refs` rc=2，命中项属并行会话 m20-infra-049 的任务书（其第 41 行运行期路径引用），与本任务无关；任务树 rc=0。

**判决：Accepted** —— 任务书验收 1–6 与派单核验 1–7 在本人重跑下全部成立，约束无违反；F1–F7 按「文档级小错不阻断」交 architect 收尾处理，其中 F1（AltSpread→Default）必须在提交前改正。
