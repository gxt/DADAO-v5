# m24-infra-019: 修复测试运行器旧结果与孤儿及汇总假绿

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（多文件共用 `longrace.py`/`l3_run.py` 等运行器，整体单任务）
**预估**：4–6 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #14、#15、#42、#43、#44（均局部复现，高/中）：测试流程多处会把失败显示为通过或遗留孤儿进程：

1. **#14 高：驱动崩溃时读到上一轮 JSON**。位置 `tdd/tools/longrace.py:252,863-884`、`tdd/tools/longrace_sched.py:1234-1244`。运行前未清理旧结果 JSON，驱动崩溃/超时后解析到上一轮残留 JSON，可能假绿。修复：运行前清理旧结果（或写新结果前删除），并校验运行标识/新鲜度（如 run_id/mtime/schema），旧文件不得参与判分。
2. **#15 高：外层超时杀不到 QEMU，残留孤儿且报告为空**。位置 `tdd/arch/common/platform.py:550`、`tdd/tools/run_group.py:193-238`。修复：按会话/进程组清理，内层超时严格短于外层，确保外层超时也能终止整个模拟器进程树并输出非空失败报告，不留下孤儿。
3. **#42 中：L2/L3/夜间批超时同样残留孤儿**。位置 `tdd/tools/l2_run.py:75-91`、`tdd/tools/l3_run.py:1068-1083`、`tdd/tools/longrace.py:127-140`。与 #15 同一方案：按自己的进程组/会话清理超时子进程树，回报泄露/失败，不按通用名杀进程。
4. **#43 中：汇总忽略非零退出码、泄漏和缺失分片**。位置 `tdd/tools/l3_run.py:1508-1563`、`tdd/ee-system/merge_llvm_ts_shards.py:30-99`。修复：缺分片、非零退出码、进程泄漏、重复/缺失 case 一律判失败；合并脚本不静默产出“成功”汇总。
5. **#44 中：跨平台比对可能读旧 JSON**。位置 `tdd/tools/parity/run_parity.py:328-379,442-457`。修复：运行前清理旧结果/校验运行新鲜度，旧 JSON 不得被当本轮结果。

## 目标 / 范围

1. 逐项修复上述五处，保持现有 CLI/报告格式兼容；所有超时/失败路径都返回非零/FAIL 并保留现场日志，不掩盖根因。
2. 扩展各脚本已有 `--self-test`（`run_group.py`/`l3_run.py`/`longrace.py`/`run_parity.py` 等已有自测则增量补充；无自测的可加隔离测试入口），为每个缺陷写可达失败回归：
   - #14/#44：预置旧结果 JSON 后再运行一个会崩溃/失败/超时的 stub，不得判 PASS；
   - #15/#42：启动会派生孙进程的 stub 模拟模拟器，外层超时后断言无孤儿（按进程组核验）且报告非空/失败；
   - #43：构造缺分片、非零 rc、leaks 记录输入，汇总必须失败；
   测试用隔离临时目录/自建进程组，不改共享产物，不杀通用名进程。
3. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原；禁 `git checkout/restore/stash`）：对五类修复各至少 1 路（共 ≥5 路）撤掉修复/注入旧 JSON/泄漏/缺分片，对应测试必须红；还原后回绿并做 md5 对账。
4. 不干扰当前在跑的共享 longrace/测试产物：只跑自测/隔离 fixture；若需要运行现有门控，使用独立的临时根，不写共享 `.dadao/tests/longrace` 等共享结果；不重启/不杀他人进程。
5. 门控：`python3 -m py_compile`（改动脚本）、各相关 `--self-test`/`check-runner-reap`/`check_l3_report`/`check_longrace_report`/`check_test_reports` 等可执行门控 rc=0；`check-knowledge-refs`/`check-dirs`/`check_manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）。

## 验收标准

1. 五类缺陷均有“修复前复现红 → 修复后绿”的测试证据：旧 JSON 不再改判 PASS；超时后无孤儿且报告非空失败；L2/L3/longrace 超时清树；汇总对缺分片/非零 rc/泄漏判失败；parity 不读旧 JSON。
2. 既有行为/报告格式与正常路径不回归；自测与相关门控 rc=0；无共享运行产物/他人进程被干扰。
3. 至少 5 路注入红→还原→回绿证据完整，md5 对账一致。
4. 门控 rc=0（同上）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅含声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 允许改：`tdd/tools/longrace.py`、`tdd/tools/longrace_sched.py`、`tdd/tools/l2_run.py`、`tdd/tools/l3_run.py`、`tdd/tools/parity/run_parity.py`、`tdd/arch/common/platform.py`、`tdd/tools/run_group.py`、`tdd/ee-system/merge_llvm_ts_shards.py` 及必要测试/任务书；不改 spec/contracts/组件补丁；不 commit/push；临时目录按 `AGENTS.md` §8。
- 清理只限自己的 PID/进程组；禁 `pkill -f` 通用名；不改既有测试判据口径来绕过失败。

## 完成区

**测试结果**：通过—`run_group --self-test` 11/11、`platform --self-test` PASS、`l2_run --self-test` 10/10、`l3_run --self-test` 52/52、`longrace --self-test` 51/51、`longrace_sched --self-test` 152/152、`run_parity --self-test` PASS、`merge_llvm_ts_shards --self-test` 9/9；证据脚本默认+注入 PASS=33 FAIL=0（6 路注入红→还原→回绿，md5 对账一致；主工作树拒绝 rc=2）。
**修改文件**：`tdd/tools/run_group.py`、`tdd/arch/common/platform.py`、`tdd/tools/l2_run.py`、`tdd/tools/l3_run.py`、`tdd/tools/longrace.py`、`tdd/tools/longrace_sched.py`、`tdd/tools/parity/run_parity.py`、`tdd/ee-system/merge_llvm_ts_shards.py`、本任务书。
**验收结果**：五类修复均落地——运行前删旧 JSON+mtime 新鲜度（longrace/longrace_sched/l3 worker/parity 四类载入点）；run_group 按会话树 SIGTERM→SIGKILL 并回扫，平台内层超时严格短于外层且失败日志非空；l2/l3/longrace 超时清树并回报；l3 聚合与 shard 合并对缺分片/非零 rc/泄漏/重复缺失 case 判红。门控：`py_compile`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check-task-number-refs --check`、`check-milestone-residue --check`、`check_runner_reap --mode helper`、`check_l3_report/check_longrace_report/check_test_reports --self-test` rc=0。`make check` rc=2 为既有基线红：`check-patch-tree` chipyard 断言⑥/⑨ 20 项（共享源树漂移，与改动文件无关）；另 `check-run-artifacts` 1 处他任务非法日志名、`check-temp-dirs`/`check-private-dirs` 他任务陈旧目录。
**新发现/坑**：1) 仅删旧 JSON 不足以防假绿，需同时校验 mtime 新鲜度（预置文件被崩溃 stub 复用）；2) 仅 `killpg(driver)` 杀不到 driver 以 `setsid` 启动的模拟器，必须先按 `/proc` 快照 ppid/会话树再杀；3) 平台外层超时需把内层模拟器定时器压到严格更短，否则外层先到、驱动来不及回报；4) 聚合器 `setdefault` 会吞掉重复 case，须显式判重。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：上述 8 个改动源码文件 + 任务书；重点核对逻辑边界、进程安全、注释合规与防造假。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `run_group` 仅按 pgid 杀会漏 setsid 孙进程，且回扫只看 pgid | ✅已修 | 新增 `/proc` 树/会话快照与 `kill_tree`，`kill_group` 委托之；survivors 合并超时击杀与正常退出残留；失败/超时补写非空日志 | `run_group --self-test` 11/11；注入 pgid-only 后 `platform --self-test` FAIL、还原后 PASS |
| F2 `platform` 外层超时与内层 driver 超时相等，外层先杀导致无报告/孤儿 | ✅已修 | `_inner_timeout` 压短内层（env/`--timeout`），失败时保证 `run.log` 非空；新增隔离自测 | `platform --self-test` PASS；注入 15 红→还原绿 |
| F3 l3/longrace/longrace_sched/parity 运行前未清旧结果、不验新鲜度 | ✅已修 | 运行前 unlink 目标 JSON；解析入口加 `not_before` mtime 校验；parity 四入口 `_prepare_json/_fresh_json` | 各 `--self-test` 新增陈旧 JSON 回归全 PASS；14/44 注入红→还原绿 |
| F4 l2/l3/longrace 超时仅杀承载进程，孤儿+空日志 | ✅已修 | l2 `_run` 走 `run_group`；longrace `run_cmd` 用 `kill_tree` 并记 leaks/FAIL；l3 `_kill_group` 树杀并报 survivors | 三处新增 setsid 孙进程回归 PASS；42 注入红→还原绿 |
| F5 聚合忽略非零 rc/泄漏/缺分片/重复 case；合并脚本静默产出 | ✅已修 | l3 `aggregate` 校验 job 覆盖、rc、leaks、重复/缺失 case 并置行红；merge 校验分片完整/索引/case 重复/rc/leaks/rows 计数，失败不写汇总 | l3 自测 52/52、merge 自测 9/9；43a/43b 注入红→还原绿 |
| F6 注释/路径/任务号合规 | ✅已修 | 新注释只留契约/不变量/踩坑事实，无任务号/运行期路径；完成区与自审无具体运行期路径 | `check-knowledge-refs`、`check-task-number-refs --check` rc=0 |

判决：全部 finding 已修，自测与证据脚本回绿，转「待验收」。

### 第 1 轮 architect 提交与文件集审核

档位：WIP（reviewer 未验收）。
H1：`cb1deca827682b5b272d592eb9210aed1e922500`。

文件集对账：`git status --short -uall` 与 `git diff --stat fefafdf8c` 共 9 文件 = 8 工具脚本（`tdd/tools/run_group.py`、`tdd/arch/common/platform.py`、`tdd/tools/l2_run.py`、`tdd/tools/l3_run.py`、`tdd/tools/longrace.py`、`tdd/tools/longrace_sched.py`、`tdd/tools/parity/run_parity.py`、`tdd/ee-system/merge_llvm_ts_shards.py`）+ 本任务书；与完成区「修改文件」及范围逐项一致，无漏提/多提/越界。改动均为对既有文件的修改，无增删改名，`tdd/.manifests.toml` 仅登记 `ee-tiny` 子树与 reference 组件，受改目录非受管清单范围。

抽核/门控 rc：`py_compile`（8 脚本）rc=0；`run_group.py --self-test` PASS、`merge_llvm_ts_shards.py --self-test` 9/9 rc=0；`check-knowledge-refs` rc=0；`check-manifests-guard` rc=0。自测均用隔离临时目录/自建进程组，未写共享 longrace/测试产物、未干扰他人进程。

### 第 1 轮 reviewer 验收

**重跑记录**（全部在任务 worktree 内执行，命令均用相对路径）：

- `python3 -m py_compile` 8 脚本（longrace/longrace_sched/l2_run/l3_run/run_parity/platform/run_group/merge_llvm_ts_shards）：全部 rc=0。
- `python3 tdd/tools/run_group.py`：PASS（11/11），rc=0。
- `python3 tdd/arch/common/platform.py`：PASS，rc=0。
- `python3 tdd/tools/l2_run.py --self-test`：PASS（10/10），rc=0。
- `python3 tdd/tools/l3_run.py --self-test --tmp-root <隔离目录>`：PASS（52/52），rc=0。
- `python3 tdd/tools/longrace.py --self-test --tmp-root <隔离目录>`：PASS（51/51），rc=0。
- `python3 tdd/tools/longrace_sched.py --self-test --tmp-root <隔离目录>`：PASS（152/152），rc=0。
- `python3 tdd/tools/parity/run_parity.py --self-test`：PASS，rc=0。
- `python3 tdd/ee-system/merge_llvm_ts_shards.py --self-test`：PASS（9/9），rc=0。
- `python3 tdd/tools/check_l3_report.py --self-test --tmp-root <隔离目录>`：PASS（16/16），rc=0。
- `python3 tdd/tools/check_longrace_report.py --self-test --tmp-root <隔离目录>`：PASS（16/16），rc=0。
- `DADAO_TMP=<隔离目录> python3 tdd/tools/check_test_reports.py --self-test`：PASS，rc=0。
- `python3 tdd/tools/check_runner_reap.py --mode helper`：failures=0，rc=0。
- `make check-knowledge-refs`：PASS（0 具体 `.work/**` 引用、0 悬空小节级互指），rc=0。
- `python3 sdd/flow/check_task_number_refs.py --root . --check`：PASS（0 hits），rc=0。
- `make check-dirs`：PASS，rc=0。
- `make check-manifests-guard`：PASS（10 清单/82 文件/36 sha256），rc=0。
- `python3 sdd/flow/check_milestone_residue.py --check`：PASS（0 hits），rc=0。
- 运行期证据目录内 `run.sh`（默认+注入）：PASS=33 FAIL=0，rc=0；6 路注入（14/15/42/43a/43b/44）均红→还原→回绿，md5 对账一致；主工作树拒绝 rc=2；变更集 9 文件。
- reviewer 独立注入 3 路（cp+md5 还原，禁 git checkout/restore/stash）：
  - 注入 1（longrace.py 恢复旧 JSON 读取）：`longrace --self-test` FAIL（50/51，"stale JSON after crashing driver => FAIL" 变 PASS），rc=1；还原后 md5=fd5359cc20d1551145270f14cdb81939 一致，回绿 PASS（51/51）。
  - 注入 2（run_group.py 恢复 pgid-only kill）：`platform --self-test` FAIL（"setsid grandchild survived"），rc=1；还原后 md5=fd583f2046bdb112aad3a47e5a9f3c3a 一致，回绿 PASS。
  - 注入 3（merge_llvm_ts_shards.py 禁用缺 case 检查）：`merge --self-test` FAIL（8/9，"missing case inside shard" 变 rc=0），rc=1；还原后 md5=7b62f97dff57b033ef4e20b46f7544cd 一致，回绿 PASS（9/9）。
- 快照对账：验收前后 `git status --porcelain -uall` 均为空；`git rev-parse HEAD` 均为 9c0415e3b7c9b2c3ccdc26d76e40d3342c58d495；8 脚本 md5 与注入前一致。
- 孤儿进程检查：`ps` 无 sleep 300/spawn_driver/fake_driver/kill-driver 残留；共享 `.dadao/tests/longrace/` 目录 mtime 仍为 12-06/12-07，未被自测写入。

**约束核验**：

- 文件集仅 9 文件（8 脚本 + 任务书），`git diff --name-only fefafdf8c..HEAD` 与 `git status --porcelain -uall` 并集 = 9，无越界/漏提。✅
- 五类修复均落地：旧 JSON 清理+mtime 新鲜度（longrace/longrace_sched/l3/parity 四入口）；外层/内层超时与树杀（run_group kill_tree、platform _inner_timeout、l2/l3/longrace 超时清树）；汇总缺分片/非零 rc/leaks/重复缺失判失败（l3 aggregate、merge _merge）；parity 旧 JSON 防护。✅
- 既有 CLI/报告格式/正常路径未破坏：各 `--self-test` 全 PASS，check_l3_report/check_longrace_report/check_test_reports 全 PASS。✅
- 注释无任务号/日期/辩解句/运行期路径：`check_task_number_refs --check` 0 hits；diff 中无 `mNN-<module>-NNN`、无辩解型注释、无 `.work/**`/`/tmp/**` 路径。✅
- 未干扰共享 longrace/共享产物：自测均用隔离临时目录/自建进程组，共享目录 mtime 未变，无孤儿进程。✅
- 证据脚本断言可达 FAIL/无恒真/注入独立 phase/变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件：6 路注入均红→绿，phase 目录独立（phase14/15/42/43a/43b/44），变更集 9 文件。✅
- 主工作树执行 `run.sh` 拒绝 rc=2。✅

**findings**（非阻断，文档级/健壮性）：

- F1（健壮性）：证据脚本 `check_injected_changed` 在补丁未应用时静默跳过该路注入（不记 FAIL），理论上可少记 1 路；本次 6 路均实际应用（PASS=33），不影响结论。建议后续在补丁未应用时记 FAIL。
- F2（文档级）：证据脚本 `expect_injection_red`/`patch_py` 为死代码（定义未调用），建议清理。
- F3（边界）：`platform._inner_timeout` 在 outer=1.0 时返回 1.0（非严格短于外层），实际场景 outer≥1.2 不受影响。

**判决：Accepted**。五类修复均有效，自测/门控/证据脚本全绿，独立注入 3 路红→还原→回绿，md5 对账一致，无越界/漏提，无共享产物污染。

### 第 1 轮 architect 交叉复核

复核范围：reviewer 判决 Accepted 后独立交叉复核，核对是否遗漏验收项/约束违反，抽查 9 文件变更集与范围、非阻断 findings 披露、无共享产物/进程污染、`check-knowledge-refs` rc=0；不重跑全量，仅抽核 2 项自测。

- 变更集对账：`git diff --name-only fefafdf8c..HEAD` = 9 文件（8 工具脚本 + 本任务书），与约束「允许改」清单及完成区「修改文件」逐项一致，无越界/漏提；未触及 spec/contracts/组件补丁。
- 抽核自测：`python3 tdd/tools/run_group.py` → PASS（11/11，含 setsid 孙进程击杀/非空日志），rc=0；`python3 tdd/ee-system/merge_llvm_ts_shards.py --self-test` → PASS（9/9），rc=0；均用隔离临时目录/自建进程组。
- 门控：`make check-knowledge-refs` → PASS（0 具体 `.work/**` 引用、0 悬空小节级互指），rc=0。
- 红线核验：8 脚本无 `pkill -f`/`pgrep`/`killall` 通用名杀进程（仅 docstring 声明「never name-based pkill」）；无任务号引用（`m24-infra-019` 命中 0）。
- 进程/产物：抽核自测后无 sleep/spawn_driver/fake_driver/kill-driver 孤儿进程残留；本次自测仅写自身隔离临时目录，未写共享 longrace 结果。
- 非阻断 findings：F1（注入补丁未应用时静默跳过该路）、F2（死代码）、F3（outer=1.0 时内层非严格更短）均已披露，不改变「五类修复有效」结论，后续可另行处置。

判决：**Accepted**。未发现遗漏验收项或约束违反，reviewer 验收结论成立，转「已验证」。
