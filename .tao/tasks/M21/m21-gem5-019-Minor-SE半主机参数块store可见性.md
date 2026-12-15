# m21-gem5-019: Minor-SE 半主机参数块读不到前序 store（ISS-m21-021）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-010`（FS 读方向 pending-store overlay 基线）、`m21-gem5-014`（FS 写方向）、`m21-gem5-012`（SE 侧 retry 机制参考）；与 `m21-chipyard-058` 不同组件，可并行
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：8–12 h（含重建与对拍）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树）

## 背景（ISS-m21-021 事实）

`m22-testcases-014`（fuzz gem5 腿）实证：同一 ELF 在 `--cpu-type minor` 下 `SYS_WRITE` 输出 0 B、`SYS_EXIT` 码恒 0；`--cpu-type timing` 下同一 ELF 输出 24 B / rc=122 正常。组件补丁自述 semihosting **pending-store overlay 只覆盖 FS，SE 侧未做**：SE 半主机在 `DadaoInst::execute()` 经 functional `PortProxy` 读参数块/缓冲区，看不到 Minor store buffer 中尚未提交的 store（`SYS_WRITE` 缓冲区为空；`SYS_EXIT` code 读 0）。与 `ISS-m21-001`（FS 读方向）同源，但 SE 读方向此前无 issue；`ISS-m21-016` 记了 SE 写方向未门控/重复辅助。

`tdd/fuzz` gem5 腿目前暂用 `timing` 规避；本任务修复 Minor-SE 侧语义，使 fuzz gem5 腿可在 Minor 下正常对拍，不阻断现有 fuzz 基线。

## 目标

1. 复现并定位：在私有 gem5 树复现 `--cpu-type minor` SE 半主机读参数块看不到前序 store（`SYS_WRITE`/`SYS_EXIT` 最小例 + fuzz 腿代表例）；标出 read/write 方向缺口与现有 FS overlay 的复用点。
2. 修复方案（最小、Spec-first，不改 ISA/契约语义）：
   - 优先在 SE 半主机访问 guest 内存前做 pending-store overlay（复用/对齐 FS 读方向机制；必要时补写方向与 retry，避免读旧值/丢值）；
   - 处理与 `DadaoMinorCPU`/LSQ 的交互（serialize/retry/overlay 时机），保证 `SYS_EXIT` code、参数块、缓冲区读写正确；
   - 顺带评估 `ISS-m21-016` 的同源项（两套 pending-store 辅助重复、SE 写方向未门控、field trace retry 丢记录）：可在本件最小收敛/登记，不扩大为无关重构。
3. 回归：Minor SE 修复后与 atomic/timing 语义一致；FS 275 Minor 不回归；不改 `sdd/`/`contracts/`；不改 `tdd/fuzz` 现有判据（如有必要只增 minor 腿可选）。

## 验收

1. 最小复现由红转绿：同一 ELF `--cpu-type minor` 的 `SYS_WRITE` 输出字节/QEMU golden 一致、`SYS_EXIT` code 正确；fuzz gem5 腿代表例（含 ISS-021 触发例）Minor 与 QEMU/Golden 一致，不再是 0 B/0。
2. 回归：`--cpu-type atomic/timing/minor` 三 CPU 对代表集一致；FS 275 Minor 不回归（或清楚列出基线 vs 修复差异，含 known-diff 口径）；`m21-gem5-010/012/014` 已修场景不回退。
3. 注入：关闭 SE overlay/改回旧读 ⇒ 最小例或断言红；`cp`+md5 还原并重建 ⇒ 回绿（真实输出/退出码）。
4. 门控：私有 gem5 树 `check-patch-tree --source-state gem5` OK、全量 patch-tree 0 problem、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`sdd/` 零改动；未提交/未 push；完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
5. 证据固定运行期证据目录 `run.sh`（含复现/回归/注入/门控）、日志与 `*_EXIT`；长跑后台；构建按 gem5 现有流程。

## 约束

- 只改 `sim/gem5/patches/**` + `sim/gem5/series`（如需）+ `sim/gem5/changelog.md` + 任务书；不改 `sdd/`、`tdd/` 语义（必要时只加测试脚本/证据）；不提交/不 push。
- 组件补丁用私有 gem5 树重建与导出（`tools/infra/private_source.sh gem5 m21-gem5-019` 或现行等价入口；共享树只读）；`cp`+md5 还原。
- 不改 Minor 流水线/LAZY 语义，不做无关重构；不动 `ISS-m21-016` 以外问题。
- 完成任务后关闭/更新 `ISS-m21-021`（及若一并解决的 `ISS-m21-016`）需按流程用证据确认，不凭记忆关闭。

## 待裁定

- 无（如修复必须改 `DadaoMinorCPU` 结构/契约语义导致大改，写本段由主会话转用户，不擅自扩 scope）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 rc=0（84 条 CHECK 全 PASS，142 s）：最小 SE 探针 QEMU golden 与 gem5 Minor/Timing 一致（`SYS_WRITE` 24 B 模式、`SYS_EXIT` rc=122；`SYS_ELAPSED` 写方向 intact）；fuzz gem5 腿 Minor 50/50 例 IDL 逐字段一致（seed 21014；ex000 rc=122、签名 24 B），前 5 例与 QEMU 签名/退出码一致；FS 275 镜像 Minor/Atomic/Timing 各 275/275，与修前基线逐例零差异；`ld.o_rrii_rd` 176 B、FS 写方向探针 Minor/Atomic intact；SE libc 代表例 5 例 Atomic/Timing/Minor 一致。`--inject` rc=0（25 条 CHECK 全 PASS，464 s）：关 SE overlay 重建 ⇒ 最小读探针 0 B/rc=0、与 QEMU 不一致；关 SE 写门控重建 ⇒ 写探针 rc=228 `elapsed CLOBBERED`；两次 `cp`+md5 还原重建后均回绿。`--gates` rc=0（14 条 CHECK）；主工作树实跑 rc=2 拒绝。
**修改文件**：`sim/gem5/patches/src/arch/dadao/{semihosting.hh,semihosting.cc}.patch`（改）；`sim/gem5/patches/src/arch/dadao/decode/{decode_table.inc,decode_assertions.inc}.patch`、`sim/gem5/patches/src/arch/dadao/exec/cfx_alloc.inc.patch`（按生成器重生成，路径前缀对齐，见新发现②）；`sim/gem5/changelog.md`；本任务书。`sim/gem5/series` 120 行未变。
**验收结果**：私有 gem5 树 `check-patch-tree --source-state gem5` OK（content=OK）；全量 patch-tree 0 problem（13 patch set / 548 patches）；`check-gem5-decode` 263/263+391/391+30/30+2/2 rc=0；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-manifests-guard` rc=0；`build_gem5.py` rc=0；`make_patch.py` 二次导出 0 written/120 unchanged；`sdd/`、`tdd/` 0 改动、未提交/未 push。
**新发现/坑**：① 根因：SE 半主机 `portProxyImpl` 用普通 `TranslatingPortProxy`，Minor LSQ 中已执行未写回的 store 对 functional 读不可见（`SYS_WRITE` 读 size=0、`SYS_EXIT` 读 code=0）；修法新增 `SemihostingSePendingStoreProxy`（逐翻译片段 functional 读后按 PA 调 `MinorCPU::overlayExecutedStores`），写方向门控去掉 `FsWorkload` 限定（SE 写服务也走 `hasPendingStores`+`SyscallRetryFault`，解 ISS-m21-016 同源项之一）。② 基线 `check-gem5-decode` 在分叉点即红（`sdd/` 迁移后生成器 provenance 路径变化，3 份 `.inc` stale；共享树同测一致），已按生成器重生成（仅注释/`contract_ref` 前缀路径变化，TSV 未变）。③ `tdd/fuzz/legs/gem5.py` 仍固定 timing，本件不修改；Minor 对拍用运行期 wrapper 覆写 `CPU_TYPE=minor`。④ SE Minor 下 `functional/{snprintf,string_memcpy,vfork}` 超时（120/180 s）为既有性能现象，代表例集排除。
**遗留问题**：ISS-m21-016 余下两项（`overlayPendingStores`/`hasPendingStores` 三队列遍历重复、field trace 激活时写方向 retry 走 `fieldTraceAbort` 留空记录）未修，按任务口径登记；ISS-m21-021 待按本证据关闭；`tdd/fuzz` gem5 腿切 Minor 需另立小任务（非本件范围）；SE Minor libc 长时例超时见新发现④；**非阻断 finding 处置（记档，不返工）**：①「patch 547→548」为数字笔误——master 与本分支现场各跑 `check_patch_tree.py` 均 548 patches OK、本任务未增删 patch 条目（`series` 120 行未变），完成区已按 548 如实；② 基线 `PROVENANCE.txt` 记 `private_source_dirty=2` 却未列脏文件名（基线仍可信：基线读探针 0 B/rc0 证明修复当时未在场、FS 基线 275 全绿），建议后续补记脏文件清单。

## 审阅记录

#### 第 1 轮 engineer 自审

自审方式：逐行审查 5 个补丁/生成物与证据脚本；以最小探针基线红绿、50 例 fuzz、FS 275×3、注入红绿与门控重跑取证。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 最小读探针初版参数 store 距 trap 太远，Minor 基线不红；lds `.data` 偏移多 1 字节 | ✅已修 | 把最后一次参数 store 紧贴 trap；lds 用 `*(.data)` 修正数据段 | 基线 Minor 0 B/rc=0、Timing 24 B/rc=122；修复后 Minor 与 QEMU 一致 |
| F2 SE 写方向未门控（ISS-m21-016 同源项） | ✅已修 | 写门控去掉 `FsWorkload` 限定，覆盖 Minor SE/FS | 写探针基线/注入 rc=228 `elapsed CLOBBERED`，修复/还原 rc=0 `elapsed intact` |
| F3 `run.sh` fuzz 签名非零断言把 `"yes"` 与 Python `True` 比较 | ✅已修 | 表达式改为输出 `"yes"`/`"no"` | 默认段 84/84 PASS |
| F4 分叉点 `check-gem5-decode` 已红：3 份 `.inc` 因 `sdd/` 迁移路径前缀 stale（共享树同测） | ✅已修 | 生成器重生成 3 个生成物并导出补丁；TSV 未变 | `gen_decode_table --check` rc=0；`check-gem5-decode` rc=0；基线漂移日志留证据 |
| F5 注入还原若用 git 会破坏未提交改动；阶段目录复用风险 | ✅已修 | 注入段独立 `inj/` 目录；备份/还原全程 `cp`+md5 并查私有树 diff 空 | `--inject` 25/25 PASS；私有树 `git status` 为空；`make_patch` 二次导出 0 written |
| F6 SE 代理是否绕过翻译/缓存或误伤 atomic/timing | ✅已核实 | 复用 `TranslatingPortProxy::tryOnBlob` + `translateFunctional`，按片段 PA 叠加；SE atomic/timing 与 FS 分支逐字未改 | 读/写探针 Timing 与 QEMU 一致；275×3 与基线零差异；FS 探针 intact |
| F7 ISS-m21-016 另外两项（辅助遍历重复、field trace retry 丢记录） | ⏸登记 | 未扩大重构；按任务口径登记遗留 | 任务书遗留段记录，待架构师处置 |
| F8 主工作树拒绝与 `--gates` 模式未验 | ✅已验 | 在任务 worktree 根跑 `--gates`；主工作树实跑同一脚本 | `--gates` rc=0（14/14）；主工作树 rc=2 拒绝 |

判决：全部 finding 已修或按口径登记；实现、证据与门控在本人重跑下通过，状态置「待验收」。

#### 第 1 轮 reviewer 验收

独立复核（只读复核；命令在任务 worktree 根执行，下列输出/退出码均为本人终端实跑）：

- **修复审读**：`semihosting.hh.patch` 新增 `SemihostingSePendingStoreProxy : TranslatingPortProxy`，`tryReadBlob` 与基类逐行同构（`translateFunctional`→`tryOnBlob` 的故障重试语义保留），仅在每个翻译片段 `readBlobPhys`（经 `tc->sendFunctional`，与原代理同一条功能访问路径）之后按 `range.paddr` 调 `MinorCPU::overlayExecutedStores`；`LSQ::overlayPendingStores` 按 storeBuffer→transfers→requests 由旧到新叠加、按 `tid` 过滤，读方向、多地址段、跨页边界均正确。SE 分支仅 `dynamic_cast<MinorCPU*>` 命中才启用，atomic/timing 回落原 `TranslatingPortProxy`，FS 分支与写路径逐字未改（`git diff` 核对）。`semihosting.cc` 写门控去掉 `FsWorkload` 限定后仍以 `minor != nullptr && hasPendingStores(tid)` 为前提，经既有 `retryPending_`→`SyscallRetryFault` 重试；SE/FS 统一、atomic/timing 不触发；写服务（`SYS_READ` 等）与读服务（`SYS_WRITE`/`SYS_EXIT`）两条路径均被覆盖。
- **重跑（本人）**：运行期证据目录内 `run.sh` 默认段 rc=0（`checks=84 failed_checks=0 elapsed=150s`；读探针 minor/timing rc=122/24 B、写探针 `elapsed intact`、fuzz 50/50 且 ex000 rc=122/24 B、`compared=5 mismatches=0`、FS 275×3 各 `pass=275` 且 `diffs=0 regressions=0`、SE libc 代表 5 例三侧一致）；`--inject` rc=0（`checks=25 failed_checks=0 elapsed=457s`）；`--gates` rc=0（`checks=14 failed_checks=0`）；主工作树实跑同一脚本 `rc=2` 拒绝。
- **门控现场**：`check-patch-tree --source-state gem5` OK（`content=OK`）、全量 `13 patch set(s), 548 patches OK`、`check-gem5-decode` `GEN_DECODE_RC=0`/`CHECK_DECODE_RC=0`（263/391/30/2 全 PASS）、changelog/index-blobs/knowledge/manifests rc=0；基线红独立复现：共享树 `gen_decode_table.py --check` rc=1（3 份 stale）、私有树 rc=0（263 rows）；`check_task_number_refs.py --root .` PASS。
- **附带 3 份 `.inc`**：补丁 diff 仅注释与 `contract_ref` 路径前缀（`contracts/`→`sdd/data/`、`spec/`→`sdd/spec/`）共 3 行 × 3 文件，无 TSV/编码位变化；`series` 120 行未变、gem5 补丁文件 120 个（与 master 相同）。「patch 547→548」**非本任务产生**：master 与本分支现场各跑 `check_patch_tree.py` 均 `548 patches OK`，547 不可复现。
- **独立注入（本人，非 engineer 脚本）**：私有树 `semihosting.hh` 删 SE 代理的 `overlayExecutedStores` 一行（注入前 `cp` 备份 md5 `f9cf6237…` → 注入后 `9b0b858a…`）⇒ 重跑同一 `run.sh` **rc=1，`checks=84 failed_checks=14`**（读探针 `expected=122 actual=0`、`byte count 0`、fuzz 腿红）；`cp` 还原 md5 相等、私有树 `git status` 空 ⇒ 重跑 `run.sh` rc=0 回绿。
- **边界**：变更集恰 7 文件且全在 `sim/gem5/{patches/**,changelog.md}` + 任务书内；`sdd/`/`tdd/` 0 改；无 commit、无 staged、无 upstream（未 push）；HEAD `9119b3327` 未动；任务书无运行期路径、完成区 8 行、状态`待验收`。未跑全量（fuzz 50 例、FS 275 全集、libc 代表 5 例）符合本任务验收口径，全量交 `longrace`。

**Finding（非阻断，文档级）**：① 汇报口径「patch 547→548」与现场不符（两处实跑均 548、本任务未增删 patch 条目），属数字笔误，请在收尾提交更正；② 基线 `PROVENANCE.txt` 记 `private_source_dirty=2` 却未列文件名（基线仍可信：基线读探针 0 B/rc0 证明修复当时未在场、FS 基线 275 全绿），建议补记脏文件清单。

**判决：Accepted**。`ISS-m21-021` 建议凭本证据关闭；`ISS-m21-016` 余下两项（三队列遍历重复、field trace retry 丢记录）已由 `m21-gem5-023` 承接，其目标 2 所指「SE 写方向未门控」已被本件解决，建议 023 背景按实际更新后由架构师关闭 016 的该项。
