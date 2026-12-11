# m22-gem5-001: SE `ppoll`/`pselect6` + `linkat`

**模块**：gem5
**项目里程碑**：M22
**依赖**：无（基于 M21 gem5 SE 基线；`m21-gem5-013` 的 SE MALIGN 已合入）
**可并行分片**：否（`se_workload.cc` 单写者）
**预估**：6–10 h（粗估）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树）

## 背景（现状证据）

gem5 SE 已实现 102 个 syscall（`components/gem5/patches/src/arch/dadao/se_workload.cc.patch`），**无 `poll`/`ppoll`/`select`/`pselect6`/`epoll_*`/`timerfd`/`signalfd`**；`linkat(37)` 未实现。M21 全量 libc-test 中 `functional/fcntl`（ppoll）、`functional/sem_open`、`regression/sem_close-unmap`（linkat）被 fatal。QEMU 侧全部支持（`linux-user/syscall.c`）。

**关键口径**：RISC-V 无 `SYS_poll`/`SYS_select`，musl 的 `poll()` → `ppoll(73)`、`select()` → `pselect6(72)`、`pause()` → `ppoll(0,0,0,0,0)`；`tools/qemu/check_syscall_abi.py` 已含这些号的 argmask 行，实现必须走 `SyscallArgs`。

## 范围

1. `ppoll(73)` + `pselect6(72)`：轮询 guest fd（pipe/socket/普通文件恒 ready），超时用事件队列/阻塞语义沿用 `SyscallRetryFault`，`sigmask` 临时替换与恢复。
2. `linkat(37)`：dirfd 相对 + `AT_SYMLINK_FOLLOW`/`AT_EMPTY_PATH` 按 Linux；host `link()`/`linkat`。

## 接口规范

- 输入：`se_workload.cc.patch`（syscall 表 + argmask）、`tools/qemu/check_syscall_abi.py`、`linux-user/syscall.c`（QEMU 参照）。
- 输出：`ppoll`/`pselect6`/`linkat` 实现 + 双引擎探针。
- 约束：走 `SyscallArgs`，不手写 argmask；不改 `spec/`、`contracts/`；只改 `components/gem5/patches/**`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. libc-test `functional/fcntl`、`functional/sem_open`、`regression/sem_close-unmap` 由 fatal 转 **pass**。
2. 新增双引擎探针（宿主 Linux oracle + qemu + gem5）：poll 超时/就绪/信号打断、`select` 等价、`linkat` 成功/`EEXIST`/`ENOENT`/跨目录。
3. 门控：`check-patch-tree`（私有树）0 problem、`check-gem5-decode` rc=0、`check_syscall_abi` 不漂。
4. **注入**：超时返回值错 / `linkat` 忽略 dirfd ⇒ 探针 FAIL；`cp`+md5 还原 ⇒ 回绿。
5. 不回归 M21 SE 基线（275 FS 与 libc 337）。

## 约束

只改 `components/gem5/patches/**` + `components/gem5/series`/`changelog.md`（按 gem5 组件流程）+ 本任务书；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：`epoll_*`/`timerfd`/`signalfd` 是否本期一并补（M21 未暴露需求），还是只补 `ppoll`/`pselect6`/`linkat` 三个真缺口——建议只补三个、其余登记待后续。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
