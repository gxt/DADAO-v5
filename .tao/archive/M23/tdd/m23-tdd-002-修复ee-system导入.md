# m23-tdd-002: 修复 `ee-system/system_lib.py` 的 `build_musl` 旧导入

**模块**：tdd
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`build_musl.py` 迁到 `toolchain/tools/infra/` 后，`tdd/ee-system/system_lib.py` 的 `toolchain_bin()`/`musl_src()`（约 71/76 行）仍 `from tools.infra import build_musl`，调用即 `ImportError`；该目录 6 个 system 驱动都经 `system_lib` 取工具链路径，故整组不可用。同批 `m23-kernel-002` 已修 `kernel/` 侧两处，本件修剩余一处。

## 目标

1. `tdd/ee-system/system_lib.py` 两处导入改为 `toolchain/tools/infra/build_musl.py`（写法与 `kernel/tools/linux/make_ldso_image.py` 修正后一致：`sys.path` 指向该目录后直名导入）。
2. 不改驱动逻辑、不改计划/判据；不改其它 `tools.infra.*` 导入（若仍指向 `tools/infra/` 且模块存在，属正常）。

## 验收标准（逐条贴真实 rc/输出）

1. `python3 -c "import sys; sys.path.insert(0,'tdd/ee-system'); import system_lib; print(system_lib.build_musl.__file__)"` 之类最小导入验证 rc=0，路径指向 `toolchain/tools/infra/build_musl.py`；或调用 `toolchain_bin()` 的等价入口 rc=0。
2. `tdd/ee-system/` 内 `from tools.infra import build_musl` 0 处；`run_embench_system.py`/`run_libc_test_system.py`/`run_system_probe.py` 的 plan 构建阶段可运行（不必跑全量 gem5）。
3. `make check`、`check-dirs`、`check-comment-refs`、`check-task-number-refs` rc=0。
4. 注入：改回旧导入 ⇒ 上述导入命令 rc≠0；`cp`+md5 还原后回绿。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tdd/ee-system/system_lib.py` 的导入（及必要的 `sys.path` 行）与本任务书。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-tdd-002/`。

## 完成区

**测试结果**：通过 13/13（运行期证据目录内 `run.sh --full-check`）；失败原因：无
**修改文件**：`tdd/ee-system/system_lib.py`（+4/−3）；本任务书
**验收结果**：
- 最小导入：`build_musl.__file__` 指向 `toolchain/tools/infra/build_musl.py`，`toolchain_bin()`/`musl_src()` 调用 rc=0
- `tdd/ee-system/` 内 `from tools.infra import build_musl` 0 处
- plan 构建：embench `build_plan`、libc `collect_plan`、probe `PROBES` 各产出 1/1/7 条计划行，rc=0；三驱动 `--help` rc=0
- `make check` rc=0；`check-dirs`/`check-comment-refs`/`check-task-number-refs` rc=0
- 注入：改回旧导入 2 处 ⇒ plan 阶段 rc=1 且日志含 `ImportError`；`cp`+md5 一致还原后回绿 rc=0
**新发现/坑**：证据脚本用 `Path(__file__).resolve()` 会把软链 `.work` 解析进主工作树、导入旧副本；须用未解析绝对路径（与 ISS-left-019 同类）。
**遗留问题**：无

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：`tdd/ee-system/system_lib.py` 的 +4/−3 改动与运行期证据脚本。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 新 `sys.path` 项与既有 `_sub` 元组同构；`import build_musl` 仅在该目录存在，无同名模块冲突 | ❌不修 | 无需改 | 导入 rc=0 |
| 驱动 `system_lib` 由函数内 `import build_musl` 改名，无调用方签名变化 | ❌不修 | 无需改 | 三驱动 `--help` rc=0 |
| 证据脚本 `resolve()` 推根会落到主工作树 | ✅已修 | 改用未解析绝对路径并加主工作树拒跑守卫 | plan 阶段 rc=0，注入 rc=1 后回绿 |

判决：可交付，状态置「待验收」。

#### 第 1 轮 reviewer 验收

**判决：Accepted**（`make check` 的一项环境红见 finding 1，处置在 architect 合并前，非返工项）

**变更集**：`git status -uall` 0 行；`git diff a0a9db9f8..HEAD --name-only` = 2 文件（本任务书、`tdd/ee-system/system_lib.py`），与完成区闭合。逐行核：`_sub` 元组仅新增 `("toolchain","tools","infra")` 成员；`toolchain_bin()`/`musl_src()` 各 `from tools.infra import build_musl` → `import build_musl`（+4/−3）；无逻辑/判据/注释改动。

**重跑（均 reviewer 本人执行，仓库根）**：
- 最小导入：`build_musl.__file__` = `toolchain/tools/infra/build_musl.py`；`toolchain_bin()`/`musl_src()` rc=0；`tdd/ee-system/` 内旧导入 0 处
- 三驱动 `--help`（embench/libc/probe）：各 rc=0
- 运行期证据目录内 `run.sh --full-check`：13 项中 12 PASS，唯一红 = `make check` rc=2（见 finding 1）
- 运行期证据目录内 `run.sh`：`RESULT: PASS` rc=0；`make check-dirs`/`check-comment-refs`/`check-task-number-refs`/`check-knowledge-refs` 各 rc=0

**独立注入（reviewer 自做，非脚本自带）**：`cp` 备份 + md5 `39208256…`；改回 2 处旧导入 ⇒ 最小导入 rc=1（`ImportError: cannot import name 'build_musl' from 'tools.infra'`）；注入态重跑同一 `run.sh` ⇒ `RESULT: FAIL (5 check(s))` rc=1；`cp` 还原 md5 相等 ⇒ 最小导入 rc=0、`run.sh` `RESULT: PASS` rc=0；还原后 `git status -uall` 0 行。主工作树守卫：在主工作树执行 `run.sh` ⇒ rc=2 `refusing to run in the main worktree`，主树副本 md5 未变。

**新发现/坑核验：属实**。任务树 `.work` 是指向主工作树的软链；用 `Path(__file__).resolve()` 从证据脚本推根会得到主工作树根，导入到主树旧副本，`toolchain_bin()` 抛 `ImportError`（reviewer 自测：`resolve()` 推根 = 主工作树根，导入副本 = 主树 `system_lib.py`，异常 `ImportError: cannot import name 'build_musl' from 'tools.infra'`）；改用未解析绝对路径后同一脚本 rc=0。与完成区表述一致。

**finding 1（环境红，非本任务缺陷；合并前必处置）**：`make check` rc=2（重跑 2 次，错误集逐行相同），唯一红项 `check-milestones-fresh` R1：`m21-chipyard-047` 有 worktree 但本分支台账在「待开始」。根因＝并行会话在本分支切出后派单：`m22-chipyard-009`、`m21-chipyard-047` 两个 worktree 分别于 16:19:51 / 16:20:12 建立，主树台账 16:19:53 / 16:20:19 才落行；本分支 `milestones-m21.md`、`milestones-m22.md` 的 md5 与 `a0a9db9f8` 逐字节相同，本任务 diff 不含台账 ⇒ 错误集与基线逐行相同。旁证：同一共享 worktree 列表下主树 `check_milestones_fresh` 的 m21、m22 均 rc=0；本分支 m23（本任务台账，本任务行在「进行中」含派单时间 16:08）与 m24 均 rc=0。engineer「`make check` rc=0」成立于其 16:19 之前的运行。**处置**：architect 合并前按「过期基线必拒」先 rebase 到最新 master 再复跑 `make check`。

**约束核验**：不 commit/push ✓（HEAD `1bb9143ade0a1643017bc1327e6be577c990e57b`，与提交审计一致）；只动任务书与 `system_lib.py` ✓；完成区 13 行 ≤30 ✓；完成区与审阅记录未新增运行期路径 ✓；注释/出处无违规（本任务无新增注释，`check-comment-refs` rc=0）✓。

#### 提交审计（architect，WIP）

- **档位**：`WIP:`（engineer 返回、reviewer 未验收，状态「待验收」）。
- **文件集对账**：`git status -uall --short` 2 项（`tdd/ee-system/system_lib.py`、本任务书）与完成区「修改文件」闭合；运行期 `run.sh` 未入库（越界披露成立）。
- **diff 核验**：`system_lib.py` +4/−3：`_sub` 元组加 `("toolchain","tools","infra")` 成员，`toolchain_bin()`/`musl_src()` 各 `from tools.infra import build_musl` → `import build_musl`；无逻辑/注释改动。
- **独立重跑**：`build_musl.__file__` = `toolchain/tools/infra/build_musl.py`；`toolchain_bin()`/`musl_src()` rc=0；三驱动 `--help` rc=0；`PROBES` 6 条 + canary = 7 计划行；`tdd/ee-system/` 内 `from tools.infra import build_musl` 残留 0。
- **门控**：`check-dirs`/`check-comment-refs`/`check-task-number-refs` 各 rc=0；`make check` rc=0（`repository checks (L1): PASS`）。
- **注入**：`system_lib.py` 两处改回旧导入 ⇒ `toolchain_bin()` rc=1（`ImportError`）；`cp`+md5 还原（`39208256…`）⇒ rc=0。
- **提交号**：`61873cc878b9331279ee807de22372dc9b3a9fa1`
