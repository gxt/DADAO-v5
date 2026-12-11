# m21-testcases-010: 随机差分——IDL 腿与逐指令差分

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-009`（布局/收缩可用）
**可并行分片**：否（`tests/fuzz/legs/idl.py`、`run.py` 单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

IDL 是语义 golden。复用 `idl/tools/idl_exec_trace.py` 与 `idl_trace_common.py`，把随机镜像跑成 `idl/docs/trace-format.md` 的 JSONL，按 `seq` 对齐、失败定位到 `seq`+字段。

## 范围

1. `tests/fuzz/legs/idl.py`：镜像 → IDL trace（复用现有入口，不重写执行器）。
2. `tests/fuzz/run.py --engine idl`：批量（种子/清单/并发）、失败定位、退出码汇总。
3. 与 QEMU 无关的自校验：同一镜像两次运行 trace 逐字节相同（确定性）。

## 验收

1. 100 例批量跑通，trace JSONL 符合 `trace-format.md`（字段/排序/`rb0`/`rd0` 不列/`seq` 连续）。
2. 注入：改一条 trace 的 `val`（或删一条记录）⇒ 对齐断言 FAIL 并定位 `seq`；`cp`+md5 还原回绿。
3. 确定性：同镜像 ×2 的 trace md5 相同。
4. 只改 `tests/fuzz/`；不改 `spec/`/`contracts/`；不提交/不 push；完成区 ≤30、无运行期路径。

## 完成区

**测试结果**：单元自检 14/14；批跑 100/100（每例 ×2 次，316 条记录/例，退出码全对）；独立复算 100 例/31600 条 0 问题；确定性 100/100 对 md5 相同；基线差分 100/100 全等。
**修改文件**：`tests/fuzz/legs/__init__.py`、`tests/fuzz/legs/idl.py`、`tests/fuzz/run.py`、`tests/fuzz/test_idl_leg.py`、本任务书；证据脚本在运行期证据目录内。
**验收结果**：`run.sh` 32 项 CHECK 全 PASS（rc=0）：注入改 `val` ⇒ 批跑 rc=1 且定位 `seq=57 field=val`；删记录 ⇒ `seq=10 field=seq`；改 `seq` ⇒ 形状校验 rc=1「不连续」；三处均 `cp`+md5 还原回绿，默认段现场 md5 未变。主工作树调用 rc=2。
**新发现/坑**：`rules.load()` 约 2.3 s，run.py 现只加载一次（原两次多 2.3 s）；`build_trace` 对随机镜像无需 QEMU 入口态（`load_elf` 设 IP + bootrom layout.json 装 hmon），IDL 腿与 QEMU 独立；单腿基线差分无法定义收缩判据，`--shrink` 接点要求第二方腿（011 QEMU 提供），`--shrink-against idl` 自比会显式报「初始不成立」；`TraceWriter` 分块命名 `stem.part-NNN.jsonl`，`expand_parts` 已兼容；测试需抑制 `__pycache__`（`dont_write_bytecode`）。R3（reviewer 文档级）：`elf_entry()` 约 10 行（读 ELF64 大端 `e_entry`）与 `idl_exec.Elf.e_entry` 重复，**保留不改**——改调 `idl_exec.Elf(path).e_entry` 会把错误类型从 `TraceFormatError` 换成 `ExecError` 且多解析 segments，改动面大于收益，仅登记。
**遗留问题**：真实收缩未跑（本件不要求，接点已用单例验证可触发）；`run.py` 的 engine 注册表当前仅 `idl`，QEMU/gem5 腿与 `driver.py` 由 011 接入。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 `legs/idl.py` / `run.py` / `test_idl_leg.py` / 证据脚本：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `_shrink` 收了未用的 `baseline` 参数 | ✅已修 | 删参数与实参 | 单元 14/14、证据 rc=0 |
| `_make_manifest` 两次 `rules.load()`（各约 2.3 s） | ✅已修 | 复用同一 catalog | 同参数批跑启动约 6 s → 2 s |
| 删中间记录的期望写成 `field=record`（实际定位 `seq`） | ✅已修 | 测试改为中间=seq、末尾=record 双断言 | `test_03` 通过 |
| 测试触发 `__pycache__` 残留 | ✅已修 | 测试顶部 `dont_write_bytecode`；证据脚本导出 `PYTHONDONTWRITEBYTECODE=1` | 证据跑完 `find` 无 `__pycache__` |
| 注入只验「预期 FAIL」，未证确实改了文件 | ✅已修 | 注入后 md5≠注入前、默认段 md5 不变 | `inject*_mutation_applied`/`default_phase_untouched` PASS |
| 单腿自比无法定义收缩判据 | ❌不修（任务范围外） | `--shrink` 显式要求第二方腿，缺省报错 | 单例 `--shrink-against idl` 报 ValueError 且 rc=1 |

判决：finding 全部处置（5 修 / 1 范围外不修），状态改 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（判决只依据本人终端输出；证据脚本 = 仓库根执行运行期证据目录内的 `run.sh`）：

1. `bash …/run.sh` ⇒ `run.sh: ALL CHECKS PASSED`，rc=0；`grep -c "^CHECK PASS"`=32、`CHECK FAIL`=0。
2. `python3 tests/fuzz/test_idl_leg.py` ⇒ `Ran 14 tests … OK`，rc=0（RealRunTest 实跑、未 skip）。
3. 本人单例批跑 `run.py --engine idl --seed 21010 --count 1 --repeat 2` ⇒ `1/1 例通过 … records=316 … sha256 同`，rc=0。
4. 批跑产物复算：100 例、`records` 全 316、每例 2 次 run、同例 sha256 全同、退出码与清单逐一相等、`failures=0`；脚本独立复算行 `cases=100 records=31600 problems=0`；`determinism_pairs=100 / mismatches=0`；基线差分段 `100/100 例通过`。
5. 脚本注入：改 `val` ⇒ `seq=57 field=val`（批跑 rc=1，`failures:1`）；删记录 ⇒ `seq=10 field=seq`（rc=1）；`seq=999` ⇒ 形状校验 rc=1「不连续」；三处 `cp`+md5 还原回绿、默认段 md5 未变。
6. 主工作树执行同一 `run.sh` ⇒ `refusing to run in the main worktree`，rc=2。

**reviewer 独立注入**（自建拷贝、挑不同 seq，不用脚本内置注入）：改 `seq=3` 的 `val` ⇒ `--compare-trace` rc=1 `seq=3 field=val`；删 `seq=42` ⇒ rc=1 `seq=42 field=seq`（共 8 处）；`dst` 塞 `rd0` ⇒ `--check-trace` rc=1「dst 列出 rd0」；反转 `rb13/rb8` ⇒ rc=1「dst 顺序」；`seq=999` ⇒ rc=1「不连续」；原件回绿 rc=0。

**复用核验**：`tests/fuzz/legs/idl.py:233` 直调 `idl_exec_trace.build_trace`（与 `idl/tools/idl_check_trace.py:145` 同入口）、`:262` 用 `idl_exec_trace.write_trace`、装配走 `tools/chipyard/inst_sweep.py assemble`；`tests/fuzz/` 内无 step/decode/exec 实现 ⇒ 未偷写执行器。形状规则逐条对 `idl/docs/trace-format.md §1` 核过（字段序、pc/insn 宽度、`rd→rb→rf→ra` 组内升序、`rb0`/`rd0` 不列、`exc` 结构），`BANKS=("rd","rb","rf","ra")` 同源。

**收缩接点**：`--shrink` 缺第二方腿 ⇒ rc=2；`--shrink --shrink-against idl` 自比 ⇒ rc=1 且 `shrink: ValueError: 初始程序不满足判据（无可收缩的发散）`，不假绿。

**约束核验**：`git status -uall` = 4 个 `tests/fuzz/**` 新文件 + 本任务书；`git diff --name-only HEAD` 仅本任务书；`idl/`/`spec/`/`.tao/contracts/` 变更 0；HEAD 仍 `fb509e5be`、无远端分支 ⇒ 未提交/未 push；完成区 8 行 ≤30、任务书 grep 运行期路径 rc=1；无 `__pycache__`；脚本无 `|| true`、注入段独立目录、计数现场统计。快照对账：4 个新文件 md5 写入前后一致（`8ac6a6a9…`/`f1f5096a…`/`f54b8fab…`/`cbd70fcf…`），本记录写入仅改本任务书。

**findings（均文档级，不阻断）**：R1 完成区写「31 项 CHECK」，实际 **32** 项（32 PASS / 0 FAIL，rc=0），收尾改数字；R2 `legs/__init__.py` 文档串写 `sidl.py`，实际文件为 `idl.py`；R3 `elf_entry()` 自读 ELF 头取 `e_entry`，与 `idl_exec.Elf`（`idl/tools/idl_exec.py:2635`）重复约 10 行，可改调 `idl_exec.Elf(path).e_entry`（执行器本体已复用，不阻断）。

**判决**：**Accepted** —— 验收命令在本人重跑下全通过、必核项（复用/重跑/形状/定位/收缩/边界）无违反；R1–R3 由 architect 收尾修正。
