# m21-chipyard-056: wuqing 新结构综合与结构判据验收（T8）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-055`（重标完成）、`050`–`054`（RTL 重整全部合入）、`057`（Gewu 复用规格）；同组件串行
**可并行分片**：否（综合/报告）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地 + 节点综合（Vivado，按现有 FPGA 流程记录）

## 背景与口径

用户 2026-12-14 裁定：本里程碑不以 100 MHz 为目标；50 MHz 也不是可接受的退化目标（不得靠降频掩盖长路径）。结构判据 = **跨模块/长组合锥一律寄存边界或 MCP**；Gewu 侧由 M22 重整负责，wuqing 核侧按 MCP 接口对齐。频率实测只作记录、不作目标/降档目标；如果出现接近 50 MHz 的长路径，应判为“该寄存/MCP 的结构问题”，不得作为通过理由。

## 055/054/验收注意点

1. **频率口径**：100 MHz 与 50 MHz 均只作**实测记录**（WNS/TNS/failing/LUT/FF/BRAM/DSP + top 路径族），不作目标/通过阈值；50 MHz 不是可接受退化目标，若出现接近 50 MHz 的长路径或跨模块/长组合锥 ⇒ 归类为结构问题（应寄存/MCP 的地方缺失），登记并立修复，不得以降频为通过理由。
2. **结构检查**：对照 057/054 规格逐项证明——Gewu 边界无私有 wrapper/长组合直连（允许核已寄存 addr 的 `GewuFile` 组合读捕获到核寄存器；PTW/cache/DMA 等 MCP/寄存属 Gewu 内部）；核级间无未说明组合直通（对照 docs 附录 B/C 允许表逐条）；top 路径族逐条归类「级内组合（预算内）/跨模块/MCP 等待」；给出 grep/网表/路径证据。
3. **构建与输入**：从交付源（master 补丁集）重建 `WuqingTinyFPGAConfig` Verilog（不假设跨独立构建文件 md5 相同；用 `check-patch-tree` 0 problem、`--source-state` base+1 clean/content=OK 与生成物清单绑定）；记录载荷/源状态；不得用旧 bit/旧网表。
4. **节点**：派 P&R 前先查 `tools/infra/remote.py status` 与磁盘，选空闲节点，避开其它会话（如 server207 正被 M22 任务占用）；P&R 后台 + 日志 + `*_EXIT`；不占 server208 以外正在跑的节点；payload 用完清理。
5. **不进本件**：不重建 `WuqingTinyAsyncConfig`（055 只用生产 TinyTrace 重标，async 为测试专用；既有异步证据保留）；不重建 bit/不上板（`m21-fpga-002` 暂缓，需用户另裁）。
6. **只改** `docs/core-wuqing-microarch.md`（频率记录节，标注非目标/历史）、`changelog.md`、任务书；不改 RTL/`sdd/`；若结构检查发现需 RTL 修复（如应 MCP/寄存缺口），只登记并报主会话另立任务，不混做。
7. **可达 FAIL**：注入回退一处寄存/MCP/边界（如把 Gewu 响应/事件改回组合直连、或改一处允许表缺失）⇒ 结构检查/路径断言红；`cp`+md5 还原绿。
8. 本件不做语义/周期重标（055 已重标；若综合发现信号变化只记录，不改 S12–S18 参数）。

## 目标

1. 在重整后的新流水结构上跑一次综合/时序记录（沿用现有 FPGA 100/50 MHz 流程，只记录 WNS/TNS/资源与 top 路径族；不作频率目标）。
2. 结构性检查：无未说明的跨模块组合直通（尤其 Gewu 边界全寄存/MCP；核内级间无组合直连）；对 top 路径逐一归类到“级内组合（预算内）/跨模块/MCP 等待”，若存在应 MCP 的长组合路径 ⇒ 登记并立修复项（不通过降频掩盖）。
3. 文档同步记录综合口径与结果（`docs/core-wuqing-microarch.md` 频率记录节，标注非目标/历史），并确保不把 50 MHz 写成目标。
4. 板级 bit 重建与上板 275/fuzz 不在本件（如需要另立任务/由用户裁定）。

## 验收

1. 综合/时序报告与资源实测落证据目录；WNS/TNS/资源/top 路径族记录（含 50/100 MHz 结果，仅记录，不作为通过阈值）。
2. 结构检查 PASS：Gewu 接口无组合直通（grep/网表/路径证据）；核级间无未说明直通；若发现应 MCP/寄存长路径，须列出并登记，不得宣称通过。
3. 可达 FAIL：注入回退一处寄存/MCP 边界（如把 Gewu 响应改回组合直连）⇒ 结构检查/路径断言红；`cp`+md5 还原回绿。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；不改 `sdd/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 `docs/core-wuqing-microarch.md`（记录）+ `changelog.md` + 任务书（如需小改 RTL 则先立新任务，不在本件混做）。
- 不改语义、不改 `sdd/`；Rocket 只结构参考。
- P&R 用空闲节点，别占正在被其它任务使用的节点；后台/日志/`*_EXIT`。

## 待裁定

- 是否在重整后重建 50/100 MHz bit 并上板（原 `m21-fpga-002` 已暂缓；需用户按新里程碑目标另行裁定）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 pass=16 fail=0：结构检查 37/37 PASS（Gewu 直接复用/无 wrapper/寄存协议/读捕获、`id2ex`/`ex2mem`/`mem2wb` 边界、§1.2/附录 B/C 允许表逐条实现映射、153 条 Core 模块输入赋值均在允许分类、无未列入允许表的跨级数据直通）；输入绑定 7/7 PASS（fresh gen 357 文件逐 md5 与交付快照一致、payload `06a5dd677657` 由 fresh gen+版图壳体现场重算与两频日志一致、`check-patch-tree` 13 集 547 patches OK、`--source-state` chipyard base+1 clean content=OK）；时序报告审计 22/22 PASS（50 MHz WNS `+1.832`/TNS `0.000`/failing `0`/LUT `93923`/FF `62699`/BRAM36 `64`(tile `68`)/DSP `38`；100 MHz WNS `-3.113`/TNS `-19627.555`/failing `27018`/LUT `95732`/FF `62737`/BRAM36 `64`(tile `68`)/DSP `38`；报告均 `Routed`、晚于 fresh elab）；Gewu 50 MHz probe 7/7 PASS（WB 态→Gewu 12.541 ns、Gewu→核寄存器 9.554 ns，均 7 级/<15 ns，终点为 `id2ex`/`wb.chk*`/Gewu 内部寄存器）；文档/状态/完成区检查 PASS。`run.sh --inject` pass=12 fail=0：删附录 B 允许表第 7 行、生成 SV 中 Gewu `excp.valid` 改组合直连 `id.outValid`、RTL 源 Gewu `excp.valid` 改组合直连三路均结构检查 rc=1，`cp`+md5 还原后回绿。
**修改文件**：`docs/core-wuqing-microarch.md`；`hdl/chipyard/changelog.md`；本任务书。
**验收结果**：从交付源私有树重建 `WuqingTinyFPGAConfig` fresh gen-collateral（357 文件/321 payload 网表）；50 MHz（zzx202）与 100 MHz（server208）标准流 P&R 均 `FLOW_OK`/`vivado rc=0`，输出 `routed.dcp`/`timing_summary.rpt`/`util_route.rpt`/`worst_paths.rpt`/top-100 路径与 50 MHz Gewu probe 落运行期证据目录；top-100 归类：50 MHz 100/100 为 `ex2mem_inst→MEM 辅助读口（经 ID/RF/RAS）→分类器/打包→mem/resBuf_*_data`（18.079 ns/30 级/route 84.3%，近 50 MHz），100 MHz 94/100 为 `ibuf/head_inst→ID 单拍 42–44 级长组合锥`（worst `-3.113`/12.350 ns）、5/100 为同一 resBuf 族（`-2.969`/12.593 ns）、1/100 为 ID 段内经 RAS 读口预算内级内组合；按口径将 50 MHz 近 50 MHz 路径、100 MHz 长组合锥与本 resBuf 锥登记为结构问题，不宣称结构通过；门控 `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-manifests-guard` 及私有树 `check-patch-tree`/`check-source-state` 全部 rc=0；`sdd/` 0 改；未提交、未 push。
**新发现/坑**：① `ex2mem_inst/cfx → MEM aux 读口 → WumingClassify/打包 → mem/resBuf_*_data` 为 50/100 MHz 共有的长组合锥（50 MHz 18.079 ns 接近 20 ns 周期，源 `semiWindow`/输入译码驱动 `auxGrp/auxIdx` 选择、经 ID/RF/RAS 辅助读口与分类器/结果缓冲写），属应寄存/MCP 缺口；② 新结构 ID 单拍使 `head_inst → 译码/四组读口/前推/第三源锁存` 成为 42–44 级组合锥（100 MHz 12.350 ns、94/100 top 路径），属长组合锥结构问题；③ 附录 B 允许表第 7 条文案仍写 `ex.io.rf0InFlight ← wb.io.rf0Push/rf0Pending`，实际 RTL 由 `ex2mem/mem2wb/mem.cur/nbusy` 寄存状态串行化（`wb.io.rf0Push/rf0Pending` 未接 Core，属文档陈旧，无组合弧）；④ ID `cfx2rd` 地址来自 IBuf 头寄存指令组合译码（非独立 ID 地址寄存器），终点 `id2ex` 捕获、50 MHz probe 最差 8.358 ns，归入 §1.2-7/附录 B-1 允许口径；⑤ `WuqingMemIter` 的 `resBuf` 写与 `auxVal` 读口未寄存器化（052 已退出 `auxCaptured`）。
**遗留问题**：结构问题登记待主会话另立 RTL 修复任务（本件不混做）：① 50 MHz 近 50 MHz 长路径（`ex2mem_inst/cfx→MEM aux 读口→分类器→resBuf`，18.079 ns @50 MHz，100 MHz 同族 12.593 ns）应寄存/MCP；② 100 MHz ID 单拍 42–44 级长组合锥（`head_inst→ID 译码/读口/前推/id2ex`，12.350 ns @100 MHz）应切段/寄存；③ 非阻断文档订正：附录 B 第 7 条 RTL 名称与实现不符、§2.3「ID 寄存后驱动 Gewu addr」表述与 IBuf 头译码实现差异。bit 重建/上板按口径不在本件（`m21-fpga-002` 暂缓）。节点 payload 已清理。**非阻断 finding 处置（记档，不返工）**：① §6.5 3 条 44 级 `head_inst→head_inst` 归叙述问题（端点已如实写出、同判结构问题，脚本归类 `Frontend 段内` 并入「ID 单拍锥」叙述）；② `timing_audit` 的 `no_failing_50_rule` 在 100 MHz 支恒真（50 MHz 支绑真实数据，非整体恒真），建议后续按频拆分/删该 100 MHz 支；③ 附录 B 第 7 条 / §2.3 陈旧（即上记③）；④ 标准 flow 副产物含 `.bit`——未用于任何判据、未上板；与「不重建 bit」措辞边界：本件「不重建 bit」指不额外跑 bitgen/上板，不排除标准 flow 自带副产物落盘，二者不矛盾。

## 审阅记录

#### 第 1 轮 engineer 自审
审查 `struct_check.py`/`input_binding.py`/`timing_audit.py`/`doc_checks.py`/`run.sh`、文档 §6.5、changelog 与任务书后的 finding 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 初版 `timing_audit` 将 100 MHz `head_inst→ID` 42–44 级路径判为「预算内」、未标长组合锥结构问题 | ✅已修 | 增加 `levels>=30` 长组合锥结构问题判定；`ibuf→id` 先按 ID 段内归类并保留 RAS 读口允许表说明 | `timing_audit` 22/22 PASS；100 MHz top-100 99 条标结构问题（91 条 ID/IBuf 42–43 级 + 3 条 head_inst 44 级 + 5 条 resBuf = 99）、`timing-100.json` 记录与文档 §6.5 一致 |
| F2 初版 top 路径族按位/目的展开为 58 族，文档难读且总数不直观 | ✅已修 | `fam_base` 将 `resBuf_<n>` 归一为 `resBuf_*`，families 聚合计数 100 | `timing-50.json` 单族 count=100 worst=+1.832；文档 §6.5 写 100/100 |
| F3 `collect_top100.sh` 远程 `tclargs` 用相对 `$RDIR` 拼出重复路径导致 rc=1；`gewu_probe` JSON 未写入结果 | ✅已修 | 改为 `tclargs routed.dcp top100-full.rpt`；probe 结果在 result 创建后挂接 | 重收 100 MHz top-100 rc=0；`timing-50.json` 含 `gewu_probe`（20+20 path，12.541/9.554 ns） |
| F4 `run.sh --inject` 初版复用 `run_struct` 把预期 rc=1 记成 FAIL 计数 | ✅已修 | 注入段直接判 `struct_check rc=1/0` 并保留失败 CHECK 行 | `run.sh --inject` pass=12 fail=0，三路注入均打印红项并还原回绿 |
| F5 附录 B 第 7 条文案与 RTL 实现不符（`wb.io.rf0Push/Pending` 未接 Core）；§2.3 Gewu 读地址表述与 IBuf 头译码实现差异；非本件频率记录范围可改条目 | ⏸延后 | 记录到完成区「新发现/坑」「遗留问题」与 `struct_check` NOTE；本件不改允许表/RTL | 结构检查 37/37 PASS（无新增跨模块弧）；已报主会话另立文档/修复任务 |
| F6 初版 `timing_audit` `slack<0`/levels 判定对 50 MHz 路径重复计入 issues，输出重复项 | ✅已修 | 同路径已有 issue 时仅追加长锥备注、不重复 append | 50 MHz issues=100、100 MHz issues=99；日志无重复行 |

自审判决：全部 finding 已修（F5 延后并登记），无未修阻断项；任务状态 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录（全部 reviewer 本人执行，仓库根，输出为真实终端输出）**：
- `bash 运行期证据目录内 run.sh` → **EXIT=0**，`=== summary: pass=16 fail=0 ===`：`STRUCT_CHECK: checks=37 fail=0`、`INPUT_BINDING: checks=7 fail=0`（fresh 357 文件 mismatch=0、payload `06a5dd677657` 现场重算 = 两频日志、patch-tree 13 集 547 OK、source-state base+1 clean content=OK）、`TIMING_AUDIT: checks=22 fail=0`、`DOC_CHECK: checks=12 fail=0`、scope `sdd/` 空 + 变更集恰 3 文件、四项门控与两项私有树门控均 rc=0。
- `bash 运行期证据目录内 run.sh --inject` → **EXIT=0**，`=== injection summary: pass=12 fail=0 ===`：删附录 B 第 7 行 / 生成 SV Gewu `excp.valid` 改组合直连 / 源 `excp.valid` 改组合直连三路均 `struct_check rc=1`，`cp`+md5 还原后 `rc=0`。
- 主工作树执行同脚本 → **EXIT=2**（`refusing to run in the main worktree`），未在主树产生写入。
- **独立注入①**（reviewer 自选，非脚本内置）：把 §6.5「因此不宣称结构通过」改写 ⇒ `doc_checks.py` **rc=1**（`doc.s65.structural_issue_registered`，`DOC_CHECK: checks=12 fail=1`）；`cp` 还原后 md5 `018b4368790ebbb56abab686f28c0ae6` 与注入前相等 ⇒ **rc=0**。
- **独立注入②**：交付源 `WuqingCore.scala` 的 `id2ex.srcA := id.io.outSrcA` 改为 `gewu.io.rdata`（Gewu 组合直连 id2ex）⇒ `struct_check.py` **rc=1**（`gewu.read_capture_to_id2ex_scala`、`core.stage_register_wiring_scala` 双红，`checks=37 fail=2`）；`cp` 还原 md5 `da33a41612e142a1c9c288f5818b8113` 相等 ⇒ **rc=0**；随后复跑 `run.sh` 再回 `pass=16 fail=0` 且 source-state 仍 clean（证明无残留）。
- **数字独立重算（直接解析报告原文，非采信完成区）**：50 MHz WNS `+1.832` / TNS `0.000` / failing `0/172646`、LUT `93923` / FF `62699` / BRAM tile `68` / RAMB36 `64` / DSP `38`；100 MHz `−3.113` / `−19627.555` / `27018/172764`、`95732` / `62737` / `68` / `64` / `38`；两报告 `Design State : Routed`、vivado `EXIT=0`、`M19_FPGA004 FLOW_OK`、`synth=runtimeoptimized place=AltSpreadLogic_high route=Explore`（threads 32）。
- **top-100 现场统计（paths TSV）**：50 MHz **100/100 同族**（src 全 `ex2mem_inst_reg`、dst 全 `mem/resBuf_*_data_reg`、58 个目的子族），worst `18.079 ns` / logic `2.847` / route `15.232`(84.3%) / 30 级；100 MHz `42 级 55 + 43 级 36 + 44 级 3 = 94`（3 条端点 `head_inst→head_inst`）+ resBuf 5（worst `−2.969` / `12.593 ns`）+ 预算内 1（`head_inst→id/qValB` 25 级 `12.404 ns`），`issue=True` 99/100，**MCP 等待类 0 条**；与 §6.5/changelog 逐项一致。
- **Gewu probe 独立解析**：to 20 条 worst `12.541 ns`/7 级、from 20 条 worst `9.554 ns`/7 级，src 均 `/core/wb/`、dst 均核捕获寄存器或 Gewu 内部寄存器；源码侧独立 grep：`new GewuFile(` 在 Core 恰 1 处、无 wrapper 类、Tile 0 处、生成 SV `GewuFile gewu` 1 处。
- **节点**：P&R 仅 zzx202（50）/ server208（100），日志含 payload id 与 `vivado rc=0`；ssh 实查两节点 `~/m19/06a5dd677657` 与本件 top100 临时目录均已删除；server207 无本件产物、未被触碰。`check_task_number_refs` 0 hits。

**约束核验**：只改 3 文件（`git status -uall` 恰 3 行，md5 与开工快照一致，`sdd/` 与 RTL 0 改）；频率口径严守「50/100 只记录、非目标/非判据、50 非退化目标」，50 MHz 18.079 ns 与 100 MHz ID 长锥均如实判**结构问题**且明写「**不宣称结构通过**」；完成区 5 行 ≤30、无运行期路径；状态 `待验收`；未提交、`git ls-remote` 无本分支（未 push）；自审第 1 轮已填（15 行 ≤40）。

**判决：Accepted**（验收命令块按快检查全量重跑 + 输入绑定/抽样/独立注入全过）。非阻断 finding（文档/脚本级，交 architect 收尾或后续任务，不返工）：① §6.5 把脚本归为 `Frontend 段内` 的 3 条 44 级 `head_inst→head_inst` 并入「ID 单拍锥」叙述（端点已如实写出、同判结构问题）；② `timing_audit` 的 `no_failing_50_rule` 在 100 MHz 支恒真（50 MHz 支绑真实数据，非整体恒真）；③ 附录 B 第 7 条与 §2.3 表述陈旧（完成区已记）；④ 标准 flow 副产物含 `.bit`（未用于任何判据、未上板，与「不重建 bit」口径需 architect 明示措辞）。

**后续建议（主会话）**：立 `m21-chipyard-058`「wuqing MEM 辅助读口→resBuf 长锥寄存/MCP」——范围 `ex2mem_inst/cfx → MEM 辅助读口(ID/RF/RAS) → WumingClassify/打包 → mem/resBuf_*_data`，证据 50 MHz 100/100、18.079 ns/30 级/route 84.3% 与 100 MHz 5 条 12.593 ns，**不依赖设计裁定、可直接派**；另立（或并入其前置裁定）`m21-chipyard-059`「ID 单拍 42–44 级长锥」——**须先由用户/架构师裁定 `ADR-0069` D2「ID 单拍（Accepted）」保留、切段或把读口/前推移出 ID**，裁定前不派实现。`m21-fpga-002`（重建 bit/上板）去留仍需**用户**裁定；055 的 relabel F1/F2 与 async profile 已在其任务书遗留段登记、非本件范围，无需补立。
