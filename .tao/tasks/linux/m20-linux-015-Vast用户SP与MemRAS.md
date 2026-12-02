# m20-linux-015: Vast 用户态 SP 下移 64 KiB 并设置 MemRAS/ra0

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

1. **SP 由内核最终设定**：exec 路径在 `arch/dadao/kernel/setup.c:start_thread(regs, pc, sp)` 写 `regs->rb[1]`；`fork` 子进程继承父帧。Vast 上改为：
   - `sp0 = sp`（内核/加载器给的初始栈指针，指向 `argc`，16 B 对齐）；
   - `regs->ra[0] = (sp0 - 8)`（`RACNT=0`、`MRPTR=sp0-8`，8 B 对齐；MemRAS 栈顶槽），并把 `sp0-8` 的 8 字节槽写 0（无效条目，供 `RACNT==0` 的 `ret` 判 `RASUF`）；
   - `regs->rb[1] = sp0 - 0x10000`（64 KiB）；
   - 新增常量（如 `DADAO_USER_MEMRAS_SIZE 0x10000UL`），注释写清“`[sp0-64K, sp0)` 是 MemRAS 区，栈从 `sp0-64K` 向下长”。
2. **映射**：确认 `setup_arg_pages`/ELF 的 stack VMA 覆盖 `[sp-64K, sp)`（当前 VMA 顶到 `STACK_TOP`，`sp <= STACK_TOP`，应已覆盖）；若 `sp` 低于 VMA 顶，需扩 VMA 或选择 `STACK_TOP` 为基准，**不得**让 MemRAS 落在未映射页。
3. **入口/出口**：用户 `ra0` 已在 `pt_regs.ra[0]`，trap 保存/恢复；内核入口仍 `ra0=0`（013/046），互不冲突。
4. **fork/exec**：fork 复制父 `pt_regs`（含 SP/ra0），exec 走 `start_thread` 重新设置；两者都符合“每个用户程序一套 MemRAS”。
5. **Tiny**：不按此改（`tests/arch` 不设 MemRAS 的既有澄清继续有效）；若代码无机器类型分支，写清“Linux 端口只服务 Vast；Tiny 的 Linux 不在本件范围”。

## 验收

- `start_thread` 设置后：新 exec 的用户 `SP = 原 sp - 0x10000`、`ra0.MRPTR = 原 sp - 8`（`RACNT=0`，槽 0）；`/proc/<pid>/stat`/`ptrace` 或探针可读到 frame 的 SP/ra0；
- **深度 >63 的用户调用链不触发 RASOF**，且 MemRAS 条目写入 `[sp0-64K, sp0)`，不覆盖 argv/env/stack 数据；深度回到 ≤63 时 RegRAS/MemRAS 弹栈正确；
- 注入：把 `ra0` 设 0（不启用 MemRAS）⇒ 深度 >63 用例 RASOF；把 SP 减 64K 去掉 ⇒ MemRAS 区与栈冲突/用例红；`cp`+md5 还原 ⇒ 绿；
- K0/K2/K5/K6、`check-linux-ra0`（若存在）、`check-linux-switch-last`、`check-modules`（本轮）不回归；
- 证据 `run.sh`；不改 spec/契约/引擎/RTL；若需改 `spec/Kaiwu` 的 MemRAS 区描述，先停「待裁定」。

## 约束

- 独立 worktree（分支 `m20-linux-015`，从 046 合并后的 master 起；linux 单写者）；不提交 git；私有 linux 源树 + `make_patch` 导出；`cp`+md5 还原；完成区 ≤30 行、无运行期路径。
- 号段 `ISS-m20-550`–`559`。
