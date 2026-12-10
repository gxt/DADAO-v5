# m20-integ-003: cfx 白名单死条目收口（ISS-m20-021）

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-gem5-006`（已验证，复位值 46/58→58/58）、`m20-testcases-020`（已验证，cfx1 jmon vast→not-applicable）
**可并行分片**：否（`run_probe.py` 的 `ACCEPTED_DIFFS` + `three-way-report.md` 单一语义）
**预估**：≤1 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景（ISS-m20-021）

`tools/integ/cfx3/run_probe.py` 的 `ACCEPTED_DIFFS` 有若干「死条目」——修复/裁定后不再匹配任何实测差异，却仍挂在
白名单里，会把真实回归归到已关闭 issue 下、掩盖回归。本件收口两类：

1. **gem5 复位（`ISS-m20-019`）**：两条 tiny×gem5 的 `hmon`/cfx3 与 `power`/cfx63 复位值条目
   （`cg=(0,1,2)`×`rc=(14,15)`×`field=reset`）。`m20-gem5-006` 已修复（复位检查点 46/58→58/58）。
   `m20-gem5-006` 审阅实测：注入复位回归后 `run_probe` 仍 `PASS diffs=12 accepted=12 fatal=0` ⇒ 死白名单掩盖回归。
2. **cfx1 jmon（`ISS-m20-017/018` 的 cfx1 部分）**：用户已裁「Vast 不实现 cfx1」，矩阵/适用性已由
   `m20-testcases-020` 改 `not-applicable`。两条 vast jmon 白名单条目（qemu `ISS-m20-017`、chipyard
   `ISS-m20-018`，`expected=ok`/`observed=CFXREG`）随之失效——期望已由 `ok` 变 `CFXREG`，永不再命中。

本件只删白名单条目 + 同步报告叙述，**不改任何引擎**（gem5/qemu/RTL/LLVM/linux）。

## 协同（与 `m20-gem5-007` 分工）

用户裁「Vast 不实现 cfx1」后，**gem5 仍实现 cfx1 是新的实现缺口**（非矩阵问题）：gem5 侧删除 Vast cfx1 由另立的
`m20-gem5-007` 处理（主会话会建）。本件只删 `ACCEPTED_DIFFS` 中两条 vast jmon 死条目，不动 gem5 引擎/补丁。
因此本件验收**不得**因 g0 的 gem5 jmon fatal 判红——复跑只用 `g1,g6`（见验收 1），jmon 清理以「条目已删 +
静态 grep 0」为判据。

## 目标

1. 删除 `ACCEPTED_DIFFS` 中两条 `ref=ISS-m20-019` 的 reset 条目（hmon/power）与两条 vast jmon 死条目
   （`ISS-m20-017/018` 的 cfx1 部分），使 gem5 复位回归与 jmon 语义变化都不再被白名单吞。
2. `three-way-report.md` 结论第 4 条改为「已由 `m20-gem5-006` 关闭」（保留历史说明）；第 1 条（jmon）与
   `render_report()` 代码双同步（not-applicable 裁定说明）；覆盖统计与差异清单的 gem5 reset 计数同步。
3. 注入复位回归可达 `FAIL`（不再被吞）、还原回绿；`check_cfx_coverage.py`、`check-knowledge-refs` 仍 rc=0。

## 范围（真源与落点）

- `tools/integ/cfx3/run_probe.py`：
  - 删除 `ACCEPTED_DIFFS` 两条 `ref=ISS-m20-019` 条目（现第 121–124 行 `hmon`、第 125–128 行 `power`；
    tiny×gem5、`cg=(0,1,2)`、`rc=(14,15)`、`field=reset`）及其上方描述性注释块（现第 118–120 行）。
  - 删除 `ACCEPTED_DIFFS` 两条 vast jmon 条目（现第 90–92 行 qemu `ISS-m20-017`、第 93–96 行 chipyard
    `ISS-m20-018`，`expected=ok`/`observed=CFXREG`）及其上方 cfx1 jmon 注释（现第 88–89 行）；第 85–87 行
    「局限」注释中 jmon 部分随之删/改写（「hmon/ptw 条目已收窄到具体 cg/rc」句保留）。
  - `render_report()` 结论第 4 条硬编码文本（现第 828–831 行）改为「已由 `m20-gem5-006` 关闭（保留
    DADAO-12 §3.1–§3.3 2/0 与 Kaiwu §2 的历史说明）」。
  - `render_report()` 结论第 1 条硬编码文本（现第 821–822 行）补「2026-11-29 用户裁定 Vast 不实现 cfx1，
    矩阵/适用性已改 not-applicable；本节保留当时实测」说明（与 checked-in 报告第 1 条一致）。
- `tests/data/cfx/three-way-report.md`：
  - 结论第 4 条（现第 36 行）改为「已由 `m20-gem5-006` 关闭（保留历史说明）」。
  - 覆盖统计 tiny×gem5 复位检查点 `58（PASS 46）` → `58（PASS 58）`（现第 11 行）。
  - 差异清单 4 条 `ref=ISS-m20-019`（现第 58–61 行）移除或标注「已由 `m20-gem5-006` 关闭」。
  - 结论第 1 条（现第 33 行）已含 jmon 裁定说明（`m20-testcases-020` 手加），核与 `render_report()` 代码一致。
- 若 `tools/integ/cfx3/README.md` 或 probe 输出有相关计数，同步（README 当前未枚举 reset/jmon 条目，工程师核后确认）。

## 约束

独立 worktree（分支 = `m20-integ-003`）；不提交 git；不改 `spec/`、`.tao/contracts/`、引擎（含 gem5 补丁）、内核、
`Makefile`、矩阵、`tools/integ/check_cfx_coverage.py`；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、
无运行期路径；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 验收（逐条贴真实 rc）

1. 复跑 `python3 tools/integ/cfx3/run_probe.py --groups g1,g6 --engines qemu,gem5,chipyard --machines vast,tiny`
   应 `fatal=0` 且 `accepted` 数较删除前下降（预计降 12 个 gem5 reset 采样点；RTL mode rows `ISS-m20-018` 仍开、
   保留 accepted）；`--from-json` 重出报告 md5 稳定（连跑两次一致）。
   **jmon 清理判据（静态，不跑 g0）**：`ACCEPTED_DIFFS` 中 vast jmon 两条已删；`grep -n "jmon" tools/integ/cfx3/run_probe.py`
   在 `ACCEPTED_DIFFS` 段无残留；gem5 侧删 Vast cfx1 由 `m20-gem5-007` 承接，本件不因 g0 gem5 jmon fatal 判红。
2. 注入 gem5 复位回归（或等价：临时改矩阵 reset 期望制造 reset 差异）⇒ `run_probe` 应 `FAIL`/`fatal`，
   不再被白名单吞；`cp`+md5 还原 ⇒ 回绿。
3. `python3 tools/integ/check_cfx_coverage.py` rc=0；`make check-knowledge-refs` rc=0。
4. 证据脚本 = 运行期证据目录内 `run.sh`（含注入/还原对账）；完成区说明「结论第 1/4 条为代码与 checked-in 报告双同步」。

## 完成区

**测试结果**：证据脚本 20/20 检查 PASS（EVIDENCE: PASS，rc=0）。`--groups g1,g6 --engines qemu,gem5,chipyard --machines vast,tiny` 复跑 PASS diffs=174 accepted=174 fatal=0（全为 chipyard ISS-m20-018；reset/jmon diff 均 0）；连跑两次报告 md5 同为 3e22d630…。
**修改文件**：`tools/integ/cfx3/run_probe.py`（删白名单 4 条：gem5 reset×2、vast jmon×2；同步结论第 1/4 条与旧「待裁定」注释）、`tests/data/cfx/three-way-report.md`（第 4 条改「已由 m20-gem5-006 关闭」、tiny×gem5 58（PASS 58）、删 4 条 ISS-m20-019 差异行）、`tools/integ/cfx3/README.md`（旧「jmon 适用性待裁定」改为已关闭条目不保留）。未整份 `--from-json` 重出。
**验收结果**：`check_cfx_coverage.py` rc=0；`make check-knowledge-refs` rc=0。删除条目数=4（ast 对照 HEAD 模块 13→9，current jmon=0、ISS-m20-019=0）。注入（临时矩阵 tiny/hmon cg0 rc14 reset 2→3，md5 4adf40f9…）对照：HEAD 白名单 PASS accepted=1（被吞），收口后 FAIL diffs=1 accepted=0 fatal=1（报 `cg0 rc14 reset` DIFF），还原后仓库矩阵 md5 fd54f3a5… 不变且回绿 PASS。accepted 前后：normal 174→174；注入 1→0。
**新发现/坑**：预估的「accepted 降 12」现场不成立——m20-gem5-006 已修复，tiny×gem5 reset 58/58，12 个 reset 采样点差异本就不存在；白名单危害只能由注入复位差异显现（before 被吞→after fatal）。报告差异清单保留 cfx1 jmon 6 行（结论第 1 条已声明「本节保留当时实测」），本件未动。
**遗留问题**：无。g0（gem5 Vast cfx1）按协同约定未跑，由 `m20-gem5-007` 另修；jmon 清理以静态判据为准。

## 审阅记录

#### 第 1 轮 engineer 自审
逐行核对三文件 diff；白名单用 `ast` 解出条目对照 HEAD 模块（13→9）；复跑两遍（报告 md5 稳定）。
- finding：死条目是否真删净 → ✅ 已修，`run.sh` static 检查 removed=4、current jmon/ISS-m20-019 均 0。
- finding：结论第 1/4 条代码与入库报告是否一致 → ✅ 已修，`--from-json` 生成报告与 checked-in 对应行逐行相等（report-code-sync PASS）。
- finding：复位回归是否仍被吞 → ✅ 已修，HEAD 模块 accepted=1 PASS vs 收口后 fatal=1 FAIL；还原回绿。
- finding：`run_probe.py` 顶部旧「cfx1 jmon 适用性待裁定」与 `cfx3/README.md` 旧述 → ✅ 已修（改为已关闭条目不保留）。
- finding：报告差异清单 cfx1 jmon 6 行仍是「已登记」口径 → ⏸ 延后：任务只要求同步 gem5 reset 4 行与结论第 1 条；清单是 m20-integ-002 快照，改动需连带 render_report 生成逻辑，另案处理。
- finding：未跑 g0 / 未改 spec、契约、矩阵、引擎 → ✅ 符合任务协同与范围（`git status` 仅 3 个文件）。

#### 第 1 轮 reviewer 验收
**重跑（本 worktree、相对路径；证据 = 运行期证据目录内 `run.sh`，我独立执行 3 次）**
- 第 1 次：`EVIDENCE: PASS` rc=0，20/20 —— `static current_total=9 baseline_total=13 removed=4 current_dead=0`、`check-cfx-coverage rc=0`、`check-knowledge-refs rc=0`、`probe-g1g6 PASS diffs=174 accepted=174 fatal=0`、`probe-derived reset_diffs=0 jmon_diffs=0`、`inject-setup injected_md5=4adf40f9…`、`baseline-whitelist-swallows rc=0 accepted=1`、`inject-reset-not-swallowed rc=1 DIFF tiny/gem5 hmon cg0 rc14 reset`、`inject-after accepted=0 fatal=1`、`matrix-restored md5=fd54f3a5…`、`restore-green diffs=0`、`from-json-md5-stable 3e22d630…`、`report-untouched md5=b9b6308f…`、`report-code-sync PASS`。
- **独立注入反例（改被测产物，非 engineer 自检）**：注入前 `cp` 备份至临时目录（md5 `88b8a930…`、mtime 1795935810）；把 2 条 `ISS-m20-019` reset 条目塞回 `ACCEPTED_DIFFS`（注入后 md5 `e7dc64ee…`）⇒ 同一 `run.sh` → `EVIDENCE: FAIL` rc=1，含语义 FAIL：`inject-reset-not-swallowed want_rc=1 actual_rc=0 (accepted=1)`、`inject-fatal-row FAIL`、`static removed=2 != baseline dead=4`。还原前复查备份 md5 仍 `88b8a930…` ⇒ `cp` 回，实测 md5 `88b8a930…` 与注入前相等；复跑 → `EVIDENCE: PASS` rc=0。全程未用 git checkout/restore。
- 单跑：`python3 tools/integ/check_cfx_coverage.py` rc=0；`make check-knowledge-refs` rc=0（`结果: PASS（0 悬空小节级互指）`）。
**约束核验**
1. 删 4 条 ✅：ast 对照 HEAD 模块 13→9，`current_dead=0`、jmon=0、ISS-m20-019=0；`grep -n "jmon" run_probe.py` 仅第 80 行（「已关闭条目不在此保留」注释）与第 798 行（结论第 1 条），`ACCEPTED_DIFFS` 元组内 0 条、`ISS-m20-019` 全文 0 处。
2. 危害可证 ✅：同一注入 before（HEAD 白名单模块，md5 `2478d01c…` = `git show HEAD:tools/integ/cfx3/run_probe.py`）accepted=1 PASS 被吞；after accepted=0 fatal=1 FAIL；还原 `diffs=0 accepted=0 fatal=0`。
3. g1,g6 ✅：`PASS diffs=174 accepted=174 fatal=0`；results.json 现场统计 ref 全 `ISS-m20-018`（chipyard tiny 117 + vast 57），reset/jmon diff 均 0；两次报告 md5 同 `3e22d630…`；未跑 g0（脚本只跑 g1,g6 与注入 g1）。
4. 报告双同步 ✅：结论第 1/4 条代码生成行与入库行逐行相等（我方 diff 实测 EQ）；入库 tiny×gem5 `复位检查点 58（PASS 58）`、`ISS-m20-019` 行 0、`PASS 46` 行 0、第 4 条 `已由 m20-gem5-006 关闭` 1 处；`--from-json` 后入库报告 md5 仍 `b9b6308f…`（=验收前快照），未被覆盖。
5. 范围 ✅：`git status --porcelain -uall` 仅 4 文件（`tools/integ/cfx3/run_probe.py`、`tests/data/cfx/three-way-report.md`、`tools/integ/cfx3/README.md`、本任务书）；无引擎/矩阵/spec/契约/Makefile 改动；分支 `m20-integ-003`，HEAD 仍 `aee52ddd5`，无新提交。
6. 门控与残留 ✅：`check_cfx_coverage` rc=0、`make check-knowledge-refs` rc=0；完成区 5 段（≤30 行）；快照对账：3 个代码/数据文件 md5 与验收前逐一相等（`88b8a930…`/`b9b6308f…`/`3b398b16…`），仅本任务书因本记录变化。
**判决：Accepted**（小改档；完成区数字与我方重跑一致：20/20、174/174/0、`3e22d630…`、13→9）。遗留（不阻断）：差异清单仍留 cfx1 jmon 6 行，engineer 已记延后、任务书未要求改。
