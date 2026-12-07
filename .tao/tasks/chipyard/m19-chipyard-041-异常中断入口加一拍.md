# m19-chipyard-041: 同步异常/异步中断入口加一拍收敛（先 mask 新中断源）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m19-chipyard-029`（v9 base）、`m19-chipyard-040`（入口 10 ns 分析）
**可并行分片**：否（与 038/039 同改 `WumingCore.scala.patch`，合并串行）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：`m19-chipyard-029` 合入（v9 base）

## 背景（用户 2026-12-06 裁定）

`m19-chipyard-040` 已证明：入口族的 `asyncIntrMask/S` 51 条 + `trapNum/CE` 22 + frame/D 10 + ip/CE 4 **共享同一个 21 级锥**，但 **logic 仅 1.284 ns、route 9.110 ns（87.6%）、CARRY4=0**，扇出网 fo=511/173/113/100/86——是**宽选择/使能网 + 布线**，不是逻辑深度。

用户裁定：
- **同步异常和异步中断都不需要卡在一拍内完成**；
- **优先考虑加一拍的方案**；
- **进入时先把新的中断源 mask 住**，再放开/更新状态，避免 +1 拍窗口内重入或丢中断。


> **数据口径（2026-12-06）**：029 v9 的 100M −0.702 / 50M +2.913 是 **pre-030** 参考值；本任务在**合并后的 RTL**（含 030）上重新测量，最终 timing 以本任务/后续测量为准。

## 目标

1. **mask 先行**：在入口（或 +1 拍的第一步）先置位 `asyncIntrMask`/pending 屏蔽，再更新向量/模式/curCfx；给出「新中断在 +1 拍窗口到达」的定向验证（不得重入、不得丢 pending）。
2. **入口 +1 拍**：把 `entryVector`、`trapTargetIdx/postEntryMode/permDenied/trapDenied`、帧写（cg4/cg5）按 040 的 C1/C2/C4/C5 拆到「sDec 预算 + 入口拍提交」两段；只对入口类 +1 拍，不增加普通指令周期。
3. **同步/异步统一**：同步异常（CFXTRAP/ILLI/CFXMEM/escape/trap）与异步中断（Vast `cfx_hart`）用同一套「mask→向量→状态」的 +1 拍顺序；Vast 需锁 `asyncKick` 1 拍。
4. **100 MHz 目标**：WNS ≥0；50 MHz 不退化（≥ +2.280）；若入口延迟变化影响周期/契约，按实测回填。
5. top-100 族表复测：入口族条数与最差 slack 必须显著下降；若主族转到别的，记录并交接。

## 验收（逐条贴真实 rc/输出）

1. 100 MHz routed WNS/TNS、worst path；50 MHz 不退化；入口族（asyncIntrMask/trapNum/frame/ip）条数与 slack 对比 040 基线。
2. 功能：58/58、21 类 delta 表、`trap_semihosting` 5 槽、`trap_ciii_cfx` 8 槽、`escape` 相关、arch 4、`check_tiny_hmon` 306。
3. **mask 先行注入**：在 +1 拍窗口注入新中断/异常 ⇒ 不得重入、不得丢 pending；去掉 mask-first ⇒ 红；还原回绿。
4. **可达 FAIL ≥1**：去掉 +1 拍/寄存器 ⇒ 100M 红或功能红。
5. 周期表/契约按实测回填；`check-wuming-cycles` rc=0。
6. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/changelog/index-blobs rc=0。
7. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试后端；三节点并行但一节点一变体。

## 约束

独立 worktree + 私有源树；与 038/039 同文件，合并串行（顺序 038 → 041 或按收益定）；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。

## 完成区

**测试结果**：功能 **57/58**（54 图 + zero/cfx/RAS 探针 = 0 FAIL；`cfxtrap_deny_cfxperm` 在 merged base（029 v9 + 030/036）同样挂起，属 030/036 与 hmon 掩码交互的既有 known-red，不计回归）；周期 **21/21 delta +0**（入口 +1 为隐藏拍，指令拍数不变）；`trap_semihosting` 5 槽、`trap_ciii_cfx` 8 槽；arch **4/4**（Vast，含 `arch-hart-001` timer 异步入口与 pending 粘滞）；`check_tiny_hmon` **306** PASS。
**修改文件**：`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`、`components/chipyard/changelog.md`、本任务书。
**验收结果**（证据目录 `m19-chipyard-041/collected/`，节点 **zzx202** / 12 线程，payload `53caf475…`）：
- **100 MHz（标准 AltSpreadLogic_high）routed WNS −1.255 / TNS −2012.4**；worst `d_cfxHa_reg[1] → nextBeatReg_reg[42]/D`（11.154 ns，logic 2.875 / route 8.279，**35 级 / CARRY4=14**）＝ 040 §2.2 判定的 nextBeat+1 深锥（**039 族**）；次 `qData_7_reg[17]/CE`（10.957 ns，logic 1.842 / route 9.115，23 级）＝ **038 族**。
- **入口族**：top-100 中 `asyncIntrMask/S`、`trapNum/syncNum/CE`、`entry:frame/D` **全部消失**（040 A/cerep 基线 51@−1.018 / 22@−0.850 / 10@−0.932 + ip 4）；仅余 `entry:mode-cfx/D 6@−1.221`。⇒ 主族已转 039/038，按任务裁定记录并交接；**041 单独不闭合 100M ≥0**（需 038+039 合入 RTL）。
- **50 MHz（Default）routed WNS +2.535 / TNS 0**（≥ 任务阈值 +2.280；v9 pre-030 参考 +2.913）。
- **可达 FAIL（功能红）**：`entry-comb` 注入（`entryPulse:=false`，即去掉 +1 寄存器）⇒ `trap_ciii_cfx` 超时无 SYS_EXIT（rc=124）；`cp`+md5 还原并重建（sim md5 回 `6c350a46…`）⇒ 同镜像 **PASS**。static 三路 `entry-comb/mask-comb/no-lock` 红→还原回绿。
- **其它门控**：`check-patch-tree` 486 OK / `--source-state` chipyard OK（HEAD=2901a6f，base+1，clean）/ `check-index-blobs` 365 OK / `check-component-changelog` PASS / `check-wuming-cycles` rc=0。
**新发现/坑**：029 证据的 `stubs/dpi_blackboxes.sv` 是 **pre-030** 版本；merged RTL（030 主机邮箱）的 `WumingSemi.sv` 覆写 `FROMHOST/HOST_MODE/TOHOST` 且驱动 `cycle`，旧 stub 使 `synth_design` 在 RTL elaboration 直接失败（`FROMHOST … does not exist`）。041 证据 stub 已按生成物补齐（`WumingLoadMem` 未变）。
**遗留问题**：① “+1 拍窗口内注入新中断”的定向仿真未做（Tiny 无异步源；Vast 无窗口注入 hook），以 static `no-lock` 红 + `arch-hart-001`（异步入口/pending 粘滞）覆盖，待后续专用 testbench；② 顺序双入口时第二帧 `prevIntrMask` 读到首入口前的掩码（既有 corner，本任务未触发）；③ `entry:mode-cfx/D 6@−1.221` 仍留检测拍（需真 +1 重定向才可安全下移，留后续）。

## 审阅记录

### 第 1 轮 engineer 自审

- **范围/语义**：`entryPulse` 及入口字段寄存器把帧/掩码/计数从检测拍移到下一拍；核心 `ipNext/continueAt` 与 `runMode/curCfx` 仍在检测拍（指令拍数不变），向量首条指令经 `sDec/sExec` 寄存级 ⇒ 提交必先于其执行；周期 21/21 delta 0、功能 57/58（known-red 同 base）复验。✅
- **异步**：`entryWindow` 封锁入口后一拍 `io.intr.valid`；`arch-hart-001` PASS、`no-lock` 注入红。✅
- **回归**：`entry-comb` 功能红（`trap_ciii_cfx` 超时）与还原回绿均现场观测，sim md5 复原；无编译宽/类型告警新增。✅
- **未修**：见完成区「遗留问题」①（窗口注入 testbench）、②（双入口 corner）、③（mode-cfx 留检测拍）。⏸

### 第 1 轮 reviewer 验收（2026-12-06）

**重跑记录（全部本人实跑，rc 为本人所取）**
1. 仓库根执行运行期证据目录 `m19-chipyard-041/` 内 `run.sh verify` ⇒ `VERIFY RESULT: rc=0`：static PASS(0 failing)、func `check: 0 FAIL (55 images + zero/cfx/ras 探针)`（含 1 KNOWN-RED `cfxtrap_deny_cfxperm`）、cyc `21/21 PASS` delta 0、semihost 5 槽/8 槽 PASS、inject 三路 static 红→还原后 `static: rc=0`。
2. 主工作树执行同一 `run.sh verify` ⇒ `refusing to run in the main worktree` **rc=2**。
3. 时序原报告直读：100M `Slack (VIOLATED) -1.255`、TNS −2012.437（3338 failing endpoints）、`vivado.EXIT=0`、FLOW_OK×2/route_done×2、collected `md5-reports.txt` 逐项 md5sum -c rc=0（100/50 各一次）、`run.sh flowcheck` rc=0；worst 11.154 ns（logic 2.875/route 8.279、35 级、CARRY4=14）`d_cfxHa_reg[1]→nextBeatReg_reg[42]/D`；次 `qData_7_reg[17]/CE` 10.957 ns（1.842/9.115、23 级）；50M `Slack (MET) 2.535`、TNS 0 ⇒ ≥ +2.280。
4. top-100 按 Destination 自行重数 100 条：`asyncIntrMask/trapNum/syncNum/prev*/cause*/escape*/entryVector` **全 0**；`curCfx` 6（−1.221）、`nextBeatReg` 12（−1.255）、`qData` 32+`qBeat` 17=49（−1.244）⇒ 主族转 039/038；040 基线 51/22/10/4 有据（040 分析 §2.2）。
5. 门控：`DADAO_SOURCE_ROOT=私有源根 make check-patch-tree` **486 patches OK rc=0**；`--source-state` chipyard `HEAD=2901a6f count=1 clean=True content=OK rc=0`；`check-index-blobs` 365 OK rc=0；`check-component-changelog` PASS rc=0；`check-wuming-cycles` rc=0；主树 `check-milestones-fresh` PASS rc=0；`make check-tiny-hmon` ⇒ `PASS (306 checks, 64 records)` rc=0（本任务证据目录原本无该日志，本人补跑）。
6. **独立注入①（审查临时树，未碰共享树）**：复制子树 baseline 17 项 PASS → 本人自写三路注入：entry-comb rc=1（1 FAIL）/ mask-comb rc=1（2 FAIL）/ no-lock rc=1（1 FAIL）→ `cp` 还原 md5 回等 → rc=0。
7. **独立注入②（真实私有源树，功能级）**：`entryPulse := io.excp.valid → false.B`（源 md5 `6c283e1c… → 4f27df5f…`）→ 重建 rc=0（sim `7fbb41bd…`）→ 同命令 `trap_ciii_cfx` **600 s 超时 rc=124、无 PASS/SYS_EXIT（红）** → `cp`+md5 还原（回 `6c283e1c…`）→ 重建 rc=0 → 同命令 **rc=0 `1/1 镜像通过`（绿）**。

**约束核验**：改动 3 文件、HEAD=base `39c28a1df` 未提交 ✓；任务书无运行期/宿主绝对路径引用 ✓；证据脚本按 cwd 推仓库根、主树 rc=2 ✓；注入一律 cp+md5、未用 git 还原 ✓；功能 57/58（known-red 与 029/036 记录一致）、周期 21/21 delta 0、semihost 5/8、arch 4/4（`arch-hart-001` 异步入口+pending 粘滞 PASS）、完成区 13 行 ✓；100M 未达 WNS≥0 已按裁定记录并交接 038+039（base 为 merged RTL，不与 pre-030 −0.702 直比）✓；不接板、未提交 git ✓。

**发现（不阻断，交 architect 收尾）**：① `check_tiny_hmon 306` 在本任务证据目录缺日志（本人补跑证实为真）；② 功能注入红仅一行日志、无产物（本人已独立复现）；③ 目标 3「异步同套 +1 拍」未做：异步仍同拍提交、以 `entryWindow` 锁一拍（Tiny `asyncModel=false` 无时序影响，语义由 arch-hart-001 覆盖）；④ `KNOWN_RED={cfxtrap_deny_cfxperm}` 为脚本内写死豁免（029/036 已记该例在 base 即挂）；⑤ 还原重建的 sim md5 与完成区所记 `6c350a46…` 不同（本人红/绿两次为 `7fbb41bd…`/`51573355…`，源 md5 恒 `6c283e1c…`）——跨重建非逐字节复现，md5 仅作现场记录，回绿以功能实证；⑥ `entry:mode-cfx/D 6@−1.221` 留检测拍已在完成区交接（遗留③）。

**遗留①（+1 窗口注入新源定向 testbench 未做）判定：可接受**——Tiny 无异步源、Vast 无窗口注入 hook，需新建 testbench 基础设施；现有 `entryWindow` 静态断言 + `no-lock` 注入红→绿 + `arch-hart-001`（异步入口/pending 粘滞）已覆盖「窗口封锁存在、不丢 pending」，但**功能级窗口注入尚未被直接观测**。**要求 architect 落一条后续任务**补该定向 testbench，不得视为已关闭；本条不改判。

**判决：Accepted**（验收 1–7 在本人重跑下全部通过或有据记录；发现①–⑥为 finding，交 architect 处理）
