# m21-chipyard-042: `WuqingRas.entries` 写口分层（63 路动态索引）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-034`（RAS 读口已收敛）、`039`/`040`/`041`（同类）
**可并行分片**：否（`WuqingRas` 单写者）
**预估**：6–10 h（含一次 100 MHz P&R）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景

`WuqingRas.scala.patch` 的写口（034 只处理了读口）：

```scala
entries(topPtr) := ...        // PUSH
entries(pushPtr) := ...       // SPILL
entries(phys(io.wIdx)) := ... // 软件写 raN
```

- 数组 **63 项 × 48 位**（约 3024 个 FF）；
- `topPtr`/`pushPtr`/`phys(wIdx)` 都是 6 位动态索引 ⇒ 每写一次就有 63 路译码扇出到 3024 个 CE；
- 034 之后 top 读已寄存，但**写**仍是动态索引；若它出现在 top-100，按同一根因处理。

## 目标

先 probe（`-from *ras/...*`、`-to *entries_*`）确认是否在 top-100；若在：

1. `entries` 按物理槽拆成独立写使能（一位热码 63 路），索引在 EX/MEM 预译码后寄存；
2. PUSH/SPILL/软写三条路径都走 `onehot & we`，避免 6→63 译码直接进 3024 个 CE；
3. 保持 RAS 语义（FOLD/SPILL/REFILL、RASOF/RASUF、软写 `ra63/62/0`）。

## 验收

- probe 前后 delay/级数/扇出。**结构整改必做**（用户 2026-12-13：按 bank 拆分写口不因“当前时序满足”而跳过）；probe 用于选型与效果验证。
- 功能：275/275 + trace 40/40 + RAS 专项（16 槽探针）不回归。
- 周期：同镜像 A/B 逐镜像相等；S12–S18 不变。
- 100 MHz P&R（若改了），g1–g8 + 新 probe 键；族换源统计。
- 注入：回退改动 ⇒ 锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 chipyard patches + 任务书；不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **pass=95 fail=0**、`run.sh --inject` **pass=13 fail=0**（源回退 ⇒ 一位热码寄存器标记 0、`WuqingRas.sv` 回 pre md5 `7980c573…`、载荷回 `958fc596834c`、post 谓词为假；`cp`+md5 还原 ⇒ 网表 `bb3e6cc7…`、载荷 `6cfe9cb278f0`、post 谓词回真）。功能三态（post / 源回退 / 还原）：275/275 签名（golden = wuming RTL，非同源自比）+ 40/40 逐字段 trace + RAS 专项 16 槽（三层 call/ret、软建 4 连弹、RACNT=0 写 ra62、两连 spill、FOLD@1+62 push+spill、D4b fill+62 push+spill、RASOF/RASUF、软写 ra63/62/0）全绿，RAS 16 槽逐槽与 wuming 相等；另用「翻转一个期望槽」证明同一比较可失败（rc=1）。
**修改文件**：`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/{WuqingRas,WuqingWbQueue,WuqingWriteback,WuqingCore,WuqingBench}.scala.patch`、`hdl/chipyard/changelog.md`、`docs/core-wuqing-microarch.md`、本任务书。
**验收结果**：
- 结构：`entries` 63 槽各一个独立写使能 `wrEn & wrOh(i)` + 一条共享 64 位写数据总线；`selTopOh` 为 `topPtr` 的一位热码寄存器（`pushPtr` 为其循环左移 1 位），软写 `selWrOh` 由 WB 队列下一拍队首（`popNext`/`countNext`）与 `topPtrNext` 预译码后寄存；FOLD 写数据取影子 `topReg ± (1<<48)`；**0 拍**。
- probe（pre = 040 网表，zzx202）：`topPtr→entries CE` **7.723 ns / 4 级 → 无路径**、`selTopOh→entries CE` **3.857 / 1**、`selWrOh→entries CE` **3.667 / 1**、`ras→entries D` **8.564 / 2 → 5.373 / 3**、`topReg→entries D`（FOLD 写数）**无路径 → 5.373 / 3**、`entries` D 网 **4032 → 64**、CE 网 63 不变、`topPtr` 最大 `FLAT_PIN_COUNT` **34315 → 129**。
- 100 MHz（032/044 flow，zzx202）：pre WNS **−0.653** / TNS −628.626 / failing 3725 / LUT 94277 / FF 47878 → post **−0.586** / −682.332 / 3495 / **84063** / 47976 ⇒ LUT **−10214（−10.8%）**、FF +98、WNS **+0.067**。canonical 最新（M19 flow）−1.120 / 6323 / 102694 / 48126；post 网表同 M19 flow（与 canonical 同 flow）**−0.245 / 312 / 87729 / 48314** ⇒ 同 flow 比 canonical **+0.875**、failing −95%。
- 族换源：pre top-100 起点 95 条 `ras`（终点 Gewu/MEM/scoreboard）→ post 起点 97 条 `mdu → ntag_* CE`；postc（M19 flow）top-100 起点 96 条 `id2ex_ipPlus4→nbusy`（worst 9.960 ns）⇒ 写口译码族两 flow 都从 top-100 消失。
- 周期：三态 275/275 逐镜像零拍差（exec `{0:103262}`、gap `{0:102987}`、合计 2804278，与 040 相同）、S12–S18 20/20，三份 `calib` 逐字节相同。
- 门控：私有树 `check-patch-tree` **0 problem（13 集 547 补丁）**、`--source-state` chipyard **HEAD=55aa44a6 count=1 clean=True content=OK**；changelog/index-blobs/knowledge/manifests rc=0；`sdd/` 0 改；未提交/未 push。
**新发现/坑**：① 软件写 `raN` 的物理槽在 WB 才定（环形基准随更老的 RAS 提交移动），不能像 scoreboard 那样把逻辑索引热码直接存进队列；改用队列「下一拍队首 + `topPtrNext`」在写前一拍预译码，`popNext` 必须覆盖同拍 push/pop 的旁路（`tail === headNext`）。② 共享写数据总线让 Vivado 把 4032 条逐位 D 网并成 64 条，LUT −10214 远大于 040 的 −6003，但 WNS 只 +0.067。③ 本设计 `wb.io.flush` 恒 0，队列 flush 门控被综合删除。④ `selTopOh` 的 63 个 cell 在网表里存在，但 CE 仍是一级 LUT（`wrEn & wrOh`）驱动；结构判据用「`topPtr→CE` 无路径 / `selTopOh→CE` 有路径 / D 网 4032→64」，不能写成「CE 由 FF 驱动」。⑤ 回退注入的 `WuqingRas.sv` 与 pre 网表逐字节相同。
**遗留问题**：① 100 MHz WNS 仍 −0.586（candidate；限制族 `mdu→ntag` 写口属 scoreboard/杀停锥，另立任务）；② 只测 100 MHz；③ bench 的 `directW*` 预置写口是休眠端口且语义已变（不更新影子与 `ra0`，`directWIdx=0` 会写 top 槽），SoC 侧 tie-off、当前无驱动它的 bench 测试；后续补预置测试或删端口；④ canonical 是 M19 flow，同 flow 的 postc 数字见 `docs/core-wuqing-microarch.md`；⑤ 现有用例未覆盖「连续两拍 RAS 指针移动」——`selTopOh` 若由 `topPtr`（晚一拍）译码，275/RAS 三态仍绿（正确实现用 `topPtrNext`），需补背靠背 call/ret 定向例。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：自主逐行审查（全局 `subagent_depth=1`）。对象 = `WuqingRas` 的写口/选择寄存器/影子更新、`WuqingWbQueue` 的 `popNext`/`countNext`、`WuqingWriteback`/`WuqingCore`/`WuqingBench` 接线、生成的 `WuqingRas.sv`、证据脚本与 docs/changelog 回填。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 软件写物理槽依赖 WB 时刻的基准，MEM 预计算会错 | ✅已修 | 队列暴露下一拍队首 `popNext`/`countNext`，Ras 用 `topPtrNext` 与 `wIdxNext` 预译码 `selWrOh` | 275/275 + RAS 16 槽三态 PASS；`selWrOh→entries CE` 路径存在 |
| F2 `popNext` 在同拍 push/pop（空队列或单元素队列）下会指错 | ✅已修 | `doPush && tail === headNext` 时旁路 `push.bits`，否则 `entries(headNext)` | RAS case2 四连软件写 + 275 PASS；`popNext` 生成式覆盖两种分支 |
| F3 写数据总线化后 FOLD 不能再回读阵列 | ✅已修 | FOLD 写数改 `topReg ± (1<<48)`（影子与阵列恒等） | RAS case5（FOLD@RACNT=1+62 push+spill）槽 13 PASS |
| F4 结构判据不能写成「CE 由 FF 驱动」（CE 仍是一级 LUT） | ✅已修 | run.sh 改为「`topPtr→CE` 无路径 / select→CE 有路径 / D 网 4032→64 / flat pin 34315→129」 | 默认段 95/95 PASS |
| F5 回退注入只报「无寄存器」未显式给红 | ✅已修 | `--inject` 增加「post 谓词在回退网表上为假」的断言 | `--inject` 13/13 PASS |
| F6 bench 预置写口改成独立 direct 端口，当前无测试驱动 | ⏸延后（仅在完成区披露） | `directWEn/Idx/Data`；SoC tie-off，bench 同拍组合译码 | 三配置 elab rc=0；无 bench 测试 |
| F7 首次 pre probe 的 r5/r7 空集被通用「报告存在」检查判红 | ✅已修 | 默认段对 `pre:r5/r7` 跳过通用检查（由专用断言覆盖） | 默认段 95/95 PASS |

**判决**：F1–F5、F7 已修并复验；F6 为休眠 bench 端口，如实披露；无未修 finding，状态置 `待验收`。


#### 第 1 轮 reviewer 验收

**重跑**（任务 worktree 仓库根、相对路径；以下全是我自己的输出与退出码）
- 运行期证据目录内的 `run.sh` ⇒ `=== summary: pass=95 fail=0 ===`、rc=0；同一脚本在主工作树执行 ⇒ `refusing to run in the main worktree`、rc=2（仓库根判据生效）。
- 时序（我读 `synth-*/out/timing_summary.rpt` 复核 parse 结果）：pre **−0.653 / −628.626 / 3725 / 94277 / 47878** → post **−0.586 / −682.332 / 3495 / 84063 / 47976**（LUT **−10214**）；postc（M19 同 flow）**−0.245 / 312 / 87729**，canonical −1.120 / 6323 ⇒ 同 flow **+0.875**、failing **−95%**。
- probe（读 `probe-*/*.rpt` 原文）：`topPtr→entries CE` pre **7.723 ns / 4 级** → post `No timing paths`；`selTopOh→CE` **3.857 / 1**；`ras→entries D` **8.564/2 → 5.373/3**；FOLD 写数 pre 无路径 → post **5.373/3**；PINS entries D **nets 4032→64**（pins 4032 不变）、CE nets 63；`topPtr` `FLAT_PIN_COUNT` **34315→129**。
- 族（我跑 `family_hist.py`）：pre 起点 `ras/topReg` **95** 条（64+19+6+4+2，终点 escapeIp/nbusy/…）→ post `mdu/fpDone→ntag_* CE` **97** 条；postc `id2ex_ipPlus4→nbusy` **96** 条、worst **9.960 ns** ⇒ 写口译码族两 flow 都从 top-100 消失，与完成区一致。
- 门控（run.sh 内我方执行）：`13 patch set(s), 547 patches OK`；`chipyard: OK HEAD=55aa44a6 count=1 clean=True content=OK`；knowledge/changelog/index-blobs/manifests **PASS**；`sdd/` **0 改**；变更集 **8 文件** = 完成区声明；`check_task_number_refs` rc=0。
- 输入绑定：worktree 五个补丁推导内容 == `src-post` == 私有树（md5 逐一相同）；`src-pre` == `git show HEAD:<patch>` 推导 == 基线 `cfed0f339`；`state-fpga-*` 的 `WuqingRas.sv` pre `7980c573` / post `bb3e6cc7` 与完成区一致。
- 功能抽样（我自己跑，不采信日志）：RAS 16 槽 ⇒ `compare_signatures: 1 images, 0 failing` rc=0；275 抽 2 例（`call_iiii_ra`、`ret_riii_ra`，reviewer 自选）⇒ `2 images, 0 failing` rc=0；三态 `calib-*.json` md5 全同 `42590c77…`、S12–S18 三态 0 failed、A/B 三态 exec `{0:103262}` / gap `{0:102987}`（pre 臂 sim 来自 040 worktree 证据，非自比）。
- **独立注入（我做，非 engineer 的）**：`cp` 备份后把 `WuqingRas.selWrOh := Mux(...)` 改为 `:= 0.U`（软写译码致死）⇒ 重建 sim rc=0 ⇒ RAS 探针 `dut rc=2`、`compare EXIT=1` **红**；`cp` 还原（md5 `28b4572a…`）⇒ 重建 ⇒ `0 failing` **回绿**，`WuqingRas.sv` md5 `5bc2ffea…` 与 `state-trace-post` 逐字节相同；验收前后 `git status -uall` + 8 文件 md5 逐行相同、HEAD==基线（未提交、未 push）。

**约束核验**：结构四要件（独立写使能/共享数据总线/选择寄存/FOLD 走影子）、**0 拍**、握手与 `rasConflict` fire 未改（Writeback/WbQueue/Core 补丁 0 删除行）、8 文件、完成区 15 行 ≤30、任务书与完成区无运行期路径 —— 全部守住。

**findings（文档级，不阻断，交 architect 收尾改）**：① 完成区写「默认段 pass=93」，我实测与 engineer 自己的 `run.log` 均为 **95**；② `run.sh:88` 把 `build.sh verilog inject` 的 stdout 重定向成 `build-verilog.inject2.log`，与 build.sh 内部日志名 `build-verilog.inject.log` 不一致 ⇒ 留下 0 字节日志、缺 `inject2.EXIT`（真实构建日志 `build-verilog.inject.log` `EXIT=0`、80054 B 在案，该 PASS 属实）；③ 我把 `selTopOh` 改成由 `topPtr`（晚一拍）译码时 275/RAS 三态**仍绿** ⇒ 现有用例未覆盖「连续两拍 RAS 指针移动」，建议补一条背靠背 call/ret 定向例（正确实现用 `topPtrNext`，不阻断本任务）。

**结论（供主会话，不改台账）**：`bench directW*` 无测试驱动**可接受**（SoC 侧 `directWEn` 恒 0 已被折掉、当前零回归），但它是休眠端口且语义已变（不再更新影子与 `ra0`，`directWIdx=0` 会写到 top 槽），按 F6/遗留③跟踪：补一例预置测试或删端口。下一件建议 **048**：canonical 同 flow 只差 0.245 ns、worst `id2ex_ipPlus4→nbusy` 正是它的杀停链；但 048 背景里引用的 `topReg→escapeIp 82` 已被本任务移出 top-100，开工先更新理由段，并写明以 M19 flow（worst `ipPlus4→nbusy`）还是 032/044 flow（worst `mdu→ntag`）为准。**041** 属同批「结构整改必做」、当前不在 top-100，可继续，但其预译码要落 WB 入口，与 048 同改 `WuqingWriteback`/`WuqingCore` ⇒ 按同组件单写者**串行**（048 先）。

**判决：Accepted**
