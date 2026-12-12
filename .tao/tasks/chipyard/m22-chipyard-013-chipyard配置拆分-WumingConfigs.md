# m22-chipyard-013: chipyard 配置拆分（WumingConfigs.scala）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-005`（同组件单写者，005 完成后派单）
**可并行分片**：否（`chipyard` 补丁集与 `series` 单写者）
**预估**：4–8 h
**档位**：中改（配置拆分 + 重建对照，复核 ≤40 min）
**状态**：已验证
**派发条件**：`m22-chipyard-005` Accepted

## 背景

- `generators/chipyard/src/main/scala/config/DadaoConfigs.scala` 目前把三类内容放在同一文件：共享 fragment（`WithDadao*`）、两套地址图、Wuming Tiny/Vast 的全部配置类。
- wuqing 的配置已经单独成文件（`WuqingConfigs.scala`），并复用 `DadaoConfigs` 里的共享 fragment；Wuming 侧仍混在一起，阅读与维护成本高。
- 用户裁定：把 Wuming 的配置类拆成独立文件（形态与 `WuqingConfigs.scala` 一致），**配置名、参数、地址图、生成 RTL 均不变**。

## 目标

1. 新建 `generators/chipyard/src/main/scala/config/WumingConfigs.scala`，迁入：
   - `WumingTinyBaseConfig`、`WumingTinyConfig`、`WumingTinyTraceConfig`、`WumingTinyFPGAConfig`；
   - `WumingVastBaseConfig`、`WumingVastConfig`、`WumingVastFPGAConfig`。
2. `DadaoConfigs.scala` 保留**共享片段与地址图**，供 Wuming 与 wuqing 共用：
   - `WithDadaoTinyAddressMap`、`WithDadaoIncoherentCoherence`、`WithDadaoNoAtomicNoInterrupts`、`WithDadaoFPGA50MHz`、`WithDadaoVastAddressMap`；
   - `WumingTinyAddressMap`、`WumingVastAddressMap`（被上述 fragment 与 WumingConfigs 引用）。
   同一符号不得在两处定义。
3. 配置名与参数不变（`CONFIG=WumingTinyConfig` 等被 Makefile/脚本引用）；WumingConfigs 不新增/删除 profile。
4. `series` 由 `make_patch` 重导出（新增一行 `.../config/WumingConfigs.scala.patch`），不手改。
5. **可达 FAIL ≥1 路**：从新文件删掉一个被引用的配置类（或漏迁一个 fragment 的定义）⇒ elaboration 失败；恢复后通过。

## 验收（逐条贴真实 rc/输出）

1. 文件清单：`WumingConfigs.scala.patch` 与 `DadaoConfigs.scala.patch` 的行数；`grep` 证明 `Wuming*Config` 类只在 WumingConfigs、共享 fragment/地址图只在 DadaoConfigs。
2. 生成物对照：`WumingTinyConfig` 与 `WumingVastConfig` 各做一次 `make verilog`（或等价 elaborate），rc=0；与拆分前的生成文件集合一致；若 md5 不同，逐文件说明是否仅为注释/行号。
3. wuqing 不回归：`WuqingTinyConfig`（及 FPGA 变体）elaborate rc=0，证明共享 fragment 未被搬走。
4. 可达 FAIL（见目标 5），注入/还原 `cp`+md5。
5. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-013`；补丁只 `make_patch`。
- 只拆文件，不改任何 config 的参数/地址图/频率；不改 RTL 与 `spec/`/`contracts/`。
- 代码/注释不写任务号；注释只写事实（新规则）。
- 完成区不写运行期路径。

## 待裁定

- 地址图对象（`Wuming*AddressMap`）放 `DadaoConfigs` 还是随配置一起迁走：默认留 `DadaoConfigs`，因为共享 fragment 与 wuqing 引用它；若迁走需同时改 wuqing 的引用。
- 拆分后是否顺手把 `DadaoConfigs` 改名为更准确的名字（如 `DadaoFragments.scala`）：默认不改（改名会动 `series` 与引用，超出本任务）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 84/84 PASS、`--inject` 段 8/8 PASS；Tiny/Vast 生成文件集合与 md5 与拆分前逐项一致；Wuqing Tiny/FPGA `make verilog` rc=0。
**修改文件**：`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`（385 行）、同目录 `WumingConfigs.scala.patch`（新增 203 行）、`components/chipyard/series`、`components/chipyard/changelog.md`、本任务书。
**验收结果**：
1. 源文件 `DadaoConfigs.scala` 379 行、`WumingConfigs.scala` 197 行；两文件 class/object 名零重复；7 个 `Wuming*Config` 只在 WumingConfigs，5 个共享 fragment + 2 个地址图只在 DadaoConfigs。
2. `WumingTinyConfig`/`WumingVastConfig` 的 `make verilog` rc=0、`%Error` 0；生成文件集合 358/356 个，与拆分前 `cmp` 一致，md5 清单亦逐字节一致（零行为变化）。
3. `WuqingTinyConfig`、`WuqingTinyFPGAConfig` 的 `make verilog` rc=0、`%Error` 0，共享 fragment 未被搬走。
4. 注入（删 `class WumingVastConfig`）`make verilog` rc≠0 且日志命中 `WumingVastConfig`；`cp`+md5 还原后 rc=0、`%Error` 0、私有树 `git status` 空。
5. 门控：`check-patch-tree`（chipyard 55 patch = series 55）/`--source-state` base+1 clean content=OK/`check-component-changelog`/`check-index-blobs`/`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks` rc=0。
6. 变更集仅 chipyard 补丁集 + 任务书；未改 `spec/`/`contracts/`/`.tao/contracts/`；未提交/未 push。
**新发现/坑**：
- 工作树内 `.cache` 需软链主仓；私有 chipyard 树的 `.conda-env` 软链要写 `.git/info/exclude`，否则 `--source-state` 报 dirty。
- `make verilog` 会沿用 `.classpath_cache/chipyard.jar`；改源码后须删 jar 或确保 mtime 更新，否则可能拿旧字节假绿。
- 证据脚本里 `grep`/`git status` 的空输出要用 `${VAR:-empty}`，空串与 `empty` 比较会恒 FAIL。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行核对：新文件头只含许可证、Wuming 身份、`package chipyard` 与 `Config` 导入；`DadaoConfigs` 相对基线为纯删除 + 保留片段，新文件正文与基线被删块逐字节相同（脚本 `verbatim True`）；两文件 class/object 名无交集；拆分前后 Tiny/Vast 生成物文件集合与 md5 完全相同。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 首版拼接在 Dadao 留双空行、Wuming 少一行空行 | ✅已修 | 按原文件切片重排空行；Dadao 379 行、Wuming 197 行 | 逐字节 `verbatim True`；`run.sh` static PASS |
| F2 证据脚本用空串与 `empty` 比较（注入还原后 clean 检查） | ✅已修 | 改为 `${st:-empty}` | 默认段 84/84、`--inject` 8/8 PASS |
| F3 注入阶段可能覆盖默认段日志 | ✅已修 | 注入/还原日志落独立 `phase-inj` 目录，tag 带 `-inj`/`-restored` | 两阶段证据目录分离 |

判决：finding 全部已修；未改 RTL/配置参数，注释仅随类搬运保持原文（历史任务号归 M24 清理）⇒ 状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑（reviewer 亲跑，任务 worktree 内执行运行期证据目录内的 `run.sh`）**：默认段 rc=0，`=== summary: pass=84 fail=0 ===`；与 engineer 存档输出逐条 `diff` 断言集 **IDENTICAL**。`--inject` 段 rc=0，`pass=8 fail=0`，断言集同样 IDENTICAL。4 个 `make verilog` 的 `.EXIT`=0（WumingTiny/Vast、WuqingTiny/TinyFPGA），`%Error` 均 0；生成文件 `358/356`，与拆分前基线 `.files`/`.md5` `cmp` **全部 identical**（reviewer 另对还原后 Vast 现场重算 md5 清单，仍 identical）。在主工作树执行同一脚本 rc=2（`refusing to run in the main worktree`），且未写任何文件。

**独立注入（reviewer 自做，非脚本）**：`cp`+md5（`15802a94…`）备份 → 删 `class WumingVastConfig` → `make verilog` **rc=2**，日志命中 `ClassNotFoundException: chipyard.WumingVastConfig` → `cp` 回 → md5 相等、私有树 `git status` 0 行 → 重建 **rc=0**、`%Error` 0，还原后 356 文件 md5 仍等于基线。

**拆分正确性（reviewer 从基线补丁重建源文件逐行比对）**：基线 `DadaoConfigs.scala` 569 行；拆后 379 行 = 纯删除（仅 delete/equal，保留行逐字节同）；新文件 197 行 = 8 行许可证/身份/package/import 头 + 正文 189 行。定义集 14 = 14 完全一致：7 个 `Wuming*Config` 只在 WumingConfigs，5 个共享 fragment + 2 个地址图只在 DadaoConfigs，两文件交集空、无重复定义。`make_patch.py --dry-run`（私有树）导出集合 58 = 磁盘 58 且含 `WumingConfigs.scala.patch`，dry-run 前后 md5 校验未写文件 ⇒ series 55 行符合 make_patch 口径。

**门控（reviewer 亲跑 rc）**：`check-patch-tree` 0（`chipyard: 55 patch(es)`、`13 patch set(s), 538 patches OK`，series 非注释行 55）· `check-source-state` 0（`chipyard: OK … count=1 clean=True content=OK`）· `check-component-changelog` 0 · `check-index-blobs` 0 · `check-dirs` 0 · `check-no-residue` 0 · `check-knowledge-refs` 0 · `check-tasks` 0。

**约束**：未提交（HEAD 仍 `0d4bb2496402b538228ff5cdf4c8151360503c79`、无 staged）· 变更集 5 文件 = 完成区声明（2 个配置补丁 + series + changelog + 本任务书）· `spec/`/`contracts/` 未动 · 完成区 17 行 · 审阅前后 `git status --porcelain -uall` 快照逐行相同、4 个补丁/series/changelog md5 全 OK · 未 push。

**合并风险**：`git diff --name-status HEAD master -- components/chipyard/ .tao/tasks/chipyard/` **为空**（master 现 `4701dcec2e97da90044a19ea3c5c42539a4f4277`，较审阅开始时的 `210aafe61…` 又前进 2 个提交，均只动 gem5/containers）⇒ 本任务 5 文件自基线起无人改过，无他人删除/重排。合并时需保留：series 仅 +1 行、changelog 仅 +4 行（M22 段末尾追加）、Dadao 补丁纯删除、新增 Wuming 补丁、任务书完成区/审阅记录。风险面：并行 worktree `m21-chipyard-044` 有未提交的同文件 `components/chipyard/changelog.md` 改动，须串行合并。

**判决：Accepted**（阻断项：无）。非阻断 finding：
- F1 被删 190 行 vs 新文件正文 189 行：少 1 行**边界空行**（原 `WithDadaoFPGA50MHz` 块与 `WumingTinyFPGAConfig` 注释之间），全文件 569→568；非空行全部逐字节同序一致、无双空行/缺分隔、零行为影响。完成区「逐字节一致」宜注明「除该边界空行」。
- F2 证据脚本 `inject: failure names WumingVastConfig` 区分度低（目标名恒出现在路径行），建议改判 `ClassNotFoundException: chipyard.WumingVastConfig`；实际根因已由 reviewer 亲验。
- F3 被迁注释仍含 `mNN-…` 任务号（两补丁合计 44 行，与基线 44 行守恒、未新增），`check_task_number_refs` report-only rc=0，归 M24 清理。
