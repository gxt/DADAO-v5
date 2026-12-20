# m24-llvm-010: 修复数据指导符唯一集诊断路径使 check-lit 全绿

**模块**：llvm
**项目里程碑**：M24
**依赖**：用户 2026-12-20 裁定修复既有 check-lit 基线 `DADAO-MC :: data-directive-unique-set.s`（225/226）；`m23-sdd-001` 迁移 spec 路径至 `sdd/spec/` 后测试期望已改 `sdd/spec/Toolchain-01`
**可并行分片**：否（共享 `toolchain/llvm-project` 组件补丁/诊断）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：待开始
**执行环境**：本地 + 既有私有构建流程

## 背景

`m23-sdd-001` 将规范移到 `sdd/spec/` 并把 lit `toolchain/tests/unit/llvm/lit/MC/DADAO/data-directive-unique-set.s` 的期望改为 `sdd/spec/Toolchain-01`；但 LLVM 组件补丁 `toolchain/llvm-project/patches/llvm/lib/Target/DADAO/AsmParser/DADAOAsmParser.cpp.patch` 中 `outOfSetDataDirectiveHint()` 诊断仍写 `"accepted; spec/Toolchain-01 §7.1)"`，导致该 lit 自 M23 起长期为唯一基线红（`check-lit` 225/226，各 LLVM 任务均登记 KNOWN-RED）。用户 2026-12-20 裁定**修复**。正确口径为对齐现行规范路径 `sdd/spec/Toolchain-01`。

## 目标 / 范围

1. 最小修改 LLVM 组件：在 `sdd/flow/private_source.sh llvm m24-llvm-010` 私有源中把 `DADAOAsmParser.cpp` 的 `outOfSetDataDirectiveHint()` 诊断文字 `spec/Toolchain-01 §7.1` 改为 `sdd/spec/Toolchain-01 §7.1`（仅此诊断字符串；不改其它行为/拒绝集合/大小写语义）；经既有 `make_patch` 重导出补丁（series 不变、单文件补丁对应），更新 `toolchain/llvm-project/changelog.md` 追加一条（按组件体例，含任务号/日期/执行者，摘要写清诊断路径同步、series 数、影响）；私有源 `check_patch_tree` 0 problem、`--source-state` OK、`make_patch` 幂等；不改 `toolchain/tests`（现有 lit 已按 `sdd/spec/Toolchain-01` 期望，无需改；如核实确需最小修正须披露）。
2. 重新生成/构建受影响工具（`build-mc`/`llvm-mc`，按既有私有构建流程，不写共享源树；如需共享安装根 `install-host` 由主会话在合入后按门禁串行执行——若任务内可通过私有安装根 `install-host-private` 自洽验证则优先，不并发写共享根/节点）：验证实际 `llvm-mc` 对该诊断输出 `sdd/spec/Toolchain-01`；`check-lit` **226/226 全绿**（至少用修复后工具链在私有/受控路径验证完整 MC+CodeGen+E2E，如实记录）；针对该向量确认修复前 225/226 红、修复后 226/226 绿（双侧证据）；回归 CodeGen+E2E 兼容 lit 不红；门控 L1 `make check`（共享树当前红仅可能为未 replay 的本补丁，注明基线/私有源状态）；证据运行期目录 `run.sh` 默认+注入（如临时改回旧诊断字符串或改坏测试期望→检查/该 lit FAIL→`cp`+md5 还原回绿；主树拒绝 rc=2、变更集口径）；`check_knowledge_refs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_component_changelog`/`check_index_blobs` 等 rc=0；完成区≤30行、无运行期/宿主路径；第 1 轮自审写任务书、`**状态**` 改 `待验收`；不 commit/push；不改 spec/contracts/版本/其它组件/源码树；临时目录/日志命名按 `AGENTS.md §8`；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock` 包 make。
3. 注：不改工具链版本号/组件基线；节点/共享安装根最终同步与 L2/L3 由主会话合入后按流程完成；本任务不跑 longrace/板测/FPGA/硬件操作。

## 验收标准

1. 补丁/私有源/导出合规（series 不变、changelog 一条、check_patch_tree/--source-state OK）；实际诊断输出 `sdd/spec/Toolchain-01`；`check-lit` 226/226 全绿（含修复前 225/226 双侧证据），CodeGen/E2E 不回归。
2. 证据默认+注入（FAIL→还原回绿）、门控/变更集/完成区/自审合规；无越界/无共享源写入/无版本或基线改动。

## 约束

- 允许改：本任务书、`toolchain/llvm-project/patches/**`（仅受影响补丁）、`toolchain/llvm-project/changelog.md`、运行期构建/日志/证据（不入库）；不改 `toolchain/tests` 除非必须且披露。
- 不写共享源树/共享安装根（除流程允许的私有构建；如确需共享安装根先在任务书说明并由主会话协调）；不 commit/push；不改 spec/contracts/版本/其它组件；不跑长跑/板测/硬件；临时目录按 `AGENTS.md §8`；日志命名规则。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
