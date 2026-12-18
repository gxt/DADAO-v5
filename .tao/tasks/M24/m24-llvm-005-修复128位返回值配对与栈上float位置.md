# m24-llvm-005: 修复 128 位返回值配对与栈上 float 位置

**模块**：llvm
**项目里程碑**：M24
**依赖**：`m24-spec-007`、`m24-llvm-004`（栈上 float 口径与同组件串行前序；返回配对部分按既有 ABI 直接修）
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #48（低，拆为两条独立缺陷；用户 2026-12-18 裁定：128 位返回值配对按 ABI 修复；栈上 float 位置选 A）：

1. **128 位返回值偶/奇配对**（`toolchain/llvm-project/patches/llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch`）：`retDADAOEvenPair()`（patch 行 201–213）对 f128/i128 每个半字分别 `State.AllocateReg(Regs)`，没有偶号起点/整组配对语义；`CanLowerReturn()`（约 895–925）只按半字计数，未计入偶号配对/跳槽。规范 `DADAO-21` §3.2.2 / §3.4.1 已明确 16 字节返回值必须从偶号槽起配对（奇号槽跳过，无完整偶/奇对则整值转 `sret` 不拆半）。现状如返回 `{i64, __int128}` 时首个 i64 占 `rd8`，随后 i128 会错误用 `rd9`+`rd10`（应为 `rd10`+`rd11`）；`{double, __float128}` 同理应在 `rf10`+`rf11` 而非 `rf9`+`rf10`。须按 ABI 修复（无需改 spec）并覆盖多返回值、奇偶边界及 sret 降级。
2. **栈上 float 位置（用户裁定选 A）**：`DADAO-21` 经 `m24-spec-007` 明确栈上 `float` 右对齐到 8 字节 slot 的 bytes 4..7（bytes 0..3 填充未规定），与 RF 保存区（大端 `stm.o` 低 32 位落 bytes 4..7）一致。现状：`LowerCall`（patch 行 1674 起栈参数 store，约 1696–1710）把展开的 stack `f32` 写 `SP+offset`（bytes 0..3）；`LowerFormalArguments`（约 1232–1240）从 `SP+offset` 读；clang `DADAO.cpp.patch` `scalarFromSlot`（约 380–393）寄存器保存区用 +4 而栈路径用 slot start；`emitHFATemp`（约 521–535）同样栈路径 +0、寄存器路径 +4。须统一按 A（栈路径也 +4）修复，覆盖命名栈溢出 f32、HFA float 叶子栈槽、`va_arg` 栈路径，不改 C 默认提升 `float→double`。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh llvm-project m24-llvm-005` 建私有源树（基于含 `m24-llvm-002/003/004` 的同组件分支/源码；先读 `m24-spec-007` 合入后的 `DADAO-21`/`contract-abi` 口径）。
2. 先写/跑能失败测试确认两项缺陷：返回配对用 llc/lit 构造 `{i64,i128}`、`{double,fp128}` 等奇数前置多返回与边界；栈上 float 用 llc/lit 与 E2E 运行期（RF 16 槽耗尽后 f32 落栈、HFA float 栈叶、va_arg/HFA 栈路径）检查 bytes 4..7 位置及与手写汇编/独立 oracle 一致。
3. 修改 `DADAOISelLowering.cpp`（`retDADAOEvenPair`/`CanLowerReturn`/`LowerCall`/`LowerFormalArguments` 等）与 `clang/lib/CodeGen/Targets/DADAO.cpp`（`scalarFromSlot`/`emitHFATemp` 栈路径），用 `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `toolchain/llvm-project/changelog.md`、必要 lit/E2E 测试（受管清单如需要同批登记）。
4. 私有构建/安装根验证：返回配对按 ABI 输出偶号起高/低半并正确 sret 降级；栈 f32 全路径 bytes 4..7；跑受影响 CodeGen/E2E lit、既有 f128/i128/varargs/HFA 回归与 `check-module` 可执行项。
5. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：两项各至少 1 路（共 ≥2 路）撤修复后对应测试红，还原重建回绿。
6. 门控：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集=未提交∪`$BASE..HEAD` 仅声明文件。
7. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」。

## 约束

- 允许改：`toolchain/llvm-project/patches/**`（私有树导出）、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/**`（必要回归与清单）、本任务书；不改 spec/contracts/QEMU/gem5/RTL/内核/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树/构建树/安装根；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）
