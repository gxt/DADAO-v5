# m24-llvm-004: 修复 LLVM 剩余审查问题

**模块**：llvm
**项目里程碑**：M24
**依赖**：`m24-llvm-003`（同组件串行；基于其分支/合入后）
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 6/7 节；证据为推理/局部复现，须先写能失败测试/复现确认再修）：

1. **#27**：local-exec 与 initial-exec 的 TLS 偏移算法不一致（`toolchain/llvm-project/patches/llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch:2106-2129`、`lld/ELF/InputSection.cpp.patch:18`）；先构造未对齐的 `PT_TLS` 复现确认（简单程序未触发）。
2. **#29**：非平凡 C++ 类按值传参时没查 C++ ABI（`clang/lib/CodeGen/Targets/DADAO.cpp.patch:248-284`）；加 `getRecordArgABI` 检查，按 `DADAO-21`/ABI 规范正确处理非平凡类。
3. **#47**：返回大结构体后没把地址放回 `rb16`（`llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch:1331-1375`）；修复 sret 返回后 `rb16` 地址保持并加测试。
4. **#49**：汇编器误拒负的 `.long` 差值（`llvm/lib/Target/DADAO/MCTargetDesc/DADAOAsmBackend.cpp.patch:325`）；修复并加 lit MC 测试。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh llvm-project m24-llvm-004` 建私有源树（基于已含同组件先行修复的源码/分支），逐项先写失败复现/lit；确认后修复，用 `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `toolchain/llvm-project/changelog.md` 与必要 `toolchain/tests/unit/llvm/**` 测试（受管清单如需要同批更新）。
2. 私有构建/安装根构建 clang/llc/lld/llvm-mc 等（不写共享源/构建/安装根），验证：未对齐 PT_TLS 的 local-exec/initial-exec 偏移一致；非平凡 C++ 类按值传参符合 ABI 且不破坏 caller/callee；大结构体返回后 `rb16` 保留 sret 地址；负 `.long` 差值汇编往返接受且结果正确；跑受影响 lit/CodeGen/E2E 代表集不回归。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥4 路）撤修复后对应测试红，还原重建回绿。
4. 门控：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；若 #27 无法复现或存在 ABI 口径选择，写「待裁定」交主会话。

## 约束

- 允许改：`toolchain/llvm-project/patches/**`（私有树导出）、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/**`（必要回归与清单）、本任务书；不改 spec/contracts/QEMU/gem5/RTL/内核/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源/构建/安装根；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）
