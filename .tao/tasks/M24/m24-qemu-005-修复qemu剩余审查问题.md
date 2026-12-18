# m24-qemu-005: 修复 QEMU 剩余审查问题

**模块**：qemu
**项目里程碑**：M24
**依赖**：无（与其它 QEMU 组件任务串行）
**可并行分片**：否（同一 QEMU 补丁/工具集单写者）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 6/7 节；多为推理/核对，先写能失败测试/复现确认再修）：

1. **#24（QEMU 侧）**：页表页在物理内存外时模拟器直接退出；应触发 `PTWFAULT` 同步异常，故障细节为 `PTWACCERR`（`sim/qemu/patches/target/dadao/helper.c.patch:1223-1235`）。
2. **#25（QEMU 侧）**：信号帧按物理下标保存 RA 组，应按逻辑序（按 RAS 基准换算；`sim/qemu/patches/linux-user/dadao/signal.c.patch:124,147`）。
3. **#45**：QEMU `ret` 在弹栈前就写寄存器（`sim/qemu/patches/target/dadao/insn_trans/trans_ctrl.c.inc.patch:341`）；须遵守精确异常语义（先完成弹栈判定/读取再写，异常时 RA/内存保持原状）。
4. **#46**：QEMU 争用 PI 锁时 futex 字的字节序暂时颠倒（`sim/qemu/patches/linux-user/syscall.c.patch:125-185`）；修正字节序/原子更新顺序。
5. **#66**：缺 Linux 源码时 `sim/tools/qemu/check_syscall_abi.py:429` 抛 Traceback；应清晰报错并以非零退出（不裸 Traceback）。

## 目标 / 范围

1. 对应 QEMU 侧用 `sdd/flow/private_source.sh qemu m24-qemu-005` 建私有源树，先逐项核对规范/写失败复现或单测确认（#24/#25/#45/#46 按代码与规范；#66 直接构造缺源码场景），确认后修改；用 `make_patch.py` 重导出补丁（禁手改 `.patch`；`series` 按实际），更新 `sim/qemu/changelog.md`；`sim/tools/qemu/check_syscall_abi.py` 直接改任务 worktree；不改 spec/contracts/其它组件。
2. 私有构建 `qemu-system-dadao`/`qemu-dadao`（不写共享源/构建树），用最小探针/既有 QEMU 测试验证各项修复：越界页表触发 `PTWFAULT` 同步异常且故障细节为 `PTWACCERR`；信号帧 RA 逻辑序；`ret` 异常/正常精确语义；futex PI 锁争用字节序正确；缺 Linux 源码报错清晰且非零。既有 QEMU smoke/回归不回归。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥5 路）撤修复后对应测试红，还原重建回绿。
4. 门控：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs`/`check-qemu-forms`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」交主会话。

## 约束

- 允许改：`sim/qemu/patches/**`（私有树导出）、`sim/qemu/changelog.md`、`sim/tools/qemu/check_syscall_abi.py`、必要测试/本任务书；不改 spec/contracts/LLVM/gem5/内核/RTL/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源/构建树；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）
