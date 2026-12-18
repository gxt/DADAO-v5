# m24-qemu-003: linux-user 线程 clone 初始化 ra0

**模块**：qemu
**项目里程碑**：M24
**依赖**：`m24-spec-004`（线程栈 MemRAS 口径，spec-first）
**可并行分片**：否（QEMU linux-user clone 路径单组件）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #20（中高，待裁）：`sim/qemu/patches/linux-user/dadao/target_cpu.h.patch` 的 `cpu_clone_regs_child` 对 clone 子线程仅按 Linux 语义设置 `rb1 = newsp`、`rd8 = 0`，没有按 DADAO 线程栈 MemRAS 规则初始化子线程 `ra0`。用户 2026-12-18 裁定：**在线程栈分配时分配 MemRAS，位于栈顶下方 64 KiB，随 `sp_top` 随机化**；并同步修订 spec（`m24-spec-004`）。

按 `m24-spec-004`，本任务实现 QEMU linux-user 侧：当 `clone` 为子线程提供新栈（按 spec 明确 `CLONE_THREAD`/带 `newsp` 路径与 `sp_top` 换算）时，子线程初始 `ra0` 应为 `RACNT = 0`、`MRPTR = sp_top - 8`、`ra0[63:54] = 0`，并确保 `sp_top - 8` 槽为 0（若 musl 新栈 mapping 零填则已满足，仍需按契约核对/不破坏）；fork 子进程仍复制父 `ra` 全部寄存器，父线程 `ra0` 不变。线程栈 MemRAS 64 KiB 区间由线程栈分配器（`m24-toolchain-002`）映射，qemu-user 只需正确维护 `ra0` 初值/guest 行为，不替 guest 映射额外内存（除非 spec 明确）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh qemu m24-qemu-003` 建私有源树，修改 `linux-user/dadao/target_cpu.h`（`cpu_clone_regs_child` 或相应 `do_fork`/clone 路径，按实际代码位置）实现线程子 `ra0` 初始化；用 `sdd/flow/make_patch.py` 重导出补丁（禁手改 `.patch`；`series` 条目按实际），更新 `sim/qemu/changelog.md`（只写事实）。
2. 私有构建 `qemu-dadao`/`qemu-system-dadao`（不写共享源/构建树），用用户态线程探针（QEMU user；可配合 `m24-toolchain-002` 的 musl 线程栈 MemRAS）验证：子线程 `ra0.MRPTR = sp_top-8`、`RACNT=0`、顶槽 0、父线程 `ra0` 不变、fork 子仍继承父 `ra`、随机化下 MemRAS 随 `sp_top`；若 musl 任务未就绪，可用最小汇编或现有 clone 测试验证 `cpu_clone_regs_child` 结果并记录联调待办。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：撤掉/改错线程子 `ra0` 初始化，对应探针必须红，还原重建后回绿。

## 验收标准

1. QEMU linux-user 对带新栈子线程的 `ra0` 初始化符合 spec；fork/父线程/`CLONE_SETTLS` 等既有行为不回归；真实构建与运行证据留档。
2. 补丁由私有树 `make_patch` 导出、非手改，`series`/补丁一致、私有源根 `check-patch-tree` 0 problem、E1 clean/base+1；`check-component-changelog`/`check-index-blobs`/`check-qemu-forms` rc=0。
3. 至少 1 路注入红→还原→重建回绿，md5 对账；无共享源/构建树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `sim/qemu/patches/linux-user/dadao/target_cpu.h.patch`（及必要的同组件补丁/changelog/测试/本任务书）；不改 spec/contracts/LLVM/gem5/内核/RTL/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树/构建树；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）
