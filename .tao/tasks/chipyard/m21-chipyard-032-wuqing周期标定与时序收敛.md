# m21-chipyard-032: wuqing 周期标定 + 50/100 MHz 时序收敛

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-031`（功能对拍通过，有实测数据）
**可并行分片**：否（`WuqingCore` 单写者；周期标定 + 时序切段耦合）
**预估**：8–12 h（无同类、粗估；周期标定 + 综合/布局时序实测）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 仿真 + 综合/布局）

## 背景

`docs/core-wuqing-microarch.md` §6 频率预算（50/100 MHz，切段沿用 M19 结论）、§7 同源表 S12–S18（周期上界）、§9 第 3 项（逐指令周期标定）；`docs/core-wuming-cycle-model.md §6`（回填规则）。本件把 wuqing 建起后标定周期、比对 Minor、做时序收敛。

## 范围

1. **周期标定**：用 `m21-chipyard-025` 的 trace producer 标定 S12–S18 各族拍数，与本册 §1.3 上界比对（差异 >2× 须在 §6 与任务书登记原因）。
2. **与 Minor 比值**：比值报告（每指令/每循环拍数比值与分布，不设阈值，`ADR-0068` D7）。
3. **50/100 MHz 时序收敛**：关键路径切段（ID 译码/操作数读、WB 写口 mux、入口）；`idSecondCycle`/`wbSecondCycle` 按实测决定；沿用 M19 结论（`qHead→memData` 主族、译码/写回/入口切段）。
4. **资源/时序实测**：LUT/FF/BRAM/DSP + WNS，对照 M19 基线（LUT 68551 / FF 37858 / BRAM36 64 / DSP 38）。

## 接口规范

- 输入：`docs/core-wuqing-microarch.md` §6/§7、`docs/core-wuming-cycle-model.md §6`、`m21-chipyard-025` trace producer、M19 时序结论（`m21-chipyard-023` 实测）。
- 输出：周期标定表 + 比值报告 + 时序收敛报告（WNS/资源）+ 切段点。
- 约束：周期数值来自实测，禁推断/设计值；比值不设阈值；不改 `spec/`、`contracts/`、`.tao/contracts/`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. S12–S18 各族周期标定（trace 实测），与 §1.3 上界比对；差异 >2× 登记原因。
2. 比值报告：wuqing 与 Minor 的 `numCycles` 比值（记录值，不设阈值），逐族列出。
3. 50 MHz 达标（WNS > 0）；100 MHz 冲（关键路径切段点 + 余量）。
4. 资源实测（LUT/FF/BRAM/DSP）与 M19 基线对照。
5. **注入**：把某族延迟改错（如 `mulLatency` 9→8）⇒ 周期标定断言 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/chipyard/patches/generators/dadao-wuqing/**` + `docs/core-wuqing-microarch.md`（回填标定值）+ 运行期证据（+ 本任务书）；私有 chipyard 树构建/综合，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：100 MHz 是否本件硬目标（保 50 冲 100），还是「50 达标、100 记录余量」——按 `ADR-0069` D4「保 50、冲 100」，50 硬达标、100 记录余量并给切段点。
- **T2**：周期标定若与 wuming 实测值（`docs/core-wuming-cycle-model.md`）不一致，是否回改 `docs/core-wuqing-microarch.md` §1.3 参数（同源表 S13–S17 会连带）——按 `core-wuming-cycle-model.md §6` 回填规则登记原因。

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
