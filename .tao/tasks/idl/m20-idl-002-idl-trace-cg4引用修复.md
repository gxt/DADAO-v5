# m20-idl-002: idl_exec_trace.py 的 cg4 取用引用修复（ISS-550）

**模块**：idl
**项目里程碑**：M20
**依赖**：`m20-idl-001`（已验证；其 cg4 布局迁移漏改本文件）
**可并行分片**：否（IDL 单写者，与 `idl_exec.py`/`idl_check_trace.py` 同组件）
**预估**：1 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待工程师自审 / reviewer 验收追加）
