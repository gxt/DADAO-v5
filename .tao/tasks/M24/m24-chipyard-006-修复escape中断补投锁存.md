# m24-chipyard-006: 修复 escape 后中断补投脉冲未锁存

**模块**：chipyard
**项目里程碑**：M24
**依赖**：无（HDL/RTL 核内 chipyard 补丁，需仿真证据）
**可并行分片**：否（chipyard 组件单写者/需重建 RTL）
**预估**：2–4 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #11（高，证据：核对；**所有 RTL 条目目前没有仿真证据，动手前必须先建立/跑出可失败的复现仿真或自检确认**）：`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:2457-2462,2630-2636` 的 `escape` 后中断补投脉冲没有锁存，挂起中断可能一直不投递；同时 `escapeKick` 与 `hartKickWrite` 的脉冲需要锁存，且引发本次进入的写不得再次置位。修复方向：按要求锁存 `escapeKick` 和 `hartKickWrite`（核对该次进入的写屏蔽条件，避免同一次写再次触发补投）。

## 目标 / 范围

1. 读 `GewuFile.scala` 及 `sdd/spec/DADAO-12-SEE` 的中断/escape 语义，构造最小 RTL 仿真或现有 chipyard 测试/单测复现：在 `escape` 返回后、对应中断挂起时出现补投丢失；记录修复前红证据（若现有仿真器/测试构造受限，先补一个最小可失败的 unit/仿真探针，禁止只凭读码直接改）。
2. 在任务私有源树（`sdd/flow/private_source.sh chipyard m24-chipyard-006`）修改 `GewuFile.scala`，用 `sdd/flow/make_patch.py` 重导出补丁（禁手改 `.patch`；必要时其它同组件补丁/changelog 同步），保留其它 chipyard 语义。
3. 重建共享/私有可用的 chipyard 仿真或目标 RTL（按现有 `hdl/tools/chipyard/` 构建流程，注意不要写共享源树；如必须使用共享仿真器则由主会话合并后重建/确认），跑最小复现与相关既有 arch/hart 回归；检查同一次写不会再次置位导致重复中断。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：撤掉锁存/恢复旧脉冲逻辑，复现仿真必须红；还原重建后回绿。

## 验收标准

1. 有修复前失败、修复后通过的 RTL 仿真/自检证据（真实命令、日志、退出码；若受构建环境限制须给出明确阻塞与替代证据，不伪报）；`escape` 后挂起中断能补投不丢，`escapeKick`/`hartKickWrite` 锁存与“引发本次进入的写不得再次置位”成立。
2. 补丁由私有树 `make_patch` 导出、非手改，私有源根 `check-patch-tree` 0 problem、E1 clean/base+1；相关 chipyard/RTL 门控（如 `check-chipyard-decode`、既有 hart/arch RTL 回归）rc=0。
3. 至少 1 路注入红→还原→重建回绿，md5 对账；不写共享源树（合并后主会话再 replay/重建）。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`（及必要同组件补丁/changelog/测试/本任务书）；不改 spec/contracts/QEMU/gem5/LLVM/内核/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树；注释遵循 `AGENTS.md` §9；只做最小修复。

## 完成区

（待填写）

## 审阅记录

（待填写）
