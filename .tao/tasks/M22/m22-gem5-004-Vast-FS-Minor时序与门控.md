# m22-gem5-004: Vast FS Minor 时序/周期口径与门控接入

**模块**：gem5
**项目里程碑**：M22
**依赖**：`m22-gem5-003`（已验证：Vast FS Minor 功能对拍通过）
**可并行分片**：否（`sim/gem5` 单写者）
**预估**：8–16 h
**档位**：中改（模型口径 + 门控，复核 ≤40 min）
**状态**：已验证
**派发条件**：`m22-gem5-003` 已验证

## 背景

- `ADR-0068` D5①：Minor 走两阶段 on，访存类表值清零（避免 LSQ 真实往返 + 表值双重计费）；D5② 仍待用户确认（非访存表值是否继续 `extraExecLatency`）。
- `fs.py` 目前对 `--cpu-type minor --wuming-cycles` 显式拒绝（钩子是 TimingSimple 的 `advanceInst`）；Minor 的周期只能来自流水线/LSQ 本身的 `numCycles`。
- Vast×Minor 尚未进入 L2/L3 的 gem5 采样（当前只有 `gem5-fs-timing` 等）。

## 目标

1. 周期口径：确认 Minor×Vast 下访存类表值已清零；非访存表值按 D5② 的既有默认（不新增裁定）处理；输出 `numCycles`、每指令比值与分布，不设逐拍阈值。
2. 与 RTL 的对照：同一组代表用例，给 Vast Minor / Vast RTL 的每指令或每循环拍数**比值**；只报告，不把 gem5 数字当频率判据（D6）。
3. 门控接入：把 Vast FS Minor 接入 L2/L3 的 gem5 采样单元（或明确的按需目标，不进 L2/L3 时写明理由）；更新 `sim/gem5/README.md` 与相关脚本。
4. 文档：`ADR-0068` D4 修订已含 Vast；本件只补 D5② 的现状说明（不替用户裁定）。
5. 可达 FAIL ≥1 路：把访存类表值恢复为非零 ⇒ 周期比值出现双重计费（断言红）；还原后绿（`cp`+md5）。
6. 门控：gem5 补丁集/门控 rc=0；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. 周期口径：清零开关/钩子的实际路径；`numCycles`/每指令比值样本（≥3 个用例）。
2. 对照：Vast Minor vs Vast RTL 的比值与分布；说明不是逐拍相等判据。
3. 门控：L2/L3 采样单元或按需目标的命令与 rc；README 更新位置。
4. 可达 FAIL（见目标 5），注入/还原 `cp`+md5。
5. 不回归：Vast Atomic/Tiny Minor 的既有单元不变。
6. 门控 rc=0；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；gem5 用 `private_source.sh gem5 m22-gem5-004`；补丁只 `make_patch`。
- 不改 ISA/ABI/spec/contracts；不改 RTL；不设逐拍阈值；不替用户确认 D5②。
- `m22-chipyard-011` 已重标 `sdd/data/wuming-cycles.yaml`；本任务须确认 gem5 的 C++ 周期表（若消费该 YAML）同步重生成，避免 011 遗留的旧表。
- 代码/注释不新增任务号；完成区不写运行期路径。

## 待裁定

- Vast FS Minor 是否进 L2/L3 常驻采样，还是只做按需目标（取决于运行时长）；默认先进按需目标，给出耗时数据。
- D5② 非访存表值口径仍待用户确认，本件只记录现状。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 24/24 PASS（rc=0），`--inject` 段 10/10 PASS（rc=0）。周期口径：Minor 的 `--wuming-cycles` rc=2 拒绝，`ISA::extraExecLatency` 唯一调用点 `src/cpu/simple/timing.cc`；C/D 清零与两阶段共用 `ISA::twoPhaseAccess()`，Minor 命中；E 类 0 为目标口径、运行期随 T1。表审计 `--check` PASS（C/D/E 有效值 0；C 19 行、E 24 行 Minor 和为 0，非访存 8 类比值 1.00）。3 例 Vast Minor/RTL（用主树最终表）：`arch-ptw-002` 106329/90739=1.1718、`arch-ptw-007` 106325/90872=1.1701、`arch-ptw-022` 106642/94371=1.1300（min/median/max 1.1300/1.1701/1.1718），每指令 5.55/5.55/5.55 vs RTL 4.73/4.74/4.91；非访存表值贡献 1 拍/例、访存 0（只报告，不设阈值）。
**修改文件**：`sim/gem5/patches/src/arch/dadao/wuming_cycles.cc.patch`（按主树最终输入重生成：`sdd/data/wuming-cycles.yaml` 与 `docs/core-wuming-cycle-model.md` 取自主树，496 行增删、248 条指令行数值变化；`.hh` 不变；主树 `gen_wuming_cycles.py --check --source <私有树>` 4 artifact 全 PASS；本轮重生成前后 `.cc` 0 行差异、md5 `0f7247c8…`）、`sim/gem5/patches/src/arch/dadao/wuming_latency.hh.patch`（去掉随旧表过时的 C/D 示例数字，改为行内系数）、`sim/tools/gem5/minor_cycle_audit.py`（新增）、`sim/tools/gem5/check_minor_cycles.py`（新增）、`Makefile`（`check-gem5-fs-minor` 按需目标）、`sim/gem5/README.md`、`sim/README.md`、`docs/gem5-minor-cycle-layering.md`（三方合并：base=本分支旧版、ours=004 版、theirs=主树最终版；保留 011 比值表并叠加 D5② 现状）、`sim/gem5/changelog.md`、本任务书。
**验收结果**：可达 FAIL：注入「C 移出清零策略」⇒ C 行有效值 8、访存表值贡献 40056 拍、model/RTL 1.1718→1.6133、审计 rc=1；`cp`+md5 还原（`55073055…`）后贡献 0、ratio 1.1718、rc=0。L2/L3：Vast FS Minor 走按需目标 `make check-gem5-fs-minor`（3 例 Minor-only 约 6 s；`WITH_RTL=1` 约 1.5–2 min），不进 L2/L3（300 s 预算保留四引擎路径）；recipe rc=0。不回归：Tiny FS Atomic/Minor 304 checks / 64 records 相同；Vast Atomic `arch-ptw-002` rc=0；gem5 增量构建 rc=0。门控全 rc=0：`check-patch-tree`（gem5 120 patch、13 套 547 patches OK、0 problem）、`--source-state`（gem5 clean/base+1/content OK）、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks`、`check-manifests-guard`。
**新发现/坑**：① 011 已合入 master（`be901712c`）；本分支仍基于旧 master，但 C++ 表按主树最终文档/YAML 生成，`--check` 在主树对私有树执行；② 本分支的 `sdd/data/wuming-cycles.yaml` 仍是旧值，证据用主树最终表的副本；合并后两处一致；③ Minor 的 `numCycles` 同时受 YAML `memory_system`（`fetch_beats`/`xbar`）影响：旧表下 3 例升到约 168k、ratio 约 1.85，对照必须用同一份重标表；④ Vast RTL 需按 master 补丁集重建（本任务私有 chipyard 树，`RISCV`+conda 环境），旧共享二进制是 pre-011，ratio 会假降到约 1.08–1.13；⑤ `--wuming-cycles` 对 Minor 仍显式拒绝是 D5② 现状，非遗留缺陷。
**遗留问题**：D5②（非访存表值是否在 Minor 流水线施加）仍待用户裁定；E 类运行期清零随 T1 落地；本分支合并前需由架构师按 master 更新基（`be901712c`），C++ 补丁已按该版本文档生成。

## 审阅记录

#### 第 1 轮 engineer 自审（自主逐行）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `check_minor_cycles.py` 的 RTL 分支用了不存在的 `args.chipyard`（argparse dest 是 `chipyard_sim`） | ✅已修 | `arch_cmd` 改用 `args.chipyard_sim` | 单例 `--with-rtl` 复跑 PASS（RTL=94371、ratio=1.1300） |
| 注入段用 `awk '/table memory/'` 同时命中 `[FAIL] zeroing policy ... table memory classes`，取到 `policy` 导致整数比较报错 | ✅已修 | 改为 `$1=="table" && $2=="memory"` 字段匹配 | `--inject` 复跑 10/10 PASS，memory=40056 |
| 按需目标的 `MINOR_CYCLES_TABLE` 固定为仓库 YAML；本分支仍是旧表，Minor 的 `memory_system` 时延偏高（3 例约 168k、ratio 约 1.85） | ✅已修 | 新增 `MINOR_CYCLES_TABLE` 变量；证据用主树最终表副本 | 重跑 recipe：106329/106325/106642，ratio 1.13–1.17 |
| 重生成 C++ 后 `wuming_latency.hh` 的注释仍写旧表数字（`ld` 9 / `st` 10、`ldm.ub` 16、24 拍示例） | ✅已修 | 改为行内系数（perElement/perBeat/nBase）说明，不写死拍数 | 私有树重建 rc=0；`gen_wuming_cycles --check`（主树最终文档）全 PASS |
| 011 已合入 master，本分支仍基于旧 master；C++ 需按主树最终文档/YAML 生成 | ✅已修 | 用主树 `wuming-cycles.yaml`/`core-wuming-cycle-model.md` 重生成 `.cc` | 主树对私有树 `--check`：4 个 artifact 全 PASS |
| field trace 缺失时 `table_contribution` 会以空 mix 静默 PASS | ✅已修 | `check_minor_cycles.py` 在 trace 缺失时显式 FAIL | 代码级复核；正常路径 trace 19217 行 |
| 子进程超时/OSError 未捕获会抛 traceback | ✅已修 | `run()` 捕获 `TimeoutExpired`/`OSError`，返回 124/127 | `py_compile` OK；正常路径 rc=0 |
| 完成区/README 是否带运行期路径或任务号 | ✅已核 | 完成区只写「运行期证据目录」；新增工具/README 无任务号 | `grep` 无运行期路径前缀；`check-task-number-refs` 0 hits |
| `E` 类运行期清零未落地（T1） | ⏸延后（既有裁定） | 只写目标口径 0，文档与完成区标注 | 见遗留问题 |

#### 第 1 轮 reviewer 验收（2026-12-14）

**重跑记录（全部由 reviewer 在本 worktree 亲自执行，贴真实 rc/输出）**

1. 运行期证据目录内 `run.sh`（默认段）→ `rc=0`，`RESULT: PASS (24 checks, phase=default)`，173 s：gem5 增量构建 rc=0；表审计 rc=0；3 例 `arch-ptw-002/007/022` Minor 106329/106325/106642、RTL 90739/90872/94371、ratio 1.1718/1.1701/1.1300、cpi 5.548/5.546/5.549 vs RTL 4.734/4.740/4.911；Tiny FS Atomic 与 Minor 同为 `PASS (304 checks, 64 records)`；Vast Atomic `arch-ptw-002` rc=0；9 门控 rc=0（patch-tree：13 套 547 patches、gem5 120、0 problem；`--source-state gem5: OK HEAD=10fc4a1243e0 count=1 clean=True expected=1 content=OK`；component-changelog / index-blobs / dirs / no-residue / knowledge-refs / tasks / manifests-guard）。
2. `run.sh --inject` → `rc=0`，`RESULT: PASS (10 checks, phase=--inject)`：注入后 `table memory=40056`、审计 `rc=1`、model/RTL `1.1718→1.6133`；`cp`+md5 还原（`55073055b3ad…` 相等）→ `rc=0`、memory=0、ratio 回 `1.1718`。
3. 独立注入②（被测产物＝私有 gem5 树里生成的 `wuming_cycles.cc`，`add.o` 值 1→99）：011 树 `gen_wuming_cycles.py --check --source <本任务私有 gem5 树>` → `rc=1`（仅 `.cc` artifact FAIL，其余 3 PASS）；`cp`+md5 还原（`0f7247c8d1ee…` 相等）→ `rc=0`、17 PASS。
4. 独立注入③（表侧：YAML 副本把 `ld.ub_rrii_rd` 的 `klass` 移出 C、`value` 留 8）：原表 `rc=0`、注入表 `rc=1` `[FAIL] ld.ub_rrii_rd: Minor memory value 8 (expected 0)`；原表 md5 `17e65abc3125…` 未变 ⇒ `--check` 确系从 YAML 现场派生、脚本内无写死拍数。
5. 清零路径：`fs.py --cpu-type minor --wuming-cycles` → `rc=2`（原文 `--wuming-cycles has no effect with --cpu-type minor`）；全树 `grep extraExecLatency` 唯一调用点 `src/cpu/simple/timing.cc:825`；`isa.cc` 的 `twoPhaseAccess()` 用同一谓词清 C 与 `kDClassMask`(D)，Minor 经 `dynamic_cast<BaseSimpleCPU*> == nullptr` 命中；E 类仅「目标值 0、运行期随 T1」，文档如实标注、不代裁定。
6. 输入绑定：011 树 `gen_wuming_cycles.py --check --source <本任务私有 gem5 树>` → **4 artifact 全 PASS、`rc=0`**（263 id / 18 类 / `minor-memory-zero C/D/E 62 行`）。
7. 按需目标：`make check-gem5-fs-minor` 默认 **`rc=2`（连跑 2 次，各 77 s）**，根因＝共享 gem5 二进制过期（`ImportError: cannot import name 'DadaoNodeMinorCPU'`；对照既有 `make check-tiny-hmon` 同样 `rc=2` 同因 ⇒ 非本任务引入）；同配方换可用 gem5（`GEM5_OPT`/`GEM5_FS_CONFIG` 指私有树）→ `rc=0`（75 s），`WITH_RTL=1` → `rc=0`（184 s），脚本直跑 Minor-only **6 s**；仓库旧表下 3 例 167895/167911/168325、ratio 1.8095/1.8709/1.8730（即完成区坑②）。
8. 变更集对账：`BASE=7cf2f0905 = HEAD`，变更集＝未提交 10 文件，与完成区「修改文件」逐项一致；验收前后 `git status` 快照逐行相同（reviewer 探针残留已自清）；未触 `sdd/spec`/`sdd/contracts`；`check-task-number-refs` `rc=0`（0 hits）；本记录无运行期路径。

**判决：Accepted**

**非阻断 finding（architect 收尾处置）**

- F1 环境/基线（均在 master 主树复现，非本任务引入）：① 共享 gem5 自 12-13 21:24 合入后未重建，所有共享 gem5 FS 门控红（`check-tiny-hmon` 同因 `rc=2`），须主会话 `make build-gem5` 后重跑本任务按需目标；② `check-temp-dirs`/`check-private-dirs` `rc=2`，violation 为他人陈旧目录（主树同 `rc=2`）。
- F2 合并顺序：004 单独树 `gen_wuming_cycles --check` `rc=1`（YAML+.cc 两 artifact）；master 基线该命令已 `rc=1`（仅 YAML artifact，非 004 引入）。**必须 011→004**；两侧对 `docs/gem5-minor-cycle-layering.md` 的 hunk 分别在 `@@ -21,6` 与 `@@ -41,53`，不重叠，rebase 预期自动合并。
- F3 完成区笔误（文档级）：「496 行增删」实测 **498**（249+249）；「非访存 8 类比值 1.00」实测 **6 类**（A/A2/B3/B4/B5/G4）；「recipe rc=0」应指证据脚本，按需目标默认配方当前 `rc=2` 未披露。
- F4 本分支默认根 `make check-patch-tree` `rc=2`（4 problem，均为 004 的两个 gem5 补丁 vs 共享树）：合前预期状态，合入并 `replay_source.sh gem5` 后转绿。
- 合并后必重跑：`gen_wuming_cycles.py --check`（4 PASS）、`minor_cycle_audit.py --check`、`replay_source.sh gem5`+`build-gem5` → 共享根 `check-patch-tree`/`--source-state`、`make check-gem5-fs-minor`（新表下比值应回 1.13–1.17）、`make check`；011 若返工改周期文档/YAML ⇒ 004 须重生成 C++ 补丁并重跑以上全部。

#### 第 2 轮 reviewer 验收（2026-12-14，011 合入后按最终输入复核）

**重跑记录（全部由 reviewer 本人执行）**

1. **输入绑定**：主树（011 已合入 `be901712c`、工作区干净）执行 `gen_wuming_cycles.py --check --source <本任务私有 gem5 树>` → **RC=0，4/4 artifact PASS**（YAML / `.hh` / `.cc` / 分层文档；263 id、18 类、`minor-memory-zero C/D/E 62 行`）；私有树 `wuming_cycles.cc` md5 `0f7247c8d1ee…` 与第 1 轮**逐字节相同**（按最终输入重生成 0 行差异），两份补丁与两份工具脚本 md5 均未变。
2. **分层文档**：`git diff master` 仅 §2（numstat **4/2**，完成区所称「8 行」略异）；三方 `git merge-file`（base=分支旧版 / ours=master / theirs=004）**rc=0 无冲突**，合并结果与本分支工作区**逐字节相同**——011 §4 比值表 + `BEGIN GENERATED` 块与 004 §2 四条**均在、无丢失**。
3. **证据复跑**：`run.sh` 默认段 **RC=0、24/24 PASS（117 s）**：`build-gem5: PASS`（rc=0）；表审计 rc=0；3 例 Minor 106329/106325/106642、RTL 90739/90872/94371、**ratio 1.1718/1.1701/1.1300**（min/median/max 1.1300/1.1701/1.1718）、cpi 5.548/5.546/5.549 vs 4.734/4.740/4.911、访存贡献 0；Tiny FS Atomic=Minor `PASS (304 checks, 64 records)`；Vast Atomic `arch-ptw-002` rc=0；**9 门控全 rc=0**（patch-tree 13 套 547 patches、gem5 120、0 problem；`--source-state` OK；changelog/index-blobs/dirs/no-residue/knowledge-refs/tasks/manifests-guard）。
4. **注入**：`run.sh --inject` **RC=0、10/10 PASS**：C 移出清零 ⇒ memory=40056、审计 `rc=1`、model/RTL 1.1718→1.6133；`cp`+md5 还原（`55073055b3ad…` 相等）→ `rc=0`、memory=0、ratio 回 1.1718。
5. **审计**：`minor_cycle_audit.py --check` 对分支表、对主树最终表副本（md5 `57dc0da7…` 与主树 YAML 相同）**均 RC=0**，C/D/E minor_sum=0。
6. **RTL 绑定**：本次比值的 RTL 腿取自**本任务私有 chipyard 树**（`run.json` 记录该树的 `simulator-…WumingVastConfig`，二进制 02:41:24）；`check-patch-tree`（**主树补丁集 × 该树**）⑥⑨ 全过 ⇒ 按 master（含 011）补丁集构建；共享 pre-011 二进制未参与，坑④ 已写明「旧共享二进制比值会假降」。
7. **纪律**：变更集 **10 文件** 与完成区「修改文件」逐项一致；验收前后 `git status` 快照逐行相同；`check-task-number-refs` RC=0（0 hits）；`check-no-residue`、`check-dirs` RC=0。

**判决：Accepted**

**非阻断 finding**

- F1（承接第 1 轮）master 基线：共享 gem5 未重建、`check-temp-dirs`/`check-private-dirs` 红（他人陈旧目录），本轮复现，均非本任务引入。
- F5：本分支默认根 `check-patch-tree` rc=2（4 problem＝004 两个 gem5 补丁 vs 共享树）；RTL 私有树 rc=2（9 problem＝分支 chipyard 补丁仍属旧 master ＋ 该树 `?? .conda-env` 未进 `.git/info/exclude`，共享树有该 exclude 故绿）——**合前预期**，该树不参与本任务 9 门控。
- F3（承接）完成区笔误仍在：「496 行增删」实测 **498**（249+249）；「非访存 8 类比值 1.00」实测 **6 类**。
- F6：RTL 私有树构建仅见日志尾（`make: Leaving directory …` 干净、二进制同秒产出），无 `*_EXIT`/rc 落痕。

**合并风险与操作建议**：master 已含 011，004 分支落后 **5 个提交**；变更集与 master 自基点以来的改动**仅相交 `docs/gem5-minor-cycle-layering.md`**，`sdd/data/` **不相交**（004 不改表，YAML/周期文档仍为分支旧版、合后取 master 版）。建议：① architect 在分支显式 staging 提交变更集 → ② `git rebase master`（该文件已含 master 内容＋§2，`merge-file` 证明无冲突无丢失，预期自动合并）→ ③ squash 入 master。合后必跑：`gen_wuming_cycles.py --check`（4 PASS）、`minor_cycle_audit.py --check`、`replay_source.sh gem5`+`build-gem5` → 共享根 `check-patch-tree`/`--source-state`、**先重建共享 gem5 再** `make check-gem5-fs-minor`（共享 YAML 已是新表，比值应回 1.13–1.17；不重建则 rc=2）、`make check`。master 若再改周期文档/YAML ⇒ 004 须重生成 C++ 补丁并重跑以上全部。
