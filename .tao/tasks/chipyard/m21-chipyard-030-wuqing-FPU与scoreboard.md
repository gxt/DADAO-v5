# m21-chipyard-030: wuqing FPU + 多周期 scoreboard

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-029`（EX/MEM/WB 骨架）
**可并行分片**：否（`WuqingCore` 单写者；scoreboard 与 EX 发射接口耦合）
**预估**：16–24 h（粗估；FP 单元 + scoreboard 发射-完成握手）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树）

## 背景

`docs/core-wuqing-microarch.md` §5.3 定义 scoreboard；§3 差异 W10（多周期单元集合：整数乘 5 级 DSP48、除/取余迭代移位减、FP 除/开方 `fpSlow`、FP 加减乘/FMA/转换）、W11（首期含 FPU，`rf` 组 + FP 运算单元，FMA 三源第三拍读）；§1.3 延迟初值（`mulLatency=9`/`divLatency=67`/`fpDivLatency=32/61`/`fmaLatency=13`）。参考 wuming `WumingMul`/`WumingDiv`/`WumingFP`/`fpSlow` 的完成握手形态（`components/chipyard/patches/generators/dadao-wuming/**`），**只结构参考、不复制代码**。

## 范围

1. **多周期单元**：整数乘（5 级 DSP48）、除/取余（迭代移位减，按位宽 11/19/35/67）、FP 加减乘/转换/缩放（`mulLatency`/`fmaLatency` 等）、`fpSlow`（FP 除/开方，rounder `split=2`）。
2. **scoreboard**：`sb_busy[grp][idx]` 位表（`sbEntries=wbqDepth`），**替换 028 的 busy 恒 0 桩、端口签名不变**（ID 读口查询接口不动）、命中且不可前推 ⇒ `id_stall`；单元按发射顺序占用，完成入 `wbq` 释放目的；后续独立指令继续流过 EX。
3. **`rf` 组 + FP 运算单元**：FMA 三源（`rf` 2R1W ⇒ 第三源 ID 第二拍读）、`rf0` 双身份（qNaN 源 / FCSR 状态）。
4. 延迟按 §1.3 标定（指令级延迟取 wuming 实测值，不重测）。

## 接口规范

- 输入：`docs/core-wuqing-microarch.md` §5.3/§3 W10/W11/§1.3、`docs/core-wuming-cycle-model.md §3/§5`（07 册 FP 与乘除实测值）、`spec/SimRISC-07`、wuming `WumingMul/Div/FP/fpSlow`。
- 输出：`generators/dadao-wuqing/src/main/scala/wuqing/{Fpu.scala,Scoreboard.scala}.patch`（或等价拆分）。
- 约束：只结构参考 wuming，不复制代码；不改 `spec/`、`contracts/`、`.tao/contracts/`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 各多周期单元功能正确（mul/div/rem/fp/fpSlow，对照 `idl/*.idl` / `contracts/opcodes.yaml` 语义）。
2. scoreboard 正确：依赖指令在 ID 停等（不重放不投机）、独立指令继续流过（吞吐收益）；替换 028 桩后端口签名不变（028 的 ID 读口查询接口不改）。
3. 延迟与 §1.3 一致（trace 标定或参数断言：`mulLatency`/`divLatency`/`fpDivLatency`/`fmaLatency` 按 027 参数面取值、不硬编码）。
4. FMA 三源第三拍读、`rf0` 双身份正确。
5. 验收引用 `m21-chipyard-027` 的 `WuqingTinyConfig` Verilator harness；断言固化在运行期证据目录 `run.sh`（现场计数、主工作树拒绝 rc=2、注入段）。
6. **注入**：把某单元延迟改错 / scoreboard 清 busy 过早 ⇒ 断言 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/chipyard/{patches/**,series,changelog.md}`（+ 本任务书）；新增/修改补丁必须登记 `components/chipyard/series`、追加 `components/chipyard/changelog.md`；私有 chipyard 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：FP 单元的「完成即写回」改为「完成入 `wbq` + 写口仲裁」（§5.3），是否与整数多周期单元（`mul`/`div`）共用一个 scoreboard 位表，还是分表——建议共用一张 `sb_busy[grp][idx]`，避免两套仲裁。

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
