# m24-qemu-006: 修复 QEMU 复审 PI futex 与 SRAM 问题

**模块**：qemu
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-qemu-005` 的共享补丁集；同组件串行）
**可并行分片**：否（同一 `qemu` 补丁集单写者）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

2026-12-19 第二轮复审发现 QEMU 遗留：

1. **[高] 用户态 PI futex 丢唤醒、线程永久挂死（#46 修复引入，实测）**：`sim/qemu/patches/linux-user/syscall.c.patch:192-200,218`。1 个等待者正常；2/3 个等待者时只有 1 个拿锁，其余 15s 内未醒（O0/O1/O2 一致）。原因：解锁清锁字只唤醒一个；被唤醒者拿锁后锁字无等待者标记，随后用户态直接解锁不再唤醒别人。建议凡在内核里等待过的线程拿锁时都置 `FUTEX_WAITERS`；现有 `check_pi_futex.py` 27 项只测 1 个等待者，须补 ≥2 等待者并走 `pthread_mutex_unlock` 的用例。**注意**：不模拟优先级继承是已接受限制，本项不是该限制。
2. **[中] QEMU 上 SRAM 越界访问仍可能不报异常（#22 未修，实测）**：cfx15 SRAM 为 8 KiB；先访问 +0 再访问 +0x2000 读写都无异常；不预访问 +0 时相同越界访问不会正常继续。原因：`space_start` 低 16 位为 0 只约束起始地址未约束大小，SRAM 仍按 64 KiB 整页映射。建议 SRAM/ROM 小于一页时按真实大小（8 KiB）填充，可复用 #6 的机制（`helper.c.patch:1184`）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh qemu m24-qemu-006` 私有源/构建（不写共享源/构建/安装根），先写失败复现（2/3 等待者 PI futex；8 KiB SRAM 先热后越界与冷越界）确认现状红。
2. 修复两缺陷：PI futex 等待者唤醒链（保留不模拟优先级继承的既有声明）；SRAM/ROM 小页精细映射（与 #6 机制一致，不漏异常、不破坏正常超页映射）。用 `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `sim/qemu/changelog.md`。
3. 补强 `sim/tests/unit/qemu/check_pi_futex.py`（≥2 等待者 + `pthread_mutex_unlock` 路径）与新增/扩展 SRAM 越界探针（可达 FAIL），先红后绿；至少 2 路注入（撤等待者标记/退回 64KiB 映射等）→红→`cp`+md5 还原重建回绿。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`check-qemu-forms`/`make check`（基线红逐行归因）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务；勿用裸 flock 包 make。

## 验收标准

1. 2/3 等待者 PI futex 全部能顺序拿锁释放不挂死；8 KiB SRAM 热/冷越界均按规范报异常；既有 QEMU 回归（ptw/ret/sigframe/pi 等）不回归。
2. 补丁非手改导出、`series` 不变、版本未升；新增/增强测试非恒真、注入红→还原回绿；证据脚本与门控合规。

## 约束

- 允许改：`sim/qemu/patches/**`（私有树导出）、`sim/qemu/changelog.md`、`sim/tests/unit/qemu/**`、本任务书；不改 spec/contracts/其它组件；不升版本号；不 commit/push；不写共享源/构建/安装根。5 个 QEMU 回归脚本的门控接线由独立任务处理，本任务不改 Makefile/门控清单。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
