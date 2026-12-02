# m20-qemu-008: linux-user 初始 SP 下移 64 KiB 与 MemRAS/ra0（Vast ABI）

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-spec-012`（ABI `DADAO-21 §3.5`，已写）；用户 2026-12-02 裁定
**可并行分片**：否（qemu 单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（qemu 私有树）

## 背景

新 ABI（`spec/DADAO-21 §3.5` / `contract-abi §2.4`）：`sp_top` = 初始栈顶（含栈随机化；ASLR 关闭时 `TASK_SIZE`）；顶端 64 KiB `[sp_top-0x10000, sp_top)` 为 MemRAS；`ra0`：`RACNT=0`、`MRPTR=sp_top-8`、`[63:54]=0`；`sp_top-8` 槽写 0（无效条目）；初始栈数据放在 MemRAS **之下**，`SP` 指向 argc；**不复制**初始向量；**MemRAS 随 `sp_top` 随机化移动**。

`linux-user/dadao/cpu_loop.c` 现在**单独 `target_mmap` 1 MiB** 并把 `MRPTR` 指到其顶端。 这与新 ABI 不一致。

## 目标

1. 删除单独的 1 MiB MemRAS 映射；改为：
   - 初始栈数据放在 `sp_top-0x10000` 之下；
   - `env->rb[1]` 保持 argc（数据已在 MemRAS 之下）；
   - `env->ra[0] = (env->ra[0] & 0x003F000000000000ULL) | (sp_top - 8)`；
   - 在 `sp_top-8` 写 0（big-endian 无效条目）；
   - 确认 `[sp_top-0x10000, sp_top)` 在 QEMU 的 guest stack 映射内（`setup_arg_pages` 等价路径）；若不在，扩 stack VMA 或按 ABI 显式映射，不得落未映射页。
2. exec/`PT_INTERP` 重定位路径（`elfload.c` 里 re-point `ra0` 的地方）同步新规则；删除不再需要的 `DADAO_MEMRAS_SIZE` 或改为 64 KiB 常量。
3. 测试：qemu-user 跑一个**深度 >63 的非递归调用链**（或互递归）程序：基线应正常完成、无 `RASOF`；用探针/内存检查确认 MemRAS 写在 `[sp_top-64K, sp_top)`，argv/env/stack 数据未被覆盖；`RACNT=0` 的 `ret` 仍得 `RASUF`。
4. 注入：把 `ra0` 改回 0（不启用 MemRAS）⇒ 深度 >63 用例 `RASOF` 红；把 MemRAS 固定回 `TASK_SIZE` 而不随 `sp_top`（ASLR 开启时与栈重叠）⇒ 用例红；`cp`+md5 还原 ⇒ 绿。

## 验收

- **栈随机化（ASLR）**：`sp_top` 随机化时 MemRAS 必须同步移动（`[sp_top-64K, sp_top)`），不是固定 `TASK_SIZE`；ASLR 开/关两种都跑深度 >63 用例，均不得 RASOF，且 MemRAS 不覆盖 argv/env。

- `tests/ee-user`/相关 qemu-user 必跑；深度 >63 用例基线绿、注入红；
- 现有 qemu-user 测试不回归（至少 `check-syscall-abi`、代表性用户态集）；
- 私有树单 commit（base+1）、`make_patch` 导出；不提交 git；证据 `run.sh`；完成区 ≤30 行。
- 不改 spec/契约；不改 gem5/linux/chipyard。

## 约束

独立 worktree（分支 `m20-qemu-008`）；私有 qemu 树；`cp`+md5 还原；禁 `pkill -f`，按进程组收尾；号段 `ISS-m20-560`–`569`。
