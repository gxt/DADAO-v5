# m21-chipyard-027: wuqing generator 骨架 + 参数面 + 空流水线 elaborate

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-024`（wuqing 规格 `docs/core-wuqing-microarch.md`，已验证）；`ADR-0069`（D1–D5 Accepted）
**可并行分片**：否（`dadao-wuqing` generator 单写者；是后续 028–032 的基底）
**预估**：4–6 h（无同类、粗估；纯骨架 + 参数 + 空级寄存器，不写执行逻辑）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树）

## 背景

`docs/core-wuqing-microarch.md`（`m21-chipyard-024` 产出）已冻结：§1.2 流水线骨架（F1/F2/IBuf/ID/EX/MEM/WB 7 个级寄存器点）、§1.3 参数表、§3 差异清单 W1–W13。本件只搭**空骨架**：新建 `dadao-wuqing` generator、参数面、`WuqingTinyConfig`、空级寄存器 + 级间总线，让 `elaborate`/verilog 生成先通过。参考 `dadao-wuming` 的 generator/config 形态（`components/chipyard/patches/generators/dadao-wuming/**`、`generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch` 的 `WumingTinyConfig`），**只结构参考、不复制代码**。

## 范围

1. 新建 **`generators/dadao-wuqing/`**（in-tree 补丁树；根 `build.sbt` 为准，generator 内 `build.sbt` 只作文档；sbt 项目名 `wuqing`、scala 包 `wuqing`），`build.sbt` 依 `rocketchip` + `gewu`（`ADR-0053` D2 单向依赖）。
2. **参数面 `WuqingParams`**：按 §1.3 初值——`issueWidth=1`、`bpEnable=false`、`fetchBeats=8`、`beatBytes=8`、`sramLatency=4`、`xbarLatency=4`、`wbqDepth=4`、`rasDepth=63`、`mulLatency=9`、`divLatency=67`、`fpDivLatency=(32,61)`、`fmaLatency=13`、`cfxLatency=3`、`ldLatency=8`。
3. **空流水线 `WuqingCore`**：F1/F2/IBuf/ID/EX/MEM/WB 七个空级寄存器（`f1_ip`/`f2_inst`/`ib_head_*`/`id2ex_*`/`ex2mem_*`/`mem2wb_*`）+ 级间总线连通（无执行逻辑、无写口、无访存）。
4. **`WuqingTinyConfig`**：同构 `WumingTinyConfig`（Tiny 几何 `contracts/machine.yaml`：8 KiB BootROM + 256 KiB SRAM + 8 KiB hmon；Gewu 接入）。
5. `elaborate`/verilog 生成通过。

## 接口规范

- 输入：`docs/core-wuqing-microarch.md` §1.2/§1.3、`ADR-0053`（Gewu IO）、`ADR-0069` D2/D3、wuming generator/config 形态。
- 输出：`generators/dadao-wuqing/`（`WuqingParams.scala`、`WuqingCore.scala`、`WuqingTile.scala`、`build.sbt` 补丁）+ `DadaoConfigs.scala.patch` 增 `WuqingTinyConfig`。
- 约束：只结构参考 Rocket/wuming，不复制代码；不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. sbt 编译通过；`WuqingTinyConfig` `elaborate` + verilog 生成 **rc=0**（无时序违规、无 unresolved）。
2. 参数面与 §1.3 逐项一致（断言或门控：`issueWidth=1`、`bpEnable=false`、延迟/beat 各值）。
3. 空流水线 7 个级寄存器 + 级间总线存在且连通（elaborate 后 `check`/命名检查）。
4. **注入**：把参数改错（如 `issueWidth=2` 或 `sramLatency=5`）⇒ 参数断言 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/chipyard/patches/**`（`generators/dadao-wuqing/**` + `build.sbt.patch` + `DadaoConfigs.scala.patch`）（+ 本任务书）；私有 chipyard 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：参数表是否需要 `idSecondCycle`/`wbSecondCycle`（§6.2 预留的第二拍开关，初值 0）现在就声明为参数，还是 032 时序收敛时再加——建议现在声明（占位）、初值 0，避免后续改参数面。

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
