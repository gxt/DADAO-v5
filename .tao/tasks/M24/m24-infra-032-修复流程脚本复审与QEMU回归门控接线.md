# m24-infra-032: 修复流程脚本复审与 QEMU 回归门控接线

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `Makefile`/流程脚本）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

2026-12-19 第二轮复审：

1. **[中高] `sync_node_artifacts.sh` ldd 检查在 ssh 断线时误报 `runtime libs OK`（#12 只修一部分）**：`sdd/flow/sync_node_artifacts.sh:374` 一带 ssh 失败被 `|| true` 吞掉、miss 为空仍打印 OK；须区分 ssh 失败/命令失败与真正无缺库，失败判红并保留证据。
2. **[中] 戳记用 `abspath` 导致主树/worktree 共享构建树来回重新配置（#39）**：`Makefile` 的配置戳记（LLVM/QEMU 等 `source=$(abspath ...)` 路径；请核查所有同类 stamp）对符号链接/worktree 路径不同；改规范化为真实路径（`realpath` 等，注意目标未创建时的稳健性）并加测试/自测。
3. **[小] 5 个新增 QEMU 回归脚本未接入任何门控**：`check_gpf_fragment`、`check_pi_futex`、`check_ptw_oob`、`check_ret_precise`、`check_sigframe_ra`（`sim/tests/unit/qemu/`）无门控调用。按现有 `module_gates.toml`/`check-module`/Process-07 模式接入 qemu 模块门控（新增 `check-*` 目标须符合 Process-07 命名规范、注册 `.PHONY`/`help`/`module_gates.toml`/gate 表；`check-module-gates` 必须 PASS；若有自测/成本控制按约定处理）。

## 目标 / 范围

1. 复现/修复 `sync_node_artifacts.sh` ldd ssh 断线假 OK（用本地 stub ssh/子进程注入验证 ssh 失败必红），跑 `sync_node_artifacts.sh --self-test`（若有）与相关门控；不改节点真实状态。
2. 修复 `Makefile` 配置戳记路径归一化（主树 vs worktree 同一构建树不因 `abspath` 不同反复 configure）；验证同一构建树经不同符号链接/worktree 路径访问时戳记一致、真正改配置仍触发重配。
3. 接入 5 个 QEMU 回归脚本到 qemu 模块门控（或既有 qemu 门控统一入口），确保 `check-module-gates` PASS、新增目标遵循 `check-*` 命名与 Process-07 登记、`check-gate-naming` 通过；验证脚本路径/失败可达。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-module-gates`/`check-gate-naming`/`make check`（基线红逐行归因，勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务。

## 验收标准

1. ldd 检查在 ssh 断线/命令失败时必红且不再假 OK；戳记路径在不同合法路径形式下稳定、配置真变才重配；5 个 QEMU 回归脚本已由门控实际调用且 `check-module-gates`/`check-gate-naming` PASS。
2. 注入/自测红→还原回绿；证据脚本与门控合规；无 spec/contracts/组件补丁越界或版本升。

## 约束

- 允许改：`Makefile`、`sdd/flow/sync_node_artifacts.sh`、`sdd/flow/module_gates.toml`、`sdd/process/Process-07-门控分层规范.md`（登记）、必要测试/自检/任务书；不改组件补丁/spec/contracts；不升版本号；不 commit/push；不写节点真实状态/共享源树。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认+注入 PASS=52 FAIL=0（含 4 路注入红→`cp`+md5 还原→回绿）；`sync_node_artifacts.sh --self-test` 35 项全 OK；`check_config_stamps.py` PASS、`--self-test` PASS（abspath 注入红）；`make check-qemu-regressions` 5 探针全 PASS；`make check-module-gates` PASS（4 组件 9 门控）、`make check-gate-naming` PASS；`make -k check` rc=0（L1 全绿）。
**修改文件**：`Makefile`、`sdd/flow/sync_node_artifacts.sh`、`sdd/flow/check_config_stamps.py`（新增）、`sdd/flow/module_gates.toml`、`sdd/process/Process-07-门控分层规范.md`、本任务书。
**验收结果**：① ldd 运行时库检查回传 ssh 退出码、结束标记与 ldd 退出码，ssh 断线/命令失败/缺库任一均 FAIL 且不打印 OK（stub 自检含 ssh 中断、not found、ldd rc=2 三类反例）；② LLVM/QEMU 戳记与 configure 源路径改 `canonical_path`（`realpath -m`，容忍未创建叶），符号链接/worktree 路径访问同一构建树不重配、配置真变重配，新增 L1 门控 `check-config-stamps` 常驻回归；③ 5 个 QEMU 回归脚本接入 `check-qemu-regressions`（`.PHONY`/help/`GATE_LOCKED_TARGETS`/`module_gates.toml`/Process-07 登记），判据在脚本内、缺二进制 ERROR、失败列出探针并保留现场；④ 证据脚本默认段 5 项静态门控全绿、主工作树执行 rc=2、变更集=未提交∪`$BASE..HEAD` 仅声明 6 文件；未改 spec/contracts/组件补丁，未升版本号，未 commit。
**新发现/坑**：① 未加 stub 时自检 fixture 的非 ELF 文件会让真 `ldd` 以 rc=1 报 “not a dynamic executable”，故自检须放 stub `ldd` 且成功样例断言 4 次 OK；② `realpath -m` 对未创建构建目录可解析符号链接前缀并保留规范尾段，普通 `realpath` 会返回空；③ 并发模块门控共享测试产物目录，qemu 门控工作目录用本次 PID 子目录、成功删除/失败保留，避免互相 `rm -rf`。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：`Makefile`（`canonical_path`、LLVM/QEMU 戳记与 configure、`check-config-stamps`、`check-qemu-regressions` 及注册）、`sdd/flow/sync_node_artifacts.sh`（ldd 探针与自检）、`sdd/flow/check_config_stamps.py`（新增门控与自测）、`sdd/flow/module_gates.toml`、`sdd/process/Process-07-门控分层规范.md`、任务书；核对边界、注释合规（§9）、证据可达 FAIL 与还原纪律。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 证据注入 i3 锚点首次命中注释而非 `gates` 列表，注入无效（validate 仍 PASS） | ✅已修 | 锚点改为列表尾部 `"check-qemu-regressions"]` | 注入后 `check-module-gates` rc=2，还原回绿 |
| F2 注入 phase 未建 TMPDIR 子目录，自检 mktemp 失败非预期红 | ✅已修 | 注入段前 `mkdir -p` 独立 phase 临时子目录 | 注入段 i1 自检红含预期 `ldd-ssh-fail` 断言，还原回绿 |
| F3 qemu 门控原以固定目录 `rm -rf` 起跑，并发模块门控可能互删工作目录 | ✅已修 | 改用本次 PID 子目录；成功删除，失败保留并打印路径 | 默认运行 5 探针 PASS 且目录已清理；失败注入保留现场 |
| F4 sync 自检新增断言计数按单模拟器写错（实际每次 2 个模拟器） | ✅已修 | 成功 OK 期望改 4、缺库/命令失败报告数改 2 | `sync_node_artifacts.sh --self-test` 35/35 OK |
| F5 戳记路径归一化缺常驻回归，仅运行期证据覆盖 | ✅已修 | 新增 L1 门控 `check-config-stamps`（含 `--self-test`）并登记 `.PHONY`/help/L1/Process-07 | `make check-config-stamps` rc=0；注入 abspath rc=1 |
| F6 注释/任务号/运行期路径合规 | ✅无问题 | 新增注释仅契约/不变量/踩坑事实，无任务号/日期/辩解句；完成区与审阅无运行期/宿主路径 | `check-task-number-refs --check`、`check-milestone-residue --check`、`check-knowledge-refs` rc=0 |

判决：全部 finding 已修，证据脚本与门控回绿，转「待验收」。

### 第 1 轮 architect 提交与文件集审核

档位：**WIP**（reviewer 尚未验收，状态 `待验收`）。

变更集（`git status --porcelain -uall` / `$BASE..HEAD` 现场核对）：`Makefile`、`sdd/flow/sync_node_artifacts.sh`、`sdd/flow/check_config_stamps.py`（新增）、`sdd/flow/module_gates.toml`、`sdd/process/Process-07-门控分层规范.md`、本任务书，共 6 文件，与完成区「修改文件」逐项一致；无越界（无 spec/contracts/组件补丁改动，无版本号升级）。

文件集审核结论：

- 范围合规：diff 仅上述 6 文件；`git diff $BASE --stat` 与 `git ls-files --others --exclude-standard` 对齐，无游离未登记产物。
- 受管清单：`sdd/flow`、`sdd/process` 不在根清单 `[gate].dir_guard_roots`；`.tao` 清单 `subdirs=["...","tasks"]`，任务书为既有文件（M 非新增）。`check_manifests_guard.py` 实测 **PASS**（rc=0）。
- 门控接线：`check-qemu-regressions` 已入 `GATE_LOCKED_TARGETS`（`gate-locked-rule` foreach 自动包锁）、`.PHONY`、help、`module_gates.toml [component.qemu].gates`、Process-07 表；`check-config-stamps` 已入 L1 `_locked-check`、`.PHONY`、help、Process-07 表。
- 实测回绿：`make check-config-stamps` rc=0；`check_config_stamps.py --self-test` PASS（注入 abspath 3 项问题、识别 reconfigure）；`make check-gate-naming` PASS；`make check-module-gates` PASS（4 组件 9 门控）；`sync_node_artifacts.sh --self-test` 35/35 OK；`make check-task-number-refs` PASS（0 hits）。
- 合规：新脚本 `check_config_stamps.py` 无任务号/运行期路径/辩解注释，`--self-test` 存在；`check_config_stamps.py --self-test` 注入 abspath 必红。

提交（仅 commit，不 push）：

- 首个提交（5 个 engineer 文件，不含任务书）：`26bfc61654bcbe33ff06e287f9d4d8f3e32de2c7`

### 第 1 轮 reviewer 验收

时间：2026-12-19 12:25–12:33（中改档 ≤40 min）；worktree 分支 `m24-infra-032`，`git rev-parse HEAD` = `98ada584bd39cccaff2faa768d5a8e266292ae52`，`BASE=git merge-base HEAD master` = `9029972a133a2a0006bfb568e6deb5fe6b0fc998`。变更集（`$BASE..HEAD` ∪ 未提交）6 文件，与完成区「修改文件」逐项一致；提交号 `26bfc61654bcbe33ff06e287f9d4d8f3e32de2c7` 经 `git cat-file -t` 为 commit 且与任务书一致。快照：验收前 `git status --porcelain -uall` 空、`git diff --name-only $BASE..HEAD` 6 文件；验收后（仅本任务书新增本轮记录）逐行对账无漂移。

独立重跑（命令均在任务 worktree 根执行，退出码取被测命令自身）：

- `TMPDIR=<评审临时目录> bash sdd/flow/sync_node_artifacts.sh --self-test` → rc=0，35 项全 OK（含 `success:runtime-libs-ok=4` 与 `ldd-ssh-fail`/`ldd-missing`/`ldd-cmd-fail` 三组反例断言）。首次因评审临时目录未建 `mktemp` rc=1（环境问题），建目录后重跑即绿。
- `python3 sdd/flow/check_config_stamps.py --self-test` → rc=0（good control problems=0；abspath 注入 3 problems，识别 reconfigure）。
- `python3 sdd/flow/check_config_stamps.py` / `make check-config-stamps` → rc=0 / rc=0。
- `make check-module-gates` → rc=0（4 components, 9 gate targets, all defined in Makefile）；`make check-gate-naming` → rc=0（167 top-level targets, 70 L1 prerequisites）。
- `make check-qemu-regressions`（隔离覆盖：`GATE_LOCK=` 评审自有锁、`TEST_ARTIFACTS_DIR=` 评审临时目录、`QEMU_UNIT_LOG=` 评审临时日志）→ rc=0，5 探针全 PASS（gpf 2/2、ptw_oob 2/2、ret_precise 3/3、pi_futex `SUMMARY checks=27 fails=0`、sigframe_ra PASS），耗时 2.4 s。
- `make -k check`（background 留档）→ rc=0，日志尾 `repository checks (L1): PASS`，内含 `check-config-stamps: PASS`；无并发红项。
- 静态门控：`check_knowledge_refs.py` rc=0、`check_dirs.py` PASS、`check_manifests_guard.py` PASS（清单 10/文件 82/sha 36）、`check_task_number_refs.py --check` rc=0（0 hits）、`check_milestone_residue.py --check` rc=0。
- 输入绑定（长跑类前置）：`check-patch-tree --source-state qemu` → rc=0（OK count=1 clean=True）。

独立反例注入（每次 `cp` 备份 + md5 对账还原，未用 git checkout/restore/stash；评审目录 `<review>/preinject.md5` 全 OK 且 `git status` 复位）：

1. Makefile `canonical_path` 改回 `$(abspath $(1))` → `check_config_stamps.py` rc=1（qemu/llvm symlink 拼写重配 + 缺目录戳记非规范）；还原 md5=`24600ecb32e297b4fe466b3c443bf0a6` 复绿 rc=0。
2. `sync_node_artifacts.sh` ldd 探针回退旧 `ssh … ldd | grep || true` → `--self-test` rc=1，`ldd-ssh-fail` 5 断言与 `ldd-cmd-fail` 3 断言 FAIL（预期 nonzero/1 实际 zero/0，`no-OK` 实际 2）；还原 md5=`65cd5e6d6a4cce111f24453098c52e5a` 复绿 rc=0。
3. `QEMU_UNIT_PROBES_USER` 注入不存在探针 `check_pi_futex_missing` → `make check-qemu-regressions` rc=2，FAIL 列表点名该探针且 `workdir kept:` 打印并保留现场目录与合并日志；还原后同覆盖目录复跑 rc=0 PASS 且成功删除工作目录。

约束核验：变更仅 6 文件，无 spec/contracts/hdl/`.manifests.toml` 改动（`git diff $BASE..HEAD --stat` 现场证），无版本号升级；`check-qemu-regressions` 五探针均为真实脚本文件且门控逐个实际执行（console 有 `[probe]` 行与各脚本判据输出），缺二进制路径 ERROR 非零可达；注释/新增文件无任务号与运行期路径（task-number-refs 0 hits）；未 commit/push。F1–F6 自审处置与我方注入结论一致，无新增阻断 finding；文档级小错（评审临时目录首次未建）不影响交付物。判决：**Accepted**（转 `已验证`，由主会话收尾合并）。

### 第 1 轮 architect 交叉复核（/complete 步骤 2.5）

结论：**维持 reviewer Accepted**，无阻断 finding。关键核验（快核，未重跑全量）：

- 变更集：`git diff $BASE..HEAD --stat` 6 文件，与完成区「修改文件」逐项一致；未提交仅本任务书；`git cat-file -t` 确认 `26bfc61654bcbe33ff06e287f9d4d8f3e32de2c7`、`98ada584bd39cccaff2faa768d5a8e266292ae52` 均为 commit。
- #12 ldd 判红：`sync_node_artifacts.sh` 探针回传 ssh 退出码 + 结束标记 `__LDD_RC` + miss 模式，任一非零/缺失/命中 `not found` ⇒ FAIL 且不打印 OK；`--self-test` 35/35 OK，含 `runtime-libs-ok` 与 `ldd-ssh-fail`/`ldd-missing`/`ldd-cmd-fail` 三组反例断言。
- #39 戳记规范化 + L1 门控：`canonical_path`（`realpath -m`）用于 LLVM/QEMU `BUILD_CONFIG`/`STAMP` 与 configure 源路径；`check_config_stamps.py --self-test` PASS（abspath 注入识别 reconfigure + 缺目录戳记非规范），真实树 rc=0；`make check-config-stamps` 在 `_locked-check`（L1）与 `.PHONY`/help。
- 5 探针接入：`check_gpf_fragment`/`check_ptw_oob`/`check_ret_precise`（sys）+ `check_pi_futex`/`check_sigframe_ra`（user）5 脚本均真实存在；`check-qemu-regressions` 在 `GATE_LOCKED_TARGETS`（`gate-locked-rule` 自动 `.PHONY`+锁）、help、`module_gates.toml [component.qemu].gates`、Process-07 表；`make check-gate-naming` rc=0（167/70）、`make check-module-gates` rc=0（4/9）。
- 合规：无 spec/contracts/hdl/补丁越界、无版本号升级；`sdd/flow`/`sdd/process` 不在 `dir_guard_roots`、`.tao/tasks` 为已登记 subdir；`check_manifests_guard` PASS（清单 10/文件 82/sha 36）；`check_task_number_refs --check` PASS（0 hits）。

finding 处置：F1–F6 均已在第 1 轮自审处置并复验，reviewer 注入结论与我方一致；本轮交叉复核无新增 finding。判决：**Accepted**。
