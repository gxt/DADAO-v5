# m24-gem5-002: Minor 承接原 TimingSimpleCPU 测试面验证与偏差修复

**模块**：gem5
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（涉及 `sim/gem5/patches/**` 单写者）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（gem5 私有源树）

## 背景

用户 2026-12-16 裁定：

1. `AtomicSimpleCPU` 继续承担功能测试；原 `TimingSimpleCPU` 的位置改为 `MinorCPU`（`tiny` / `vast` FS、`vast` SE/SE user 均支持）。
2. gem5 中不再维护 `wuming-cycle` 相关内容（逐指令周期表消费、`--wuming-cycles`/`extraExecLatency` 等）。
3. 清退逐步进行：**每一步先确认 Minor 已通过原 TimingSimpleCPU 负责的测试用例，出现偏差立刻修复**。
4. longrace 不改改用例剔除策略，只把 gem5 timeout 拉长到与 RTL 相同。
5. 拆多个任务清理。

本任务为第一步：**不改测试调用点、不删 TimingSimpleCPU、不动 longrace**，先在 Minor 上验证原 TimingSimpleCPU 测试面并清零偏差，作为后续切换前的前置门。

## 目标 / 范围

1. 盘点原 TimingSimpleCPU 负责的测试面（非 longrace 部分）：
   - **FS inst（Tiny）**：`tdd/ee-tiny/run_inst_tiny.py` 走 gem5 FS（`--gem5-args "--cpu-type minor"`）跑代表集（覆盖 ld/st、`ldm/stm`、异常/fault 链、cfx 与至少 1 个普通算术链例），与同 ELF 的 `--cpu-type timing` 基线比 rc 与签名逐字节一致。
   - **FS arch（Vast）**：`tdd/arch/run_arch.py --platforms gem5` 跑代表集（`arch-ptw-002` 含 `--cache-model on`、`arch-hart-003`、`arch-hart-004` 等；`arch-hart-004` 当前为 Minor KNOWN-DIFF，本任务必须修复或给出明确待裁定，不得带病进入切换），与 `--cpu-type timing` 基线比 rc/签名。
   - **arch smoke gem5**：用 `Makefile` `check-arch-smoke-gem5` 的同一命令/同一条目集（`tdd/arch.yaml` 的 `smoke_platforms` 含 gem5），仅把 CPU 参数换成 Minor（含 cache 用例 `--caches`），确认 PASS。
   - **fuzz gem5 腿**：`tdd/fuzz/legs/gem5.py` 的 Minor SE 路径（`--cpu-type minor`）跑代表种子/用例，确认 semihosting 参数块/退出码/逐指令 trace 比较通过（m21-gem5-019 已补 Minor SE pending-store 可见性，如仍偏差须修）。
   - **wuming-cycle 相关检查**（`sim/tools/gem5/compare_chipyard.py`、`check_swym_atomic.py` 等）按第 2 条裁定属于**退役对象**，不在本任务要求 Minor 通过；在报告中列明并交后续任务退役。
2. 对每类测试先在 Minor 上运行并记录与 timing 基线的差异；有偏差即在 `sim/gem5/patches/**` 最小修复（经私有源树修改 + `make_patch` 重导出；不得手改补丁），并补可达 FAIL/还原回绿证据。
3. 不改任何测试/工具调用点（`Makefile`、`tdd/**` 不动的部分后续任务做）；不改 `longrace`；不删 TimingSimpleCPU 类/配置/补丁。
4. 证据脚本落运行期证据目录 `run.sh`：包含各测试面 baseline vs Minor 对照、偏差/修复记录、注入反例、`cp`+md5 还原、主工作树执行 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`。

## 验收标准

1. 上述测试面代表集 Minor 与 timing rc/签名一致（`arch-hart-004` 必须处理：修复为 PASS，或按「偏差无法在预估内修复」写待裁定并保留失败证据，不得静默 known-diff）。
2. 修复若涉及补丁：私有源树 `check-patch-tree --source-state gem5` rc=0；`make_patch` 幂等；重建 `gem5.opt` rc=0；`make check-gem5-decode` rc=0。
3. 注入≥1 处（新修复的路径或对照判据）⇒ 对应测试面红；`cp`+md5 还原后回绿。
4. 相关门控：`check-patch-tree`（gem5 段 0 problem）、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard`、`check-dirs` rc=0；`check_task_number_refs.py --check` 0 命中。
5. 证据脚本正例 rc=0、反例可达 FAIL、主工作树 rc=2；完成区 ≤30 行、无运行期/宿主绝对路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 `sim/gem5/patches/**`、`sim/gem5/series`、`sim/gem5/changelog.md`（如补丁改动）+ 本任务书；证据/日志落运行期证据目录。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8；私有源树规则按 `sdd/process/Process-01`。
- 不改 `sdd/spec/`、`sdd/contracts/`、`tdd/**`（本任务只读运行/记录）。

## 待裁定

（无；若 `arch-hart-004` 修复需改动 `ADR-0068` D3 口径，写本段交主会话转用户，不擅自扩 scope。）

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
