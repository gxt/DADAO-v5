# m24-infra-028: 将 syscall ABI 门控脚本移至 sdd/tools

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（单脚本移动+引用更新）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户裁定（2026-12-19）：
1. `sim/tools/qemu/check_syscall_abi.py` 是跨组件 syscall ABI 漂移门控（L1 `make check-syscall-abi`），检查 musl/QEMU/gem5/内核五载体参数银行表与内核宽度常量，不属于 QEMU 组件工具，应移动到 `sdd/tools/check_syscall_abi.py`。
2. `m24-qemu-005` #66「缺 live Linux 源且补丁也缺」的退出语义保持现状 **rc=2**（清晰报错、不裸 Traceback）；`discussing.md` 中该待裁项按裁定移除（本任务书留裁定记录）。

移动注意：脚本以 `Path(__file__).resolve().parents[N]` 计算仓库根（原 `sim/tools/qemu/` 为 `parents[3]`，移到 `sdd/tools/` 后应为 `parents[2]`）；测试 `sim/tests/unit/qemu/check_syscall_abi_missing.py` 构建临时仓库根时把脚本复制到旧路径，必须同步改为新路径，否则临时根解析错位。

## 目标 / 范围

1. 移动 `sim/tools/qemu/check_syscall_abi.py` → `sdd/tools/check_syscall_abi.py`（删除旧文件；保持检查语义/输出/退出码零变化：live→patch→双缺 rc=2，三条路径不变）；只修正脚本内仓库根 `parents` 层级，不改检查逻辑/文案。
2. 更新活引用（不得改写历史归档/已合并任务书）：
   - `Makefile` 的 `check-syscall-abi` 目标指向 `sdd/tools/check_syscall_abi.py`；
   - `sim/tests/unit/qemu/check_syscall_abi_missing.py` 的 `SCRIPT` 与临时根复制/执行路径改为 `sdd/tools/check_syscall_abi.py`（保留三例行为：补丁退路 rc=0、双缺 rc=2）；
   - `sdd/process/Process-07-门控分层规范.md` 中该门控的脚本路径/行号引用更新；
   - `kernel/tests/unit/linux/k5_syscall_probe.py` 文档字符串中的脚本路径引用更新（仅注释文字，不改逻辑）；
   - 扫描全仓确认无其它当前活引用（`.tao/archive/**`、已合并任务书、`sim/qemu/changelog.md` 历史条目等历史文本不改写，并在完成区说明）。
3. 验证：
   - 新旧路径：旧 `sim/tools/qemu/check_syscall_abi.py` 已不存在；
   - `python3 sdd/tools/check_syscall_abi.py` 从仓库根与从其它 cwd 均 rc=0（86/86 或现计数）；
   - `make check-syscall-abi` rc=0；
   - `python3 sim/tests/unit/qemu/check_syscall_abi_missing.py` rc=0（双例 PASS）；
   - 证据脚本落运行期证据目录内 `run.sh`（默认+注入：如篡改 `sdd/tools/check_syscall_abi.py` 或 Makefile 路径→门控红→`cp`+md5 还原回绿；主工作树拒绝 rc=2；变更集口径）；
   - 门控：`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-index-blobs`/`make check`（既有基线红逐行归因）。
4. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释遵循 `AGENTS.md §9`。

## 验收标准

1. 脚本位于 `sdd/tools/check_syscall_abi.py`，旧路径删除；从仓库根和外部 cwd 执行均通过；`make check-syscall-abi` 与测试脚本 rc=0；#66 双缺路径仍 rc=2。
2. 活引用全部更新且无残留断链；无 spec/contracts/组件实现/版本号变更；门控通过或既有基线红逐行归因；证据脚本默认+注入可达 FAIL、主工作树拒绝 rc=2、变更集仅声明文件。
3. 完成区/审阅记录格式合规。

## 约束

- 允许改：移动 `sim/tools/qemu/check_syscall_abi.py` → `sdd/tools/check_syscall_abi.py`、`Makefile`、`sim/tests/unit/qemu/check_syscall_abi_missing.py`、`sdd/process/Process-07-门控分层规范.md`、`kernel/tests/unit/linux/k5_syscall_probe.py`（仅路径字符串）、本任务书、`.tao/knowledge/discussing.md`（仅删除已裁定的 #66 项，由主会话派单时已处理）；不改组件补丁/spec/contracts/版本号；不 commit/push。

## 完成区

**测试结果**：`sdd/tools/check_syscall_abi.py` 仓库根/外部 cwd 均 86/86 rc=0；`make check-syscall-abi` rc=0；`sim/tests/unit/qemu/check_syscall_abi_missing.py` rc=0（case1 补丁退路 rc=0 patch_origin=True；case2 双缺 rc=2 clear_error=True 无 Traceback）。运行期证据目录内的 `run.sh` 默认阶段全 PASS、注入阶段 11/11 PASS（脚本 `parents` 与 Makefile 路径篡改→门控红→`cp`+md5 还原回绿）；主工作树执行证据脚本拒绝 rc=2。L1 静态门控 `check_dirs`/`check_manifests_guard`/`check_knowledge_refs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_index_blobs` 均 rc=0。
**修改文件**：移动 `sim/tools/qemu/check_syscall_abi.py` → `sdd/tools/check_syscall_abi.py`（旧路径已删；仅 `parents[3]`→`parents[2]`）；`Makefile`；`sim/tests/unit/qemu/check_syscall_abi_missing.py`；`sdd/process/Process-07-门控分层规范.md`；`kernel/tests/unit/linux/k5_syscall_probe.py`（仅 docstring 路径）；本任务书。未改历史文本：`.tao/archive/**`、已合并任务书、`*/changelog.md`、组件补丁内 `tools/qemu/check_syscall_abi.py` 历史注释。
**验收结果**：`make check` rc=2，唯一红 = `check-temp-dirs` 5 项陈旧非活动目录，与 master 基线输出逐行相同（diff rc=0，非本任务引入）；make 在该成员停止，后续 `make check-private-dirs`、`check_issues.py`、`compileall` 另跑均 rc=0，其余 L1 成员全部 PASS。
**新发现/坑**：① `check_syscall_abi_missing.py` 临时根结构随脚本迁到 `sdd/tools`，`SCRIPT`/复制/执行 3 处必须同步，否则临时根 `ROOT` 错位。② `make check` 受共享 gate.lock 串行化，并发私有构建持有者会让 L1 长时间等待；等待日志已保留，锁释放后重跑即完成。
**遗留问题**：`make check` 唯一基线红 `check-temp-dirs`（5 个非本任务的陈旧临时目录，门控只报告不删，待主会话收尾清理）；未 commit/push。

## 审阅记录

### 第 1 轮 engineer 自审

- 改动逐行审查：`sdd/tools/check_syscall_abi.py` 仅 `ROOT = ...parents[2]` 一行（[0]=tools、[1]=sdd、[2]=仓库根），检查逻辑/输出/退出码零改动；`Makefile` 仅目标路径；测试脚本 3 处路径（`SCRIPT`、`make_root` 建目录与复制、`run_case`）与新位置一致，`sdd/contracts` 与 `sdd/tools` 各自建目录；`Process-07` 路径引用行号仍 6-40；`k5_syscall_probe.py` 仅 docstring 路径字符串。
- 活引用扫描：排除 `.tao/archive`、任务书、`changelog.md` 与组件补丁后旧路径 0 处；组件补丁历史注释按约束保留；无 spec/contracts/版本号/组件实现改动。
- 注释与出处：改动未新增注释/任务号/日期；docstring 仅路径更新。
- 防造假：证据脚本默认/注入实跑结果与阶段产物一致；注入后 md5 还原对账；主工作树拒绝 rc=2 实跑；变更集由 `status --porcelain -uall` ∪ `BASE..HEAD` 派生并与声明文件 diff=0。
- 判决：无阻断 finding，证据成立（`make check` 唯一红为基线 `check-temp-dirs`，与 master 逐行 diff 一致，见遗留问题）。

### 第 1 轮 architect 提交 + 文件集审核

- **档位**：WIP（reviewer 尚未验收，状态 `待验收`）。
- **文件集对账**：`git status --porcelain -uall` 变更集 6 文件与完成区「修改文件」逐项一致，无漏提/多提/越界：移动 `sim/tools/qemu/check_syscall_abi.py` → `sdd/tools/check_syscall_abi.py`（rename 99%，`git diff --find-renames` 仅 `parents[3]`→`parents[2]` 一行，live/patch/双缺 rc=2 三路径语义零变化）+ `Makefile`（仅 `check-syscall-abi` 目标路径）+ `sim/tests/unit/qemu/check_syscall_abi_missing.py`（`SCRIPT`/`make_root` 建目录与复制/`run_case` 三处路径同步）+ `sdd/process/Process-07-门控分层规范.md`（路径引用，行号仍 6-40）+ `kernel/tests/unit/linux/k5_syscall_probe.py`（仅 docstring 路径）+ 本任务书。旧路径已从索引/HEAD 删除（`git cat-file -e HEAD:sim/tools/qemu/check_syscall_abi.py` 报 not exist），新路径已入库；无 spec/contracts/组件补丁/版本号越界。受管清单：`check_manifests_guard.py` PASS（rc=0）；`sim/.manifests.toml`、`kernel/.manifests.toml` 均 metadata-only（files 登记 0 / subdirs 登记 0），`sdd/tools` 不在 `dir_guard_roots` 且无 `.manifests.toml`，新文件无需登记。
- **提交**：首个提交 `3dd1dd75641410333baa4321f1d49f854585a466`（`WIP: m24-infra-028 将 syscall ABI 门控脚本移至 sdd/tools`，5 文件：rename + `Makefile` + `check_syscall_abi_missing.py` + `Process-07` + `k5_syscall_probe.py`）；本任务书随后单独提交（`WIP: m24-infra-028 审核记录`）。只 commit 不 push；不 merge master、不删 worktree、不改主工作树台账。
- **finding 处置**：第 1 轮 engineer 自审无阻断 finding，本任务无 finding 需处置。

### 第 1 轮 reviewer 验收

- **输入绑定/变更集**：HEAD `5bdaf4b7b945cc238281dad8be435ef91d1493f7`（`git cat-file -t`=commit）；`BASE=$(git merge-base HEAD master)` = `6b8db7196bcdde739a5d0a71b7de5cab232e2b7e`；复核前 `git status --porcelain -uall` 空（0 行）；`git diff -M $BASE..HEAD --name-status` = 6 项（R099 rename 1 项，按路径 7），与完成区「修改文件」逐项一致；旧路径 `git cat-file -e HEAD:sim/tools/qemu/check_syscall_abi.py` 报 not exist、工作树 `[ ! -e ]` rc=0；BASE 旧脚本 vs 新版 `diff` 仅 `parents[3]`→`parents[2]` 一行（各 500 行）；`git diff --name-only $BASE..HEAD -- sdd/spec sdd/contracts` 空。
- **快检查重跑（仓库根，相对路径）**：`python3 sdd/tools/check_syscall_abi.py` rc=0（`86/86 checks passed`）；外部 cwd 执行同一脚本 rc=0（`86/86`）；`make check-syscall-abi` rc=0（`86/86`）；`python3 sim/tests/unit/qemu/check_syscall_abi_missing.py` rc=0（case1 rc=0 `patch_origin=True width_pass=True traceback=False`；case2 rc=2 `clear_error=True traceback=False`）。
- **证据脚本（仓库根执行运行期证据目录内的 run.sh）**：默认阶段 **rc=1**，18 项 PASS + 1 项 FAIL（`FAIL change set equals declared files expected=0 actual=1 rc=1`）；注入阶段 `--inject` rc=0（11/11 PASS：两处篡改→门控红→md5 还原→回绿）；主工作树执行同一脚本 rc=2（`refusing to run in the main worktree`）。
- **独立反例注入（未沿用 engineer 注入点）**：备份测试脚本（md5 `3e8ea67fef7ba704182ef15655a034cd`），把 `SCRIPT` 改指旧路径后 `python3 sim/tests/unit/qemu/check_syscall_abi_missing.py` rc=1（FileNotFoundError，红）；`cp` 还原后 md5 相等，复跑 rc=0 两例 PASS，`git status --porcelain -uall` 空；以 `--no-renames` 重算变更集 = 7 路径，与声明一致（交付物正确、缺陷在证据脚本）。
- **门控重跑**：`check_knowledge_refs.py` rc=0；`check_dirs.py` rc=0；`check_manifests_guard.py` rc=0；`check_task_number_refs.py --check` rc=0（0 hits）；`check_milestone_residue.py --check` rc=0；`check_index_blobs.py` rc=0；`make check` rc=2，唯一红 = `check-temp-dirs` 1 项非本任务陈旧临时目录（2.2 h / 0 B，非本任务生成）；`check-private-dirs.py` rc=0、`check_issues.py` rc=0、`compileall` rc=0。
- **约束核验**：只动允许的 6 文件；无 spec/contracts/组件补丁/版本号变更；任务书运行期/宿主路径扫描 0 命中；活引用全量扫描（排除 archive/tasks/changelog/*.patch）旧全路径 0、旧短路径 0；历史文本（archive/已合并任务书/changelog/补丁注释）未改写；`discussing.md` #66 项已由派单提交 `6b8db7196` 删除。
- **阻断 finding F1**：证据脚本默认阶段在已提交树上用 `git diff --name-only "$BASE"..HEAD` 取变更集，rename 检测只列新路径、漏被删的旧路径，实际 6 ≠ 声明 7 ⇒ `change set equals declared files` FAIL（rc=1），完成区「默认阶段全 PASS」仅在提交前 staged 状态成立。修复：证据脚本改为 `git diff --no-renames --name-only "$BASE"..HEAD`（或解析 `git diff --name-status -M` 两侧）；预期默认+注入均 rc=0。该脚本位于运行期证据目录，修复不改 tracked 文件。
- **快照对账**：注入/还原后三文件 md5 与注入前一致（`sdd/tools/check_syscall_abi.py` `aa1882fda13ea35c3edf1cb147db5ccb`、`Makefile` `7d8e03412a347c187a6ff6a458c39bea`、`sim/tests/unit/qemu/check_syscall_abi_missing.py` `3e8ea67fef7ba704182ef15655a034cd`），Process-07/k5 未触碰；reviewer 仅追加本任务书记录。
- **判决**：**Needs Revision**。F1 为阻断（证据脚本默认阶段 rc=1、变更集断言在最终树不可复现）；其余实质检查均绿，修复证据脚本后重跑默认+注入至 rc=0 即可复审。

### 第 1 轮返工（engineer）

- **F1 修复**：仅改运行期证据脚本，`git diff --name-only "$BASE"..HEAD` → `git diff --no-renames --name-only "$BASE"..HEAD`（已提交 rename 同时列旧/新两侧）；未改 tracked 交付物（`3dd1dd756`/`5bdaf4b7b` 内容不变）。
- **复验**：运行期证据脚本默认段 rc=0（19 PASS / 0 FAIL，变更集 7 路径与声明文件 diff=0）；`--inject` 段 rc=0（11/11 PASS）；主工作树执行拒绝 rc=2；旧路径 `HEAD:sim/tools/qemu/check_syscall_abi.py` `cat-file -e` rc=128 且工作树 `[ ! -e ]` rc=0；`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_index_blobs` 均 rc=0；`make check` rc=2，唯一红 = `check-temp-dirs` 1 项非本任务陈旧目录（`suite-rebuild-probe`，2.3 h / 0 B）；`check_private_dirs`、`check_issues.py`、`compileall` 均 rc=0。
- **自审**：改动为证据脚本单行参数，无 tracked 变更；注入/还原 md5 相等；未 commit/push。

### 第 2 轮 reviewer 复审

- **F1 修复核验**：运行期证据脚本变更集命令已改为 `git diff --no-renames --name-only "$BASE"..HEAD`（`git diff --name-only` 计数 6、`--no-renames` 计数 7）；预期声明清单未削弱，仍为 7 路径。
- **重跑（仓库根执行运行期证据目录内的 run.sh）**：默认阶段 rc=0（19 PASS / 0 FAIL；`change set equals declared files expected=0 actual=0 rc=0`，变更集 7 路径、diff 0 字节）；注入阶段 `--inject` rc=0（11/11 PASS，md5 还原后 `aa1882fda13ea35c3edf1cb147db5ccb`/`7d8e03412a347c187a6ff6a458c39bea` 相等）；主工作树执行同一脚本 rc=2（`refusing to run in the main worktree`）。
- **独立注入（新注入点）**：备份脚本（md5 `aa1882fda13ea35c3edf1cb147db5ccb`），把 `CONTRACT` 指向不存在的契约文件 → `python3 sdd/tools/check_syscall_abi.py` rc=1（FileNotFoundError，红），测试脚本同步 rc=1；`cp` 还原后 md5 相等，复跑 gate rc=0（86/86）、测试 rc=0 两例 PASS；`git status --porcelain -uall` 仅本任务书。
- **tracked 变更集**：BASE..HEAD 不变（`6b8db7196`..`5bdaf4b7b`），`git diff -M --name-status` 仍 6 项（R099 rename，路径 7），旧路径 HEAD/工作树均不存在，`git diff --name-only $BASE..HEAD -- sdd/spec sdd/contracts` 空；任务书相对 HEAD 仅新增第 1 轮 reviewer 验收与 engineer 返工记录（纯追加）。
- **门控**：`check_knowledge_refs.py` rc=0、`check_dirs.py` rc=0、`check_manifests_guard.py` rc=0、`check_task_number_refs.py --check` rc=0、`check_milestone_residue.py --check` rc=0、`check_index_blobs.py` rc=0；`make check` rc=2，唯一红 = `check-temp-dirs` 1 项非本任务陈旧临时目录（2.3 h / 0 B，非本任务生成，未删除）；`check-private-dirs.py` rc=0、`check_issues.py` rc=0、`compileall` rc=0。
- **finding 处置**：F1 已按指令修复并经独立重跑证实（默认段 19/19、变更集 7 路径 diff=0、注入 11/11）；无新增阻断 finding。
- **快照对账**：注入/还原后 `sdd/tools/check_syscall_abi.py` `aa1882fda13ea35c3edf1cb147db5ccb`、`Makefile` `7d8e03412a347c187a6ff6a458c39bea` 与注入前一致；Process-07/k5/测试脚本未触碰；reviewer 仅追加本任务书记录。
- **判决**：**Accepted**。F1 修复成立，证据脚本默认/注入/主树拒绝均按预期，快检查与门控全绿（`make check` 唯一红为既有非本任务基线红）；无阻断 finding。

### 第 2 轮 architect 交叉复核（/complete 步骤 2.5）

- **提交号真实**：`git cat-file -t` 三提交号 `3dd1dd75641410333baa4321f1d49f854585a466`、`5bdaf4b7b945cc238281dad8be435ef91d1493f7`、`6b8db7196bcdde739a5d0a71b7de5cab232e2b7e` 均 = commit；HEAD = `5bdaf4b7b`，`merge-base HEAD master` = `6b8db7196`。
- **移动脚本仅 ROOT 行**：`git diff -M $BASE..HEAD -- sim/tools/qemu/check_syscall_abi.py sdd/tools/check_syscall_abi.py` 仅 `-parents[3]` / `+parents[2]` 一行（sim 99% rename），检查逻辑/输出/退出码零改动；`parents[2]` 对 `sdd/tools/` 正确解析仓库根。旧路径 HEAD `cat-file -e` rc=128、工作树 `[ ! -e ]` rc=0；新路径 HEAD/工作树均存在。
- **活引用扫描**：`grep -rn`（排除 `.tao/archive`、`.tao/tasks`、`*.patch`、`changelog.md`）旧全路径/短路径 0 命中；剩余引用仅落在历史文本（`sim/qemu/changelog.md` 历史条目、各组件 `*.patch` 注释、`.tao/archive/**`、已合并任务书 `m24-qemu-005`），均按约束不改写。`Makefile`/测试脚本/`Process-07`/`k5_syscall_probe.py` 四处活引用均指向新路径。
- **无越界/版本升/运行期路径**：`git diff --name-only $BASE..HEAD -- sdd/spec sdd/contracts` 空；变更集 6 项（R099 按路径 7）与完成区「修改文件」逐项一致，无版本号改动；任务书运行期/宿主路径 0 命中。
- **受管清单**：`python3 sdd/flow/check_manifests_guard.py` PASS（rc=0）；`sdd/tools` 不在 `dir_guard_roots` 且无 `.manifests.toml`，新文件无需登记。
- **F1 闭环**：第 2 轮已证实证据脚本改 `--no-renames` 后默认段 19/19、变更集 7 路径 diff=0、注入 11/11、独立 CONTRACT 反例注入红→还原回绿、主树拒绝 rc=2；返工仅改运行期证据脚本，未改 tracked 交付物（HEAD 仍 `5bdaf4b7b`，未提交 diff 仅本任务书纯追加 0 删除）。
- **判决**：**Accepted 复核确认**，两轮 reviewer 验收无遗漏验收项/约束违反/过严过松，F1 已闭环。
