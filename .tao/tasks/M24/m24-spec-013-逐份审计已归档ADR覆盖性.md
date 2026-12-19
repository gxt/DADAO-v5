# m24-spec-013: 逐份审计已归档 ADR 的覆盖性

**模块**：spec
**项目里程碑**：M24
**依赖**：第三轮复审报告第 4 节第 4 项；`m24-spec-010/011/012`（归档 48 份 ADR、判据 A/B/C）
**可并行分片**：否（共享 `.tao/archive/adr/` / 审计报告）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

第三轮复审第 4 节指出：归档的 ADR 没有逐份核对是否已被规范完全覆盖。此前 `m24-spec-010` 主要按 README 理由与抽核采信，之后 `m24-spec-011/012` 又归档 12 份（现 `.tao/archive/adr/` 共 48 份 ADR）。需要逐份审计归档判据（A 失效/B spec 覆盖/C 清单/组件文档承载）是否成立，防止误归档仍有活跃未覆盖语义/决策的 ADR；发现边界项向用户报告，不擅自回迁或删除。

## 目标 / 范围

1. 逐份审计 `.tao/archive/adr/` 现全部 48 份 ADR（以目录实际为准）与 `.tao/archive/adr/README.md` 判据/理由：
   - 对每份核对：状态（A 失效/被取代是否有据；B 规范性语义是否确实落入 `sdd/spec/`/`sdd/contracts/`/`sdd/data/`；C 基线/上游是否确实由 `.manifests.toml` + 组件文档/知识已承载）；
   - 核对正文中的 active decision/规范语义是否仍有未覆盖项（尤其旧实现/历史边界项；必要时对照当前 spec/contracts/manifests/component README/changelog）；
   - 产出逐份审计结果表/清单：ADR 编号、归档判据、核验结论（覆盖/部分覆盖/误归档/历史失效）、证据指针（spec/contract/manifest 路径与节名）、边界/待裁定项；
   - 如发现真正「误归档/仍含未覆盖规范语义」的条目：在任务书「待裁定/发现」列出，不擅自回迁/改 spec；如仅文档索引理由需精确化，可最小修订 `.tao/archive/adr/README.md`（保持集合/计数一致、不弱化判据；不得改归档 ADR 正文）。
2. 审计过程须机械化/可复算：脚本或审计清单落运行期证据目录或任务书（不写具体运行期路径）；对关键判断有证据引用（不凭记忆）；抽样/全量重跑核对（如 48 份文件 hash 与 README 集合双向一致）。
3. 如需要可新增一个轻量审计记录文档（落 `.tao/knowledge/` 仅当结论需要长期保留；优先任务书完成区/审计清单，避免新增重复文档）；更新 `.tao/archive/adr/README.md` 理由（若需）；运行期证据脚本 `run.sh` 默认+注入≥2 路（如篡改索引/误改某条判定理由→FAIL→`cp`+md5 还原→回绿；主树拒绝 rc=2、变更集口径）；门控 `check_archive`/`check_knowledge_refs`/`check_manifests_guard`/`check_dirs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（L1）；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不 commit/push；不改归档 ADR 正文/spec/contracts/版本/源码/补丁/测试；临时目录按 `AGENTS.md §8`。

## 验收标准

1. 48 份归档 ADR 全部逐份审计并给出判据成立/不成立结论与证据；无遗漏/无凭记忆；若发现边界/误归档项，任务书「待裁定/发现」明确列出附证据（交用户裁定后续处置）。
2. 归档集合/索引双向一致、判据 A/B/C 不弱化；必要的 README 理由修正（若有）最小且门控通过；证据脚本默认+注入+主树拒绝 rc=2 合规；无越界/版本改动；完成区/自审格式合规。

## 约束

- 允许改：本任务书、`.tao/archive/adr/README.md`（仅必要时精确化理由/索引，不改归档正文）、必要的 `.tao/knowledge/` 审计结论（最小）、运行期证据/日志；不改归档 ADR 正文、`sdd/spec/`、`sdd/contracts/`、源码/补丁/测试/版本/组件 pin；不 commit/push；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
