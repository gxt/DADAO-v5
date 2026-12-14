# m21-chipyard-041: `WuqingRegFile` 写口按 bank 拆分 + 索引预译码

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-039`/`040`（同根因批量清理）；与 `048` 同改 `WuqingWriteback`/`WuqingCore` ⇒ **048 先，041 后**
**可并行分片**：否（`WuqingRegFile` 单写者）
**预估**：6–10 h（含一次 100 MHz P&R）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（同类结构，规模最大）

`WuqingRegFile.scala.patch`：

```scala
val mem = RegInit(VecInit(Seq.fill(4)(VecInit(Seq.fill(64)(0.U(64.W))))))
when(io.wEn && io.wGrp =/= 2.U) {
  mem(io.wGrp)(io.wIdx) := io.wData
}
```

- 数组规模 **4 bank × 64 槽 × 64 位 = 16384 个 FF**；
- 写使能 `wGrp`（2 位）+ `wIdx`（6 位）译码到 4×64 个寄存器（每个 64 位）；`wIdx` 的 6 根线理论上扇到 **16384 个 CE**；
- 读口是 4 个 64:1 mux × 64 位（`rd/rb/rf` 各 2 读 + `x/z` 辅助读），与写口是两回事，本件只处理写口（读口另测）。

## 目标

先 probe 确认 WB 写口是否在 top-100（`-from *wb*` / `-to *rf/mem_*`）；若在：

1. 按 bank 拆 4 个独立写口：`when(we && grp===b) mem_b(idx) := data`，每 bank 内部 6→64 一位热码；
2. 把写索引/一位热码在 WB 入口预译码（或由 MEM/WB 寄存器携带），写口只做 `bank_en & onehot`；
3. 物理上把每个 bank 的 64×64 FF 放在自己的读口旁，idx 网按 bank 复制（16384→4096/ bank）。

## 验收

- probe 前后 delay/级数/扇出。**结构整改必做**（用户 2026-12-13：按 bank 拆分写口不因“当前时序满足”而跳过）；probe 用于选型与效果验证。
- 功能：275/275 + trace 40/40；写回专项（各 bank 写、`rd0/rb0/rf0` 特殊写、`set.w` 16 位 lane、`rrrr` 双目的、`ldm` 块写）。
- 周期：同镜像 A/B 逐镜像相等；S12–S18 不变。
- 100 MHz P&R（若改了），g1–g8 + 新 probe 键；族换源统计。
- 注入：回退改动 ⇒ 锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 chipyard patches + 任务书；不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **pass=81 fail=0**、`run.sh --inject` **pass=13 fail=0**。三态（post / 源回退 / `cp`+md5 还原）：275/275 签名（golden = wuming RTL）+ 40/40 逐字段 trace + 21 检查点写回专项（rd/rb/rf 三 bank、`rf0` 掩码、`set.w`/`or.w` 16 位 lane、`rrrr` 双目的与 `rd0` 半丢弃、`ldm` 块写）全绿；同镜像 A/B 275/275 零拍差（exec `{0:103262}`、gap `{0:102987}`），S12–S18 20/20；post/restored 模拟器逐字节相同（`bc50f5b9…`），inject 与 pre 相同（`121db2d7…`）。
**修改文件**：5 个 `hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/{WuqingRegFile,WuqingWriteback,WuqingId,WuqingCore,WuqingBench}.scala.patch`、`hdl/chipyard/changelog.md`、`docs/core-wuqing-microarch.md`、本任务书；脚本/日志/模拟器/网表在运行期证据目录。
**验收结果**：
- 结构：`mem` 拆成 `rdMem/rbMem/rfMem`；写口 `wBankOh(4)`+`wIdxOh(64)`+共享 `wData`，每 bank CE=`bankOh & idxOh`（1 级）；一位热码由 `wbq.popNext/countNext` 在 WB 入口预译码并寄存一拍（68 FF），谓词同 `rfWe`（`ra`、`rd0`/`rb0` 丢弃，`rf0` 接受）；`WuqingCore/Bench/IdHarness` 同步，`WuqingIdHarness` 的 `wbBankOh` 与 `wbEn` 同谓词（`wrEn && wrGrp=/=RA`）；该 harness 不进 FPGA/Trace 网表，修复后重编两配置的 `gen.md5` 与修复前逐行相同（369/348 文件）。
- probe（pre = 048 post 网表）：`entries idx→CE` 8.378 ns / 5 级 / 源网 fanout 109 → `rfIdxOhReg→CE` 8.629 / **1 级** / fanout 2、`rfBankOhReg→CE` 9.535 / 1 级（route 主导）；D 6.232/2→5.824/2；CE 引脚 12288、CE 网 192、D 网 192 两臂不变；pre idx→CE 有路径，post `w1/w2` 目的端 12288 且均为 `NO_PATH`（非空集合），post select→CE 有路径。
- 100 MHz（032/044 flow，zzx202；pre 与 048 post 逐位相同）：pre **−0.212 / −0.983 / 7 / 83854 / 47870** → post **−0.431 / −42.965 / 323 / 84873 / 47839**（ΔWNS −0.219，candidate）；M19 flow postc **−0.220 / −3.078 / 99 / 88050 / 48171**（canonical +0.054 / 0 ⇒ 同 flow −0.274）。族换源：pre `id2ex_ipPlus4→escapeIp` 35（+0.019）→ post `topReg/mrptrReg→escape*`（worst −0.431）；postc worst `wbq/entries_2_grp→dData` −0.220；写口译码族不在 top-100。
- 注入：源回退 ⇒ `rfIdxOhReg` 标记 0、载荷 `6bc0975b29d4`；`cp`+md5 还原 ⇒ 载荷 `b18ae5f1100a`、标记回 1。
- 门控：私有树 `check-patch-tree` **0 problem（13 集 547 补丁）**、`--source-state` chipyard **base+1 clean content=OK**；changelog/index-blobs/knowledge/manifests rc=0；未改 `sdd/`；未提交/未 push。
**新发现/坑**：① 逐队列条目寄存一位热码（4×68 FF）会扰动布局：032/044 flow 实测 WNS −1.42，最差族仍是 RAS→例外锥；改为 `popNext/countNext` 单组 68 FF 后回到 −0.431 ⇒ 结构上也无必要。② `FLAT_PIN_COUNT` 对分层边界/总线网返回聚合值（曾报 34503，实际该网仅 3 pin），结构判据改用路径存在性、CE 级数与 `get_pins` 计数。③ 写口 delay 由 route 主导：Logic Levels 5→1，但单点 delay 8.378→8.629，不能把 delay 当结构收益。④ pre 与 048 post 的 WNS/TNS/failing/LUT/FF 逐位相同，可作输入绑定。⑤ `probe` 目的端模式写死 `mem_*` 时，post 改名后 `to_pins=0` 会把「无路径」误判成恒过（`No endpoint set` → `empty`）；改为 `mem_* ∪ *Mem_*` 并断言 `to_pins>0` 与 `NO_PATH`。
**遗留问题**：① 032/044 flow WNS −0.212→−0.431、M19 flow −0.220 vs canonical +0.054（candidate；限制族 `topReg/mrptrReg→escape*` 与 `entries_2_grp→dData`，均非写口）；② 只测 100 MHz；③ `WuqingIdHarness` 的预置写口仍组合译码（bench-only）；④ `rd0/rb0` 单写是 ILLI，丢弃路径由 `rrrr` 的 `{rd0,rdX}` 半目的覆盖。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：自主逐行审查（全局 `subagent_depth=1`）。对象 = `WuqingRegFile` 的三 bank 写口、`WuqingWriteback` 的 `popNext` 一位热码预译码寄存器、`WuqingId/Core/Bench` 接线、生成的 `WuqingRegFile.sv`/`WuqingWriteback.sv`、证据脚本与 docs/changelog 回填。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 IO 改为 `wBankOh/wIdxOh` 后，`WuqingIdHarness` 的 `id.io.wbBankOh/wbIdxOh` 未连接 | ✅已修 | harness 的预置写口按 `wrGrp/wrIdx` 组合译码（`RA` 不选 bank） | 全部 FPGA/Trace 配置 elaborate rc=0；harness 无独立测试 |
| F2 逐队列条目寄存一位热码（4×68 FF）扰动布局：032/044 flow post WNS −1.42，最差族仍是 RAS→例外锥 | ✅已修 | 改为 `WuqingWriteback` 由 `wbq.popNext/countNext` 预译码并 `RegNext`（68 FF），`WuqingWbQueue` 回到基线 | post 275/40/directed 三态全绿；P&R WNS −1.42→−0.431 |
| F3 probe 用 `FLAT_PIN_COUNT` 判 fanout，分层边界网报 34503（实际 3 pin） | ✅已修 | 结构断言改为「idx→CE 路径存在/不存在」「CE 级数」「`get_pins` 计数」 | 默认段 75/75 PASS |
| F4 `--inject` 的 `grep -c … || echo 0` 产出 `0\n0`；`io_wGrp` 期望写死 1（实为 134） | ✅已修 | 改 `|| true`；期望改为 `>0` | `--inject` 13/13 PASS |
| F5 `build.sh save trace-post` 因 sim 标签为 `post` 未取到 `chisel.log`，S12–S18 报 FileNotFound | ✅已修 | 将对应构建日志复制为 `state-trace-*/chisel.log` | S12–S18 三态 20/20 |
| F6 `probe` 的 `w5/w6` 组在另一臂为空，默认段误判「report present」 | ✅已修 | 在每臂跳过对方数组名 | 默认段 75/75 PASS |

**判决**：F1–F6 已修并复验；结构整改按用户 2026-12-13 口径执行（probe 只用于选型与效果），本放置下 032/044 与 M19 两 flow 均有约 0.22–0.27 ns 回归，限制族为 RAS 状态/例外锥与 `entries_2_grp→dData`，**不是**写口译码；如实记录为 candidate。状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑**（任务 worktree 仓库根执行，贴真实退出码）：① `bash 运行期证据目录内的 run.sh` → `=== summary: pass=75 fail=0 ===` rc=0（注入前、还原后各跑一遍，均 75/75）；同一脚本在主工作树执行 → rc=2 `refusing to run in the main worktree`。② 输入绑定：私有树 6 个 scala md5 与脚本 `POST_SRC_*` 全等；保存的 post 模拟器 md5 `bc50f5b9…` = 私有树当前模拟器；inject 臂网表含 `io_wGrp`（基线态）、post/restored 臂含 `io_wBankOh`。③ 功能独立重跑：275 镜像 `ran=275 non-zero rc=0`，`compare_signatures` → `275 images, 0 failing` rc=0；`directed.sh` → `checks=21 fail=0`；S12–S18 现场数 `20` 条 `rc=0`、失败 0；trace `40` 条 `PASS`。④ 时序取 routed `timing_summary.rpt` 原文：pre −0.212/−0.983/7/83854/47870、post −0.431/−42.965/323/84873/47839、postc −0.220/−3.078/99/88050/48171、048 canonical 0.054/0/88012/48104 ⇒ Δ −0.219、同 flow −0.274，与完成区逐项相同。⑤ probe 原文：pre `w1` 8.378 ns/5 L（`entries_*_idx_reg[2]→mem_0_60_reg[10]/CE`）、post `w3` 8.629/1 L（`rfIdxOhReg_reg[18]→rdMem_18_reg[60]/CE`，LUT2）、`w4` 9.535/1 L、fanout 109→2、CE/D pins 12288 与 nets 192 两臂相等。⑥ 独立注入：`cp` 备份私有树 `WuqingWriteback.scala`（md5 `881ec121…`）后去掉两处 `RegNext` → 重建模拟器 md5 `bebe934c…`、网表 `rfIdxOhReg` 计数 0 → `directed.sh` `rc=255 checks=0 fail=1`；`cp` 还原 md5 回 `881ec121…` → 重建模拟器 md5 回 `bc50f5b9…`（与记录逐字节同）、`rfIdxOhReg` 计数 5 → `checks=21 fail=0`，`run.sh` 75/75 rc=0。⑦ 结构（生成网表原文）：post 写使能 `if (io_wBankOh[0] & io_wIdxOh[0])`（1 级），pre 为 `_GEN_4 = io_wIdx == 6'h0` 系列（6→64 译码）；`WuqingWbQueue.pop.ready` 恒 1、`countNext` 即下拍 `pop.valid`，故寄存的一位热码与下拍 `rfWe` 同拍同项 ⇒ **0 拍成立**，握手/fire 未改。

**约束**：8 文件（`git status -uall` 与开审快照 md5 逐项相同）、`sdd/` 0 改、`BASE..HEAD` 为空 ⇒ 未提交未 push、完成区 10 行、任务书+changelog+docs 无运行期路径、`check_task_number_refs` 0 命中、changelog/index/knowledge/manifests/patch-tree/source-state 全 rc=0、注入阶段用独立 tag/目录未复用默认段。

**Needs Revision（两处；均不推翻已核的 P&R/功能证据）**：
1. **代码行为**：`WuqingBench.scala.patch` 的 `WuqingIdHarness` 写 `id.io.wbBankOh := Mux(io.wrGrp===RA, 0, UIntToOH(...))`，未与 `id.io.wbEn := io.wrEn` 同谓词 ⇒ `wrEn=0` 时 ID 内部数组仍按 `wrGrp/wrIdx/wrData` 写（基线 `rf.io.wEn := io.wbEn` 是门控的），而同模块旁路 `wbHit` 仍按 `wrEn` ⇒ 自相矛盾。最小改：`Mux(io.wrEn && io.wrGrp =/= WuqingRegGrp.RA.U, UIntToOH(io.wrGrp, 4), 0.U)`。该 harness 不进 FPGA/Trace 网表（两份 gen-collateral 均无 `WuqingIdHarness`，`WuqingIdEmit` 无调用方），改后只需 elaborate rc=0 + 用 `gen.md5` 证明网表未变 + 更新证据目录 `src-post` 快照与脚本内 POST md5 + 重跑 `run.sh`，**不必重跑 P&R/275**。
2. **断言不可达 FAIL**：`probe/probe.tcl` 的 `w1/w2/w5` 目的端写死 `*/core/id/rf/mem_*_reg*/CE`，分层臂数组已改名 `rdMem/rbMem/rfMem` ⇒ post `w1` 报 `No endpoint set (from=24 to=0)`，`run.sh` 的 `probe: layered multi-bit index does not reach the slot CE (expected=empty)` 因**目的端集合为空**而恒过，测不到「无路径」（同脚本 `w3/w4/w6` 已用 `*Mem_*`）。结论本身为真（网表 CE 表达式只含 `io_wBankOh/io_wIdxOh`，其上游是 `rfIdxOhReg/rfBankOhReg` 寄存器），故最小改二选一：① 给分层臂补 `*/core/id/rf/*Mem_*_reg*/CE` 的 w1 组并把判据写成「`to_pins>0` 且 NO_PATH」，重跑 post 臂 probe；② 或把该断言改为基于生成网表的现场判据（CE 仅由 `io_wBankOh/io_wIdxOh` 使能、且 `io_wIdxOh` 由 FF 驱动），可达 FAIL。

**补充结论（供 architect 定夺）**：合并后 canonical 若仍 <0，先做 045（worst 已由 `id2ex_ipPlus4→srcA` 与 `topReg/mrptrReg→escape*` 两族占据，写口族已不在 top-100，继续压写口收益为负），同时按本件记录把 `entries_2_grp→dData` 立为新限制族候选；`WuqingIdHarness` 预置写口保持组合译码可接受（bench-only、仓库内无调用方），但必须按上条 1 补上 `wrEn` 门控。

#### 第 2 轮 reviewer 验收

**重跑**（任务 worktree 仓库根，真实退出码）：① `bash 运行期证据目录内的 run.sh` → `=== summary: pass=81 fail=0 ===` rc=0（返工后、两次注入还原后各一遍）；`run.sh --inject` → `pass=13 fail=0` rc=0（`6bc0975b29d4` / `b18ae5f1100a` 两载荷均对上）；同脚本在主工作树 → rc=2 `refusing to run in the main worktree`。
**独立注入两处**：A（证据侧）把 post 探针 `w1/w2` 的 `to_pins` 改回 0、报告改回 `No endpoint set` → rc=1、**6 FAIL**，含新断言 `destination set is non-empty (expected=true actual=false)`、`does not reach the slot CE (expected=no_path actual=empty)`（w2 同对）；`cp` 还原 md5 `becceba7…` / `c544f4de…` 相等 → 回绿。B（源侧）把私有树 `WuqingBench.scala` 谓词退回 `Mux(io.wrGrp =/= RA, …)` → rc=1、**3 FAIL**（`check-patch-tree` actual=2、`check-source-state` actual=2、`content=OK` actual=1）；`cp` 还原 md5 回 `bb6771f1…` → 81/81。
**修复 1 逐行核**：补丁 177–178 行 `Mux(io.wrEn && io.wrGrp =/= WuqingRegGrp.RA.U, UIntToOH(io.wrGrp,4), 0.U)`，与 `id.io.wbEn := io.wrEn` 同谓词、`RA` 仍取 0、`wbIdxOh` 不带门控但 `bankOh=0` 已杀写；顶层 `rf.io.wBankOh` 的 `Mux(io.wrEn,…)` 未被回退；三方一致 `src-post` = 私有树 = `POST_SRC_BENCH` = `bb6771f1…`，其余 5 个 `POST_SRC_*` 与第 1 轮相同。
**修复 2 逐行核**：`probe.tcl` 的 w1/w2/w5 目的端改为 `mem_* ∪ *Mem_*`（list 逐个 `get_pins` 后去重，`w3/w4/w6` 本就是 `*Mem_*`）；`run.sh` 新增 `probe_to`，post w1/w2 要求 `to_pins>0` **且** `no_path`（`probe-post.log` 现为 `from_cells=24/8 to_pins=12288` + `NO_PATH`，报告正文 `No timing paths found between the endpoints`），pre w1 仍 `path`；注入 A 证明「空目的端」与「有路径」两种反例都会红。
**网表未变（我自算，不采信记录）**：用修复后源码重编两配置（FPGA 由我跑的 `--inject` post2，Trace 我单独重编）→ 我现场生成的 369 / 348 条 md5 与修复前 `state-fpga-post`、`state-trace-post` 归一化后 **diff 0 字节**，且与工程师 `harnessfix-*.md5` 逐行相同；两份 gen-collateral 均无 `WuqingIdHarness`；`--inject` 重导出载荷仍 `b18ae5f1100a` ⇒ 「P&R/275 不必重跑」成立。
**边界**：`git status -uall` 8 文件、md5 与本轮开审快照逐项相同；`BASE=HEAD=54b93f7f2` ⇒ 无提交无 push；`sdd/` 0 改；完成区 11 行、任务书+docs+changelog 无运行期路径；`check_task_number_refs` 0 命中；写入本记录后 `make -s check-knowledge-refs` rc=0。
**判决：Accepted** —— 两处返工闭环、无新问题；第 1 轮其余核验项输入未变（模拟器 md5 仍 `bc50f5b9…`、275/trace/S12 证据未被本轮改动），`directed.sh` 我复跑 `checks=21 fail=0`。合并后 canonical 若 <0：先做 045（写口族两 flow 都不在 top-100，继续压写口为负收益），并把 `entries_2_grp→dData` 立为新限制族候选；`WuqingIdHarness` 组合译码可接受（bench-only、仓库内无调用方、已补 `wrEn` 门控）。
