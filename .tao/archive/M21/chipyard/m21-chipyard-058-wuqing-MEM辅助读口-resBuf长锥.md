# m21-chipyard-058: wuqing MEM 辅助读口 → resBuf 长锥寄存/MCP

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-055`（重标）、`056`（综合记录提出）；同组件串行
**可并行分片**：否（`WuqingMemory`/`WuqingCore`/`WuqingId`/`WuqingRas` 接口）
**预估**：12–20 h（含一次两频综合记录）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点综合记录）

## 背景与口径

`m21-chipyard-056` 综合记录（只记录、非频率目标）：

- **50 MHz top-100 100/100** 同一族：`ex2mem_inst_reg → MEM 辅助读口（经 ID/RF/RAS）→ WumingClassify/打包 → mem/resBuf_*_data_reg`，worst `ex2mem_inst_reg[11] → mem/resBuf_13_data_reg[8]` **18.079 ns / 30 级 / route 84.3%**（周期 20 ns，WNS +1.832，但路径逼近 50 MHz 周期）；
- **100 MHz top-100 5/100** 同族 `ex2mem_cfx → mem/resBuf_*_data` **12.593 ns**（另 94 条为 ID 单拍锥，属 059/待裁定，不在本件）；
- 按用户 2026-12-14 口径：50 MHz 不是可接受退化目标；出现接近 50 MHz 的长路径/应寄存或 MCP 的跨模块组合锥，必须按结构问题修复（不是降频理由）。100 MHz 不作目标，但结构清晰化（寄存/MCP 边界）是本里程碑目标。

## 目标

1. 先做锥分解：用 `m21-chipyard-056` 的网表/报告或 fresh routed 报告逐段分解 `ex2mem_inst/cfx → aux 读口（ID/RF/RAS）→ classify/打包 → resBuf write`，区分「跨模块（MEM→ID/RF/RAS→MEM）组合读」与「级内打包」；对照 Rocket 结构选最小改法。
2. 结构修复方向（按分解选，优先最小、尽量 0 拍；允许改拍数但必须显式重标受影响项）：
   - 在 MEM 辅助读口加寄存/MCP 边界（地址/请求寄存→响应用寄存值→打包/resBuf 写分拍；或把辅助读提前到前一拍捕获寄存值，参考 046 旧 `auxCaptured` 思路但按新结构不恢复其旧实现）；
   - 不得把 Gewu 端口/内存端口拉进新组合锥；保持 052 的 MEM 三子块（Single/Iter/Except）边界、`resBuf` 流式取用/部分生效语义、`curValid/curDstInfo` 覆盖与 `in.ready` WB 空才接受。
3. 语义零差：275/275 签名 + 40/40 trace 零差；块复制/分类/窄元素打包/跨 beat/部分生效 fault 位置/`ldm/stm`/`lr`/`sc`/MemRAS/spill 等全部不回退。
4. 结构判据：修复后该族在 fresh 50 MHz top-100 消失或显著下降；100 MHz 同族消失；无新跨模块组合长锥；路径族归类记录（不宣称 100 MHz 达标；50/100 只记录）。
5. 若改拍数：重测受影响 S 项/275 周期并回写 `docs/core-wuqing-microarch.md`（`WuqingParams` 若需改同步，`sdd/` 零改不升版本），否则保持 055 重标值并注明 0 拍。

## 验收

1. 275/275 签名 + 40/40 trace 零差；定向 MEM/块复制/分类/窄元素打包/部分生效/Malformed fault info/跨 beat 目标专项三态（post/源回退/`cp`+md5 还原）；注入（去掉新寄存/MCP 边界或恢复旧组合路径）⇒ 锥回来/断言红，`cp`+md5 还原回绿。
2. 结构证据：锥分解表、修复前后 top-100 族计数、50 MHz 与 100 MHz WNS/TNS/资源/top 族记录（fresh gen-collateral、payload id、`check-patch-tree` 0 problem、`--source-state` base+1 clean/content=OK，输入绑定不得用旧网表）；50 MHz 路径显著改善且不再贴近周期；若仍有应寄存/MCP 长路径，登记说明。
3. 输入绑定：改后从交付源重建 verilog+SoC sim，证据 SV 与私有树新构建逐 md5 对账（禁同源自比）、`trace-id` 一致=0、新建 sim 实跑全部证据；两频综合用 fresh 网表、用完清理节点。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` clean/content=OK、changelog/index-blobs/knowledge/manifests rc=0；`sdd/` 0 改；不改 Gewu/wuming；不提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
5. 约束：只改 wuqing 补丁（+必要 Core/Bench/config）+ `docs/core-wuqing-microarch.md` + `hdl/chipyard/changelog.md` + 任务书；保护 051/052/053/054 列出的接口约束；异步剖面不重建不污染生产参数；节点选空闲（避开其它会话占用），后台+日志+`*_EXIT`；`sims/verilator` 仿真 `default` 目标；JOBS=32；证据脚本运行期证据目录 `run.sh`。

## 待裁定

- 无（如锥分解显示必须牺牲更多周期/改设计口径，写本段交主会话/用户，不擅自选）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 pass=24 / fail=0（275/275 签名 vs wuming RTL golden + 40/40 逐字段 trace 零差；定向 MEM 镜像 43 检查点 + 2 次 CFXMEM fault info 全绿；专项 7 族 79 镜像全匹配；S18/275 周期重标与 docs/params 一致；`run.sh --inject` pass=30 / fail=0：源回退旧组合路径与去掉 `auxCaptured` 消费边界均结构断言红，`cp`+md5 还原回绿，三态定向/275/40 零回归）。
**修改文件**：`docs/core-wuqing-microarch.md`；`hdl/chipyard/changelog.md`；`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingMemory.scala.patch`；`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingParams.scala.patch`；本任务书。
**验收结果**：从交付源重建 `WuqingTinyTraceConfig` verilog+sim 与 `WuqingTinyFPGAConfig` fresh gen-collateral；fresh SV/elab 与证据快照逐 md5 0 mismatch、`trace-id=0`、新建 sim 实跑全部证据；两频 P&R fresh payload `bc51e6cf9d57`（`Routed`）：50 MHz WNS `+1.578`/TNS `0.000`/failing `0/172806`/LUT `94036`/FF `62746`/BRAM36 `64`(tile `68`)/DSP `38`；100 MHz WNS `-2.202`/TNS `-4745.034`/failing `7448/172984`/LUT `95979`/FF `62814`/BRAM36 `64`(tile `68`)/DSP `38`（均只记录）。锥分解：请求选择 4.149 ns/4 级 + 辅助读口 6.750 ns/11 级 + 分类/打包 5.508 ns/14 级 + resBuf 写 1.413 ns/1 级 = 18.079 ns/30 级；修复后目标旧族 50 MHz 100/100→0/100、100 MHz 5/100→0/100，新 `auxCaptured` 边界两频均未进 top-100、无新跨模块长锥；余下 50 MHz 92 条预存 MEM→EX/MDU/fpSlow 27 级（worst 18.339 ns，route 主导）、100 MHz 83 条 head_inst→ID/IBuf/Frontend 单拍 40–44 级（ID/IBuf 54+Frontend 29）与 17 条同一预存路径登记，不宣称整体结构通过；S18 `blockModel` (1,6,3)、275 总 span 3507716/537679；结构检查 27/27、输入绑定 12/12、时序审计 23/23、门控 patch-tree 13 集 547 patches OK / source-state base+1 clean content=OK / changelog-index-knowledge-manifests rc=0，`sdd/` 0 改，未提交/未 push。
**新发现/坑**：① 0 拍 accept 拍预取辅助读口会早一拍于 WB/RAS 写口可见性（`rd2rb` 紧随 `or.w` 读出旧值），必须用 +1 拍流水（`auxReady` 首元素填充）保持架构读语义；② `stm`/块复制/分类 +1 拍使 S18 模型 `(1,6,2)→(1,6,3)`、`ldm` 相对偏置 +2→+1、275 总 span 3501073→3507716（解码 537623→537679），需同步 `WuqingParams`/§1.3/§6.3/§7/附录 C；③ 旧族消除后 50 MHz 暴露预存 `mem/state_reg → EX/MDU 发射门 → fpSlow` 27 级跨模块路径（route 占 87%，非本件 diff 新增）与 50 MHz 放松流下短逻辑 route 主导路径；100 MHz 余 ID 单拍长锥（059/待裁定），均须如实登记而非宣称通过。
**遗留问题**：① 预存 `mem/state_reg → EX/MDU 发射门 → fpSlow` 跨模块长路径（50 MHz worst 18.339 ns/27 级/route 87%、100 MHz top-100 17 条）属应寄存/MCP 结构问题，非本件目标（未改 Core/Execute/Mdu），需另立 M21 任务修；② 100 MHz ID 单拍 42–44 级长组合锥原归 059，059 已取消，去留需主会话另行裁定；③ 50 MHz 放松流下 top-100 延迟 17.39–18.34 ns（均 ≥15 ns，只记录）含 WB/ID 短逻辑 route 主导路径；本件不宣称整体结构通过；④ 50 MHz 余量由 +1.832 薄至 +1.578，下次结构修复后建议复测。

## 审阅记录

#### 第 1 轮 engineer 自审
自主逐行审查 `WuqingMemory.scala` 读口流水、顶层 aux/semi 选择、`WuqingParams`、证据脚本/文档后的 finding 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 初版 0 拍 accept 拍预取 `auxVal` 比原结构早一拍读 RF/RAS/FCSR，`rd2rb` 在 `or.w` 排空同拍读到旧值（定向 MEM 红） | ✅已修 | 改用 +1 拍流水：`auxReady` 控制首元素读取后下一拍消费，读请求来自 `curR/elemCur/auxReady` 寄存状态；`semi` 读改 `semiPending` 固定 `rd16` | 定向 MEM 43 检查点 + 2 fault info 全绿；275/275 + 40/40 零差 |
| F2 +1 拍使 S18 模型/275 周期变化，原 docs/params 不一致 | ✅已修 | `blockModel (1,6,2)→(1,6,3)`，更新 §1.3/§6.3/§7/附录 C 与 275 总 span/解码指令；`relabel` 门控实测 (1,6,3) | `relabel: 0 check(s) failed`；S5–S17 不变 |
| F3 `timing_audit` 初版把预存 `MEM→MDU` 路径误归 MDU 内部且 50 MHz near-period 归因混入 families | ✅已修 | 新增预存跨模块 MDU 分类与非新增检查；near-period/route-dominated 单独记录，目标旧族/新 aux 边界分别断言 | `timing_audit` 23/23 PASS；50/100 old_family=0/100，aux 路径 0 长行 |
| F4 证据脚本结构检查 `memRedirect` 串与现状不符、`make_patch` 受 `.conda-env` 非跟踪链接阻塞 | ✅已修 | 修正检查串；私有树本地 `.git/info/exclude` 忽略 `.conda-env`（与既有私有树一致），按 base+1 amend 后重导 2 patch | `struct_check` 27/27 PASS；`check-patch-tree`/`--source-state` rc=0 |
| F5 50 MHz 最差路径仍 18.339 ns（预存 MEM→MDU/fpSlow route 主导）与 100 MHz ID 单拍长锥 | ⏸延后 | 非本件目标/范围，如实登记 docs §6.5、changelog 与遗留问题；不宣称整体结构通过 | `timing_audit` 23/23 PASS；50/100 top-100 族记录；docs 数值与报告一致 |
| F6 `--inject` 源回退还原后先做结构检查时 fresh SV/elab 仍是旧构建，`revert-restored`/`remove-boundary-restored` 误红 | ✅已修 | 还原后先重建交付源 Trace verilog+sim，再做结构/输入绑定检查；去边界注入复用同一新构建 | `run.sh --inject` pass=30 fail=0；三态定向/275/40 零回归 |

自审判决：F1–F4、F6 已修并复验，F5 登记延后（非本件目标）；任务状态 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（命令均在任务 worktree 内、对运行期证据目录内的 `run.sh` 执行，退出码为实测）：

- `run.sh` 默认段 → `EXIT=0`，`=== summary: pass=24 fail=0 ===`：`struct_check: checks=27 fail=0`、`INPUT_BINDING: checks=12 fail=0`、`TIMING_AUDIT: checks=23 fail=0`（50M `WNS=1.578 TNS=0.000 failing=0/172806 LUT=94036 FF=62746 old_family=0/100`；100M `WNS=-2.202 TNS=-4745.034 failing=7448/172984 LUT=95979 FF=62814`）、`compare_signatures: 275 images, 0 failing`、`trace_report: 40 cases, 0 failing`、`MEASURE S18 fit=(1, 6, 3) exact=True`、`relabel: 0 check(s) failed`、门控 8 项 PASS（`check-patch-tree: 13 patch set(s), 547 patches OK`；`--source-state: chipyard: OK … count=1 clean=True content=OK`）、定向 MEM `source checkpoint count 43 / two CFXMEM count=2 / fault info bad=0`。
- `run.sh --inject` → `EXIT=0`，`=== injection summary: pass=30 fail=0 ===`：源回退与去 `auxCaptured` 消费两处注入 `struct_check` `rc=1`，`cp`+md5 还原后 `rc=0`、还原态定向/275/40 全绿。
- **reviewer 独立注入**（engineer 未用点：删 `io.auxIdx` 预取 `+1.U`；注入前 `cp` 备份并记 md5）：`run.sh` → `EXIT=1`，`=== summary: pass=13 fail=11 ===`（`struct_check: checks=27 fail=3`、`compare_signatures: 275 images, 30 failing`、`trace_report: 40 cases, 4 failing`、定向 MEM 红、`relabel` 红、patch-tree/source-state 门控红）；`cp` 还原后 md5 `bed055904b05547cdd7e17a39df337fc` 与注入前相等，`run.sh` → `EXIT=0`、`pass=24 fail=0`。
- **抽样 2 例**（reviewer 自选 `stm.o_rrri_rd`、`trap_semihosting`，交付源重建 sim 独立跑）：rc 均 0、slots 30/5、unwritten 空，与 wuming RTL golden 逐字段（去 `wall_s`）相等。
- **独立重算**：`cycle-record.json` 总 span **3507716** / 指令 **537679**（与 docs 一致、与 engineer 原始件 md5 相同）；275 结果与 engineer 原始件逐镜像 0 差异（仅 `wall_s`）；top-100 族自算 50M = 92 预存 mdu/fpSlow + 4 WB + 3 WB写口 + 1 ID = 100、100M = 83 ID 锥 + 17 mdu = 100，两频 `old_family=0/100`（对照 056 = 100/100 与 5/100）；50M worst `mem/state_reg → mdu/fpSlow/rmagZ` 18.339ns/27 级/route 87.4%、delay 17.394–18.339；锥分解 4.149+6.750+5.508+1.413=17.820+0.259=18.079/30 级与 056 报告原文（route 15.232=84.253%）自洽。
- **边界**：主仓执行 `run.sh` → `rc=2`（refusing main worktree）；`check_task_number_refs` rc=0；节点 server207/208 无本任务残留；`git status` 5 文件与完成区声明逐项一致、HEAD `559f13230` 未动、未提交未 push；`sdd/`、Gewu、wuming 0 改。

**实现核读**：`auxCaptured/auxReady` 流水（`readFirst/readNext`、`auxIdx` 预取 +1、push/gather 均 `auxReady` 门、flush/start 清）覆盖 copy/classify/gather/ldm；`semiPending` 在 accept 后一拍固定读 `rd16`，与 ITER/single 无争用（accept 才 start 子块、子块次拍才发首读，三态功能印证）；首元素 +1 拍只落在 stm/块复制/分类（`ldm` push 偏置 2→1 使总拍不变），fault info 走 `beatFirstAddr` 不经 aux；`in.ready/curValid/ctrlRedirectValid`、三子块、`resBuf` 流式、Gewu 无改由 struct 27 项 + 源码核读确认。

**Findings（文档级，不阻断，交 architect 收尾补）**：F-a 50MHz WNS `+1.832→+1.578` 未在 §6.5 显式归因（worst 由旧族 18.079 变为预存 MEM→MDU 18.339，路由重排上浮）；F-b 「预存」族在 056 top-100 中不可见（056 50M 末位 17.485、无 fpSlow 行），18.339 这一 worst 数值是本次 P&R 结果，建议补一句区分「结构预存」与「延迟上浮」。

**判决：Accepted**。快检查全量重跑（默认段、`--inject`、独立注入红→还原回绿、抽样 2 例、独立重算、边界门控）全过；两频 P&R 长跑证据按输入绑定核过（payload `bc51e6cf9d57` 现场重算一致、fresh SV/elab 逐 md5、patch-tree/source-state 绿），全量复跑交 `longrace`。
**后续建议**：① 按遗留①立 M21 任务修预存 `mem/state→EX/MDU 发射门→fpSlow`（50M worst 18.339ns/27 级 route 主导）；② 059 已取消，100M 83 条 ID 单拍 40–44 级锥去留需主会话另行裁定；③ 50MHz 余量由 +1.832 薄至 +1.578，下次结构修复后建议复测。
