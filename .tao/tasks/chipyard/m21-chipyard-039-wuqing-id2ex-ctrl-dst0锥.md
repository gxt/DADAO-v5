# m21-chipyard-039: wuqing `id2ex_ctrl_dst0 → mdu/busy_*` 锥（038 后 new worst）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-038`（数据来源）
**可并行分片**：否（`WuqingCore`/`WuqingMdu` 单写者）
**预估**：8–12 h（含一次 100 MHz P&R ≈ 90–110 min）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（038 后实测）

038 把 13.096 ns 的 `id2ex_imm → mdu/fpSlow/remFt/rmagZ` 锥消掉后，100 MHz 新 worst 换到**另一族**：

```
id2ex_ctrl_dst0 → mdu/busy_2_7/D（及同类 busy_* / res_redirectTarget）
```

- data path **12.374 ns**；WNS **−2.705**（038 后）；
- top-100 起始 `id2ex_ctrl_dst0`=98、`srcAIdx`=2；终点 `res_redirectTarget`=26 + `busy_*`；
- 与 038 的 fpSlow CE 锥**无关**，是本件独立的新锥。

## 目标

只处理这一条锥，先分解、再选最小改动：

1. 用 038 的 probe 脚本取该锥完整级数清单（逻辑/route 占比、模块归属），区分：
   - `id2ex_ctrl_dst0`（目的索引）→ scoreboard busy 位写/清（`busy_*` D/CE）；
   - `id2ex_ctrl_dst0` → `res_redirectTarget`（重定向目标）；
2. 候选（按最小改动排序，A/B 优先）：
   - A：目的索引/一位热码在 EX 入口寄存（或随 `id2ex` 一起寄存，避免长组合）；
   - B：busy 位按 bank 拆分写使能（减少单网扇出/布线）；
   - C：`res_redirectTarget` 路径单独寄存（若它才是主段）。
3. 改完先跑功能（275/40 + 重定向/异常专项），再做 100 MHz P&R。

## 验收

- 锥分解表（逐级）+ 选型理由。
- 功能：275/275 + trace 40/40；重定向/异常专项（`br/jump/call/ret`、`trap`/`escape`、`cfx2*`）不回归。
- **周期**：同镜像 A/B（改前/改后/还原三份独立重建）逐镜像拍数相等；若候选改了延迟，显式重标 S12–S18。
- 100 MHz 重 P&R（同 flow），g1–g8 probe + **新键** `id2ex_ctrl_dst0 → {busy_*, res_redirectTarget}`；族换源统计。
- 注入：回退改动（或 busy 位不寄存）⇒ 该锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 chipyard patches + `docs/core-wuqing-microarch.md` + 任务书；不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。
- P&R/仿真后台 + 日志 + `*_EXIT`；一次收不了口写「进度/待续」。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-038-wuqing-mdu-fpSlow锥.md` 的完成区、probe 脚本与 `decompose-base.json`；
- `m21-chipyard-020/021`（wuming 的 CE/扇出处置思路）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **pass=36 fail=0**（`run.sh --inject` **pass=13 fail=0**）；275/275 签名槽（golden=wuming RTL）+ 50/50 FP 子集（`ftdiv/fodiv/ftrem/forem/ftroot/foroot`、`ftfma/fofma`、转换 18、缩放 2）+ 44 例 `cs.*`/`sc.*`/control-flow 逐例 PASS + 40/40 逐字段 trace；同镜像 A/B（改前/改后/`cp`+md5 还原三份独立重建）**275/275 逐镜像拍数相等**（合计 2804278），S12–S18 **20/20** 不变。
**修改文件**：`components/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/{WuqingExecute,WuqingId,WuqingCore,WuqingBuses,WuqingBench}.scala.patch`、`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`、`components/chipyard/changelog.md`、`docs/core-wuqing-microarch.md`（§2.4/§2.5/§6.3）、本任务书；运行期证据脚本/日志在运行期证据目录。
**验收结果**：
- 锥分解（base 12.374 ns / 28 级；top-100 起始 `dst0`=98）：**L1** `dst0 → res_exc` **9 级 / 3.312 ns**（`d0+&blkCount`、`srcAIdx+&blkCount` 的 CARRY4 块范围/重叠比较）；**L2** `entryCause → cfxPermDenied` **12 级 / 5.440 ns**（原因/优先级 → `excpValid`）；**L3** `entryPulse → fpKilled` **5 级 / 1.728 ns**；**L4** `mdu/busy D` **2 级 / 1.354 ns**（9+12+5+2=28，与报告 `Logic Levels: 28` 相符）。`res_redirectTarget` 端点 = 同一前缀 + **15 级 / 6.55 ns** 例外目标选择。⇒ 不是「目的索引 → busy 位写使能」锥（L4 的 1.354 ns 里 MDU 单元内 Prop+net 仅 0.32 ns、2.6%，其余为段外布线），是 EX 合法性 → MEM 例外 → {WB 结果, MDU kill} 同拍锥。
- 选型否证：A「目的索引/一位热码在 EX 入口寄存」= 现状（`id2ex_ctrl_dst0` 本身即入口寄存器，锥从其 Q 起）；B「busy 按 bank 拆写使能」只覆盖 L4 的 1.3 ns；C「`res_redirectTarget` 单独寄存」会改 WB 结果延迟（拍数变）。取「合法性树 + FP 形式译码上移 ID 寄存」，零延迟变更。
- 100 MHz（同 flow，server208）：WNS **−1.734** / TNS −5222.694（base −2.705 / −14010.586），LUT 100083 / FF 47710，failing 16888→9137；worst 换源 `id2ex_ip → mdu/busy_3_5/D` 11.595 ns（33 级）。probe：`n1 dst0→busy` 12.374→**8.232**、`n2 dst0→res_redirectTarget` 12.634→**无路径**、`n3 dst0→nbusy` 12.374→9.776、`n4 srcAIdx→pushEntry` 12.656→**无路径**；`i1 d1Ctrl→id2ex` 11.151→**10.503**、`i2 ibuf→d1Ctrl` 10.319→**8.846**；`g1` 10.711→11.002、`g2` 9.546→9.750、`g5` 10.814→11.382、`g6`–`g8`（038 fpSlow 族）无路径。
- 族换源：top-100 起始 `id2ex_ctrl_dst0` **98→0**、`id2ex_ctrl_srcAIdx` 2→0；改为 `id2ex_ip`=97 / `ctrl_alu`=3（终点以 `id2ex_srcA/srcC` 的 CE 为主）；`res_redirectTarget` 26→4。
- 注入（合法性与 FP 译码放回 EX，server207）：WNS −2.705、`n1` 12.374 / `n2` 12.634 重现、top-100 `dst0`=98；`cp`+md5 还原后 6 个源文件与备份逐一致、生成载荷 md5 不变。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` chipyard base+1 clean content=OK、changelog/index-blobs/knowledge rc=0；`spec/`/`contracts/`/`.tao/contracts/` 0 改；未提交/未 push。
**新发现/坑**：① 该锥的腿是「目的索引 → EX 合法性 → 例外原因 → MEM 例外 → 目的地」，与忙位写使能无关：`busy_*` 端点只占 1.354 ns（MDU 单元内 0.32 ns），`res_redirectTarget` 端点另有 6.55 ns 目标选择。② **`m22-chipyard-003` 的配置改写在合并时丢掉 036 的 `idSecondCycle = true`**（master 实为单拍 ID，与 §6.3「已启用」矛盾；同镜像 275 拍数 2772506 vs 2804278 可判）——本件按 036 原文恢复；该文件是多任务共写的热点，后续给 `DadaoConfigs` 打补丁须串行并核对 036/039 两行。③ 只移合法性树会**劣化**到 WNS −3.008（worst 变成 `inst → fpInfo → useMdu → mem state → auxIdx → pushEntry` 13.204 ns），FP 形式译码必须同批上移；中间态证据留在运行期证据目录。④ 余下同族腿是 `ip → callFold → rasExc`（RAS 合法性）与 MEM 例外 → kill 的尾部（≈9.4 ns 且 route 占 79%），仅靠「计算上移」到不了 10 ns，需按 032 切段点②重做 kill（wbq 按 tag 丢弃）。⑤ `run.sh` 的 probe 需按 `*_*.rpt` 扫全部组（`parse_probe.py` 原只认 `g*`），已改。⑥ 载荷 id 只由生成物 manifest 决定，**源码注释挪行也会换 id**：改注释须保持行数不变（本件注释重写后载荷 md5 不变，已现场核对）。
**遗留问题**：100 MHz WNS 仍 <0（−1.734，任务不要求 ≥0）；新 worst 是同族 `id2ex_ip → mdu/busy_3_5/D` 11.595 ns（建议另立任务，按 032 切段点② 动 kill 尾部）；ID 两半 10.503 / 8.846 ns（i1 仍 >10，建议并入该后续任务）；50 MHz 未重跑（任务只要求 100 MHz）；`m22-chipyard-003` 丢行是否连带改写 036 其它行为，建议主会话核一遍。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：自主逐行审查（全局 `subagent_depth=1`）。审查对象 = `WuqingLaw`/`WuqingId`/`WuqingCore`/`WuqingBuses`/`WuqingBench` 的改动、`DadaoConfigs` 的恢复行、生成网表（`lawIll`/`fpInfo` 的寄存器与 EX 侧消费点）、三份 A/B 证据脚本与三次 P&R 的输出。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 只移合法性树后 WNS −2.705→**−3.008**（worst 换成 `inst → fpInfo → useMdu → mem state → auxIdx → pushEntry` 13.204） | ✅已修 | 同批把 `WuqingFpDecode` 上移为 `id2ex.fpInfo`，EX 不再二次译码 `inst` | 终版 P&R WNS −1.734；中间态报告留运行期证据目录 |
| F2 `useMdu` 由「`!fpCoreIll && !c.ill && !dstRd0Ill…`」收敛为 `!lawIll` 可能放宽/收紧语义 | ✅已验证等价 | `lawIll` 覆盖原式单列的全部项；275/275 签名 + 44 target + 50 FP + 三份 calib **逐镜像拍数全等** | `compare_equal_cycles` 275/275、合计 2804278（= 036/038） |
| F3 `WuqingLaw` 与原 EX 式逐项等价（`shamtOk` 寄存器形式短路、舍入一位热码合法性位不读 FCSR、`scRd0Ill`/`lrHbIll`/`ldmOverlapIll`/`blkCopy*`） | ✅已对照 | 把 `WumingRoundMode.fromOneHot` 的合法性位单独取用（`fcsrMode` 传常量，只有方向位读 FCSR）；`shamtOk` 写成 `srcBIdx≠4 \|\| imm(5,0)<width` | 逐项与 base 源并排比对；276/275 功能全绿 |
| F4 `WuqingBench` 里 `id2ex.lawIll := WuqingLaw.ill(dec, immNow, id2ex.fpInfo)` 会读寄存器的**旧值** | ✅已修 | 改为局部 `val fpNow = WuqingFpDecode(io.inInst)`，同一值喂 `id2ex.fpInfo` 与 `ill` | `/tmp` 编译通过 + 生成网表 `io_in_bits_lawIll` 由同一 net 驱动 |
| F5 `parse_probe.py` 只扫 `g*_*.rpt`（新键 n*/i* 不进 JSON） | ✅已修 | 改扫 `*_*.rpt` 并更新注释 | `probe-new.json` 14 组齐全 |
| F6 `run.sh` 把「无路径」的 n4 当 99 ns ⇒ 断言恒红 | ✅已修 | `probe_state` 为 `no_path` 时按 0 处理 | 默认段 35/35 |
| F7 注入段断言生成网表 `lawIll` 计数 `==1`（实际 5 处） | ✅已修 | 改为 `>= 1` | `--inject` 13/13 |
| F8 注释重写会挪行 ⇒ Chisel 行号注记变 ⇒ 载荷 id 变（P&R 与源对不上） | ✅已控 | 注释按**等行数**重写；重建后 `stage-dir` 载荷 id 仍为 `4e18bbe5e954` | 载荷 id 现场比对相同 |
| F9 `docs/` 与任务书误改在主工作树（不是任务树） | ✅已修 | 主工作树 docs 还原（`git diff` 空），改动落到任务树 | 主树 `git status` 仅剩他任务文件；任务树 docs 13+/2− |
| F10 036 的 `idSecondCycle = true` 被 003 合并丢掉（越界披露） | ✅已修（前提） | 按 036 原文恢复该行 + 说明 | 单拍 2772506 vs 两拍 2804278；base/inject 复现 038 的 −2.705 与 12.374 |
| F11 新规则禁注释写任务号 | ⏸部分（体例） | 新增代码注释已去掉本任务号；`docs §6.3` 段沿用同节 036/038 的「任务号+日期」标题体例 | 门控 `check_task_number_refs` 仍 report-only |

**判决**：F1–F10 已修/已验；F11 为体例口径（代码注释已按新规则，文档标题沿用既有体例，待主会话统一裁决）。任务状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑（仓库根执行，全部为本人终端输出）**
- 运行期证据目录内 `run.sh` → `=== summary: pass=35 fail=0 ===`，rc=0；同目录 `run.sh --inject` → `pass=13 fail=0`，rc=0；在主工作树执行同一脚本 → `run.sh: refusing to run in the main worktree`，rc=2（根守卫生效）。
- 原始报告独立解析：changed `timing_summary.rpt` WNS **−1.734** / TNS −5222.694 / failing 9137 / LUT 100083 / FF 47710；base 与 inject 均 −2.705 / −14010.586 / 16888（三份报告 md5 各异，base↔inject `diff` 仅 Date/Host 两行）；probe 原文 n1 12.374→8.232、n2 12.634→`No timing paths`、n3 12.374→9.776、n4 12.656→无路径、g6–g8 无路径；g1 10.711→11.002、g2 9.546→9.750、g5 10.814→11.382、i1 11.151→10.503、i2 10.319→8.846；族 `dst0` **98→0**、`srcAIdx` 2→0、`ip`=97/`ctrl_alu`=3、`res_redirectTarget` 26→4。
- 功能（本人用交付源码现建的 Trace 仿真独立重跑）：275/275 签名 0 fail；FP 子集 **50/50**；`cs.*`/`sc.*`/控制流 **44/44**；trace **40/40**（逐例 dut/golden 记录数相等，golden=wuming RTL，非同源自比）；S12–S18 `CHECK` 20 条、`rc=1` 0 条，与交付日志逐行相同。
- 周期：本人重跑 275 镜像 → `calib: 275 images, 537378 decoded instructions, 263 ids`；`compare_equal_cycles`（ref=改前 calib）→ `275 images, 0 differ; total ref=2804278 dut=2804278`，rc=0；ref=master 单拍 calib → `275 differ; 2772506 vs 2804278`，rc=1（回归复现）。
- 配置恢复：`git show 489535aa1:…DadaoConfigs.scala.patch` 含 `+    idSecondCycle = true,`，与工作树该行逐字一致；`79d90318d` 同文件 0 处；该文件最后一次触碰是 `6be99864a`（003，08:28）使计数 1→0 ⇒ 丢行属实。
- 独立注入（把 5 个 wuqing 源回退到改前态，`cp` 备份+md5）：生成网表 `id2ex_lawIll` 0 处、`idSecondCycle=1`；按 P&R 同一 manifest 算法算得载荷 **`271c06a18c82`**，与 base/inject 载荷同 ⇒ 注入态与 base **网表逐字节等同**；对该载荷的 routed 检查点本人复跑 probe → n1 **12.374** / n2 **12.634**；注入态 `run.sh --inject` rc=1（5 条源 md5 FAIL）、`run.sh` rc=1（3 条门控 FAIL）；还原后 6 源 md5 与备份全等、重建载荷回到 **`4e18bbe5e954`**（= 主 P&R 载荷），两脚本回绿 35/35、13/13。
- 约束：变更集 9 文件与完成区「修改文件」逐项一致；`spec/`/`contracts/`/`.tao/contracts/` 0 改；HEAD 仍 `79d90318d`（未提交、未 push）；完成区 13 行 ≤30；任务书无运行期路径；`check_task_number_refs --all` 对本变更集命中均为既有行（新增行无任务号）；验收前后 `git status` 与 9 文件 md5 逐行相等、证据目录快照 md5 全 OK（本记录写入前）；写入本记录仅任务书一文件变化，其余 8 文件 md5 与验收前快照仍逐行相等。
- 未做第三遍 100 MHz P&R（约 2.8 h）：注入态已由载荷 manifest 与 base 绑为同一网表，且同一载荷在 server207/208 两次独立布线的报告除 Date/Host 外逐字节相同（本人 `diff`）。

**阻断项（最小修法，均不需重建/重 P&R）**
1. 证据脚本 `run.sh` 的 `check_eq "timing: 100 MHz reports parsed (base + changed)" 0 0` 是**恒真断言**（expected/actual 都写死 0，未取现场值；且 `parse_timing.py` 对缺失/截断报告也返回 0，改捕 `$?` 仍恒真）⇒ 违反「每条断言有可达 FAIL、禁恒真」。改法：改为断言解析产物里 `wns` 是数值（base/changed 各一条），使报告缺失或截断时该条必红；改后重跑 `run.sh` 与 `run.sh --inject`（预期 35/35、13/13）。
2. 锥分解 **L2 写「8 级」，实测 12 级**：base `n1` 28 级的逐级切分 = L1 `dst0→res_exc` 9 级/3.312 ns、L2 `entryCause→cfxPermDenied` **12 级**/5.440 ns、L3 `entryPulse→fpKilled` 5 级/1.728 ns、L4 `mdu/busy D` 2 级/1.354 ns（9+12+5+2=**28**，与报告 `Logic Levels: 28` 相符；现文合计 24）。同段 `res_redirectTarget` 尾段实测 **15 级/6.55 ns**（文写 14 级/6.3 ns）。四处 ns 值 3.3/5.4/1.7/1.3 与实测一致，仅级数需改（完成区 + `docs` 同句）。

**非阻断 finding（architect 收尾处理）**
- 「MDU 内部只占 1.3 ns（11%）」口径偏宽：1.3 ns 是 `mem/fpKilled` 输出→`mdu/busy D` 段（含 1.037 ns 段外布线），mdu 单元内 Prop+net 仅 0.32 ns（2.6%）；建议写成「kill 段 1.3 ns（11%），其中 MDU 单元内 0.32 ns」。
- `DadaoConfigs.scala.patch` 新增 `// Restored: a config rewrite dropped this line …` 属审计史口吻（事实可留，建议压成一句踩坑事实）；`§6.3` 指针与同文件既有体例一致，不动。
- 跨会话回归**算本件可接受**：同 chipyard patch、已披露、不恢复则本件改前/改后落在两个流水结构上且与 038 基线不可比；恢复态已被本件 275/275 + 三份 calib 覆盖。合并前请 architect 对 `489535aa1`↔`6be99864a` 的 `DadaoConfigs` 做全量 diff，确认 003 只丢这一行（engineer 已列遗留）。
- 新 worst `id2ex_ip → callFold → rasExc → mdu/busy_3_5/D` 11.595 ns（33 级）与 ID i1 10.503 ns 属另一族（需按 032 切段点② 重做 kill），**建议另立任务**；按要求未动台账。

**判决：Needs Revision**（仅上述 2 项）；其余验收项在本人重跑下全部通过，功能/周期/时序/注入四条证据链均可复现。

#### 第 2 轮 engineer 返工（对应第 1 轮 reviewer 的 2 个阻断项）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1 `check_eq "timing: 100 MHz reports parsed (base + changed)" 0 0` 恒真（`parse_timing.py` 对缺失/截断报告也 rc=0 并写 `wns: null`） | ✅已修 | 改成两条现场断言：读 `timing-100-base.json`/`timing-100-new.json` 的 `wns`，断言 `isinstance(wns,(int,float))`（文件缺失或 `None` ⇒ `false` ⇒ FAIL） | 默认段 36/36（原 35 条 + 拆成 2 条）；**可达 FAIL 实测**：把 `synth-100-base/out/timing_summary.rpt` 临时移走后跑 → `FAIL: timing: base 100 MHz WNS is numeric … actual=false`、`pass=34 fail=2`、rc=1；`cp` 还原后报告 md5 不变、回绿 36/36 |
| R2 锥分解 L2 写 8 级（实测 12 级），`res_redirectTarget` 尾段写 14 级/6.3 ns（实测 15 级/6.55 ns） | ✅已修 | 完成区与 `docs §6.3` 同句改为实测切分：L1 `dst0→res_exc` 9 级/3.312 ns、L2 `entryCause→cfxPermDenied` 12 级/5.440 ns、L3 `entryPulse→fpKilled` 5 级/1.728 ns、L4 `mdu/busy D` 2 级/1.354 ns（9+12+5+2=28 = `Logic Levels: 28`）；尾段 15 级/6.55 ns | 数字取自 base `top200_paths.rpt` 逐级 `cum` 差；两处文字已一致 |
| R3（非阻断）「MDU 内部只占 1.3 ns（11%）」口径偏宽 | ✅已修 | 改为「L4 的 1.354 ns 里 MDU 单元内 Prop+net 仅 0.32 ns（2.6%），其余为段外布线」 | 同句已改于完成区与 `docs §6.3` |
| R4（非阻断）`DadaoConfigs` 注释「Restored: …」属审计史口吻 | ✅已修 | 压成一句踩坑事实（该文件被早于 036 的编辑改写会静默丢行 ⇒ 单拍 ID、275 拍数 2772506 vs 2804278），**行数不变** | 重建 FPGA 载荷 id 仍 `4e18bbe5e954`（与已 P&R 的网表逐字节同），P&R 证据不失效 |

**复跑**：`run.sh` 36/36 rc=0、`run.sh --inject` 13/13 rc=0、`check-knowledge-refs` PASS；`git status -uall` 仍 9 文件，HEAD 仍 `79d90318d`（未提交/未 push）。**判决**：2 个阻断项已修并给出可达 FAIL 证据，状态保持 `待验收`。

#### 第 2 轮 reviewer 验收

**重跑（仓库根执行，本人终端输出）**
- 运行期证据目录内 `run.sh` → `=== summary: pass=36 fail=0 ===`，rc=0（`timing: base/changed 100 MHz WNS is numeric (report parsed)` 两条均 PASS）；同目录 `run.sh --inject` → `pass=13 fail=0`，rc=0。
- **本人独立制造报告缺失**（`cp`+md5 备份后把 base `timing_summary.rpt` 移走，不走脚本内置注入）→ rc=1，`FAIL: timing: base 100 MHz WNS is numeric (report parsed) (expected=true actual=false)` + `FAIL: timing: WNS improved by the change (expected=true actual=)`，`pass=34 fail=2`；`cp` 还原后 md5 `6f6c4b3e…` 相等、重跑回绿 36/36。旧恒真行已消失：`grep 'check_eq "[^"]*" 0 0' run.sh` 无命中。
- 级数/ns 复核（对 base `n1` 原始 28 级逐级累计）：L1 9 级/3.312 ns、L2 12 级/5.440 ns、L3 5 级/1.728 ns、L4 2 级/1.354 ns，合计 **28 = 报告 `Logic Levels: 28`**；`res_redirectTarget` 尾段 **15 级/6.55 ns**。完成区与 `docs §6.3` 两处与实测**逐数一致**（9/3.312、12/5.440、5/1.728、2/1.354、15/6.55、9+12+5+2=28）。
- 非阻断项同轮已改：MDU 口径改为「L4 的 1.354 ns 中单元内 Prop+net 0.32 ns（2.6%），其余为段外布线」；`DadaoConfigs` 注释压成一句踩坑事实（无任务号/日期/人名），`@@ -0,0 +1,648 @@` **行数不变**。
- **载荷独立复验**：用交付源码重建 FPGA verilog 后按 P&R 同一 manifest 算法得载荷 **`4e18bbe5e954`** = 主 P&R 载荷（网表逐字节同，时序证据不失效）；生成网表 `id2ex_lawIll` 5 处、`idSecondCycle=1`。
- 边界/快照：`git status -uall` 仍 9 文件、HEAD 仍 `79d90318d`（未提交/未 push）；完成区 13 行 ≤30；8 个非任务书文件 md5 与本轮开工快照逐行相等、证据目录 5 个关键产物 md5 全 OK、无 reviewer 残留文件；`check-temp-dirs`/`check-private-dirs` 均 PASS。
- 写入本记录后重跑 `make check-knowledge-refs` → rc=0。

**判决：Accepted** —— 2 个阻断项在本人重跑下全部闭环（36/36、13/13、独立注入红→还原回绿、级数与 ns 与原始报告一致、载荷 id 不变），无新增阻断。
**遗留（不阻断，交 architect）**：新 worst `id2ex_ip → callFold → rasExc → mdu/busy_3_5/D` 11.595 ns 与 ID i1 10.503 ns 建议另立任务；003 对 `DadaoConfigs` 的越界丢行建议合并前做一次全量 diff；临时根下任务名前缀的 67 B `m21-chipyard-039-probe.out`（10:23 遗留）收尾时清掉。
