# m24-linux-004: clone 子线程初始化 ra0 与线程 MemRAS

**模块**：linux
**项目里程碑**：M24
**依赖**：`m24-spec-004`（线程栈 MemRAS 口径，spec-first）
**可并行分片**：否（内核 `copy_thread`/clone 单组件；与其它 linux 任务串行）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #20（中高，待裁）：`kernel/linux/patches/arch/dadao/kernel/process.c.patch:276` 的 `copy_thread()` 对带新栈的 clone 子任务只设置 `rb1 = newsp`，没有为新线程设置 `ra0`/MemRAS 初值。用户 2026-12-18 裁定：**在线程栈分配时分配 MemRAS，位于栈顶下方 64 KiB，随 `sp_top` 随机化**；并同步修订 spec（`m24-spec-004`）。

按 `m24-spec-004` 的职责划分，本任务实现内核侧：
- 对于以新栈创建的子线程（`clone`/`copy_thread` 带 `newsp` 的线程路径；按 spec 明确 `sp_top` 与 `newsp` 的关系及是否区分 `CLONE_THREAD`/`CLONE_VM`），把子线程 `ra0` 初始化为 `RACNT = 0`、`MRPTR = sp_top - 8`、`ra0[63:54] = 0`，并保证 `sp_top - 8` 槽为 0（MemRAS 无效条目，供 `RACNT==0` 的 `ret` 判 `RASUF`）；
- 父线程 `ra0` 不变；fork 子进程仍复制父进程全部 `ra` 寄存器（既有规则）；内核自身 `ra0 = 0` 不变；
- 线程栈 MemRAS 区由线程栈分配器（musl `m24-toolchain-002`）负责映射/保留；内核不替用户分配该内存，但在 `clone` 新栈线程路径按 spec 设置子 `ra0`（若 `newsp` 已由 `__clone` 减去预留槽，按 spec 定义的 `sp_top` 对齐/偏移换算，禁止猜误差 8/16 字节）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh linux m24-linux-004` 建私有源树，修改 `arch/dadao/kernel/process.c`（`copy_thread`）及必要时相关架构头/测试，实现上述内核侧 `ra0` 初始化/边界处理；用 `sdd/flow/make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `kernel/linux/changelog.md`。
2. 在不写共享源/构建树前提下重建私有 K6/K5 内核，验证：
   - 新线程（pthread_create / raw clone 带新栈）子线程 `ra0` 初值符合 spec，`MRPTR = sp_top-8`、`RACNT=0`、顶槽 0；
   - fork 子进程仍继承父 `ra` 寄存器；内核模式/父线程 `ra0` 不被污染；
   - 在 `m24-toolchain-002` 就绪时可联调线程栈与 MemRAS 分配；若依赖未就绪，先以现有 musl + 内存布局探针验证 `ra0`/top 槽/边界计算，并记录联调待办。
3. 如现有测试载体适合，扩展 `kernel/tests/unit/linux/m18_pthread_probe.py` 或相应 probe 覆盖 `ra0`/MemRAS 初值；新增文件若在受管目录须同批登记 `kernel/.manifests.toml`；若仅靠运行期证据脚本，至少保留可失败断言。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：撤掉/改错 `ra0` 初始化或 top 槽处理，对应探针/回归必须红，还原重建后回绿。

## 验收标准

1. 内核 `copy_thread` 对带新栈子线程的 `ra0` 初始化与 spec 完全一致（含 `sp_top`/`newsp` 换算、top 槽 0、父线程/内核/fork 不回归）；真实构建与运行证据留档。
2. 补丁由私有树 `make_patch` 导出，私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs` rc=0。
3. 至少 1 路注入红→还原→重建回绿，md5 对账；无共享源/构建树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `kernel/linux/patches/arch/dadao/kernel/process.c.patch`（及必要同组件补丁/changelog/测试/本任务书）；不改 spec/contracts/QEMU/gem5/RTL/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 私有树 `private_source.sh linux m24-linux-004`；不写共享源/构建树；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）
