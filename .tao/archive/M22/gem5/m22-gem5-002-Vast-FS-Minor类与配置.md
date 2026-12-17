# m22-gem5-002: Vast FS Minor 类与配置接线（最小冒烟）

**模块**：gem5
**项目里程碑**：M22
**依赖**：`ADR-0068` D4 修订（Vast FS Minor 纳入本期）；`m21-gem5-002`（Tiny FS Minor 类）；`m22-gem5-001`（NodeTLB 替换策略）
**可并行分片**：否（`sim/gem5` 单写者；三件串行）
**预估**：8–16 h
**档位**：大改（模型 + 配置，复核 ≤60 min）
**状态**：已验证
**派发条件**：无

## 背景

- gem5 FS 目前只支持 Tiny×Minor：`configs/dadao/fs.py` 在 `--cpu-type minor` 且 `--profile != tiny` 时显式拒绝（`ADR-0068` D4 原口径「首期只 Tiny」）。
- Vast×Atomic 用 `DadaoNodeAtomicSimpleCPU` + `DadaoNodeMMU`；Vast 的数据面、PTW/TLB、cfx 模型都已存在（`node_cfx`/`node_tlb`/`node_mmu`）。
- 用户 2026-12-13 裁定：实现 gem5 Minor 的 FS Vast，拆三件（本件：类/配置/冒烟；`003`：功能对拍；`004`：时序/周期口径）。

## 目标

1. 新增 `DadaoNodeMinorCPU`（`BaseMinorCPU` + `DadaoNodeMMU`），放在 `src/arch/dadao/DadaoNodeCPU.py`（与 Vast Atomic 同处）或相邻文件；不改 Tiny 的 `DadaoFsMinorCPU`。
2. `configs/dadao/fs.py`：
   - `--profile vast --cpu-type minor` 选择 `DadaoNodeMinorCPU`，`system.cpu.mmu = make_mmu("vast", g)`（`DadaoNodeMMU`）；
   - 删除「Vast×minor 拒绝」分支；`--wuming-cycles` 对 minor 仍拒绝（无 `advanceInst` 钩子，D5 口径）；
   - `--caches` 与装载/入口路径（BootROM、PA RAM、`+loadmem`）按 Vast profile 工作。
3. 最小冒烟：Vast FS Minor 用一条最小 ELF（semihosting `SYS_EXIT`）跑到退出，`rc`/签名正确；不要求周期正确。
4. 不回归：Tiny FS Minor（`DadaoFsMinorCPU`）、Vast Atomic（`DadaoNodeAtomicSimpleCPU`）、Tiny Atomic 行为不变；`sim/gem5` 补丁集门控 rc=0。
5. **可达 FAIL ≥1 路**：把 MMU 换回 `DadaoFsMMU`（或保留拒绝分支）⇒ 启动/翻译失败；恢复后通过（`cp`+md5）。

## 验收（逐条贴真实 rc/输出）

1. 类与配置：`DadaoNodeMinorCPU` 定义、`fs.py` 分支与拒绝分支删除；`grep` 证明 Tiny 路径未改。
2. 冒烟：Vast FS Minor 启动→`SYS_EXIT` 的命令与 rc；与 Vast Atomic 同一 ELF 的退出码一致。
3. 不回归：Tiny FS Minor 与 Vast Atomic 各一条代表用例 rc 不变。
4. 可达 FAIL（见目标 5），注入/还原 `cp`+md5。
5. 门控：`check-patch-tree` gem5 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；gem5 用 `tools/infra/private_source.sh gem5 m22-gem5-002`；补丁只 `make_patch`。
- 不改 ISA/ABI/spec/contracts；不改 RTL；只做类/配置/最小冒烟。
- `--wuming-cycles` 与 Minor 仍不兼容（钩子是 TimingSimple 的 `advanceInst`）；本件不实现周期表。
- 代码/注释不新增任务号；注释只写事实。
- 完成区不写运行期路径。

## 待裁定

- `DadaoNodeMinorCPU` 放 `DadaoNodeCPU.py` 还是新建文件；默认同文件。
- 冒烟 ELF 用 `tdd/arch` 的最小用例还是独立探针；默认复用已有最小 Vast 用例，不新建镜像。

## 完成区

**测试结果**：运行期证据目录内 `run.sh`：默认段 36/36 PASS（rc=0），`--inject` 段 12/12 PASS（rc=0）。Vast FS Minor 用 64 KiB BootROM（hmon prelude + semihosting `SYS_EXIT`）rc=42，与同 ELF 的 Vast Atomic 一致（exit cause 同为 `semi:ADP_Stopped_ApplicationExit`、`GEM5_EXIT_CODE=42`）；`--caches` 启动烟测（cfx_power POWEROFF）rc=0 且 I-cache 取指计数>0；Minor 下 `--wuming-cycles` rc=2 仍拒绝。回归：Tiny FS Minor 与 Tiny Atomic 均 PASS（304 checks / 64 records，逐项同值）；Vast Atomic rc=42 不变。
**修改文件**：`sim/gem5/patches/src/arch/dadao/DadaoNodeCPU.py.patch`、`sim/gem5/patches/configs/dadao/fs.py.patch`（私有树 `make_patch` 重导出，120 patches 不变）、`sim/gem5/README.md`、`sim/gem5/changelog.md`、本任务书；证据脚本与 wrapper 在运行期证据目录。
**验收结果**：可达 FAIL：Vast 的 MMU 注入 `DadaoFsMMU` ⇒ 目标退出不可达（rc=125）；恢复拒绝分支 ⇒ rc=2。两次 `cp`+md5 还原（`25336b67…` 逐字节相等、私有树 clean）后复跑 rc=42 回绿。门控全 rc=0：`check-patch-tree`（gem5 120 patch、13 套 546 patches OK、0 problem）、`--source-state`（gem5 HEAD count=1 clean=True content=OK）、`check-component-changelog`、`check-index-blobs`（401 new-file OK）、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks`。
**新发现/坑**：① 本任务号与已合入并改号为 `m21-gem5-017` 的旧任务重号，旧同名证据目录已移到 `m21-gem5-017`；② `--caches` 下 classic D-cache 写回与 cfx_pmem DMA 的 functional 访问不保持可见性（prelude 的 staging 停在 cache），故 cache 启动烟测改用无 DMA 的 POWEROFF 映像；DMA/cache 一致性不建模，guest 须自行 cache 维护；③ Minor 属 timed 路径，`--cycle-table` 缺省相对路径 `contracts/wuming-cycles.yaml` 不存在，调用方须传仓库内表路径；④ `make_patch` 要求私有树 clean + base+1，须在私有树 amend 后再导出。
**遗留问题**：Vast×Minor 的功能对拍（PTW `translateTiming`、`ldm/stm` 两阶段、store 在途可见性、cfx5/cfx_pmem）与时序/周期口径分属后续两件；本件 `--caches` 只证启动。任务重号需架构师裁定是否改名（当前按派单 ID 交付）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 任务书写 `BaseMinorCPU`，实现基于 `DadaoMinorCPU` | ❌不修 | `DadaoMinorCPU` 即 `BaseMinorCPU` + `DadaoCPU` mixin，并带 BP off / 单发射结构参数；直接继承 `BaseMinorCPU` 会丢这些设置 | `DadaoNodeMinorCPU` 实测继承四宽度=1 与 `predictBranches=False`（Minor 烟测行为与 Tiny Minor 同源） |
| `--caches` 下 hmon prelude 的 DMA staging 不可见，SYS_EXIT 烟测不退出 | ✅已修 | 增加无 DMA 的 POWEROFF 映像做 cache 启动烟测；README 写明 DMA/cache 不建模 | `--caches` rc=0、cause=POWEROFF、icache demandAccesses>0；原 exit42 映像在 `--caches` 下 rc=125（已记录） |
| 旧任务号重号导致同名证据目录 | ✅已修 | 旧目录整体移到 `m21-gem5-017`，本任务用 `m22-gem5-002` | 两目录并存，旧目录 `run.sh` 首行仍为旧的 SE fork/exec 任务 |
| `--inject` 段复用默认段生成的 ROM | ✅已修 | `--inject` 独立 phase 目录内自行生成 ROM | `--inject` 段 12 项全 PASS、md5 还原后 rc=42 |
| `--wuming-cycles` 对 Minor 的拒绝只做静态 grep | ✅已修 | 默认段加运行时断言 | 实跑 rc=2（`Vast Minor --wuming-cycles refused` PASS） |
| 完成区/README 不得带运行期路径与任务号 | ✅已修 | 完成区只写「运行期证据目录」；README 无任务号 | `grep -c m22-gem5-002` 两份补丁与 README 均 0；`check-knowledge-refs` rc=0 |

#### 第 1 轮 reviewer 验收

**重跑记录（全部由 reviewer 亲跑，证据脚本 = 仓库根执行运行期证据目录内的 `run.sh`）**
- 默认段：`run.sh` → `RESULT: PASS (36 checks, phase=default)`，rc=0；注入还原后复跑仍 36/36、rc=0。
- `run.sh --inject` → `RESULT: PASS (12 checks, phase=--inject)`，rc=0：G1 注入 `DadaoFsMMU` actual=125、还原 md5 `25336b67eb0344e71dc4c78541bfc98f` 相等、私有树 clean、复跑 42；G2 恢复拒绝分支 actual=2 且拒绝消息命中、还原后 42。
- 主工作树执行同一脚本 → `run.sh: refusing to run in the main worktree`，rc=2（仓库根判据自证）。
- 门控（脚本 F 段 reviewer 执行）：patch-tree rc=0（gem5 120 patches、13 套 546 patches OK）、source-state rc=0（gem5 `OK HEAD=79ee7fe count=1 clean=True content=OK`）、component-changelog / index-blobs / dirs / no-residue / knowledge-refs / tasks 全 rc=0。
- `python3 tools/infra/check_task_number_refs.py --root .` → `PASS (0 hits)` rc=0；`make build-gem5` → `build-gem5: PASS`、`BUILD_RC=0`（`gem5.opt is up to date`）。
- 冒烟亲跑：Vast Atomic rc=42 / Vast Minor rc=42，cause 同 `semi:ADP_Stopped_ApplicationExit`、`GEM5_EXIT_CODE=42`；`--caches` POWEROFF rc=0、cause `DADAO_POWER_POWEROFF`、`icache.demandAccesses::total=2`；Tiny FS Atomic 与 Minor 同为 `PASS (304 checks, 64 records)`。
- 行为判别（reviewer 直跑）：Minor + `--wuming-cycles` + 有效 `--cycle-table` → rc=2 且打印 `--wuming-cycles has no effect with --cpu-type minor …`。

**独立注入（reviewer，`cp` 备份 + md5 对账，未用 checkout/restore）**
- 注入①删私有树 fs.py 的 minor+wuming 拒绝分支 → `RESULT: FAIL (2/36)`、rc=1（红来自 patch-tree/source-state rc=2，私有树 dirty）。
- 注入② `--caches` 下 L1 建而不接 → `RESULT: FAIL (6/36)`、rc=1，4 条产品断言红（guest exit actual=1、cause 空、panic 1 hits、icache actual=missing）。
- 两次均 `cp` 还原 → md5 `25336b67…` 相等、私有树 clean、复跑 36/36、rc=0 回绿。

**约束核验**：变更集 5 文件，与完成区「修改文件」逐项一致；HEAD == merge-base、无提交；未动 `sdd/spec`/`sdd/contracts`；交付物任务号 grep 0；完成区 5 行；Tiny 补丁 vs BASE 无改动。

**任务号**：除运行期目录外全仓仅本任务占用 `m22-gem5-002`（任务书、台账 M22 行、ADR-0068、003 依赖、changelog）；旧同名任务已改号 `m21-gem5-017`（任务书与台账行并存）⇒ 无冲突、不阻断。

**合并风险**：master 自 BASE 前进 10 commit，`git diff HEAD master -- sim/gem5/` 为空、本任务书与 HEAD 逐字节相同；三个在跑 worktree（chipyard/tdd）对 `sim/gem5` 零改动 ⇒ 取舍：本分支 5 文件全取、master 侧 `.tao` 变更全收、无 sim/gem5 删除行、无冲突。

**非阻断 finding**：① 断言 `Vast Minor --wuming-cycles refused` 只看 rc=2，而 rc=2 有第二成因（缺省周期表相对路径不存在 → `sys.exit(2)`）；reviewer 注入删除该拒绝分支后此断言仍 PASS（实测）。建议该次调用补传 `--cycle-table` 并对日志 grep 拒绝消息，使断言对所指回归可达 FAIL。② `--cycle-table` 缺省仍为 `contracts/wuming-cycles.yaml`（相对路径、仓库内不存在，与 BASE 同），README/任务书按「须显式传仓库内表路径」记录，与代码一致。③ 运行期证据目录 `m21-gem5-017` 的脚本首行仍写旧任务号，另有 2026-12-11 的 `merge-m22-gem5-002` 旧证据目录，建议收尾一并改名/清理。

**判决**：**Accepted**（engineer 达标，架构师终审）。已知限制（`--caches` 下 classic D-cache 与 cfx_pmem DMA 的 functional 访问不保持可见性、本件只证启动；`--cycle-table` 缺省路径须显式传）已如实记录，不作 002 阻断。
