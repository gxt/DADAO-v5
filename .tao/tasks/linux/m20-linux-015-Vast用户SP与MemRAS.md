# m20-linux-015: Vast 用户栈顶端 64 KiB MemRAS 与 ra0

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-testcases-046`（同一 linux 私有树/入口汇编，串行）；用户 2026-12-02 裁定
**可并行分片**：否
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（内核私有树 + qemu Vast）

## 用户裁定（2026-12-02）

> 用户态的 sp 应该是内核设置的吧？把 sp 的地址下移 64 KiB，留出来的空间给 MemRAS，并且在设置用户态 sp 的同时，设置用户态的 ra0；Kaiwu-vast 的所有用户态程序按此来做。

`discussing.md` N49 原为「待裁」，本件即该裁定的实现；只覆盖 **Kaiwu-Vast 的 Linux 用户态程序**，不改 Tiny/`tests/arch` 的“不设 MemRAS”口径。

## 设计

1. **SP/栈数据**：用户 VA 顶 `TASK_SIZE`；初始栈数据（argc/argv/envp/auxv/字符串）放在 `TASK_SIZE - 0x10000` **之下**（最高地址 ≤ `TASK_SIZE-0x10000`），`SP` 指向 `argc`；`setup_arg_pages`/`STACK_TOP` 需保证不把数据放进顶端 64 KiB。**不复制**初始向量。
2. **MemRAS**：`[TASK_SIZE-0x10000, TASK_SIZE)`，可读写；由专用 VMA 映射或由 stack VMA 覆盖（顶端 64 KiB 必须 mapped 且不与栈数据重叠）。
3. **ra0**：`start_thread` 设 `regs->ra[0] = TASK_SIZE - 8`（`RACNT=0`、`MRPTR=TASK_SIZE-8`、`[63:54]=0`）；`TASK_SIZE-8` 槽写 0（无效条目，供 `RACNT==0` 的 `ret` 判 `RASUF`）；`regs->rb[1]` 保持传入的 `sp`（argc）。
4. **fork/exec**：fork 继承父帧；exec 由 `start_thread` 重设；入口保存用户 `ra0`、清内核 `ra0`、出口恢复（013/046 已有）。
5. **Tiny**：不按此改（`tests/arch` 不设 MemRAS 的既有口径不变）；Linux 端口只服务 Vast。
6. **模拟器**：qemu-008/gem5-014 按同一布局改（栈数据在 `TASK_SIZE-64K` 以下，顶端 64K MemRAS，`MRPTR=TASK_SIZE-8`），不复制向量。

## 验收

- **stack protector**：用 `-fstack-protector-strong` 重编深度 >63 用例，仍须保留顶端 64 KiB MemRAS、栈数据在其下、用例不 RASOF。

- `start_thread` 设置后：新 exec 的用户 `SP` 指向 argc（数据 ≤ `TASK_SIZE-0x10000`）、`ra0.MRPTR = TASK_SIZE-8`（`RACNT=0`，槽 0）；`/proc/<pid>/stat`/`ptrace` 或探针可读到 frame 的 SP/ra0；
- **深度 >63 的用户调用链不触发 RASOF**，且 MemRAS 条目写入 `[TASK_SIZE-64K, TASK_SIZE)`，不覆盖 argv/env/stack 数据；深度回到 ≤63 时 RegRAS/MemRAS 弹栈正确；
- 注入：把 `ra0` 设 0（不启用 MemRAS）⇒ 深度 >63 用例 RASOF；把初始栈顶放回 `TASK_SIZE`（与顶端 64K MemRAS 重叠）⇒ 用例红；`cp`+md5 还原 ⇒ 绿；
- K0/K2/K5/K6、`check-linux-ra0`（若存在）、`check-linux-switch-last`、`check-modules`（本轮）不回归；
- 证据 `run.sh`；不改 spec/契约/引擎/RTL；若需改 `spec/Kaiwu` 的 MemRAS 区描述，先停「待裁定」。

## 约束

- 独立 worktree（分支 `m20-linux-015`，从 046 合并后的 master 起；linux 单写者）；不提交 git；私有 linux 源树 + `make_patch` 导出；`cp`+md5 还原；完成区 ≤30 行、无运行期路径。
- 号段 `ISS-m20-550`–`559`。
