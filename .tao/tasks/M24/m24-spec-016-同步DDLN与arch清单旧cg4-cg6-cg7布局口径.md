# m24-spec-016: 同步 DDLN 与 arch 清单旧 cg4/cg6/cg7 布局口径

**模块**：spec
**项目里程碑**：M24
**依赖**：`m24-spec-015` 交叉复核遗留（不阻断）；`m24-spec-014/015` 已合入
**可并行分片**：否（共享 `docs/DDLN/`、`tdd/arch/` 文档）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m24-spec-015` 交叉复核披露（遗留，不阻断）：`tdd/arch/vast-arch-inventory.md` 与 `tdd/arch/README.md` 部分段落仍描述 0.8.1-rc 时代更深布局——`cg15` 入口记录字段序（0.8.2 重排）、`cg4`/`cg6`/`cg7` 语义（0.8.1 改 cg4=同步现场、cg6=内部空间描述、cg7=配置计数+scratch；`docs/DDLN/README.md` C002 摘要与 `DD-C002 §4/§6` 仍写旧 cg4 配置计数/cg6 暂存/cg7 空间描述）。需要对照现行 `sdd/spec/DADAO-12`、`contract-see` 及测试载体文档同步现行描述，历史/ changelog 记录保留标注。

## 目标 / 范围

1. 对照现行 `sdd/spec/DADAO-12-SEE-主管系统运行环境.md`（§3 共有寄存器/§4 cfx 寄存器/§5.3 异步入口）与 `sdd/contracts/contract-see.md`（现行 cg4/cg5/cg6/cg7/cg15 字段与语义），逐项审计并同步：
   - `tdd/arch/README.md`、`tdd/arch/vast-arch-inventory.md` 中 cg4/cg5/cg6/cg7/cg15 旧布局/字段序/语义（例如 cg4 同步现场字段、cg6 内部空间描述、cg7 配置计数+scratch、cg15 入口记录字段序按现行 spec 核对）；
   - `docs/DDLN/C-资源管理/DD-C002` §4/§6 与 `docs/DDLN/README.md` C002 摘要的旧 cg4 配置计数/cg6 暂存/cg7 空间描述；
   - 全仓 grep 其它现行非 spec 文档中同类旧 cg4/cg6/cg7/cg15 布局描述（历史 milestone/changelog/归档/ADR 不改；若历史段保留须标历史）；**不改 `sdd/spec/`、`sdd/contracts/`**（如需 spec 修订另行用户授权，记任务书待裁定）。
2. 仅改文档/测试清单文字，不改代码/测试脚本/补丁/spec/contracts/版本/manifest 数据/历史记录；若发现文档与 spec/contract 真实语义不一致，以现行 spec/contract 为唯一真源；如有无法判定项列任务书「待裁定」不擅自改语义。
3. 验证：门控 `check_knowledge_refs`/`check_manifests_guard`/`check_dirs --strict-worktrees`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check-test-reports`/`make check`（L1；环境红线逐行归因）；证据脚本 `run.sh` 落运行期证据目录内（默认+注入≥2路：回退旧 cg4/cg6/cg7 或 cg15 字段序→检查/门控 FAIL→`cp`+md5 还原回绿；主树拒绝 rc=2、变更集口径）；完成区≤30行、无运行期/宿主路径；第1轮自审写任务书；`**状态**` 改 `待验收`；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 验收标准

1. 指定文档与全仓现行非 spec 文档的 cg4/cg6/cg7/cg15 旧布局描述已按现行 `DADAO-12`/`contract-see` 同步；`DDLN README` 与 `DD-C002 §4/§6` 与 `tdd/arch` 清单一致；历史段处置有据。
2. 无 spec/contracts/源码/补丁/测试脚本/manifest/版本改动；门控/证据（默认+注入+主树拒绝 rc=2）合规；无越界；完成区/自审格式合规。

## 约束

- 允许改：本任务书、`tdd/arch/README.md`、`tdd/arch/vast-arch-inventory.md`、`docs/DDLN/README.md`、`docs/DDLN/C-资源管理/DD-C002*.md`、其它发现的现行非 spec 文档（改前在任务书自审列出）、运行期证据/日志。
- 不改 `sdd/spec/`（含 Toolchain-01）、`sdd/contracts/`、代码/补丁/测试脚本/manifest 数据/版本/历史归档/changelog/ADR 正文；不 commit/push；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 待裁定（需用户授权改册，本任务不改）

- 若发现需改 `sdd/spec/`/`sdd/contracts/` 的真实语义不一致/缺漏，仅登记待裁定，不越权改册。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
