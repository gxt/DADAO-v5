# m21-testcases-003: libc driver `FAULT_NAMES` 与 `rc>128` 死分支

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-gem5-008`（Minor SE 完整度，验收后派）
**可并行分片**：否（`tests/ee-user/run_libc_test_user.py` 单写者）
**预估**：1–2 h（无同类、粗估）
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + libc 337 复跑）

## 背景（008 证据）

`tests/ee-user/run_libc_test_user.py` 的 `FAULT_NAMES` 覆盖 128–255 全域，`elif rc > 128` 为**死分支**，所有 guest signal 死亡被标 `CFX<..>`（`m21-gem5-008` reviewer 发现）。

## 范围

1. 修 `FAULT_NAMES` 与 `rc > 128` 分支（让 guest signal 死亡正确分类，而非笼统 `CFX<..>`）。
2. 先验是否影响 known-fail/分类口径；修后复跑 libc 337 分类。
3. 只改 `tests/ee-user/run_libc_test_user.py`。

## 接口规范

- 输入：`tests/ee-user/run_libc_test_user.py`、`m21-gem5-008` 的分类证据。
- 输出：修正后的 driver + libc 337 分类复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `tests/ee-user/run_libc_test_user.py` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `FAULT_NAMES` 修正后 guest signal 死亡不再笼统标 `CFX<..>`；`rc > 128` 分支可达（不再是死分支）。
2. libc 337 分类复跑：known-fail/分类口径不变或按新口径正确记录（不静默豁免）。
3. **注入**：把 `FAULT_NAMES`/`rc>128` 分支改回（恢复死分支）⇒ 分类 FAIL（或死分支告警）；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `tests/ee-user/run_libc_test_user.py`（+ 本任务书）；私有 gem5 树复跑，共享树只读；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若修正分类会改变 existing known-fail 集合（原 `CFX<..>` 归类项），需用户确认新口径；本件先验并登记，不改判据语义。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **5/5 PASS rc=0**（driver 编译、分类探针 24/24、337 回放 17/17、Minor/atomic 活跑对照 22/22）；`--inject` 段 **13/13 PASS rc=0**（注入旧全域 `FAULT_NAMES`+旧分支顺序 ⇒ FIXED 分类 24 项中 17 FAIL、DEAD 4/4、337 回放 1 FAIL；`cp`+md5 还原后全部回绿）。活跑 libc 337（static）Minor pass307/fail10/known-fail5/blocked15，atomic pass300/fail2/known-fail5/blocked30；两模型 popen 均 exit=141 → `guest died from signal 13`，无 `CFX13`、无 `machine fault` 行，128–255 仅 popen；known-fail 均带 basis。与 008 的差异：api/main/sem_open/flockfile-list/sem_close-unmap blocked→known-fail（master 新增 basis）、pthread_cancel-sem_wait blocked→pass、pthread_cond-smasher pass→fail（m21-gem5-011/时序方差，exit=1 非 128–255）；结论不变：非本改动（仅 rc 141 的 popen 受影响）。
**修改文件**：`tests/ee-user/run_libc_test_user.py`（`_OTHER_CFX_HA` 收缩 + `guest_signal_death` 日志判据 + `rc>128` 分支精确化）；本任务书。
**验收结果**：`FAULT_NAMES` 的 other-cfx 只命名 DADAO-12 §1 实有 cfxHA（0-5、15、32、33、61-63），reserved 6-14/16-31/34-60 不再生成 CFX 名。真实 CFX 仍保留：0x81→CFX1、0xC1→CFXMEM、0xC8→ILLI；0x8F 带 signal15 日志→signal 15，无日志→CFX15。`rc>128` 可达：0x86（有无日志）→signal 6，0xC4→`unrecognised machine-fault code`。popen 141 在 Minor/atomic 活跑与 337 回放中均判 guest signal 13。
**新发现/坑**：① `case.sim_log` 在 gem5 路径存的是**文件路径**而非文本，初版直接 regex 会假绿（popen 仅靠收缩也能变 signal，掩盖 0x8F 类冲突），已修为按路径读文件；探针已分别覆盖 text/path。② QEMU 对 guest 信号死亡自杀（Python rc<0 → blocked），gem5 SE 返回 128+N，二者路径不同。③ `run_embench_user.py`/`run_llvm_ts_user.py`/`run_embench_tiny.py` 有同样的全域 `FAULT_NAMES` 模式，未在本任务范围。④ 008 的 atomic-diff `rc=134` 是 `timeout` 包装的 host SIGABRT（非 guest 状态），不能当 guest CFX 证据。⑤ 128+signo 与 0x80-0xBF 编码天然重叠；同名信号与实有 cfxHA（1-5/15/32/33/61-63）理论碰撞时日志优先判 signal，reserved cfxHA（如 13）无此歧义。
**遗留问题**：无（T1 不触发：本改动不触碰 known-fail basis 分派；活跑新增的 known-fail 均有 master 既有 basis 归因，非静默豁免）。其它 driver 的同模式缺陷建议另立任务。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：逐行审查 driver diff；用真实 008 popen sim.log/exit、注入旧代码、337 回放与 Minor/atomic 活跑交叉验证；核对 `sim_log` 字段实际含义。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `case.sim_log` 是路径，直接 regex 文本会漏判 → 0x8F 等冲突仍误标 CFX | ✅已修 | `guest_signal_death` 先判 `os.path.isfile` 再读文件，text/path 两态兼容 | 分类探针 path 版 popen 141→signal 13、0x8F→signal 15；21/21 PASS |
| F2 全域 `FAULT_NAMES` 给 reserved cfxHA 造名（CFX6、CFX13 等） | ✅已修 | other-cfx 只枚举 `_OTHER_CFX_HA`（DADAO-12 §1） | 表断言 128..191 恰为实有 cfxHA；reserved 名单为空 |
| F3 `rc>128` 对 >64 的非信号码仍标 signal | ✅已修 | `sig <= 64` 才称 signal，否则 `unrecognised machine-fault code` | 0xC4→unrecognised；0x86→signal 6 |
| F4 信号 15/1/32/33/61-63 与实有 cfxHA 冲突 | ✅已修 | 模拟器日志证据优先于 `FAULT_NAMES` | 0x8F+signal15 log→signal 15；无 log→CFX15 |
| F5 注入还原不得用 git | ✅已修 | `inject.py` 用 `cp` 备份 + md5 对账，run.sh trap 兜底覆盖 | 注入前后 md5 相等；默认/注入段均 PASS |
| F6 其它 driver 同缺陷 | ⏸延后（范围外） | 无 | 任务书仅授权本 driver；已登记遗留 |

#### 第 1 轮 reviewer 验收

**方式**：独立重跑（不采信完成区转述）+ 独立注入反例 + 337 JSON/日志复算 + spec 对照 + 门控/范围核对；还原只用 `cp`+md5，未改任何交付文件。

**重跑记录（均在任务 worktree 仓库根，证据取自运行期证据目录内的 `run.sh`）**

1. `run.sh`（默认段）⇒ `SUMMARY phase=default checks=5 failed=0`、`RESULT: PASS`、退出码 `0`；子计数 `classify-fixed 21/21`、`replay-337 17/17`、`live-compare 22/22`、`dead-branch-control checks=4 failed=4 (rc=1)`。
2. 同一 `run.sh` 在主工作树执行 ⇒ `run.sh: refusing to run in the main worktree`、退出码 `2`（仓库根判据有效）。
3. `run.sh --inject` ⇒ `SUMMARY phase=inject checks=13 failed=0`、`RESULT: PASS`、退出码 `0`；`inject-set-dead` md5 `3ac8001f…`、`injected-code-fails-fixed-classification checks=21 failed=16 (rc=1)`、`injected-code-reproduces-CFX13-death checks=4 failed=0`、`injected-code-fails-337-replay checks=13 failed=1 (rc=1)`、`restore-md5-equal ff920f9d…`、还原后 `21/21`、`17/17` 回绿。
4. **reviewer 独立注入**（绕开 `inject.py`：把 `guest_signal_death` 的 `return sig` 改成 `return None`，md5 `ff920f9d… → dfc326cd…`）⇒ 重跑 `run.sh` 得 `checks=5 failed=1`、`RESULT: FAIL`、退出码 `1`，失败项恰为 `collision-0x8F-signal15 / -not-CFX15 / -path-signal15`；`cp` 还原后 md5 回 `ff920f9d…`，重跑 `5/5 PASS` 退出码 `0`。
5. 验前/验后 `git status -uall` 均只 2 行；驱动 md5 前后同为 `ff920f9d…`。

**约束核验**

1. 只改 `tests/ee-user/run_libc_test_user.py` + 本任务书；`components/**`、`spec/`、`contracts/`、`.tao/contracts/` 0 改动；无版本号升级；`git diff --check` 退出码 `0`。
2. 还原全程 `cp`/`shutil.copy2` + md5，未用 `git checkout/restore/stash`；证据目录无 `.bak` 残留。
3. 完成区 5 行（≤30）、自审 14 行（≤40）；任务书正文无宿主绝对路径与运行期目录引用（grep 核，无命中）。
4. `python3 tools/infra/check_knowledge_refs.py` ⇒ `PASS`、退出码 `0`（本记录写入后已重跑，无悬空引用）。

**语义核验**

1. `_OTHER_CFX_HA={0,1,2,3,4,5,15,32,33,61,62,63}` 与 `spec/DADAO-12 §1` cfxha 表逐项相同；reserved 6–14/16–31/34–60 与 `spec/Kaiwu §7.1`（`bit5:0=cfxHA`）、`§1.2`（reserved→ILLI）一致；`_MONITOR_FAULT_NAMES` 11 项与 Kaiwu §7.1 位索引表相同（本件未改）。
2. `0x81→CFX1`、`0xC1→CFXMEM`、`0xC8→ILLI`、`0x8F` 有日志→`signal 15`/ 无日志→`CFX15`、`141→signal 13`、`0x86→signal 6`、`0xC4→unrecognised`：探针逐条实跑通过，非写死结论。
3. `case.sim_log` 确为路径（`tools/testcases/lib/gem5_se_engine.py`：`sim_log = os.path.join(outdir, "sim.log")`），正则与 gem5 源 `warn("DADAO SE: signal %d terminates the guest (default action)", sig)`（`components/gem5/patches/…/se_workload.cc.patch`）逐字一致；text/path 两态探针均覆盖，非假绿。
4. 337 计数独立复算：Minor `307/10/5/15`、atomic `300/2/5/30`，与活跑日志汇总行一致；`classification_ok/closure_ok=True`、known-fail 全带 basis、`128..255` 仅 `('functional/popen',141)`、两份活跑日志 `machine fault` 命中 0。
5. 计数差异归因成立：`attribute_guest_exit` 在分支前无条件 `klass="fail"`，pass/blocked/known-fail 均在其前 return，known-fail 证据函数只读 `first_error` ⇒ 本改动不可能改任何 klass；差异实为 `m20-testcases-072`（17:32 合入，晚于 008 的 15:22–16:18 活跑）新增 blocked basis 并让 `ISS255` 覆盖 `non-guest simulation end`，另 1 例超时→pass、1 例 pass→fail（run 方差）；`pass` 仍 307。

**判决：Accepted**

**非阻断 finding（不改判，建议后续处理）**

1. `classify_probe.py` 两条表断言的 expected 由被测 `_OTHER_CFX_HA` 自导（同源自比）：`_OTHER_CFX_HA` 若漏掉 62 之类仍会绿。建议探针按 spec 写死字面量集合再比一次。
2. `guest_signal_death` 取日志中**首个**同号 signal 行；若日志含更早的同号 signal 而本例实为同号 CFX 状态（如 `0x81`）会误判。建议取**最后**一条匹配。当前语料 `128..255` 只有 popen，未触发。
3. 证据日志未用 `<TASK-ID>-<purpose>.log` 命名（落在任务证据目录内）；与约束字面不符，文档级，记档即可。
4. 完成区把 008→本次差异全归为「新增 basis / 超时」，漏了 `regression/pthread_cond-smasher` pass→fail（`m21-gem5-011` 合入或时序方差）；结论「非本改动」已由代码路径证明，仅归因不全。

**follow-up（非本件缺陷）**：`tests/ee-tiny/run_embench_tiny.py`、`tests/ee-user/run_embench_user.py`、`tests/ee-user/run_llvm_ts_user.py` 仍是全域 `range(0x80, 0xC0)` 同模式（已实证），建议另立 issue/任务，本件按范围不修；活跑 work 目录已清理，`sim.log` 不可回放复验（JSON reason 与活跑日志逐行互证）。

#### 收尾处置（reviewer F1–F4，非阻断）

| finding | 处置 | 证据 |
|---|---|---|
| F1 表断言 expected 同源自比 | ✅已修 | `classify_probe.py` 改用 `SPEC_CFX_HA`/`SPEC_RESERVED_HA` 字面量（DADAO-12 §1）；临时从 `_OTHER_CFX_HA` 删 62 ⇒ `other-cfx-table-names-only-real-cfxha` FAIL（expected 含 0xBE、actual 缺），`cp`+md5 还原后 24/24 回绿 |
| F2 取首个同号 signal 行 | ✅已修 | `guest_signal_death` 改取日志最后一条 signal 行；新增 `signal1→signal2` 夹具，`0x81` 不再被更早的 signal 1 抢占（判 `CFX1`），`0x82` 仍判 signal 2；把实现临时改回 first-match ⇒ 该探针 FAIL，还原后回绿；活跑 337 唯一 128–255 例 popen 的日志末条为 signal 13，结果不受影响（337 回放 17/17 仍绿） |
| F3 日志命名 | ✅已修 | `run.sh` 全部输出改为 `m21-testcases-003-<purpose>.log`；活跑日志 `m21-testcases-003-libc-{atomic,minor}.log`、`m21-testcases-003-popen-*.log`；证据目录内 `.log` 已无未加前缀者 |
| F4 完成区归因不全 | ✅已修 | 完成区补 `pthread_cond-smasher` pass→fail（exit=1，非 128–255）及 blocked→known-fail/pass 明细；结论「非本改动」不变 |

#### 第 2 轮 reviewer 验收

**方式**：只读复验 F1–F4；两次**独立注入**（不经 `inject.py`）+ `cp`/md5 还原；证据取自运行期证据目录内的 `run.sh`。

1. **重跑**：`run.sh` ⇒ `checks=5 failed=0`、`RESULT: PASS`、退出码 `0`；子计数 `classify-fixed 24/24`、`replay-337 17/17`、`live-compare 22/22`、`dead-control checks=4 failed=4 (rc=1)`。`run.sh --inject` ⇒ `checks=13 failed=0`、退出码 `0`；`injected-code-fails-fixed-classification checks=24 failed=17 (rc=1)`、`reproduces-CFX13 4/4`、`injected-code-fails-337-replay failed=1 (rc=1)`、`restore-md5-equal 383acfd7…`、还原后 `24/24`、`17/17` 回绿。
2. **F1 独立注入**：从 `_OTHER_CFX_HA` 删掉 `62`（md5 `383acfd7… → 9034f63a…`）⇒ 重跑 `run.sh` 得 `checks=5 failed=1`、退出码 `1`，失败项恰 `other-cfx-table-names-only-real-cfxha`（expected 含 `190`、actual 缺 `190`）；expected 侧已是 `SPEC_CFX_HA`/`SPEC_RESERVED_HA` 字面量、不再引用被测 `_OTHER_CFX_HA`；`cp` 还原后 md5 回 `383acfd7…`、`5/5 PASS` 退出码 `0`。
3. **F2 独立注入**：把 `guest_signal_death` 改回 first-match（md5 `383acfd7… → 193285b5…`）⇒ `checks=5 failed=1`、退出码 `1`，失败项恰 `earlier-signal1-0x81-CFX1`、`earlier-signal1-0x81-not-signal1`（actual `guest died from signal 1`）；还原后回绿。夹具末条为 `signal 2`，实跑 `0x81→machine fault CFX1`、`0x82→signal 2`；popen 两夹具末条均为 `signal 13`，回放 `17/17` 不变。
4. **F3**：证据目录 32 个 `.log` 全部 `m21-testcases-003-*` 前缀（`find` 过滤 `! -name 'm21-testcases-003-*'` 结果为空）；worktree 内（排除任务软链）无其它 `.log`；共享日志目录无本任务条目；无 `.bak` 残留。
5. **F4**：完成区已补 `pthread_cond-smasher` pass→fail（exit=1，非 128–255）与 blocked→known-fail/pass 明细；结论「非本改动」与第 1 轮的代码路径论证一致。
6. **约束**：`git status -uall` 仍只 2 文件；`git diff --name-only c940362cf -- components spec contracts .tao/contracts` 为空；`git diff --check` 退出码 `0`；完成区 5 行（≤30）、自审 14 行（≤40）；任务书无宿主绝对路径与运行期目录引用；`check_knowledge_refs.py` ⇒ `PASS`、退出码 `0`（本记录写入后已重跑）。
7. **计数复算**：Minor `307/10/5/15`、atomic `300/2/5/30`、两者合计均 337，`classification_ok/closure_ok=True`；第 1 轮结论与其 finding 1–4 本轮全部闭环。

**判决：Accepted（维持）**

**follow-up（不变，非本件缺陷）**：`tests/ee-tiny/run_embench_tiny.py`、`tests/ee-user/run_embench_user.py`、`tests/ee-user/run_llvm_ts_user.py` 仍为全域 `range(0x80, 0xC0)` 同模式，建议另立 issue/任务，本件按范围不修。
