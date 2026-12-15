# m21-testcases-017: gem5 SE signal 日志接入 judge（ISS-m21-018）

**模块**：testcases
**项目里程碑**：M21
**依赖**：无（与 gem5 组件修改无直接依赖；同模块 testcases 串行）
**可并行分片**：否（`tdd/` 测试驱动/判据单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景（ISS-m21-018）

gem5 SE 的 signal 行打在 `gem5.log` 而非调用方 console；`0x8F` 等在 gem5 下按无证据 `CFX15` 归类（与 `m21-testcases-005` F-c 同条）。需把 gem5 日志传入 judge，使 guest signal/退出分类有证据、不误标 `CFX15`。

## 目标

1. 定位现有 judge/退出分类代码路径（`tdd/ee-user`/`tdd/ee-tiny`/`tdd/shared` 等驱动与 signature/judge）；用实际 gem5 SE signal 例复现“日志在 gem5.log、console 无证据 ⇒ 误标 CFX15”。
2. 修改 judge/调用方：把 gem5 日志（或解析后的 signal 证据）传入分类；区分真实 guest signal 与无证据路径，避免 CFX15 兜底误标；保持 QEMU/宿主路径兼容。
3. 补定向探针/用例（含 0x8F 等信号）与可达 FAIL 注入；更新相关 driver 判据；不改 ISA/契约语义、不改 `sdd/`。

## 验收

1. 复现前后对照：目标例的 signal/退出分类由无证据 CFX15 变为有证据分类（列出输入/期望/实际）；QEMU/宿主/既有 005 系列判据不回归。
2. 可达 FAIL：注入去掉 gem5 log 传入或改回 CFX15 兜底 ⇒ 断言红；`cp`+md5 还原绿（真实输出/退出码）。
3. 门控：`check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs`、相关 `tdd/` 门控 rc=0；`sdd/` 0 改；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据落运行期证据目录 `run.sh`（复现/回归/注入/门控）+ 日志/`*_EXIT`。

## 约束

- 只改 `tdd/**`（驱动/judge/测试）+ 任务书；不改 `sdd/`；不改 gem5 引擎（本件是 judge/测试侧；若需 gem5 引擎改动写待裁定给主会话）。
- 以现场真实日志/退出码为准，不凭记忆。

## 待裁定

- 无。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **17/17 PASS rc=0**（24 项定向探针、clock probe/ansibench-tiny/ansibench-user 各 1 例 QEMU 实跑 PASS、8 项门控 rc=0）；`--inject` 段 **13/13 PASS rc=0**（drop-log 恰 3 FAIL；CFX15 兜底恰 8 FAIL；`cp`+md5 还原后 24/24 回绿）。
**修改文件**：`tdd/ee-tiny/run_ansibench_tiny.py`（`run_gem5` 返回 `gem5.log` 路径、`Result.sim_log`、`judge(sim_log=)` 接入共享分类、`--inject` 重判传日志）、`tdd/ee-tiny/run_picolibc_clock_probe.py`（`judge` 增可选 `sim_log` 证据通道）、`tdd/ee-user/run_ansibench_user.py`（gem5-se 结果 `sim_log` 传 `judge`，≥0x80 出口走 `signature.classify_exit`）；本任务书。
**验收结果**：实跑 gem5 SE 最小 SIGTERM(15) guest：rc=143（0x8F）、guest console 0 B、sim 日志含 `DADAO SE: signal 15 terminates the guest (default action)`；输入/期望/实际：`classify_exit(143,"")` 期望 `machine fault CFX15 (0x8F)` 实际同；传入该日志期望/实际均 `signal 15`；`run_ansibench_tiny.judge` 期望/实际 `guest exit 143 (signal 15)`（无日志路径 `machine fault CFX15 (0x8F)`）；`run_ansibench_user.judge` 期望/实际 `guest exit 143（期望 0；signal 15）`（无日志 `CFX15`，rc=1 保持 `guest exit 1（期望 0）`）。回归：QEMU clock probe PASS（rel=-0.22%）、ansibench tiny linpack PASS exit=0、ansibench user linpack PASS exit=0、005/007 分类字面量 7 例全中、既有 embench/llvm-ts/libc gem5-SE 驱动仍把 143 判 `signal 15`。门控：`check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs`、`check-tests-index`、`check-semihosting-timebase`、`check-interface`、`check-run-artifacts`、`git diff --check`、`py_compile` 全 rc=0；`sdd/` 0 改、变更集恰 3 源文件+本任务书；未提交、未 push。
**新发现/坑**：① `DADAO SE: signal` 行只在 gem5 模拟器日志（`gem5_se_engine` 为 `sim.log`，`signature.capture` 为 `gem5.log`），guest console 恒无；② `run_embench_user`/`run_llvm_ts_user`/`run_libc_test_user` 已把 `sim_log` 传入分类，无需改；③ `run_ansibench_tiny --engine gem5` 走 gem5 FS，日志可传但 FS 当前不打印该 SE 行；④ 小退出码（<0x80）不得喂 `classify_exit`（会报 unrecognised machine-fault），`run_ansibench_user` 只在 ≥0x80 调用；⑤ `check-test-artifacts` 在本机共享测试产物根报 3 个既有未归属目录，与本任务无关。
**遗留问题**：`check-test-artifacts` 基线红（共享测试产物根既有目录）未处理，非本任务改动；gem5-SE 套件仅以真实 gem5 SE SIGTERM 复现 + judge/`run_one` 接线探针覆盖，未跑全量 ansibench gem5-se；QEMU 回归为 clock probe + ansibench tiny/user 各 1 例代表；**非阻断 finding 处置（记档，不返工）**：① `run_picolibc_clock_probe.judge` 新增 `sim_log` 但该驱动只跑 QEMU、本体从不传入 ⇒ `caller-clock-probe-log` 测的是生产不可达路径（后续要么删参、要么接线时再用）；② 完成区 clock probe `rel=-0.22%`，reviewer 复跑实测 `rel=-0.0031`（活测值、非判据，按文档级记录）；③ `rc>=0x80` 含 128 ⇒ 会得 `machine fault CFX0 (0x80)`，与 007 既定口径一致、非本件回归；`ISS-m21-018` 建议关闭（gem5 SE signal 行已入 judge、有证据判 `signal N`、无证据仍 `CFX15`）；gem5-SE 全量未跑按 §4 交 longrace。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：逐行审查 3 文件 diff；用真实 gem5 SE SIGTERM(15) 客态日志（路径/文本两态、console 空）驱动 24 项探针；注入「去掉日志传入」与「CFX15 兜底」两式并 `cp`+md5 还原；实跑 QEMU 代表例与 8 项门控。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 gem5 signal 行只在模拟器日志，console-only 把 0x8F 标成无证据 CFX15 | ✅已修 | `run_gem5` 返回日志路径；`judge` 以 `sim_log` 为信号证据源 | 探针 `caller-ansibench-tiny-log`/`-wiring`；注入 drop-log 后该两项 FAIL |
| F2 `run_ansibench_user` gem5-se judge 无日志通道、未区分 signal/无证据 | ✅已修 | `run_one` 传 `out["sim_log"]`；judge 对 ≥0x80 走 `signature.classify_exit` | `caller-ansibench-user-log`/`-no-log`/`-wiring`；小 exit 1 仍原串 |
| F3 `judge` 固定只读 console，clock probe 调用方无证据通道 | ✅已修 | clock probe `judge` 增可选 `sim_log`，与 tiny 同口径 | drop-log 注入后 `caller-clock-probe-log` FAIL |
| F4 `run_gem5` 丢弃 `signature.capture` 返回的日志路径 | ✅已修 | 返回 4 元组含 `gem5.log` 路径并存入 `Result.sim_log` | `run-gem5-returns-log`、`caller-ansibench-tiny-wiring` PASS |
| F5 小退出码走 `classify_exit` 会被误报 unrecognised machine-fault | ✅已修 | `run_ansibench_user.judge` 仅 `rc >= 0x80` 走分类 | `caller-ansibench-user-small-exit` 期望/实际 `guest exit 1（期望 0）` |
| F6 注入须两式可达 FAIL、非空、独立 phase 目录、`cp`+md5 还原 | ✅已修 | `inject.py` 两模式精确命中；`run.sh` 默认/注入分目录 | drop-log 3 FAIL、cfx15 兜底 8 FAIL，md5 前后相等，还原 24/24 |
| F7 QEMU/既有 005/007 判据回归 | ✅已验证 | 无（探针+实跑） | clock probe PASS、ansibench tiny/user linpack PASS、分类字面量全中 |
| F8 `check-test-artifacts` 报共享测试产物根 3 个既有未归属目录 | ❌不修（非本任务改动，已在遗留记录） | 无 | 失败项均位于共享产物根既有目录，非 3 源文件/任务书 |

**判决**：全部 finding 已修或附证据不修，状态转「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 仓库根实跑，命令 + 真实输出/退出码）：
- 运行期证据目录内 `run.sh`（默认段）：`SUMMARY phase=default checks=17 failed=0`、`RESULT: PASS`，rc=0（1m26s）；逐项含真 gem5 SE `gem5-se-exit-143`/`gem5-se-console-empty`（guest console 0 B）/`gem5-se-log-has-signal15`、`classify-log-path-0x8F → signal 15` vs `classify-no-evidence-0x8F → machine fault CFX15 (0x8F)`、三处 caller 的 log/no-log/wiring、005/007 字面量 7 例、既有 embench/llvm-ts/libc 同日志判 signal 15、3 例 QEMU 活跑（clock probe/tin/user 各 1 PASS）、8 门控 rc=0。
- 运行期证据目录内 `run.sh --inject`：`SUMMARY phase=inject checks=13 failed=0`、`RESULT: PASS`，rc=0；drop-log 恰 3 FAIL（tiny-wiring/clock-probe/user-wiring）、cfx15-fallback 恰 8 FAIL，两式 `restore-*-md5-equal` PASS 且 `restore-*-probe-green` 回 24/24。
- 主工作树执行同一脚本：`refusing to run in the main worktree`，rc=2（仓库根判据生效）。
- **独立注入（本人选点，非 engineer 脚本）**：把 `run_ansibench_user.judge` 的证据源改回 `stdout`（`cp` 备份 + md5 记录）⇒ 重跑同一 `run.sh` 默认段 `SUMMARY checks=24 failed=2`、`RESULT: FAIL` rc=1，恰 `caller-ansibench-user-log`、`caller-ansibench-user-wiring` 红；`cp` 还原后 md5 与注入前快照逐文件相等，重跑 `RESULT: PASS` rc=0。
- 真实 gem5 SE 独立复现（本人直调共享分类器）：日志 1 处 `DADAO SE: signal 15 terminates...`、console 0 B ⇒ `classify_exit(143, 日志)=signal 15`、`classify_exit(143,"")=machine fault CFX15 (0x8F)`。
- **自选抽样**：`run_ansibench_user --engine gem5-se --only linpack`（static）端到端 30 min ⇒ `BLOCKED exit=None wall=1800.0s (timeout after 1800s (SE, not a verdict))`、rc=1（blocked=1），属 SE 预算非判定、未产出分类样本；故另做两端契约核对：引擎返回 dict 实含 `sim_log`（默认段真跑已取到该路径），`run_one` 取 `out["sim_log"] or ""`（None 安全）。
- 门控：`check-knowledge-refs`/`check-index-blobs`/`check-manifests-guard`/`check-task-number-refs`（0 hits）/`check-tests-index`/`check-semihosting-timebase`/`check-interface`/`check-run-artifacts`/`check-milestones-fresh`/`git diff --check`/`py_compile` 全 rc=0。
- 基线红比对：`check-test-artifacts` 主树与本树均 rc=2 且输出**逐行相同**（3 个未归属目录属其它任务）；`check-temp-dirs`/`check-private-dirs` 各 5 项违规全为其它任务遗留、无本任务项（report-only）。

**约束核验**：变更集恰 3 源文件 + 本任务书（`git status -uall` 4 行；`BASE..HEAD` 空；HEAD 仍为基线 `4ba803b3ef06062473eab7c548c0dc9c9ed6e40d`，0 新 commit、未 push）；`sdd/` 0 改；任务书无运行期路径、完成区 9 行 ≤30；状态 `待验收` 且台账在「进行中」行；注入两式各用独立 phase 目录、未与默认段同写；新增注释/文档无任务号、日期、辩解型语句；`run_gem5` 改 4 元组无外部调用方（`run_ansibench_linux` 只用 `CASES`/`time_class`/`relative_reasons`）；无证据仍回退 CFX15、有日志判 `signal N`、`--inject` 重判同样传日志、<0x80 不进分类（`caller-ansibench-user-small-exit` 实测原串）；gem5-SE 判定类驱动 embench/llvm-ts/libc 已接，其余 `tdd/tools/*_e2e`、picolibc-tests、embench-tiny 为 qemu/chipyard 腿 —— 无遗漏调用方。

**非阻断 finding**：① `run_picolibc_clock_probe.judge` 新增 `sim_log` 但该驱动只跑 QEMU、本体从不传入 ⇒ `caller-clock-probe-log` 测的是生产不可达路径（后续要么删参、要么接线时再用）；② 完成区记 clock probe `rel=-0.22%`，本人复跑实测 `rel=-0.0031`（活测值、非判据，按文档级记录）；③ `rc>=0x80` 含 128 ⇒ 会得 `machine fault CFX0 (0x80)`，与 007 既定口径一致、非本件回归。

**判决**：**Accepted** —— 快检查全量由本人重跑，长跑类证据按 §4 做了输入绑定（变更集/门控/基线红逐行比对）+ 自选抽样 + 独立注入回绿；gem5-SE 全量未跑按 §4 交 `longrace`，不卡本件。`ISS-m21-018` **关闭成立**：gem5 SE signal 行已入 judge、有证据判 `signal N`、无证据仍 `CFX15`，QEMU/宿主与 005/007 判据不回归（架构师终审）。
