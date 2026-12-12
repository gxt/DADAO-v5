# m24-infra-004: 工具链其余瘦身与任务号清理（musl/picolibc/toolchain tests+tools）

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

除 LLVM 外，`toolchain/` 任务号约 652 处：`toolchain/tests/` 459、`toolchain/tools/` 85、`toolchain/musl/` 62、`toolchain/picolibc/` 46。musl/picolibc 补丁同样禁手改，须私有树重导出。

## 目标 / 范围

1. `toolchain/tests/**`、`toolchain/tools/**`：清任务号 + 按判据瘦身注释（仓内文件，直接改）。
2. `toolchain/musl`、`toolchain/picolibc`：`private_source.sh <comp> m24-infra-004` → 改注释/任务号 → `make_patch` 重导出；不改代码逻辑。
3. 补丁改动后：`check-patch-tree` 0 problem；主会话合并后 `replay_source.sh <comp>`；重建对应库（按 `make` 目标）并跑最小冒烟（musl/picolibc 测试集）。
4. 不改 `toolchain` 组件锁、版本号、下载源。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check toolchain/`（除 `llvm-project/` 已由 `m24-llvm-001` 负责）rc=0；给出前后计数。
2. `make check-patch-tree` musl/picolibc 段 0 problem；`series` 与补丁一致。
3. 重建：musl/picolibc 对应构建目标 rc=0；最小冒烟（本仓既有 musl/picolibc 测试目标）rc=0，PASS 数与改动前一致。
4. `make check` rc=0（含 `check-musl-freshness`/`check-builtins-freshness`/`check-install-tools`）。
5. 语义零变化：`git diff` 仅注释/任务号与本任务书；抽查补丁 hunk 行数自洽。
6. 可达 FAIL：私有树临时改注释为代码改动 ⇒ 构建/冒烟红；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `toolchain/{tests,tools,musl,picolibc}/**` 与本任务书；不碰 `toolchain/llvm-project/`、其它组件、`tools/`、`tests/`、spec/契约。
- 共享源树只读；补丁必须 `make_patch` 导出；不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
