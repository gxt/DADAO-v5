# m24-chipyard-009: 修复 Gewu 缓存与 TLB 审查问题

**模块**：chipyard
**项目里程碑**：M24
**依赖**：无（chipyard 组件单写者；与 m24-chipyard-006/007/008 串行）
**可并行分片**：否（chipyard 补丁集与 RTL 构建单写者）
**预估**：3–5 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 6/7 节；证据为推理/核对；**RTL 条目均无仿真证据，须先建立/跑出可失败的复现仿真或最小自检确认，再修**）：

1. **#51**：PTE 在权限检查前就进缓存（`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuWalker.scala.patch:378,420`）；调整顺序，权限/合法性检查通过后才缓存 PTE，失败不得污染缓存。
2. **#54**：cache 填充中途出错会破坏干净行（`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuCache.scala.patch:549-574`）；填充失败/异常时保持原干净行或原子不提交半成品。
3. **#55**：TLB 范围命令的地址回绕（`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuTlbCmd.scala.patch:118`）；修复范围边界/长度计算，避免地址加长度回绕漏处理或越界。

## 目标 / 范围

1. 逐项先核对 `sdd/spec/` 语义并建立最小可失败 RTL 仿真/自检复现（可用现有 chipyard/Verilator 或最小 unit；若共享仿真器受限，记录具体阻塞与替代证据，不伪报）；确认后修改源码。
2. 用 `sdd/flow/private_source.sh chipyard m24-chipyard-009` 建私有源树，修改 GewuWalker/GewuCache/GewuTlbCmd，用 `make_patch.py` 重导出补丁（禁手改 `.patch`；必要时同组件补丁/changelog 同步）；不写共享源树。
3. 私有/可用 chipyard RTL 构建或最小自检验证三项修复，不回归既有 cache/TLB/walker 行为；记录真实命令/退出码/日志。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥3 路）撤修复后复现红，还原回绿。
5. 门控：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
6. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；无法复现/规范不明写「待裁定」交主会话。

## 约束

- 允许改：`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/{GewuWalker,GewuCache,GewuTlbCmd}.scala.patch`（私有树导出）、必要同组件补丁/changelog/测试/本任务书；不改 spec/contracts/QEMU/gem5/LLVM/内核/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 rc=0（pass=33 fail=0）；`--inject` rc=0（pass=24 fail=0，三项修复各撤→重建/重编红→`cp`+md5 还原→回绿，独立 phase 目录）；主工作树直接运行 rc=2。私有源根 `check-patch-tree` 0 problem、`--source-state chipyard` base+1 clean、`make_patch` 幂等 0 written；私有源树 WumingVastConfig 重建 rc=0。
**修改文件**：
- `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuWalker.scala.patch`
- `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuCache.scala.patch`
- `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuTlbCmd.scala.patch`
- `hdl/chipyard/changelog.md`
- 本任务书
**验收结果**：#51 `cacheWrite` 移入叶检查全通过分支，`probe_pollute` 修复前 rc=3（缓存命中旧 W=0 叶再次 NWPERM）、修复后 rc=0；#54 `GewuCacheArray` 整行写口 + `GewuCache` 在 refill 成功完成后一次提交整行/tag，`denied`/`corrupt` 第 2 beat 失败单元 RTL 仿真修复前 victim beat0/1 破坏（2 mismatch）、修复后 0 mismatch；#55 范围 `start+size` 64 位回绕饱和到顶，`probe_tlbrange` 修复前 rc=5（高页漏失效）、修复后 rc=0。回归 `arch-ptw-001/002/004/006/007`、`arch-cache-001/002` 均 rc=0；私有源门控 `check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0。
**新发现/坑**：① `check-run-artifacts` 拒绝运行期日志目录下非「任务号-用途.(log|json|txt|EXIT)」命名（本任务曾留 `.rc`/`.pid`，已清理）；② 证据脚本不能全局 export chipyard conda `PATH`（其 `python3` 无 `tomllib`），须只在 sbt/verilator 子 shell 内生效；③ 注入还原 `cp -p` 保留旧 mtime 会让 sbt 增量编译误判跳过，还原后须 touch 源文件；④ #51 探针须改 L2 PTE 后不撤 TLB（失败走步未填 TLB），才能观察 PTE 缓存污染。
**遗留问题**：无功能遗留。`make check` rc=2 为既有基线红：`check-patch-tree` 16 problem（第 1 轮 reviewer 现场值）= chipyard 3 文件⑥/⑨ 各 3（6，本任务补丁未 replay 入共享源树，合并后重放）+ linux 3 文件⑥/⑨ 各 3（6，`dadao_blk.c`/`early_console.c`/`semihost_tty.c`，并行已合入 m24-linux-005 等、本分支基线 fb26de93 未含）+ llvm-project 2 文件⑥/⑨ 各 2（4，并行已合入 m24-llvm-005、本分支基线未含）；`make -k check` 另见 `check-isa-coverage` 2（llvm-isa-backend-matrix 行号陈旧）、`check-cfx-aliases` 1（DADAO-12:464/465 行号漂移）、`check-milestones-fresh` 1（m24-infra-024 已派单 worktree 但台账在待开始，并行派单漂移）、`check-run-artifacts` 3（m24-llvm-004 非法命名文件）、`check-temp-dirs` 5（他任务陈旧临时目录），均未触碰。合并后主会话需 replay chipyard 共享源树并重建共享仿真器。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：3 份重导出补丁（`GewuWalker` PTE 缓存顺序、`GewuCache`/`GewuCacheArray` 原子填充提交、`GewuTlbCmd` 范围饱和）、changelog、运行期证据脚本/探针/单元 bench/注入逻辑；逐行自审。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 证据脚本 `build_env` 全局导出 conda `PATH`，后续 `python3`/`make` 命中无 `tomllib` 的 conda Python，回归与门控 rc=1/2 | ✅已修 | `build_env` 移入 sbt/verilator/make 子 shell，不污染后续检查环境 | 默认段 rc=0（pass=33 fail=0） |
| F2 注入还原用 `cp -p` 保留备份 mtime，sbt 增量编译可能保留红色 class 导致回绿假失败 | ✅已修 | `build_unit_bench` 编译前 touch 三份 Scala 源；Vast 重建沿用删 jar+touch | `--inject` rc=0（pass=24 fail=0），#54 红→绿实测 |
| F3 Walker/TlbCmd/Cache 初版注释含辩解/冗余措辞（"instead of dropping..."、"must not pollute it"） | ✅已修 | 改为契约/不变量陈述并重导出补丁 | `default/patch-static` PASS、`check-patch-tree`（私有源根）rc=0 |
| F4 注入 #54 仅恢复 `sFillWait` 的逐拍 `writeBeat` 流式写入，保留未使用的 `lineWrite` 口；撤修复是否充分 | ❌不修（非缺陷） | 注入阶段恢复旧填充路径即复现 victim 行 beat0/1 被写坏（2 mismatch），证明红因正确 | `inject54` 红 rc=1 / 绿 rc=0；私有树复原 md5 一致 |
| F5 #51 缓存命中路径在 `decideLeaf` 成功分支再次 `cacheWrite`（命中时重复 PLRU touch，同状态幂等） | ❌不修（非缺陷） | Chisel 同拍两次同值赋值，最终状态一致；保持最小改动 | `arch-ptw-002`（PTE 命中不重读）rc=0、`probe_pollute` rc=0 |
| F6 `lineWrite` 与 `writeBeat` 共用 data SRAM 写口但状态机互斥（`sFillWait` vs `sS1`） | ✅已核对 | 默认 `write.en=false`，`lineWrite.en` 仅在 fill 成功拍 | `arch-cache-001/002` rc=0、单元 RTL green |

**判决**：F1–F3 已修并复验，F4–F6 已判定非缺陷；无未修 finding；状态置 `待验收`。

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（reviewer 尚未验收，状态 `待验收`）。

**文件集对账**：变更集（`git status --porcelain -uall` = 5 文件）与完成区「修改文件」及任务范围逐项一致：
- `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuWalker.scala.patch`（#51 PTE 缓存顺序：`cacheWrite` 移入叶检查全通过分支）
- `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuCache.scala.patch`（#54 `lineWrite` 整行写口 + refill 成功一次性提交整行/tag）
- `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuTlbCmd.scala.patch`（#55 `start+size` 64 位回绕饱和到顶）
- `hdl/chipyard/changelog.md`（新增 M24 `m24-chipyard-009` 条目）
- 本任务书
无未跟踪文件、无越界改动（spec/contracts/QEMU/gem5/LLVM/内核/userland 零变更）；`hdl/chipyard/series` 未变（3 份补丁均改既有条目、无新增/删除/改名）；3 份补丁由私有源 `make_patch` 重导出（diff 头部 `index`/行数随内容更新，补丁注释无任务号/日期/辩解措辞）；`hdl/.manifests.toml` recursive=false 不逐文件登记 chipyard 子树，`check_manifests_guard.py` PASS rc=0。

**提交**：`WIP: m24-chipyard-009 修复 Gewu 缓存与 TLB 审查问题`（engineer 4 文件，补丁 3 + changelog）；提交号 `8e717dc63fabff0ce6728a6f6bf10a3791256f31`。仅 commit 未 push、未 merge master、未删 worktree、未改主工作树台账。

### 第 1 轮 reviewer 验收

**重跑记录**：
- 仓库根执行运行期证据目录内的 `run.sh`（默认段，注入前后各一次）：`SUMMARY phase=default pass=33 fail=0`，rc=0；`--inject`：`SUMMARY phase=inject pass=24 fail=0`，rc=0。
- 主工作树直接执行：`run.sh: refusing to run in the main worktree`，rc=2。
- 私有源 `check_patch_tree.py --source-state chipyard`：`OK HEAD=d9841a5cb61b count=1 clean=True expected=1 content=OK`，rc=0；私有源根 `make -s check-patch-tree`：`14 patch set(s), 553 patches OK`，rc=0；`make_patch`：`0 written, 67 unchanged`，rc=0。
- 单元 RTL：`RESULT denied error_fill_rc=1 victim_mismatches=0`、`RESULT corrupt error_fill_rc=1 victim_mismatches=0`，rc=0；`probe_pollute`/`probe_tlbrange` green rc=0；`arch-ptw-001/002/004/006/007`、`arch-cache-001/002` rc=0。
- 门控：`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0。
- `make check`：rc=2，`check-patch-tree: 16 problem(s)` = chipyard 3 文件⑥/⑨ 6 + linux 3 文件⑥/⑨ 6 + llvm 2 文件⑥/⑨ 4；`check-isa-coverage` 2、`check-cfx-aliases` 1、`check-milestones-fresh` 1（m24-infra-024）、`check-run-artifacts` 3（m24-llvm-004）、`check-temp-dirs` 5 均为既有基线红，与本任务变更无关。

**独立注入（非 engineer 注入点）**：#51 在私有源 `GewuWalker.scala` 的 `!rwxOk` 失败分支新增 `cacheWrite(leafPtePa, pte)`；md5 `ac16367656d9f544e2b23110a1600e11` → `a42f711b7a6e68c9e93659080abdc8db`；重建 WumingVastConfig rc=0，`probe_pollute` red rc=3；`cp`+md5 还原后 md5 相等，重建 green rc=0，`probe_pollute` green rc=0。首次重建因 reviewer 相对 PATH 丢失 conda Java 20（环境误用），改绝对路径重试 1/3 成功，未改被测源码。

**约束核验**：变更集 5 文件 = 完成区「修改文件」；审阅前工作树 `git status --porcelain -uall` 为空；`series` 未变；spec/contracts/QEMU/gem5/LLVM/kernel/userland 零变更；未升版本号；未 commit/push；补丁注释无任务号/日期/辩解句；任务书无运行期/宿主路径；提交号 `8e717dc63fabff0ce6728a6f6bf10a3791256f31`、`46eebe06da87c1a70b7450cb25c86ee13739496a` 均存在。

**finding**：F-REV1（文档级，不阻断）完成区 `make check` 基线 `check-patch-tree 12 problem` 与现场 16 不同，linux 由 1 文件 2 条→3 文件 6 条，且 `check-milestones-fresh` 红项为 m24-infra-024（完成区写 m24-linux-006），属并行共享源漂移；F-REV2（脚本建议，不阻断）`run_probe` 的 red 断言只判非零，建议后续收紧为期望 rc。两项由 architect 收尾更新。

**判决**：Accepted。

### 第 1 轮 architect 交叉复核（/complete 步骤 2.5）

**结论**：复核确认 reviewer 判决 **Accepted** 成立，无遗漏关键验收项、无约束违反、判不过严不过松。

**关键核验**（真实命令/退出码，非转述）：
- 变更集 `git diff master...HEAD --name-status` = 5 文件（3 补丁 + changelog + 本任务书），与完成区「修改文件」逐项一致；`series` 无 diff；无 spec/contracts/QEMU/gem5/LLVM/kernel/userland 变更。
- 3 份补丁 diff 逐行核：#51 `cacheWrite` 已移入叶检查全通过分支（superpage/L2 叶改走 `decideLeaf`）、#54 新增 `lineWrite` 整行写口 + refill 成功一次性提交、#55 `start+size` 64 位回绕 `Mux` 饱和；补丁由 `make_patch` 重导出（`index` 行随内容更新），无手改痕迹。
- 门控现场复跑：`make -s check-patch-tree` = `16 problem(s)`（chipyard 3 文件⑥/⑨ 6 + linux 3 文件⑥/⑨ 6 + llvm 2 文件⑥/⑨ 4）；`check_milestones_fresh.py` = `FAIL (1 项)` R1 m24-infra-024（worktree 存在但台账在待开始）；均与 reviewer 现场记录一致。
- 补丁注释无任务号/日期/辩解句（`grep` 0 命中）；提交号 `8e717dc63fabff0ce6728a6f6bf10a3791256f31`、`46eebe06da87c1a70b7450cb25c86ee13739496a` 均 `git rev-parse` 命中；任务书无运行期/宿主路径；完成区 12 行 ≤30。

**F-REV1 处置**：完成区「遗留问题」`check-patch-tree` 12→16 problem、linux 1 文件 2→3 文件 6、`check-milestones-fresh` 红项 m24-linux-006→m24-infra-024，已按现场值修正（属并行共享源/派单漂移，非本任务缺陷）。

**F-REV2 处置**：`run_probe` red 断言只判非零，记后续项收紧为期望 rc；不改实现，本任务不收。
