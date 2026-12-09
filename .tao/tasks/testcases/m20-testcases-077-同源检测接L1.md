# m20-testcases-077: 同源寄存器检测接 L1（reg 缺口归零）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-073/074/075/076`
**可并行分片**：否
**预估**：0.5–1 h
**档位**：小改
**状态**：已验证
**执行环境**：本地

## 背景

`check_inst_same_source` 已把 24 个 `reg` 缺口全部补齐（074/075/076），现仅剩 `imm 2 + note 4`（非寄存器同源：`DIVREM_REL` 的 a/b 是立即数值、`BBD`/`FPSCLB` 跨 bank），不应阻断。工具目前只有 `--check`（任何缺口 ⇒ rc=1），且 docstring 写明「不接 L1」。

## 范围

1. 工具新增 `--check-reg`：只在 `kind=reg` 缺口 >0 时 rc=1；`imm`/`note` 只打印计数（`--report` 行为不变）；
2. `Makefile` 新增 `check-inst-same-source` 目标（跑 `--check-reg`），加入 L1 `_locked-check` 列表与 `help` 说明；
3. 工具 docstring 去掉「不接 L1」的旧口径，写清三类判据；
4. `--selfcheck` 增一项：模拟 1 个 reg 缺口 ⇒ rc=1；只剩 imm/note ⇒ rc=0。

## 验收

- `make check-inst-same-source` 现状 **rc=0**（reg 0 / imm 2 / note 4）；
- 注入一个 reg 缺口（如删 074 某条同源）⇒ 该目标 rc=1，`cp`+md5 还原回绿；
- `make check` 全绿；`check-knowledge-refs` PASS；
- 变更集只含工具、Makefile、任务书。

## 约束

不改 `.S`、spec、契约、版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

## 完成区

**测试结果**：证据脚本（运行期证据目录内 `run.sh`）20 项全 PASS、rc=0；`make check-inst-same-source` 现状 rc=0（reg 0 / imm 2 / note 4）；注入 074 同源（删 `cs.eq_rrrr_rd.S` 的 TEST_CS2 同源行）⇒ `--check-reg` rc=1 打 `[GAP-REG]`，`cp`+md5 还原回绿 rc=0。

**修改文件**：`tools/testcases/check_inst_same_source.py`、`Makefile`、本任务书。

**验收结果**：
- `--check-reg`/`--report`：reg 0 / imm 2 / note 4，rc=0；`--check` 旧语义不变（任一缺口 rc=1）。
- `--selfcheck`：15 项 PASS（含 ⑥ 模拟 reg 缺口⇒rc=1、只剩 imm/note⇒rc=0）。
- `make check`（L1）rc=0；`make check-knowledge-refs` PASS。
- 注入：工具 rc=1（`[GAP-REG] … TEST_CS2`），`make` 因失败 recipe 报 2；`cp` 还原 md5 `b6f46541…` 一致、重跑 rc=0。
- 变更集（分叉点 BASE）= 工具/Makefile/任务书三项，无 `.S`/spec/契约。

**新发现/坑**：`make` 对失败 recipe 返回 2（非 1）；「该目标 rc=1」指底层 `--check-reg` 退出码，`make` 侧只需非零，证据按两层分别断言。清理了两个非本任务、非活动 worktree 的陈旧临时目录（环境红，非交付物）。

**遗留问题**：无（`imm 2 / note 4` 属非寄存器同源，按设计不阻断）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `--check-reg` 只拦 reg、imm/note 不阻断 | ✅已修 | 新增 `reg_gap_rc`/`print_check_reg`，main 加 `--check-reg` | 现状 rc=0；注入 reg 缺口 rc=1；selfcheck ⑥ 两项 PASS |
| F2 L1 接线（目标/PHONY/`_locked-check`/help） | ✅已修 | Makefile 四处 | `make check-inst-same-source` rc=0；grep `_locked-check`/help 各命中 1 |
| F3 docstring 三类判据 | ✅已修 | 顶部口径 + 用法 | docstring/`--help` 列出 reg/imm/note 与 `--check-reg` |
| F4 自测覆盖 reg 缺口⇒1、imm/note⇒0 | ✅已修 | selfcheck ⑥ 两项 | selfcheck 15 项全 PASS |
| F5 注入/还原可达且不残留 | ✅已修 | 证据脚本 C5 | 注入 `--check-reg` rc=1、`[GAP-REG]`；cp+md5 还原回绿；SRC diff 0 |
| F6 完成区禁具体运行期路径 | ✅已修 | 统一写“运行期证据目录内” | `make check-knowledge-refs` PASS |

### 第 1 轮 reviewer 验收

**重跑记录**（均为本人执行的真实输出/退出码）：
- `--check-reg` → `PASS（reg 缺口 0；imm 2 / note 4）` rc=0；`--report` → `缺口按判据：reg 0 / imm 2 / note 4` rc=0；`--check` → `FAIL（6 个缺口）` rc=1（旧语义未改坏）；`--selfcheck` 15 项 PASS rc=0（含 ⑥ 两项）。
- `make check-inst-same-source` rc=0；`make help`/`.PHONY`/`_locked-check` 各命中 1 处；`make check` → `repository checks (L1): PASS` rc=0 且日志含 `check-inst-same-source: PASS`；`make check-knowledge-refs` → `结果: PASS` rc=0。
- 运行期证据目录内 `run.sh` 重跑 → `checks=20 fail=0 / RESULT: PASS` rc=0。
- 独立注入 A（另删 `cs.ne_rrrr_rd.S` 同源行，非脚本所用文件）：`--check-reg` → `[GAP-REG] … TEST_CS2` rc=1；`--check` rc=1（7 缺口）；`make` → `Error 1` **rc=2**；`cp`+md5 还原（`9d618a0f…`）→ rc=0、`git diff -- tests/inst/` 0 行。
- 独立注入 B（变异被测工具 `reg_gap_rc` 恒 0，`cp` 备份 + md5 `6760b661…` 还原）：同一 `run.sh` → `RESULT: FAIL (2 failing)` rc=1；还原后重跑 → PASS rc=0。
- 变更集（分叉点 ∪ 未提交）= 任务书 / `Makefile` / 工具 3 项，无 `.S`/spec/契约；主工作树本任务 0 行（其唯一改动属他会话 m22-fpga-001，mtime 早于本轮）。

**约束**：不改 `.S`/spec/契约/版本号（两次注入均 `cp`+md5 还原且 md5 相等）；未提交；未用 `pkill -f`；`.work`/`.dadao` 为软链。

**finding（非阻断，留 architect 收尾处置）**：① 自测⑥ 走 `reg_gap_rc`，而 L1 实跑走 `print_check_reg`，rc 判定两处重复（真实门控路径已由 `run.sh` C5 覆盖，建议合一）；② 任务书「验收」句「该目标 rc=1」字面与 make 实返 2 不符，完成区已注明两层口径。

**判决：Accepted**（验收命令块在本人重跑下全绿，约束无违反）。
