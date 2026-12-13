# m23-qemu-002: integ049t 探针旧 cfx33 对照修正

**模块**：qemu
**项目里程碑**：M23
**依赖**：`m23-qemu-001`（cfx33 已在 Vast 实现）、`m23-gem5-002`（同）
**可并行分片**：否（单探针）
**预估**：0.5–1 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`tools/testcases/arch/min_rom_probe_integ049t.py::unimpl_cfx` 仍以 **cfx33** 作为「已分配未实现 cfx」对照；但 `m23-qemu-001`/`m23-gem5-002` 已在 Vast 实现 33。该探针当前不在自动门控（`ARCH_CFX_PROBES` 未被 `check-arch` 调用、`tests/arch.yaml` 无该 id），且因 `ISS-465`（debug 窗口护栏缺 `-dfilter`）当前跑不起来。

## 目标

1. 把该探针的「未实现 cfx」对照从 33 改为 **cfx1（jmon，已分配、非 reserved、两 profile 均未实现）**；同步注释/期望。
2. 全仓 grep `tools/testcases/arch/*` 与 `tools/qemu/*` 中「cfx33 当未实现」的旧对照，列出并修正同类（若存在）；`tests/inst`/`tests/arch` 的向量不动（已由 `m23-spec-001` 处理）。
3. 不改实现、不改 spec/契约。

## 验收标准

1. 探针中 cfx33 旧对照 0 处（grep）；cfx1 对照的期望与 `spec/Kaiwu §3`（未实现 cfx ⇒ CFXREG/ILLI）一致。
2. 静态检查：`python3 -m py_compile` 通过；能跑的等价检查 rc=0；`ISS-465` 阻塞的实跑如实记录（不伪绿）。
3. **可达 FAIL**：把对照改回 33 ⇒ 静态断言/grep 红；`cp`+md5 还原后回绿。
4. `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tools/testcases/arch/min_rom_probe_integ049t.py`（及同类探针，需逐条披露）；不 commit/push。

## 完成区

**测试结果**：通过 9/9 默认项 + 9/9 还原项；注入段 4 项语义断言（ast/list/grep/scope）全红、`py_compile` 仍绿，`cp`+md5 还原后回绿；`--inject` 总 rc=0。`--only unimpl_cfx` 实跑被 `ISS-465`（debug dump 缺 `-dfilter`）阻断，rc=1，如实记录、不伪绿。
**修改文件**：`tools/testcases/arch/min_rom_probe_integ049t.py`；本任务书；运行期证据目录内的 `run.sh`。
**验收结果**：探针 `grep -c cfx33` = 0；`--list` 的 `unimpl_cfx` = `cfx1 (jmon, allocated/unimplemented)`；AST 断言 `cinfo:3` = `cfx2rd cfx1 cg7 rc0 rd30`（`0x7A<<24 | 1<<18 | 7<<12 | 30`）。全仓同类旧对照：仅本探针 1 处（已改）；`min_rom_probe_044t.py:363-366`、`min_rom_probe_integ050t.py:1301-1314` 已在 `m23-qemu-001` 改 cfx1（未动）；`min_rom_probe_m23qemu001.py:614` 的 cfx33 是 **Tiny 未实现**（正确保留）；`tools/qemu/*` 0 处。`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
**新发现/坑**：① `ISS-465` 实跑阻断（`RunLimitError: debug dump without -dfilter`）已复现，探针不在自动门控。② 原注释保留字面 `cfx33` 会撞验收 grep，改述为「cfxha 33」后为 0。③ `py_compile` 产生的 `__pycache__/*.pyc` 会让全仓 grep 误命中，扫描须限源码后缀。④ `spec/Kaiwu §3` 与 `contract-see §3` 仍把 cfx1 列入 Vast 实现范围，与用户 2026-11-29 裁定、`tests/data/cfx` `not-applicable` 及 QEMU `dadao_cfxha_map`（无 1）冲突；本任务按任务书用 cfx1，未改 spec/契约，建议另立 follow-up 收口。
**遗留问题**：实跑仍受 `ISS-465` 阻塞，待其修复后补跑 `unimpl_cfx`；静态/注入证据已闭合。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 注释保留字面 `cfx33`，验收 grep 非 0 | ✅已修 | 注释改「cfxha 33」 | 默认段 `grep_probe_cfx33` 绿（0） |
| F2 scope 检查误命中 m23qemu001 的 Tiny 正确行 | ✅已修 | 断言「恰 1 条且属 m23qemu001」 | 默认绿；注入新增第 2 条 ⇒ 红 |
| F3 注入段期望红会污染全局 FAILED | ✅已修 | 拆 `expect_green`/`expect_red`，还原后重跑默认段 | `--inject` rc=0，phase-restore 9/9 绿 |
| F4 `__pycache__` 二进制导致 grep 假阳性 | ✅已修 | scope 扫描限 `*.py/*.sh/*.yaml/*.md` | 默认绿、注入红均稳定 |

#### 第 1 轮 reviewer 验收

**证据脚本审核**：`run.sh` 由 cwd `git rev-parse --show-toplevel` 推根并与主工作树首项比对，主工作树实跑输出 `refusing to run in the main worktree`、rc=2；6 条静态断言 + 3 条门控各有可达 FAIL，注入段写独立 phase 目录、`cp`+`md5` 还原，无恒真、无两支同果。

**独立重跑（仓库根，2026-12-09 14:23–14:29）**：
- `python3 -m py_compile` rc=0；`--list` rc=0 ⇒ `unimpl_cfx = cfx1 (jmon, allocated/unimplemented) cg7 rc0 read => CFXREG`；探针 `grep -c cfx33` = 0。
- `make check-tasks` / `check-knowledge-refs` / `check-dirs` rc=0/0/0（check-tasks 仅报告型「漏收尾 1」= 本任务待验收，不阻断）。
- 运行期证据目录内 `run.sh` 默认段 9/9 PASS、rc=0；`ISS-465` 实跑 rc=1 记 INFO（`RunLimitError: debug dump without -dfilter`），未伪绿。`run.sh --inject` rc=0：默认 9/9 + 注入 4 项语义红（ast/list/grep/scope）+ `py_compile` 仍绿 + 还原 md5 相等 + 还原段 9/9。
- AST 期望独立复算：`cfx2rd(1,7,0,30) = 0x7A<<24|1<<18|7<<12|0<<6|30 = 0x7a04701e`，与探针 `info_rd`/`cfx2rd` 定义一致；`CFXREG = 1<<2` 与断言相符。

**独立注入（reviewer 亲做，非脚本自注入）**：单点把 `cfx1 (jmon, allocated/unimplemented)` 改回 `cfx33 (llc, unimplemented)` ⇒ 同一 `run.sh` 默认段 4 项 FAIL（ast 报 `AssertionError: cfx33 (llc, unimplemented) ...`、list 行变 cfx33、grep=1、scope 命中 2 条）、总 rc=1；`cp` 还原后 md5 与注入前相等 ⇒ 重跑 9/9 rc=0。全程仅 `cp`+`md5`，未用 git checkout/restore/stash。

**约束核验**：① 只改探针 + 本任务书 2 项，与完成区一致；写本记录前 `git status -uall` 0 行、HEAD 仍 `c3379d1b5`（无新提交，分支无 upstream、未 push）。② 同类旧对照：`min_rom_probe_044t.py:366`、`min_rom_probe_integ050t.py:1314` 仅注释提及 cfx33、对照已是 `cfx2rd(1,0,0,5)`（m23-qemu-001 所改）；`min_rom_probe_m23qemu001.py:614` 为 Tiny 未实现 cfx33（正确保留，scope 恰 1 条且属该文件）；`tools/qemu` cfx33 = 0 处。③ 完成区 7 行 ≤30、无运行期路径。④ 未改实现/spec/契约。⑤ 验收前后快照逐行相同、两目标文件 md5 前后一致。

**Finding（非阻断，交 architect 定夺）**：`spec/Kaiwu §3` 与 `contract-see §3` 仍把 cfx1 列入 Vast 实现范围，与用户 2026-11-29 裁定、`tests/data/cfx` 矩阵 `not-applicable`、QEMU `dadao_cfxha_map`（无 1）冲突——既有 spec 漂移（本任务书明令不改 spec/契约），建议另立 follow-up 收口。

**判决：Accepted**（验收命令块在 reviewer 自己重跑下全绿，硬约束无违反）。

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 未验收，状态「待验收」）。
- 文件集对账：完成区「修改文件」2 项（`tools/testcases/arch/min_rom_probe_integ049t.py` + 本任务书）与 `git status -uall --short` 完全一致；「运行期证据目录内的 run.sh」为运行期产物、不入库；无漏提/多提/越界。
- 抽核门控全绿：`python3 -m py_compile` rc=0、`--list` rc=0（`unimpl_cfx` = `cfx1 (jmon, allocated/unimplemented)`）、`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；探针 `grep -c cfx33` = 0。
- 全仓同类旧对照 grep 复现：仅 `min_rom_probe_044t.py:366` 与 `min_rom_probe_integ050t.py:1314` 注释级 cfx33（已在 m23-qemu-001 改 cfx1，未动）；`min_rom_probe_m23qemu001.py` 的 cfx33 为 Tiny 未实现（正确保留）+ Vast trap 33 向量（正确，Vast 已实现 33）；`tools/qemu/*` 0 处。
- spec/契约漂移（不在本件修，交主会话）：`spec/Kaiwu §3` 与 `contract-see §3` 仍列 cfx1（jmon）在 Kaiwu-Vast 实现范围，与 QEMU `dadao_cfxha_map`（无 1，2026-11-25 移除）、RTL（无 cfx1）、`tests/data/cfx` 矩阵（not-applicable）冲突；本任务按任务书用 cfx1，未改 spec/契约，建议另立 follow-up。
- 验收后提交（正常提交，reviewer 第 1 轮 Accepted）：`588d75731` 第 1 轮验收记录。交叉复核：reviewer 独立重跑 `py_compile`/`--list`/`grep -c cfx33`/三门控 rc=0，AST 期望独立复算 `cfx2rd(1,7,0,30)=0x7A04701E`（与 `cfx2rd` 定义一致），独立注入（desc 改回 cfx33 ⇒ 4 项红 ⇒ `cp`+md5 还原 ⇒ 9/9），ISS-465 实跑 rc=1 如实记录未伪绿，Accepted 松紧合理。finding 1（Vast cfx1 漂移）已由主会话立 `m23-spec-004`、本件不修；finding 2（任务书「不 commit」约束 vs WIP 提交）属既有流程（engineer 不 commit、architect 提交），记录。
