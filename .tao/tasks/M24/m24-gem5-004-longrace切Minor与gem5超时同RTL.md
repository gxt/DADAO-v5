# m24-gem5-004: longrace 切 Minor 与 gem5 超时对齐 RTL

**模块**：gem5
**项目里程碑**：M24
**依赖**：`m24-gem5-002`
**可并行分片**：否
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：切换前 Minor vs timing 代表集：libc-test `functional/basename` rc=0/pass（guest stdout md5 相同）；llvm-ts `SingleSource/Benchmarks/Shootout/hello` rc=0/pass（stdout md5 相同）；embench `embench/crc32-O2` rc=0/pass（stdout md5 相同）；ansibench `dhrystone` rc=0/pass（stdout md5 相同，Minor 361.75 s / timing 92.58 s）；vast gem5-fs `arch-cache-001` rc=0/PASS（21 槽签名 md5 相同）；预检 `09-user-gem5-minor-libc` 代表例 PASS（counts pass=1）。`longrace_sched.py --self-test` 151/151 rc=0（输出含 `case timeout gem5 = 32400 s`）；`longrace.py --self-test` 49/49 rc=0；矩阵构建与 CASE_EXCLUDE 迁移前后 38 条键/理由逐条相等（user 23→minor 23）。`make check` rc=2 仅基线红 `check-run-artifacts`（并行任务 m21-fpga-002 遗留的非法 `.pid` 命名，非本任务文件）。
**修改文件**：`tdd/tools/longrace_matrix.py`、`tdd/tools/longrace_sched.py`、`sim/tools/gem5/gem5_se_engine.py`、本任务书。
**验收结果**：运行期证据目录内的 `run.sh` 默认段 49/49 rc=0、`--inject` 段 23/23 rc=0；注入 timeout 21600⇒sched 自测 rc=1 且报 `case timeout gem5 = 32400 s` 红，成员改回 timing⇒grep/矩阵校验红，`cp`+md5 还原后均回绿并 md5 相等；主工作树执行 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD` 仅上述 4 文件；`check_task_number_refs.py --check`、`make check-knowledge-refs`、`make check-dirs` rc=0，`check-run-artifacts` 唯一红为并行任务 m21-fpga-002 遗留的非法 `.pid` 命名（本任务日志命名合法，run.sh 仅对该外部基线红做归因）。
**新发现/坑**：并行任务在共享源树重建 gem5 期间会短暂替换 gem5 可执行文件，并行跑 gem5 代表例会因 PermissionError 假红（环境红，构建完成后重跑即绿）；longrace 矩阵无 user picolibc 成员（tiny gem5-fs picolibc 为 STRUCTURAL 不支持）；ansibench coremark 在 Minor 上自动迭代 17+ min 未完成，代表例改取 dhrystone。
**遗留问题**：picolibc 用户态代表例不适用（矩阵 STRUCTURAL 未支持 gem5-fs picolibc）；`make check`/`check-run-artifacts` 当前唯一红归因并行任务 m21-fpga-002 的非法 `.pid` 日志命名，待其清理后复跑应绿。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 超时及注释/self-test 期望 21600 残留 | ✅已修 | `PLATFORM_CASE_TIMEOUT_S` gem5 21600→32400；docstring、注释、selftest 期望同步 | sched selftest 151/151；`grep 21600 tdd/tools/longrace_sched.py` 0 |
| F2 CASE_EXCLUDE 键改名须保持集合/理由逐条不变 | ✅已修 | 23 个 `user-gem5-se-timing` 键改 `user-gem5-se-minor`，值未动 | 矩阵校验旧/新键+理由相等（38→38，user 23→23） |
| F3 成员/预检切 Minor 且过渡期保留 `--cycle-table` | ✅已修 | matrix 4 个 user 成员 + vast gem5-fs arch；sched 09 预检组名/desc/json/cmd | 矩阵校验；live 预检 09 rc=0 PASS；arch timing/Minor 签名一致 |
| F4 picolibc 用户态代表例缺失 | ❌不修 | 无（矩阵无 user picolibc 成员，tiny gem5-fs picolibc 为 STRUCTURAL） | 矩阵 scopes/suites 现场统计；完成区披露 |
| F5 注入/还原/主工作树/变更集证据 | ✅已修 | `run.sh` 默认与注入独立 phase、`cp`+md5 还原、变更集并集校验；外部基线红归因校验 | `run.sh` 默认 49/49 rc=0、`--inject` 23/23 rc=0 |

### 提交留痕（architect）

- 档位：**WIP**（reviewer 未验收，任务 `待验收`）
- 提交：`5093e21f129236101f0f896134c5638af1046c45`（`WIP: m24-gem5-004 longrace 切 Minor 与 gem5 超时同 RTL`）
- 文件集对账：staged 4 文件与完成区「修改文件」逐项一致，无越界；`tdd/`、`sim/`、`.tao/` 顶层 manifest 存在，`check-manifests-guard` PASS（PASS，双向集合一致）；`--cpu-type timing`/`user-gem5-se-timing`/`gem5-se-timing`/`09-user-gem5-timing` 残留 0；`CASE_EXCLUDE` `user-gem5-se-minor` 键 23 条、值/理由逐条不变；`DEFAULT_THRESHOLDS` 在 diff 中 0 命中（未改）；`--cpu-type minor` 过渡保留 `--cycle-table`。
- 档位：**正常提交**（reviewer Accepted，任务 `已验证`）
- 提交：`7dcf3f7083b55a39f7d382ee43c35e877e39b2ac`（`m24-gem5-004 longrace 切 Minor 与 gem5 超时同 RTL（reviewer Accepted）`）
- 文件集对账：staged 1 文件（任务书）＝状态 `待验收`→`已验证` + 追加「第 1 轮 reviewer 验收」；`git status --porcelain -uall` 除任务书外无任何改动，无源码改动、无越界。

#### 第 1 轮 reviewer 验收

**重跑记录**（workdir=任务 worktree，命令本人执行）：
- `git show --stat 5093e21f1` = 4 文件（matrix/sched/gem5_se_engine/任务书）；`git diff --stat 7c6225063..HEAD` 同 4 文件；`git status --porcelain -uall` 空；变更集 = 未提交 ∪ `$BASE..HEAD` = 上述 4 文件，无越界。
- `python3 tdd/tools/longrace_sched.py --self-test` rc=0，151/151，输出含 `case timeout qemu = 10800 s`/`gem5 = 32400 s`/`rtl = 32400 s` 各 1 次。
- `python3 tdd/tools/longrace.py --self-test` rc=0，49/49。
- 运行期证据目录内 `run.sh` 默认段 rc=0，49/49（含 live 预检 09 minor rc=0 pass=1、arch timing/minor 均 PASS、签名 md5 相等、主工作树 rc=2、变更集 4 文件）。
- 运行期证据目录内 `run.sh --inject` rc=0，23/23：timeout 21600 注入⇒sched 自测 rc=1 且报 `case timeout gem5 = 32400 s` 红；成员改回 timing⇒grep/矩阵校验红；`cp`+md5 还原后均回绿，md5 与注入前相等。
- 独立抽查：libc `functional/basename` timing 与 minor 各跑一次，均 rc=0/pass，guest.stdout md5 相同（d41d8cd…）；arch timing/minor 签名 md5 相同（147e1df…）。
- 门控：`check_task_number_refs.py --check` rc=0；`make check-knowledge-refs` rc=0；`make check-dirs` rc=0；`make check-manifests-guard` rc=0；`make check` rc=2，唯一 `[FAIL]` 为 `check-run-artifacts` 外部基线红（并行任务 m21-fpga-002 遗留 `.pid` 命名，mtime 早于本任务，非本任务文件）。

**约束核验**：`CASE_EXCLUDE` 38→38、user 23→23、理由逐条相等（独立脚本对照 BASE 验证）；`DEFAULT_THRESHOLDS` 未改；qemu/rtl 超时未改；`gem5_se_engine.py` 仅注释；`sim/gem5/**` 未改；grep 5 类残留 0；`--cpu-type minor` 过渡保留 `--cycle-table`。

**判决**：**Accepted**。
