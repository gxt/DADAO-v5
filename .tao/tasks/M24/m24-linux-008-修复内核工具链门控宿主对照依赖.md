# m24-linux-008: 修复内核工具链门控宿主对照环境依赖

**模块**：linux
**项目里程碑**：M24
**依赖**：第三轮复审报告第 2 节第 4 项；`m24-linux-006/007`
**可并行分片**：否（共享内核测试/报告生成物）
**预估**：30–60 min
**档位**：小改（≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

第三轮复审发现（低）：`kernel/tests/unit/linux/check_toolchain.py` 的 `host_contrast()` 直接使用 `PATH` 中的宿主 `clang` 且未指定目标：
- 未安装 clang 时，`available: false` 导致 `--report --check` 或门控把原因误报为「报告与矩阵不同源」，而非明确提示缺少宿主 clang；
- 在 arm64 等非 x86_64 宿主上，`-mcmodel=kernel` 对照编译失败/结果不同，宿主对照不稳定（reviewer 在 arm64 macOS 上确认）。

## 目标 / 范围

1. 修改 `kernel/tests/unit/linux/check_toolchain.py`：
   - `host_contrast()` 对宿主对照编译明确指定 `--target=x86_64-linux-gnu`（或等价固定 x86_64 三元组；保留 `-O1 -fstack-protector-strong -mcmodel=kernel` 对照语义），避免依赖宿主架构；
   - 当 `shutil.which("clang")` 不可用时，给出明确、可行动的错误/提示（例如缺少宿主 clang 说明），不再表现为「报告与矩阵不同源」这类误报；保持 fail-closed 与既有 R1–R6 判据、`--report --check` 同源性不变（若报告生成内容需同步重写 `docs/TestReports/M14-K0-toolchain-gaps.md` 按生成器 `--report` 重生成，勿手改）。
   - 视需要补充 `--inject` 自检场景：缺少 clang/自定义 PATH 或非 x86_64 目标下行为符合预期（不改外部环境；用注入/模拟方式验证）。
2. 验证：亲自跑 `kernel/tests/unit/linux/check_toolchain.py`（当前环境有/模拟无 clang 路径？可用受控 PATH 注入测试脚本/子进程或既有 `--inject` 扩展）、`--report --check`、`make check-linux-toolchain`、`make check` L1；确认报告与矩阵同源、缺 clang 错误明确、x86_64 对照稳定；注入反例可达 FAIL→`cp`+md5 还原回绿（禁 git checkout/restore/stash）。
3. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主树拒绝 rc=2、变更集口径）；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不改内核源码/其它组件/spec/contracts/版本；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则。

## 验收标准

1. `host_contrast()` 固定 x86_64 目标；缺 clang 时输出明确原因而非误报报告/矩阵不同源；`--report --check`/`check-linux-toolchain`/`make check` 全绿（必要时重生成报告，报告无手改）。
2. 独立验证/注入可达 FAIL→还原回绿、证据脚本合规；无非允许文件/版本改动；完成区/自审格式合规。

## 约束

- 允许改：本任务书、`kernel/tests/unit/linux/check_toolchain.py`、由此重生成的 `docs/TestReports/M14-K0-toolchain-gaps.md`（仅经生成器）、运行期证据目录。
- 不写共享源/安装根；不物理硬件操作；不 commit/push；勿用 `git checkout/restore/stash`/`git add -A`；日志命名规则。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
