# ADR-0066: 内核运行模型——umon 主体、smon 仅 S-mode 异常、hart 上下半部

**状态**：Accepted（2026-12-02，用户逐条确认：smon 只处理 S-mode 异常；其他 cfx 入口须用户同意；异步下半部 escape `cfx_hart` 进 `cfx_umon`）
**日期**：2026-12-02
**关联**：`ADR-0065`（进入屏蔽与寄存器布局）、`m20-linux-008`（110/112/139 分析）、`m20-linux-011`（111 页故障风暴）、`m20-linux-012`（本模型的内核实现）
**规范/文档落点**：内核 `arch/dadao/kernel/{trap.S,async_trap.S,traps.c,process.c,entry_common.c,irq.c}`；`spec/DADAO-12 §5` 可加“低权限返回用 escape、不用 trap”的设计注记（不改变硬件语义）

## Context

此前内核把大部分功能放在 `cfx_smon`：用户非 trap 异常经 `trap cfx_smon, FROM_USER` 下沉，内核在 smon 里跑；用户返回用 `trap cfx_umon`（写共享 supv 向量），异步用户路径先 escape 到 supv continuation 再 `dadao_enter_user()`。这带来：

- `inner_cfx_code` per-hart 不保存 ⇒ `escape cfx_umon` 目标错（110）；
- `cg5` 单帧、`cg2 rc15` 共享向量 ⇒ 任务串帧/错 PC（139）；
- 为绕开两者堆出的闭窗发布/静态帧补丁，复杂且易回归。

用户 2026-12-02 明确设计初衷：**内核主体在 `cfx_umon`，`cfx_smon` 只处理 S-mode 异常；异步下半部 escape `cfx_hart` 进 `cfx_umon` 处理。**

## Decision

### D1 内核主体在 `cfx_umon`

- 用户 `trap cfx_umon`/同步异常进入 umon（supv）；syscall、用户缺页、非法指令等**大部分内核工作都在 umon 执行**。
- **正常返回用户用 `escape cfx_umon`**（`cg5 rc0=user`、`rc1=cfx_umon`、`rc2=mask`、`rc3=ip`）；`escape` 恢复目标模式 mask，不存在“用户态无法开中断”。
- **`trap cfx_umon` 不作为降权返回手段**；它只用于“从更高权限进入 umon”的入口。

### D2 `cfx_smon` 只处理 S-mode 异常；supv 下的嵌套分流

- 内核在 supv 执行时发生的 **S-mode 异常（页故障等内核 fault）进入 `cfx_smon`**；处理完 `escape cfx_smon` 回到进入前的 cfx（通常是 umon，也可能是 hart 的 supv continuation）。
- **supv 下的异步中断仍进入 `cfx_hart`**（与当前 cfx 无关），按 D4 的上下半部处理。
- 用户异常**不再**经 `trap cfx_smon, FROM_USER` 下沉；用户异常全部在 umon 里处理。
- smon 不承担日常 syscall/用户缺页等主体功能；其代码保持最小。
- **smon 不开启异步中断**：`cfx_smon cg15 rc2` 保持全 1（不打开任何源），避免在 smon 内引入异步嵌套；supv 期间的异步保持 pending，回到用户后由 umon 的 user mask 放行。

### D3 入口保存、出口恢复

- 每次从用户进入 `cfx_umon` 或 `cfx_hart`，入口先保存任务现场（`pt_regs`/任务帧；必要时保存 cg5 意图）。
- 出口恢复现场后再 `escape`；不依赖硬件 `cg5` 单帧跨任务保持。
- 任务切换时，各任务帧在内核栈/`task_struct`，不是静态全局或共享硬件帧。

### D4 异步中断的上下半部

- **上半部在 `cfx_hart`**：冻结捕获、保存必要现场、决定是否需要下半部/调度；不做长工作、不睡眠。
- **`cfx_hart` 的出口恒为 `escape cfx_hart`**，只调整 `cg5` 的目标/IP；不得用其它方式离开 hart。
- **不需要下半部/不切换进程**：`escape cfx_hart` 直接回到被中断点（`cg5 rc3` 已提交指令之后）。
- **需要下半部/要切换进程**：
  1. 保存 hart 现场；改写 `cfx_hart cg5`：目标 `cfx_umon`、模式 supv、`ip`=umon continuation、`mask`=目标 supv 模式需要的 mask（smon 行保持全 1）；
  2. `escape cfx_hart` 到 umon（仍是 hart 的 escape）；
  3. 在 umon 里跑下半部（softirq/tasklet/workqueue 等）与调度；
  4. 最后 `escape cfx_umon` 回到用户任务。
- 下半部不得留在 hart 里执行；上下半部之间必须保存/恢复上下文。

### D5 mask 语义

- 硬件进入按 ADR-0065 把“进入后模式 monitor”的 `cg15 rc2` 置全 1；**`escape` 用 `cg5 rc2` 恢复目标模式 mask**。
- 用户返回只走 `escape cfx_umon`，mask 自动恢复；不需要 `trap` 进用户。
- 软件在保存现场后、确认可抢占时再按策略打开源；`cg4 rc2`/`cg5 rc2` 提供进入前快照。
- **smon 的 `cg15 rc2` 保持全 1**：supv 期间不接收异步；异步只在用户模式由 umon 的 user mask 放行，回用户时由 `escape cfx_umon` 恢复。

### D6 其他 cfx 入口须用户同意

- 除 `cfx_umon`（用户入口/内核主体）、`cfx_smon`（S-mode 异常）、`cfx_hart`（异步上下半部）外，**进入任何其他 cfx（hmon/jmon/pmem/cache/...）或新增内核功能必须经用户逐项同意**。
- 本 ADR 不授权新增 hmon/其他 cfx 调用。

## Consequences

- `m20-linux-008` 的旧布局补丁**不合入**；其 110/112/139 分析与三臂证据移交 `m20-linux-012`。
- `m20-linux-012` 按 D1–D6 重写入口/出口/异步上下半部；同时迁移 ADR-0065 的寄存器位置。
- `m20-linux-011`（111 页故障风暴）在本模型上继续定位。
- `si_addr`/信号映射（008 已修）保留。
- spec 不需要改硬件语义；可在 `DADAO-12 §5` 加一句“低权限返回用 escape，不用 trap”的设计注记。
