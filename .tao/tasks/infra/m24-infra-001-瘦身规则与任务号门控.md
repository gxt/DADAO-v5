# m24-infra-001: 瘦身规则与任务号门控（注释判据 + 子代理规则修订）

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（共享 AGENTS / 子代理文档）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-12 要求对代码与文档瘦身，重点三条：① 清代码/工具里的任务号；② 压缩「解释代码为什么合理」的注释（这类注释会成为下一个 AI 的借口）；③ 按发现的问题修订 AGENTS 与子代理规则。discussing 里 2026-12-07 的任务号清理项据此定案：**代码/工具/测试/文档正文都清**，审计链只保留在 `.tao/**` 与组件 `changelog.md`。

M24 执行中已暴露、需固化的规则缺口：证据脚本变更集用裸 `git status`（002 返工）、留痕 commit 号手写笔误（003/006）、`.work/log` 文件名不合规（check-run-artifacts）、新台账未登记 `.manifests.toml`、陈旧临时目录、审阅记录写运行期路径。

## 目标 / 范围

1. **AGENTS.md**
   - 新增「注释规范」：禁止辩解型/合理型注释（如「这样更合理/已够用/与 X 一致/以后可…」）、复述代码语义的注释、出处装饰（任务号/人名/日期）；只保留：外部契约/规范指针（按名称，不写数字章节）、不变量与前置/后置条件、非显然的硬件/ABI/端序/对齐约束、踩坑**事实**（一句，含触发条件）、安全/许可约束。
   - 明确**任务号禁令**：代码/工具/测试/文档正文内不得出现 `mNN-<module>-NNN` 与 `(INFRA|SPEC|TESTCASES|LLVM|QEMU|INTEG|GEM5|USERLAND|LINUX)-NNN`；审计链只留 `.tao/**` 与组件 `changelog.md`。
   - 固化 M24 发现：证据脚本变更集 = 未提交 ∪ `$BASE..HEAD`（禁裸 `git status`）；留痕 commit 号必须取自 `git rev-parse HEAD`；`.work/log` basename 必须带任务号；新增受管目录文件须登记 `.manifests.toml`；临时目录收尾必清（`make check` 含 `check-temp-dirs`）；「禁止运行期路径」扩到**审阅记录**。
2. **子代理/命令文档**：同步修订 `.opencode/agents/{architect,engineer,reviewer}.md` 与 `.opencode/commands/{dispatch,complete}.md`，把上述条目落到各自职责（architect 提交号/文件集/受管目录；engineer 证据脚本/日志名/注释判据；reviewer 独立注入变更集/复核 commit 号/注释判据；dispatch 预检受管目录与宏；complete 清临时目录与门控）。
3. **任务号门控脚本**：新增 `tools/infra/check_task_number_refs.py`
   - 扫描 `toolchain/ sim/ kernel/ components/ userland/ firmware/ tools/ tests/ docs/ fpga/ contracts/ manifests/ idl/ spec/` 文本文件，排除 `.tao/**`、`**/changelog.md`、`.git/.work/.cache/**`、二进制；
   - 默认 report-only（打印按目录计数与样例），`--check` 命中即 rc=1；支持 `--root`；
   - 自带 `--self-test`（注入命中/豁免/二进制跳过三类，须可达 FAIL）；
   - **暂不接入 L1**（`m24-infra-005` 收尾时再接入）。
4. 脚本/文档本身不得写任务号装饰。

## 验收标准（逐条贴真实 rc / 输出）

1. `python3 tools/infra/check_task_number_refs.py` rc=0（report-only，给出各目录命中数；当前应 ≈5200）。
2. `python3 tools/infra/check_task_number_refs.py --check` rc=1 且命中有样例（证明门控可达 FAIL）；`--self-test` 全 PASS。
3. `git diff` 仅 AGENTS、3 个 agents、2 个 commands、新脚本；无其它模块代码改动。
4. `make check` rc=0；`check-comment-refs`、`check-knowledge-refs`、`check-milestones-fresh` 均 rc=0。
5. 证据脚本固定写「运行期证据目录内的 `run.sh`」：正例 PASS、注入（根目录临时放一个含 `m20-foo-001` 的文本）⇒ `--check` FAIL、删除后回绿；主工作树执行 rc=2 拒跑。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 AGENTS.md、`.opencode/agents/*.md`、`.opencode/commands/*.md`、新门控脚本、本任务书；不改业务代码/补丁/测试向量。
- 不改 spec/契约版本号；不改既有门控语义。
- 不 commit、不 push；完成区与审阅记录都不写运行期路径；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
