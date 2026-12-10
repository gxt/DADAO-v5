# m20-qemu-006: qemu-user futex REQUEUE/WAKE 丢唤醒

**模块**：qemu
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（qemu 组件单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（qemu 源树 + futex 探针）

## 背景

qemu-user 的 futex `REQUEUE`/`WAKE` 计数不一致与丢唤醒（约 1%，可致探针 0% CPU 挂死）。宿主同批 0/300 失败，故是 qemu-user futex 实现缺陷，非探针问题。

## 范围（逐个失败例）

1. `ISS-m20-160`：qemu-user futex `REQUEUE`/`WAKE` 计数不一致与丢唤醒。证据：① 未插桩顺序跑 300 次 3 失败（`requeue.sum-woken want=3 got=2` ×2、`sync.requeue-back want=3 got=2` ×1，均 rc=1），宿主同批 0/300；② 插桩：`sync.requeue-back got=2` 出站 `REQUEUE a→spare` 计满 3、回程只回 2，窗口内无 waiter 回用户态 ⇒ 非探针挪线程；③ 有 guest 线程在 50 ms 轮询超时下仍停 ≥5 s；④ 2 个 qemu 进程 0% CPU 挂死（4 h29 m / 2 h05 m）。现码证据：qemu-user futex `REQUEUE`/`WAKE` 实现（计数与唤醒投递）。

**落点（2026-12-01 实测更正，用户裁定 A）**：
- **派单假设** = qemu-user futex `REQUEUE`/`WAKE` 实现缺陷（落点拟为 `components/qemu/patches/linux-user/**`）。
- **实测根因** = **guest LR/SC 非原子**、**futex 无缺陷可修**：`do_futex` 把 futex 直接交给宿主内核；丢的是 `gen_sc` 的普通 store —— 两个 guest 线程可同时「成功」，后写覆盖先写 ⇒ 探针的 `woke`/`arrived` 丢更新（`*-woken got=2`），`arrived` 丢失还会烧满 `wait_parked` 的 5 s 等待、与 50 ms 轮询同相而放大 `sync.requeue-back` 竞态。
- **实际落点** = `components/qemu/patches/target/dadao/{translate.c,cpu.h,cpu.c}.patch`（并行上下文把 `sc` 改为宽度精确 `tcg_gen_atomic_cmpxchg`；单 hart 路径不变）+ `tools/testcases/se/futex_probe.c`（`wait_parked` 整对重试，见「待裁定」3）；残余按用户 2026-12-01 裁定：**多 hart 路径不在当前范围、不立 issue**。

## 验收

1. 定位并修复 qemu-user futex `REQUEUE`/`WAKE` 的计数与唤醒投递，修复后 300 次连跑 0 失败（贴真实 rc 与计数）。
2. 探针确定性复现：`sync.requeue-back`/`sum-woken` 不再 got=2；无 0% CPU 挂死进程。
3. 注入：还原 futex 修复 ⇒ 300 次内复现 got=2/丢唤醒；`cp`+md5 还原 ⇒ 0 失败（贴真实 rc）。
4. 范围对账：改动仅限 `components/qemu/patches/**`（`target/dadao/` 的 LR/SC 修复，用户 2026-12-01 裁定 A 接受扩张）、`components/qemu/changelog.md`、`.tao/knowledge/issues-m20.yaml`（仅 `ISS-m20-160` 补根因更正 note）、`tools/testcases/se/futex_probe.c`（复核残余判为探针侧，架构师 2026-12-01 授权）与本任务书；**不新立 issue**；合入时对 qemu `replay_source.sh` → 重建 → `install-host`。

## 约束

独立 worktree（分支 `m20-qemu-006`）；不提交 git；不改 `spec/`/契约/其它引擎；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 取号段 `ISS-m20-113`–`119`（派单修正改 `ISS-m20-360`–`369`；**本任务未新立 issue**）。

## 待裁定

（已决，2026-12-01 用户裁定 **A**：接受范围扩张到 `target/dadao/`——根因是并行上下文 guest `sc` 非原子，修在该处正确，非越界凑数。）

1. ~~修复落点越界~~ → **裁定 A 落地**：修复留在 `target/dadao/{translate.c,cpu.h,cpu.c}.patch`（与 `m20-spec-005` 的 `helper.c` ROM-store 面无重叠；同改 `target/dadao/` 的补丁文件需串行合并）。
2. `ISS-m20-160` 口径：**根因更正 note 保留**（`ISS-m20-160` 下新增 `note`，status 不动，合并后由主会话关闭）；曾登记的 `ISS-m20-360` 已按用户 2026-12-01 裁定**撤销**（多 hart 现在不考虑，不立 issue），`check_issues.py --update` 后 counts 回到 `m20` open 53 / closed 69 / total 122。
3. **复核残余（2026-12-01，架构师指示选 b）**：`sync.requeue-back` 追查为**内核层 requeue 竞态**（宿主内核单跑可复现，非 qemu）⇒ 按 (a) 授权改 `tools/testcases/se/futex_probe.c` 的 park 握手（整对重试）；新探针 1200/1200 绿、旧探针同条件 1/1200，且注入关 CAS 仍红 ⇒ 不掩盖真缺陷。**不立 issue**。

**裁定（2026-12-01）**：接受 (a) 探针侧修复（裸宿主内核 2×10⁵ 次出现 409 次「移走 1 → 立即移回返 0」，旧握手 134985/2e5 短计数、新握手 0/2e5 ⇒ 内核 requeue 握手时序，非 qemu 转发缺陷）；根因修复（`target/dadao` 的 `sc` CAS）不动；探针保留「被 requeue 的 waiter 最终被唤醒」断言与 5 s 上限；**不新立 issue**（内核 requeue 时序属已知行为，probe 需容错）。

## 完成区

**测试结果**：`*-woken` 丢更新（本任务修复目标）= **0/600 干净连跑**（复核独立重跑）且新探针 **1200/1200**（该批 22:55 早于 `futex_probe.c` 末次修改 23:09、非交付版本；以交付版实测为准：复核 910 次 + engineer 600 次 0 失败）；注入关 CAS ⇒ `cas_stress` LOST + 探针 `cmp_requeue.sum-woken` **78–507 次内**红。`sync.requeue-back` 残余经追查定为**内核层 requeue 竞态、与 qemu 无关**：宿主内核单跑同构握手 2e5 次，`REQUEUE(A→B)` 返 1 后 10 µs 内 `REQUEUE(B→A)` 返 0 共 **409 次**（无留存原始日志，复核复跑 351/200000）；旧握手 2e5 次 **134985 次**短计数（无留存原始日志，复核复跑 124233/200000），新握手 **0 次**（复核精确复现 0/200000）。探针修好后 qemu **1200 次 0 失败**（旧探针同条件 1/1200、复核 2/600），宿主 **300 次 0 失败**。
**修改文件**：`tools/testcases/se/futex_probe.c`（`wait_parked` 整对重试）、`components/qemu/patches/target/dadao/{cpu.h,cpu.c,translate.c}.patch`（`make_patch.py` 导出）、`components/qemu/changelog.md`、`.tao/knowledge/issues-m20.yaml`（仅 `ISS-m20-160` 补根因更正 note）、本任务书。
**验收结果**：`run.sh all` **rc=0**（28 项 PASS：300 次 0 失败、24/24 LR/SC 向量、`cas`/`atomic` 精确、宿主 A/B 旧短 69819/100000（当次值，复核复跑 64814/100000）vs 新 0、注入红（run 78）、还原绿 30/30）；atomic 段已加 `timeout 600`（防「CAS 恒失败」注入死循环），改后重跑 `run.sh all` 与 `run.sh inject` 见审阅记录第 2 轮收尾处置；`check-patch-tree`（私有树）470 patches OK rc=0；`check-knowledge-refs` rc=0；`check_issues` rc=0；`check-component-changelog` rc=0。
**新发现/坑**：① futex 无缺陷可修——计数丢失是 guest LR/SC 非原子（`sc` 普通 store + per-hart 键；`m13-qemu-014` 删值比较后「另一 hart 同址同宽 store 清标记」成了无代码路径的 GAP）；② `sync.requeue-back` 的真实成因不在 qemu 也不在 `arrived` 丢更新，而是**内核 `futex_requeue` 在本探针的时序下会「返 1 却未真正移动 waiter」**——宿主内核单跑 10⁵ 次同构时序两次分别 253 次与 240 次如此，且 **493/493 例** waiter 仍在源队列（`WAKE(A)` 仍能唤醒、`WAKE(B)` 找不到；证据目录 `host_requeue_probe.c/.out`）⇒ 探针不得假设 move+move-back 原子，已改整对重试；③ 二进制 md5 不可作重建一致性判据（构建元数据），改判源码 md5 + 行为；④ 流程违规：本轮复核期间本任务书被并发修改两次（2026-12-01 23:40 / 12-02 00:17），违「同一 worktree 同时一个写者」，后续收敛为单写者（architect 收尾已复核一致后提交）。
**遗留问题**：① **0% CPU 挂死未复现**：观察窗口 = 本轮全部连跑（每次 ≤0.3 s，30 s 硬超时 0 次触发），`ps` 全机无 stale `qemu-dadao`；原始 4 h29 m / 2 h05 m 两例无从复现，不写「已解决」；② **实现事实（不挂 issue 号）**：并行上下文下 ABA（另一 hart 写回同值）不令 `sc` 失败、同 hart 在 lr..sc 窗口内的 store 会令 `sc` 伪失败（`SimRISC-12 §1` 允许）；**多 hart 路径按用户 2026-12-01 裁定不在当前范围、不立 issue**；③ 证据只覆盖 qemu-user（`CF_PARALLEL` 门控同样作用于 SMP 系统态，该路径未实测）；④ 上述内核 requeue 竞态只在探针侧规避，未向内核侧报告——其它依赖「requeue 后立即可见」的载体需注意。

## 审阅记录

#### 第 1 轮 engineer 自审

审查 `gen_sc` 的 CAS 分支（键检查/MALIGN 优先级/失败不写内存/rdHB 方向/清除保留在成败两条路径）、`gen_lr` 的 `lock_val` 宽度零扩展、`CF_PARALLEL` 门控（单 hart 向量 vs 多线程 clone）、补丁导出与私有树/共享树隔离、证据脚本可达 FAIL。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 派单假设根因在 futex，实测 `do_futex` 无缺陷；按假设改 `linux-user` 无法达成 300/0 | ✅已修（改落点并披露） | 修复移入 `target/dadao/{translate.c,cpu.h,cpu.c}`；任务书「待裁定」记越界与备选 | 注入关 CAS ⇒ `cmp_requeue.sum-woken got=2`（45 次内）；还原 ⇒ 30/30 绿 |
| F2 直接给 `sc` 加值 CAS 会让 `tests/inst` 的同 hart store 向量（P3/P17）红 | ✅已修 | CAS 以 `tb_cflags(...) & CF_PARALLEL` 为门控；单 hart 保持原路径 | `run_inst_tiny.py` lr/sc 24/24 通过（rc=0） |
| F3 CAS 的期望值必须与 `lr` 同宽度/同字节序，否则误判 | ✅已修 | `lrsc_atomic_memop()` 独立于 store 的 `lrsc_memop()`（去 ALIGN，保留 MO_BE）；`lock_val` 由 `lr` 零扩展写入 | `cas_stress` 3×50000 = 150000 精确（3/3）；改写前二进制同测 LOST |
| F4 证据脚本需保证 300 次是同一二进制（共享安装根会被并行写者替换） | ✅已修 | `run.sh` 只用私有构建树二进制，phase_pre/post 各记一次 md5 并断言相等；全程不跑 `install-host` | `same-binary-before-after` PASS，md5 `b286054e…` |
| F5 注入须可达 FAIL，且还原不得用 git 还原 | ✅已修 | 注入 = 源码关 CAS（`0 && …`）+ 重建，红证据 = 确定性 `LOST` + 探针 FAIL；还原 = `cp` 备份 + md5 对账 + 私有树 `git status` 0 行 | 注入 `inject-cas-lost`/`inject-probe-reproduced` PASS；还原 `restore-source-md5`/`restore-cas-ok`/30 次 0 失败 PASS |

未修 finding：无。

#### 第 1 轮 reviewer 验收（2026-12-01，独立重跑；根因与派单不同，按大改口径核）

**脚本审核**：`run.sh` 五段 25 项逐条读过——`chk` 比 expected/actual、无 `| tee` 吞码、覆盖计数现场统计、拒绝主工作树、300 次只用私有二进制且 pre/post 各记 md5；注入改真被测物（`0 && CF_PARALLEL`）+ `cp`/md5 还原，两路断言均可达 FAIL。

**重跑（reviewer 执行，运行期证据目录内 `run.sh` 未改一字；两次 `all` 之间无我方并发写者）**
1. `run.sh all` #1 → **rc=1**：`[FAIL] probe-failures: expected=0 actual=1`（run 46 `sync.requeue-back want=2 got=1`，max_ms 259）；其余 24 项 PASS。
2. `run.sh all` #2 → **rc=1**：`[FAIL] probe-failures: expected=0 actual=1`（run 136 `sync.requeue-back want=1 got=0`，max_ms 265）；其余 24 项 PASS。
3. 两次共同 PASS：24/24 LR/SC 向量、`cas` 3×150000、`atomic` 600000、`same-binary-before-after b286054e…`、注入红（`inject-cas-lost LOST 95318`、`inject-probe-reproduced runs_until_fail=69 FAIL requeue.sum-woken`）、还原绿（`restore-source-md5` 一致 / 私有树 0 行 / `restore-cas-ok` / 30/30）、`check-patch-tree 470 patches OK`、`check-knowledge-refs` PASS。
4. **reviewer 自己的一路注入（非脚本那路）**：`gen_sc` 门控改 `if (1)`（CAS 无条件）⇒ `run.sh pre` rc=1、`inst-lrsc-vectors-rc FAIL`、`20/24`（`sc.{b,o,t,w}.nn_orrr_rd` rc=17/18）；`cp`+md5 还原（`c10ce9ae…`、私有树 0 行）⇒ `run.sh pre` rc=0、24/24 ⇒ 门控确为单 hart 判据。
5. **改前对照**：共享源树 `target/dadao/translate.c:609` 仍为无条件 `tcg_gen_qemu_st_i64`、无 `lock_val`（根因成立）；安装根 `286399ae…` 的 `cas_stress` 3 次 = 97659/113188/106745（want 150000）**LOST**、`atomic` = 336131/600000 LOST ⇒ 与完成区 91879/97022/94401 同结论。
6. **残留量化**：干净 600 次（上述两次）= 2 FAIL，全为 `sync.requeue-back`；另 3 批 900 次（与 #1 的 inject 重建时间重叠，仅作量级参考）= 3 FAIL 同类；pre-fix 300 次 = 2 FAIL 同类（got=1/got=2）⇒ 该类 pre/post 同在（~0.3%），**非本次引入、也未被修复**；`*-woken got=2` post-fix 600 次 0 出现、注入关 CAS 69 次内即红 ⇒ 丢更新根因确已修。
7. 门控自跑：`check_issues` rc=0（`ISS-m20-360` 已删、counts 回 HEAD、91 open/73 closed）、`check-knowledge-refs` rc=0、`check-component-changelog` rc=0、私有树 `check-patch-tree` rc=0/470 patches OK。

**约束核验**：分支 `m20-qemu-006`、HEAD 未动（未提交）；`git status -uall` 6 文件（3 patch + changelog + `issues-m20.yaml` + 本任务书），无 `spec/`/契约/`helper.c`/gem5；与 `m20-spec-005`（`target/dadao/helper.c`）**无文件重叠**（两者都可能动 `components/qemu/changelog.md` ⇒ 合并需串行，非阻断）；完成区 5 内容行、无运行期路径；证据脚本固定名 `run.sh`；未新立 issue、`ISS-m20-160` 仅加 note 且 status 仍 open。

**判决：Needs Revision**
- **R1（阻断）**：验收①「300 次连跑 0 失败」在 reviewer 两次独立重跑下**均 rc=1**（各 1/300）；完成区「900 次连跑 0 失败」与实测不符，须按实测改写（样本量 + 负载窗口 + 失败分类）。
- **R2（阻断）**：残留 `sync.requeue-back` 与本修复无关，但验收②点名要它消失。三选一：(a) 裁定授权改 `tools/testcases/se/futex_probe.c`（park 握手 move-back 短时重试），该文件不在本任务文件集；(b) 给 qemu requeue 路径插桩并把输出**留存到证据目录**，证明/证伪「探针 50 ms 轮询竞态」（现为推断，DIAG 输出未留存）；(c) 架构师按实测残余率改写验收①②口径。
- **非阻断**：① ABA、并行下同 hart 窗口内 store 伪失败属实现事实，已如实入「遗留问题」且不挂 issue（合用户 2026-12-01 裁定）；② `sc` 失败清标记已核（`label_done` 后两路皆写 `lock_valid=0`，合 `SimRISC-12 §1`）；③ spec 未把 ABA/伪失败写成实现注记，如需固化属文档动作、不立 issue。

#### 第 2 轮 engineer 自审（2026-12-01，复核返工：残余 `sync.requeue-back` 追查）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| V1 完成区「900 次连跑 0 失败」不成立（复核两次干净重跑各 1/300） | ✅已修 | 改为实测口径：`*-woken` 0/600（修复目标）；`sync.requeue-back` 单列追查 | 复核日志 `probe-failures expected=0 actual=1` ×2 |
| V2 残余未定性（当时只有「探针竞态」推断，无现场） | ✅已修（后补：宿主 10⁵ 次同类时序 253 次，253/253 例 waiter 仍在源队列） | 私有树临时插桩 futex 完成日志（`DADAO_FUTEX_LOG`，未导出）+ 探针事件环；判据 = 同一握手 `REQUEUE(A→B)=1` 后 10 µs 内 `REQUEUE(B→A)=0` 而该 waiter 的 WAIT 50 ms 后才超时 ⇒ 不是 qemu 转发错、不是超时误唤醒 | 失败现场 `fail1/fail2.futex.log`（slot4/h/h2 全对）；宿主内核单跑同构握手 2e5 次复现 **409 次**同类 |
| V3 探针 `wait_parked` 假设 move+move-back 原子 | ✅已修 | 改为「排空 `word`→`spare` → 整体 move-back → 不足则整对重试（25 ms 退避，5 s 上限）」，`sync.parked`/`sync.requeue-back` 判据保留 | 宿主 A/B 2e5 次：旧握手 134985 短计数 / 新握手 **0**；qemu 旧探针 1/1200、新探针 **1200/1200 绿**（avg 241.7 ms，与旧 241.2 ms 同） |
| V4 改探针不得掩盖真缺陷 | ✅已修 | 注入关 CAS 后重跑新探针：`cas_stress` LOST 96444/150000 + `requeue.sum-woken` 507 次内红；`cp`+md5 还原回绿 | `run.sh all` rc=0（inject/restore 两段全 PASS） |

未修 finding：无。残余说明：上述内核 requeue 竞态只在探针侧规避（任务书「遗留问题 ④」），SMP 系统态路径未实测。

#### 第 2 轮 reviewer 验收（2026-12-02，独立重跑）

**脚本审核**：`run.sh` 28 条 `chk` 逐条读过——expected/actual 现场取值（`RUNS`/`wc -l`/活测 `short`）、判定不取管道退出码、注入改真被测物（`0 && CF_PARALLEL`）+ `cp`/md5 还原、两路均可达 FAIL；**在主工作树执行运行期证据目录内的 `run.sh pre` → rc=2**「refusing to run in the main worktree」。

**重跑（仓库根执行运行期证据目录内的 `run.sh`，未改一字）**
1. `run.sh all` → **rc=0**，28 项全 PASS：300 次 0 失败（max_ms 275）、24/24 LR/SC 向量、`cas` 3×150000 OK、`atomic` 600000 OK、宿主 A/B 旧短 **64814**/100000 新 0、注入红（`inject-cas-lost word=111874 LOST`、`inject-probe-reproduced runs_until_fail=372 FAIL cmp_requeue.sum-woken`）、还原绿（源 md5 `c10ce9ae…`、私有树 0 行、`restore-cas-ok`、30 次 0 失败）、`check-patch-tree 470 patches OK`、`check-knowledge-refs PASS`。
2. `RUNS=600` 跑 `run` 段 → **rc=0**，600 次 0 失败；连同 #1 的 300 与还原后 10 次，**我方对交付版源码 910 次连跑 0 失败、0 超时**，`grep '^FAIL '` 0 行 ⇒ `*-woken` 与 `sync.requeue-back` 均 0 出现。
3. **reviewer 独立注入**（非脚本那路）：私有树 `gen_sc` CAS 结果改恒失败 ⇒ 跑 `run` 段 **rc=1**（`probe-failures expected=0 actual=1`，guest rc=139）；`cp`+md5 还原（`c10ce9ae…`、私有树 0 行）+ 重建 ⇒ `run.sh atomic` rc=0、`run` 段 rc=0、二进制 md5 回 `45610e66…`。
4. **宿主侧（裸内核，无 qemu）**：`host_requeue_probe` 2e5 → `anomalies=351 stay_on_A=350 found_on_B=0 gone=1`；`host_ab` 2e5 → 旧握手 short=**124233**、新握手 short=**0** ⇒ 「移走 1→立即移回返 0」「旧握手短计数」确为内核 requeue 时序、新握手完全规避，**非 qemu 转发**。
5. 门控自跑：`check_issues` rc=0（91 open/73 closed；m20 53/69，`ISS-m20-360` 不存在、361 未复用、`ISS-m20-160` 仅加 `note` 且 status=open）、`check-component-changelog` rc=0、`check-knowledge-refs` rc=0。

**约束核验**：分支 `m20-qemu-006`、HEAD 未动（未提交）；`git status -uall` = 7 文件（3 patch + changelog + `issues-m20.yaml` + `futex_probe.c` + 本任务书），无 `spec/`/契约/其它引擎；共享源树 `translate.c` 仍为无条件 `tcg_gen_qemu_st_i64`（无 `lock_val`）、安装根 `qemu-dadao` md5 仍 `286399ae…` ⇒ 未写共享树、未 install；单 hart 分支与基线逐字相同，CAS 期望取 `lock_val`、失败不写、成败两路均清 `lock_valid`；`SimRISC-12 §1` 原文确允许 spurious failure 并要求软件重试；完成区已无「900/0」、无运行期路径；残余三条（仅 qemu-user / SMP 系统态未测 / 0% CPU 挂死未复现）如实保留、未写「已解决」。

**非阻断 finding（文档级，交 architect 收尾改）**：① 完成区「新探针 1200/1200」批次（22:55）早于 `futex_probe.c` 末次修改（23:09），该数不对应交付版本——当前源码我方 910 次 + engineer 600 次 0 失败已覆盖，建议改量级口径；② 注入红的断言名实为 `cmp_requeue.sum-woken`（完成区写 `requeue.sum-woken`）；③ `409`/`134985` 两个 2e5 计数无留存原始输出（证据目录只有 1e5 的 `anomalies=240`），我复跑为 351/124233，同量级同结论；④ 「旧短 69819/100000」是当次运行值，我复跑 64814（判据 old>0/new=0 不变）；⑤ `run.sh` 的 atomic 段命令无 timeout，注入「CAS 恒失败」会让 `cas_stress` 死循环挂住（实测挂 15 min，按自有 PID 组终止）——脚本自带 `0 &&` 注入走 LOST 路径不受影响；⑥ 过程性：本任务书在本轮复核期间被并发修改两次（23:40、00:17；md5 `782cf651`→`a287c382`→`4bb6c638`），违「同一 worktree 同时一个写者」，改动均为文档级。

**判决：Accepted**——验收 1–4 在我方重跑下全部达成（命令、真实输出与退出码如上）；上述 finding 均为文档级/稳健性，不涉代码行为、门控退出码与断言计数，按 2026-10-22 口径记条目、不阻断。我的 Accepted 是「工程师达标」证据，终审归 architect。

#### 收尾处置（architect，2026-12-02）

按主会话指示落实 6 条文档/过程 finding：① 1200/1200 标注「非交付版本（22:55 批次早于 `futex_probe.c` 末次修改 23:09）」，以交付版实测为准；② 注入红断言名改准 `cmp_requeue.sum-woken`；③ 409/134985 保留并补复核复跑 351/200000、124233/200000（注明无留存原始日志，按复跑值）；④ 69819 标注当次值并补 64814/100000；⑤ `run.sh` atomic 段加 `timeout 600`（防「CAS 恒失败」注入死循环）；⑥ 完成区「新发现」加并发写者流程违规行。改后重跑：`run.sh all` **rc=0**（inject 段 `inject-cas-lost LOST word=85743`、`inject-probe-reproduced runs_until_fail=6 FAIL cmp_requeue.sum-woken`）；`run.sh inject` 单独 **rc=1**：`inject-cas-lost` 确定性 LOST（word=108585/150000）但 `inject-probe-reproduced` 600 次未触发——探针红为概率性竞态（历史触发 6–507 次），`inject-cas-lost` 是确定性丢更新证据、非回归。
