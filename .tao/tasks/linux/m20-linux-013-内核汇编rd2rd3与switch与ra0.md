# m20-linux-013: 内核汇编清理——rd2/rd3 退出内核、switch_to 汇编化、ra0 初始化与 RASOF 处理

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-012`（模型迁移；本件在其分支/合并之后开工，linux 单写者）
**可并行分片**：否（同一批入口/切换汇编）
**预估**：2–4 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（内核私有树 + qemu/gemv Vast）

## 用户裁定（2026-12-02）

1. **`rd2`/`rd3` 不应在内核中被使用**：把内核汇编里的这类使用清理掉（`rd2–rd3` 在 `contract-abi` §1.2 是 reserved：调试/测试保留、编译器不得分配）。
2. **`switch_to` 改为汇编实现**，用**参数寄存器**（`rb16`/`rb17`）承载 `prev`/`next`，返回值走 ABI 指针返回寄存器 `rb8`（`contract-abi` §4.4；`rd0` 是硬连零，不能用）。不再用 `thread_struct.last` 内存通道，也不再用 C 局部 `prev` 当返回值。
3. **内核在最开始的汇编就初始化 `ra0`，不使用 MemRAS**：内核上下文 `RACNT=0`、`MRPTR=0`；**若仍触发异常（RASOF/RASUF），`cfx_smon` 要做出相应处理**（识别、诊断、不能静默或写坏内存）。

## 现状（现场派生）

- `rd2`/`rd3` 在内核汇编中的出现（行数）：`trap.S` 93、`async_trap.S` 47、`include/asm/entry.h` 45、`k4_switch_asm.S` 37、`entry.S` 21、`head.S` 5；合计约 250 行。
- 入口 bootstrap 目前**依赖 cfx `cg7` scratch** 暂存 `rb3`/`rd2`/`rd3`（`entry.h` 注释与 `trap.S` 头注释；spec §2.2.5「进程上下文切换」第 4 步也要求保存/恢复 `cg7` 暂存寄存器）。本件要改掉“用 `rd2`/`rd3` 当 staged 寄存器”的形状，需要先设计替代的 staged 寄存器对（例如 `rd30`/`rb31`，其用户值先落到 `cg7` scratch），并证明用户 `rd2`/`rd3` 仍逐位往返。
- `switch_to` 现状：C `__switch_to()` 调 `dadao_switch_to_asm(prev_thread,next_thread)`，`return prev` 的 C 局部是坏的；已用 `thread_struct.last` 临时修（`m20-linux-012`），本件改为汇编返回值并删除该字段。
- `ra0` 现状：内核从未设置 `MRPTR`，`thread_struct.ras` 对新任务清零；trap 入口把用户 `ra0` 原样存入 `pt_regs.ra[0]`，**未把内核自己的 `ra0` 清零**。`RASOF`/`RASUF` cause 已定义（`trap.h` 1<<10/1<<11），`traps.c` 有名字表与用户异常分类；内核态 RASOF 的处理路径需核实并补齐。

## 目标

### A. `rd2`/`rd3` 退出内核汇编

1. 选一对**可 staged 的替代寄存器**（不得是 `rd2`/`rd3`；建议 `rd30`/`rb31`，其用户值在最早入口处先写 `cfx_* cg7` scratch，再作为 base/index 使用），重写 `entry.h` 的 save/restore、`trap.S`/`async_trap.S` 的 bootstrap、`entry.S` 的 switch、`head.S` 的 .bss 循环、`k4_switch_asm.S` 的自测 staging。
2. 保证用户 `rd2`/`rd3` 仍通过 `pt_regs.rd[2]/rd[3]` **逐位往返**（K5/M46 的寄存器快照检查必须过）；不得因为“内核不用”而丢失用户值。
3. 完成后 `grep -nE '\\brd[23]\\b' arch/dadao/kernel/*.S arch/dadao/include/asm/*.h` 为 **0**（若确有 spec 强制的用法，先停下写「待裁定」，不得自行改 spec/契约）。
4. 若替代方案需要改 `spec/DADAO-12 §2.2.5` 的 cg7 暂存语义，**先停**：版本号与规范语义由用户裁定。

### B. `switch_to` 汇编化

1. `__switch_to(prev,next)`：`rb16=prev`、`rb17=next`；保存/恢复 `sp/fp`、`rd32–rd63`、`rb32–rb63`、完整 RAS；**不写 `rd2`/`rd3`**。
2. 返回值：asm 在恢复 incoming 后把 **`prev` 任务指针**放进 `rb8`（指针返回寄存器），`ret` 回 C；C 侧 `last = __switch_to(prev,next)` 拿到本次换出的任务。
3. fresh task（`thread.ra != 0`）：asm 把 `prev` 放进 `rb16`（第一个地址参数）后跳到 `thread.ra`；`dadao_ret_from_fork(struct task_struct *prev)` 直接 `schedule_tail(prev)`。跳转基址用**非 rd2/rd3 的零基址寄存器**（如 `rb5`/`rb4`），不得用 `rb0`（它是 IP，不是零）。
4. 删除 `thread_struct.last` 与 `dadao_current_after_switch()`；`__switch_to` 的 C 半只保留 `dadao_user_stack_top`/`irq_flags` 的 bookkeeping（或按需挪进 asm，但不得再引入 C 局部返回值）。
5. 证明：K6 启动不再出现 `local_prev != outgoing`；K5/K6/K0/K2 全绿。
6. **补门控覆盖（linux-012 复核缺口）**：`m20-linux-012` 的注入②（把 `last` 改回旧形态）在现有 `run.sh --kernel` 内**不可达**——唯一断言 S2 在 `k4_switch_probe.py`，未接任何 `check-*`。本件必须把“切换后 `last == 本次 outgoing`”做成**可达 FAIL** 的断言（把 `k4_switch_probe.py` 的 S2 或等价探针接进 `check-linux-k4`/`check_k6`），并注入旧形态证明红、还原回绿。
7. **顺带收 ⑤**：`k5_signal_probe.py` 新增的两条静态断言（无 `trap cfx_smon` 下沉、返回走 `escape cfx_umon`）纳入 `check_k5` 的 `GROUPS`（或等价门控），否则它们只在独立运行时可达。④ 两个 m18 async 探针在删打印后行计数恒 0：接入门控或删掉死探针，二选一并说明。

### C. `ra0` 初始化、禁用 MemRAS、RASOF 处理

1. **最早汇编初始化**：内核启动的最早汇编（`head.S` `_start`）显式 `ra0 = 0`；每次 trap/async 入口在**保存用户 `ra0` 到帧之后**，把内核上下文的 `ra0` 置 0（`RACNT=0`、`MRPTR=0`），出口从帧恢复用户 `ra0`。内核永不使用 MemRAS。
2. **RASOF/RASUF 处理**：确认 supv 下的 RASOF 同步异常进入 `cfx_smon`；在 `traps.c` 里给出明确诊断（cause/cause_ip/当前深度），不得静默返回或写坏内存。若是内核 bug 导致的深度超限，按 panic 处理（给出可定位信息）。
3. **回归用例**：用户态用 `rd2ra` 设置 `MRPTR != 0`（指向自己的缓冲区），再触发一次深内核调用；证明内核不会向用户缓冲区写 RAS 条目；另造一个内核深度 >63 的注入用例，证明进入 `cfx_smon` 且诊断正确。
4. 与 `ISS-m20-513` 对齐，完成后关闭或注明剩余。

## 验收

- `grep` 证据：`rd2`/`rd3` 在内核汇编 0 处（豁免须写明并给 spec 依据）；
- `switch_to` 汇编返回值：K6 启动 mismatch 0；新任务 `ret_from_fork(prev)` 正确；删除 `thread_struct.last` 后 K0/K2/K5/K6 全绿；
- `last` 门控：旧形态注入（`schedule_tail(current)`/`return prev`）⇒ 门控红；还原 ⇒ 绿；
- ⑤ 两条静态断言纳入 `check_k5` 组；④ m18 async 探针接门控或删除；
- `ra0`: 启动/入口清零、出口恢复；用户 `MRPTR != 0` 不进内核；RASOF 用例进入 `cfx_smon` 有诊断；
- `check-linux-k0/k2/k5/k6`、`check-modules`；注入（回退 `ra0` 清零 / 回退 `rb8` 返回）各红，`cp`+md5 还原回绿；
- 证据 `run.sh`；不改 spec/契约/引擎/RTL；若要改 spec 语义/版本，先停「待裁定」。

## 约束

- 独立 worktree（分支 `m20-linux-013`，从 `m20-linux-012` 合并后的 master 起）；不提交 git；私有 linux 源树；还原 `cp`+md5；完成区 ≤30 行、无运行期路径。
- 号段 `ISS-m20-520`–`529`。
