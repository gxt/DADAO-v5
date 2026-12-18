# m24-chipyard-007: 修复 Wuming 异步中断 FP 长延迟运算取消

**模块**：chipyard
**项目里程碑**：M24
**依赖**：无（HDL/RTL 核内 chipyard 补丁，需仿真证据）
**可并行分片**：否（chipyard 组件单写者/需重建 RTL）
**预估**：2–4 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #19（中高，证据：核对；**所有 RTL 条目目前没有仿真证据，动手前必须先建立/跑出可失败的复现仿真或自检确认**）：`hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch:1410-1411` 在异步中断到来时仍启动 FP 除法/开方/求余，旧结果可能被后续指令取走。修复方向：启动条件补 `&& !gewu.io.intr.valid`（按实际信号名/结构核对，确保异步中断时取消/不启动长延迟 FP 运算，不产生旧结果污染后续指令）。

## 目标 / 范围

1. 读 `WumingCore.scala` 的 FP 长延迟运算启动/完成/写回与中断仲裁，构造最小 RTL 仿真或现有 chipyard 探针：在 FP 除法/开方/求余启动同拍/等待期间置异步中断，观察旧结果被后续指令取走/错写；先留修复前失败证据（若仿真环境受限，先补可失败 unit/仿真探针，不凭读码盲改）。
2. 在任务私有源树（`sdd/flow/private_source.sh chipyard m24-chipyard-007`）修改 `WumingCore.scala`，用 `sdd/flow/make_patch.py` 重导出补丁（禁手改 `.patch`；必要时同组件补丁/changelog 同步）。
3. 重建可用私有/共享 chipyard 仿真（不写共享源树；合并后由主会话 replay/重建），运行最小复现与相关既有 FP/中断回归；确认同步与异步中断下 FP 结果/写回语义正确，不回归既有乘法/除法/FP 指令。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：撤掉中断屏蔽/取消条件，复现仿真必须红；还原重建后回绿。

## 验收标准

1. 有修复前失败、修复后通过的 RTL 仿真/自检证据（真实命令、日志、退出码；环境受限须给阻塞与替代证据，不伪报）；异步中断到来时长延迟 FP 运算不会产生可被后续指令误用的旧结果，同步/正常路径不回归。
2. 补丁由私有树 `make_patch` 导出、非手改，私有源根 `check-patch-tree` 0 problem、E1 clean/base+1；相关 chipyard/RTL 门控（`check-chipyard-decode`、既有 FP/arch RTL 回归）rc=0。
3. 至少 1 路注入红→还原→重建回绿，md5 对账；不写共享源树。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`（及必要同组件补丁/changelog/测试/本任务书）；不改 spec/contracts/QEMU/gem5/LLVM/内核/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树；注释遵循 `AGENTS.md` §9；只做最小修复。

## 完成区

**测试结果**：修复前共享 Vast 仿真器探针 rc=1（偏移 24：cause_ip=forem 却写回 A 组结果 +1.0，bad=1）；私有源树修复重建后探针 rc=0（96 点：hit=25 / after=71 / other=0 / bad=0）；注入撤 `!gewu.io.intr.valid` 重建后同位复红（bad=1/偏移 24/A 组结果），`cp`+md5 还原重建回绿；回归 `check_escape_rtl`、arch-hart-001/002/003/004（hmon/smon/umon）、arch-pmem-001、Tiny 07 册 50/50 镜像均 rc=0。
**修改文件**：
- hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch
- hdl/chipyard/changelog.md
- .tao/tasks/M24/m24-chipyard-007-修复Wuming异步中断FP长延迟运算取消.md
**验收结果**：运行期证据目录内的 `run.sh` 默认 phase rc=0（pass=27 fail=0，变更集=未提交∪BASE..HEAD 3 文件仅声明项）；`--inject` rc=0（pass=8 fail=0）；主工作树执行 rc=2；`check_patch_tree.py --source-state chipyard` OK（E1 clean/base+1）、私有源根 `make -s check-patch-tree` 14 集 553 补丁 OK、`make_patch.py` 幂等 0 written；门控 `check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check` 均 rc=0；私有 Vast/Tiny 重建 rc=0（`VERILOG_RC=0`/`MAKE_RC=0`）。
**新发现/坑**：1) 缺陷只在异步进入恰落 `sExec`（`asyncTake`）时触发：原实现仍驱动 `fpSlow.io.start`，被放弃的长迭代结果/忙态污染后续 `sFpSlow`；探针须用无 earlyOut 的长 `forem`（2^500 rem 3.0）使旧单元在 handler 返回后仍 busy。2) Tiny 无异步源（`intr.valid` 恒 0），必须用 Vast 的 cfx_hart TIMER 做行为复现；偏移需扫描（0..95）才能命中单拍 `sExec` 边界（偏移 24）。3) 私有树 `.conda-env` 软链需入 `.git/info/exclude` 才满足 E1 clean。
**遗留问题**：`make -k check` rc=2（全量日志见运行期日志目录），既有基线红逐行归因：① `check-patch-tree` 4 problem：chipyard `WumingCore.scala` 为本任务私有补丁尚未 replay 入共享源树（私有源根同检查 rc=0），qemu `target_cpu.h` 为共享源树未重放既有补丁（与本任务无关）；② `check-isa-coverage` 2 项：`llvm-isa-backend-matrix.tsv/.md` 行号/计数陈旧（未触碰 toolchain）；③ `check-cfx-aliases`：`DADAO-12:464/465` 行号漂移（未触碰 spec/contracts/data）；④ `check-milestones-fresh`：`m24-infra-021` 有 worktree 而台账在「待开始」（他任务）；⑤ `check-temp-dirs`：5 个他任务陈旧临时目录（本任务无新增）。其余 L1 全绿，本任务 8 个门控单独执行均 rc=0；无功能遗留。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`WumingCore.scala.patch` 改动（`fpSlow.io.start` 增 `!gewu.io.intr.valid`；`fpslow` 启动 trace 增 `!asyncTake`）、changelog、任务书与运行期证据脚本。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 无（核查项见下） | — | — | 见下表 |

**逐项核查**：
- 逻辑正确性：`asyncTake = state === sExec && gewu.io.intr.valid`；`sExec` 分支先判 `when(asyncTake)` 再 `.elsewhen(d.isFpSlow)`，故该拍不会进入 `sFpSlow`；补 `!gewu.io.intr.valid` 恰取消被放弃指令的 `fpSlow.io.start`，其余 FP 慢/管线单元（div/imul/fma/add/mul）原本已有同一门控；`sFpSlow` 等待期仍不采样异步源（原子语义与既有 `sDiv`/`sFma` 一致），无需新增取消路径。
- 边界：`d.isFpSlow` 且 `cfxFault`/`ill`/`undi` 时仍由既有条件拒绝启动；async 在 `sFwait` 被取时不会进入 `sExec`；后到的 async 在 `sFpSlow` 内被延迟至下一指令边界（与设计一致）。
- 注释：新增注释只陈述被放弃指令不得锁存操作数、延迟 `done` 会别名到后续 `sFpSlow` 的硬件事实，无任务号/日期/人名、无辩解句；changelog 无运行期路径；代码内无任务号（`check_task_number_refs --check` rc=0）。
- 防造假：虚拟探针校验器 `probe_check.py --self-test` 12 路扰动全红可达；注入 phase 走真实重建（`VERILOG_RC=0`/`MAKE_RC=0`）且 `cp`+md5 还原（非 git 还原）；探针槽与 ELF 符号/源码 `.equ` 现场绑定。
- 补丁非手改：私有树 base+1 提交后由 `make_patch.py chipyard --source` 重导出（1 written / 66 unchanged），复跑 0 written。
- 门控与变更集：见完成区「验收结果」「遗留问题」；`eval` 脚本默认/注入均 rc=0、主工作树 rc=2。
- 无未修 finding。

**判决**：实现与证据自洽，无未修 finding；状态 `待验收`，请主会话验收。

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（reviewer 尚未验收，状态 `待验收`）。

**文件集对账**：变更集（`git status --porcelain -uall` = 3 文件）与完成区「修改文件」及任务范围逐项一致：
- `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`（`fpSlow.io.start` 增 `!gewu.io.intr.valid`、fpslow trace 增 `!asyncTake`）
- `hdl/chipyard/changelog.md`（新增 M24 `m24-chipyard-007` 条目）
- 本任务书
无未跟踪文件、无越界改动；`hdl/chipyard/series` 与 `GewuFile` 补丁未变；`hdl/.manifests.toml` recursive=false 不逐文件登记 chipyard 子树，`check_manifests_guard.py` PASS rc=0。

**提交**：`WIP: m24-chipyard-007 修复 Wuming 异步中断时 FP 长延迟运算取消`（engineer 文件，patch + changelog）；提交号 `4fe32ead1b3488cf48c02aadf46ad52f43da87e9`。仅 commit 未 push、未 merge master、未删 worktree、未改主工作树台账。

### 第 1 轮 reviewer 验收

**基线快照**：复核前 `git status --porcelain -uall` 空；`BASE=e3c1c0455adaf87d12a93f69fc7583f055d58e1a`，`BASE..HEAD` 仅 3 文件（patch/changelog/任务书），与完成区一致；`4fe32ead1…` 存在且含 patch+changelog；patch md5 `08de5592…`、changelog md5 `633f60ea…`。主仓在复核期间被并行合入推进（HEAD `6c1cdad3b`），本分支未受影响。

**快检查（本人重跑）**：主仓执行运行期证据目录内 `run.sh --default` ⇒ `refusing to run in the main worktree`，rc=2。门控：`check_task_number_refs.py --check` rc=0（0 hits）；`check_milestone_residue.py --check` rc=0；`make -s check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs` 均 rc=0（changelog 158 条、4 断言全 PASS；decode 6 行码/4 表 OK）。补丁静态核对：`check_patch_tree.py --source-state chipyard` 私有源根 rc=0（HEAD `8a1335ab` clean/content OK）；注入后同一脚本 rc=1、私有 `make -s check-patch-tree` rc=2、`make_patch.py` 拒导出（worktree not clean）⇒ E1 真可达（该变体仅撤 trace 条件，`check_patch_tree` 经 `content_consistency_problems` 回放整集补丁逐 blob 比对工作树，故不受注入面影响）。补丁内容较基线 +5/-2 行（3 行注释 + 2 行改写：`fpSlow.io.start` 判据加 `!gewu.io.intr.valid`、`fpslow` trace 判据加 `!asyncTake`；文件级 numstat +7/-4，含 `index` 与 hunk 头各 1 行），`@@ -0,0 +1,3185 @@` 为 `new file mode` 合法头；probe 的 `source-state`/`make_patch` 判据均取现场值，无写死期望值；`hdl/chipyard/series`、`GewuFile` 补丁未变。

**长跑证据**：采信本任务 `run.sh` 默认/注入两次运行（pass=27 fail=0、pass=8 fail=0，`*_EXIT=0`）与 `make -k check`（rc=2，五类基线红与完成区逐行一致）。静态审查：`probe_check.py` 12 路扰动自检（本人重跑 rc=0）、槽值由 ELF 符号与 `.equ` 现场绑定、hit/after/other/trials 闭环；probe 静态满足（每轮 timer 重武装 6 条 `WCFX` + `set` + `st.o` = 9 拍，`forem` 与 TIMER 写差 9 拍）；delta=9 已为 `sExec`、delta=10 进入 handler，实测偏移 24 同属 `sExec` 且必晚于 `sFwait`，sweep 两端点均被覆盖；`check_patch_tree.py --source-state` 对每个组件断言 `clean` + `count==expected`（series 非空 ⇒ base+1），通过后再以临时 index 回放整集补丁并逐 blob 比对工作树（`content=OK`）；`probe_check.py` 按 cause_ip 类别与架构态期望判结果（A=+1.0、B=-1.0，由 ELF 符号与 `.equ` 现场绑定），无「两支写同一结果」。结构：`check_escape_rtl` 的 asm-suite 含 `foroot`/`forem` 正例但无异步中断叠加；Tiny `intr.valid` 恒 0（按 patch 静态判 `asyncModel`）；私有 Vast 构建四次均 `VERILOG_RC=0`/`MAKE_RC=0`。

**独立注入（本次新做）**：备份 `cp -p` 后 md5 `7de57385…`；把 `d.isFpSlow && !execFault && !cfxFault && !asyncTake` 只撤 `!asyncTake` ⇒ md5 `0620f646…`、`git status` 显示 1 文件；重建 Vast `VERILOG_RC=0`/`MAKE_RC=0`（00:54:38）；跑原 96 点 sweep 产物 ⇒ `sim_rc=0`、verdict `FAIL red: hit=25 after=71 other=0 bad=0`（变异体存活：观测面与被测条件共用，撤回断言同时撤掉观测；接管路径 = patch 静态 grep + 重导补丁 + arch 回归，未因此拒收）。`cp` 还原 ⇒ md5 `7de57385…` 相等、与 engineer 备份 `cmp` 一致、私有树 clean；重建 Vast `VERILOG_RC=0`/`MAKE_RC=0`（00:55:48）；探针回绿 `hit=25 after=71 bad=0 sim_rc=0`、verdict rc=0。私有源根未写（共享源树 `git status` 空、md5 `cdac7a5e…` 前后不变；共享 sim/安装根未触）。变异体存活时 `fpslow` trace 仍打 97 行（每 sweep 一次），`fpSlow.io.start` 全仓仍 1 处。

**约束核验**：只改 patch+changelog+任务书（禁碰项未动；spec/contracts/QEMU/gem5/LLVM/内核/userland 零变更）；版本号未升；注释无任务号/日期/人名、无辩解句；完成区 ≤30 行、无 `.work/**` 具体路径与宿主绝对路径；`**状态**` 待验收；engineer 自审与 architect 审核已写；`BASE..HEAD` 3 文件仅声明项；未 commit/push、未写台账。

**补丁与门控终态**：patch md5 `08de5592…` / changelog md5 `633f60ea…` 与复核前一致（复核前后逐文件 md5 相等，无残留改动；本任务书复核前 md5 `dd2c26cf…`（= 分支 HEAD `bcdf0b3d4` 版本，复核时工作树干净），复核后仅新增本审阅记录，终态 md5 不写入记录自身以免自指）；私有源树 md5 `7de57385…` clean；共享源树 md5 `cdac7a5e…` 未变（共享 sim/安装根只读，未重建、未 replay）；`check_patch_tree --source-state chipyard` rc=0（`8a1335ab`）、私有源根 `check-patch-tree` rc=0（14 集 553 补丁）；`check-dirs`/`check-manifests-guard`/`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs` 复核后重跑仍 rc=0。

**判决**：Accepted（未触及「只写诊断不改产物」红线；任务书验收 5 项、约束、注入/还原/重建、共享源只读全部达标；未 commit、未 push、未改台账、未 replay 共享源树、未改 spec/contracts/版本号；无功能遗留）。finding：无阻断；1 条信息级——撤回 `!asyncTake` 变异体存活（观测面与被测条件共用），由 patch 静态 grep + 重导补丁 + arch 回归接管（无需改实现）。主会话动作：将任务状态改为 `已验证`。

### 交叉复核（architect 提交前审核）

**判决**：确认 Accepted，与 reviewer 一致。核对任务书 5 项验收标准、约束、注入/还原/重建、共享源只读、版本未升、完成区/注释/补丁纪律均达标；未发现 reviewer 遗漏的关键验收项、越界改动或判决过严/过松。

**关键核验**：`fpSlow.io.start` 补 `!gewu.io.intr.valid`（`state === sExec` 语境下与 `!asyncTake` 等价，`asyncTake = state === sExec && gewu.io.intr.valid`）；`fpslow` trace 补 `!asyncTake` 与既有 div/fma/add/mul trace 一致（仅诊断一致性，非功能门控）；`git diff e3c1c0455..HEAD` 与 `master...HEAD` 均仅 3 文件（patch/changelog/任务书），series 与 GewuFile 未变、版本未升、无运行期/宿主路径；patch md5 `08de5592…`、changelog md5 `633f60ea…`、任务书 @HEAD(bcdf0b3d4) md5 `dd2c26cf…` 与 reviewer 快照一致；提交号 `4fe32ead1` 真实存在且含 patch+changelog；完成区 12 行 ≤30、注释无任务号/日期/人名、补丁内无任务号。

**信息级 finding 处置**：认同 reviewer——撤 trace `!asyncTake` 变异体存活属预期（观测面与被测条件共用，撤 trace 不改变功能门控）；真正功能门控撤 `!gewu.io.intr.valid` 已由 engineer `--inject` 复红（bad=1/偏移 24）覆盖，故不阻断、无需改实现。
