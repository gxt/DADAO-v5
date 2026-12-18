# m24-linux-006: 修复内核剩余审查问题

**模块**：linux
**项目里程碑**：M24
**依赖**：无（与其它 linux 组件任务串行）
**可并行分片**：否（内核组件单写者/同一内核构建）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 6/7 节）：

1. **#33**：PID 1 被信号杀死时退出码为 0（`kernel/linux/patches/arch/dadao/kernel/early_console.c.patch:246-248`）：`dadao_init_exit(int status)` 只取 `(status >> 8) & 0xff`，未编码信号值；按 Linux/现有 semihosting 退出码约定编码信号值，使信号终止不伪装成成功 0（若规范/契约未定义编码方式，先写待裁定，不自行发明）。
2. **#34**：内核测试套件跳过重建时不看源码和配置变化（`kernel/tools/linux/suite/run_suite.py:214-230`）：加输入指纹（源码/配置/构建输入），输入变化必须重建，不得复用旧产物。
3. **#50**：终端收到 ^D 后持续 EOF（`kernel/linux/patches/arch/dadao/kernel/semihost_tty.c.patch:302,409`）：核对 canonical/read 语义，修复 EOF 状态（如 `semihost_eof` 清除/正确重读），符合终端 EOF 语义且不影响已有交互/退出用例。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh linux m24-linux-006` 建私有源树；#33/#50 修改对应内核源码并用 `make_patch.py` 重导出补丁（禁手改 `.patch`），#34 直接修改 `kernel/tools/linux/suite/run_suite.py`；更新 `kernel/linux/changelog.md`（只写事实）。先为每项写可失败测试/复现确认（#33 构造 PID1 被信号杀死；#34 改输入后验证跳过/重建；#50 交互/脚本 ^D 后再次读取验证）。
2. 私有构建 K6 内核（不写共享源/构建树，按 `DADAO_LINUX_SOURCE`/`DADAO_LINUX_BUILD`），验证三项修复并跑相关 K5/K6/套件回归；不回归已有 shell/tty/退出路径。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥3 路）撤修复使对应测试红，还原重建回绿。
4. 门控：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」交主会话。

## 约束

- 允许改：`kernel/linux/patches/**`（私有树导出）、`kernel/linux/changelog.md`、`kernel/tools/linux/suite/run_suite.py`、必要测试/本任务书；不改 spec/contracts/QEMU/gem5/LLVM/RTL/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源/构建树；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）
