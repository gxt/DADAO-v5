# ADR-0065: 异常进入自动屏蔽当前模式中断掩码 + cfx 现场寄存器重排

**状态**：Accepted（2026-12-02，用户逐条确认 D1–D7）
**日期**：2026-12-02
**关联**：`ADR-0064`（D3 的 monitor mask `cg15 rc3` 与捕获组字段序由本 ADR 取代；其余仍有效）、`ADR-0061`（D5 mask 归属继续有效，位置改为 `cg15 rc2`）、`ISS-m20-110/112`（返回路径与帧）、`ISS-m20-302`（power cg6）
**规范落点**：`spec/DADAO-12 §1/§3.5/§3.6/§4.7/§5.2/§5.4`、`spec/DADAO-22`（版本同步）、`spec/Kaiwu`（寄存器名引用）、`.tao/contracts/contract-see.md`、`contract-syscall.md`、`contract-cfx-aliases.md`、`contracts/cfx-aliases.txt`、`idl/tools/idl_exec.py`

## Context

现行 `DADAO-12` 在同步/异步进入时**不改写**当前运行模式 monitor 的 async mask（§5.2 步 4/5、§5.4 明写“不因 `async_src_frame != 0` 拒绝进入，每次覆盖 `cg15`”）。后果：

1. 异步入口必须由软件在向量第一条用 `cfx2rd/or/cfx2rc` 抢着关 mask；在“跳到向量 → 关 mask”之间，另一个 pending 源可在下一条指令边界再次进入并覆盖 `cfx_hart cg15` 捕获。QEMU 里靠“一个 TB”掩盖，但这不是架构保证；RTL 按指令边界检查。
2. 入口/出口/捕获三组寄存器的字段顺序不一致：`cg4` 是 模式/CFX/**IP**/**mask**，`cg5` 是 模式/CFX/**IP**/**mask**，`cfx_hart cg15` 也是 IP/mask；软件每次都要记“IP 在前、mask 在后”。
3. `cfx_hart cg8` 缺“当前运行模式/当前 cfx”的只读视图；内核只能从入口记录或任务构造推断。
4. `Kaiwu` 用 `cg15 rc3` 这类**寄存器号**描述机型约定，寄存器一旦重排就全部失效；应改用寄存器名。

## Decision

### D1 进入即屏蔽（含 `trap`）

同步异常、`trap`、异步中断进入时，硬件在**跳向量之前**：

- 把**进入后运行模式 monitor 的 `cg15 rc2`**（`async_intr_mask`）**全置 1**；
- 把**进入前运行模式 monitor 的 mask** 保存进入口记录（`cg4 rc2` / `cg5 rc2` / `cfx_hart cg15 rc2`）；
- 软件保存完现场、确认可接受抢占后，再按策略写开部分源；
- `escape` 仍按出口目标模式恢复 mask；跨模式 continuation 由软件重写出口意图，不用保存的旧词覆盖目标行。

### D2 所有 cfx `cg4`

| rc | 字段 |
|----|------|
| 0 | prev run mode |
| 1 | prev cfx code |
| 2 | prev intr mask |
| 3 | excp cause ip |
| 4 | excp cause id |
| 5 | excp cause info |

`rc2`/`rc3` 互换；原“prev ip”显示名改为“excp cause ip”（regname 仍 `cfx_⟨cfxname⟩_excp_cause_ip`）。

### D3 所有 cfx `cg5`

| rc | 字段 |
|----|------|
| 0 | escape run mode |
| 1 | escape cfx code |
| 2 | escape intr mask |
| 3 | escape ip |

### D4 monitor 的 async mask 迁到 `cg15 rc2`

`cfx_umon`/`cfx_jmon`/`cfx_smon`/`cfx_hmon` 的 `async_intr_mask` 由 `cg15 rc3` 改为 **`cg15 rc2`**；`cg15 rc3` 保留、读 0。该项取代 `ADR-0064 D3` 中的 `cg15 rc3` 位置。

### D5 `cfx_hart cg8`（全 RO）

| rc | 字段 | 说明 |
|----|------|------|
| 0 | current run mode | 只读视图 |
| 1 | current cfx code | 只读视图 |
| 2 | **保留** | 读/写都 ⇒ `CFXREG`（用户 2026-12-02 订正） |
| 3 | hart id | 原 rc0 |
| 4 | cycle | 原 rc2 |
| 5 | insn | 原 rc3 |

不提供 `current intr mask` 寄存器；需要时先读 `current run mode`，再读对应 monitor 的 `cg15 rc2`。

### D6 `cfx_hart cg15`

| rc | 字段 |
|----|------|
| 0 | async prev run mode |
| 1 | async prev cfx code |
| 2 | async prev intr mask |
| 3 | async cause ip |
| 4 | async src frame |
| 5 | async src pending |
| 14 | async switch run mode（不变） |
| 15 | async excp vector（不变） |

原“async prev ip”显示名改为“async cause ip”（regname 仍 `cfx_hart_async_cause_ip`）。

### D7 版本与写法

- `DADAO-12`：0.8.1 → **0.8.2**（用户裁定）；
- `DADAO-22`（SBI）：同步 **0.8.2**（册头约定“与 SEE 版本号一致”，互锁组要求）；
- `Kaiwu`：0.4.7 → **0.4.8-rc**（内容改，未发布）；
- `Kaiwu` 及后续文档引用这些寄存器时**一律用寄存器名**，不再用 `cgX rcY` 的数字写法（寄存器号只保留在 DADAO-12 的寄存器表里）；
- `contract-see`/`contract-syscall`/`contract-cfx-aliases`/`cfx-aliases.txt`/IDL 按新布局重生成。

## Consequences

- 三个引擎（QEMU/gem5/chipyard）与 Linux 内核、`tests/arch`/`tests/inst` 全部要迁移；`excp_cause_ip` 相关引用 240 文件、`async_cause_ip` 38、`cfx_hart_cycle/insn/id` 49、`prev_intr_mask` 22（现场统计）。
- spec 任务先行；引擎、内核、测试分别立任务（用户 2026-12-02 裁定“拆成多个任务”）。
- 迁移期间旧布局的引擎/测试会红，必须按“spec 先、实现后”分批门控，不能拿半迁移状态跑 L2/L3。
