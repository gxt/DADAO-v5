# m24-chipyard-009: 修复 Gewu 缓存与 TLB 审查问题

**模块**：chipyard
**项目里程碑**：M24
**依赖**：无（chipyard 组件单写者；与 m24-chipyard-006/007/008 串行）
**可并行分片**：否（chipyard 补丁集与 RTL 构建单写者）
**预估**：3–5 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）
