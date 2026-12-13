# m21-chipyard-038: wuqing `mdu/fpSlow` 的 CE 锥（100 MHz 当前 worst）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-036`（ID 第二拍；数据来源）
**可并行分片**：否（`WuqingMdu`/`WuqingExecute` 单写者）
**预估**：8–12 h（含一次 100 MHz P&R ≈ 90–110 min）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（036 后实测）

100 MHz 同 flow（server208，6550 s）后 top-100 **100/100** 都是同一条锥：

```
id2ex_imm_reg[1] → mdu/fpSlow/remFt/rmagZ_reg[20]/CE
```

- data path **13.096 ns**、27 级；WNS **−3.729**；
- 035（ID 第二拍之前）的 worst 已是同族 `id2ex_ip → mdu/fpSlow` 13.311 ns ⇒ **与 ID 切段无关**，是 MDU 的 FP slow 单元锥；
- 036 的 ID 两半 g7 11.342 / g8 11.398 是下一级目标，不是当前 worst。

## 目标

只处理这一条锥：把 `imm`（含舍入/方向字段）到 `fpSlow` 的 `rmagZ`/`remFt` CE 路径缩短到 ≤10 ns，或在结构上把它移出 CE。

先做**锥分解**（必须先给数据）：
1. 用 036 的 probe 脚本取该锥完整 27 级清单，标出哪几级是「imm 译码/舍入模式 mux」、哪几级是「fpSlow 内部状态/CE」；
2. 对照 `WuqingMdu` 的 `fpSlow` 实现与 wuming `m21-chipyard-009`（fpSlow rounder split=2）与 `m21-chipyard-005`（转换/缩放 4 级）的既有结论，选**最小改动**：
   - 候选 A：在 MDU 启动时锁存 imm/舍入模式（若已有 start 锁存则补齐该字段）；
   - 候选 B：把舍入模式译码移到 EX，随 issue 一起寄存；
   - 候选 C：`fpSlow` rounder 再切一段（只在前两者不足时做，需评估对 `fpSlow` 延迟/周期的影响）。

## 验收

1. 锥分解表（27 级逐级：逻辑/布线占比、所属模块；候选取舍理由）。
2. 功能：275/275 + 40/40 trace；FP 专项（`ftdiv/foroot/ftfma`、转换/缩放、`fpSlow` 代表例）不回归。
3. **周期不变**：同镜像 A/B（改动前/后/还原三份独立重建）逐镜像拍数相等；S12–S18 与 036 一致（若候选 C 改了 `fpSlow` 延迟，必须显式重标并在完成区说明）。
4. 100 MHz 重新 P&R（同 flow），032 同款 probe：记录 WNS/TNS 与 g1–g8（尤其该锥是否消失/换源）；**族换源统计**（top-100 起始/终点）。
5. 注入：把改动回退（或 imm 不锁存）⇒ 该锥回来/断言红；`cp`+md5 还原回绿。
6. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 chipyard patches + `docs/core-wuqing-microarch.md`（回填）+ 任务书；不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
7. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。
8. P&R/仿真后台 + 日志 + `*_EXIT`；一次收不了口写「进度/待续」。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-036-wuqing-ID第二拍.md` 的完成区与 probe；
- `.tao/tasks/chipyard/m21-chipyard-009-fpSlow舍入切段.md`、`m21-chipyard-005-转换缩放切段.md`（wuming 同类）；
- `docs/core-wuqing-microarch.md` §6.3。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **pass=29 fail=0**（`run.sh --inject` **pass=7 fail=0**）；275/275 签名槽（golden=wuming RTL）+ 50/50 FP 子集（`ftdiv/fodiv/ftrem/forem/ftroot/foroot`、`ftfma/fofma`、转换 18、缩放 2）+ 44 例 `cs.*`/`sc.*`/control-flow 逐例 PASS + 40/40 逐字段 trace；同镜像 A/B（改前/改后/`cp`+md5 还原三份独立重建）**275/275 逐镜像拍数相等**（合计 2804278），S12–S18 **20/20** 且 JSON 与 036 逐项相同。
**修改文件**：`components/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingExecute.scala.patch`、`.../WuqingMdu.scala.patch`、`components/chipyard/changelog.md`、`docs/core-wuqing-microarch.md`、本任务书；运行期证据脚本/日志在运行期证据目录。
**验收结果**：
- 锥分解（036 报告 13.096 ns / 27 级；逐级 27 级清单在运行期证据目录 `decompose-base.log`/`decompose-base.json`）：S1 `id2ex_imm → EX(gewu) 合法性/blkCopyOverlap` 3.498 ns/8 级；S2 EX→MEM 例外传播（`entryCause`/`cfxPermDenied`/`entryPulse`/`flushYoung`）5.344 ns/15 级；S3 `flushYoung → mc.valid` 1.003 ns/1 级；S4 `mc.valid → fpSlow remFt start→CE` 2.315 ns（含 1.789 ns 扇出）。⇒ 与舍入模式无关，是「发射门吃 `mem.flushYoung` + 跨 EX/MEM/MDU 布线」。
- 选型：A（锁存 imm/舍入模式）、B（舍入译码寄存）均不命中此锥（`imm6→fromOneHot→oneHotDir→fpMode→mc.bits.mode` 存在，但 27 级内无舍入译码级；`mode` 也不在 CE 上）；改取 035 遗留④「把 launch-kill 从 `mc.valid` 组合门移进 MDU kill/launch 握手」，不改延迟；有 100 MHz 逐级分解与候选对照数据支撑。
- 实现：`io.mc.valid` 去掉 `!io.mcFlush`（保留 `!io.flush`=WB 重定向）；`WuqingMdu` kill 块加**同拍发射 kill**（`killValid && issueFire && isYounger(ib.seq,killSeq)` ⇒ `*Killed` + 释放刚记的目的忙位；单元照常启动、排空丢弃）。
- 100 MHz（同 flow，server208 ≈137 min）：WNS **−2.705** / TNS −14010.586（036 −3.729 / −35165.941）；LUT 99919 / FF 47615；原 worst `id2ex_imm → mdu/fpSlow/remFt/rmagZ/CE` 13.096 ns **消失**，g6 同端点 **7.364 ns / 14 级（+2.049）**；新 worst 换源 `id2ex_ctrl_dst0 → mdu/busy_2_7/D` 12.374 ns（28 级，另族）。
- g1–g8：g1 10.711 / g2 9.546 / g3 5.542 / g4 7.470 / g5 10.814 / g6 7.364 / g7 7.364 / g8 8.442 ns。
- 族换源：top-100 起始 `id2ex_ctrl_dst0`=98 / `srcAIdx`=2，终点 `res_redirectTarget`=26 / `pushEntry_data`=2 / `busy_*`…；`id2ex_imm → fpSlow/remFt rmagZ` **47→0**（同 probe 打 036 报告命中 47，可 FAIL）。
- 注入（`!io.mcFlush` 加回 `mc.valid`，server207 ≈64 min）：WNS −4.539 / TNS −41948.031、g6 **13.681 ns** 重现、top-100 `id2ex_ip`=98（fpSlow 族回来）；`cp`+md5 还原后源 md5 回 `867079fd…`、生成 `WuqingExecute.sv` 与主 P&R 载荷逐字节相同（md5 `08ad1e46…`）。
- 门控：私有树 `check-patch-tree` 0 problem（13 set(s), 536 patches）、`--source-state` chipyard base+1 clean content=OK、changelog/index-blobs/knowledge rc=0；`spec/`/`contracts/`/`.tao/contracts/` 0 改；未提交/未 push。
**新发现/坑**：① 该锥**不是**舍入模式/imm 译码锥：27 级里 8.8 ns 是 `imm → EX 合法性 → MEM 例外 → flushYoung`，只有 3.3 ns 是 `mc.valid → fpSlow start→CE`；35/36 的「多周期单元锥」实为**发射门吃 `flushYoung` + 跨模块布线**（route 84.9%）。② 去掉 `!mcFlush` 后必须有**同拍发射 kill**：`*Pend` 读旧值会漏杀刚发射的 op（035 ④ 的原话）；接受路径的 `flushYoung` 与 MC 发射同拍不可能（同一指令不能既进 MEM 又发射），故只需覆盖多周期 MEM 例外（`cur` 源、寄存器起点，不在本锥上）。③ 改后 g6 仍有 7.364 ns 的短锥（`startNow`/`busy`），非原 27 级路径；新 worst 落在 `id2ex_ctrl_dst0 → busy`（另一族，本件不处理）。④ `run.sh` 默认族断言只键 `id2ex_imm`，而注入后族源是 `id2ex_ip` ⇒ 该断言单靠自己不红（红由 g6 定点 probe 承担，已实证）；建议谓词放宽为 `src∈{id2ex_imm,id2ex_ip} ∧ dst∈{rmagZ,rem,sigZ,remZ}`（与 `--inject` 同款）。
**遗留问题**：100 MHz WNS 仍 <0（−2.705；任务不要求 ≥0）；新 worst `id2ex_ctrl_dst0 → mdu/busy_*` 7–12 ns 族单列后续；50 MHz 未重跑（任务只要求 100 MHz）；`io.mcFlush` 端口保留但已不参与发射（可后续清掉）；同拍 kill 无定向用例（035 审阅已指出 275 例不覆盖，建议补「多周期 MEM 例外 + 更年轻 MDU 发射同拍」定向例）；改后被杀 op 需启动并排空才释放单元槽、改前不启动 ⇒ 重定向后首条 MDU 可能多等排空拍（275 例不含该情形，三份拍数全等可反证，交后续任务量化）。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：自主逐行审查（全局 `subagent_depth=1`）。审查对象 = `WuqingExecute` 的 `mc.valid`/`in.ready`、`WuqingMdu` 的同拍发射 kill、生成网表与三份 A/B 证据脚本。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 去掉 `!mcFlush` 后，同拍发射的 MC op 会逃过 kill（`*Pend` 读旧值） | ✅已修 | `WuqingMdu` kill 块加 `issueFire && isYounger(ib.seq,killSeq)` ⇒ `*Killed` + 释放刚记的目的忙位 | 注入（加回 `mcFlush`）g6 13.681、还原 7.364；275/275 + FP 50/50 + trace 40/40 |
| F2 接受路径的 `flushYoung` 与 MC 发射同拍时是否漏杀 | ✅已验（不可能） | 同一指令不能既 `useMdu`（`ex.out.valid=0`）又进 MEM accept（`flushYoung` 仅 accept/`cur` 状态机置位）；多周期 `cur` 源由同拍 kill 覆盖 | 生成网表 `flushYoung` 只到 `id.flush`/`redirectPending`/`killValid` |
| F3 `io.mcFlush` 端口保留但已无用 | ⏸延后（接口） | 端口留着，生成网表已剪除（`mcFlush` 计数 0） | `WuqingExecute.sv` grep `io_mcFlush`=0；`WuqingCore.sv`=0 |
| F4 A/B 不能用 `compare_cycles.py`（它断言 +1；本件不改延迟） | ✅已修（口径） | 新增 `compare_equal_cycles.py`，逐镜像 span 相等 | 三份 calib 275/275 相等、合计 2804278 |
| F5 注入复跑用了另一台机（server207），placement 不同 ⇒ 「锥回来」不能只比 WNS | ✅已修（断言） | `run.sh --inject` 断言 g6 端点锥 >10 ns（13.681）+ 族回来 + 源 md5，而非 WNS 跨机比 | `--inject` pass=7 fail=0 |
| F6 g6 在改后仍有 7.364 ns（`startNow`/`busy` 短锥），不是 no_path | ✅如实记录 | 默认断言改为「g6 ≤10 ns 或 absent」，并保留 top-100 族=0 | g6 7.364/+2.049；族 47→0 |
| F7 `grep -c` 无匹配时退出码 1 + `|| echo` 拼出两行 | ✅已修 | 用 `|| true` 保留单行计数 | `--inject` 末项 0/0 |

**判决**：F1–F2、F4–F7 已修/已验；F3 为接口遗留（不影响功能/时序）。任务状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑（均我本人执行，仓库根）**：运行期证据目录内 `run.sh` → `pass=29 fail=0` `EXIT=0`；`run.sh --inject` → `pass=7 fail=0` `EXIT=0`；独立重跑 `run_func.sh` → `RC=0`，其 `compare-275/calib-275/s12-18/fp-subset/trace-report` 五个 JSON 与 engineer 版 **md5 逐一相同**（`d996ccf4…`/`42590c77…`/`0a2a5232…`/`0a8923d5…`）⇒ 275/275、FP 50/50、target 44、trace 40、S12–S18 20/20 现场复现；`s12-18.json` 与 036 `diff` **完全相同**；三份 calib 各 275 镜像、合计 2804278、逐镜像 0 differ（`compare_equal_cycles.py` 比 ref/dut 两份 dict，非恒真）。

**独立解析原始报告（不采信 engineer 的 JSON）**：038 `timing_summary.rpt` Setup **−2.705 / −14010.586**（16888 failing）、`util_route.rpt` LUT **99919** / FF **47615**；036 同表 **−3.729 / −35165.941**。族统计（自写解析 + 重跑 `family_top100.py`）：038 top-100 `id2ex_imm→rmagZ`=**0**（400 blocks 亦 0）、起始 `id2ex_ctrl_dst0`=98 / `srcAIdx`=2；036 top-100=**47**（37 CE + 10 D）⇒ 47→0 成立。g1–g8 现场：10.711 / 9.546 / 5.542 / 7.470 / 10.814 / 7.364 / 7.364 / 8.442 ns，与完成区一致。

**锥分解核验**：`decompose-base.log` 27 级逐行与 036 `top200_paths.rpt` 原块对照（抽 S1 的 `gewu/res_exc` CARRY4/LUT、S2 的 `ras/entryCauseR`、`id2ex_cfxPermDenied`、`mem/d1Ctrl_cfxRc`）**行级一致**；段 ns 3.498 / 5.344 / 1.003 / 2.315 与 span 合计 12.160 自洽（差 0.936 = 源 cell 0.259 + 末段净 0.677）。⇒ 「不是舍入/imm 译码锥、A/B 不命中」的结论成立（路径 27 级里无舍入译码级）。

**同拍 kill/launch 安全（逐行读 RTL + 生成网表）**：`ex.io.flush=wbRedirect`，`flushYoung` 拍 `mc.valid` 可发射；`flushYoung` 只有 accept（IDLE，同指令不能 `useMdu`）与多周期 `cur` 两源，后者与更年轻 MDU 发射同拍 ⇒ 同拍 kill **可达且必需**（`*Pend` 读旧值必逃杀）。Chisel 赋值序 `issue(:622)→kill(:681)→同拍 kill(:709)` ⇒ 同拍下 `*Killed=true`、忙位后写覆盖先写（网表 `busy_*` 行含 `:709–:722`）；单元 `start` 已发出，靠 `fpStartedDone`/`idiv.io.done`/`imul.io.done` 排空，`*Ready = *Done && !killed` ⇒ 不推 wbq、不写寄存器、不动 FCSR；`nbusy` 由 `WuqingCore:373` 全清兜底；释放忙位后的读者必更年轻、同被杀 ⇒ 无陈旧读。`mcFlush` 只剩端口，生成网表 `io_mcFlush`=0、`mc_valid_0 = … & ~io_flush`。

**独立注入（两次，非 engineer 自检）**：① 报告级——把真实注入构建的 g6 probe 与 top200 报告换入被测目录 ⇒ `run.sh` **`FAIL: probe: g6 … <= 10 ns (13.681)`、pass=28 fail=1、EXIT=1**；`cp`+md5 还原（`6a3b9d87…`/`ac9c624f…`）⇒ 29/29、EXIT=0。② RTL 级——`mc.valid` 加回 `&& !io.mcFlush`：源 md5 `867079fd…`→**`2336d0e2…`（与 engineer `phase_full.steps` 记录的注入 md5 相同）**、生成网表 `io_mcFlush` 0→2 ⇒ `run.sh` **pass=26 fail=3、EXIT=1**、`run.sh --inject` **FAIL(source restored)、EXIT=1**；同 flow 独立 P&R+probe（payload id 与 engineer 注入同）：WNS **−4.539** / TNS −41948.031、LUT 101095、g6 **13.681 ns**、族 `id2ex_ip`=98/100 —— 与 engineer 注入数逐项相同；还原 `cp`+md5 `867079fd…`、重建 FPGA Verilog 后 `WuqingExecute.sv` md5 `08ad1e46…`（=主 P&R 载荷）、`io_mcFlush`=0 ⇒ 两脚本回绿 29/29、7/7（reviewer 注入产物留在运行期证据目录 `synth-100-revinj/`、`probe-revinj/`）。

**约束核验**：改动 = 2 补丁 + changelog + docs + 任务书（`git status --porcelain -uall` 验收前后同 5 项，与完成区「修改文件」逐项一致）；`spec/`/`contracts/`/`.tao/contracts/` 0 改；未提交、`git ls-remote` 无本分支；完成区 16 行、全文无运行期路径；门控现场重跑 `check-patch-tree` 13 set / 536 patches **0 problem**、`--source-state` chipyard content=OK、changelog/index-blobs/knowledge rc=0。

**findings（不阻断）**：F1 完成区/docs 写 S1/S2 = **7/13 级**，`decompose-base.json` 现场为 **8/15**（27 级总数与各段 ns 正确）⇒ 文档笔误，architect 收尾改。F2「imm 不进 `mode`」不严谨：`imm6→fromOneHot→oneHotDir→fpMode→mc.bits.mode` 存在；但 27 级内无舍入译码级，A/B 不命中结论仍成立 ⇒ 改措辞。F3 默认 `run.sh` 族断言只键 `id2ex_imm`，而注入后族回来的源是 `id2ex_ip` ⇒ 该断言单靠自己不红（红由 g6 定点 probe 承担，已实证）；建议谓词放宽为 `src∈{id2ex_imm,id2ex_ip} ∧ dst∈{rmagZ,rem,sigZ,remZ}`（与 `--inject` 同款）。F4 同拍 kill 无定向用例（035 审阅已指出 275 例不覆盖），建议补「多周期 MEM 例外 + 更年轻 MDU 发射同拍」定向例。F5 行为差：改后被杀 op 需启动并排空才释放单元槽，改前不启动 ⇒ 重定向后首条 MDU 可能多等排空拍（275 例不含该情形，三份拍数全等可反证），交后续任务量化。

**判决：Accepted** —— 验收 1–8 在我自己的重跑下全部通过、无约束违反；F1–F5 为文档/脚本健壮性/后续项，不动门控与语义。
**新 worst** `id2ex_ctrl_dst0 → mdu/busy_*` 12.374 ns（另族，现为 WNS 关键路径）**应单独立任务**（建议 `m21-chipyard-039`，probe 键 `id2ex_ctrl_dst0 → {busy_*, res_redirectTarget}`）；台账我不改，交主会话。
