# m21-gem5-021: QEMU/gem5 三例执行路径差异（ISS-m21-014）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-019`（同组件串行，合入后）
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树）

## 背景（ISS-m21-014）

QEMU 与 gem5 在 `pthread_cancel`、`pthread_cond_wait-cancel_ignored`、`raise-race` 三例执行路径差异未查（QEMU 退出 0 vs gem5 rc 135）；`m21-gem5-013` 修了 SE MALIGN 投 SIGBUS/BUS_ADRALN 后这 3 例出现已知差异，只登记未分析。

## 目标

1. 对三例逐例对照 QEMU/gem5（含 atomic/timing/minor）退出码、信号、stderr/日志、guest 路径；判断差异是 guest 合法实现相关行为、SE 模拟缺口、还是已知模型差异（`known-diff`/`known-fail` 判据）。
2. 若为 gem5 缺陷：最小修复（可能涉 SE signal/线程/信号投递/地址对齐/日志），保持既有 `m21-gem5-013/014` 修复与回归；若为合法差异：给出判据与 known-diff 登记建议，并按现行 `tdd/`/测试判据确认是否需要更新（不擅自改语义）。
3. 不改 ISA/契约语义；不改 `sdd/`。

## 验收

1. 三例根因/归类表（逐例：QEMU/gem5/atomic/timing/minor 退出码/信号/关键日志/结论），有现场命令与退出码证据。
2. 若改代码：回归代表集（含 SE signal/align 相关）不回归；注入（关修复）红/还原绿；若为 known-diff：给出与 QEMU/gem5 源码/规范一致的判据与登记。
3. 门控：私有 gem5 树 `check-patch-tree --source-state gem5` OK、全量 patch-tree 0 problem、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`sdd/` 0 改；未提交/未 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据固定运行期证据目录 `run.sh`（复现/对照/回归/注入/门控）、日志与 `*_EXIT`。

## 约束

- 只改 `sim/gem5/patches/**` + `sim/gem5/series` + `sim/gem5/changelog.md` + 任务书（测试/证据脚本在运行期证据目录）；不提交/不 push；组件补丁私有树重建/导出。
- 不改 `sdd/`、不改 guest 程序语义；结论以证据为准，不凭记忆。

## 待裁定

- 无（若归为 known-diff 且需改共享测试判据，写本段交主会话确定落点）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 rc=0（67/67 CHECK PASS，274 s）：三例在 QEMU 与 gem5 atomic/timing/minor 均退出 0（QEMU 0/0/0；`flockfile-list` 对照保持 guest SIGBUS 7 rc=135 known-fail 与 QEMU 一致）；SE libc 代表集 17 例三 CPU 类/退出码一致；信号竞争探针 `c0=10 c1=5`、信号帧探针 `landed checks=63` 三 CPU 与 QEMU 一致；019/014 半主机探针一致；FS 275 镜像 Minor 275/275。`--inject` rc=0（28/28 CHECK，705 s）：三段注入（旧 `redirectTo`/禁 `SignalTakenFault` invoke/旧帧偏移）各自红、`cp`+md5 还原重建回绿。
**修改文件**：`sim/gem5/patches/src/arch/dadao/{faults.hh,inst.cc,se_workload.cc}.patch`；`sim/gem5/changelog.md`；本任务书。`sim/gem5/series` 123 行未变（补丁 3 改/120 未变，无新增文件）。
**验收结果**：三例均为 gem5 SE 缺陷、非 guest 合法差异/known-diff：① 013 时代 atomic/timing 的 SIGBUS 源自 CPU 级 `curMacroStaticInst` 跨线程复用（`m20-gem5-028` 已修）；② Minor 残留两处信号投递缺陷——`redirectTo` 对无后续 `advancePC` 路径写错 `npc`（handler 逐指令 PC 滞后 4 字节，`cancel_handler` 分支落错位导致 MALIGN 135），以及 `executeMemRefInst` 恢复 PC 吞掉 `initiateAcc` 内取到的挂起信号（丢信号/残留 frame/rt_sigreturn 错配）——分别以 `pendingAdvance` 参数与 `SignalTakenFault` 修复；③ 信号帧仍为旧 `{pc,rd,rb}` 1200 B（musl `MC_PC` 读到 rd63，取消 handler 走 tkill 回退），对齐 kernel uapi/musl 2376 B（ucontext 2248/`mcontext_t` 2080，rd/rb/ra/rf@0/512/1024/1536，rb[0]=MC_PC）并保存/恢复四组后 QEMU/gem5 路径一致。门控：私有树 `check-patch-tree --source-state gem5` content=OK、全量 13 patch set/551 patches 0 problem、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`sdd/`/`tdd/` 0 改；未提交/未 push；主工作树执行拒绝 rc=2。
**新发现/坑**：① Minor `executeMemRefInst` 对 `initiateAcc` 的 PC 保存/恢复会吞掉任意 ISA 在该钩子内的信号重定向，DADAO 以 fault 在恢复后重新落 PC 解决（故障路径不 advance PC）；② `MinSigStkSz` 已升 2376 而帧常量仍 1200 的前置漂移已以 `static_assert(GuestSigframeSize == MinSigStkSz)` 钉住；③ 信号帧 `ra/rf` 保存/恢复按 QEMU/kernel uapi 镜像（raw 四组），隐藏 `rasBase` 依赖 handler push/pop 平衡（与既有 QEMU 一致）；④ `probe_sig5` 显示 Minor 信号丢失呈确定性 15→14/错计数，最小复现 10×RTMIN+5×RTMIN+1；⑤ `raise-race` Minor 全量耗时约 140 s（m21-gem5-015 单发射宽度已知性能现象，非语义）。
**遗留问题**：无功能遗留；ISS-m21-014 建议按本证据关闭（三例 QEMU/gem5 三 CPU 一致、无 known-diff、注入红/还原绿）；013 时代 atomic/timing 差异已由 `m20-gem5-028` 修复，本件在证据与更新记录记档；预修基线 40 s 截断前 `raise-race` Minor 无输出，180 s 基线日志保留 100 行 `got 1001` 现场；未改 `sdd/`/契约语义，未改共享测试判据；**非阻断 finding 处置（记档，不返工）**：① `sim/gem5/README.md` 旧帧口径（1200 B/`__gregs[129]={pc,rd,rb}`）在本件合入后失效，主会话已立 `m21-gem5-025`（在最新 master，reviewer 看不到系分支基线未同步）承接，实际新帧 2376/2248/2080 供 025 使用；② `--inject` 段不落 `*_EXIT`（判据 4 只覆盖默认/门控段），建议后续补；③ `addRetSkip()` 本件后无调用者、`consumeRetSkip()` 恒 false 孤儿接口，后续清理；④ `rt_sigreturn` 恢复 `ra[0]` 掩 `0x003F_FFFF_FFFF_FFFF`，QEMU/kernel 整字拷贝不掩（仅 handler 改写 ra0 SBZ 位才分叉），记已知差异；⑤ 环境记录仅 `GEM5_MD5`，未记 QEMU/clang oracle md5（靠 `--source-state qemu/musl` content=OK 补），记录口径；`CANCEL_GOT` 无新事实（本件未动 musl，与 019/021 记档一致）。

## 审阅记录

#### 第 1 轮 engineer 自审

自审方式：逐行审查 3 份私有树源码改动/导出补丁与证据脚本；以 QEMU/gem5 三例、信号竞争/帧探针、SE 代表集、FS 275、三段注入红绿与门控现场取证；不混用旧任务上下文。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `redirectTo` 的 `pendingAdvance` 约定需覆盖全部调用点（同线程 execute 后 `advancePC` vs 外部/kill 与 fault 无 advance） | ✅已修/核实 | 默认 true；`queueThreadSignal` 两分支、`memoryFault`/`malignFault` 传 false；`doSigreturn` 保持 true | S1 注入 pthread_cancel Minor 红 rc≠0；还原后三例三 CPU 0；probe_sig5 三 CPU `c0=10 c1=5` |
| F2 `SignalTakenFault` 替换 `initiateAcc` done 分支后，旧的 packet-less skip 标记（`addRetSkip`/`macroAborted`/`setMemAccPredicate(false)`）不能残留 | ✅已修 | 4 处 done 分支统一返回 `SignalTakenFault(target)` 并移除旧 skip 标记；保留 `countInstMirror` | S2 注入禁止 invoke ⇒ probe_sig5 Minor 红；还原重建回绿；libc 代表集含 raise-race/sig* 全绿 |
| F3 信号帧四组保存/恢复与 `GuestSigframeSize == MinSigStkSz` 一致，且 PC 从 `MC_PC=rb[0]` 读写 | ✅已核实 | 2248/2080/2376、rd/rb/ra/rf@0/512/1024/1536、ra0 SBZ 掩码、`static_assert`；QEMU/kernel/musl 对照 | probe_sigframe QEMU 与三 CPU `landed checks=63`；sigreturn/sigaltstack/sigprocmask-internal libc PASS；S3 旧偏移注入红/还原绿 |
| F4 帧几何漂移的根因链需要证据：`MINSIGSTKSZ` 注释 2376 但常量仍 1200 | ✅已修 | 更新帧常量/注释并按 uapi 保存四组；记录于新发现② | QEMU/gem5 探针一致；`check-component-changelog`/门控全绿 |
| F5 证据脚本注入/还原须 cp+md5、独立 phase、无空注入、主树拒绝 | ✅已核实 | `inj/i1..i3` 独立备份；注入后 md5 变 + `git diff` 非空；还原 md5 等 + 私有树 clean；主树 rc=2 | `--inject` 28/28 PASS；默认段主树拒绝 PASS；默认 67/67 PASS |
| F6 失败命令/基线 `raise-race` Minor 40 s 截断与 180 s 现场差异 | ⏸记档 | 保留 180 s 基线现场日志；`--inject` 与 `probe_sig5` 覆盖红绿；任务书遗留披露 | 基线表/日志与 `--inject` 输出 |

**判决**：全部 finding 已修或核实；默认/注入/门控与回归在本人实跑下通过，状态置「待验收」。

#### 第 1 轮 reviewer 验收

自审：逐行审 3 份补丁 diff 与证据脚本 `run.sh`（731 行：逐条断言核可达 FAIL 路径、无恒真/两支同果、注入非空且 `cp`+md5 还原、注入段独立目录、主树执行拒绝 rc=2）；对照 musl `arch/dadao/bits/signal.h`、kernel `uapi/asm/{sigcontext,signal,ucontext}.h`、QEMU `linux-user/dadao/signal.c` 三方帧口径；自跑默认段 / `--gates` / `--inject`；另做一处**独立**注入。

**重跑记录（本人实跑，退出码为真）**
- 默认段（仓库根任务 worktree 执行运行期证据目录内 `run.sh`）⇒ **rc=0，`checks=67 failed_checks=0 elapsed=272s`**（完成区记 274 s）；三例 QEMU 0/0/0 且 atomic/timing/minor 全 0，`flockfile-list` QEMU 135 / 三 CPU 135；`atomic|timing|minor: cases=17 bad=[]`；探针 `rt=35,36 c0=10 c1=5`、`landed checks=63`（QEMU 与三 CPU 各一）；半主机 QEMU rc=122、gem5 minor/timing 字节 `same`；FS `275/275/275`；phase H 门控 16 项全 0；phase I 主树 `refused rc=2`。
- `--gates` ⇒ **rc=0，16/16**；`--inject` ⇒ **rc=0，`checks=28 failed_checks=0 elapsed=692s`**（完成区记 705 s）：S1/S2/S3 各 `injected … red` → `restore md5 equals backup` → `restored … green`；S1/S2 还原 md5 与当前私有树 `78cc6e6087c893987ac9ec451c91b8af` / `d4a8098951a4345ec93ddc3348904a15` 一致。
- **独立注入**（非脚本三段：把 `deliverSignal` 末尾 `redirectTo(tc, action.handler, pendingAdvance)` 改为恒 `true`，保留 `pendingAdvance` 字样以避开 phase B 标记）⇒ 同一 `run.sh` **rc=1，`checks=67 failed_checks=7`**，行为红 3 条：`SE libc representative minor driver rc expected=0 actual=1`、`minor: cases=17 bad=[('functional/pthread_cancel',('fail',135)),('regression/pthread_cond_wait-cancel_ignored',('fail',135))]`（正是 ISS-m21-014 原症状）、一致性 2 条；另 4 条为私有树 dirty 触发的 patch-tree 门控（预期内）。`cp`+md5 还原 ⇒ md5 相等、私有树 0 dirty ⇒ 再跑默认段 **rc=0，67/67，274 s** 回绿。
- 产物绑定：注入前后 `GEM5_MD5` `dea55c340ee90d5f8384dfac58b50e39` → `6fa4f8b102bfb3618a67d76a7e1676e6` → 还原重建 `f722f6ad7a8c5e95accae1b0c6891bff`（三值互异属独立构建非逐字节等价，按「源树 clean + HEAD 同 + 回绿」判等价）；`GEM5_SRC_DIRTY=0`、`GEM5_SRC_HEAD=f24b5f2042e1`。
- 输入绑定/门控：`--source-state gem5: OK HEAD=f24b5f2042e1 count=1 clean=True expected=1 content=OK`、`13 patch set(s), 551 patches OK`、`series` 123 行 0 改；decode / changelog / index-blobs / knowledge-refs / manifests 本人单跑亦 rc=0；`--source-state qemu`、`--source-state musl` 亦 content=OK（oracle 侧绑定）；基线 `signal7` 9/9 独立重算与 `three-case-prefix.tsv` 逐行相同，`got 1001` 现场 `grep -c`=100。

**修复正确性（读码）**：`PCState(target)`=`(target,target+4)`（`UPCState::set` → `npc=val+4`）；`pendingAdvance` 只改 4 个「无后续 advance」调用点（`queueThreadSignal` 两分支、`memoryFault`/`malignFault`），其余默认 `true` 与旧行为逐位相同；`SignalTakenFault` 统一覆盖 4 处 `initiateAcc` done 分支，Minor `executeMemRefInst` 在 `initiateAcc` 后无条件 `thread->pcState(*old_pc)`（execute.cc 460/510 行）确证吞信号，fault 在 PC 恢复后 `invoke` 落 `(target,target+4)`，`tryToBranch` 因 `fault!=NoFault` 不推进且 `UnpredictedBranch` 换流（`allowBranchPredictor=False`）；`DadaoMinorCPU.executeAllowEarlyMemoryIssue=False` ⇒ 无早发二次 `initiateAcc`；atomic/timing `advancePC(fault)` 只 invoke 不推进；store/AMO/ret 在 `initiateElement`/`initiateAtomic` 之前返回 ⇒ 无部分写。帧 2376=128+2248、`uc_mcontext@168`、`mcontext_t=2080`、rd/rb/ra/rf@0/512/1024/1536、`MC_PC=rb[0]` 与 musl/kernel/QEMU 三方一致；旧 `{pc@0,rd@8,rb@520}` 下 musl `rb[0]` 落 `rd[63]` 与根因描述逐字节复算吻合；`static_assert(GuestSigframeSize == MinSigStkSz)` 钉住漂移。

**约束逐条**：5 文件对账一致（补丁 3 + changelog + 任务书）；`sdd/`/`tdd/` 0 改（门控 + `git status` 双确认）；0 commit / 0 staged、`HEAD=BASE=243185ea9e39644cb52c7f56145f686ce098fa62`、未 push；完成区 8 行、自审 15 行、无运行期路径；状态 `待验收`、台账在「进行中」；`check-task-number-refs` PASS；主仓 `git status` 干净。

**Findings（不阻断，交 architect）**
1. `sim/gem5/README.md` 仍写「1200 B `ucontext_t`、`__gregs[129]={pc,rd,rb}`、sigreturn 恢复 PC/rd/rb」，本件合入后即失效；仓内**无** `m21-gem5-025` 任务书与台账行 ⇒「由 025 处理」无据，须立件或改指（改 README 超出本件「只改 patches/series/changelog/任务书」约束，故不返工）。
2. `--inject` 段不落任何 `*_EXIT`（只有构建日志），验收判据 4 的 `*_EXIT` 只覆盖默认/门控段 ⇒ 建议脚本末尾补一个注入段 `*_EXIT`。
3. `addRetSkip()` 本件后无调用者、`consumeRetSkip()` 恒 false ⇒ 孤儿接口，随下件清理。
4. `rt_sigreturn` 恢复 `ra[0]` 时掩 `0x003F_FFFF_FFFF_FFFF`，QEMU/kernel 为整字拷贝不掩 ⇒ 仅 handler 改写 ra0 SBZ 位才分叉，记档。
5. 环境记录只含 `GEM5_MD5`，未记 QEMU/clang oracle 的 md5 ⇒ oracle 绑定靠 `--source-state qemu/musl` content=OK 补（本人已跑）。

**判决：Accepted**（快检查全量重跑 + 长跑证据输入绑定/抽样/独立注入全过）。建议关闭 `ISS-m21-014`：三例 QEMU/gem5 atomic/timing/minor 全 0、无 known-diff，三段注入红/还原绿，独立注入复现原症状（minor 135）；013 时代 atomic/timing 差异归 `m20-gem5-028` 已在 changelog 记档。对 025：`CANCEL_GOT` 无新事实（本件未动 musl，与 `m21-testcases-019/021` 记档一致）；README 旧帧口径有新事实且当前无 025 承接（见 finding 1）。
