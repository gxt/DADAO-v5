# m24-chipyard-008: 修复 Wuming 与 Wuqing 剩余审查问题

**模块**：chipyard
**项目里程碑**：M24
**依赖**：无（chipyard 组件单写者；与 m24-chipyard-006/007/009 串行）
**可并行分片**：否（chipyard 补丁集与 RTL 构建单写者）
**预估**：3–5 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 6/7 节；证据为核对/推理；**RTL 条目均无仿真证据，须先建立/跑出可失败的复现仿真或最小自检确认，再修**）：

1. **#35**：Wuming 访存没有截到低 48 位（`hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch:1009,1055-1062`）；按规范地址有效位截断后再比较窗口/做访存。
2. **#52**：Wuqing 联合刷新后可能留下旧指令行（`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingCore.scala.patch:292-323`）；修复刷新逻辑清除/失效旧指令行。
3. **#56**：`SYS_ELAPSED` 用宿主时钟，约 5.1 小时后回绕（`hdl/chipyard/patches/generators/dadao-wuming/src/main/resources/wuming/csrc/WumingSemi.cc.patch:729`）；按规范改用核 cycle/不回绕时基或按既有契约修正（先核对 `sdd/spec/Kaiwu`/semihosting 契约）。

## 目标 / 范围

1. 逐项先核对 `sdd/spec/` 语义并建立最小可失败 RTL 仿真/自检/单测复现（可用现有 chipyard/Verilator 或 C 单测；若共享仿真器受限，记录具体阻塞与替代证据，不伪报）；确认后修改对应源码。
2. 用 `sdd/flow/private_source.sh chipyard m24-chipyard-008` 建私有源树，修改上述 Wuming/Wuqing/Host-Semi 源文件，用 `make_patch.py` 重导出补丁（禁手改 `.patch`；必要时同组件补丁/changelog 同步）；不写共享源树。
3. 私有/可用的 chipyard RTL 构建或最小自检验证三项修复（不回归既有 Wuming/Wuqing 指令与 semi 行为）；记录真实命令/退出码/日志。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥3 路）撤修复后对应复现红，还原回绿。
5. 门控：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
6. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；无法复现/规范不明写「待裁定」交主会话，不直接问用户。

## 约束

- 允许改：`hdl/chipyard/patches/generators/dadao-wuming/**`、`dadao-wuqing/**` 对应源码补丁（私有树导出）、必要同组件补丁/changelog/测试/本任务书；不改 spec/contracts/QEMU/gem5/LLVM/内核/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）
