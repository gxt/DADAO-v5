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

新 ABI（`spec/DADAO-21 §3.5` / `contract-abi §2.4`）：用户 VA 顶 `TASK_SIZE`；顶端 64 KiB `[TASK_SIZE-0x10000, TASK_SIZE)` 为 MemRAS；`ra0`：`RACNT=0`、`MRPTR=TASK_SIZE-8`、`[63:54]=0`；`TASK_SIZE-8` 槽写 0（无效条目）；初始栈数据（argc/argv/envp/auxv/字符串）放在 MemRAS **之下**，`SP` 指向 argc；**不复制**初始向量。

`linux-user/dadao/cpu_loop.c` 现在**单独 `target_mmap` 1 MiB** 并把 `MRPTR` 指到其顶端。 这与新 ABI 不一致。

## 目标

1. 删除单独的 1 MiB MemRAS 映射；改为：
   - 初始栈数据放在 `TASK_SIZE-0x10000` 之下；
   - `env->rb[1]` 保持 argc（数据已在 MemRAS 之下）；
   - `env->ra[0] = (env->ra[0] & 0x003F000000000000ULL) | (TASK_SIZE - 8)`；
   - 在 `TASK_SIZE-8` 写 0（big-endian 无效条目）；
   - 确认 `[TASK_SIZE-0x10000, TASK_SIZE)` 在 QEMU 的 guest stack 映射内（`setup_arg_pages` 等价路径）；若不在，扩 stack VMA 或按 ABI 显式映射，不得落未映射页。
2. exec/`PT_INTERP` 重定位路径（`elfload.c` 里 re-point `ra0` 的地方）同步新规则；删除不再需要的 `DADAO_MEMRAS_SIZE` 或改为 64 KiB 常量。
3. 测试：qemu-user 跑一个**深度 >63 的非递归调用链**（或互递归）程序：基线应正常完成、无 `RASOF`；用探针/内存检查确认 MemRAS 写在 `[TASK_SIZE-64K, TASK_SIZE)`，argv/env/stack 数据未被覆盖；`RACNT=0` 的 `ret` 仍得 `RASUF`。
4. 注入：把 `ra0` 改回 0（不启用 MemRAS）⇒ 深度 >63 用例 `RASOF` 红；把初始栈顶放回 `TASK_SIZE`（与顶端 64K MemRAS 重叠）⇒ 用例红；`cp`+md5 还原 ⇒ 绿。

## 验收

- **stack protector**：用 `-fstack-protector-strong` 重编深度 >63 用例，仍须保留顶端 64 KiB MemRAS、栈数据在其下、用例不 RASOF。

- `tests/ee-user`/相关 qemu-user 必跑；深度 >63 用例基线绿、注入红；
- 现有 qemu-user 测试不回归（至少 `check-syscall-abi`、代表性用户态集）；
- 私有树单 commit（base+1）、`make_patch` 导出；不提交 git；证据 `run.sh`；完成区 ≤30 行。
- 不改 spec/契约；不改 gem5/linux/chipyard。

## 约束

独立 worktree（分支 `m20-qemu-008`）；私有 qemu 树；`cp`+md5 还原；禁 `pkill -f`，按进程组收尾；号段 `ISS-m20-560`–`569`。
