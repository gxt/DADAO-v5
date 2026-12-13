# m22-gem5-002: Vast FS Minor 类与配置接线（最小冒烟）

**模块**：gem5
**项目里程碑**：M22
**依赖**：`ADR-0068` D4 修订（Vast FS Minor 纳入本期）；`m21-gem5-002`（Tiny FS Minor 类）；`m22-gem5-001`（NodeTLB 替换策略）
**可并行分片**：否（`sim/gem5` 单写者；三件串行）
**预估**：8–16 h
**档位**：大改（模型 + 配置，复核 ≤60 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
