# m21-chipyard-025: wuming RTL 逐指令 trace producer（golden 侧，字段级 `pc/insn/id/dst/val/exc`）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：无（可立即派；可先与 IDL/QEMU producer 交叉验证）
**可并行分片**：否（单一 `WumingCore.scala` 单写者）
**预估**：4–6 h（无同类、粗估；扩展现有 printf 观测 + 补 `val` 读通路）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 仿真）

## 背景

- `idl/docs/trace-format.md` 定义逐指令 trace 字段 `pc/insn/id/dst/val/exc`（`cycle` 只报告不参与功能比对）；**生产者只有 IDL 与 QEMU**。`golden = wuming RTL`，Minor 与 wuqing 对拍都缺 RTL 侧字段级 trace。
- **RTL 现状（盘上事实）**：`WumingCore.scala.patch` 已有 printf 观测，但**缺字段级投影**：
  - `:3393 exec` printf → `pc`（ip）+ `insn`（inst 字）✅；
  - `:3449 wb-apply` printf → 目的寄存器名 `rd/rb/rf/ra` 的 en/idx + `fcsr/ra0/rasop`（= **`dst` 的名字**）✅，但**无写回值**；
  - `:2208 excp` printf → cause/cause_ip/info/vector（= **`exc` 对象**）✅；
  - **缺 `val`（写回值）与 `id`（由 inst 经 `contracts/opcodes.yaml` 译码的契约 id）字段级投影**。
- **关键难点：`同值写回不列出` 需要旧值**。`idl/docs/trace-format.md §1` 要求 `dst`/`val` 只列**值发生变化的**寄存器；判断「是否变化」需要写回前的旧值，而盘上 `WumingCore` 无现成「写回前读回 RF」通路。

## 范围

1. 扩展 `WumingCore.scala` 观测，产出字段级 trace：`pc`/`insn`（已有）、`id`（inst 经 `contracts/opcodes.yaml` 译码，或复用现有 decode 结果）、`dst`/`val`（写回寄存器名 + 值，**只列值变化的**）、`exc`（已有 excp printf 投影）。
2. **补「写回前旧值」读通路**，二选一并写明影响：
   - **方案 A：仿真专用影子 RF**（只 `+verbose`/trace 使能时综合，不占功能路径时序；BRAM/LUT 开销按影子 RF 深度估算，对照 M19 资源基线 LUT 68551/FF 37858/BRAM36 64/DSP 38）；
   - **方案 B：复用读口 mux**（借现有 RF 读口在写回同拍读出旧值，需确认 RF 端口余量，不新增存储但可能影响读口时序）。
   - 首选 A（仿真专用、不侵入功能路径），并在完成区给出资源增量实测。
3. 与 IDL/QEMU producer 交叉验证：同一镜像在 RTL/IDL/QEMU 三侧的 trace 字段语义对齐（`rb0`/`rd0` 不列、写回集合口径、异常对象）。

## 接口规范

- 输入：`idl/docs/trace-format.md`；`WumingCore.scala` 现有 printf 观测；`contracts/opcodes.yaml`（`id` 译码）。
- 输出：RTL 侧字段级 trace（JSONL，字段与 `idl/docs/trace-format.md` 一致）+ 与 IDL/QEMU producer 的交叉验证报告。
- 约束：不改既有 `exec`/`wb-apply`/`excp` printf 语义（其它任务的周期测量依赖它们）；新增 trace 通道用独立开关（如 `+trace-field`）；不改 `spec/`、`contracts/`、版本号。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. RTL 侧 trace 字段与 `idl/docs/trace-format.md` 逐字段一致（自检：`rb0`/`rd0` 不列、写回集合、异常对象、`id` 由同一张 `contracts/opcodes.yaml` 译码）。
2. **`dst`/`val` 只列值变化的**：定向例（写回同值/异值的寄存器）验证「同值不列、异值列」，双侧 dump 写回前后实际值（禁同源自比、禁恒真）。
3. 与 IDL/QEMU producer 交叉验证：同一镜像三侧 trace 的 `pc/insn/id/dst/val/exc` 逐字段对齐（≥5 例）。
4. 既有周期测量不回归：`exec`/`wb-apply`/`excp` printf 输出逐字不变（`m21-chipyard-001..023` 的周期测量依赖）。
5. **注入**：把 `val` 字段改成恒写（或把「同值不列」改成「恒列」）⇒ 交叉验证/自检 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/chipyard/patches/**`（`WumingCore.scala` 观测 + 可能的影子 RF）（+ 本任务书）；私有 chipyard 树构建仿真，共享树只读；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：影子 RF（方案 A）vs 读口 mux（方案 B）的取舍——由资源增量实测与读口时序决定；若 A 的资源增量超预算（BRAM 紧张），退 B 并披露时序影响。
- **T2**：`id` 译码在 RTL 侧用现有 decode 结果（`WumingDecoder` 已产出的 id）还是离线由 inst 经 `contracts/opcodes.yaml` 译码（避免在 RTL 里再摆一张表）。建议离线译码（trace 后处理），不在 RTL 内译 `id`。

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
