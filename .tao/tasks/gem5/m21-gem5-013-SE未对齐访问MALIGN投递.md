# m21-gem5-013: SE 未对齐访问 MALIGN 投递（`faults.hh:81` 改投递 guest MALIGN）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-008`（Minor SE 完整度，验收后派）
**可并行分片**：否（`faults.hh`/异常路径单写者）
**预估**：4–6 h（无同类、粗估）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树）

## 背景（008 证据）

`m21-gem5-008` 发现 gem5-SE 未对齐 guest 访问在 `faults.hh:81` **panic host abort**，不投递 guest MALIGN；4 例复现（`pthread_cancel`/`flockfile-list`/`pthread_cond_wait-cancel_ignored`/`raise-race`），**atomic 同样 panic**（非 Minor 专属，是 SE 通用缺陷）。

## 范围

1. `faults.hh:81` 改为**投递 guest MALIGN**（`MalignInstruction`）而非 host panic abort。
2. 覆盖上述 4 例 + atomic/timing 回归。
3. 只改 `components/gem5/patches/**`。

## 接口规范

- 输入：`src/arch/dadao/faults.hh`、`inst.cc`（MALIGN 投影）、`m21-gem5-008` 的 4 例证据。
- 输出：SE 未对齐访问投递 guest MALIGN + 4 例回归证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `components/gem5/patches/**` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 4 例（`pthread_cancel`/`flockfile-list`/`pthread_cond_wait-cancel_ignored`/`raise-race`）不再 host panic，投递 guest MALIGN（行为与 QEMU/RTL 一致）。
2. 不回归 atomic/timing（合法对齐访问不受影响；原本 panic 的 4 例按 guest MALIGN 语义收口）。
3. **注入**：把 `faults.hh` 改回 panic ⇒ 4 例 host abort FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：未对齐访问的 guest MALIGN 是否需区分「取指未对齐（IALIGN）」vs「数据未对齐（MALIGN）」——按 `spec/SimRISC` 口径，先查原文再定；本件只修数据侧（`faults.hh:81`）。

## 完成区

**测试结果**：4 例在 minor/atomic/timing 均不再 host panic（无 `panic: DADAO MALIGN`，rc≠134/-6）：`pthread_cancel`/`flockfile-list`/`pthread_cond_wait-cancel_ignored` exit=135（guest SIGBUS 默认动作，`GEM5_EXIT_CAUSE=exiting with last active thread context`）；`raise-race` minor exit=1（guest 输出 99 个子进程 `status:7`=WTERMSIG SIGBUS、1 个既有无关 SIGSEGV），atomic/timing 主线程 exit=135。合法对齐回归：`functional/argv`（三 CPU）与 `regression/statvfs`（minor/atomic）全 PASS。
**修改文件**：`components/gem5/patches/src/arch/dadao/{faults.hh,process.hh,se_workload.cc}.patch`；本任务书。运行期证据目录：`run.sh`/`se_cpu_wrapper.py`/`REPORT.md`/`results-*.json`/`qemu.tsv`。
**验收结果**：T1 已查原文——取指未对齐是 IALIGN（`SimRISC-00` line 182），数据是 MALIGN（`SimRISC-01 §1`、`legality_rules.yaml excp_malign`）；本件只改数据侧。证据脚本默认段 **105/105 PASS** rc=0；`--inject` **30/30 PASS** rc=0（faults.hh 改回 panic⇒4 例 rc=134+panic、无 guest exit；`cp`+md5 还原后回 135/1）。`make check-patch-tree DADAO_SOURCE_ROOT=<私有树>` rc=0（12 patch set(s)、498 patches OK）；私有树 base `c8222cc` + 单提交 `7516640`、工作树干净，`make_patch` 二次导出 0 written。二进制身份按 commit+补丁集+冒烟判（gem5 内嵌构建时间戳，独立重建 md5 不同）。**KNOWN-RED**：`make check` 当前 rc=2——`check-patch-tree` 6 problem 是本件 3 补丁未回灌共享树（合入后消失）；`check-milestones-fresh` 的 A1/R1 是任务树旧台账快照，主台账已把 013 放「进行中」。
**新发现/坑**：① 内核映射为 MALIGN→SIGBUS/BUS_ADRALN、si_addr=有效地址（`arch/dadao/kernel/traps.c`）；SE 照此投递；② `kill(SIGBUS)`（faultAddr=0）保持 pid/uid 形式，仅故障 SIGBUS 写 si_addr；③ QEMU 下 3/4 例 PASS、仅 `flockfile-list` host SIGBUS 135：gem5 走到的未对齐访问 QEMU 未走到，是否 gem5 执行路径差异另立调查；④ `raise-race` exit 随 CPU 模型不同（minor 1 / atomic·timing 135），按 guest 判决范围断言；⑤ driver 在所选例真失败/阻塞时 rc=1（非 setup 错误），证据按 `{0,1}` 接受。
**遗留问题**：① QEMU 与 gem5 在这 3 例（pthread_cancel/cancel_ignored/raise-race）的执行路径差异（是否另有机会恢复 PASS）未查，建议另立 issue；② `regression/flockfile-list` 修复后 driver 变成 `fail`（guest SIGBUS 7 rc=135），而 `tests/ee-user` 的 ISS255 known-fail 判据只认 qemu host SIGBUS / gem5 non-guest end，需 tests 侧扩展判据（本件禁改 tests/**），否则全量 libc 的 known-fail/fail 计数跨版本不可直接比较；③ IALIGN（取指）不在本件范围；④ `raise-race` 的 1 个 SIGSEGV 子进程为既有非 MALIGN 路径。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查方式**：逐行审查 3 个补丁改动 + 证据脚本；默认段/`--inject` 全跑；注入 exact-match + 直接 rc + md5 还原对账；对 4 例按 minor/atomic/timing 三模型重跑并读 `sim.log`/guest 输出。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `faults.hh` 新增 `process.hh` include 可能成环/增大编译面 | ✅已修（验证） | 仅 `inst.cc` 直接包含 faults.hh，无环；全量构建 0 error/0 warning | `build-gem5: PASS`、`check-patch-tree` rc=0 |
| F2 `kill(SIGBUS)` 会误写 si_addr=0（破坏 pid/uid 形式） | ✅已修 | deliverSignal 仅对 `SIGBUS && faultAddr!=0` 写 si_addr | 代码审阅；MALIGN 地址不可能为 0 |
| F3 SE 分支 `width` 变未使用字段 | ✅已修 | 标记 `[[maybe_unused]]` 并注明信号只带地址 | 构建无 warning |
| F4 证据脚本曾把 driver rc=0 当唯一通过值（所选例失败时 driver 返回 1） | ✅已修 | 新增 `ck_in`，driver rc 接受 `{0,1}`、setup 2/75 仍 FAIL | 默认段 105/105、`--inject` 30/30 |
| F5 `raise-race` exit 随 CPU 模型变化被写死为 1 | ✅已修 | 断言 guest 判决集合 `{1,135}` + `exit!=134` + 现场 `signal 7`/guest exit cause | 三模型重跑全 PASS；guest 输出 `status:7`×99 |
| F6 对齐回归存在 `grep -c` 两侧同值的恒真断言 | ✅已修 | `check_aligned` 传入期望例数（minor/atomic 2、timing 1），另一侧现场统计 | 105/105 PASS |
| F7 注入是否空注入/还原是否真回到修复版 | ✅已修（验证） | 注入 exact-match 1 次替换；直接跑 4 例 rc=134；`cp`+md5 全等；重建后回 135/1 | `inject.*.direct_rc=134`、`restore.md5_all_equal=1`、`restore.*` 全 PASS |


#### 第 1 轮 reviewer 验收

**方式**：只读独立复核，判决全部出自本人终端；证据脚本在仓库根执行「运行期证据目录内的 `run.sh`」。审前/审后各记 `git status -uall` + 4 文件 md5 快照，逐行/逐值对账。

**重跑（本人执行，真实 rc）**
- `run.sh`（主工作树执行）→ **rc=2**，`refusing to run in the main worktree`（ISS-left-019 合规）。
- 任务树 `run.sh` → `SUMMARY checks=105 failed=0` / `RESULT: PASS`，**rc=0**（76 s）：4 例 × minor/atomic/timing 全 `klass=fail`、`exit=135/135/135` 与 `1/135/135`，逐例 `no_host_panic=0`、`guest_exit=1`、`sigbus_delivered≥1`（raise-race minor 99）；`argv` 三 CPU + `statvfs` 两 CPU 全 `pass/exit=0`；`qemu.tsv` = 135/0/0/0。
- 任务树 `run.sh --inject` → `SUMMARY checks=30 failed=0` / `RESULT: PASS`，**rc=0**（4 m44 s）：`panic_restored=1`、`rebuild_rc=0`、4 例 `host_abort=1` + `no_guest_exit_cause=0` + `direct_rc=134`、`restore.md5_all_equal=1`、还原后回 135/135/135/1 且 `no_panic=0`。
- **reviewer 独立反例注入**（改被测 `faults.hh` SE 分支 → `panic`，`cp` 备份 + md5）：重建 rc=0 后重跑**同一** `run.sh` → `SUMMARY checks=105 failed=61` / `RESULT: FAIL`，**rc=1**（`preflight.source_has_delivery=0`、4 例 `klass=blocked|known-fail`、`exit=None`、`guest_exit=0`、`no_host_panic=1`）；`cp` 还原 md5 `262e7c5a…` 全等 → 重建 rc=0 → 重跑 `105/105 PASS` **rc=0**。
- 快照对账：审前/审后 `git status -uall` 逐行相同（仅任务书 + 3 补丁）；4 文件 md5 审前=审后；私有源树 3 文件 md5 审前=审后、`git status` 0 项、HEAD `7516640`。全程 `cp`+md5，未用 `checkout/restore/stash`。

**门控（本人执行）**：`check-patch-tree DADAO_SOURCE_ROOT=<私有源根>` **rc=0**（`12 patch set(s), 498 patches OK`）；`check-index-blobs` rc=0（368 new-file OK）；`check-knowledge-refs` rc=0；`check-gem5-decode` rc=0（263/263+391/391+30/30+2/2）；`check_b1..b7.py` rc=0（38/8/42/63/29/30/53，failures 0）；`check-component-changelog` rc=0（44 项）；`check-tasks`/`check-dirs`/`check-scope` rc=0。`make check` **rc=2**，仅两处：① `check-patch-tree`（默认共享源根）`6 problem(s)` = 3×⑥+3×⑨ —— 已核共享树 3 文件 md5 与**基线**补丁集逐字节相等，红只因本件 3 补丁未回灌共享树，属 Process-01「任务不写共享树、⑥⑨ 结论不变」的预期态，合入后消失；② `check-milestones-fresh` rc=2 `2 项`（见 findings 1）。其余 **66 项 L1 门控 rc=0**。

**语义核验**：① IALIGN/MALIGN 分界属实——`SimRISC-00` L182「取指 IP[1:0]≠00 触发 IALIGN」、`SimRISC-01` §1/§4 与 `legality_rules.yaml excp_malign` 为数据侧 MALIGN，本件只改数据侧；② 内核映射属实——`traps.c` `DADAO_CAUSE_MALIGN → SIGBUS/BUS_ADRALN, addr=info`（IALIGN 另列 `addr=ip`），SE `malignFault` 同号同码、`si_addr`=有效地址，`BUS_ADRALN=1`（uapi）；③ `SIG_DFL` → `terminateWithSignal` 终止 guest（rc=135=128+7，sim.log `signal 7 terminates the guest`），`SIG_IGN` → 返回 false 后 fail-closed，不静默重试；④ 只影响 SE——FS 分支 `isFsMachine` 未动、`MalignInstruction` 仅由 b1/b6 未对齐路径构造、`SigBus` 仅新 `malignFault` 使用（`kill(SIGBUS)` 走默认 `faultAddr=0` 仍写 pid/uid），`argv`/`statvfs` 三/两 CPU PASS 佐证合法路径未回归。

**约束核验**：变更集 = 任务书 + 3 补丁，与完成区「修改文件」逐项一致；`spec/`、`contracts/`、`.tao/contracts/` diff 为空；完成区 5 行 ≤30、自审 16 行 ≤40；任务书全文无运行期目录/家目录/宿主绝对路径；任务树 `.work`、`.dadao` 均为软链；未提交 git。证据脚本逐条有可达 FAIL（已由独立注入实证），各 phase 落独立结果文件与独立时间戳 run 目录（ISS-m20-161 合规），计数现场派生、无恒真/两支同果。

**判决：Accepted**

**findings（不改本件，须主会话 / architect 收尾处置）**
1. 台账 `m21-gem5-013` 行仍留在「待开始」，而任务书 `待验收` 且 worktree 已建 → `check-milestones-fresh` A1/R1 红；台账不在本任务书可改范围（只改 patches + 任务书），须按「派单即移入进行中并填派单时间」在收尾提交里改。
2. 完成区未披露 `make check` rc=2（共享源根 6 problem），建议补一句 KNOWN-RED + 原由（m21-gem5-012 有先例）。
3. 遗留 ① QEMU/gem5 三例执行路径差异、② `tests/ee-user` ISS255 known-fail 判据需容纳 guest SIGBUS 7（否则 known-fail/fail 计数跨版本不可比）、③ IALIGN——均未落 `discussing.md`/issues，`/complete` 前须立 issue/任务；`ISS-m21-004` 合入时关闭并重跑 issues 计数。
