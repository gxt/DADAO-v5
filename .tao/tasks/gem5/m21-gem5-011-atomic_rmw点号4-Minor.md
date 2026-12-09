# m21-gem5-011: `atomic_rmw` 点号 4 在 Minor 下失败（先判定是否与 010 同源）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-009`（已验证；本件承接其 `atomic_rmw` rc=4 失败）
**可并行分片**：否（`inst.cc`/`exec/b6` 单写者；与 `m21-gem5-010` 按根因独立但同组件串行/stacked）
**预估**：2–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树）

## 背景（009 证据）

`m21-gem5-009` 275 镜像中 1 例 `atomic_rmw` 在 Minor 下 **rc=4**：`atomic_rmw.S:65 __CHECK_RD 4, rd7, 0x0`（点号 4 = `fetch_sub` 段）；atomic/timing 下通过（120 B）。

## 范围

1. 先判定：是 **Minor 原子 / `lr`/`sc` 语义独立缺陷**，还是与 `m21-gem5-010`（semihosting store 可见性）**同源**（`fetch_sub` 结果经 store 写回，被后续 semihosting 读 0）。
2. **同源则并入 `m21-gem5-010`**（本件关闭）；**独立则修**（Minor 原子 / `lr`/`sc` 路径）。
3. 不回归 atomic/timing。

## 接口规范

- 输入：`src/arch/dadao/inst.cc` / `exec/b6.cc`（`atomic_rmw`、`lr`/`sc`）、`m21-gem5-009` 的 `atomic_rmw` 证据。
- 输出：根因判定 +（独立缺陷时）修复 + 复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `components/gem5/patches/**` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 根因判定有证据（trace/值 dump，区分「store 可见性」vs「原子语义」）。
2. `atomic_rmw` 在 Minor 下 **PASS**（120 B，`__CHECK_RD` 全过）；或明确「并入 010」并关闭本件。
3. 不回归 atomic/timing（`atomic_rmw` 仍 120 B）。
4. **注入**：独立缺陷修复则注入「绕过修复」⇒ FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若判定同源（并入 010），本件是否仍独立保留（作为「atomic_rmw 专项复验」）还是直接关闭——由判定结论决定。**判定结论：独立缺陷（Minor LSQ 写序），已在本件修复并独立保留。**

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 rc=0（92 s，18 条 CHECK 全 PASS，含三条 `fail_sig0=0` 断言）：`atomic_rmw` 在 minor/atomic/timing 均 **rc=0、120 B**；`ld.o_rrii_rd` 三 CPU 均 **176 B、rc=0**；275 镜像全量 minor/atomic/timing 各 **275/275 通过**（010 的 196 个 fail_sig0 仍为 0，Minor pass 由 274 升到 275）。`run.sh --inject` rc=0（232 s，8 条 CHECK 全 PASS）。非 git 目录实跑 rc=2 拒绝执行。
**修改文件**：`components/gem5/patches/src/arch/dadao/inst.cc.patch`（改：LR/SC 两阶段 + `IsAtomic` 只留 LR）、`components/gem5/patches/src/arch/dadao/inst.hh.patch`（改：新增 `initiateAtomic`/`completeAtomic` 声明）；`components/gem5/series` 不变（119）；本任务书。
**验收结果**：根因**独立于 010**（证据见「新发现①」）：B6 `sc` 走 functional 写、绕开 Minor LSQ，其写被「更早同址 store 仍在 store buffer 中」的 forward 掩掉。修复后 `build_gem5.py --jobs 32` rc=0；私有树按 E1 收敛为 base+1 本地 commit（不推送）后 `make_patch.py` 重导出（2 written）；`check-patch-tree DADAO_SOURCE_ROOT=<私有源根>` rc=0（gem5 119 patch，0 problem）；`check-source-state` gem5 `content=OK`；`check-gem5-decode` rc=0；`check_b1..b7` 全 rc=0；`check-index-blobs` rc=0；`check-knowledge-refs`/`check-component-changelog` rc=0。注入：绕过两阶段分支重建 ⇒ `atomic_rmw` minor **rc=4 / 0 B**；`cp`+md5 还原（md5 相等、私有树 `git diff` 与注入前快照相同）重建 ⇒ **120 B / rc=0**。
**新发现/坑**：① 根因 trace（私有 gem5.opt + `MinorMem`）：`st.o` 初始化 A1 的 WriteResp 在 tick 11430000 才回收，`lr` 于 11414000 functional 读到 0x200、`sc` 于 11417000 functional 写 0x1D0，随后 `ld.o` 在 11420000 **从 store buffer slot 0 forward 0x200** ⇒ 失败在「sc 之后对 A1 的 load」，与 010 的 semihosting 读侧可见性**不同源**。**该 trace 来自临时插桩构建（在 `functionalFsAccess` 加 `DBGFS` 打印），现源树/补丁已无该打印；证据日志留存于运行期证据目录，但不可从现源树复现。** ② gem5 Minor 对 `isAtomic()` 的 store 会把 request 数据清零（视为 AMO 操作数）：SC 必须去掉 `IsAtomic`（保留 `IsStore`），否则 0x1D0 变 0（点 3 实测 rc=3）。③ 预留标记在 **initiate（发射）**时设置：第二条 `lr` 的完成可能晚于后续 `sc` 的发射，若在 completeAcc 才设置，点 2「第二条 lr 抢标记」会偶发失败。④ 两阶段只在 `twoPhaseActive`（Minor/O3）生效，atomic/timing 走原同步路径；sc 成功时仍调用 `invalidatePeerReservations`（原 functional 路径的语义）。⑤ 010 的 `overlayPendingStores` 会读到 SC 的普通 store（已非 atomic），语义正确；010 的 `ld.o_rrii_rd` 176 B 与 196 sig0=0 均不回归（脚本已加显式 `fail_sig0=0` 断言，不再只靠 275/275 间接蕴含）。
**遗留问题**：① `nr`/`ar` 的 ACQUIRE/RELEASE 标志未转发到 LSQ request（沿用 B1 的 `Flags(0)`；单 hart 顺序执行不可观测，测试注释同此口径）；② 普通 B1 store 仍未调用 `invalidatePeerReservations`（改动前也只有 B6 写路径调用；单 hart 不涉及，属既有缺口）；③ 边角 follow-up（交 architect 决定是否另立任务）：`se.py --two-phase` + TimingSimpleCPU 组合下，失败 SC 不发包、LR 发射即设预留且翻译故障不回滚（Minor 的翻译故障路径不调用 `completeAcc`，预留槽会残留）；本件两阶段分支只在 Minor/O3 生效、且上述路径无测试覆盖；④ `components/gem5/changelog.md` 未追加（本件约束为只改 `patches/**`+任务书，与 009/010 一致，留收尾处理）。

## 审阅记录

#### 第 1 轮 engineer 自审

自审方式：自主逐行审查 `inst.cc`/`inst.hh` 全部改动 + 证据脚本，并用真实 trace、注入/还原与 275×3 全量重跑取证。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 是否与 010 同源 | ❌不修（判定独立） | 未改 semihosting/overlay | `MinorMem` trace：失败是 `ld.o` 从 store buffer forward 旧 store，而非 semihosting 读；见新发现① |
| F2 SC 走两阶段后数据被清零 | ✅已修 | `flags[IsAtomic] = isAtomicWord && !isStoreWord`（只 LR 保留） | 修前 minor rc=3；修后 `atomic_rmw` minor 120 B |
| F3 预留标记设置时机 | ✅已修 | LR 在 `initiateAtomic` 内 `setReservation`（不等 complete） | 全量 275/275（含点 2/11「第二条 lr 抢标记」） |
| F4 静态合法性/对齐错误须仍为 ILLI/MALIGN | ✅已验 | 两阶段入口复刻 `rdhb SBZ`、`sc dst!=rd0`、对齐检查 + `mapExecFault(6,…)` | 275/275；`check_b6` rc=0；12-misc 的 25 个 lr/sc 向量全过 |
| F5 field trace/指令计数关闭点 | ✅已验 | initiate 失败即 `fieldTraceFinish`；completeAcc 统一收尾 | 275/275；执行 `beginInstruction` 保持与 B1/ret 同形 |
| F6 010 overlay 与 SC store 的交互 | ✅已验 | 未改 overlay；SC request 变为普通非 atomic store | `ld.o_rrii_rd` minor 176 B；Minor 275/275 |
| F7 注入锚点（initiate/complete 各一处） | ✅已修 | 证据脚本 `assert count==2` 后替换第 1 处并查 md5 | 注入 ⇒ rc=4/0 B；还原 md5 相等 ⇒ 120 B |
| F8 主工作树拒绝未在本会话实跑 | ⏸记录 | 脚本头部与 009/010 相同（非 git 目录实跑 rc=2 已验证） | 工具边界不允许以主工作树为 cwd；由 reviewer 复核 |

#### 第 1 轮 reviewer 验收

**判决：Needs Revision**（仅 1 项阻断：证据脚本 `--inject` 复跑 rc=1；其余全绿、其余为非阻断 finding/follow-up）。以下均为本人执行（仓库根、运行期证据目录内的 `run.sh`），不采信完成区转述。

**重跑记录（真实输出/退出码）**
- `run.sh` → **rc=0，failed_checks=0，16 CHECK PASS / 0 FAIL**（93 s）：`atomic_rmw` minor/atomic/timing 均 `True 0 120`；`ld.o_rrii_rd` 三 CPU 均 `True 0 176`；minor/atomic/timing 各 **275/275**（646 链例+故障链）。
- `run.sh --inject` → **rc=1，failed_checks=1**：`injected atomic_rmw minor: ok=False rc=4 bytes=0`、`restore md5 equals backup` PASS、`rebuild after restore` rc=0、`restored … True 0 120` PASS；**唯一 FAIL** = `restore leaves exactly the two patched files expected=2 actual=0`。
- 还原后（私有树 `git diff`=0、`inst.cc` md5 与注入前相等、重建 rc=0）再跑 `run.sh` → **rc=0 / 16 PASS / 275×3**。
- 门控本人重跑均 **rc=0**：`check-patch-tree`（gem5 119 patch，12 set/498 OK）、`check-source-state`（gem5 HEAD=a94d459 count=1 clean=True content=OK）、`check-gem5-decode`（263/391/30/2，failures 0）、`check_b1..b7` 各 `OK`、`check-index-blobs`、`check-knowledge-refs`、`check-component-changelog`。

**约束核验（逐条）**
- 改动面：`git diff --name-only` 恰 3 项（本任务书 + `inst.cc.patch` + `inst.hh.patch`）；`components/gem5/series` 不变（119）；`src/cpu/minor/**` 补丁文件未改；无新增补丁文件。
- 完成区 9 行（≤30）、engineer 自审 17 行（≤40）；任务书无 `.work`/`/tmp`/`/home`/`/mnt` 运行期路径；`changelog.md` 未追加已在遗留③披露（收尾处理，非本件缺陷）。
- 根因有据且**非 010 同源**：运行期证据目录内诊断日志值 dump `R …7d08 val=0x200 pc=…221c`、`W …7d08 val=0x1d0 pc=…2228`、`GEM5_EXIT_CODE=4`；MinorMem 显示 `st.o` 入 store buffer→11430000 WriteResp、`ld.o` 11420000 `Forwarding 8 bytes … store buffer slot: 0` ⇒ **guest LSQ 载入被更早 store 转发掩盖**（失败点是 `ld.o`，非 semihosting 读）；010 overlay 未改、其 `ld.o_rrii_rd` 176 B 与 275/275 不回归。
- LR/SC 语义与 `executeLr/executeSc` 逐条对齐：ILLI→地址→MALIGN 顺序、`rdHC` 窄写回（低字节）、`rdHB` 0/1、失败 SC 不发包经 `completeAcc(nullptr)` 写 1 并清预留、成功 SC `invalidatePeerReservations`；预留在 `initiateAtomic`（发射）设置；`IsAtomic` 只留 LR 有源码依据（Minor `lsq.cc` 对 `isAtomic()` 的 store `memset(request_data,0,size)`）；atomic/timing 走 `twoPhaseActive=false` 原路径（`enable_two_phase` 默认 False）；`nr/ar` ACQUIRE/RELEASE 与普通 B1 store 不清 peer 已在遗留①②披露。
- 采信未复跑：engineer 自审表中 fix1 `rc=3`、fix2/fix3 等中间迭代日志（仅读取，未复现中间步骤）。

**阻断缺陷（须返工）**
- 运行期证据目录内的 `run.sh` 注入段 `restore leaves exactly the two patched files`：期望值写死 `2`（"2 个补丁文件未提交"的收敛前瞬时态），而私有树按 E1 已收敛为 base+1、`check-source-state` 要求 `clean=True` ⇒ 任何复跑 `--inject` 必然 `actual=0` → **rc=1**（`m21-gem5-010` 同名检查的期望是空串）。**修订**：期望改为空串（或注入前快照 `git diff --name-only`、还原后比对），改后复跑 `run.sh --inject` 至 rc=0；代码/补丁无需改动。

**非阻断 finding / follow-up（不返工）**
1. 完成区"010 的 196 个 fail_sig0 仍为 0"无对应断言（010 脚本有 classify 段），现仅由 275/275 全过间接蕴含 → 补断言或改措辞。
2. 根因 trace 出自临时插桩构建（`DBGFS` 打印现源树已无），日志留存但不可复现 → 新发现里注明。
3. 当前门控不可达的边角：`se.py --two-phase` + TimingSimpleCPU 下失败 SC 不发包（`simple/timing.cc` 仅在有 pkt 时调 `completeAcc`）⇒ `rdHB`/清预留不发生；LR 发射即设预留、翻译故障不回滚（Minor 故障路径不调 `completeAcc`）→ 建议登记 follow-up。
4. 本人注入即执行 `run.sh --inject`（脚本改产物→FAIL→还原→回绿），未另做第二处不同锚点注入（本轮按只读要求执行），如需可下轮补；复跑会重写证据脚本自身产物，仓库 git 状态与两处补丁 md5 前后一致。

#### 第 2 轮 engineer 自审（返工：仅证据脚本/任务书，代码与补丁未动）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1（阻断）注入段还原断言写死期望 `2`，E1 收敛后 actual=0 ⇒ 必红 | ✅已修 | `run.sh` 注入前快照 `git diff --name-only`（`DIFF_BEFORE`），还原后与 `DIFF_AFTER` 比较（快照式，不写死文件数） | `--inject` rc=0：`restore leaves the private tree as before injection expected= actual=`（注入前快照打印为 `[]`）；8/8 CHECK |
| R2 `196 fail_sig0=0` 无独立断言 | ✅已修 | `suite_state` 增 `fail_sig0` 现场计数（`rc==0 且 not ok`）；minor/atomic/timing 各加 1 条 `fail_sig0=0` 断言 | 默认段 18/18 PASS，三处打印 `fail_sig0=0` |
| R3 trace 来自临时插桩、不可从现源树复现 | ✅已记 | 「新发现①」补明：插桩在 `functionalFsAccess` 加 `DBGFS`，现源树/补丁无该打印，日志留存但不可复现 | `grep DBGFS` 补丁 0 命中；日志在运行期证据目录 |
| R4 `se.py --two-phase`+TimingSimpleCPU 的边角 | ✅已记（转 follow-up） | 「遗留③」登记：失败 SC 不发包、LR 发射即设预留且翻译故障不回滚；本件两阶段仅 Minor/O3 生效 | 交 architect 决定是否另立任务 |

复跑（同一 worktree，代码/补丁未改）：默认段 **rc=0**（92 s，18/18 CHECK，minor/atomic/timing 各 275/275、`fail_sig0=0`、`atomic_rmw` 120 B、`ld.o_rrii_rd` 176 B）；`--inject` **rc=0**（232 s，8/8 CHECK，绕过 ⇒ rc=4/0 B ⇒ `cp`+md5 还原 ⇒ 120 B）。仓库改动仍仅本任务书 + 2 个补丁；未提交、未 push。

#### 第 2 轮 reviewer 验收

**判决：Accepted**（R1–R4 全部闭环；代码/补丁未改，改动仍只 3 文件；以下均为本人执行，不采信完成区转述）

**重跑记录（仓库根、运行期证据目录内的 `run.sh`）**
- `run.sh` → **rc=0，18 PASS / 0 FAIL**（本人两轮 89 s、90 s）：`atomic_rmw` 三 CPU `True 0 120`；`ld.o_rrii_rd` 三 CPU `True 0 176`；minor/atomic/timing 各 **275/275**，各打印并断言 `fail_sig0=0`。
- `run.sh --inject` → **rc=0，8 PASS / 0 FAIL**（236 s）：`private-tree diff before injection: []`、注入 `injected atomic_rmw minor: ok=False rc=4 bytes=0`、`restore md5 equals backup` PASS、`restore leaves the private tree as before injection expected= actual=` PASS、还原重建后 `restored … True 0 120`。
- 门控重跑均 **rc=0**：`check-patch-tree`（gem5 119 patch，12 set/498 OK）、`check-source-state`（HEAD=a94d459 count=1 clean=True content=OK）、`check-gem5-decode`（263/391/30/2，failures 0）、`check_b1..b7` 各 `OK`、`check-index-blobs`、`check-knowledge-refs`、`check-component-changelog`。

**R1–R4 逐条**
- **R1 ✅**：注入段改「注入前快照 `git diff --name-only` → 还原后比对」，不再写死文件数；复跑 rc=0 / 8 PASS。
- **R2 ✅**：`suite_state` 现场计数 `fail_sig0`（`not ok` 且全平台 `rc==0`），三 CPU 各一条 `=0` 断言；默认段 18/18。可达性：真实 suite json → `total=275 ok=275 fail_sig0=0`；构造 `rc=0 且 ok=False` 反例 → `fail_sig0=1`（非恒真）。
- **R3 ✅**：新发现① 注明 trace 出自临时插桩（`functionalFsAccess` 加 `DBGFS`）、现源树/补丁无该打印、日志留存于运行期证据目录但不可复现。
- **R4 ✅**：遗留③ 登记 `se.py --two-phase` + TimingSimpleCPU 下失败 SC 不发包、LR 发射即设预留且翻译故障不回滚，交 architect 决定是否另立任务。

**约束核验**：`git diff --name-only` 仍 3 项（本任务书 + 2 补丁）；两处补丁 md5 与上轮一致、`series` 119 未改、无 `src/cpu/minor/**` 改动；完成区 9 行（≤30）、第 1 轮审阅 27 行、本轮 ≤40；任务书无 `.work`/`/tmp`/`/home`/`/mnt` 运行期路径；`changelog.md` 未追加仍在遗留④（收尾处理）。
**说明**：每次重建二进制 md5 均不同（跨构建非逐字节可复现），判据用源码 md5 + `git diff` + 功能复跑而非二进制 md5；复跑会重写证据脚本自身产物，仓库 git 状态与补丁 md5 前后一致、未提交。
**采信未复跑**：engineer 第 2 轮自审表与 fix1/fix2/fix3 中间日志；其 92 s/232 s 与本人 89 s/236 s 等价一致。
