# m23-testcases-001: cfx_blk 寄存器矩阵与覆盖检查

**模块**：testcases
**项目里程碑**：M23
**依赖**：`m23-spec-001`（已验证：`DADAO-12 §4.12` 定义 `cfx_blk` 寄存器面）
**可并行分片**：否（单数据文件 + 覆盖脚本）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 背景

`m23-spec-001` 新增 `DADAO-12 §4.12 cfx_blk`（cfxha 33，`cg8`/`cg15`/`cg16`）。`tests/data/cfx/cfx-register-matrix.tsv` 是 cfx 寄存器覆盖数据，但**尚无 `cfx_blk` 行**；`tests/data/cfx/README.md` 已同步保留区间 `34–60`。

## 目标

1. 按 `spec/DADAO-12 §4.12` 的寄存器表，把 `cfx_blk` 的每条寄存器（`cfx_blk_exist`、`sector_size`、`total_sectors_lo/hi`、`flags`、`max_transfer`、`lba_lo/hi`、`count`、`dma_addr_lo/hi`、`cmd`、`status`、`err_code`、`irq_mask/pending/ack`）逐条加入 `tests/data/cfx/cfx-register-matrix.tsv`（列口径与现有行一致）。
2. 让 `tests/data/cfx/check_cfx_coverage.py`（或现有覆盖脚本）识别 `cfx_blk`：按 spec 表行数/别名核对，缺行即红；若该脚本尚未入门控，本任务只保证脚本可独立跑并 rc=0，**不新增 L1 门控**（是否入 L1 另议）。
3. `tests/data/cfx/README.md` 如有覆盖说明，补 `cfx_blk` 一句。

## 接口规范

- 输入：`spec/DADAO-12 §4.12`、`.tao/contracts/contract-cfx-aliases.md`（生成物）、现有 `cfx-register-matrix.tsv` 列/行格式。
- 输出：更新的矩阵 TSV；覆盖脚本对 `cfx_blk` 的核对；完成区证据。
- 约束：不改 spec/契约；不改 `components/`；数据只从 spec 投影，不从实现反推。

## 验收标准（逐条贴真实 rc/输出）

1. 覆盖脚本 rc=0，且输出计数包含 `cfx_blk` 的寄存器件数（现场派生，与 spec 表行数一致；贴两侧值）。
2. `cfx-register-matrix.tsv` 行数/列数与现有格式解析通过（贴解析器输出）。
3. **可达 FAIL**：删 `cfx_blk` 任一行 ⇒ 覆盖脚本 rc≠0 并指名缺失；`cp`+md5 还原后回绿。
4. `check-dirs`/`check-knowledge-refs`/`check-tasks` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只动 `tests/data/cfx/**`；不 commit、不 push；失败保留现场继续推进。

## 待裁定

- **`cfx33 blk` 的平台状态（已按 Spec-first 落定，此处留后续动作）**：`contract-see §3` 的 Vast 实现范围与异步源表当前均未列 `cfx33`/`BLK`，故适用性表取 `not-applicable`（`basis_vast=contract-see §3`），矩阵 82 行 `vast` 派生为 `not-applicable`（effect=`CFXREG`）。M23 计划在 QEMU/gem5 Vast 实现 `cfx_blk`；待实现落地且契约补列（Vast 实现范围 + 异步源表 `BLK`）后，由后续任务把适用性行改 `implemented` 并重派生矩阵 `vast` 列（64 行 implemented / 18 行 reserved）。

## 完成区

**测试结果**：覆盖脚本 `python3 tools/testcases/integ/check_cfx_coverage.py` rc=0（10/10 PASS；`INFO cfx33 blk: tiny=0, vast=0, qemu_user=0`，`consistency` 112 行「implemented nowhere with basis」含 cfx33 的 64 行）；矩阵解析 838 行 × 15 列、cfx33 82 行；cfx33 计数现场派生且两侧一致：spec §4.12 具名寄存器 17 = 矩阵 cg8+ 具名 17、别名表 123 单元 = 矩阵 implemented 123、分区 4096 格；`check-dirs`/`check-knowledge-refs`/`check-tasks` rc=0。
**修改文件**：
- `tests/data/cfx/cfx-register-matrix.tsv`（+82 行 cfx33；`vast` 列按派生规则为 `not-applicable`）
- `tests/data/cfx/cfx-platform-applicability.tsv`（+`33 blk`：三平台均 `not-applicable`，`basis_vast=contract-see §3`）
- `tests/data/cfx/README.md`（非 reserved cfx 11→12；补 cfx_blk 寄存器面、平台期望与待裁定）
（证据脚本：运行期证据目录内的 `run.sh`）
**验收结果**：`run.sh` rc=0，12/12 检查 PASS；注入删 `cfx_blk_status` 行 ⇒ 检查器 rc=1（`FAIL partition: cfx33: 1 uncovered cell(s); first cg15 rc6`、`FAIL alias-bijection: ... cfx_blk_status at (33, 15, 6)`）；`cp`+md5 还原（还原值 = 注入前原值）后 rc=0 `PASS all checks`。
**新发现/坑**：① cg16 mask spec 写“全 1”，矩阵按有效位记 `0x1`（同 pmem/uart 口径，README 已注）。② Spec-first：`contract-see §3` 的 Vast 实现范围与异步源表当前均未列 `cfx33`/`BLK`，故 applicability 取 `not-applicable`、`basis_vast=contract-see §3`，矩阵 `vast` 列（64 implemented + 18 reserved）随之派生为 `not-applicable`；M23 落地并补契约后翻状态（README 待裁定已写明）。③ 检查器在 `tools/`（不在本任务允许改动集），故 cfx33 逐项计数由证据脚本现场派生；检查器自身以 alias-bijection/partition 保证缺行即红。
**遗留问题**：M23 的 `cfx_blk` 实现落地并补 `contract-see §3`（Vast 实现范围 + 异步源表 `BLK`）后，需把 `cfx33` 适用性翻 `implemented` 并重派生矩阵；`check_cfx_coverage.py` 仍不入 L1（按任务约定）。

## 审阅记录

#### 第 1 轮 engineer 自审

自主逐行审查改动：矩阵 cfx33 共 82 行全部逐行对照 `DADAO-12 §4.12` 三张表（cg8 六只读 + rc6–63 reserved；cg15 rc0–7 + rc8–63 reserved；cg16 rc16–18 + 其余 reserved），access/reset 逐项核对（`status` RW、`err_code` RO、`cg8` 全 RO 且 reset=HW）；cg0–7 由 pmem 通用块机械改名生成（`pmem`→`blk`、`32`→`33`），未夹带语义改动。第 1 轮复审（架构师 Spec-first 审计后）：cfx33 平台状态由 Vast implemented 改为三平台 `not-applicable`（`contract-see §3` 未列 cfx33/BLK），矩阵 `vast` 列按派生规则重生成。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 cg16 mask 复位 spec 写“全1”而矩阵记 `0x1` | ✅已修（注口径） | README cfx_blk 节注明按有效位记、与 pmem/uart 同 | 检查器 `matrix-fields`/`sources` PASS；row reset=`0x1` |
| F2 applicability 把 M23 计划写成 `vast=implemented`，契约无据（架构师审计） | ✅已修（Spec-first） | `33 blk` 三平台 `not-applicable`、`basis_vast=contract-see §3`；矩阵 82 行 `vast` 重派生（64→not-applicable、18 reserved→not-applicable） | 检查器 rc=0；`INFO cfx33 blk: vast=0`；`consistency` 112 行含 cfx33 64 行带 basis |
| F3 README “非 reserved cfxha（11 个）”随新增变旧 | ✅已修 | 改为 12 个，并补 cfx_blk 小节与 Vast 10 个（cfx33 未实现） | `git diff` 该行；检查器 `partition` 打印 12 cfx |
| F4 检查器不在允许改动集，无法让它直接打印逐项计数 | ❌不修（约束） | 计数改由证据脚本现场派生（两侧比对） | 运行期证据目录 `run.sh` 输出 17/123/4096 且 rc=0 |
| F5 注入是否可达 FAIL、还原是否真还原 | ✅已验证 | 删除 `cfx_blk_status` 行 → rc=1 并指名；`cp`+md5 回绿 | 注入/还原日志 md5 对账一致；12/12 PASS |

防造假：上述 rc、计数、md5 均来自本轮真实命令输出，未手写估算。

#### 第 1 轮 reviewer 验收

**重跑记录**（reviewer 独立执行于任务 worktree 仓库根，未采信完成区转述）
- 覆盖脚本 `python3 tools/testcases/integ/check_cfx_coverage.py` ⇒ **EXIT=0**，10 项 PASS + `PASS all checks`；`INFO cfx33 blk: tiny=0, vast=0, qemu_user=0`；`INFO matrix rows (live): 838`；`consistency: 112 row(s) documented as implemented on no platform`；`platform implemented-row totals {'tiny': 95, 'vast': 524, 'qemu_user': 0}`。
- 证据脚本「运行期证据目录内的 `run.sh`」⇒ `SUMMARY failures=0`、**EXIT=0**，12/12 PASS（含 `check-dirs`/`check-knowledge-refs`/`check-tasks` rc=0）；把该脚本放到主工作树执行 ⇒ `refusing to run in the main worktree`、**EXIT=2**（仓库根守卫生效，ISS-left-019）。
- 门控独立重跑：`make -s check-dirs` / `check-knowledge-refs` / `check-tasks` ⇒ 各 **rc=0**（check-tasks 仅「完成区已填/状态待验收」报告型提示，不阻断）。
- 矩阵解析：非注释行 839 含表头 ⇒ **838 行 × 15 列**、cfx33 **82 行**（cg0–7 通用 60 + 专有 22；其中 implemented 64 / reserved 18，与任务书一致）。
- 计数两侧现场派生：spec §4.12 具名 **17** = 矩阵 cg8+ 具名 17；`contracts/cfx-aliases.txt` cfx33 单元 **123** = 矩阵 implemented 123；分区 **4096** = 64×64。
- **独立注入**（reviewer 自做，非 run.sh）：`cp` 备份 md5 `cac875e7…` → 删 `33 blk 15 6 cfx_blk_status` 1 行（md5 `48591829…`）⇒ **EXIT=1**，`FAIL partition: 1 problem(s); first: ['cfx33: 1 uncovered cell(s); first cg15 rc6']`、`FAIL alias-bijection: 1 problem(s); first: ['1 alias register(s) absent from matrix; first cfx_blk_status at (33, 15, 6)']`、`FAILED 2 check(s)`；`cp` 还原 md5 复归 `cac875e7…` ⇒ **EXIT=0**、`PASS all checks`。全程未用 `git checkout/restore/stash`。
**矩阵 vs `spec/DADAO-12 §4.12`（机器全量交叉 17 具名 + 抽查 ≥8 行含 access/reset/class）**
- 机器解析 spec 三表 17 条具名行 vs 矩阵 cg8/cg15/cg16 具名行 ⇒ `mismatches: NONE`（name/access/reset 全等；`cg16 rc16` spec 写「全1」↔ 矩阵 `0x1`，README 按有效位记，与 `cfx_pmem`/`cfx_uart`/`cfx_hart` 同口径）。
- 抽查：`cg8 rc0 exist RO/HW`、`cg8 rc5 max_transfer RO/HW`、`cg8 rc6–63 CFXREG`、`cg15 rc5 cmd RW/0`、`rc6 status RW/0`、`rc7 err_code RO/0`、`rc8–63 CFXREG`、`cg16 rc17 pending RO/0`、`rc18 ack RW/0`、`rc0–15,19–63 CFXREG` —— 逐条与 §4.12 三表一致；reserved 行引用与 cfx32 同口径（`Kaiwu §3 未定义`）。
- cg0–7 共 60 行与 cfx32 逐列 diff：仅 `regname` 由 `cfx_pmem_*`→`cfx_blk_*`（47 处）与平台列派生差，无语义夹带；`alias-bijection: 1658 spec registers matched 1:1` PASS（别名表为 spec 生成物）；`components/qemu|gem5` 仅 changelog 记「cfx_blk 未实现、按未实现 cfx 处理」⇒ **数据来源是 spec，非实现反推**。
**`33 blk` 适用性行（Spec-first 核，不只看检查器绿）**：`tiny/vast/qemu_user=not-applicable`、`effect=CFXREG`、`basis_vast=contract-see §3` 可解析（`sources` PASS）。
- 契约原文核对：§3 Vast 实现范围仅列 `cfx0/1/2/3/63、cfx4、cfx32、cfx15、cfx61、cfx62、cfx5`，异步源仅 `TIMER/PMEM_DMA/UART`（15/32/61），全册无 `cfx33`/`BLK`（changelog 明言「异步源表不变」），且「范围外未实现 cfx 触发 `CFXREG`」⇒ 与测试机当前实现范围一致；同构先例 `cfx1 jmon` 亦为三平台 `not-applicable`。
- note 与 README（cfx_blk 节 + 待裁定段）表述一致；矩阵 `arch=implemented`（spec 已定义）与平台列分列正确；`§4.12「QEMU、gem5 与 FPGA 各自提供同一寄存器面」`是设计保证、非当前实现声明 ⇒ `not-applicable` 不违反 spec；待裁定项已留问，不阻塞。
**文件集与约束**：`git diff --name-only 58dd9b7ff..HEAD` = 4 项 = 完成区「修改文件」4 项逐项一致；未动 `tools/`、`spec/`、契约、`components/`；完成区 11 行（≤30）、无运行期路径（证据写「运行期证据目录内的 `run.sh`」）；验收前后 `git status -uall` 快照均空、四个目标文件 md5 不变（仅本记录写入后任务书转 modified）；未 commit、未 push。
**判决：Accepted** —— 验收标准 1–4 在我方重跑下全部通过，硬约束（只动 `tests/data/cfx/**` + 本任务书、不改实现、还原纪律）无违反。
finding（非阻断，交 architect 收尾处置）：① 完成区把注入 FAIL 行节选并去括号改写（原文为 `FAIL partition: 1 problem(s); first: [...]`），语义与真实输出一致，下轮照抄原行即可；② 任务书第 79 行「vast=64」是修正前历史记录、第 81 行已更正为 0，收尾可并注；③ 适用性表 `61 uart` 的 note「contract-see §3 的 Vast 实现范围未列 cfx_uart」与现行契约 §3 已列 `cfx61` 不符（M20 遗留、非本任务改动），建议另立小项核。

#### 提交审计（architect）

- **档位**：`WIP:`（reviewer 尚未验收，状态 `待验收`）。
- **文件集对账**：`git status -uall --short` 4 项 = 完成区「修改文件」4 项，逐项一致：矩阵 TSV（+82 行 cfx33）、适用性 TSV（+`33 blk` 行）、README（cfx_blk 小节+待裁定）、任务书（完成区/审阅记录）。无漏提、多提、越界；`diff --numstat` 矩阵 82/0。
- **数据来源核验**：cfx33 82 行逐条对 `spec/DADAO-12 §4.12` 三表——cg8 六只读（exist/sector_size/total_sectors_lo/hi/flags/max_transfer，全 RO、reset=HW）+ rc6–63 reserved；cg15 八寄存器（lba_lo/hi、count、dma_addr_lo/hi、cmd、status、err_code，RW/RO、reset=0）+ rc8–63 reserved；cg16 rc16 mask/reset 记 `0x1`（有效位口径，README 已注，同 pmem/uart）、rc17 pending RO、rc18 ack RW + rc0-15,19-63 reserved。具名 17 = spec 17，cg0–7 通用 60 行为 pmem 机械改名（`cfx_pmem_version`→`cfx_blk_version` 等），未夹带语义。数据从 spec 投影，非从实现反推。
- **contract-see §3 语义判断（重点）**：矩阵内容 Spec-first 正确（寄存器面逐条来自 §4.12），但 `vast=implemented` 属**契约一致性漂移**，非反推违规——`contract-see §3`（0.8.4）Vast 实现范围列举（line 56）未含 cfx33、异步源表（line 107/158）无 `BLK`，且「范围外未实现 cfx 触发 CFXREG」；changelog（line 190，2026-12-09）明言「其余语义与异步源表不变」。矩阵按 spec §4.12「QEMU/gem5/FPGA 各提供同一寄存器面」+ M23「Vast 走 SD + cfx_blk」标 implemented，`basis_vast=—`（implemented 空引用，属表内约定但此处无据支撑）。**严格 Spec-first 下 cfx33 vast 应暂标 not-applicable/待契约补列，待 contract-see §3 补列 cfx33 与 BLK 异步源、或用户裁定 M23 决策覆盖契约后，方可翻为 implemented**。当前处置（不改契约 + 适用性 note/README 双处记漂移 + 待裁定留问）是正确最小动作，不阻塞本 WIP 提交；但 `/complete` 前必须了结该漂移（契约补列或用户裁定），不得据此宣称「Vast 已实现 cfx33」。同构先例：cfx61（uart）同漂移、已按 M20 引擎任务标 implemented+待裁定。
- **抽核 rc**：`check_cfx_coverage.py` rc=0（10/10 PASS，cfx33 tiny=0/vast=64/qemu_user=0）；`check-dirs` rc=0；`check-knowledge-refs` rc=0（0 `.work/**` 引用、0 悬空）；`check-tasks` rc=0（advisory：本任务「完成区已填/状态待验收」= 待 reviewer，非缺陷）。
- **提交号**：见本段落盘后的 `git log`（WIP 提交 hash）。
- **修正提交（architect，Spec-first 收口）**：engineer 依上审计将 cfx33 三平台状态改 `not-applicable`（`basis_vast=contract-see §3`），矩阵 82 行 `vast` 列全量派生为 not-applicable，README 改「当前未实现；M23 实现落地并随契约补列（含异步源表 BLK）后翻 implemented」；`check_cfx_coverage.py` rc=0（cfx33 tiny=0/vast=0/qemu_user=0，vast 总数 588→524）。档位 `WIP:`，提交号见 `git log --oneline -2`。
- **验收后提交（architect，/complete 步骤 2.5 交叉复核）**：交叉复核通过——reviewer 独立重跑覆盖脚本/证据脚本/三门控并真注入（删 `cfx_blk_status` 行 ⇒ rc=1 ⇒ `cp`+md5 还原 ⇒ rc=0，无 git 还原）；矩阵 82 行 cfx33 与 `spec/DADAO-12 §4.12` 17 具名 + reserved 逐条一致；`33 blk` 三平台 `not-applicable` 与 `contract-see §3`（无 cfx33/BLK）自洽；文件集 4 项。Accepted 判决合理（3 条非阻断 finding 均正确限定：① 完成区节选改写语义一致、② 本审计段「vast=64」为修正前历史快照已由「修正提交」行说明、③ cfx61 note「未列 cfx_uart」为 M20 遗留 drift，建议另立小项，非本任务范围）。验收记录提交号 `77d14fe92`。
