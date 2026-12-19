# m24-linux-008: 修复内核工具链门控宿主对照环境依赖

**模块**：linux
**项目里程碑**：M24
**依赖**：第三轮复审报告第 2 节第 4 项；`m24-linux-006/007`
**可并行分片**：否（共享内核测试/报告生成物）
**预估**：30–60 min
**档位**：小改（≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

第三轮复审发现（低）：`kernel/tests/unit/linux/check_toolchain.py` 的 `host_contrast()` 直接使用 `PATH` 中的宿主 `clang` 且未指定目标：
- 未安装 clang 时，`available: false` 导致 `--report --check` 或门控把原因误报为「报告与矩阵不同源」，而非明确提示缺少宿主 clang；
- 在 arm64 等非 x86_64 宿主上，`-mcmodel=kernel` 对照编译失败/结果不同，宿主对照不稳定（reviewer 在 arm64 macOS 上确认）。

## 目标 / 范围

1. 修改 `kernel/tests/unit/linux/check_toolchain.py`：
   - `host_contrast()` 对宿主对照编译明确指定 `--target=x86_64-linux-gnu`（或等价固定 x86_64 三元组；保留 `-O1 -fstack-protector-strong -mcmodel=kernel` 对照语义），避免依赖宿主架构；
   - 当 `shutil.which("clang")` 不可用时，给出明确、可行动的错误/提示（例如缺少宿主 clang 说明），不再表现为「报告与矩阵不同源」这类误报；保持 fail-closed 与既有 R1–R6 判据、`--report --check` 同源性不变（若报告生成内容需同步重写 `docs/TestReports/M14-K0-toolchain-gaps.md` 按生成器 `--report` 重生成，勿手改）。
   - 视需要补充 `--inject` 自检场景：缺少 clang/自定义 PATH 或非 x86_64 目标下行为符合预期（不改外部环境；用注入/模拟方式验证）。
2. 验证：亲自跑 `kernel/tests/unit/linux/check_toolchain.py`（当前环境有/模拟无 clang 路径？可用受控 PATH 注入测试脚本/子进程或既有 `--inject` 扩展）、`--report --check`、`make check-linux-toolchain`、`make check` L1；确认报告与矩阵同源、缺 clang 错误明确、x86_64 对照稳定；注入反例可达 FAIL→`cp`+md5 还原回绿（禁 git checkout/restore/stash）。
3. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主树拒绝 rc=2、变更集口径）；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不改内核源码/其它组件/spec/contracts/版本；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则。

## 验收标准

1. `host_contrast()` 固定 x86_64 目标；缺 clang 时输出明确原因而非误报报告/矩阵不同源；`--report --check`/`check-linux-toolchain`/`make check` 全绿（必要时重生成报告，报告无手改）。
2. 独立验证/注入可达 FAIL→还原回绿、证据脚本合规；无非允许文件/版本改动；完成区/自审格式合规。

## 约束

- 允许改：本任务书、`kernel/tests/unit/linux/check_toolchain.py`、由此重生成的 `docs/TestReports/M14-K0-toolchain-gaps.md`（仅经生成器）、运行期证据目录。
- 不写共享源/安装根；不物理硬件操作；不 commit/push；勿用 `git checkout/restore/stash`/`git add -A`；日志命名规则。

## 完成区

**测试结果**：`check_toolchain.py` rc=0（8/8，gaps=2 blockers=0）；`--report --check` rc=0；`--inject` rc=0（8 类）；受控 PATH 缺 clang：门控与 `--report --check` rc=1 且明确「缺少宿主 clang」、无「报告与矩阵不同源」，`--report` rc=1 报告 md5 未变；`make check-linux-toolchain` rc=0；运行期证据脚本 rc=0（checks=30 failed=0，默认含注入、主树拒绝 rc=2、变更集⊆允许集）。`make check` L1 rc=2 停在 `check-milestones-fresh`：3 个已派单任务（含本任务）台账仍为「待开始」（派单协调/共享台账，非本次改动），见遗留问题。
**修改文件**：`kernel/tests/unit/linux/check_toolchain.py`；`docs/TestReports/M14-K0-toolchain-gaps.md`（仅生成器 `--report` 重生成）；本任务书；运行期证据目录内 `run.sh`（非入库）。
**验收结果**：真实输出已落运行期日志目录；门控/报告/注入/证据全绿（L1 台账协同红除外）；变更集仅本任务允许文件。
**新发现/坑**：① 缺 clang 时报告「宿主对照」行参与同源比对会误报「报告与矩阵不同源」，须在报告检查前显式失败关闭；② `--inject` 的 `drop_workaround` 曾硬编码已转 present 的 `llvm-strip`，矩阵变化即崩溃，改为动态选带规避法行；③ 证据脚本 cleanup 禁删任务 worktree 父目录（worktree 位于临时根下），只删自有 phase 子目录。
**遗留问题**：`make check` L1 在 `check-milestones-fresh` rc=2：worktree 存在的 3 个任务（m24-gem5-012、m24-infra-033、m24-linux-008）台账行仍在「待开始」；共享台账不在本任务允许修改范围，需主会话同步后复跑；其余相关 L1 门控另行核对通过。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`kernel/tests/unit/linux/check_toolchain.py` 全量 diff；重生成报告 diff；运行期证据脚本。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `--inject` 既有 `drop_workaround` 硬编码已转 present 的 `llvm-strip`，空规避法断言使自检崩溃 | ✅已修 | 改为动态取首个带非空 `workaround` 的矩阵行 | `--inject` rc=0；R3 反例 FAIL→md5 还原→回绿 |
| F2 缺 clang 时门控/`--report --check` 因报告宿主对照行比对失败而误报「报告与矩阵不同源」 | ✅已修 | 新增 `host_problems()` 失败关闭；缺 clang 时门控/报告检查先报明确原因且跳过报告同源误报；`--report` 拒写 | 受控 PATH 下门控与 `--report --check` rc=1、含「缺少宿主 clang」、不含「报告与矩阵不同源」；`--report` rc=1 报告 md5 未变 |
| F3 宿主对照未锁目标，非 x86_64 宿主上 `-mcmodel=kernel` 对照不稳定 | ✅已修 | `_host_contrast()` 两处编译固定 `--target=x86_64-linux-gnu`；自检以包装 clang 验证缺该目标即 FAIL | `--inject` 固定目标用例 PASS；源码去掉 target 注入后 `--inject` rc=1，还原后回绿 |
| F4 报告正文宿主对照行需与生成器一致，不得手改 | ✅已修 | 生成器渲染同步标注 `--target=x86_64-linux-gnu`，仅用 `--report` 重生成 | `--report --check` rc=0；报告 diff 仅该行与易变行 |
| F5 证据脚本初版 cleanup 误删 worktree 父目录 | ✅已修 | cleanup 仅删自有 phase 子目录，不删父目录；重建 worktree 重放改动后重跑 | 证据脚本 rc=0（checks=30 failed=0）且 worktree 保留 |

### 第 1 轮 architect 提交 + 文件集审核

**档位**：WIP（reviewer 尚未验收，状态 `待验收`）
**提交**：首个提交 `1b9d276363dc6ce100cd43bdc7e6fc0bd7247d80`（`WIP: m24-linux-008 修复内核工具链门控宿主对照环境依赖`）
**文件集对账**：显式 staging 3 文件（任务书、`check_toolchain.py`、`docs/TestReports/M14-K0-toolchain-gaps.md`），与完成区「修改文件」逐项一致（运行期 `run.sh` 非入库、无 untracked）；无越界/版本/spec/contracts 改动；受影响目录无 `.manifests.toml`，`check-manifests-guard` PASS。
**关键核验**：`host_contrast` 两处编译固定 `--target=x86_64-linux-gnu`（`HOST_TARGET` 常量）；缺 clang 经 `host_problems()` 失败关闭、先于 `check_report_sync` 报「缺少宿主 clang」且不误报「报告与矩阵不同源」；`--inject` 扩至 8 类（含缺 clang、固定目标）、`drop_workaround` 改为动态取带规避法行（不弱化）；报告仅经生成器重生成（`--report --check` rc=0，diff 仅宿主对照行+生成时间/机器指纹易变行，无手改痕迹）。`check-linux-toolchain` rc=0；`check-knowledge-refs`/`check-task-number-refs`/`check-manifests-guard`/`check-test-reports`/`check-run-artifacts`/`check-dirs` 均 PASS。`check-milestones-fresh` rc=2（台账未随派单提交同步，本任务允许范围外，主会话收尾处理，见遗留问题）。

### 第 1 轮 reviewer 验收

**判决：Accepted**（reviewer 独立重跑，不采信完成区；下述合并前置与文档级 finding 交 architect 处置）

**文件集对账**：变更集 = 未提交（空）∪ `$BASE..HEAD`（`BASE=32960da10`，HEAD `70d3bdecc`）= 3 文件（本任务书、`kernel/tests/unit/linux/check_toolchain.py`、`docs/TestReports/M14-K0-toolchain-gaps.md`），与完成区「修改文件」逐项一致；无 spec/contracts/版本/内核源码改动；受影响目录无 `.manifests.toml`。提交 `8761dddfd`/`70d3bdecc` `git cat-file -t` 均 `commit`；architect 记录所引 `1b9d276363dc…` 为 rebase 前 WIP，非当前分支祖先（finding ②）。

**技术核验（亲跑）**：`check_toolchain.py` rc=0（8/8 行一致, gaps=2, blockers=0）；`--report --check` rc=0；`--inject` rc=0（R1–R6 + 受控 PATH 缺 clang 门控/`--report --check` + 固定目标，共 8 类；R3 动态取带规避法行 data-directives，R1–R6 未弱化）；`make check-linux-toolchain` rc=0。受控 PATH 缺 clang（reviewer 亲跑）：门控 rc=1、`--report --check` rc=1，均含「缺少宿主 clang」且无「报告与矩阵不同源」；`--report` rc=1 且报告 md5 `b9a5e7d6…` 未变。`_host_contrast` 两处编译均带 `--target=x86_64-linux-gnu`，保留 `-O1 -fstack-protector-strong -S` 与 `-O1 -mcmodel=kernel -S`；`host_problems` 对 available=False / ssp_rc≠0 / cmodel_rc≠0 均失败关闭。报告 diff 仅生成时间、机器指纹、宿主对照行（生成器输出，无手改）。

**独立注入（reviewer，非 engineer 点位）**：I1 报告宿主对照行 rc=0→rc=2：`--report --check` rc=1 +「报告与矩阵不同源」，门控 rc=1；`cp`+md5 还原（md5 相同）→ `--report --check` rc=0。I2 受控临时目录 wrapper clang 令 `-fstack-protector-strong` 编译 rc=1：门控 rc=1 +「宿主对照失败: clang --target=x86_64-linux-gnu -O1 -fstack-protector-strong rc=1」；`--report --check` rc=1 同上且无「报告与矩阵不同源」；撤 wrapper → rc=0。

**门控重跑**：运行期证据目录内 `run.sh` rc=0（checks=30 failed=0；主工作树执行拒绝 rc=2；注入用独立 phase 目录）；`make check` rc=2，首个 FAIL 为 `check-milestones-fresh` R1（3 项：`m24-chipyard-014`/`m24-linux-009`/`m24-spec-013` 有 worktree 但分支台账无行，make 于该处停止）；`make check-knowledge-refs`/`check-manifests-guard`/`check-test-reports`/`check-run-artifacts`/`check-dirs`/`check-temp-dirs`/`check-private-dirs` 与 `check_task_number_refs.py` 逐项 rc=0。

**finding**：
1. （非阻断，合并前置）分支基线 `32960da10` 已落后当前 master `8861aa9d5`：`git merge-base --is-ancestor master m24-linux-008` rc=1；R1 三行在当前 master 台账已含，属并发派单导致的分支基线过期，非本任务改动。合并前须 rebase 至当前 master 并复跑 `make check` 至 rc=0；未 rebase 不得合并。
2. （文档级，不阻断）architect 记录所引 `1b9d276363dc…` 为 rebase 前 WIP 提交，非当前分支祖先；完成区「遗留问题」所述三任务台账行「待开始」为 rebase 前现场。请 architect 收尾改口径。

**约束核验**：仅改允许文件；未写共享源/安装根；未 commit/push；未用 `git checkout/restore/stash`；日志命名合规；任务书无运行期/宿主路径。

### 第 1 轮 architect 交叉复核（rebase 后提交前审核）

**判决：Accepted**（确认 reviewer 验收无遗漏关键项/约束违反；rebase 至 master `fc3c56575` 后交叉复核）

**关键核验（亲跑）**：`check_toolchain.py` rc=0（8/8，gaps=2 blockers=0）；`--report --check` rc=0；`--inject` rc=0（8 类）；`make check-linux-toolchain` rc=0。`git diff master...HEAD` = 3 文件（本任务书、`check_toolchain.py`、报告），与完成区「修改文件」逐项一致，无越界/spec/contracts/版本改动；报告仅生成器重生成（`--report --check` rc=0）。

**rebase 后 L1**：`make check` rc=2，唯一 FAIL 为 `check-temp-dirs`——`/tmp/opencode/SPEC-165t`（0 B、mtime 2.1 h、非本任务、非活动 worktree、report-only 门控）。`check-milestones-fresh` 现 rc=0（reviewer finding ① 已由 rebase 消除）；`check-knowledge-refs`/`check-manifests-guard`/`check-test-reports`/`check-run-artifacts`/`check-dirs` 均 PASS。

**hash 口径说明**：architect 原审核记录所引 `1b9d276363dc…`/`935c7174…` 为首次 rebase 前 WIP（非当前分支祖先）；reviewer 记录所引 `8761dddfd`/`70d3bdecc` 为首次 rebase（至 `32960da10`）后 hash；当前分支（二次 rebase 至 `fc3c56575`）为 `1dd042a10` + `da400233c`。既有审阅事实保留，仅此注明口径，不重写。

**遗留问题消除**：完成区「遗留问题」所述 `check-milestones-fresh` rc=2（台账未随派单同步）已由 rebase 消除，无需主会话另行同步复跑。

**finding**：G1（非阻断，环境）L1 `check-temp-dirs` rc=2 因 `/tmp/opencode/SPEC-165t` 空目录陈旧，非本任务改动、report-only；清理属该任务收尾，交主会话按报告处置。

