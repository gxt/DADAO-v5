# m24-infra-015: MEMORY 入口页整理与平台承载更新

**模块**：infra
**项目里程碑**：M24
**依赖**：无（可并行；不改 `docs/core-*`，该处陈旧内容由 `m24-chipyard-005` 处理）
**可并行分片**：否（单文件 `.tao/knowledge/MEMORY.md`）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-18 要求整理 `.tao/knowledge/MEMORY.md`：① `当前交接` 中已过期/需处理的交接项要核实、该建任务修复的建任务并修复、无法确定项放 `discussing.md`；不能把过期快照/队列/基线红留在入口页；② `入口指针` 不再逐里程碑列归档条目，归档统一放最后 `历史与归档`，且不写任何 `M<nn>` 或任务名；③ `机型 × 平台承载方式` 补全 gem5 `AtomicSimpleCPU` 与 `MinorCPU`、chipyard 的 `wuqing`、以及 FPGA 板 `Genesys2`。

现场核查（用户提醒后）：
- `当前交接` 含大量历史快照/过期队列（已归档里程碑列表、`known baseline red`、旧 issue 记账、旧队列、旧环境 hash）且与现状不符；`ISS-left-003`/`check_power_rtl` 已由归档任务收口，`docs/core-implementation-tiers.md` 的「gem5 只有 Atomic、wuqing 无 RTL」陈旧内容已在 `m24-chipyard-005` 范围；无其它待建任务的未决 bug；无需要放 `discussing.md` 的不确定项（如核对中发现不确定项再登记）。
- 入口指针重复列 M11–M23 归档行、夹带任务号/里程碑号；平台表缺 `gem5` 两种 CPU、`wuqing`、`Genesys2`。
- 平台事实真源：`sdd/data/machine.yaml`、`sim/gem5/README.md`/`configs/dadao/{fs,se}.py`、`hdl/chipyard/README.md`/`WumingConfigs.scala`/`WuqingConfigs.scala`、`hdl/board-genesys2/`。

## 目标 / 范围

只改 `.tao/knowledge/MEMORY.md`（+ 本任务书；运行期证据脚本落运行期证据目录）：

1. **`当前交接`**：核实上述旧交接项；删除过期历史快照/队列/基线红/环境 hash/已关闭 issue 叙述；保留当前有效且不漂移的交接口径（当前里程碑见活台账、未决项见 discussing、补丁合入后 replay→重建→install-host、Linux defconfig 重放后重生成、LLVM 构建目标 `build-mc` 与产物校验等），控制在 ≤12 行；不写具体任务号/里程碑号（用路径/口径指针）；如发现需修复项按用户要求在本任务或已立任务（`m24-chipyard-005`）处置，无法确定项写 `discussing.md`（若确无则不动）。
2. **`入口指针`**：删除逐里程碑归档行（M11–M23 等）；归档统一只在最后「历史与归档」给出 `.tao/archive/` 与结构指针；整节不写任何 `M<nn>` 或任务名（包括删掉 `M14 内核...` 行中的里程碑号、工具链/仿真器行中的任务号等）；指针仍准确可点（`.tao/README.md`、`sdd/`、`docs/`、`toolchain/README.md`、`sim/README.md`、`kernel/linux/kernel-diff-vs-mainstream-isa.md` 等）。
3. **`机型 × 平台承载方式` 表**：
   - 保留 QEMU system/user 行；
   - gem5 FS 拆/列 `--cpu-type atomic`（`AtomicSimpleCPU`，功能参考）与 `--cpu-type minor`（`MinorCPU`，时序参考），tiny/vast 两 profile 均列出；gem5 SE 同样列 `atomic`/`minor`，user 机型；
   - chipyard RTL 分列 `wuming`（`WumingTinyConfig`/`WumingVastConfig`）与 `wuqing`（`WuqingTinyConfig`/`WuqingVastConfig`）；
   - 新增 FPGA 板 `Genesys2`（`hdl/board-genesys2/`，Vivado 50 MHz，tiny/vast 对应 FPGA config：wuming/wuqing 的 Tiny/Vast FPGAConfig；user 不支持）；
   - 同步表下说明：gem5 现行仅 `AtomicSimpleCPU`/`MinorCPU`（`TimingSimpleCPU` 已退役；不写旧 CPU 为现行），chipyard config 编译期生成 RTL、无 user 形态，FPGA 板流程在 `hdl/board-genesys2/`；不写任务号/里程碑号。
4. **`历史与归档`**：压缩为 `.tao/archive/`（任务流水/回顾/关闭 issue 快照，结构见 Process-04）等稳定指针；不逐里程碑列 `M*` 目录/册数/任务名；不写具体任务号。
5. **其它清理**：全文不得残留具体 `M<nn>` 与任务名（含 `mNN-...`、旧式大写任务号；如 `M14 已定口径` 行改写为不含任务号的事实指针）；`sdd/spec`/`contracts` 等真源指针保持可读；不复制规范正文；不改任何其它入库文件。
6. **验证**：独立扫描 `grep` 检查 `MEMORY.md` 中具体 `M<nn>`/任务号命中 0；确认平台表含 `AtomicSimpleCPU`、`MinorCPU`、`WuqingTinyConfig`、`WuqingVastConfig`、`WumingTinyConfig`、`WumingVastConfig`、`Genesys2` 与 FPGA configs；`run.sh`（运行期证据目录）默认段 rc=0（含 MEMORY 结构/无残留/平台锚点、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`）、注入段（删平台行/加任务号或 M<nn> ⇒ 检查红，`cp`+md5 还原回绿，独立 phase）；门控：`make check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`python3 sdd/flow/check_task_number_refs.py --check` 等 rc=0。

## 验收标准

1. MEMORY 全文无具体 `M<nn>`/任务号；`当前交接` ≤12 行且只保留当前有效口径；入口指针不再逐里程碑列归档且无 M*/任务名；历史与归档统一指向 `.tao/archive/`。
2. 平台表完整正确覆盖 QEMU、gem5 `AtomicSimpleCPU`/`MinorCPU`（FS/SE）、chipyard `wuming`/`wuqing`、FPGA `Genesys2`；与 `sdd/data/machine.yaml`/`sim/gem5/README.md`/`hdl/chipyard/README.md`/`hdl/README.md` 一致。
3. 证据脚本默认+注入 rc=0；门控 rc=0；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写任务书。
4. 如核对旧交接发现新的可执行 bug（非本文件直接清理可解决），写入任务书「待裁定/新发现」并说明应立任务；不确定项入 `discussing.md` 并披露（无则不编造）。

## 约束

- 只改 `.tao/knowledge/MEMORY.md` + 本任务书（`discussing.md` 仅在确有不确定项时追加；运行期证据不入库）；不改其它文档/代码/spec/contracts/Makefile；不写具体 `.work/**` 或宿主绝对路径；不 commit/push；临时目录按 `AGENTS.md` §8。

## 完成区

（待填写）

## 审阅记录

（待填写）
