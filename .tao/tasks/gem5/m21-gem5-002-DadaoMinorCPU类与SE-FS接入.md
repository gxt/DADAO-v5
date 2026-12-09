# m21-gem5-002: DadaoMinorCPU 类 + SE/FS 配置接入

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-001`（Minor 的 LSQ 调 `initiateAcc`/`completeAcc`，必须先有真正两阶段）
**可并行分片**：否（同一 `components/gem5` 组件；与 `m21-gem5-001/003/004` 串行/stacked）
**预估**：3–4 h（粗估）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树）

## 背景

- `gem5-diff-vs-other-isas.md` **D07**：`src/arch/dadao/DadaoCPU.py` 只有 `DadaoAtomicSimpleCPU`，`DadaoTimingSimpleCPU` 写在 `configs/dadao/se.py` 里；RISC-V 的 `RiscvCPU.py` 有 `atomic/noncaching/timing/o3/minor` 全在 arch 目录。
- `se.py`/`fs.py` 的 `--cpu-type` 只有 `atomic/timing`。
- 用户裁定 4：gem5 Minor 的 timing 若 SE/FS 可复用，则两者都支持。
- `inst.hh` 目前只设 `IsLoad/IsStore/IsAtomic/IsInteger/IsFloating/IsInvalid/IsNonSpeculative`；Minor 前端/分支预测还需 `isControl`/`isMemRef`/`isUncondCtrl`/`isDirectCtrl`/`isIndirectCtrl` 等分类（D21 相关）。
- `ADR-0068` D1/D3/D4 已确认（2026-12-09）：BP off、首期不迁中断/异常投递点、首期只 Tiny（Vast 后置）。

## 范围

1. `src/arch/dadao/DadaoCPU.py` 新增 **两个 CPU 类**（按 atomic 现有模式）：**`DadaoMinorCPU`**（`BaseMinorCPU` + `DadaoCPU` 混入，SE 用 `DadaoMMU`）、**`DadaoFsMinorCPU`**（Tiny FS 用 `DadaoFsMMU`）——SE / Tiny FS 两套 MMU 各一，**不新建第二套 TLB**。**`DadaoNodeMinorCPU`（Vast FS）后置**（`ADR-0068` D4 已确认首期只 Tiny，依赖后续裁定，本件不建）。
2. `configs/dadao/se.py` 的 `--cpu-type choices` 加 `minor`；`configs/dadao/fs.py` 的 `CPU_TYPES` 加 `minor`（**仅 Tiny profile**）；**并补 `mem_mode='timing'` 与时序内存系统接线**——只加 `--cpu-type minor` 会因 `system.mem_mode = "minor"`（无此枚举）直接 fatal，必须显式设 `mem_mode='timing'` 并接 `NoncoherentXBar + SimpleMemory`（复用 SE timing 的 `read_memory_system` 与 `DadaoTimingSimpleCPU` 的内存接线）。
3. 核对/补齐 `DadaoInst` 的分类接口（`isControl`/`isMemRef`/`isUncondCtrl`/`isDirectCtrl`/`isIndirectCtrl` 等），供 Minor 前端与分支预测使用。
4. 初版 **BP off**（`fetch2` 关分支预测器，`ADR-0068` D1 已确认）；**首期不改中断/异常投递点**（Tiny 无 async，保留 `execute()` 里指令边界投递，`ADR-0068` D3 已确认）。

## 接口规范

- 输入：现有 `DadaoCPU.py` + `se.py` + `fs.py` + `inst.hh`（分类接口）+ `m21-gem5-001` 的两阶段 `StaticInst`。
- 输出：`DadaoMinorCPU`/`DadaoFsMinorCPU` 两个类 + `se.py`/`fs.py` 的 `minor` choices 与 `mem_mode='timing'` 接线 + 补全的分类接口。
- 约束：复用现有 MMU/TLB/profile，不新建配置；不改 `spec/`、`.tao/contracts/`、版本号。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `gem5 se.py --cpu-type minor` 构建并跑通一个 DADAO ELF（SE），退出码与 `atomic` 一致。
2. `gem5 fs.py --cpu-type minor --profile tiny` 跑通一个 Tiny 镜像（FS），退出码与 `atomic` 一致。
3. **Vast 不在本期**：`DadaoNodeMinorCPU` 不建（`ADR-0068` D4 已确认首期只 Tiny）；完成区显式披露「vast×minor 后置」及其依赖的 D4 后续裁定，**不做** Vast 跑通验证。
4. **注入**：把 `minor` 从 choices 移除或把 CPU 类改回 timing ⇒ 构建失败/choices 报错；`cp`+md5 还原 ⇒ 回绿。
5. 分类接口核对：Minor 前端对 `isControl`/`isMemRef` 的假设与 DADAO 解码一致（定向例验证分支/跳转取指正确）。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树 apply/导出/构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **已确认（2026-12-09，`ADR-0068` D1/D3/D4）**：初版 **BP off**（`fetch2` 关分支预测器，RAS 仍架构状态）；**首期不改中断/异常投递点**（Tiny 无 async）；**首期只 Tiny**（`DadaoNodeMinorCPU`/Vast 后置）。本件范围据此定死，无未决口径。
- （其余 Minor 侧未决见 `ADR-0068` D2 `lr`/`sc` 原子语义、D5② 非访存表值口径，属 `m21-gem5-001`/`-004`，不在本件。）

## 完成区

**测试结果**：运行期证据目录内的 `run.sh`：默认段 50 项全 PASS（rc=0），`--inject` 段 60 项全 PASS（rc=0）。SE：`--cpu-type minor` 与 `atomic` 同 rc=0、guest stdout 逐字节相同（`se-ok`）；minor 数据读 200 / 写 141（两阶段真实往返）、`executeStats0.numBranches=459`、`branchPred.lookups_0::total=0`（BP off 双侧判据）。FS Tiny：minor 与 atomic 同 rc=33、console `hmon-ok`。Vast×minor rc=2、明示后置、未起仿真。分类 flags：SE 的 br/jump(直/间)/call(直/间)/ret/trap 与 FS 的 trap/escape 全族与口径一致，非控制指令全局无 `IsControl`。参数面：SE/FS 的 minor 下 `--two-phase` 与 `--wuming-cycles` 均 rc=2 且各带理由串。
**修改文件**：
- `components/gem5/patches/src/arch/dadao/{DadaoCPU.py,DadaoFsCPU.py,inst.cc}.patch`
- `components/gem5/patches/configs/dadao/{se.py,fs.py}.patch`
- `components/gem5/patches/src/cpu/minor/{BaseMinorCPU.py,fetch2.cc,fetch2.hh}.patch`（新增：Minor `predictBranches` 开关，`ADR-0068` D1）
- `components/gem5/series`（`make_patch` 自动登记，113 条）
- 本任务书
**验收结果**：`make check-patch-tree DADAO_SOURCE_ROOT=<任务私有 gem5 树>` rc=0（gem5 113 patch、12 套 489 patch、0 problem）；`make check-gem5-decode` rc=0（263/391/30/2，failures 0）；`check_b1..b7` 全 rc=0；`check_converge` rc=1，唯一红项 `check_b6 1455/1436` 计数启发式（共享树基线同值，KNOWN-RED）；`make check-wuming-cycles` 在基线即红（`contracts/wuming-cycles.yaml` 与文档不同步，共享树复现，本件未动该两者，KNOWN-RED）；`make check-knowledge-refs` rc=0。
**新发现/坑**：① `br.*` 全族 id 前缀是 `br.` 而非 `br_`，初版按 `br_` 写 ⇒ br 无 `IsControl`，被定向 flags 检查当场抓到（FAIL 后修）；② Minor 记分牌只读 `numSrcRegs`/`destRegIdx`，DADAO 未发布寄存器依赖 ⇒ 关 `executeAllowEarlyMemoryIssue`（否则提前 `initiateAcc` 用未写回寄存器算地址）；DADAO 的 execute/commit 严格按序，功能不受影响；③ BP off 的判据须双侧：`branchPred.lookups_0::total==0` 且 `executeStats0.numBranches>0`；④ `escape` 只在 FS Tiny 出现（SE syscall 返回不走 escape），trap/escape 口径由 FS 段覆盖；⑤ 原 trace 的 control 标志是 id 前缀表的第二份拷贝，已改为读 `isControl()`。
**遗留问题**：Vast×minor 后置（`ADR-0068` D4）；`--wuming-cycles` 与周期表分层属 `m21-gem5-004`（minor 下显式拒绝，不静默）；Minor 无寄存器依赖发布（结构时序不做旁路/记分牌，随 wuming/wuqing 规格后续补齐）；T1（`lr`/`sc` 的 Minor 原子语义）承 `m21-gem5-001` 仍待裁定。
**披露**：范围写「只改 `patches/**`」，但 `ADR-0068` D1 的 BP off 必须关 `fetch2` 预测器 ⇒ 新增 3 个 `src/cpu/minor/**` 补丁并使 `series` 自动增 3 行（`make_patch` 生成，非手改）；`DadaoFsMinorCPU` 按 atomic 现有模式放在 `DadaoFsCPU.py`（与 `DadaoFsAtomicSimpleCPU` 同处），`DadaoMinorCPU` 在 `DadaoCPU.py`。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `controlClassOf` 用 `br_` 前缀，`br.*` 全族漏判 | ✅已修 | 改判据为 `br.`（文档注释同步） | 修前 flags 检查 br 全族 FAIL（`flags=(IsInteger)`）；修后 298（SE）/303（FS）实例全 PASS |
| 只加 `predictBranches` 参数而不裁 fetch2 调用仍会预测 | ✅已修 | `fetch2.cc::predictBranch` 首行 `if (!predictBranches) return;`（不建预测历史） | `branchPred.lookups_0::total=0` 且 `executeStats0.numBranches=459` |
| 无记分牌依赖时早发 `initiateAcc` 会用旧寄存器 | ✅已修 | `DadaoMinorCPU.executeAllowEarlyMemoryIssue=False`，类注释写明理由 | SE 探针 ld/st 链正确（guest `se-ok`、rc 与 atomic 同） |
| trace 的 control 标志与分类接口各算一份 | ✅已修 | `beginInstruction` 改调 `isControl()` | FS tiny 24 条 escape / 8 条 trap 归入 control，无第二套表 |
| minor 下 `--two-phase` 被接受但无效果 | ✅已修 | `se.py` 显式 `parser.error`；`fs.py` rc=2 | run.sh 第 7 段仅证了 `--two-phase`（rc=2 + 理由）；同类 `--wuming-cycles` 的断言缺，由第 2 轮 F1 补齐 |
| Vast×minor 会静默落到 timing 类 | ✅已修 | `fs.py main()` 显式拒绝（rc=2 + 后置说明） | run.sh 第 5 段：rc=2、`Vast x minor is deferred`、无 `GEM5_EXIT_CAUSE` |
| 注入/还原用 git 会清掉未提交改动 | ✅已修 | `cp`+md5 备份还原；注入期改活树 `se.py` | inject 段两次注入均 FAIL 预期、还原后 md5 与备份一致、复跑回绿 |
| run.sh 把 `--cycle-table` 传给 atomic 参考跑（用法错误） | ✅已修 | `run_se` 仅对非 atomic 追加该参数 | 默认段 46 项全 PASS |
| `DadaoFsMinorCPU` 未放在任务书点名的 `DadaoCPU.py` | ❌不修（按 atomic 现有模式） | FS 类与 `DadaoFsAtomicSimpleCPU` 同放 `DadaoFsCPU.py`，`DadaoMinorCPU` 在 `DadaoCPU.py` | 已在「披露」写明 |
| `check_converge`/`check-wuming-cycles` 红 | ⏸延后（KNOWN-RED，基线同值） | 不在本件范围 | 共享树复现同一条红；见完成区验收结果 |

#### 第 2 轮 engineer 自审（reviewer Accepted 后的收尾修订 F1/F2）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1：第 7 段只测 `--two-phase`，未测 minor 下 `--wuming-cycles`，自审表过 claim | ✅已修 | run.sh 第 7 段补 4 条断言：SE minor `--wuming-cycles` rc=2 + `has no wuming cycle-table hook`；FS Tiny minor rc=2 + `has no effect with --cpu-type minor`；完成区与第 1 轮该行措辞改准 | 默认段 50/50 PASS（rc=0）、`--inject` 60/60 PASS（rc=0），新增 4 条全 PASS |
| F2：`src/cpu/minor/*.patch` 注释带 ADR-0068/DADAO 专有指涉（逻辑本身通用） | ✅已修 | `BaseMinorCPU.py` 参数帮助改为「generic branch-prediction enable switch，默认 true，false=顺序取指由 Execute 解」；`fetch2.{cc,hh}` 注释去 DADAO/ADR 指涉，只描述开关行为，逻辑零改动 | `make_patch` 重导出 3 补丁；`series` 仍 113；`grep -n 'ADR-0068\|DADAO' patches/src/cpu/minor/*.patch` 0 命中；`check-patch-tree` rc=0（12 套 489 patch） |

#### 第 1 轮 reviewer 验收

**重跑（仓库根，本人执行）**
- 运行期证据目录内 `run.sh`：`phase=default checks=46 failed=0` → `RESULT: PASS (46 checks)`，rc=0。实测：SE rc(minor)=rc(atomic)=0、guest stdout `same`、data reads 200 / writes 141、`executeStats0.numBranches=459`、`branchPred.lookups_0::total=0`；FS Tiny rc=33=rc、`hmon-ok`=1、`GEM5_MEM_SYSTEM=NoncoherentXBar`；Vast×minor rc=2 + `Vast x minor is deferred` + 无 `GEM5_EXIT_CAUSE`。
- `run.sh --inject`：`phase=inject checks=56 failed=0` → `RESULT: PASS (56 checks)`，rc=0。choices 注入 rc=2+`invalid choice`；`mem_mode=args.cpu_type` 注入 rc=1+`Enum param got bad value 'minor'`；两次 `cp`+md5 还原前后相等；还原后复跑回绿。
- 脚本审核：主工作树实跑 → `refusing to run in the main worktree` rc=2（ISS-left-019）；注入段独立 phase 目录（inj vs run，ISS-m20-161）；断言无恒真、计数现场派生、`cmd` 自身退出码直取。**独立注入**（改被测 FS 的 Vast×minor 拒绝 `return 2`→`return 0`）→ `FS vast x minor refused with rc=2 … actual: rc=0`、`RESULT: FAIL` rc=1；`cp`+md5 还原（md5 与备份逐字节相等）→ 复跑 46/46 PASS rc=0。
- 门控：`check-patch-tree DADAO_SOURCE_ROOT=<私有 source 根>` rc=0（gem5 113 patch、12 套 489 patches OK、0 problem，gem5 段 apply+断言未跳过）；`check-index-blobs` rc=0（365 new-file OK）；`check-gem5-decode` rc=0（263/391/30/2、failures 0）；`check_b1..b7` 全 rc=0（2196/1160/4318/3696/1316/1455/2960）；`check-knowledge-refs` rc=0；`check_converge` rc=1（唯一 FAIL `check_b6 1455/1436`）；`check-wuming-cycles` rc=2（唯一 FAIL `artifact-up-to-date: contracts/wuming-cycles.yaml`）。

**框架补丁**：3 个 `src/cpu/minor/*.patch` 在基线 `git apply --check` 全过，index 后像与 `git hash-object` 逐个相等（987ae3c / cd6c761 / e3e8451）；`predictBranches` 默认 `True`（上游行为不变）、无 DADAO 专用逻辑；`false` 时 `predictBranch` 首行 return ⇒ 不调 `predict()`、不置 `triedToPredict` ⇒ `updateBranchPrediction` 早退，不建预测历史；`series` = 补丁文件集的字典序（即 `make_patch` 的 `sorted(...)` 产物，113 条集合相等、无重排）。
**分类**：`controlClassOf` 前缀 `br./jump_/call_/ret_/trap_/escape_` 与 `contracts/opcodes.yaml` 0x68–0x76/0x7E/0x7F 全族逐条对齐，无遗漏控制 id；`isMemRef` 由 `IsLoad||IsStore||IsAtomic` 派生；`isNop` 保持 false（契约无 `nop` id，仅 `swym`）；trace 仅一份 `isControl()`、无第二张前缀表；仓库内无 `DadaoNodeMinorCPU` 实现（仅任务书范围叙述）。
**接线**：se/fs 的 `timed` 分支显式 `mem_mode="timing"` + `NoncoherentXBar`+`SimpleMemory`；「只加 choice 会 fatal」由注入证实；`--two-phase`/`--wuming-cycles` 拒绝我单独实跑证实：SE minor `--wuming-cycles` rc=2、FS minor `--wuming-cycles` rc=2、FS `--two-phase` 本就不存在（rc=2）。
**边界**：完成区 14 行、自审 15 行；任务书无任何运行期目录/宿主绝对路径字样；改动集恰为完成区声明的 10 项（7 改 + 3 新增，`git status -uall` 审前/审后逐行一致）；私有树 clean、`se.py`/`fs.py` md5 与注入前一致；`spec/`、`contracts/`、`.tao/contracts/` 未动。
**非本件（KNOWN-RED）**：`check_converge` 的 `check_b6 1455/1436`（冻结基线漂移，其输入与本件改动集不相交）；`check-wuming-cycles` 的周期表 YAML 过期（本件未动该 YAML 与文档）。

**findings（非阻断）**
1. [中] 证据脚本第 7 段只覆盖 `--two-phase`，**未覆盖** minor 下 `--wuming-cycles` 的拒绝；自审表该行却写「run.sh 第 7 段：两开关均 rc=2」⇒ 引用不实。行为本身我已实跑证实（SE/FS 均 rc=2 且给理由）。修订：`run.sh` 第 7 段补两条断言（SE minor、FS minor 的 `--wuming-cycles` rc=2 + 理由串），并把自审该行复验证据改准。
2. [低] `src/cpu/minor/*.patch` 注释写入 ADR-0068 / DADAO 专有指涉；逻辑通用、可上游化，但提交上游前需改中性措辞。

**判决：Accepted**（验收命令块在本人重跑下全绿、硬约束逐条无违反；上述 findings 交 architect 收尾处置，不重开一轮）。

#### 第 2 轮 reviewer 验收（F1/F2 收尾复验）

**重跑（仓库根，本人执行）**
- 运行期证据目录内 `run.sh`：`phase=default checks=50 failed=0` → `RESULT: PASS (50 checks)`，rc=0；第 7 段新增 4 条全 PASS——SE minor `--wuming-cycles` rc=2 + `has no wuming cycle-table hook`（计数 1）、FS Tiny minor rc=2 + `has no effect with --cpu-type minor`（计数 1）。
- `run.sh --inject`：`phase=inject checks=60 failed=0` → `RESULT: PASS (60 checks)`，rc=0；两次注入按预期 FAIL（rc=2 / rc=1）、`cp`+md5 还原前后相等、还原后复跑回绿。
- 回归全绿：SE rc(minor)=rc(atomic)=0、guest stdout `same`、data reads 200 / writes 141、`branchPred.lookups_0::total=0`；FS Tiny rc=33=rc、`hmon-ok`=1；Vast×minor rc=2 + 明示后置 + 无 `GEM5_EXIT_CAUSE`；分类实例数与第 1 轮逐项相同（SE 298/126/2/16/1/13/3/0/70、FS 303/21/4/0/64/64/8/24/408，`noncontrol_global` 0）。

**F1**：`run.sh` 第 7 段确有 4 条新增断言（rc 与理由串双断言，均可达 FAIL）；自审表第 1 轮该行已改为「第 7 段仅证了 `--two-phase`…同类 `--wuming-cycles` 的断言缺，由第 2 轮 F1 补齐」，不再 overclaim；完成区计数同步改 50/60，与我实跑一致。
**F2**：`grep -c 'ADR-0068\|DADAO' patches/src/cpu/minor/*.patch` → 三个文件均 0；逻辑零改动：三补丁 `index` 前像与第 1 轮相同（9f7d4b7 / 5a557a2 / 562c3ee），差异仅注释与参数帮助串；基线 `git apply --check` 三个全过、index 后像与 `git hash-object` 相等（5152097 / 8b49884 / bff7351）；私有树对 8 个相关补丁 `apply --reverse` 全过、树 clean，`gem5.opt` 构建时间晚于源码改动（已重建）。
**门控**：`series` 与补丁文件集字典序集合相等（113 条、相对基线仅 +3 行，即 `make_patch` 的 `sorted(...)` 产物）；`check-patch-tree DADAO_SOURCE_ROOT=<私有 source 根>` rc=0（gem5 113 patch、12 套 489 patches OK、0 problem）；`check-index-blobs` rc=0（365 new-file OK）。
**边界**：完成区与两轮自审本轮未改；复验期间交付物已由 architect 提交为 `eca811ce9`（10 文件，与完成区声明逐项一致），提交后 `git status` clean、`git diff HEAD` 空 ⇒ 我复验的字节即提交的字节；本记录是该提交之上的新改动，待 architect 并入；`spec/`、`contracts/`、`.tao/contracts/` 未动；`se.py`/`fs.py` md5 与注入前一致。
**非本件（KNOWN-RED）**：`check_converge` 的 `check_b6 1455/1436`、`check-wuming-cycles` 的周期表 YAML 过期——与第 1 轮同值，输入与本件改动集不相交。

**判决：Accepted**（F1/F2 真实修复、回归无新问题；第 1 轮 findings 1/2 已闭环，无遗留阻断项）。
