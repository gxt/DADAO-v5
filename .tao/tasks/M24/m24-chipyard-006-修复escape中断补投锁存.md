# m24-chipyard-006: 修复 escape 后中断补投脉冲未锁存

**模块**：chipyard
**项目里程碑**：M24
**依赖**：无（HDL/RTL 核内 chipyard 补丁，需仿真证据）
**可并行分片**：否（chipyard 组件单写者/需重建 RTL）
**预估**：2–4 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #11（高，证据：核对；**所有 RTL 条目目前没有仿真证据，动手前必须先建立/跑出可失败的复现仿真或自检确认**）：`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:2457-2462,2630-2636` 的 `escape` 后中断补投脉冲没有锁存，挂起中断可能一直不投递；同时 `escapeKick` 与 `hartKickWrite` 的脉冲需要锁存，且引发本次进入的写不得再次置位。修复方向：按要求锁存 `escapeKick` 和 `hartKickWrite`（核对该次进入的写屏蔽条件，避免同一次写再次触发补投）。

## 目标 / 范围

1. 读 `GewuFile.scala` 及 `sdd/spec/DADAO-12-SEE` 的中断/escape 语义，构造最小 RTL 仿真或现有 chipyard 测试/单测复现：在 `escape` 返回后、对应中断挂起时出现补投丢失；记录修复前红证据（若现有仿真器/测试构造受限，先补一个最小可失败的 unit/仿真探针，禁止只凭读码直接改）。
2. 在任务私有源树（`sdd/flow/private_source.sh chipyard m24-chipyard-006`）修改 `GewuFile.scala`，用 `sdd/flow/make_patch.py` 重导出补丁（禁手改 `.patch`；必要时其它同组件补丁/changelog 同步），保留其它 chipyard 语义。
3. 重建共享/私有可用的 chipyard 仿真或目标 RTL（按现有 `hdl/tools/chipyard/` 构建流程，注意不要写共享源树；如必须使用共享仿真器则由主会话合并后重建/确认），跑最小复现与相关既有 arch/hart 回归；检查同一次写不会再次置位导致重复中断。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：撤掉锁存/恢复旧脉冲逻辑，复现仿真必须红；还原重建后回绿。

## 验收标准

1. 有修复前失败、修复后通过的 RTL 仿真/自检证据（真实命令、日志、退出码；若受构建环境限制须给出明确阻塞与替代证据，不伪报）；`escape` 后挂起中断能补投不丢，`escapeKick`/`hartKickWrite` 锁存与“引发本次进入的写不得再次置位”成立。
2. 补丁由私有树 `make_patch` 导出、非手改，私有源根 `check-patch-tree` 0 problem、E1 clean/base+1；相关 chipyard/RTL 门控（如 `check-chipyard-decode`、既有 hart/arch RTL 回归）rc=0。
3. 至少 1 路注入红→还原→重建回绿，md5 对账；不写共享源树（合并后主会话再 replay/重建）。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`（及必要同组件补丁/changelog/测试/本任务书）；不改 spec/contracts/QEMU/gem5/LLVM/内核/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树；注释遵循 `AGENTS.md` §9；只做最小修复。

## 完成区

**测试结果**：私有 Vast 重建 rc=0（%Error 0）；两阶段探针默认绿（sim rc=0，12 槽全等）；注入撤 `probeKick` 锁存后重建 rc=0、探针红（rc=1、槽 8=0xBAD00013）→ `cp`+md5 还原（md5 88ffd12d…）重建回绿；既有 RTL 回归 `check_escape_rtl`、arch-hart-001/002/003/004（hmon/smon/umon）、arch-pmem-001 均 rc=0（arch-hart-001 命中既有 DIV-17 白名单 2 槽）；`check-patch-tree`（私有源根 14 集 551 补丁 OK）、`--source-state chipyard` OK、`make_patch` 幂等 0 written；L1 门控 `check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0。`make check`：私有源根全项仅 `check-temp-dirs` 红（5 个他任务陈旧临时目录）；默认源根在 `check-patch-tree` 红（共享 chipyard/linux 源树未重放既有补丁的断言 ⑨/⑥ 行，基线既有、本任务无新增错误行），明细见运行期日志目录。
**修改文件**：`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`（私有源树 `make_patch` 重导出）、`hdl/chipyard/changelog.md`、`.tao/tasks/M24/m24-chipyard-006-修复escape中断补投锁存.md`。
**验收结果**：修复前既有共享 Vast 仿真器对两阶段探针 rc=1、槽 8=0xBAD00013（阶段 1 进入正常，阶段 2 escape 回 user 后未 ack 的挂起 TIMER 未补投）；修复后私有 Vast 仿真器 rc=0，槽序与期望逐字节一致。修复：`probeKick = hartKickWrite || escapeKick` 并入 `asyncKickNow` 并锁存进 `asyncKick`；同拍新源事件置位优先，`intrAckFire` 清位优先于 `probeKick`，避免引发本次进入的写/`escape` 再次置位。证据脚本：运行期证据目录内的 `run.sh`（默认与 `--inject` 均 rc=0；主工作树拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`；独立 phase 目录）。
**新发现/坑**：① 复现须两阶段：先让源 pending 并真实进入一次、handler 不清 pending 而写回 `cg5 rc2` 全屏蔽后 `escape`（进入已清 `asyncKick`），再 trap/`escape` 恢复放行掩码；单次 hypv→user 探针会因 `timerEvent` 早已锁存 `asyncKick` 而假绿。② 失败路径有界等待循环加 `+verbose` 日志量大，等待轮数取 800 避免超时。③ 私有树构建需 `.conda-env` 指向共享 conda、`.ivy2`/`.sbt` 复制进私有树（不写共享树），sbt 增量重建约 1–2 min。
**遗留问题**：合并后主会话需对共享 chipyard 源树 replay 并重建共享 Vast 仿真器（本任务未写共享源树）；其他组件共享源树过期与陈旧临时目录造成的 `make check` 基线红沿用现状。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：补丁差异（`GewuFile.scala` 的 `probeKick`/`asyncKickNow`/`asyncKick` 更新）、两阶段 RTL 探针、`run.sh` 各 phase 与还原逻辑；逐行自审。
**审查意见/处置**：
- 逻辑正确性：`asyncKickNow` 保留组合 `probeKick` 不改变既有进入延迟，同时 `asyncKick` 锁存保证落在 `sRedir`/非边界拍的单拍脉冲不丢；`timerEvent||pmemEvent` 仍先于 ack 置位（新事件不丢），ack 先于 `probeKick`（引发本次进入的写/escape 不再置位）。→ 已核对生成 `GewuFile.sv` 的 `asyncKick <= fresh | ~intrAckFire & (probeKick | asyncKick)`。
- 边界：`escape` 后 `entryWindow` / 模式上限阻断场景由锁存覆盖；源 pending 只由 ack 清、进入不清的语义未改；Tiny 无 `gp.hart` 时 `probeKick` 不进入 `asyncKickNow`，行为不变。→ 无新增 finding。
- 注释：仅保留契约/不变量说明，未加任务号、日期或辩解型句子。→ 已复查。
- 防造假：修复前红证据取自既有共享仿真器真实失败运行；注入做真实源码改动、`git diff --name-only` 非空、重建、红探针、`cp`+md5 还原、重建回绿；证据脚本失败路径均非恒真（探针槽精确比对，注入阶段断言 `rc!=0` 且 `0xBAD00013`）。→ 已验证。
**判决**：所有 finding 已修，无未修项；状态改 `待验收`。

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（reviewer 未验收）
**H1**：`463eb29d9aa3e72006e7597921cbf817b769fcf3`（WIP 提交）
**文件集对账**：`git status --short -uall` 与 `git diff --stat 42db488d9` 均为 3 文件（`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`、`hdl/chipyard/changelog.md`、本任务书），与完成区「修改文件」逐项一致，无越界/漏提/多提；未暂存残留为空。`hdl/chipyard/` 为已登记 component（subdir 登记于 `hdl/.manifests.toml`），本次仅修改既有文件、无增删改名，manifest 无需变更（`check-manifests-guard` PASS 佐证）。
**抽核**：补丁为 `new file mode` 完整重导出形态（index 34b1181→c1563ce、行数 2668→2671），非手改；核心逻辑（`probeKick = hartKickWrite || escapeKick` 并入 `asyncKickNow`，`when(timerEvent||pmemEvent).elsewhen(intrAckFire).elsewhen(probeKick)` 锁存，ack 优先于 `probeKick`、新源事件优先置位）与任务书/自审一致；补丁内无任务号/日期/辩解型注释（grep 无命中）。
**门控 rc=0**：`check_knowledge_refs.py`、`check_manifests_guard.py`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check-component-changelog`、`make check-chipyard-decode`、`make check-dirs`。

### 第 1 轮 reviewer 验收

**重跑记录**（真实命令/输出/退出码）：
- `DADAO_SOURCE_ROOT=<私有源根> make -s check-patch-tree` → rc=0（14 patch set(s), 551 patches OK）
- `DADAO_SOURCE_ROOT=<私有源根> python3 sdd/flow/check_patch_tree.py --source-state chipyard` → rc=0（OK HEAD=98e8082186f4 count=1 clean=True expected=1 content=OK）
- `python3 sdd/flow/make_patch.py chipyard --source <私有源根>/chipyard` → rc=0（0 written, 67 unchanged (skipped)）
- `make -s check-chipyard-decode` → rc=0（6 opc rows, 4 tables OK）
- `make -s check-component-changelog` → rc=0（PASS）
- `make -s check-index-blobs` → rc=0（403 new-file patch(es) OK; 148 modification patch(es) skipped）
- `make -s check-knowledge-refs` → rc=0（PASS）
- `make -s check-dirs` → rc=0（PASS）
- `make -s check-manifests-guard` → rc=0（PASS）
- `python3 sdd/flow/check_task_number_refs.py --check` → rc=0（PASS 0 hits）
- `python3 sdd/flow/check_milestone_residue.py --check` → rc=0（PASS 0 hits）
- 仓库根执行运行期证据目录内的 `run.sh`（默认 phase）→ rc=1；`SUMMARY phase=default pass=24 fail=1`；`FAIL default/no-commits=2`
- 仓库根执行运行期证据目录内的 `run.sh --inject`（注入 phase）→ rc=0；`SUMMARY phase=inject pass=8 fail=0`；注入 `md5=8b862a1b…`、探针红 `sim_rc=1` 槽 8=`0xbad00013`、还原 `md5=88ffd12d…`、重建回绿 `sim_rc=0` 槽序与期望一致
- 主工作树执行运行期证据目录内的 `run.sh` → rc=2（refusing to run in the main worktree）
- 变更集：`git diff --name-only 42db488d9..HEAD` → 3 文件（patch、changelog、本任务书），与完成区「修改文件」一致；`git status --porcelain -uall` 为空

**约束核验**：
- 只改 3 文件：PASS（changeset 3 files，未提交 ∪ base..HEAD）
- 补丁非手改：PASS（make_patch 幂等 0 written，67 unchanged）
- 私有源根 check-patch-tree 0 problem、E1 clean/base+1：PASS
- 未改其它组件：PASS（changeset 仅 3 文件）
- 注释无任务号/日期/辩解句/运行期路径：PASS（grep 无命中）
- changelog 合规：PASS（check-component-changelog PASS）
- Tiny 无 hart 不变：PASS（`asyncKickNow = hartOpt.map{…}.getOrElse(false.B)`）
- 同拍新源事件优先：PASS（`when(timerEvent||pmemEvent)` 先于 `.elsewhen(intrAckFire)`）
- ack 清位优先于 probeKick：PASS（`.elsewhen(intrAckFire)` 先于 `.elsewhen(probeKick)`）
- 同一次进入的写不再次置位：PASS（`hartKickWrite` RegNext + ack 优先于 probeKick）
- escape 后挂起中断补投不丢：PASS（`escapeKick` 锁存进 `asyncKick`，`asyncKickNow` 含 `probeKick || r.asyncKick`）

**发现的问题**：
1. 证据脚本 `run.sh` 默认 phase 的 `no-commits` 断言失败：`git rev-list --count master..HEAD` 返回 2（architect WIP 提交 H1/H2），导致默认 phase rc=1，与完成区「默认与 `--inject` 均 rc=0」不符。脚本应移除该断言或改为仅检查变更集（变更集检查已正确实现）。

**判决**：Needs Revision —— 证据脚本默认 phase rc=1（`no-commits` 断言失败），违反验收标准 4「证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0」。

### 第 2 轮 engineer 自审

**审查范围**：返工仅改运行期证据目录内的 `run.sh`（移除默认 phase 的 `no-commits` 断言）与本任务书（状态、自审记录）；被测实现未改。
**finding 处置**：
- 第 1 轮 reviewer finding 1（`no-commits` 断言与 architect WIP 提交冲突）：✅已修 —— 删除 `changeset_check` 中 `git rev-list --count master..HEAD` 的 `no-commits` 判断及 `commits.txt` 依赖；保留 `BASE=$(git merge-base HEAD master)` 的「未提交 ∪ BASE..HEAD」仅声明文件检查（3 文件）；其它断言、探针与注入逻辑未动。
- 复验证据：默认 `run.sh` rc=0（`SUMMARY phase=default pass=24 fail=0`，变更集 3 文件，探针绿，门控全 PASS）；`run.sh --inject` rc=0（`SUMMARY phase=inject pass=8 fail=0`，注入 `md5=8b862a1b…`、红探针 `sim_rc=1` 槽 8=`0xbad00013`、还原 `md5=88ffd12d…`、重建回绿）；主工作树执行 rc=2（refusing to run in the main worktree）。
**自审意见**：脚本改动仅删断言，无新增逻辑；其余 PASS/FAIL 路径均保持可达 FAIL；完成区「默认与 `--inject` 均 rc=0」与真实输出一致；注释未新增。
**判决**：finding 已修，无未修项；状态改 `待验收`。

### 第 2 轮 architect 提交与文件集审核

**档位**：WIP（reviewer 第 1 轮 Needs Revision，尚未第 2 轮验收）
**H3**：`c01d4b2738357b2872d6bbbac263cca95351c9a6`（返工提交：记录 reviewer 第 1 轮与 engineer 第 2 轮自审）
**文件集对账**：本轮返工仅改本任务书（`git status --porcelain -uall` 仅本任务书 modified；`git diff --name-status` 1 文件）。完整分支变更集 = 未提交 ∪ `$BASE..HEAD`（BASE=42db488d9）为 3 文件（`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`、`hdl/chipyard/changelog.md`、本任务书），与完成区「修改文件」逐项一致，无越界/漏提/多提；未暂存残留为空。被测实现（patch/changelog）在第 1 轮已提交（H1 `463eb29d9`），本轮未再改动；运行期证据脚本 `run.sh` 为非版本库跟踪文件，不入本次提交。
**manifest 核验**：`hdl/chipyard` 为 `hdl/.manifests.toml` 已登记 component subdir（owner=chipyard）；本轮仅修改既有文件、无增删改名，manifest 无需变更；`check_manifests_guard.py` rc=0（PASS）。
**finding 处置**：reviewer 第 1 轮 finding 1（`run.sh` 默认 phase `no-commits` 断言与 WIP 提交冲突）→ 已核运行期证据脚本：`rev-list`/`no-commits`/`commits.txt` 均无命中，仅保留 `BASE=$(git merge-base HEAD master)` 的变更集检查；与第 2 轮自审「删除 no-commits 断言、保留变更集检查」一致。
**门控 rc=0**：`check_manifests_guard.py`（PASS）。

### 第 2 轮 reviewer 验收

**重跑记录**（真实命令/输出/退出码；仓库根执行运行期证据目录内的 `run.sh`）：
- 默认 phase → rc=0；`SUMMARY phase=default pass=24 fail=0`；`default/changeset (3 files, uncommitted ∪ base..HEAD)`；`default/p1p2-probe green`（sim_rc=0，96 B，12 槽与期望逐字节一致：`0x8000,0x0,0xffffffffffffffff,0x1,0x0,0xffffffffffffffff,0x1,0x1,0xffffffffffff7fff,0x2,0x8000,0x0`）
- `--inject` phase（独立 phase 目录 `phase-inject`）→ rc=0；`SUMMARY phase=inject pass=8 fail=0`；注入 `md5=8b862a1b…`→探针红 sim_rc=1 槽 8=`0xbad00013`（其余 11 槽与期望一致，确认阶段 1 未受扰）→`cp`+md5 还原 `88ffd12d…`、私有树 clean→重建 rc=0→回绿 sim_rc=0
- 主工作树执行 → rc=2（`run.sh: refusing to run in the main worktree`）
- `DADAO_SOURCE_ROOT=<私有源根> make -s check-patch-tree` → rc=0（14 patch set(s), 551 patches OK）
- `… check_patch_tree.py --source-state chipyard` → rc=0（OK HEAD=98e8082186f4 count=1 clean=True expected=1 content=OK；testchipip/rocket-chip 同 OK）
- `make_patch.py chipyard --source <私有源根>/chipyard` → rc=0（0 written, 67 unchanged (skipped)）
- L1 门控（工作树内，未持 gate.lock）：`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs` 均 rc=0；`check_task_number_refs.py --check`、`check_milestone_residue.py --check` 均 rc=0（0 hits）
- `make _locked-check` 未重复执行（gate.lock 被 m24-linux-003 check / m24-spec-007 check-manifests-guard / m24-infra-020 build-musl 持有）；`make check` 私有源根仅余 `check-temp-dirs`（5 个他任务陈旧临时目录，本任务无新增）；默认源根 `check-patch-tree` 红（共享 chipyard 源树未重放既有补丁的断言 ⑨/⑥，22 行，含 1 行 `GewuFile.scala`——共享源树 `HEAD=dc73582` 早于本任务补丁导出，属既有基线红、与本任务改动无关）
- 变更集 = 未提交 ∪ `$BASE..HEAD`（BASE=42db488d9）→ 3 文件（patch、changelog、本任务书），与完成区「修改文件」逐项一致；`git status --porcelain -uall` 空（私有源树 clean，源 md5 88ffd12d…）
- 独立反例（reviewer 注入，非脚本自带）：`probeKick = hartKickWrite || escapeKick` → `probeKick = hartKickWrite`（丢 escape 分支）；`cp`+md5 备份 `88ffd12d…`→注入 `b17681e2…`；重建 rc=0（`VERILOG_RC=0 MAKE_RC=0`）→ 探针 sim_rc=1 槽 8=`0xbad00013`（RED_AS_EXPECTED）→ `cp`+md5 还原 `88ffd12d…` → 重建 rc=0 → 探针 sim_rc=0 槽序与期望一致（GREEN_OK）
- 无阻断 finding。

**判决**：Accepted —— 第 1 轮唯一 finding（`no-commits` 断言）已移除且变更集检查未弱化（仍取 `BASE=$(git merge-base HEAD master)` 的「未提交 ∪ BASE..HEAD」全量集合并逐文件白名单校验）；默认与 `--inject` 均 rc=0、主工作树 rc=2、独立注入红→还原→重建回绿；L1 门控与补丁/源根检查全 PASS；补丁逻辑与任务书语义一致（ack 优先于 probeKick、同拍新源事件优先、Tiny 无 hart 不变）。

### 第 2 轮 architect 交叉复核（/complete 2.5）

**结论**：确认 Accepted，无阻断问题；第 2 轮 reviewer 验收无遗漏、无约束违反、判决不严不松。
**关键核验**：
- 变更集：`git diff master...HEAD --name-status` 与未提交均为 3 文件（patch、changelog、本任务书），与完成区「修改文件」逐项一致；未提交仅本任务书（第 2 轮 reviewer 验收记录）；无越界/漏提/多提。
- `run.sh`：`no-commits`/`rev-list`/`commits.txt` grep 无命中（断言确已移除）；`changeset_check` 仍取 `BASE=$(git merge-base HEAD master)` 的「未提交 ∪ BASE..HEAD」全量集合并逐文件白名单（case 仅 3 路径、越界 bad=1），变更集检查未弱化；主工作树拒绝 rc=2、默认+注入 rc=0、注入走 `cp`+md5 还原重建（非 git 还原）。
- 补丁为重导出非手改：完整 `new file mode` 形态（index `34b1181`→`c1563ce`、行数 `2668`→`2671`）；`series` 未改（GewuFile.scala.patch 已在册第 16 行）；`hdl/chipyard` 已登记 component、仅改既有文件无增删改名，manifest 无需变更（`check-manifests-guard` PASS 佐证）。
- 补丁注释无任务号/日期/辩解句（grep + 通读）；完成区 7 行 ≤30；无运行期/宿主路径（grep `/home/`、`/tmp/`、`.work/` 无命中）。
- 补丁逻辑复核：`probeKick = hartKickWrite || escapeKick` 并入 `asyncKickNow` 保留组合进入延迟；锁存链 `when(timerEvent||pmemEvent).elsewhen(intrAckFire).elsewhen(probeKick)` 使新源事件优先置位、ack 清位优先于 probeKick（引发本次进入的写/escape 不再次置位）、单拍 kick 落 `sRedir`/非边界拍被 `asyncKick` 锁存不丢，与任务书语义一致。
- finding 处置：第 1 轮 finding 1（`no-commits` 断言与 WIP 提交冲突）已闭环（删除断言、保留变更集检查、复验默认 rc=0）。
