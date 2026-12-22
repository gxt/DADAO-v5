# m26-integ-001: M26 vector cfx 立项与待裁清单

**模块**：integ
**项目里程碑**：M26
**依赖**：无
**可并行分片**：否（立项规划任务，不涉及代码）
**预估**：20–40 min
**档位**：小改（≤20 min 复核；文档立项）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-22 指定 M26 里程碑主题为 **vector cfx**（向量扩展以核芯功能扩展 `cfx` 承载），并要求先立项、列待裁清单，不预先拆分实现任务。当前仓库 `sdd/spec/` 未定义向量扩展（无向量寄存器组、指令编码、掩码、ABI 与异常语义），`sdd/data/opcodes.yaml` 无向量指令；cfxha 34–60 为 reserved；原 discussing 的「向量支持」「矩阵支持」两节为未裁方向。

## 接口规范

- 输入：用户已给主题 `vector cfx`；用户逐条裁定（待裁清单见 `.tao/knowledge/discussing.md`「M26 vector cfx（待裁）」）。
- 输出：待裁项逐条结论（落点 = `sdd/spec/` / `sdd/contracts/` / ADR / 任务书）；据此收敛 M26 任务分解与前置依赖（届时再 `/plan`）。
- 约束：本任务不实现代码、不改 `sdd/spec/`、`sdd/contracts/`、`sdd/data/`；语义口径遵守 `AGENTS.md` 反套用清单（大端、8 字节对齐、四组寄存器等）；规范/契约版本号升级须用户明确认可。

## 验收标准

1. `.tao/knowledge/milestones-m26.md` 与 `MEMORY.md` / `discussing.md` 已反映 M26 立项与 `discussing.md` 的待裁清单；门控 `check-milestones-fresh`、`check-knowledge-refs`、`check-manifests-guard` 对本立项改动无新增红项。
2. 待裁清单覆盖：cfxha 编号与承载范围、向量寄存器组/寄存器面、指令集与编码、ABI 与状态保存、异常语义、实现与验证载体、规范/门控落点、矩阵支持边界；每条有可选项/待定值供用户裁定。
3. 用户裁定后，逐条形成明确落点（spec/contract/ADR/任务书）并更新待裁状态；未裁定项保持待裁、不得擅自选定。
4. 不在本任务内实现代码或提前拆分实现任务；后续规划另按用户裁定与 `/plan` 进行。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
