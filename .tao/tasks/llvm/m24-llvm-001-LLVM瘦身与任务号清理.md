# m24-llvm-001: LLVM 组件瘦身与任务号清理（toolchain/llvm-project）

**模块**：llvm
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否（同一组件补丁集）
**预估**：6–10 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

`toolchain/llvm-project/patches/**` 任务号约 773 处，且补丁内有大量「为什么这样改合理/与既有实现一致」的注释。**禁止手改 `.patch`**：必须用任务私有源树应用补丁集、在源码里改注释、再用 `make_patch` 重导出（`docs/Process-01`）。

## 目标 / 范围

1. 用 `tools/infra/private_source.sh llvm-project m24-llvm-001` 建私有源树并应用补丁集。
2. 在私有源码中清任务号、按判据瘦身注释；生成 `.patch` 用 `make_patch` 重导出，禁手改补丁文本。
3. 只改注释/任务号，不改代码逻辑、编码、API、测试预期。
4. 补丁集改动后按 `docs/Process-01`：`check-patch-tree` 0 problem；主会话合并后 `replay_source.sh llvm-project`；重建 `build-mc` + `install-host`（注释改动按编译输入变化处理）。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check toolchain/llvm-project/` rc=0。
2. `make check-patch-tree` 中 llvm-project 段 0 problem；`series` 与补丁文件一一对应。
3. `make build-mc` rc=0（增量）+ `make install-host` rc=0；`clang`/`llc`/`llvm-objdump` 版本与改动前一致（记录 sha/版本）。
4. `make check-lit` rc=0（194/194 或现场总数全 PASS）。
5. 语义零变化：`git diff` 仅注释删除/改写与任务书；抽查 10 个补丁的 `@@` hunk 头行数自洽；`git diff -U0 | grep -E '^[-+][^+-].*(case |if |for |return |assert\()'` 为空或逐条说明。
6. 可达 FAIL：在私有树临时改一处期望注释为代码改动 ⇒ `check-patch-tree`/构建或 lit 红；还原后回绿（`cp`+md5）。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `toolchain/llvm-project/patches/**`、`series`、本任务书；不碰其它组件、`tools/`、`tests/`、spec/契约。
- 共享源树只读；不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 补丁导出必须经 `make_patch`；禁 `git checkout/restore` 还原。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
