# m24-gem5-004: longrace 切 Minor 与 gem5 超时对齐 RTL

**模块**：gem5
**项目里程碑**：M24
**依赖**：`m24-gem5-002`
**可并行分片**：否
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-16 裁定：原 `TimingSimpleCPU` 位置（**含 longrun**）换 `MinorCPU`；longrace 超时问题不做其它改动，**只把 gem5 timeout 时长拉长到与 RTL 相同**；清退渐进，每步先确认 Minor 通过原 timing 负责用例，偏差立刻修复。

## 目标 / 范围

1. **先验证（切换前）**：用 Minor 跑 longrace 原 timing 负责的代表用例，确认 Minor 通过再改 longrace：
   - `longrace_matrix.py` 的 `user-gem5-se-timing` 各套件（libc/llvm/embench/picolibc/ansibench）每套件至少 1 个非剔除代表 case（如 libc `functional/basename`、embench 一个短例、ansibench `coremark`、llvm/picolibc 各一），以及 `vast gem5-fs` 代表 arch case；与同 ELF 的 timing 基线比 rc/签名；
   - `longrace_sched.py` 的 `09-user-gem5-timing-libc` 代表命令（libc `functional/basename`）在 Minor 上 rc=0 PASS。
   偏差处理：立刻修复（若涉及 `sim/gem5/patches/**`，按单写者串行并披露；不可靠改剔除策略绕过）。
2. **切 longrace**：
   - `tdd/tools/longrace_matrix.py`：成员/scope 名 `user-gem5-se-timing`→`user-gem5-se-minor`、`gem5-se-timing`→`gem5-se-minor`；`_user_suite` 的 timing 分支改为 `--cpu-type minor`（过渡期仍带 `--cycle-table`，m24-gem5-005 再删表）；vast `gem5-fs` 成员 `PARITY_GEM5_ARGS='--cpu-type minor'`；docstring/注释同步；`CASE_EXCLUDE` 的键随 scope 改名（`user-gem5-se-timing`→`user-gem5-se-minor`），**剔除的 case 集合与理由逐条不变**（不得增删）。
   - `tdd/tools/longrace_sched.py`：预检组 `09-user-gem5-timing-libc`→`09-user-gem5-minor-libc`，命令 `--cpu-type minor`（保留过渡期 `--cycle-table`），desc/JSON 名同步；总览注释同步。
   - `tdd/tools/gem5_se_engine.py` 等只读引用若注释提及 atomic/timing 则同步为 atomic/minor。
3. **timeout 只改一处**：`tdd/tools/longrace_sched.py` 的 `PLATFORM_CASE_TIMEOUT_S["gem5"]`：21600 → **32400**（与 `rtl` 同）；注释/`case_timeout_s` 与所有相关 self-test 期望（`--timeout-gem5 32400`/`--gem5-timeout 32400` 等）同步更新。**不改** `CASE_EXCLUDE` 集合/理由、不改 `DEFAULT_THRESHOLDS`（单例阈值）、不改 qemu/rtl 超时、不改驱动自身默认值。
4. 不改 `sim/gem5/patches/**`（除偏差修复）；不删 TimingSimpleCPU/wuming-cycle（m24-gem5-005）。

## 验收标准

1. 切换前 Minor 代表集 PASS 清单（含 rc/签名对照 timing 基线）；`09-user-gem5-minor-libc` 代表例 PASS。
2. `python3 tdd/tools/longrace_sched.py --self-test` rc=0；`python3 tdd/tools/longrace.py --self-test` rc=0；`python3 tdd/tools/longrace_matrix.py`（import/矩阵构建）无 timing 残留且 `CASE_EXCLUDE` 改名前后 case 集逐条相等。
3. `grep` `tdd/tools/longrace*.py`：`--cpu-type timing`、`user-gem5-se-timing`、`gem5-se-timing`、`gem5-fs-timing`、`09-user-gem5-timing-libc` 0 残留；`PLATFORM_CASE_TIMEOUT_S` gem5 与 rtl 均 32400；自测实跑输出含 32400。
4. 注入：把 gem5 timeout 改回 21600 或把某成员改回 timing ⇒ 对应 self-test/检查红；`cp`+md5 还原回绿。
5. 相关门控：`check_task_number_refs.py --check` 0 命中、`check-knowledge-refs`、`check-dirs`、`check-run-artifacts` rc=0；`make check` 记录基线红归因。
6. 证据脚本落运行期证据目录 `run.sh`：正例 rc=0、可达 FAIL、`cp`+md5、变更集 = 未提交 ∪ `$BASE..HEAD`、主工作树 rc=2；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 `tdd/tools/longrace_matrix.py`、`tdd/tools/longrace_sched.py`、`tdd/tools/gem5_se_engine.py`（如注释/必要）与 longrace 相关自测 + 本任务书；不改 `CASE_EXCLUDE` 集合/理由、`DEFAULT_THRESHOLDS`、驱动默认值、`sim/gem5/**`（除偏差披露）。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
