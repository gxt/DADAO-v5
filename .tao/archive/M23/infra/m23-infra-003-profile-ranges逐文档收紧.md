# m23-infra-003: profile-ranges 从并集收紧为逐文档一致

**模块**：infra
**项目里程碑**：M23
**依赖**：`m23-infra-002`（并集门控）、`m23-spec-005`（Kaiwu §3 已列 cfx33）
**可并行分片**：否（单检查器）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`m23-infra-002` 的 `profile-ranges` 把 `spec/Kaiwu §3` 与 `contract-see §3` 的实现范围取**并集**再与矩阵比较；当时因 Kaiwu 缺 cfx33 而采用并集绕过。`m23-spec-005` 已把 cfx33 补进 Kaiwu，两份文档现在应与矩阵**逐文档一致**。并集会掩盖「单文档缺失但另一文档补偿」的漂移（reviewer F1）。

## 目标

1. 把 `profile-ranges` 收紧为**逐文档比较**：
   - `Kaiwu §3` 的 Tiny/Vast 集合 == `applicability` 的 tiny/vast `implemented` 集合；
   - `contract-see §3` 的 Tiny/Vast 集合 == 同上；
   - 任一侧缺失/多出都红，并分别打印 `kaiwu-tiny/kaiwu-vast/contract-tiny/contract-vast` 差异。
2. 保留现有解析（否定括注、`cfx2rd/cfx2rc` 边界）与「解析失败/空集 ⇒ 红」。
3. 更新 `tests/data/cfx/README.md` 检查器清单（如描述「并集」需改为「逐文档」）。

## 验收标准

1. `check_cfx_coverage.py` rc=0；`PASS profile-ranges` 输出逐文档两侧一致（Tiny `{3,63}`、Vast `{0,2,3,4,5,15,32,33,61,62,63}`）。
2. **可达 FAIL ×3**：① 只删 Kaiwu 的 cfx33 ⇒ 红（并集版本会绿，证明收紧生效）；② 只给 Kaiwu 加 cfx1 ⇒ 红；③ 只删 contract-see 的 cfx33 ⇒ 红；`cp`+md5 还原后均回绿。
3. 旧检查 10 项仍 PASS（11/11）；`check-dirs`/`check-knowledge-refs`/`check-tasks` rc=0。
4. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tools/testcases/integ/check_cfx_coverage.py`（必要时 README 一行）；不改 spec/契约/矩阵数据；不新增 L1 挂载。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-infra-003/`。

## 完成区

**测试结果**：`check_cfx_coverage.py` rc=0，11/11 PASS；`profile-ranges` 逐文档：kaiwu tiny={3,63} vast={0,2,3,4,5,15,32,33,61,62,63}，contract tiny/vast 同，applicability 同（期望集合现场从 TSV 派生，不写死）。可达 FAIL ×3：① Kaiwu Vast 删 cfx33 ⇒ rc=1、`kaiwu-vast ... missing {33}`（同注入下 `m23-infra-002` 并集版仍 rc=0，证明收紧生效）；② Kaiwu Vast 加 cfx1 ⇒ rc=1、`kaiwu-vast ... extra {1}`；③ contract-see 删 cfx33 ⇒ rc=1、`contract-vast ... missing {33}`；三路均 `cp`+md5 还原后回绿 rc=0。运行期证据目录内 `run.sh`：29/29 PASS、`EVIDENCE: PASS`。
**修改文件**：`tools/testcases/integ/check_cfx_coverage.py`（`profile_ranges` 改逐文档比较 + docstring）、`tests/data/cfx/README.md`（检查器清单一行）、本任务书。
**验收结果**：`make check-dirs` rc=0；`make check-knowledge-refs` rc=0；`make check-tasks` rc=0；`python3 -m py_compile` rc=0；提交后工作树 `git status -uall` 干净。
**新发现/坑**：Kaiwu §3 的 Vast 条目里 `cfx33` 有两处正向出现（实现列表 +「各已实现 cfx（`cfx0`/`cfx33` 除外）」），只删一处解析仍得 33；「单文档删除」注入必须先枚举 §3 region 内全部正向 token 一并删除，否则证据假绿。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

自主逐行审查 `profile_ranges` 与证据脚本；实现侧仅替换比较逻辑、保留解析与失败路径。发现并处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 证据脚本 `check_profile_out` heredoc 缺终止符，函数体吞掉后续 `apply_replace` | ✅已修 | 补 `PY` | 重跑 29/29 PASS |
| PASS 行计数把 `PASS all checks` 计入（12≠11） | ✅已修 | 过滤 `PASS all checks` | 11/11 |
| 注入①只删一处 cfx33，解析仍得 33 ⇒ 假绿 | ✅已修 | 同时删「（cfx0/cfx33 除外）」内 token | 注入 rc=1 且并集基线 rc=0 |

#### 第 1 轮 reviewer 验收

- **分析文件**：`check_cfx_coverage.py`（`profile_ranges`/`parse_profile_ranges`/`profile_impl_set`/正则常量）、`tests/data/cfx/README.md`、证据脚本 `run.sh`、任务书完成区/自审/提交审计。
- **实现核验**：`profile_ranges` 已改为 Kaiwu、contract-see **各自**与 `applicability` 比较，标签 `kaiwu-tiny/kaiwu-vast/contract-tiny/contract-vast`，无并集；解析原样保留（否定括注、`cfx2rd/cfx2rc` 边界、解析失败/空集 ⇒ 红，`Report.check` 捕获）。diff 仅比较逻辑 + docstring + README 一行。
- **本人重跑**（命令在任务 worktree 仓库根执行）：
  - `python3 tools/testcases/integ/check_cfx_coverage.py` ⇒ **rc=0**，11 条 check 级 PASS；`PASS profile-ranges: kaiwu tiny={3,63} vast={0,2,3,4,5,15,32,33,61,62,63}; contract tiny={3,63} vast={0,2,3,4,5,15,32,33,61,62,63}; applicability tiny={3,63} vast={0,2,3,4,5,15,32,33,61,62,63}`（三侧一致）。
  - 运行期证据目录内 `run.sh` ⇒ **rc=0**、`checks=29 failures=0`、`EVIDENCE: PASS`；跑后 `git status -uall` 空。
  - 同一脚本在主工作树执行 ⇒ `refusing to run in the main worktree`、**rc=2**（仓库根门禁生效，ISS-left-019）。
- **本人独立三路注入**（`cp`+md5 备份、逐路还原，不复用 run.sh）：
  - ① Kaiwu Vast 两处正向 `cfx33` 一并删 ⇒ **rc=1** `FAIL profile-ranges: 1 problem(s): kaiwu-vast: … (missing {33}, extra {})`；还原 md5 `f76eed92cee00ef7031c11b6f02ca62b` 相等 ⇒ rc=0。
  - ② Kaiwu Vast 加 `cfx1` ⇒ **rc=1** `kaiwu-vast: … (missing {}, extra {1})`；还原 ⇒ rc=0。
  - ③ contract-see 删 `cfx33` ⇒ **rc=1** `contract-vast: … (missing {33}, extra {})`；还原 md5 `b9ff01c7b71ce3eed162a16c9e962cf4` 相等 ⇒ rc=0。三路后 `git status -uall` 空、三文件 md5 与审查前快照一致。
- **并集对照**：证据目录内 `union_baseline.py` 与 `git show f7097876d:tools/testcases/integ/check_cfx_coverage.py` md5 同为 `6bc59cfe49f4d5d398b15ac08bfd5878`（diff IDENTICAL，且确为 union 版）；同一注入①下旧版 **rc=0** 仍 `PASS profile-ranges: tiny={3,63} vast={0,2,3,4,5,15,32,33,61,62,63}` ⇒ 收紧真实生效。
- **证据脚本审核**：逐条断言均有可达 FAIL 分支（`ok/bad` 成对、期望集合现场从 TSV 派生、`grep` 目标含反例分支）；注入阶段写独立目录 `artifacts/inj1|inj2|inj3`（不复用 `artifacts/base`，ISS-m20-161）；`trap` 清理临时副本，跑后无残留。
- **门控**：`make check-dirs` rc=0；`make check-knowledge-refs` rc=0；`make check-tasks` rc=0（① 漏收尾=本任务，报告型不阻断）；`python3 -m py_compile` rc=0。
- **约束**：WIP `ebcf81349` 文件集 3 项与完成区「修改文件」逐项一致（`git diff --name-only f7097876d..ebcf81349`）；spec/契约/矩阵 TSV/Makefile 未动；完成区 5 非空行 ≤30、无运行期路径；reviewer 未 commit、未 push。
- **finding（文档级，不阻断）**：完成区「验收结果」写 `git status -uall 仅上述两处实现改动与本文任务书`——architect 已按 WIP 提交，现 `git status -uall` 为空；请 architect 收尾时改口径。
- **判决：Accepted**（验收命令块在本人重跑下全绿，三路注入均可达红且还原回绿，约束无违反）。
- 门控复核：本审阅记录写入后重跑 `make check-dirs` / `make check-knowledge-refs` / `make check-tasks` 均 rc=0（`check-knowledge-refs` 报 0 具体 `.work/**` 引用），并在最终定稿后再复跑一次确认。

#### 提交审计（architect）

- 档位：`WIP:`（任务尚未 reviewer Accepted，实现+自审完成，`待验收`）。
- 文件集对账：显式暂存 3 项 = `tools/testcases/integ/check_cfx_coverage.py`、`tests/data/cfx/README.md`、本任务书；与 `git status -uall --short` 一致，无漏提/多提/越界，无 untracked。
- 抽核 rc：`check_cfx_coverage.py` rc=0（11/11，三侧一致 tiny={3,63} vast={0,2,3,4,5,15,32,33,61,62,63}）；`make check-dirs` rc=0；`make check-knowledge-refs` rc=0；`make check-tasks` rc=0（① 漏收尾=本任务，报告型不阻断）。
- 三路注入核验：① 只删 Kaiwu cfx33 ⇒ rc=1 `kaiwu-vast … missing {33}`，同注入并集版 rc=0（对照可信，证明收紧生效）；② 只加 Kaiwu cfx1 ⇒ rc=1 `kaiwu-vast … extra {1}`；③ 只删 contract-see cfx33 ⇒ rc=1 `contract-vast … missing {33}`；三路均 `cp`+md5 还原后回绿 rc=0。
- 未 push。
- 验收后提交：`299b0aa4b`（reviewer Accepted 后，交叉复核通过，正常档提交）。
