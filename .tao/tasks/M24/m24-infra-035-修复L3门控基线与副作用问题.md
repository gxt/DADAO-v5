# m24-infra-035: 修复 L3 门控基线与 install-host 副作用问题

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-034` L3 结果/分诊；`m24-infra-034` 先合入（共享源/节点当前状态）
**可并行分片**：否（共享 `tdd/tools/l3_run.py`、manifest/门控）
**预估**：2–4 h
**档位**：中改（≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-infra-034` L3 `make check-full` 首次 rc=2：8 主机 preflight 报 `code tree tools None != controller None` / `DRIFT 8/8` / `REFUSED before dispatch`——根因 `tdd/tools/l3_run.py` 的 `CODE_PATHS = ("tdd", "tools", "Makefile")` 仍含 M23 已删除的根 `tools/`（当前根已无该目录）。加 `--allow-host-drift` 重跑（报告 `20261219T172731Z`）rc=1：8 主机 415 用例全绿 wall 857.7s，21 成员 19 绿；红项为 `unit/full`（check-lit 225/226 既有基线 `data-directive-unique-set.s`）、`tset/m6-integration`（ir-lli manifest 13 个未归类 CodeGen `.ll`）、以及 `balance_status=fail`（ratio 3.65>2.0，server207/208 单核较慢）。另 L3 触发 `install-host` 重装导致 clang ctime 改变、共享内核构建树变动，需重编 picolibc 与 `linux-defconfig`/`linux-vmlinux` 恢复（生产风险）。

## 目标 / 范围

1. 修复 `tdd/tools/l3_run.py`：
   - `CODE_PATHS` 移除已删除根 `tools/`，同步更新 self-test/预检（保留对真实代码树漂移的检测，不弱化 preflight）；根工具若在 subdir 下按现行真源路径处理。
   - 处理 `tset/m6-integration` 的 ir-lli manifest 13 个未归类 CodeGen `.ll`：按现行语料分类/清单真源补齐/归类（不弱化校验；若需更新 manifest/文档，明确落点并门控）。
   - 处理 `balance_status` ratio 3.65>2.0：核实 server207/208 单核计划权重/负载口径（是调度器/权重问题或基线阈值问题），在保持负载均衡语义前提下修正或按真实数据校正，须有证据与测试（不得简单放宽掩盖失衡）。
   - 消除/明确 L3 `install-host` 对共享 ctime/内核构建树的副作用：要么 L3 不重装共享安装根（使用隔离/只读方式），要么在 L3 后自动恢复/重编受影响下游；不能留下 freshness/内核构建树漂移；说明理由。
2. 验证：`tdd/tools/l3_run.py` self-test/单测；定向运行 L3 预检/模块成员（不必重跑完整 857s 除非已修复需验证；可先 `--allow-host-drift` 或目标成员抽测）；`make check` L1、L2 `check-modules`（确保无副作用）；freshness（picolibc/busybox/initramfs/kernel 标记/musl/builtins）后服务状态检查；证据脚本 `run.sh` 落运行期证据目录内（默认+注入≥2路：回退 CODE_PATHS/manifest/balance/副作用处理→检查 FAIL→`cp`+md5 还原回绿；主树拒绝 rc=2、变更集口径）；完成区≤30行、无运行期/宿主路径；第1轮自审写任务书；`**状态**`改`待验收`；不 commit/push；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 验收标准

1. `make check-full` 默认预检无 `tools` 漂移/REFUSED；`tset/m6-integration` 13 `.ll` 归类正确；`balance_status` 按真实计划/权重通过或有据校正；`unit/full` 仅既有 check-lit 基线（或同口径）不再扩大；`install-host` 副作用不再遗留共享树/freshness 漂移。
2. 自测/门控/证据合规（默认+注入+主树拒绝 rc=2）；无越界/版本/spec/contracts改动；完成区/自审合规。

## 约束

- 允许改：本任务书、`tdd/tools/l3_run.py` 及必要相关工具/测试/manifest 文档、`toolchain/tests/unit/llvm/ir-lli/manifest.yaml`（若归类落点）、`Makefile`（如 L3 入口必要）运行期证据/日志；不改组件源码/补丁/spec/contracts/版本；不 commit/push；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 待裁定

- `unit/full` 的既有 check-lit 基线 `data-directive-unique-set.s`（225/226，本任务前即红）：本任务未改该 lit 用例，保持既有基线不扩大；是否单独修/归档由用户裁定。
- `balance_status` 阈值口径：`BALANCE_FAIL=2.0` 未放宽（自测断言阈值与 3.65 仍 fail）；修复后 8 主机纸面计划 ratio≈1.00，但旧实测 3.65 叠加单例表实测偏差（文档记录 −61%…+61%，最大/最小可达 4.1×）与异质单核速度，建议由 `m24-infra-036` 实测复核后再定是否按有据口径校正阈值，本任务不擅自放宽。

## 完成区

**测试结果**：`l3_run --self-test` 58/58 PASS；`install_stage --self-test` PASS；`diff_ir_lli` 20/20 include PASS（on-disk=122 include=20 exclude=102 unclassified=0 overlap=0 missing=0）；8 主机计划纸面 ratio=1.00 且全员有活；`make install-host` rc=0 且 clang/lld/llvm 工具/builtins/picolibc stamp/kernel 树 stat 全不变；freshness（picolibc/busybox/initramfs/vmlinux/musl/builtins）PASS；L2 `check-modules` rc=0（wall 43.6s ≤ 300s）；L1 `make check` rc=0（rebase 后 green；rebase 前旧基线 rc=2 仅 `check-milestones-fresh`，因分支台账落后 master，rebase 后消失）；运行期证据脚本默认+注入 38/0 PASS。
**修改文件**：`tdd/tools/l3_run.py`；`Makefile`；`sdd/flow/install_stage.py`（新增）；`toolchain/tests/unit/llvm/ir-lli/manifest.yaml`；`tdd/README.md`；`tdd/INVENTORY.md`；本任务书。
**验收结果**：`CODE_PATHS=("tdd","sdd","firmware","Makefile")`，本地 preflight 四树皆非空且 compare 一致；13 个新 CodeGen `.ll` 全部归为 `no-value-entry`（结构闭合 0 未归类）；缺失 class `ssh64`/`ssh16` 改按实测 `ssh40` 节点列定价且调度权重按单核罚因子 1.41 缩放（runner `--jobs` 仍为核数×3/4）；`build-builtins` 内容身份一致即跳过，L3 linux 成员后自动恢复默认 defconfig/vmlinux；`install_stage` 同内容同权限不重写（保 inode/ctime）。
**新发现/坑**：① L3 CODE_PATHS 残留已删根 `tools` 使 preflight 8/8 误报；② `cost-model-cases.node.yaml` 缺 `ssh64`/`ssh16` 时旧逻辑回落 local64 控制器列，叠加 weight 未计单核速度，把慢节点排成瓶颈；③ `install-host` 无条件 `cp -aL`+rename 改 ctime，`build-builtins` 每次清空重编导致 picolibc stamp 失效；④ L3 linux K 门控会改写共享内核树配置切片，需自动恢复；⑤ ir-lli 文档计数滞后（19/72→20/102），已同步。
**遗留问题**：check-lit 既有基线 `data-directive-unique-set.s`（225/226）按待裁定保留；`balance_status` 实测复跑与阈值口径交 `m24-infra-036`/用户裁定。

## 审阅记录

### 第 1 轮 engineer 自审

**自审范围**：`tdd/tools/l3_run.py`、`Makefile`、`sdd/flow/install_stage.py`、`toolchain/tests/unit/llvm/ir-lli/manifest.yaml`、`tdd/README.md`、`tdd/INVENTORY.md`。
**审查结论**：逐行核查 CODE_PATHS/class 派生/权重/`balance_verdict`/manifest 闭合/`install_stage` 幂等/`run_monolithic` 恢复；每条自测均有可达 FAIL 路径（含注入反例）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 非 ssh 未知 class 误套单核罚因子 | ✅已修 | `host_class_factors` 限定 `cls.startswith("ssh")` 才乘 1.41，local40 等保持 1.0 | `l3_run --self-test` 58/58 PASS |
| F2 缺省 class 用 ssh40 未乘罚因子会低估 server arch 成本 | ⏸按口径保留 | 取证发现 ssh40 表 chipyard 高估约 3×，再×1.41 会让慢节点只剩单格；改为 arch 用 ssh40 列、单核罚因子进 inst 调度权重，纸面 ratio 1.00 且分布均衡 | 计划 ratio=1.00；实测残差记待裁定交 036 |
| F3 `install_host` 即使相同内容仍改 ctime | ✅已修 | 新增内容身份（ELF build-id/兜底 sha256）感知 `install_stage.py`，Makefile 原子安装/目录/lit/README 改经其跳过相同项；`build-builtins` 复用 freshness 绿灯跳过 | `make install-host` 前后 stat diff 为空；log 含 `install_stage: unchanged`+`build-builtins: up to date` |
| F4 L3 linux K 门控遗留共享内核树配置切片 | ✅已修 | `run_monolithic` 在含 linux 成员时以默认 defconfig+vmlinux 恢复并落恢复日志，失败计入 errors | 自测新增检查 PASS；freshness PASS |
| F5 manifest 13 个未归类 `.ll` | ✅已修 | 全部登记 `exclude(no-value-entry)` 并同步文档计数 20/102 | `diff_ir_lli` PASS 20/20，unclassified=0 |

**未修项**：无（F2 为阈值/口径待裁定项，已在「待裁定」记录，不擅自放宽）。

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（reviewer 尚未验收，`**状态**`=待验收）。
**提交**：engineer 7 文件提交号 `814f5cdc6cd35f96b27d8088bc02fdf2b2b725fb`（rebase 前）；rebase 到 master `4fbcbae6e` 后实现提交为 `400d6dd92`、本审核记录提交为 `176390943`（HEAD）。

**文件集对账**：显式 staging 7 文件与完成区「修改文件」及任务范围逐项一致，无漏提/多提/越界。
- `tdd/tools/l3_run.py`、`Makefile`、`sdd/flow/install_stage.py`（新增）、`toolchain/tests/unit/llvm/ir-lli/manifest.yaml`、`tdd/README.md`、`tdd/INVENTORY.md`、本任务书。
- 受管目录：`sdd/flow` 无 `.manifests.toml`（`dir_guard_roots` 仅 `sdd/spec`），新增文件无需登记；`check-manifests-guard` PASS（清单 10/受检 10/文件 83/sha256 37）。

**关键核验**（均 PASS）：
- `CODE_PATHS=("tdd","sdd","firmware","Makefile")` 四路径仓库内皆存在；`l3_run --self-test` 58/58 PASS。
- ir-lli manifest：13 个 `.ll` 为 `llc|FileCheck` 结构测试（无 `@main` 值通道，逐文件核 RUN 行），归 `exclude(no-value-entry)` 正确不弱化；`structural_check` 现场 on-disk=122 include=20 exclude=102 unclassified=0 overlap=0 missing=0。
- balance：`BALANCE_WARN=1.20`/`BALANCE_FAIL=2.0` 未放宽；`_sched_weight=weight/factor` 只作用于 `inst`（`_job_wall` 除数），arch 走 ssh40 实测列（自测 server=9.79=ics≠local 6.47）；`balance_verdict` 自测断言 3.65 仍 fail。F2 口径待裁定交 m24-infra-036。
- `install_stage.py`：内容身份（ELF build-id/兜底 sha256）+ 原子 `os.replace` + 同内容同权限不重写（保 inode/ctime），`copy2` 解引用符号链接、目录忽略 `__pycache__`；`--self-test` PASS（10 项含注入反例）。
- `build-builtins` freshness 绿灯跳过重建；`run_monolithic` 含 linux 成员后按默认 defconfig+vmlinux 恢复且失败计入 errors；均自测覆盖。
- 无 `sdd/spec/`/`sdd/contracts/`/`sdd/data/`/组件源码/补丁/测试期望弱化；无任务号进代码（`check_task_number_refs` PASS）。

**基线红记录**：`check-milestones-fresh` FAIL 3 项 = 分支旧基线（`d065ce296`）台账落后 master（`4fbcbae6e`）：A1 m24-infra-035 册=待验收 vs 表=待开始、R1 m24-infra-035/m24-testcases-019 有 worktree 但台账在待开始。系派单→验收间台账未由主会话更新所致，非本任务引入；待主会话 rebase 后更新台账消失。

### 第 1 轮 reviewer 验收

**档位**：中改（≤40 min）；独立复核，未 commit/push。
**变更集**：`BASE=4fbcbae6e`；`BASE..HEAD` 2 提交（`400d6dd92` 实现、`176390943` 审核记录）共 7 文件，与完成区一致；验收前后工作区干净、目标文件 md5 一致，安装根 clang/lld/llvm-mc/llvm-objcopy/qemu/llvm-lit、picolibc stamp、kernel .config/vmlinux stat 一致。
**重跑记录**：
- `python3 tdd/tools/l3_run.py --self-test` ⇒ rc=0，`PASS (58/58)`。
- `python3 sdd/flow/install_stage.py --self-test` ⇒ rc=0，`PASS`（9 项）。
- `python3 tdd/tools/diff_ir_lli.py` ⇒ rc=0，`structural: on-disk=122 include=20 exclude=102 unclassified=0 overlap=0 missing=0`；`hits: 20/20 compared`；`diff_ir_lli: PASS`。
- 运行期证据目录内 `check_balance.py` ⇒ rc=0，`check_balance: PASS`（8 主机 ratio=1.003 全员有活；warn=1.2 fail=2.0；3.65 仍 fail）。
- 运行期证据目录内 `run.sh --default` ⇒ rc=0，`SUMMARY: PASS=19 FAIL=0`（主工作树拒绝 rc=2、install-host rc=0 且 stat 不变、freshness PASS、check-modules rc=0、L1 green、变更集 7 文件）；`run.sh --inject` ⇒ rc=0，`SUMMARY: PASS=19 FAIL=0`（4 路注入 red→还原 md5→green）。
- 主工作树执行 `run.sh --default` ⇒ rc=2，`refusing to run in the main worktree`。
- `check_milestones_fresh.py` rc=0 `结果: PASS`；`check_manifests_guard` PASS；`check_task_number_refs` 0 hits。
**独立注入**（非 engineer 4 路）：① `install_stage` 同内容分支改 False ⇒ `--self-test` rc=1 `identical content ...` FAIL；cp+md5 还原后 rc=0 PASS。② `run_monolithic` 恢复条件改 False ⇒ `l3_run --self-test` rc=1 `linux monolithic member restores...` FAIL；cp+md5 还原后 rc=0 58/58 PASS。
**约束核验**：CODE_PATHS 四树存在且 compare 一致（未弱化）；13 个 `.ll` 逐文件核 RUN 均为 llc|FileCheck、无 `@main`，归 `no-value-entry` 不弱化，闭合 0 未归类；balance 阈值未放宽、1.41 只进 inst 调度权重（runner --jobs 48/30），F2 口径已记待裁定交 036；install_stage 内容身份/原子替换/同内容同权限跳过/`__pycache__` 排除/自测反例成立；build-builtins 绿跳过、linux 恢复 defconfig+vmlinux 且失败计入 errors；无 spec/contracts/data/组件源码/补丁/测试期望改动；无任务号进代码；受管清单无需登记。
**finding**：F-R1（文档级）完成区 L1 `rc=2` 为 rebase 前旧结果，本树实跑 `make -k check` rc=0、L1 green，请收尾改措辞。F-R2（文档级）architect 记录 `814f5cdc6…` 为 rebase 前提交号，当前实现提交为 `400d6dd92`（HEAD `176390943`）。F-R3 manifest 新注释尾注 `(lessons)` 指向已退役 lessons.md，建议删词。F-R4（非阻断）`install_stage` 自测临时根为 opencode 根直接子目录，非任务号子目录（与 writer_guard/gate_lock 先例一致），建议后续收口。F-R5（非阻断）`install_stdin` 只比较执行位，非执行权限差异不修正（README 644 不受影响，旧 `>` 路径同样不修）。
**判决**：Accepted。快检查全量重跑、证据默认/注入与主树拒绝、独立注入均通过，无阻断 finding；F-R1/F-R2/F-R3 为文档级小错按 §6.5 由 architect 收尾修正，F-R4/F-R5 登记留痕。

### 第 1 轮 architect 交叉复核（/complete 步骤 2.5）

**复核判决**：Accepted 成立，无遗漏关键验收项、无约束违反、无过严过松。`git diff --name-status master...HEAD` 7 文件与完成区一致（`BASE=4fbcbae6e`，`merge-base HEAD master` = `4fbcbae6e`，分支已达 master）。
**交叉核验**（快核，未重跑全量 L3）：`l3_run --self-test` 58/58 PASS；`install_stage --self-test` PASS；`diff_ir_lli` 结构闭合 on-disk=122 include=20 exclude=102 unclassified=0 overlap=0 missing=0（改后重跑）；`CODE_PATHS=("tdd","sdd","firmware","Makefile")`、`BALANCE_WARN=1.20`/`BALANCE_FAIL=2.0`、`SSH_SINGLE_CORE_PENALTY=1.41` 常量未放宽。

**rebase 后提交号口径**：rebase 前 architect 提交 `814f5cdc6`/`6b46aab2b` → rebase 到 master `4fbcbae6e` 后为 `400d6dd92c4d6c11803324ad1f2db8967ba40dbf`（实现 7 文件）、`176390943e685e20ad1e2cad2955daca5817e20b`（审核记录，HEAD）。

**finding 处置**：
- F-R1 ✅已修：完成区 L1 措辞改为 rebase 后 rc=0（遗留问题删去已消失的基线红条目）。
- F-R2 ✅已修：architect 提交行注明 rebase 前/后提交号口径。
- F-R3 ✅已修：删 manifest 新增注释尾注 `(lessons)`（仅删本任务新增处，不动既有注释），重跑 `diff_ir_lli` 结构闭合 0 错误。
- F-R4 登记不阻断：`install_stage` 自测临时根为 opencode 根直接子目录（与 `writer_guard`/`gate_lock` 先例一致），后续收口，非本任务阻断。
- F-R5 登记不阻断：`install_stdin` 只比较执行位、非执行权限差异不修正（README 644 不受影响，旧 `>` 路径同口径），非阻断。

**文件集对账**：本提交 staging = 任务书 + `toolchain/tests/unit/llvm/ir-lli/manifest.yaml`（F-R3 删词）；与 reviewer 变更集 7 文件叠加后仍闭合，无越界。
