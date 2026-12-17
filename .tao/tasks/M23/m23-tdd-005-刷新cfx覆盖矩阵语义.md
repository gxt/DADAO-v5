# m23-tdd-005: 按当前树刷新 `tdd/arch/cfx-coverage` 覆盖矩阵语义

**模块**：tdd
**项目里程碑**：M23
**依赖**：无（只改 `tdd/arch/cfx-coverage.{md,tsv}`；用户 2026-12-17 裁定选②：另立任务按当前树刷新）
**可并行分片**：否
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**依据**：`m23-tdd-003` 完成区「新发现/坑」+ `discussing.md` 待裁项（用户裁定选②）

## 背景

`tdd/arch/cfx-coverage.md` / `.tsv` 是 `m22-integ-001` 的 12 个「cfx×平台」× 6 列 = 72 格覆盖矩阵，自称历史快照基线 `ebee64362`。`m23-tdd-003` 只把旧路径/行号改成当前树可解析，状态与备注未动。现场已知过时项：

- 10 个 Vast `board=missing` 格：`WumingVastFPGAConfig`、`board_cfx_run.py` 等已在基线后落地；
- 2 条 `absent` 证据失效：`absent:tdd/arch.yaml:arch-hmon`（M22 已加 `arch-hmon-001/002`）、`absent:tdd/unit/host/board_common.py:vast`（Vast profile 已落地）；
- 汇总 `implemented 57 / missing 13 / n-a 2` 随之需重算。

## 目标

1. 按矩阵自身口径（`文件:行号:锚点` / `absent:文件:锚点`、状态只允许 `implemented`/`missing`/`n-a`、6 列 `spec/rtl/qemu/gem5/tests-arch/board`）对**当前树**逐格复核 72 格：
   - 每条 evidence 现场重算路径/行号并确认该行含锚点；`absent:` 重跑全文件 0 命中确认；
   - 状态按现场证据更新（如 Vast `board` 已落地 ⇒ `implemented`，备注同步；不得无证据改状态）；
   - `tests-arch` / `qemu` / `gem5` 列同样按现状复核，不只看 board。
2. md 与 tsv 72 行逐行一致（key/status/evidence/note）；表头汇总按现场重算；基线声明改为本次刷新所用 commit（或写「刷新至 <commit>」），保留历史演变说明。
3. 不改 `tdd/arch` 其它文件、不改被测代码/规范/契约；发现新的真实缺口（仍 missing）如实记录。

## 验收标准（逐条贴真实 rc/输出）

1. 一次性校验脚本（放运行期证据目录）逐条解析全部 evidence（`path:line:anchor` 与 `absent:path:anchor`），输出 `total / pass / fail / absent-ok`，**fail=0**；md/tsv 72 行 key/status/evidence/note 全等；汇总 `implemented/missing/n-a` 与现场统计相等。
2. 对每个状态变更格给「基线状态 → 现值 + 证据」摘要（逐条，不靠印象）。
3. `make check`、`check-comment-refs`、`check-knowledge-refs`、`check-task-number-refs` rc=0（环境红按基线行 diff 证明）。
4. 注入：把一条 evidence 锚点/行号改坏 ⇒ 校验 fail rc≠0；改回 `absent` 失效项 ⇒ 校验 fail；`cp`+md5 还原回绿。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tdd/arch/cfx-coverage.md`、`tdd/arch/cfx-coverage.tsv` 与本任务书；不改其它文件。
- 不 commit、不 push；临时产物落任务临时目录（运行期证据目录内）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh all` rc=0：static `total=518 pass=518 fail=0 absent-ok=10`（tsv/md 各 258 条 ref 全过）；inject1 坏行号→`fail=2 rc=1`→`cp`+md5 还原回绿，inject2 失效 absent→`not-absent fail=2 rc=1`→`cp`+md5 还原回绿；md/tsv 72 行 key/status/evidence/note 全等，汇总 implemented 67 / missing 3 / n-a 2。ref 门控 `check-comment-refs`/`check-knowledge-refs`/`check-task-number-refs` rc=0。
**修改文件**：`tdd/arch/cfx-coverage.md`、`tdd/arch/cfx-coverage.tsv`、本任务书；运行期证据目录内的 `run.sh`/`validate.py`（不入库）。
**验收结果**：
- 全量 72 格按当前树逐格复核并重算行号：WumingParams/GewuFile/node_cfx.cc/fs.py/tdd/arch.yaml 等漂移行号与 2 条失效 absent 全部更新；表头刷新至 `909348be24a3fb3cabfe5c3f12bc0a54bee7a416` 并保留 `ebee64362` 历史说明；md 正文同步更新漂移/缺口/板级状态。
- 状态变更（基线 → 现值 + 证据）：
  - Vast cfx2 smon tests-arch missing→implemented：`tdd/arch.yaml:402:arch-smon-001`、`:410:arch-smon-002`、`tdd/arch/smon/rtl-coverage.yaml:1:cfx2`、`tdd/arch/smon/check_smon_rtl.py:2:cfx_smon`。
  - Vast cfx3 hmon tests-arch missing→implemented：`tdd/arch.yaml:383:arch-hmon-001`、`:391:arch-hmon-002`、`tdd/arch/hmon/rtl-coverage.yaml:1:cfx3`、`tdd/arch/hmon/check_hmon_rtl.py:2:cfx_hmon`。
  - Vast board missing→implemented（8 格，共同证据 `WumingConfigs.scala.patch:186:WumingVastFPGAConfig`、`hdl/README.md:153:WumingVastFPGAConfig`、`board_common.py:95:vast`）：cfx0 `board_cfx_run.py:235:arch-umon-vast-001`；cfx2 `:222/:223 arch-smon-001/002`；cfx3 `:139/:140 arch-hmon-001/002`；cfx4 `:196:arch-ptw-vast-001`；cfx15 `:162/:163 arch-hart-001/004`；cfx32 `:209:arch-pmem-vast-001`；cfx62 `:149/:150 arch-time-001/002`；cfx63 `:128/:129/:130 arch-power-001/002/poweroff`。
  - 仍 missing 3 格：Vast cfx5 board（`absent:board_cfx_run.py:cfx5`/`:cache`）、Vast cfx61 uart tests-arch（`absent:tdd/arch.yaml:arch-uart`）、Vast cfx61 uart board（`absent:board_cfx_run.py:cfx_uart`/`:arch-uart`）。
- 校验输出：`rows: tsv=72 md=72; summary={'implemented': 67, 'missing': 3, 'n-a': 2}`；`total=518 pass=518 fail=0 absent-ok=10`；注入1 `total=518 pass=516 fail=2 absent-ok=10 rc=1`（line-out-of-range），注入2 `total=518 pass=516 fail=2 absent-ok=10 rc=1`（not-absent）；`cp`+md5 还原后 `fail=0 rc=0`（md5 `5fa4a19b…`/`2b899782…`）。
- `make check` rc=2：唯一红项 `check-temp-dirs`（运行期临时根非活动陈旧目录 1 项）；在主工作树基线 `909348be2` 复现 rc=2，FAIL/VIOLATION 行集逐行 diff 为空、PASS 数同为 3494 ⇒ KNOWN-RED 环境红。主工作树执行 `run.sh` 被拒 rc=2（守卫生效）。
- 收尾复跑：上述陈旧临时目录清理后 `make check` rc=0（PASS 3497）。
**新发现/坑**：① 任务书背景称「11 个 Vast board=missing」实为 10 格（10 个 Vast cfx × board 列）；刷新后 8 格落地、cache/uart 仍无 `board_cfx_run.py` 注册项。② cfx5 板级验证仅有历史一次性探针、未入库，故 board 仍 missing。③ m24 chipyard 瘦身与 arch 新增导致多处 RTL/gem5/arch.yaml 行号漂移，快照必须现场重算。④ `make check` 唯一红为他任务陈旧临时目录，清理属主会话收尾。
**遗留问题**：`make check` 未全绿（他任务陈旧临时目录造成的 KNOWN-RED，已在基线同错误集逐行证明）；cfx5/cfx61 板级注册与 cfx61 arch 用例属后续任务。

## 审阅记录

#### 第 1 轮 engineer 自审

- 逐格复核 72 格：516 条 evidence ref（tsv/md 各 258）现场解析全过，`absent:` 10 条（5×2）全 0 命中；status/missing-absent/n-a-note 规则通过。
- md/tsv 72 行逐行比对 key/status/evidence-set/note 全等；汇总现场统计与 md 摘要一致（67/3/2）；表头提交 `909348be24a3fb3cabfe5c3f12bc0a54bee7a416` 与当前 HEAD 一致。
- 行号漂移现场重算：WumingParams 定义/引用、GewuFile readOk、node_cfx.cc kCfxhaMap/monitorCfx、fs.py --profile、arch.yaml 4 个 case id；清掉 3 条失效 absent（arch-smon/arch-hmon/board_common vast）。
- 状态逐格按现场证据：smon/hmon tests-arch 已有专属 case；Vast board 8 个注册项落地；cache/uart 无注册项保持 missing，未无证据改状态。
- 注入两路独立 phase 目录 + `cp`/md5 还原（未用 git 还原）；主工作树执行被拒 rc=2；无任务号/运行期路径引入；未改范围外文件。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 任务书称 11 个 Vast board missing，实际 10 格 | ❌不修 | 按当前树实际 10 格复核并在完成区记录 | 72 行 TSV 统计（Vast 10 × board=10） |
| 多处行号漂移与 3 条失效 absent | ✅已修 | 现场重算/替换为测试与 runner 证据 | validate fail=0 |
| cfx5 板级无入库注册项 | ⏸延后 | board 保持 missing，note 注明未入库 | absent 0 命中 |
| make check 环境红（他任务陈旧临时目录） | ⏸延后 | 未动他任务临时目录 | 基线同错误集 diff 空 |

**判决**：可交付（无未修阻断 finding）；状态改「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`）：
- `run.sh all` rc=0：static `total=518 pass=518 fail=0 absent-ok=10`；inject1 坏行号→`fail=2 rc=1`→`cp`+md5 还原回绿；inject2 失效 absent→`not-absent fail=2 rc=1`→`cp`+md5 还原回绿；gates `check-comment-refs`/`check-knowledge-refs`/`check-task-number-refs` rc=0。
- 主工作树执行 `run.sh static` 被拒 rc=2（守卫生效）。
- 独立注入 A（`board_cfx_run.py:235`→`:9999`）：`fail=2 rc=1`（line-out-of-range），`cp`+md5 还原回绿（md5 `5fa4a19b…`/`2b899782…`）。
- 独立注入 B（`arch.yaml:24:arch-umon-001`→`absent:…`）：`fail=2 rc=1`（not-absent），`cp`+md5 还原回绿。
- `make check` rc=0（PASS 3497）；`check-manifests-guard` rc=0。
- 变更集：`git diff --name-only master HEAD` = 3 项（md/tsv/任务书）；`git status` 干净。
- 表头：`909348be2` 为有效 commit，引用文件在 `909348be2..HEAD` 间无变更；`ebee64362` 历史保留。

**约束核验**：
- 只改 3 文件（md/tsv/任务书）：✅
- md/tsv 72 行 key/status/evidence/note 全等：✅（validator）
- 汇总 live 与文内一致（67/3/2）：✅
- 独立抽核 11 格证据（8 个 Vast board 注册项 + smon/hmon tests-arch + 共同证据 + 3 个 missing 格 absent 真 0 命中）：✅
- 抽 ≥5 格重算行号/锚点：✅
- 注入→FAIL→还原→回绿：✅（2 路独立注入）
- 不 commit/不 push/不改实现：✅

**finding**：
1. 任务书背景称「11 个 Vast board=missing」实为 10 格（文档级数字笔误，architect 收尾改）。
2. 任务书约束段与 architect 审计段含运行期路径（临时目录），属文档级小错，architect 收尾改。
3. architect 审计称「909348be2 与 HEAD 一致」，rebase 后 HEAD 为 `3477d6ac6`（文档级，architect 收尾改）。
4. 完成区称 `make check` rc=2/PASS 3494，现场 rc=0/PASS 3497（环境变更：陈旧临时目录已清理），文档级。

**判决**：Accepted

#### 提交审计（architect）

- 档位：`WIP:`；提交号 `3871c4924c46ef5142022b34cc5030432ba4a942`（rebase 后）。
- 对账：`git status -uall --short` 3 项全在任务范围（`.tao/tasks/M23/m23-tdd-005-*.md` + `tdd/arch/cfx-coverage.{md,tsv}`）；`git diff --name-only master HEAD` 同 3 项，无漏提/多提/越界；无 untracked。
- 受管目录：`tdd/.manifests.toml` 存在但为组件清单（embench/llvm-test-suite 等），cfx-coverage 未入清单且非新增/删除/改名；`check-manifests-guard` rc=0。
- md/tsv 一致：validator `total=518 pass=518 fail=0 absent-ok=10`，`rows tsv=72 md=72 summary={implemented:67, missing:3, n-a:2}`；72 行 key/status/evidence/note 全等；汇总与现场统计相等。
- 状态变更独立抽核：8 个 Vast board 注册项逐行命中（`board_cfx_run.py` :128/129/130 power、:139/140 hmon、:149/150 time、:162/163 hart、:196 ptw、:209 pmem、:222/223 smon、:235 umon）；smon/hmon tests-arch（`tdd/arch.yaml:402/410/383/391` + `smon|hmon/rtl-coverage.yaml:1` + `check_*_rtl.py:2`）；共同证据 `WumingConfigs.scala.patch:186`/`hdl/README.md:153`/`board_common.py:95` 命中；仍 missing 3 证据真 absent（`board_cfx_run.py` 中 `cfx5`/`cache`/`cfx_uart`/`arch-uart` 均 0 命中、`tdd/arch.yaml` 中 `arch-uart` 0 命中）。
- 抽 ≥5 格现场重算行号命中：`WumingParams.scala.patch:141/271`、`GewuFile.scala.patch:1594`、`node_cfx.cc.patch:57/285`、`fs.py.patch:177`、`time_oracle.py:77`、`cfx-aliases.txt:21`、`arch.yaml:453`。
- 表头：`909348be24a3fb3cabfe5c3f12bc0a54bee7a416` 为本次刷新基线 commit（有效 commit，非当前 HEAD；rebase 后 HEAD 为 `3477d6ac6`）；`ebee64362` 历史说明保留（`git cat-file -t ebee64362`=commit）。
- 门控：`check-comment-refs`/`check-knowledge-refs`/`check-task-number-refs`/`check-manifests-guard` rc=0；`make check` rc=2 唯一红 `check-temp-dirs`（他任务陈旧临时目录 0 B，非本任务），PASS 数 3494，无其它红。
- 注入：独立注入 `node_cfx.cc.patch:57:kCfxhaMap`→`:9999` ⇒ validator `fail=24 rc=1`，`cp`+md5 还原回绿（md5 `5fa4a19b…`/`2b899782…`）；非 git 还原。
- rebase：基线 `909348be2` → master `03abd2150`（仅 `milestones-m23.md`，无文件重叠）rebase rc=0；rebase 后 `merge-base --is-ancestor master HEAD` 成立，validator + 4 项 ref 门控复跑全绿。
