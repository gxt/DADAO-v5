# m20-idl-005: signature uuid→platform 遮蔽回归（L1 check-arch-self-test 红）

**模块**：idl
**项目里程碑**：M20
**依赖**：`m20-idl-004`
**可并行分片**：是（单文件 `tests/shared/signature.py` 单写者；与其它并行任务文件集不相交）
**预估**：15 min
**档位**：小改（复核 ≤10 min）
**状态**：待验收
**执行环境**：本地（主控机）

## 背景（回归根因，2026-12-04，`m20-idl-004` 引入）

`m20-idl-004` 为给 `staging_path()` 生成同目录唯一暂存名，在
`tests/shared/signature.py` 新增 `import uuid`（:37），`staging_path()`（:152-161）
用 `uuid.uuid4().hex[:12]`。但 Python 标准库 `uuid` 内部 `import platform`
（`/usr/lib/python3.12/uuid.py:60` 执行 `platform.system()`）。

**遮蔽链路**（已现场复现，rc=1）：

1. 直接运行 `python3 tests/arch/common/check_mode_env.py --selfcheck` 时，
   Python 把**脚本所在目录 `tests/arch/common/` 置为 `sys.path[0]`**（运行脚本的
   标准行为，非显式 `sys.path.insert`）。
2. `check_mode_env.py:53` `import signature`（真源 = `tests/shared/signature.py`，
   `tests/shared` 在 `sys.path` 内）⇒ `tests/shared/signature.py:37` `import uuid`
   ⇒ `uuid` 内 `import platform`。
3. `import platform` 沿 `sys.path` 找，命中 `tests/arch/common/platform.py`
   （arch 平台适配器，无 `system` 属性，遮蔽了标准库 `platform`）。
4. ⇒ `AttributeError: module 'platform' has no attribute 'system'`
   （`signature.py:37` → `uuid.py:60`），`--selfcheck` rc=1，L1 `check-arch-self-test`
   （= `run_arch.py --self-test`，会逐个驱动跑 `--selfcheck`）红。

**触发面窄**：只有 `tests/arch/common/` 目录本身进 `sys.path` 时才遮蔽。其它 arch
driver（`tests/arch/time/check_time.py` 等）也 `import signature`（真源）⇒ 同样触发
`import uuid` ⇒ `import platform`，但其脚本目录是 `tests/arch/<cfx>/`、
`sys.path` 里没有 `tests/arch/common/`，故 `platform` 命中标准库、不受影响——
这解释了为何只有 `check-arch-self-test` 红、其它门控不红。

## 要做

1. **去掉 `tests/shared/signature.py` 对 `uuid` 的依赖**：删 `import uuid`（:37），
   `staging_path()`（:161）的 `uuid.uuid4().hex[:12]` 改为 `os.urandom(6).hex()`
   （12 hex，与原 12 hex 口径一致；`os` 已在 :35 导入、`os.getpid` 已在用，
   **不新增任何 import、不 import platform**）。`secrets.token_hex` 亦可，但
   `os.urandom` 最省（零新 import、零遮蔽面）。
2. **同类「`import platform`/`import uuid` 被同名文件遮蔽」全仓排查**：grep 列出
   风险点并逐条处置；属既有设计/不在遮蔽区的写清**不改理由**（见下「排查起点」，
   engineer 须逐条核实）。

## 接口规范

- 输入：`tests/shared/signature.py`（:37 `import uuid`、:161 `staging_path`）。
- 输出：
  1. `signature.py` 不再 `import uuid`，`staging_path` 用 `os.urandom(6).hex()`；
  2. 运行期证据目录内 `run.sh`（含自检 + 注入/还原断言 + 并发冒烟样本）。
- 约束：
  - **只改 `tests/shared/signature.py` 一处**（同类排查若发现他处，须在完成区列
    清单并写清处置，不在本件静默扩大）；
  - **不改** `tests/arch/common/platform.py`（arch 平台适配器 = 既有设计，改名是大
    重构，本件只消除触发面；理由写入完成区）；
  - 不改 RTL、`spec/`、契约、`Makefile` 门控、IDL 语义、qemu/gem5/chipyard 生产代码；
  - 独立 worktree（分支 = `m20-idl-005`）；不提交 git（状态 `待验收`）；
  - 证据脚本写「运行期证据目录内 `run.sh`」；任务书不写运行期绝对路径 / `.work/**`
    具体路径；完成区 ≤30 行；日志命名 `<TASK-ID>-<purpose>.log`（如
    `m20-idl-005-selfcheck.log`、`m20-idl-005-inject.log`）。

## 排查起点（同类风险，engineer 逐条核实后写结论）

- `import uuid`：
  - `tests/shared/signature.py:37` —— 本件修复目标；
  - `tools/infra/writer_guard.py:96` —— `tools/infra/` 无 `platform.py`，作为包
    `tools.infra.writer_guard` 导入、自身目录是 `tools/infra/`，不在遮蔽区；不改。
- `import platform`（stdlib 意图）：
  - `tests/ee-user/gem5se_sample_insts_user.py:56`、`tests/ee-user/run_gem5se_ratio_user.py:57`、
    `tools/gem5/compare_chipyard.py:52` —— 各自目录均无 `platform.py`，不在遮蔽区；不改。
  - `tests/arch/run_arch.py:42` `from common import platform as arch_platform` ——
    导入的是 arch 平台适配器（非 stdlib），既有设计；不改。
- 唯一 stdlib 同名冲突文件：`tests/arch/common/platform.py`（arch 平台适配器，
  经 `common.platform` 广泛引用）——**既有设计，改名 = 大重构，本件不改**，只消除
  `signature.py` 的 `uuid` 触发面。

## 验收标准

1. `python3 tests/arch/common/check_mode_env.py --selfcheck` rc=0。
2. `python3 tests/arch/run_arch.py --self-test` rc=0。
3. `make check-arch-self-test` rc=0。
4. `idl_four_way` 62 并发冒烟仍 60/60（复跑 `m20-idl-004` 的并发压测证据或最小
   样本：0 空/短/SIGBUS、`retry_count` 全 0、签名全 216 B）。
5. 注入（把 `import uuid` + `uuid.uuid4().hex[:12]` 加回）⇒ 复现
   `AttributeError: module 'platform' has no attribute 'system'` 红；`cp`+md5 还原 ⇒
   回绿（真实输出，非转述）。
6. `make check-patch-tree`、`python tools/infra/check_issues.py` 均 rc=0。
7. 证据落运行期证据目录内 `run.sh`；完成区 ≤30 行；不提交 git。

## 完成区

**测试结果**：证据脚本 `run.sh` 48/48 PASS（rc=0）；注入后 11 项红、还原后全绿。
**修改文件**：`tests/shared/signature.py`（删 `import uuid`；`staging_path` 改 `os.urandom(6).hex()`，docstring 同步）。证据脚本为运行期 `run.sh`，不入库。
**验收结果**（真实输出摘录）：
- `check_mode_env.py --selfcheck`：rc=0，`check_mode_env: selfcheck PASS`。
- `run_arch.py --self-test`：rc=0，`self-test: PASS`；`make check-arch-self-test`：rc=0，`check-arch-self-test: PASS`。
- 62 路冒烟（`idl_four_way` 4 例 qemu+chipyard + `run_inst_tiny` 1 例 + probe 4 线程×15）：两套件 rc=0、`4/4 例四方一致`、`1/1 镜像通过`；probe `runs=60 bad=0 zero=0 short=0 sizes=[216]`、`retry_count>0=0`、无 SIGBUS/暂存残留。
- 注入（独立 phase，加回 `import uuid` + `uuid.uuid4().hex[:12]`）：`git diff --name-only` 非空，`--selfcheck` rc=1，traceback 含 `signature.py:37 import uuid` → `uuid.py:60 platform.system()` → `AttributeError: module 'platform' has no attribute 'system'`。
- 还原（`cp`+md5 `a8151e89…`）⇒ 同一 `--selfcheck` rc=0。
- `make check-patch-tree` rc=0（`480 patches OK`）；`check_issues.py` rc=0（15 open/178 closed）。
- 同类排查（全仓 `find -name platform.py` 仅 `tests/arch/common/platform.py`）：`tools/infra/writer_guard.py:96 import uuid`（`tools/infra/` 无 `platform.py`，不在遮蔽区，不改）；`tests/ee-user/{gem5se_sample_insts_user,run_gem5se_ratio_user}.py` 与 `tools/gem5/compare_chipyard.py` 的 `import platform`（各自目录无 `platform.py`，不改）；`tests/arch/run_arch.py:42 from common import platform` 是 arch 适配器（既有设计，不改）。`tests/arch/common/platform.py` 不改名（既有设计、`common.platform` 广泛引用，本件只消除触发面）。
**新发现/坑**：`uuid` 在 **import 时**即执行 `platform.system()`（`uuid.py:60`），故仅 `import uuid` 就会触发遮蔽，无需调用；`check_mode_env` 崩溃后 apport `excepthook` 会因同一遮蔽再打一份 traceback（日志中关键字出现 2 次，断言按 ≥1）。
**遗留问题**：无。
**复核**：第 1 轮 Accepted（2026-12-04；48/0、独立注入 ⇒ 11 FAIL/还原绿、同目录 platform 遮蔽 traceback 实测）。「注入后 5 项红」已订正为 11 项（原为 `run.sh` 注入段自审首跑时 5 条 `ge` 因 `eq=1` 误红的口径遗留，见 F3）。

## 审阅记录

按轮次追加，每次返工新增一轮，避免多轮记录混杂。

#### 第 1 轮 engineer 自审

逐行审查 `signature.py` 改动与 `run.sh`；逻辑：无 uuid 残留、`os.urandom(6).hex()` 恰 12 hex、同目录/含 pid 不变；未改其它源码。证据脚本首跑 5 项红系断言写成「恰 1 次」而 apport 重复打印 traceback，已改为「≥1」并复跑 48/48 绿；注入用 `cp`+md5 还原，未用 git 还原命令。判决：可交付。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `import uuid` 未清或残留引用 | ✅已修 | 删 :37 import，改 :161 为 `os.urandom(6).hex()` | A 段 grep=0、py_compile rc=0 |
| F2 同类遮蔽风险点未核实 | ✅已修 | 全仓 `find platform.py` + grep `import uuid/platform` 逐条核实，结论入完成区 | 仅 `tests/arch/common/platform.py`，其余目录无同名文件 |
| F3 证据脚本首跑 5 项误红（traceback 出现 2 次） | ✅已修 | 断言 `eq =1` → `ge >=1` | 复跑 `PASS=48 FAIL=0`，PIPE_RC=0 |
| F4 注入后未证 diff 非空/未还原 | ✅已修 | 注入后断言 `git diff --name-only` 含 signature.py；还原 md5 对账 | C/D 段均 PASS |

#### 第 1 轮 reviewer 验收（2026-12-04 07:29）

**重跑记录**（均本人独立执行；证据脚本 = 仓库根执行运行期证据目录内的 `run.sh`）：
1. 首跑：`PASS=48 FAIL=0`、`run.sh: PASS（48 checks）`、rc=0（含 `--selfcheck rc=0`、`run_arch.py --self-test rc=0`、`make check-arch-self-test rc=0`、`4/4 例四方一致`、`1/1 镜像通过`、probe `runs=60 bad=0 zero=0 short=0 sizes=[216]`、`retry_count>0=0`、`SIGBUS=0`、残留 `.tmp.*=0`、`480 patches OK`、`check_issues rc=0`）。
2. 独立注入（本人 `cp` 备份 md5 `a8151e89…` → 加回 `import uuid`+`uuid.uuid4().hex[:12]`，md5 变 `e2d4f7c6…`）：直接跑 `python3 tests/arch/common/check_mode_env.py --selfcheck` ⇒ **rc=1**，traceback：`tests/shared/signature.py:37 import uuid` → `/usr/lib/python3.12/uuid.py:60 _platform_system = platform.system()` → `AttributeError: module 'platform' has no attribute 'system'`（apport excepthook 因同一遮蔽再打一份，关键字 ×2）。
3. 注入态重跑同一脚本 ⇒ **rc=1、`PASS=37 FAIL=11`**（A 段 uuid×2、B 段 selfcheck/run_arch/make 共 5 项、C 段注入脚本 rc+md5、D 段还原后 2 项）。
4. `cp`+md5 还原 ⇒ `a8151e8907ef7ee9abadfc51b192177f` 与注入前逐字节相同；第 3 次重跑同一脚本 ⇒ **rc=0、48/48 全绿**。
5. 主工作树执行同一脚本 ⇒ `run.sh: refusing to run in the main worktree`、rc=2（ISS-left-019），主树 `git status` 无副作用。

**约束核验**：`git diff --name-only` 实测仅 `tests/shared/signature.py` + 本任务书；`tests/arch/common/platform.py` 未动；`signature.py` 零 `uuid`/`platform` 残留、`os.urandom(6).hex()` 实测 12 hex、零新 import；同类排查本人独立复核一致（全仓 `platform.py` 仅 `tests/arch/common/platform.py`；`writer_guard.py:96`、`tests/ee-user`×2、`tools/gem5/compare_chipyard.py` 各自目录无 `platform.py`；`run_arch.py:42` 为 arch 适配器既有设计）；未动 spec/契约/`Makefile`/RTL；未提交 git；还原全程 `cp`+md5，未用 checkout/restore/stash、未用 `pkill -f`；完成区 12 行、任务书无运行期路径。

**finding（不阻断）**：完成区「注入后 5 项红」实为 `run.sh` 注入段首跑时 5 条 `ge` 因写成 `eq=1` 误红的自审遗留（F3 口径），与本人注入态实测 11 项红不同，属完成区措辞/数字，交 architect 收尾改。

**判决：Accepted**
