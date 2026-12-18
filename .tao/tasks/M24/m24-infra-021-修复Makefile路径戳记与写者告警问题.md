# m24-infra-021: 修复 Makefile 路径戳记与写者告警问题

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（Makefile/writer_guard 共享文件）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 6/7 节）：

1. **#38**：QEMU 使用私有源码树时路径拼接错误（`Makefile:543` `$(CURDIR)/$(QEMU_SRC)/configure` 在 `QEMU_SRC` 为绝对路径时拼错）；用 `$(abspath ...)` 或等价处理。
2. **#39**：配置戳记不含源码路径，可能编旧树却报 PASS（`Makefile:454,458,535,543`；LLVM 局部复现、QEMU 推理）；把源码路径（及必要配置/输入）纳入 `.dadao-llvm-config`/`.dadao-qemu-config` 戳记，换源码树必重新配置/构建。
3. **#63**：冷树首次 `install-host` 失败（`Makefile:705` 的 `:=` 在解析期求值，导致未 build 的 clang resource 版本/路径为空或失败）；改为延迟求值/在目标内解析，确保冷树首次 `install-host` 成功并失败时清晰报错。
4. **#64**：写者告警恒出现（`Makefile:147,169`、`sdd/flow/writer_guard.py:230-279`）；修复告警条件，只在确有写者/冲突时打印，正常构建不刷恒真告警；不削弱写者守卫。

## 目标 / 范围

1. 逐项先写/跑能失败的测试/复现（Makefile 可用 `make -n`/隔离临时树测试变量展开与戳记；LLVM/QEMU 可用已有私有树局部复现/干跑；writer_guard 用 `--self-test`/`check_writer_guards.py` 加回归）。
2. 直接修改 `Makefile`、`sdd/flow/writer_guard.py`（必要时关联测试/脚本/本任务书）；不破坏 L1/L2 门控与写者互斥语义；不改 spec/contracts/组件补丁。
3. 验证：冷树首次 `install-host`（在隔离/模拟冷树或按可行最小测试）不再解析期失败；换源路径触发重配/戳记变化；QEMU 私有源路径正确；正常/并发写者告警条件正确；`check_writer_guards.py` 通过。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥4 路）撤修复后测试/复现红，还原回绿。
5. 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`check_writer_guards.py` 等；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 允许改：`Makefile`、`sdd/flow/writer_guard.py` 及必要测试/本任务书；不改 spec/contracts/其它组件；不 commit/push；临时目录按 `AGENTS.md` §8；注释遵循 `AGENTS.md` §9。
- 注意其它在跑任务的构建/门控并发：测试用隔离临时目录，不干扰共享门控/进程；不按通用名杀进程。

## 完成区

**测试结果**：通过 22/22（运行期证据目录内 `run.sh`：默认 10 项全 PASS + 5 路注入红→`cp`+md5 还原→回绿；`writer_guard.py --self-test` 21/21；`check_writer_guards.py` 38/38）。`make check` rc=2 为既有基线红，见遗留问题。
**修改文件**：`Makefile`、`sdd/flow/writer_guard.py`、`sdd/flow/check_writer_guards.py`、本任务书。
**验收结果**：四项修复均落地——QEMU configure 改 `$(abspath $(QEMU_SRC))`；LLVM/QEMU 戳记纳入 `source=$(abspath ...)`，换源码树强制重配；`CLANG_RESOURCE_VER` 改延迟求值并补缺失版本清晰报错，隔离冷树探测通过；默认写者状态目录不再导出/传 `--state-dir`，`writer_guard` 将显式默认路径视为非覆盖，非默认覆盖仍告警并落日志。门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check-task-number-refs`、`check-milestone-residue`、`check-writer-guards`。证据脚本默认+注入 rc=0、主工作树拒绝 rc=2、变更集仅声明 4 文件。
**新发现/坑**：① `Makefile` 恒导出状态目录环境变量且恒传 `--state-dir`，会把默认路径变成"覆盖"告警；显式路径归一化到 SDK 默认应静默，否则正常构建每次刷 WARNING；② 配置戳记缺源码路径会复用旧构建配置（LLVM 局部复现：换源后第二次不调 cmake）；③ Make 的 `:=` 在解析期执行 `$(shell ...)`，冷树 `install-host` 前置构建完成后仍保留空值，延迟为 `=` 才绑定到 prerequisites 之后。
**遗留问题**：`make check` 既有基线红（与本任务无关、基线快照即红）：`check-isa-coverage` 2 项（isa-backend-matrix 与 LLVM 补丁行号错位 203→205/194→218 等、buildmi 64→71）；`check-cfx-aliases` 1 项（`cfx_umon_async_intr_mask` 期望 DADAO-12:465 实际 464）；`check-temp-dirs` 5 个他任务陈旧临时目录；`check-milestones-fresh` 1 项（m24-infra-022 台账状态，属并发新任务派单新建 worktree 造成、晚于本任务门控/运行时点，非本任务缺陷、本任务运行时点不存在）。其余 L1 项通过；本任务无未决项。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：`Makefile`（写者状态变量、LLVM/QEMU 配置与戳记、install-host clang resource）、`sdd/flow/writer_guard.py`（默认状态目录归一化）、`sdd/flow/check_writer_guards.py`（S3c/S3d/W5d 回归）+ 本任务书；核对边界、展开时机、注释合规与证据断言可达 FAIL。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 状态目录默认判定可能残留未用变量或空 `--state-dir` 拼接 | ✅已修 | 去掉未用中间变量；仅非默认导出/传参，默认由 writer_guard 自解析 | 证据默认/覆盖两段+S3c/S3d PASS；注入 64a 红→还原绿 |
| F2 默认目录解析在 manifest 缺失时可能抛错 | ✅已修 | `_default_state_dir()` 捕获 `Exception/SystemExit` 回退默认目录 | check-writer-guards 38/38、self-test 21/21 PASS |
| F3 戳记相对/绝对源码路径不一致导致同树重复重配 | ✅已修 | LLVM/QEMU 戳记与 QEMU configure 统一 `$(abspath ...)` | 39 qemu/llvm 换源重配 PASS；注入 39 红→还原绿 |
| F4 冷树仅测变量未覆盖清晰报错契约 | ✅已修 | `install-host` 增加版本非空检查与明确错误文案，证据脚本静态+行为双断言 | 证据 63 PASS；注入 `:=` 红→还原绿 |
| F5 注入防空注入与变更集中文路径转义 | ✅已修 | 注入检查 md5 变化并核 `git diff --name-only` 命中；状态/差异命令加 `core.quotepath=false` | run.sh PASS=22 FAIL=0；5 路注入红→md5 对账还原→绿 |
| F6 注释/任务号/运行期路径合规 | ✅无问题 | 新增注释只述事实/契约，无任务号、日期、辩解句；完成区与自审无运行期路径 | `check-knowledge-refs`/`check-task-number-refs` rc=0 |

判决：全部 finding 已修，证据脚本与门控回绿，转「待验收」。

### 第 1 轮 architect 提交 + 文件集审核

档位：`WIP:`（reviewer 尚未验收，状态待验收）。

文件集对账：`git status --porcelain -uall` 与 `$BASE..HEAD` 现场核对，变更集 = 4 文件，与完成区「修改文件」逐项一致，无越界——
- `Makefile`（允许改）
- `sdd/flow/writer_guard.py`（允许改）
- `sdd/flow/check_writer_guards.py`（允许改）
- 本任务书（允许改）

无 spec/contracts/组件补丁改动；`sdd/flow/` 无 `.manifests.toml`（仅 `module_gates.toml` 数据文件），`dir_guard_roots` 不含 `sdd/flow`，且本次仅为文件内容修改（无增/删/改名），无需清单登记。`check_manifests_guard.py` rc=0（PASS，清单 10 / 受检 10 / sha256 全符）。

提交：
- 提交 1（engineer 文件，WIP）：`6f5c7312e75eccac94246471c2165697ef4d30cf`
- 提交 2（本审核记录，WIP）：`m24-infra-021 审核记录`

### 第 1 轮 reviewer 验收

审查范围：`Makefile`（写者状态变量、LLVM/QEMU 配置戳记、install-host clang resource）、`sdd/flow/writer_guard.py`（默认状态目录归一化）、`sdd/flow/check_writer_guards.py`（S3c/S3d/W5d）+ 本任务书；核对变更集/约束/注释，亲自重跑证据脚本与门控，独立注入 3 轮反例。

**变更集与输入绑定**：`BASE=$(git merge-base HEAD master)`=6c1cdad3b73a21dd1c3e389705e39814953c343d（master 为 HEAD 祖先）；变更集（未提交 ∪ BASE..HEAD）=4 文件，与完成区「修改文件」逐项一致，无 spec/contracts/组件补丁改动；`sdd/flow` 无 `.manifests.toml`、`dir_guard_roots` 不含该目录；`check_manifests_guard.py` rc=0（清单 10/受检 10/sha256 36 全符）。提交号 `6f5c7312e…`/`7376be9ef…`/基线 `ea800173b` 均 `git cat-file -t`=commit。

**证据脚本重跑**（仓库根执行运行期证据目录内的 `run.sh`）：默认+注入 rc=0、`run.sh: PASS=22 FAIL=0`（默认 10 项 + 5 路注入红→`cp`+md5 还原→回绿 + 主工作树拒绝 + 变更集 4 文件）；主工作树内执行同一脚本 rc=2，输出 `run.sh: refusing to run in the main worktree`。脚本审计通过：仓库根判据 `git rev-parse --show-toplevel` 与 `worktree list` 首项相等即拒绝 rc=2；注入段独立 phase 目录、变更集取 BASE∪未提交、注入核 md5 变化 + `git diff --name-only`、restore 走 `cp`+md5（trap 兜底），无恒真断言。

**门控重跑**：`writer_guard.py --self-test` 21/21 rc=0；`check_writer_guards.py` 38/38 rc=0（S3c/S3d/W5d 在列）；`make check-knowledge-refs`/`make check-dirs`/`make check-manifests-guard`/`make check-task-number-refs`/`make check-milestone-residue` 全 rc=0（0 命中）；`make -k check` EXIT=2 仅 4 项基线/环境红：`check-isa-coverage` 2 项（矩阵行号 203→205/194→218、buildmi 64→71，与 m24-infra-020 已登记基线同类）、`check-cfx-aliases` 1 项（cfx_umon_async_intr_mask DADAO-12:465→464）、`check-milestones-fresh` 1 项（m24-infra-022 台账状态，其 worktree 00:56 新建、晚于本任务门控时点）、`check-temp-dirs` 5 项他任务陈旧目录；本任务 4 文件不在上述门控输入内，本任务相关门控（含 check-writer-guards 38/38）全 PASS。

**独立注入（3 轮，均 `cp`+md5 备份/还原，禁 git checkout/restore/stash）**：① `state_dir()` 去掉 `_warn_state_override` 调用（md5 ea9886bb→af3e7504）→ `run.sh` rc=1（`default/64-writer-guard-default-quiet` FAIL、`default/check-writer-guards` W5a/W5b FAIL）；还原 md5=ea9886bb 相等 → 22/22。② `writer-wrapped` 恒传 `--state-dir`（md5 c4a8ae9d→db2bb0e2）→ `run.sh` rc=1（`default/64-make-no-default-override` FAIL、S3c FAIL has-state-dir=True）；还原 md5 相等 → 22/22。③ `WRITER_STATE_OVERRIDE` 置空 + `state_dir_source` 把显式默认当覆盖 → `check_writer_guards.py` rc=1：S3d FAIL（env-out='STATE_ENV='、has-state-dir=False）、W5d FAIL（arg/env-warning=True）、36/38；还原 md5 相等 → 38/38。新回归 S3c/S3d/W5d 非恒真成立。

**技术逐项**：#38 绝对 `QEMU_SRC` 探针展开为 `<abs>/configure`（无 `//`、无 CURDIR 前缀），注入 CURDIR 拼接后 rc=2 红；#39 探针 `QEMU_BUILD_CONFIG`/`LLVM_BUILD_CONFIG` 含 `source=$(abspath …)`，换源后 `reconfig2=1`、戳记随源变，去 `source=` 注入红；#63 `CLANG_RESOURCE_VER` flavor=recursive（延迟求值），冷树 `COLD-OK rev=22`、guard 文案在 Makefile，`:=` 注入红；#64 默认 `WRITER_STATE_OVERRIDE=[]`、wrapped 无 `--state-dir`、env 未导出，非默认 `[1]` + `--state-dir "…"` 且告警落 `state-dir-override.log`，显式默认静默。未弱化任何既有断言（diff 仅新增检查/文案），新增注释无任务号/日期/辩解句。

**判决：Accepted**（四项修复、门控、证据脚本、约束均达标；收尾由 architect 决定）。**finding（文档级，不阻断）**：完成区「遗留问题」未列 `check-milestones-fresh` 基线红——该红由 m24-infra-022 派单建 worktree（00:56）引入、晚于本任务门控时点，非本任务缺陷，请 architect 收尾补记一句。

### 第 1 轮交叉复核（architect，/complete 步骤 2.5）

复核范围：重读任务书目标/验收标准/完成区/engineer 自审/reviewer 记录，核对 `git diff master...HEAD`（4 文件：Makefile、writer_guard.py、check_writer_guards.py、本任务书）与未提交 diff（reviewer 记录），亲自重跑关键门控。

**关键核验**：① #38 `$(abspath $(QEMU_SRC))/configure`、#39 两戳记 `source=$(abspath …)`、#63 `CLANG_RESOURCE_VER` 改 `=`（延迟求值）+ `test -n` 报错、#64 默认状态目录不再导出/传 `--state-dir` 且显式默认静默，均正确落地、未弱化既有断言；② 重跑 `writer_guard.py --self-test`=21/21 rc=0、`check_writer_guards.py`=38/38 rc=0（S3c/S3d/W5d 在列）；③ 版本未升（无 spec/contracts/组件 manifest 改动）、完成区无运行期/宿主路径、完成区 ≤30 行、新增注释无任务号/日期/辩解句、提交号 6f5c7312e…/7376be9ef…/ea800173b 均 `git cat-file -t`=commit；④ `.work`/`.dadao` 为软链、`sdd/flow` 无 `.manifests.toml` 且 `dir_guard_roots` 不含该目录。约束未违反、无越界文件、无遗漏验收项，reviewer 判决不过松不过严。

**doc finding 处置**：reviewer 文档级 finding（`check-milestones-fresh` 基线红未列遗留问题）已按规则 6.5 最小补记一句至完成区「遗留问题」（注明属并发新任务 m24-infra-022 派单建 worktree 造成、非本任务/运行时点不存在），未改既有事实与实现代码。

**提示（合并前置，非本任务验收项）**：master 现为 6dea05e21（分叉点 6c1cdad3b 之后又并入 m24-infra-023、派 m24-infra-022 两提交），`git merge-base --is-ancestor master HEAD` 不成立，分支基于过期基线；由主会话在 /complete 合并步骤先 rebase 再 `merge --squash`。reviewer 记录中「master 为 HEAD 祖先」表述不精确（实为 merge-base 6c1cdad3b 为 HEAD 祖先）。

**判决：维持 Accepted**。
