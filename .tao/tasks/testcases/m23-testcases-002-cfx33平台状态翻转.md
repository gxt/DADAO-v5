# m23-testcases-002: cfx33 平台状态翻转（Vast implemented）

**模块**：testcases
**项目里程碑**：M23
**依赖**：`m23-spec-003`（contract-see §3 已列 cfx33 与 BLK 源）
**可并行分片**：否（单数据文件 + 派生）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`m23-testcases-001` 建立 cfx_blk 矩阵时，Vast 实现尚未落地，cfx33 三平台标 `not-applicable`（`basis_vast=contract-see §3`），并在 README/note 写明「M23 实现落地并随契约补列后翻 implemented」。现在：

- `m23-qemu-001`/`m23-gem5-002` 已在 Vast 实现 cfx_blk，均已验证；
- `m23-spec-003` 已把 cfx33/`BLK` 补进 `contract-see §3`。

## 目标

1. `tests/data/cfx/cfx-platform-applicability.tsv` 的 `33 blk`：`vast=implemented`（basis_vast 可留 `contract-see §3` 作为依据，或 `—` 若已无例外），note 改为「Vast 已实现（QEMU/gem5，M23）」。
2. 矩阵 82 行 cfx33 的 `vast` 列按检查器派生翻为 `implemented`（不手改派生值，改适用性表后重跑）。
3. README 的 cfx33 段/平台期望改为「Vast 已实现；Tiny/QEMU user 不适用」；删除「待契约补列后翻」的悬置说明。
4. 顺带修 `cfx61 uart` 的旧 note（若 `m23-spec-003` 未改到这里）——与实际契约一致。
5. `check_cfx_coverage.py` rc=0（平台计数现场派生，不写死）。

## 接口规范

- 输入：`m23-spec-003` 后的 `contract-see §3`、`m23-testcases-001` 的矩阵/工具。
- 输出：适用性 TSV、矩阵 TSV（派生）、README、覆盖脚本输出。
- 约束：只改 `tests/data/cfx/**`；不改 spec/契约/实现。

## 验收标准

1. `check_cfx_coverage.py` rc=0，`INFO cfx33 blk: tiny=0, vast=64, qemu_user=0`（或按实现态现场值；`vast` 计数与 spec 表 64 行一致）。
2. 矩阵 cfx33 的 `vast` 列按 `arch` 派生：**implemented 64 行 / reserved 18 行**（不是全 implemented；`platform-derive` 要求 arch=reserved 的 18 行平台列 = `reserved`）；implemented 行去重 1 值。`basis_vast` 可解析或 `—`。
3. README/note 无「待契约补列后翻」字样；`cfx61` 旧 note 0 处。
4. **可达 FAIL**：把 `33 blk` 的 vast 改回 `not-applicable` ⇒ 覆盖脚本派生不一致红；`cp`+md5 还原后回绿。
5. `check-dirs`/`check-knowledge-refs`/`check-tasks` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tests/data/cfx/**`；不 commit/push。

## 完成区

**测试结果**：`check_cfx_coverage.py` rc=0（10/10 PASS，`INFO cfx33 blk: tiny=0, vast=64, qemu_user=0`；vast 实现行总数 524→588，+64；`consistency`「implemented nowhere」112→48，只剩 cfx1 的 48 行）；`check-dirs`/`check-knowledge-refs`/`check-tasks` rc=0。
**修改文件**：
- `tests/data/cfx/cfx-platform-applicability.tsv`（`33 blk` vast→`implemented`、basis_vast→`—`、note→「Vast 已实现（QEMU/gem5，M23）」；`61 uart` note 改为「contract-see §3 已列 cfx61（UART32/UART33 + cg16 中断面）……」，状态不变）
- `tests/data/cfx/cfx-register-matrix.tsv`（cfx33 82 行 `vast` 列按检查器派生重生成：64 implemented / 18 reserved，diff 仅该 82 行第 11 列）
- `tests/data/cfx/README.md`（cfx_blk 平台段改当前态；Vast 平台期望 10→11；删除 cfx61/cfx33 两段「待裁定」悬置说明）
（证据脚本：运行期证据目录内的 `run.sh`）
**验收结果**：`run.sh` rc=0，29 项 PASS / 0 FAIL；矩阵 cfx33 按 arch 派生后 implemented 行 `vast` 去重 1 值=`implemented`（reserved 行=`reserved`）；注入把适用性行 `vast` 改回 `not-applicable` ⇒ 检查器 rc=1 且 `FAIL platform-derive`（md5 `7f2f…→da4a…`），`cp`+md5 还原（md5 复归 `7f2f…`、`cmp` 逐字节一致）⇒ rc=0 `PASS all checks`；`git status -uall` 仅上列 3 文件。
**新发现/坑**：① 验收 2「vast 列全 implemented（去重 1 值）」与派生规则冲突：cfx33 含 18 行 arch=reserved，`platform-derive` 要求其 vast=`reserved`（`m23-testcases-001` 待裁定亦写 64/18），故按派生落 64/18，implemented 行去重确为 1 值；② `three-way-report.md` 仍以 33 作 reserved cfxha 代表（M20 历史报告），按最小改动未改；③ `contract-see §3` 已列 cfx61，原「未列 cfx_uart」依据失效，note 已同步。
**遗留问题**：无（cfx33 翻转与 cfx61 note 收口完成；`three-way-report.md` 历史表述见「新发现/坑」②，由主会话裁定是否另立任务）。

## 审阅记录

#### 第 1 轮 engineer 自审

**自审方式**：自主逐行审查（subagent_depth=1，无法嵌套）。审查面：适用性行逐字段、矩阵 82 行 diff 仅第 11 列、README 三段改动、检查器 10 项语义与证据脚本每条断言的可达 FAIL。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 验收 2「vast 列全 implemented」与 18 行 arch=reserved 冲突 | ✅已修（按检查器派生） | vast 按 arch 派生 64 implemented / 18 reserved；implemented 行去重 1 值 | `run.sh` matrix-derive PASS；checker `platform-derive` PASS |
| F2 证据脚本还原断言误比 `git diff` vs HEAD（正常改动态恒非空，不可达 FAIL） | ✅已修 | 改为 `cmp`+md5 对账注入前备份 | `restored bytes == backup` / `restored md5` PASS |
| F3 `basis_vast` 留 `contract-see §3` 会让 implemented 行带「例外依据」语义 | ✅已修 | 改 `—`（检查器对 implemented 不校验 basis，与其它行同） | applicability 检查 PASS；`basis_vast: —` |
| F4 cfx61 只删旧句会丢「为何 implemented」的依据 | ✅已修 | note 改为「§3 已列 cfx61（UART32/UART33 + cg16 中断面）；Vast 实现」 | `grep 已列 cfx61` PASS |
| F5 README「待裁定」若只改字会残留 cfx61/cfx33 悬置 | ✅已修 | 两段整体删除（均已收口）；Vast 实现 cfx 计数 10→11 | 4 个 stale phrase 各 0 hits |
| F6 `three-way-report.md` 仍以 33 为 reserved cfxha 代表 | ⏸延后（M20 历史报告；任务未授权改写） | 未改 | 已登记「新发现/坑」② |
| F7 注入是否可达 FAIL、还原是否真还原 | ✅已验证 | 注入 vast→not-applicable ⇒ rc=1 `FAIL platform-derive`；cp+md5 回绿 | md5 `7f2f…→da4a…→7f2f…`，`cmp` OK |

**结论**：F1–F5/F7 已修并复验；F6 超出本任务改动面且有据延后。与状态「待验收」对账。

#### 第 1 轮 reviewer 验收

**重跑记录**（命令均在任务 worktree 内、相对路径执行；判决只依据本人输出与退出码）

1. `python3 tools/testcases/integ/check_cfx_coverage.py` ⇒ **rc=0**、`PASS all checks`；`INFO cfx33 blk: tiny=0, vast=64, qemu_user=0`；`platform implemented-row totals (live): {'tiny': 95, 'vast': 588, 'qemu_user': 0}`；`platform-derive: 838 rows match applicability (1 documented exception(s))`；`consistency: … (48 row(s) documented as implemented on no platform)`。
2. 矩阵 cfx33 共 **82 行**：`vast` = 64 `implemented` / 18 `reserved`；`arch != vast` 行 **0**；implemented 行 `vast` 去重 1 值、reserved 行全 `reserved`；`tiny`/`qemu_user` 82 行全 `not-applicable`；implemented 行 `basis` 全 `—`。逐行拆 diff：`git diff master...HEAD -- tests/data/cfx/cfx-register-matrix.tsv` 仅 **82 行第 11 列**变更、cfxha 全为 33，无其它列/行。
3. 适用性 `33 blk`：`vast=implemented`、`basis_vast=—`、`note=Vast 已实现（QEMU/gem5，M23）`；`61 uart` note 含「contract-see §3 已列 cfx61」；适用性表 diff 仅这两行。README：`11 个非 reserved cfx 期望实现`（10→11）、cfx33 段改当前态、`tests/data/cfx/` 内 4 个悬置短语（待契约补列后翻/未列 cfx_uart/未列 cfx33/待 M23 实现落地后翻）各 **0 命中**；前提对照 `contract-see §3`（Kaiwu-Vast 范围列 `cfx33`、异步源 `BLK`=33、`cfx61` UART32/33 已列）成立。
4. **独立注入**（本人操作，非 `run.sh`）：`cp` 备份 + md5 `7f2fbac046efb74e1d23134f6b2aff8b` → 把 `33 blk` 的 `vast` 改回 `not-applicable` → md5 `da4ad1c6…`，检查器 **rc=1** 且 `FAIL platform-derive: 82 problem(s)`（另 `FAIL applicability`）→ `cp` 还原 → md5 复归 `7f2fbac046efb74e1d23134f6b2aff8b`、`cmp` rc=0 → 重跑 **rc=0 `PASS all checks`**（未用 git checkout/restore/stash）。
5. 证据脚本（运行期证据目录内的 `run.sh`）审核：仓库根自 `git rev-parse --show-toplevel` 推得并与 `git worktree list` 首项比较、主树拒绝 rc=2；注入日志走独立 phase 目录；计数现场派生、每条断言有可达 FAIL。**重跑** ⇒ **rc=0**、`SUMMARY checks=29 failures=0`，与完成区「29 PASS / 0 FAIL」一致。
6. 门控：`check-dirs` rc=0（PASS）、`check-knowledge-refs` rc=0（0 具体运行期目录引用）、`check-tasks` rc=0（仅报告型提示「完成区已填、状态仍待验收」，不阻断）。

**约束核验**：变更集 = `git diff --name-only master...HEAD` = 任务书 + `tests/data/cfx/` 3 文件，无 spec/契约/工具/Makefile 改动；完成区 11 行 ≤30 行、无运行期路径；数字复算：vast 实现行 524→**588**（+64）、implemented-nowhere 112→**48**、master 侧 cfx33 82 行全 `not-applicable`，均与完成区一致；审查后 `git status -uall` 干净、3 个数据文件 md5 与审查前快照逐项相等、HEAD 仍 `9a00004a0`（未新增/未改提交）。

**非阻断 finding**：① 任务书约束写「不 commit/push」，分支上已有 architect 留痕的两个 WIP 提交（未 push、文件集与完成区一致）——请 architect 收尾时统一该口径；② `tests/data/cfx/three-way-report.md` 仍以 33 作 reserved cfxha 代表、头注引用旧矩阵 md5（该文自述为 m20-integ-005 快照），engineer 已登记延后，是否另立任务由 architect 裁定。

**判决：Accepted**（验收标准 1–5 在本人重跑下全部通过，硬约束无违反）。

#### 提交审计（architect）

- **档位**：WIP（reviewer 未最终判 Accepted，任务书状态「待验收」）。
- **文件集对账**：`git status -uall --short` 4 项 = 任务书 + `cfx-platform-applicability.tsv` + `cfx-register-matrix.tsv` + `README.md`，与完成区「修改文件」逐项一致，无漏提/多提/越界。
- **矩阵核验**：cfx33 blk 共 82 行，`vast`（第 11 列）按 `arch` 派生 = 64 `implemented` / 18 `reserved`（arch→vast 逐行同值），符合验收 2 修订口径（非全 implemented）。
- **抽核 rc**：`check_cfx_coverage.py` rc=0（`INFO cfx33 blk: tiny=0, vast=64, qemu_user=0`）；`check-dirs`/`check-knowledge-refs`/`check-tasks` rc=0。
- **commit 号**：`218534189`（本分支，未 push）

#### 验收后提交（architect）

- reviewer Accepted 验收记录 commit：`5b004a8a5`（本分支，未 push）。
