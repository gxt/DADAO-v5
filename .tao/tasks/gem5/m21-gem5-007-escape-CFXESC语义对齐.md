# m21-gem5-007: `escape` 的 CFXESC 语义对齐（gem5 vs wuming RTL）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-003`（Minor 功能对拍，验收中；003 合入并验证后再派本件）
**可并行分片**：否（同一 `components/gem5` 组件，共享 `inst.cc`/`exec/b6` 核心；与 `m21-gem5-005/006` 同组件单写者，串行/stacked）
**预估**：3–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
