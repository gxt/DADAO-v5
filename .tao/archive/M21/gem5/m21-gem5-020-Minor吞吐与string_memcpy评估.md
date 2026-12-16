# m21-gem5-020: Minor 吞吐评估（string_memcpy/--num-threads，ISS-m21-009）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-019`（同组件串行，合入后）；gem5 SE 基线（`m21-gem5-017`）
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：8–12 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树）

## 背景（ISS-m21-009）

`functional/string_memcpy` 在 64 上下文下 atomic 72 s vs Minor >180 s；已知记录为“并入 Minor `--num-threads`/吞吐评估，不单立缺陷”。需查明差距来自工作负载并行度/调度还是 Minor 流水线/内存模型，给出评估与最小修复/结论。

## 目标

1. 复现 `functional/string_memcpy`（与相关 64 线程用例）atomic vs Minor 的墙钟/模拟拍数/并发上下文；测量 `--num-threads` 与负载并行度的影响，定位差距来源（Minor 调度/fetch、内存系统、SE 锁/系统调用、统计口径等）。
2. 给出可复现的测量报告与结论；若为可修的结构性瓶颈，按最小改动修复并回归；若为预期行为/非缺陷，写清判据并关闭 issue（该处置需 reviewer/主会话确认）。
3. 不改 ISA/契约语义；不改 `sdd/`；只改 `sim/gem5/patches/**`（如需）+ `sim/gem5/series`/`changelog.md` + 任务书；测试/证据脚本落运行期证据目录。

## 验收

1. 复现基线（atomic 72 s / Minor >180 s 现场确认或用时说明）与根因定位表（墙钟/模拟拍数/上下文并发/线程参数）。
2. 若改代码：回归 gem5 SE/FS 代表集与既有吞吐探针不回退；注入（关修复/改回）⇒ 测量或断言红，`cp`+md5 还原绿；若不改代码：给出明确的“非缺陷/预期”证据与后续建议。
3. 门控：私有 gem5 树 `check-patch-tree --source-state gem5` OK、全量 patch-tree 0 problem、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`sdd/` 0 改；未提交/未 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据固定运行期证据目录 `run.sh`（含复现/测量/回归/注入/门控）、日志与 `*_EXIT`；长跑后台；构建按 gem5 现有流程。

## 约束

- 只改 `sim/gem5/patches/**` + `sim/gem5/series` + `sim/gem5/changelog.md` + 任务书；组件补丁私有树重建/导出；不提交/不 push。
- 测量口径明确（模拟拍数 vs 墙钟、线程数、主机负载）；不编造数字。

## 待裁定

- 无（若需要改 gem5 调度/内存默认参数且影响语义，写本段交主会话/用户）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 rc=0（63 项 CHECK 全 PASS）；`--measure` rc=0、`--inject` rc=0（12 项 CHECK：注入全上下文 host 比 2.89 红，`cp`+md5 还原重建 0.985 绿）、`--gates` rc=0（16 项）。基线复现：`functional/string_memcpy` 全量 atomic n=64 72.62 s rc=0；基线 Minor n=64 180 s 超时（仅推进 48M cycles），修复后同 180 s 推进 224M cycles（仍超时）；max-inst 2M 基线 Minor n1/n64 11.96/40.14 s（3.36×）→ 修复后 10.93/10.93 s（1.00×），cycles 13,801,658、insts 2,000,000 逐字段不变；`probe-spin` 200k 基线 3.63/12.86 s → 3.33/3.35 s；IntMM n1/n64 基线 36.58/122.45 s → 33.28/33.82 s（cycles 33,478,518 / insts 7,911,879 与基线一致）。回归：SE libc 9 例（含 4 个 pthread 例）atomic/timing/minor 全 pass 且一致；FS 275 镜像 Minor 275/275；m21-gem5-019 探针 minor/timing 与 QEMU golden 一致（24 B/rc=122、elapsed intact）；m21-gem5-017 探针 atomic forkprobe 59/59、execmem ok。
**修改文件**：`sim/gem5/patches/src/cpu/minor/{cpu.cc,cpu.hh,fetch1.cc,fetch2.cc,decode.cc,execute.cc,lsq.cc}.patch`（4 改 + 3 新增）、`sim/gem5/series`（120→123）、`sim/gem5/changelog.md`、本任务书；运行期证据目录内 `run.sh`、`measure.py`、`probe/`、`probe_se_*`。
**验收结果**：根因定位：64 上下文单线程 SE 运行下 Minor 各阶段每拍遍历 `numThreads` 且 `roundRobinPriority` 每拍分配向量、`LSQ` 每笔访存遍历 `numThreads`、SE `checkInterrupts` 每拍遍历全部上下文；修复后同一模拟拍数/指令数下 n64/n1 host tick rate 由 0.30–0.34× 升至 ~1×（3.35× 提速）。剩余差距为模型本身：`string_memcpy` Minor cpi 6.90 vs atomic 1.00，其中零访存延迟 cpi 3.77（内存系统约 3.13 cycles/inst，无 cache 取指往返），余为单发射/无分支预测流水线；全量 Minor n64 仍 >180 s 属预期（投影 ~581M cycles ≈ 7.5–8 min），非缺陷。
**新发现/坑**：① 默认 SE `--num-threads 64` 只激活 1 个上下文（其余 Halted），但旧 Minor 在 fetch1/fetch2/decode/execute 与 LSQ snoop 每拍/每请求按全部上下文扫描，是 64 上下文 3.3× 慢的根因；② `Execute::checkInterrupts` 在 SE 遍历全部上下文的循环恒返回 InvalidThreadID（`BaseCPU::checkInterrupts` 恒 `FullSystem && ...`）；③ `string_memcpy` 差距由「模拟 cpi 6.9×」×「64 上下文 host 开销 3.35×」叠乘；④ SE Minor 下 m21-gem5-017 `forkprobe`/`execmem` 在基线与修复后同点 `ILLI` panic（既有现象，非本任务引入），017 探针按 atomic 回归；⑤ 默认 FS/SE 现有 `--cpu-type` 不变，未改任何调度/内存默认参数或语义。
**遗留问题**：ISS-m21-009 建议按「预期性能差异（Minor 单发射/无 BP + 无 cache 内存系统）+ 已修结构性 host 开销」由主会话/reviewer 确认后关闭（本任务未改 issue 台账）；本件只改 `sim/gem5` 补丁，未改 `sdd/`/`tdd/`，未提交/未 push；**非阻断发现处置（记档，不返工）**：① REPORT 全量 atomic「72.62（wall 74.5）」vs 顶层基线 TSV `wall 72.512 / host 69.99` 为 0.1 s 级文档笔误、结论不变，后续统一；② 复核重跑会 `rm -rf` 阶段目录/env/build 日志，engineer 顶层 `run-*.log`/`*.EXIT`/`REPORT.md`/`measurements*.tsv` 验收前后 md5 SAME；③ 同源重建 `gem5.opt` 字节不稳（md5 变），按 patch-tree `content=OK` + 模拟量逐字段判等价；④ 激活集只增不减，若将来不经 `activateContext` 置 Active 或在 `startup()` 后反序列化上下文需复核（当前仓库无 checkpoint restore 用法）。**SE Minor 下 017 `forkprobe`/`execmem` 的 `panic: DADAO ILLI`** 为基线与修后同点既有现象，建议另立 P3 issue/任务跟踪（主会话处理）。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查方式**：逐行审查 7 个补丁（激活集维护、`findRoundRobin` 顺序/无分配、各阶段与 LSQ 扫描范围、SE interrupt 早退）及证据脚本；用基线同树（019 私有树同 tree hash）vs 修复后的逐字段模拟拍数/指令数对照、功能回归、注入红绿与门控重跑取证。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 激活集需覆盖反序列化/FS 全激活上下文 | ✅已修 | `startup()` 扫描非 Halted 上下文登记；`activateContext` 首次登记 | FS 275 Minor 275/275；SE libc 9 例三 CPU 一致 |
| F2 `findRoundRobin` 必须保持原 RoundRobin 过滤顺序且不分配 | ✅已修 | 有序激活集 + `upper_bound` 环绕遍历，替换 5 处向量调度 | probe/string_memcpy/IntMM n1/n64 的 simTicks/cycles/insts 逐字段相同 |
| F3 SE `checkInterrupts` 早退是否改语义 | ✅已核实 | `!FullSystem` 直接返回；`BaseCPU::checkInterrupts` 恒 `FullSystem && ...` | SE 回归 9 例与 019 探针全绿 |
| F4 LSQ snoop 仅遍历激活上下文是否漏状态 | ✅已核实 | 未激活上下文无 monitor/LLSC 状态；`handleLockedSnoop` 对 DADAO 为 no-op | pthread 例/FS 275/探针全绿，模拟拍数不变 |
| F5 注入阶段需独立目录且禁 git 还原 | ✅已修 | `inj/` 独立 phase；`cp` 备份 + md5 对账、`git diff` 非空/还原空检查 | `--inject` 12/12 PASS，注入比 2.89、还原比 0.985 |
| F6 证据脚本 rc 断言取错（mrun rc vs JSON rc；timeout 布尔拼写） | ✅已修 | 改为读取 JSON `d["rc"]`/`d["timed_out"]` | 默认段 63/63、`--measure` 全 PASS |
| F7 需验证主工作树拒绝与门控变更集口径 | ✅已修 | `run.sh` 增加主工作树拒绝检查；变更集取 merge-base ∪ status | 拒绝 rc=2；门控 16/16 PASS |

**判决**：全部 finding 已修/核实；默认段、--measure、--inject、--gates 与功能回归在本人重跑下通过，状态置「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 仓库根执行运行期证据目录内 `run.sh`，退出码取被检命令自身）：
- `--gates` rc=0，16/16 PASS（6.6 s）；同一脚本在主工作树执行 → rc=2（`refusing to run in the main worktree`），我独立复跑确认。
- 默认段 rc=0，63/63 PASS（两轮 210 s / 309 s）：SE libc 9 例三 CPU `mismatches=0`、FS 275/275、019 探针 24 B/rc=122、017 forkprobe 59/59、execmem ok、IntMM 与基线模拟量 same。
- `--measure` rc=0，11/11 PASS（284 s）：全量 atomic n=64 rc=0（84,215,429 cycles / 84,215,424 insts / cpi 1.000000）；Minor n=64 180 s 超时复现（heartbeat 224,000,000,000 ticks）；max2M Minor 13,801,658 / 2,000,000 / 6.900829，零延迟 7,547,595 / 3.773798，IntMM 33,478,518 / 7,911,879 / 4.231424 —— 与任务书逐字段一致。
- `--inject` rc=0，12/12 PASS：注入比 2.890 红；`cp` 备份回写 + md5 相等（`cab613589643353cae78496002ddd9f1`）+ 私有树 DIRTY=0，重建后 0.997 绿。
- **独立反例注入（我自选锚点，非 engineer 的 `noteContextActivated`）**：去掉 `MinorCPU::startup()` 的 Halted 过滤、登记全部上下文 ⇒ 重建后默认段 **rc=1、7 CHECK FAIL**（probe ratio 2.845、string_memcpy 2.891、IntMM 2.758 + patch-tree 4 项）；`cp`+md5 还原、树 DIRTY=0，重建后 **rc=0、63/63 PASS**。
- **基线抽样（我自选，用 019 同源私有树二进制）**：probe n=1 3.72 s / n=64 13.04 s = **3.505×**，cycles 4,631,321 / insts 1,206,637 与修后逐字段相同 ⇒ 修前结构性 host 开销独立复现。

**实现核验**：`findRoundRobin`（`upper_bound` 环绕）与原 `roundRobinPriority`+谓词过滤在 20,000 随机用例（priority 未激活、谓词空、环绕、单线程）**0 mismatch**；`activateContext` 先登记再走 BaseCPU reset 早退（保守多登记无害），`SimpleThread::activate` 必经 `MinorCPU::activateContext`，`startup()` 补登非 Halted 覆盖 FS/克隆场景；`Execute::checkInterrupts` 早退与原 SE 行为等价（`BaseCPU::checkInterrupts` 恒 `FullSystem && …`，原循环在 SE 恒回 `InvalidThreadID`）；LSQ snoop 只扫激活集（未激活上下文无 monitor/LLSC 状态，DADAO `handleLockedSnoop` no-op）；SingleThreaded/Random 分支语义未变；残留 `numThreads` 循环仅 drain/minorTrace 等非每拍路径。输入绑定：`check-patch-tree --source-state gem5` → `HEAD=b40bbdd2bcb9 count=1 clean=True content=OK`，全量 13 patch set / 551 patches OK；019 基线源树 hash `9fb52625fd659c084534633575316beddf16d295` 与 REPORT 一致；`series` 120→123 与补丁文件 120→123 一一对应，无额外源码改动。

**约束核验**：变更集（未提交 ∪ base..HEAD）= 10 文件（7 补丁 + `series` + `changelog.md` + 本任务书），与完成区「修改文件」逐项对账一致；`sdd/`/`tdd/` 0 改；无 commit、无 staged、HEAD `e73812df01a253329d2db79d5a94111772ce52d2` 未动、未 push；验收前后 `git status -uall` + 10 文件 md5 快照 **逐行/逐项相同**；私有树 DIRTY=0；完成区 9 行 ≤30、任务书无运行期路径（grep 0 命中）、`check_task_number_refs` 0 hits、新增注释为事实/契约型（无任务号人名日期）；状态「待验收」、台账进行中行在；证据脚本非恒真（同脚本注入即红）。

**发现（不阻断，文档级）**：① REPORT 全量 atomic 记「72.62（wall 74.5）」，顶层基线 TSV 记 wall 72.512 / host 69.99 —— 0.1 s 级笔误，结论不变，请 architect 收尾统一；② 本复核按脚本设计重跑了默认/`--measure`/`--inject`/`--gates`，其阶段目录与 env/build 日志被脚本 `rm -rf` 后重建；engineer 的顶层 `run-*.log`/`*.EXIT`/`REPORT.md`/`measurements*.tsv` 验收前后 **md5 SAME**（原 env 值仍在 `run-*.log` 头部），复核日志另存任务专属运行期临时目录；③ 同源重建 `gem5.opt` 字节不稳（md5 变），按 patch-tree `content=OK` + 模拟量逐字段判等价，与 REPORT 口径一致；④ 激活集只增不减，若将来引入不经 `activateContext` 的状态置 Active、或在 `startup()` 之后反序列化上下文需复核（当前仓库无 checkpoint restore 用法）。

**判决**：**Accepted**（快检查全量自跑 + 长跑证据输入绑定/自选抽样/独立注入红绿全过，硬约束无违反）。建议按本报告关闭 **ISS-m21-009**（结构性 host 开销已修，剩余为 Minor 单发射/无 BP/无 cache 内存系统的模型预期差异，非缺陷）；SE Minor 下 017 `forkprobe`/`execmem` 的 `panic: DADAO ILLI` 为基线与修后同点的既有现象，建议另立 P3 issue 跟踪（本件不阻断、未改 issue 台账）。
