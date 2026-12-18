# m24-chipyard-005: docs/core-* 平台存储与指令拍数区分

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-infra-014`、`m24-chipyard-003`、`m24-chipyard-004`
**可并行分片**：否（统一改 `docs/core-*`）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-18 提醒：`docs/core-*` 必须区分 **Kaiwu-Tiny / Kaiwu-Vast 两个平台的存储差异**，**实际指令拍数差别很大**。现状核查：`core-wuming-cycle-model.md` 标题/正文以 Tiny 探测为主，§5 多处把 Vast 写「同 RTL」，与 `core-wuming-latency-and-fmax.md` 实测的 Vast `ld`/`st`/`ldm`/`stm` 比 Tiny 多 3–9 拍不符；`core-wuqing-cycle-model.md` 只基于 `WuqingTinyTraceConfig`（Tiny 无 cache/MMU），Vast 仅在 `core-wuqing-microarch.md` 附录 F 提结构无拍数；`core-gewu-machine-state.md` 的存储/拍数说明未集中对照两平台；`core-implementation-tiers.md` 的平台能力与拍数关联不够明确。需统一更新 `docs/core-*`，明确平台存储组成、取指/访存路径、测量配置和拍数口径，避免把 Tiny 数字套到 Vast 或反之。

## 目标 / 范围

1. **平台存储差异事实表（至少覆盖所有 `docs/core-*` 相关册并互相引用）**：
   - **Kaiwu-Tiny**：无 cache/MMU/PTW/TLB；BootROM 8 KiB + 主 SRAM 256 KiB + hmon SRAM 8 KiB；取指/访存直连 SRAM（无 cache/TLB 维护语义）；wuqing/wuming Tiny 实测口径。
   - **Kaiwu-Vast**：BootROM 64 KiB + PA RAM 1 GiB（VA 经 PTW 访问）+ smon/hmon 各 64 KiB + 7×8 KiB cfx SRAM；每侧 64 KiB L1 I/D `GewuCache`（VPO 索引/PA tag，I 只读、D write-back+write-allocate，8 beat 行填充/回写）、共享 `GewuPtw`/TLB/PTE 缓存；取指四路径（BootROM、hmon/mode SRAM 旁路、内存窗口 TLB+I-cache 命中/缺失、A/D 等）、访存路径（TLB+D-cache 命中/缺失/写回、直接物理 beat 等）；写清各路径拍数证据与测量配置，不把 Tiny 表当 Vast 表。
2. **逐册更新（7 册按需）**：
   - `docs/core-wuming-cycle-model.md`：标题/状态/口径明确测量平台（Tiny）与 Vast 不适用；§3/§5 把「Vast 同 RTL」改为平台区分（Vast 访存/fetch 差异引用实测或明确未测，不用 Tiny 值冒充）；修正 `ld`/`st` 等与 `core-wuming-latency-and-fmax.md` 的口径差（含/不含 EXEC）说明；加平台对照摘要与读数指引。
   - `docs/core-wuming-latency-and-fmax.md`：确认 Tiny/Vast 分节与平台存储说明完整；Vast 节明确仅 hmon SRAM 路径实测，BootROM/内存窗口 I-cache 命中/缺失与「Gewu 结构重整后内存窗口拍数未重测/见机器状态册」；总拍表与 cycle-model 口径差保持显式；补平台存储差异与典型族对照摘要。
   - `docs/core-wuqing-cycle-model.md`：标题/口径明确数据来自 `WuqingTinyTraceConfig`（Tiny 无 cache/MMU/SRAM），Vast（PTW+L1 cache+PA RAM）不套用 Tiny 拍数；如无 Vast 实测，明确登记「未测/不得外推」，不伪造数值；交叉引用微架构附录 F。
   - `docs/core-wuqing-microarch.md`：前言/约束/附录 F 明确 Tiny/Vast 两套存储与流水行为；补平台存储能力对照表（Tiny SRAM 直连 vs Vast PA RAM + PTW + 64 KiB L1 I/D + 64 KiB mode SRAM 等）与拍数影响说明；确保 §1–§7 的 Tiny 口径不被误读为 Vast。
   - `docs/core-gewu-machine-state.md`：补/校正平台存储与拍数章节（Tiny vs Vast 存储、cache/PTW、取指/访存差异与实测引用；与 `core-wuming-*`、`core-wuqing-*` 一致；时间源待裁口径若 `m24-chipyard-004` 已改则随其口径）。
   - `docs/core-gewu-structure-rocket.md`：如涉及 Vast 约束/路径，明确平台范围与存储前提；补指针到平台对照，不改结构设计结论。
   - `docs/core-implementation-tiers.md`：把平台轴（Tiny/Vast）存储能力（cache/MMU/PTW/SRAM 几何）与拍数差异指向对应周期册，避免读者只看核型号不看平台；同时修正过时状态描述（gem5 现行为 `AtomicSimpleCPU` 功能参考 + `MinorCPU` 时序参考，`TimingSimpleCPU` 已退役；`wuqing` 已有 RTL，`wuxing` 尚无 RTL）。
3. **数值与真源纪律**：所有拍数只引用现有实测/文档来源（`docs/core-wuming-latency-and-fmax.md`、`docs/core-wuqing-cycle-model.md`、`docs/core-gewu-machine-state.md` 现有实测/任务证据）并标口径/平台；没有实测的（如 Wuqing Vast 逐指令周期、Gewu 重整后 Vast 内存窗口拍数）明确写「未测/不得外推」，不编造；若发现现有文档数值互相矛盾，按最强实测证据统一并在任务书列出修正。
4. **验证**：文档门控（`make check-knowledge-refs`、`check-index-blobs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`docs/check_gewu_rocket_structure.py` 如涉及）rc=0；证据脚本落运行期证据目录 `run.sh` 默认段 rc=0（检查各册平台存储/拍数锚点、关键矛盾词已清除如「Vast 同 RTL」、无任务号/运行期路径）、注入（删/改一处平台区分或恢复旧矛盾表述 ⇒ 检查红）`cp`+md5 还原回绿、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`。

## 验收标准

1. 每册 `docs/core-*` 开头或专门章节可一眼区分 Kaiwu-Tiny 与 Kaiwu-Vast 的存储组成（cache/MMU/PTW/SRAM/PA RAM/BootROM）与受影响拍数口径；wuqing/wuming 周期册不再把 Tiny 表当 Vast 通用值。
2. 典型指令平台对照（至少 `add.si`、`shl.o`、`ld.o`、`st.o`、`ldm/stm`、`mul`、`div`、`ftadd`、`ftdiv` 等）在已有实测范围内列清 Tiny/Vast 取指/执行/总拍或明确「未测」；无编造数字。
3. 文档间无明显自相矛盾（口径差必须显式说明）；门控与证据脚本合规；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 只改 `docs/core-*.md` + 本任务书；不改 `sdd/spec`/`sdd/contracts`/`sdd/data`、RTL/补丁、测试、其它文档；不改语义/拍数契约；与 `m24-chipyard-003`/`004` 串行（同组件文档，避免冲突）；不 commit/push；临时目录按 `AGENTS.md` §8。不得把任务号/具体 `.work/**` 路径/宿主绝对路径写进文档正文。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 rc=0（pass=14 fail=0）；`run.sh --inject` rc=0（pass=40 fail=0，A/B/C 三路内容注入 + D 路 changeset 越界注入均 RED→`cp`+md5 还原回绿，独立阶段目录）；主工作树直接运行 rc=2（拒绝）；裸 `make check` 仅 `check-patch-tree` 红（共享源树未含 stacked 003/004 补丁，20 problem，本任务未改 hdl），以运行期私有 stacked 源树复跑 `check-patch-tree` rc=0（550 patches）；`make check`（私有源）仅 `check-milestones-fresh` 红 5 项（m24-chipyard-005 台账 A1/R1、m24-chipyard-004 A1/R1、m24-fpga-001 R1，皆 stacked/他人 worktree 所致，非本任务文档内容）。
**修改文件**：`docs/core-implementation-tiers.md`、`docs/core-wuming-cycle-model.md`、`docs/core-wuming-latency-and-fmax.md`、`docs/core-wuqing-cycle-model.md`、`docs/core-wuqing-microarch.md`、`docs/core-gewu-machine-state.md`、`docs/core-gewu-structure-rocket.md`、本任务书。
**验收结果**：文档锚点检查 7 册 91 锚点 PASS；`gen_wuming_cycles.py --check` rc=0（263 id、`sdd/data/wuming-cycles.yaml` 表体一致）；`docs/check_gewu_rocket_structure.py` PASS；`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-index-blobs`/`check-task-number-refs --check`/`check-milestone-residue --check` 均 rc=0；变更集 = 未提交 ∪ `BASE..HEAD`：`STACK`=004 base `5aca1f2bd`，本任务 8 文件 = `STACK..HEAD` 已提交 8 + 工作树未提交 1（任务书返工）去重后 8（`BASE..STACK` 继承 19 白名单内、去重并集 23），本任务集无 spec/contracts/data/RTL 改动（继承补丁属 003/004）；`run.sh` 打印 `git status`、`STACK..HEAD`、`BASE..STACK`、`BASE..HEAD`、union；注入 A 删 `未测、不得外推`、B 恢复旧 tier 矛盾、C 恢复旧 `Vast 同 RTL`、D 临时改越界文档 `docs/README.md` 触发 changeset 检查失败，每路注入后 `git diff --name-only` 非空、md5 变更、检查 rc=1，`cp`+md5 还原后 rc=0。
**新发现/坑**：④ 本任务 8 文件被 architect 提交到 HEAD 后，`run.sh` 变更集须按 `STACK..HEAD`（本任务已提交）+ `git status`（本任务未提交）去重识别 8 文件，`BASE..STACK` 才是 stacked 继承；不能假设本任务文件都在未提交区；注入 D 用越界文档改动证明 changeset 断言可达 FAIL。① `core-wuming-cycle-model.md` 是 `gen_wuming_cycles.py` 输入，直接改 §2/§3/§5 解析行会改变生成物行号/内容，而本任务不改 `sdd/data`；平台对照只改 §5 非解析单元格并在文末追加 §8（不改解析行行号），`--check` 保持 rc=0。② 口径差：`core-wuming-cycle-model.md` §3 的 C 类 `ld 6 / st 7` 为 `EXEC` 之后到写回完成（不含 `EXEC` 拍），D 类 `1×N+5×beats` 为模型本体；`core-wuming-latency-and-fmax.md` 含 `EXEC` 拍（`ld 7 / st 8`、`ldm.o` N=3 实测 21、`stm.o` N=3 主峰 22），已在两册与机器状态册 §1.4 显式说明并以 latency 册含 `EXEC` 实测作跨平台对照口径。③ 修正旧矛盾：`core-implementation-tiers.md` 过时的 gem5（仅 Atomic）与 RTL 状态（wuqing 无 RTL）描述、`core-wuming-cycle-model.md` §5 多处「Vast 同 RTL」、`core-gewu-machine-state.md` 取指 `F_w` 定义/表值与 latency 册口径不一致。
**遗留问题**：无（`wuqing` Vast 逐指令周期、`wuming` Vast 内存窗口重整后拍数按任务要求明确标未测/未重测，不编造）。

## 审阅记录

### 第 1 轮 engineer 自审（自主逐行）

范围：7 册 `docs/core-*.md` 改动、运行期证据目录内 `run.sh`/`doc_check.py`、任务书。逐项核对平台存储/拍数数字来源、口径差、旧矛盾清除、生成器输入一致与无任务号/运行期路径。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 机器状态 §4.1/§4.2 `F_w` 仍以 `fetchresp latency` 计，与 latency 册含请求的取指列混用且旧值 2–3 | ✅已修 | `F_w` 定义为含 1 拍请求 + latency（Tiny 4 / Vast hmon 旧 7 当前 mul 4 / BootROM 5 / 重整前内存窗口 6），四方案表与公式同步 | `§1.4`/`§4.2`/`§4.4`/`§7` 与 latency 册 §2/§3/§4 逐值一致；`doc_check` PASS |
| F2 `core-wuming-latency-and-fmax.md` 仍写「gem5 周期表已重标」与「gem5 仅 Atomic」旧 tier 描述 | ✅已修 | latency 册改为 chipyard RTL 周期模型重标、gem5 不再消费；tiers 改 Atomic/MinorCPU 现行 + TimingSimpleCPU 退役 + wuqing 有 RTL/wuxing 无 RTL | `doc_check.py` 无 `gem5 只有`/`wuqing / wuxing 尚无 RTL` 旧词；`doc_check` PASS |
| F3 `core-wuming-cycle-model.md` §5 残留 Vast 6/7–8 等无路径/旧值 | ✅已修 | 逐行改 `Vast hmon` 实测（`add.si` 8、`shl.o` 9、`ld` 17、`st` 18、`ldm` 17/37、`stm` 18/38、`div.uo` 72、`ftadd` 14、`ftfma` 18、`ftdiv` 38），`call`/`ret`/块复制标未测 | `gen_wuming_cycles.py --check` rc=0；行 139–151 与 latency 册 §2/§3 对照 |
| F4 `ld`/`st` 两册差 1 拍与 D 类逐样本差未在配置处集中说明 | ✅已修 | cycle-model 文首/§5/§8、latency §8、machine-state §1.4 显式说明含/不含 `EXEC` 与 D 类模型本体 vs 含 `EXEC` 实测（不改生成器输入行） | `gen --check` rc=0；`doc_check` 断言 `不含 EXEC 拍` PASS；三册口径一致 |
| F5 证伪脚本可达 FAIL 与还原纪律 | ✅已修 | `run.sh` 三段注入（删 `未测、不得外推`/恢复旧 tier 矛盾/恢复 `Vast 同 RTL`），独立 `phase-inject`，`cp` 备份 + md5 对账还原 | `run.sh --inject` rc=0（pass=32 fail=0），三路均 RED→还原 GREEN，注入 md5 变更且 `git diff --name-only` 非空 |
| F6 主工作树拒绝与变更集口径 | ✅已修 | `run.sh` 头部按 `git rev-parse --show-toplevel` 与 `worktree list` 拒绝主工作树 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`，区分本任务 8 文件与 stacked 继承 003/004 | 主工作树直接运行 rc=2；默认段 `repo/own-changes`/`inherited` 均 PASS |

**判决**：F1–F6 均已修并有复验证据；状态置 `待验收`。

### 第 1 轮 reviewer 验收

**重跑记录**（workdir = 任务 worktree，HEAD=c9a085e08）：
- `git status --short -uall` → 空（rc=0）
- `git diff --name-only 5aca1f2bd..HEAD` → 8 文件（7 册 docs/core-* + 任务书）（rc=0）
- `python3 sim/tools/gem5/gen_wuming_cycles.py --check` → PASS（263 id，rc=0）
- `python3 docs/check_gewu_rocket_structure.py` → PASS（rc=0）
- `make check-knowledge-refs` → PASS（rc=0）
- `make check-dirs` → PASS（rc=0）
- `make check-manifests-guard` → PASS（rc=0）
- `make check-index-blobs` → PASS（rc=0）
- `python3 sdd/flow/check_task_number_refs.py --check` → PASS（rc=0）
- `python3 sdd/flow/check_milestone_residue.py --check` → PASS（rc=0）
- 运行期证据目录内的 `run.sh` → **FAIL**（rc=1，pass=11 fail=2）
- 运行期证据目录内的 `run.sh --inject` → **FAIL**（rc=1，pass=30 fail=2；A/B/C 注入均 RED→GREEN）
- 主工作树直接运行 → rc=2（拒绝）✓
- `make check` → rc=2（check-patch-tree 20 problem，全在 chipyard/hdl，stacked 003/004 补丁未应用，非本任务文档问题）

**约束核验**：
- 文件集：8 文件，无 sdd/spec/contracts/RTL/测试改动 ✓
- 任务书无具体 `.work/**`/宿主路径 ✓
- 继承 003/004 内容未回退 ✓
- 内容准确性：表格数值与 latency 册一致 ✓；implementation-tiers 与 sim/gem5/README.md、hdl/chipyard/README.md 一致 ✓；无旧矛盾残留（grep 清洁）✓
- wuqing 周期册明确 Tiny-only、Vast 未测不得外推 ✓
- wuming 周期册不再把 Tiny 值当 Vast 通用 ✓
- ld/st 含/不含 EXEC 差 1 拍显式说明 ✓

**发现的问题**：
1. **证据脚本 `changeset_checks` 在当前状态失败**（阻断）：脚本假设本任务 8 文件为未提交（`git status`），但实际已提交于 HEAD（c9a085e08）。导致 `repo/own-changes` 与 `repo/inherited-stacked` 两项 FAIL。完成区声称"变更集 = 未提交（8 文件）"与"run.sh 默认段 rc=0（pass=13 fail=0）"均与真实运行不符（实际 rc=1，pass=11 fail=2）。
2. 注入段 A/B/C 均 RED→GREEN ✓，但 `changeset_checks` 仍 FAIL（同根因）。

**判决**：Needs Revision。需修 `run.sh` 的 `changeset_checks`：变更集应按 `未提交 ∪ $BASE..HEAD` 口径判定（本任务 8 文件已提交于 HEAD，应计入 committed 而非 uncommitted），并同步修正完成区"变更集"与"run.sh rc=0"的表述。

### 第 1 轮 engineer 返工（Needs Revision 处置）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| reviewer-1 `changeset_checks` 假设 8 文件未提交，HEAD 已提交 `c9a085e08` 后 own-changes/inherited 两项 FAIL，完成区 rc 与实测不符 | ✅已修 | 运行期证据目录内 `run.sh` 重写 changeset：`BASE=merge-base(HEAD,master)`、`STACK=merge-base(HEAD,004 base 5aca1f2bd)`；`inherited=BASE..STACK`、`own-committed=STACK..HEAD`、`own-uncommitted=git status -uall`、`own-all` 去重、`union=BASE..HEAD ∪ uncommitted`；逐项打印；`--inject` 日志落独立 phase 目录；新增注入 D（临时改越界文档 `docs/README.md`，changeset 检查 RED，`cp`+md5 还原 GREEN） | 默认段 rc=0（pass=14 fail=0；`own-all` 8=committed 8+uncommitted 1 去重、inherited 19、union 23）；`--inject` rc=0（pass=40 fail=0，A/B/C/D 均 RED→还原 GREEN）；主工作树 rc=2；`changeset.txt` 打印 `git status`/`STACK..HEAD`/`BASE..STACK`/`BASE..HEAD`/union |
| reviewer-1 附带：审阅记录中两处具体运行期路径触发 `check-knowledge-refs` FAIL | ✅已修 | 审阅记录两处路径按 L1 口径改为「运行期证据目录内的 `run.sh`」（语义不变）；完成区数值改为实测值 | `check-knowledge-refs` PASS；默认段 `gate/check-knowledge-refs` PASS |

**判决**：reviewer finding 已修复并有实测复验证据；docs 未改动（仅证据脚本 + 任务书）；状态保持 `待验收`。

### 第 2 轮 reviewer 验收

**重跑记录**（workdir = 任务 worktree，HEAD=ab40de9b6）：
- `git status --short -uall` → 空（rc=0）
- `git diff --name-only 5aca1f2bd..HEAD` → 8 文件（7 册 docs/core-* + 任务书）（rc=0）
- 运行期证据目录内的 `run.sh` → rc=0（pass=14 fail=0）
- 运行期证据目录内的 `run.sh --inject` → rc=0（pass=40 fail=0；A/B/C/D 注入均 RED→GREEN）
- 主工作树直接运行 → rc=2（拒绝）✓
- `make check-knowledge-refs` → rc=0
- `make check-dirs` → rc=0
- `make check-manifests-guard` → rc=0
- `make check-index-blobs` → rc=0
- `python3 sdd/flow/check_task_number_refs.py --check` → rc=0
- `python3 sdd/flow/check_milestone_residue.py --check` → rc=0
- `python3 sim/tools/gem5/gen_wuming_cycles.py --check` → rc=0
- `python3 docs/check_gewu_rocket_structure.py` → rc=0

**changeset 逻辑核验**：
- `BASE=647fd4ff2`、`STACK=5aca1f2bd`（004 base）；`STACK..HEAD`=8、`BASE..STACK`=19、`BASE..HEAD`=23 ✓
- `own-all`=8（committed 8 + uncommitted 0 去重）✓
- `inherited`=19 白名单内 ✓
- `union`=23 = `BASE..HEAD` ∪ uncommitted = inherited ∪ own-all ✓
- 注入 D：临时改 `docs/README.md` → changeset 检查 RED（rc=1）→ `cp`+md5 还原 GREEN ✓

**约束核验**：
- 文件集：8 文件，无越界 docs 改动 ✓
- 任务书无具体 `.work/**`/宿主路径 ✓
- 完成区 rc/口径与实测一致 ✓

**判决**：Accepted。changeset 口径已修正为 `uncommitted ∪ BASE..HEAD` 并区分 stacked 继承；默认段/注入段/门控全绿；主工作树拒绝 rc=2。
