# m24-infra-002: tools/ 脚本瘦身与任务号清理

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-001`（注释判据 + 门控脚本）
**可并行分片**：否（同目录大量脚本）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`tools/` 下任务号约 1084 处（`tools/testcases/` 596、`tools/infra/` 324、`tools/spec/` 109、`tools/chipyard/` 42、`tools/host/` 13），且存在大量「为什么这样做合理」的解释性注释（如 `private_source.sh` 头部的 Why 段）。按 `m24-infra-001` 的注释判据收敛。

## 目标 / 范围

1. 清 `tools/**` 全部任务号（`mNN-<module>-NNN` 与旧式 `PREFIX-NNN[l]`）；审计链不回写。
2. 按判据删注释：辩解型/合理型、复述代码、出处装饰；保留契约/规范指针（名称，不写数字章节）、不变量/前置条件、非显然的协议/端序/对齐约束、踩坑事实（一句带触发条件）、安全/许可约束。
3. 门控/自检脚本里的**样例任务号**仅允许出现在 `--self-test` 的注入字符串中，且用显式标记 `@gate-fixture` 注释；其余命中视为未清。
4. 不改脚本行为、参数、输出格式；不改 Makefile 目标语义。

## 验收标准（逐条贴真实 rc / 输出）

1. `python3 tools/infra/check_task_number_refs.py --check tools/` rc=0（0 命中；`@gate-fixture` 除外）；给出前后计数。
2. 变更只含 `tools/**` 与本任务书；`git diff --stat` 无 `toolchain/ sim/ kernel/ components/ userland/ firmware/ tests/ docs/ fpga/`。
3. `make check` rc=0（含 `check-comment-refs`/`check-dirs`/`check-root-entries`/`check-manifests-guard`）。
4. 脚本自检：抽查 3 个含 `--self-test` 的脚本单跑 PASS；任一被改脚本的 `--help` 输出与改动前一致（`cp` 备份对比）。
5. 可达 FAIL：随机抽 1 个脚本，把其一条「辩解型」注释原样复制进另一个仓内文件 ⇒ 门控 `--check` 命中（证明门控有效），删除后回绿。
6. 证据脚本（运行期证据目录内的 `run.sh`）正例 PASS + 注入 FAIL + 主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `tools/**` 与本任务书；不碰 `Makefile`、`manifests/`、spec/契约、组件补丁。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 保留 `#!`、编码声明、许可证头（许可证不算装饰性注释，可保留原文）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
