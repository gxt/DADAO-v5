# m24-llvm-003: 修复帧指针函数 SP 之下保存 rb2 违反无 red zone

**模块**：llvm
**项目里程碑**：M24
**依赖**：`m24-llvm-002`（同组件串行；基于其 LLVM ABI 修复后 stacked）
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #18（中高，证据：核对；动手前先写能失败的测试/复现确认）：`toolchain/llvm-project/patches/llvm/lib/Target/DADAO/DADAOFrameLowering.cpp.patch:418-426,462-468`：带帧指针的函数在减小 SP 之前把 `rb2`（FP）保存到 `[entry SP - 8]` 等 SP 之下位置，违反 ABI `DADAO-21`“栈布局以 rb2 为界、移除 red zone/不采用 red zone”的约束（异步中断/信号帧在 SP 之下不留空间，会覆盖保存的 rb2）。修复方向：先减 SP 再保存；恢复时先读回再动 SP（同时保持现有 `m24-llvm-002` 栈对齐/VLA 修复不回归）。

## 目标 / 范围

1. 先构造能失败的复现/检查：用带 FP 的函数（检查汇编序言/尾声：`sub sp` 是否先于 `st.o rb2`，或运行时异步中断/保护页场景验证 SP 之下无保存写入）；记录修复前红证据。
2. 用 `sdd/flow/private_source.sh llvm-project m24-llvm-003`（基于包含同组件 m24-llvm-002 的私有树/分支）修改 `DADAOFrameLowering.cpp`（必要时 `DADAORegisterInfo`/相关测试），先减 SP 再保存 rb2、恢复先读回再动 SP；用 `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `toolchain/llvm-project/changelog.md`。
3. 私有工具链/安装根构建并验证：新增/扩展 lit/CodeGen 与 E2E 回归（序言/尾声汇编顺序断言 + 运行时探针），跑相关 CodeGen/E2E lit 与现有 `test-codegen`/门控；确认与 `m24-llvm-002` 的栈对齐/VLA 行为兼容（不回归 byval/align/vacx 复现）。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：恢复旧保存顺序，回归测试必须红；还原重建后回绿。

## 验收标准

1. 修复后带 FP 函数序言先减 SP 再保存 rb2（含对齐/VLA 路径），尾声先读回再动 SP；SP 之下无 red zone 保存；修复前红/修复后绿证据留档。
2. 新增/更新测试在私有工具链可失败可回绿；私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs` rc=0；既有 CodeGen/E2E 代表集不回归。
3. 至少 1 路注入红→还原→重建回绿，md5 对账；无共享源/构建/安装根写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `toolchain/llvm-project/patches/**`（私有树导出）、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/**`（必要回归与清单登记）、本任务书；不改 spec/contracts/QEMU/gem5/RTL/内核/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树/构建树/安装根；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）
