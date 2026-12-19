# ADR 编写规范与模板

ADR（Architecture Decision Record）记录影响架构、代价高的决策。任务书涉及 ADR 时，**以本文件为格式依据**，不依赖外部参考仓库（如 DADAO-0628）。

## 何时写 ADR

满足以下任一特征（越多越该写）：

1. **高代价**：改起来贵——定 ABI/ELF、定工具链/构建编排（组件基线与上游锁定除外，归清单）。
2. **跨模块 / 需一致**：影响多个模块或多人协作（test machine、object ABI、接口）。
3. **有多方案且需记录取舍**：留下「为什么这么选、否决了什么」。
4. **外部依赖 / 契约**：与上游、spec 团队、外部系统的接口/契约约定（组件基线/上游锁定的仓库与 commit 归清单，不在此列）。
5. **把结论固化为约束**：spike / 调研 / 事故后的结论，需成为后续长期遵循的约束。
6. **定位 / 方向**：项目或阶段的方向性选择（greenfield、charter）。

**典型场景**：冻结跨模块契约、构建/工具链编排、测试/验证方法论、spike 结论固化、流程、项目定位/后续 charter。

**不写 ADR**：局部/易改/单模块的实现细节；纯阶段性记录或事故日志（除非固化为决策）；已有 ADR 覆盖的内容；**已有 `sdd/spec/`（含派生契约）覆盖的语义**（spec 为唯一真源，不另立 ADR，避免第二真源）；**组件基线与上游锁定**（仓库/commit/浅取等以 `.manifests.toml` 为唯一真源，基线变更只改清单 + 组件 `changelog.md`，不按模块单立 baseline/upstream ADR）。

## ADR 不承载规范正文

- **规范正文归 `sdd/spec/` 与 `contract-*`**（含编码表、ABI/ELF、流程规范等）；ADR **不**承载规范正文。
- ADR 只记录：**决策、理由、被否方案、指向规范章节的引用**。
- 需要确定/改写规范正文时，改 `sdd/spec/` 或 `contract-*`；ADR 只说明「为何这样决定、指向哪一节」。

## 提醒义务（必须）

讨论或任务涉及上述判据时，**主会话 / 子代理必须主动提醒用户「是否要生成 ADR」**，不得擅自决定、也不得静默略过。提醒时给出：命中的判据、拟定的 ADR 主题与落点、Status 建议。

## 落点与命名

- **现役** ADR 落在 `.tao/adr/adr-<nnnn>-<slug>.md`（如 `.tao/adr/adr-0002-build-orchestration.md`）
- **归档** ADR 落在 `.tao/archive/adr/`：已失效（`Deprecated` / `Superseded` / 作废）、规范性语义已由 `sdd/spec/`（含派生契约）完整覆盖、或基线/上游等已由 `.manifests.toml`/组件文档唯一承载而只剩重复记录的 ADR 由 `git mv` 移入，不改正文语义；索引见 `.tao/archive/adr/README.md`
- `<nnnn>` 四位递增，与任务编号解耦
- 关联任务在「关联」字段标注

## 模板

```markdown
# ADR-<nnnn>: <标题>

**状态**：Candidate
**日期**：<YYYY-MM-DD>
**关联**：<相关 ADR / 任务编号 / spec 章节>

## Context（背景）

<问题、约束、依赖；引用 spec 章节而非实现代码>

## Decision（决策）

<做出的决定，逐条列出（D1、D2…），可含明确的无 spec 依据项>

## Rationale（理由）

<为何这样决定；与备选方案的对比>

## Consequences（影响）

<正面/负面后果、后续约束>

## 状态说明

<从 Candidate 到 Accepted 的评审记录/条件>
```

## 流程

- 先置 `Candidate` 提交；评审通过后由主会话置 `Accepted`
- 决策变更时**新增 ADR 或标注 `Superseded`**，不直接改写已 `Accepted` 的决策
- 规范语义已由 `sdd/spec/` 覆盖后**不另立 ADR**；组件基线与上游锁定不立 ADR；既有 ADR 仅余历史理由或已由清单/组件文档唯一承载时移入 `.tao/archive/adr/`
- ADR 内容以 v5 自身规范/合约为准；对 0628 等外部仓库仅作**内容溯源**，不照抄其决策
