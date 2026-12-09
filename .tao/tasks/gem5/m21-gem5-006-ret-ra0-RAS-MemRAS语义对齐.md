# m21-gem5-006: `ret [ra0,0]` / RAS / MemRAS 语义对齐（gem5 vs wuming RTL）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-003`（Minor 功能对拍，验收中；003 合入并验证后再派本件）
**可并行分片**：否（同一 `components/gem5` 组件，共享 `inst.cc`/`exec/b5` 核心；与 `m21-gem5-005/007` 同组件单写者，串行/stacked）
**预估**：3–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + chipyard RTL 参照）

## 背景（003 证据）

`m21-gem5-003` 逐指令对拍在 `ret [ra0,0]` 场景（pos324）发现 gem5 与 wuming RTL 的 **RAS/MemRAS 语义不一致**：

- gem5：写 `ra0`（= `MRPTR`，MemRAS 指针）并**继续执行**；
- RTL：同指令**抛 `cfx3` 异常、`cause 0x800`** 进 monitor，pos324 之后控制流**全部不同**。

需查 `spec/SimRISC-00 §2.4`（`ra0` = RAS 状态、`RACNT`/`MRPTR`、RegRAS/MemRAS 划分）与 `spec/SimRISC-12`（`ret` 边界、`ret rd0,0` 语义）原文，确认哪一侧错：`ra0` 作 `ret` 的操作数/目的究竟合法还是非法，`ret` 的 RegRAS/MemRAS 回跳边界在哪里。

## 范围

1. 查 `spec/SimRISC-00 §2.4`（RAS 硬件栈、`ra0` 结构、RegRAS vs MemRAS）+ `spec/SimRISC-12`（`ret`）原文，确定：① `ra0`（`MRPTR`）作 `ret` 操作数/目的的合法性；② `ret [ra0,0]` 的正确语义（续跑 vs 抛异常）。
2. 以 **spec + IDL 为语义 golden**，wuming RTL 为参考实现；判定 **gem5 还是 RTL 需改**，给出 trace diff + spec 引用证据。
3. 修 gem5（`inst.cc`/`exec/b5` 的 RAS/`ret` 语义），或明确 RTL 错并另立 chipyard 任务。
4. 改后 `m21-gem5-003` 的 `ret [ra0,0]` 对拍应 PASS；或明确登记有意偏离（需用户确认）。

## 接口规范

- 输入：`spec/SimRISC-00 §2.4`、`spec/SimRISC-12`、`idl/docs/trace-format.md`、`m21-gem5-003` 的对拍证据（pos324）。
- 输出：语义判定结论（哪侧错）+ 修复 + 003 对拍回归证据。
- 约束：不改 `spec/`、`.tao/contracts/`、版本号；语义 golden = spec/IDL。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 逐条溯源 `spec/SimRISC-00 §2.4` + `spec/SimRISC-12` 原文，明确 `ra0`/`MRPTR`/RegRAS/MemRAS/`ret` 边界语义。
2. 判定结论有证据：trace diff（pos324 前后 gem5 vs RTL 的写回集合/异常对象）+ spec 引用。
3. 修复后 003 的 `ret [ra0,0]` 对拍 PASS（pos324 后控制流一致），或明确登记有意偏离（需用户确认）。
4. **注入**：把修复回退（如恢复 gem5 写 `ra0` 续跑）⇒ 003 对拍 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树 apply/导出/构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若 `spec/SimRISC-00/12` 未明确 `ra0` 作 `ret` 操作数的合法性（写 `MRPTR` 是覆盖 RAS 状态还是应抛异常），需用户裁定。
- **T2**：若判定 RTL 错（抛 `cfx3 cause 0x800` 是 RTL 误判），本件不直接改 `components/chipyard/**`，另立 chipyard follow-up。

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
