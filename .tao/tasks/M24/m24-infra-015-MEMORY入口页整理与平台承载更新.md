# m24-infra-015: MEMORY 入口页整理与平台承载更新

**模块**：infra
**项目里程碑**：M24
**依赖**：无（可并行；不改 `docs/core-*`，该处陈旧内容由 `m24-chipyard-005` 处理）
**可并行分片**：否（单文件 `.tao/knowledge/MEMORY.md`）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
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

**测试结果**：运行期证据目录内 `run.sh` 默认段 + 注入段 23/23 PASS，脚本 rc=0；默认段 MEMORY 结构/平台锚点/门控全 PASS，主工作树拒绝 rc=2，变更集 = 未提交 ∪ `$BASE..HEAD` 精确等于 MEMORY + 本任务书；注入段（独立 phase）删 `WuqingVastConfig` 行 / 追加 `M24 m24-infra-999` ⇒ 检查 rc=1，`cp`+md5 还原回绿。
**修改文件**：`.tao/knowledge/MEMORY.md`、本任务书（运行期证据脚本在运行期证据目录，不入库）。
**验收结果**：`make check-knowledge-refs` rc=0（悬空 0）；`make check-dirs` rc=0；`make check-manifests-guard` rc=0；`python3 sdd/flow/check_task_number_refs.py --check` rc=0（0 hits）；MEMORY 全文具体 `M<nn>`/任务号命中 0；`当前交接` 8 行；平台表含 `AtomicSimpleCPU`/`MinorCPU`（FS/SE）、`Wuming*`/`Wuqing*` 四 Config、`Genesys2` 与四个 `FPGAConfig`；`TimingSimpleCPU` 仅标「已退役」；`历史与归档` 统一指向 `.tao/archive/`（Process-04）。
**新发现/坑**：① `check-knowledge-refs` 校验 `ADR-*`/`contract-* §N` 目标存在，改写引用须核真源小节（`contract-semihosting §2` 已核）；② 核对旧交接：`ISS-left-003`/`check_power_rtl` 已在归档 M20 收口、`check-arch-self-test` 门控已删，未发现其它待建任务 bug；`docs/core-*` 陈旧内容由已立任务 `m24-chipyard-005`（待开始）负责，未越界；无新增 `discussing.md` 项；③ 证据脚本注入在独立 phase 目录对副本操作并校验 cp+md5，入库文件不被触碰。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行核对 MEMORY.md：交接 8 行、无过期快照/队列/基线红/环境 hash；入口指针无逐里程碑归档行与 `M<nn>`/任务名；平台表覆盖 QEMU、gem5 FS/SE 的 `AtomicSimpleCPU`/`MinorCPU`、chipyard `wuming`/`wuqing`、FPGA `Genesys2` 四个 FPGAConfig；历史与归档统一指向 `.tao/archive/`。
- 事实核对来源：`sdd/data/machine.yaml`、`sim/gem5/README.md` 与 `configs/dadao/{fs,se}.py.patch`、`hdl/chipyard/README.md` 与 `WumingConfigs.scala.patch`/`WuqingConfigs.scala.patch`、`hdl/README.md` 与 `hdl/board-genesys2/`（50 MHz、Vast DDR3/MIG）。
- 发现与处置：

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 旧交接口径行含任务号且指向已删 discussing 条目 | ✅已修 | 改写为真源指针（`DADAO-12`/`contract-semihosting §2`/`ADR-0056`/`SimRISC-12`） | check-knowledge-refs 悬空 0；任务号命中 0 |
| 平台表 gem5 只列一个入口且「minor 待扩」注记过期 | ✅已修 | FS/SE 各拆 atomic/minor 两行，注记 `TimingSimpleCPU` 已退役 | 证据脚本锚点检查 PASS |
| `docs/core-*` 陈旧内容（越界范围） | ⏸延后 | 归已立任务 `m24-chipyard-005` | 任务书存在（待开始） |
| 证据脚本 `handoff_lines<=12` 判据写错（期望/实际同支写法导致恒 FAIL） | ✅已修 | 改 `record_pred` 自定义判据并保留实际行数打印 | 默认段 `actual=8 rc=0`（>12/0 可达 FAIL） |

### 第 1 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`）：
- `git status --short -uall` 空；`git diff --name-only c4547cb3e..HEAD` = MEMORY.md + 本任务书（2 文件）。
- `run.sh` 默认段+注入段：`RESULT: PASS (23 checks)`，rc=0；主工作树拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD` 精确等于 MEMORY + 本任务书；注入段（独立 phase 目录）删 `WuqingVastConfig` 行 / 追加 `M24 m24-infra-999` ⇒ 检查 rc=1，`cp`+md5 还原回绿，仓库 MEMORY.md md5 不变。
- 独立门控：`make check-knowledge-refs` rc=0、`make check-dirs` rc=0、`make check-manifests-guard` rc=0、`python3 sdd/flow/check_task_number_refs.py --check` rc=0、`python3 tdd/tools/check_run_artifacts.py` rc=0（10510 文件 0 illegal）。
- MEMORY 独立扫描：`当前交接` 8 行（≤12）；全文 `M<nn>`/任务号命中 0；`ISS-left-003`/`check-arch-self-test`/`m20-linux-013`/`基线红`/`环境（` 命中 0；入口指针无逐里程碑归档行；平台表含 `AtomicSimpleCPU`/`MinorCPU`（FS/SE 各两行）、`WumingTinyConfig`/`WumingVastConfig`、`WuqingTinyConfig`/`WuqingVastConfig`、`Genesys2` 与四个 FPGAConfig；`TimingSimpleCPU` 仅以「已退役」出现；历史与归档指向 `.tao/archive/`。

**约束核验**：只改 MEMORY.md + 本任务书 ✅；无 `.work/**`/宿主路径 ✅；不 commit/push ✅；`discussing.md` 未改（无新增不确定项）✅；`docs/core-*` 陈旧内容归 `m24-chipyard-005`（任务书存在，待开始）✅。

**finding**（文档级，不阻断）：MEMORY 第 16 行称 `docs/core-*` 中「gem5 CPU 型号 / Wuqing RTL 状态」旧描述已由 `m24-chipyard-005` 负责，但该任务书范围为平台存储与拍数区分，未显式覆盖这两项；`docs/core-implementation-tiers.md` 第 6/38 行仍存「wuqing 无 RTL」「gem5 只有 AtomicSimpleCPU」旧描述。建议 architect 收尾时核对 `m24-chipyard-005` 范围或另立任务。

**判决**：Accepted。
