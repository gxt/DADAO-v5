# m21-testcases-020: 剩余 4 处退出分类内嵌收口（018 reviewer 建议）

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-019`（同模块 testcases 串行；019 合入后）
**可并行分片**：否（`tdd/` 单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m21-testcases-018` reviewer 遗留：范围外仍有 4 处同口径内嵌退出分类实现——`tdd/ee-user/run_libc_test_user.py`（签名 `(case, rc)`）及 `tdd/tools/arch/run_m5_e2e.py`、`tdd/tools/unit/run_codegen_e2e.py`、`tdd/tools/unit/run_elf_e2e.py`；建议另立收口任务，使 `classify_guest_exit`/`guest_signal_death` 口径全仓统一。

## 目标

1. 盘点 4 处内嵌实现与 `tdd/shared/signature.py` 的 `classify_guest_exit`/`guest_signal_death`/`classify_exit` 差异；确认 `run_libc_test_user.py` 的 `(case, rc)` 签名与分类字面量兼容路径。
2. 收敛 4 处到共享实现（必要时给共享 helper 增参数/适配器，不破坏既有调用方），保持各工具输出格式/判据/状态映射不变；不改变 017/018 已确立的 signal/CFX15 口径。
3. 补一致性 A/B 探针与可达 FAIL（覆盖 4 个调用方）；更新 `tdd/shared/README.md`。

## 验收

1. 4 处改接共享实现后，代表/窗口/碰撞/保留码字面量与分叉点基线逐格零差异（现场 A/B 覆盖计数给出）；重复逻辑消除（diff 证据）。
2. 可达 FAIL：改共享规则或漏接任一调用方 ⇒ 探针/断言红；`cp`+md5 还原绿。
3. 门控：`check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs`、`check-tests-index`、`check-interface`、`check-run-artifacts`、`check-semihosting-timebase` 等 rc=0；`sdd/` 0 改；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据固定运行期证据目录 `run.sh`（默认/探针/回归/注入/门控）+ 日志/`*_EXIT`；主树执行拒绝 rc=2；不改 `sim/gem5`、`sdd/`。

## 约束

- 只改 `tdd/**` + 任务书；不改 `sdd/`/gem5；不改变输出格式/判据口径。
- 若某调用方分类口径确有差异且合并会改行为，先列差异写「待裁定」，不擅自统一。

## 待裁定

- 无。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **17/17 PASS rc=0**（5 文件 `py_compile`、`git diff --check`、变更集范围/`sdd/` 0 改、4 调用方去重删 265 行、A/B 探针 21/21 现场 54,540 格逐格零差异、4 CLI `--help`、8 门控 rc=0）；`--inject` 段 **12/12 PASS rc=0**（改共享分类优先级 ⇒ 探针 8 FAIL；libc 调用方换回基线 ⇒ 探针 6 FAIL 且行为 A/B 仍零差异；两式 `cp`+md5 还原后探针 21/21 回绿）。
**修改文件**：`tdd/ee-user/run_libc_test_user.py`、`tdd/tools/arch/run_m5_e2e.py`、`tdd/tools/unit/run_codegen_e2e.py`、`tdd/tools/unit/run_elf_e2e.py`、`tdd/shared/README.md`、本任务书。
**验收结果**：差异盘点：4 处内嵌表/正则/窗口与共享逐项同口径（monitor 0xC0–0xFF cause index、other cfx 仅实有 cfxHA 0-5/15/32/33/61-63、`128<rc<=192`、仅末条 signal 行、路径/文本两态）；差异仅为调用形状与 reason 措辞——libc 为 `(case, rc)` 适配 + `guest exit 0x.. (machine fault X); first error: ...`、m5/elf 先比 expected、codegen 先判故障、m5 兜底 `rc=N != expected M`、其余 `exit code mismatch`；均以适配器/reason 重组/原次序保留，分类字面量与基线逐格零差异（libc 分类 7,272 + libc 信号适配 3,636 + m5/codegen/elf 各 14,544 = 54,540 格；字面量 76 例）。门控 `check-knowledge-refs`/`check-index-blobs`/`check-manifests-guard`/`check-task-number-refs`/`check-tests-index`/`check-interface`/`check-run-artifacts`/`check-semihosting-timebase` 全 rc=0；`sdd/` 0 改；未提交未 push；主工作树执行拒绝 rc=2。
**新发现/坑**：① `cp` 还原与注入落在同一秒且文件大小相同时，Python 复用注入期的 `.pyc` 会让探针在还原后仍见旧行为；证据脚本改为探针前删共享 `__pycache__` 且 `PYTHONDONTWRITEBYTECODE=1`。② libc 的 `guest_signal_death(case, rc)` 与实际调用形状绑定，保留同名适配器转调共享，不改既有签名。③ `run_elf_e2e.py` 删内嵌 `GUEST_SIGNAL_RE` 后 `import re` 成孤儿，已删。
**遗留问题**：仅判定逻辑 A/B 探针与 CLI 冒烟，未重跑 m5/codegen/elf/libc 全量端到端套件（纯分类接线、54,540 格 A/B 零差异），全量交 `longrace`；**非阻断 finding 处置（记档，不返工）**：① `ab_check` 失配计数被 `len(mismatches)` 上限 5 截断，只影响报告数字不影响判定；② `run.sh` 须从仓库根调用（先进入证据目录 `.work` 软链会因 cwd 解析到主树而 rc=2）；③ `check-patch-tree`（gem5 10 problem）与 `check-test-artifacts`/`check-temp-dirs`/`check-private-dirs` 基线红与主树逐行相同、与本件无关；**021 可派**（019 已合入 + 020 合入即满足）。

## 审阅记录

#### 第 1 轮 engineer 自审
**方式**：逐行审计 4 调用方与共享 `signature.py`；分叉点基线源快照做全退出码×日志×期望矩阵 A/B；reason 字面量逐条核对；双向注入（改共享规则/漏接 libc）并 `cp`+md5 还原；实跑门控与主树拒绝。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 4 处内嵌分类表/正则/窗口重复 | ✅已修 | 删 4 份内嵌表/函数（libc 保留 `(case, rc)` 薄适配器），改调共享 `classify_guest_exit`/`guest_signal_death`/`fault_name`；4 调用方共删 265 行 | `dedup-diff-reduction` PASS；探针 dedup 3 项 PASS |
| F2 libc `(case, rc)` 签名与共享 `(sim_log, rc)` 不同 | ✅已修 | 保留 `guest_signal_death(case, rc)` 适配器转调共享；`iss255_guest_sigbus` 调用方零改 | `ab-libc-signal-adapter` 3,636 格 0 diff；`wiring-libc-signal-adapter` PASS |
| F3 libc fault reason 语序/后缀与共享 note 不同 | ✅已修 | fault 分支用 `signature.fault_name(rc)` 重组原字面量；signal/unrecognised 追加 `; first error:` | `literal-libc` 16 例 PASS；`literal-libc-adapter` 6 例 PASS |
| F4 m5/elf 先比 expected、codegen 先判故障次次序不同 | ✅已修 | 各自保留原判定次序，仅替换分类分支为共享 `classify_guest_exit` | 3 组 A/B 各 14,544 格 0 diff；字面量含 `expected==rc` 次序用例 |
| F5 小退出兜底措辞各异 | ✅已修 | m5 保留 `rc=N != expected M`，codegen/elf 保留 `exit code mismatch` | `literal-m5/codegen/elf` 各 18 例 PASS |
| F6 `run_elf_e2e` 删 `GUEST_SIGNAL_RE` 后 `re` 成孤儿 | ✅已修 | 删未使用 `import re` | `py_compile` 5 文件 PASS；4 CLI `--help` PASS |
| F7 还原同秒同大小可能命中注入期 `.pyc` 假红 | ✅已修 | 探针前删共享 `__pycache__` 且禁写字节码 | `--inject` 还原后探针 21/21 回绿、12/12 PASS |
| F8 漏接调用方/改共享规则须可达 FAIL | ✅已修 | 静态去重 + 模块身份 + 行为哨兵 + 全矩阵 A/B；双向注入且 FAIL 集精确 diff | shared-rule 恰 8 FAIL；unwire-caller 恰 6 FAIL；还原绿 |

**判决**：全部 finding 已修，状态转「待验收」。

#### 第 1 轮 reviewer 验收
**方式**：只读复核（`HEAD=7705606d0` 未动、无提交、无 push）；判决全部基于本人执行的命令与退出码。
**重跑记录**（任务 worktree 仓库根执行）：
- 运行期证据目录内 `run.sh`（默认段）⇒ `SUMMARY phase=default checks=17 failed=0` / `RESULT: PASS` / `EXIT=0`：5 文件 `py_compile`、`git diff --check`、变更集=期望 6 文件且 `sdd/` 0 改、dedup 删行断言 PASS、A/B `cells=54540`（7272+3636+14544×3）零差异、字面量 76 例、4 CLI `--help`、8 门控 rc=0。
- 运行期证据目录内 `run.sh`（`--inject` 段）⇒ `SUMMARY phase=inject checks=12 failed=0` / `EXIT=0`：shared-rule 注入 `probe failed=8` 且 FAIL 集与期望 `diff` 一致、unwire-caller 注入 `failed=6`、两式 `restore-*-md5-equal` 且还原后 `failed=0`。
- 主工作树执行 ⇒ `run.sh: refusing to run in the main worktree (<主仓路径>)`，rc=2。
- 基线绑定：证据目录 `baseline-src/` 4 文件 md5 与 `git show 7705606d0:<path>` 逐个相等（分叉点=HEAD），A/B 非自比。
- 独立注入（本人把 `tdd/tools/unit/run_elf_e2e.py` 的共享调用改为 `(None, "")`）⇒ 探针 `SUMMARY checks=21 failed=4` rc=1（ab-elf / literal-elf / dedup-callers-call-shared / wiring-elf-classify）；`cp` 还原后 md5 与注入前相等，探针 `failed=0` rc=0。
- 对运行期证据目录内 `probe_classify.py` 直接执行（`--repo-root <仓库根>`、`--baseline-dir <运行期证据目录>/baseline-src`、`--phase-dir <临时目录>`）⇒ `failed=0 cells=54540` rc=0。
- L1：`make check` 止于 `check-patch-tree`（gem5 段 10 problem）；主树同命令同 10 条、问题行 `diff` **IDENTICAL** ⇒ 基线红。其后 63 项 L1 目标逐个重跑，仅 `check-test-artifacts`/`check-temp-dirs`/`check-private-dirs` 红，主树同命令同条目 ⇒ 基线红（陈旧临时目录、任务私有运行目录与测试产物未归属目录）。
- `check-task-number-refs` report-only rc=0；任务书无 `.work`/`/tmp`/宿主绝对路径；完成区 5 行 ≤30、engineer 自审 12 行 ≤40；台账「进行中」行含派单时间。
**约束核验**：变更集=6 文件（断言现场派生，与「修改文件」逐项对账）✓；`sdd/` 0 改 ✓；未提交未 push（`git ls-remote --heads origin m21-testcases-020` 空）✓；状态 `待验收` ✓；判定次序（m5/elf 先 `expected`、codegen 先故障）、libc `(case, rc)` 适配器与 `; first error:` 后缀、`<0x80`/128+signo 窗口/`unrecognised` 兜底与基线逐格零差异 ✓；4 调用方无残留内嵌实现（`GUEST_SIGNAL_RE`/`_OTHER_CFX_HA`/`_MONITOR_FAULT_NAMES`/`FAULT_NAMES =` 全仓 0 命中）、`run_elf_e2e` 的 `re` 已删且无其它 `re.` 用法 ✓；4 模块实测 `signature.__file__` 均指向 `tdd/shared/signature.py` ✓；共享 `signature.py` 0 改 ⇒ 017/018 调用方无回归面，`classify_exit` 7 条字面量 PASS ✓。
**非阻断 finding**：① `ab_check` 失配计数被 `len(mismatches)` 上限 5 截断，只影响报告数字不影响判定；② `run.sh` 若先进入证据目录（`.work` 为软链）再执行会因 cwd 解析到主树而 rc=2，须从仓库根调用；③ `check-patch-tree`（gem5）与三项陈旧目录门控为基线红，交 architect 登记。
**判决**：**Accepted** —— 快检查全量本人重跑 + 长跑证据输入绑定 + 独立注入红/还原绿全过；全量端到端按分档交 `longrace`。021 依赖「019 已合入 + 020 合入后」，020 合入即可派；除上述基线红外无遗留。
