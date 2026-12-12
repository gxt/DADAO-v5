# m24-testcases-008: embench-iot 补丁瘦身与任务号清理

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否（同一组件补丁集）
**预估**：1 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

`tests/tset/embench/patches/**` 是 **embench-iot 组件补丁**（`patch_dir = tests/tset/embench/patches`，4 份 patch / series 4）。`m24-testcases-007` 按「不碰组件补丁」保留，剩余 2 处任务号（`examples/dadao/README.md.patch`、`boardsupport.c.patch` 的 `+` 行）。本任务用私有源树 + `make_patch` 重导出清理，避免手改补丁。

## 目标 / 范围

1. `private_source.sh embench-iot m24-testcases-008` 建私有源树并应用补丁集。
2. 在私有源码中清任务号（2 处）+ 按 `AGENTS.md §9` 瘦身这 4 份补丁涉及的注释；生成 `.patch` 用 `make_patch` 重导出，禁手改补丁文本。
3. 不改 embench 源码逻辑、构建选项、benchmark 清单、C 代码语义。
4. 补丁改动后：`check-patch-tree` embench-iot 段 0 problem；`series` 与补丁一一对应；主会话合并后 `replay_source.sh embench-iot`；跑 `make check-tset-embench-smoke`。

## 验收标准

1. `check_task_number_refs.py --check` 对 `tests/tset/embench/patches/**` 0 命中（可用临时扫描根/局部 grep 证明，并给前后计数）。
2. `make check-patch-tree` embench-iot 段 0 problem；`check-index-blobs` rc=0。
3. `make check-tset-embench-smoke` rc=0，PASS 数与改动前一致（记录命令与计数）。
4. 语义零变化：`git diff` 仅 4 份 `.patch` 的注释行 + 本任务书；`git diff -U0` 无 C/构建行变化；补丁 hunk 头行数自洽。
5. 可达 FAIL：私有树临时改一处注释为代码改动 ⇒ 构建/冒烟红；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
6. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `tests/tset/embench/patches/**`、`tests/tset/embench/series`（如需）与本任务书；不碰其它 `tests/**`、`tools/`、组件源码、Makefile。
- 共享源树只读；补丁必须 `make_patch` 导出；不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
