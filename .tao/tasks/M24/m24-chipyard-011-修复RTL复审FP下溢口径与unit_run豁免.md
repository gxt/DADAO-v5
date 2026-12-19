# m24-chipyard-011: 修复 RTL 复审 FP 下溢口径与 unit_run 豁免

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-spec-009`（FP tininess 口径先落地）、`m24-chipyard-010`（同组件串行）
**可并行分片**：否（同组件 RTL 单写者）
**预估**：2–4 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

2026-12-19 第二轮复审 #21：RTL 的公共舍入函数与 gem5 同口径（按目标格式舍入后判 tiny），在 `fo2ft(0x380fffffef800000)` 最小正规数边界不置 UF，而 QEMU 置 UF|NX（符合 IEEE after-rounding 指数无界口径）；`hdl/tools/chipyard/fp_unit/unit_run.py:185` 的 `is_uf_boundary` 正好豁免了该差异（复审说明 RTL 未仿真，须本任务实测）。`m24-spec-009` 先落地 IEEE 口径；本任务按新规范/契约修正 RTL 公共舍入/FP 单元及测试，移除豁免。

## 目标 / 范围

1. 等 `m24-spec-009` 合入后，用 `sdd/flow/private_source.sh chipyard m24-chipyard-011` 建私有源（不写共享源/构建）；核对 `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingFP.scala.patch`（及 hardfloat 公共舍入/underflow 判定）与 unit harness `hdl/tools/chipyard/fp_unit/unit_run.py:185`，写失败复现（0x380fffffef800000 边界旧行为 no UF）。
2. 修复 RTL FP 公共舍入/underflow 判定按 IEEE after-rounding 指数无界口径（与 spec/契约/IDL/gem5 对齐）；重导出补丁（禁手改 `.patch`），更新 `hdl/chipyard/changelog.md`；移除 `unit_run.py` `is_uf_boundary` 豁免并新增/更新边界测试（覆盖最小正规数/次正规/零/方向等）。
3. 用私有 RTL 构建/仿真验证（最小 `fp_unit` unit_run + 必要 WumingVast/Tiny 编译；RTL 仿真可按任务资源估算，日志/EXIT 留痕；不得只读代码声称仿真通过）；注入红→`cp`+md5 还原重建回绿；`series` 不变、版本未升、无 spec/contracts 越界；既有 cache/ptw/arch 回归代表不回归或说明不适用。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（基线红逐行归因；勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务；#24 CFXMEM 需用户裁定不在本任务。

## 验收标准

1. RTL 公共舍入/underflow 判定与 `m24-spec-009`/IEEE/gem5 一致，0x380fffffef800000 边界实测置 UF|NX；`unit_run.py` 豁免移除且新增边界用例可达 FAIL；私有 RTL 构建/仿真结果有真实日志/退出码。
2. 补丁非手改导出、`series` 不变、版本未升、无 spec/contracts 越界；注入红→还原回绿；证据脚本与门控合规。

## 约束

- 允许改：`hdl/chipyard/patches/**`（私有树导出）、`hdl/chipyard/changelog.md`、`hdl/tools/chipyard/fp_unit/**`（必要测试/豁免移除）、必要测试/任务书；不改 spec/contracts/QEMU/gem5/LLVM/内核实现；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
