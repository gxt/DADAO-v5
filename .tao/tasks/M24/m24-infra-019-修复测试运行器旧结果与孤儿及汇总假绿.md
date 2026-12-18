# m24-infra-019: 修复测试运行器旧结果与孤儿及汇总假绿

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（多文件共用 `longrace.py`/`l3_run.py` 等运行器，整体单任务）
**预估**：4–6 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）
