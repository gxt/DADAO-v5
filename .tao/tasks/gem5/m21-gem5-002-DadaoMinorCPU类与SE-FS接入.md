# m21-gem5-002: DadaoMinorCPU 类 + SE/FS 配置接入

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-001`（Minor 的 LSQ 调 `initiateAcc`/`completeAcc`，必须先有真正两阶段）
**可并行分片**：否（同一 `components/gem5` 组件；与 `m21-gem5-001/003/004` 串行/stacked）
**预估**：3–4 h（粗估）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树）

## 背景

- `gem5-diff-vs-other-isas.md` **D07**：`src/arch/dadao/DadaoCPU.py` 只有 `DadaoAtomicSimpleCPU`，`DadaoTimingSimpleCPU` 写在 `configs/dadao/se.py` 里；RISC-V 的 `RiscvCPU.py` 有 `atomic/noncaching/timing/o3/minor` 全在 arch 目录。
- `se.py`/`fs.py` 的 `--cpu-type` 只有 `atomic/timing`。
- 用户裁定 4：gem5 Minor 的 timing 若 SE/FS 可复用，则两者都支持。
- `inst.hh` 目前只设 `IsLoad/IsStore/IsAtomic/IsInteger/IsFloating/IsInvalid/IsNonSpeculative`；Minor 前端/分支预测还需 `isControl`/`isMemRef`/`isUncondCtrl`/`isDirectCtrl`/`isIndirectCtrl` 等分类（D21 相关）。

## 范围

1. `src/arch/dadao/DadaoCPU.py` 新增 **三个 CPU 类**（按 atomic 现有模式）：**`DadaoMinorCPU`**（`BaseMinorCPU` + `DadaoCPU` 混入，SE 用 `DadaoMMU`）、**`DadaoFsMinorCPU`**（Tiny FS 用 `DadaoFsMMU`）、**`DadaoNodeMinorCPU`**（Vast FS 用 `DadaoNodeMMU`）——SE / Tiny FS / Vast FS 三套 MMU 各一，**不新建第二套 TLB**。
2. `configs/dadao/se.py` 的 `--cpu-type choices` 加 `minor`；`configs/dadao/fs.py` 的 `CPU_TYPES` 加 `minor`；**并补 `mem_mode='timing'` 与时序内存系统接线**——只加 `--cpu-type minor` 会因 `system.mem_mode = "minor"`（无此枚举）直接 fatal，必须显式设 `mem_mode='timing'` 并接 `NoncoherentXBar + SimpleMemory`（复用 SE timing 的 `read_memory_system` 与 `DadaoTimingSimpleCPU` 的内存接线）。
3. 核对/补齐 `DadaoInst` 的分类接口（`isControl`/`isMemRef`/`isUncondCtrl`/`isDirectCtrl`/`isIndirectCtrl` 等），供 Minor 前端与分支预测使用。

## 接口规范

- 输入：现有 `DadaoCPU.py` + `se.py` + `fs.py` + `inst.hh`（分类接口）+ `m21-gem5-001` 的两阶段 `StaticInst`。
- 输出：`DadaoMinorCPU`/`DadaoFsMinorCPU`/`DadaoNodeMinorCPU` 三个类 + `se.py`/`fs.py` 的 `minor` choices 与 `mem_mode='timing'` 接线 + 补全的分类接口。
- 约束：复用现有 MMU/TLB/profile，不新建配置；不改 `spec/`、`.tao/contracts/`、版本号。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `gem5 se.py --cpu-type minor` 构建并跑通一个 DADAO ELF（SE），退出码与 `atomic` 一致。
2. `gem5 fs.py --cpu-type minor --profile tiny` 跑通一个 Tiny 镜像（FS），退出码与 `atomic` 一致。
3. Vast：若可复用则同样跑通；否则明确「vast×minor 不在本期」的理由并披露（见待裁定 T2）。
4. **注入**：把 `minor` 从 choices 移除或把 CPU 类改回 timing ⇒ 构建失败/choices 报错；`cp`+md5 还原 ⇒ 回绿。
5. 分类接口核对：Minor 前端对 `isControl`/`isMemRef` 的假设与 DADAO 解码一致（定向例验证分支/跳转取指正确）。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树 apply/导出/构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：Minor 是否带分支预测器（`fetch2` 的 BP 参数）；建议初版关 BP、只验功能与结构时序（联动 `ADR-0068` D1）。
- **T2**：`vast×minor` 是否本期支持（`D17` 的「PTW 有语义、0 周期时序」折衷是否随 Minor 一并解决，还是首期只 Tiny）。用户裁定 1 说 wuqing 首期只 Tiny，但 gem5 Minor 的 SE/FS 复用是独立裁定 4，需明确 vast 是否含。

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
