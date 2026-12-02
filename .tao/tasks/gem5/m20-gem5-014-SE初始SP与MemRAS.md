# m20-gem5-014: SE 初始 SP 下移 64 KiB 与 MemRAS/ra0（Vast ABI）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-spec-012`（ABI `DADAO-21 §3.5`，已写）；用户 2026-12-02 裁定
**可并行分片**：否（gem5 单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（gem5 私有树）

## 背景

新 ABI（`spec/DADAO-21 §3.5` / `contract-abi §2.4`）：`sp_top` = 初始栈顶（含栈随机化；ASLR 关闭时 `TASK_SIZE`）；顶端 64 KiB `[sp_top-0x10000, sp_top)` 为 MemRAS；`ra0`：`RACNT=0`、`MRPTR=sp_top-8`、`[63:54]=0`；`sp_top-8` 槽写 0（无效条目）；初始栈数据放在 MemRAS **之下**，`SP` 指向 argc；**不复制**初始向量；**MemRAS 随 `sp_top` 随机化移动**。

`src/arch/dadao/process.cc` 现在单独映射 1 MiB `MemRasBase` 并把 `ra0` 指到其顶端。 这与新 ABI 不一致。

## 目标

1. 删除/替换单独的 `MemRasBase`/`MemRasSize` 映射；按 SE 的 stack 布局：
   - 始终 `sp_top` 顶端 64 KiB 为 MemRAS；
   - `ctx.rb[1]` 保持 argc（数据在 MemRAS 之下）；
   - `ctx.ra[0] = (ctx.ra[0] & 0x003F000000000000ULL) | (sp0 - 8)`；
   - 在 `sp_top-8` 写 0（无效条目）；
   - `[sp_top-0x10000, sp_top)` 由 stack VMA 覆盖（确认/扩映射）。
2. SE workload / process 初始化（含 exec/重新加载）同步；删除不再需要的 `MemRasBase` 常量或改为 64 KiB。
3. 测试：gem5-se 跑一个**深度 >63 的非递归调用链**（或互递归）程序：基线正常、无 `RASOF`；探针确认 MemRAS 写区在 `[sp_top-64K, sp_top)`、argv/env/stack 未被覆盖；`RACNT=0` 的 `ret` 仍得 `RASUF`。
4. 注入：`ra0` 改回 0 ⇒ 深度 >63 用例 `RASOF` 红；去掉 SP 下移 ⇒ 冲突/用例红；`cp`+md5 还原 ⇒ 绿。

## 验收

- **栈随机化（ASLR）**：`sp_top` 随机化时 MemRAS 必须同步移动（`[sp_top-64K, sp_top)`），不是固定 `TASK_SIZE`；ASLR 开/关两种都跑深度 >63 用例，均不得 RASOF，且 MemRAS 不覆盖 argv/env。

- gem5-se 代表性用户态集/深度 >63 用例基线绿、注入红；现有 SE 测试不回归；
- 私有树单 commit（base+1）、`make_patch` 导出；不提交 git；证据 `run.sh`；完成区 ≤30 行。
- 不改 spec/契约；不改 qemu/linux/chipyard。

## 约束

独立 worktree（分支 `m20-gem5-014`）；私有 gem5 树；`cp`+md5 还原；禁 `pkill -f`，按进程组收尾；号段 `ISS-m20-570`–`579`。
