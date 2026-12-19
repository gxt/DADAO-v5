# m24-gem5-011: 修复 gem5 复审 FP 下溢与 LR 清除问题

**模块**：gem5
**项目里程碑**：M24
**依赖**：`m24-spec-009`（FP tininess 口径先落地；同组件串行）
**可并行分片**：否（同组件 gem5 补丁单写者）
**预估**：2–4 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

2026-12-19 第二轮复审 gem5 问题：

1. **[中] #21 FP 下溢标志与 IEEE/QEMU 不一致（实测）**：`fo2ft(0x380fffffef800000)` 结果 `00800000`，gem5 只置 `NX`（0x10），QEMU 置 `UF|NX`（0x18）；复审判定规范定义/IDL/gem5/RTL 公共舍入函数按目标格式结果判 tiny 有误，应先按 `m24-spec-009` 落地 IEEE after-rounding（指数范围无界舍入后判 tiny）口径。须改 gem5 `sim/gem5/patches/src/arch/dadao/exec/fp_soft.cc.patch` 等公共舍入/FP 路径与 QEMU/新 spec 一致，并补边界回归（0x380fffffef800000 等）。
2. **[小/推理] gem5 的系统调用写内存时不清除 LR 保留；Minor 的清除时机可能偏早**：核查 gem5 syscall 写内存/store 路径与 Minor 的 LR reservation 清除规则（按 spec/ISA 语义：store 写内存应清 LR 保留；Minor 清除时机需对照 spec/其他实现 QEMU/gem5 SE/Atomic），修正确需改的实现并补同步/探针证据。
3. **[备注] #3 只在 QEMU 上测过（gem5 SE 没有实现 `prctl`）**：复核 gem5 SE syscall 表是否需要补齐 `prctl` 支撑 #3 复现；若能小改补齐并加探针则纳入，否则如实记录覆盖缺口与是否另立任务，不伪造测试。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh gem5 m24-gem5-011` 建私有源/构建（不写共享源/构建/安装根）；先复现 FP 下溢边界差异（`fo2ft` 算例）与 LR 清除问题（若可构造），核对 spec/契约/IDL 最新口径。
2. 修复 gem5 FP 公共舍入路径（按 `m24-spec-009` 后的 IEEE 口径；不改其它 FP 语义）、系统调用写内存 LR 保留清除/Minor 清除时机；需要时改补丁经 `make_patch.py` 重导出（禁手改 `.patch`），更新 `sim/gem5/changelog.md`；新增/更新 gem5 回归测试及 POC 复现。
3. 先红后绿 + 至少 2 路注入（撤 UF 判定/撤 LR 清除等）→红→`cp`+md5 还原重建回绿；`series` 不变、无 spec/contracts 越界、版本未升；既有 gem5 decode/tiny-hmon/FP 代表不回归。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-gem5-decode`/`make check`（基线红逐行归因；勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务。

## 验收标准

1. gem5 FP 下溢边界与 `m24-spec-009`/IEEE/QEMU 一致并有实测边界回归；syscall 写内存 LR 清除/Minor 时段修正/核实有代码与测试证据；`prctl` 覆盖缺口有明确处置/记录。
2. 补丁非手改导出、`series` 不变、版本未升；注入红→还原回绿；证据脚本与门控合规。

## 约束

- 允许改：`sim/gem5/patches/**`（私有树导出）、`sim/gem5/changelog.md`、`sim/tests/unit/gem5/**`、`tdd/arch/**`（仅必要 gem5 探针）、必要测试/任务书；不改 spec/contracts/QEMU/LLVM/RTL/内核实现；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
