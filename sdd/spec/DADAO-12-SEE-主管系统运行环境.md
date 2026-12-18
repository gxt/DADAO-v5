# DADAO Supervisor Execution Environment（SEE）

> **版本：0.8.5-rc**（与 SBI 版本号一致，同步更新）

本文档定义DADAO主管系统运行环境（Supervisor Execution Environment, SEE）的体系结构规范，涵盖地址空间组织、处理器资源管理、核芯功能扩展设计、外设资源抽象及运行模式定义等内容。

## 1. 运行模式与核芯功能扩展

DADAO定义了四种运行模式，用两位编码：

| 编码     | 模式     | 缩写 | 权限     | 说明         |
| ------ | ------ | ------ | ------ | ------     |
| 0b00   | 用户模式（U-mode） | user | 用户态    | 普通应用程序运行模式 |
| 0b01   | 监狱模式（J-mode） | jail | 用户态    | 受限应用程序运行模式 |
| 0b10   | 主管模式（S-mode） | supv | 特权态    | 主管系统运行模式   |
| 0b11   | 超管模式（H-mode） | hypv | 特权态    | 超管系统运行模式   |

处理器核芯主要负责指令执行，所有资源管理划归到某个核芯功能扩展（Core Feature eXtension，简称 `cfx`）中进行，最多支持 64 个核芯功能扩展，外设资源及IO空间亦通过 `cfx` 进行统一管理。

| cfxha | cfxname | 说明 |
|:---:|------|------|
| 0 | umon | 处理 user 模式下的同步异常 |
| 1 | jmon | 处理 jail 模式下的同步异常 |
| 2 | smon | 处理 supv 模式下的同步异常 |
| 3 | hmon | 处理 hypv 模式下的同步异常 |
| 4 | ptw | 页表步进，管理页表与 TLB |
| 5 | cache | Cache 管理 |
| 6-14 | reserved | 保留，未定义 |
| 15 | hart | Hart 管理、本地计数与异步中断进入（含异步现场） |
| 16-31 | reserved | 保留（per-task 段，未分配） |
| 32 | pmem | 物理存储器管理 |
| 33 | blk | 块设备（扇区寻址；INFO/READ/WRITE/FLUSH，自带 DMA） |
| 34-60 | reserved | 保留，未定义 |
| 61 | uart | 串口控制器 |
| 62 | time | 全局时间计数器 |
| 63 | power | 电源管理 |

每个核芯功能扩展提供自己特有的功能调用，并负责响应和处理所管理设备的中断，因此，异常的进入和退出也都隶属于某个核芯功能扩展：

- 执行期同步异常先进入当前运行模式的 monitor（`cfx_umon`/`cfx_jmon`/`cfx_smon`/`cfx_hmon`），由 monitor 自行处理或 `trap` 分发到源 cfx；显式 `trap` 仍隶属目标 cfx，`escape` 仍隶属当前 cfx
- 地址转换过程中触发的异常（页表步进与 TLB 命中）先进入当前运行模式 monitor：统一使用同步 cause `PTWFAULT`（`1<<15`）；缺失、权限拒绝与 PTE 物理访问/回写失败只体现在 `cfx_ptw cg8 rc4` 的 one-hot 细节位图（§4.5），`cause_info` 为地址（§3.5），`CFXMEM`/`CFXPERM` 均为 0；不再由 `cfx_ptw` 处理
- 异步中断统一进入 `cfx_hart`（cfxha 15，hart-first），与同步异常分流：不进入当前运行模式 monitor，也不直接进入源 cfx；异步源以**源 cfxha** 标识（TIMER=15、PMEM_DMA=32、BLK=33、UART=61），不占 `excp_cause_id`；每个源在自身 cfx 的 `cg16` 提供 `mask`/`pending`/`ack`（`rc16`/`rc17`/`rc18`，位 = 该源子事件），`cfx_hart cg15` 是异步进入瞬间的**捕获缓冲**（`rc0`–`rc5` 入口记录，每次进入覆盖），运行模式放行掩码在**当前运行模式 monitor** 的 `cg15 rc2`（§4.1–§4.4）；入口为 `cfx_hart` 的 supv 单向量（运行模式上限 = `cg15 rc14`，默认 2 ⇒ 默认不打断 `hypv`），随后由软件在关中断窗口把 `cg15` 与 GPR 搬入本任务现场并进入 `cfx_smon`；处理后可用 `cfx_hart cg5 rc0`–`rc3` 出口意图 `escape cfx_hart` 返回（§5.4）

多核系统中各资源的作用域：

| 资源 | 作用域 |
|------|:--:|
| rd/rb/rf/ra、inner_* | per-hart |
| cfx0-cfx15 | per-hart |
| cfx16-cfx31 | per-task |
| cfx32-cfx63 | per-system |

> `per-task`：`cfx16`–`cfx31` 由内核或进程在**申请后使用**，使用完毕**释放**；持有期间即使发生进程上下文切换，该 cfx 的状态与运行不受影响，**不需要**随上下文切换保存/恢复。

> `inner_*` 为硬件内部寄存器（不对外暴露），用于异常处理流程中的中间状态保存。`inner_run_mode`（2 位）记录当前运行模式（0=user, 1=jail, 2=supv, 3=hypv），`inner_excp_cause_*` 等用于现场保存。同步异常全部不可屏蔽，不使用异常原因掩码与不可屏蔽掩码；异步中断的来源过滤按**源 cfx 的 `cg16 rc16` mask** 与**当前运行模式 monitor** 的 `cg15 rc2`（§4.1–§4.4）求值，捕获缓冲与 pending 汇总由 `cfx_hart` 的 `cg15` 承担（§4.7）。同步语义见 §5.2，异步进入语义见 §5.3、退出语义见 §5.4。

## 2. 地址空间

CPU 地址固定为 48 位。高 6 位 `addr[47:42]` 是地址空间分区键：`0` 为内存窗口，`1..63` 为 cfx 1–63 的核内地址空间。内存窗口的虚拟地址（VA）为 42 位（`VA[41:0]`，高 6 位固定 0）；物理地址（PA）为 56 位。CPU 地址与物理地址是两个不同的地址空间：内存窗口不直通物理存储器，必须经页表转换；cfx 核内地址也不等同于物理地址。

`ptw_enable` 控制内存窗口是否翻译：`0` 时不翻译，`addr[47:42] = 0` 的访存触发 CFXMEM；`1` 时按页表转换。cfx 核内地址（`addr[47:42] = 1..63`）直接 `ld/st`，不经 `ptw_enable`。

### 2.1 核内地址空间

48 位核内地址的高 6 位（`addr[47:42]`）指定了核芯功能扩展编号（cfxha）。`addr[47:42] = 0` 的地址属于内存窗口（见 §2.2），不属于任何 cfx 的内部空间；`cfx0`（umon）没有 42 位内部空间。`cfx1`–`cfx63` 的内部空间各为 42 位（`addr[41:0]`）。

`cfx_power_hypv_excp_vector = 0xffff_ffff_0000` 为硬件复位后的启动地址，位于 BootROM 的**末 64 KiB 起点**（镜像内偏移 = BootROM 大小 − 64 KiB）；BootROM 为自 `2^48` 向下的连续非易失区，大小 **≥64 KiB**、由平台规范规定，可由 CPU 直接取指执行；复位向量不变。BootROM 所在空间块的 `attr` 必须含 `X=1`（复位向量位于该块内，CPU 直接取指执行）。

说明：

- 每个 cfx 的内部空间（起始偏移、字节大小、空间类型）由该 cfx 自身的 `cg6`（§3.7）描述；**具体值由平台规范规定**。`cg6` 的 16 块表是软件可见空间的唯一描述，平台须保证软件可见的每个空间都被某个块描述（`start` 低 16 位为 0（64 KiB 对齐）、`start + size ≤ 2^42`）；凡需 CPU 直接取指的空间块，其 `attr` 必须含 `X=1`。
- 对核内地址空间进行非法访问时，会触发对应核芯功能扩展的 CFXMEM 异常。核芯功能扩展由地址高 6 位 `addr[47:42]`（即 cfxha）确定。
- 保留 cfx（6–14、16–31、34–60）的普通 `ld/st` 触发 CFXMEM；`trap`/`escape` 到保留 cfx 触发 ILLI。
- cfxha 5 为 `cfx_cache`；未实现的已分配 cfx 由实现约定其未实现行为（测试机按未实现 cfx 处理）。
- 屏障指令 `fence cfxHA, immu18` 用 `cfxHA` 选择资源域：`cfx0` 与 `cfx_umon` 都表示 **all cfx**，`cfx1`–`cfx63` 表示指定 cfx；`immu18` 中的 `cr`/`cw`/`ci`/`co` 位作用于所选 cfx 的 memory/IO 访问，`mr`/`mw` 位作用于系统内存。屏障只约束本 hart 的访问顺序/可见性，不等待 DMA。
- cfx1–cfx63 的访问权限按 §1 两轴模型与 §3/§5 的四类同步 mask、monitor 的异步来源掩码（`cg15 rc2`）判定；每个 cfx 的 `cg0`–`cg3` 按当前运行模式分别配置来源 cfx。

### 2.2 虚实地址转换

内存窗口的虚拟地址划分：CPU 地址高 6 位 `addr[47:42] = 0` 时，`VA = addr[41:0]`（42 位）。物理地址 PA 为 56 位。

`ptw_enable` 选择内存窗口的访问方式：

- `ptw_enable = 0`：不进行地址转换；`addr[47:42] = 0` 的普通访存（含取指）触发 **CFXMEM**，目标是当前运行模式的 cfx；不得直通物理存储器。复位值 0。
- `ptw_enable = 1`：按唯一 PTBR 指向的页表进行地址转换（见后续小节）。

**单 PTBR**：`cfx_ptw_ptbr` 只有一份（不是 64 项数组），只存 `PPN[55:16]`（40 位）；页表物理基址 = `PPN << 16`，即 64 KiB 对齐。PTBR 没有 valid 位；PTBR = 0 表示物理基址为 PA 0，是否使用由 `ptw_enable` 决定。PTBR 的 `[15:0]` 强制为 0，`[63:56]` 保留为 0。

写 PTBR、写 ASID 或写 `ptw_enable = 1` 均由软件直接完成，**不隐含 TLB invalidate**；软件须显式 invalidate TLB（§4.5）。复位时 PTBR = 0、ASID = 0、`ptw_enable = 0`、TLB 为空。

#### 2.2.1 超页的地址转换

42 位的虚拟地址在超页步进中划分为两个字段：

- `VA[41:29]` -> L1 index（一级页表索引，每个一级页表 2^13 个页表项，每个表项 8 字节，即 64KiB）
- `VA[28:00]` -> 页内偏移（超页的页内偏移为 29 位，即 512MiB）

页表项按目标端序（大端）存放于物理存储器（pmem）。页表访问使用物理地址（PA），**不经过**地址转换（PTW/TLB）；软件须保证 PTBR、页表页与映射目标都落在物理存储器中。

虚拟地址到物理地址的转换分为四步：

**第一步：检查 PTW 开关并使用 PTBR**

- 检查 `ptw_enable`：为 0 时不会进入本流程（`addr[47:42] = 0` 的访存直接 CFXMEM）。
- 使用唯一的 `cfx_ptw_ptbr` 作为一级页表基地址（`PPN[55:16]`，64KiB 对齐）。不再按 `VA[47:42]` 选择 PTBR，也不再检查 PTBR 模式权限。

**第二步：TLB 查找**

- TLB 属于 `cfx_ptw`，没有独立的 TLB 使能位：`ptw_enable = 1` 即参与查找，`ptw_enable = 0` 时地址转换整体旁路（见第一步）。
- TLB 按「虚拟地址所在页 + ASID」匹配：条目的虚拟页必须覆盖本次访问地址，且条目 `G = 0` 时条目 ASID 等于 `cfx_ptw_tlb_asid`，`G = 1` 时跨 ASID 匹配（见 §2.2.5）。
- TLB 命中时不重读 PTE，直接用条目中的 SPF/GPF、HSJU 与 R/W/X 检查：小页标记位为 0 或 HSJU/R/W/X 不符 ⇒ 同步 cause `PTWFAULT`（`1<<15`），细节位（`MISSISPF`/`MISSDSPF`、`NUPERM`–`NXPERM`）写入 `cfx_ptw cg8 rc4`；检查顺序与 §2.2.6 相同。TLB 命中产生的异常按当前运行模式 monitor 路由（见 §2.2.6、§5.2）。
- 命中且权限符合时跳过第三步（页表步进），更新 A/D（见 §4.5）后进入第四步（形成最终物理地址）。
- 未命中时继续执行第三步；只有步进得到的 PTE 有效且全部检查通过后才把结果填入 TLB（缺页/权限失败不填充，也不更新 A/D）。替换策略由实现决定；替换或失效带未回写 A/D 的条目时须回写（§4.5）。

**第三步：页表步进**

- 用 `VA[41:29]` × 8 计算 L1 页表项偏移，从 PTBR 基址读取 8 字节 PTE。
- 若 Present 位为 0（`P = 0`）且 Superpage 位为 1（`SP = 1`），则为超页缺失：`PTWFAULT`（`1<<15`）+ `cfx_ptw cg8 rc4` 的 `MISSISP`（取指）/`MISSDSP`（数据）位置位（当前运行模式 monitor）。
- 若 Present 位为 0（`P = 0`）且 Superpage 位为 0（`SP = 0`），则该条目不是超页，按 §2.2.2 报普通页缺失。
- 若 Present 位为 1 且 Superpage 位为 0（`SP = 0`），则该条目不是超页，按 §2.2.2 走二级页表。
- 若 Present 位为 1 且 Superpage 位为 1（`SP = 1`），则检查 SPF 字段中对应小页的标记位（`VA[28:26]` 选位；见 §2.2.3）；若对应位为 0，则为超页小页缺失：`PTWFAULT` + `cfx_ptw cg8 rc4` 的 `MISSISPF`（取指）/`MISSDSPF`（数据）位置位（当前运行模式 monitor）。
- 小页存在时依次检查 HSJU 与读/写/执行权限（见 §2.2.5），任一不符为 `PTWFAULT` + `NUPERM`–`NXPERM` 中对应的一位（当前运行模式 monitor）。

**第四步：形成最终物理地址**

- 物理地址由以下两部分拼接而成：
  - 一级页表项给出的物理页号作为 `PA[55:29]`（超页 512MiB 对齐；`PPN[28:16]` 非零时由硬件强制清零，不产生异常）
  - 超页的虚拟地址页内偏移 `VA[28:00]` 即为物理地址的页内偏移 `PA[28:00]`

#### 2.2.2 普通页的地址转换

42 位的虚拟地址在普通页步进中划分为三个字段：

- `VA[41:29]` -> L1 index（一级页表索引，每个一级页表 2^13 个页表项，每个表项 8 字节，即 64KiB）
- `VA[28:16]` -> L2 index（二级页表索引，每个二级页表 2^13 个页表项，每个表项 8 字节，即 64KiB）
- `VA[15:00]` -> 页内偏移（普通页的页内偏移为 16 位，即 64KiB）

虚拟地址到物理地址的转换分为四步：

**第一步：检查 PTW 开关并使用 PTBR**

- 检查 `ptw_enable`：为 0 时不会进入本流程（`addr[47:42] = 0` 的访存直接 CFXMEM）。
- 使用唯一的 `cfx_ptw_ptbr` 作为一级页表基地址（`PPN[55:16]`，64KiB 对齐）。不再按 `VA[47:42]` 选择 PTBR，也不再检查 PTBR 模式权限。

**第二步：TLB 查找**

- 若 `ptw_enable = 1`，先查 TLB；匹配键为「虚拟地址所在页 + ASID」，组织方式与匹配规则同 §2.2.1 第二步。
- TLB 命中时直接检查条目中的 GPF、HSJU 与 R/W/X 权限（语义同 §2.2.1 第二步）。
- 若 TLB 命中且权限符合，则跳过第三步（页表步进），更新 A/D（§4.5）后直接进入第四步（形成最终物理地址）。
- 若 TLB 未命中，则继续执行第三步；只有步进成功后才把结果填入 TLB。

**第三步：页表步进**

- 用 `VA[41:29]` × 8 计算 L1 页表项偏移，从 PTBR 基址读取 8 字节 PTE。
- 若 Present 位为 0（`P = 0`），则为页表缺失：`SP = 1` 时按 §2.2.1 报超页缺失（`MISSISP`/`MISSDSP`）；`SP = 0` 时继续按普通页判定（L1 `P = 0` ⇒ `MISSIGP`/`MISSDGP`）。
- 若 Present 位为 1 且 Superpage 位为 1（`SP = 1`），则该条目为超页，按 §2.2.1 处理。
- 若 Present 位为 1 且 Superpage 位为 0（`SP = 0`），生成二级页表的访问地址并读取 8 字节 L2 PTE：
  - 一级页表项给出的物理页号作为二级页表基址 `PA[55:16]`
  - 用 `VA[28:16]` × 8 计算二级页表的索引，即 L2 页表项偏移 `L2PA[15:3]`
- 若 L2 表项 Present 位为 0，则为普通页缺失：`PTWFAULT` + `MISSIGP`（取指）/`MISSDGP`（数据）（当前运行模式 monitor）。
- 若 L2 表项 Present 位为 1，则检查 GPF 字段中对应小页的标记位（`VA[15:13]` 选位；见 §2.2.4）；若对应位为 0，则为普通页小页缺失：`PTWFAULT` + `MISSIGPF`（取指）/`MISSDGPF`（数据）。
- 小页存在时依次检查 HSJU 与读/写/执行权限（见 §2.2.5），任一不符为 `PTWFAULT` + `NUPERM`–`NXPERM` 中对应的一位（当前运行模式 monitor）。

**第四步：形成最终物理地址**

- 物理地址由以下两部分拼接而成：
  - 二级页表项给出的物理页号作为 `PA[55:16]`
  - 普通页的虚拟地址页内偏移 `VA[15:00]` 即为物理地址的页内偏移 `PA[15:00]`

#### 2.2.3 一级页表条目格式

一级页表条目（L1 PTE）为 64 位，按 `SP` 区分「指向二级页表」与「超页」两种用途：

| 位           | 含义        | 英文缩写 | 说明                 |
| ----------- | ----------- | ------ | ------------------ |
| bits[63:60] | 访问模式掩码  | HSJU   | H/S/J/U 各一位（H=bit63、S=bit62、J=bit61、U=bit60）；当前模式对应位为 1 才可访问（见 §2.2.5） |
| bits[59:56] | 保留         | —      | 软件须写 0，硬件忽略 |
| bits[55:16] | 物理页号     | PPN    | 超页为 `PPN[55:29]`（512MiB 对齐）；指向二级页表时为 `PPN[55:16]`（64KiB 对齐） |
| bits[15:8]  | 超页小页存在位 | SPF   | 仅超页有效；bit8 对应页面内最低 64MiB 片段，bit15 对应最高片段，按地址递增排列；0 不在内存，1 在内存 |
| bit7        | READ        | R      | 0不可读，1可读           |
| bit6        | WRITE       | W      | 0不可写，1可写           |
| bit5        | EXEC        | X      | 0不可执行，1可执行         |
| bit4        | Global      | G      | 1=全局页（TLB 中跨 ASID 复用），0=按 ASID 匹配；见 §2.2.5 |
| bit3        | Access      | A      | 0未被访问，1有访问（维护见 §4.5） |
| bit2        | Dirty       | D      | 0未被修改，1有修改（维护见 §4.5） |
| bit1        | Superpage   | SP     | 0下一级为二级页表，1为超页 |
| bit0        | Present     | P      | 0无效，1有效            |

**下一级为二级页表（`SP = 0`、`P = 1`）**

- `PPN[55:16]` 为二级页表物理基址（64KiB 对齐），`[15:0]` 为 0。
- 非叶子条目只使用 `P` 与 `SP`；HSJU/R/W/X/A/D/SPF 在该条目上不使用，页表步进不检查。
- `P = 0` 时其余字段全部忽略。

**下一级为超页（`SP = 1`）**

- 超页大小为2^29字节（512 MiB），划分为8个小页，每个小页大小为2^26字节（64 MiB）。超页的虚拟地址和物理地址需要 512 MiB 对齐，其内部小页 64 MiB 对齐。
- `SPF` 的 bit8 对应超页内最低地址片段（offset 0–64MiB），bit15 对应最高片段（offset 448–512MiB），按地址递增排列；`VA[28:26]` 选择对应位（`bit = 8 + VA[28:26]`）。
- `PPN[28:16]` 须为 0；软件写入非零值时硬件强制清零，不产生异常。
- `P = 0` 表示超页缺失；此时 `SPF` 等其余字段忽略。

物理超页分配由操作系统负责预留对应的物理地址空间；物理超页从外存加载时，由操作系统决定具体加载的小页位置与数量。

#### 2.2.4 二级页表条目格式

| 位           | 含义        | 英文缩写 | 说明                 |
| ----------- | ----------- | ------ | ------------------ |
| bits[63:60] | 访问模式掩码  | HSJU   | 语义同一级页表条目（见 §2.2.5） |
| bits[59:56] | 保留         | —      | 软件须写 0，硬件忽略 |
| bits[55:16] | 物理页号  | PPN    | 指向物理页，64KiB对齐 |
| bits[15:8]  | 普通页小页存在位 | GPF | bit8 对应页面内最低 8KiB 片段，bit15 对应最高片段，按地址递增排列；0 不在内存，1 在内存 |
| bit7        | READ        | R      | 0不可读，1可读           |
| bit6        | WRITE       | W      | 0不可写，1可写           |
| bit5        | EXEC        | X      | 0不可执行，1可执行         |
| bit4        | Global      | G      | 1=全局页（TLB 中跨 ASID 复用），0=按 ASID 匹配；见 §2.2.5 |
| bit3        | Access      | A      | 0未被访问，1有访问（维护见 §4.5） |
| bit2        | Dirty       | D      | 0未被修改，1有修改（维护见 §4.5） |
| bit1        | 保留         | —      | 软件须写 0，硬件忽略 |
| bit0        | Present     | P      | 0无效，1有效            |

普通页大小为2^16字节（64 KiB），划分为8个小页（GPF, Page Fragment），每个小页大小为2^13字节（8 KiB）。普通页的虚拟地址和物理地址需要 64 KiB 对齐，其内部小页 8 KiB 对齐。`GPF` 的 bit8 对应普通页内最低地址片段（offset 0–8KiB），bit15 对应最高片段（offset 56–64KiB）；`VA[15:13]` 选择对应位（`bit = 8 + VA[15:13]`）。

物理页分配由操作系统负责预留对应的物理地址空间；物理页从外存加载时，由操作系统决定具体加载的小页位置与数量。

#### 2.2.5 操作系统页管理

**页访问权限（HSJU / R / W / X）**

- `HSJU` 是当前运行模式的访问许可掩码：U-mode 对应 `bit60`、J-mode 对应 `bit61`、S-mode 对应 `bit62`、H-mode 对应 `bit63`。当前运行模式对应的位为 1 才允许访问，否则为 `PTWFAULT`（`1<<15`）+ `cfx_ptw cg8 rc4` 的 `NUPERM`–`NHPERM` 中对应的一位（当前运行模式 monitor；`CFXPERM` = 0）。硬件不做「S 模式自动覆盖 U 页」「H 模式自动覆盖 S 页」之类的隐含放宽；用户页/内核页的组合策略由操作系统决定，架构不强制。
- `R`/`W`/`X` 与 HSJU 正交：取指要求 `X = 1`（否则 `NXPERM`），读要求 `R = 1`（否则 `NRPERM`），写要求 `W = 1`（否则 `NWPERM`）——均为 `PTWFAULT` + `cfx_ptw cg8 rc4` 对应细节位。
- 同一访问可同时违反多个条件时，只报 §2.2.6 规定的最高优先级异常。

**A/D 位**

`A`（Access）与 `D`（Dirty）由硬件在 TLB 条目中维护，经 `CLEAN`/`FLUSH`（或条目替换）以原子 OR 回写到 PTE：

- 条目填充时取 PTE 的 `A`/`D` 作为本地的 `A_local`/`D_local`，回写挂起位 `A_dirty`/`D_dirty` 清零——**填充本身不产生回写**。
- 权限通过的访问：读/取指在 `A_local = 0` 时置 `A_local = 1`、`A_dirty = 1`；写在置 `A` 的同时，`D_local = 0` 时置 `D_local = 1`、`D_dirty = 1`。该规则对「命中」与「本次访问触发填充」同样适用（填充只拷贝 PTE 的 `A`/`D`，本次访问随即按访问类型置位）。
- 缺页/权限失败：不更新 A/D，也不填充条目。
- `CLEAN`/`FLUSH`/条目替换：只把挂起的 `A`/`D` 位原子 OR 回写 PTE（保留其他字段），回写后清挂起位；`CLEAN` 保留条目，`FLUSH` 回写后删除条目，`INVALID` 不写回直接删除。
- 回写失败按 `PTWFAULT`（`1<<15`）+ `cfx_ptw cg8 rc4` 的 `PTWACCERR`（bit15）处理（`CFXMEM` = 0，`cause_info` = PTE 物理地址，见 §4.5）；页表页必须可写。软件清 `A`/`D` 后必须显式 invalidate 对应条目。

**Global 位**

- 叶子 PTE 的 `G = 1` 表示全局页：该页在 TLB 中跨 ASID 复用，`G = 0` 的页按 ASID 匹配。L1 非叶子条目的 `G` 无意义，软件写 0、硬件忽略。
- 软件必须保证 `G = 1` 的页在所有地址空间中映射一致。
- 切换地址空间后，软件必须显式 invalidate TLB——写 PTBR、写 ASID 或写 `ptw_enable` 都不隐含 TLB 失效。失效操作与 `G` 的关系见 §4.5。

**小页（Fragment）**

超页（512 MiB）和普通页（64 KiB）均划分为 8 个小页，分别由 L1 PTE 的 SPF 字段和 L2 PTE 的 GPF 字段指示各小页是否已在物理内存中。Fragment 机制节省外存 I/O 而非物理内存——物理页完整空间须预先分配。若操作系统不需要按需加载，可将 SPF/GPF 全部置 1，此时等同于无 fragment 的整页加载。

**保留位与 PPN 低位**

保留位（`[59:56]`；L1 非叶子条目的 `[15:0]`、L2 的 `bit1`）由软件写 0、硬件忽略，不产生异常。（`bit4` 为 `G`，不再是保留位。）`PPN` 中超出对应页大小对齐要求的低位（超页的 `PPN[28:16]`）由硬件强制清零，不产生异常。

**进程上下文切换**

操作系统在切换进程时须执行以下步骤：

1. 写入新进程的 ASID（`cfx_ptw_tlb_asid`）或新进程的 PTBR（`cfx_ptw_ptbr`）
2. 显式 invalidate TLB（写 ASID/PTBR 均不隐含失效；见 §4.5）
3. 置 `ptw_enable = 1`
4. 保存和恢复暂存寄存器（cg7）

#### 2.2.6 异常检查优先级

当多个异常条件同时满足时，硬件按以下顺序检查，触发第一个满足条件的异常：

**跨类别优先级**（指令执行流水线从前到后）：

1. IALIGN——取指前检测 IP[1:0] ≠ 00
2. ILLI/UNDI——译码阶段
3. MALIGN——地址计算后、访存前
4. 页表异常——TLB/PTW 访存阶段（以下细表）

**页表步进内部优先级**（`P = 0` / 超页缺失 → SPF/GPF 对应位 = 0 → HSJU 不符 → R/W/X 不符；同步 cause 一律 `PTWFAULT`（`1<<15`），每步给出的细节位写入 `cfx_ptw cg8 rc4`（§4.5），`CFXPERM`/`CFXMEM` 不置位）：

1. `ptw_enable = 0` → `CFXMEM`（不发生页表步进；**非 PTW 类**）
2. L1 `P = 0`：`SP = 1`（超页缺失）→ `MISSISP`/`MISSDSP`；`SP = 0` → `MISSIGP`/`MISSDGP`
3. L1 `P = 1`、`SP = 1`、SPF 对应小页位 = 0 → `MISSISPF`/`MISSDSPF`
4. L2 `P = 0`（普通页缺失）→ `MISSIGP`/`MISSDGP`
5. L2 `P = 1`、GPF 对应小页位 = 0 → `MISSIGPF`/`MISSDGPF`
6. HSJU 不符 → `NUPERM`/`NJPERM`/`NSPERM`/`NHPERM`（按当前运行模式选取其一）
7. R/W/X 不符 → `NRPERM`/`NWPERM`/`NXPERM`（按访问类型选取其一：读/写/取指）

取指用 `I` 前缀的细节位、数据读写用 `D` 前缀的细节位。仅触发优先级最高的异常，后续检查不再执行；`excp_cause_id` 为**同步 cause one-hot**：PTW 缺失/权限拒绝恒置 `PTWFAULT`（`1<<15`），细节位在 `cfx_ptw cg8 rc4` 的 16 位 one-hot 位图中（独立寄存器，不占 `excp_cause_id`）。`CFXMEM` 的非页表来源（`ptw_enable = 0`、cfx 空间非法访问/取指、未实现 cfx 的普通 `ld/st`、存储块故障）只置 `CFXMEM`；A/D 回写失败按 §2.2.5 与 §4.5 置 `PTWFAULT` + `cfx_ptw cg8 rc4` 的 `PTWACCERR`（`CFXMEM` = 0），`cause_info` = PTE 物理地址。cfx 访问被来源掩码拒绝（`cfxtrap`/`cfxreg`/`cfxexe`）只置 `CFXPERM`。页表未映射/小页缺失/权限拒绝的 `cause_info` = 访问的 VA，目标均为当前运行模式 monitor（§5.2）；细节位表见 §4.5。

## 3. 共有寄存器设计规范

cg0-cg7 为共有寄存器设计，不同的核芯功能扩展设计规范相同。

### 3.1 cg0 - user mode 寄存器

每个核芯功能扩展中针对用户模式（user）有以下寄存器（cg=0）：

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 0 | 0 | user cfxtrap cfx mask | cfx_⟨cfxname⟩_user_cfxtrap | `0xFFFF_FFFF_FFFF_FFF7`（hmon 自身 `0x7FFF_FFFF_FFFF_FFF7`） | RW | `trap`/`escape` 控制转移，0=允许，1=屏蔽。位索引=源 cfx；自身 cfxha 对应位硬件忽略 |
| 0 | 1 | user cfxmem cfx mask | cfx_⟨cfxname⟩_user_cfxmem | 同上 | RW | 直接 `ld/st` 访问该 cfx 的 SRAM/MMIO，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 0 | 2 | user cfxreg cfx mask | cfx_⟨cfxname⟩_user_cfxreg | 同上 | RW | `cfx2rd`/`cfx2rc` 访问，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 0 | 3 | user cfxexe cfx mask | cfx_⟨cfxname⟩_user_cfxexe | 同上 | RW | 直接跳转/取指进入该 cfx，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 0 | 4–13 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |
| 0 | 14 | user switch run mode | cfx_⟨cfxname⟩_user_switch_run_mode | 2 (S-mode) | RW | 从user陷入时切换的运行模式 |
| 0 | 15 | user excp vector | cfx_⟨cfxname⟩_user_excp_vector | 0 | RW | 从user陷入时的异常向量入口地址 |
| 0 | 16–63 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |

`rc0`–`rc3` 为**四类同步来源 mask**，位索引均为**源 cfxha**，`0=允许`、`1=屏蔽`；`rc4`–`rc13`、`rc16`–`rc63` 保留（访问 ⇒ `CFXREG`）；`rc14`/`rc15` 分别为 `<mode>_switch_run_mode`/`<mode>_excp_vector`。异步来源掩码见**当前运行模式 monitor** 的 `cg15 rc2`（§4.1–§4.4）。访问自身 cfx 时只绕过 cfx 轴（位测试），仍使用当前运行模式对应的寄存器行（模式轴）。

为支持用户程序通过系统调用陷入操作系统内核，硬件应至少支持 `cfx_umon_user_*` 这一组寄存器或 `cfx_smon_user_*` 这一组寄存器。

用户 `trap` 按 cfxha 路由：目标为 `cfx_smon` 时使用 `cfx_smon_user_*`（目标的 `cfxtrap` mask 须允许源 cfx），目标为 `cfx_umon` 时使用 `cfx_umon_user_*`。非 trap 的 U-mode 异常固定进入 `cfx_umon`。

### 3.2 cg1 - jail mode 寄存器

jail mode 为受限用户模式，MVP 阶段与 user mode 行为一致。受限规则（如禁止指令、二阶段翻译等）留待后续版本定义。

每个核芯功能扩展中针对监狱模式（jail）有以下寄存器（cg=1）：

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 1 | 0 | jail cfxtrap cfx mask | cfx_⟨cfxname⟩_jail_cfxtrap | `0xFFFF_FFFF_FFFF_FFF7`（hmon 自身 `0x7FFF_FFFF_FFFF_FFF7`） | RW | `trap`/`escape` 控制转移，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 1 | 1 | jail cfxmem cfx mask | cfx_⟨cfxname⟩_jail_cfxmem | 同上 | RW | 直接 `ld/st` 访问该 cfx，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 1 | 2 | jail cfxreg cfx mask | cfx_⟨cfxname⟩_jail_cfxreg | 同上 | RW | `cfx2rd`/`cfx2rc` 访问，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 1 | 3 | jail cfxexe cfx mask | cfx_⟨cfxname⟩_jail_cfxexe | 同上 | RW | 直接跳转/取指进入该 cfx，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 1 | 4–13 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |
| 1 | 14 | jail switch run mode | cfx_⟨cfxname⟩_jail_switch_run_mode | 2 (supv) | RW | 从jail陷入时切换的运行模式 |
| 1 | 15 | jail excp vector | cfx_⟨cfxname⟩_jail_excp_vector | 0 | RW | 从jail陷入时的异常向量入口地址 |
| 1 | 16–63 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |

### 3.3 cg2 - supv mode 寄存器

每个核芯功能扩展中针对主管模式（supv）有以下寄存器（cg=2）：

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 2 | 0 | supv cfxtrap cfx mask | cfx_⟨cfxname⟩_supv_cfxtrap | `0xFFFF_FFFF_FFFF_FFF7`（hmon 自身 `0x7FFF_FFFF_FFFF_FFF7`） | RW | `trap`/`escape` 控制转移，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 2 | 1 | supv cfxmem cfx mask | cfx_⟨cfxname⟩_supv_cfxmem | 同上 | RW | 直接 `ld/st` 访问该 cfx，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 2 | 2 | supv cfxreg cfx mask | cfx_⟨cfxname⟩_supv_cfxreg | 同上 | RW | `cfx2rd`/`cfx2rc` 访问，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 2 | 3 | supv cfxexe cfx mask | cfx_⟨cfxname⟩_supv_cfxexe | 同上 | RW | 直接跳转/取指进入该 cfx，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 2 | 4–13 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |
| 2 | 14 | supv switch run mode | cfx_⟨cfxname⟩_supv_switch_run_mode | 2 (supv) | RW | 从supv陷入时切换的运行模式 |
| 2 | 15 | supv excp vector | cfx_⟨cfxname⟩_supv_excp_vector | 0 | RW | 从supv陷入时的异常向量入口地址 |
| 2 | 16–63 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |

### 3.4 cg3 - hypv mode 寄存器

每个核芯功能扩展中针对超管模式（hypv）有以下寄存器（cg=3）。这部分寄存器的读写，只有当前运行环境是 hypv 时才能进行，否则触发 CFXREG 异常。

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 3 | 0 | hypv cfxtrap cfx mask | cfx_⟨cfxname⟩_hypv_cfxtrap | `0xFFFF_FFFF_FFFF_FFF7`（hmon 自身 `0x7FFF_FFFF_FFFF_FFF7`） | RW | `trap`/`escape` 控制转移，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 3 | 1 | hypv cfxmem cfx mask | cfx_⟨cfxname⟩_hypv_cfxmem | 同上 | RW | 直接 `ld/st` 访问该 cfx，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 3 | 2 | hypv cfxreg cfx mask | cfx_⟨cfxname⟩_hypv_cfxreg | 同上 | RW | `cfx2rd`/`cfx2rc` 访问，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 3 | 3 | hypv cfxexe cfx mask | cfx_⟨cfxname⟩_hypv_cfxexe | 同上 | RW | 直接跳转/取指进入该 cfx，0=允许，1=屏蔽。位索引=源 cfx；自身对应位忽略 |
| 3 | 4–11 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |
| 3 | 12 | hypv cg reg delegation | cfx_⟨cfxname⟩_hypv_cg_reg_deleg | 全1 | RW | cg访问授权，bit=0时允许supv访问。bit3固定为1 |
| 3 | 13 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |
| 3 | 14 | hypv switch run mode | cfx_⟨cfxname⟩_hypv_switch_run_mode | 3 (hypv) | RW | 从hypv陷入时切换的运行模式 |
| 3 | 15 | hypv excp vector | cfx_⟨cfxname⟩_hypv_excp_vector | 该 cfx 内部 SRAM 的起始地址（无内部 SRAM 者由平台/实现定义） | RW | 从hypv陷入时的异常向量入口地址；**写入忽略低 2 位**（`value[1:0] ← 0`，按 4 字节对齐落盘），不产生异常 |
| 3 | 16–63 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |

`rc0`–`rc3` 为四类同步来源 mask，位索引=源 cfx，`0=允许`、`1=屏蔽`，自身只绕过 cfx 轴；`rc4`–`rc11`、`rc13`、`rc16`–`rc63` 保留（访问 ⇒ `CFXREG`）；`rc12` 为 `hypv_cg_reg_deleg`（cg 级授权位图，见上表）；`rc14`/`rc15` 分别为 `hypv_switch_run_mode`/`hypv_excp_vector`。`cfx0`–`cfx3` 的 `cg15 rc2` 为 `cfx_<monitor>_async_intr_mask`（本运行模式的异步来源掩码，位索引 = 源 cfxha，`0=允许`/`1=屏蔽`，复位全 1）；`cg15 rc3` 保留（访问 ⇒ `CFXREG`）；见 §4.1–§4.4。

`rc15`（`hypv_excp_vector`）的初值与写入：

- **初值**：该 cfx **内部 SRAM 的起始地址**（由平台规范规定，本测试机见 `Kaiwu`）；**无内部 SRAM 的 cfx**（如 `cfx_power` 的 BootROM、`cfx_jmon`）由平台/实现定义。有内部 SRAM 的 cfx，其 HBI 初始化入口应位于该 SRAM 起始（即初值所指），据此满足 HBI §3「各 cfx 的 `hypv_excp_vector` 复位值应指向其 HBI 初始化入口」。
- **写入忽略低 2 位**：`value[1:0] ← 0`（4 字节对齐落盘），**不产生异常**；读回为落盘值（低 2 位为 0）。

### 3.5 cg4 - 同步异常现场寄存器

每个核芯功能扩展都有以下同步异常现场寄存器（cg=4）。`rc0`–`rc5` 为入口记录与原因字段，`rc6`–`rc63` 保留（访问 ⇒ `CFXREG`）。

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 4 | 0 | prev run mode | cfx_⟨cfxname⟩_excp_prev_run_mode | 0 | HW/RO | 异常前运行模式（入口记录）；硬件进入时写，软件只读，写入 ⇒ `CFXREG` |
| 4 | 1 | prev cfx code | cfx_⟨cfxname⟩_excp_prev_cfx_code | 0 | HW/RO | 异常前当前核芯功能扩展编号（入口记录）；硬件进入时写，软件只读，写入 ⇒ `CFXREG` |
| 4 | 2 | prev intr mask | cfx_⟨cfxname⟩_excp_prev_intr_mask | 0 | HW/RO | 进入前运行模式 monitor 的 `cg15 rc2` 快照（入口记录）；硬件进入时写，软件只读，写入 ⇒ `CFXREG` |
| 4 | 3 | excp cause ip | cfx_⟨cfxname⟩_excp_cause_ip | 0 | HW/RO | 触发同步异常的指令指针（入口记录，原 `excp_cause_ip`）；硬件进入时写，软件只读，写入 ⇒ `CFXREG` |
| 4 | 4 | excp cause id | cfx_⟨cfxname⟩_excp_cause_id | 0 | HW | 异常原因编号（64 位：`[15:0]` 为同步 cause one-hot，`[31:16]` 与 `[63:32]` 保留；异步源不占 `excp_cause_id`），硬件在异常进入时写入 |
| 4 | 5 | excp cause info | cfx_⟨cfxname⟩_excp_cause_info | 0 | HW | 发生异常的辅助信息（地址类原因恒为地址，见下） |
| 4 | 6–63 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |

`cg4` 是**同步**进入的现场：同步进入（含 `trap`）写目标 cfx 的 `rc0`–`rc5`；异步进入只写 `cfx_hart cg15` 的入口记录与 `cfx_hart` 自己的 `cg5 rc0`–`rc3`，不写 `cg4`（§4.7、§5.3）。**进入即屏蔽**：硬件在保存进入前运行模式 monitor 的 `cg15 rc2` 快照后，把**进入后运行模式 monitor 的 `cg15 rc2`** 全置 1（`trap` 与其它同步异常同规则），软件保存完现场后再按策略开部分源（§5.2）。`rc6` 及以上全部保留，任何访问 ⇒ `CFXREG`。

**异常原因编号 `cfx_⟨cfxname⟩_excp_cause_id`**（64 位）：

- `[15:0]`：**同步 cause one-hot**。每个**非保留** cfx 统一包含 `1<<0 CFXTRAP`、`1<<1 CFXMEM`、`1<<2 CFXREG`、`1<<3 CFXESC`、`1<<7 CFXPERM`；`cfx0`–`cfx3`（monitor）另有 `1<<8 ILLI`、`1<<9 UNDI`、`1<<10 RASOF`、`1<<11 RASUF`、`1<<12 MALIGN`、`1<<13 IALIGN`。`1<<15 PTWFAULT` 为**页表故障的同步 cause**（不属于各 cfx 的固定五项），目标为当前运行模式 monitor（细节见 §4.5）。`1<<4`–`1<<6`、`1<<14` 保留。表中未列出的位若被硬件错误触发，表示该核芯功能扩展出现不可恢复的错误。
- `[31:16]`：保留（异步源标识不占 `excp_cause_id`，源身份 = 源 cfxha）。
- `[63:32]`：保留，必须全 0。PTW 故障的细节不在本寄存器，而在 `cfx_ptw cg8 rc4`（§4.5）。

**`PTWFAULT` 与 `PTWACCERR` 的分工**：`PTWFAULT` = `excp_cause_id` 的 `1<<15`（同步原因）；`PTWACCERR` = `cfx_ptw cg8 rc4` 的 bit15（PTE 物理访问/回写失败子原因）。二者不得互换或混写：不得把 `PTWACCERR` 写进异常原因表，也不得把 `PTWFAULT` 当作 `cg8 rc4` 的位名。

**地址类原因的 `excp_cause_info` 恒为地址**（一个 cause 只有一种 info 类型，处理程序不按位再分支）：

- `CFXMEM`（非 PTW 核内访存）：**被访问的核内地址**。
- `PTWFAULT`：缺失/小页缺失/权限拒绝 = **访问的 VA**；`cfx_ptw cg8 rc4` 的 `PTWACCERR` = **PTE 物理地址**。
- `CFXPERM`（cfx 来源掩码拒绝）：`cfxmem` 轴拒绝 = **访存地址**；`cfxexe` 拒绝 = **目标 IP**；`cfxtrap`/`cfx2rd`/`cfx2rc` 的来源掩码拒绝 = **触发指令的地址**，与 `excp_cause_ip` 同值——这是**刻意的统一**（不是冗余或错误），使处理程序在任一 `CFXPERM` 下都按地址解释 `info`。

其它 cause 的 `cause_info` 语义见各核芯功能扩展的异常原因表。

### 3.6 cg5 - 退出异常现场寄存器

每个核芯功能扩展都有以下退出异常现场寄存器（cg=5）。`rc0`–`rc3` 为**出口意图**：进入时硬件按 `cg4 rc0`–`rc3`（同步）或异步入口记录（异步，写入 `cfx_hart`）复制一份，软件可改写；`escape` 只认这一份。`rc4`–`rc63` 保留（访问 ⇒ `CFXREG`）。

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 5 | 0 | escape run mode | cfx_⟨cfxname⟩_excp_escape_run_mode | 0 | HW/RW | 出口意图：返回到的运行模式；进入时硬件复制，软件可改写 |
| 5 | 1 | escape cfx code | cfx_⟨cfxname⟩_excp_escape_cfx_code | 0 | HW/RW | 出口意图：返回到的当前核芯功能扩展编号；进入时硬件复制，软件可写 |
| 5 | 2 | escape intr mask | cfx_⟨cfxname⟩_excp_escape_intr_mask | 全 1 | HW/RW | 出口意图：返回到的运行模式 monitor 的 `cg15 rc2` 快照；进入时硬件复制，软件可写；复位全 1（fail-safe，默认屏蔽所有异步源） |
| 5 | 3 | escape ip | cfx_⟨cfxname⟩_excp_escape_ip | 0 | HW/RW | 出口意图：返回到的指令指针；进入时硬件复制，软件可写 |
| 5 | 4–63 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |

`cg5` 只承载出口意图；入口记录与原因字段在 `cg4`（§3.5）。`rc4` 及以上全部保留（访问 ⇒ `CFXREG`）。`escape` 按 `rc2` **整字恢复**目标运行模式 monitor 的 `cg15 rc2`；跨模式 continuation 由软件在 `escape` 前重写出口意图（`rc0`–`rc3`），不把入口保存的旧 mask 套到目标模式行（§5.4）。

### 3.7 cg6 - 内部空间描述寄存器

每个核芯功能扩展用 cg6 描述自身的核内空间（§2.1 的 42 位内部地址空间）。每 **4 个 rc 描述一个空间**，空间块编号 `i = 0..15`，共 **16 块**，正好用完 `rc0–rc63`（`rc = 4i + 0..3`）。

- `rc4i+0`（描述字）：`bit0 = exists`；`bit1 = SRAM`、`bit2 = ROM`、`bit3 = MMIO`、`bit4 = DRAM`、`bit5 = OTHER`（存在时 one-hot）；其余位保留、读 0。
- `rc4i+1`（start）：42 位内部起始偏移；该空间的完整核内地址 = `(cfxha << 42) | start`。
- `rc4i+2`（size）：空间字节数；须满足 `start + size ≤ 2^42`。
- `rc4i+3`（attr）：`bit0 = R`、`bit1 = W`、`bit2 = X`、`bit3 = cacheable`、`bit4 = shareable`、`bit5 = volatile/device`；其余位保留、读 0。
- `exists = 1` 时 `start` 的**低 16 位必须为 0**（64 KiB 对齐）；该约束是对软件可见空间块描述的静态要求，平台分配的每个空间块起始偏移都须满足。
- `exists = 0` 时 `start`/`size`/`attr` 读 0；`exists = 1` 时类型位恰好一个为 1（实现须静态保证，不存在软件可写的非法编码）。
- 未实现的空间填 `exists = 0`；实现须静态给出 16 块表。
- cg6 **全部只读**；对任意 cg6 rc 的写访问触发 `CFXREG`。
- cg6 只描述空间，**不做传输控制**；核内存储块批量传输指令仍为已删除指令，不再定义其行为。

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 6 | 4i+0 | space desc | cfx_⟨cfxname⟩_space_desc[i] | HW | RO | 空间块 `i`（`i = 0..15`）描述字：bit0=exists；bit1=SRAM；bit2=ROM；bit3=MMIO；bit4=DRAM；bit5=OTHER（exists=1 时 one-hot）；其余位保留读 0 |
| 6 | 4i+1 | space start | cfx_⟨cfxname⟩_space_start[i] | HW | RO | 空间块 `i` 的 42 位内部起始偏移；完整核内地址由 (cfxha << 42) 与该 start 拼接；exists=1 时低 16 位必须为 0（64 KiB 对齐）；exists=0 时读 0 |
| 6 | 4i+2 | space size | cfx_⟨cfxname⟩_space_size[i] | HW | RO | 空间块 `i` 的字节数；须满足 start + size ≤ 2^42；exists=0 时读 0 |
| 6 | 4i+3 | space attr | cfx_⟨cfxname⟩_space_attr[i] | HW | RO | 空间块 `i` 的属性：bit0=R；bit1=W；bit2=X；bit3=cacheable；bit4=shareable；bit5=volatile/device；其余位保留读 0；exists=0 时读 0 |

### 3.8 cg7 - 核芯功能扩展配置与暂存寄存器

每个核芯功能扩展的 `cg7 rc0`–`rc6` 为配置/计数寄存器，`rc7`–`rc47` 保留（访问 ⇒ `CFXREG`），`rc48`–`rc63` 为暂存寄存器区。

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 7 | 0 | cfx cfx_id | cfx_⟨cfxname⟩_cfx_id | HW | RO | 核芯功能扩展标识符 |
| 7 | 1 | cfx version | cfx_⟨cfxname⟩_version | HW | RO | 版本号 |
| 7 | 2 | cfx trap num | cfx_⟨cfxname⟩_trap_num | 0 | HW | trap 指令陷入该核芯功能扩展的次数 |
| 7 | 3 | cfx excp sync num | cfx_⟨cfxname⟩_excp_sync_num | 0 | HW | 除 trap 外同步异常陷入该核芯功能扩展的次数 |
| 7 | 4 | cfx excp async num | cfx_⟨cfxname⟩_excp_async_num | 0 | HW | 异步中断陷入该核芯功能扩展的次数 |
| 7 | 5 | cfx escape num | cfx_⟨cfxname⟩_escape_num | 0 | HW | escape 退出该核芯功能扩展的次数 |
| 7 | 6 | cfx scratch regs num | cfx_⟨cfxname⟩_scratch_regs_num | 2 | HW | 暂存寄存器总数 N（范围 2..16） |
| 7 | 7–47 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |
| 7 | 63−(N−1)…63 | scratch regs | — | 未定义 | RW | 暂存寄存器（软件用），分配窗口 = 最高 N 个 rc（`rc = 64−N … 63`）；无符号别名，按 `cg7` + `rc` 访问 |

**暂存寄存器分配**：`cfx_⟨cfxname⟩_scratch_regs_num`（`cg7 rc6`）= N，范围 **2..16**；N 表示 scratch **总数**，从 `rc63` 向下连续分配——N=2 ⇒ `rc63`/`rc62`，N=3 ⇒ `rc63`/`rc62`/`rc61`，N=16 ⇒ `rc63..rc48`。语义沿用暂存寄存器：RW、初值未定义、软件自用。访问**未分配**的槽（`rc48..63` 中不在窗口内的 rc）或 `rc7..47` ⇒ `CFXREG`。reserved cfx 不实现本寄存器组，访问仍 ⇒ `CFXREG`。

## 4. 专有寄存器设计规范

cg8-cg63 为专有寄存器设计，不同的核芯功能扩展设计规范不同。此外，不同核芯功能扩展的异常编号不同，也在这部分分别说明。

### 4.1 cfx_umon - user monitor

**专有寄存器表**

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 15 | 2 | async intr mask | cfx_umon_async_intr_mask | 全1 | RW | 本运行模式的异步来源掩码；位索引 = 源 cfxha（TIMER=15、PMEM_DMA=32、BLK=33、UART=61），0=允许、1=屏蔽；异步进入判定时按**当前运行模式**取对应 monitor 的该寄存器求值（§5.3） |
| 15 | 3 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |

`cg8 rc1` 保留（访问 ⇒ `CFXREG`）。进入（同步异常、`trap`、异步）时硬件先把进入前运行模式 monitor 的该值抄入目标 cfx 的 `cg4 rc2`/`cg5 rc2`（异步为 `cfx_hart cg15 rc2`），再把**进入后运行模式 monitor 的该值全置 1**；`escape` 按目标 cfx 的 `cg5 rc2` **整字恢复**目标运行模式 monitor 的该值（§5.1/§5.4）。

**异常原因表**

| excp cause id | 名称      | 触发条件      | 是否可屏蔽 | excp cause info                |
| --------   | ------  | --------- | ---------- | ---------                   |
| `1 << 0`   | CFXTRAP | 功能调用      | 否 | 指令编码                        |
| `1 << 1`   | CFXMEM  | 非 PTW 的核内访存故障 | 否 | 被访问的核内地址 |
| `1 << 2`   | CFXREG   | 非法核芯功能扩展寄存器访问 | 否 | 指令编码         |
| `1 << 3`   | CFXESC   | escape 帧或目标错误 | 否 | 指令编码         |
| `1 << 7`   | CFXPERM  | cfx 来源掩码拒绝 | 否 | 地址：`cfxmem` 轴拒绝 = 访存地址；`cfxexe` 拒绝 = 目标 IP；`cfxtrap`/`cfx2rd`/`cfx2rc` 拒绝 = 触发指令地址（与 `excp_cause_ip` 同值） |
| `1 << 8`   | ILLI    | 非法指令      | 否 | 指令编码                        |
| `1 << 9`   | UNDI    | 未定义指令     | 否 | 指令编码                        |
| `1 << 10`  | RASOF   | RAS上溢     | 否 | 准备压栈的返回地址                   |
| `1 << 11`  | RASUF   | RAS下溢     | 否 | 全零（无效）                      |
| `1 << 12`  | MALIGN  | 非对齐访存    | 否 | 访存地址                        |
| `1 << 13`  | IALIGN  | 取指未对齐    | 否 | IP 值                          |
| `1 << 15`  | PTWFAULT | 页表缺失/小页缺失/权限拒绝/PTE 访问失败 | 否 | 缺失与权限 = 访问的 VA；PTE 访问失败 = PTE 物理地址（细节见 §4.5） |

### 4.2 cfx_jmon - jail monitor

**专有寄存器表**

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 15 | 2 | async intr mask | cfx_jmon_async_intr_mask | 全1 | RW | 本运行模式的异步来源掩码；位索引 = 源 cfxha，0=允许、1=屏蔽；异步进入判定时按当前运行模式取对应 monitor 的该寄存器求值（§5.3） |
| 15 | 3 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |

`cg8 rc1` 保留（访问 ⇒ `CFXREG`）。

异常原因编码与 cfx_umon 一致；地址类原因的 `cause_info` 恒为地址，位图见 §3.6。

### 4.3 cfx_smon - supervisor monitor

**专有寄存器表**

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 15 | 2 | async intr mask | cfx_smon_async_intr_mask | 全1 | RW | 本运行模式的异步来源掩码；位索引 = 源 cfxha，0=允许、1=屏蔽；异步进入判定时按当前运行模式取对应 monitor 的该寄存器求值（§5.3） |
| 15 | 3 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |

`cg8 rc1` 保留（访问 ⇒ `CFXREG`）。

异常原因编码与 cfx_umon 一致；地址类原因的 `cause_info` 恒为地址，位图见 §3.6。

### 4.4 cfx_hmon - hypervisor monitor

**专有寄存器表**

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 15 | 2 | async intr mask | cfx_hmon_async_intr_mask | 全1 | RW | 本运行模式的异步来源掩码；位索引 = 源 cfxha，0=允许、1=屏蔽；异步进入判定时按当前运行模式取对应 monitor 的该寄存器求值（§5.3） |
| 15 | 3 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |

`cg8 rc1` 保留（访问 ⇒ `CFXREG`）。

hmon 为 hypv 下的同步异常处理核芯功能扩展，处理 hypv 下的同步异常。hmon 核芯功能扩展的寄存器的读写，只有当前运行环境是 hypv 时才能进行，否则触发 CFXREG 异常。

异常原因编码与 cfx_umon 一致（表见 §4.1）；地址类原因的 `cause_info` 与位图见 §3.6。

### 4.5 cfx_ptw - page table walker

**专有寄存器表**

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 8 | 8 | ptw enable | cfx_ptw_enable | 0 | RW | PTW 使能：0=关闭（`addr[47:42] = 0` 的访存触发 CFXMEM，TLB 旁路），1=开启（先查 TLB，未命中走页表）。写 1 不隐含 TLB invalidate |
| 9 | 0 | ptw ptbr | cfx_ptw_ptbr | 0 | RW | 唯一 PTBR（单份，无数组）：只存 `PPN[55:16]`；`[15:0]` 强制为 0（64KiB 对齐），`[63:56]` 保留为 0；无 valid 位 |
| 12 | 0 | tlb control | cfx_ptw_tlb_control | 0 | WO | TLB 失效/回写命令（写即同步执行，无完成状态）：`[1:0]` 操作 = `00=none`/`01=clean`/`10=invalid`/`11=flush`；`[3:2]` 地址范围 = `00=all`/`01=VA`/`10=range`/`11=reserved`；`bit4=ASID_ANY`；其余保留 |
| 12 | 1 | tlb asid | cfx_ptw_tlb_asid | 0 | RW | 当前地址空间标识 ASID：`[15:0]`（16 位，所有值可用），`[63:16]` 读 0 |
| 12 | 2 | tlb addr start | cfx_ptw_tlb_addr_start | 0 | RW | 失效操作的起始虚拟地址（`VA[41:0]`） |
| 12 | 3 | tlb addr size | cfx_ptw_tlb_addr_size | 0 | RW | 失效操作的地址范围大小（字节） |
| 8 | 4 | ptw fault detail | — | 0 | HW | PTW 故障细节（16 位 one-hot，`[63:16]` 保留读 0）；硬件在 PTW 故障时写入，软件只读；按 `cfx2rd cfx_ptw, cg8, rc4` 访问；位映射见下 |

PTE 格式、两级页表步进、HSJU/R/W/X 页权限与异常优先级见 §2.2.1–§2.2.6。TLB 并入本核芯功能扩展：没有独立的 TLB 核芯功能扩展，也没有 `tlb_enable`/`tlb_exist`；TLB 命中时产生的异常按当前运行模式 monitor 路由（见 §2.2.6、§5.2）。所有 PTW 故障统一为同步 cause `PTWFAULT`（`1<<15`），细节位在本 cfx 的 `cg8 rc4`；不得把 `PTWFAULT` 当作 `cg8 rc4` 的位名，也不得把 `PTWACCERR` 写进异常原因表。

**PTW 故障细节（`cg8 rc4`，one-hot）**

| 位 | 名称 | 触发条件 |
|----|------|---------|
| bit0 | MISSIGP | 取指：L1 `P = 0` 且 `SP = 0`，或 L2 `P = 0`（普通页缺失） |
| bit1 | MISSISP | 取指：L1 `P = 0` 且 `SP = 1`（超页缺失） |
| bit2 | MISSIGPF | 取指：L2 `P = 1` 且 GPF 对应小页位 = 0（普通页小页缺失） |
| bit3 | MISSISPF | 取指：L1 `P = 1`、`SP = 1` 且 SPF 对应小页位 = 0（超页小页缺失） |
| bit4 | MISSDGP | 数据读写：L1 `P = 0` 且 `SP = 0`，或 L2 `P = 0` |
| bit5 | MISSDSP | 数据读写：L1 `P = 0` 且 `SP = 1`（超页缺失） |
| bit6 | MISSDGPF | 数据读写：L2 `P = 1` 且 GPF 对应小页位 = 0 |
| bit7 | MISSDSPF | 数据读写：L1 `P = 1`、`SP = 1` 且 SPF 对应小页位 = 0 |
| bit8 | NUPERM | HSJU 的 `U` 位 = 0 且当前运行模式为 `user` |
| bit9 | NJPERM | HSJU 的 `J` 位 = 0 且当前运行模式为 `jail` |
| bit10 | NSPERM | HSJU 的 `S` 位 = 0 且当前运行模式为 `supv` |
| bit11 | NHPERM | HSJU 的 `H` 位 = 0 且当前运行模式为 `hypv` |
| bit12 | NRPERM | 读访问且页的 `R` = 0 |
| bit13 | NWPERM | 写访问且页的 `W` = 0 |
| bit14 | NXPERM | 取指且页的 `X` = 0 |
| bit15 | PTWACCERR | PTE 物理访问/回写失败（含 `clean`/`flush`/条目替换的 A/D 回写失败；原 `ADWBFAIL`） |

硬件每次 PTW 故障只置上述一位；`cause_info` 为地址（缺失/权限 = 访问的 VA，`PTWACCERR` = PTE 物理地址）。读到 0 或多位时的处理由软件定义。

**TLB 与 ASID**

- TLB 条目保存虚拟页、页大小、ASID、`G`、PPN、HSJU、R/W/X、SPF/GPF 与本地 A/D；条目数、组织与替换策略由实现决定。
- `ptw_enable = 1` 时 TLB 参与查找，`ptw_enable = 0` 时地址转换整体旁路（TLB 不参与）；复位时 TLB 为空，`cfx_ptw_tlb_asid = 0`。
- 匹配条件 = `(ASID 匹配) AND (地址匹配)`：条目的虚拟页覆盖被访问地址；`G = 0` 时条目 ASID 须等于 `cfx_ptw_tlb_asid`，`G = 1` 时跨 ASID 匹配。
- 命中时不重读 PTE；miss 走页表步进，只有 PTE 有效且全部检查通过才填充。替换带未回写 A/D 的条目时须先回写。
- 写 PTBR、写 ASID、写 `ptw_enable` 都不隐含 TLB 失效（§2.2.5）。

**A/D 维护与回写**

- 条目填充：`A_local = PTE.A`、`D_local = PTE.D`、`A_dirty = D_dirty = 0`（填充本身不产生回写）。
- 读/取指命中且权限通过：`A_local = 0` ⇒ `A_local = 1`、`A_dirty = 1`；写命中且权限通过：`A_local = 0` ⇒ `A_local = 1`、`A_dirty = 1`，且 `D_local = 0` ⇒ `D_local = 1`、`D_dirty = 1`。
- 缺页/权限失败：不更新 A/D，不填充条目。
- 回写只把挂起的 `A`/`D` 位做**原子 OR** 写入 PTE（保留其他字段）；回写成功后清挂起位。页表页必须可写；回写失败（PTE 物理访问/写失败）为 `PTWFAULT` + `cfx_ptw cg8 rc4` 的 `PTWACCERR`（`CFXMEM` = 0），`cause_info` = PTE 物理地址，失败条目保留。软件清 A/D 后必须显式失效对应条目。

**失效接口（正交语义）**

- `cfx_ptw_tlb_control` 的三个维度互相独立：操作（`[1:0]`）、地址范围（`[3:2]`）、ASID（`bit4` = `ASID_ANY`，`1` = 所有 ASID，`0` = 匹配 `cfx_ptw_tlb_asid`）。
- **判序**：先判操作（`[1:0]`），再判地址范围与操作数。
  - `00 = none`：**无条件 no-op**——不报异常，且不检查地址范围编码与 `size`（`地址范围 = 11` 或 `range` 且 `size = 0` 在该操作下同样不报异常）；`ASID_ANY`/start/size 均被忽略。
  - `01 = clean`：回写 A/D，保留条目。`10 = invalid`：只删除条目，不回写。`11 = flush`：回写 A/D 后删除条目；回写失败时**不删除该条目**，为 `PTWFAULT` + `cfx_ptw cg8 rc4` 的 `PTWACCERR`（`CFXMEM` = 0，`cause_info` = PTE 物理地址）。这三种操作才校验地址范围编码。
- 地址范围（仅 `clean`/`invalid`/`flush` 生效）：`00 = all` 忽略 start/size；`01 = VA` 只匹配包含 `tlb_addr_start` 的条目（忽略 size）；`10 = range` 匹配与 `[start, start+size)` 相交的条目；`11 = reserved` 或 `range` 且 `size = 0` ⇒ `CFXREG`（非法操作数）。
- ASID 维度与 `G`：`ASID_ANY = 1` 时包含 `G = 1` 的条目；`ASID_ANY = 0` 时只处理 `G = 0` 且 ASID 匹配的条目，**不碰 `G` 条目**。
- 正常完成（含 `none`）不产生异常；只有 `clean`/`invalid`/`flush` 的非法编码/操作数触发 `CFXREG`。

**异常原因表**

| excp cause id | 名称     | 触发条件      | 是否可屏蔽 | excp cause info |
| --------   | ------ | --------- | ---------- | ---------    |
| `1 << 0`   | CFXTRAP  | 功能调用      | 否 | 指令编码         |
| `1 << 1`   | CFXMEM   | 非 PTW 的核内访存故障 | 否 | 被访问的核内地址 |
| `1 << 2`   | CFXREG   | 非法核芯功能扩展寄存器访问 | 否 | 指令编码         |
| `1 << 3`   | CFXESC   | escape 帧或目标错误 | 否 | 指令编码         |
| `1 << 7`   | CFXPERM  | cfx 来源掩码拒绝 | 否 | 地址（同 §3.5） |

`cfx_ptw` 的页表故障不进入本表：统一为同步 cause `PTWFAULT`（`1<<15`）进入当前运行模式 monitor，细节位在 `cg8 rc4`（见上），`cause_info` 恒为地址；`CFXMEM`/`CFXPERM` 均为 0。表中未列出的位为保留。

### 4.6 cfx_cache - cache organization

`cfx_cache` 管理本 hart 的指令 cache（I）与数据 cache（D）。cache 以**物理地址（PA）**为键（不是按 VA 索引），故控制字没有 ASID 维度；cache 的容量、行大小、组数与替换策略由实现决定。

**专有寄存器表**

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 8 | 0 | cache exist | cfx_cache_exist | — | RO | 硬件设置：bit0 = 有 I-cache；bit1 = 有 D-cache；其余位保留、读 0 |
| 8 | 8 | cache enable | cfx_cache_enable | 同 cache_exist | RW | 软件配置：bit0 = I、bit1 = D，0 = 关闭、1 = 开启；复位后每一位等于对应的 cache_exist 位（已存在的 I/D cache 默认开启）；cache_exist 位为 0 的位置写 1 无效果、读回 0；其余位保留、读 0 |
| 8 | 9 | cache ctrl | cfx_cache_ctrl | 0 | WO | `[1:0]` 操作 = `00 = none`、`01 = clean`、`10 = invalidate`、`11 = flush`；`[3:2]` 范围 = `00 = all`、`01 = PA 单行`、`10 = PA 区间`、`11 = reserved`；`[15:14]` 选择（bit15 = I、bit14 = D）；其余位保留、写忽略 |
| 8 | 10 | cache addr start | cfx_cache_addr_start | 0 | RW | 维护范围的起始物理地址（完整 `PA[55:0]`）；`[63:56]` 保留、读 0、写忽略 |
| 8 | 11 | cache addr size | cfx_cache_addr_size | 0 | RW | 维护范围的字节数（`PA 区间` 用，其它范围忽略） |

`cg8` 的其余 rc 保留，读写触发 `CFXREG`。

**维护命令语义**

`cfx_cache_ctrl` 是写即执行的命令寄存器（WO，无完成状态位）；该写指令**同步完成**——指令返回即生效，其后的访存必见维护结果。

- **判序**：先判 `[15:14]` 选择位、再判 `[1:0]` 操作，最后才判 `[3:2]` 范围与操作数。
  - `[15:14] = 00`（两侧都不选）：**无条件 no-op**，不报异常，且**不检查**范围编码与 `addr_size`。
  - `[1:0] = 00`（`none`）：**无条件 no-op**，不报异常，且**不检查**范围编码与 `addr_size`；`addr_start`/`addr_size`/选择位均被忽略。
  - 只有「选中至少一侧」且操作不是 `none` 时才校验范围编码与 `addr_size`。
- **非法编码/操作数**（仅在需要校验时）：`[3:2] = 11`（reserved），或 `[3:2] = 10`（`PA 区间`）且 `addr_size = 0` ⇒ `CFXREG`（`cause_info` = 指令编码）。
- **三档范围**（仅在被选中且操作非 `none` 时生效）：`all` 忽略 `addr_start`/`addr_size`，作用于被选中一侧的全部 cache；`PA 单行` 只作用于**包含** `addr_start` 的那个 cache 行（忽略 `addr_size`）；`PA 区间` 作用于与 `[addr_start, addr_start + addr_size)` **相交**的 cache 行。三档的范围匹配一律按 **56 位物理地址**逐位比较（`addr_start` 即完整 PA，见下表 `cg8 rc10`）。
- **两侧的三种操作**：
  - **I 侧**：`clean` = no-op（I-cache 无 dirty 状态）；`invalidate` = 丢弃；`flush` 等价 `invalidate`。
  - **D 侧**：`clean` = 写回并清 dirty；`invalidate` = 丢弃（其中的脏数据随之丢失，**不写警告、不报异常**）；`flush` = 写回后丢弃。
- **两侧全选的判序**：`[15:14] = 11` 时先处理 I 侧、再处理 D 侧；两侧各自按所选范围匹配，互相独立。
- **使能**：`cfx_cache_enable` 对应位 = 0 时，该侧**不被维护**（`clean`/`invalidate`/`flush` 对该侧都无效果、不改变其内容）；编码与 `addr_size` 的校验**不受使能影响**（仍按上文判序执行，非法即 `CFXREG`）。
- **不适用地址**：`addr_start`（`PA 区间` 时连同整个区间）落在不可缓存或 MMIO/device 的 PA 上时，命令对该部分**无效果、不报异常**——判定依据是 `cg6` 空间描述（`attr.cacheable = 0`，或空间类型为 MMIO，见 §3.7）；内存窗口（`addr[47:42] = 0`）没有 `cg6` 空间描述，其可缓存性由实现决定。区间跨越可缓存与不可缓存部分时，只作用于可缓存部分。
- **per-hart**：`cfx_cache` 的寄存器与维护命令都是 per-hart 状态，命令只作用于执行该写指令的 hart；跨 hart 的维护传播与一致性不在本节定义。
- **与 DMA 的关系**：`cfx_pmem` 的 DMA 与 D-cache **不保证硬件一致性**，软件须在 DMA 前后自行 `clean`/`invalidate`；顺序、时机与粒度见 §4.8。
- **正常完成不报异常**：`none`、两侧都不选、`cache_enable` 对应位为 0（该侧不被维护）这几种情形，以及各操作的正常路径，都不产生异常；非法编码仍按上文报 `CFXREG`；`cfx_cache` 自身只报下表的 `CFXTRAP`/`CFXESC`，不新增异常原因，也不因 `invalidate` 丢脏数据报任何异常。

**异常原因表**

| excp cause id | 名称     | 触发条件      | 是否可屏蔽 | excp cause info |
| --------   | ------ | --------- | ---------- | ---------    |
| `1 << 0`   | CFXTRAP  | 功能调用      | 否 | 指令编码         |
| `1 << 1`   | CFXMEM   | 访问核内地址空间或内部存储块故障（非 PTW） | 否 | 访存地址 |
| `1 << 2`   | CFXREG   | 非法核芯功能扩展寄存器访问 | 否 | 指令编码         |
| `1 << 3`   | CFXESC   | escape 帧或目标错误 | 否 | 指令编码         |
| `1 << 7`   | CFXPERM  | cfx 来源掩码拒绝 | 否 | 地址（同 §3.5） |

### 4.7 cfx_hart - hart management

管理独立的指令流水线（hart）。多核时每个 hart 有独立的 cfx_hart。

**专有寄存器表**

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 8 | 0 | current run mode | cfx_hart_current_run_mode | — | RO | 当前运行模式（2 位，只读视图） |
| 8 | 1 | current cfx code | cfx_hart_current_cfx_code | — | RO | 当前核芯功能扩展编号（6 位，只读视图） |
| 8 | 2 | — | — | — | — | 保留（访问 ⇒ `CFXREG`） |
| 8 | 3 | hart id | cfx_hart_hart_id | — | RO | 硬件设置，hart 编号（0-based） |
| 8 | 4 | cycle | cfx_hart_cycle | 0 | RO | 本地周期数（64 位） |
| 8 | 5 | insn | cfx_hart_insn | 0 | RO | 退休指令数（64 位） |
| 8 | 6–63 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |
| 15 | 0–15 | 异步入口记录寄存器组 | — | — | — | `cfx_hart` 专有；`rc0`–`rc5` 入口记录、`rc14`/`rc15` 配置，其余保留（访问 ⇒ `CFXREG`），逐项见下表 |
| 16 | 0 | timer ctrl | cfx_hart_timer_ctrl | 0 | RW | bit0=ENABLE；其余位保留、读 0、写忽略 |
| 16 | 1 | timer cmp | cfx_hart_timer_cmp | 0 | RW | 64 位定时器比较值（绝对时间，单位同 cfx_time_value）；写入只重新 arm deadline |
| 16 | 16 | timer mask | cfx_hart_timer_mask | 全1 | RW | 定时器子事件掩码：bit0 = cmp 到期事件，`1=屏蔽`、`0=允许`；复位全 1；保留位读 0/写忽略 |
| 16 | 17 | timer pending | cfx_hart_timer_pending | 0 | RO | 定时器子事件 pending：bit0 = cmp 到期事件；事件置位、**ack 才清**、异步进入不清；保留位读 0 |
| 16 | 18 | timer ack | cfx_hart_timer_ack | 0 | RW | W1C：写 1 清 `rc17` 对应位；读 0；对已清位写 1 为 no-op，保留位写 1 忽略 |

`cg8` 的已定义字段全部只读：`rc0`/`rc1` 给当前运行模式与当前 cfx 的只读视图，`rc3`–`rc5` 为 hart id/cycle/insn；保留 rc（含 `rc2`）任何访问 ⇒ `CFXREG`。不提供 current intr mask 寄存器，需要时先读 `rc0` 再读对应 monitor 的 `cg15 rc2`。`cg16` 只在 `cfx_hart`、`cfx_pmem` 与 `cfx_blk` 实现，其它 cfx 访问 `cg16` ⇒ `CFXREG`。

**cg15 异步入口记录寄存器（`cfx_hart` 专有）**

`cg15` 是 `cfx_hart`（cfxha 15）专有的**异步入口记录/捕获缓冲**：每次异步进入都整体覆盖；其他 cfx 不实现这一入口记录组（`cfx0`–`cfx3` 只在 `rc2` 实现异步来源掩码，见 §4.1–§4.4；访问其余 rc ⇒ `CFXREG`）。本表 `rc0`–`rc5` 为入口记录、`rc14`/`rc15` 为配置，其余 rc 保留（访问 ⇒ `CFXREG`）。

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 15 | 0 | async prev run mode | cfx_hart_async_prev_run_mode | 0 | HW/RO | 异步前运行模式（2 位，入口记录）；硬件进入时写，软件只读（写忽略） |
| 15 | 1 | async prev cfx code | cfx_hart_async_prev_cfx_code | 0 | HW/RO | 异步前当前核芯功能扩展编号（6 位，入口记录）；硬件进入时写，软件只读（写忽略） |
| 15 | 2 | async prev intr mask | cfx_hart_async_prev_intr_mask | 0 | HW/RO | 异步前运行模式 monitor 的 `cg15 rc2` 快照（入口记录）；硬件进入时写，软件只读（写忽略） |
| 15 | 3 | async cause ip | cfx_hart_async_cause_ip | 0 | HW/RO | 异步精确点 = **已提交指令之后的 `rb0`**（48 位，4 字节对齐；跳转即目标；入口记录，原 `async_cause_ip`）；硬件进入时写，软件只读（写忽略） |
| 15 | 4 | async src frame | cfx_hart_async_src_frame | 0 | HW/RO | 本次进入的源集合（64 位位图，位 = 源 cfxha）；硬件每次异步进入整体覆盖写，软件只读（写忽略）；**无有效位**，也不存在"清 0 释放帧" |
| 15 | 5 | async src pending | cfx_hart_async_src_pending | 0 | HW/RO | **原始 pending 汇总**（64 位位图，位 = 源 cfxha）：源 `pending` 任一子事件置位时置该位，源 `pending` 全清（ack 后）时落位；异步进入不清、不计数、软件写忽略 |
| 15 | 6–13 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |
| 15 | 14 | async switch run mode | cfx_hart_async_switch_run_mode | 2 | RW | 异步进入时切换的运行模式（2 位），**同时是异步进入的运行模式上限**：仅当**当前运行模式 ≤ 本值**时允许异步进入；**复位值 2（supv）** ⇒ 默认不打断 `hypv`，配成 3（hypv）时才可从 `hypv` 及更低模式进入；异步进入取本寄存器当前值作为目标模式（由原 `rc6` 迁入） |
| 15 | 15 | async excp vector | cfx_hart_async_excp_vector | 0 | RW | supv 异步向量入口（48 位，4 字节对齐；写忽略低 2 位、不产生异常；由原 `rc5` 迁入） |

- **from_user** = `async_prev_run_mode == user`（`rc0`）；`async_src_frame` 只是最近一次进入的捕获快照，**不作有效判据**。
- `async_prev_run_mode` 取 2 位（0=user、1=jail、2=supv、3=hypv）；`async_prev_cfx_code` 取 6 位（cfxha）；`async_cause_ip`/`async_excp_vector` 取 48 位核内地址（按 4 字节对齐落盘）。
- `rc0`–`rc5` **只由硬件写、软件只读**（写忽略、不产生异常；入口记录语义，顺序与 `cg4 rc0`–`rc3` 一致；`rc5` 为持续的汇总视图，不由异步进入写）；`rc14`/`rc15` 为软件可读写配置。
- **异步进入的写入集合**：只写 `cg15 rc0`–`rc4` 与 **`cfx_hart` 自己的 `cg5 rc0`–`rc3`**（出口意图），**不写** `cg15 rc5`（源 pending 汇总由源事件/ack 持续维护）、**不写** hart `cg4`（入口记录在 `cg15`）。同步进入（含 `trap`）写目标 cfx 的 `cg4 rc0`–`rc5` 与 `cg5 rc0`–`rc3`（§5.2、§5.3）。

**定时器事件与 ack（`cg16`）**：`cfx_time_value >= cfx_hart_timer_cmp` 且 `ENABLE=1` 时，硬件置 `timer_pending` bit0（每个已 arm 的 deadline 只置位一次）；写 `timer_cmp` 只重新 arm deadline、**不清 pending**；`ENABLE=0` 时到期不置 pending；`ENABLE` 0→1 且 `cfx_time_value >= timer_cmp` 时立即置 pending bit0 一次（使能即检，之后不再重复，除非再次写 `cmp`）。`timer_pending` 只由 `timer_ack` 的 bit0 W1C 清除；源放行 = `(timer_pending & ~timer_mask) != 0` 且 `ENABLE=1`。`timer_mask`/`timer_ack` 的写权限按 `<mode>_cfxreg` 两轴矩阵放行（默认只 supv/hypv，平台可按需放开 user/jail），`timer_pending` 只读。

**异步中断入口与软件交接（hart-first）**

`cfx_hart` 是所有异步源（`TIMER` = 本 cfx、`PMEM_DMA` = `cfx_pmem`、`BLK` = `cfx_blk`、UART = `cfx_uart`）的**唯一异步进入目标**（§5.3）：源身份 = **源 cfxha**（15/32/33/61），不占 `excp_cause_id`；入口为 **supv 单向量**——向量 = `cg15 rc15`（`async_excp_vector`）、目标模式 = `cg15 rc14`（`async_switch_run_mode`，复位值 2 = supv，异步进入取该值）、入口记录 = `cg15`；运行模式放行掩码 = **当前运行模式 monitor** 的 `cg15 rc2`，源自身放行 = 源 cfx 的 `cg16 rc16` mask，运行模式上限 = 同一 `cg15 rc14`（**当前运行模式 ≤ `rc14`** 才进入，默认 2 ⇒ 默认不打断 `hypv`；§4.1–§4.4、§5.3）。**一帧多源**：同一指令边界上所有 `(源 pending & ~源 mask) != 0` 且 monitor 放行（`TIMER` 还要求 `ENABLE=1`）的源合并进入同一次捕获（`async_src_frame` = 源 cfxha 位并集），`excp_async_num` 每次进入 +1、与源个数无关。**每次进入整体覆盖**：硬件不因 `async_src_frame != 0` 拒绝进入，每次异步进入都覆盖 `cg15`；没有"帧活动期"，也没有 `frame_valid`。**pending 归源、ack 才清**：源事件置位源 `cg16 rc17`，异步进入**不清**；只有源 `cg16 rc18` 的 W1C 才清。`cg15` 是**入口记录/捕获缓冲**，出口意图在 hart 自己的 `cg5 rc0`–`rc3`：异步进 hart 后，软件可在**关中断窗口**把 `cg15`（`prev_*`/`cause_ip`/`src_frame`）与 GPR 搬到本任务现场（`task_pt_regs`），再进入 `cfx_smon`；`cfx_smon` 是普通系统态，按正常中断屏蔽策略运行，smon 中再来的异步照常进入并覆盖 `cg15`，嵌套由软件处理。返回时可用 hart 的 `cg5 rc0`–`rc3` 出口意图 `escape cfx_hart`（与同步共用同一出口，返回被中断现场、**不重放**被中断指令，§5.1/§5.4）；也可经 smon/umon 的正常路径返回。本 cfx 的 `excp_async_num`（`cg7 rc4`）计异步进入次数。

**异常原因表**

| excp cause id | 名称     | 触发条件      | 是否可屏蔽 | excp cause info |
| --------   | ------ | --------- | ---------- | ---------    |
| `1 << 0`   | CFXTRAP  | 功能调用      | 否 | 指令编码         |
| `1 << 1`   | CFXMEM   | 访问核内地址空间或内部存储块故障 | 否 | 访存地址         |
| `1 << 2`   | CFXREG   | 非法核芯功能扩展寄存器访问 | 否 | 指令编码         |
| `1 << 3`   | CFXESC   | escape 帧或目标错误 | 否 | 指令编码         |
| `1 << 7`   | CFXPERM  | cfx 来源掩码拒绝 | 否 | 地址（同 §3.5） |

异步源（`TIMER`/`PMEM_DMA`/`BLK`/`UART`）**不占本表**：源身份 = 源 cfxha，见 `cg15 async_src_frame` 的位（§5.3）。

### 4.8 cfx_pmem - physical memory management

cfx_pmem 管理物理存储器（Physical Memory, PM）区域。PM 仅指普通 DRAM 存储器，与 device 或 MMIO 无关——device 的存储空间由各设备核芯功能扩展自行管理。

cfx_pmem 的 **SRAM 是否存在、容量与内部偏移由平台规范规定**，并由 `cg6` 描述。CPU 用普通 `ld/st` 同步访问该 SRAM；访问超出该 SRAM 的核内偏移触发 CFXMEM。cfx 访问权限不在本章定义。

SRAM 与物理存储器（PA）之间的块搬运由 cfx_pmem 的 DMA 完成（不新增指令，**不设 per-cfx DMA**；`cfx_blk` 的块设备 DMA 是本条的唯一例外，其一致性规则与本节同套，见下「`cfx_blk` 的 DMA」）：

- **方向**：`CFX→PA`（SRAM 读到 PA）或 `PA→CFX`（PA 读到 SRAM）。
- **地址**：`dma_src`/`dma_dst` 为 64 位；CFX 侧只取低 42 位、PA 侧只取低 56 位，高位**忽略**（不因高位非 0 报错）。
- **长度**：`dma_size` 为 30 位，合法范围 `1..2^29`（512 MiB）。实际传输还受目标 cfx 的实际 SRAM 几何（由 `Kaiwu §1.1` 规定）、PA 56 位不溢出与目标可访问性约束。
- **异步**：写 `dma_ctrl.START=1` 后 `dma_status.BUSY=1`，完成后硬件清 BUSY 并置 DONE（或 ERROR）；完成前软件不得复用 SRAM 与寄存器。
- **单 hart**：`PMEM_DMA` 作为异步源统一在 `cfx_hart`（cfxha 15）执行异步进入（§5.3），不进入 `cfx_pmem` 自身入口；多 hart 的接收者规则后续定义。

**DMA 与 D-cache 的一致性（软件负责）**

DMA 由 `cfx_pmem` 直接以物理地址读写存储器，不经 CPU 的 D-cache。两者的关系按下列条款确定：

- **硬件不保证一致**：DMA **不**与 D-cache 做硬件一致性——不 snoop D-cache、不因 DMA 自动写回或失效任何 cache 行，也不因 cache 中是否残留副本改变传输行为或报异常。
- **软件职责（顺序与时机固定）**：
  - `START` **之前**：方向为 `PA→CFX`（DMA 读 PA）时，对本次传输的**PA 源区间**执行 `clean`（`cfx_cache` 的 `clean` + `PA 区间` 范围，§4.6），把 CPU 已写的数据写回存储器，DMA 才能读到最新值。
  - `DONE` 置位且 `BUSY=0` **之后**：方向为 `CFX→PA`（DMA 写 PA）时，对本次传输的**PA 目标区间**执行 `invalidate`，丢弃 CPU 可能残留的旧行，此后 CPU 的普通 `ld` 才读得到 DMA 写入的值。
  - CFX 侧（该 cfx 的 SRAM）属核内空间、不是 PA；`cfx_cache` 维护命令只接受 PA（§4.6），故软件无从也不需维护 SRAM——只维护 PA 侧区间。
  - 目标 PA 区间在 `START` 前若已有脏行，上述 `invalidate` 会把它们丢弃（§4.6：丢脏不报异常）；这些数据若仍需保留，软件须在 `START` 前先 `clean`。
- **粒度**：D-cache 以 PA 为键、按 cache 行维护（§4.6）；一次 DMA 覆盖的 PA 区间可能跨多行，软件须用 `PA 区间` 范围覆盖整个参与区间（含首尾行），不能只维护单行或单字节。
- **目标为 BootROM / 只读区**：DMA **读** BootROM 合法；**写**只读物理存储器（如 BootROM）不改变其内容——`START` 时判定失败，置 `ERROR` 与 `ERR_CODE` 的 bit6 `PA_FAULT`，传输不启动（`BUSY` 保持 0）。
- **`BUSY` 期间的可见性**：`BUSY=1` 表示传输未完成，SRAM 与 PA 目标区间的中间内容**无保证**——软件不得读 SRAM 或目标 PA 区间，也不得复用 SRAM 与寄存器；`BUSY=0` 且 `DONE=1` 后才保证整段传输已落到 PA，且 CPU 仍须按上文 `invalidate` 才能读到新值。
- **与 `fence` 的关系**：`fence` 只约束本 hart 的访存顺序/可见性、**不等待 DMA**，也不改变 cache 内容（§2.1）；故 `fence` 不能替代 `clean`/`invalidate`，DMA 的完成判据只有 `dma_status` 的 `BUSY`/`DONE`。
- **区域属性不改变本节条款**：`cfx_pmem_attr` 的 `coherent` 位不使硬件承担 DMA/D-cache 一致性——无论 PM 区域属性如何，硬件都不 snoop、不自动失效；该位的进阶语义与 shareability 等属性一并留待多核 SMP 阶段定义（见本节末）。
- **未按上述操作的后果**：软件漏做 `clean`/`invalidate` 时读到旧值（或 DMA 读到 CPU 尚未写回的值）属**软件错误**——硬件不报异常、不置 `ERROR`；`ERROR`/`ERR_CODE` 只反映本表所列条件。

**`cfx_blk` 的 DMA（§4.12）**

`cfx_blk` 自带 DMA：设备在介质与物理存储器之间直接搬运扇区，不经 CPU 的 D-cache。它是上文「不设 per-cfx DMA」的**唯一例外**，与 D-cache 的关系**沿用本节同一套条款**（不新增一致性模型）：

- **硬件不 snoop**：`cfx_blk` 的 DMA 不 snoop D-cache、不自动写回或失效任何 cache 行，也不因 cache 中残留副本改变传输行为或报异常。
- **`clean` 时机（`START` 之前）**：`WRITE`（DMA 读 PA）前对源 PA 区间 `clean`，DMA 才能读到 CPU 已写的最新值；`READ`（DMA 写 PA）前若目标 PA 区间有仍需保留的脏行，也须先 `clean`，否则其后的 `invalidate` 会丢弃它们。
- **`invalidate` 时机（完成之后）**：`READ` 的 `DONE` 置位且 `BUSY=0` 后，对目标 PA 区间 `invalidate`，此后 CPU 的普通 `ld` 才读得到 DMA 写入的值。
- **`BUSY` 期间的可见性**：`BUSY=1` 表示命令未完成，DMA 参与区间的中间内容**无保证**——软件不得读该 PA 区间，也不得改写 `cg15` 的命令/DMA 寄存器。
- **`fence` 不替代**：`fence` 只约束本 hart 的访存顺序、不等待 DMA、不改变 cache 内容（§2.1）；完成判据是 `cfx_blk_status` 的 `BUSY`/`DONE`（或 `cg16` 的 pending），维护仍须显式 `clean`/`invalidate`。
- **粒度**：按 cache 行与 PA 区间相交维护（同本节「粒度」条），一次命令覆盖的 PA 区间须整体覆盖。

**专有寄存器表**

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 8 | 0 | pmem exist | cfx_pmem_exist | — | RO | RO，64 位位图，上电由硬件设置；bit i = 第 i 个 PM 区域存在 |
| 12 | 0-63 | pmem start | cfx_pmem_start[0..63] | 0 | RW | 仅 `pmem_exist` 置位的 rc 可访问，访问不存在（exist=0）区域 ⇒ `CFXREG`；PM区域起始物理地址 |
| 13 | 0-63 | pmem size | cfx_pmem_size[0..63] | 0 | RW | 仅 `pmem_exist` 置位的 rc 可访问，访问不存在（exist=0）区域 ⇒ `CFXREG`；PM区域大小（0=未使用） |
| 14 | 0-63 | pmem attr | cfx_pmem_attr[0..63] | 0 | RW | 仅 `pmem_exist` 置位的 rc 可访问，访问不存在（exist=0）区域 ⇒ `CFXREG`；bit0=prefetchable，bit1=coherent |
| 15 | 0 | dma src | cfx_pmem_dma_src | 0 | RW | 64 位源地址（CFX 侧取低 42 位，PA 侧取低 56 位） |
| 15 | 1 | dma dst | cfx_pmem_dma_dst | 0 | RW | 64 位目的地址（同上） |
| 15 | 2 | dma size | cfx_pmem_dma_size | 0 | RW | 传输字节数，30 位，合法 `1..2^29` |
| 15 | 3 | dma ctrl | cfx_pmem_dma_ctrl | 0 | RW | bit0=START（自清）、bit1=DIR（0=CFX→PA，1=PA→CFX）；bit2 及以下保留（读 0/写忽略） |
| 15 | 4 | dma status | cfx_pmem_dma_status | 0 | RW | bit0=BUSY（RO）、bit1=DONE（W1C）、bit2=ERROR（W1C）、bit3-15=ERR_CODE（one-hot，RO）；其余保留 |
| 16 | 16 | dma irq mask | cfx_pmem_dma_mask | 全1 | RW | DMA 子事件掩码：bit0 = 传输结束（`DONE` 或 `ERROR`），`1=屏蔽`、`0=允许`；复位全 1；保留位读 0/写忽略 |
| 16 | 17 | dma irq pending | cfx_pmem_dma_pending | 0 | RO | DMA 子事件 pending：bit0 = 传输结束（`DONE` 或 `ERROR`）；事件置位、**ack 才清**、异步进入不清；ack 前的多次完成合并为 bit0（不计数） |
| 16 | 18 | dma irq ack | cfx_pmem_dma_ack | 0 | RW | W1C：写 1 清 `rc17` 对应位；读 0；对已清位写 1 为 no-op，保留位写 1 忽略；只清中断 pending，不动 `dma_status` |

cg15 其余 rc 保留，读写触发 CFXREG。`dma_ctrl` 写入时 START 自清（读回 0），`DIR` 读回最后写入值，`bit2` 按保留位处理（读 0/写忽略）。`BUSY=1` 期间对 cg15 的 `dma_src`/`dma_dst`/`dma_size`/`dma_ctrl` 写入被忽略（含 START），`dma_status` 的 DONE/ERROR W1C 被忽略；寄存器读出不受影响。`DONE`、`ERROR` 为粘滞位，只由 W1C 清除（`START` 不清除）；`ERROR` W1C 时一并清除 `ERR_CODE`。`cg16` 只在本 cfx 与 `cfx_hart`/`cfx_blk` 实现，其它 cfx 访问 `cg16` ⇒ `CFXREG`。

多个 PM 区域可以不连续。若区域地址重叠，按编号小的优先级高。硬件访问物理地址时，按 PM 编号从 0 开始匹配，匹配到的第一个**存在（`pmem_exist` 置位）**的区域的属性决定该访问的行为（预取策略、Cache 一致性等）。

**ERR_CODE（`dma_status[15:3]`，one-hot）**

| 位 | 名称 | 触发条件 |
|----|------|---------|
| bit3 | SIZE | `dma_size=0` 或 `dma_size > 2^29` |
| bit4 | CFX_RANGE | CFX 侧地址 + size 超出目标 cfx 实际 SRAM 范围 |
| bit5 | PA_RANGE | PA + size 超出 56 位物理地址空间 |
| bit6 | PA_FAULT | PA 不属于可访问的物理存储器，或写不可写的物理存储器（如 ROM） |

错误在 `START` 时判定：校验失败的传输不启动（BUSY 保持 0），硬件置 `ERROR` 与对应 `ERR_CODE`。

**异常原因表**

| excp cause id | 名称     | 触发条件      | 是否可屏蔽 | excp cause info |
| --------   | ------ | --------- | ---------- | ---------    |
| `1 << 0`   | CFXTRAP  | 功能调用      | 否 | 指令编码         |
| `1 << 1`   | CFXMEM   | 访问核内地址空间或内部存储块故障 | 否 | 访存地址         |
| `1 << 2`   | CFXREG   | 非法核芯功能扩展寄存器访问 | 否 | 指令编码         |
| `1 << 3`   | CFXESC   | escape 帧或目标错误 | 否 | 指令编码         |
| `1 << 7`   | CFXPERM  | cfx 来源掩码拒绝 | 否 | 地址（同 §3.5） |

**异步源标识（不占 `excp_cause_id`）**：`PMEM_DMA` 是异步源，**没有独立的 cause 编号**；源身份 = 本 cfx 的 cfxha（32），在 `cfx_hart cg15 async_src_frame` 中对应 bit 32。传输结束（`DONE` 或 `ERROR` 置位，含 `START` 时判定的 `ERROR`）时硬件置 `cg16 rc17` 的 bit0（ack 前多次完成合并为一位），源放行 = `(pending & ~mask) != 0` 且当前运行模式 monitor 的 `cg15 rc2[32] == 0`；满足时在下一指令边界异步进入 `cfx_hart`（§5.3）。异步进入**不清** pending，只有 `cg16 rc18` 的 W1C 才清；`cg16 rc18` 只清中断 pending，`dma_status` 的 `DONE`/`ERROR`/`ERR_CODE` 仍由 `dma_status` 自己的 W1C 清。异步进入**不携带 `cause_info`**：handler 按捕获到的位回本源读 `cfx_pmem_dma_status`（`cg15 rc4`，含 `ERR_CODE`）区分完成/出错。

> shareability、inner/outer cacheability 等进阶属性留待多核 SMP 阶段再定义。当前单核 MVP 仅需 prefetchable 和 coherent 位即可满足。

### 4.9 cfx_time - 全局时间计数器

`cfx_time` 为 **per-system** 全局时间计数器，所有 hart 共享同一时间基准；只提供时间读数，不产生中断。每 hart 的定时器比较与中断由 `cfx_hart` 提供。

**专有寄存器表**

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 10 | 0 | time freq | cfx_time_freq | — | RO | 计数频率（Hz），硬件设置 |
| 10 | 1 | time value | cfx_time_value | 0 | RO | 64 位全局时间计数值，自由运行 |
| 10 | 2-63 | — | — | — | — | 保留（访问 ⇒ `CFXREG`） |

**异常原因表**

| excp cause id | 名称          | 触发条件      | 是否可屏蔽 | excp cause info |
| --------   | ------      | --------- | ---------- | ---------    |
| `1 << 0`   | CFXTRAP     | 功能调用      | 否 | 指令编码         |
| `1 << 1`   | CFXMEM      | 访问核内地址空间或内部存储块故障 | 否 | 访存地址         |
| `1 << 2`   | CFXREG      | 非法核芯功能扩展寄存器访问 | 否 | 指令编码         |
| `1 << 3`   | CFXESC   | escape 帧或目标错误 | 否 | 指令编码         |
| `1 << 7`   | CFXPERM  | cfx 来源掩码拒绝 | 否 | 地址（同 §3.5） |

### 4.10 cfx_uart - uart

`cfx_uart` 只提供 **2 个 UART 实例**，按 cg/bit 编号称为 UART32/UART33：寄存器组用 `cg32`/`cg33`，中断子事件用 `cg16` 的 bit32/bit33。

**专有寄存器表**

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 8 | 1 | uart exist | cfx_uart_exist | HW | RO | 硬件设置，指示 UART 是否有效 |
| 32 | 0-63 | uart32 regs | cfx_uart_uart32_regs[0..63] | HW | RW | UART32 寄存器，参照硬件协议 |
| 33 | 0-63 | uart33 regs | cfx_uart_uart33_regs[0..63] | HW | RW | UART33 寄存器，参照硬件协议 |
| 16 | 16 | uart irq mask | cfx_uart_irq_mask | 全1 | RW | UART 子事件掩码：bit32 = UART32、bit33 = UART33，`1=屏蔽`、`0=允许`；复位全 1；其余位保留、读 0/写忽略 |
| 16 | 17 | uart irq pending | cfx_uart_irq_pending | 0 | RO | UART 子事件 pending：bit32/bit33 对应 UART32/UART33；事件置位、**ack 才清**、异步进入不清；其余位读 0 |
| 16 | 18 | uart irq ack | cfx_uart_irq_ack | 0 | RW | W1C：写 1 清 `rc17` 对应位（bit32/bit33）；读 0；对已清位写 1 为 no-op，保留位写 1 忽略 |

UART 寄存器的读写操作通过 `cfx2rd`/`cfx2rc` 指令完成。若寄存器的读写宽度为 8 位或 16 位，则单独分配一个 64 位寄存器号。

**异常原因表**

| excp cause id | 名称      | 触发条件      | 是否可屏蔽 | excp cause info |
| --------   | ------  | --------- | ---------- | ---------       |
| `1 << 0`   | CFXTRAP     | 功能调用      | 否 | 指令编码          |
| `1 << 1`   | CFXMEM  | 访问核内地址空间或内部存储块故障 | 否 | 访存地址 |
| `1 << 2`   | CFXREG  | 非法核芯功能扩展寄存器访问 | 否 | 指令编码 |
| `1 << 3`   | CFXESC   | escape 帧或目标错误 | 否 | 指令编码         |
| `1 << 7`   | CFXPERM  | cfx 来源掩码拒绝 | 否 | 地址（同 §3.5） |

**异步源标识（不占 `excp_cause_id`）**：UART 中断是异步源，**没有独立的 cause 编号**；源身份 = 本 cfx 的 cfxha（61），在 `cfx_hart cg15 async_src_frame` 中对应 bit 61；`cg16 rc17` 的 bit32/bit33 为 UART32/UART33 子事件。`mask`/`pending`/`ack` 语义同 `cfx_pmem cg16`：事件置位、**ack 才清**、异步进入不清；源放行 = `(pending & ~mask) != 0` 且当前运行模式 monitor 的 `cg15 rc2[61] == 0`，满足时在下一指令边界异步进入 `cfx_hart`（§5.3）。异步进入**不携带 `cause_info`**：handler 按 `async_src_frame` 的 bit61 回本源读 `cfx_uart_irq_pending` 区分 UART32/UART33 并 ack。Linux 通过 `cfx_uart cg16` 读 pending/ack，不依赖本 cfx 的异常原因表。

### 4.11 cfx_power - power management

**专有寄存器表**

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 8 | 1 | power ctrl | cfx_power_ctrl | 0 | WO | bit0=关机，bit1=硬复位，bit2=软复位 |

**异常原因表**

| excp cause id | 名称          | 触发条件      | 是否可屏蔽 | excp cause info |
| --------   | ------      | --------- | ---------- | ---------    |
| `1 << 0`   | CFXTRAP     | 功能调用      | 否 | 指令编码         |
| `1 << 1`   | CFXMEM      | 访问核内地址空间或内部存储块故障 | 否 | 访存地址         |
| `1 << 2`   | CFXREG      | 非法核芯功能扩展寄存器访问 | 否 | 指令编码         |
| `1 << 3`   | CFXESC   | escape 帧或目标错误 | 否 | 指令编码         |
| `1 << 7`   | CFXPERM  | cfx 来源掩码拒绝 | 否 | 地址（同 §3.5） |

### 4.12 cfx_blk - block device

`cfx_blk` 是**块设备层**：向上提供按**扇区**寻址的 `INFO`/`READ`/`WRITE`/`FLUSH` 命令，向下由设备实现具体的存储介质协议（如 SD）。介质协议的命令、时序、CRC 与重试停在设备侧，**不在本册定义**；本册只定义 CPU 可见的寄存器面、命令语义、完成通知与错误分类。QEMU、gem5 与 FPGA 各自提供同一寄存器面。

- **单请求、无队列**：同一时刻至多一个命令在执行；`BUSY=1` 期间新的 `START` 被忽略（见「`BUSY` 期间的写入」）。
- **扇区**：扇区大小由 `INFO` 上报（`cg8 rc1`），为 512..65536 字节的 2 的幂；LBA 以扇区为单位；一次传输的长度 = 扇区数 × 扇区大小。
- **作用域**：`cfx_blk` 属 per-system（cfx32–cfx63）。命令面只有一份，多 hart 须由软件串行化（本节不定义锁）。
- **自带 DMA**：数据在物理存储器（PA）与介质之间由设备直接搬运，不经 CPU 的 D-cache；DMA 与 D-cache 的一致性规则见 §4.8 的「`cfx_blk` 的 DMA」。
- **版本**：`cfx_blk` 的版本号用通用寄存器 `cg7 rc1`（`cfx_blk_version`），不另设。

**命令语义**

`cmd`（`cg15 rc5`）的 `[2:0]` 选择命令，`bit7 = START` 启动；其余位保留（读 0、写忽略）。

| opcode | 命令 | 作用 | 使用的参数 | 完成条件 |
|:---:|------|------|-----------|---------|
| 0 | `INFO` | 设备把当前几何、flags 与单次最大传输扇区数装入 `cg8` 固定字段 | 无 | 装入完成即 `DONE` |
| 1 | `READ` | 从介质读 `count` 个扇区到 DMA 地址指向的 PA 区间 | LBA、count、DMA 地址 | 整段数据写入 PA 后 `DONE` |
| 2 | `WRITE` | 把 DMA 地址指向的 PA 区间中的 `count` 个扇区写入介质 | LBA、count、DMA 地址 | 数据交给介质并完成后 `DONE`（落介质由 `FLUSH` 保证） |
| 3 | `FLUSH` | 把此前 `WRITE` 的数据落介质（**介质 flush**，不是 cache 维护） | 无 | 介质 flush 完成后 `DONE`；无写缓存可立即 `DONE` |

- `INFO` 忽略 LBA/count/DMA 字段，也不做 DMA；`START` 后设备刷新 `cg8` 的固定字段（介质可移除时几何可变化），装入完成（`DONE`）前软件不得读 `cg8 rc1`–`rc5`；`rc0 exist` 是探测值，不随 `INFO` 变化。`INFO` 无参数；可移除介质缺失时仍正常完成（`total_sectors = 0`、`flags.removable = 1`）；若设备读取几何失败，置 `ERROR` 与 `MEDIA_FAULT`。
- `READ`/`WRITE` 的 DMA 地址须 **8 字节对齐**（`PA[2:0] = 0`），长度 = `count × 扇区大小`（扇区大小是 8 的倍数）；DMA 区间为 `[PA, PA + 长度)`。
- `FLUSH` 只保证介质落盘，**不替代** `cfx_cache` 的 `clean`（`cfx_cache` 维护见 §4.6，DMA 一致性见 §4.8）；只读介质或设备无写缓存时 `FLUSH` 直接 `DONE`。
- 未定义的 opcode（`> 3`）⇒ 请求错误 `BAD_CMD`，命令不启动。

**寄存器表**

INFO/几何（`cg8`，全部只读）：

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 8 | 0 | blk exist | cfx_blk_exist | HW | RO | bit0 = 设备存在；其余位读 0 |
| 8 | 1 | sector size | cfx_blk_sector_size | HW | RO | 扇区字节数（512..65536 的 2 的幂）；`INFO` 完成前无保证 |
| 8 | 2 | total sectors low | cfx_blk_total_sectors_lo | HW | RO | 总扇区数低 32 位；`INFO` 完成前无保证 |
| 8 | 3 | total sectors high | cfx_blk_total_sectors_hi | HW | RO | 总扇区数高 32 位；`INFO` 完成前无保证 |
| 8 | 4 | flags | cfx_blk_flags | HW | RO | bit0=只读（整个设备）、bit1=可移除、bit2=介质写保护；其余位读 0 |
| 8 | 5 | max transfer sectors | cfx_blk_max_transfer | HW | RO | 单次传输最大扇区数（设备**硬校验**上限）；`INFO` 完成前无保证 |
| 8 | 6–63 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |

命令/DMA/状态（`cg15`）：

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 15 | 0 | lba low | cfx_blk_lba_lo | 0 | RW | LBA 低 32 位 |
| 15 | 1 | lba high | cfx_blk_lba_hi | 0 | RW | LBA 高 32 位；当前 SD 实现只使用低 32 位（高 32 位写 0） |
| 15 | 2 | sector count | cfx_blk_count | 0 | RW | 本次传输扇区数（0 非法） |
| 15 | 3 | dma addr low | cfx_blk_dma_addr_lo | 0 | RW | DMA 物理地址低 32 位 |
| 15 | 4 | dma addr high | cfx_blk_dma_addr_hi | 0 | RW | DMA 物理地址高 24 位（`PA[55:32]`）；`[31:24]` 保留、读 0、写忽略（高位非 0 不报错） |
| 15 | 5 | cmd | cfx_blk_cmd | 0 | RW | `[2:0]` opcode（0=`INFO`、1=`READ`、2=`WRITE`、3=`FLUSH`）；`bit7`=START（写 1 启动、自清，读回 0）；其余位读 0、写忽略 |
| 15 | 6 | status | cfx_blk_status | 0 | RW | bit0=BUSY（RO）、bit1=DONE（W1C）、bit2=ERROR（W1C）；其余位读 0、写忽略 |
| 15 | 7 | err code | cfx_blk_err_code | 0 | RO | bit0–7 请求错误 one-hot、bit8–15 介质错误 one-hot、bit16–63 读 0；直接写入忽略；`ERROR` W1C 时一并清除 |
| 15 | 8–63 | reserved | — | — | — | 保留（访问 ⇒ `CFXREG`） |

中断面（`cg16`，与 `cfx_pmem` 同构）：

| cg | rc | 寄存器名 | regname | 初始值 | 访问 | 说明 |
|----|----|---------|---------|--------|------|------|
| 16 | 16 | blk irq mask | cfx_blk_irq_mask | 全1 | RW | 子事件掩码：bit0 = 命令完成（`DONE` 或 `ERROR`），`1=屏蔽`、`0=允许`；复位全 1；其余位读 0、写忽略 |
| 16 | 17 | blk irq pending | cfx_blk_irq_pending | 0 | RO | 子事件 pending：bit0 = 命令完成；事件置位、**ack 才清**、异步进入不清；ack 前的多次完成合并为 bit0（不计数） |
| 16 | 18 | blk irq ack | cfx_blk_irq_ack | 0 | RW | W1C：写 1 清 `rc17` 对应位；读 0；对已清位写 1 为 no-op，保留位写 1 忽略；只清中断 pending，不动 `status`/`err_code` |

**64 位字段的 rc 对**：总扇区数、LBA 与 DMA 地址各用**两个 rc** 拼成 64 位——**低 rc 存低 32 位（`lo`）、紧随其后的 rc 存高 32 位（`hi`）**，值 = `(hi << 32) | lo`。这是寄存器对的排列约定，与 DADAO 大端存储的字节序无关（大端只规定多字节值在存储器/介质中的字节顺序）。没有原子读对：软件读 `lo`/`hi` 之间设备可能更新字段，需要一致快照时按具体字段的语义处理（`INFO` 的字段只在 `DONE` 后读、命令参数只在 `BUSY=0` 时写）。

**状态与完成**

- 写 `cmd.START=1` 且请求合法 ⇒ 置 `BUSY=1`、开始执行；完成时硬件清 `BUSY`，置 `DONE`（正常）或 `ERROR`（失败），并把 `cg16 rc17` 的 bit0 置 1。
- `DONE`/`ERROR` 为**粘滞位**，只由各自 W1C 清除；`START` 不清除。软件在启动新命令前须 W1C 旧的 `DONE`/`ERROR`（或在两者均为 0 时启动），否则无法区分新旧完成。
- `ERROR` W1C 时一并清除 `err_code`；`DONE` W1C 不影响 `err_code`（正常完成时 `err_code` 恒 0）。
- `BUSY` 期间的写入：对 `cg15 rc0`–`rc7` 的写入（含 `START` 与 `status` 的 DONE/ERROR W1C）一律**忽略**；寄存器读出不受影响。`BUSY=0` 后写入正常生效。

**ERR_CODE（`cg15 rc7`，两段各自 one-hot）**

请求错误（bit0–7；在 `START` 时判定，**失败即不启动**、`BUSY` 保持 0）：

| 位 | 名称 | 触发条件 |
|----|------|---------|
| bit0 | `BAD_CMD` | `cmd.opcode` 未定义（`> 3`） |
| bit1 | `BAD_COUNT` | `READ`/`WRITE` 时 `count = 0`，或 `count > max_transfer`（设备硬校验，见 `cg8 rc5`）；`INFO`/`FLUSH` 忽略 `count` |
| bit2 | `LBA_RANGE` | `LBA + count` 超出 `total_sectors`（对 `READ`/`WRITE`；按 64 位无符号比较，加法溢出视为超出） |
| bit3 | `DMA_ALIGN` | `READ`/`WRITE` 的 DMA 地址非 8 字节对齐（`PA[2:0] ≠ 0`） |
| bit4 | `PA_RANGE` | `READ`/`WRITE` 的 DMA 区间 `[PA, PA + count × 扇区大小)` 超出 56 位物理地址空间 |
| bit5 | `PA_FAULT` | `READ`/`WRITE` 的 DMA 区间不属于可访问的物理存储器 |
| bit6–7 | reserved | 保留（读 0） |

介质错误（bit8–15；可在 `START` 判定或传输结束置位）：

| 位 | 名称 | 触发条件 |
|----|------|---------|
| bit8 | `MEDIA_FAULT` | 介质读/写失败（CRC、超时、协议错误等，由设备侧判定） |
| bit9 | `WRITE_PROTECT` | 设备只读（`flags.bit0`）或介质写保护（`flags.bit2`）时收到 `WRITE` |
| bit10 | `NO_MEDIA` | 可移除介质（`flags.bit1`）缺失时收到 `READ`/`WRITE`/`FLUSH` |
| bit11–15 | reserved | 保留（读 0） |

判序：先判请求段（`BAD_CMD` → `BAD_COUNT` → `LBA_RANGE` → `DMA_ALIGN` → `PA_RANGE` → `PA_FAULT`；`INFO`/`FLUSH` 跳过其中与 LBA/count/DMA 相关的项），请求段有错即置对应位且不再判介质段；请求段无错时才判 `NO_MEDIA`/`WRITE_PROTECT`（两者互斥，`NO_MEDIA` 优先）；`MEDIA_FAULT` 在设备侧读/写介质失败（含 `INFO` 读几何失败）时置位。每段至多一位为 1，两段不会同时置位。

**异常原因表**

| excp cause id | 名称     | 触发条件      | 是否可屏蔽 | excp cause info |
| --------   | ------ | --------- | ---------- | ---------    |
| `1 << 0`   | CFXTRAP  | 功能调用      | 否 | 指令编码         |
| `1 << 1`   | CFXMEM   | 访问核内地址空间或内部存储块故障 | 否 | 访存地址         |
| `1 << 2`   | CFXREG   | 非法核芯功能扩展寄存器访问 | 否 | 指令编码         |
| `1 << 3`   | CFXESC   | escape 帧或目标错误 | 否 | 指令编码         |
| `1 << 7`   | CFXPERM  | cfx 来源掩码拒绝 | 否 | 地址（同 §3.5） |

**异步源标识（不占 `excp_cause_id`）**：`BLK` 是异步源，**没有独立的 cause 编号**；源身份 = 本 cfx 的 cfxha（33），在 `cfx_hart cg15 async_src_frame` 中对应 bit 33。命令完成（`DONE` 或 `ERROR` 置位，含 `START` 时判定的 `ERROR`）时硬件置 `cg16 rc17` 的 bit0（ack 前多次完成合并为一位），源放行 = `(pending & ~mask) != 0` 且当前运行模式 monitor 的 `cg15 rc2[33] == 0`；满足时在下一指令边界异步进入 `cfx_hart`（§5.3）。异步进入**不清** pending，只有 `cg16 rc18` 的 W1C 才清；`cg16 rc18` 只清中断 pending，`status` 的 `DONE`/`ERROR` 与 `err_code` 仍由 `status` 自己的 W1C 清。异步进入**不携带 `cause_info`**：handler 按捕获到的 bit 33 回本源读 `cfx_blk_status`（`cg15 rc6`）与 `cfx_blk_err_code`（`cg15 rc7`）区分完成/出错。

## 5. 异常进入与异常退出

> 第 5 章结构重排的「旧→新」对照（仅结构，语义不变）：
>
> | 旧 | 新 |
> | --- | --- |
> | `§5.3` 异常退出流程 | `§5.4` 异常退出流程 |
> | `§5.4` 异步中断进入与退出（**进入**部分） | `§5.3` 异步中断进入流程 |
> | `§5.4` 异步中断进入与退出（**退出**部分） | `§5.4` 异常退出流程（合并） |

**重要**：异常原因编码（`excp cause id`）分层——`[15:0]` **同步 cause one-hot** 在各核芯功能扩展间 **独立编址**（例如 `1<<8` 在 `cfx_umon`/`cfx_jmon`/`cfx_smon`/`cfx_hmon` 中为 `ILLI`，在其它 cfx 为保留位，互不干扰）；`[31:16]` 与 `[63:32]` **保留**，**异步源不占 `excp_cause_id`**（源身份 = 源 cfxha，见 §5.3）。每个 cfx 的同步 cause 空间为 0-15，硬件通过 cfxha 区分目标。

**精确异常**：除下段的**多元素内存指令例外**外，所有同步异常和异步中断均为精确异常——同步异常的 `cause_ip` 指向触发指令、指令未完成（目标寄存器/内存/RA 未更新，无副作用）；异步中断在**指令边界**识别、被中断指令**已提交**（`rb0` 已更新；`call` 已写 `ra63`、`ret` 已弹栈），返回点是提交后的 `rb0`（§5.4）。页表步进异常（同步 cause `PTWFAULT`、细节在 `cfx_ptw cg8 rc4`）同为精确——访存未执行。IALIGN 为精确异常——取指前检测 IP[1:0] ≠ 00，IP 停留在非法地址。浮点指令不触发异常，始终按 IEEE 754 标准返回结果，异常状态记录在 rf0[4:0] 中。

**多元素内存指令例外（允许部分生效）**：取数存数类的多元素内存指令 `ldm.*`/`stm.*`（含 rf 形式 `ldm.t`/`ldm.o`/`stm.t`/`stm.o`，见 SimRISC-01）——**不要求**无副作用：处理多个元素的过程中若触发同步异常（如 `MALIGN`/`CFXMEM`/`CFXPERM`/`PTWFAULT`），异常进入时**允许此前已处理的元素已经生效**，即目的寄存器或内存可能已被部分更新。本条只解除「无副作用」要求，**不改变**异常原因、触发条件与 `excp_cause_ip`：**异常原因码必须与触发元素一致**，`excp_cause_ip` 仍指向该指令；软件因此不得假定这类指令异常时目的寄存器/内存保持原状。本例外成立的前提是**地址寄存器不被传送过程改写**：`ldm` 的基址/索引寄存器落入传送范围已被禁止（违反 ⇒ `ILLI`，见 SimRISC-01），`stm` 不写寄存器 ⇒ 无论异常落在哪个元素，地址都不随已生效元素改变。**单元素** `ld`/`st`（`rrii` 形式）仍须精确，本例外不适用；多元素指令即使异常源自页表步进或地址窗口检查，也按本条允许部分生效，而非按上段「页表步进异常访存未执行」处理。

**寄存器类多元素指令不适用本条（仍须精确）**：`rd2rd`/`rb2rb`/`rb2rd`/`rd2rb`/`ra2rd`/`rd2ra`、`rd2rf`/`rf2rd`/`rf2rf`（见 SimRISC-02）与 `ftcls`/`focls`（见 SimRISC-07）均为**精确异常**：其非法条件（见 SimRISC-02 / SimRISC-07 的限制列表）在**处理任何元素之前**判定，异常进入时**不修改**目的寄存器，IP 指向该指令、异常原因码正确。同寄存器组的块复制（`rd2rd`/`rb2rb`/`rf2rf`）**禁止源/目的范围重叠**，其余形态跨寄存器组、结构性不可重叠；禁止重叠可避免后续元素读到前面元素留下的中间态、使结果依赖元素处理顺序。

**精确是允许的更强行为，非必需**：实现可以在执行前对全部元素做**整段预检**，任一检查失败即不产生任何副作用，从而让上述多元素内存指令表现为精确。这是**允许的更强行为**；软件**不得依赖**它——未做整段预检的实现同样合规，同一程序在该实现上可能观察到部分生效。

**中断信号为电平触发**：硬件源持续有效且掩码放行时，中断在指令边界检查。mask 解除后若 pending 仍置 1，在下一指令边界进入。同一指令边界上所有 pending 且放行的源**一次性进入同一次捕获**（`async_src_frame` 位图并集），不按 cfxha 串行进入，也不拆成多次进入（§5.3）。

**系统控制例外**：POWEROFF/HARD_RESET/SOFT_RESET 为系统控制动作，不适用一般异常处理的 IP/寄存器保存语义。

**异常嵌套由软件解决**：各核芯功能扩展如可能发生同 cfx 嵌套异常，应在进入功能处理函数前保存当前异常现场（`excp_prev_*`、`excp_cause_*`），退出时恢复。硬件不阻止同 cfx 嵌套，但若软件未保存现场，再次进入会覆盖上一次的现场数据。

### 5.1 指令行为说明

trap/escape/cfx2rd/cfx2rc 指令可以在任意运行模式下执行。若 cfxha 为 reserved 核芯功能扩展（6-14、16-31、34-60），硬件触发 ILLI 异常。对于常见的操作系统而言，并不希望由 user/jail 直接陷入或访问 hmon 到 power 之间的核芯功能扩展，则需要在这些核芯功能扩展的初始化代码中，设置好 `cfxtrap`/`cfxreg`/`cfxmem`/`cfxexe` 的来源 mask（缺省只允许 hmon）。

`escape` 指令的唯一操作数是 `cfxHA`，它必须是**当前执行的 cfx**；返回的运行模式、cfx 与指令指针取自当前 cfx 的 `cg5` **出口意图** `rc0`–`rc3`（§3.6）。`escape cfxHA` 的编码字段 `imms18` 必须为 **0**（SBZ）：手工编码 `imms18 != 0` ⇒ `ILLI`；旧的 `+0`/`+4` 偏移与帧选择位作废。`cfxha` 非当前 cfx ⇒ `CFXESC`；`cfxha` 为 reserved ⇒ `ILLI`。同步与异步**共用**这一出口：同步进入的出口意图在目标 cfx 的 `cg5 rc0`–`rc3`，异步进入的在 `cfx_hart cg5 rc0`–`rc3`（§5.2、§5.4）。

**目标合法性**：目标运行模式（`rc0`）**不得高于**当前模式（特权等级）；向更高特权级返回一律在切换任何状态前触发当前 cfx 的 `CFXESC`。目标 cfx（`rc1`）未实现、或目标模式没有对应的 monitor（如 `jail` 的 `jmon` 不存在）⇒ `CFXESC`。不设“帧有效位”：只要 `cfxha == 当前 cfx` 且目标模式不升权即可执行，重复 `escape` 由软件负责。返回地址精确取 `rc3`；`rc2` 整字写入目标模式 monitor 的 `cg15 rc2`（user→umon、supv→smon、hypv→hmon），该写入与切模式/切 cfx/跳转**原子完成**，在 `rc3` 的第一条指令前生效。`cfx_⟨cfxname⟩_escape_num` 每次 `escape` 执行 +1（同步/异步一视同仁）。常见用法如下：

| 用例 | 指令 | 返回位置 |
|------|------|---------|
| 重新执行触发异常的指令 | `escape cfxha` | `rc3`（进入时 = 触发指令地址） |
| 跳过触发指令（继续执行） | `escape cfxha` | `rc3`（软件先把它写为 `excp_cause_ip + 4`） |
| 异步中断现场返回 | `escape cfx_hart` | `rc3`（进入时 = 已提交指令之后的 `rb0`） |

`escape` 用 `rc0`/`rc1` 恢复运行模式与当前 cfx、跳转 `rc3`，并按 `rc2` 恢复目标模式 monitor 的 `cg15 rc2`；进入（同步异常、`trap`、异步）时硬件把进入后运行模式 monitor 的该掩码全置 1，软件保存现场后再按策略开部分源（§5.2/§5.3）。

### 5.2 同步异常进入流程

X-mode（任意运行模式）下发生同步异常时，硬件自动执行以下操作序列。**执行期同步异常先进入当前运行模式的 monitor**；monitor 是第一处理者，可自行处理并 `escape`，也可 `trap` 到源 cfx。异步中断的进入见 §5.3、退出见 §5.4，与同步异常彻底分流。

- 同步异常：当前运行模式到 monitor 的对应关系：`U-mode → cfx_umon (cfx0)`、`J-mode → cfx_jmon (cfx1)`、`S-mode → cfx_smon (cfx2)`、`H-mode → cfx_hmon (cfx3)`；使用**异常前**运行模式对应的 `<mode>_*` 寄存器行。

**（一）同步异常路由（全部不可屏蔽）**

| 触发或条件 | 异常原因 | 目标 cfx |
| --- | --- | --- |
| `trap`/`cfx2rd`/`cfx2rc`，`cfxha` 为 reserved（`6–14`、`16–31`、`34–60`） | `ILLI` | 当前运行模式 monitor |
| `trap`/`cfx2rd`/`cfx2rc`，目标 cfx 的 `<mode>_cfxtrap`/`<mode>_cfxreg` 拒绝源 cfx | `CFXPERM` | 当前运行模式 monitor |
| `trap` 合法且被允许 | `CFXTRAP` | 目标 `cfxha` |
| `cfx2rd`/`cfx2rc` 合法且被允许 | 无（正常寄存器访问） | 不进入本流程 |
| 非法核芯功能扩展寄存器访问 | `CFXREG` | 当前运行模式 monitor（不进入被访问的核芯功能扩展） |
| cfx 来源掩码拒绝（`cfxtrap`/`cfxmem`/`cfxreg`/`cfxexe`） | `CFXPERM` | 当前运行模式 monitor |
| 页表权限拒绝 / 小页缺失 / 页表缺失（`PTWFAULT`，细节 `cfx_ptw cg8 rc4`） | `PTWFAULT`（`1<<15`） | 当前运行模式 monitor |
| 核内地址空间或内部存储故障（非 PTW） | `CFXMEM` | 当前运行模式 monitor |
| PTE 物理访问/回写失败 | `PTWFAULT` + `cfx_ptw cg8 rc4` 的 `PTWACCERR` | 当前运行模式 monitor |
| 非 `trap`/`escape`/`cfx2*` 路径的 `ILLI`/`UNDI`/`RASOF`/`RASUF`/`MALIGN`/`IALIGN` | 同名原因 | 当前运行模式 monitor |
| `escape` 帧错误或目标错误 | `CFXESC` | 当前核芯功能扩展（保持既有语义，不属于 monitor 路由） |

- `CFXMEM` 覆盖：`ptw_enable = 0` 且 `addr[47:42] = 0` 的普通访存；reserved cfx（`6–14`、`16–31`、`34–60`）的普通 `ld/st`；SRAM/MMIO 越界或非法核内偏移；**不含**页表缺失/权限拒绝与 PTE 访问失败。
- PTE 物理访问/回写失败为 `PTWFAULT` + `cfx_ptw cg8 rc4` 的 `PTWACCERR`（`CFXMEM` = 0，`cause_info` = PTE 物理地址）；不进入 `cfx_ptw` 自己的异常入口，也不归 `CFXPERM`。
- 页表**缺失**（L1/L2 `P = 0`、SPF/GPF 对应小页位为 0）与页表**权限**拒绝（HSJU 或 R/W/X 不符）统一为 `PTWFAULT`，细节位（`MISS*`/`NUPERM`–`NXPERM`）写入 `cfx_ptw cg8 rc4`，目标均为当前运行模式 monitor。
- reserved cfx 的普通 `ld/st` 归 `CFXMEM`，`trap`/`escape` 归 `ILLI`，两者目标均为当前运行模式 monitor。

**（二）monitor 异常编号**

monitor 的异常原因使用 DADAO 位索引（`excp_cause_id = 1 << n`）：

| 名称 | 位索引 |
| --- | --- |
| `CFXTRAP` | 0 |
| `CFXMEM` | 1 |
| `CFXREG` | 2 |
| `CFXESC` | 3 |
| `CFXPERM` | 7 |
| `ILLI` | 8 |
| `UNDI` | 9 |
| `RASOF` | 10 |
| `RASUF` | 11 |
| `MALIGN` | 12 |
| `IALIGN` | 13 |
| `PTWFAULT` | 15 |

上表覆盖 `[15:0]` 同步 cause；`PTWFAULT` 的细节不在 `excp_cause_id`，而在 `cfx_ptw cg8 rc4` 的 16 位 one-hot 位图（§4.5）；`cause_info` 恒为地址。

**（三）异常进入步骤**

1. **确定异常原因与目标 cfx**：同步异常按（一）与（二）确定（`CFXTRAP` 目标为目标 `cfxha`，`CFXESC` 目标为当前核芯功能扩展）。
2. **同步异常不可屏蔽**：同步异常全部不可屏蔽，不查任何异常原因掩码。
3. **更新陷入计数**：按异常类型递增目标 cfx 的 `trap_num`（`trap` 指令）或 `excp_sync_num`（其它同步异常）。
4. **保存现场（入口记录 + 出口意图）**：把 `excp_prev_run_mode`（异常前运行模式）、`excp_prev_cfx_code`（异常前的当前核芯功能扩展编号 `inner_cfx_code`，**在本步之后才被第 5 步改写**）、`excp_prev_intr_mask`（进入前运行模式 monitor 的 `cg15 rc2` 快照）、`excp_cause_ip`（触发指令地址）、`excp_cause_id`、`excp_cause_info` 写入目标 cfx 的 `cg4 rc0`–`rc5`（`rc2` = 前模式 mask、`rc3` = 触发指令地址）；同时把入口记录 `rc0`/`rc1`/`rc2`/`rc3` 分别复制到目标 cfx `cg5` 的 `rc0`/`rc1`/`rc2`/`rc3` 作为出口意图。**先保存前模式 mask，再屏蔽进入后模式**：本步只读快照，不改写任何 monitor 的 `cg15 rc2`。
5. **模式/目标切换并屏蔽进入后模式**：`inner_run_mode` 取目标 cfx 的 `<mode>_switch_run_mode`（`rc14`），`inner_cfx_code` 取目标 cfx；随后把**进入后运行模式 monitor 的 `cg15 rc2`** 全置 1。该屏蔽与切模式/跳转原子完成，在异常向量第一条指令前生效。**`trap` 与其它同步异常同规则**（进入即屏蔽）；软件保存完现场、确认可接受抢占后，再按策略把关心的源位清 0 开部分源。
6. **跳转至异常向量**：跳转至目标 cfx 的 `<mode>_excp_vector`（`rc15`）。该地址与普通访存规则一致：`ptw_enable=0` 或地址 `addr[47:42] != 0` 时为核内地址，`ptw_enable=1` 且 `addr[47:42] = 0` 时为虚拟地址。软件须保证异常向量所在页不会发生页缺失，硬件不提供向量缺失的恢复机制。

**（四）伪代码**

```
// 注：伪代码中 cause 为 one-hot 值（如 CFXTRAP = 1<<0 = 1，ILLI = 1<<8 = 256）；
//     异常原因表中 `1 << n` 的 n 即位索引，cause = 1 << n。
//     同步异常全部不可屏蔽；异步中断的进入见 §5.3、退出见 §5.4。
// 1. 确定异常原因与目标 cfx
// temp_monitor_code 为伪代码临时变量：当前运行模式 monitor（U-mode→0、J-mode→1、S-mode→2、H-mode→3）
case inner_run_mode of
    U-mode: temp_monitor_code <= 0
    J-mode: temp_monitor_code <= 1
    S-mode: temp_monitor_code <= 2
    H-mode: temp_monitor_code <= 3

if instruction ∈ {TRAP, CFX2RD, CFX2RC}:
    if cfxha ∈ {6..14, 16..31, 34..60}:
        cause          <= ILLI
        temp_cfx_code  <= temp_monitor_code         // reserved → 当前运行模式 monitor
    elif instruction == TRAP
       and (cfx_⟨cfxname⟩_<mode>_cfxtrap & (1 << inner_cfx_code)) != 0:
        cause          <= CFXPERM                   // 目标 cfxtrap mask 拒绝源 cfx → 当前 monitor
        temp_cfx_code  <= temp_monitor_code
    elif instruction ∈ {CFX2RD, CFX2RC}
       and (cfx_⟨cfxname⟩_<mode>_cfxreg & (1 << inner_cfx_code)) != 0:
        cause          <= CFXPERM                   // 目标 cfxreg mask 拒绝源 cfx → 当前 monitor
        temp_cfx_code  <= temp_monitor_code
    elif instruction == TRAP:
        cause          <= CFXTRAP                   // 合法且被允许 → 目标 cfx
        temp_cfx_code  <= cfxha
    else:
        ; CFX2RD/CFX2RC 合法且被允许 → 正常寄存器访问，不进入本流程
        return
elif instruction == ESCAPE:
    ; escape 帧错误/目标错误 → 当前 cfx（§5.4），不属于 monitor 路由
    cause          <= CFXESC
    temp_cfx_code  <= inner_cfx_code
elif sync_cause ∈ {CFXREG, CFXPERM, CFXMEM, ILLI, UNDI, RASOF, RASUF, MALIGN, IALIGN}:
    ; 同步异常（非 trap/escape/cfx2* 路径）一律进入当前运行模式 monitor
    temp_cfx_code  <= temp_monitor_code
elif sync_cause == PTWFAULT:
    ; 页表缺失/权限拒绝/PTE 访问失败：cause = PTWFAULT，细节在 cfx_ptw cg8 rc4
    ; 与普通同步异常同规则进入当前运行模式 monitor
    temp_cfx_code  <= temp_monitor_code

// 2. 同步异常全部不可屏蔽，不查任何异常原因掩码

// 3. 更新陷入计数
if cause == CFXTRAP:
    cfx_⟨cfxname⟩_trap_num        <= cfx_⟨cfxname⟩_trap_num + 1
else:
    cfx_⟨cfxname⟩_excp_sync_num   <= cfx_⟨cfxname⟩_excp_sync_num + 1

// 4. 保存现场：入口记录 cg4 rc0–rc5 + 出口意图 cg5 rc0–rc3
//    （rc2 = 进入前模式 mask、rc3 = 同步触发指令地址；只读快照，不改写任何 monitor 掩码）
case inner_run_mode of
    U-mode: temp_prev_intr_mask <= cfx_umon_async_intr_mask
    J-mode: temp_prev_intr_mask <= cfx_jmon_async_intr_mask
    S-mode: temp_prev_intr_mask <= cfx_smon_async_intr_mask
    H-mode: temp_prev_intr_mask <= cfx_hmon_async_intr_mask
cfx_⟨cfxname⟩_excp_prev_run_mode  <= inner_run_mode
cfx_⟨cfxname⟩_excp_prev_cfx_code  <= inner_cfx_code
cfx_⟨cfxname⟩_excp_prev_intr_mask <= temp_prev_intr_mask     // rc2：进入前当前模式 monitor 的 cg15 rc2
cfx_⟨cfxname⟩_excp_cause_ip       <= inner_excp_cause_ip     // rc3：同步为触发指令地址
cfx_⟨cfxname⟩_excp_cause_id       <= inner_excp_cause_id
cfx_⟨cfxname⟩_excp_cause_info     <= inner_excp_cause_info
cfx_⟨cfxname⟩_excp_escape_run_mode    <= inner_run_mode
cfx_⟨cfxname⟩_excp_escape_cfx_code    <= inner_cfx_code
cfx_⟨cfxname⟩_excp_escape_intr_mask   <= temp_prev_intr_mask   // rc2
cfx_⟨cfxname⟩_excp_escape_ip          <= inner_excp_cause_ip   // rc3

// 5. 模式/目标切换并屏蔽进入后模式（trap 与其它同步异常同规则）
inner_run_mode <= cfx_⟨cfxname⟩_<mode>_switch_run_mode
inner_cfx_code <= temp_cfx_code
case inner_run_mode of
    U-mode: cfx_umon_async_intr_mask <= 0xFFFF_FFFF_FFFF_FFFF
    J-mode: cfx_jmon_async_intr_mask <= 0xFFFF_FFFF_FFFF_FFFF
    S-mode: cfx_smon_async_intr_mask <= 0xFFFF_FFFF_FFFF_FFFF
    H-mode: cfx_hmon_async_intr_mask <= 0xFFFF_FFFF_FFFF_FFFF

// 6. 跳转至异常向量
inner_inst_pointer <= cfx_⟨cfxname⟩_<mode>_excp_vector
```

同步异常全部不可屏蔽，不查异常原因掩码；异步中断的进入见 §5.3、退出见 §5.4。

### 5.3 异步中断进入流程

异步中断由 `cfx_hart`（cfxha 15）统一承接（hart-first），与同步异常分流：不进入当前运行模式 monitor，也不直接进入源 cfx。`cg15` 是**入口记录/捕获缓冲**（每次进入整体覆盖），**出口意图**在 `cfx_hart` 自己的 `cg5 rc0`–`rc3`；同步与异步**共用**同一 `escape` 出口（§5.1/§5.4）。进入后软件可搬运到任务现场并 handoff 到 `cfx_smon`，也可在处理完毕后直接 `escape cfx_hart` 返回。本节冻结进入语义，返回、嵌套与计数见 §5.4；源内动作（如 TIMER 计数、DMA 完成、UART 收发、块设备命令完成）仍由源 cfx 定义。

**（一）源身份、源侧 mask/pending/ack 与运行模式掩码**

- **源身份 = 源 cfxha**：`TIMER` = 15（`cfx_hart`）、`PMEM_DMA` = 32（`cfx_pmem`）、`BLK` = 33（`cfx_blk`）、`UART` = 61（`cfx_uart`）。异步源**不占 `excp_cause_id`**，没有独立 cause 编号；一个源 cfx 至多一个异步 cause，同源内的差异（`DONE`/`ERROR`、子事件 `pending`）回源 cfx 寄存器区分。
- **源侧三寄存器（`cg16`）**：每个源在自身 cfx 的 `cg16` 提供 `rc16` mask、`rc17` pending、`rc18` ack（W1C）。`rc16` 位 = 该源子事件（`1=屏蔽`、`0=允许`，复位全 1）；`rc17` 位 = 该源子事件（事件置位、**ack 才清**、异步进入不清，复位 0，RO）；`rc18` 写 1 清 `rc17` 对应位（读 0；对已清位写 1 为 no-op；保留位写 1 忽略）。`TIMER` 当前只有 bit0（cmp 到期）；`PMEM_DMA` 当前只有 bit0（传输结束）；`BLK` 当前只有 bit0（命令完成）；`UART` 使用 bit32/bit33（UART32/UART33）。`mask`/`ack` 的写权限按 `<mode>_cfxreg` 两轴矩阵放行（默认只 supv/hypv，平台可按需放开 user/jail）；`pending` 为 RO，user/jail 读取不受上述 `mask`/`ack` 写权限限制（仍按该 cfx 的常规访问两轴放行）。
- **运行模式掩码归 monitor**：`cfx0`/`cfx1`/`cfx2`/`cfx3`（`umon`/`jmon`/`smon`/`hmon`）的 `cg15 rc2` 为 `cfx_<monitor>_async_intr_mask`：位 = 源 cfxha，`0=允许`、`1=屏蔽`，复位全 1；`cg15 rc3` 保留（访问 ⇒ `CFXREG`）。异步进入判定时按**当前运行模式**取该模式 monitor 的掩码求值（U→umon、J→jmon、S→smon、H→hmon）。
- **进入即屏蔽**：硬件先把进入前运行模式 monitor 的 `cg15 rc2` 抄入 `cfx_hart cg15 rc2`（和 hart `cg5 rc2`），再把**进入后运行模式 monitor（取 `cg15 rc14`）的 `cg15 rc2`** 全置 1；软件保存现场、确认可接受抢占后，再按策略把关心的源位清 0 开部分源（先 ack 已进入的源，再开源）。
- **没有全局掩码/运行期行**：`cfx_hart cg15` 只放入口记录与 pending 汇总；进入时同样先保存前模式 mask、再置进入后模式全 1。`escape` 按出口意图 `rc2` **整字恢复**目标模式 monitor 的 `cg15 rc2`（§5.1/§5.4）。
- **运行模式上限（进入判据）**：异步进入还要求**当前运行模式 ≤ `cfx_hart cg15 rc14`（`async_switch_run_mode`）**。`rc14` 既是进入后的目标模式，也规定可从哪些模式进入：默认 `rc14 = 2`（supv）⇒ 在 `user`/`jail`/`supv` 可进入、**`hypv` 不被异步打断**；平台若要让异步进入落到 `hypv`，须显式把 `rc14` 配成 3（此时可从任意模式进入）。上限不满足 ⇒ **不进入**：源 pending 与 `cg15 rc5` 保留、不报错、不丢事件，条件持续有效时在后续指令边界重判。由于进入已保证「被中断模式 ≤ 目标模式」，`escape` 的「目标模式不得升权」（§5.1/§5.4）对异步返回天然成立，无需豁免。

**（二）pending 语义（事件置位、ack 才清）**

- **源 pending 归源**：源事件到达时硬件置该源 `cg16 rc17` 的对应子事件位；**异步进入不清**；只有该源 `cg16 rc18` 的 W1C 才清。事件幂等、不计数，软件不写源 `pending`（RO）。
- `cfx_hart cg15 rc5`（`async_src_pending`）是**原始 pending 汇总**（位 = 源 cfxha）：某源 `pending` 任一子事件置位时置位，该源 `pending` 全清（ack 后）时落位；异步进入不清、不计数。它只是聚合视图，handler 需要子事件细节时回源读 `cg16 rc17`。
- `TIMER` 的 `pending` 置位还要求 `ENABLE=1`（§4.7）；`ENABLE=0` 时到期不置位，`ENABLE` 0→1 且 `cfx_time_value >= timer_cmp` 时立即置位一次（使能即检）。`PMEM_DMA` 的 `pending` 在传输结束（`DONE` 或 `ERROR`）时置位，ack 前多次完成合并为 bit0。`BLK` 的 `pending` 在块设备命令完成（`DONE` 或 `ERROR`）时置 bit0，ack 前多次完成合并为 bit0。`UART` 的 `pending` 在 UART32/UART33 产生中断事件时置 bit32/bit33，按子事件分别 ack。

**（三）同一界多源与捕获缓冲（每次进入覆盖）**

- 在同一指令边界上逐源判定：`(源 pending & ~源 mask) != 0` 且**当前运行模式 ≤ `cg15 rc14`** 且当前运行模式 monitor 的 `cg15 rc2[源 cfxha] == 0` 且（`TIMER` 还要求 `ENABLE=1`）。所有满足条件的源**一次性**合并进入**同一次捕获**：`async_src_frame` = 这些源 cfxha 位的并集，`excp_async_num` **每次进入 +1**（与源个数无关）；不按 cfxha 串行、不拆成多次进入。
- **每次进入整体覆盖**：硬件**不因 `async_src_frame != 0` 拒绝进入**，每次异步进入都覆盖 `cg15`（`prev_*`/`cause_ip`/`src_frame`）。没有"帧活动期"、没有 `frame_valid`，也没有"软件写 0 释放帧"。
- `async_src_frame` 是最近一次进入的**捕获快照**，不是"活动帧"：软件在关中断窗口把它与 GPR 搬到本任务现场后，`cg15` 只保留入口记录语义，返回由 `cfx_hart cg5 rc0`–`rc3` 的出口意图承担。`async_src_pending`（`rc5`）不因进入变化。

**（四）精确点**

- 异步在**指令边界**识别；被中断指令**已提交**（`rb0` 已更新；`call` 已写 `ra63`、`ret` 已弹栈）。
- `async_cause_ip` = **提交后的 `rb0`**（跳转即目标）；软件据它重建返回现场、**不重放**被中断指令。因此"跳转指令执行后、目标指令取指前到期"的异步，返回点是跳转目标。

**（五）进入步骤**

```
// 源侧（与当前模式无关）：
// - TIMER：已 arm 的 deadline 到期且 ENABLE=1 ⇒ cfx_hart_timer_pending[0] <= 1（每 deadline 一次）
// - PMEM_DMA：DONE 或 ERROR 置位 ⇒ cfx_pmem_dma_pending[0] <= 1（ack 前多次完成合并）
// - BLK：块设备命令完成（DONE 或 ERROR）⇒ cfx_blk_irq_pending[0] <= 1（ack 前多次完成合并）
// - UART：UART32/UART33 中断事件 ⇒ cfx_uart_irq_pending[32]/[33] <= 1
// - 汇总视图：源 pending 非 0 ⇒ cfx_hart_async_src_pending[src_cfxha] <= 1；全清 ⇒ 0

// 指令边界（当前指令已提交）：
// 运行模式上限：仅当 inner_run_mode <= cfx_hart_async_switch_run_mode（rc14）时才可能进入
case inner_run_mode of
    U-mode: temp_mask <= cfx_umon_async_intr_mask
    J-mode: temp_mask <= cfx_jmon_async_intr_mask
    S-mode: temp_mask <= cfx_smon_async_intr_mask
    H-mode: temp_mask <= cfx_hmon_async_intr_mask

temp_allowed <= 0
if (cfx_hart_timer_pending & ~cfx_hart_timer_mask) != 0
   and (temp_mask & (1 << 15)) == 0
   and cfx_hart_timer_ctrl.ENABLE == 1:
    temp_allowed <= temp_allowed | (1 << 15)
if (cfx_pmem_dma_pending & ~cfx_pmem_dma_mask) != 0
   and (temp_mask & (1 << 32)) == 0:
    temp_allowed <= temp_allowed | (1 << 32)
if (cfx_blk_irq_pending & ~cfx_blk_irq_mask) != 0
   and (temp_mask & (1 << 33)) == 0:
    temp_allowed <= temp_allowed | (1 << 33)
if (cfx_uart_irq_pending & ~cfx_uart_irq_mask) != 0
   and (temp_mask & (1 << 61)) == 0:
    temp_allowed <= temp_allowed | (1 << 61)

if temp_allowed != 0 and inner_run_mode <= cfx_hart_async_switch_run_mode:
    // 入口记录写在 cg15（不写 hart cg5 rc0–rc3）
    cfx_hart_async_src_frame             <= temp_allowed      // rc4：同一界多源位并集；每次进入整体覆盖
    // rc5（原始 pending 汇总）不在此写入：由源 pending 持续维护
    cfx_hart_async_prev_run_mode         <= inner_run_mode    // rc0
    cfx_hart_async_prev_cfx_code         <= inner_cfx_code    // rc1
    cfx_hart_async_prev_intr_mask        <= temp_mask         // rc2：进入前当前模式 monitor 的 cg15 rc2
    cfx_hart_async_cause_ip              <= rb0               // rc3：已提交指令之后
    // 出口意图写在 hart 自己的 cg5 rc0–rc3
    cfx_hart_excp_escape_run_mode        <= inner_run_mode
    cfx_hart_excp_escape_cfx_code        <= inner_cfx_code
    cfx_hart_excp_escape_intr_mask       <= temp_mask         // rc2
    cfx_hart_excp_escape_ip              <= rb0               // rc3
    inner_run_mode                       <= cfx_hart_async_switch_run_mode   // 取 rc14（复位 2 = supv）
    // 进入即屏蔽：置进入后运行模式 monitor 的 cg15 rc2 全 1（与跳转原子）
    case inner_run_mode of
        U-mode: cfx_umon_async_intr_mask <= 0xFFFF_FFFF_FFFF_FFFF
        J-mode: cfx_jmon_async_intr_mask <= 0xFFFF_FFFF_FFFF_FFFF
        S-mode: cfx_smon_async_intr_mask <= 0xFFFF_FFFF_FFFF_FFFF
        H-mode: cfx_hmon_async_intr_mask <= 0xFFFF_FFFF_FFFF_FFFF
    inner_cfx_code                       <= 15
    inner_inst_pointer                   <= cfx_hart_async_excp_vector       // 取 rc15
    cfx_hart_excp_async_num              <= cfx_hart_excp_async_num + 1
// 否则：无放行源，或当前运行模式高于 rc14（模式上限）⇒ 不进入；源 pending 与 cg15 rc5 保留（没有任何"帧活动期"门控，也不报错）
```

**（六）handler 取值（异步无 `cause_info`）**

- 异步进入**不携带 `cause_info`**：`async_src_frame` 的位集合即"本次进入有哪些源"；handler 按这些位回**源 cfx**读寄存器并 **ack**——`TIMER` → `cfx_hart cg16 rc17`（pending）与 `cfx_hart cg16 rc18`（ack），需要细分时读 `cfx_hart cg16 rc0`/`rc1`；`PMEM_DMA` → `cfx_pmem cg16 rc17`/`rc18`，并按需读 `cfx_pmem cg15 rc4`（`dma_status`，含 `ERR_CODE`）；`BLK` → `cfx_blk cg16 rc17`/`rc18`，并按需读 `cfx_blk cg15 rc6`（`status`）与 `rc7`（`err_code`）；`UART` → `cfx_uart cg16 rc17`/`rc18`，按 bit32/bit33 区分 UART32/UART33。
- **handler 必须在 `escape` 前 ack 已进入的源**；若想延后处理，保持该源 `cg16 rc16` mask 为 1（屏蔽）即可，pending 保留。`from_user` = `async_prev_run_mode == user`；`cg15 rc0`–`rc5` 为 HW/RO（软件只读）；快照由软件搬到内存，返回前写回 `cfx_hart cg5 rc0`–`rc3`（出口意图），不写 `cg15`。

**（七）入口搬运与系统态策略**

- **入口搬运（软件）**：异步进 hart 后，软件在**关中断窗口**把 `cg15`（`async_prev_run_mode`/`async_prev_cfx_code`/`async_cause_ip`/`async_prev_intr_mask`/`async_src_frame`）与 **`cfx_hart cg5 rc0`–`rc3`** + GPR 拷到本任务现场（`task_pt_regs`），随后可进入 `cfx_smon`（`trap cfx_smon` 或等价 handoff）。进入后目标模式 monitor 的 `cg15 rc2` 已被硬件置全 1；软件保存完现场、ack 已进入的源之后，再按策略把允许的源位清 0 逐步开源。
- **`cfx_smon` 是普通系统态**：临界区屏蔽中断，正常运行允许中断；smon 中再来的 async 照常进 hart、覆盖 `cg15`，软件把它当**新的捕获**，**嵌套由软件自行处理**（必要时软件保存/恢复 `cg5`）。
- **用户态与系统态的区别只在处理方式**：用户态 async 切内核栈 + 信号/调度；系统态 async 在 kernel 栈直接处理 / 设 `need_resched`。
- **计数**：`cfx_hart` 的 `excp_async_num`（`cg7 rc4`）按进入次数计（每次进入 +1，与源个数无关）；`escape_num`（`cg7 rc5`）每次 `escape` 执行 +1（同步/异步一视同仁）。
- **pending 不迁移**：源 pending 记在源 cfx（`TIMER` 在 per-hart `cfx_hart cg16 rc17`、`PMEM_DMA` 在 `cfx_pmem cg16 rc17`、`BLK` 在 `cfx_blk cg16 rc17`、`UART` 在 `cfx_uart cg16 rc17`），`cg15 rc5` 只是汇总；跨模式切换不搬移、不迁移，**ack 是唯一清除**；任务退出时未 ack 的源 pending 丢弃、依赖源重触发。

### 5.4 异常退出流程

通过 `escape cfxHA` 完成异常退出；`cfxha` 必须是当前执行的核芯功能扩展（`inner_cfx_code`）。同步与异步**共用**这一出口：同步帧的出口意图在目标 cfx 的 `cg5 rc0`–`rc3`，异步帧的在 `cfx_hart cg5 rc0`–`rc3`（§5.2、§5.4）；`cg15` 是入口记录/捕获缓冲，不承担返回角色。编码与合法性检查统一见 §5.1。下面的步骤和伪代码描述硬件的退出语义：

0. **检查编码与目标**：若 `imms18 != 0`（SBZ 非零），触发 ILLI；若 `cfxha` 为 reserved，触发 ILLI；若 `cfxha != inner_cfx_code`（目标错误）、目标 cfx（`rc1`）未实现、目标运行模式（`rc0`）**高于**当前 `inner_run_mode`（升权）、或目标模式没有对应的 monitor（如 `jail` 的 `jmon` 不存在），触发当前 cfx 的 `CFXESC`——全部在切换任何状态前判定。

   > **测试机例外（`Kaiwu-Tiny`）**：`Kaiwu-Tiny` 对**已分配但未实现**的 cfx 执行 `escape`（指令 `cfxha` 指向该 cfx）⇒ `ILLI`（依据 `Kaiwu §3`/`§4.4`，与 `trap` 到未实现 cfx 同规，均进 hmon 向量）。出口意图 `rc1` 的返回目标 cfx 未实现**不属本例外**，仍按本步 ⇒ `CFXESC`。该例外**只适用于 `Kaiwu-Tiny`**；`Kaiwu-Vast` 不适用，未实现 cfx 仍按本步 ⇒ `CFXESC`。`cfxha` 为 reserved 的 `ILLI` 判定（本步第二支）不变，仍**先于**本例外。

1. **恢复运行模式与当前 cfx**：`inner_run_mode ← cg5 rc0`、`inner_cfx_code ← cg5 rc1`。
2. **更新退出计数并跳转**：`cfx_⟨cfxname⟩_escape_num` 递增 1；`inner_inst_pointer ← cg5 rc3`（返回地址精确取该值）。
3. **恢复来源掩码（与切模式/切 cfx/跳转原子）**：把 `cg5 rc2` **整字**写入目标运行模式 monitor 的 `cg15 rc2`（user→umon、supv→smon、hypv→hmon）；写入在 `rc3` 的第一条指令前生效。跨模式 continuation 时软件须在 `escape` 前重写出口意图（`rc0`–`rc3`），不把入口保存的旧 mask 套到目标模式行。

```
// 0. 检查编码与目标（无“帧有效位”）
if imms18 != 0:
    cause <= ILLI                            // imms18 必须为 0（SBZ）
    ; 进入当前模式 monitor
    goto check_nonmaskable
if cfxha ∈ {6..14, 16..31, 34..60}:
    cause <= ILLI
    ; 进入当前模式 monitor
    goto check_nonmaskable
if cfxha != inner_cfx_code:
    cause <= CFXESC                          // 目标错误
    ; 进入当前 cfx（CFXESC 为不可屏蔽）
    temp_cfx_code <= inner_cfx_code
    goto check_nonmaskable
target_mode <= cfx_⟨cfxname⟩_excp_escape_run_mode       // rc0
target_cfx  <= cfx_⟨cfxname⟩_excp_escape_cfx_code       // rc1
if target_mode > inner_run_mode:             // 不得升权
    cause <= CFXESC
    temp_cfx_code <= inner_cfx_code
    goto check_nonmaskable
if !implemented(target_cfx):
    cause <= CFXESC
    temp_cfx_code <= inner_cfx_code
    goto check_nonmaskable
case target_mode of
    user: temp_monitor <= cfx_umon
    jail: temp_monitor <= cfx_jmon
    supv: temp_monitor <= cfx_smon
    hypv: temp_monitor <= cfx_hmon
if !implemented(temp_monitor):               // 例：jail 的 jmon 不存在
    cause <= CFXESC
    temp_cfx_code <= inner_cfx_code
    goto check_nonmaskable

// 1. 恢复运行模式与当前 cfx（取自出口意图 rc0/rc1）
inner_run_mode   <= target_mode
inner_cfx_code   <= target_cfx
// 2. 更新退出计数并跳转
cfx_⟨cfxname⟩_escape_num <= cfx_⟨cfxname⟩_escape_num + 1
inner_inst_pointer       <= cfx_⟨cfxname⟩_excp_escape_ip   // rc3
// 3. 按 rc2 整字恢复目标模式 monitor 的 cg15 rc2（与上述切换/跳转原子）
temp_monitor.cg15_rc2    <= cfx_⟨cfxname⟩_excp_escape_intr_mask
```

**异步返回与嵌套纪律**（异步进入见 §5.3）：

- **同步/异步共用 `escape` 出口**：异步处理后可用 `cfx_hart cg5 rc0`–`rc3` 的出口意图执行 `escape cfx_hart`，返回被中断现场（`rc3` = 已提交指令之后的 `rb0`，**不重放**）；目标模式不得升权、目标 cfx 未实现或目标模式无 monitor ⇒ `CFXESC`（§5.1/§5.4）。由于进入上限（当前模式 ≤ `rc14`）已保证异步返回的目标模式不低于被中断模式，异步返回不会触发升权检查。返回也可经 smon/umon 正常路径。**嵌套纪律（软件快照）**：硬件只有单帧；入口把 `cg15`（入口记录）与 `cfx_hart cg5 rc0`–`rc3`（出口意图）抄到每任务/每 CPU 内存，返回前按 LIFO 写回 `rc0`–`rc3` 再 `escape`。
- 异步中断的抢占顺序与多 hart 接收规则列入后续修订；第 5 章冻结"统一进入 `cfx_hart`""同一界多源一次捕获""运行模式上限（当前模式 ≤ `cg15 rc14`，默认不打断 `hypv`）""每次进入覆盖（无 `frame_valid`）""`cfx_smon` handoff 与软件处理嵌套""同步/异步共用 `escape` 出口（`cg5 rc0`–`rc3`）"六条。

---

## 附录：版本与变更记录

> **发布动作**：把顶部 `-rc` 段去 `-rc` 并补发布日期；`-rc` 段只在确有未发布改动时新开。

### 0.8.5-rc（未发布）

- **新增 `cfx_blk`（cfxha 33）块设备专有节**：`INFO`/`READ`/`WRITE`/`FLUSH` 单请求命令；`cg8` 上报 `exist`、扇区大小、总扇区数、flags（只读/可移除/写保护）与单次最大传输扇区数；`cg15` 提供 LBA（64 位，`lo`/`hi` 两个 rc）、扇区数、DMA 地址（56 位 PA、8 字节对齐）、命令+START、状态（BUSY/DONE/ERROR）与 `ERR_CODE`（bit0–7 请求错误、bit8–15 介质错误，各段 one-hot）；`cg16` 提供命令完成的 mask/pending/ack，与 `cfx_pmem` 同构；版本号沿用通用寄存器。内容同步。
- **DMA 条款增加 `cfx_blk` 例外**：保留「各 cfx 不设通用的 per-cfx DMA」，`cfx_blk` 自带 DMA 与 `cfx_pmem` 同套 D-cache 一致性规则——硬件不 snoop；`START` 前 `clean`、完成后 `invalidate`；`BUSY` 期间中间内容无保证；`fence` 不替代维护。
- **保留 cfx 区间由 `33–60` 改为 `34–60`**（`cfx_blk` 占用 33）；异步源新增块设备命令完成（源 cfxha 33）。
- **随 SEE/SBI 互锁组升 0.8.5-rc**（与 SBI 同号）：本册既有运行模式、异常、寄存器与地址空间语义不变。
- **异常退出补测试机例外注记**：`Kaiwu-Tiny` 对已分配但未实现的 cfx 执行 `escape`（指令 `cfxha` 指向该 cfx）⇒ `ILLI`（依据 `Kaiwu` 测试机约定，与 `trap` 到未实现 cfx 同规）；出口意图返回目标 cfx 未实现不属该例外，仍 `CFXESC`；`Kaiwu-Vast` 不适用；reserved 的 `ILLI` 判定不变。本册版本号不变。
- **`cg6` 空间起始偏移对齐规定**：`exists = 1` 的空间块 `space_start` 低 16 位必须为 0（64 KiB 对齐）；该约束是软件可见空间块描述的静态要求，平台分配的每个空间块起始偏移都须满足，与 `start + size ≤ 2^42` 及 `exists = 0` 时读 0 一致。内容同步，版本仍 0.8.5-rc。

### 0.8.4（2026-12-04）

- 第 5 章重排（内容改，版本仍 0.8.4）：5.2 同步异常进入流程 / 5.3 异步中断进入流程 / 5.4 异常退出流程，语义不变。
- **随 SEE/SBI 互锁组升 0.8.4**：semihosting 的 `SYS_CLOSE` 标准句柄 no-op 与 `SYS_ELAPSED` 时基口径落在 `Kaiwu`；本册运行模式、异常、寄存器与地址空间语义不变。
- **（内容改，版本仍 0.8.4）**：`cfx_pmem_exist` 定义为 64 位位图（RO、上电由硬件设置，bit i = 第 i 个 PM 区域存在）；`cg12`/`cg13`/`cg14` 仅 `pmem_exist` 置位的 rc 可访问，访问不存在（exist=0）区域 ⇒ `CFXREG`；删除 PM 区域数量上限的过时表述（PM 区域可不连续），物理地址匹配只取存在（`pmem_exist` 置位）的区域。内容同步。

### 0.8.3（2026-12-03）

- **随 SEE/SBI 互锁组升 0.8.3**：semihosting `SYS_ISTTY` 的标准句柄语义落在 `Kaiwu`；本册运行模式、异常、寄存器与地址空间语义不变。

### 0.8.2（2026-12-02）

- **进入即屏蔽（同步异常、`trap`、异步）**：进入时硬件先保存**进入前运行模式 monitor** 的 `cg15 rc2` 快照（`cg4 rc2`/`cg5 rc2`/`cfx_hart cg15 rc2`），再把**进入后运行模式 monitor 的 `cg15 rc2`** 全置 1；软件保存现场、确认可接受抢占后再按策略开部分源。`trap` 与其它同步异常同规则；`escape` 仍按出口目标模式恢复 mask，跨模式 continuation 由软件重写出口意图。内容同步。

- **现场寄存器字段重排（cg4/cg5/cfx_hart cg15）**：`cg4`/`cg5` 的 `rc2`/`rc3` 互换——`cg4 rc2 = prev intr mask`、`rc3 = excp cause ip`（原「prev ip」显示名改为「excp cause ip」）；`cg5 rc2 = escape intr mask`、`rc3 = escape ip`；`cfx_hart cg15 rc2 = async prev intr mask`、`rc3 = async cause ip`（原「async prev ip」显示名改为「async cause ip」）。内容同步。

- **monitor 异步掩码迁到 `cg15 rc2`**：`cfx_umon`/`cfx_jmon`/`cfx_smon`/`cfx_hmon` 的 `async_intr_mask` 由 `cg15 rc3` 改为 `cg15 rc2`；`cg15 rc3` 保留、读 0。内容同步。

- **`cfx_hart cg8` 新布局（全只读）**：`rc0 = current run mode`、`rc1 = current cfx code`、`rc2` 保留（读 0、写 ⇒ `CFXREG`）、`rc3 = hart id`、`rc4 = cycle`、`rc5 = insn`；不提供 current intr mask 寄存器。内容同步。

- **保留寄存器口径订正（内容订正，版本仍 0.8.2）**：`cfx_hart cg8 rc2` 为保留寄存器，读/写都触发 `CFXREG`（不再是「读 0、写 ⇒ `CFXREG`」）；`cfx0`–`cfx3` 的 `cg15 rc3` 改为「访问 ⇒ `CFXREG`」（不再「读 0」）；`cfx_hart cg9` 整组删除；保留项说明统一为「保留（访问 ⇒ `CFXREG`）」，不写历史用途，尾部连续保留按范围合并。内容同步。

### 0.8.1（2026-11-28）

- **现场寄存器组重排（cg4/cg5/cg6/cg7）**：`cg4` 改为**同步异常现场寄存器**（入口记录 `rc0`–`rc3` + `rc4` cause id / `rc5` cause info，`rc6+` 保留）；`cg5` 改为**退出异常现场寄存器**（出口意图 `rc0`–`rc3`，`rc4+` 保留）；`cg6` 改为**内部空间描述寄存器**（原 cg7 内容整体迁入，16 块、只读）；`cg7` 改为**配置与暂存寄存器**（原 cg4 的 `rc0`–`rc6` 配置/计数 + `rc63` 向下的 scratch）。旧 cg5 的 `rc6`/`rc7` 与 `rc8`–`rc11` 作废；同步进入写目标 cfx 的 `cg4 rc0`–`rc5` 与 `cg5 rc0`–`rc3`，异步进入只写 `cfx_hart cg15` 与 hart 自己的 `cg5 rc0`–`rc3`。内容同步。

- **scratch 数量与分配**：`scratch_regs_num` = N，范围 **2..16**（原 2..64 收窄）；N 为 scratch 总数，从 `rc63` 向下连续分配（N=2 ⇒ `rc63`/`rc62`，N=16 ⇒ `rc63..rc48`）；访问未分配槽或 `rc7`–`rc47` ⇒ `CFXREG`。内容同步。

- **PTW 故障统一为 `PTWFAULT` + `cfx_ptw cg8 rc4`**：同步异常表只保留一个 `PTWFAULT`（`1<<15`）；缺失、权限拒绝与 PTE 物理访问/回写失败的细节改为 `cfx_ptw cg8 rc4` 的 16 位 one-hot（`bit0`–`bit7` `MISSIGP`/`MISSISP`/`MISSIGPF`/`MISSISPF`/`MISSDGP`/`MISSDSP`/`MISSDGPF`/`MISSDSPF`、`bit8`–`bit14` `NUPERM`/`NJPERM`/`NSPERM`/`NHPERM`/`NRPERM`/`NWPERM`/`NXPERM`、`bit15` **`PTWACCERR`**）。删除 `excp_cause_id` 的高位位图（`[32..38]`/`[48..56]`）；`PTWFAULT` 与 `PTWACCERR` 不得互换或混写。内容同步。

- **cfx 编号迁移**：删除 `cfx_llc`，原 **33/34 归 reserved**；`cfx_time` = **62**、`cfx_uart` = **61**、`cfx_power` = 63；保留集改为 **`6–14`、`16–31`、`33–34`、`35–60`**；不保留旧编号别名。内容同步。

- **UART 只保留 2 个实例**：寄存器组 `cg32`/`cg33`（UART32/UART33）、中断子事件 `cfx_uart cg16` 的 bit32/bit33（`mask`/`pending`/`ack`）；UART 中断是异步源、源身份 = cfxha 61，不再在 `cfx_uart` 异常原因表列 UART0–31。内容同步。

- **删除两类中断原因**：`cfx_hart` 删除 `1<<8 IPI`（核间中断）；`cfx_power` 删除 `1<<8 POWEROFF`/`1<<9 HARD_RESET`/`1<<10 SOFT_RESET`（系统控制仍由 `cfx_power_ctrl` 完成）。内容同步。

- **每个非 reserved cfx 统一五种同步原因**：`1<<0 CFXTRAP`、`1<<1 CFXMEM`、`1<<2 CFXREG`、`1<<3 CFXESC`、`1<<7 CFXPERM`；`cfx_ptw`、`cfx_cache`、`cfx_hart`、`cfx_pmem`、`cfx_time`、`cfx_uart`、`cfx_power` 均补齐 `CFXPERM`。内容同步。

- **异步进入增加运行模式上限（内容补充，版本仍 0.8.1-rc）**：异步进入判定在逐源 `(pending & ~源 mask) != 0`、monitor `cg15 rc3[源 cfxha] == 0` 与（`TIMER` 的 `ENABLE=1`）之外，增加**当前运行模式 ≤ `cfx_hart cg15 rc14`（`async_switch_run_mode`）**；`rc14` 同时是进入后的目标模式，默认 2（supv）⇒ `hypv` 不被异步打断，平台配成 3（hypv）时才可从 `hypv` 及更低模式进入。上限不满足 ⇒ 不进入、源 pending 与 `cg15 rc5` 保留、不报错；进入已保证返回不升权，`escape` 的「目标模式不得升权」不变。内容同步。

- **中断源 pending/mask/ack 归源、显式 W1C ack（内容改，新开 0.8.1-rc）**：`TIMER` 与 `PMEM_DMA` 各自在源 cfx 的 `cg16` 提供统一中断面——`rc16` mask（位 = 源子事件，`1=屏蔽`、`0=允许`，复位全 1）、`rc17` pending（事件置位、ack 才清、异步进入不清）、`rc18` ack（W1C，读 0、保留位忽略、幂等）。`TIMER`（`cfx_hart cg16`）的 `rc0` timer ctrl 只保留 bit0 `ENABLE`、`rc1` 为 timer cmp；删除 `cg8 rc4`/`rc5` 的 timer 定义（归 reserved ⇒ `CFXREG`）。`PMEM_DMA`（`cfx_pmem cg16`）子事件合并为 bit0“传输结束（`DONE` 或 `ERROR`）”；删除 `dma_ctrl` 的 bit2 中断使能位（按保留位读 0/写忽略），`dma_status` 的 `DONE`/`ERROR`/`ERR_CODE` 仍由自身 W1C 清。异步进入改为逐源判定 `(pending & ~源mask) != 0` 且 monitor 掩码放行且（timer 要求 `ENABLE=1`），多源合并一次进入；`TIMER` 采用到期边沿置位与 `ENABLE` 0→1 使能即检，写 `cmp` 只重新 arm、不清 pending。`cfx_hart` 异步捕获组由 `cg9` 移到 `cg15`（`rc0`–`rc5` 入口记录、`rc14`/`rc15` 配置，`cg9` 归 reserved），`cg15 rc4` 为本次源集合、`rc5` 为原始 pending 汇总；monitor 的 `async_intr_mask` 由 `cg8 rc1` 移到 `cg15 rc3`（`cg8 rc1` 归 reserved），`escape` 的 `rc11` 整字写目标模式 monitor 的 `cg15 rc3`。现行正文取消“投递/投递即清”提法，统一为“事件 / 异步进入 / ack”。内容同步。

### 0.8.0（2026-11-26）

- **异步 escape 与 cg5/cg9 重排（内容改，定版 0.8.0）**：`cg5` 改为入口记录（`rc0` prev run mode / `rc1` prev cfx code / `rc2` prev ip / `rc3` prev intr mask，均只读，写入 ⇒ `CFXREG`）+ 原因字段（`rc4` cause id / `rc5` cause info）；删除 `excp pending`；新增出口意图 `rc8`–`rc11`（escape run mode / cfx code / ip / intr mask，进入时硬件复制、软件可写，`rc11` 复位全 1）。`cfx_hart cg9` 重排为 `rc0`–`rc3`（同序入口记录、只读）、`rc4` 源集合、`rc5` pending、`rc14` `async_switch_run_mode`、`rc15` `async_excp_vector`，`rc8`/`rc10` 等归 reserved（访问 ⇒ `CFXREG`）。`cg0`–`cg3` 的 `<mode>_switch_run_mode`/`<mode>_excp_vector` 迁至 `rc14`/`rc15`。`escape` 汇编格式改为 `escape cfxHA`（`imms18` 恒 0，非 0 ⇒ `ILLI`），按当前 cfx 的 `cg5 rc8`–`rc11` 返回：目标模式不得升权、目标 cfx 未实现或目标模式无 monitor ⇒ `CFXESC`；`rc11` 整字写目标模式 monitor 的 `cg8 rc1`（与切模式/切 cfx/跳转原子）；不设帧有效位；`escape_num` 每次 +1。同步与异步共用该出口（异步进入只写 `cg9 rc0`–`rc4` 与 hart `cg5 rc8`–`rc11`，不写 hart `cg5 rc0`–`rc3`）。内容同步。

- `cfx_hart cg9 rc6`（`async_switch_run_mode`）口径统一（内容改，版本仍 0.8.0-rc）：该寄存器为 RW 2 位字段，**复位值 2（supv）**，异步进入时按寄存器的**当前值**切换运行模式（软件可改写，默认落 supv）；删除 `cfx_hart` 寄存器表、入口段与异步进入步骤伪码注中把 `rc6` 描述为恒定 supv 的表述，避免读成「不可写、恒 supv」。内容同步。

- `cfx_pmem` DMA 与 D-cache 的一致性语义落地（内容改，版本仍 0.8.0-rc）：DMA 直接读写 PA、**不**与 D-cache 做硬件一致性（不 snoop、不自动失效、不因 cache 状态报异常）；软件负责——`START` 前对 PA 源区间 `clean`（方向 `PA→CFX`）、`DONE` 且 `BUSY=0` 后对 PA 目标区间 `invalidate`（方向 `CFX→PA`），粒度 = cache 行按 PA 区间相交（`cfx_cache` 的 `PA 区间` 范围）；SRAM 属核内空间、不参与维护；写 BootROM/只读区 ⇒ `START` 判失败置 `ERR_CODE` 的 `PA_FAULT`；`BUSY=1` 期间 SRAM 与目标区间内容无保证；`fence` 只约束本 hart 的顺序、不等待 DMA，不能替代维护命令；漏做维护读到旧值属软件错误、硬件不报异常。`cfx_cache` 只增交叉引用（不复制正文），`cfx_time` 增一致性条款。

- 异常原因编码改为**扁平位图**（内容改，版本仍 0.8.0-rc）：`excp_cause_id` 不再区分「大类 + wyde 子原因」两级——`[15:0]` 同步 cause one-hot 与位索引不变；`[39:32]` 为权限类位图（`[32]`–`[38]`，`[39]` 删除、恒 0）、`[55:48]`/`[56]` 为访存/缺失类位图（`[48]`–`[55]`、`[56] ADWBFAIL`，`[57]` 删除、恒 0）；`CFXPERM` 只表示 cfx 来源掩码拒绝、`CFXMEM` 只表示非 PTW 核内访存故障，置位时 `[63:32]` 全 0。PTW 权限/缺失故障**只置高位位图、低位 cause = 0**；64 位内恰一位为 1（或整体 0），`[47:40]`/`[63:58]` 保留。内容同步；`cause_info` 仍恒为地址（PTW 权限/缺失 = 访问 VA、`ADWBFAIL` = PTE 物理地址）。退出码编码不变（仍取低位 cause 索引；PTW 故障在 Vast 不承载该退出码）。

- 异步中断模型再修订（内容改，版本仍 0.8.0-rc）：`cfx_hart cg9` 明确为**进入瞬间的捕获缓冲**——每次异步进入都整体覆盖 `cg9`，硬件**不因 `async_src_frame != 0` 拒绝进入或只置 pending**；删除"帧活动期"、`frame_valid` 与"`escape` 释放帧/软件写 0 释放"的相关表述，`async_src_frame`/`async_src_pending` 仅为硬件写、软件只读的信息位图。入口流程改为"异步进 hart → 软件在关中断窗口把 `cg9` + GPR 搬到本任务现场（`task_pt_regs`）→ 进入 `cfx_smon`"；`cfx_smon` 为普通系统态（临界区屏蔽中断、正常运行允许中断，嵌套由软件处理），返回走 smon/umon 正常路径。`escape imms18 = 2`（汇编 `imms20 = 8`）编码仍合法但**不用于异步返回**（`cg9` 非返回帧 ⇒ 当前 cfx 的 `CFXESC`），`imms18 = 3` ⇒ `ILLI` 保持；同步 `cg5` 帧语义不变。mask 仍为 monitor `cg8 rc1`、源索引仍 cfxha、同一界多源仍一次性捕获。内容同步。

- 异步中断模型修订（内容改，版本仍 0.8.0-rc）：异步来源掩码由 `cfx_hart cg9` 改为**当前运行模式 monitor** 的 `cg8 rc1`（`cfx_<monitor>_async_intr_mask`：位 = 源 cfxha、`0=允许`/`1=屏蔽`、复位全 1），删除 `cg0`–`cg3` 的 `rc4` 与 `cfx_hart` 的五个来源掩码及保存掩码；`trap`/`escape` 不再保存/恢复掩码。源身份统一为**源 cfxha**（`TIMER`=15、`PMEM_DMA`=32），取消宏 cause 17/18，异步不占 `excp_cause_id`。`cfx_hart cg9` 精简为 7 槽（`prev_run_mode`/`prev_cfx_code`/`cause_ip`/`src_frame`/`src_pending`/`excp_vector`/`switch_run_mode`，`rc7`–`rc15` 保留），`src_frame`/`src_pending` 硬件写、软件只读；同一指令边界上的多个 pending 且放行的源一次性进入同一帧（位图并集），无嵌套；pending 跟随源事件（投递即清、源 ack 即落、不计数）；异步无 `cause_info`。第 5 章新增「异步中断进入与退出」专节。同步进入与退出两节收窄为只述同步进入并指向该节。`escape` 编码不变。

- 异步中断投递由「先入当前运行模式 monitor」改为 **hart-first**：所有异步源（`TIMER`、`PMEM_DMA`）统一投递 `cfx_hart`（cfxha 15），入口为其 **supv 单向量**（`async_excp_vector` 与 `async_switch_run_mode`，目标模式 supv）；异步现场、五个来源掩码与 pending 集中在 `cfx_hart` 新增的 `cg9`（16 项），**无嵌套**（帧活动期只置 pending）、**pending 不迁移**（per-hart 单归处），软件可**快照**整组 `cg9`、**写 0 释放帧**或**重建**现场后返回。`escape` 增加**帧选择位 `imms18[1]`**（0 = `cg5` 同步帧、1 = `cg9` 异步现场）：合法 `imms18 ∈ {0, 1, 2}`（`3` ⇒ `ILLI`）、`imms18[17:2]` 为 SBZ、`cg9` 只允许偏移 0，汇编层 `imms20 ∈ {0, 4, 8}`（内容同步）。`cg0`–`cg3` 的 `rc4`（`<mode>_cfx_intr_mask`）与 `cfx0`–`cfx3` 的 `cg8 rc1`（`global_cfx_intr_mask`）的**异步用途作废**（字段保留、不参与投递判定）。内容同步。版本号保持 0.8.0-rc（不升号）。

- 异步中断 cause 号**曾短暂**改为宏 cause 空间 `[31:16]`（`TIMER = 1<<17`、`PMEM_DMA = 1<<18`）以避开与同步 cause（`RASOF = 1<<10`、`ILLI = 1<<8`）撞号；该口径随后在本 rc 的异步模型修订中**取消**——`[31:16]` 恢复保留（当前必须全 0），异步源身份 = **源 cfxha**、不占 `excp_cause_id`。本条保留为迁移记录，现行口径见本 rc 第 2 条。

- `cfx_cache`（cfx5）的寄存器与命令语义重定义：`cache_exist`/`cache_enable` 的位定义补为 **bit0 = I、bit1 = D**；`cache_ctrl` 由旧的 bit0/bit1/bit2 数值编码改为 `[1:0]` 操作（`none`/`clean`/`invalidate`/`flush`）+ `[3:2]` 范围（`all`/`PA 单行`/`PA 区间`/reserved）+ `[15:14]` 选择（bit15 = I、bit14 = D）；新增 `cache_addr_start`（完整 56 位物理地址 `PA[55:0]`，`[63:56]` 保留）与 `cache_addr_size`（字节数），范围匹配按 56 位 PA 比较。维护命令同步完成、per-hart；两侧全选时先 I 后 D；I 侧 `clean` 为 no-op；`invalidate` 丢弃脏数据且不写警告、不报异常；`cache_enable` 对应位为 0 时该侧不被维护（编码与 `addr_size` 的校验不受使能影响）；不可缓存/MMIO 的 PA 无效果、不报异常。异常原因表不变。

- `DADAO-13` 的第 1、2 章正文并入本册：`cg3` 寄存器表与 `rc10` 初值/写入口径并入本册的 cg3 寄存器表，hmon 说明段并入本册的 cfx_hmon 说明段；hmon 异常原因表不再重复，引相关寄存器表与现场寄存器表。依据原话：「请把 DADAO-13 的第一章第二章移动至 DADAO-12，DADAO-13 只保留个引用就行。」

- 屏障指令 `fence cfxHA, immu18`：`cfx0`/`cfx_umon` 表示 all cfx，`cfx1`–`cfx63` 指定 cfx；资源域顺序只约束本 hart，不等待 DMA。
- cfx 编号调整：`cfx5` 为 `cache`（原 `cfx6` 迁入）；`cfx6`–`cfx14`、`cfx19`–`cfx61` 保留。
- `cfx_pmem` 增加 64 KiB SRAM（内部偏移 0x3ff_0000_0000，CPU 用 `ld/st` 访问）与 SRAM ↔ 物理存储器 DMA：`cg15` 寄存器 `dma_src`/`dma_dst`/`dma_size`/`dma_ctrl`/`dma_status`；方向 `CFX→PA`/`PA→CFX`，CFX 侧 42 位、PA 侧 56 位（高位忽略），`size` 30 位、合法 `1..2^29`；`START` 自清、`BUSY`/`DONE`/`ERROR`/`ERR_CODE`（W1C 与错误码）异步完成；`BUSY` 期间写寄存器与 W1C 被忽略。
- `cfx_pmem` 增加异步可屏蔽异常 `PMEM_DMA`（cause 号见本 rc 第 2 条列表项）：`DONE`/`ERROR` 置位触发，`cause_info` 携带 `dma_status`；被屏蔽或 `cfx_hart` 帧活动期时置 `cfx_hart cg9` 的 `async_pending`。当前单 hart 统一投递 `cfx_hart`。
- cfx 访问改为「运行模式 + cfx 资源」两轴模型：`cg0`–`cg3` 的 `rc0`–`rc3` 为 `cfxtrap`/`cfxmem`/`cfxreg`/`cfxexe` 四类 64 位同步来源 mask，`rc4` 原为 `cfx_intr_mask`（本 rc 后异步用途作废，字段保留）；位索引=源 cfx，0=允许、1=屏蔽，自身只绕过 cfx 轴。删除 `global_version` 与旧 `global_cfx_mask`；`cfx0`–`cfx3` 的 `cg8`/`rc1` 原为 `global_cfx_intr_mask`（异步用途同样作废，字段保留）。
- 四类同步 mask 初值：power 与普通 cfx `0xFFFF_FFFF_FFFF_FFF7`，hmon 自身 `0x7FFF_FFFF_FFFF_FFF7`；两类中断 mask 初值全 1。
- 新增同步异常 `CFXESC`（`1 << 3`，所有 cfx）与 `CFXPERM`（`1 << 7`，`cfx0`–`cfx3`）：权限拒绝进入当前模式 monitor，escape 帧/目标错误进入当前 cfx；reserved cfxha 仍为 ILLI。
- `escape` 的 `cfxha` 固定为当前 cfx，返回 cfx/mode/IP 取自异常帧，偏移为编译期固定立即数；`trap` 进入时自动保存并屏蔽 `global_cfx_intr_mask`，`escape` 恢复。
- `escape` 的 `cg5` 帧偏移合法集收窄为 **0 / +4**（`imms18[0]` 为字节偏移 bit2）；`imms18[17:2]` 为 SBZ，手工编码非零 ⇒ `ILLI`（先于任何状态切换）；`cg9` 帧的帧选择位与合法集见本 rc 首个列表项。`excp_cause_ip` 仍为 RW，本约束不构成任意返回安全边界。
- 异步中断按 `cfx_hart cg9` 的全局来源掩码（`rc8`）与运行期来源掩码（`rc9`–`rc12`）两级过滤，被屏蔽或帧活动期时置 `async_pending`。

- 版本号与 SBI 同步（SBI 删除 `immu18` 保留值 `0x3FFFF`）。
- 地址空间改为 48 位 CPU 地址 + 高 6 位分区：`0` 为内存窗口，`1..63` 为 cfx 1–63 核内空间；VA 42 位、PA 56 位，取消 64 位物理地址与高 16 位拼接。
- PTBR 由 64 项数组改为**单份** `cfx_ptw_ptbr`（只存 `PPN[55:16]`，64 KiB 对齐，无 valid 位）；删除 `pahi`/`pthi`/`ptbr_enable` 位图与四种模式的 PTBR 权限位图。
- 新增 `cfx_ptw_enable`：0 时 `addr[47:42] = 0` 访存触发 CFXMEM（不直通物理存储器），1 时按页表转换；写 PTBR / 写 1 均不隐含 TLB invalidate；复位 PTBR=0、使能=0。
- 保留 cfx（6–14、19–61）的普通 `ld/st` → CFXMEM；`trap`/`escape` 到保留 cfx 仍为 ILLI。
- 页表项统一为 64 位：`HSJU[63:60]`、`PPN[55:16]`（超页 `PPN[55:29]`）、`SPF/GPF[15:8]`、flags `[7:0]`（`P/SP/D/A/G/X/W/R`）；保留位忽略、超页 PPN 非对齐低位强制清零。
- 两级页表：L1/L2 均 64 KiB、8192 项；`VA[41:29]`/`VA[28:16]` 选索引、`VA[15:0]` 为页内偏移；超页 512 MiB、普通页 64 KiB，PA 56 位。
- 页访问权限：HSJU 掩码 + R/W/X 正交检查；异常优先级为「页缺失 → 小页缺失 → HSJU → R/W/X」；页表步进与 TLB 命中异常都进入 `cfx_ptw`。
- PTE `bit4` 由保留改为 **Global（`G`）**：叶子 `G=1` 为全局页、TLB 中跨 ASID 复用；非叶子 `G` 忽略。
- TLB 并入 `cfx_ptw`：删除独立 `cfx_tlb`（`cfxha 5` 未分配）与 `tlb_exist`/`tlb_enable`；16 位 ASID（`cfx_ptw_tlb_asid`）；`cfx_ptw_tlb_control`（`op/地址范围/ASID_ANY` 正交）+ start/size 失效接口；写 PTBR/ASID/使能均不隐含失效。
- A/D 由硬件在 TLB 条目中维护：填充不产生回写，读/取指置 `A`、写置 `A`/`D`，`CLEAN`/`FLUSH`/替换时原子 OR 回写，`INVALID` 不写回；回写失败报 `cfx_ptw` 的 `PTWERR`（`1 << 7`，`cause_info` = PTE 物理地址）。
- DMA 与 cfx 访问权限不在本版本变更范围内。
- 正文术语统一：地址空间分区一律写作 `addr[47:42]`（地址高 6 位），不再使用讨论期简写。
- 核内地址空间同步启动分层：新增 `cfx2`（`smon`）64 KiB SRAM（`0x0bff_0000_0000`）与 `cfx3`（`hmon`）64 KiB SRAM（`0x0fff_0000_0000`）；唯一非易失 BootROM 自 `2^48` 向下、大小 ≥64 KiB（由平台规范规定），复位向量仍为 `0xffff_ffff_0000`（BootROM 末 64 KiB 起点）；`cfx63`（`power`）是否设 SRAM 由平台规范规定。
- `cg7` 改为内部空间描述寄存器：每 4 个 rc 描述一个内部空间（存在 + 类型 one-hot / 42 位起始偏移 / 字节大小 / R-W-X-cacheable-shareable-volatile 属性），16 块用完 `rc0`–`rc63`；寄存器按数组 `space_{desc,start,size,attr}[i]` 命名（`i=0..15`，`rc=4i+0..3`），全部只读、写触发 `CFXREG`；不再使用块选择与块内地址寄存器。
- 删除核内存储块批量传输指令的行为说明与异常进入分支/伪代码：该类指令已从指令系统删除，不再定义其异常流。
- 保留 cfx 统一为 `6–14`、`19–61`。
- `cfx_hart` 计数寄存器由 128 位 `cycle_lo`/`cycle_hi`/`insn_lo`/`insn_hi`（`cg8 rc2`–`rc5`）收为 64 位单寄存器 `cycle`/`insn`（`rc2`/`rc3`）；定时器比较/控制前移至 `rc4`/`rc5`，`rc6`/`rc7` 保留。`cfx_time` 的 `time_freq`/`time_value` 前移至 `cg10 rc0`/`rc1`，`rc2`–`rc63` 保留。
- BootROM 口径收口：`cfx_power` BootROM 只规定 **≥64 KiB**，实际大小与 `power` 是否设 SRAM 由平台规范规定；复位向量固定 `0xffff_ffff_0000`（BootROM 末 64 KiB 起点，镜像内偏移 = 大小 − 64 KiB）。
- cfxha 重编号与作用域统一（2026-11-05）：`cfx_pmem`/`cfx_llc`/`cfx_time` 改为 **32/33/34**；保留集改为 **`6–14`、`16–31`、`35–61`**；作用域新增 **`cfx16`–`cfx31` per-task**（申请后使用、用完释放，不随上下文切换保存/恢复），`cfx32`–`cfx63` per-system、`cfx0`–`cfx15` per-hart 不变；`cfx_pmem` SRAM 核内基址随之变为 **`0x83ff_0000_0000`**（内部偏移仍 `0x3ff_0000_0000`）。
- 异常进入流程重写：同步异常统一按「当前运行模式 monitor」路由（`CFXPERM`/`CFXREG`/`CFXMEM`/`ILLI` 等）；`CFXTRAP` 仍进入目标 cfx，`CFXESC` 仍进入当前 cfx；删除同步异常的独立 cfx 屏蔽层；同步异常全部不可屏蔽，不再使用异常原因掩码与不可屏蔽掩码；未映射页归当前 monitor 的 `CFXMEM`，页权限拒绝归 `CFXPERM`（该两级归并口径已由本 rc 的「扁平位图」条取代）；monitor 原因编号沿用 DADAO 位索引，不再使用 `PTWERR` 作为 monitor 原因；异步中断统一进入 `cfx_hart`（现场/来源掩码/pending 在 `cg9`，帧活动期不嵌套，见本 rc 首个列表项）；具体调度细节列入后续修订。
- 删除无效屏蔽寄存器定义：`switch_cfx_mask`（`cg0`–`cg3` `rc9`）、`excp_cause_mask`（`cg0`–`cg3` `rc11`）、`excp_prev_cfx_mask`（`cg5` `rc1`）、`excp_cause_nonmaskable`（`cg5` `rc63`）保留编号并标为 `reserved`（访问 ⇒ `CFXREG`）；删除内部 `inner_cfx_mask`；`escape` 不再恢复 cfx 屏蔽状态，`global_cfx_intr_mask` 的 trap 保存/escape 恢复保留（不影响异步投递）；monitor 的 `cfx_intr_mask`/`excp_pending` 保留编号（异步投递不再使用）。
- 页表异常原因表同步：页表未映射（L1/L2 `P = 0`、SPF/GPF 对应小页位为 0、fragment 缺失）与 A/D 回写失败归当前运行模式 monitor 的 `CFXMEM`（A/D 的 `cause_info` = PTE 物理地址），HSJU 与 R/W/X 不符归 `CFXPERM`；删除 `cfx_ptw` 的 `PTWERR`/`NUPERM`–`NRPERM`/`IGPTRAP`–`DSPFTRAP` 原因，cfx_ptw 异常原因表只保留 `CFXTRAP`/`CFXESC`，现场寄存器表的 `1 << 7` 在 `cfx_ptw` 标保留；地址转换对应步骤只改原因名与目标，优先级顺序不变。（本条的分层归并口径已由本 rc 的「扁平位图」条取代。）
- 异常原因编号改为**分层编码**：`excp_cause_id[15:0]` 为 cause one-hot（11 项，编码与位索引一字不变），`[31:16]` 保留给未来新的大类 cause（当前必须全 0），子原因按 **wyde** 分段——wyde2 `[47:32]` 专供 `CFXPERM`（低字节 `[39:32]` 8 位权限原因、`[47:40]` 保留）、wyde3 `[63:48]` 专供 `CFXMEM`（低字节 `[55:48]` 8 位缺失类、`[56] ADWBFAIL`、`[57] NONPTW`、`[63:58]` 保留）。`CFXPERM` 时 wyde3 必须全 0、`CFXMEM` 时 wyde2 必须全 0、其它 cause 两个 wyde 都必须全 0（归属不符按未列出位被错误触发处理）；handler 分别用 `(cause_id >> 32) & 0xFFFF` / `(cause_id >> 48) & 0xFFFF` 取子原因。`CFXMEM`/`CFXPERM` 的 `cause_info` 恒为地址（`cfxtrap`/`cfx2rd`/`cfx2rc` 拒绝时 = 触发指令地址，与 `excp_cause_ip` 同值）。现场寄存器表增两个 wyde 的表，异常检查优先级的七步逐步对应子原因位，各 cfx 异常原因表的 `CFXMEM`/`CFXPERM` 行注明 `cause_info` 与子原因指针；退出码编码不受影响（仍取低位 cause 索引）。（本条的分层编码已由本 rc 的「扁平位图」条取代。）
- 校验示例笔误修正：`size = 64 KiB` ⇒ `start = 0x3ff_ffff_0000`、`size = 4 MiB` ⇒ `start = 0x3ff_ffc0_0000`（原文各少一组 `FF`）；`start = 2^42 − size` 规则不变。
- 多元素**内存**指令的精确性例外：`ldm.*`/`stm.*`（含 rf 形式，SimRISC-01）不再要求无副作用——处理多个元素的过程中触发同步异常时，此前已处理的元素**允许已经生效**，目的寄存器/内存可能已被部分更新；异常原因码仍须与触发元素一致、`excp_cause_ip` 仍指向该指令。寄存器类多元素指令（`rd2rd`/`rb2rb`/`rb2rd`/`rd2rb`/`ra2rd`/`rd2ra`、`rd2rf`/`rf2rd`/`rf2rf`、`ftcls`/`focls`）**不适用**该例外、仍为精确异常；整段预检是**允许的更强行为**、软件不得依赖；单元素 `ld`/`st` 仍须精确。
- `ldm` 的地址寄存器不得落入传送范围：传送范围在 RD 组时索引寄存器为 `rdHC`、在 RB 组时基址寄存器为 `rbHB`（`起始 <= 地址寄存器 < 起始 + immu6`）⇒ `ILLI`；`stm` 允许该重叠（只读传送范围、不写寄存器）；RA/RF 形式结构性不可能重叠。原「允许重叠、地址按原始 `rdHC` 计算」口径作废，本例外改以「地址寄存器不被传送过程改写」为前提。
- `cg5 rc1` 由 `reserved` 改为 `excp prev cfx code`（`cfx_⟨cfxname⟩_excp_prev_cfx_code`，RW，初值 0）：同步进入第 5 步硬件陷入时保存异常前的 `inner_cfx_code`，退出流程第 2 步 `escape` 恢复，使 `inner_cfx_code` 与 `inner_run_mode` 同进退。动机：同步异常帧内到达异步事件（如 `TIMER`）时，同步进入第 6 步会把 `inner_cfx_code` 改写为目标 cfx，该帧随后的 `escape` 命中退出流程第 0 步的目标错误检查（`cfxha != inner_cfx_code` ⇒ `CFXESC`），无法返回被中断的上下文；影响：`escape` 后 `inner_cfx_code` 回到进入前值（嵌套各层逐层回退），现场寄存器表与同步进入/退出伪代码同步。

### 0.7.2（2026-10-26）

- `cfx_time`：per-system 全局时间计数器（`cfx_time_freq`、`cfx_time_value`），只提供时间读数、不产生中断。
- `cfx_hart` 增加每 hart 定时器：`timer_cmp`（比较值）与 `timer_ctrl`（ENABLE/IMASK/ISTATUS），到期触发异步 TIMER 异常（`1 << 10`）；`rc1` 声明为保留。
- 同步异常一律不可屏蔽（含 `SOFT_RESET`）；异常原因掩码只对异步中断生效，异常进入流程第 5 步仅在异步路径设置 pending。
- U-mode `trap` 目标为 `cfx_smon` 时使用 `cfx_smon_user_*`；其余 U-mode 异常固定进入 `cfx_umon`。
- `cg7` 按预留设计：核内存储块批量传输指令尚未启用，未实现的机器对这两条指令 decode ILLI。
- 为 cg0–cg3 增加 `rc0` 版本号寄存器。
- `pending` 统一：删除 timer/uart/power 专有 pending，`cfx_pending`→`excp_pending`（cg5 rc5）。
- 删除 FPEXCP 异常。
- 版本号常量同步：`user_global_version` = 0.9.3、`supv_global_version` = 0.7.2（jail 同 user）。
- 标题章节号统一为 `N` / `N.M` / `N.M.K`。
- 汇编格式迁移新格式；术语 `cfxcode`→`cfxha`。
- RO 寄存器初始值统一标记为 HW。
- 特权模型与 SimRISC 对齐（`RASUP`→`RASUF`、删冗余 ILLI 声明）。
- 术语「储存块」→「存储块」。
- 多项审查修复（溢出检测 / 跳转表 / 引导 / 掩码 / 注释）。
- 正文术语 `PC` 统一为 **`IP`**（`IP` = 当前正在执行的指令的地址，见 SimRISC-00）：IALIGN 检测（`IP[1:0] ≠ 00`）、异常向量现场值、精确异常现场语义各处。

### 0.7.1（上游基线；导入日 2026-07-14，发布日不详）

- 上游 DADAO 主管系统运行环境（SEE）基线（基于 SimRISC 0.4.1）。
