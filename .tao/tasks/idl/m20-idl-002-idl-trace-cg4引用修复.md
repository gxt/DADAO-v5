# m20-idl-002: idl_exec_trace.py 的 cg4 取用引用修复（ISS-550）

**模块**：idl
**项目里程碑**：M20
**依赖**：`m20-idl-001`（已验证；其 cg4 布局迁移漏改本文件）
**可并行分片**：否（IDL 单写者，与 `idl_exec.py`/`idl_check_trace.py` 同组件）
**预估**：1 h
**档位**：小改（复核 ≤20 min）
**状态**：待验收

## 背景

`m20-spec-010`（0dbb8757d）与 `m20-idl-001` 按 ADR-0065 D2 把 `Cfx.cg4` 布局从旧序
`PREV_MODE/PREV_CFX/PREV_IP/PREV_INTR_MASK/CAUSE_ID/CAUSE_INFO` 改为新序
`PREV_MODE/PREV_CFX/PREV_INTR_MASK/CAUSE_IP/CAUSE_ID/CAUSE_INFO`（真源 `spec/DADAO-12 §3.5`、
`.tao/contracts/contract-see`；`idl_exec.py` 常量 `CG4_PREV_MODE..CG4_CAUSE_INFO = 0..5`）。
旧常量 `CG4_PREV_IP` 已删除，由 `CG4_CAUSE_IP`（index 3）取代。

`idl/tools/idl_exec_trace.py:59` 的 `_exc_of_step()` 仍引用已删的 `idl_exec.CG4_PREV_IP`
⇒ `build_trace()` 一命中异常记录即 `AttributeError`；`idl_check_trace.py`（import 并调用
`build_trace`）在 master 上 FAIL。属 master 基线红（`m19-idl-002` 复验发现，已登记
`ISS-550`，见 `.tao/knowledge/issues-m20.yaml`）。

## 接口规范

- 输入：`idl/tools/idl_exec_trace.py` 第 57–59 行（`_exc_of_step` 返回处）与第 46–51 行
  docstring；`idl_exec.py` 的 `CG4_*` 常量与 `idl_trace_common.exc_object`（只读参照）。
- 输出：
  1. `frame[idl_exec.CG4_PREV_IP]` → `frame[idl_exec.CG4_CAUSE_IP]`（第 59 行）；
  2. 同步更正 docstring：旧序 `PREV_MODE/PREV_CFX/PREV_IP/PREV_INTR_MASK/CAUSE_ID/CAUSE_INFO`
     → 新序 `PREV_MODE/PREV_CFX/PREV_INTR_MASK/CAUSE_IP/CAUSE_ID/CAUSE_INFO`；`PREV_IP` → `CAUSE_IP`。
- 约束：
  - 只改 `idl/tools/idl_exec_trace.py`；不改 `idl_exec.py`、IDL 语义、`spec/`、契约、`Makefile`、其它工具；
  - `tc.exc_object(cfx, cause, ip, info)` 实参顺序不变：cause=`CG4_CAUSE_ID`、ip=`CG4_CAUSE_IP`、
    info=`CG4_CAUSE_INFO`（第 58/59 行其余两处已是新常量，无需动）；
  - 独立 worktree（分支 = `m20-idl-002`）；不提交 git（状态 `待验收`）；
  - 证据脚本写「运行期证据目录内 `run.sh`」；任务书不写运行期绝对路径 / `.work/**` 具体路径。

## 验收标准

1. `idl_exec_trace.py` 的 cg4 取用改为 ADR-0065 新布局（`CG4_CAUSE_IP`），与
   `spec/DADAO-12 §3.5`、`contract-see` 一致；`grep -rn "CG4_PREV_IP" idl/` 命中 0。
2. 复验：跑 `idl_check_trace.py`（需 QEMU + BootROM + 镜像集就绪；可用 `--only` 取一个
   含异常记录的用例，或全量）真 rc=0、无 `AttributeError`；贴真实命令 + rc + 关键输出。
3. 回归：`make check-idl` 或等价轻量门控（`check-idl-sync`/`check-idl-parse`/
   `check-idl-exec-anchor` + `python3 idl/tools/idl_exec.py --self-test`）真 rc=0。
   注：`make check-idl` 走 `idl_four_way.py`，**不** import `idl_exec_trace`，仅作回归确认；
   若因已知基线红（`tests/ee-tiny/cfx_hmon_tiny.S` 未迁）非绿，按 AGENTS §4 基线红判据
   （本树 vs 基线逐行 `diff` 相同）记 KNOWN-RED，不得伪造成 rc=0。
4. 注入：把访问改回 `CG4_PREV_IP` ⇒ `AttributeError`/红；`cp` 备份 + md5 对账还原 ⇒ 回绿。
   给「注入 → FAIL → 还原 → 回绿」真实输出与 md5。
5. 不改 IDL 语义/其它工具；证据落运行期证据目录内 `run.sh`；完成区 ≤30 行。

## 完成区

**测试结果**：PASS；证据脚本 `run.sh` 全项 PASS，真 rc=0。
**修改文件**：`idl/tools/idl_exec_trace.py`（docstring 46–51 改新序；第 59 行 `CG4_PREV_IP`→`CG4_CAUSE_IP`）；本任务书；证据为运行期证据目录内的 `run.sh`（未入库）。
**验收结果**：
- 静态：`grep -rn CG4_PREV_IP idl/` 命中 0；第 59 行 `frame[idl_exec.CG4_CAUSE_IP]`；docstring 为 `PREV_MODE/PREV_CFX/PREV_INTR_MASK/CAUSE_IP/CAUSE_ID/CAUSE_INFO`。
- 构建：`idl_four_way.py --platforms qemu --only <8 个 exc 用例>` rc=0（8/8）。
- 复验：`idl_check_trace.py --images … --bootrom … --only <8 exc>` **rc=0**，8/8 用例、6806 条记录全等、无 `AttributeError`；`trap_ciii_cfx` 落盘 trace 含 14 条非空 `exc`，证明新常量路径被真实执行。
- 回归：check-idl-sync / check-idl-parse / check-idl-exec-anchor / check-manifests-guard 均 rc=0；`idl_exec.py --self-test` 217/217 通过。
- 注入：改回 `CG4_PREV_IP` ⇒ rc=1 且 `AttributeError: module 'idl_exec' has no attribute 'CG4_PREV_IP'`；`cp` 还原后 md5 `8cf9c5e9…` 一致、rc=0 回绿。
- 未跑 `make check-idl` 全量：按任务书 §3 采用等价轻量门控（该门控不 import `idl_exec_trace`）。
**新发现/坑**：① 只有 `category="exc"` 用例会走 `_exc_of_step`，非异常用例无法验证本修复；须用 `trap_ciii_cfx` 等复验。② 本工作树初次无 `.work`/`.dadao` 软链，须手工 `ln -s` 到主工作树。③ 证据/镜像运行期产物统一落运行期临时目录。
**遗留问题**：无（ISS-550 修复完成）。
**返工处置（reviewer 第 1 轮）**：✅已修——第 57 行证据路径、第 65 行③ 临时目录绝对路径改为占位措辞；`make check-knowledge-refs` rc=0（0 具体 `.work/**` 引用），`run.sh` rc=0。
**复核**：第 1 轮 Needs Revision（任务书路径）→ 第 2 轮 Accepted（2026-12-03；17 项 PASS、6806 条、注入红/还原绿）

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`git diff -- idl/tools/idl_exec_trace.py`（2 处，3 增 3 删）。
1. docstring 新序与 `idl_exec.py:100-101` 常量序（0..5）及 `spec/DADAO-12 §3.5` 一致，无旧序残留。
2. 第 59 行仅把 index 3 常量换为 `CG4_CAUSE_IP`；`tc.exc_object(cfx, cause, ip, info)` 实参顺序不变（cause=CAUSE_ID、ip=CAUSE_IP、info=CAUSE_INFO）。
3. `grep CG4_PREV_IP idl/` 为 0；未改其它工具/签名/依赖/IDL 语义。
4. 真执行核验：`trap_ciii_cfx` 产生 14 条非空 exc；注入回退产生可达 `AttributeError`，还原回绿，非恒真。
**判决**：无需修改；状态置 `待验收`。

### 第 1 轮 reviewer 验收

**重跑记录（本人执行，退出码取 `cmd; echo $?`）**
1. 重跑运行期证据目录内 `run.sh` ⇒ **rc=0**，17 项 PASS：静态 3 项、`build8/8`、`idl_check_trace 8/8`（共 6806 条指令记录）、`trap_ciii_cfx` 14 条非空 `exc`、4 门控 rc=0、`self-test 217/217`、注入段全 PASS。
2. 不经脚本直跑：`make check-idl-sync|check-idl-parse|check-idl-exec-anchor|check-manifests-guard` ⇒ 各 **rc=0**；`python3 idl/tools/idl_exec.py --self-test` ⇒ **rc=0**（217/217）。
3. `grep -rn CG4_PREV_IP idl/` ⇒ rc=1（0 命中）；`git diff --name-only` 仅 `idl/tools/idl_exec_trace.py` + 本任务书（3 增 3 删，仅 docstring 新序 + 第 59 行 `CG4_CAUSE_IP`）；无未跟踪残留、无 `__pycache__`、`check-no-residue` rc=0。
4. **独立注入**：`cp` 备份 md5 `8cf9c5e9…` → 改回 `CG4_PREV_IP` md5 `fce8fe8d…` → 重跑同一 `run.sh` ⇒ **rc=1**（`idl-CG4_PREV_IP-count` FAIL 命中 1、`trace-no-AttributeError` actual=8、`evidence: FAIL`）；`cp` 还原 md5 回 `8cf9c5e9…`（相等）⇒ 重跑 **rc=0** 回绿。
5. 主工作树执行同一 `run.sh` ⇒ **rc=2** 拒绝（`refusing to run in the main worktree`）。

**失败项（阻断）**
- `make check-knowledge-refs` 在本工作树 **rc=2**：`具体路径 (不可复现): 1` → 本任务书第 57 行写了 `.work/**` 具体证据路径；主工作树同命令基线 **rc=0 PASS**，即本任务把 L1 门控打红。违反本任务约束（第 37 行「任务书不写运行期绝对路径 / `.work/**` 具体路径」）与 AGENTS §5 引用判据。

**判决：Needs Revision** —— 代码改动本身已全部核验通过，无需重做；仅需改本任务书两处措辞：第 57 行证据路径改「运行期证据目录内的 `run.sh`」、第 65 行③ 的临时目录绝对路径改「运行期临时目录」，改后 `make check-knowledge-refs` 应 rc=0 即可复验通过。另记非阻断：`check-temp-dirs` rc=2（4 项陈旧目录）在主树基线同样 rc=2、错误集逐行相同，与本任务无关。

### 第 2 轮 reviewer 验收

1. **路径措辞**：任务书全文扫描各类运行期绝对路径与家目录形（含 `.work/` 前缀、临时目录前缀、家目录前缀）——仅剩通配形 `.work/**`（第 37/67/90 行，均被门控豁免），无具体路径；第 57 行已改「运行期证据目录内的 `run.sh`」、第 65 行③ 已改「运行期临时目录」。
2. **门控**：`make check-knowledge-refs` ⇒ 本人重跑 **rc=0**，`具体路径 (不可复现): 0`、`结果: PASS`，无本任务命中（第 1 轮为 rc=2）。
3. **证据**：运行期证据目录内 `run.sh` 本人重跑 ⇒ **rc=0**（`evidence: PASS`，8/8、6806 条、exc 14、self-test 217/217）；该脚本 md5 `720ca997…` 与第 1 轮一致，未被改动。
4. **代码未动**：`idl_exec_trace.py` md5 仍 `8cf9c5e9…`，`git diff` 仍仅 3 增 3 删（docstring 新序 + 第 59 行 `CG4_CAUSE_IP`）；`grep -rn CG4_PREV_IP idl/` rc=1（0 命中）；`git status` 仅本任务书 + `idl_exec_trace.py`。
**判决：Accepted** —— 第 1 轮唯一阻断项已消除，验收标准 1–5 在本人重跑下全部通过，约束无违反。
