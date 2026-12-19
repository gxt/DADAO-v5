# m24-spec-010: 归档已失效及 spec 已覆盖语义的 ADR 到 .tao/archive/adr

**模块**：spec
**项目里程碑**：M24
**依赖**：无（基于当前 master；与其它任务无共享写文件冲突）
**可并行分片**：否（ADR 目录/引用与门控单写者）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-19 裁定：已有 `sdd/spec/` 覆盖的语义以 spec 为唯一真源，尽量不另立 ADR；并要求在 `.tao/archive/` 下建立 `adr/` 子目录，把**已经无效的 ADR** 以及**语义已由 spec 覆盖的 ADR** 移到 `.tao/archive/adr/` 下（避免 ADR 与 spec 形成第二真源）。当前 `.tao/adr/` 有 71 份 `adr-0001..0071-*.md`，状态含 1 Deprecated、Superseded（0012/0060 等）及大量已被 `sdd/spec/` 固化的历史架构决策；全仓对 ADR 的引用既有 `ADR-NNNN` token，也有直接路径 `.tao/adr/adr-…md`（含脚本读取 ADR 文件、Makefile/docstring/文档/门控）。

## 目标 / 范围

1. **审计与分类（先出清单再动文件）**：逐份读取 `.tao/adr/adr-*.md`，对照 `sdd/spec/` 与状态，按固定判据分类并留证：
   - 归档候选 A（无效）：状态 Deprecated/Superseded/已被明确取代或作废/内容与现行 spec 冲突且不再有效 → 移入 `.tao/archive/adr/`；
   - 归档候选 B（spec 已覆盖语义）：该 ADR 的规范性语义（决策正文）已由 `sdd/spec/`（含其派生契约/规范正文）完整覆盖，ADR 只剩历史理由/背景 → 移入 `.tao/archive/adr/`；
   - 保留（`.tao/adr/`）：仍承载 spec 未覆盖的活跃决策/流程/工具/架构理由（含 `Proposed` 未决项），或仍有部分规范语义只存在于 ADR；
   - 对每份给出「移动/保留 + 理由（A/B/保留）+ 所依据 spec 册/章节」记录，生成 `.tao/archive/adr/README.md` 索引（列出归档 ADR 与一句理由；可另在完成区概述移动/保留数量与边界项；若无法确定某份归属，按保守原则保留并在任务书「待裁定」列出交用户/architect）。
   - 注意：不得改 ADR 正文语义（只移动/索引）；不新写/不新建 ADR；不改 `sdd/spec/`、`sdd/contracts/` 正文与版本号。
2. **目录与引用更新**：
   - `git mv`（保留文件名）到 `.tao/archive/adr/`；`.tao/archive/adr/README.md` 建档；
   - 更新工具/门控：`sdd/flow/check_knowledge_refs.py` 支持在 `.tao/adr` 与 `.tao/archive/adr` 两处解析 `ADR-NNNN` 引用（含 `--self-test`/现有 `.tao/knowledge`、`sdd/contracts` 引用校验仍通过；不再把归档 ADR 当成活跃文件检查分层引用或按原设计处理并说明）；`sdd/flow/check_archive.py` 确认 `.tao/archive/adr/` 不破坏现有 M<i> 归档门控（必要时更新规则/自测，保持 M<i> 必填三件套规则不弱化）；
   - 更新直接路径引用：全仓 grep `.tao/adr/adr-…md`（排除 `.tao/archive/`、`.git`、运行期/缓存），将指向已归档 ADR 的路径改为 `.tao/archive/adr/…` 或通过解析器兼容；重点核对代码运行时读取 ADR 的脚本（如 `tdd/arch/**/check_*.py`、`tdd/tools/**`、`Makefile` 生成的 sysroot README 等）不能断链；ADR token 引用由 `check_knowledge_refs` 校验。
   - 更新规则/入口指针：`sdd/process/Process-03-ADR编写规范.md`（归档路径与「spec 覆盖后入 archive/adr、不另立 ADR」口径）、`.tao/README.md`、`.tao/knowledge/MEMORY.md`（ADR 入口指针给出现役 `.tao/adr/` + 归档 `.tao/archive/adr/`）、`AGENTS.md`（如路径/ADR 口径需要同步，仅最小事实修改）；检查 `.tao/.manifests.toml`/受管清单与 `check-manifests-guard`。
3. **验证**：移动前后 ADR 文件数/名称集合守恒（无删除/丢内容）；全仓 `ADR-NNNN` 引用与直接路径引用检查通过（`check_knowledge_refs`、`check_archive`、`check_archive --self-test`、`check-spec-drift`/`check-spec-purity` 等不回归）；门控 `make check`（并发/未重建基线红逐行归因）；私有/临时验证不改共享构建。
4. **证据脚本**落运行期证据目录内 `run.sh`：默认段校验`.tao/archive/adr/` 文件集合与 README 清单、活跃 `.tao/adr` 保留集合、引用解析（归档+活跃 ADR token 与直接路径）、门控；注入段（如移除一份归档 ADR/改坏一个 `ADR-NNNN` 引用/让 `check_knowledge_refs` 不查归档目录）→ 对应检查红→`cp`+md5 还原→回绿（禁 git checkout/restore/stash）；主工作树拒绝 rc=2；变更集口径；临时目录 `AGENTS.md §8`；日志命名规则。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；不干扰 longrace/其它任务；勿用裸 flock 包 make。

## 验收标准

1. `.tao/archive/adr/` 建成；按判据移入无效与 spec 已覆盖语义的 ADR，并在归档 README 索引中逐份给出一句理由；保留项在任务书/索引中可核对；无 ADR 内容语义改动、无新建 ADR、无 spec/contracts 改动/版本升。
2. 全仓 ADR 引用（token 与直接路径）与工具/门控兼容归档位置，无断链；`check_knowledge_refs`/`check_archive`/`check_manifests_guard`/`check-dirs`/`check-spec-*`/`make check` 通过或基线红逐行归因；归档门控不弱化。
3. 证据脚本默认+注入可达 FAIL、还原回绿；主工作树拒绝 rc=2；变更集仅声明文件；任务书示例与记录合规。

## 约束

- 允许改：`.tao/adr/**`、`.tao/archive/adr/**`、`.tao/README.md`、`.tao/knowledge/MEMORY.md`、`sdd/process/Process-03-ADR编写规范.md`、`sdd/flow/check_knowledge_refs.py`、`sdd/flow/check_archive.py`、`AGENTS.md`（必要时最小路径/口径同步）、因移动 ADR 必须同步的当前活脚本/文档路径引用、本任务书；**不得**改 `sdd/spec/`、`sdd/contracts/` 语义/版本或新建 ADR；不改组件补丁/版本号；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释遵循 `AGENTS.md §9`。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
