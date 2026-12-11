# m21-chipyard-032: wuqing 周期标定 + 50/100 MHz 时序收敛

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-031`（功能对拍通过，有实测数据）
**可并行分片**：否（`WuqingCore` 单写者；周期标定 + 时序切段耦合）
**预估**：16–24 h（粗估；周期标定 + 综合/布局时序实测）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 仿真 + 综合/布局）

## 背景

`docs/core-wuqing-microarch.md` §6 频率预算（50/100 MHz，切段沿用 M19 结论）、§7 同源表 S12–S18（周期上界）、§9 第 3 项（逐指令周期标定）；`docs/core-wuming-cycle-model.md §6`（回填规则）。本件把 wuqing 建起后标定周期、比对 Minor、做时序收敛。

## 范围

1. **周期标定**：用 `m21-chipyard-025` 的 trace producer 标定 S12–S18 各族拍数，与本册 §1.3 上界比对（差异 >2× 须在 §6 与任务书登记原因）。
2. **与 Minor 比值**：比值报告（每指令/每循环拍数比值与分布，不设阈值，`ADR-0068` D7）。
3. **50/100 MHz 时序收敛**：关键路径切段（ID 译码/操作数读、WB 写口 mux、入口）；`idSecondCycle`/`wbSecondCycle` 按实测决定；沿用 M19 结论（`qHead→memData` 主族、译码/写回/入口切段）。
4. **资源/时序实测**：LUT/FF/BRAM/DSP + WNS，对照 M19 基线（LUT 68551 / FF 37858 / BRAM36 64 / DSP 38）**仅参考、不设阈值**；wuqing 另记**首版自身基线**（作为后续迭代的对照，不是对 M19 的达标判据）。

## 接口规范

- 输入：`docs/core-wuqing-microarch.md` §6/§7、`docs/core-wuming-cycle-model.md §6`、`m21-chipyard-025` trace producer、M19 时序结论（`m21-chipyard-023` 实测）。
- 输出：周期标定表 + 比值报告 + 时序收敛报告（WNS/资源）+ 切段点。
- 约束：周期数值来自实测，禁推断/设计值；比值不设阈值；不改 `spec/`、`contracts/`、`.tao/contracts/`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. S12–S18 各族周期标定（trace 实测），与 §1.3 上界比对；差异 >2× 登记原因。
2. 比值报告：wuqing 与 Minor 的 `numCycles` 比值（记录值，不设阈值），逐族列出。
3. 50 MHz 达标（WNS > 0）；100 MHz 冲（关键路径切段点 + 余量）。
4. 资源实测（LUT/FF/BRAM/DSP）——**仅参考、不设阈值**，wuqing 另记首版自身基线。
5. 断言固化在运行期证据目录 `run.sh`（现场计数、主工作树拒绝 rc=2、注入段）。
6. **注入**：把某族延迟改错（如 `mulLatency` 9→8）⇒ 周期标定断言 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/chipyard/{patches/**,series,changelog.md}`（新增/修改补丁必须登记 series、追加 changelog）+ `docs/core-wuqing-microarch.md`（回填标定值）+ 运行期证据（+ 本任务书）；私有 chipyard 树构建/综合，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

> **回归口径**：本链（027–032）**不进 L1/L2**；031 的「签名槽 + 逐指令 trace」证据即 wuqing 的回归基线，本件复跑该基线（032 不新建独立回归入口）。

## 待裁定

- **T1**：100 MHz 是否本件硬目标（保 50 冲 100），还是「50 达标、100 记录余量」——按 `ADR-0069` D4「保 50、冲 100」，50 硬达标、100 记录余量并给切段点。
- **T2**：周期标定若与 wuming 实测值（`docs/core-wuming-cycle-model.md`）不一致，是否回改 `docs/core-wuqing-microarch.md` §1.3 参数（同源表 S13–S17 会连带）——按 `core-wuming-cycle-model.md §6` 回填规则登记原因。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **pass=37 fail=0**、`run.sh --inject-rtl` **pass=47 fail=0**；主工作树调用 **rc=2** 且不落产物。275/275 签名槽（golden=`WumingTinyTraceConfig`，非同源自比）、40/40 逐字段 trace；S12–S18 由 275 镜像 537303 条指令现场标定（**S14 的 `div.ub/uw/ut` 三条 CHECK 现场执行且 rc=0**）；比值 223 族（中位 0.558，族区间 0.395–1.347；Minor 侧 275 镜像近似常数 16.000–16.071，与 wuqing 相关 −0.116）；50 MHz WNS **+0.645**（0 failing）、100 MHz **−5.303**（32495/133764 failing）；三路注入（§1.3 `mulLatency 9→8`、§1.3 `divLatency 67→66`、RTL `mulLatency 9→8`）全部触发 FAIL、`cp`+md5 还原后回绿。
**修改文件**：`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`、`components/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingCore.scala.patch`（`series` 无需改：两文件已在列）、`components/chipyard/changelog.md`、`docs/core-wuqing-microarch.md`（§6.3 新增、§9 3/4 收口）、本任务书；运行期证据 `run.sh`/`calib.py`/`s12_18.py`/`ratio.py`/`parse_timing.py`/`fpga/`（含加 `top200_paths.rpt` 的 vivado tcl 副本）。
**验收结果**：
- **S12–S18**（trace 实测 vs 规格参数，仅 S12 为上界口径）：S12 `ld` 8=8；S13 `mul` 11=9+2；S14 `div/rem64` 69=67+2、`div.ub/uw/ut` 13/21/37=11/19/35+2（期望由 `divLatency` 按 RTL 宽度规则派生，非字面量）；S15 `ftdiv/ftroot` 33=32+1、`fodiv/foroot` 62=61+1；S16 `fma` 14=13+1；S17 `cfx2rd` gap 3=3（first_write 2）；S18 `stm.o` 6N+2（8/14/20/32/50）、`ldm.o` 实测 8/15/22/36/58（每元素 +7、截距 1）。**>2× 登记**：`ldm.sb/sw/ub/uw`、`stm.b/w`（2.83–4.27×，窄元素按元素迭代、不打包 8 B beat，§2.6 结构选择）。
- **比值**：223 族 `numCycles`/CPI 比值（记录值、无阈值）；**异窗口参考值**（wuqing 应用窗口 / Minor 全程），Minor 侧 275 镜像近似常数 ⇒ 族间差异来自 wuqing 侧；仅 `cfxreg` 1.02、`trap` 1.35 >1。
- **50 MHz（硬达标）**：WNS +0.645 / TNS 0 / 0 failing；LUT 95183 / FF 47346 / BRAM36 64 / DSP 38；wall 2596 s；worst `ras/topPtr → ntag/CE` 18.532 ns（route 91%）；Setup 组 200/200 为该族，Recovery 组 194/200 源为 `sync_0_reg_rep__1`。**100 MHz**：WNS −5.303 / TNS −82103.805 / 32495 failing；worst `ras/entries_1 → ntag_3_41/CE` 14.756 ns（30 级，route 87%）；同源族 `ntag_*` 81、`sigZ` 29、`remZ` 29、`xZ` 28、`rmagZ` 22、`rexpZ` 6、`step` 4、`signZ` 1。切段点 = ①`ra` 组读在 ID→EX 寄存 ②MEM 例外杀停改 WB 提交点 ③`idSecondCycle` 暂不置（`require` 占位未实现、主族非译码锥）。
- **回归/门控**：031 基线 275/275 + 40/40 不回退；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-tasks`/`check-private-dirs` rc=0；私有源树 `check-patch-tree` **rc=0（13 patch set(s), 523 patches OK）**、`--source-state chipyard` **content=OK**（HEAD=b419a54，clean）。
**新发现/坑**：① 周期「参数 ≠ 可观测拍」：写回队列出队偏置整数 +2 / FP +1，跨版本按同一（min）口径读；② 窄元素多元素传送无打包收益（`ldm.ub` N=63 实测 448 vs 模型 105）；③ 50/100 MHz 主族都是 **RAS 条目/指针 ↔ scoreboard 忙位**的例外-杀停互锁锥（非 ID 译码/WB mux），route 占 87–91%；④ wuqing 比 wuming 多 39% LUT / 25% FF（流水寄存器 + scoreboard tag + wbq）；⑤ `fpAdd/addFo` 组合环由综合打断（`set_disable_timing`），沿用 wuming FP 既有告警；⑥ **断言过滤必须按 id 结构取**——子串 `_ub_` 在 `div.ub_orrr_rd` 上恒 False，三条 S14 CHECK 曾从未执行（reviewer 抓出）；已改 `i.split(".",1)[1].startswith(width+"_")` 并给可达 FAIL。
**遗留问题**：① 共享源树 `check-patch-tree` **18 problem** = 本件 2 文件 × 断言⑥⑨ 的 4 行 + buildroot 基线 14 行（他任务改共享树后出现），私有源树 0 problem（合入后消）；② 窄元素打包、RAS↔忙位切段、100 MHz 收敛需另立任务。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：2 份补丁的 diff、`run.sh`/`calib.py`/`s12_18.py`/`ratio.py`/`parse_timing.py`、两档综合原始报告、完成区数字。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 只有退休拍无法区分「吞吐」与「单元延迟」，S13–S16 会退化成吞吐 1–2 | ✅已修 | `WuqingCore` traceField 段加 `trace-ex`（EX 入口拍）与 `trace-wr` 的 `cycle=`；生产/FPGA 配置不含 | 275 镜像解析 537303 条；S13–S16 实测方差 0（`first_write` min 11/69/33/62/14） |
| F2 标定可能同源自比（拿 RTL 参数当实测） | ✅已修 | `s12_18.py` 三源比对：规格（现场解析 §1.3）/ elaboration 打印 / trace 实测 | RTL 注入 `mulLatency 9→8`：实测 11→10 且两断言红；`cp`+md5 还原重建回绿 |
| F3 无 wuqing FPGA 配置，无法综合 | ✅已修 | `DadaoConfigs` 加 `WuqingTinyFPGAConfig`（与 `WumingTinyFPGAConfig` 同形） | 318 文件 gen-collateral；两档 `EXIT=0`/`FLOW_OK`，同一 payload id |
| F4 窄元素块传送超模型 2.83–4.27× | ❌不修（§2.6「每拍 1 元素/1 beat」的结构选择） | 在 §6.3 与任务书登记原因 | `ldm.ub` N=63 448 vs 105；`OVER2X` 六 id 与文档一致 |
| F5 50 MHz 余量仅 +0.645（§6.2 曾写「由结构保证」） | ✅已修（改文档口径） | §6.3 记实测；§9.4 记第二拍决定 | `timing-50.json` WNS +0.645 / 0 failing |
| F6 `parse_timing.py` 初版按 `CLB LUTs` 取值 → LUT/FF 判 missing | ✅已修 | 兼容 `Slice LUTs`/`Slice Registers`、`out/`、`out/logs/out`、family 取层次名末级、worst 初值 +inf | 50M 解析 LUT 95183/FF 47346；100M 14 族可读 |
| F7 「top-200 中 200/400」表述易误读 | ✅已修 | 改为「Setup 组 200 条全部 / Recovery 组 194 条」 | 报告 400 条 = 200 Setup + 200 Recovery，实测计数 |
| F8 `check-private-dirs` 红 | ❌不改（他任务遗留目录，非本件产物） | 完成区遗留②登记 | 门控输出列明 031/m23-llvm-004 且状态「已验证」 |

**判决**：F1–F3、F5–F7 已修并复验；F4/F8 有据不改并登记。`run.sh --inject-rtl` **pass=39 fail=0**（默认段 29 + 两路注入与还原 10），状态 `待验收`。


#### 第 1 轮 reviewer 验收

**重跑（本人执行，仓库根；证据 = 运行期证据目录内的 `run.sh`）**
1. 主工作树调用 → `refusing to run in the main worktree` **rc=2**。
2. 默认段单实例干净重跑（266 s）→ `=== summary: pass=29 fail=0 ===` **RC=0**；现场 `calib: 275 images, 537303 decoded, 263 ids`、`ratio: 275 images, 223 families, 0 without data`、`compare_signatures: 275 images, 0 failing`、逐字段 trace 40 例 0 失败；ratio 现场 0.557935、族区间 0.395–1.347、>1 仅 `cfxreg` 1.024 / `trap` 1.347，代表族 ld.o 0.545、st.o 0.449、ldm.o 0.510、stm.o 0.544、mul.uo 0.490、div.uo 0.915、ftdiv 0.519、ftfma 0.398、cfx2rd 0.604 与 §6.3 逐项相符。
3. 7 个关键产物（calib / s12-18 / ratio / timing-50 / timing-100 / compare-275 / trace report）md5 与审前快照**逐字节相同** ⇒ 结果可复现。
4. **独立注入（我改被测产物）**：50 MHz routed `timing_summary.rpt` 的 WNS `0.645 → −0.645` ⇒ 重跑同一 `run.sh` **rc=1**、`FAIL: timing: 50 MHz WNS > 0 (expected=true actual=false)`、`pass=28 fail=1`；`cp`+md5 还原（`45a367f9…` 前后相等）⇒ **rc=0、pass=29 fail=0**、`timing-50.json` md5 复归 `d7d1d699…`。
5. 工程师注入段复核：规格注入 `rc=1` 且 `CHECK S13 … rc=1` → md5 `b3b6b953…` 还原回绿；RTL 注入 `measured mul first_write min = 10`、`calibration rc (must be non-zero)=1`、还原 md5 `cd0e9f3f…` 与私有树现值相等（`mulLatency: Int = 9`）、`summary: pass=39 fail=0`。
6. 时序对账（原始 Vivado 报告，P&R 未重跑）：50 → `WNS 0.645 / TNS 0.000 / failing 0 / 133766`、`mmcm_clkout0 20.000 ns`、`Design State: Routed`、`All user specified timing constraints are met`；100 → `−5.303 / −82103.805 / 32495 / 133764`、`10.000 ns`、`Timing constraints are not met`；worst `ras/topPtr_reg[1]_rep/C → ntag_3_24_reg[15]/CE 18.532 ns（route 90.935%，28 级）`、`ras/entries_1_reg[3]/C → ntag_3_41_reg[11]/CE 14.756 ns（86.961%，30 级）`；400 条 = 200 Setup（topPtr 族恰 200 条）+ 200 Recovery；资源现场 95183/47346/68/64/38 与 96654/47344/68/64/38；`seconds_50mhz=2596`、`seconds_100mhz=4968`、两档 payload 同 `7f94e4626c6d`、`freq=50 period=20.0ns`、`freq=100 period=10.0ns`、`vivado EXIT=0` + `FLOW_OK`。
7. `parse_timing.py` 独立重跑 → JSON md5 与在库 `timing-*.json` 全等；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-tasks`/`check-private-dirs` **rc=0**；`check-patch-tree` 私有源树 **rc=0**（`13 patch set(s), 523 patches OK`）。

**阻断（1 条，最小修法）**
1. **证据脚本断言不可达**：`s12_18.py` 的 S14 窄宽过滤 `"_ub_" in i` 对 `div.ub_orrr_rd` 恒为 False（id 形如 `div.ub_…`）⇒ `CHECK S14 div.ub/uw/ut` **三条从未执行**（日志只有 17 条 CHECK、`CHECK S14` 仅 1 条宽位）。13/21/37 我已独立复算为真，但这三条**没有可达 FAIL**（违反 `AGENTS §4`「验证脚本必须能失败」/ISS-407）。修：过滤改 `i.split(".",1)[1].startswith(width+"_")`，重跑默认段 + `--inject-rtl`，须出现 3 条 `CHECK S14 div.ub/uw/ut … rc=0`，并给一次可红证明（注入该族延迟或改期望 ⇒ rc=1）。

**非阻断 finding（同轮顺改，勿再开轮）**
- §6.3「19 个 id 上方差为 0」不可复现：实际执行断言的 18 个 id 中仅 10 个 `min==max`（ftdiv 中位 33.5、fodiv 62.5、ftfma/fofma max 15、mul.uo max 13…）；可复现口径是「各族 `first_write` 的 min 在 id 间一致」（18 个 id，11/69/33/62/14 ✓）。
- §6.3「`ldm.o = 7N + 2`」与脚本现场点 `1→8、2→15、3→22、5→36、8→58` 不符（N≤5 实为 7N+1）。
- §6.3「`entries_1 → sigZ/remZ/rmagZ/rexpZ` … 19/18/19 条」：现场按 pin 为 22+7 / 18+11 / 19+3 / 6，按 dst 基名 29/29/22/6，对不上 19/18/19。
- §6.3「Recovery 组 194 条是 `rst_sync → CLR`」：194 条源实为复位同步链里的 `sync_0_reg_rep__1/C`，`rst_sync` 只有 6 条（同属复位同步链，实例名写错）。
- 完成区「`check-patch-tree` 2 problem」：共享树现场 **18 problem**（本件 2 文件 × 断言⑥⑨ = 4 行 + buildroot 14 行基线，后者系他任务 06:53 改共享树后出现）；私有源树 rc=0。遗留② `check-private-dirs` 现 rc=0（0 陈旧），已不复现。

**比值口径（重点核验 1 ⇒ 不阻断）**：两侧窗口确实不同（wuqing 应用窗口 / Minor 全程），但 §6.3 已逐字写明两侧窗口；`ADR-0068 D7` 只要求「比值与分布、不设阈值」，031 的 `trace_report.py` 亦为同一口径 ⇒ 不构成口径违约。实测 Minor 侧窗口不敏感（按 app 指令数回归：boot 16.000 / app 16.104，差 0.6%），数值上等价于同窗口比值；且 Minor 全程 CPI 在 275 镜像上近似常数 16.000–16.071（与 wuqing 窗口 CPI 相关 −0.116）⇒ 逐族比值的族间差异几乎全部来自 wuqing 侧。建议 §6.3 补一句「异窗口参考值 + Minor 侧近似常数」。

**约束核验**：只改 5 文件（审前/审后 `git status -uall` 与交付 5 文件 md5 逐行相同）；`spec/`、`contracts/`、`.tao/contracts/` 0 改；两补丁均在 `series`、changelog 已追加；完成区 13 行、自审 19 行；任务书无运行期路径；`.work`/`.dadao` 为软链；`cp`+md5 还原（我的注入同此，报告 md5 `45a367f9…` 复原、无 `.preinject` 残留）；未提交、未 push。

**判决：Needs Revision**（仅因阻断 1；其余为同轮顺改的文档/完成区数字）。

#### 第 2 轮 engineer 自审（返工）

**触发**：第 1 轮 reviewer Needs Revision（1 阻断 + 7 处记录订正）。审查范围：`s12_18.py`/`run.sh` 的改动、`calib-275.json`、两档原始报告、§6.3 每条数字的来源。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| B1 S14 窄宽过滤 `"_ub_" in i` 恒 False ⇒ 三条 CHECK 从未执行 | ✅已修 | 过滤改 `i.split(".",1)[1].startswith(width+"_")`；期望改由 `divLatency − 64 + W`（RTL 宽度规则）派生，不再是字面量 8+3 | 默认段日志出现 `CHECK S14 div.{ub,uw,ut} … rc=0`（13/21/37）；注入 `divLatency 67→66` ⇒ `S14 div/rem64`+`div.ub/uw/ut` 四条 `rc=1`，`cp`+md5（`816afbe9…`）还原后绿 |
| N1 「19 个 id 方差 0」不可复现 | ✅已修 | 改为「各族 `first_write` 最小值在 id 间一致」+ 21 个 id 的现场值（mul 8=11、div/rem64 4=69、ub/uw/ut=13/21/37、ft 2=33、fo 2=62、fma 2=14）；注明 per-id `max` 可高 1–2 | `calib-275.json` 逐 id min/max 现场打印（mul.uo max 13、ftdiv 中位 33.5、fofma 15） |
| N2 「ldm.o = 7N+2」与现场不符 | ✅已修 | 改列实测点 8/15/22/36/58（每元素 +7、截距 1），`7N+2` 只作上界口径 | `s12_18.py` 的 S18 点列 [1,8][2,15][3,22][5,36][8,58] |
| N3 「19/18/19 条」不符 | ✅已修 | 改按 pin 的现场计数（`timing-100.json` 求和）：`ntag_*` 81、`sigZ` 29(R22+CE7)、`remZ` 29(CE18+R11)、`xZ` 28(CE25+D3)、`rmagZ` 22(D19+CE3)、`rexpZ` 6、`step` 4、`signZ` 1 | 同一 JSON 的 families 现场求和 |
| N4 「Recovery 194 条 `rst_sync`」源写错 | ✅已修 | 改为 `sync_0_reg_rep__1/C` 194 条、`rst_sync` 6 条（CLR 5 + PRE 1），同属复位同步链 | `top200_paths.rpt` 按 `Path Type: Recovery` 的 Source 现场统计 |
| N5 完成区「patch-tree 2 problem」 | ✅已修 | 改 18 problem = 本件 4 行（2 文件 × ⑥⑨）+ buildroot 14 行基线；补私有树 0 problem / 523 patches / `--source-state content=OK` | 共享树 rc=1「18 problem(s)」；`DADAO_SOURCE_ROOT=<私有树>` rc=0「13 patch set(s), 523 patches OK」 |
| N6 遗留② `check-private-dirs` 已不复现 | ✅已删 | 遗留② 删除，原③ 前移为② | `make check-private-dirs` **rc=0**（0 陈旧） |
| N7 比值口径缺一句 | ✅已修 | §6.3 补「异窗口参考值 + Minor 全程 CPI 在 275 镜像上近似常数 16.000–16.071（相关 −0.116）」 | `phase-minor` 275 个 `stats.txt` 现场统计（min 16.000 / max 16.0709 / corr −0.1163） |

**判决**：阻断已修并给可达 FAIL；7 处记录逐条按现场改准。`run.sh` 默认段 **pass=37 fail=0**、`--inject-rtl` **pass=47 fail=0**；私有树 `check-patch-tree` 0 problem、`--source-state` content=OK；状态 `待验收`。

#### 第 2 轮 reviewer 验收

**重跑（本人执行，仓库根；证据 = 运行期证据目录内的 `run.sh`）**
1. 默认段两轮干净重跑（249 s / 250 s）→ **`=== summary: pass=37 fail=0 ===` RC=0**（两次一致）；现场 4 条 `CHECK S14`（`div/rem64` 69、`div.ub` 13、`div.uw` 21、`div.ut` 37 全 rc=0），S12–S18 日志共 **20 条 CHECK**（返工前 17 → +3）；7 个关键产物 md5 与审前快照**逐字节相同**。
2. 031 基线现场：`regression: images compared 275` / `image failures 0`、`trace: case list 40` / `cases failed 0`、`ratio: images with data 275`。
3. **独立注入（我做的两路，均 `cp`+md5 复原）**：① §1.3 `divLatency 67→66` ⇒ `s12_18.py` **rc=1**，`CHECK rtl.divLatency` + **4 条 S14（含三条窄宽）全 rc=1**（期望 12/20/36 vs 实测 13/21/37）→ 还原 md5 `816afbe9…` → **rc=0**；② 改**测得值**（`calib-275.json` 的 `div.ub` `first_write.min 13→12`）⇒ 仅 `CHECK S14 div.ub (8-bit) expected=13 actual=12 rc=1`、**rc=1** → 还原 md5 `8b9db117…` → **rc=0**。⇒ 阻断 1 的「无可达 FAIL」在**期望侧与实测侧**都已闭环。
4. 主工作树调用 → `refusing to run in the main worktree` **rc=2**。
5. 门控：`check-component-changelog`/`check-index-blobs`/`check-tasks`/`check-private-dirs` **rc=0**；私有源树 `check-patch-tree` **rc=0**（`13 patch set(s), 523 patches OK`）；`check-source-state` chipyard **`OK HEAD=b419a540fe4c clean=True content=OK`**。
6. 共享源树 `check-patch-tree` 现 **20 problem**（本件 2 文件 × 断言⑥⑨ = 4 行 + buildroot 16 行基线）：完成区写 18（4+14）是我第 1 轮时点的值，基线部分被他任务继续推移；**本件 4 行的构成不变**，非本件缺陷。
7. 未重跑 `--inject-rtl`（需两次重建）：采信其日志 `summary: pass=47 fail=0` / `EXIT=0`（07:47），由上面第 3 条我的两路独立注入替代证明。

**7 处订正抽查（逐条对现场）**
- 21 个 id：`mul` 8=11、`div/rem64` 4=69、`ub/uw/ut` 13/21/37、`ft` 2=33、`fo` 2=62、`fma` 2=14（现场求和=21）；per-id `max` 可高 1–2（`mul.uo` 13、`ftdiv` 中位 33.5、`fofma` 15）✓
- `ldm.o` 现场点 **8/15/22/36/58**（每元素 +7、截距 1，`7N+2` 降为上界口径）✓；`stm.o` 现场 8/14/20/32/**50.5**（文档写 50，半拍取整，非阻断）
- 100 MHz `entries_1` 族按 dst 求和=**200**：`ntag_*` 81、`sigZ` 29（R22+CE7）、`remZ` 29（CE18+R11）、`xZ` 28（CE25+D3）、`rmagZ` 22（D19+CE3）、`rexpZ` 6、`step` 4、`signZ` 1 ✓
- 50 MHz Recovery 源现场：`sync_0_reg_rep__1` **194** + `rst_sync` **6**（CLR 5 + PRE 1）✓
- `check-private-dirs` rc=0（遗留②已删）✓；§6.3 已补比值口径句（**异窗口参考值** + Minor 16.000–16.071 + 相关 −0.116）✓ ⇒ 第 1 轮**两条 finding 全部闭环**（比值口径、`s12_18` 过滤）

**约束核验**：仍只改 5 文件（`git status -uall` 与审前一致）；`spec/`、`contracts/`、`.tao/contracts/` 0 改；完成区 13 行、第 1 轮自审 19 行、第 2 轮自审 16 行（均 ≤30/≤40）；任务书 0 处运行期路径；`.work`/`.dadao` 软链；交付 4 文件 md5 与返工后一致（我的注入全部复原、无 `.preinject` 残留）；未提交、未 push。

**判决：Accepted**
