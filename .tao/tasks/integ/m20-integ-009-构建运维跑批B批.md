# m20-integ-009: 构建/运维/跑批 B 批（writer 护栏 / 门控前置 / 组杀 / 计数基线）

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-integ-007`
**可并行分片**：否（同目录单写者）
**预估**：8–9 h（逐条 1–2 h，合计 ~14 h × 0.6 ≈ 8.4 h）
**档位**：大改（多文件/跨脚本，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m20-integ-007` 判定的可自动处理项中，属「构建/运维/跑批」面的一批。范围以 `tools/infra/**`、`tools/testcases/**`、`docs/Process-*`、`Makefile` 为主。**注意**：本批有 3 条（462/465/m20-050）落点在 `tests/arch/common/**` 或 `tests/unit/linux/**`，与 `m20-testcases-034`（C 批，也写 `tests/arch/**`）存在潜在同目录写者，见「协作与写者」。

## 接口规范（逐条：id → 现码证据 → 要改的文件:行 → 验收命令）

| id | 现码证据（file:line） | 要改 | 验收命令 |
| --- | --- | --- | --- |
| ISS-left-016 | `tools/linux/suite/run_suite.py` 全文无 writer_guard/start_guard（grep 0） | 跑批入口接 `writer_guard.start_guard(component=linux)` | `grep -n start_guard tools/linux/suite/run_suite.py` ⇒ 命中；有活跃写者时拒绝启动（rc≠0） |
| ISS-left-017 | `tools/infra/sync_node_repo.sh` 无 `--reset-components`、不按 manifest base 重置组件源树 | 加 `--reset-components`（按 `components.lock.toml` base 重置+重建），或固化进 nodes.md | `tools/infra/sync_node_repo.sh --help` 出现 `--reset-components`；或 `grep -n reset nodes.md` |
| ISS-431 | `tests/ee-tiny/run_inst_tiny.py:474-475` 默认 work-dir 共享 `harness/inst-asm`，全文无 flock | 按 task-id/pid 派生 work-dir 或启动加文件锁 | 两批并发不再互覆；`grep -n 'flock\|work_dir' tests/ee-tiny/run_inst_tiny.py` 命中派生/锁 |
| ISS-389 | 全仓无建 worktree 脚本；`.opencode/commands/dispatch.md` 无 `.work`/`.dadao` 软链步骤；`tools/infra/check_dirs.py` 不检测任务树内 `.work` 非软链 | dispatch 建树步骤加软链 + check_dirs 增一条 | `grep -n '.work' .opencode/commands/dispatch.md` 出现软链步骤；check_dirs 对「任务树内 .work 非软链」报警 |
| ISS-left-010 | `tools/infra/check_issues.py` 无总条数/分册 open 数基线 | 加 `--expect` 计数文件（删除/迁移须同步计数） | 删一条 open 后 `check_issues.py --expect …` rc≠0；还原 rc=0 |
| ISS-left-023 | `tools/infra/check_musl_freshness.py` 只覆盖 lib/libc.so、libc_pic.a（:17/:29），不含静态 lib/libc.a、lib/crt1.o | 两静态产物纳入同一 stamp 校验 | 改源树戳后 `check_musl_freshness` 对静态产物报红；重建后绿 |
| ISS-462 | `tests/unit/linux/k2_irq_probe.py:256,264` 直接 apply_config_lines + make_vmlinux 写共享构建树且不登记 | `make_defconfig`/`make_vmlinux` 入口自身登记写者 | `grep -n start_guard/register tools/linux/make_vmlinux.py`（或 defconfig 入口）命中；并发写被护栏拒绝 |
| ISS-464 | `Makefile` 仅 :1425 定义 check-disk、无 build-* 前置；tools/infra 无证据到期归档脚本 | build-* 挂 check-disk 前置 + 证据按里程碑归档脚本 | `make -n build-qemu`（例）前置含 check-disk；归档脚本存在且 rc=0 |
| ISS-465 | `tests/arch/common/runlimit.py:105-119`、`tools/testcases/proc_reap.py` 已有组杀，但无统一 kill-after、无 debug-start/debug-end 断言 | 跑批入口统一 kill-after + `-D` 调试窗口断言 | `grep -rn 'kill-after\|debug-start' tools/testcases tests/arch/common` ⇒ 命中；注入超时无遗留子进程 |
| ISS-m20-050 | `tests/arch/common/platform.py:323-328` subprocess.run 无 start_new_session（超时只杀载体）；runlimit 组杀未被 arch 驱动统一用 | `_collect` 走 runlimit/组杀 + 收尾校验无遗留子进程 | 超时后 `pgrep -f qemu-system-dadao\|gem5.opt` ⇒ 0 遗留；收尾自检项存在 |
| ISS-left-008 | `tools/infra/check_patch_tree.py:284-360` 只验 series↔patch↔源树一致，无补丁自身完整性自检 | check_patch_set 增廉价自检（文件尾/括号平衡/index blob） | 构造缺闭合行补丁 → `check_patch_tree` 红；还原回绿 |
| ISS-left-019 | `.opencode/agents/engineer.md`、`docs/Process-0*.md` 无「证据脚本按 git rev-parse --show-toplevel 推根、等于主工作树则拒绝」规则 | engineer/reviewer 规范各加一条 + 证据脚本模板自带自检 | `grep -rn 'show-toplevel' .opencode/agents docs/Process-0*.md` 命中该规则 |

## 协作与写者

- 本批 462/465/m20-050 落点涉 `tests/arch/common/**`、`tests/unit/linux/**`：与 C 批（`m20-testcases-034`，写 `tests/arch/**`）**须串行**（C 批开工须等本批这 3 条完成或本批整体完成）；其余条目只碰 tools/infra、tools/linux、tools/testcases、Makefile、docs，与 C 批/`m20-testcases-033` 无同目录冲突。
- 与 `m20-integ-008`（A 批）无同目录写者（A 碰 tools/llvm、check_temp_dirs，B 碰 tools/infra 其余脚本），可并行。

## 验收标准

1. 逐条跑通上表「验收命令」，贴真实 rc 与关键输出。
2. 每条须有可达 FAIL 自证（改坏 → 红 → `cp`+md5 还原 → 绿），证据 `run.sh`。
3. 范围对账：`git status -uall` 只含上表列文件 + 任务书；不改 `components/**` 源码/补丁（462 只改 tools/linux 入口登记，不动组件补丁）。
4. 收尾跑受影响门控：`python3 tools/infra/check_issues.py`、`check_patch_tree`（涉 left-008）、`check_musl_freshness`（涉 left-023）、`make check-disk` rc=0。

## 约束

独立 worktree（分支 = `m20-integ-009`）；不提交 git；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；**新发现按 `ISS-m20-053` 起登记**。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
