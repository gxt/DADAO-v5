# m21-gem5-005: 多元素 `ldm/stm` 的 CFXMEM 语义对齐（gem5 vs wuming RTL）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-003`（Minor 功能对拍，验收中；003 合入并验证后再派本件）
**可并行分片**：否（同一 `components/gem5` 组件，共享 `inst.cc`/`exec/b1` 核心；与 `m21-gem5-006/007` 按根因独立但同组件单写者，串行/stacked）
**预估**：3–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + chipyard RTL 参照）

## 背景（003 证据）

`m21-gem5-003` 逐指令对拍在 `ldm`/`stm` 越界（guard 边界）场景下发现 gem5 与 wuming RTL 的 **CFXMEM 语义不一致**：

- gem5：**逐元素先写回**（先写 `elem0`），随后在 guard `0x…40000` 处报错；
- RTL：**整段预检**，`exc.info` = 基址 `0x…3fff8`（不是触发元素地址）；
- 记录位置：`ldm` pos704、`stm` pos886。

`DADAO-12 §精确异常 / 多元素内存指令例外` 已确认 `ldm.*`/`stm.*` **允许部分生效**、`excp_cause_ip` 仍指该指令、异常原因码与触发元素一致；但 `exc.info`（`excp_cause_info`）取值（基址 vs 触发元素地址）与**预检顺序**（整段预检 vs 逐元素推进）需按 `spec/SimRISC-01` 原文核对——003 只报了现象，未定哪侧错。

## 范围

1. 查 `spec/SimRISC-01`（`ldm`/`stm`）+ `DADAO-12`（多元素访存异常、`excp_cause_info` 字段）原文，确定 `ldm/stm` 越界时的：① `excp_cause_info` 语义（基址 / 触发元素地址 / 其它）；② 预检顺序（整段预检 vs 逐元素部分生效）。
2. 以 **spec + IDL 为语义 golden**，wuming RTL 为参考实现；判定 **gem5 还是 RTL 需改**，给出 trace diff + spec 引用证据。
3. 修 gem5（`inst.cc`/`exec/b1` 的 `ldm/stm` 异常投影与写回时序），或明确 RTL 错并另立 chipyard 任务。
4. 改后 `m21-gem5-003` 的 `ldm`/`stm` 对拍应 PASS；或**明确登记有意偏离**（需用户确认），不静默改。

## 接口规范

- 输入：`spec/SimRISC-01`、`DADAO-12`、`idl/docs/trace-format.md`（`exc` 字段 `cfx/cause/ip/info`）、`m21-gem5-003` 的对拍证据（pos704/886）。
- 输出：语义判定结论（哪侧错）+ 修复 + 003 对拍回归证据。
- 约束：不改 `spec/`、`.tao/contracts/`、版本号；语义 golden = spec/IDL，不从实现反推。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 逐条溯源 `spec/SimRISC-01` + `DADAO-12` 原文，明确 `ldm/stm` 越界时的 `excp_cause_info` 语义与预检顺序。
2. 判定结论有证据：trace diff（gem5 vs RTL 的 `exc` 字段逐字段）+ spec 引用，不凭猜测。
3. 修复后 003 的 `ldm`（pos704）/`stm`（pos886）对拍 PASS，或明确登记有意偏离（需用户确认）。
4. **注入**：把修复回退成错误语义（如把 `info` 改回错误值 / 改回逐元素写回）⇒ 003 对拍 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树 apply/导出/构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若 `spec/SimRISC-01` 未规定 `ldm/stm` 越界的 `excp_cause_info` 取值与预检顺序，需用户裁定「整段预检（无部分生效）」vs「逐元素部分生效」（`DADAO-12` 允许部分生效但未强制 `info` 语义）。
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
