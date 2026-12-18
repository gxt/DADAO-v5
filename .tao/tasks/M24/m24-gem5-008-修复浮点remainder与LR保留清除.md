# m24-gem5-008: 修复浮点 remainder 与 LR 保留清除

**模块**：gem5
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同一 gem5 组件补丁集单写者）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #4、#5（均实测，高），位于 `sim/gem5/patches/src/arch/dadao/`：

1. **#4 高：`ftrem` / `forem` 在 `|y|/2 < |x| < |y|` 时结果错误**。位置 `exec/fp_soft.cc.patch:692-695`。实测：`rem(0.75,1)` 得 0.75，应为 -0.25；`rem(3,4)` 得 3，应为 -1；`rem(5.5,2)` 应为 -0.5；QEMU 正确。语义依据 `sdd/spec/SimRISC-07-浮点运算.md`（IEEE remainder；`forem`/`ftrem`）。修复：`cmp < 0` 时再比较 `2|x|` 与 `|y|`：不大于时返回 x；大于时返回 `−sign(x)·(|y|−|x|)`（等价 IEEE 最近偶数商余数；注意符号、零、NaN/Inf/异常路径与现有实现对法）。补该区间的可行向量或回归用例。
2. **#5 高：普通 store 不清除其它 hart 的 LR 保留**。位置 `inst.cc.patch:290,710,1280`。依据 `sdd/spec/SimRISC-12` 的保留机制；`sim/gem5/README.md` 也声明任何 hart 的 store 都会清除。实测：A 执行 `lr`，B 普通写入同一地址，A 的 `sc` 仍成功并覆盖 B 的值；QEMU 正确。修复：普通 store 的两条提交路径也调用 `invalidatePeerReservations()`（核对所有 committed store 路径，含原子/字节/窄宽写，避免漏路径）。

复现程序由主会话派单说明给出位置（审查清单第 1 节：`run_user.sh` 中 `rem`（`remx.ll` 直接调 `llvm.dadao.remainder` 内在）与 `lrsc`；用户程序在 QEMU 对照正确、gem5 SE 复现 BUG）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh gem5 m24-gem5-008` 建私有源树，实现上述两处修复；用 `sdd/flow/make_patch.py` 重导出受影响补丁（禁手改；`series` 不变，核对受影响补丁路径/行号）。更新 `sim/gem5/changelog.md`（只写事实）。
2. 私有构建：用 `python3 sim/tools/gem5/build_gem5.py --source <私有源树> --build <私有构建树> --jobs 32` 构建 `gem5.opt`（不改共享 `.work/source/gem5`）；用私有 `gem5.opt` + 私有 `configs/dadao/se.py` 运行 `rem` 与 `lrsc` 的 O0/O2 复现程序，全部 OK；QEMU 对照同用例不变。
3. 向量/回归：在现有浮点/lrsc 测试体系中补充或确认覆盖 `|y|/2 < |x| < |y|` 与跨 hart 普通 store 清保留（优先落 `sim/tests/unit/gem5` 或 `tdd/inst`/已有 probe 中合适位置；若需新增文件须同批登记对应 `.manifests.toml`；若现有框架暂不便，至少在证据脚本中保留可失败断言并说明）。
4. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原；禁 `git checkout/restore/stash`）：分别撤掉 #4、#5 修复，重建私有 gem5 后对应复现程序红；还原后回绿。
5. 组件门控：`check-patch-tree`（私有源根）0 problem、`check-component-changelog`、`check-index-blobs`、`check-gem5-decode`/`check_b6`/`check-module` 中可执行项；不写共享源/构建树。

## 验收标准

1. 复现程序 O0/O2 在私有 gem5 下全绿：`rem(0.75,1)*100=-25`、`rem(3,4)*100=-100`、`rem(5.5,2)*100=-50`；`lrsc` 输出 `sc` 非零失败、`w=2`（B 写入保留）并 `OK`；QEMU 对照一致。
2. 补丁由私有树 `make_patch` 导出，`series`/补丁双向一致、`check-patch-tree`（私有源根）0 problem；私有 gem5 构建成功并可运行。
3. 注入 #4/#5 两路红→还原→重建回绿证据完整，md5 对账一致；无共享源树/构建树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅含声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `sim/gem5/patches/src/arch/dadao/exec/fp_soft.cc.patch`、`sim/gem5/patches/src/arch/dadao/inst.cc.patch`（及必要的同组件补丁/changelog/测试/本任务书）；不改 spec/contracts/QEMU/LLVM/内核/RTL/userland；不升版本号。
- 不写共享源树/构建树；不 commit/push；临时目录按 `AGENTS.md` §8；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：默认段 50/50（0 失败）；注入段 54/54（0 失败）；`make -k check` rc=2，仅 `check-patch-tree` 与 `check-temp-dirs` 两项失败（逐项归因见遗留问题）。
**修改文件**：`sim/gem5/patches/src/arch/dadao/exec/fp_soft.cc.patch`、`sim/gem5/patches/src/arch/dadao/inst.cc.patch`、`sim/gem5/patches/src/arch/dadao/exec/b7_test.cc.patch`、`sim/tools/gem5/b7_ref.py`、`sim/gem5/changelog.md`、本任务书。
**验收结果**：
- 私有源树 `build_gem5.py --jobs 32` rc=0；`rem`/`lrsc` O0/O2 在私有 gem5（atomic 与 lrsc Minor）均 `OK`：`rem(0.75,1)*100=-25`、`rem(3,4)*100=-100`、`rem(5.5,2)*100=-50`；`lrsc old=1 sc=1`、`w=2`；`qemu-dadao` 对照一致。
- 注入（独立 phase）：撤回 #4 ⇒ rem O0/O2 `BUG`（lrsc 不变），`cp`+md5 还原重建回绿；撤回 #5 ⇒ lrsc atomic/Minor O0/O2 `BUG`（rem 不变），`cp`+md5 还原重建回绿；注入 diff 非空、md5 对账一致。
- 回归/门控：`check_b7`（3986 vectors、mismatch=0、新增 band 断言 PASS）、`check_b6`、`check_decode`、`check-patch-tree`（私有源根，118 patches 0 problem）、`--source-state gem5` content=OK、`make_patch --source` 0 written/118 unchanged、`check-index-blobs`、`check-component-changelog`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs --check`、`check_milestone_residue --check` 均 rc=0。
- 证据脚本（运行期证据目录内的 `run.sh`）：默认+`--inject` rc=0；主工作树执行拒绝 rc=2；变更集=未提交∪`$BASE..HEAD` 仅声明 6 文件。
**新发现/坑**：① `gen_decode_table.py --check` 基线红（生成器措辞已改但未重生成 `decode_negative.inc` patch，仅 1 行 `stale: decode_negative.inc`；本任务未改 generator/该补丁，默认段按行归因）；② `tdd/inst/12-misc/lr.o.nn_orrr_rd.S` 明示不写多 hart 用例，故 #5 回归断言保留在证据脚本（atomic/Minor O0/O2）；③ `b7_ref`/`b7_test` 原缺 `|y|/2<|x|<|y|` 向量，已补 40 条固定种子向量与 8 条断言。
**遗留问题**：`make -k check` rc=2（既有基线红逐行归因）：`check-patch-tree` 27 problem = gem5 6 行（本分支 3 补丁待合并后 replay，私有源根 0 problem）+ chipyard 20 行 + musl 1 行（共享源树既有失配，非本任务文件）；`check-temp-dirs` 5 项（他任务陈旧临时目录，非本任务）；`gen_decode_table --check` 1 行 stale（见新发现）；其余 L1 通过。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`fp_soft.cc::rem` 的 `|x|<|y|` 分支（半区间比较、128 位精确差、符号/零/NaN/Inf/异常路径）；`inst.cc` 普通 store 两条提交路径（`writeMem` 同步/原子/FS、`completeElement` 两阶段 LSQ）与既有 `writeMemOrdered`/`completeAtomic` 的关系；`b7_ref.py`/`b7_test.cc` 向量与注释。

**判决**：通过（finding 全部已修；无未修项）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `writeMem` 仅在成功时清保留，错误返回不得清 | ✅已修 | 先判 `accessMem` 返回值，成功才调用 `invalidatePeerReservations(tc, addr, bytes)` | 注入回退该调用 ⇒ lrsc O0/O2 atomic/Minor BUG；还原重建 OK |
| F2 两阶段 store 应在 `completeElement` 提交，`pkt==nullptr` 失败请求不得清 | ✅已修 | store 分支加 `pkt != nullptr` 守卫后调用 | 注入回退两处 ⇒ lrsc O0/O2 atomic/Minor BUG；还原重建 OK |
| F3 `rem` 平局 `|x|==|y|/2`（n=0）与负除数符号 | ✅已修 | `halfCmp <= 0` 返回原 x；band 按 `-sign(x)` 打包；补 0.5/1、0.75/-1 向量 | `check_b7` 3986 vectors mismatch=0；b7_test 新旧 band 断言 PASS |
| F4 注释复述/辩解/任务号 | ✅已修 | 仅留契约/不变量/算法事实；无任务号/日期/人名 | `check_task_number_refs --check` rc=0；`git diff --check` 干净 |
| F5 证据脚本：默认/注入独立 phase、还原禁 git restore、主工作树拒绝、变更集并集 | ✅已修 | 独立 phase/tag，`cp`+md5 还原，变更集 uncommitted∪BASE..HEAD，顶部主工作树 rc=2 | 默认 50/50 rc=0、`--inject` 54/54 rc=0；主工作树 rc=2；变更集 EQUAL |

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（reviewer 未验收）
**提交号 H1**：8b17b3ea42c00e938ac0ce5e1095e61abeeeeaa3（`WIP: m24-gem5-008 修复浮点 remainder 与 LR 保留清除`）

**文件集对账**：显式 staged 6 文件 = 完成区「修改文件」逐项一致，无越界/漏提/多提：
- `sim/gem5/patches/src/arch/dadao/exec/fp_soft.cc.patch`
- `sim/gem5/patches/src/arch/dadao/inst.cc.patch`
- `sim/gem5/patches/src/arch/dadao/exec/b7_test.cc.patch`
- `sim/tools/gem5/b7_ref.py`
- `sim/gem5/changelog.md`
- 本任务书

**抽核/门控**：
- `python3 sdd/flow/check_knowledge_refs.py` rc=0（0 具体 `.work/**` 引用、0 悬空小节互指）
- `python3 sdd/flow/check_task_number_refs.py --check` rc=0
- `python3 sdd/flow/check_milestone_residue.py --check` rc=0
- `make check-component-changelog` rc=0（12 文件 × 4 断言 = 48 项 PASS）
- `git diff --check fefafdf8c` rc=0；`sim/gem5/series` 118 不变（未修改）
- 3 补丁为私有树 `make_patch` 重导出（index 行与行数一致：`b7_test` 2296→2326、`fp_soft` 1033→1056、`inst` 1874→1881）；`b7_ref.py` py_compile 通过

### 第 1 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`）：

- `run.sh --default` rc=0，`checks=50 failed_checks=0 elapsed=40s`；`run.sh --inject` rc=0，`checks=54 failed_checks=0 elapsed=486s`。
- 主工作树执行 `run.sh --default` rc=2，输出 `run.sh: refusing to run in the main worktree`。
- 私有源根 `check-patch-tree` rc=0，`14 patch set(s), 550 patches OK`；`--source-state gem5` rc=0，`gem5: OK HEAD=d5101addd792 count=1 clean=True expected=1 content=OK`。
- `make_patch.py gem5 --source <私有源树>` rc=0，`0 written, 118 unchanged (skipped)`。
- `check_b7` rc=0，`summary: B7 coverage 53/53, failures 0`、`oracle vectors=3986`、`oracle mismatch=0`；新增 band 断言 8 条全 PASS（`ftrem 0.75/1`、`ftrem 3/4`、`ftrem 0.75/-1`、`ftrem 0.5/1`、`forem 0.75/1`、`forem 3/4`、`forem 5.5/2`、`forem 0.5/1`）。
- `check_b6` rc=0，`summary: B6 coverage 30/30, oracle rows 30, failures 0`；`check_decode` rc=0。
- `gen_decode_table.py --check` rc=1，仅 1 行 `stale: decode_negative.inc`（基线红，本任务未改 generator/该补丁）。
- `check_index_blobs`/`check_component_changelog`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0。
- 变更集 = 未提交 ∪ `$BASE..HEAD` = 6 文件，与完成区「修改文件」逐项一致；`series` 118 不变。

**独立注入**（reviewer 自跑，`cp`+md5 还原，禁 `git checkout/restore/stash`）：

- 注入 #4（撤 `fp_soft.cc` band 修复）：md5 `ede65b34…`→`f5fbde41…`，重建 rc=0；`rem` O0/O2 输出 `rem(0.75,1)*100=75(期望-25) rem(3,4)*100=300(期望-100) … BUG`；还原 md5 `ede65b34…` 相等、私有源树 clean，重建 rc=0；`rem` O0/O2 输出 `… OK`。
- 注入 #5（撤 `inst.cc` 两处 `invalidatePeerReservations`）：md5 `576dd9b2…`→`f7828f81…`，重建 rc=0；`lrsc` O0/O2 输出 `lrsc old=1 sc=0(期望非0) w=3(期望2) BUG`；还原 md5 `576dd9b2…` 相等、私有源树 clean，重建 rc=0；`lrsc` O0/O2 输出 `lrsc old=1 sc=1(期望非0) w=2(期望2) OK`。

**约束核验**：

- 只改声明 6 文件，无越界；`series` 118 不变；补丁由私有树 `make_patch` 重导出（0 written）。
- 不写共享源树/构建树；不 commit/push；临时目录按 `AGENTS.md` §8。
- 注释无任务号/日期/辩解句/运行期路径；`check_task_number_refs --check` rc=0。
- 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 为 `待验收`。

**判决**：Accepted。
