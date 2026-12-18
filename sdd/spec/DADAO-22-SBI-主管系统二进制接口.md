# SBI（主管系统二进制接口）

> **版本：0.8.5-rc**（与 SEE 版本号一致，同步更新）

SBI 定义不同核芯功能扩展之间的功能调用。大部分功能调用在同一运行模式（主管模式）进行，仅少数需要访问特权硬件资源的服务才会提升到 H-mode 执行。

`trap cfxha, immu18` 中 cfxha 即为服务提供者，immu18 为功能编号。每个核芯功能扩展独立提供一组功能，按照实际需求进行调用。

## 1. 调用约定

**发起与返回**：调用方执行 `trap cfxha, immu18` 陷入目标核芯功能扩展；被调方执行 `escape cfxha` 返回（`cfxha` 必须是当前 cfx），返回地址取 `cfx_⟨cfxname⟩_excp_escape_ip`（进入时硬件填为 `trap` 指令地址）。需返回 `trap` 下一条指令时，被调方在 `escape` 前把该寄存器写为 `cfx_⟨cfxname⟩_excp_cause_ip + 4`；需重试时保持其进入值。本节及后续示例中的 `escape cfxha` 均假定已按本约定设置该寄存器（示例省略该前置写入）。

**参数传递**：与 ABI 传参规范一致（参见 ABI）。

**返回值 bank**：标量、页号、计数、掩码用 `rd8`；绝对地址用 `rb8`。

**错误码**：

| 值 | 名称 | 含义 |
|----|------|------|
| 0 | SBI_SUCCESS | 成功 |
| -1 | SBI_ERR_FAILED | 通用失败 |
| -2 | SBI_ERR_NOT_SUPPORTED | 功能不支持 |
| -3 | SBI_ERR_INVALID_PARAM | 参数无效 |
| -4 | SBI_ERR_NO_DEVICE | 设备不可用 |
| -5 | SBI_ERR_BUSY | 资源忙，可重试 |

**嵌套调用**：

硬件隔离每个核芯功能扩展的同步异常现场寄存器（cg4），因此调用不同核芯功能扩展（A→B→C）时无需额外保存——各核芯功能扩展的 `excp_prev_*` 和 `excp_cause_*` 独立不受影响。

仅在同一核芯功能扩展递归调用（如 B→B）时需要处理：进入 B 时应先将自身的 cg4 现场保存至暂存寄存器（cg7），返回前恢复。

调用方的参数寄存器（rd16-rd31、rb16-rb31、rf16-rf31）为临时寄存器，被嵌套调用可能修改。被调方如需在嵌套调用中保留这些值，应自行保存至栈或暂存寄存器（cg7）。

**被调方运行模式**：陷入后的实际运行模式由固件预先配置的 `cfx_⟨cfxname⟩_<mode>_switch_run_mode` 寄存器决定。

## 2. 用户态异常处理（umon / jmon）

umon（cfx0）为 user 模式的异常入口，处理用户态系统调用。系统调用遵循 ABI 约定的双层模型：`immu18` 为硬件事务编号（指令编码层），`rd15` 为软件系统调用号（功能分发层），参数和返回值与 ABI 传参规范一致（参见 ABI）。

| immu18 | 名称 | 入参 | 出参 | 说明 |
|--------|------|------|------|------|
| 0 | SBI_UMON_SYSCALL | rd15 = nr | rd8 = result | 用户态系统调用分发 |
| 1 | SBI_UMON_GET_VERSION | — | rd8 = version | 返回 umon 版本号：当前 0.7.2 = `0x00070002`（`(major<<32)\|(minor<<16)\|patch`） |

jmon（cfx1）为 jail 模式的异常入口，处理受限用户态系统调用。jmon 与 umon 为独立上下文，immu18 各自编号互不冲突。

| immu18 | 名称 | 入参 | 出参 | 说明 |
|--------|------|------|------|------|
| 0 | SBI_JMON_SYSCALL | rd15 = nr | rd8 = result | 受限用户态系统调用分发 |
| 1 | SBI_JMON_GET_VERSION | — | rd8 = version | 返回 jmon 版本号：当前 0.7.2 = `0x00070002` |

## 3. 系统信息（smon）

cfx_smon 提供 SBI 版本查询和核芯功能扩展探测。

| immu18 | 名称 | 入参 | 出参 | 说明 |
|--------|------|------|------|------|
| 0 | SBI_SMON_GET_VERSION | — | rd8 = version | 返回 SBI 版本号：`(major<<32)\|(minor<<16)\|patch`，当前 0.7.2 = `0x00070002` |
| 1 | SBI_SMON_PROBE_CFX | rd16 = cfx | rd8 = func_map | 探测 cfx 支持的 SBI 功能位图（bit i = 1 表示 func i 可用）。若 cfx 硬件不存在则触发 CFXREG 异常；rd8=0 表示 cfx 存在但未实现任何 SBI 功能。实现上通过读取 `cfx_*_cfx_id` 寄存器验证存在性 |

### 3.1 初始化

```simrisc
@@ 设置 cfx_smon 的 supv 异常向量
set.rd   rd2, cfx_smon_supv_excp_handler
cfx2rc  cfx_smon_supv_excp_vector, rd2

@@ 允许 cfx_smon 从 supv 触发
cfx2rd  cfx_smon_supv_cfxtrap, rd2
set.rd   rd3, ~(1<<2)
and.o   rd2, rd2, rd3
cfx2rc  cfx_smon_supv_cfxtrap, rd2
```

异常入口处理：

```simrisc
cfx_smon_supv_excp_handler:
    cfx2rd  cfx_smon_excp_cause_id, rd2
    set.rd   rd3, 1                                 @@ CFXTRAP (1<<0)
    br.ne {rd2, rd3}?, [rb0, cfx_smon_unknown]

    cfx2rd  cfx_smon_excp_cause_info, rd2
    set.rd   rd3, 0x3FFFF
    and.o   rd2, rd2, rd3
    set.rd   rd3, 0
    br.eq {rd2, rd3}?, [rb0, cfx_smon_get_version] @@ func 0
    set.rd   rd3, 1
    br.eq {rd2, rd3}?, [rb0, cfx_smon_probe_cfx] @@ func 1

cfx_smon_unknown:
    escape cfx_smon
```

### 3.2 内部实现代码

```simrisc
cfx_smon_get_version:
    set.rd   rd8, 0x00070002                        @@ v0.7.2
    escape cfx_smon

cfx_smon_probe_cfx:
    @@ rd16 = cfx（调用方传入）
    @@ 根据硬件实现返回目标 cfx 的功能位图
    set.rd   rd8, 0                                 @@ 占位
    escape cfx_smon
```

### 3.3 功能调用示例

```simrisc
#define SBI_SMON_GET_VERSION  0
#define SBI_SMON_PROBE_CFX    1

@@ 获取 SBI 版本
trap    cfx_smon, SBI_SMON_GET_VERSION

@@ 探测 cfx_time 的功能
set.rd   rd16, 62
trap    cfx_smon, SBI_SMON_PROBE_CFX
```

## 4. 地址转换（cfx_ptw）

cfx_ptw 为地址转换部件，管理页表和 PTBR。

| immu18 | 名称 | 入参 | 出参 | 说明 |
|--------|------|------|------|------|
| 0 | SBI_PTW_SET_PTBR | rb16 = base | — | 设置唯一 PTBR。base = PPN[55:16]，64KiB 对齐；低 16 位与高 8 位由硬件强制为 0 |
| 1 | SBI_PTW_GET_PTBR | — | rb8 = base | 读取唯一 PTBR 的值 |
| 2 | SBI_PTW_SET_PTW_ENABLE | rd16 = enable | — | 设置 PTW 使能：0=关闭（`addr[47:42] = 0` 的访存触发 CFXMEM），1=开启。写 1 不隐含 TLB invalidate |
| 3 | SBI_PTW_SET_PTE | rd16 = level, rb16 = va, rd18 = pte | — | 设置 level 页表（1=L1, 2=L2）中 VA 对应索引的 PTE 为 pte（页表项格式在后续步骤定义） |
| 4 | SBI_PTW_HANDLE_FAULT | rb16 = fault_addr, rd16 = cause | rd8 = page_mask | 处理页表步进/缺页（由 monitor 委托）。成功返回页面对齐掩码（如 0xFFFFFFFFFFFF0000 = 64KiB，0xFFFFFFFFE0000000 = 512MiB），失败返回 0 |

> **单 PTBR**：`cfx_ptw_ptbr` 只有一份，存放 `PPN[55:16]`（页表基地址 64KiB 对齐）；没有数组下标，也没有 `pthi`/`pahi` 高 16 位拼接。`ptw_enable` 决定是否翻译 `addr[47:42] = 0` 的访存；写 PTBR / 写使能 1 都不隐含 TLB 失效，软件须显式 invalidate。
>
> **页表访问**：cfx_ptw handler 通过正常虚拟地址访问 PTE。操作系统在启动阶段须将页表所在的物理区域映射到虚拟地址空间，handler 可直接对 PTE 所在虚拟地址执行 ld/st 来读写页表项，无需专门的物理内存直接访问机制。

### 4.1 初始化

> 初始化方式与其他 cfx 一致：探测 cfx_ptw 的存在性，设置异常向量并按 `cfxtrap` 来源 mask 授权（supv 源 = bit 2）。cfx_ptw 为 per-hart cfx，每个 hart 独立初始化。

cfx_ptw 的 `CFXTRAP` 入口处理——页表异常按当前运行模式 monitor 路由（见 `DADAO-12 §2.2.6`、`§5.2`）；monitor 可经 `SBI_PTW_*` 服务委托 `cfx_ptw` 完成页表步进与缺页处理：

```simrisc
cfx_ptw_supv_excp_handler:
    cfx2rd  cfx_ptw_excp_cause_id, rd2

    @@ CFXTRAP (1<<0) → SBI 功能调用分发
    set.rd   rd3, 1
    br.eq {rd2, rd3}?, [rb0, cfx_ptw_trap_dispatch]

    @@ 页表维护请求（经 monitor 转来）→ 委托 cfx_pmem 分配物理页，修复 PTE
    @@ 具体处理根据 cause_id 分发

cfx_ptw_unknown:
    escape cfx_ptw

cfx_ptw_trap_dispatch:
    cfx2rd  cfx_ptw_excp_cause_info, rd2
    set.rd   rd3, 0x3FFFF
    and.o   rd2, rd2, rd3
    set.rd   rd3, 0
    br.eq {rd2, rd3}?, [rb0, cfx_ptw_set_ptbr] @@ func 0
    set.rd   rd3, 1
    br.eq {rd2, rd3}?, [rb0, cfx_ptw_get_ptbr] @@ func 1
    set.rd   rd3, 2
    br.eq {rd2, rd3}?, [rb0, cfx_ptw_set_ptw_enable] @@ func 2
    set.rd   rd3, 3
    br.eq {rd2, rd3}?, [rb0, cfx_ptw_set_pte] @@ func 3
    set.rd   rd3, 4
    br.eq {rd2, rd3}?, [rb0, cfx_ptw_handle_fault] @@ func 4
    escape cfx_ptw

cfx_ptw_set_ptbr:
    @@ rb16 = base（PPN[55:16]，64KiB 对齐；低 16 位与高 8 位由硬件清 0）
    set.rd   rd17, rb16                              @@ rb→rd 中转（cfx2rc 源操作数须为 rd）
    cfx2rc  cfx_ptw_ptbr, rd17
    escape cfx_ptw

cfx_ptw_get_ptbr:
    @@ 返回 rb8 = base（cfx2rd 只能写 RD bank，故经 rd8 中转）
    cfx2rd  cfx_ptw_ptbr, rd8
    set.rb   rb8, rd8               @@ 返回 bank：rb8 = base
    escape cfx_ptw

cfx_ptw_set_ptw_enable:
    @@ rd16 = enable（0=关闭，1=开启）
    cfx2rc  cfx_ptw_enable, rd16
    escape cfx_ptw

cfx_ptw_set_pte:
    @@ rd16 = level（1=L1, 2=L2）, rb16 = va, rd18 = pte
    @@ TODO: 读取唯一 PTBR，按 level 计算 PTE 偏移，通过 OS 映射的虚拟地址写 PTE（页表项格式在后续步骤定义）
    escape cfx_ptw

cfx_ptw_handle_fault:
    @@ rd16 = cause, rb16 = fault_addr（由调用方传入）
    @@ ... 根据 cause 类型执行页表步进、pmem 分配、PTE 更新 ...
    escape cfx_ptw
```

各 cfx 之间的委托关系：页表异常由当前运行模式 monitor 接收，统一为同步 cause `PTWFAULT`（`1<<15`），细节与 `cause_info` 见 `DADAO-12 §3.5`、`§4.5`；monitor 可经 `SBI_PTW_*` 服务委托 `cfx_ptw` 完成页表步进与缺页处理，`cfx_ptw` 委托 `cfx_pmem` 申请物理页。

## 5. TLB维护（cfx_ptw）

TLB 并入 `cfx_ptw`（DADAO-12 §4.5），没有独立的 TLB 核芯功能扩展，也没有 `tlb_exist`/`tlb_enable`。TLB 维护直接写 `cfx_ptw` 的 cg12 寄存器完成，**不提供 SBI 级 TLB 服务**（原 `cfx_tlb` 的 `SBI_TLB_INVALIDATE` 随该核芯功能扩展一并删除）：寄存器写即同步执行，无需在异常处理程序里按功能码分发。

### 5.1 寄存器接口

| cg | rc | regname | 说明 |
|----|----|---------|------|
| 12 | 0 | cfx_ptw_tlb_control | `[1:0]` 操作 = `00=none`/`01=clean`/`10=invalid`/`11=flush`；`[3:2]` 地址范围 = `00=all`/`01=VA`/`10=range`/`11=reserved`；`bit4=ASID_ANY`；写即执行，无完成状态 |
| 12 | 1 | cfx_ptw_tlb_asid | 当前 ASID（`[15:0]`） |
| 12 | 2 | cfx_ptw_tlb_addr_start | 失效操作的起始虚拟地址 |
| 12 | 3 | cfx_ptw_tlb_addr_size | 失效操作的地址范围大小（字节） |

- 三个维度正交，匹配条件 = `(ASID 匹配) AND (地址匹配)`：`all` 忽略 start/size；`VA` 只匹配包含 start 的条目；`range` 匹配与 `[start, start+size)` 相交的条目；`地址范围 = 11`，或 `range` 且 `size = 0` ⇒ `CFXREG`（**仅** `clean`/`invalid`/`flush`；`op = none` 优先按 no-op，不报异常）。
- ASID 维度：`ASID_ANY = 1` 包含 `G = 1` 的条目；`ASID_ANY = 0` 只处理 `G = 0` 且 ASID 等于 `cfx_ptw_tlb_asid` 的条目（不碰 `G` 条目）。
- 操作：`clean` 回写 A/D 并保留条目；`invalid` 只删除、不回写；`flush` 回写后删除（回写失败保留条目，按 `DADAO-12 §4.5` 置 `PTWFAULT` + `PTWACCERR`）；`none` 为无操作。
- 写 PTBR、写 ASID、写 `cfx_ptw_enable` 都不隐含 TLB 失效，软件须显式失效。

### 5.2 失效示例

```simrisc
@@ 切换地址空间：写新 ASID；旧条目须按需显式失效
set.rd   rd2, 7
cfx2rc  cfx_ptw_tlb_asid, rd2

@@ 失效当前 ASID 的全部非全局条目（op=invalid, 地址范围=all, ASID_ANY=0）
set.rd   rd2, 0x02
cfx2rc  cfx_ptw_tlb_control, rd2

@@ 失效 [addr, addr+64K)（op=invalid, 地址范围=range）
set.rd   rd2, addr
cfx2rc  cfx_ptw_tlb_addr_start, rd2
set.rd   rd2, 65536
cfx2rc  cfx_ptw_tlb_addr_size, rd2
set.rd   rd2, 0x0A
cfx2rc  cfx_ptw_tlb_control, rd2

@@ 回写全部条目（含全局页）的 A/D 并保留条目（op=clean, 地址范围=all, ASID_ANY=1）
set.rd   rd2, 0x11
cfx2rc  cfx_ptw_tlb_control, rd2
```

### 5.3 PTE 物理访问/回写失败（`PTWACCERR`）

页表页不可写导致 A/D 回写失败时，`clean`/`flush` 按 `DADAO-12 §4.5` 置同步 cause `PTWFAULT` + `cfx_ptw cg8 rc4` 的 `PTWACCERR`，进入当前运行模式 monitor，`excp_cause_info` = PTE 物理地址，且失败条目保留（不静默丢弃 A/D）；`invalid` 不回写，不受影响。

## 6. Cache管理（cfx_cache）

cfx_cache 为 Cache 管理部件，提供 I-Cache 和 D-Cache 的无效化和刷新。

| immu18 | 名称 | 入参 | 说明 |
|--------|------|------|------|
| 0 | SBI_CACHE_IC_INVALID | — | 无效化所有 I-Cache |
| 1 | SBI_CACHE_DC_INVALID | — | 无效化所有 D-Cache |
| 2 | SBI_CACHE_DC_FLUSH | — | 刷新所有 D-Cache（写回脏数据后无效化） |

> 初始化方式与其他 cfx 一致：通过 `trap cfx_smon, SBI_SMON_PROBE_CFX` 探测 cfx_cache 的存在性，设置异常向量并按 `cfxtrap` 来源 mask 授权（supv 源 = bit 2）。cfx_cache 为 per-hart cfx，每个 hart 独立初始化。

## 7. Hart管理（cfx_hart）

cfx_hart 为 Hart 管理部件，提供 hart ID 与每 hart 的定时器比较器。

| immu18 | 名称 | 入参 | 出参 | 说明 |
|--------|------|------|------|------|
| 0 | SBI_HART_GET_ID | — | rd8 = id | 返回当前 hart 编号 |
| 1 | SBI_HART_SET_TIMER | rd16 = timeout | — | 设置本 hart 的定时器比较值（64 位绝对时间，单位同 cfx_time_value）；写 `cg16 rc1` 并置 `cg16 rc0` 的 bit0 `ENABLE`；中断放行另由 `cg16 rc16` mask 控制 |

> 初始化方式与其他 cfx 一致：探测 cfx_hart 的存在性，设置异常向量并按 `cfxtrap` 来源 mask 授权（supv 源 = bit 2）。cfx_hart 为 per-hart cfx，每个 hart 独立初始化。

### 7.1 初始化

```simrisc
@@ 设置 cfx_hart 的 supv 异常向量
set.rd   rd2, cfx_hart_supv_excp_handler
cfx2rc  cfx_hart_supv_excp_vector, rd2

@@ 允许 cfx_hart 从 supv 触发
cfx2rd  cfx_hart_supv_cfxtrap, rd2
set.rd   rd3, ~(1<<2)                                @@ cfx_hart = cfx15
and.o   rd2, rd2, rd3
cfx2rc  cfx_hart_supv_cfxtrap, rd2
```

异常入口处理：

```simrisc
cfx_hart_supv_excp_handler:
    cfx2rd  cfx_hart_excp_cause_id, rd2

    @@ CFXTRAP (1<<0) → SBI 功能调用
    set.rd   rd3, 1
    br.eq {rd2, rd3}?, [rb0, cfx_hart_trap_dispatch]

cfx_hart_unknown:
    escape cfx_hart

cfx_hart_async_excp_handler:                     @@ 由 cfx_hart cg15 rc15（async_excp_vector）进入，不是本 cfx 的同步向量
    @@ 异步进入瞬间已把源集合捕获进 cfx_hart cg15（位 = 源 cfxha：TIMER=15、PMEM_DMA=32、UART=61）
    cfx2rd  cfx_hart_async_src_frame, rd2        @@ 本次进入的源集合
    @@ TIMER：rd2 的 bit15 置位时读 cfx_hart cg16 rc17（pending）；处理后在 escape 前写 cfx_hart cg16 rc18（ack，W1C）
    @@ PMEM_DMA：rd2 的 bit32 置位时读 cfx_pmem cg16 rc17（pending）；处理后在 escape 前写 cfx_pmem cg16 rc18（ack）；并按需读 cg15 rc4（dma_status，含 ERR_CODE）
    @@ UART：rd2 的 bit61 置位时读 cfx_uart cg16 rc17（pending，bit32/33 = UART32/33）；处理后写 cfx_uart cg16 rc18（ack）
    @@ 关中断窗口：把 cfx_hart 的 cfx_hart_async_prev_run_mode/cfx_hart_async_prev_cfx_code/cfx_hart_async_prev_intr_mask/cfx_hart_async_cause_ip/cfx_hart_async_src_frame 与出口意图 cfx_hart_excp_escape_run_mode/cfx_hart_excp_escape_cfx_code/cfx_hart_excp_escape_intr_mask/cfx_hart_excp_escape_ip、GPR 搬到本任务现场（task_pt_regs）
    @@ 也可不 handoff：用 hart 的 cfx_hart_excp_escape_run_mode/cfx_hart_excp_escape_cfx_code/cfx_hart_excp_escape_intr_mask/cfx_hart_excp_escape_ip 出口意图执行 escape cfx_hart 直接返回
    trap    cfx_smon, 0x0                        @@ handoff 到 smon；本处不返回，用户/内核返回走 smon/umon 正常路径

cfx_hart_trap_dispatch:
    cfx2rd  cfx_hart_excp_cause_info, rd2
    set.rd   rd3, 0x3FFFF                            @@ 掩码提取 immu18
    and.o   rd2, rd2, rd3
    set.rd   rd3, 0
    br.eq {rd2, rd3}?, [rb0, cfx_hart_get_id] @@ func 0
    set.rd   rd3, 1
    br.eq {rd2, rd3}?, [rb0, cfx_hart_set_timer] @@ func 1
    escape cfx_hart
```

### 7.2 内部实现代码

```simrisc
cfx_hart_get_id:
    cfx2rd  cfx_hart_hart_id, rd8                    @@ 返回值在 rd8
    escape cfx_hart

cfx_hart_set_timer:
    @@ rd16 = timeout（绝对时间，单位同 cfx_time_value）
    cfx2rc  cfx_hart_timer_cmp, rd16                 @@ 写比较值只重新 arm deadline，不清 pending
    set.rd   rd2, 1                                  @@ bit0=ENABLE
    cfx2rc  cfx_hart_timer_ctrl, rd2                 @@ 使能定时器；timer mask 由 cg16 rc16 控制（默认全 1 = 屏蔽）
    escape cfx_hart

@@ `cfx_hart_timer_int` 为旧同步定时器入口，已删除：定时器与 PMEM_DMA 的异步中断不进入本 cfx 的同步分派，
@@ 入口见 §7.1 的 `cfx_hart_async_excp_handler`（cg15 捕获 → `trap cfx_smon` 或 `escape cfx_hart` 返回）。
```

## 8. 物理存储器管理（cfx_pmem）

cfx_pmem 为存储器管理部件，S-mode 可查询 hypv 固件设置的物理存储器区域配置。

| immu18 | 名称 | 入参 | 出参 | 说明 |
|--------|------|------|------|------|
| 0 | SBI_PMEM_GET_PM_COUNT | — | rd8 = count | 返回 PM 区域总数（= `popcount(cfx_pmem_exist)`） |
| 1 | SBI_PMEM_GET_PM_START | rd16 = idx | rb8 = start | 查询第 idx 个 PM 区域的起始地址 |
| 2 | SBI_PMEM_GET_PM_SIZE | rd16 = idx | rd8 = size | 查询第 idx 个 PM 区域的大小 |
| 3 | SBI_PMEM_GET_PM_ATTR | rd16 = idx | rd8 = attr | 查询第 idx 个 PM 区域的属性 |
| 4 | SBI_PMEM_ALLOC_PAGE | rd16 = size_hint | rd8 = ppn | 从 PM 区域分配物理页。成功返回 PPN（物理页号，>=0），失败返回 -1。由 cfx_ptw 委托调用 |
| 5 | SBI_PMEM_FREE_PAGE | rd16 = ppn | — | 释放物理页，由 cfx_ptw 委托调用 |
| 6 | SBI_PMEM_DMA_START | rd16 = dir（0 = CFX→PA，1 = PA→CFX）、rd17 = src、rd18 = dst、rd19 = size | rd8 = 错误码 | 启动 SRAM ↔ PA 块搬运。**只检查 DMA 忙**：`dma_status.BUSY=1` ⇒ 返回 `SBI_ERR_BUSY`（-5），不写寄存器；否则把 `rd17`→`cg15.rc0`、`rd18`→`cg15.rc1`、`rd19`→`cg15.rc2`、`(rd16 & 1) << 1 \| START`→`cg15.rc3`，返回 0。地址/长度**不在本层校验**；传输错误由 `dma_status.ERROR`/`ERR_CODE` 唯一判定 |
| 7 | SBI_PMEM_DMA_STATUS | — | rd8 = `cfx_pmem_dma_status` | 返回**原始** `dma_status`（bit0 `BUSY` / bit1 `DONE`(W1C) / bit2 `ERROR`(W1C) / bit3–15 `ERR_CODE`，语义见 SEE §4.8）；本层**不另造错误码**，也**不提供** W1C |
| 8 | SBI_PMEM_DMA_WAIT | — | rd8 = 错误码 | **预留，未实现**：当前无时钟/定时器，固定返回 `SBI_ERR_NOT_SUPPORTED`（-2）；**不得**轮询后返回成功，**不得**伪造超时 |

> 初始化方式与其他 cfx 一致：探测 cfx_pmem 的存在性，设置异常向量并按 `cfxtrap` 来源 mask 授权（supv 源 = bit 2）。cfx_pmem 的 PM 区域配置由 hypv 固件在 H-mode 初始化阶段完成（见 HBI）。

> `SBI_PMEM_DMA_*` 只做「忙判定 + 寄存器搬运 + 状态回读」：`START` 返回 0 仅表示**调用完成且当时不忙**（硬件可能在 `START` 时即判定非法并置 `ERROR`/`ERR_CODE`、`BUSY` 保持 0），调用方须读 `STATUS` 判定传输结果；`START` 不清 `DONE`/`ERROR`，`STATUS` 不做 W1C。SRAM 基址与大小固定（`DADAO-12 §4.8`），因此**不提供** `SBI_PMEM_GET_SRAM`。

> **中断面（`cg16`）**：`PMEM_DMA` 的 mask/pending/ack 在 `cfx_pmem cg16 rc16/rc17/rc18`（bit0 = 传输结束，`DONE` 或 `ERROR`）。SBI 不封装中断 ack；异步 handler 读 `cg16 rc17`、处理后在 `escape` 前写 `cg16 rc18`（W1C）。`cg16 rc18` 只清中断 pending，不清 `dma_status`；`dma_ctrl` 的 bit2 保留（读 0/写忽略）。

cfx_pmem 的异常入口处理：

```simrisc
cfx_pmem_supv_excp_handler:
    cfx2rd  cfx_pmem_excp_cause_id, rd2
    set.rd   rd3, 1                                 @@ CFXTRAP (1<<0)
    br.ne {rd2, rd3}?, [rb0, cfx_pmem_unknown]
    cfx2rd  cfx_pmem_excp_cause_info, rd2         @@ func dispatch
    set.rd   rd3, 0x3FFFF
    and.o   rd2, rd2, rd3
    set.rd   rd3, 0
    br.eq {rd2, rd3}?, [rb0, cfx_pmem_get_pm_count] @@ func 0
    set.rd   rd3, 1
    br.eq {rd2, rd3}?, [rb0, cfx_pmem_get_pm_start] @@ func 1
    set.rd   rd3, 2
    br.eq {rd2, rd3}?, [rb0, cfx_pmem_get_pm_size] @@ func 2
    set.rd   rd3, 3
    br.eq {rd2, rd3}?, [rb0, cfx_pmem_get_pm_attr] @@ func 3
    set.rd   rd3, 4
    br.eq {rd2, rd3}?, [rb0, cfx_pmem_alloc_page] @@ func 4
    set.rd   rd3, 5
    br.eq {rd2, rd3}?, [rb0, cfx_pmem_free_page] @@ func 5
    set.rd   rd3, 6
    br.eq {rd2, rd3}?, [rb0, cfx_pmem_dma_start]  @@ func 6
    set.rd   rd3, 7
    br.eq {rd2, rd3}?, [rb0, cfx_pmem_dma_status] @@ func 7
    set.rd   rd3, 8
    br.eq {rd2, rd3}?, [rb0, cfx_pmem_dma_wait]   @@ func 8
cfx_pmem_unknown:
    escape cfx_pmem

cfx_pmem_get_pm_count:
    cfx2rd  cfx_pmem_exist, rd8
    @@ PM 区域数 = popcount(cfx_pmem_exist)
    escape cfx_pmem

cfx_pmem_get_pm_start:
    @@ rd16 = idx, cfx_pmem_start[idx] 为索引数组
    @@ TODO: 跳转表或 SRAM 实现动态索引
    escape cfx_pmem

cfx_pmem_get_pm_size:
    @@ rd16 = idx
    @@ TODO: 同上
    escape cfx_pmem

cfx_pmem_get_pm_attr:
    @@ rd16 = idx
    @@ TODO: 同上
    escape cfx_pmem

cfx_pmem_alloc_page:
    @@ rd16 = size_hint（0 = 自动选择最小的可用区域）
    @@ 返回 rd8 = ppn（物理页号）或 -1（失败）
    @@ TODO: 遍历 PM 区域，维护自由页链表，分配并返回 PPN
    escape cfx_pmem

cfx_pmem_free_page:
    @@ rd16 = ppn
    @@ TODO: 将 PPN 归还到对应 PM 区域的自由页链表
    escape cfx_pmem

cfx_pmem_dma_start:
    @@ rd16 = dir（0 = CFX→PA，1 = PA→CFX），rd17 = src，rd18 = dst，rd19 = size
    @@ BUSY=1 ⇒ rd8 = -5（SBI_ERR_BUSY），不写寄存器
    @@ 否则写 cg15 rc0..rc3（START=1，DIR = rd16 & 1），rd8 = 0
    escape cfx_pmem

cfx_pmem_dma_status:
    @@ rd8 = cfx_pmem_dma_status（原始值：BUSY/DONE/ERROR/ERR_CODE）
    escape cfx_pmem

cfx_pmem_dma_wait:
    @@ 预留：无时钟/定时器，不实现轮询与超时 ⇒ SBI_ERR_NOT_SUPPORTED(-2)
    set.rd   rd8, -2
    escape cfx_pmem
```

## 9. 全局时间（cfx_time）

cfx_time 为 per-system 全局时间计数器，所有 hart 共享同一时间基准；只提供时间读数，不产生中断。每 hart 的定时器比较与中断由 cfx_hart 提供。

| immu18 | 名称 | 入参 | 出参 | 说明 |
|--------|------|------|------|------|
| 0 | SBI_TIME_GET | — | rd8 = value | 返回全局时间计数值（64 位） |

### 9.1 初始化

```simrisc
@@ 设置 cfx_time 的 supv 异常向量
set.rd   rd2, cfx_time_supv_excp_handler
cfx2rc  cfx_time_supv_excp_vector, rd2

@@ 允许 cfx_time 从 supv 触发
cfx2rd  cfx_time_supv_cfxtrap, rd2
set.rd   rd3, ~(1<<2)                                @@ 被触发源 cfx = smon(cfx2)；cfx_time = cfx62
and.o   rd2, rd2, rd3
cfx2rc  cfx_time_supv_cfxtrap, rd2
```

异常入口处理（本组只有 CFXTRAP → `SBI_TIME_GET`）：

```simrisc
cfx_time_supv_excp_handler:
    cfx2rd  cfx_time_excp_cause_id, rd2

    @@ CFXTRAP (1<<0) → SBI 功能调用（func 0 = SBI_TIME_GET）
    set.rd   rd3, 1
    br.eq {rd2, rd3}?, [rb0, cfx_time_get_time]

cfx_time_unknown:
    escape cfx_time
```

### 9.2 内部实现代码

```simrisc
cfx_time_get_time:
    cfx2rd  cfx_time_value, rd8                       @@ 返回值在 rd8，读取全局时间计数值
    escape cfx_time
```

### 9.3 功能调用示例

```simrisc
#define SBI_TIME_GET  0

@@ 读取全局时间计数值
trap    cfx_time, SBI_TIME_GET
@@ 返回值在 rd8
```

## 10. 串口控制台（cfx_uart）

cfx_uart 为 UART 控制器，提供控制台输入输出。

| immu18 | 名称 | 入参 | 出参 | 说明 |
|--------|------|------|------|------|
| 0 | SBI_UART_PUTCHAR | rd16 = ch | — | 向控制台写入字符 ch |
| 1 | SBI_UART_GETCHAR | — | rd8 = ch | 从控制台读取字符。若无可用字符，返回 -1 |
| 2 | SBI_UART_WRITE | rb16 = buf, rd16 = len | rd8 = written | 向控制台写入 len 字节。返回实际写入字节数 |
| 3 | SBI_UART_READ | rb16 = buf, rd16 = len | rd8 = read | 从控制台读取最多 len 字节。返回实际读取字节数 |

### 10.1 初始化

```simrisc
@@ 设置 cfx_uart 的 supv 异常向量
set.rd   rd2, cfx_uart_supv_excp_handler
cfx2rc  cfx_uart_supv_excp_vector, rd2

@@ 允许 cfx_uart 从 supv 触发
cfx2rd  cfx_uart_supv_cfxtrap, rd2
set.rd   rd3, ~(1<<2)
and.o   rd2, rd2, rd3
cfx2rc  cfx_uart_supv_cfxtrap, rd2
```

异常入口处理：

```simrisc
cfx_uart_supv_excp_handler:
    cfx2rd  cfx_uart_excp_cause_id, rd2

    @@ CFXTRAP (1<<0) → SBI 功能调用
    set.rd   rd3, 1
    br.eq {rd2, rd3}?, [rb0, cfx_uart_trap_dispatch]

    @@ 异步 UART 中断不进入本 cfx 的同步入口：源身份 = cfxha 61，统一在 cfx_hart 执行异步进入（见 §7.1），
    @@ handler 回本源读 cfx_uart cg16 rc17 并按 bit32/bit33 ack。
    escape cfx_uart

cfx_uart_trap_dispatch:
    cfx2rd  cfx_uart_excp_cause_info, rd2
    set.rd   rd3, 0x3FFFF
    and.o   rd2, rd2, rd3
    set.rd   rd3, 0
    br.eq {rd2, rd3}?, [rb0, cfx_uart_putchar] @@ func 0
    set.rd   rd3, 1
    br.eq {rd2, rd3}?, [rb0, cfx_uart_getchar] @@ func 1
    set.rd   rd3, 2
    br.eq {rd2, rd3}?, [rb0, cfx_uart_write] @@ func 2
    set.rd   rd3, 3
    br.eq {rd2, rd3}?, [rb0, cfx_uart_read] @@ func 3

cfx_uart_unknown:
    escape cfx_uart
```

### 10.2 内部实现代码

```simrisc
cfx_uart_putchar:
    @@ rd16 = ch（调用方传入）
    cfx2rc  cfx_uart_uart32_regs[0], rd16              @@ 写 UART 发送寄存器
    escape cfx_uart

cfx_uart_getchar:
    @@ 从 UART 接收寄存器读取字符
    cfx2rd  cfx_uart_uart32_regs[1], rd8
    escape cfx_uart

cfx_uart_write:
    @@ rb16 = buf, rd16 = len
    @@ 循环写入 len 字节（此处省略循环实现）
    set.rd   rd8, 0
    escape cfx_uart

cfx_uart_read:
    @@ rb16 = buf, rd16 = len
    @@ 循环读取 len 字节（此处省略循环实现）
    set.rd   rd8, 0
    escape cfx_uart
```

### 10.3 功能调用示例

```simrisc
#define SBI_UART_PUTCHAR  0
#define SBI_UART_GETCHAR  1
#define SBI_UART_WRITE    2
#define SBI_UART_READ     3

@@ 写入字符 'A'
set.rd   rd16, 65
trap    cfx_uart, SBI_UART_PUTCHAR

@@ 读取字符
trap    cfx_uart, SBI_UART_GETCHAR
@@ 返回值在 rd8
```

## 11. 系统控制（cfx_power）

cfx_power 为电源管理，提供关机和重启服务。`power_ctrl` 寄存器的默认访问权限为 hypv；HBI 引导代码将 `cfx_power_hypv_cg_reg_deleg` 设为 0 以委托给 supv，因此 supv 可直接通过 `cfx2rc`/`cfx2rd` 操作该寄存器。固件应将其 `switch_run_mode` 配置为 hypv 以确保安全隔离。

| immu18 | 名称 | 入参 | 说明 |
|--------|------|------|------|
| 0 | SBI_POWER_SHUTDOWN | — | 关闭系统电源，不返回 |
| 1 | SBI_POWER_HARD_RESET | — | 硬复位（冷复位），不返回 |
| 2 | SBI_POWER_SOFT_RESET | — | 软复位（热复位），不返回 |

### 11.1 初始化

```simrisc
@@ 设置 cfx_power 的 supv 异常向量
set.rd   rd2, cfx_power_supv_excp_handler
cfx2rc  cfx_power_supv_excp_vector, rd2

@@ 允许 cfx_power 从 supv 触发（清除 cfxtrap 对应位）
cfx2rd  cfx_power_supv_cfxtrap, rd2
set.rd   rd3, ~(1<<2)
and.o   rd2, rd2, rd3
cfx2rc  cfx_power_supv_cfxtrap, rd2
```

异常入口处理：

```simrisc
cfx_power_supv_excp_handler:
    cfx2rd  cfx_power_excp_cause_id, rd2

    @@ CFXTRAP (1<<0) → SBI 功能调用
    set.rd   rd3, 1
    br.eq {rd2, rd3}?, [rb0, cfx_power_trap_dispatch]

    @@ 系统控制（关机/硬复位/软复位）不通过异常原因表达，一律经 SBI_POWER_* 功能调用：
    @@ 处理函数写 cfx_power_ctrl 完成。

cfx_power_unknown:
    escape cfx_power

@@ ─── SBI 功能调用 dispatch（基于 excp_cause_info 中的 immu18）───
cfx_power_trap_dispatch:
    cfx2rd  cfx_power_excp_cause_info, rd2
    set.rd   rd3, 0x3FFFF                            @@ 掩码提取 immu18
    and.o   rd2, rd2, rd3
    set.rd   rd3, 0
    br.eq {rd2, rd3}?, [rb0, cfx_power_shutdown] @@ func 0
    set.rd   rd3, 1
    br.eq {rd2, rd3}?, [rb0, cfx_power_hard_reset] @@ func 1
    set.rd   rd3, 2
    br.eq {rd2, rd3}?, [rb0, cfx_power_soft_reset] @@ func 2
    escape cfx_power
```

### 11.2 内部实现代码

```simrisc
cfx_power_shutdown:
    set.rd   rd2, 1                                  @@ bit0 = 关机
    cfx2rc  cfx_power_ctrl, rd2                   @@ 不返回

cfx_power_hard_reset:
    set.rd   rd2, 2                                  @@ bit1 = 硬复位
    cfx2rc  cfx_power_ctrl, rd2                   @@ 不返回

cfx_power_soft_reset:
    set.rd   rd2, 4                                  @@ bit2 = 软复位
    cfx2rc  cfx_power_ctrl, rd2                   @@ 不返回
```

### 11.3 功能调用示例

```simrisc
#define SBI_POWER_SHUTDOWN     0
#define SBI_POWER_HARD_RESET   1
#define SBI_POWER_SOFT_RESET   2

@@ 关闭系统电源
trap    cfx_power, SBI_POWER_SHUTDOWN

@@ 硬复位
trap    cfx_power, SBI_POWER_HARD_RESET

@@ 软复位
trap    cfx_power, SBI_POWER_SOFT_RESET
```

## 12. 代码示例

### 12.1 示例：主管系统异常向量

cfx_umon、cfx_jmon、cfx_smon、cfx_hmon 为运行模式 monitor，配置方式同上（设置异常向量；需要时按 cfxtrap 来源 mask 授权）。

```simrisc
@@ ===== 系统初始化 =====
os_init:
    @@ 设置cfx0的U-mode异常向量（从user陷入时跳转到cfx_umon_user_excp_handler）
    set.rd   rd2, cfx_umon_user_excp_handler
    cfx2rc  cfx_umon_user_excp_vector, rd2

    @@ 允许 U-mode 同步异常进入 cfx_umon（清除 cfxtrap bit 0）
    cfx2rd  cfx_umon_user_cfxtrap, rd2
    set.rd   rd3, ~(1<<0)
    and.o   rd2, rd2, rd3
    cfx2rc  cfx_umon_user_cfxtrap, rd2
```

```simrisc
@@ ===== cfx0异常向量入口（U-mode） =====
cfx_umon_user_excp_handler:
    @@ 读取异常原因
    cfx2rd  cfx_umon_excp_cause_id, rd2

    @@ 判断异常类型并分发
    set.rd   rd3, 1
    br.eq {rd2, rd3}?, [rb0, syscall_handler] @@ CFXTRAP (1<<0)
    set.rd   rd3, 256
    br.eq {rd2, rd3}?, [rb0, illi_handler] @@ ILLI (1<<8)
    @@ 默认：未处理异常
    escape cfx_umon
```

syscall_handler、illi_handler 等具体处理函数由操作系统实现。

## 13. 扩展

新增硬件核芯功能扩展时，按其 cfxha 在本文档中新增对应章节，定义 immu18 功能码表即可。

---

## 附录：版本与变更记录

> **发布动作**：把顶部 `-rc` 段去 `-rc` 并补发布日期；`-rc` 段只在确有未发布改动时新开。

### 0.8.5-rc（未发布）

- **PTWFAULT/PTWACCERR 描述去重（内容改，版本仍 0.8.5-rc）**：委托段与 TLB 维护章节对页表故障改引 `DADAO-12` 权威定义，删除重复位号、长括号与告诫；SBI 功能码、入参、返回值与调用约定不变。
- **随 SEE/SBI 互锁组升 0.8.5-rc**：`cfx_blk`（cfxha 33）的寄存器面与命令语义由 SEE 册定义，本册不新增服务；SBI 功能码、入参、返回值与调用约定不变。

### 0.8.4（2026-12-04）

- **随 SEE/SBI 互锁组升 0.8.4**：semihosting 的 `SYS_CLOSE` 标准句柄 no-op 与 `SYS_ELAPSED` 时基口径落在 `Kaiwu`；本册 SBI 功能码、入参、返回值与调用约定不变。
- **（内容改，版本仍 0.8.4）**：`SBI_PMEM_GET_PM_COUNT` 的 PM 区域数定义为 `popcount(cfx_pmem_exist)`（内容同步），与 SEE 位图定义互锁。SBI 功能码、入参、返回值与调用约定不变。

### 0.8.3（2026-12-03）

- **随 SEE/SBI 互锁组升 0.8.3**：semihosting `SYS_ISTTY` 的标准句柄语义落在 `Kaiwu`；本册 SBI 功能码、入参、返回值与调用约定不变。

### 0.8.2（2026-12-02）

- **随 SEE 0.8.2 同步版本与寄存器名引用，语义无变化**：本册头与版本号随 `SEE` 升至 **0.8.2**（互锁组要求）；`escape` 返回地址与入口现场引用改为寄存器名（`cfx_⟨cfxname⟩_excp_escape_ip` / `cfx_⟨cfxname⟩_excp_cause_ip` 等）。SBI 功能码、入参、返回值与调用约定不变。

### 0.8.1（2026-11-28）

- **随 SEE 现场寄存器重排（内容改，定版 0.8.1）**：调用返回地址取出口意图 `cg5 rc2`（原 `rc10`）；同步入口记录与原因字段改为 `cg4 rc0`–`rc5`（原 `cg5`），`cg5` 只保留出口意图 `rc0`–`rc3`；暂存寄存器改 `cg7`（原 `cg6`）。异步 handler 用 hart 的 `cg5 rc0`–`rc3` 返回。**SBI 功能码、入参、返回值与调用约定不变**。

- **页表故障统一为 `PTWFAULT` + `cfx_ptw cg8 rc4`（内容改，定版 0.8.1）**：删除 `[56] ADWBFAIL` 与高位位图口径；PTE 物理访问/回写失败 = 同步 cause `PTWFAULT`（`1<<15`）+ `cfx_ptw cg8 rc4` 的 `PTWACCERR`（bit15），`excp_cause_info` = PTE 物理地址。委托段与同步进入/退出相关条目内容同步。

- **cfx 编号与 UART 实例（内容改，定版 0.8.1）**：`cfx_time` = 62、`cfx_uart` = 61；删除 LLC 管理章（`cfx_llc` 删除、33/34 归 reserved），后续章号顺延；UART 只保留 UART32/UART33（`cfx_uart_uart32_regs`/`cfx_uart_uart33_regs`），UART 中断作为异步源 cfxha 61 统一进入 `cfx_hart`。`cfx_hart` 不再有 IPI；`cfx_power` 的系统控制只经功能调用写 `cfx_power_ctrl`，不再有异常原因行。

- **timer/DMA 显式 ack 同步（内容改，新开 0.8.1-rc）**：随 SEE 的源侧 pending/mask/ack 修订，SBI 的 timer 初始化与异步入口示例改为——`cfx_hart cg16 rc0` 只写 bit0 `ENABLE`、`rc1` 写比较值，不再有 `IMASK`/`ISTATUS`；`cfx_hart cg16 rc16/rc17/rc18` 为 timer 的 mask/pending/ack，`cfx_pmem cg16 rc16/rc17/rc18` 为 DMA 的 mask/pending/ack；handler 按 `cfx_hart cg15 rc4` 的源 cfxha 位回源读 `pending`、处理后在 `escape` 前写 `ack`（W1C）。`PMEM_DMA` 的 `dma_ctrl` 的 bit2 保留（读 0/写忽略），传输结束由 `cg16 rc17` bit0 表达，`dma_status` 的 `DONE`/`ERROR`/`ERR_CODE` 仍由自身 W1C 清。**功能码、入参、返回值与错误码未变**。

### 0.8.0（2026-11-26）

- **返回改 `escape cfxha` / `cg5` 重排（内容改，定版 0.8.0）**：随 SEE 的异步 escape 修订，SBI 返回不再带 `imms18` 偏移——被调方执行 `escape cfxha`（返回地址取 `cg5 rc10`），需返回 `trap` 下一条时先把 `rc10` 写为 `excp_cause_ip + 4`；本册约定与各示例同步。`cg5` 字段随 SEE 重排（`rc0`–`rc3` 入口记录只读、`rc4`/`rc5` cause id/info、`rc8`–`rc11` 出口意图）并删除原来的统一 pending 字段；`cfx_uart` 的中断示例改用其自己的 UART 寄存器判源。**功能码、入参、返回值与错误码未变**。

- 页表异常编码随 SEE 改为**扁平位图**（内容改，版本仍 `0.8.0`）：委托段与同步进入/退出条目的 `CFXMEM`/`CFXPERM` 旧归并改为——未映射只置 `[48]`–`[55]` 之一、A/D 回写失败只置 `[56] ADWBFAIL`、权限拒绝只置 `[32]`–`[38]` 之一，低位 cause = 0、`CFXMEM`/`CFXPERM` = 0；异常退出一节标题相应更新。**SBI 语义未变**（功能码、入参、返回值与调用约定均不变）；页表异常位图口径见 SEE 册。

- 与 SEE 的异步捕获缓冲修订同步（内容改，版本仍 `0.8.0-rc`）：异步入口示例不再用 `escape` 返回——`cfx_hart cg9` 只是进入瞬间的捕获缓冲，示例改为「关中断窗口把 `cg9` + GPR 搬到本任务现场 → `trap cfx_smon`」并以 `trap cfx_smon, 0x0` 终结（不返回本处，返回走 smon/umon 正常路径）；删除旧的同步定时器入口 `cfx_hart_timer_int`（定时器/PMEM_DMA 异步中断只走 `cg9 rc5` 异步向量）。`escape imms18=2` 编码仍合法但不作为异步返回，`imms18=3` ⇒ `ILLI` 不变。源身份（cfxha 15/32）、来源掩码（monitor `cg8 rc1`）、同一界多源一次性捕获均不变。**SBI 语义未变**（功能码、入参、返回值与调用约定均不变）。

- 与 SEE 的异步模型修订同步（内容改，版本仍 `0.8.0-rc`）：同步入口示例只保留 `CFXTRAP` 分支；新增异步入口示例，按 `cfx_hart cg9 async_src_frame` 的源 cfxha 位（`TIMER`=15、`PMEM_DMA`=32）回源 cfx 读寄存器，并用 `escape cfx_hart, [async_cause_ip, 8]` 释放帧。异步源不再使用宏 cause 17/18、不占 `excp_cause_id`；来源掩码在**当前运行模式 monitor** 的 `cg8 rc1`。**SBI 语义未变**（功能码、入参、返回值与调用约定均不变）。

- 与 SEE 同步：异步投递模型由 SEE 册定为 **hart-first**（所有异步源统一投递 `cfx_hart`，现场/来源掩码/pending 在其 `cg9`；投递与返回语义见 SEE 册）；**SBI 语义未变**（功能码、入参、返回值与调用约定均不变）。异步 cause 号改**宏 cause 空间 `[31:16]`**（`TIMER = 1<<17`、`PMEM_DMA = 1<<18`），与 `[15:0]` 同步 cause 不撞号。不兼容语义变更，版本升 **0.8.0**。

- cfx 初始化示例由 `global_cfx_mask` 改为按目标 cfx 的 `cfxtrap` 来源 mask 授权（位索引=源 cfx）。

- 删除保留 `immu18` 值 `0x3FFFF`（最大）的约定：该值落在 semihosting 区 `0x3FF00–0x3FFFF`，作保留值会在译码层被 semihosting 短路。新增 cfx 时新增章节 / 功能码表的要求不变。
- `cfx_ptw` 改为单 PTBR：`SBI_PTW_SET_PTBR` / `SBI_PTW_GET_PTBR` 去掉 index 入参；删除 `SBI_PTW_SET_PTBR_PERM` / `SBI_PTW_ENABLE_PTBR` / `SBI_PTW_SET_PTHI` / `SBI_PTW_SET_PAHI`，新增 `SBI_PTW_SET_PTW_ENABLE`；功能码按新表重排。
- `SBI_PTW_SET_PTE` 去掉 `ptbr_code` 入参（页表项格式在后续步骤定义）；PTBR 写/使能不隐含 TLB 失效。
- TLB 并入 `cfx_ptw`：删除 `cfx_tlb` 章节与 `SBI_TLB_INVALIDATE` 服务，TLB 维护改为直接写 `cfx_ptw` 的 cg12 寄存器（`cfx_ptw_tlb_control`/`_asid`/`_addr_start`/`_addr_size`，op/地址范围/`ASID_ANY` 正交）；页表异常（含 TLB 命中）统一由 `cfx_ptw` 处理，新增 `PTWERR`（`1 << 7`）的 A/D 回写失败语义。
- 正文术语统一：地址空间分区一律写作 `addr[47:42]`（地址高 6 位），不再使用讨论期简写。
- `cfx_pmem` 增加 DMA 的 SBI 封装（启动、状态查询，等待为预留并返回不支持）；SBI 错误码增加「忙，可重试」；不提供 SRAM 查询。
- `SBI_HART_SET_TIMER` 的 `timeout` 与 `SBI_TIME_GET` 的返回值明确为 64 位绝对时间（单位同 `cfx_time_value`），语义不变。
- `cfx_pmem`/`cfx_time` 的 cfxha 随 SEE 重编号为 **32/34**（`cfx_time = cfx34`）；SBI 功能码与语义不变。
- A/D 回写失败改为按当前运行模式 monitor 的 `CFXMEM` 处理（`excp_cause_info` = PTE 物理地址，失败条目保留），不再使用 `cfx_ptw` 的 `PTWERR`；`flush` 回写失败同样保留条目；页表异常由当前运行模式 monitor 接收、经 `SBI_PTW_*` 委托 `cfx_ptw` 完成页表步进与缺页处理。

### 0.7.2（2026-10-26）

- 返回值 bank：标量、页号、计数、掩码用 `rd8`，绝对地址用 `rb8`——`SBI_PTW_GET_PTBR`、`SBI_PMEM_GET_PM_START` 返回 `rb8`，`SBI_PMEM_ALLOC_PAGE` 的 PPN 仍为 `rd8`。
- cfx_hart 增加每 hart 定时器比较器：新增 `SBI_HART_SET_TIMER`（FID 1，入参 `rd16` = 绝对时间）设置比较值并开启 ENABLE/IMASK，到期触发 TIMER 中断；`SBI_HART_GET_ID`（FID 0）不变。
- 全局时间 `cfx_time`（per-system，只读时间基准、不产生中断）只提供 `SBI_TIME_GET`（FID 0）；定时器设置统一由 cfx_hart 承载。
- 删除 FPEXCP 异常。
- `pending` 统一为各核芯功能扩展的专有 pending。
- 版本号常量同步：SBI 版本号 0.7.2（umon / jmon / smon）。
- 标题章节号统一为 `N` / `N.M` / `N.M.K`。
- 汇编格式迁移新格式；术语 `cfxcode`→`cfxha`，寄存器名改 `cfx_<name>_<mode>`；功能调用示例中的临时寄存器由 `rb3` 改为 `rb8`。
- `cfx_ptw` 跳转表统一为简化写法；删除冗余参数表格。
- 伪指令集收缩。

### 0.7.1（上游基线；导入日 2026-07-14，发布日不详）

- 上游 DADAO 主管系统二进制接口（SBI）基线（基于 SimRISC 0.4.1）。
