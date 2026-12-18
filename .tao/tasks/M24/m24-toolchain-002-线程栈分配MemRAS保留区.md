# m24-toolchain-002: 线程栈分配 MemRAS 保留区

**模块**：toolchain
**项目里程碑**：M24
**依赖**：`m24-spec-004`（线程栈 MemRAS 口径，spec-first）
**可并行分片**：否（musl 线程栈分配与 `__clone` 路径单组件）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #20（中高，待裁）发现：规范此前未规定新线程的 MemRAS 由谁分配；`toolchain/musl/patches/src/thread/dadao/clone.s.patch` 与上游 `src/thread/pthread_create.c` 仅分配线程栈，没有为新线程预留 MemRAS。用户 2026-12-18 裁定：**在线程栈分配时分配 MemRAS，位于栈顶下方 64 KiB，随 `sp_top` 随机化**；并要求同步修订 spec（见 `m24-spec-004`）。

本任务按上述裁定实现 musl 侧线程栈分配与 MemRAS 保留：
- 线程栈 `sp_top` 下方 64 KiB `[sp_top - 0x10000, sp_top)` 保留为 MemRAS，不能被栈数据、TCB/TLS、`start_args` 或 guard 覆盖；
- 该 64 KiB 随线程栈映射/`sp_top` 随机化移动，不得固定在 `TASK_SIZE` 或映射基址；
- 线程栈的其余可用区域（线程数据栈向下增长、TLS/TCB/start_args）放在 MemRAS 之下；映射可读写（匿名 mmap 零填充，`sp_top-8` 初始为 0 无效条目）；
- `ra0` 初值（`RACNT=0`、`MRPTR=sp_top-8`、高 16 位 0）由内核/模拟器 clone 路径按 `m24-spec-004` 设置；若现有 kernel/simulator `clone` 接口无法从传入的 `newsp` 无歧义恢复 `sp_top`，在不动其它组件前提下，musl 可在 `__clone` child 路径自行设置 `ra0`（需与 spec 职责边界一致并记录证据），或明确写入任务书「待裁定」交主会话协调。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh musl m24-toolchain-002` 建私有源树，修改 musl `src/thread/pthread_create.c`（及必要的 `src/thread/dadao/clone.s`/`arch/dadao/pthread_arch.h`）实现线程栈 MemRAS 保留区与布局；用 `sdd/flow/make_patch.py` 导出补丁（禁手改 `.patch`）、按字典序登记 `toolchain/musl/series`，更新 `toolchain/musl/changelog.md`（只写事实）。
2. 保持静态/共享 musl 都可构建；现有 `pthread_create`/`pthread_join`/取消/信号/`posix_spawn` 行为不回归；自定义栈地址 `pthread_attr_setstack`/`stackaddr` 路径须定义并遵守同样 MemRAS 布局或按 spec 明确失败/兼容策略（不得静默错位）。
3. 验证：私有源树构建 musl（静态+共享按需），在可用的用户态执行环境（QEMU user `qemu-dadao`，必要时与 `m24-qemu-003`/内核侧联调；先以本任务范围能验证的最小线程探针为准）运行自建回归，验证：新线程 `sp_top` 与 MemRAS 地址范围、`ra0.MRPTR == sp_top-8`、`RACNT=0`、顶槽为 0、线程栈内容/TCB/TLS/start_args 不与 MemRAS 重叠、随机化开启时 MemRAS 随 `sp_top` 移动；运行现有 `m18_pthread_probe`/`check-tset-libc-smoke` 等代表测试（若需依赖其他组件任务合并，记录依赖与已跑集合）。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：撤掉 64 KiB 保留或使 MemRAS 与线程数据重叠/不随 `sp_top` 移动，回归探针必须红，还原重建后回绿。

## 验收标准

1. 线程栈分配符合 spec：顶 64 KiB MemRAS、`sp_top` 随机化跟随、`ra0` 初值/顶槽 0、无重叠；线程功能回归通过（真实命令/退出码留档）。
2. 补丁由私有树 `make_patch` 导出，`series`/补丁一致，私有源根 `check-patch-tree` 0 problem，E1 clean/base+1；`check-component-changelog`/`check-index-blobs` rc=0。
3. 至少 1 路（建议 2 路：无保留/不随机）注入红→还原→重建回绿，md5 对账；无共享源/构建树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `toolchain/musl/patches/**`（私有树导出）、`toolchain/musl/series`、`toolchain/musl/changelog.md`、必要测试/本任务书；不改 spec/contracts/其它组件；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 注释遵循 `AGENTS.md` §9；不写运行期路径；`DADAO` 术语按 `AGENTS.md`。

## 完成区

（待填写）

## 审阅记录

（待填写）
