# m24-spec-017: 同步 Toolchain-01 旧 escape 地址基址与 -multiple-to-single 状态

**模块**：spec
**项目里程碑**：M24
**依赖**：用户 2026-12-20 裁定授权改册（Toolchain-01 §3.1/§8）；`m24-spec-014/015` 已同步契约与文档
**可并行分片**：否（共享 `sdd/spec/Toolchain-01-汇编语言.md`/`contract-asm.md`）
**预估**：30 min
**档位**：小改（≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-20 对 `m24-spec-014/015` 留下的两处待裁定授权改册：

- `sdd/spec/Toolchain-01-汇编语言.md §3.1` 仍把 `异常现场基址 ::= "excp_cause_ip"` 列为地址表达式基址（注「仅 escape 使用」），但现 §2.4/§5 已规定 `escape cfxHA` **只有一个操作数**、`imms18` 必为 0（SBZ，非 0 ⇒ ILLI）、无地址表达式/偏移；§附录 0.5.4-rc 仍有旧 `escape imms20∈{0,4,8}/cg9 帧选择` 条目。
- `§8` 仍写 `-multiple-to-single`「v5 汇编器尚未实现（`Unknown command line argument`）」，但现行 LLVM 补丁已实现且默认关闭、启用时四条拒绝规则（`Toolchain-02 §4.2`、`contract-asm §8/§11` 已同步）。
- 同步面：`sdd/contracts/contract-asm.md §3.1` 仍列 `异常现场基址 ::= "excp_cause_ip"` 及「仅 escape 使用」注（因该段以前对齐未改的 spec §3.1）；`docs`/`.tao/knowledge/MEMORY.md` 等非 spec 旧口径已由 `m24-spec-015` 处理（核对无新残留即可）。

## 目标 / 范围

1. 修改 `sdd/spec/Toolchain-01-汇编语言.md`（用户授权改册；**版本号保持 0.5.4-rc 不升号**，在 0.5.4-rc 未发布变更记录内记录内容订正）
   - §3.1：删除地址表达式的 `异常现场基址 ::= "excp_cause_ip"` 产生式与基址枚举中的该项，`基址 ::= rb寄存器`；保留/必要时补一句 `escape` 不使用地址表达式（与 §2.4/§5 一致）。
   - §8：把 `-multiple-to-single` 状态改为现行口径——已实现（`llvm-mc` 选项）、**默认关闭**、启用时把多寄存器指令展开为同助记符单寄存器指令并遵守四条拒绝规则（`rb0` 基址/偏移寄存器 `rd0`/偏移寄存器落在被访问寄存器区间内/`ldm.*` 基址落在写入目的区间内），与 `Toolchain-02 §4.2` 对齐；保留「转换过程保持助记符不变」语义。
   - 附录 `0.5.4-rc`：订正旧 `escape imms20∈{0,4,8}/cg9 帧选择` 条目为现行 `escape cfxHA`（单操作数、`imms18=0` SBZ、非 0 ⇒ ILLI、出口意图取 `cg5 rc0–rc3`，与 §5/`DADAO-12 §5.1` 一致），并追加本次 §3.1/§8 内容订正记录（不写任务号/日期/ADR 装饰，按该册既有体例）。
2. 同步 `sdd/contracts/contract-asm.md §3.1`（最小同步、**版本号保持 0.5.3 不升号**，在文末变更记录追加内容说明）：删除 `异常现场基址` 产生式/条目与旧注记，注明 `escape` 不使用地址表达式（[Toolchain-01 §3.1] 指针保留）；核对 `contract-asm §8/§11` 已为现行 `-multiple-to-single` 状态无需改，其余契约/spec 无旧 escape 地址基址残留（可 grep `excp_cause_ip`/`multiple-to-single`）。
3. 验证与证据：grep/脚本证明改后 `sdd/spec/Toolchain-01` §3.1/附录无旧 `excp_cause_ip` 地址基址与旧 `imms20∈{0,4,8}`/cg9 帧选择口径、§8 无「尚未实现」且含默认关闭+四条拒绝；`sdd/contracts/contract-asm` §3.1 无旧基址且与 spec 一致；`python3 sdd/tools/check_spec_refs.py`（或对应 spec/contract 门控，以实际脚本名核对）、`check_asm_prose.py`/`check_asm_list_consistency.py`/`check_asm_list_drift.py`、`check_knowledge_refs`、`check_milestones_fresh`、`check_task_number_refs --check`、`make check`（L1）真实 rc=0；独立注入 ≥1 路（如回退 §8 为旧「尚未实现」或回填 §3.1 旧基址→检查脚本/断言 FAIL→`cp`+md5 还原回绿）；运行期证据目录内 `run.sh` 默认+注入、主树拒绝 rc=2、变更集口径；完成区≤30行、无运行期/宿主路径（运行期细节留日志）；第 1 轮自审写任务书、`**状态**` 改 `待验收`；不 commit/push；不改代码/补丁/版本号/清单（受管目录 sha256 机械同步除外）/其它 spec/contracts；不改 `sdd/data`；临时目录/日志命名按 `AGENTS.md §8`；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock`。

## 验收标准

1. Toolchain-01 §3.1/§8/0.5.4-rc 与 `contract-asm §3.1` 旧口径清零并与现行 `Toolchain-01 §5`/`Toolchain-02 §4.2`/`contract-asm §8/§11`/`DADAO-12 §5.1` 一致；版本号未升。
2. 检查/门控全绿、注入可达 FAIL→还原回绿、证据与完成区/自审合规、变更集仅允许文件、无越界。

## 约束

- 允许改：本任务书、`sdd/spec/Toolchain-01-汇编语言.md`、`sdd/contracts/contract-asm.md`、`sdd/spec/.manifests.toml`（仅受管目录 sha256 机械同步）、运行期证据/日志（不入库）。
- 不 commit/push/merge；不改其它 spec/contracts/版本；不跑长跑/板测/构建/硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则。

## 完成区

**测试结果**：通过 22/22（运行期证据目录内 `run.sh` 默认段 14 项 + 两路独立注入各 4 项）；失败原因：无。主工作树拒绝 rc=2。
**修改文件**：`.tao/tasks/M24/m24-spec-017-同步Toolchain-01旧escape地址基址与mts状态.md`、`sdd/spec/Toolchain-01-汇编语言.md`、`sdd/contracts/contract-asm.md`、`sdd/spec/.manifests.toml`（仅 Toolchain-01 sha256 机械同步，受管目录门控所需）。
**验收结果**：`python3 sdd/tools/check_spec_refs.py` rc=0；`check_spec_purity.py` rc=0；`check_spec_changelog.py` rc=0；`check_asm_prose.py --strict` rc=0；`check_asm_list_consistency.py` rc=0；`check_asm_list_drift.py` rc=0；`check_knowledge_refs.py` rc=0；`check_milestones_fresh.py --file .tao/knowledge/milestones-m24.md` rc=0；`check_task_number_refs.py --check` rc=0；`check_manifests_guard.py` rc=0；`make check`（L1）rc=0。文本/残留断言：§3.1 无旧基址且 `基址 ::= rb寄存器`；§8 含已实现/默认关闭/四条拒绝；附录 0.5.4-rc 无旧 `imms20`/`cg9`/帧选择；contract-asm §3.1 同步；版本号未升。
**新发现/坑**：受管目录 `sdd/spec/.manifests.toml` 含 sha256，改 spec 须同批机械同步（否则 `check-manifests-guard` 与 L1 红）；附录变更记录禁 `§`（`check-spec-changelog` 规则 8）；`check-temp-dirs` 曾被历史非活动临时目录阻断，清理后回绿。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

判决：全部 finding 已处置，任务状态改「待验收」。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 改 spec 后清单 sha256 需同批同步（否则 L1 红） | ✅已修 | `sdd/spec/.manifests.toml` 仅更新 Toolchain-01 sha256 | `check_manifests_guard.py` rc=0、`make check` rc=0 |
| 分支基线落后派单提交，`check_milestones_fresh` R1 报台账仍待开始 | ✅已修 | 工作树分支 fast-forward 至 master 派单提交（无新提交） | `check_milestones_fresh.py` rc=0 |
| 附录变更记录误用 `§` 会触 changelog 门控 | ✅已修 | 附录改用文字节名/册名，不写 `§`/任务号/日期 | `check_spec_changelog.py` rc=0、wording 检查 PASS |
| 注入测试需可失败且还原可回绿 | ✅已修 | 两路独立 phase 注入（§8 回退「尚未实现」、§3.1 回填旧基址）+ `cp`/md5 还原 | 两路均预期 FAIL 后还原回绿，22/22 PASS |

### 第 1 轮 architect 提交与文件集审核

档位：**WIP**（reviewer 尚未验收，任务状态 `待验收`）。

文件集对账（显式 staging，`git diff --cached --name-only` 与完成区「修改文件」逐项一致，无漏提/多提/越界/未跟踪残留）：
- 本任务书、`sdd/spec/Toolchain-01-汇编语言.md`、`sdd/contracts/contract-asm.md`、`sdd/spec/.manifests.toml` 共 4 文件。
- `.manifests.toml` 仅 Toolchain-01 sha256 单行机械同步（`4ad3ca05…` 与实测 sha256sum 一致，`check_manifests_guard` PASS「sha256 全符」），无其它清单增删改，受管目录门控合规必要。

关键核验：版本号未升（Toolchain-01 0.5.4-rc / contract-asm 0.5.3）；spec/contract 正文无任务号/ADR 装饰违规；§3.1 收窄为 `基址 ::= rb寄存器`、注 `escape` 不使用地址表达式（与 Toolchain-01 §5 `escape cfxHA` 单操作数/`imms18=0` SBZ 一致）；§8 `-multiple-to-single` 已实现/默认关闭/四条拒绝规则（与 Toolchain-02 §4.2 行 64–65、contract-asm §8/§11 一致）；附录 0.5.4-rc 订正条目与 DADAO-12 §3.6 `cg5 rc0–rc3` 出口意图一致、无旧 `imms20∈{0,4,8}`/cg9 帧选择残留（grep 仅命中 ×4 组跳转字段映射等合法处）；变更记录体例合规（无 `§`，`check_spec_changelog` PASS）。门控复验 rc=0：`check_manifests_guard`/`check_task_number_refs --check`/`check_knowledge_refs`/`check_spec_refs`/`check_spec_purity`/`check_spec_changelog`/`check_asm_prose --strict`/`check_asm_list_consistency`/`check_asm_list_drift`。完成区≤30 行、无运行期/宿主路径。

分支基线：`git merge-base HEAD master` = `99f036f41` = `master` = 任务分支 HEAD，无过期基线，无需 rebase。

首个提交 hash（逐字 `git rev-parse HEAD`）：`59c8e31449b8063ef733ef81044dd2cd8a9c7389`

> **换基注记**（reviewer 验收时追加，订正本条第 1 轮 architect 记录中已过期现场，不改历史事实）：本分支随 master 前进 rebase 至 `f1c78d22c`，上列两个提交由 `59c8e3144`/`7e9308509` 重写为 `9d665192d`/`0a6ee69fd`；`merge-base` 由 `99f036f41` 前移至 `f1c78d22c`（= 现 `master` = 现分支 HEAD `0a6ee69fd` 的 merge-base）。

### 第 1 轮 reviewer 验收

**判决：Accepted（附 2 项文档级 finding，交 architect 收尾订正，不阻断）。**

**重跑记录**（仓库根，真实退出码，未采信完成区转述）：
- 仓库根执行运行期证据目录内 run.sh（bash）：rc=0；PASS 22/22，`SUMMARY fails=0 base=f1c78d22c70b84ed64b3d1f940b1bd9f7b92496b`（默认 14 项 + 两路注入各 4 项）。
- 主工作树执行同一 run.sh（bash，cwd=主树）：rc=2，`refusing to run in the main worktree`，拒绝生效。
- 独立门控：`check_knowledge_refs.py` rc=0（悬空 0）；`check_milestones_fresh.py --file .tao/knowledge/milestones-m24.md` rc=0；`check_manifests_guard.py` rc=0（sha256 全符）；`check_task_number_refs.py --check` rc=0；`check_spec_changelog.py` rc=0；`check_patch_tree.py` rc=0（14 patch sets / 555 patches OK）。
- 随 run.sh 复跑：`check_spec_refs`/`check_spec_purity`/`check_asm_prose --strict`/`check_asm_list_consistency`/`check_asm_list_drift` rc=0；`make check`（L1）rc=0（默认段与还原段各一次）。

**独立注入**（非 engineer 点位）：附录 0.5.4-rc escape 条目回退旧 `imms20 {0,4,8}`/`cg9` 帧选择口径 → run.sh rc=1、`SUMMARY fails=5`、`VIOLATION[spec-appendix-old-escape]`；`cp`+md5 还原（Toolchain-01 md5 `e5ef5fd8c29578e11313255fe123976e` 前后一致）→ run.sh rc=0、22/22。engineer 两路注入点位已审脚本：注入 phase 目录/日志 tag 与默认段独立，`cp`+md5 还原，未使用 git checkout/restore/stash。

**语义核对**：§3.1 仅 `基址 ::= rb寄存器` + escape 不使用地址表达式注记；§8 已实现/默认关闭/四条拒绝与 Toolchain-02 §4.2 逐条一致，contract-asm §8/§11 一致；附录旧 escape 条目改为 `escape cfxHA`/`imms18=0` SBZ/`cg5 rc0–rc3` 出口意图并追加内容订正（无任务号/日期/ADR 装饰）；contract-asm §3.1 同步且 `[Toolchain-01 §3.1]` 指针保留；版本未升（Toolchain-01 0.5.4-rc、contract-asm 0.5.3）。全仓 grep：`异常现场基址`/旧 mts 状态/旧 `imms20 {0,4,8}` 仅存任务书背景、历史变更记录与 ×4 字段映射，现行正文清零。

**约束与快照**：变更集 = 未提交 ∪ `f1c78d22c..HEAD` 恰 4 文件（任务书/Toolchain-01/contract-asm/清单），无未提交残留；清单仅 Toolchain-01 sha256 单行（`4ad3ca05…` 与实测一致）；不改代码/补丁/版本；任务书无运行期/宿主路径；完成区 5 行 ≤30 行；未 commit/push。工作区快照：`git status --porcelain -uall` 验收前后均空；Toolchain-01/contract-asm/清单 md5 `e5ef5fd8…`/`1528486b…`/`a9b89fd0…` 不变（注入后 cp 还原一致）。

**finding（非阻断，文档级）**：① architect 记录引用的提交 `59c8e31449b8063ef733ef81044dd2cd8a9c7389` 为 rebase 前对象（`git cat-file -t`=commit，但不在当前分支历史）；其「merge-base = 99f036f41 = 分支 HEAD」已过期——现场 `git rev-parse HEAD`=`0a6ee69fda760dd6fd8a04b76daa6d27be1ca633`、`master`=`merge-base`=`f1c78d22c70b84ed64b3d1f940b1bd9f7b92496b`。② 约束段「不改清单」与受管目录 sha256 机械同步表述冲突，实际仅单行且 `check_manifests_guard` PASS。两项交 architect 收尾订正。

### 第 1 轮 architect 交叉复核（reviewer Accepted 收尾）

**复核判决：Accepted（无阻断 finding）**。reviewer 第 1 轮验收记录与盘上事实一致，无遗漏/越界；下述两项文档级 finding 已最小订正。

**关键核验（独立复跑 rc=0）**：`git diff master...HEAD` 恰 4 文件（任务书/Toolchain-01/contract-asm/清单），内容与前轮文件集对账一致（§3.1 收窄、§8 四条拒绝、附录 escape 订正、contract-asm §3.1 同步、清单仅 Toolchain-01 sha256 单行 `4ad3ca05…`）；版本未升（0.5.4-rc/0.5.3）；`check_manifests_guard`/`check_knowledge_refs`/`check_task_number_refs --check` rc=0。

**finding 处置**：① 已加换基注记（architect 记录尾）——两个提交 `59c8e3144`/`7e9308509` rebase 后为 `9d665192d`/`0a6ee69fd`，`merge-base` 由 `99f036f41` 前移至 `f1c78d22c`（历史事实保留）。② 约束/范围「不改清单」加「受管目录 sha256 机械同步除外」、允许改列表补 `sdd/spec/.manifests.toml`（仅受管目录 sha256 机械同步）。

**换基后 hash 口径**：当前分支 `m24-spec-017` HEAD `0a6ee69fda760dd6fd8a04b76daa6d27be1ca633`；提交链 `f1c78d22c` → `9d665192d`（WIP 同步）→ `0a6ee69fd`（WIP 审核记录）；`git merge-base HEAD master` = `f1c78d22c` = `master`（无过期基线）。
