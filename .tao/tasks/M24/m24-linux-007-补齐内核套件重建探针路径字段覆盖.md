# m24-linux-007: 补齐内核套件重建探针路径字段覆盖

**模块**：linux
**项目里程碑**：M24
**依赖**：无（与其它 linux 组件任务串行）
**可并行分片**：否（单探针文件）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-linux-006` reviewer 第 1 轮非阻断 finding R1：`kernel/tests/unit/linux/suite_rebuild_probe.py` 覆盖了 `run_suite.build_kernel()` 输入指纹的多数维度，但对指纹中的路径字段 `source_dir`/`build_dir` 无断言。独立注入「删除 `build_inputs_fingerprint()` 中 `source_dir`/`build_dir` 两个字段」后探针仍 rc=0 `PASS (44/44)`；实现本身含两字段且逻辑正确，仅探针覆盖缺口。

## 目标 / 范围

1. 在 `kernel/tests/unit/linux/suite_rebuild_probe.py` 增加可达断言：路径字段（`source_dir`/`build_dir`）任一变化须触发指纹不匹配/重建，避免两字段被静默删除或忽略。
2. 先复现：删除指纹实现中 `source_dir`/`build_dir` 字段后探针须红；还原后探针回绿（`cp`+md5，禁 git checkout/restore/stash）。
3. 跑 `suite_rebuild_probe.py`（应 ≥ 原 44 项 + 新增）、`check_k6.py --no-build`/`check_k6_interactive.py --no-build` 最小回归按需、相关门控（`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-config-pins`/`make check` 基线红逐行归因）；证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）。
4. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不改 `run_suite.py` 实现语义（除非发现真缺陷且披露）；不升版本号；不 commit/push。

## 验收标准

1. 探针新增路径字段断言可达 FAIL：删除/忽略 `source_dir`/`build_dir` 字段时 probe 红，还原回绿。
2. 探针全绿、原 44 项不回归；变更集仅探针文件+本任务书；门控通过或既有基线红逐行归因。
3. 证据脚本符合可达 FAIL/主工作树拒绝/变更集口径；完成区/审阅记录格式合规。

## 约束

- 允许改：`kernel/tests/unit/linux/suite_rebuild_probe.py`、必要时 `kernel/linux/changelog.md`、本任务书；不改内核实现/其它测试/契约；不升版本号；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则；注释遵循 `AGENTS.md §9`。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh --default` 48/48 rc=0；`run.sh --inject` 56/56 rc=0；主工作树拒绝 rc=2（`run.sh` 的 48/48、56/56 为证据脚本自身断言汇总计数，与探针 57/57 为两套口径）。`suite_rebuild_probe.py` 57/57（新增 13 项：路径字段键/值 + 源/构建目录移动后重建与未变跳过）；分叉点基线旧探针 44/44 全过（计数现场提取，新 57 > 44）。门控 `check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_config_pins` rc=0；`make -k check` rc=2，红项 4 项：`check-cfx-aliases`/`check-isa-coverage`（分支基线 0f003ab24 落后 master，master 上已由 infra-026 修复 rc=0）、`check-milestones-fresh`（并发任务 m24-infra-027）、`check-temp-dirs`（并发任务临时目录超龄），均属基线/并发红、本任务 0 命中。`check_k6`/`check_k6_interactive --no-build` 未跑（仅改探针，未改运行期与构建产物，按需略过）。
**修改文件**：`kernel/tests/unit/linux/suite_rebuild_probe.py`、本任务书。
**验收结果**：
- 新探针输出 `suite_rebuild_probe: PASS (57/57)`；旧探针分叉点基线输出 `PASS (44/44)`，无回归。
- 注入（独立 phase 目录，`cp`+md5 还原，禁 git checkout/restore/stash）：删两字段 → `FAIL (52/57)`（`fingerprint build_inputs has path fields`/`source_dir value`/`build_dir value`/`source path change rebuilds`/`build path change rebuilds`）；仅删 `source_dir` → `FAIL (54/57)`；仅删 `build_dir` → `FAIL (54/57)`；三次还原 md5 一致、`run_suite.py` 无 diff，探针回绿 57/57。
- 变更集 = 未提交 ∪ `$BASE..HEAD` 恰 2 文件，与「修改文件」一致；私有源树 clean；未写共享源/构建/安装根；未升版本号；未 commit/push。
**新发现/坑**：① 探针内局部函数 `build` 遮蔽同名路径变量，路径变量改名 `build_dir` 解决。② 路径字段行为断言用「移动源/构建目录 + 更新 `DADAO_LINUX_SOURCE`/`DADAO_LINUX_BUILD` + 同步 `run_suite.VMLINUX`」，内容不变仅路径变，可精确抓字段被删或仅一侧缺失。③ 证据脚本内以主工作树重入 `run.sh --default` 可实测拒绝 rc=2 且不写产物。
**遗留问题**：无未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`suite_rebuild_probe.py` 新增路径字段断言、注入可达 FAIL、动态基线计数与基线不回归、证据脚本独立 phase/主工作树拒绝/变更集口径、注释与出处。

- 逻辑正确性：直接断言 `input_fingerprint.build_inputs` 含 `source_dir`/`build_dir` 且值等于实际解析路径；移动源目录后指纹须变并重建、未变跳过；移动构建目录（同步 `run_suite.VMLINUX`）同理；两项相互独立，单项删除均可达 FAIL。
- 设计与惯例：未改 `run_suite.py` 实现、未改函数签名、未引入依赖；路径变量改名避免与 `build()` 遮蔽；探针隔离临时目录不写共享树。
- 注释/出处：docstring 仅补路径字段触发重建的事实；无任务号/日期/人名/辩解句；`check_task_number_refs --check` rc=0。
- 防造假：修复前复现删两字段旧探针仍 44/44；新增后删两字段红 52/57、单字段各 54/57；`cp`+md5 还原三次均回绿；基线旧探针计数由分叉点文件现场执行提取；证据脚本无 `tee` 吞退出码。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 新增断言引用路径变量被局部函数 `build` 遮蔽（AttributeError rc=1） | ✅已修 | 路径变量改名 `build_dir`，相关引用同步 | 探针 57/57；default 48/48 |
| F2 `input_fingerprint`/`build_inputs` 非 dict 时 `.get` 会抛异常而非报 FAIL | ✅已修 | 取值前加 `isinstance(..., dict)` 守卫 | 探针 57/57；注入 rc=1 报 FAIL |

**判决**：finding 全部已修；无未修 finding，状态置「待验收」。

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（状态 `待验收`，reviewer 尚未验收，按规则用 `WIP:` 前缀）。

**文件集对账**：变更集（未提交 ∪ `$BASE..HEAD`）恰 2 文件——`kernel/tests/unit/linux/suite_rebuild_probe.py`、本任务书，与完成区「修改文件」逐项一致；无多提/漏提/越界（未改 `run_suite.py`、内核实现、契约）；无版本号变更。探针新增断言非恒真（键存在/值相等/路径移动触发重建+未变跳过，双侧可 FAIL）；注释符合 §9（仅事实，无任务号/日期/人名/辩解句）。门控 `check_manifests_guard` rc=0（`kernel/.manifests.toml` metadata-only、0 文件登记，探针路径不受管）；`check_task_number_refs --check` rc=0。

**提交**：首个提交 `git rev-parse HEAD` → `a3ff8f4d6e55cdc06d6b100fadcebd2e134e2d33`。

### 第 1 轮 reviewer 验收

**档位**：小改（复核 ≤20 min）。**判决**：Accepted。

**重跑记录**（均在任务 worktree 仓库根内执行，真实命令/退出码）：

- 独立重跑探针：`env -u DADAO_LINUX_SOURCE -u DADAO_LINUX_BUILD python3 kernel/tests/unit/linux/suite_rebuild_probe.py` → `suite_rebuild_probe: PASS (57/57)` rc=0（多次复跑一致）。
- 分叉点基线旧探针（`git show 0f003ab24:...` 于独立 worktree 实跑）→ `PASS (44/44)` rc=0。
- 运行期证据脚本：仓库根执行运行期证据目录内的 `run.sh --default` → `SUMMARY: PASS=48 FAIL=0` rc=0；`--inject` → `SUMMARY: PASS=56 FAIL=0` rc=0（注入段独立 phase 目录，非复用默认段）。
- 主工作树拒绝：在主工作树执行 `bash run.sh --default` → rc=2，输出 `refusing to run in the main worktree`。
- 门控（任务树内实跑）：`make -s check-knowledge-refs` rc=0、`make -s check-dirs` rc=0、`make -s check-config-pins` rc=0、`check_manifests_guard.py` rc=0、`check_task_number_refs.py --check` rc=0、`check_milestone_residue.py --check` rc=0。
- `make -k check`（任务树）rc=2，红项 4 项：`check-cfx-aliases`、`check-isa-coverage`、`check-milestones-fresh`、`check-temp-dirs`；主工作树同命令 rc=0（现场基线）。
- R1 复现（独立目录，非工程师注入点）：旧探针 + 删 `source_dir`/`build_dir` 两字段 → 仍 `PASS (44/44)` rc=0（R1 成立）；新探针 + 同注入 → `FAIL (52/57)` rc=1（`fingerprint build_inputs has path fields`/`source_dir value`/`build_dir value`/`source path change rebuilds`/`build path change rebuilds` 五项），还原 `cp`+md5 后 `PASS (57/57)` rc=0。

**独立反例注入（4 次，均 `cp`+md5 还原，禁 git checkout/restore/stash）**：

1. `run_suite.py` 删 `source_dir`/`build_dir` 两字段 → 探针 `FAIL (52/57)` rc=1；还原 md5 `aaa9d2808ac1856a26efc76050e6dfcd` 一致 → `PASS (57/57)`。
2. `run_suite.py` 令 `source_tree` 指纹恒返回 `"ignored"` → 探针红（`tracked worktree change rebuilds`/`new commit rebuilds`/`untracked source addition rebuilds`/`untracked source removal rebuilds` 四项 FAIL）rc=1；还原 md5 一致 → `PASS (57/57)`。
3. 探针 `source_dir value` 断言比较目标改为 `build_dir` → 探针红（`fingerprint source_dir value` FAIL）rc=1；还原 md5 `dd839bca4fde6b1ecfe1f8e335f37f53` 一致 → `PASS (57/57)`。
4. `run_suite.py` 令 `build_dir` 指纹恒返回 `"__frozen__"` → 探针红（`fingerprint build_dir value`/`build path change rebuilds` 两项 FAIL）rc=1；还原 md5 一致 → `PASS (57/57)`。

**约束核验**：

- 变更集（未提交 ∪ `$BASE..HEAD`，`BASE=0f003ab24`）恰 2 文件——`kernel/tests/unit/linux/suite_rebuild_probe.py`、本任务书，与完成区「修改文件」逐项一致；`git status --porcelain -uall` 为空（rc=0）。
- 未改 `run_suite.py`（md5 与提交一致）、内核实现、其它测试、契约；无版本号变更（`sdd/spec`、`sdd/contracts`、`.manifests.toml` 无 diff）；未 commit/push（HEAD `279dee90bdc3d6029616c8154c4b4dafb748a1cf`，`a3ff8f4d6…` 与 `279dee90b…` 均 `git cat-file -t` = `commit`）。
- 探针新增断言非恒真：键存在/值相等/路径移动触发重建/未变跳过均可达 FAIL（4 次独立注入实证）；行为不弱化原 44 项（44 项全过，57 > 44）。
- 注释纪律：新增代码无注释；docstring 仅补「路径变更触发重建」事实；`check_task_number_refs --check` rc=0（变更集 0 命中）。
- 无运行期/宿主路径：任务书与探针均无 `.work/`、`.dadao/`、`/tmp/`、`/home/`、`/mnt/` 引用（`grep` 0 命中）；探针仅经 `DADAO_LINUX_SOURCE`/`DADAO_LINUX_BUILD` 环境变量与临时目录派生路径。
- 证据脚本：变更集口径正确（`BASE=$(git merge-base HEAD master)` ∪ 未提交）；注入段用独立 phase 目录（与默认段分离，未复用），主工作树拒绝 rc=2 实测通过。

**非阻断 finding（文档级，architect 收尾改）**：

- F1 完成区「`run.sh --default` 48/48 rc=0」的 `48` 是 `run.sh` 自身断言计数（现场重跑 `SUMMARY: PASS=48 FAIL=0`），与「探针 57/57」是两套计数，完成区表述未区分口径，建议补一句说明（数字非验收判据，不影响门控）。
- F2 完成区「`make check` rc=2，红项 `check-cfx-aliases`/`check-isa-coverage` 与分叉点基线逐行 diff 为空」——现场重跑时本任务树 `make -k check` 红项为 4 项（另含 `check-milestones-fresh`、`check-temp-dirs`），均属基线/并发任务（`m24-infra-027` 台账缺行、另有 2 个非本任务临时目录超龄；cfx/isa 为分支落后 master 的基线红项，master 上 rc=0），与本任务 2 文件无关；建议完成区补全 4 项归因，避免下轮复核误判。

**结论**：快检查全量重跑通过；独立注入 4 次全部「红→还原→回绿」；证据脚本合规；约束无违反。**Accepted**，主会话可置「已验证」。

### 交叉复核（architect `/complete` 步骤 2.5）

**判决**：复核确认 reviewer Accepted 成立，维持 Accepted；无阻断项。

**关键核验**（独立于 reviewer 现场重跑，均在任务 worktree 仓库根）：
- 独立重跑探针 `env -u DADAO_LINUX_SOURCE -u DADAO_LINUX_BUILD -u SUITERB_TMP python3 kernel/tests/unit/linux/suite_rebuild_probe.py` → `suite_rebuild_probe: PASS (57/57)` rc=0；新增 13 项 = 3 键/值断言 + 源/构建路径各「移动重建(2)+未变跳过(3)」，与完成区一致。
- `run_suite.py` 与 `master`/`HEAD` 逐字节一致（md5 `aaa9d2808ac1856a26efc76050e6dfcd`），未改实现语义；`build_inputs_fingerprint()` 确含 `source_dir`/`build_dir` 字段。
- 变更集（`$BASE..HEAD` ∪ 未提交，`BASE=0f003ab24`）恰 2 文件，与「修改文件」一致；无版本号/契约 diff；探针代码 0 任务号命中；完成区 10 行 ≤30；无运行期/宿主路径；`kernel/.manifests.toml` 仅登记 linux/ltp 源基线，探针路径不受管。
- 新断言非恒真，注入算术自洽：删两字段 5 项 FAIL（52/57）、单删 source_dir/build_dir 各 3 项 FAIL（54/57），与 reviewer 4 次独立注入一致；R1 旧探针 44/44 无路径断言、diff 仅增 13 项相符。

**F1/F2 处置（6.5 最小修正，仅文档表述/归因，不改实现/测试/数字事实）**：
- F1：完成区补注「`run.sh` 48/48、56/56 为证据脚本自身断言汇总计数，与探针 57/57 为两套口径」。
- F2：完成区 `make check` 红项补全为 4 项并归因（cfx/isa 为分支基线落后 master、master 上已由 infra-026 修复；`check-milestones-fresh` 为并发 m24-infra-027；`check-temp-dirs` 为并发任务临时目录超龄），本任务 0 命中。
