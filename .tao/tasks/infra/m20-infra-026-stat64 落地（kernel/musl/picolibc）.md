# m20-infra-026: stat64 落地（kernel/musl/picolibc）

**模块**：infra
**项目里程碑**：M20
**依赖**：m20-spec-013（0.9.5 语义先落）
**可并行分片**：否（跨 kernel/musl/picolibc 三组件，共享 sysroot 与源树）
**预估**：1–1.5 天（参照 `m20-infra-024` 同类跨组件 ABI 对齐的派单→合入实测）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m20-spec-013`（0.9.5）已把 `struct stat` 家族 64 位（`nlink_t`/`blksize_t`/`blkcnt_t`/`ino_t`/`dev_t`/`off_t` = 64 位，三家 LP64 一致）落成 spec/契约口径。本任务在三处 ABI 真源实现该口径，使 `sizeof(struct stat)` 与字段偏移在 kernel / musl / picolibc 三方一致，并让 `stat`/`fstat`/`lstat` 用例在 qemu-system / qemu-user 通过。

> 前置参考：`m20-infra-025`（ABI 类型宽度审计）的 stat 家族盘点结论供参照；本任务按 0.9.5 口径直接落地，不依赖其完成状态。

## 范围（逐个组件）

1. **kernel UAPI**：`arch/dadao` 的 `stat` 族 64 位——必要时新增 `arch/dadao/include/uapi/asm/stat.h` 覆盖 asm-generic（专用 `struct stat` 或 `__ARCH_WANT_STAT64`），字段宽度/偏移以内核 asm-generic 64 位布局为基准（三家 LP64 一致）。
2. **musl**：`arch/dadao/bits/stat.h` 对齐 64 位布局（`struct stat`/`stat64` 字段偏移、`dev_t`/`ino_t`/`off_t`/`blksize_t`/`blkcnt_t`/`nlink_t` 宽度）。
3. **picolibc**：`struct stat` 对齐 64 位布局（`machine/_types.h` / `sys/stat.h` 的 stat 结构字段宽度/偏移）。
4. **门控/测试**：`check-config-pins` / ABI 一致性测试（三组件 `sizeof(struct stat)` + 字段偏移比对）。
5. **重建**：可能需要重建工具链/sysroot（musl/picolibc 与内核 UAPI 头变更 ⇒ 私有 build，禁写共享源/共享安装根）。

## 验收

1. 三组件 `sizeof(struct stat)` 与各字段偏移一致，给出现场数字（`sizeof`/`offsetof` 输出）。
2. `stat` / `fstat` / `lstat` 用例在 qemu-system 与 qemu-user 均 PASS（贴真实 rc）。
3. **注入可达 FAIL**：任一侧回退 32 位（如 `off_t` 改 32 位）⇒ 对应用例红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
4. 不改 `spec/`/契约（0.9.5 口径已由 `m20-spec-013` 锁定）。

## 约束

- 私有树 / 私有 build：`tools/infra/private_source.sh <c> <task-id>` + 私有 build；不写共享源树 / 共享安装根；不提交 git。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期具体路径。
- 号段 `ISS-m20-680`–`689`。
- 独立 worktree（分支 `m20-infra-026`）。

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
