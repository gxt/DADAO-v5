# m24-toolchain-005: 线程栈最小尺寸 MemRAS 与可用栈口径

**模块**：toolchain
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-toolchain-004`；同组件串行）
**可并行分片**：否（musl 补丁与 ABI 规范联动）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-19 裁定（线程栈最小尺寸）：**musl 中的线程栈应保证 MemRAS 的 64 KiB 和正常需要的栈，且可用栈不应低于 64 KiB（即普通页大小）**。

当前 `m24-toolchain-004` 的实现问题：
- `include/limits.h`: `PTHREAD_MEMRAS_SIZE=0x10000`，`PTHREAD_STACK_MIN = PTHREAD_MEMRAS_SIZE + 2048 = 67584`；把「自定义栈总区域（含 MemRAS）」的下限当成了 `PTHREAD_STACK_MIN`。
- `pthread_create` 默认/带 guard 分配路径在 `attr._a_stacksize` 之外另加 `meta+guard+stacksize+memras`，因此要求 `attr._a_stacksize >= PTHREAD_STACK_MIN` 会把最小**可用栈**抬成 67584；而 `pthread_attr_setstack` 自定义区域（含 MemRAS）要求 67584 只剩 2048 可用栈；语义混乱且可用栈偏小。
- 用户要求明确拆分并上调最小可用栈：`PTHREAD_MEMRAS_SIZE = 0x10000`（顶部 MemRAS 固定 64 KiB，不属可用栈）；`PTHREAD_STACK_MIN = 0x10000`（最小**可用**栈 = 64 KiB，普通页大小）；`pthread_attr_setstack(addr,size)` 自定义整块区域（含 MemRAS）下限 = `PTHREAD_MEMRAS_SIZE + PTHREAD_STACK_MIN = 0x20000`（128 KiB）且 16B 对齐；`sysconf(_SC_THREAD_STACK_MIN)` 返回 64 KiB；默认线程栈分配仍为 `attr._a_stacksize` 可用栈 + 64 KiB MemRAS（默认值不变）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh musl m24-toolchain-005` 私有源/构建（不写共享源/构建/安装根），先复现当前语义混乱（setstack/stacksize 最小值与 67584 一致导致语义不分裂）。
2. 修改 musl 补丁（同一批补丁内编辑，`series` 保持 34）：
   - `toolchain/musl/patches/include/limits.h.patch`：`PTHREAD_MEMRAS_SIZE 0x10000`，`PTHREAD_STACK_MIN 0x10000`（分开注释/语义，不写成 MEMRAS+2048）；
   - `toolchain/musl/patches/src/conf/sysconf.c.patch`：返回值/分支随 `PTHREAD_STACK_MIN=65536` 保持正确（无 short 截断）；
   - `toolchain/musl/patches/src/thread/pthread_create.c.patch`：自定义栈路径检查 `attr._a_stacksize >= PTHREAD_MEMRAS_SIZE + PTHREAD_STACK_MIN`；默认/guard 分配路径保持 `attr._a_stacksize` 为可用栈（不重复限制错），总映射加 64 KiB MemRAS；`stack_limit = sp_top - size` 语义正确；
   - `toolchain/musl/patches/src/thread/pthread_attr_setstack.c.patch`：校验 `size >= PTHREAD_MEMRAS_SIZE + PTHREAD_STACK_MIN`、16B 对齐（保留溢出检查安全）；
   - 核对 `pthread_attr_setstacksize.c`（若上游以 `PTHREAD_STACK_MIN` 校验则自动为 64 KiB 可用栈；如需补丁则最小修改并披露）。
   用 `make_patch.py` 重导出补丁（禁手改），更新 `toolchain/musl/changelog.md`。
3. 同步 ABI 规范（用户裁定授权，不升版本号）：更新 `sdd/spec/DADAO-21-ABI-应用程序二进制接口.md` 线程栈/MemRAS 节与 `sdd/contracts/contract-abi.md` §6.2/相关线程栈条款：线程栈顶 64 KiB 为 MemRAS；可用栈最小 64 KiB（普通页大小）；`pthread_attr_setstack` 自定义区域为整块栈（含 MemRAS）至少 128 KiB 且 16B 对齐；`PTHREAD_STACK_MIN` 为最小可用栈 64 KiB；同步 `sdd/spec/.manifests.toml` sha256（如 DADAO-21 属锁文件）；不改其它语义/版本号。
4. 更新/补测试与探针（`toolchain/tests/unit/toolchain/**` 或 `m24-toolchain-004` 用的探针）：`stack_min=65536`、`memras_macro=65536`、`sysconf=65536`；setstacksize 65535→EINVAL/65536 OK；setstack 总 131071→EINVAL/131072 OK、错位/低于 64KiB 可用栈 EINVAL；默认/自定义栈布局、MemRAS 64KiB、O0/O2、libc-test pthread 代表、`m18_pthread_probe` 回归；先红后绿 + 至少 2 路注入（旧的 67584/2048；setstack 未加 MEMRAS）→红→`cp`+md5 还原重建回绿。
5. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`check-spec-drift`/`check-contract-spec-facts`/`check-spec-numbering`/`make check`（并发/未重建基线红逐行归因）。
6. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务；勿用裸 flock 包 make。

## 验收标准

1. musl 宏/校验语义按用户裁定：MemRAS 64 KiB、可用栈最小 64 KiB、自定义栈总区域最小 128 KiB + 16B 对齐、sysconf=64 KiB；测试/探针真实通过。
2. ABI 规范/契约文字同步一致、版本未升、清单 sha256 正确；补丁非手改、`series` 34 不变；注入红→还原回绿；证据脚本与门控合规。

## 约束

- 允许改：`toolchain/musl/patches/**`（私有树导出）、`toolchain/musl/changelog.md`、`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/contracts/contract-abi.md`、`sdd/spec/.manifests.toml`、`toolchain/tests/unit/toolchain/**`（必要测试）、本任务书；不改其它 spec/组件/版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
