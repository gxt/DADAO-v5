# Kaiwu：测试机运行环境（v5 自定）

> **状态**：当前（0.4.11，2026-12-09 修订；0.4.10 2026-12-03，0.4.9 2026-12-03，0.4.7 定稿 2026-11-29，0.4.0 发布 2026-11-08，0.3.1 生效于 2026-10-16：正文术语 `PC` → `IP`；完整版本记录见文末「附录：版本与变更记录」）
>
> **版本与变更记录细则**：版本号 `x.y.z`——**`x=0` 表示尚未正式发布；正式发布后 `x≥1`**；**大改动 `y+1`、有影响的小改 `z+1`**；当前版本见上行「状态」。
>
> **变更记录见文末「附录：版本与变更记录」**（格式 = 「版本（日期）」小标题 + 列表项；**不用表格、不写「依据」**）。
>
> **定位**：本册是 v5 自定规范，定义 **DADAO-v5 测试机（`kaiwu-tiny` / `kaiwu-vast`）运行环境与 semihosting** 的规范正文——面向 QEMU 机器模型、bootrom 固件、harness 与测试向量。上游 `spec/DADAO-*` 与 `spec/SimRISC-*` 仍为**上游基线**；本册不改其架构语义。
>
> **标注约定**：正文中「**测试机约定**」项**无上游 spec 依据**，属 v5 架构自定义；有上游出处的语义给出 `[DADAO-NN §x]`/`[SimRISC-NN §x]` 引用。`cfx0`/`cfx2`/`cfx3`/`cfx63` 等实现范围一律为**测试机约定**，不构成对上游 `DADAO-12`/`DADAO-13` 的架构限制。

---

## 1. 内存映射与复位

CPU 地址固定为 48 位；高 6 位 `addr[47:42]` 为分区键：`0` 为内存窗口（受 `ptw_enable` 控制），`1..63` 为 cfx 1–63 的核内地址空间（`cfx0` 没有内部空间）。[DADAO-12 §2.1 核内地址空间][DADAO-12 §2.2 虚实地址转换]

v5 测试机分 **`Kaiwu-Tiny`**（宿主装载的精简 FS 平台）与 **`Kaiwu-Vast`**（完整系统节点；当前单核，可扩展多核/NUMA）两个 **profile**，由机器属性选择。两 profile 的**复位地址相同**，均为 `cfx_power_hypv_excp_vector = 0xffff_ffff_0000`（cfxha 63 / `power`；`Kaiwu-Tiny` 位于其 8 KiB BootROM 的**起始**，`Kaiwu-Vast` 位于其 64 KiB BootROM 的**起始**），该地址可由 CPU 直接取指并执行。[DADAO-12 §2.1 核内地址空间]

- **Tiny**：实现 **`cfx_power`（cfx63，启动移交）** 与 **`cfx3 hmon`（同步异常向量）**；`addr[47:42]` 由两个 cfxha 段构成——`0x3F`（cfxha 63：BootROM/SRAM）与 `0x03`（cfxha 3：hmon SRAM）。不设 PTW/页表、不实现 smon，**不能进入 `user`/`jail`/`supv`**，运行期固定在名义 `hypv`；只承担非 cfx 指令测试、Embench 与 picolibc 测试集。semihosting 的 `trap` 判定要求 `cfxha == 3`（`cfx_hmon`）且 `immu18[17:8] == 0x3FF`（见 `§5.1`），一般 `trap cfx_hmon` 进入 hmon 向量（见 `§4.4`）。
- **Vast**：内存窗口 `addr[47:42] = 0` 由 PTW 按页表转换到 56 位 PA；内存窗口顶部保留 umon 64 KiB 区（`0x03ff_0000_0000`，不属 cfx0 内部空间），核内空间含 smon/hmon 各 64 KiB SRAM 与 ptw/cache/hart/pmem/uart/time/power 各 8 KiB SRAM；启动链 `power → hmon → 测试本体（hypv）`，`power → hmon → smon` 路径保留给内核/smon 测试。

### 1.1 核内地址空间划分（测试机约定）

v5 测试机使用的核内地址空间按 profile 划分如下（均为 48 位核内有效地址；地址区间为**测试机约定**）。

**`Kaiwu-Tiny`**

| 区域 | 起始 | 大小 | cfxha / cfxname | 说明 |
|------|------|------|-----------------|------|
| **BootROM** | `0xffff_ffff_0000` | 8 KiB | 63 / `power` | 唯一非易失启动源；复位向量 = 起始 = `0xffff_ffff_0000`（镜像偏移 0）；内容是**固定启动固件镜像**（power stub + hmon 源段两段 flat binary 按 8 字节对齐顺序拼接，见 `§6.2`），**hmon 代码/数据编入该镜像**；`0xffff_ffff_2000`–`0xffff_ffff_ffff` 不映射 |
| **SRAM** | `0xffff_ff00_0000` | 256 KiB | 63 / `power` | 可写主存；应用 `.text/.rodata/.data/.bss` 由宿主 loader 装入，**不塞 BootROM**；内部固定偏移（头区 / 结果通道 / DUMP / signature / 入口 / guard / 栈 / MemRAS）见下表与 `§6.2.1` |
| **hmon SRAM** | `0x0fff_0000_0000` | 8 KiB | 3 / `hmon` | hmon 运行段目标；由 power 从 BootROM 复制（`§6.2`），宿主不下发；异常向量初值 = 起始地址（`DADAO-12 §3.4`）；内部偏移 `0x3ff_0000_0000`，偏移 `0x2000` 及以上不映射、越界 ⇒ `CFXMEM`；与 BootROM/SRAM 分属不同 cfxha 段，互不重叠 |

**`Kaiwu-Tiny` 主 SRAM 固定偏移（测试机约定；`MAIN_SRAM_BASE = 0xffff_ff00_0000`）**

| 偏移 | 大小 | 名称 | 角色摘要（详规见 `§6.2.1`） |
|------|------|------|------------------------------|
| `0x0000` | 8 B | `VERSION` | loader 写 `1`；power 放核前检查 |
| `0x0008`–`0x002F` | 40 B | 保留 | 全零（`MAILBOX` 已迁至 `0x0100`） |
| `0x0030` | 16 B | `EXIT_BLOCK` | semihosting `SYS_EXIT` 参数块；退出码在 `+0x38` |
| `0x0040`–`0x00FF` | 192 B | 保留 | 全零 |
| `0x0100` | 8 B | `MAILBOX` | 宿主 ↔ power 握手字；放核前校验 magic `0xDADA_0000_0000_ADAD` |
| `0x0108`–`0x010F` | 8 B | 保留 | 全零 |
| `0x0110` | 8 B | `tohost` | guest → 宿主命令字（`§6.4`） |
| `0x0118` | 8 B | `fromhost` | 宿主 → guest 完成回显（`§6.4`） |
| `0x0120`–`0x013F` | 32 B | 保留 | 全零 |
| `0x0140`–`0x017F` | 64 B | 参数块 | 8 × 64 位 semihosting 服务号与参数（`§6.4`） |
| `0x0180`–`0x07FF` | 1664 B | 保留 | 全零 |
| `0x0800` | 0x800 | `DUMP_BASE` | 寄存器现场转储（`pt_regs` 顺序） |
| `0x1000` | 0x800 | `SIGNATURE` | 测试签名区 |
| `0x1800`–`0x1FFF` | 0x800 | 保留 | 全零 |
| `0x2000` | 0x3_2000 | `ENTRY` / raw 基址 / image window | 应用入口与镜像窗口（`kernel_reserved = 0`）；覆盖 `+0x2000`–`+0x33FFF` |
| `0x34000`–`0x37FFF` | 0x4000 | 堆（heap） | 堆区，上界 `__heap_end = 0x38000` |
| `0x38000` | 0x1000 | `guard_lo` | 保留区（4 KiB），软件不得读写/取指；不做地址解码，访问/取指按普通 SRAM 行为 |
| `0x39000` | 0x6000 | `STACK` | 24 KiB；`SP = 0x3F000` |
| `0x3F000` | 0x1000 | `MemRAS` | 4 KiB；`MRPTR = 0x40000` |

- Tiny 实现 `cfx_power`（cfx63）的启动移交与 `cfx3 hmon` 的异常向量/寄存器；`smon`（cfx2）与其它 cfx 不实现。
- 宿主经 TSI 访存时，Tiny 只允许读写主 SRAM（`0xffff_ff00_0000`–`0xffff_ff03_ffff`）；BootROM、hmon SRAM 与其它 cfx 内部空间一律拒绝（`§6.2.1`）。
- BootROM 与 SRAM 之间的 `0xffff_ff04_0000`–`0xffff_fffe_ffff` 不映射；cfxha 63 段内 BootROM/SRAM 之外、cfxha 3 段内 hmon SRAM 之外、以及其它 cfxha 段 ⇒ `CFXMEM`。
- **BootROM 尺寸与复位点偏离上游下限**：上游 `DADAO-12 §2.1` 规定 `cfx_power` BootROM **≥64 KiB** 且复位向量在**末 64 KiB 起点**；`Kaiwu-Tiny` 按平台约定取 **8 KiB、复位点 = 起始**（`§6.2`）。此为 profile 级偏离，本册只记录 Tiny 的实际几何，不改变其它 profile。[DADAO-12 §2.1 核内地址空间][spec-decision]

**`Kaiwu-Vast`**

| 区域 | 起始 | 大小 | cfxha / cfxname | 说明 |
|------|------|------|-----------------|------|
| **BootROM** | `0xffff_ffff_0000` | 64 KiB | 63 / `power` | 唯一非易失启动源；复位向量 = 起始 = `0xffff_ffff_0000`（镜像偏移 0） |
| **PA RAM** | `0`（PA 空间） | 1 GiB | —（内存窗口） | 物理存储器 `[0, 1 GiB)`；CPU 只能经 PTW 从 VA 访问（§1.2），不设核内地址别名；内部分区（页表页 / boot info / 内核 / initramfs）见 `§6.3` |
| **smon SRAM** | `0x0bff_0000_0000` | 64 KiB | 2 / `smon` | S-mode 异常向量默认等于起始地址；内部布局见下表；越界 ⇒ `CFXMEM`；保留不使用 |
| **hmon SRAM** | `0x0fff_0000_0000` | 64 KiB | 3 / `hmon` | H-mode 异常向量默认等于起始地址；内部布局见下表；越界 ⇒ `CFXMEM` |
| **ptw SRAM** | `0x13ff_0000_0000` | 8 KiB | 4 / `ptw` | 内部布局见 8 KiB cfx SRAM 表；越界 ⇒ `CFXMEM` |
| **cache SRAM** | `0x17ff_0000_0000` | 8 KiB | 5 / `cache` | 同上 |
| **hart SRAM** | `0x3fff_0000_0000` | 8 KiB | 15 / `hart` | 同上 |
| **cfx_pmem SRAM** | `0x83ff_0000_0000` | 8 KiB | 32 / `pmem` | cfx_pmem 内部偏移 `0x3ff_0000_0000`；CPU 用 `ld/st` 访问，越界 ⇒ `CFXMEM` |
| **uart SRAM** | `0xf7ff_0000_0000` | 8 KiB | 61 / `uart` | 同上 |
| **time SRAM** | `0xfbff_0000_0000` | 8 KiB | 62 / `time` | 同上 |
| **power SRAM** | `0xffff_0000_0000` | 8 KiB | 63 / `power` | 同上；与 BootROM 同属 cfxha 63 段的不同区间 |

- **内存窗口顶部的 umon 保留区**：`0x03ff_0000_0000` 起的 **64 KiB** 是**内存窗口（`addr[47:42] = 0`）顶部的 umon 保留区**（VA，经 PTW 访问），供 U-mode 异常向量/测试载体使用；它**不属任何 cfx 的核内空间**——`cfx0` 没有 42 位内部空间，其 `cg6` 16 块全 `exists = 0`（见 `§3`）。内部偏移沿用下表。

**`Kaiwu-Vast` 64 KiB mode SRAM / umon 保留区内部布局（`0x0000..0x10000`；smon/hmon SRAM 与 umon 保留区）**

| 偏移 | 大小 | 名称 / 用途 |
|------|------|-------------|
| `0x0000` | 8 B | `VERSION` |
| `0x0008`–`0x002F` | 40 B | 保留（全零；`MAILBOX` 已迁至 `0x0100`） |
| `0x0030` | 16 B | `EXIT_BLOCK`（退出码 `+0x38`） |
| `0x0040`–`0x00FF` | 192 B | 保留（全零） |
| `0x0100` | 8 B | `MAILBOX`（magic 同 Tiny） |
| `0x0108`–`0x010F` | 8 B | 保留（全零） |
| `0x0110` | 8 B | `tohost` |
| `0x0118` | 8 B | `fromhost` |
| `0x0120`–`0x013F` | 32 B | 保留（全零） |
| `0x0140`–`0x017F` | 64 B | 参数块（8 × 64 位） |
| `0x0180`–`0x07FF` | 1664 B | 保留（全零） |
| `0x0800` | 2 KiB | `DUMP`（`..+0x0FFF`） |
| `0x1000` | 2 KiB | `SIGNATURE`（`..+0x17FF`） |
| `0x1800`–`0x1827` | 40 B | Vast FPGA semihost 内部邮箱（仅 `hmon` SRAM：5 × 64 位内部握手字 `REQ`/`OP`/`ARG`/`RESULT`/`ACK`；实现层专用，guest 不可见） |
| `0x1828`–`0x1FFF` | 2008 B | 保留（全零） |
| `0x2000` | 40 KiB | `ENTRY` / 代码窗口（`..+0xBFFF`） |
| `0xC000` | 16 KiB | `STACK`（`..+0xFFFF`；`SP = SRAM_BASE + 0x10000`） |

- **两个 mode SRAM 各一份，umon 保留区同一套偏移**：`smon`（`0x0bff_0000_0000`）、`hmon`（`0x0fff_0000_0000`）两个 64 KiB SRAM **各自独立**持有上表的同一套偏移布局（含 `MAILBOX`、`tohost`、`fromhost` 与参数块；`0x1800`–`0x1827` 的 Vast FPGA semihost 内部邮箱仅 `hmon` 一侧，见下条），三者不共享、不互相映射；`umon` 保留区（`0x03ff_0000_0000`，内存窗口顶部 **VA**，不是 SRAM）按同一套偏移使用（不含该邮箱）；`MAILBOX` magic 与 Tiny 同值，`tohost`/`fromhost` 协议见 `§6.4`。
- **`Kaiwu-Vast` FPGA semihost 内部邮箱（仅 `hmon` SRAM）**：`hmon` SRAM `+0x1800`–`+0x1827`（绝对地址 `0x0fff_0000_1800`–`0x0fff_0000_1827`）为 **Vast FPGA semihosting 实现层邮箱**，5 个 64 位大端字：`+0x00` `REQ`（`{0x53454d49, seq}`，引擎最后写入）、`+0x08` `OP`（服务号）、`+0x10` `ARG`（参数/PA 指针）、`+0x18` `RESULT`（宿主写回）、`+0x20` `ACK`（宿主回显 `REQ`）。仅用于 Kaiwu-Vast FPGA 形态的硬件引擎经 TSI 与宿主工具握手；属**实现层专用**，guest 不可见，guest ABI 仍为 `trap cfx_hmon, 0x3FF00`（`§5.1`/`§5.4`），且仅该形态使用（QEMU/gem5 等模拟器不经此邮箱）。`smon` SRAM 与 `umon` 保留区的 `0x1800`–`0x1FFF` 均为保留（全零）；`hmon` SRAM 的 `0x1828`–`0x1FFF` 亦为保留（全零）。
- **不设 guard**：系统态没有 page fault，栈向下溢出不设不映射的 guard 区间。
- 各段是否再细分交给该 cfx 的实现/用例，本册只定上述偏移与容量。

**8 KiB cfx SRAM 内部布局（`0x0000..0x2000`；ptw/cache/hart/pmem/uart/time/power）**

| 偏移 | 用途 |
|------|------|
| `0x0000` | 异常向量入口（该 cfx 的向量代码） |
| `0x0800` | 处理数据 |
| `0x1000` | 栈（`SP = SRAM_BASE + 0x2000`） |

- 各段是否再细分交给该 cfx 的实现/用例，本册只定这三段。

**`Kaiwu-Vast` 的测试约定（stack 与 MemRAS）**

- **系统态测试（S/H）**：stack **16 KiB**，放各自 64 KiB mode SRAM 内（见上布局）；**不设 guard**（系统态无 page fault，guard 无用）；**不设 MemRAS**（`ra0.MRPTR` = 0）。
- **用户态测试（U）**：stack **16 MiB**，放用户空间（PA RAM，经页表映射，向下增长）；**MemRAS 紧贴用户 stack 之上，缺省一页 = 64 KiB**，`ra0.MRPTR` 指向该区起点（8 B 对齐）、`ra0.RACNT` 由测试在启用时维护。
- **测试载体落点按运行模式**：U 态测试 → umon 保留区（内存窗口顶部 VA）；S 态测试 → smon SRAM；H 态测试 → hmon SRAM。
- 以上仅为 `tests/arch` 的测试约定；正常程序按各自情况处理，不构成 profile 级规定。

- **BootROM 尺寸**：上游 `DADAO-12` 只要求 `cfx_power` BootROM **≥64 KiB**，实际大小由本册按 profile 规定（Tiny 8 KiB、Vast 64 KiB）；复位向量两 profile 均为 `0xffff_ffff_0000`——Tiny 在其 BootROM 起始（镜像内偏移 0）、Vast 亦在其 BootROM 起始（64 KiB 镜像的全部即是末 64 KiB，镜像内偏移 0）。Tiny 的 8 KiB 低于上游下限，见 `§1.1` 的偏离说明。
- **不做双映射**：Tiny 的 SRAM 只在 cfxha 63 段的 `0xffff_ff00_0000`、hmon SRAM 只在 cfxha 3 段的 `0x0fff_0000_0000`；Vast 的 PA RAM 只在 `[0, 1 GiB)` 并仅经页表 VA 映射。两 profile 都不设「同一存储的多地址别名」。
- **umon 保留区不属 cfx0**：Vast 的 umon 64 KiB（`0x03ff_0000_0000`）位于内存窗口顶部（VA，经 PTW），供 U-mode 异常向量/测试载体使用；`cfx0` 没有 42 位内部空间，其 `cg6` 16 块全 `exists=0`（§3）。
- **`power` 的 SRAM**：`Kaiwu-Tiny` 的 `power` 分区不设 SRAM（**本机约定**，不构成对上游 `DADAO-12` 的架构限制）；`Kaiwu-Vast` 的 `power` 设 8 KiB SRAM（`0xffff_0000_0000`，见上表），与 BootROM 同属 cfxha 63 段的不同区间。
- **legacy `-bios` 复位窗口**：`-bios` 路径按各 profile 的 BootROM 大小装载（Tiny 8 KiB、Vast 64 KiB），起点均为 `0xffff_ffff_0000`；既有探针/e2e 语义不变。

### 1.2 越界访问与越界取指异常（含取指路径）

- **spec 层语义（`CFXMEM`）**：对核内地址空间进行非法访问时触发 `CFXMEM`；其异常原因编号为 `1 << 1`，执行期同步异常按 `DADAO-12 §5.2` 进入当前运行模式 monitor（`CFXTRAP`/`CFXESC` 除外，见 `§7.1`）。[DADAO-12 §2.1 核内地址空间][DADAO-12 §4. 专有寄存器设计规范][DADAO-12 §5.2 异常进入流程]

- **层次与适用**：`CFXMEM` 适用于核内地址空间模型内的非法访问/取指（cfxha 段内的非法子区间、越界访问/取指），归当前运行模式 monitor（退出码编码见 `§7.1`）。
- **精确路由（按 profile）**：
  - **Tiny**：无 PTW（`ptw_enable` 恒 0）。`addr[47:42] == 0` 的普通访存/取指 ⇒ `CFXMEM`，**不直通物理存储器**；cfxha 63 段内 BootROM/SRAM 之外、cfxha 3 段内 `hmon SRAM` 之外、以及其它 cfxha 段 ⇒ `CFXMEM`。同步异常进入当前运行模式 monitor——Tiny 唯一 monitor 为 `cfx3 hmon`（运行模式恒 `hypv`），**经 hmon 向量**处理（见 `§4.4`）。
  - **Vast**：`addr[47:42] == 0` 且 `ptw_enable=1`：按单 PTBR 走页表（PTE 格式/页表步进/页权限/TLB 见 `DADAO-12 §2.2.1–§2.2.6`、`§4.5`）；页表步进与 TLB 命中产生的异常先进入当前运行模式 monitor，统一为同步 cause `PTWFAULT`（细节、`cause_info` 与位定义见 `DADAO-12 §3.5`、`§4.5`、`§5.2`）。`ptw_enable=0`（仅复位后 power/hmon 的早期初始化）时仍按上一条报 `CFXMEM`。
  - 保留 cfx（判定见下条）的普通 `ld/st` ⇒ 当前运行模式 monitor 的 `CFXMEM`；`trap`/`escape`/`cfx2rd`/`cfx2rc` 到保留 cfx ⇒ 当前运行模式 monitor 的 `ILLI`（口径见 `§3`）。
  - **reserved cfx 集（全册唯一定义）**：以 `DADAO-12 §1` 的 cfxha 编号表为**唯一真源**——**表中 `cfxname = reserved` 的编号即保留 cfx**（含 `per-task` 段中尚未分配的编号）；已分配编号及其 `cfxname` 同样以该表为准。本册**不重复列举编号**，以免与上游漂移。[DADAO-12 §1. 运行模式与核芯功能扩展][DADAO-12 §2.1 核内地址空间]
  - 其余**核内非法地址**（Vast 的 `power` 段 BootROM 之外，非 PTW）⇒ 当前运行模式 monitor 的 `CFXMEM`。
- **取指路径同等对待**：越界**取指**与越界**数据访问**同属非法核内地址访问，**均须报异常**，不得只覆盖数据访问路径；不得静默继续或静默丢弃。
- 两 profile 的几何与上述路由以机器接口断言固化；旧「唯一 RAM 段 + PA 别名 + 固定容量」口径随本版 profile 划分作废。

### 1.3 上电复位状态

上电复位（执行任何指令前）各寄存器组的复位值如下（两 profile 相同）：

- `rd0` 恒为 0（硬连零、只读）；`rd1`–`rd63` = 0。
- `rb0` = `0xffff_ffff_0000`（`cfx_power_hypv_excp_vector`，即 BootROM 起始；`bits[63:48]` = 0）；`rb1`–`rb63` = 0。
- `ra0`–`ra63` = 0（`RACNT = 0`，无有效条目；`MRPTR = 0`，仅启用 RegRAS）。
- `rf0` = `0x7FF8_0000_7FC0_0000`：只读 canonical qNaN 位固定（fo 格式位于 `[63:51]` = `0xFFF`、ft 格式位于 `[31:22]` = `0x1FF`），SBZ 位与可写位（舍入模式 `[33:32]`、异常状态 `[4:0]`）复位为 0。
- `rf1`–`rf63` = 0。

---

## 2. 运行模式

DADAO 定义四种运行模式（两位编码）：`user`（`0b00`）、`jail`（`0b01`）、`supv`（`0b10`）、`hypv`（`0b11`）；`user`/`jail` 为普通用户态，`supv`/`hypv` 为特权态。[DADAO-12 §1. 运行模式与核芯功能扩展]

`hypv`（超管模式）的 cg3 寄存器（含 `cfx_⟨cfxname⟩_hypv_cfxtrap` 等四类同步 mask、`switch_run_mode`、`excp_vector`）定义见 `DADAO-12 §3.4`（`rc4` 不定义，保留）。[DADAO-12 §3.4 cg3 - hypv mode 寄存器]

`trap`/`escape`/`cfx2rd`/`cfx2rc` 可在**任意运行模式**下执行；是否允许由各核芯功能扩展的 cfx mask 与指令类型 cfx mask 控制。[SimRISC-11]

异常进入后，硬件把运行模式改为 `cfx_⟨cfxname⟩_<mode>_switch_run_mode` 的值（异常进入流程步骤 6）。[DADAO-12 §5. 异常进入与异常退出][DADAO-12 §3. 共有寄存器设计规范]

- **运行模式范围（按 profile）**：`Kaiwu-Tiny` 不提供模式切换路径——复位后即在特权态（名义 `hypv`；复位时 cfxha 63 / `power`，移交后 cfxha 3 / `hmon`）执行，运行模式恒 `hypv`，**不能进入 `user`/`jail`/`supv`**，不实现 smon；`Kaiwu-Vast` 启用 `hypv`、`supv` 与 `user`，`jail` 不启用。
- **`switch_run_mode`（按 profile）**：`Kaiwu-Vast` 取 `cfx_⟨cfxname⟩_<mode>_switch_run_mode` 的值作为异常进入后的运行模式（上段步骤 6）；`Kaiwu-Tiny`（**测试机约定**）该寄存器的**写入被忽略**（寄存器保存值保持 `3`，`hypv`），**读回为寄存器保存值**；异常进入一律强制 `hypv`（`inner_run_mode ← 3`），运行模式不变。[DADAO-12 §5.2 异常进入流程][DADAO-12 §3.4 cg3 - hypv mode 寄存器]
- **异常承载（按 profile）**：`Kaiwu-Vast` 由 `hmon`（cfx3）承载 hypv 异常、`smon`（cfx2）承载 supv 异常；`Kaiwu-Tiny` 由 `hmon`（cfx3）承载唯一的 hypv 同步异常（无 smon），异常经 hmon 向量处理（见 `§4.4`）。
- **启动链（按 profile）**：`Kaiwu-Tiny` 为 power（hypv/cfx63）→ hmon（hypv/cfx3）→ 测试本体（hypv）：BootROM 内的 power stub 把编入同一镜像的 hmon 源段（镜像内偏移与大小由构建期常量给出）复制到 hmon SRAM（`§6.2`），以 `trap cfx_hmon` 按 `DADAO-12 §5.2` 的 `CFXTRAP` 移交 hmon；hmon 入口校验 magic、按需配置权限后 `escape cfx_hmon` 返回 power stub（返回前把 `cfx_hmon_excp_escape_ip` 写为 `cfx_hmon_excp_cause_ip + 4`），power 跳固定应用入口 `0xffff_ff00_2000`（`§6.2`）。hmon 异常向量初值即 hmon SRAM 起始（`DADAO-12 §3.4`），入口内显式写入同值属幂等、不是向量可用的前提。全程运行模式为 `hypv`，不做模式切换。`Kaiwu-Vast` 为 power（hypv/cfx63）→ hmon（hypv/cfx3）→ 测试本体（hypv）；`power → hmon → smon`（supv/cfx2）路径保留：power 从 BootROM 装载 hmon 并 `trap` 移交；hmon 配置 smon 的 S-mode 向量/权限后 `trap` 移交；smon 建立第一张页表、开启 PTW 并接管运行期。测试不覆盖 smon。
- **legacy `-bios` 路径**：按各 profile 的 BootROM 大小装载（Tiny 8 KiB、Vast 64 KiB），既有探针/e2e 语义不变。

---

## 3. cfx 与权限

每个核芯功能扩展提供 cg0–cg7 共有寄存器，规范相同；其中 cg0–cg3 为 `user`/`jail`/`supv`/`hypv` 各自的 12 个模式寄存器，cg4 为同步异常现场、cg5 为退出异常现场、cg6 为内部空间描述、cg7 为配置/计数与暂存寄存器。`cg6` 为内部空间描述寄存器（[DADAO-12 §3.7]）：每 4 个 rc 描述一个内部空间，字段按**数组** `space_{desc,start,size,attr}[i]`（`i = 0..15`）定义，未实现空间以 `exists=0` 表示，全部只读、写触发 `CFXREG`。[DADAO-12 §3. 共有寄存器设计规范]

- 每个 cfx 的 `cfxtrap`/`cfxmem`/`cfxreg`/`cfxexe`（`rc0`–`rc3`）为四类 64 位同步来源 mask：**0=允许，1=屏蔽**，位索引=源 cfx；自身只绕过 cfx 轴。`rc4` **不定义（保留，访问 ⇒ `CFXREG`）**；异步来源掩码 = `cfx0`–`cfx3` 的 `cfx_<monitor>_async_intr_mask`（位 = 源 cfxha，0=允许、1=屏蔽，复位全 1；进入时先保存前模式值、再把进入后模式掩码全置 1，软件随后按策略开源）；源侧中断面在源 cfx 的 `cg16 rc16/17/18`（mask/pending/ack）。[DADAO-12 §3. 共有寄存器设计规范][DADAO-12 §4.7 cfx_hart - hart management][DADAO-12 §4.8 cfx_pmem - physical memory management]
- `switch_run_mode` 为陷入时切换的运行模式。[DADAO-12 §3. 共有寄存器设计规范]
- cfx 来源掩码拒绝触发 `CFXPERM`（`1<<7`，进入当前模式 monitor），escape 帧/目标错误触发 `CFXESC`（`1<<3`，进入当前 cfx）；reserved cfxha 的 `trap`/`escape`/`cfx2rd`/`cfx2rc` 见下条。[DADAO-12 §4. 专有寄存器设计规范]
- **`trap`/`escape`/`cfx2rd`/`cfx2rc` 到不同 cfxha 的两条互斥口径**（`§1.2`/`§7.1` 与实现共同遵守）：
  - **目标为 reserved cfxha**（集见 `§1.2`）⇒ 当前运行模式 monitor 的 **`ILLI`**，四条指令同规（`fence` 到 reserved cfx 同 ⇒ `ILLI`，见 `SimRISC-11 §5`）。据此，reserved 判定**先于**「该 cfx 是否实现」的判定。
  - **目标为非 reserved** 时按寄存器层判定：`cfx2rd`/`cfx2rc` 的目标为**已分配但本 profile 未实现**的 cfx（如 Tiny 的 `cfx5`），或为已实现 cfx 的**未定义 cg/rc** ⇒ 当前运行模式 monitor 的 **`CFXREG`**（`1<<2`；`excp_cause_info` = 指令编码）。
  - `trap`/`escape` 到**非 reserved 的未实现 cfx** 不属上一条：按本节「测试机 cfx 实现范围」处理（Tiny ⇒ `ILLI`，`DADAO-12 §2.1` 允许实现约定未实现行为）。
  - 依据（上游原文）：`DADAO-12 §5.1`「`trap`/`escape`/`cfx2rd`/`cfx2rc` 指令可以在任意运行模式下执行。若 `cfxha` 为 reserved 核芯功能扩展，硬件触发 ILLI 异常。」（原文在该句括注保留编号，本册按 `§1.2` 引用上游编号表，不重复列举）；`DADAO-12 §5.2（一）` 路由表两行「`trap`/`cfx2rd`/`cfx2rc`，`cfxha` 为 reserved ⇒ `ILLI` ⇒ 当前运行模式 monitor」「非法核芯功能扩展寄存器访问 ⇒ `CFXREG` ⇒ 当前运行模式 monitor（不进入被访问的核芯功能扩展）」。
  - 两条**不冲突**：reserved 是**编号层**判定（`ILLI`），cg/rc 与实现是**寄存器层**判定（`CFXREG`）；同一 cfxha、同一指令只命中其中一条。[DADAO-12 §5.1 指令行为说明][DADAO-12 §5.2 异常进入流程]
- HSJU 或 R/W/X 不符属于页表/PTW 层权限异常：当前运行模式对应的 HSJU 位为 0，或取指/读/写分别不满足 X/R/W 时为同步 cause `PTWFAULT`（细节位 `NUPERM`–`NXPERM` 中对应的一位，见 `DADAO-12 §4.5`；进入当前运行模式 monitor）；地址转换第一步已不再按 `VA[47:42]` 选择 PTBR，也不再有 PTBR 模式权限位图。[DADAO-12 §2.2.5 操作系统页管理][DADAO-12 §4.5 cfx_ptw][DADAO-12 §3.5 cg4 - 同步异常现场寄存器]
- **两个权限层次**：页表/PTW 层权限（HSJU 或 R/W/X 不符）与 **cfx 访问权限**（`cfxtrap`/`cfxmem`/`cfxreg`/`cfxexe` mask 拒绝，见 `§5` 异常进入流程）是**不同层次**，不可混同；两者均进入当前运行模式 monitor，但编码不同——页表/PTW 层为 `PTWFAULT`（细节见 `DADAO-12 §4.5`），cfx 访问权限只置 `CFXPERM`（`1<<7`）。[DADAO-12 §4. 专有寄存器设计规范][DADAO-12 §3.5 cg4 - 同步异常现场寄存器]

- **测试机 cfx 实现范围（按 profile）**：
  - **`Kaiwu-Tiny`**：实现 **`cfx_power`（cfx63，启动移交）** 与 **`cfx3`（`hmon`，同步异常向量）**，提供其 cg0–cg7 共有寄存器与异常向量；`cfx_power`（cfx63）用于启动移交（`power → hmon`）。**不实现 `cfx2`（smon）/`cfx32`（pmem）/`cfx4`（ptw）/`cfx5`（cache）/`cfx62`（time）等其它 cfx**。cfx 寄存器访问与 `cfx2rd`/`cfx2rc` 对未实现 cfx ⇒ `CFXREG`；非 semihosting 的 `trap cfx_hmon`（`cfxha=3`，`immu18[17:8] != 0x3FF`）按 `DADAO-12 §5.2` 进入 hmon 向量（`CFXTRAP`）；`trap`/`escape` 到未实现 cfx ⇒ `ILLI`（进入 hmon 向量，见 `§4.4`）。**semihosting 判定 = `cfxha == 3`（`cfx_hmon`）且 `immu18[17:8] == 0x3FF`（`§5.1`）**。
  - **`Kaiwu-Vast`**：实现 **`cfx0`/`cfx2`/`cfx3`/`cfx63`**（`umon`/`smon`/`hmon`/`power`）以及 **`cfx4`（`ptw`）的 PTW/TLB 寄存器**（`cfx_ptw_ptbr`、`cfx_ptw_enable`、`cfx_ptw_tlb_*`）、**页表步进**、**TLB 命中/填充/失效**与 **A/D 回写**（`DADAO-12 §2.2`、`§4.5`）；并实现 **`cfx32`（`pmem`）的 8 KiB SRAM 与 `cg15` DMA**（`DADAO-12 §2.1`、`§4.8`）、**`cfx33`（`blk`）的 `cg8` 几何、`cg15` 命令与自带 DMA、`cg16` 中断面**（`INFO`/`READ`/`WRITE`/`FLUSH`；**无核内 SRAM 窗口**，`cg6` 16 块全 `exists=0`；`DADAO-12 §4.12`）、**`cfx5`（`cache`）的寄存器与维护命令**（`DADAO-12 §4.6`；本机约定见 `§3.2`）、**`cfx15`（`hart`）的单 hart 定时器与 `cg16` 中断面**、**`cfx61`（`uart`）的 UART32/UART33 与 `cg16` 中断面**、**`cfx62`（`time`）的全局时钟**（`DADAO-12 §4.7`/`§4.9`/`§4.10`）。各已实现 cfx（`cfx0`/`cfx33` 除外）的 SRAM 几何与内部布局按 `§1.1`。**不实现 `cfx1`（`jmon`）**——用户 2026-11-29 裁定；`jail` 两 profile 均不启用，故 `jail` 目标无 monitor、`escape` 的目标模式为 `jail` ⇒ `CFXESC`，`cfx1` 的寄存器访问与 `cfx2rd`/`cfx2rc` ⇒ `CFXREG`。
  - 上述范围为**测试机约定**（控制首版成本），**不构成对上游 `DADAO-12`/`DADAO-13` 架构的 cfx 数量/编号限制**。[DADAO-12 §1. 运行模式与核芯功能扩展]
- **测试机 `cfx_pmem` DMA 约定（仅 Vast）**：DMA 只在 `cfx_pmem` SRAM 与物理存储器之间搬运，异步完成（软件须轮询 `dma_status.BUSY`，或使用 `cg16 rc16` mask / `rc17` pending / `rc18` ack 中断面）；DMA 可读 RAM 与 boot ROM、只可写 RAM，其余 PA 属 `PA_FAULT`；`PMEM_DMA` 的源身份 = `cfx_pmem` 的 cfxha 32（**不占 `excp_cause_id`**），统一在本 hart 的 `cfx_hart`（cfxha 15，单 hart）执行异步进入。[DADAO-12 §4.8 cfx_pmem - physical memory management]
- 对**不存在**的核芯功能扩展（其 cfx 寄存器）的访问触发 **`CFXREG`**；reserved cfxha（集见 `§1.2`）的 `trap`/`escape`/`cfx2rd`/`cfx2rc` 仍按 `§1.2`/`§5` 触发当前运行模式 monitor 的 `ILLI`（口径见本节「两条互斥口径」）。[DADAO-22 §3. 系统信息（smon）][DADAO-12 §5. 异常进入与异常退出]

- **`cfx_power`（cfx63）的 `cg6` 与 `cg8`/`rc1`（测试机约定）**：
  - **`cg6` 空间块 0 = BootROM**：`desc` = `exists|ROM`（`0x5`）、`start = BootROM 起始地址 − (63 << 42)`、`size` = BootROM 字节数、`attr` = `R|X`（`0x5`）。按 profile：
    - `Kaiwu-Tiny` ⇒ `start = 0x3ff_ffff_0000`、`size = 0x2000`（8 KiB）、`attr = R|X`（块 0 = BootROM）；块 1–15 `exists = 0`（`start`/`size`/`attr` 读 0）。Tiny 的 `start` = `2^42 − 64 KiB`（保持上游的复位窗口起点，而 ROM 只实现 8 KiB），故 `start + size = 2^42 − 56 KiB`，其上的 `0xffff_ffff_2000`–`0xffff_ffff_ffff` 不映射。
    - `Kaiwu-Vast` ⇒ `start = 0x3ff_ffff_0000`、`size = 0x1_0000`（64 KiB）、`attr = R|X`（块 0 = BootROM）；**块 1 = power SRAM**（`desc = exists|SRAM = 0x3`、`start = 0x3ff_0000_0000`、`size = 0x2000`、`attr = R|W|X = 0x7`）；块 2–15 `exists = 0`。`start + size = 2^42`（BootROM 64 KiB 全映射）。[DADAO-12 §3.7 cg6][DADAO-12 §2.1 核内地址空间]
  - **机型 SRAM 内部偏移（本机固定）**：除 `cfx0` 外的已实现 cfx 的 SRAM 块 `start` 均为 `0x3ff_0000_0000`（完整核内地址 = `(cfxha << 42) | start`，即 `§1.1` 表中各 SRAM 的起始地址），SRAM 块 `desc = exists|SRAM = 0x3`。容量与 `attr` 按 `§1.1` 与 `contracts/machine.yaml` 的 profile 表；其余 cfx 的 `cg6` 块 0 描述其自身 SRAM——`Kaiwu-Vast` 的 smon/hmon 为 `size = 0x1_0000`、ptw/cache/hart/uart/time 为 `size = 0x2000`，`attr = R|W|X`（pmem 为 `R|W`、`X=0`；power 见上，SRAM 在块 1）；`Kaiwu-Tiny` 的 hmon 为 `size = 0x2000`、`attr = R|W|X`，其余块 `exists = 0`。**`cfx0`（umon）没有 42 位内部空间，其 `cg6` 的 16 块全部 `exists = 0`；`§1.1` 的 umon 64 KiB（`0x03ff_0000_0000`）是内存窗口顶部的机型保留区，不是 `cfx0` 的核内 SRAM；`cfx33`（`blk`）亦无核内空间（16 块全 `exists=0`，数据只经 DMA）。**
  - **`cg8`/`rc1`（`cfx_power_ctrl`，WO；`bit0`=关机、`bit1`=硬复位、`bit2`=软复位）**：`Kaiwu-Tiny` **未实现**该寄存器，访问 ⇒ `CFXREG`（显式失败，不设静默成功的桩）。[DADAO-12 §4.11 cfx_power]

### 3.1 TLB 的测试机约定

TLB 属 `cfx_ptw`，其匹配键、命中检查、填充条件、A/D 维护与失效接口按 `DADAO-12 §2.2.1–§2.2.6`、`§4.5` 执行（见 `§1.2`、`§6.3.5`）；下列四条为本机的**测试机约定**，不改变上游语义。[DADAO-12 §2.2.1 超页的地址转换][DADAO-12 §2.2.5 操作系统页管理][DADAO-12 §4.5 cfx_ptw - page table walker]

- **失效同步完成**：`cfx_ptw_tlb_control` 的写指令**同步完成**——指令返回即生效，其后的访存必见失效结果（无 busy/done 位、无异步完成信号）。`clean`/`flush` 触发的 A/D 回写失败**在该写指令上**按 `DADAO-12 §4.5` 置 `PTWFAULT` + `PTWACCERR`（进入当前运行模式 monitor；`cause_info` = 失败条目的 PTE 物理地址），且**不得部分完成**——按**条目级**解释：处理失败的条目保持原状（`flush` 失败不删除该条目、`clean` 失败不清其挂起位），**其后条目一律不处理、保持原状**（遇错即停；一条指令最多报一处失败）。[DADAO-12 §4.5 cfx_ptw - page table walker][spec-decision]（用户 2026-11-16 确认）
- **per-hart**：TLB 与 `cfx_ptw_tlb_control` 都是 **per-hart** 状态，失效命令只作用于执行该指令的 hart；跨 hart 的失效传播与一致性不在本册范围（多 hart 机型另行规定）。[DADAO-12 §4.5 cfx_ptw - page table walker][spec-decision]（用户 2026-11-16 确认）
- **I/D 分表与命令作用域**：本机 TLB 的组织为 **I/D 两表**（每核各一；I 表条目无 D 状态，取指命中只置 A）——`DADAO-12 §4.5` 明写「条目数、组织与替换策略由实现决定」，故不构成对上游的偏离。`cfx_ptw_tlb_control` **不引入 I/D 选择位**，一条命令作用于两表：判序 **I 表先、D 表后**；跨两表仍按「条目级 + 首错即停、一条指令最多报一处失败」（`cause_info` 取该失败条目的 PTE 物理地址）；`scope=VA` / `range` 对两表**各自匹配**（同一 VA 在 I/D 的 PTE 可以不同）。[DADAO-12 §4.5 cfx_ptw - page table walker][spec-decision]（用户 2026-11-20 确认）
- **实现范围**：本机的 TLB 建模由 **QEMU** 机器模型承担；`tests/arch` 的 PTW/TLB 探针是**跨实现判据**，其它实现不在本册验收面。[spec-decision]（用户 2026-11-16 确认）

### 3.2 cache（cfx5）的测试机约定

`cfx_cache` 的寄存器、控制字编码与维护命令语义按 `DADAO-12 §4.6` 执行；下列为本机的**测试机约定**，不改变上游语义。[DADAO-12 §4.6 cfx_cache - cache organization]

- **实现范围（仅 Vast）**：`Kaiwu-Vast` 实现 `cfx5`（`cache`）的寄存器与维护命令——按 `DADAO-12 §4.6` 的位定义，I 侧与 D 侧**均存在** ⇒ `cache_exist` 读回 `0b11`、`cache_enable` 复位值同；cache 的容量、行大小、组数与替换策略**由实现决定**，本册不规定。[DADAO-12 §4.6 cfx_cache - cache organization][spec-decision]（用户 2026-11-20 确认 `cfx5` 由 Vast 实现、Tiny 不实现）
- **`Kaiwu-Tiny` 不实现 `cfx5`**：访问其寄存器与 `cfx2rd`/`cfx2rc` ⇒ `CFXREG`；`trap`/`escape` 到 `cfx5` ⇒ `ILLI`（口径见 `§3` 的两条互斥口径与 `§4.4`）。[DADAO-12 §4.6 cfx_cache - cache organization][spec-decision]（用户 2026-11-20 确认）
- **维护命令同步完成**：写 `cfx_cache_ctrl` 的指令**同步完成**——指令返回即生效，其后的访存必见维护结果；无 busy/done 位、无异步完成信号。[DADAO-12 §4.6 cfx_cache - cache organization][spec-decision]（用户 2026-11-20 确认）
- **per-hart**：`cfx_cache` 的寄存器与维护命令都是 **per-hart** 状态，只作用于执行该写指令的 hart；跨 hart 的维护传播与一致性不在本册范围。[DADAO-12 §4.6 cfx_cache - cache organization][spec-decision]（用户 2026-11-20 确认）
- **I/D 选择位与两侧判序**：`cfx_cache_ctrl[15:14]` 中 **bit15 = I、bit14 = D**（`11` = 两侧全选、`10` = 只 I、`01` = 只 D、`00` = no-op）；两侧全选时**先 I 后 D**，两侧各自按所选范围匹配，互不影响。[DADAO-12 §4.6 cfx_cache - cache organization][spec-decision]（用户 2026-11-20 确认）

---

## 4. `trap`/`escape` 与异常进入流程

### 4.1 一般 `trap` → 异常进入流程 → cfx 向量

`trap cfxha, immu18` 的 `cfxha` 指定服务提供者（目标核芯功能扩展），`immu18` 为功能编号。[DADAO-22 §1. 调用约定]

当 `trap` **不是 semihosting 调用**时——即 **`cfxha != 3`（非 `cfx_hmon`）或 `immu18[17:8] != 0x3FF`**（`§5.1`）——为**一般 trap**：先过权限检查，允许后**走 `DADAO-12 §5` 异常进入流程**（步骤 1–10，含步骤 10「跳转至异常向量」`inner_inst_pointer <= cfx_⟨cfxname⟩_<mode>_excp_vector`）——即**进入该 cfx 的异常向量**。[DADAO-12 §5. 异常进入与异常退出]

`Kaiwu-Tiny` 的一般 trap：`cfxha = 3`（`cfx_hmon`）且 `immu18[17:8] != 0x3FF` 时按本节进入 hmon 向量（`CFXTRAP`，见 `§3`/`§4.4`）；`cfxha != 3` 且为未实现 cfx ⇒ `ILLI`（同步异常进 hmon 向量，见 `§4.4`；落在 `0x3FF00–0x3FFFF` 的 `immu18` 不再豁免）；`cfx_power`（cfx63）按 `DADAO-12 §5.2` 的通用 trap 规则处理。Tiny 交付形态下（仿真与 FPGA 相同），semihosting 的 `trap cfx_hmon` 也按本节进入 hmon 向量、由 `cfx_hmon` 转发（`§5.1`）；直答交付形态（Vast/模拟器）不进向量、由实现层直接应答。

### 4.2 `escape` → 异常退出流程

`escape cfxHA` 完成异常退出：按当前 cfx 的出口意图 `cfx_<cfxname>_excp_escape_run_mode`/`cfx_<cfxname>_excp_escape_cfx_code`/`cfx_<cfxname>_excp_escape_ip` 恢复运行模式/cfx、跳转返回地址，并按 `cfx_<cfxname>_excp_escape_intr_mask` 整字恢复目标模式 monitor 的 `cfx_<monitor>_async_intr_mask`；`imms18` 必须为 0（非 0 ⇒ `ILLI`）。同步与异步**共用**该出口：异步进入把出口意图填进 `cfx_hart` 的同组寄存器，handler 可执行 `escape cfx_hart` 返回被中断现场（返回地址 = 已提交指令之后的 `rb0`，**不重放**）。[DADAO-12 §5.1 指令行为说明][DADAO-12 §5.3 异常退出流程][DADAO-12 §5.4 异步中断进入与退出][SimRISC-11]

被调方执行 `escape cfxha` 返回（返回地址取 `cfx_<cfxname>_excp_escape_ip`）；返回 trap 指令的下一条指令前先把 `cfx_<cfxname>_excp_escape_ip` 写为 `cfx_<cfxname>_excp_cause_ip + 4`。[DADAO-22 §1. 调用约定]

- **`escape` 的目标 cfx 恒为当前 cfx；退出后当前 cfx 恢复为异常前的值**：`DADAO-12 §5.3` 原文为「`escape` 指令编码中指定了 `cfxha`，它必须是当前执行的核芯功能扩展（`inner_cfx_code`）；返回 cfx、运行模式与 IP 均取自当前 cfx 的异常帧」；其硬件语义（`§5.3` 步骤 0–3）在 `cfxha != inner_cfx_code` 时先报**当前 cfx** 的 `CFXESC`；通过后从出口意图恢复 `inner_run_mode ← cfx_<cfxname>_excp_escape_run_mode`、`inner_cfx_code ← cfx_<cfxname>_excp_escape_cfx_code`、`IP ← cfx_<cfxname>_excp_escape_ip`，递增 `escape_num`，并按 `cfx_<cfxname>_excp_escape_intr_mask` 整字恢复目标模式 monitor 的 `cfx_<monitor>_async_intr_mask`；进入时硬件先保存前模式掩码、再把进入后模式掩码全置 1，软件保存现场后再按策略开源。故 `escape` 的**目标**恒为当前 cfx（即发起 `escape` 的 cfx），而**退出后的当前 cfx** 恢复为异常发生前的值。任何进入的异步事件会改写 `inner_cfx_code`，该恢复保证本帧后续 `escape` 仍能正确匹配目标。[DADAO-12 §5.3 异常退出流程]

### 4.3 两条路对照

| 路径 | 触发条件 | 处理 | 返回 |
|------|----------|------|------|
| **一般 trap** | 非 semihosting：`cfxha != 3` **或** `immu18[17:8] != 0x3FF` | 走 `DADAO-12 §5` 异常进入流程，**进入目标 cfx 向量**（`cfxha` 为未实现 cfx ⇒ `ILLI`） | 由被调方 `escape` 返回 |
| **semihosting（Tiny 交付：仿真与 FPGA 相同）** | `cfxha == 3`（`cfx_hmon`）**且** `immu18[17:8] == 0x3FF` | 按一般 trap **进入 hmon 向量**（`CFXTRAP`），由 `cfx_hmon` 判窗口并转发（见 `§5.1`） | `cfx_hmon` 以 `escape cfx_hmon` 返回 `trap + 4`（见 `§4.2`/`§5.4`） |
| **semihosting（直答交付：Vast / QEMU / gem5）** | 同上 | 实现层直接应答，**不进入向量**（Vast 的 hmon 无 tohost 转发器；模拟器不跑 BootROM） | 直接 **IP 步进**返回（见 `§5.4`） |

一般 trap 与 semihosting 的判定互斥：**只有 `cfxha == 3` 且 `immu18[17:8] == 0x3FF` 才是 semihosting**，其它 `trap` 一律走一般 trap（不得把非 semihosting 的 `trap` 短路）。semihosting 各交付形态对 guest ABI 相同（Tiny 经 hmon，Vast 与模拟器直答），见 `§5.1`「交付机制」；`Kaiwu-Tiny` 的一般 trap 判定见 `§4.1`。

### 4.4 同步异常进入 hmon（`Kaiwu-Tiny`）

`Kaiwu-Tiny` 运行模式恒为 `hypv`，故 `DADAO-12 §5.2` 的「当前运行模式 monitor」= `cfx3 hmon`：执行期同步异常不经 `trap` 指令、**直接进入 hmon 向量**，处理流程与现场寄存器（`cfx_<mode>_excp_cause_id`/`cfx_<mode>_excp_cause_ip`/`cfx_<mode>_excp_cause_info`/`cfx_<mode>_excp_prev_run_mode`）按 `DADAO-12 §5.2` 的异常进入流程。[DADAO-12 §5.2 异常进入流程]

- **五类同步异常与 `excp_cause`**（`excp_cause_id` = one-hot，位索引见 `§7.1`）：

| 名称 | `excp_cause_id` | 进入 hmon 的时机 / `excp_cause_info` |
|------|-----------------|--------------------------------------|
| `CFXMEM` | `1 << 1` | 核内地址空间非法访问/取指（`§1.2` 路由）时；`info` = 访存地址 |
| `ILLI` | `1 << 8` | 译码阶段遇到非法指令（含对未实现 cfx 的 `trap`/`escape`）时；`info` = 指令编码 |
| `UNDI` | `1 << 9` | 译码阶段遇到未定义指令时；`info` = 指令编码 |
| `MALIGN` | `1 << 12` | 地址计算后、访存前发现非对齐访存时；`info` = 访存地址 |
| `IALIGN` | `1 << 13` | 取指前检测 `IP[1:0] ≠ 00` 时；`info` = `IP` 值 |

- **`excp_cause_info` 的规定范围**：本册只规定上表 5 类（`CFXMEM`/`ILLI`/`UNDI`/`MALIGN`/`IALIGN`）的 `info`；其余异常原因（`CFXTRAP`/`CFXESC`/`CFXPERM`/`CFXREG`/`RASOF`/`RASUF`）的 `info` 按 `DADAO-12 §4.1`（`cfx_umon`/`jmon`/`smon`/`hmon` 同表），本册不另行规定；未规定者为 0。[DADAO-12 §4.1 cfx_umon - user monitor]
- **IALIGN 的 IP 停留语义**：`IALIGN` 为精确异常——**IP 停留在非法地址**，`cfx_hmon_excp_cause_ip` 记录该非法 `IP`，硬件**不写回下一条指令地址**；处理方式由 hmon 决定（与 `DADAO-12 §5` 的精确异常定义一致）。[DADAO-12 §5. 异常进入与异常退出]
- **进入目标**：目标 cfx = `cfx3 hmon`，`inner_inst_pointer <= cfx_hmon_hypv_excp_vector`；该向量初值 = hmon SRAM 起始 `0x0fff_0000_0000`（`§1.1`，`DADAO-12 §3.4` 规定有内部 SRAM 的 cfx 以该 SRAM 起始为初值）；hmon 入口显式写入同值属幂等，**不是**向量可用的前提；`excp_prev_run_mode` = `hypv`；模式切换**强制 `hypv`**（`cfx_hmon_hypv_switch_run_mode` 的写入被忽略、**寄存器保存值保持 `3`**，读回该保存值，见 `§2`）。[DADAO-12 §5.2 异常进入流程][DADAO-12 §3.4 cg3 - hypv mode 寄存器]
- **返回**：hmon 用 `escape cfx_hmon` 返回（`§4.2`）；重试保持 `cfx_hmon_excp_escape_ip` 的进入值，跳过前先把该寄存器写为 `cfx_hmon_excp_cause_ip + 4`；`IALIGN` 时 `cfx_hmon_excp_cause_ip` 即非法地址，是否重试/跳过由 hmon 软件决定。

---

## 5. semihosting

semihosting 是 v5 测试机提供的「guest 经 `trap` 请求宿主 I/O」机制；本节为其**规范正文**（服务号值语义取自 Arm Semihosting；v5 特有部分标测试机约定）。

- **两 profile 均提供 semihosting**。统一入口为 **`trap cfx_hmon, 0x3FF00`**：判定 = **`cfxha == 3`（`cfx_hmon`）且 `immu18[17:8] == 0x3FF`**（`§5.1`）。其它 `cfxha` 落在同一 `immu18` 窗口内**不再是 semihosting**，按一般 trap 规则处理（`§4.1`）。
- **交付机制（按平台不同，ABI 相同；Tiny 已单形态）**（详见 `§5.1`）：**Tiny** 的仿真与 FPGA 走同一条路——正常执行 `trap` 进入 hmon 向量，由 `cfx_hmon` 判 `immu18[17:8] == 0x3FF`：是则经 `tohost`/`fromhost`（`§6.4`）与宿主通信，否则按正常 trap 流程处理（仿真不再译码短路）；**Vast** 与 **QEMU/gem5** 由实现层直答（不进入向量）。
- **`Kaiwu-Tiny`**：semihosting 统一写 `trap cfx_hmon`（`§5.1`）；非 semihosting 的 `trap cfx_hmon` 进入 hmon 向量（`§4.4`），与 semihosting **无冲突**。Tiny 只用 semihosting 完成控制台与退出闭环（控制台/调试输出与 `SYS_EXIT`）；运行期同步异常由 hmon 处理（`§4.4`）。`Kaiwu-Vast` 同样以 semihosting 作宿主 I/O 与停机协议。

### 5.1 判定（入口 tag）

- **判定**：`trap cfxHA, immu18` 同时满足 **`cfxHA == 3`（`cfx_hmon`）** 与 **`immu18[17:8] == 0x3FF`**（即 `0x3FF00–0x3FFFF`）⇒ 该 `trap` 为 **semihosting 调用**；任一不满足即非 semihosting，按一般 trap 规则处理（`§4.1`）：Tiny 上 `cfxha != 3` 且未实现 ⇒ `ILLI`，Vast 上已实现 cfx ⇒ 进入该 cfx 向量。
- **统一写法 `trap cfx_hmon, 0x3FF00`**（两 profile）：`immu18[17:8] == 0x3FF` 是 **semihosting 的固定标记**，`immu18[7:0]` **不**携带服务号；**服务号由 `rd16` 给出**（`§5.2`）、参数块指针在 `rb16`、返回值在 `rd8`。
- **语义/理由说明（架构自定义）**：该 tag 判定**无上游 spec 依据、属 v5 架构自定义**——`spec/DADAO-22` 只规定 `cfxha` 为服务提供者、`immu18` 为功能编号；`spec/SimRISC-11` 只规定 `immu18` 为功能编号；二者**均无 semihosting 语义**。故本机制在 v5 中由测试机定义，guest/实现共同遵守此 tag。[DADAO-22 §1. 调用约定][SimRISC-11]
- **历史对照（已废止）**：旧口径「判定只看 `immu18`、**与 `cfxha` 无关**，任意 `cfxha` 等效」是 2026-10-11/2026-10-26 的早期约定；用户 2026-12-04 裁定收紧为 `cfxha == 3`。旧口径不再生效，仅作历史对照保留。理由：FPGA 交付形态需要 semihosting 有可进入的 cfx 向量（hmon），「任意 `cfxha`」在板上无实现入口。
- **两条路**：同时满足 `cfxha == 3` 与 `immu18[17:8] == 0x3FF` 的 `trap` 走 semihosting（本节）；其余 `trap` 走一般 trap 进入目标 cfx 向量（见 `§4.1`）——`Kaiwu-Tiny` 的启动移交目标为 `cfx_hmon`（`cfxha=3`），`cfxha` 为未实现 cfx ⇒ `ILLI`（见 `§3`/`§4.4`）。
- **交付机制（按平台不同，同一 ABI）**：
  - **Tiny（仿真与 FPGA 相同）**：正常执行 `trap`，按一般 trap 进入 hmon 向量（`CFXTRAP`，`§4.4`）；`cfx_hmon` 在向量入口判 `immu18[17:8] == 0x3FF`：**是**则按下述「hmon 转发四步」经 `tohost`/`fromhost`（`§6.4`）与宿主通信；**否**则按正常 trap 流程处理（如 HBI 服务或按 cause 分派）。
  - **Vast / QEMU / gem5（直答）**：实现层直接执行服务并前移 IP（`§5.4`），**不进入向量**（Vast 的 hmon 无 tohost 转发器；模拟器不跑 BootROM）。
- **hmon 转发四步（Tiny 形态，`cfx_hmon` 职责）**：
  1. 从 `cfx_hmon_excp_cause_info`（进入原因为 `CFXTRAP` 时，`info` = 触发指令字）取 `immu18 = info & 0x3FFFF`，判 `immu18[17:8] == 0x3FF`；不等则转正常 trap 流程。[DADAO-12 §4.1 cfx_umon - user monitor]
  2. 服务号取 **`rd16`**、参数指针取 **`rb16`**（`§5.2`）。
  3. 按 `§6.4` 的命令字/参数块协议，把服务号与入参放入当前运行模式对应的结果通道参数块（word0 = 服务号、word1–7 = 入参），写 `tohost`（`device = 0xFF`、`cmd = 0`、`payload` = 参数块地址）并轮询 `fromhost != 0`；宿主执行服务后把返回值写回参数块 word0。
  4. 把返回值写 **`rd8`**，把 `cfx_hmon_excp_escape_ip` 写成 `cfx_hmon_excp_cause_ip + 4`，执行 `escape cfx_hmon` 返回 **`trap + 4`**（`§4.2`）。
- **与 `§6.4` 的关系**：Tiny 形态的 hmon 转发沿用同一命令字与参数块协议、不新增宿主接口；直答形态（Vast/模拟器）由宿主应答者直接消费 `rd16`/`rb16`。各形态对 guest 的 ABI 相同。

### 5.2 调用约定（传参/返回寄存器）

v5 semihosting 为**恒 64 位**、**大端**。寄存器映射如下：

| 角色 | v5 寄存器 | 说明 |
|------|-----------|------|
| **操作号（标量）** | `rd16`（= `rda0`） | 服务号（见 `§5.3`） |
| **参数块指针（地址）** | `rb16`（= `rba0`） | 指向 64 位字段组成的参数块 |
| **返回值** | `rd8` | 标量返回；指针返回才用 `rb8`，semihosting 不用 |

- 号 → `rd16`、参数块指针 → `rb16`、返回 → `rd8`；对齐共享层 `common_semi_arg(cs,0)`=号、`common_semi_arg(cs,1)`=参数块指针。
- **指针一律为物理地址（PA）**：`rb16` 的参数块指针，以及 `SYS_WRITEC`（字符指针）/`SYS_WRITE0`（字符串指针）由参数寄存器直接给出的指针，**都是物理地址**，**不经页表翻译**；`§5.3` 服务表中其它「指针」字段同此口径。（测试机约定；用户 2026-11-15 裁定）
- **不另设 `rd15`**：`rd15` 是 `umon`/`jmon` 系统调用号，semihosting 不使用。[DADAO-21 §系统调用规范]
- 传参复用 ABI 约定（数据参数 `rd16–rd31`、地址参数 `rb16–rb31`）；三组寄存器各自独立计数。[DADAO-22 §1. 调用约定][DADAO-21 §参数寄存器：Parameter registers]
- 参数块字段为 **64 位**，按 target 端序读取（v5 **大端**）。

### 5.3 服务表（完整 25 个）

v5 semihosting **服务集 = 完整 25 个**，号值采用 **Arm Semihosting 号值**；服务号值↔入参/出参的权威表即下表。

- 表中「参数块」= `rb16` 指向的 64 位字段块；「无参数」= 参数寄存器须为 0。
- 各服务的语义与字段布局遵循 Arm Semihosting（`Semihosting for AArch32 and AArch64`，`Release 2.0`）。
- `SYS_SYNCCACHE (0x19)` 在 Arm Semihosting `Release 2.0` 中列为保留号；v5 沿用共享层既有号值并纳入服务集。
- **`SYS_ISTTY (0x09)`**：句柄指向已打开文件/设备时，返回该文件/设备的**真实 isatty**（普通文件恒 `0`，终端设备 `1`）；**未打开的标准句柄 `0`/`1`/`2`** 返回底层设备（宿主控制台/chardev）的真实 isatty，**不硬编码 `1`**。
- **`SYS_CLOSE (0x02)` 标准句柄**：关闭**未打开的标准句柄 `1`/`2`** 是 **no-op**——返回 `0`，句柄仍指向原 sink（`1` → console、`2` → 宿主 stderr）、仍可写；已打开的句柄仍按正常关闭处理（返回 `0` 成功 / `−1` 失败）。
- **未打开标准句柄 `1`/`2` 的写出 sink**：**未打开的标准句柄 `1` → console（stdout sink，同 `SYS_WRITEC`/`SYS_WRITE0`）；未打开的标准句柄 `2` → 宿主 stderr**。已由 guest 打开的句柄仍以打开者（文件/终端）为准、行为不变；`SYS_ISTTY` 对未打开 `1`/`2` 的 isatty 语义不受此 sink 归属影响。（用户 2026-12-04 裁定 B）
- **`SYS_ELAPSED (0x30)`/`SYS_TICKFREQ (0x31)` 时基**：tick **由实现定义**——QEMU 可返回宿主时钟，gem5/chipyard 返回仿真 tick，三者不可比；`SYS_TICKFREQ` 只描述该实现的 tick。`SYS_ELAPSED`/`gettimeofday` **不得**作性能/超时判据，测试侧按指令数/周期自检、**不逐秒比对**，也不得把三平台数值直接互比（按实现分类记录）。

| 号值 | 名称 | 功能 | 入参 / 返回 |
|------|------|------|-------------|
| `0x01` | `SYS_OPEN` | 打开宿主文件 | 参数块〔文件名指针, 打开模式, 文件名长度〕；返回句柄，失败 `−1` |
| `0x02` | `SYS_CLOSE` | 关闭文件 | 参数块〔句柄〕；返回 `0` 成功 / `−1` 失败 |
| `0x03` | `SYS_WRITEC` | 写单个字符 | 参数寄存器 = 字符指针；无返回 |
| `0x04` | `SYS_WRITE0` | 写以 0 结尾字符串 | 参数寄存器 = 字符串指针；无返回 |
| `0x05` | `SYS_WRITE` | 写缓冲区到文件 | 参数块〔句柄, 缓冲区指针, 字节数〕；返回未写字节数 |
| `0x06` | `SYS_READ` | 从文件读入缓冲区 | 参数块〔句柄, 缓冲区指针, 字节数〕；返回未填字节数 |
| `0x07` | `SYS_READC` | 读控制台字符 | 无参数；返回读到的字节 |
| `0x08` | `SYS_ISERROR` | 判断错误状态 | 参数块〔状态字〕；返回 `0`（非错误）/ 非 `0` |
| `0x09` | `SYS_ISTTY` | 判断交互设备 | 参数块〔句柄〕；返回 `1`/`0` |
| `0x0a` | `SYS_SEEK` | 文件定位 | 参数块〔句柄, 绝对字节位置〕；返回 `0` / 负值 |
| `0x0c` | `SYS_FLEN` | 文件长度 | 参数块〔句柄〕；返回长度 / `−1` |
| `0x0d` | `SYS_TMPNAM` | 取临时文件名 | 参数块〔缓冲区指针, 标识符, 缓冲区长度〕；返回 `0` / `−1` |
| `0x0e` | `SYS_REMOVE` | 删除文件 | 参数块〔路径名指针, 长度〕；返回 `0` / 非 `0` |
| `0x0f` | `SYS_RENAME` | 重命名文件 | 参数块〔旧名指针, 旧名长度, 新名指针, 新名长度〕；返回 `0` / 非 `0` |
| `0x10` | `SYS_CLOCK` | 自启动起百分秒 | 无参数；返回百分秒数 / `−1` |
| `0x11` | `SYS_TIME` | 自 1970-01-01 起的秒 | 无参数；返回秒数（按无符号解释） |
| `0x12` | `SYS_SYSTEM` | 执行宿主命令 | 参数块〔命令串指针, 长度〕；返回状态（见 `§5.6` 风险） |
| `0x13` | `SYS_ERRNO` | 取宿主 errno | 无参数；返回宿主 `errno` |
| `0x15` | `SYS_GET_CMDLINE` | 取命令行 | 参数块〔缓冲区指针, 缓冲区长度〕；返回 `0` / `−1` |
| `0x16` | `SYS_HEAPINFO` | 取堆/栈参数 | 参数块〔heap_base, heap_limit, stack_base, stack_limit〕 |
| `0x18` | `SYS_EXIT` | 报告退出 | 64 位：参数块〔原因码, 子码〕；不返回（见 `§5.5`） |
| `0x19` | `SYS_SYNCCACHE` | 同步 Cache | 无参数；Cache 一致性同步 |
| `0x20` | `SYS_EXIT_EXTENDED` | 报告退出（带退出码） | 参数块〔原因码, 退出码〕；不返回（见 `§5.5`） |
| `0x30` | `SYS_ELAPSED` | 已流逝的 target ticks | 64 位：参数块〔64 位 ticks〕；返回 `0` / `−1` |
| `0x31` | `SYS_TICKFREQ` | tick 频率 | 无参数；返回 ticks/秒 / `−1` |

### 5.4 返回机制

semihosting 的 guest 侧返回语义统一为 **跳过 `trap` 到 `trap + 4`**，不同交付形态的实现方式不同：

- **直答形态（Vast / QEMU / gem5）**：**无 `escape` 指令**——服务完成后由实现层直接**前移 IP**（`IP += 4`，跳过 `trap`）并写回返回寄存器（`rd8`）；guest 侧不需 `escape` 返回。该机制与一般 trap 的 `escape cfxha` 返回（`§4.2`）不同：直答不进入向量，故不适用通用 `escape` 返回约定。[DADAO-22 §1. 调用约定]
- **Tiny 形态（仿真与 FPGA 相同）**：semihosting 经 hmon 转发（`§5.1`「hmon 转发四步」），由 `cfx_hmon` 在 `escape cfx_hmon` 前把 `cfx_hmon_excp_escape_ip` 写成 `cfx_hmon_excp_cause_ip + 4`；`escape` 的返回效果同为 **`trap + 4`**（`§4.2`），guest 侧仍不需 `escape`。

### 5.5 停机（`SYS_EXIT` 取代 exit port）

- semihosting **`SYS_EXIT`（`0x18`）/`SYS_EXIT_EXTENDED`（`0x20`）取代 exit port** 作为停机协议。
- 常规应用退出使用原因码 `ADP_Stopped_ApplicationExit`（`0x20026`）；`SYS_EXIT_EXTENDED` 的第二个字段为退出状态码。退出码须忠实传播到 host `$?`，沿用确定性 halt 机制（写入后即锁定退出码）。
- **退出后行为按交付形态**（同一 ABI，`§5.1` 交付机制）：
  - **直答形态（Vast / QEMU / gem5）**：退出语义**不变**——`trap` 由实现层直接应答（`§5.4`），宿主应答者执行 `SYS_EXIT` 即结束该例；该形态不进入 hmon，**不适用**「返回放核轮询」。
  - **Tiny 形态（仿真与 FPGA 相同）**：`SYS_EXIT` 在 `EXIT_BLOCK`（`+0x30` 原因码 / `+0x38` 退出码）、`SIGNATURE`（`+0x1000`）与控制台输出**全部落定之后**（退出请求已在 `tohost`/`fromhost` 上应答，`§6.4`），允许 `cfx_hmon`/runtime **返回监视器的放核轮询（`Kaiwu-Tiny` 为 `§6.2.1` 的 `VERSION` + `MAILBOX` 握手）而非永久停机**，由宿主撤销/重写 `MAILBOX` 触发下一例。顺序为硬约束：**结果先落定，再返回**——结果未写完（含签名/控制台未 flush 或退出请求未应答）不得返回放核轮询。
- **宿主判完成与 `EXIT_BLOCK` 有效性**：Tiny 形态下宿主以「`EXIT_BLOCK` 有效 + 退出请求已应答」判该例完成，之后才执行 **`MAILBOX` 撤销**（清为全零）并重新放核。`EXIT_BLOCK` 的 `+0x30` 原因码**非 0** 即「有效」，全零（复位值）表示「未写」；宿主在每次重新放核前须把 `EXIT_BLOCK` 清为全零，块布局与字段语义不因形态变化（`§6.2.1`）。
- **迁移范围 = 全部**：所有依赖 exit port 的向量/harness 已迁 `SYS_EXIT`；exit-port MMIO 设备已于 C1 step2 删除——机器模型不再保留 exit port。

### 5.6 已知风险（`SYS_SYSTEM`）

`SYS_SYSTEM`（`0x12`，执行宿主命令）为**已登记的已知安全风险**：命令在宿主上执行，可能产生非预期后果；v5 **不因此拒绝该服务**（服务集 = 完整 25 个），而以默认 `gdb`/沙箱、`native` 显式开启作为缓解手段。

---

## 6. 加载与 bootrom

QEMU 提供**新 bootrom**（固件），用于**初始权限/向量配置**；bootrom 用**自有工具链**编译（LLVM 新指令的首个真实用户）。

- **BootROM（按 profile）**：`Kaiwu-Tiny` 为 8 KiB（`0xffff_ffff_0000`–`0xffff_ffff_1fff`），内容是**固定启动固件镜像**——`power` 启动 stub 与 `hmon` 源段两段 flat binary 按 8 字节对齐顺序拼接（本章的段拼接契约与 `§6.2`）；**hmon 的代码/数据编入该镜像**，宿主不下发 hmon 段。`Kaiwu-Vast` 为 **64 KiB**（`0xffff_ffff_0000`–`0xffff_ffff_ffff`），复位向量 = 起始；其镜像由 `power`、`hmon`、`smon` 三段 flat binary 按 8 字节对齐顺序拼接（见本章的段拼接契约），各段偏移/大小由构建器计算并写入加载代码，本册不冻结固定偏移。复位向量两 profile 均为 `0xffff_ffff_0000`（均在各自 BootROM 起始、镜像偏移 0）。[DADAO-12 §2.1 核内地址空间]
- **装载语义 — `Kaiwu-Tiny`**：镜像 = **固定 BootROM 固件 + 应用**两件。固件经 `bootrom-image`（或 legacy `-bios`）原样装入 `0xffff_ffff_0000`，**恰好 8 KiB**；应用（raw 或 ELF）**只装 SRAM**：入口与 raw 镜像基址统一为 `0xffff_ff00_2000`（= `MAIN_SRAM_BASE + 0x2000`，`kernel_reserved = 0`，镜像前无保留字节），`.bss` 由 picolibc `__start` 在 SRAM 清零。**`crt`（启动代码）与测试程序一起链接成同一个应用 ELF，整体落在 SRAM**（BootROM 内不含 crt）；入口 **raw 与 ELF 统一 `0xffff_ff00_2000`**（即 crt 入口）、`SP = 0xffff_ff03_f000`（由 crt 在入口设置）；power stub 在 hmon 移交返回后跳到该固定入口（`§6.2`）。**宿主 loader 不得向 BootROM 或 hmon SRAM 下发 `PT_LOAD`**（前者会覆盖固件、后者会预置 hmon），`e_entry` 不等于 `0xffff_ff00_2000` 亦属装载错误；两者均须**显式失败**，不得静默忽略。主 SRAM 的头区 / DUMP / SIGNATURE / 栈 / MemRAS 固定布局见 `§1.1` 与 `§6.2.1`。Tiny 无 PTW/页表。
- **装载语义 — `Kaiwu-Vast`**：**64 KiB** BootROM 经 bootrom 镜像装载路径（机器属性 `bootrom-image`）装入；`power` 按构建期段常量从 BootROM 把 `hmon` flat 段装入 hmon SRAM，`hmon` 再按构建期段常量把 `smon` flat 段装入 smon SRAM，`power → hmon → smon` 交接后由 smon 建立**首张页表**并开启 PTW（`PTBR` = 页表页 PA、`ptw_enable = 1`）：该表覆盖内核窗口基址起的前 512 MiB（`VA [0x0200_0000_0000, 0x0200_2000_0000) → PA [0, 0x2000_0000)`，`VA = PA + 2 TiB`，在 1 GiB PA RAM 之内，含 `§6.3` 所需的前 96 MiB），窗口内其余区间不映射、由内核按需扩展。页表格式与地址转换按 `DADAO-12 §2.2`。本册只规定该首张页表，不规定**测试镜像**的段布局、起始执行位置或 SP；**内核镜像**的装载路径（VA）、内存窗口分区、boot info 与进入时状态见 `§6.3`。
- **legacy `-bios` 路径**：按各 profile 的 BootROM 大小装载（起点 `0xffff_ffff_0000`；Tiny 8 KiB、Vast 64 KiB（整个 BootROM））；Tiny 下它与 `bootrom-image` 装载的是**同一固定固件镜像**（应用走 `-kernel` 的 SRAM 段），不再携带应用专用 ROM trampoline。
- **模式移交**：`Kaiwu-Tiny` 运行模式始终为 `hypv`，但存在 `power → hmon → 测试本体` 的 cfx/启动移交（同 `§2`）；`Kaiwu-Vast` 为 power → hmon → 测试本体（hypv），`power → hmon → smon` 路径保留（同 `§2`）。
- **并存关系**：`-bios`/`bootrom-image` 固件启动路径与 ELF 单镜像路径**并存、非替代**——两条启动路径各自可自动化（Tiny 的 ELF 路径同样需要固件镜像，见上）。

### 6.1 BootROM 镜像的段拼接与构建期段常量（两 profile 共用）

BootROM 镜像是**一组 flat 段的顺序拼接**，不含段表、不冻结镜像内偏移与段大小：`power` 启动 stub 在前，其后依次拼接 `hmon` flat 段与（仅 `Kaiwu-Vast`）`smon` flat 段。各段由 `objcopy` 等工具从链接产物导出为无 ELF 头的 flat binary；相邻两段之间按 **8 字节对齐**（不足处以零填充），段间不插入其它结构。

- **段偏移与段大小由构建器计算**：二者不是本册的规范常量，由构建器在生成镜像时确定，并以 `--defsym` / 生成的常量头写入加载代码（`power` 取 `hmon` 段常量，`hmon` 取 `smon` 段常量）。运行期加载代码只读这些构建期常量，**不解析任何段表或镜像头**。
- **拼接顺序**：`Kaiwu-Tiny` = `power` + `hmon`；`Kaiwu-Vast` = `power` + `hmon` + `smon`。每段内容原样复制到各自目标（Tiny 的 `hmon` 目标与装载顺序见 `§6.2`；Vast 的 `hmon`/`smon` 目标见 `§1.1` 与 `§6` 的启动链）。
- **复制长度**：等于构建期写入的段大小，按 8 字节对齐（构建器对段尾补齐零填充）；复制按 8 字节对齐的 `ld`/`st` 进行，不做非对齐访问。
- **容量**：拼接总量受 BootROM 容量约束（`Kaiwu-Tiny` 8 KiB、`Kaiwu-Vast` 64 KiB）。构建器须以链接断言/构建期检查拒绝超限镜像（不截断、不静默继续）。
- **移交 magic**：`power` → `hmon` 的 `trap cfx_hmon, 0x30001` 与其它启动常量为构建期常量，不经镜像内结构传递。

### 6.2 `Kaiwu-Tiny` 的 BootROM 布局与 hmon 装载契约

**镜像布局（8 KiB，偏移 0 即复位向量）**

BootROM 为 **8 KiB**（`0xffff_ffff_0000`–`0xffff_ffff_1fff`），镜像由两段 flat binary 按 8 字节对齐顺序拼接（见本章开头的段拼接契约）：`power` 启动 stub 在前（链接在复位向量 `0xffff_ffff_0000`，偏移 0 即复位指令），`hmon` 源段紧随其后（链接在 `0x0fff_0000_0000`，段首即 hmon 入口）。**段偏移与段大小不冻结为规范常量**，由构建器计算并写入 power 的加载代码；本册不规定镜像内固定偏移或段间保留区。

**power 的装载与移交顺序**

1. 读取构建期常量 `hmon` 源段的偏移与大小（`--defsym` / 常量头），**不解析任何表**；
2. 检查主 SRAM 的放核条件：`VERSION`（`+0x0000`）`== 1` **且** `MAILBOX`（`+0x0100`）`== 0xDADA_0000_0000_ADAD`（`§6.2.1`）；未满足则停在检查循环，**不复制、不进入 hmon、不跳应用**；
3. **逐 8 字节**把 `hmon` 源段从 BootROM 复制到 hmon SRAM：源 = BootROM 起始 + 构建期偏移，目标 `0x0fff_0000_0000`，长度 = 构建期段大小；长度 8 字节对齐（构建器补零），复制使用 8 字节对齐的 `ld`/`st`（不做非对齐访问）；
4. **写后取指的可见性（实现义务，不新增指令语义）**：power 须保证该批写入在 hmon 首次取指前对同一 hart 可见——Tiny 无 cache 时自然满足；有 I-cache 的实现须在跳转前自行处理（这是启动期一次性写入，不属自修改代码路径）；
5. 写 `cfx_hmon_hypv_excp_vector = 0x0fff_0000_0000`；该寄存器初值已等于 hmon SRAM 起始（`DADAO-12 §3.4`），此步幂等、可省；
6. 写 `cfx_hmon_hypv_switch_run_mode`（Tiny 下写入被忽略、保存值保持 `3`，见 `§2`）；
7. `trap cfx_hmon, 0x30001` 按 `DADAO-12 §5.2` 的 `CFXTRAP` 进入 hmon 向量；该 magic 为构建期常量；
8. hmon 入口校验 `CFXTRAP` 与 magic、按需配置权限，`escape cfx_hmon` 返回 power stub（`§4.2`；返回前把 `cfx_hmon_excp_escape_ip` 写为 `cfx_hmon_excp_cause_ip + 4`；`escape` 退出后 `inner_cfx_code` 恢复为异常进入前的值，即 `cfx_power`）；
9. power 跳固定应用入口 `0xffff_ff00_2000`，不返回。

**hmon SRAM 内部分区（8 KiB，`0x0fff_0000_0000`–`0x0fff_0000_1FFF`）**：代码 `0x0000`–`0x0BFF`（≤3 KiB，由 power 复制的源段占用，段首即入口）、数据 `0x0C00`–`0x0CFF`（256 B，初值 0，宿主与 power 都不装入）、栈 `0x0D00`–`0x1FFF`（`SP = 0x0fff_0000_2000`，向下增长；硬件进入异常不改通用寄存器，hmon 入口须在首次用栈前自行设置 `SP`）。数据区与栈不得被复制的源段覆盖。

**复制目标与长度约束**：目标固定为 hmon SRAM 起始 `0x0fff_0000_0000`；复制长度 = 构建期 `hmon` 段大小、8 字节对齐；构建器须断言其不超过代码区容量 **3 KiB**（`0x0C00`），超限即构建失败（不截断、不静默继续）。hmon SRAM 未被复制覆盖的字节（数据区、栈）为 0（宿主不预置）。

**容量结论（8 KiB 是否够用）**：够用——镜像总量 = `power` 段 + `hmon` 段 + 8 字节对齐填充 ≤ 8 KiB；构建器以生成后的实际段长做链接断言，超限的处置属**平台决策**（改 BootROM 尺寸或装载契约），本册不单方面改。`power` 段的可用量为 `hmon` 段让出空间后的剩余容量，属构建期检查，不是本册冻结的规范常量。

**QEMU 先行验证接口（实现顺序约定）**：先在 QEMU 落地并用同一镜像跑通 `power → hmon → 应用`，gem5 / chipyard 复用**同一 BootROM 镜像与同一组构建期段常量**（不各写一套）。QEMU 侧需要先具备的行为与字段：

1. `bootrom-image` 机器属性对 **Tiny 也生效**：镜像恰好 8 KiB、原样装入 `0xffff_ffff_0000`，复位 `IP` 保持 `0xffff_ffff_0000`（不按应用 `e_entry` 改写）；
2. `-kernel`（raw 或 ELF）只接受 SRAM 段：`PT_LOAD` 落在 BootROM 或 hmon SRAM ⇒ 报错退出；raw 基址 `0xffff_ff00_2000`、无前置保留字节；
3. `e_entry` 必须等于 `0xffff_ff00_2000`，否则报错退出；
4. hmon SRAM 复位为 0 且**对 CPU 可写**（power 复制路径可用），宿主不向该段装任何内容；
5. **不需要**解析任何表或镜像头——镜像为 flat 段拼接，段偏移/大小为构建期常量；QEMU 只负责原样装入固件与上述装载检查。

#### 6.2.1 `Kaiwu-Tiny` 的主 SRAM 布局与放核握手

各区的固定偏移以 `§1.1` 的表为准；本节规定各区角色与启动握手（**测试机约定**）。所有多字节字段按机器端序（大端）、自然对齐；`MAIN_SRAM_BASE = 0xffff_ff00_0000`。

- **`VERSION`（`MAIN_SRAM_BASE + 0x0000`，8 B）**：loader 在镜像与头区写完后写 `1`；power 仅在读回 `1` 时继续，其它值（含复位全零）一律视为「未就绪」。宽度**固定 8 B**（与 `MAILBOX`/`EXIT_BLOCK` 的 8 字节对齐一致），不随实现变化。
- **`MAILBOX`（`+0x0100`，8 B）**：宿主 → power 的握手字；**magic 固定为 `0xDADA_0000_0000_ADAD`**，按大端写满 8 B 后的内存字节序列为 `DA DA 00 00 00 00 AD AD`——高半字 `0xDADA0000` 落在 `+0x100`–`+0x103`、低半字 `0x0000ADAD` 落在 `+0x104`–`+0x107`。该值对端序与写序敏感：两个 32 位半字不同（高半 `0xDADA0000`、低半 `0x0000ADAD`），把两半写序写反、把 32 位半字按小端写入、或把 8 B 逐字节全反转，得到的 8 B 值都不等于 magic，power 不放核、停在轮询，从而提前暴露。loader 的写入顺序固定为 **payload（应用镜像、头区等全部装载内容）→ `VERSION = 1` → `MAILBOX` 低半 `0x0000ADAD`（`+0x104`–`+0x107`）→ `MAILBOX` 高半 `0xDADA0000`（`+0x100`–`+0x103`）**；`MAILBOX` 是**最后提交字**，其之前的全部写入须先对 power 可见。power 只比较完整 8 B 值，不因某一半先到而放核。**同一会话可多次放核**（FPGA 形态，`§5.5`）：一例结果落定后，宿主把 `MAILBOX` 清为全零（**`MAILBOX` 撤销**）→ 写下一例 payload → `VERSION = 1` → 低半 → 高半（重写）即再次放核；power 每次放核后须先观察到撤销（`MAILBOX` 非 magic）才接受下一次放核。
- **`EXIT_BLOCK`（`+0x0030`，16 B）**：semihosting `SYS_EXIT`/`SYS_EXIT_EXTENDED` 的参数块——`+0x30` = 原因码（常规退出 `0x20026` = `ADP_Stopped_ApplicationExit`）、`+0x38` = 退出码；由应用 `crt` 在 `trap` 前写入，宿主在结果落定后读回。`+0x30` 是**有效性提交字**：非 0 即整块有效，全零（复位值）表示未写；宿主在每次重新放核前须清为全零（`§5.5`）。块末 `+0x40`。
- **`tohost`（`+0x0110`，8 B）/ `fromhost`（`+0x0118`，8 B）/ 参数块（`+0x0140`–`+0x017F`，8 × 64 位）**：semihosting-over-tohost 结果通道；命令字位段、参数块字段与请求/完成流程见 `§6.4`。三者复位初值均为全零，`fromhost == 0` 表示无完成。
- **保留区（`+0x0008`–`+0x002F`、`+0x0040`–`+0x00FF`、`+0x0108`–`+0x010F`、`+0x0120`–`+0x013F`、`+0x0180`–`+0x07FF`）**：全零，不承载数据；原 `MAILBOX` 所在的 `+0x0020`–`+0x002F` 自本版起只作保留，其内容不参与放核判据。
- **`DUMP_BASE`（`+0x0800`，`DUMP_SIZE = 0x800`）**：寄存器现场转储区，按 `pt_regs` 的四组顺序与组内编号存放，每项 8 B：

| 区段 | 区内偏移 | 内容 |
|------|----------|------|
| `rd` | `+0x000`（绝对 `+0x0800`） | `rd[0]`–`rd[63]`，`rd0` = status |
| `rb` | `+0x200`（绝对 `+0x0A00`） | `rb[0]`–`rb[63]`，`rb0` = ip |
| `ra` | `+0x400`（绝对 `+0x0C00`） | `ra[0]`–`ra[63]` |
| `rf` | `+0x600`（绝对 `+0x0E00`） | `rf[0]`–`rf[63]` |

  四段合计 `4 × 64 × 8 = 0x800`，故 `DUMP_BASE + 0x800 = +0x1000` = `SIGNATURE` 起始。写入方与写入时机属实现/测试框架，本册只固定区域、大小与组序。

- **`SIGNATURE`（`+0x1000`，0x800）**：测试签名区——测试程序按固定格式写入签名记录，宿主读回用于跨平台逐字节比对；记录格式属测试资产，本册只固定地址与容量。`SIGNATURE + 0x800 = +0x1800`，其后至 `ENTRY` 为保留区（仅 `Kaiwu-Tiny` 主 SRAM；`Kaiwu-Vast` 的 `hmon` SRAM 在同偏移有 `§1.1` 布局表登记的 Vast FPGA semihost 内部邮箱）。
- **`guard_lo`（`+0x38000`，4 KiB）**：**保留区**，软件不得读写/取指；主 SRAM 连续、不做地址解码，访问/取指按普通 SRAM 行为（正常落入 SRAM，不报异常），硬件不提供栈下溢保护。栈区与 `MemRAS` 之间**不设 `guard_hi`**。
- **`STACK`（`+0x39000`，24 KiB）**：应用栈，向下增长；`SP = MAIN_SRAM_BASE + 0x3F000`（栈区上界，由 `crt` 在入口设置）。栈区下界 `+0x39000` 紧邻 `guard_lo`。
- **`MemRAS`（`+0x3F000`，4 KiB）**：返回地址栈的存储溢出区（`SimRISC-00 §2.4`），4 KiB = 512 个 8 B 条目；`ra0` 的 `MRPTR` = `MAIN_SRAM_BASE + 0x40000`（区上界，条目向下占用，首个溢出条目落在 `+0x3FFF8`）。`MRPTR` 初值为 0 表示未启用 MemRAS，由 `crt`/测试框架按需置位。
- **`ENTRY` / raw 基址 / image window（`+0x2000`，`0x3_2000`）**：应用入口与镜像窗口——`kernel_base = MAIN_SRAM_BASE + 0x2000`、`kernel_reserved = 0`、`image_window = 0x3_2000`（200 KiB），窗口覆盖 `+0x2000`–`+0x33FFF`；raw 与 ELF 入口统一为 `+0x2000`。窗口之外的 SRAM 中，`+0x34000`–`+0x37FFF` 为**堆区**（16 KiB，堆上界 `__heap_end = 0x38000`，与 freestanding 链接脚本一致），`+0x38000`–`+0x38FFF` 为 `guard_lo` 保留区（4 KiB）；超过 200 KiB 的镜像由装载器**显式拒绝**（报错退出，不截断、不静默继续）。
- **放核握手（`VERSION` + `MAILBOX`）**：宿主 loader 先写 payload（应用镜像、头区等全部装载内容），再写 `VERSION = 1`，最后写 `MAILBOX` 两半（先低半 `0x0000ADAD`、后高半 `0xDADA0000`）；`MAILBOX` 写完即「提交」。power 在复制 hmon 与跳转应用前必须**同时**读到 `VERSION == 1` **且** `MAILBOX == 0xDADA_0000_0000_ADAD` 才放核；任一不满足即停在检查循环，**无限等待**——不设超时、不写 park 标记、不放核、不进入 hmon/应用、不静默继续。Tiny 无异步中断、TSI 无中断线，等待只能是轮询。[spec-decision] 握手**可重复**（re-arm）：FPGA 形态下一例结束、runtime 返回本循环后（`§5.5`），power 须**先观察到 `MAILBOX` 已撤销**（非 magic 值，如全零），才把其后重写的 magic 当作下一次提交；不得凭上一例遗留的 magic 立即重放同一例。
- **宿主访存通道（TSI）的地址过滤**：`Kaiwu-Tiny` 下宿主经 TSI 只允许读写 `cfx_power` 的 SRAM 区间 `0xffff_ff00_0000`–`0xffff_ff03_ffff`（含头区 / `DUMP` / `SIGNATURE` / `ENTRY` / 栈 / `MemRAS`）；对 BootROM（`0xffff_ffff_0000`–`0xffff_ffff_1fff`）、hmon SRAM（`0x0fff_0000_0000`–`0x0fff_0000_1fff`）及其它 cfx 内部空间的读写一律**拒绝**——显式失败（宿主侧报错退出，不静默丢弃写入），宿主不得改固件、不得预置 hmon。[spec-decision]

### 6.3 `Kaiwu-Vast` 内核装载与启动 ABI

本节冻结 **K0 内核在 `Kaiwu-Vast` 上如何被装载、进入内核时看到什么**，即该 profile 的**启动 ABI**：地址术语、启动模型、装载路径与校验规则、内存窗口分区、固定 boot info 结构、进入时状态。装载的**执行**（宿主写内存与 boot info、装 initramfs、把 `rb16`/`rb17` 交给 smon）属实现层，不在本节。[spec-decision]（用户 2026-11-13 确认：按提案冻结）

**地址术语（本节硬约定）**：ABI 中的地址**一律是 VA**——48 位核内地址里分区键 `addr[47:42] = 0` 的内存窗口（`§1`），即 **`addr[41:0]`**（42 位有效）。**PA 只出现在三处**：页表项、`PTBR`（= `PPN << 16`，指出首张页表根的 PA）、宿主 loader 把数据写进内存的那一刻（写到该 VA 映射到的 PA）。入口地址、`rb16`/`rb17`、boot info 的地址字段、`kernel_base`、内核镜像区、initramfs 区与栈指针都按 **VA** 记。[spec-decision]（用户 2026-11-13 裁定：VA 为 ABI 地址）

**内核窗口偏置（本节硬约定）**：内核 VA 窗口内 `VA = PA + 2 TiB`（固定偏置）——内核空间**不从 0 开始**，用户空间独占低端 `[0, 2 TiB)`；`PTBR` 与页表项仍按 PA 记。[spec-decision]（用户 2026-11-13 裁定：内核空间 `[2 TiB, 3 TiB)`、四项冻结地址整体 +2 TiB）

**启动模型（预建页表 + VA 入口）**：进入内核**之前**页表已**预建**——smon 预建首张页表并开启 PTW（`PTBR` 指向该表、`ptw_enable = 1`），映射 `VA [0x0200_0000_0000, 0x0200_2000_0000) → PA [0, 0x2000_0000)`（覆盖内核窗口基址起的前 512 MiB，含本节所需的全部固定分区）；随后以 `rb16` 的 VA 入口进入内核。页表格式与地址转换按 `DADAO-12 §2.2`。页表**只由启动固件 `smon` 建立**（`§6`：`power → hmon → smon` 交接中建立首张页表并开启 PTW）；**宿主 loader 只把镜像装到对应 PA，不代写页表页**。**不存在**「先关 MMU 跑一段再开」的中间态。[spec-decision]（用户 2026-11-13 裁定：预建页表 + VA 入口）

**硬约束（为何必须 PTW 已开）**：DADAO 在 `ptw_enable = 0` 时对内存窗口（`addr[47:42] = 0`）的取指/访存**直接报 `CFXMEM`**（`§1.2`）——内核不可能在 MMU 关的状态下从 RAM 取指或访存。因此进入内核时 `ptw_enable` 必须为 `1`。[spec-decision]

`Kaiwu-Tiny` 不适用本节（其装载规则与主 SRAM 布局见 `§6.2`/`§6.2.1`）。本节与 `§1.1`/`§2`/`§6` 的既有 profile 几何与启动链条款**并存**（`§6` 的 Vast 首张页表按本节的 `+2 TiB` 偏置同步，不改变「`smon` 建表、`PTBR = 0`」归属），其它语义不变。

#### 6.3.1 内存窗口分区

Vast 的内存窗口为 `VA [0, 4 TiB)`（`addr[47:42] = 0`、`VA = addr[41:0]`，见 `§1`），按用途划分为：**用户 VA 空间 `[0, 2 TiB)`**、**内核 VA 窗口 `[2 TiB, 3 TiB)`** = `[0x0200_0000_0000, 0x0300_0000_0000)`；`[3 TiB, 4 TiB)` 本节不定义。内核窗口内 `VA = PA + 2 TiB`。内核装载与运行期占用窗口内四段**固定 VA 分区**（页表页 / boot info 页 / 内核镜像区 / initramfs 区），其余归内核页分配器。[spec-decision]（用户 2026-11-13 裁定）

| 区间（VA） | 大小 | 用途 |
|------|------|------|
| `[0x0200_0000_0000, 0x0200_0001_0000)` | 64 KiB | 首张页表页（`PTBR = 0`（PA）；由固件在移交前建立，见 `§6`） |
| `[0x0200_0001_0000, 0x0200_0002_0000)` | 64 KiB | boot info 页（固定 VA `0x0200_0001_0000`；其余字节为 0） |
| `[0x0200_0010_0000, 0x0200_0400_0000)` | 63 MiB | 内核镜像区（`kernel_base = 0x0200_0010_0000`，VA） |
| `[0x0200_0400_0000, 0x0200_0800_0000)` | 64 MiB | initramfs 区（实际大小 = `initramfs_size`；合理性上限 64 MiB，VA；PA 起点 `0x400_0000`） |
| 其余 | — | 内核 VA 窗口内其余区间归内核页分配器 |

- 首张页表页与 boot info 页合占窗口内的**启动保留区** `[0x0200_0000_0000, 0x0200_0002_0000)`（PA 侧为 `[0, 0x0002_0000)`）；建立页表时**不得**覆盖 boot info 页（`§6`）。[spec-decision]
- 启动保留区 `[0x0200_0000_0000, 0x0200_0002_0000)` 与 initramfs 区在内核接管后**须保留**，不得被页分配器回收或复用。通用 initrd 解包后的 `free_initrd_mem()` 释放**不适用**于本机：内核须以 memblock 预留（或等价方式）将该区标记为保留，使页分配器不回收。[spec-decision]

#### 6.3.2 内核装载

内核镜像有 **ELF** 与 **raw（loadmem）** 两条装载路径，**语义等价**：同一份内核源码经两条路径装载后，进入状态（`§6.3.4`）相同。[spec-decision]

**地址与装载（两条路径共用）**：ELF 的 `p_vaddr` 与 raw 镜像基址都是 **VA**；loader 把每段写到该 VA 在首张页表里映射到的 **PA**（不读 `p_paddr`）。内核窗口内 `VA = PA + 2 TiB`（故目标 PA = `p_vaddr - 2 TiB`），两者是不同术语，实现不得混用。[spec-decision]

**ELF 路径**（7 条校验；任一不符 ⇒ 装载失败，见本节末「失败语义」）：

- **`ELF-FORMAT`**：`ELFCLASS64`、大端（`EI_DATA = 2`）、`e_machine = 0x0DA0`、`ET_EXEC`；`e_flags` 版本字段 = 1（按 `contract-elf` `§1.3`）。[spec-decision]
- **`ELF-PT-LOAD`**：只装载 `PT_LOAD` 段，其它类型的程序头段不装入。[spec-decision]
- **`ELF-VA-TO-PA`**：每段按 `p_vaddr` 的映射写入对应 PA（`VA = PA + 2 TiB` ⇒ 目标 PA = `p_vaddr - 2 TiB`）；`p_paddr` 不作为装载地址。[spec-decision]
- **`ELF-ALIGN`**：每段 `p_vaddr % 0x10000 == 0` 且 `p_align >= 0x10000`（64 KiB 页对齐）。[DADAO-12 §2.2 虚实地址转换]
- **`ELF-RANGE`**：每段 `[p_vaddr, p_vaddr + p_memsz)` 落在内核镜像区的 VA 范围 `[0x0200_0010_0000, 0x0200_0400_0000)` 内。[spec-decision]
- **`ELF-NO-OVERLAP`**：任何段不得与启动保留区 VA `[0x0200_0000_0000, 0x0200_0002_0000)`、BootROM 或 hmon SRAM 的映射区间重叠。[spec-decision]
- **`ELF-ENTRY`**：`e_entry == 0x0200_0010_0000`（VA，= `kernel_base`）。[spec-decision]

`p_filesz` 字节取自文件，`p_memsz - p_filesz` 由 loader **零填充**（`.bss`）。[contract-elf 6.1.2 节]

**raw（loadmem）路径**（扁平镜像，4 条规则）：

- **`RAW-BASE`**：整体装入 VA `0x0200_0010_0000`（= `kernel_base`）。[spec-decision]
- **`RAW-ENTRY`**：镜像首字节即入口指令（VA 入口 `0x0200_0010_0000`），loader 不解析 ELF 头。[spec-decision]
- **`RAW-LENGTH`**：镜像长度 ≤ 63 MiB（内核镜像区容量）。[spec-decision]
- **`RAW-BSS`**：扁平镜像**不含** `.bss`；内核 `head.S` 须在进入 C 代码前自行把 `__bss_start..__bss_stop` 清零，行为与 ELF 路径的 loader 零填充等价。[spec-decision]

**initramfs**（3 条规则）：

- **`INITRAMFS-FORMAT`**：`cpio`「newc」格式。[spec-decision]
- **`INITRAMFS-BASE`**：装入 VA `0x0200_0400_0000`（= `initramfs_base`；PA 起点 = `0x400_0000`，VA = PA + 2 TiB）。[spec-decision]
- **`INITRAMFS-LIMIT`**：尺寸不作硬性语义；实现如需合理性上限取 64 MiB；实际字节数写入 boot info 的 `initramfs_size`（`0` ⇒ 无 initramfs）。[spec-decision]

**失败语义**（host/loader 层，不是 guest fault）：

- **`FAIL-HOST`**：任一校验失败（格式/端序/机器号/`ET_EXEC`、`e_entry` 不符、段越界或重叠、`p_vaddr` 未按页对齐、对齐不足、initramfs 超过 64 MiB 合理性上限、boot info 无法写入）⇒ loader **非零退出**；不得静默降级、截断或改址装载。[spec-decision]
- **`FAIL-KERNEL`**：boot info 的 `magic`/`version`/`size` 任一不符 ⇒ 内核 `head.S` **显式失败**（semihosting `SYS_EXIT` + 固定失败码；码值属实现，本册不规定），不得猜测或继续（停机协议见 `§5.5`）。[spec-decision]

#### 6.3.3 固定 boot info 结构

boot info 位于内核 VA 窗口的 **VA** `0x0200_0001_0000`（PA 侧 = VA − 2 TiB），总长 `size = 0x60` 字节；全部多字节字段**大端**，8 字节字段自然对齐；页内偏移 `0x60` 之后至该页末（页内偏移 `0x1_0000`）为 0。表中地址字段均为 **VA**，唯一例外是 `ptbr`——它是首张页表根的 **PA**（`PPN << 16`，K0 为 `0`）。[spec-decision]

| 偏移 | 宽度 | 字段 | 值 | 语义 |
|------|------|------|----|------|
| `0x00` | 4 | `magic` | `0x4442_494E` | ASCII `DBIN` |
| `0x04` | 2 | `version` | `1` | 内核只接受 `1`；不匹配须显式失败 |
| `0x06` | 2 | `size` | `0x0060` | 总字节数；更大 ⇒ 忽略尾部未知字段 |
| `0x08` | 8 | `ram_base` | `0x0200_0000_0000` | 内存窗口基址（VA；内核窗口起点） |
| `0x10` | 8 | `ram_size` | `0x4000_0000` | 内存窗口大小（1 GiB） |
| `0x18` | 8 | `kernel_base` | `0x0200_0010_0000` | = `e_entry` / raw 首字节地址（VA） |
| `0x20` | 8 | `kernel_size` | 运行期 | 装载镜像字节数：ELF = `max(p_vaddr + p_memsz) - kernel_base`；raw = 文件字节数 |
| `0x28` | 8 | `initramfs_base` | `0x0200_0400_0000` | initramfs 装入地址（VA） |
| `0x30` | 8 | `initramfs_size` | 运行期 | 实际字节数（`0` ⇒ 无 initramfs） |
| `0x38` | 8 | `cmdline_base` | `0` | K0 无命令行，保留字段（VA） |
| `0x40` | 8 | `cmdline_size` | `0` | K0 无命令行，保留字段 |
| `0x48` | 8 | `ptbr` | `0` | 首张页表根 PA（`PPN << 16`；低 16 位为 0） |
| `0x50` | 4 | `page_size_log2` | `16` | 64 KiB 页（`2^16` 字节） |
| `0x54` | 4 | `hart_id` | `0` | K0 单核 |
| `0x58` | 8 | `flags` | `0x1` | `bit0 = 1`：semihosting 控制台可用；其余位 0，内核须忽略未知位 |

- **写入方与保护**：boot info 由**宿主 loader** 在移交前写入；`power`/`hmon`/`smon` **只读**、不得改写，建立页表时不得覆盖 boot info 页。[spec-decision]
- `kernel_size` 只覆盖装载镜像；内核自身用链接符号 `_end` 保留含 `.bss` 的完整占用。[spec-decision]

#### 6.3.4 进入时状态

进入状态指**内核第一条指令处**的状态（`IP` = 入口 VA `0x0200_0010_0000`）。[spec-decision]

| 项 | 值 |
|----|----|
| 运行模式 | `supv` |
| PTW | 开启（预建页表，`PTBR = 0`（PA），`ptw_enable = 1`，64 KiB 页，`VA [0x0200_0000_0000, 0x0200_2000_0000) → PA [0, 0x2000_0000)`，`VA = PA + 2 TiB`） |
| `rb17` | `0x0200_0001_0000`（boot info VA） |
| `rb16` | `0x0200_0010_0000`（入口 VA） |
| `rb1`（SP） | 未定义（内核自建 early stack，栈为 VA） |
| `rb3`（rbtp） | `0` |
| `rd15` 与其它通用寄存器 | 未定义 |
| 异步中断 | 全部屏蔽 |
| hart | 仅 `hart_id = 0` 在线；其它 hart 状态未定义（K0 不启动、不得依赖） |
| cache / LLC | 不引入、不假设一致性 |

- 启动链沿用 `§2`/`§6` 的 `power → hmon → smon`：smon 建立首张页表并开启 PTW 后，按 `DADAO-23` 的移交流程 `escape cfx_smon` 进入内核的 VA 入口（先把 `cfx_smon_excp_escape_ip` 写为 `rb16`）。[DADAO-23 §3 启动与引导移交约定]
- `rb17` 与 `DADAO-23` 的「设备树地址」**同位**，但本机**不引入 DTB**：`rb17` 承载 boot info 的 VA，内核**不得按 DTB 解析**。[DADAO-23 §3 启动与引导移交约定][spec-decision]
- `rb1`（SP）未定义 ⇒ 内核 `head.S` 须在任何栈使用前自建 early stack（栈指针按 VA）；`rd15` 与其它通用寄存器不得依赖。[spec-decision]
- **其它 hart**：K0 只有 `hart_id = 0` 在线，其余 hart 的状态**未定义**（实现可保持停止或不复位）；内核不得等待、唤醒或依赖它们，SMP 启动与停核协议不在本册。[spec-decision]

#### 6.3.5 不定义范围

本节**不定义**：cache/LLC、设备树（DTB）、UART、多核启动与 SMP 停核协议、MMU 关运行（`ptw_enable = 0` 时内核无法从 RAM 取指/访存，见本节开头）、用户 VA 空间 `[0, 2 TiB)` 的布局与用户态映射、`[3 TiB, 4 TiB)` 的用途、内核窗口内固定分区之外（`+512 MiB` 以上）的映射扩展；这些本节不引入。[spec-decision]

- **TLB**：TLB 的匹配键、命中检查、填充条件、A/D 维护与失效接口**不在本节定义**，按 `DADAO-12 §2.2.1–§2.2.6`、`§4.5` 与 `§3.1` 执行；内核无需在本节的启动 ABI 之外另立 TLB 契约。[DADAO-12 §2.2.5 操作系统页管理][DADAO-12 §4.5 cfx_ptw - page table walker][spec-decision]

### 6.4 tohost/fromhost 结果通道与参数块协议（两 profile 共用）

`Kaiwu-Tiny` 的主 SRAM 与 `Kaiwu-Vast` 的 `smon`/`hmon` 两个 mode SRAM、内存窗口顶部的 `umon` 保留区**各有一份**同偏移的结果通道（`§1.1`）：`tohost@0x0110`、`fromhost@0x0118`、参数块 `0x0140`–`0x017F`（8 × 64 位）。各份互不共享、互不映射；使用哪一份由当前运行模式落在哪个 SRAM（U 态为 umon 保留区）决定。偏移相对各自基址：Tiny `0xffff_ff00_0000`；Vast `smon` `0x0bff_0000_0000`、`hmon` `0x0fff_0000_0000`、umon 保留区 `0x03ff_0000_0000`（VA）。

**命令字（64 位，大端）**

| 位段 | 字段 | 规定 |
|------|------|------|
| `[63:56]` | `device` | 设备号；**`device = 0xFF`** 为 semihosting（本版唯一实现），其它值保留、本版不定义 |
| `[55:48]` | `cmd` | 命令号；**`cmd = 0`** 为请求（本版唯一），其它值保留、本版不定义 |
| `[47:0]` | `payload` | 请求时 = **参数块地址**：指向 `+0x0140` 起参数块的 **SRAM 绝对地址**（Tiny 为主 SRAM 地址，Vast 为对应 mode SRAM 地址；U 态为 umon 保留区的 VA），不经页表翻译 |

- **参数块**：word0（`+0x0140`）= semihosting 服务号（`SYS_OPEN`…`SYS_EXIT`，号值与语义见 `§5.3`）；word1–word7（`+0x0148`–`+0x0178`）= 该服务的参数，顺序同 `§5.3` 各服务条目的「参数块〔…〕」。参数块字段均为 64 位、大端、8 字节对齐。
- **请求与完成（宿主轮询）**：guest 填参数块 → 写 `tohost`（`device = 0xFF`、`cmd = 0`、`payload` = 参数块地址）→ 轮询 `fromhost != 0` 判完成；宿主轮询 `tohost != 0` → 执行服务 → 把返回值写回参数块 word0（`+0x0140`）→ 清 `tohost = 0` → 写 `fromhost`：**原样回显** `device`/`cmd`，`payload = 1`。guest 轮询 `fromhost != 0` 判完成。`fromhost` 只表示「该请求已完成」，不携带服务返回值。
- **返回值**：服务返回值写参数块 word0（`+0x0140`），不另设返回寄存器。
- **退出**：`SYS_EXIT(0x18)` / `SYS_EXIT_EXTENDED(0x20)` 仍由应用写 `EXIT_BLOCK`（`+0x0030`）后**按交付形态收尾**：直答形态（Vast/模拟器）停机（`§5.5`）；Tiny 形态在结果落定后允许**返回放核轮询**（`§5.5`/`§6.2.1`），由宿主**撤销/重写 `MAILBOX`** 触发下一例。tohost 通道只承载请求与完成，**不使用** payload 最低位携带退出标志的 HTIF 快捷退出码。
- **与 trap 通道的关系**：直答交付形态（Vast/模拟器）的 `trap cfx_hmon, 0x3FF00` 由实现层直接应答（`§5.4`）；Tiny 交付形态（仿真与 FPGA 相同）由 `cfx_hmon` 转发到本节的 tohost/fromhost 通道（`§5.1`「hmon 转发四步」），沿用同一命令字与参数块协议、不新增宿主接口。各形态对 guest 的 ABI 相同；同一请求不得双发。
- **单请求在途**：同一 SRAM 同一时刻至多一个未完成请求；guest 在 `fromhost != 0` 之前不得改写 `tohost` 或参数块。`tohost`/`fromhost`/参数块初值全零，`fromhost == 0` 表示无完成。
- **与测试结果通道并存**：`EXIT_BLOCK` 与 `SIGNATURE`（`§6.2.1`）语义不变；tohost/fromhost 只服务 semihosting（及将来的同类宿主接口），测试结果仍可走 EXIT/signature。

---

## 7. 退出

- v5 测试机的程序停机协议为 semihosting **`SYS_EXIT`/`SYS_EXIT_EXTENDED`**（见 `§5.5`），**取代** exit port。
- **Tiny 形态的 `SYS_EXIT` 可返回放核轮询**（`§5.5`）：结果（`EXIT_BLOCK`/签名/控制台）落定后返回 `§6.2.1` 的放核等待，宿主撤销/重写 `MAILBOX` 触发下一例；直答形态（Vast/模拟器）仍按原停机语义（实现层应答、宿主结束该例）。
- exit-port MMIO 设备已在 C1 step2 **随旧 RAM 段一并删除**。

### 7.1 退出码（测试机约定）

- **本节只定编码**：约束退出码的**分段、位域与语义映射**；退出码的**产生方**（异常 handler、宿主 loader、运行时或其它组件）属**实现设计**，本册不规定、也不据此限定实现结构。
- **完整退出码表（测试机约定）**：`$?` 单值区分 guest pass/fail 与机器 fault；机器 fault 按编码分「其它 cfx」与「monitor」两段（段名只描述编码范围）。

| 范围 | 段 | 位域 | 含义 |
|------|----|------|------|
| `0x00` | guest | — | PASS |
| `0x01`–`0x7F` | guest | — | FAIL，值 = 失败点序号 1–127 |
| `0x80`–`0xBF` | 其它 cfx | `bit7=1, bit6=0, bit5:0=cfxHA` | 目标/当前 cfx 的同步异常退出码 |
| `0xC0`–`0xFF` | monitor | `bit7=1, bit6=1, bit5:4=运行模式, bit3:0=异常位索引` | 当前运行模式 monitor 的同步异常退出码 |

- **guest 段编码**：PASS 只有 `0x00` 一个值；FAIL 取 `0x01`–`0x7F`，值即**失败点序号**（1–127）——一个测试镜像内最多 127 个检查点，哪个检查点失败就报它的号。
- **monitor 段编码**：`bit5:4` 为运行模式——`user`=`00`、`jail`=`01`、`supv`=`10`、`hypv`=`11`；当前运行模式对应 monitor：`user→cfx0`（`umon`）、`jail→cfx1`（`jmon`）、`supv→cfx2`（`smon`）、`hypv→cfx3`（`hmon`）（本机两 profile 均不启用 `jail`，且 Vast 不实现 `cfx1` ⇒ `jail→cfx1` 不可达，见 `§3`）。[DADAO-12 §5.2 异常进入流程]
- **monitor 段异常位索引（11 项）**：`bit3:0` 取 DADAO 异常位索引，逐项如下；每行使用 `0xC0`–`0xFF` 的 monitor 范围。

| 位索引 | 范围 | 位域 | 含义 |
|--------|------|------|------|
| 0 | `0xC0`–`0xFF` | `bit3:0=0` | `CFXTRAP` |
| 1 | `0xC0`–`0xFF` | `bit3:0=1` | `CFXMEM` |
| 2 | `0xC0`–`0xFF` | `bit3:0=2` | `CFXREG` |
| 3 | `0xC0`–`0xFF` | `bit3:0=3` | `CFXESC` |
| 7 | `0xC0`–`0xFF` | `bit3:0=7` | `CFXPERM` |
| 8 | `0xC0`–`0xFF` | `bit3:0=8` | `ILLI` |
| 9 | `0xC0`–`0xFF` | `bit3:0=9` | `UNDI` |
| 10 | `0xC0`–`0xFF` | `bit3:0=10` | `RASOF` |
| 11 | `0xC0`–`0xFF` | `bit3:0=11` | `RASUF` |
| 12 | `0xC0`–`0xFF` | `bit3:0=12` | `MALIGN` |
| 13 | `0xC0`–`0xFF` | `bit3:0=13` | `IALIGN` |

- **`CFXTRAP`/`CFXESC` 的编码选择**：退出码表示 `CFXTRAP`（位索引 0）或 `CFXESC`（位索引 3）时，按「其它 cfx」段编码（`0x80`–`0xBF`，`bit7=1`、`bit6=0`、`bit5:0` = 对应 cfx 的 cfxHA），**不**按 monitor 段编码；monitor 表中的 0/3 仅保留位索引定义。
- **语义映射**：`bit5:4` 取运行模式编码、`bit3:0` 取 DADAO 异常位索引（见上表），二者组合即该退出码所指的「运行模式 + 异常原因」；异常原因与运行模式的归属由异常路由（`§1.2`/`§4.4`、`DADAO-12 §5.2`）定义，本节只约束编码。
- **`Kaiwu-Tiny` 的编码范围**：运行模式恒 `hypv` ⇒ monitor 段取 `bit5:4 = 11`（`0xF0`–`0xFF`）。
- **适用范围（PTW 故障）**：本节的 monitor 段退出码按 `bit3:0` 取**低位** cause 索引；PTW 故障为 `PTWFAULT`（`1<<15`，低位索引 `0xF`），细节见 `DADAO-12 §4.5`。`Kaiwu-Vast` 的 PTW 故障测试**直接读** `cfx_<mode>_excp_cause_id` 判因，不沿用本节的 `0xF0 | bit3:0` 形态；`Kaiwu-Tiny` 无 PTW，不受影响。[DADAO-12 §3.5 cg4 - 同步异常现场寄存器][DADAO-12 §4.5 cfx_ptw - page table walker][DADAO-12 §5.2 异常进入流程]
- **编码冻结、不得重排**：退出码分段与 monitor/其它 cfx 位域**自本版起**一经生效**不得重排**；monitor 位索引沿用 DADAO 异常位索引，新增原因不得改变既有索引。[DADAO-12 §5.2 异常进入流程]

---

## 附录：版本与变更记录

> **发布动作**：把顶部 `-rc` 段去 `-rc` 并补发布日期，再于其上方新开空 `-rc` 段。

### 0.4.11（未发布）

- **上电复位状态补全（内容改，版本仍 0.4.11）**：内存映射与复位章新增上电复位状态，逐项规定 RD（`rd0` 恒 0、`rd1`–`rd63` = 0）、RB（`rb0` = `0xffff_ffff_0000`、`rb1`–`rb63` = 0）、RA（`ra0`–`ra63` = 0，`RACNT = 0`、`MRPTR = 0`）与 RF（`rf0` = `0x7FF8_0000_7FC0_0000`、`rf1`–`rf63` = 0）的复位值；`rf0` 的只读 canonical qNaN 位固定、SBZ 与可写位清零。两 profile 相同。
- **PTW 异常描述去重（内容改，版本仍 0.4.11）**：凡引用 PTW 故障处收为对 `DADAO-12` 的简短引用，删除重复位号、长括号、告诫与否定式长句；行为与测试机约定不变。
- **`Kaiwu-Vast` FPGA semihost 内部邮箱登记入布局表（内容改，版本仍 0.4.11）**：`Kaiwu-Vast` 64 KiB mode SRAM 布局表将 `hmon` SRAM `0x1800`–`0x1827` 登记为 **Vast FPGA semihost 内部邮箱**（5 个 64 位大端内部握手字：`REQ`/`OP`/`ARG`/`RESULT`/`ACK`），并明确仅 `hmon` SRAM 使用、限于实现层握手，guest 不可见、guest ABI 不变；`smon` SRAM 与 `umon` 保留区的 `0x1800`–`0x1FFF` 保持保留（全零），`hmon` SRAM 的其余 `0x1828`–`0x1FFF` 亦保留（全零）。用户 2026-12-18 裁定：接受实现现状并补规范，版本号不升。

- **`Kaiwu-Vast` 实现范围补 `cfx33`（`blk`）（内容改，版本仍 0.4.11）**：「测试机 cfx 实现范围」的 Vast 条目补 `cfx33`（`blk`）的 `cg8` 几何、`cg15` 命令与自带 DMA、`cg16` 中断面（`INFO`/`READ`/`WRITE`/`FLUSH`），并明确其**无核内 SRAM 窗口**——`cg6` 16 块全 `exists=0`、数据只经 DMA；`cg6` 一节的「无核内空间」口径同步补 `cfx33`。与上游块设备专有节及契约投影一致；版本号不变。

- **`Kaiwu-Vast` 实现范围移除 `cfx1`（`jmon`）（内容改，版本仍 0.4.11）**：「测试机 cfx 实现范围」的 Vast 条目由 `cfx0/1/2/3/63` 改为 `cfx0/2/3/63`，并明确**不实现 `cfx1`（`jmon`）**（用户 2026-11-29 裁定）——`jail` 两 profile 均不启用，`jail` 目标无 monitor ⇒ `CFXESC`，`cfx1` 的寄存器访问与 `cfx2rd`/`cfx2rc` ⇒ `CFXREG`；「monitor 段编码」的 `jail→cfx1` 行注记不可达。与 QEMU/RTL/`tests/data/cfx` 矩阵的 `cfx1 = not-applicable` 一致；版本号不变。

- **BootROM 镜像删除镜像段表、改构建期段常量（内容改，版本仍 0.4.11）**：`Kaiwu-Tiny` 与 `Kaiwu-Vast` 的 BootROM 镜像改为 **flat 段按 8 字节对齐顺序拼接**——Tiny = `power` + `hmon`，Vast = `power` + `hmon` + `smon`；各段由 `objcopy` 等工具从链接产物导出，段偏移与段大小由构建器计算并以 `--defsym` / 常量头写入加载代码，运行期不解析任何表或镜像头。删除原镜像段表整节、Tiny 布局中的表项与保留尾、以及 Vast 布局的表/载荷偏移表述；新增两 profile 共用的段拼接契约与构建期容量断言。hmon SRAM 内部分区、`power → hmon` 移交与放核握手语义不变。用户 2026-12-09 裁定。

- **semihosting 交付机制对齐「Tiny 单形态」（内容改，版本仍 0.4.11）**：用户 2026-12-05 裁定「chipyard DPI 短路只是过渡」之后，**Kaiwu-Tiny 的仿真与 FPGA 走同一条路径**（`trap` → hmon → `tohost`/`fromhost`，`semiHostShortCircuit` 已删除），不再有「仿真译码短路」形态；**Vast**（hmon 无 tohost 转发器）与 **QEMU/gem5**（模拟器不跑 BootROM）为**直答**形态。「4.1 判定表」与「5 semihosting」「5.1 判定」「5.4 返回」「5.5 停机」「6.4 结果通道」各节分别改写；guest ABI 不变。**版本号不动**（用户 2026-12-07「不必动版本号」）。

- **`image_window` 放大到 200 KiB（内容改，版本仍 0.4.11）**：`Kaiwu-Tiny` 的镜像窗口由 `0x2_0000`（128 KiB）放大为 **`0x3_2000`（200 KiB）**，覆盖 `+0x2000`–`+0x33FFF`；取值依据是 7 例 picolibc 镜像 145–197 KB，最大 197,440 B（`0x30340`），200 KiB 尚余 7.2 KiB。窗口之后的 `+0x34000`–`+0x37FFF`（16 KiB）定为**堆区**，堆上界 `__heap_end = 0x38000`；`+0x38000`–`+0x38FFF` 为 `guard_lo` 保留区（4 KiB）。超过 200 KiB 的镜像由装载器显式拒绝。地址表与主 SRAM 布局的相关表述一并更新；版本号不变（用户 2026-12-05 裁定）。

- **`guard_lo` 改为保留区、不做地址解码（内容改，版本仍 0.4.11）**：主 SRAM 是连续 256 KiB、无地址翻译，`guard_lo`（`+0x38000`，4 KiB）改为**保留区**——软件不得读写/取指；硬件不做地址解码，访问/取指按普通 SRAM 行为（正常落入 SRAM、不报异常），栈向下溢出的检测由软件承担。原文「访问该区间触发访存异常」的旧口径撤销，该区间与其前后 SRAM 行为一致。地址表与主 SRAM 布局的相关表述一并更新；版本号不变（用户 2026-12-05 裁定 ①）。

- **initramfs 装载口径修订（内容改，版本仍 0.4.11）**：initramfs 区 PA 起点定为 `0x400_0000`（VA `0x0200_0400_0000`，VA = PA + 2 TiB）；取消 32 MiB 硬性上限，实际大小以 `initramfs_size` 为准，实现如需合理性上限取 64 MiB（区末端 `0x0200_0800_0000`）；明确内核对 initramfs 区须保留——通用 initrd 解包后的 `free_initrd_mem()` 释放不适用于本机，须以 memblock 预留或等价方式标记保留，页分配器不得回收。

- **FPGA 形态 `SYS_EXIT` 可返回放核轮询（内容改，版本仍 0.4.11）**：semihosting 一节增两形态退出后行为——仿真形态停机语义不变（译码短路，不适用返回）；FPGA 形态在 `EXIT_BLOCK`（`+0x30`/`+0x38`）、`SIGNATURE` 与控制台输出落定后，允许 `cfx_hmon`/runtime **返回放核轮询**而非永久停机，顺序为「**结果先落定，再返回**」。宿主以「`EXIT_BLOCK` 有效（`+0x30` 原因码非 0）+ 退出请求已在 `tohost`/`fromhost` 应答」判完成，再执行 **`MAILBOX` 撤销**（清为全零）并重写以触发下一例；放核握手可重复，power 须先观察到撤销边沿。`EXIT_BLOCK` 有效性提交字与 `MAILBOX` 重放、握手可重复、退出按形态收尾、退出码等内容同步；版本号不变。
- **semihosting 未打开标准句柄 `1`/`2` 的写出 sink（内容改，版本仍 0.4.11）**：semihosting 一节明确**未打开的标准句柄 `1` → console（stdout sink，同 `SYS_WRITEC`/`SYS_WRITE0`）、未打开的标准句柄 `2` → 宿主 stderr**；已由 guest 打开的句柄仍以打开者为准、行为不变，`SYS_ISTTY` 的 isatty 语义不受影响。服务号值、其余服务与调用约定不变（用户 2026-12-04 裁定 B）。

- **`SYS_CLOSE` 标准句柄与 `SYS_ELAPSED` 时基口径（内容改）**：semihosting 一节明确关闭未打开的标准句柄 `1`/`2` 为 no-op（返回 `0`、句柄仍可写），已打开句柄正常关闭；`SYS_ELAPSED`/`SYS_TICKFREQ` 的 tick 由实现定义（QEMU 可返回宿主时钟，gem5/chipyard 返回仿真 tick），不得作性能/超时判据，测试按指令数/周期自检、不逐秒比对。服务号值、其余服务与调用约定不变。

- **semihosting 限定 `cfx_hmon` + 交付机制两形态（内容改，版本仍 0.4.11）**：semihosting 判定收紧为 **`cfxha == 3`（`cfx_hmon`）且 `immu18[17:8] == 0x3FF`**；其它 `cfxha` 落在 `0x3FF00–0x3FFFF` 不再是 semihosting，按一般 trap 处理（Tiny 上为未实现 cfx ⇒ `ILLI`）。新增「交付机制」：仿真保持译码短路（宿主应答者/DPI）；FPGA 正常执行 `trap` 进入 hmon 向量，由 `cfx_hmon` 按「hmon 转发四步」经 `tohost`/`fromhost` 与宿主通信（`rd16` 服务号、`rb16` 参数、`rd8` 结果、`escape` 回 `trap + 4`）。相关内容同步；旧口径「与 `cfxha` 无关」仅保留为历史对照。版本号不变（用户未认可升版）。

### 0.4.10（未发布，被 0.4.11 取代）

- **umon 64 KiB 措辞更正（内容改，语义不变）**：Vast 地址空间表删除 umon 64 KiB 的 SRAM 条目（它不属任何 cfx）；`0x03ff_0000_0000` 的 64 KiB 改记为**内存窗口顶部的 umon 保留区（VA，经 PTW）**，不再称 `cfx0` 的 SRAM——`cfx0` 没有 42 位内部空间，其 `cg6` 16 块全 `exists = 0`。「64 KiB mode SRAM 内部布局」与「三个 mode SRAM 各一份」、U 态测试落点、SRAM 块与结果通道表述同步改为「smon/hmon SRAM + umon 保留区（VA）」。

### 0.4.9（未发布，被 0.4.10 取代）

- **`SYS_ISTTY` 标准句柄改按底层 isatty（内容改）**：semihosting 一节明确已打开文件/设备返回真实 isatty（普通文件恒 `0`），未打开标准句柄 `0`/`1`/`2` 返回底层设备/宿主控制台的真实 isatty，不再硬编码 `1`；服务表其余条目与调用约定不变。

### 0.4.8（未发布，被 0.4.9 取代）

- **随 SEE 0.8.2 改用寄存器名并同步进入屏蔽口径（内容改）**：正文中受现场寄存器重排影响的引用一律改用寄存器名——`cfx_<monitor>_async_intr_mask`（原 `cg15 rc3` 掩码位置）、`cfx_<cfxname>_excp_escape_ip`（返回地址）、`cfx_<cfxname>_excp_escape_intr_mask`（恢复目标模式掩码）、`cfx_<cfxname>_excp_cause_ip`（异常指令地址）；不再用 `cgX rcY` 数字写法。同步「进入即屏蔽」：进入（同步异常、`trap`、异步）先保存前模式掩码，再把进入后模式 monitor 的 `cfx_<monitor>_async_intr_mask` 全置 1，软件保存现场后再按策略开源。**测试机地址/启动/退出语义不变**。

### 0.4.7（2026-11-29）

- **结果通道冻结与 `MAILBOX` 迁移（内容改，版本仍 0.4.7）**：`MAILBOX` 迁至 **`0x0100`**（magic 不变 `0xDADA_0000_0000_ADAD`；大端字节序列 `DA DA 00 00 00 00 AD AD`，高半 `0xDADA0000` 落 `+0x100`–`+0x103`、低半 `0x0000ADAD` 落 `+0x104`–`+0x107`；写序仍为 payload → `VERSION = 1` → 低半 → 高半）；原 `0x0020`–`0x002F` 改保留（全零）。主 SRAM 增 `tohost@0x0110`、`fromhost@0x0118` 与参数块 `0x0140`–`0x017F`（8 × 64 位），`0x0108`–`0x010F`、`0x0120`–`0x013F`、`0x0180`–`0x07FF` 保留全零。新增结果通道约定：命令字大端 `device[63:56]` / `cmd[55:48]` / `payload[47:0]`，`device = 0xFF`（semihosting）、`cmd = 0`（请求）、`payload` = 参数块 SRAM 绝对地址；参数块 word0 = 服务号、word1–7 = 参数；宿主轮询 `tohost != 0` → 执行 → 返回值写回 word0 → 清 `tohost` → 写 `fromhost`（原样回显 `device`/`cmd`、`payload = 1`）；退出仅走 `SYS_EXIT`/`SYS_EXIT_EXTENDED` 写 `EXIT_BLOCK`，不用 payload 低位退出标志。`Kaiwu-Vast` 的 `umon`/`smon`/`hmon` 三个 SRAM 各一份同偏移布局。相关内容同步；版本号不变。

- **`Kaiwu-Tiny` 放核握手冻结（内容改）**：`MAILBOX` magic 定为 `0xDADA_0000_0000_ADAD`（大端字节序列 `DA DA 00 00 00 00 AD AD`；高半 `0xDADA0000`、低半 `0x0000ADAD`，半字写序写反 / 半字小端写入 / 8 B 全反转均不匹配）；loader 写入顺序固定为 payload → `VERSION = 1` → `MAILBOX` 低半 `0x0000ADAD` → 高半 `0xDADA0000`，`MAILBOX` 为最后提交字；power 仅在 `VERSION == 1` 且 `MAILBOX == magic` 时放核，否则无限轮询（不设超时、不写 park 标记）；`VERSION` 宽度 8 B 转正。新增 TSI 地址过滤：Tiny 下宿主只可读写 `cfx_power` 的 SRAM（`0xffff_ff00_0000`–`0xffff_ff03_ffff`），BootROM、hmon SRAM 与其它 cfx 内部空间一律拒绝。相关内容同步；版本号不变（是否升版待定）。

- **随 SEE 现场寄存器与 PTW 编码重排（内容改，版本仍 0.4.7-rc）**：共有寄存器改为 cg4 = 同步异常现场、cg5 = 出口异常现场（`rc0`–`rc3`）、cg6 = 内部空间描述、cg7 = 配置/计数与 scratch；PTW 缺失/权限/PTE 访问失败统一为 `PTWFAULT`（`1<<15`）+ `cfx_ptw cg8 rc4` 细节；`cfx_time` = cfx62、`cfx_uart` = cfx61、`cfx_llc` 删除，Tiny 的「不实现 cfx」清单同步。**测试机地址/启动/退出语义不变**。

- **`Kaiwu-Tiny` 硬件几何与启动 ABI 重定**（内容改，版本仍 0.4.7-rc）：BootROM **8 KiB**（`0xffff_ffff_0000`–`0xffff_ffff_1fff`；power ≤2 KiB@`0x0000`、hmon 源 ≤3 KiB@`0x0800`、保留区 `0x1400`–`0x1FFF`；该布局的镜像段表已由 0.4.11 删除），hmon SRAM **8 KiB**（code ≤3 KiB@`0x0000`、data 256 B@`0x0C00`、stack@`0x0D00`–`0x1FFF`、`SP = 0x0fff_0000_2000`），主 SRAM **256 KiB**（`VERSION`@`0x0000`、`MAILBOX`@`0x0100`、`EXIT_BLOCK`@`0x0030`（退出码 `+0x38`）、`DUMP`@`0x0800`（`0x800`，四组 `rd/rb/ra/rf`，`rd0` = status、`rb0` = ip）、`SIGNATURE`@`0x1000`（`0x800`）、`ENTRY`/raw@`0x2000`、`guard_lo`@`0x38000`、`STACK`@`0x39000`（24 KiB，`SP = 0x3F000`）、`MemRAS`@`0x3F000`（4 KiB，`MRPTR = 0x40000`））。应用入口与 raw 基址由 `0xffff_ff01_0100`/`0xffff_ff01_0000` 改为 `0xffff_ff00_2000`（`kernel_reserved = 0`），`SP` 由 `0xffff_ff7e_ff00` 改为 `0xffff_ff03_f000`，`image_window = 0x2_0000`；power 放核前须同时检查 `VERSION == 1` 与 `MAILBOX` magic。地址空间、机器约定与 `cg7` BootROM 块相关内容同步；Tiny 的 8 KiB ROM 与「复位点在 ROM 起始」偏离上游 `DADAO-12` 的 ≥64 KiB 下限与末 64 KiB 复位点，属平台约定，偏离处置不在本册。

- **页表权限/缺失故障改为扁平位图**（内容改，版本仍 0.4.7-rc）：按 `DADAO-12`，PTW 权限拒绝只置 `[32]`–`[38]` 之一、PTW 缺失只置 `[48]`–`[55]` 之一、A/D 回写失败只置 `[56]`，低位 cause = 0、`CFXPERM`/`CFXMEM` 均为 0；`cfx` 来源掩码拒绝仍只置 `CFXPERM`。相关内容同步；退出码一节增「适用范围（PTW 故障）」——monitor 退出码按低位 cause 索引编码，不承载 PTW 故障，`Kaiwu-Vast` 直接读 `excp_cause_id` 判因，`Kaiwu-Tiny` 无 PTW 不受影响。

- **`cfx5`（`cache`）由「已分配未实现」改为 `Kaiwu-Vast` 实现**（用户 2026-11-20 确认 `cfx5` 由 Vast 实现、Tiny 不实现）：Vast 实现其寄存器（`cache_exist` 按 cfx_cache 位定义 I/D 两侧均存在 ⇒ 读回 `0b11`、`cache_enable`、`cache_ctrl`、`cache_addr_start`、`cache_addr_size`）与维护命令；`Kaiwu-Tiny` 仍不实现（⇒ `CFXREG`/`ILLI`）。新增「cache（cfx5）的测试机约定」：维护命令同步完成、per-hart、`ctrl[15:14]` 的 I/D 选择位（bit15 = I、bit14 = D）与两侧全选「先 I 后 D」；cache 几何由实现决定、本册不规定；实现范围条目同步。版本号不变（0.4.7-rc）。

- **测试机整机名定为 `Kaiwu`（开物），本册随之改名**（用户 2026-11-16 裁定）：册名 `Kaiwu-测试机运行环境.md`，正文整机名 `Kaiwu`、两机型 `Kaiwu-Tiny` / `Kaiwu-Vast`，QEMU 机器串 `kaiwu-tiny` / `kaiwu-vast`（不保留旧名别名）；两机型几何、复位地址、cfx 范围、异常/退出码与 semihosting 语义**逐字不变**，版本号不变。

- **内核 VA 窗口改为 `[2 TiB, 3 TiB)`**（用户 2026-11-13 裁定：内核空间不从 0 开始；用户空间 `[0, 2 TiB)`；渠道 = 主会话问答）：内核启动 ABI 的四段固定分区整体迁入内核窗口，窗口内 `VA = PA + 2 TiB`——首张页表页 VA `0x0200_0000_0000`（`PTBR` 仍为页表页 PA 0）、boot info VA `0x0200_0001_0000`（PA 侧不变）、内核镜像区 VA `[0x0200_0010_0000, 0x0200_0400_0000)`（`kernel_base` / `e_entry` / `raw` 基址同步）、initramfs 区 VA `[0x0200_0400_0000, 0x0200_0600_0000)`；boot info 的 `ram_base` 改记内核窗口起点（VA `0x0200_0000_0000`）。地址空间一节的 Vast 首张页表由「全域 4 个 512 MiB 超页」改为「内核窗口基址段 1 个 512 MiB 超页」（`VA [0x0200_0000_0000, 0x0200_2000_0000) → PA [0, 0x2000_0000)`）；物理侧（PA RAM 2 GiB、内核镜像 PA 起点 0、boot info PA `0x1_0000`、页表页 PA 0）不变。启动 ABI 的启动模型改为「预建带偏置页表 + VA 入口」，不再是身份映射。

- **semihosting 指针语义固定为 PA**（用户 2026-11-15 裁定）：semihosting 一节明写参数块指针与 `SYS_WRITEC`/`SYS_WRITE0` 的指针一律为**物理地址、不经页表翻译**，服务表的其它指针字段同此口径。

- **TLB 的 I/D 分表与命令作用域（用户 2026-11-20 确认）**：TLB 约定增第四条——本机 TLB 为 I/D 两表（`DADAO-12` 的「组织由实现决定」允许），`cfx_ptw_tlb_control` 不引入 I/D 选择位、一条命令作用于两表，判序 **I 表先、D 表后**，跨两表「条目级 + 首错即停、最多报一处失败」，`scope=VA`/`range` 对两表各自匹配；同时把首条「其余条目照常处理」订正为「其后条目一律不处理」（与 `contract-tlb` TLB-37 的遇错即停一致）。版本号不变（0.4.7-rc）。

- **TLB 排除项撤销 + 三条测试机约定**（用户 2026-11-16 确认）：启动 ABI 的排除项删去「TLB 填充/失效/ASID」，改为指向 `DADAO-12`；新增 TLB 约定——`cfx_ptw_tlb_control` 的写指令**同步完成**（回写失败在该写指令上报 `CFXMEM`、按条目级不得部分完成）、TLB 与失效命令 **per-hart**（跨 hart 一致性不在本册范围）、TLB 建模由 QEMU 机器模型承担且 `tests/arch` 探针为跨实现判据。版本不变（0.4.7-rc）。

- **`Kaiwu-Vast` 地址空间重定**（2026-11-29）：PA RAM 由 2 GiB 改为 **1 GiB**（`[0, 0x4000_0000)`）；BootROM 由 4 MiB 改为 **64 KiB**（`0xffff_ffff_0000`–`0xffff_ffff_ffff`，复位向量 = 起始）；核内 SRAM 定为 umon/smon/hmon 各 **64 KiB**（`0x03ff_0000_0000` / `0x0bff_0000_0000` / `0x0fff_0000_0000`）、ptw/cache/hart/pmem/uart/time/power 各 **8 KiB**（`0x13ff_0000_0000` / `0x17ff_0000_0000` / `0x3fff_0000_0000` / `0x83ff_0000_0000` / `0xf7ff_0000_0000` / `0xfbff_0000_0000` / `0xffff_0000_0000`），`power` 在 Vast 设 SRAM；地址空间表增 64 KiB mode SRAM 与 8 KiB cfx SRAM 的内部布局；测试约定：系统态 stack 16 KiB（SRAM 内、无 guard、无 MemRAS），用户态 stack 16 MiB（PA RAM）+ 紧贴其上的 64 KiB MemRAS，测试载体按运行模式落位（U→umon / S→smon / H→hmon）；boot info `ram_size` 改为 `0x4000_0000`，首张页表保持 1 个 512 MiB 超页；实现范围与 cg6 块值同步。版本号由 `0.4.7-rc` 定为 **0.4.7**。

### 0.4.6（未发布，被 0.4.7-rc 取代；本段所列地址为旧值，已作废）

- **新增「`Kaiwu-Vast` 内核装载与启动 ABI」**：冻结内核镜像的 ELF / raw 两条装载路径与校验规则（ELF 7 条、raw 4 条、initramfs 3 条、失败语义 2 条）、内存窗口四段固定 VA 分区（页表页 / boot info 页 / 内核镜像区 / initramfs 区）、固定 boot info 结构（VA `0x0001_0000`、`size = 0x60`、大端、15 个字段）、进入内核时的状态（`supv`、PTW 开启、`rb17` = boot info VA、`rb16` = 入口 VA、SP 未定义、其它 hart 状态未定义）。**地址术语**：ABI 地址一律 VA（`addr[41:0]`），PA 只用于页表项、`PTBR` 与 loader 写内存的那一刻；`p_vaddr` 是 VA、由 loader 按映射写入对应 PA（K0 身份映射下数值相等）。**启动模型 = 预建页表 + VA 入口**：进入内核前身份映射页表已预建且 `ptw_enable = 1`（`ptw_enable = 0` 时访存/取指直接 `CFXMEM`，不存在 MMU 关运行）。明确本机**不引入设备树**：`rb17` 与 HBI 移交约定的「设备树地址」同位，但承载 boot info，内核不得按 DTB 解析。装载的执行（宿主写内存与 boot info、装 initramfs、交给 smon）不在本版规定。

### 0.4.5（未发布，被 0.4.6-rc 取代）

- **guest 退出码重新分段**：PASS 收窄为 `0x00` 一个值，FAIL 扩为 `0x01`–`0x7F`（值 = 失败点序号 1–127，一个测试镜像最多 127 个检查点）；`0x80`–`0xBF` 与 `0xC0`–`0xFF` 两段的编码、位域与 monitor 位索引逐字不变。理由：PASS 只需一个值，原 `0x01`–`0x3F` 无用途，而 FAIL 只 64 个点限制了单镜像的检查点数。

### 0.4.4（未发布，被 0.4.5-rc 取代）

- `crt` 与测试程序一起链接、整体落 SRAM（用户 2026-11-10）；BootROM 内不含 crt，入口 `0xffff_ff01_0100`。

- Tiny BootROM 布局按用户 2026-11-10 裁定重划：power stub 8 KiB（`0x0000–0x1FFF`）、hmon 段 8 KiB（`0x2000–0x3FFF`，**校验阈值非目标尺寸**）、保留区 40 KiB 全零（`0x4000–0xDFFF`）、段表区 8 KiB（后删除）。该 64 KiB 布局与段表已由 0.4.7 的 8 KiB 几何取代，段表由 0.4.11 删除。

- **Tiny hmon 装载契约**：hmon 的代码/数据**编入 BootROM 镜像**（power stub + hmon 运行段 + 段表）；power 把 hmon 段复制到 hmon SRAM 后 `trap` 移交。宿主 loader **不再下发 hmon 段**、也不再向 BootROM 装应用段——应用（raw/ELF）只装 SRAM，入口固定 `0xffff_ff01_0100`；装载失败即显式失败（park，不静默继续）。容量结论：64 KiB 预算够用。QEMU 先行验证，gem5/chipyard 共用同一镜像与同一组构建期段常量。
- **`cfx2rd`/`cfx2rc` 到不同 cfxha 的口径**：reserved cfxha ⇒ `ILLI`；已分配但未实现的 cfx、以及已实现 cfx 的未定义 cg/rc ⇒ `CFXREG`；两条为编号层/寄存器层判定，互斥不冲突（引 `DADAO-12` 指令行为说明与同步异常路由）。
- **hmon 异常向量初值**：随 `DADAO-13` 改为「有内部 SRAM 的 cfx 以该 SRAM 起始为初值」；hmon 入口显式写入同值改为幂等、不再是向量可用的前提。
- **退出码只定编码**：退出码一节删去「落点/由谁产生」类表述，只保留编码表、位域与语义映射；分段、位域与 monitor 位索引逐字不变。

### 0.4.3（未发布，被 0.4.4-rc 取代）

- Tiny `switch_run_mode` 口径澄清（2026-11-10）：写入被忽略、**寄存器保存值保持 `3`**，读回为保存值（不是「读回恒 3」的常量语义）。

- **reserved cfx 集**：改为引用上游——保留 cfx 即 `DADAO-12` 编号表中 `cfxname = reserved` 的编号（含 `per-task` 段中尚未分配的编号）；本册**不再列举编号**，以免与上游漂移。
- **`excp_cause_info` 覆盖面**：本册只规定 `CFXMEM`/`ILLI`/`UNDI`/`MALIGN`/`IALIGN` 五类的 `info`；其余原因按 `DADAO-12`，未规定者为 0。
- **`escape` 返回 cfx**：`escape` 的**目标** cfx 恒为当前 cfx；异常帧保存 `excp_prev_cfx_code`（`cg4 rc1`，进入时保存），`escape` 退出后**当前 cfx 恢复为异常前的值**（引 `DADAO-12` 异常退出流程原文与步骤 0–2）。
- **Tiny `cfx_power` 寄存器**：`cg6` 空间块 0 = BootROM（`start = BootROM 起始地址 − (63 << 42)`、`size` 按 profile、`attr = R|X`）；`cg8`/`rc1`（power ctrl）Tiny 未实现 ⇒ `CFXREG`。
- **Tiny `switch_run_mode`**：该寄存器写入被忽略（保存值保持 `3`，`hypv`），读回为寄存器保存值；异常进入强制 `hypv`，运行模式不变。

### 0.4.2（未发布，被 0.4.3-rc 取代）

- **Tiny 引入 `cfx_power` + `cfx3 hmon`**：Tiny 从「不实现任何 cfx」改为实现 `cfx_power`（cfx63，启动移交）与 `cfx3 hmon`（同步异常向量）；新增 hmon SRAM `0x0fff_0000_0000`（64 KiB，cfxha 3），`addr[47:42]` 不再恒 `0x3F`；仍无 PTW/页表、不实现 smon。
- **启动链与异常**：Tiny 启动链改为 `power → hmon → 测试本体`；hmon 启动时显式写入 `cfx_hmon_hypv_excp_vector = 0x0fff_0000_0000`（`DADAO-12` 规定其初值由平台/实现定义，不依赖复位默认值；该初值口径已由 `0.4.4-rc` 改为「初值 = hmon SRAM 起始」）；`CFXMEM`/`ILLI`/`UNDI`/`MALIGN`/`IALIGN` 进 hmon 向量（`excp_cause` 见 hmon 异常原因表），`IALIGN` 时 IP 停留在非法地址；删除「fault 直接映射退出码」口径。
- **semihosting**：`trap` 判定只依赖 `immu18`（`0x3FF00–0x3FFFF` 为 semihosting）；示例统一写 `trap cfx_hmon`，非 semihosting 的 `trap cfx_hmon` 进 hmon 向量。

### 0.4.1（未发布，被 0.4.2-rc 取代）

- **profile 与机器命名**：profile 概念 `Node` → `Vast`（`Kaiwu-Node` → `Kaiwu-Vast`），机器名 `dadao-m1` → `kaiwu-tiny` / `kaiwu-vast`（语义不变）。

### 0.4.0（2026-11-08）

**① 平台 profile：Tiny / Vast**

- **两个 profile**：`Kaiwu-Tiny` = BootROM 64 KiB + SRAM 8 MiB、无 cfx / 无 PTW / 无 hmon 与异常路径、`trap` 只作 semihosting 开关；`Kaiwu-Vast` = BootROM 4 MiB + PA RAM 2 GiB、hmon / PTW / hypv，smon 路径保留。两者复位地址均为 `0xffff_ffff_0000`。
- **删除旧几何约定**：单一几何、物理地址与核内地址别名、双映射两步过渡全部作废；`power` 不设 SRAM 改为本机约定（不是架构禁令）；`DADAO-12` 只要求 BootROM ≥ 64 KiB，实际尺寸由本册按 profile 规定。
- **BootROM 尺寸按 profile**：Tiny 64 KiB、Vast 4 MiB；复位向量仍在 BootROM 末 64 KiB 起点。
- **Tiny 装载约定**：raw 镜像基址 `0xffff_ff01_0000`（镜像前 `0x100` 全零）、应用入口 `0xffff_ff01_0100`、`SP 0xffff_ff7e_ff00`；ELF 的 crt / 启动 stub 落 BootROM、应用段落 SRAM，raw 与 ELF 统一入口与 `SP`。
- **cfx 实现范围按 profile**：Tiny 不实现任何 cfx（含 `cfx_power`），只保留 semihosting；Vast 实现 `cfx0/1/2/3/63`、`cfx4`（PTW/TLB）、`cfx32`（SRAM/DMA）与时间类 cfx。

**② 启动链与内存布局**

- **启动链**：power（hypv/cfx63）→ hmon（hypv/cfx3）→ 测试本体（hypv）；`power → hmon → smon`（supv/cfx2）路径保留——power 从 BootROM 装载 hmon，hmon 移交 smon，smon 建立首张页表并开启 PTW。
- **hmon / smon SRAM**：各 64 KiB（`0x0fff_0000_0000` / `0x0bff_0000_0000`），H/S-mode 异常向量默认等于各自起始地址。
- **Vast 首张页表**：由 smon 在交接后建立；`PTBR=0`、L1 index `0`–`3` 四个 512 MiB 超页，`VA [0, 2 GiB) → PA [0, 2 GiB)`；每项 `H=1`、`S=1`、`U=J=0`、`R=W=X=1`、`P=1`、`SP=1`、`A=D=1`、`SPF=0xFF`；随后开启 PTW。

**③ 地址空间与页表（PTW / TLB）**

- **Step 1（无 PTW）**：`addr[47:42] = 0` 且 `ptw_enable=0` 的访存 / 取指 ⇒ `CFXMEM`；保留 cfx（6–14、16–31、34–60）的普通 `ld/st` ⇒ `CFXMEM`。
- **Step 2（页表步进）**：`ptw_enable=1` 时按单 PTBR 走两级页表（64 KiB 页 / 512 MiB 超页），检查 HSJU 与 R/W/X，页表异常进入 `cfx_ptw`。
- **Step 3（TLB 与 A/D）**：TLB 并入 `cfx_ptw`（命中 / 填充 / ASID / G / 失效接口），A/D 回写落地；A/D 回写失败以 `PTWERR`（`1 << 7`）报告；`cfxha 5`（原 `tlb`）不再分配，按未实现 cfx 报 `CFXREG`。
- **`cfx4` 实现范围**：由 Step 1 的寄存器子集（唯一 `cfx_ptw_ptbr`、`cfx_ptw_enable`）扩展到页表步进与页权限；PTBR 模式权限位图的描述删除。
- **页表异常路由**：页表步进与 TLB 命中产生的异常先进入当前运行模式 monitor——未映射与 A/D 回写失败 ⇒ `CFXMEM`，HSJU 或 R/W/X 不符 ⇒ `CFXPERM`；`cfx_ptw` 不再是页表异常目标；页表 / PTW 层权限与 cfx 访问权限仍是两个层次，失败原因名统一为 `CFXPERM`。
- **术语统一**：地址空间分区一律写 `addr[47:42]`（地址高 6 位），不再使用讨论期简写。

**④ 异常**

- **`escape` 编码**：唯一操作数为 `cfxHA`；编码字段 `imms18` 必须为 0（SBZ），非 0 ⇒ `ILLI`（`DADAO-12` 指令行为说明）。

**⑤ 退出码**

- **三段式退出码**：guest `0x00`–`0x3F` / `0x40`–`0x7F`；其它 cfx `0x80`–`0xBF`（`bit5:0` = cfxHA）；monitor `0xC0`–`0xFF`（`bit5:4` = 运行模式、`bit3:0` = DADAO 异常位索引）。补全 monitor 11 个位索引，删除旧的单公式派生与「未映射」独立码。
- **退出码表位置**：由越界访问与越界取指异常一节迁至退出码（测试机约定）一节；原节只保留内存 / 越界异常语义，退出码分段、位域、monitor 位索引与落点逐字不变。

**⑥ cfx 体系**

- **两轴权限模型**：四类同步来源 mask + `cfx_intr_mask` / `global_cfx_intr_mask`；权限拒绝 ⇒ `CFXPERM`，escape 帧 / 目标错误 ⇒ `CFXESC`。
- **cfx 编号**：`cfx5`（`cache`）为已分配未实现；保留 cfx 改为 `6`–`14`、`19`–`61`。
- **`cg6` 内部空间描述**：`cg0`–`cg7` 为共有寄存器；每 4 个 rc 描述一个内部空间（存在 + 类型 one-hot / 42 位起始偏移 / 字节大小 / R-W-X-cacheable-shareable-volatile 属性），16 块用满 `rc0`–`rc63`；寄存器按数组 `space_{desc,start,size,attr}[i]`（`i = 0..15`）定义，未实现空间以 `exists=0` 表示，全部只读、写触发 `CFXREG`。
- **`cfx_pmem` 与 `cg15` DMA**：新增 64 KiB SRAM（`0x83ff_0000_0000`，cfxha 32、内部偏移 `0x3ff_0000_0000`）；DMA 可读 RAM / boot ROM、只能写 RAM。
- **扩展指令清单**：`cfxld` / `cfxst` 已从指令系统删除，只余 `trap` / `escape` / `cfx2rd` / `cfx2rc`（及 `fence`）。

**⑦ semihosting**

- **入口判定**：改为 `immu18[17:8] == 0x3FF`（`0x3FF00–0x3FFFF`），原按 `immu18` 高位两比特的判定作废；一般 trap 与 semihosting 的分界、`escape` 判定与调用示例同步；`HBI_<name>_INIT`（`0x30001`）落在该区之外，按一般 trap 进入目标 cfx 向量。

**⑧ 其它**

- **legacy `-bios`**：仍按 64 KiB 复位窗口装载，与镜像装载路径并存。
- **册名**：`Machine-01` → `Kaiwu`（标题同步为「`Kaiwu：测试机运行环境`」；正文语义不变）。

### 0.3.1（2026-10-16）

- 正文术语 `PC` 统一为 **`IP`**（`IP` = 当前正在执行的指令的地址，见 SimRISC-00）：两条路对照与返回机制（semihosting 走 `IP += 4`）。

### 0.3.0（2026-10-11）

- 唯一 RAM 段基址由全 0（`0x0000_0000_0000`，cfxha 0）迁到 `0xFC00_0000_0000`（cfxha 63 / `power`）；容量不变（16 MiB）。

### 0.2.1（2026-10-09）

- 收敛为 RAM@0 唯一 RAM 段（删旧 RAM 段与 exit-port；相应处记 exit-port 已删）。

### 0.2.0（2026-10-09）

- semihosting 返回寄存器统一为 `rd8`（指针返回 `rb31`→`rb8`）。

### 0.1.1（2026-10-08）

- 越界路由 / RAM@0 容量口径。

### 0.1.0（2026-10-07）

- 初版：测试机运行环境与 semihosting 正文（内存映射 / 复位、运行模式、cfx / 权限、`trap`/`escape`/异常进入、semihosting 25 服务、加载 / bootrom、退出）。
