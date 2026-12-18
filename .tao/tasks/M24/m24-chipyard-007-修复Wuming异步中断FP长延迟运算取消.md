# m24-chipyard-007: 修复 Wuming 异步中断 FP 长延迟运算取消

**模块**：chipyard
**项目里程碑**：M24
**依赖**：无（HDL/RTL 核内 chipyard 补丁，需仿真证据）
**可并行分片**：否（chipyard 组件单写者/需重建 RTL）
**预估**：2–4 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）
