# m21-chipyard-031: wuqing 功能对拍（wuming RTL golden / Minor 结构时序）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-030`（完整核能跑）+ `m21-chipyard-025`（RTL trace producer）+ `m21-gem5-003`（Minor 对拍口径）
**可并行分片**：否（对拍消费 025 的 trace producer；用例跑批可节点并行但实现串行）
**预估**：16–24 h（粗估；先 01 册再 275 全量 + 逐字段比对）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 仿真；RTL golden 由 wuming 提供）

## 背景

`m21-gem5-003` 已建立「逐指令 trace 对拍」口径（`idl/docs/trace-format.md`，字段 `pc/insn/id/dst/val/exc`）；`m21-chipyard-025` 已提供 wuming RTL 侧字段级 trace producer。本件把 wuqing 核接到同一对拍框架：先 01-load-store 定向，再全 275 inst，与 **wuming RTL（golden）** 逐字段比对，与 **Minor（结构时序参考）** 对照。

## 范围

1. 先 `01-load-store`（`ld/st/ldm/stm` 全族）定向对拍，再全 **275 全量镜像**（= **272 opcode 镜像** + 3 个非 opcode 链例，口径统一）。
2. 签名槽 + 退出码（复用 `tests/ee-tiny/run_inst_tiny.py` chipyard 腿）+ 逐指令 trace（`m21-chipyard-025` producer 或等价）。
3. 与 **wuming RTL golden** 逐字段比对（`pc/insn/id/dst/val/exc`）；与 **Minor** 结构时序对照（比值，不设阈值）。
4. 失败能定位到指令序号/字段。

## 接口规范

- 输入：`idl/docs/trace-format.md`、`m21-chipyard-025` 的 RTL trace producer、`tests/inst/**` 275 镜像、`tests/ee-tiny/run_inst_tiny.py`。
- 输出：wuqing 对拍报告（签名槽 + 逐指令 trace + 比值）+ 失败清单。
- 约束：不改既有字段语义；golden = wuming RTL；不改 `spec/`、`contracts/`、`.tao/contracts/`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `01-load-store` 全族 PASS（签名槽 + 退出码）。
2. 全 **275 全量镜像（272 opcode 镜像 + 3 非 opcode 链例）** 跑通（签名槽逐槽全等 + 退出码）。
3. 逐指令 trace 与 wuming RTL golden 逐字段一致（**N=40 例**，覆盖整数/访存/控制/异常/FP 五族）。
4. 与 Minor 结构时序对照：比值报告（记录值，不设阈值）。
5. 失败能定位到指令序号/字段（`seq` 定位 + 字段 diff）。
6. 断言固化在运行期证据目录 `run.sh`（现场计数、主工作树拒绝 rc=2、注入段）。
7. **注入**：故意错一字段（`dst` 排序/`val` 值）⇒ 比对 FAIL 且能定位；`cp`+md5 还原 ⇒ 回绿。禁同源自比、禁恒真。

## 约束

只改 `components/chipyard/{patches/**,series,changelog.md}`（对拍暴露的缺陷修复；新增/修改补丁必须登记 series、追加 changelog）+ 运行期证据（+ 本任务书）；私有 chipyard 树构建仿真，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

> **回归口径**：本链（027–032）**不进 L1/L2**；031 的「签名槽 + 逐指令 trace」证据即 wuqing 的**回归基线**（本件产出，032 复跑）。

## 待裁定

- **T1**：≥N 例的选例口径——**N 定死为 40 例**（覆盖整数/访存/控制/异常/FP 五族）；复用 `tests/inst/**` 272 opcode 镜像作基础选例（全量 275 = 272 opcode + 3 非 opcode 链例）。
- **T2**：`exc` 异常对象在 wuqing 侧的投影（与 025 的 wuming 投影对齐），需对表 `cfx`/`cause`/`ip`/`info`。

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
