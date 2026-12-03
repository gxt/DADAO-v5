# m20-idl-005: signature uuid→platform 遮蔽回归（L1 check-arch-self-test 红）

**模块**：idl
**项目里程碑**：M20
**依赖**：`m20-idl-004`
**可并行分片**：是（单文件 `tests/shared/signature.py` 单写者；与其它并行任务文件集不相交）
**预估**：15 min
**档位**：小改（复核 ≤10 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

按轮次追加，每次返工新增一轮，避免多轮记录混杂。

#### 第 1 轮 engineer 自审
（工程师自审 subagent 的意见、问题、判决及 finding 处置）

#### 第 1 轮 reviewer 验收
（审查者独立验证的重跑记录、约束核验、判决；Needs Revision 返工后，下一轮标 `第 2 轮`）
