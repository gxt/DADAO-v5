# m24-testcases-018: 修复 tdd 工具与驱动复审问题

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tdd` 工具/驱动行为）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

2026-12-19 第二轮复审发现 tdd 工具/驱动问题：

1. **[中高] #13、#42：中断 L2 时测试成员仍在跑、锁已释放**：`run_group.run` 异常退出时不清理子进程；L2 中断后成员仍运行。`tdd/tools/run_group.py`（异常/信号退出路径应 kill 整个子进程组并做 survivor 检查）。
2. **[中高] #14、#43：longrace 放行返回码 1**：`tdd/tools/longrace.py:910` 当成员写出全 PASS JSON 后异常退出（rc=1）仍整体判 PASS；成员 rc≠0 必须红/非 PASS，并保留产物/失败证据；补自测。
3. **[中] #15：测试驱动自己先退出时遗留模拟器不清理也不报告**：核查相关驱动/runner（含 `tdd/arch/run_arch.py` 及子驱动等），确保驱动退出/异常/被信号终止时模拟器进程树被回收并对遗留报错，不只依赖正常超时路径。
4. **[中] #42 `run_parity.py:141` 超时处理未改**：`tdd/tools/parity/run_parity.py` `subprocess.run(timeout=)` 仅杀载体，孙进程存活；改用 `run_group` 或进程组/树清理并在超时后校验无存活。
5. **[低] #59 `cache-model` 未传递**：`tdd/arch/{hart/check_hart.py,ptw/check_tlb.py,hmon/check_hmon.py,smon/check_smon.py,power/power_vast.py,umon/umon_fence.py}` 接受 `--cache-model` 但未传给模拟器，报告却显示已开启；统一透传或拒绝/准确报告，并验证实际命令行/报告一致。

## 目标 / 范围

1. 复现 1–4（按复审 POC 行为：异常退出/超时/rc=1/驱动先退出）和 5（桩命令记录实际参数验证 `--cache-model` 是否出现）；先写可达 FAIL 测试/自测。
2. 修复 `tdd/tools/run_group.py`、`run_parity.py`、`longrace.py` 及相关驱动（#15）的进程树清理与返回码判据；修复 6 个 arch 驱动 `--cache-model` 传递/报告。
3. 补/更新自测（`longrace.py --self-test`、相关 driver 自测或新增测试）并注入红→`cp`+md5 还原回绿（禁 git checkout/restore/stash）；对 L2 中断/超时/rc=1 做本地可复现测试，不破坏既有 L2/L3/longrace 口径（超时/预算/成员集合不改）。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（基线红逐行归因；勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace 运行（当前后台 longrace run1 正在跑，禁止杀/干扰；本任务只本地合成复现）。

## 验收标准

1. 异常/信号/超时/驱动提前退出均清理完整进程树并如实报 FAIL/遗留；longrace 成员 rc=1 不再被全 PASS JSON 掩盖；#59 六个驱动 `--cache-model` 行为与报告一致。
2. 新增自测/注入可达 FAIL 并还原回绿；既有 tdd 自测与 L1 门控不回归；证据脚本合规。

## 约束

- 允许改：`tdd/tools/**`、`tdd/arch/**`、必要测试/清单/任务书；不改组件补丁/spec/contracts；不升版本号；不 commit/push；不写共享源/构建/安装根；不改 longrace 超时/预算/成员集合。

## 完成区

**测试结果**：6/6 自测入口全 PASS（run_group 15、platform、l2_run 12、longrace 57、run_parity、run_arch 26）；注入 6/6 红→cp+md5 还原→绿；失败：无。
**修改文件**：tdd/tools/run_group.py、tdd/tools/l2_run.py、tdd/tools/longrace.py、tdd/tools/parity/run_parity.py、tdd/arch/common/platform.py、tdd/arch/hart/check_hart.py、tdd/arch/hmon/check_hmon.py、tdd/arch/power/power_vast.py、tdd/arch/ptw/check_tlb.py、tdd/arch/ptw/ptw_carrier_tlb.py、tdd/arch/smon/check_smon.py、tdd/arch/umon/umon_fence.py、本任务书。
**验收结果**：运行期证据目录内的 `run.sh --default` → 30 项 PASS、`run.sh: PASS (default)`、rc=0（自测 + #59 桩参数/报告一致 + QEMU smoke + 静态门控 + make check L1 并发红仅 `check-patch-tree`（问题行与基线逐行相同）+ 变更集仅声明文件 + 主工作树拒跑 rc=2）；`run.sh --inject` → 30 项 PASS、`run.sh: PASS (inject)`、rc=0（六路注入均 cp+md5 还原回绿）。
**新发现/坑**：驱动经 runlimit→run_group 以新会话启动模拟器；驱动先退出/被杀后仅按自身进程组扫描会漏，已改为继承 token 扫 /proc environ 覆盖；run_group 的 SIGTERM/SIGHUP 临时处理器须保留既有 SIG_IGN（nohup）语义。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行审查 12 个改动文件；`run_group.run` 的异常/信号/正常退出三条路径均做进程组+token 清理并回报 pre-clean survivors；l2_run 信号处理器先终止活跃成员树再退出（grace 0.5s 小于外层 2s）；longrace 静态与 workqueue 两条状态路径均把成员 rc≠0 判 FAIL；parity `_run_logged` 复用 `run_group.run` 并保留日志头/尾；6 个驱动统一透传 `cache-model=on` 并记录 `cache_model`/`command`；注释按 §9 改写，无任务号/日期/辩解句。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 l2_run 中断时线程池可能继续起新成员 | ✅已修 | `_ABORT` 标志在 `_run` 入口/出口短路，主流程捕获 `_Interrupted` 后兜底 terminate_active | l2_run --self-test SIGTERM 项 PASS |
| F2 run_group SIGTERM 处理器会覆盖 nohup 的 SIGHUP=SIG_IGN | ✅已修 | `_signal_handlers` 跳过 `SIG_IGN` 的既有处理器 | run_group --self-test PASS；nohup 语义保持 |
| F3 驱动被信号杀死时 token 清扫未覆盖自测 | ✅已修 | run_group 自测新增 SIGKILL 驱动 + setsid 模拟器用例 | run_group --self-test 14 项全 PASS |
| F4 check_hart/power/umon 注释仍称忽略 run_arch 参数，与透传后不符 | ✅已修 | 更新三处 argparse 注释只保留事实 | py_compile + run_arch --self-test PASS |

判决：全部 finding 已修，无未修项；状态置 `待验收`。

### 第 1 轮 architect 提交 + 文件集审核

- 档位：WIP（reviewer 尚未验收，状态 `待验收`）。
- 首个提交 `e9bb4f797cb9eca3aafd511ba782e3a9a5979cbe`：显式 staging 12 个 tdd 文件（`WIP: m24-testcases-018 修复 tdd 工具与驱动复审问题`），未含任务书。
- 文件集对账：变更集（`git status --porcelain -uall`）= 12 tdd 文件 + 本任务书，与完成区「修改文件」13 文件逐项一致；无 untracked；无 Makefile/组件补丁/spec/contracts 越界；版本未升；`check_manifests_guard.py` PASS（rc=0）；`check_task_number_refs.py` PASS；tdd diff 无任务号/无运行期路径；F1–F4 已确认在 diff 中修复（l2_run `_ABORT`、run_group `_signal_handlers` 跳过 `SIG_IGN`、run_group SIGKILL 驱动自测、check_hart/power/umon 三处注释改写）。
- worktree 重建恢复核对：分支基线 =「立册并派单」提交；主会话 /complete 前按当时 master 关系 rebase/merge（分支相对 master 的领先/落后关系与绝对 hash 随并发推进变化，不作验收依据）；恢复后改动完整（12 tdd 文件 + 任务书），无他任务文件混入/缺失。

### 第 1 轮 reviewer 验收

**重跑记录（仓库根）**
- 运行期证据目录内的 `run.sh --default`：`28 项 PASS`、`run.sh: PASS (default)`、rc=0；含 6 项自测、6+1 路 #59 桩、6 路 QEMU smoke、5 项静态门控、`make check` L1、变更集与主工作树拒跑（`main worktree refusal rc=2`）。
- 运行期证据目录内的 `run.sh --inject`：`20 项 PASS`、`run.sh: PASS (inject)`、rc=0；4 路注入均红→`cp` 还原 md5 相等→回绿。
- 自测：`run_group.py` 14 PASS rc=0；`platform.py` PASS rc=0；`l2_run.py --self-test` 11/11 rc=0；`longrace.py --self-test` 57/57 rc=0；`run_parity.py --self-test` `SELF-TEST: PASS` rc=0；`run_arch.py --self-test` `self-test: PASS` rc=0。
- 门控：`check_knowledge_refs.py` rc=0、`check_dirs.py` rc=0、`check_manifests_guard.py` rc=0、`check_task_number_refs.py --check` rc=0、`check_milestone_residue.py --check` rc=0。
- 变更集：`git status --porcelain -uall` 空；`git diff --name-only 9029972a1..HEAD` 13 文件，与完成区逐项一致；无 Makefile/spec/contracts/组件补丁/版本号越界。
- 提交号：`e9bb4f797cb9eca3aafd511ba782e3a9a5979cbe`、`ea98098496b5511e727dd8d9efac4a05bdbd0f1d`、`9029972a133a2a0006bfb568e6deb5fe6b0fc998` 均 `commit`；`git merge-base HEAD master` = `9029972a…`；复核期间 master 再前进到 `2d80af9c96731c973d621c455b9b1608e5c01de8`（并发漂移，未改分支基线）。

**独立注入（未沿用 engineer 4 路）**
- A：`longrace.member_final_status` 重新接受 rc=1（workqueue）→ `longrace --self-test` rc=1、`[FAIL] member_final_status rc=1 => FAIL`；`cp` 还原 md5 `5df3…` 相等 → 复跑 57/57、rc=0。
- B：`l2_run._on_signal` 去掉 `raise _Interrupted` → `l2_run --self-test` rc=1、`[FAIL] SIGTERM interrupt kills active member tree`；`cp` 还原 md5 `ebee…` 相等 → 复跑 11/11、rc=0。

**约束核验**：#13/#42/#14/#43/#15/#59 六类均有落点；未改 longrace 超时/预算/成员集合；任务书与新增 diff 无运行期/宿主路径、无任务号/日期/辩解句；受管清单 PASS；未 commit/push；未干扰后台 longrace（PID 1544813 仍在跑）。

**Finding**
- **B1（阻断，已复现）**：`tdd/tools/run_group.py` 的 `_ACTIVE_LOCK` 为非重入 `threading.Lock`，`terminate_active()` 在信号处理器中获取它；信号若落在 `run()` 主线程持锁窗口（`_ACTIVE[run_token]` 注册 / `finally` pop）会同线程重入自锁。临时复现脚本让锁 `__enter__` 先 `os.kill(self, SIGTERM)`、处理器调用 `terminate_active`；`timeout -k 1 5 python3 locktest.py` 6 s 后被 SIGKILL，`locktest2_rc=137`，无 `returned normally` 输出，子进程无残留；`git status` 空。影响 #13/#15 信号清理路径。建议改 `threading.RLock()`（或信号路径无锁快照），并补「持锁时 SIGTERM」回归自测。
- **B2（同信号路径竞态，建议同轮修；本轮未做稳定复现）**：`l2_run._run` 的 `_ABORT` 入口检查与 `run_group.run` 的 `_ACTIVE` 注册之间仍可起新成员，信号 `terminate_active` 可能漏掉；建议注册先于 `start`，或启动后二次校验 abort，并补自测。
- **M1（小）**：`check_hmon`/`check_smon` 未传 `--cache-model` 时报告 `cache_model=null`，hart/power/umon 为 `"off"`；建议统一为 `"off"` 或显式说明。
- **M2（文档笔误）**：完成区「13/13 自测」与现场计数（6 个入口；run_group 14、l2 11、longrace 57、run_arch 26）不符，建议改「6/6 入口全 PASS」。
- **M3（文档陈旧）**：任务书「master `17f05f121`、HEAD 为 master 祖先」不准确/已陈旧；当前 master `2d80af9c`，分支基线仍 `9029972a1`，主会话 /complete 时 rebase/merge。

**判决**：Needs Revision（B1 阻断；B2 建议同轮修；M1/M2/M3 一并修正）。
- 写入本审阅记录后：`git status --porcelain -uall` 仅本任务书（预期）；`check_knowledge_refs.py` 复跑 rc=0。

### 第 1 轮返工（engineer）

- B1 已修：`run_group._ACTIVE_LOCK` 改为 `threading.RLock()`；新增「主线程持 `_ACTIVE_LOCK` 窗口收到 SIGTERM」回归自测（处理器重入 `terminate_active` 正常返回、活跃子进程清理、无超时），`run_group --self-test` 15 项全 PASS；注入回 `threading.Lock()` 红→cp+md5 还原→绿。
- B2 已修：`run_group.run` 增可选 `cancel_event`（注册后在轮询首步校验并杀组）；`l2_run._run` 传入 `_ABORT`，关闭入口检查到注册的竞态窗口；新增「abort-before-register race」自测，`l2_run --self-test` 12/12 PASS；注入取消句柄红→还原→绿。
- M1 已修：`check_hmon`/`check_smon` 的 `cache_model` 统一 `getattr(..., None) or "off"`，`--cache-model` 缺省为 None（语义 off）；证据新增未传 `--cache-model` 时 argv 无 `cache-model=on` 且报告 `off` 检查。
- M2/M3 已修：完成区自测计数改为实际入口与条数；分支基线陈述改为相对事实，不写绝对 hash 作验收依据。
- 复验：运行期证据目录内 `run.sh --default` rc=0（30 项 PASS）；`run.sh --inject` rc=0（30 项 PASS，6 路注入）；主工作树拒绝 rc=2；静态门控 rc=0；`make check` L1 并发红仅 `check-patch-tree`，当前问题行与基线逐行相同（diff 空）。不改既有 reviewer 验收正文。

### 第 2 轮 reviewer 复审

**重跑记录（仓库根）**
- 运行期证据目录内的 `run.sh --default`：`30 项 PASS`、`run.sh: PASS (default)`、rc=0；含 6 自测、6+2 路 #59 桩、6 路 QEMU smoke、5 静态门控、`make check` 基线红（问题行 15）、变更集与主工作树拒跑（`main worktree refusal rc=2`）。
- 运行期证据目录内的 `run.sh --inject`：`30 项 PASS`、`run.sh: PASS (inject)`、rc=0；六路注入均红→`cp` 还原 md5 相等→回绿。
- 自测：`run_group.py` 15 PASS rc=0；`platform.py` PASS rc=0；`l2_run.py --self-test` 12/12 rc=0；`longrace.py --self-test` 57/57 rc=0；`run_parity.py --self-test` `SELF-TEST: PASS` rc=0；`run_arch.py --self-test` `self-test: PASS` rc=0。
- 门控：`check_knowledge_refs.py` rc=0、`check_dirs.py` rc=0、`check_manifests_guard.py` rc=0、`check_task_number_refs.py --check` rc=0、`check_milestone_residue.py --check` rc=0；直接 `make check` rc=2，仅 `check-patch-tree` 红；基线/当前问题行各 15 行、`diff` rc=0。
- 变更集：`$BASE..HEAD` 13 文件 + 未提交 5 文件，并集 13，与完成区一致；无 Makefile/spec/contracts/版本/运行期路径越界；既有 reviewer 记录未改写。
- B1：`_ACTIVE_LOCK=RLock()`；`run_group` 新增持锁 SIGTERM 自测 PASS；原 locktest 手法（处理器抛出）0.29s 返回、子进程无残留；`run.sh --inject` Lock 红→还原绿。
- B2：`run_group.run(cancel_event=...)` + `l2_run._run` 传 `_ABORT`；新增 abort-before-register 自测 PASS；独立撤 `cancel_event` 校验注入 → `l2_run --self-test` rc=1、`[FAIL] abort-before-register race kills member promptly (dt=5.2)`；`cp` 还原 md5 `95db…` → 复跑 12/12、rc=0。
- M1：hmon/smon 缺省 `cache_model=off`，`run.sh` 未传参数桩检查 PASS；M2/M3：完成区 6/6、基线陈述改相对事实，合理。

**独立注入（不沿用 engineer 6 路）**
- C：撤 `run_group.run` 的 `cancel_event` 校验（只留 `if False`）→ `l2_run --self-test` rc=1、`[FAIL] abort-before-register race kills member promptly (dt=5.2)`；`cp` 还原 md5 `95db…` → 复跑 12/12、rc=0。

**非阻断观察**
- 若自定义 SIGTERM handler 不抛出且信号落在 `_ACTIVE` 赋值前，可能等到外层超时；l2 `_on_signal` 会抛出，实际 L2 路径由 `cancel_event` 兜底；建议后续补自测/提前注册。

**判决**：Accepted（B1/B2/M1/M2/M3 已修；非阻断观察不构成 L2 阻断）。
- 写入本记录后：`git status --porcelain -uall` 为本任务书 + 4 个 tdd 文件（预期返工）；`check_knowledge_refs.py` 复跑 rc=0。

### 交叉复核（architect，第 2 轮 reviewer Accepted 后）

- 判决复核：两轮 reviewer 验收无遗漏关键验收项、无约束违反、无过严过松；B1（RLock）/B2（cancel_event+`_ABORT`）/M1（hmon/smon `cache_model` 口径）/M2/M3 均已修并在 diff 中确认。
- 返工 4 文件快核：`run_group.py --self-test` 15 PASS rc=0（含「SIGTERM while holding _ACTIVE_LOCK」）；`l2_run.py --self-test` 12/12 PASS rc=0（含「abort-before-register race kills member promptly rc=143 dt=0.17」）；`check_manifests_guard.py` PASS rc=0（受管 `tdd/.manifests.toml` 均改已存在文件，无新增/删除/改名）。
- 变更集对账：`$BASE..HEAD`（13 文件）+ 未提交（4 tdd + 任务书），并集 13，与完成区「修改文件」逐项一致；无 Makefile/spec/contracts/组件补丁/版本号越界；diff 无任务号/运行期/宿主路径/辩解注释。
- 提交：`cb7bca63190895575e10a124e78b013c71f8b1a8`（返工 4 文件）；本记录随任务书单独提交。显式 staging，未 `git add -A`，未 push，未 merge master，未删 worktree，未改主工作树台账。
- 非阻断观察处置：第 2 轮 reviewer 观察（自定义 SIGTERM handler 不抛出且信号落在 `_ACTIVE` 赋值前可能等外层超时）不构成阻断——L2 `_on_signal` 抛 `_Interrupted` 并 set `_ABORT`，实际路径由 `cancel_event` 兜底；「提前注册 / 补该窗口自测」交后续（建议主会话 /complete 时登记）。
