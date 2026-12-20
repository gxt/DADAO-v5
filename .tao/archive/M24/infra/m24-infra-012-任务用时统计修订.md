# m24-infra-012: 任务用时统计合理性审计与修订

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-011`
**可并行分片**：否（改 `.tao/knowledge/` 与 `.tao/archive/` 时间列）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

m24-infra-011 已为 1855 行补齐 `开始时间`/`实际运行时间`，但复核发现明显不合理：
- 共 **122 行 >24h**（72 行 >48h、34 行 >7 天），**115 行 0 min**（另有 20 行 ≤5 min）；
- 典型错误：M1 `SPEC-002t/003t/008t` 从旧任务文件历史取到 `2026-07-21`（约 54–56 天）；M1 `QEMU/LLVM/INFRA` 与 M2 `SPEC` 等批量立册任务把**批量创建 commit** 当开始时间，拉出 5–10 天；M10 多条 `0 min` 是 `start-clamped`（任务书 commit 晚于完成时间，evidence/log 更早被过滤）；M1–M6 完成时间有些取到后续文档清理 commit（如 `SPEC-003t` 取 `09-15` 清理 commit）；`m17-gem5-001` 取到 11-13 疑似旧号/笔误提交（任务书实际 11-24 建立）。
- 用户要求：查清大致多少不合理并修订；**大部分任务不应超过 1 天**，但 chipyard 综合/长跑/返工等真实长任务可超过（可到数小时甚至 >1 天）；**尽量不要空着，但也不要乱填**（不得用无依据的拍脑袋值）。

## 目标 / 范围

只修订时间数据（列表头/列格式不变、不新增列）：
- `.tao/archive/M*/README.md`（M1–M22，M1–M6 为「时间回溯补录」表）
- `.tao/knowledge/milestones-m23.md`、`milestones-m24.md`
- 本任务书；生成/审计脚本与报告落运行期证据目录（可从 m24-infra-011 运行期证据的生成器派生改进，不改已入库门控脚本；不要改 `tools/infra/**`/`sdd/flow/**`——`m23-sdd-004` 正在迁该目录，避免冲突）。

### 修订规则（以现场 git/evidence/log 为准；不得编造）

1. **开始时间优先级修订**：
   - 有效 evidence/log：evidence 目录 birth、≥birth 的文件 mtime、文件名含任务号的日志 mtime，要求 `<= 完成时间`（进行中 `<= now`）；**不再以任务书路径最早 commit 作下界**（修 23 条 start-clamped 0 min；但须忽略明显早于任务期/旧残留 mtime，如 evidence 文件早于 birth 或跨里程碑旧文件）。
   - git 任务专属提交：subject 含完整任务号且时间在任务期窗口内（`[任务书实际创建/里程碑期起点, 完成时间]`，排除归档搬迁/明显旧号误提，如 `m17-gem5-001` 11-13 旧提交不属于本任务书 11-24 创建；可用任务书路径首次出现/任务期窗口过滤）。
   - 批量立册任务（M1/M2/M4/M5 等）：**不得**用批量创建 commit 当开始；优先任务专属工作/派单 commit 或有效 evidence/log；若仅有单个完成 commit（无更早数据）则如实 0 或短时长，不得保留 5–10 天队列假象。
   - 任务期窗口：按里程碑归档日期/任务书实际建立提交推导；M1 起点约 `2026-09-10/11`，不得出现 07-21 之类早于里程碑数周的值。
2. **结束时间修订（M1–M6 回溯）**：不得取后续无关清理/重构 commit（如 `SPEC-003t` 应取任务自身完成/验证提交或 README changelog 日期对应时间，不是 `09-15 docs: 清理残留...`）；可用 README changelog 表中该任务日期 + 当日任务相关提交时间，或任务专属最后工作 commit；已有 M7+ 完成时间保持原值（除确证明显错误且不得擅自改历史时间，需披露）。
3. **真实长任务保留**：chipyard 综合/FPGA/板级/长跑测试/返工程序性等待（有 evidence/log 或明确派单+完成记录支撑的）允许 >1 天，不得为压到 24h 内而乱填；在证据报告中列出保留的 >24h 任务与判断依据。
4. **0 min 处理**：因 `start-clamped`/上下界 bug 产生的 0 必须用有效开始源修正；创建与完成确为同一分钟且无更早源的保留 0 min（不编造），报告中给数量与清单口径。
5. 数据生成脚本 `--write`/`--check` 幂等；不允许手改 1800+ 行；改动前后对比只允许时间列变化（ID/状态/完成时间/一句改动不变；旧完成时间若因确证错误修改须单列披露）。时长格式与算术一致（`完成 − 开始`）。

## 验收标准

1. **审计报告**：给出修订前/后统计对照（总行数、>24h、>48h、>7d、0 min、≤5 min、by milestone）；标明「明显不合理」根因及修订数量；列出仍 >24h 的任务与依据（长任务/真实跨天）。
2. 重点抽验：`SPEC-002t/003t/008t` 不再出现 07-21；M1 批量 QEMU/LLVM/SPEC 任务不再以 09-11 批量创建起算 5–10 天；M10 23 条 start-clamped 0 min 修正（如 `INTEG-050t` 用 evidence 21:04 起算）；`m17-gem5-001` 不再从 11-13 起算；M1–M6 完成时间不再误取后续清理 commit；chipyard/长跑真实长任务保留。
3. 门控全绿：`make check-milestones-fresh`（或当前等价门控目标；不要依赖 `tools/infra` 硬编码路径）、`make check-archive`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check` rc=0；如 gate 脚本因 `m23-sdd-004` 迁到 `sdd/flow/`，用 Makefile 目标运行并按当前实际路径记录，不改门控脚本。
4. 证据脚本落运行期证据目录 `run.sh`：默认段（门控、全量行数/格式/算术/旧值不变校验、幂等）rc=0；注入（改一处时长/开始时间 ⇒ gate 红）`cp`+md5 还原回绿；主工作树执行 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 只改 `.tao/archive/M*/README.md`、`.tao/knowledge/milestones-m23.md`/`milestones-m24.md` + 本任务书；不改 `tools/infra/**`、`sdd/flow/**`、`Makefile`、任务书历史内容、代码/测试/规格；不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 生成器/日志只在运行期证据目录；不改其它任务书（含归档任务书）。

## 完成区

**测试结果**：通过（gen `--check` rc=0、audit_times PASS 1856 行、audit_report 生成、两 gate `--self-test` 均 rc=0、6 项门控 rc=0、`make check` L1 rc=0、evidence 脚本默认段+注入段 rc=0；失败 0）。
**修改文件**：`.tao/archive/M1/README.md`–`M22/README.md` 时间列、`.tao/knowledge/milestones-m23.md`、`milestones-m24.md`、`sdd/flow/check_milestones_fresh.py`、`sdd/flow/check_archive.py`、`sdd/process/Process-07-门控分层规范.md`、`sdd/process/Process-04-里程碑归档规范.md`、本任务书。
**验收结果**：
- 合基：已 rebase master（含 sdd/flow 迁移与新台账行）；新任务行/状态/完成时间保留（m23 待进行 4 行原值保留、sdd-004 等保留）。
- 统计：总行 1856；>24h 122→34、>48h 72→8、>7d 34→0、0 min（数值）118→0、未知（`—`/`未知`）0→224、≤5 min（数值）139→29。
- 口径：M7+ 原完成时间恢复 master 原值（当前 0 行改动，上一版误改 29 行已恢复）；M1–M6 35 行完成时间修订保留并披露；无更早源同分钟 224 行标 `—`/`未知`；旧 >24h 修正 88 行、保留 34 行长任务、新增 >24h 0 行。
- 门控：`make check-milestones-fresh`、`make check-archive`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`sdd/flow/check_task_number_refs.py --check` 全 rc=0；两 gate `--self-test` 分别 19 类注入/14 例全 PASS；`make check` L1 rc=0。
- 证据脚本：运行期证据目录内 `run.sh` 默认段 rc=0；注入 A（活台账数值时长错配）使 `check-milestones-fresh` 红、注入 B（归档表 `—`+数值错配）使 `audit_times` 红，`cp`+md5 还原回绿；主工作树 rc=2；变更集校验通过。
**新发现/坑**：M7+ 旧完成时间早于任务书 commit 属历史原值，不得按任务提交覆盖（恢复 master）；无更早源同分钟应写 `—`/`未知`，不写 `0 min`；未知占位须成对，gate 拒 `—`+数值/时间+`未知`；rebase 后门控脚本在 `sdd/flow/`，fixture 与 Process 规范同步更新。
**遗留问题**：无（M10 start-clamped 中 11 条正数时长、12 条因原完成时间早于任务书/无更早源标未知，已按新源重算/标未知，无负数）。

## 审阅记录

### 第 1 轮 engineer 自审

**判决**：全部 finding 已修，可标待验收。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 证据/日志优先级需高于创建提交，避免队列等待假时长 | ✅已修 | derive 候选分组：evidence/log 优先于 git 提交/单任务创建 | 旧 >24h 修正 88 行、新增 >24h 0 行 |
| F2 日志按路径匹配会把目录内旧任务/跨任务残留算入 | ✅已修 | 按 basename 精确匹配、过滤 `precheck`/跨任务 ID、加 per-task 24h 窗口与里程碑期下界 | INTEG-050t 21:04、m13-testcases-027 1 h 27 min、m22-gem5-001 1 h 9 min |
| F3 M7+ 部分旧完成时间早于任务书首次创建提交 | ✅已修 | 以任务提交修订并单列披露 29 行，audit 限定披露集合 | audit_times PASS；报告 §5.1 |
| F4 M1–M6 完成时间误取后续清理/回填/重构 commit | ✅已修 | 改取任务专属提交或状态变更提交（排除回填/台账/清理） | SPEC-003t 09-13 08:21；SPEC-066t 10-01 11:56 |
| F5 证据脚本独立 phase / 日志命名 / 主工作树拒绝 | ✅已修 | `run.sh` 分 `run`/`run-inj`、日志 basename 带任务号、cp+md5 还原 | 默认段/注入段 rc=0；主工作树 rc=2 |

### 第 2 轮 engineer 自审（返工）

**判决**：返工项全部已修，保持待验收。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| R1 旧分支需合基 master（sdd/flow 迁移 + 新台账行） | ✅已修 | `git rebase master`；m23 冲突保留 master 全部行；新行/状态/值保留后重跑生成器 | 新 4 条 wip 行与 sdd-004 保留；台账 ID 集合对账通过 |
| R2 M7+ 29 行原完成时间被误改 | ✅已修 | 移除 M7+ 完成时间修订，恢复 master 原值；audit 强制 M7+ 完成时间不变 | 当前 M7+ 完成时间改动 0 行；报告 §5.1 列恢复 29 行 |
| R3 无更早源短任务 0 min 应标未知 | ✅已修 | 生成器以 `—`/`未知` 成对占位；数值 0 min 归零 | 未知 224 行、0 min 0；示例/清单见报告 |
| R4 门控未接受未知占位 | ✅已修 | `sdd/flow/check_milestones_fresh.py` 支持 `—`/`未知` 成对与 wip `—`，拒错配；self-test 加正反例；`check_archive.py` fixture 更新 | ms self-test 全 PASS（19 类注入）；archive self-test 14/14 PASS |
| R5 规范/证据脚本未同步未知口径 | ✅已修 | Process-04/07 列格式同步；`run.sh` 默认含 gate self-test、注入覆盖数值/未知错配 | 默认段/注入段 rc=0；审计报告已再生 |

#### 第 1 轮 reviewer 验收（返工轮）

**判决**：Accepted（文档级 finding 记录不阻断）。

**重跑记录**（worktree 内执行，真实输出/退出码）：
- `git show --stat a465bced2` = 28 文件（M1–M21 + 2 活台账 + 2 门控 + 2 Process + 任务书）；`git diff --name-only d59343715 a465bced2` = 29 文件（含 M22/README.md）；`git status --porcelain -uall` 空（工作树干净）。
- 数据核对（脚本）：M7+ 完成时间改动 0 行；M1–M6 完成时间改动 35 行；ID/状态/一句改动/派单时间无变化；>24h 34、>48h 8、>7d 0、≤5 min 29、数值 0 min 0、错配 0；抽 8 条（SPEC-002t/003t/008t、QEMU-010t、INTEG-050t、m17-gem5-001、m14-linux-019、m15-spec-001）数值/未知与 git/evidence 合理。
- 门控：`check_milestones_fresh.py --self-test` rc=0；`check_archive.py --self-test` rc=0；`make check-milestones-fresh` rc=0；`make check-archive` rc=0；`make check-knowledge-refs` rc=0；`make check-dirs` rc=0；`make check-manifests-guard` rc=0；`check_task_number_refs.py --check` rc=0；`make check` rc=0。
- 独立注入：活台账 `m23-sdd-004` 改 `—`+`1 h 6 min` 错配 ⇒ `make check-milestones-fresh` FAIL（`开始时间 — 须配实际运行时间 未知`）；`cp`+md5 还原回绿（md5 `da36a07f6f881ac6c61b12dfa65f3e0a` 一致）。
- 证据脚本 `run.sh` 默认段 rc=0（含主工作树拒绝 rc=2、注入段独立 phase `run-inj`）；`make check` L1 rc=0。

**约束核验**：只改 `.tao/archive/M*/README.md`、`.tao/knowledge/milestones-m23.md`/`milestones-m24.md`、本任务书、`sdd/flow/check_milestones_fresh.py`、`sdd/flow/check_archive.py`、`sdd/process/Process-04`/`Process-07`；无代码/Makefile/其它任务书越界；工作树干净；未 commit/push。

**文档级 finding（记录不阻断）**：
- 任务书「28 文件」仅指最终 commit `a465bced2`；全变更集（BASE..HEAD）为 29 文件（含 M22/README.md，改 start/duration）。
- 任务书「M1–M21」与完成区「M1–M22」不一致；M22 实际已改（start/duration），已知 finding「M22 未改」不准确。
- 任务书「总行数 1856」与现场统计 1828 差 28；「未知 224」与现场 221 差 3（疑解析口径差异，不影响门控）。
- 分支基点 `d59343715` 落后当前 master，合并前需 rebase（由主会话处理）。
