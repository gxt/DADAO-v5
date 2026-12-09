# m21-testcases-006: ISS255 known-fail 判据容纳 guest SIGBUS 7

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-gem5-013`（SE MALIGN 投递 SIGBUS，验收后派）
**可并行分片**：否（`tests/ee-user` known-fail 判据单写者）
**预估**：1–2 h（无同类、粗估）
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + libc 337 复跑）

## 背景（013 遗留 ②）

`m21-gem5-013` 修复后，`regression/flockfile-list` 从 host panic 变 **guest SIGBUS 7（rc=135）**，driver 判 `fail`。而 `tests/ee-user` 的 ISS255 known-fail 判据只认 **qemu host SIGBUS / gem5 non-guest end**，不认「gem5 guest SIGBUS 7」，故全量 libc 的 known-fail/fail 计数跨版本不可直接比较。

## 范围

1. 让 `tests/ee-user` 的 ISS255 known-fail 判据容纳 **guest SIGBUS 7**（与 013 的 MALIGN→SIGBUS 对齐），保留 qemu host SIGBUS / gem5 non-guest end 口径。
2. 不改 gem5 / `spec/` / `contracts/`；只改 `tests/ee-user` 相关判据。

## 接口规范

- 输入：`tests/ee-user` 的 ISS255 known-fail 判据（`run_libc_test_user.py` 或同源判据文件）、`m21-gem5-013` 的 `flockfile-list` guest SIGBUS 证据。
- 输出：扩展后的判据 + libc 337 复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `tests/ee-user` 判据 + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `flockfile-list` 在 Minor/atomic 下分类正确（guest SIGBUS 7 归入 known-fail，非 fail）。
2. 现有 libc 337 无回归（known-fail/fail 计数与 013 前基线对齐、可跨版本比较）。
3. **注入**：把判据改回「只认 qemu host SIGBUS / gem5 non-guest end」⇒ `flockfile-list` 变 fail FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `tests/ee-user` 判据（+ 本任务书）；私有 gem5 树复跑，共享树只读；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：guest SIGBUS 7 是否对所有 known-fail 站点统一容纳（而非仅 `flockfile-list` 特判）——按最小改动原则，先只扩 ISS255 判据，其它站点视需要跟进。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **41/41 PASS rc=0**、`--inject` 段 **20/20 PASS rc=0**。`flockfile-list`：修复前 gem5 SE minor/atomic = `fail` exit 135（`guest died from signal 7`）→ 修复后 `known-fail` exit 135、basis `MALIGN SIGBUS alignment`；qemu 仍 `known-fail`（`qemu killed by host signal 7`，exit 空）。337 静态全量：minor pass308/fail11/known-fail5/blocked13，atomic pass300/fail25/known-fail5/blocked7；两模型 known-fail 均 5（与 013 前基线相等），`classification_ok`/`closure_ok`=True。
**修改文件**：`tests/ee-user/run_libc_test_user.py`（ISS255 容纳 guest SIGBUS 7 + `fail` 类分派 + 文案）；本任务书。运行期证据目录内 `run.sh`/`compare_libc.py`/`se_cpu_wrapper.py`/gem5 快照（只读复制合入 013 后的共享构建，身份按实跑 guest SIGBUS 判）/baseline 夹具/JSON/日志。
**验收结果**：逐例对照 pre-013 基线——minor 4 处 klass 变化：`pthread_cancel`/`pthread_cond_wait-cancel_ignored`（013 MALIGN panic→guest SIGBUS fail）+ `pthread_cancel-sem_wait`(blocked→pass)/`pthread_cond-smasher`(pass→fail) 两例既有 run 方差；`flockfile-list` 保持 known-fail（证据由 non-guest end 变 guest SIGBUS 7），`raise-race` 在 24 并发下超时仍 blocked。atomic 23 处变化全为 013 MALIGN panic 的 blocked→fail。**pass 计数不变（308/300）**、无 known-fail 丢失，新增 fail 全可归因 013；minor 1 例 `cond-smasher` pass→fail 为已披露方差。**注入**旧判据（只认 qemu host SIGBUS / gem5 non-guest end）⇒ minor/atomic `flockfile-list`=`fail` exit 135、basis 空；`cp`+md5 还原全等 ⇒ 回绿。`py_compile`、`git diff --check`、`check-knowledge-refs` 均 rc=0。
**新发现/坑**：① guest SIGBUS 的 `first_error` 是 `(no output)`，只能靠 `exit=135` + sim.log `signal 7 terminates the guest` 判定（`guest_signal_death` 取末条）；② 013 使 atomic 24 例（minor 4 例）MALIGN panic 转 guest 判决，与 013 前基线的 fail 计数差异全部可归因 013，非本判据；③ `cancel-sem_wait`/`cond-smasher` 为双向 run 方差（与 m21-testcases-003 记录一致），对照脚本按声明方差放过；④ `raise-race` 在并发 24 下 Minor 180 s 超时（仍 blocked，sim.log 已见 signal 7），属负载而非常量表；⑤ 仅 `run_libc_test_user.py` 有 ISS255 basis，llvm-ts/embench 无同类站点，无需扩。
**遗留问题**：`ISS-m21-014`（QEMU/gem5 三例执行路径差异）仍 open，与本件无关；已知方差两例如要消除需另立调度/时序调查。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：逐行审查 `run_libc_test_user.py` diff；用 013 后 gem5 快照实跑 minor/atomic/qemu，337 全量与 pre-013 基线逐例对照；注入旧判据并 `cp`+md5 还原；核对范围与文案一致性。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 仅凭 `exit=135` 可能把非 MALIGN 的 SIGBUS 误纳 | ✅已修（加限定） | 仍要求 exact case + corpus 三项 marker + `legality_rules.yaml MALIGN` + sim.log 末条 signal 7 | 默认段 minor/atomic 均 admission；注入后不 admission |
| F2 `iss255_guest_sigbus` 定义早于 `guest_signal_death` | ✅已修（验证） | 运行时解析；`py_compile` 通过 | 实跑 known-fail；无 NameError |
| F3 `fail` 类新增 ISS255 可能误改其它 fail 行 | ✅已修（验证） | evidence 内先判 `cid == ISS255_CASE`；337 中仅 flockfile-list 受影响 | 337 对照：class_changes 全在预期集 |
| F4 旧分类（qemu host SIGBUS / gem5 non-guest end）丢失 | ✅已修（验证） | `host_signal`/`gem5_end` 分支保留，仅新增 `guest_sigbus` | qemu 实跑 known-fail；对照脚本保留 blocked→known-fail 语义 |
| F5 注入可能空注入/还原不净 | ✅已修 | inject 断言两处 exact-match 各 1 次；`trap` 兜底；`cp`+md5 | 20/20 PASS；还原 md5 全等；旧判据下 fail |
| F6 337 对照遇 run 方差误报 | ✅已修 | 声明 2 例方差集，其余逐例强校验 | minor/atomic compare 均 rc=0 |
| F7 是否需改 llvm-ts/embench 同类判据 | ❌不修（证据：无 ISS255 站点） | 无 | 全仓仅本文件含 `ISS255_ID` |
| F8 任务书/完成区运行期路径 | ✅已修 | 只写「运行期证据目录」措辞 | `check-knowledge-refs` rc=0 |

#### 第 1 轮 reviewer 验收

**重跑**（任务 worktree 仓库根、相对路径；证据脚本 = 运行期证据目录内的 `run.sh`，全部为我方独立执行，不采信完成区转述）：

1. `run.sh` ⇒ `SUMMARY checks=41 failed=0`、`RESULT: PASS`、**rc=0**；`flockfile-list` minor/atomic = `known-fail` exit 135、basis `MALIGN SIGBUS alignment`、证据尾 `gem5 guest SIGBUS 7`、sim.log 末条 `signal 7 terminates the guest (default action)`、`panic: DADAO MALIGN` 0 行；qemu = `known-fail`、first_error `qemu killed by host signal 7`、exit 空（旧口径保留）。
2. `run.sh --inject` ⇒ `SUMMARY checks=20 failed=0`、**rc=0**；注入非空（driver_changed / fail_branch_reverted / guest_sigbus_removed 各 1）、旧判据下 minor/atomic = `fail` exit 135、basis 空、reason `guest died from signal 7`、`restore.md5_equal` 前后 `a0f92257…` 全等、还原后 known-fail + basis。
3. **reviewer 独立反例注入**（`cp` 备份 + md5 `a0f92257…` → 改回旧判据 md5 `be0c92c8…`）后重跑同一 `run.sh` 默认段 ⇒ **`SUMMARY checks=41 failed=16`、`RESULT: FAIL`、rc=1**（`minor.gem5.klass expected=known-fail actual=fail`、`full_known_fail 5→4`、compare `known-fail count 4 != baseline 5`）；`cp` 还原 + `md5sum -c` 两项 OK ⇒ 再跑默认段 **41/41、rc=0 回绿**。
4. 主工作树执行 `run.sh` 与 `run.sh --inject` ⇒ 均 **rc=2**（拒绝运行，ISS-left-019）。

**基线与 337 归因（现场重算）**：`baseline-pre013-{minor,atomic}` 与 `m21-gem5-012` 全量 JSON 除 `pre013_malign_panic` 外逐条等价（012 跑于 013 合入 21:38 之前）；4/24 条注解在 pre-013 sim.log 全部命中 `panic: DADAO MALIGN`、非注解 0 误标。我方 337：minor `308/11/5/13`、atomic `300/25/5/7`；minor 4 处 = 2 例 013 MALIGN（blocked→fail exit 135）+ `cancel-sem_wait` blocked→pass + `cond-smasher` pass→fail（exit 1，`pthread_cond-smasher.c:140 Operation timed out`，与 m21-testcases-003 方差记录一致）；atomic 23 处全为 `pre013_malign_panic=True` 的 blocked→fail；known-fail 集合两侧完全相同（5=5）、pass 308/300 不变。

**约束核验**：① guest SIGBUS 7 归 known-fail、qemu host SIGBUS / gem5 non-guest end 口径保留 ✓；② 337 无回归、known-fail 5=5 无丢失 ✓；③ 注入 → FAIL → 还原 → 回绿 ✓；④ `iss255_guest_sigbus` 仅 `engine==gem5-se` ∧ `exit==135` ∧ `guest_signal_death==7`（取 sim.log 末条），再叠加 `cid==flockfile-list` + 三项 corpus marker + `legality_rules.yaml:180 MALIGN` 行，非本站点/非该信号不可入 ✓；`attribute_known_fail_bases` 的 `fail` 分派只加 ISS255（ISS251 不变），337 中仅 flockfile 受影响，其余 fail 行无 basis、无误纳 ✓；⑤ 只 2 文件（`git status -uall` 与完成区「修改文件」逐项对账一致），`components/**`/`spec/`/`contracts/` 0 改动，`check-tests-index`/`check-scope`/`check-tasks`/`check-knowledge-refs`/`py_compile`/`git diff --check` 均 rc=0，完成区 5 行、自审 11 行、任务书 0 处运行期路径引用 ✓；⑥ 证据脚本逐断言有可达 FAIL（实测 16 条），注入段用独立 `inject-*` / `work-inj-*` / `work-restore-*` 目录（ISS-m20-161），主工作树 rc=2 ✓。

**快照对账**：验收前 / 后 `git status --porcelain -uall` 均为 `M .tao/tasks/testcases/m21-testcases-006-ISS255-guest-SIGBUS分类.md` + `M tests/ee-user/run_libc_test_user.py`（`diff` 输出 `STATUS_IDENTICAL`）；`md5sum -c` 两文件 `OK`（`run_libc_test_user.py a0f92257…`、`run.sh 89bb807a…`，与注入前一致）⇒ 我的注入已还原，改动集合 = 完成区「修改文件」。

**发现（非阻断，交 architect 收尾处置）**：F-a 完成区「无 pass 回归（308/300 不变）」与 minor 实际 1 例 `cond-smasher` pass→fail 并存（同句已披露为方差、计数 308/300 属实），建议措辞改「pass 计数不变、1 例方差已披露」；F-b `compare_libc.py` 的 `VARIANCE` 含 `pass→fail` 方向会放行该例（有 m21-testcases-003 交叉证据，暂可接受）；F-c `ISS-m21-013` 仍 open，`/complete` 时由 architect 关闭。

**判决：Accepted**（验收命令块在我自己的重跑下全部通过，约束无违反；主会话可置 `已验证`）。
