# m21-gem5-007: `escape` 的 CFXESC 语义对齐（gem5 vs wuming RTL）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-003`（Minor 功能对拍，验收中；003 合入并验证后再派本件）
**可并行分片**：否（同一 `components/gem5` 组件，共享 `inst.cc`/`exec/b6` 核心；与 `m21-gem5-005/006` 同组件单写者，串行/stacked）
**预估**：3–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + chipyard RTL 参照）

## 背景（003 证据）

`m21-gem5-003` 逐指令对拍在 `escape_ciii_cfx` 场景发现 gem5 与 wuming RTL 的 **CFXESC 异常投影不一致**：

- gem5：两条 `escape_ciii_cfx` 记录（pos370 / pos478）`exc=null`；
- RTL：同两条记录 `exc={cfx:63, cause:0x8, …}`（`cfx63 power`、异常原因码 0x8），其余字段全同。

需查 `spec/DADAO-12`「异常退出流程」/`ADR-0061`（异步源索引与掩码归属）/`ADR-0065`（入口掩码与 cfx 帧布局）关于 `escape` 非法/CFXESC 的判据，确认哪一侧错：`escape` 的 `exc` 异常对象该不该投影（gem5 漏投影 vs RTL 误投影）。

注意：003 的**第三条**差异是 semihost `trap`，已由 `idl/docs/trace-format.md §3` E3 豁免，**不是本任务**；本件只处理 `escape` 的 CFXESC。

## 范围

1. 查 `spec/DADAO-12`（异常退出流程 / `escape` 目标/帧错误）+ `ADR-0061` + `ADR-0065` 原文，确定 `escape` 触发 CFXESC（帧错误/目标错误）时的异常对象投影判据。
2. 以 **spec + IDL 为语义 golden**，wuming RTL 为参考实现；判定 **gem5 还是 RTL 需改**，给出 trace diff + spec 引用证据。
3. 修 gem5 的 `escape` 异常投影（`inst.cc`/`exec/b6` 的 `escapeFrom`/CFXESC 路径），或明确 RTL 错并另立 chipyard 任务。
4. 改后 `m21-gem5-003` 的 `escape` 对拍应 PASS；或明确登记有意偏离（需用户确认）。

## 接口规范

- 输入：`spec/DADAO-12`、`ADR-0061`、`ADR-0065`、`idl/docs/trace-format.md`（`exc` 字段）、`m21-gem5-003` 的对拍证据（pos370/478）。
- 输出：语义判定结论（哪侧错）+ 修复 + 003 对拍回归证据。
- 约束：不改 `spec/`、`.tao/contracts/`、版本号；语义 golden = spec/IDL。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 逐条溯源 `spec/DADAO-12` + `ADR-0061` + `ADR-0065` 原文，明确 `escape` CFXESC 的异常对象投影判据。
2. 判定结论有证据：trace diff（pos370/478 的 `exc` 字段逐字段）+ spec 引用。
3. 修复后 003 的 `escape` 对拍 PASS（`exc` 字段与 golden 一致），或明确登记有意偏离（需用户确认）。
4. **注入**：把修复回退（如恢复 gem5 `exc=null`）⇒ 003 对拍 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树 apply/导出/构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若 `spec/DADAO-12`/`ADR-0061/0065` 未明确 `escape` 非法时 `exc` 异常对象（`cfx`/`cause`/`ip`/`info`）的取值口径，需用户裁定「gem5 漏投影」vs「RTL 误投影」。
- **T2**：若判定 RTL 错，本件不直接改 `components/chipyard/**`，另立 chipyard follow-up。

## 完成区

**测试结果**：运行期证据目录内 `run.sh --inject` **rc=0**：默认段 PASS；注入段 `exc-match` 恰 2 处 FAIL（pos370/478 `gem5_exc=null` vs IDL `cfx63/cause0x8`）；`cp`+md5 还原（md5 `9d18f981…`）后重建回绿。
**修改文件**：`components/gem5/patches/src/arch/dadao/{isa.hh,isa.cc}.patch`；本任务书。
**验收结果**：
- 判定：**gem5 漏投影，RTL/IDL 正确**。`spec/DADAO-12 §5.1/§5.2`：`CFXESC` 目标是**当前 cfx**（不属于 monitor 路由）；`§3.5` 把 cause 写入该 cfx 的 `cg4`。IDL `_op_escape`→`Fault("CfxEsc")`→`take_exception` 落到 `self.cfx_code`（本用例 = power 63）；RTL 同值。
- trace diff（pos 自应用入口 `0x…2000` 起、与 IDL 对齐）：pos370 `0x…2a9c` `escape cfx_hmon`（当前 power）修前 `exc=null`、修后 `{cfx:63,cause:0x8,ip:0x…2a9c,info:0x7e0c0000}`；pos478 `0x…2d58` `escape cfx_power`（目标 cfx=6 未实现）修前 null、修后 `{cfx:63,cause:0x8,ip:0x…2d58,info:0x7efc0000}`；与 IDL/RTL 全同。
- 根因：`ISA::fieldTraceTinyExc` 只快照 hmon 的 `trapNum`/`excpSyncNum`，而 CFXESC 落在当前 cfx（power）帧 ⇒ 计数器看错对象。改为快照**全部已实现 Tiny cfx**（`tinyTraceCfx`=hmon/power，`static_assert` 护长度），按计数增长的那个返回其 cfxha 与 cg4 字段。引擎行为本就正确（`tinyEscape` 已 raise CFXESC 到 `s.cfxCode`），未改 `escape` 语义/exec 核心。
- 回归：`compare` 覆盖前缀 `[0,479)` 的 `pc` 对齐 + `exc` 全等（含 pos86 trap）；`check-patch-tree`（私有源树）rc=0（489 patches）、`check-index-blobs` rc=0。
**新发现/坑**：① 计数增量投影必须覆盖**所有**可能承接异常的 cfx（Tiny=hmon+power），只盯 hmon 会把 power-target CFXESC 静默成 null；② scons 增量须沿用 `build_gem5.py` 的 ccache wrapper，直接 `scons` 因 CC/CXX 变化全量重编；③ 注入需保持 watch 数组长度 2（`{hmon,hmon}`）才不触发 `static_assert`。
**遗留问题**：无（003 的 escape 两处分歧已修；`ldm/stm` 由 `m21-chipyard-026` 跟进，非本件；`T1` 由 spec+IDL 定案，`T2` 不适用）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 只快照 hmon ⇒ power-target CFXESC 投影为 null | ✅已修 | `fieldTraceBegin/TinyExc` 遍历 `tinyTraceCfx`（hmon/power），按实际增长帧返回其 cfxha 与 cg4 | `run.sh` pos370/478 修后 `cfx63/cause0x8`；注入 `{hmon,hmon}` 回到 null 且 FAIL |
| header 数组长度 2 与 watch 列表可能漂移 | ✅已修 | `static_assert(std::size(tinyTraceCfx)==2, …)` | 构建 rc=0；注入为 2 元素可编译 |
| 注入改成单元素会触发 static_assert、构建失败 | ✅已修 | 注入 sed 改为 `{TinyCfxhaHmon, TinyCfxhaHmon}`（保持 2 元素、只重复 hmon） | `run-inj` build rc=0，comparator FAIL |
| 注入中途失败/中断会留下已注入源码 | ✅已修 | `inject_src` 置 `BACKUP_ACTIVE` + `trap restore_if_needed EXIT INT TERM`；注入段 build/trace 失败先 `restore_src` | 首次失败实跑后手工 cp+md5 复原；脚本路径已加保底 |
| 证据脚本直接 `scons` 会全量重编 | ✅已修 | `build_gem5()` 改调 `tools/gem5/build_gem5.py`（ccache wrapper） | 注入/还原两段增量构建均 rc=0 |

#### 第 1 轮 reviewer 验收

**重跑记录（全部本人在仓库根、相对路径执行）**
1. 运行期证据目录内 `run.sh --inject` → **EXIT=0**：`align-prefix mismatches=0`、`idl-golden-370/478 rc=0`、默认段 `exc-match mismatches=0 rc=0`、`RESULT: PASS (default phase)`；注入 `before=9d18f981… after=a2cd2690… rc=0`、`build-run-inj rc=0`、`exc-match mismatches=2 rc=1`，FAIL 恰为 `pos=370 gem5_exc=null idl_exc={"cfx":63,"cause":"0x8","ip":"0x…2a9c","info":"0x…7e0c0000"}` 与 `pos=478 … "0x…2d58" … "0x…7efc0000"`；`restore-md5 9d18f981… = 9d18f981… rc=0`、`build-run-restore rc=0`、`exc-match mismatches=0 rc=0`、`RESULT: PASS (revert=>FAIL, cp+md5 restore=>PASS)`。注入段用独立 phase 目录（`run-inj`/`run-restore`，与默认 `run` 分离，ISS-m20-161）。
2. **独立反例注入（本人改被测产物，不走 engineer 脚本的注入分支）**：把 `fieldTraceTinyExc` 守卫改恒假（私有源树 `isa.cc` md5 `9d18f981…`→`2a5e86fc…`）后跑同一 `run.sh` 默认段 → **EXIT=1**、`exc-match mismatches=3 rc=1`，FAIL = pos86 `{cfx:3,cause:0x1,ip:0x…21c8,info:0x…7f0c0000}` + pos370/478（断言非恒真，且 hmon trap 同在覆盖内）；`cp`+md5 还原复归 `9d18f981…`（`grep` 注入痕迹 0 命中）后重跑 → **EXIT=0**、`mismatches=0`。
3. 主工作树执行同一脚本 → `run.sh: refusing to run in the main worktree` **rc=2**（ISS-left-019）；`bash -n run.sh` rc=0；脚本内无 `git checkout/restore/stash/reset`、无出树 `cd`。
4. 门控：`make check-patch-tree DADAO_SOURCE_ROOT=<私有 gem5 源树>` **rc=0**（`12 patch set(s), 489 patches OK`，gem5 段 113 个补丁走满 ⑥⑨ 断言）；默认共享树口径 4 problem 的根因是共享源树尚未含本件改动（其 `isa.cc` 无 `tinyTraceCfx`），属合入前状态、非本件缺陷；`check-index-blobs` rc=0（`365 new-file patch(es) OK`）、`check-knowledge-refs` rc=0、`check-tasks` rc=0（报告型，漏收尾 1 = 本件待验收）。
5. 快照对账：验收前后 `git status --porcelain -uall` 均恰为本件 3 文件、3 个 md5 逐项相同（`8951c897…` / `46633ef5…` / `0f08bf32…`）；私有源树 `isa.cc` 复归 `9d18f981…`、其 `git status` 干净。

**语义/代码核验**：`DADAO-12 §5.1`（`cfxha` 非当前 ⇒ 当前 cfx 的 CFXESC；出口意图目标 cfx 未实现 ⇒ CFXESC）、`§5.2(一)` 路由表「`escape` 帧错误或目标错误 → 当前核芯功能扩展（不属于 monitor 路由）」、`§5.2(三)1` 与伪码 `temp_cfx_code <= inner_cfx_code`、`§4.1` cause_info 表「CFXESC = 指令编码」⇒ golden `{cfx:63, cause:0x8, ip, info=指令字}`；`0x7e0c0000`/`0x7efc0000` 解码恰为 `escape cfx_hmon`(cfxha=3)/`escape cfx_power`(cfxha=63)，与 gem5 `tinyEscape`、IDL `_op_escape`→`escape()`→`take_exception(self.cfx_code)` 两侧同值。RTL 同值取自 `m21-gem5-003` 第 2 轮 reviewer 逐字段实测记录（跨任务既有证据，本件采信）。ADR-0061/0065 只约束异步源与入口掩码/帧布局，不改此判据。代码：`tinyTraceCfx={hmon,power}` = IDL `IMPLEMENTED_CFX={3,63}` 全集（Tiny 恒 hypv、只可能落 hmon 或 power），`static_assert` 护数组长度；改动仅 `isa.cc/isa.hh` 的 trace 快照与投影，`tinyEscape` 引擎 raise、`ldm/stm`、`ret` 路径未触碰（`inst.cc.patch` 等 0 改动）。非空口径：前缀 `[0,479)` 两侧各恰 3 条非 null `exc`（pos86/370/478）逐字段全等，`align-prefix` 由脚本现场统计（不写死），pos86 trap 确在覆盖内。

**约束核验**：只改 3 文件（2 patch + 本任务书）；`spec/`、`contracts/`、`.tao/contracts/`、`manifests`/`series` 0 改动；完成区 11 行正文（含标题 12）、第 1 轮自审 9 行正文（含标题 10），均远低于 30/40 上限；任务书与证据脚本对四类禁路径（工作树引用、系统临时、家目录、宿主绝对路径）grep 0 命中；无临时残留（注入标记已清、备份只在审查者临时副本）。

**非阻断 finding（F1，文档级，交 architect 收尾改）**：`static_assert(std::size(tinyTraceCfx) == 2, "…must match tinyTraceCfx")` 断的是字面量 2 而非 `std::array<int,2>` 的真实长度——越界已被挡住（`tinyTraceCfx` >2 即红），但两侧同改 3 时该断言误报、`isa.hh` 单方面加长则静默不校验；建议改断 `std::tuple_size<decltype(FieldTraceState::tinySnapIdx)>::value`。不改行为，不阻断。

**follow-up（非本件缺陷）**：① `m21-gem5-003` 完成区/遗留③仍把 escape 记为 KNOWN-DIFF，本件合入后需由 architect 收尾更新（003 的运行期证据目录已不在，其脚本本轮不可重跑；26 例全量对拍建议在合入后的 L2 `check-modules` 复跑一次）；② 共享源树的 4 problem 由合并动作消解，合入前不应据此判红；③ T1/T2 已由 spec+IDL 定案、不适用，无需用户裁定。

**判决：Accepted** —— 验收命令块（`run.sh --inject` EXIT=0、注入段恰 2 处 FAIL、`cp`+md5 还原回绿、本人独立注入 FAIL→还原回绿、主工作树 rc=2、私有树 `check-patch-tree` 489/0 与 `check-index-blobs`/`check-knowledge-refs`/`check-tasks` rc=0、快照逐项相同）全部在我自己的重跑下复现；F1 为文档级，不触阻断面（代码行为/门控退出码/断言语义/spec 语义四类均一致）。
