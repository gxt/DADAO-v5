# m21-testcases-005: 剩余 4 站 `FAULT_NAMES`/`FAULT_CODES` 全域/误标

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-004`（3 driver 收缩，验收后派）
**可并行分片**：否（4 站分属不同 suite/unit，但同口径收缩、单写者）
**预估**：1–2 h（无同类、粗估）
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + 相关 suite/unit 复跑）

## 背景

`m21-testcases-003`/`-004` 已修 `run_libc_test_user.py` + 3 个 driver 的全域 `FAULT_NAMES`/`rc>128` 死分支。reviewer 发现仍有 4 站同模式未穷尽：

- `tests/ee-tiny/run_picolibc_tests_tiny.py`：`FAULT_CODES` 全域，733 行按 `machine fault CFX<..>` 判 blocked，注释把 0x86 当 CFX6；
- `tools/testcases/arch/run_m5_e2e.py`、`tools/testcases/unit/run_codegen_e2e.py`、`tools/testcases/unit/run_elf_e2e.py`：全域 `range(0x80,0xC0)`。

## 范围

1. 对上述 4 站按 003/004 同口径收缩/修正 `FAULT_NAMES`/`FAULT_CODES` 与 `rc > 128` 分支。
2. 不改 gem5 / `spec/` / `contracts/`；只改这 4 个文件。

## 接口规范

- 输入：4 个文件（`run_picolibc_tests_tiny.py` / `run_m5_e2e.py` / `run_codegen_e2e.py` / `run_elf_e2e.py`）、`m21-testcases-003`/`-004` 的口径。
- 输出：修正后的 4 文件 + 相关 suite/unit 分类复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改这 4 文件 + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 各站 signal/CFX 分类探针：guest signal 死亡不再笼统标 `CFX<..>`；`rc > 128` 分支可达（不再死分支）。
2. 现有 suite/unit 分类对照：picolibc tiny / m5 e2e / codegen e2e / elf e2e 的 known-fail / 分类口径不变或按新口径正确记录。
3. **注入**：把某站 `FAULT_NAMES`/`FAULT_CODES`/`rc>128` 分支改回（恢复死分支）⇒ 分类 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改这 4 文件（`tests/ee-tiny/run_picolibc_tests_tiny.py`、`tools/testcases/arch/run_m5_e2e.py`、`tools/testcases/unit/run_codegen_e2e.py`、`tools/testcases/unit/run_elf_e2e.py`）（+ 本任务书）；私有 gem5 树复跑，共享树只读；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若修正改变 existing known-fail 集合（原 `CFX<..>` 归类项），需用户确认新口径；先验并登记，不改判据语义。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **7/7 PASS rc=0**（4 站编译、分类探针 111/111、套件 A/B 25/25、旧行为负控 28/28 FAIL 即 rc=1）；`--inject` 段 **19/19 PASS rc=0**（4 站 md5 均变、注入后固定探针 111 项中 72 FAIL、旧行为探针 28/28、`cp`+md5 还原后 111/111 与 25/25 回绿）。活跑 A/B（同工具链同 qemu，固定侧 vs 分叉点基线侧）：m5 e2e 10/10、codegen e2e 19/19、elf e2e 5/5、picolibc tiny 代表集 20 例（17 pass + 3 excluded，一 suite 一代表）、`test-abort-failure` 1/1；五组套件逐例 class 零差异、固定侧无 reserved-cfxha 的 `CFX<..>`、128–192 出口仅该 should-fail 例（reason `should_fail`）。
**修改文件**：`tests/ee-tiny/run_picolibc_tests_tiny.py`（表收缩 + `guest_signal_death` + 抽 `classify_status` + 134 注释更正）、`tools/testcases/arch/run_m5_e2e.py`、`tools/testcases/unit/run_codegen_e2e.py`、`tools/testcases/unit/run_elf_e2e.py`（各：`_OTHER_CFX_HA` 收缩 + `guest_signal_death` + `classify_rc` 精确化）；本任务书。
**验收结果**：四站 other-cfx 只命名 DADAO-12 §1 实有 cfxHA（0-5,15,32,33,61-63），reserved 6-14/16-31/34-60 不再造名。141（带/不带 SE 日志、文本/路径）→ signal 13 非 CFX13；0x8F 带 signal15 日志→signal 15、无日志→CFX15；0x86/134→signal 6 非 CFX6（picolibc 活跑 `test-abort-failure` 实 rc=134 = 128+6，证实旧注释「monitor CFX6=0x86」错误）；0x81→CFX1、0xC1→CFXMEM、0xC8→ILLI 保持（picolibc 记 blocked，qemu 站记 fail）；0xC4→unrecognised machine-fault；sim_log 文本与路径两态均覆盖，且只取最后一条 signal 行。
**新发现/坑**：① 三个 e2e 站只跑 qemu，qemu 的 guest fault 走 monitor 段、从不打印 gem5 的 `DADAO SE: signal` 行——`guest_signal_death` 在这些站以 console/子进程输出作证据源，实际恒为「无证据」，分类靠 `128<rc<=192` 兜底；注释已写明，未伪造日志。② picolibc 的 verdict 原是 `classify_test` 内嵌闭包，无法从探针触达，已抽成模块级 `classify_status`（闭包仅转调）。③ picolibc `UNSUPPORTED_TESTS`（能力缺口 → blocked）排在信号判定之前，保持「能力缺口优先于故障通道」。④ 探针曾因把 picolibc should_fail 例当普通例调用而 FAIL，改为显式 `should_fail=True` 并断言其确在 `SHOULD_FAIL`。⑤ 默认段曾用残留 `.bak` 把工作树还原成改前的固定文件（空白行修正被回滚）：已清残留并以 md5 对齐证据目录固定快照后重跑两段。⑥ 128–192 窗口在 picolibc abort 例的 reason 是 `should_fail`，A/B 断言已接受该唯一解释，其它未解释出口仍 FAIL。
**遗留问题**：picolibc 只跑代表集（20 例，一 suite 一代表）+ `test-abort-failure`，未跑全量 3637 例；判「无 pass 退化」依据是同 case 逐例 class 对照（零差异）而非全量。T1 未触发（五组套件无既有 `CFX<..>` 归类项发生 class 变化）。另：`tests/shared/signature.py` 的 `fault_name` 仍对整个 0x80–0xBF 造 `CFX<..>` 名（同类站点，范围外未改），建议另立任务。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：逐行审查 4 站 diff（基线快照 vs 修改后）；用真实 SE signal 日志夹具（text/path、首末 signal 行）、注入旧全域表+关闭信号判定、活跑 6 组套件 A/B（固定侧 vs 分叉点基线侧）交叉验证；探针 expected 侧用 DADAO-12 §1 字面量而非被测表。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 picolibc verdict 是内嵌闭包，探针无法触达 | ✅已修 | 抽出模块级 `classify_status(name, rc, out, should_fail, expected_rc)`，闭包仅转调 | 探针 111/111；注入后该站分类探针全 FAIL |
| F2 「monitor CFX6=0x86」注释与事实不符 | ✅已修 | 改为 SIGABRT 134=128+6、0x86 是 reserved cfxHA 6 | picolibc 活跑 abort 例 rc=134 pass；探针 0x86→signal 6 无 CFX6 |
| F3 全域表给 reserved cfxHA 造名（141→CFX13） | ✅已修 | 4 站 `_OTHER_CFX_HA` 过滤（DADAO-12 §1） | 表断言 0x80–0xBF 恰 12 项、reserved 0 项；注入全域表后 FAIL |
| F4 `rc>128` 无法区分信号与未知故障码 | ✅已修 | 先查日志/表，再 `sig=rc-128≤64`→signal，否则 unrecognised | 141→signal 13；0xC4→unrecognised；0x8F 有/无日志两态 |
| F5 qemu 站没有 SE signal 日志，直接 regex 会假绿/假证 | ✅已修 | `guest_signal_death` 以 console/子进程输出为证据源并注明 qemu 恒无该行；两态探针直接覆盖 | 三 e2e 站探针 text/path/signal15 全 PASS；套件 128–192 窗口 0 例 |
| F6 注入须可达 FAIL 且非空、还原须 `cp`+md5 | ✅已修 | `inject.py` 恢复全域表 + 关闭信号判定，md5 前后必变；run.sh 以独立 phase 目录 | 注入后 72/111 FAIL；还原 md5 与基线相等；两段 rc=0 |
| F7 套件 A/B 的 128–192 断言把 should_fail 例当未解释 | ✅已修 | 断言接受 `should_fail` 唯一解释，其余仍 FAIL | 25/25 PASS；把固定侧 JSON 某例 reason 改成 `machine fault CFX13` ⇒ `pico-fixed-no-reserved-cfx-name` FAIL rc=1，`cp` 还原后 25/25 回绿 |
| F8 默认段被残留 `.bak` 回滚空白行修正 | ✅已修 | 清残留、以 md5 对齐证据目录固定快照、重跑两段 | 两段 rc=0；工作树 4 文件 md5 = 固定快照 md5 |

**判决**：全部 finding 已修，状态转「待验收」。

#### 第 1 轮 reviewer 验收

**方式**：只读复核；独立重跑证据脚本两段 + 主工作树守卫实跑 + **两处独立反例注入**（`cp` 备份 / md5 还原）+ 门控现场重跑。判决只依据我自己的输出与退出码。

**重跑记录**（均在任务 worktree 仓库根执行）：
- 运行期证据目录内 `run.sh` ⇒ `SUMMARY phase=default checks=7 failed=0` / `RESULT: PASS`，exit=0（4 站 `py_compile` rc=0；`classify-fixed checks=111 failed=0`；`suite-classification-ab checks=25 failed=0`；`dead-behaviour-control checks=28 failed=28 rc=1`）
- 运行期证据目录内 `run.sh --inject` ⇒ `SUMMARY phase=inject checks=19 failed=0`，exit=0（`inject-set-dead` 后 4 站 md5 均变；`injected-code-fails-fixed-classification checks=111 failed=72 rc=1`；`injected-code-reproduces-CFX13-CFX6 checks=28 failed=0`；`restore-md5-equal` 四值与注入前逐位相同；还原后 111/111、25/25 回绿）
- 主工作树里执行同一脚本 ⇒ `run.sh: refusing to run in the main worktree`，exit=2（仓库根判据有效，主树无写入）
- **独立注入 A**：把 `run_elf_e2e.py` 的表改回全域 ⇒ 探针 exit=1、6 条 FAIL（`elf_e2e-other-cfx-names-only-real-cfxha`、`-no-reserved-cfxha-named`、`-popen-no-log-signal13/-not-CFX13`、`-sigabrt-134-signal6/-not-CFX6`）；`cp` 还原 md5 相等 ⇒ `checks=111 failed=0` exit=0
- **独立注入 B**：把套件固定侧 JSON 某例 reason 改成 `machine fault CFX13` ⇒ `compare_suites.py` exit=1、`pico-fixed-no-reserved-cfx-name` FAIL；`cp` 还原 md5 相等 ⇒ `checks=25 failed=0` exit=0
- 门控：`make check-tests-index` rc=0（515 条 PASS）、`make check-scope` rc=0、`make check-tasks` rc=0（① 报本任务「完成区已填但待验收」，报告型不阻断）、`make check-knowledge-refs` rc=0（0 具体 `.work/**` 引用）

**约束核验**：① 范围——验收前后 `git status -uall` 均恰 5 项 = 4 站 + 本任务书，与完成区「修改文件」逐项相等；`components/`、`spec/`、`contracts/` 0 改动；我注入的 `.preinject` 已删净。② 表收缩与 `spec/DADAO-12` §1 逐字一致（实有 cfxha 0-5/15/32/33/61-63，reserved 6-14/16-31/34-60；`_OTHER_CFX_HA` 12 项），探针期望取 spec 字面量而非被测表。③ 调用点——4 站各仅 1 个 rc 判决点（picolibc 模块级 `classify_status`←闭包 `verdict`；三 e2e `classify_rc`←`build_and_run`，`--inject` 自测腿同走），无漏改的第二判决点。④ 顺序——picolibc `should_fail`/`UNSUPPORTED_TESTS` 先于故障通道（能力缺口优先），`test-abort-failure` 确在 `SHOULD_FAIL` 且活跑 rc=134 pass；三 e2e 各自保持原 `rc==expected` 相对次序。⑤ 证据真实——基线侧快照 md5 = `git show HEAD:<file>`（分叉点）、固定侧 = 工作树；活跑 m5 10/10、codegen 19/19、elf 5/5、pico 20（17 pass + 3 excluded）、abort 1/1 两侧一致；pico 复用键含 harness md5 ⇒ 两侧不串味（基线复用的是同版基线码的既有跑，非固定侧结果）。⑥ 任务书——完成区 6 行、自审 16 行（≤30/≤40），全文无 `.work/**`、无绝对运行期路径。

**非阻塞 finding（交 architect 终审/落账）**：F-a `tests/shared/signature.py:78 fault_name` 仍对 0x80–0xBF 全域造 `CFX<..>`，活调用方 2 处（`run_ansibench_tiny.py:492`、`run_picolibc_clock_probe.py:246`）⇒ 建议另立任务收口（本任务范围外，完成区已披露）。F-b picolibc 未跑全量 3637：分类改动为纯判定逻辑、探针已覆盖碰撞路径、代表集一 suite 一例，且小改档 1–2 h 预算内 ⇒ 合理，建议随里程碑全量跑再确认一次。F-c 三 e2e 站 `guest_signal_death` 的证据源在 qemu 下恒无该行（注释与完成区已披露），分类实际靠 `128<rc<=192` 兜底；将来接入 gem5 引擎时须把证据源改为 sim log。

**判决**：**Accepted** —— 验收命令块在我自己的重跑下全部通过（7/7、19/19、111/111、25/25、注入 72 FAIL、两处独立反例均 FAIL 且还原回绿、4 门控 rc=0），硬约束无违反；3 条非阻塞 finding 交 architect。
