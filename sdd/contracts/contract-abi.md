# ABI 合约（最小 ABI + 标量调用约定）

> **版本：0.9.5** [DADAO-21 §版本][DADAO-11 §版本]
>
> **来源**：`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`（0.9.5）、`sdd/spec/DADAO-11-AEE-应用程序运行环境.md`（0.9.5）；指令语义与寄存器模型基础引用 `sdd/contracts/contract-isa.md`（0.5.7）；调用约定的取舍项固化于 `.tao/adr/adr-0018-m3-codegen-choices.md`（`ADR-0018`，Accepted）。
>
> **范围**：最小 ABI 事实（寄存器角色、`SP=rb1`、栈向下增长 / `call` 时 SP 16B 对齐、`call`/`ret` 与 RegRAS；§1–§3）+ **标量调用约定**（非变参、非聚合：参数寄存器、标量提升、栈溢出区、返回值、callee-saved / CSR、栈帧布局、prologue/epilogue、`call` 的 `Defs`/RegMask；§4）+ **口径**（多返回值/聚合返回 §6.1、聚合传参/HFA/HPA §6.4）。供 test machine、早期阶段集成、BasicCodeGen、聚合传参实现使用。
>
> **`Excluded`**：高级 ABI（varargs / 聚合返回 sret / 多返回值）与浮点 RF（整层）→ 后续阶段（见 §5）；**`i128` 已由 0.9.5 解禁支持**（见 §6.3）；**HFA / HPA / 聚合传参已由用户 2026-10-09 裁定收口**（见 §6.4）；**可变参数已由 `ADR-0031`（`Accepted`，2026-10-18）收口于**（`va_list` 七字段三游标 + callee 保存区；见 §5 行与 §6.4 注）。
>
> **来源标注**：每条规范性断言句末以 `[DADAO-NN §章节名]` / `[SimRISC-XX §章节名]` 标注 sdd/spec/ 来源，不写行号；sdd/spec/ 未规定、由契约决策补足者标 `[ADR-0018（CX）]`；spec 未规定、由**用户逐条裁定**补足者标 `[spec-decision]`（见 §6）。
>
> **说明**：本合约由 sdd/spec/ 归一化投影而来，面向实现；与 sdd/spec/ 冲突时阻断实现，走变更流程（见 `sdd/process/Process-02-合约编写规范.md`）。

---

## §1 寄存器角色

### §1.1 寄存器组

DADAO 提供四组各 64 个、每个 64 位的用户寄存器，对运行中的进程全局可见。[DADAO-21 §寄存器规范]

| 组 | 范围 | 处置 |
|----|------|---------|
| RD（数据寄存器） | rd0–rd63 | 使用 |
| RB（基址寄存器） | rb0–rb63 | 使用 |
| RF（浮点寄存器） | rf0–rf63 | `Excluded`：不使用 RF；仅 rf0（FCSR）的寄存器模型/位布局属 `contract-isa.md §1.3.3` |
| RA（返回地址寄存器） | ra0–ra63 | 使用（由 `call`/`ret` 自动管理） |

### §1.2 RD 寄存器角色

[DADAO-21 §寄存器规范 §RD寄存器]

| 寄存器 | ABI 名 | 角色 | Callee-saved |
|--------|--------|------|--------------|
| rd0 | rdzero | 硬连零（Immutable，只读） | Immutable |
| rd1 | rderrno | error number | `-` |
| rd2–rd3 | — | reserved（调试/测试保留，编译器不得分配使用） | `-` |
| rd4–rd7 | — | temporary regs | No |
| rd8–rd15 | rdt0–rdt7 | temporary regs | No |
| rd16–rd31 | rda0–rda15 | temporary regs | No |
| rd32–rd63 | — | callee saved regs | Yes |

### §1.3 RB 寄存器角色

[DADAO-21 §寄存器规范 §RB寄存器]

| 寄存器 | ABI 名 | 角色 | Callee-saved |
|--------|--------|------|--------------|
| rb0 | rbip | instruction pointer（**`IP`**，读出为**当前正在执行的指令的地址**，只读；非「下一条」口径、无 `±4` 流水偏移） | `-` |
| rb1 | rbsp | stack pointer（SP） | Yes |
| rb2 | — | frame pointer（无条件保留；`hasFP` 为真时为 FP，否则不分配；无别名） | Yes |
| rb3 | rbtp | thread pointer（TP） | `-` |
| rb4–rb7 | — | temporary regs | No |
| rb8–rb15 | rbt0–rbt7 | temporary regs | No |
| rb16–rb31 | rba0–rba15 | temporary regs | No |
| rb32–rb63 | — | callee saved regs | Yes |

> `rb2` 是**帧指针（frame pointer）**，**无条件保留**：`hasFP` 为真时由 prologue 保存旧值、[DADAO-21 §寄存器规范 §RB寄存器]
> epilogue 恢复，作为帧基址；为假时不参与分配，**无 ABI 助记别名**。
> `rb32`–`rb63` 是**连续的 callee-saved 池**，可整段用 `stm`/`ldm` 批量保存/恢复（`rb63` 为普通成员）。

### §1.4 RF 寄存器角色（不使用）

[DADAO-21 §寄存器规范 §RF寄存器]

| 寄存器 | ABI 名 | 角色 | Callee-saved |
|--------|--------|------|--------------|
| rf0 | — | fp status regs（FCSR） | `-` |
| rf1–rf7 | — | temporary regs | No |
| rf8–rf15 | rft0–rft7 | temporary regs | No |
| rf16–rf31 | rfa0–rfa15 | temporary regs | No |
| rf32–rf63 | — | callee saved regs | Yes |

> 上表仅为寄存器角色事实。RF 全部 `Excluded`：不分配、不存取、不运算 RF。[contract-isa.md §6]

### §1.5 RA 寄存器角色

[DADAO-21 §寄存器规范 §RA寄存器]

| 寄存器 | ABI 名 | 角色 | Callee-saved |
|--------|--------|------|--------------|
| ra0 | — | RAS control（低 48 位 = 0 时仅 RegRAS；≠ 0 时同时启用 MemRAS） | `—` |
| ra1–ra62 | — | 返回地址栈 slot 1–62（`call`/`ret` 自动压栈/弹栈） | `—` |
| ra63 | rasp | RegRAS 栈顶（`call`/`ret` 操作的寄存器） | `—` |

- 高 16 位 / 低 48 位的详细定义见 [DADAO-11 §返回地址栈]。[DADAO-21 §寄存器规范 §RA寄存器]
- RA 各寄存器 Callee-saved 栏均为 `—`，不属 caller/callee-saved 框架。[DADAO-21 §寄存器规范 §RA寄存器]
- 压栈溢出触发 **RASOF** 异常，弹栈下溢触发 **RASUF** 异常。[DADAO-21 §寄存器规范 §RA寄存器]

### §1.6 可分配 / 不可分配集合

**可分配（保守策略）**：

| 组 | 可分配范围 | 来源 |
|----|-----------|------|
| RD | rd4–rd7、rd8–rd15、rd16–rd31、rd32–rd63 | [DADAO-21 §寄存器规范 §RD寄存器] |
| RB | rb4–rb7、rb8–rb15、rb16–rb31、rb32–rb63（连续；`rb63` 为普通成员） | [DADAO-21 §寄存器规范 §RB寄存器] |
| RF | （无） | [contract-isa.md §6] |

**不可分配**：

| 寄存器 | 原因 | 来源 |
|--------|------|------|
| rd0 | 硬连零（Immutable） | [DADAO-21 §寄存器规范 §RD寄存器] |
| rd1 | reserved（C6；spec 栏 `-`），保留不分配 | [DADAO-21 §寄存器规范 §RD寄存器][ADR-0018（C6）] |
| rd2–rd3 | reserved（调试/测试保留，编译器不得分配使用） | [DADAO-21 §寄存器规范 §RD寄存器] |
| rb0 | IP（`rbip`，当前指令地址） | [DADAO-21 §寄存器规范 §RB寄存器] |
| rb1 | SP（帧管理专用） | [DADAO-21 §寄存器规范 §RB寄存器] |
| rb2 | frame pointer（无条件保留；`hasFP` 为真时为 FP，否则不分配） | [DADAO-21 §寄存器规范 §RB寄存器][ADR-0018（C7）] |
| rb3 | TP（thread pointer） | [DADAO-21 §寄存器规范 §RB寄存器][ADR-0018（C6）] |
| ra0–ra63 | 由 `call`/`ret` 管理，非通用可分配 | [DADAO-21 §寄存器规范 §RA寄存器] |
| rf0–rf63 | `Excluded` | [contract-isa.md §6] |

> `rd1`/`rb3` 的 Callee-saved 分类在 spec 中为 `-`（未分类）。按 C6 将其与同类 `rd2–rd3` 一并归入 **reserved**（编译器不得分配），**不再作为未冻结的 `[OPEN]` 项**（见 §4.5/§6）；其中 **`rb3` 是专用 thread pointer（TP），不参与 caller/callee-saved 分类**，跨函数调用保持不变、跨 syscall 由内核保存/恢复（`contract-syscall §10`）。`rb2` 为 **frame pointer（无条件保留）**（spec 栏 Callee-saved 为 `Yes`），作 FP 时由 prologue/epilogue 保存/恢复旧值。`rd2–rd3` 为 spec 明文 reserved，角色为**调试/测试保留**。[DADAO-21 §寄存器规范 §RD寄存器][DADAO-21 §寄存器规范 §RB寄存器][ADR-0018（C6）]

### §1.7 基础数据布局

- 采用**大端序**（big-endian），多字节数据的最高有效字节存放在最低地址。[DADAO-21 §数据表示]
- 指针为 8 字节（`unsigned octa`）；`size_t` 定义为 `unsigned long`（8 字节，LP64；`unsigned long long` 同为 8 字节，可作等价兼容写法）。[DADAO-21 §数据表示]
- `struct stat` 家族类型（`nlink_t` / `blksize_t` / `blkcnt_t` / `ino_t` / `dev_t` / `off_t`）均为 8 字节（64 位）、8 字节对齐；`struct stat` 及其派生结构的大小与成员偏移按此宽度和自然对齐计算。[DADAO-21 §数据表示 §Fundamental Types]
- `long double` 为 IEEE 754-2008 binary128：16 字节、16 字节对齐；`LDBL_MANT_DIG` = 113、`LDBL_MAX_EXP` = 16384、`DECIMAL_DIG` = 36；目标预定义 `__SIZEOF_LONG_DOUBLE__` = 16、`__LDBL_MANT_DIG__` = 113、`__LDBL_MAX_EXP__` = 16384。[DADAO-21 §数据表示 §Fundamental Types]

> 完整标量类型表（`sizeof` / `Alignment` / Dadao 类型对应）见 `sdd/spec/DADAO-21-ABI §数据表示 §Fundamental Types`，不属最小 ABI 事实，本合约不提取。

---

## §2 栈与调用

### §2.1 栈指针与栈方向

- `SP = rb1`（`rbsp`）。[DADAO-21 §寄存器规范 §RB寄存器]
- 栈从高地址**向下增长**。[DADAO-21 §函数调用规范 §The Stack Frame]
- `rbsp` 位于当前帧低地址端（`rbsp` 为 saved regs / local vars 的下界）。[DADAO-21 §函数调用规范 §The Stack Frame]
- `FP = rb2`（frame pointer，无条件保留；`hasFP` 为真时作 FP）；帧指针的使用方式（可选）见 §4.7（条件式策略）。[DADAO-21 §函数调用规范 §The Stack Frame]
- `SP`（`rbsp`）在 `call` 执行时 **16 字节对齐**；细则见 §2.2。[DADAO-21 §传参 §栈溢出规则]

### §2.2 `call` 时 SP 对齐

- `call` 指令执行时 `sp` 必须 **16 字节对齐**。[DADAO-21 §传参 §栈溢出规则]
- 栈参数仍按 **8 字节槽**排列（§4.3）；16 字节值按 **16 字节对齐**（§4.3 末条）。SP 16 B 对齐 ⇒ 栈上 16 字节值的**绝对地址无条件 `% 16 == 0`**，`ADR-0031 D7` 的 16 B 栈对齐不依赖相对基址取整。[DADAO-21 §传参 §栈溢出规则][ADR-0018（C9）][ADR-0031（D7）]
- 标量调用路径不涉及变参保存区；变参保存区与 `va_list` 属高级 ABI，已由 `ADR-0031`（`Accepted`，2026-10-18）在收口（见 §5 相关行）。[DADAO-21 §传参 §栈溢出规则][ADR-0031（D1/D2）]

### §2.3 `call`/`ret` 与 RegRAS

- `call` 计算返回地址并压入 `ra63`（RegRAS 栈顶）；`ret` 从 `ra63` 弹出返回地址并跳转。[SimRISC-06 §函数调用][SimRISC-06 §函数返回]
- `ra63` 高 16 位为返回地址引用计数（首次压栈设为 1，递归调用递增），低 48 位为返回地址。[SimRISC-06 §函数调用]
- 正常 leaf / 非 leaf 函数调用**无需软件保存/恢复 RA 寄存器**（由硬件自动压/弹）。[DADAO-21 §寄存器规范 §RA寄存器]
- 完整压栈/弹栈流程（RegRAS/MemRAS、三分支、RASOF/RASUF 精确异常）见 `contract-isa.md §8.6`，本合约不重复定义。[SimRISC-00 §压栈流程（call 指令）][SimRISC-00 §弹栈流程（ret 指令）]

---


### §2.4 进程与线程初始上下文（Kaiwu-Vast Linux）

- **`sp_top` 定义**：栈映射上界（exclusive），必须 16 字节对齐；MemRAS = `[sp_top-0x10000, sp_top)`（顶下 64 KiB，可读写、8 字节槽），随 `sp_top`（含栈随机化）移动；不是固定在 `TASK_SIZE` 或映射基址。[DADAO-21 §3.5]
- **进程初始上下文**：`sp_top` = 内核/加载器给出的初始栈顶（含栈随机化；ASLR 关闭时 `TASK_SIZE`）；`ra0`：`RACNT=0`、`MRPTR=sp_top-8`、`[63:54]=0`；`sp_top-8` 槽写 0（无效条目，供 `RACNT==0` 的 `ret` 判 `RASUF`）；`ra1`–`ra63` 全 0。[DADAO-21 §3.5]
- 初始栈数据（argc/argv/envp/auxv/字符串）全部位于 MemRAS 之下（最高地址 ≤ `sp_top-0x10000`）；`SP` 指向 argc，栈向下长；不复制初始向量。[DADAO-21 §3.5]
- **线程栈与 MemRAS**：线程栈分配器为线程分配栈映射时，顶端 64 KiB `[sp_top-0x10000, sp_top)` 保留为该线程 MemRAS（可读写）；线程栈数据（向下长）、`func`/`arg` 等启动参数、TCB/TLS、guard 等均位于 `sp_top-0x10000` 以下（不得与 MemRAS 重叠）；`sp_top` 随分配地址/栈随机化移动。[DADAO-21 §3.5]
- **线程栈最小尺寸与可用栈**：栈顶 MemRAS 固定 `PTHREAD_MEMRAS_SIZE = 64 KiB`（`0x10000`），不属可用栈；最小可用栈 `PTHREAD_STACK_MIN = 64 KiB`（`0x10000`，普通页大小），`sysconf(_SC_THREAD_STACK_MIN)` 返回 64 KiB；`pthread_attr_setstacksize` 最小可用栈亦为 64 KiB。默认/带 guard 分配路径在可用栈（`attr._a_stacksize`）之外另加 64 KiB MemRAS、元数据与 guard，总映射大小不把 MemRAS 计入可用栈。`pthread_attr_setstack(addr, size)` 的自定义整块区域含顶部 MemRAS：要求 `size >= PTHREAD_MEMRAS_SIZE + PTHREAD_STACK_MIN = 128 KiB`（`0x20000`）且 `sp_top = addr+size` 16 字节对齐，可用栈为 `size - 64 KiB`；`pthread_create` 自定义栈路径按同一总区域下限检查，不满足返回 `EINVAL`。[DADAO-21 §3.5]
- **`sp_top` 与 `newsp` 换算**：`sp_top` 是线程栈/MemRAS 上界，不是子线程初始 `SP`；libc `__clone` 的 `stack` 实参取 `sp_top-0x10000`（16 字节对齐），向下对齐并预留 16 字节 `func`/`arg` 槽后传 `newsp = sp_top-0x10010` 给 `clone`（子线程初始 `SP = newsp`）；带新栈 `CLONE_THREAD` 线程的 `sp_top = newsp + 0x10010`，`sp_top`/`newsp` 均 16 字节对齐；非对齐/非约定偏移不属本 ABI（实现不得猜测 8/16 字节误差）。[DADAO-21 §3.5]
- **新线程 `ra` 初值**：带新栈 `CLONE_THREAD` 子线程 `RACNT=0`、`MRPTR=sp_top-8`、`ra0[63:54]=0`、`sp_top-8` 槽为 0、`ra1`–`ra63` 全 0；父线程 `ra` 不变。[DADAO-21 §3.5]
- **职责边界**：libc/线程栈分配器负责分配映射线程栈及顶端 64 KiB MemRAS（可读写、初始 `sp_top-8` 槽为 0，如匿名零填映射）；内核 `clone`/线程创建路径（及 qemu-user/gem5-se 对应 `clone` 路径）负责为带新栈 `CLONE_THREAD` 子线程按 `sp_top = newsp + 0x10010` 初始化 `ra0` 与 `ra1`–`ra63`（保持 `sp_top-8` 槽为 0），不替用户映射 MemRAS 内存。[DADAO-21 §3.5]
- **fork / 非线程 clone 边界**：fork 子进程与不带新栈的 `clone`/vfork（`newsp == 0`）不换栈，复制/继承父全部 `ra`（含 `ra0`，其 MemRAS 在子地址空间中原样有效）；非 `CLONE_THREAD` 的 `clone`（如 `posix_spawn` 的 `CLONE_VM|CLONE_VFORK` 或其它临时新栈但不创建线程的路径）不套用新线程栈 MemRAS 初始化，沿用父 `ra`。[DADAO-21 §3.5][contract-syscall §10]
- 内核入口保存用户 `ra0` 到 `pt_regs.ra[0]`，内核 `ra0=0`；`escape` 恢复。[DADAO-21 §3.5]
- Tiny 默认不设 MemRAS（仅 RAS 专项测试例外）；qemu-user/gem5-se 镜像同一布局。[DADAO-21 §3.5]

## §3 机器可读事实

早期阶段 ABI 事实的机器可读形式见 `sdd/data/abi.yaml`（`version: "0.9.2"`），其字段与 §1 / §4 一致：

- `registers` 表为逐寄存器分类的**权威来源**（`rb1`/`rb2` 依 spec 标 `callee_saved: true`）。[DADAO-21 §寄存器规范]
- `callee_saved` / `reserved_registers` 为便于消费者读取的**派生分类索引**：`callee_saved` 给出各 bank 的**通用 callee-saved 块**（`rd`: 32–63；`rb`: 32–63，`rb63` 为普通成员；**RF 整体 `Excluded`、`allocatable.rf` 为空，其块仅作 spec 事实登记**）；`reserved_registers` 依口径（C6）为 `rd1–rd3` / `rb3`（**`rb2` 不列入 reserved**：它是 **callee-saved 的 frame pointer（无条件保留）**，进程/上下文切换必须保存与恢复）。[DADAO-21 §寄存器规范][ADR-0018（C6）]
- `scalar_calling_convention` 为 §4 标量调用约定的机器可读投影。[DADAO-21 §函数调用规范][ADR-0018（C4）]
- `open_items` 为空（的未决项已由用户逐条裁定消解，见 §6）；`deferred_to_m4` 为范围外的高级 ABI 边界索引（见 §5）；其中 `hfa` / `hpa` / `aggregate_arguments` 已由用户 2026-10-09 裁定收口（见 §6.4）。[DADAO-21 §返回值 §多返回值][DADAO-21 §传参 §聚合类型参数]
- `stack_alignment` / `call_sp_alignment` = **16**（本册同步）；`stack_natural_alignment_bits: 128` 不变。[DADAO-21 §传参 §栈溢出规则][ADR-0018（C9）]

> 派生索引不新增规范性事实。[DADAO-21 §寄存器规范]

---

## §4 标量调用约定（非变参）

> **范围**：本节只覆盖**非变参、非聚合**的标量调用约定——参数寄存器分配、标量参数提升、寄存器溢出栈区、返回值、callee-saved / CSR、栈帧布局、prologue/epilogue、`call` 的寄存器效果与 RegMask、栈对齐 / DataLayout。变参、HFA/HPA、聚合传参/返回、多返回值、sret、`i128`、RF 浮点、动态链接/TLS 均不在本节（见 §5）。[DADAO-21 §函数调用规范]

### §4.1 参数寄存器

- DADAO 使用以下寄存器传送参数，当参数超过寄存器数量时改用栈传送。[DADAO-21 §传参 §参数寄存器]
  - `rd16 - rd31`：数据参数寄存器。
  - `rb16 - rb31`：地址参数寄存器。
  - `rf16 - rf31`：浮点参数寄存器。
- 三组参数寄存器**各自独立计数，从 16 开始递增**；参数按类型分配到对应寄存器组，**不共享槽位**。[DADAO-21 §传参 §参数寄存器]
- 例：`read(int fd, void *buf, size_t count)` 的寄存器映射为 `fd`→`rd16`（标量→rd）、`buf`→`rb16`（指针→rb）、`count`→`rd17`（标量→rd）。[DADAO-21 §传参 §参数寄存器]
- 只使用 `rd`/`rb` 两组；`rf16–rf31` 属 RF，整层 `Excluded`（→ 后续阶段）。[DADAO-21 §寄存器规范 §RF寄存器][ADR-0018（C1）]

### §4.2 标量参数提升

- 少于 8 字节的标量参数类型（如 `_Bool`、`char`、`short`、`int`）在传递前提升到 8 字节，且**保持符号位不变**。[DADAO-21 §传参 §标量参数]
- 指针类参数传递时使用基址寄存器（`rb16–rb31`）。[DADAO-21 §传参 §标量参数]
- 浮点类型（`float`/`double`）参数使用浮点寄存器（`Excluded`，→ 后续阶段）；`float` 占 RF 槽**低 32 位**（`[63:32]` 不作规定），32 位整数占 RD 槽低 32 位并由 caller 按类型符号性扩展为 canonical 64 位。[DADAO-21 §传参 §标量参数][DADAO-21 §可变参数 §float 的寄存器表示][ADR-0031（D5）]
- **栈上 `float` 右对齐**：8 字节栈参数槽/保存槽内 `float`（binary32）占**低 32 位**（大端 `bytes 4..7`），`bytes 0..3` 为填充、不作规定；RF 槽低 32 位经大端 `stm.o` 保存到 8 字节槽后落 `bytes 4..7`；适用于命名参数栈溢出（§4.3）、HFA `float` 叶子栈槽（§6.4）与 `va_arg` 栈路径；C 默认实参提升（`float`→`double`）不变。[DADAO-21 §传参 §标量参数][DADAO-21 §传参 §栈溢出规则][DADAO-21 §可变参数 §大端序 slot 布局][DADAO-21 §可变参数 §float 的寄存器表示]
- **16 字节值**（`long double` = binary128；`__int128` / `unsigned __int128`；16 字节整数类聚合）占**两个连续槽**（RD/RB/RF 各在其所属 bank）：**高半字在偶号（低号）槽、低半字在奇号（高号）槽**；配对必须自偶号槽起（游标在奇号时先跳 1 槽），槽位不足 ⇒ **整值退栈、不拆半**。[DADAO-21 §传参 §聚合类型参数][ADR-0031（D6/D7）]
- **聚合寄存器槽对齐**：`align > 8` 的通用聚合（RD）与 HPA（RB）自**偶号槽**起（当前槽位为奇号时先跳过一个槽）；所需槽位不足 ⇒ 整值退栈、不拆半；栈上按 `max(8, align)` 对齐、大小按 8 字节向上取整。[DADAO-21 §传参 §聚合类型参数][DADAO-21 §传参 §栈溢出规则]
- **口径（C4）**：窄参数（`<8B`）的符号/零扩展由 **caller** 完成（按类型符号性），callee 可假定参数已 canonical 扩展、不再重扩展。[DADAO-21 §传参 §标量参数][ADR-0018（C4）]

### §4.3 寄存器溢出与栈溢出区

> 约定：`incoming_sp` 指 callee 入口时的 `rbsp`（即 `call` 执行后、callee 调整帧之前；与帧表 `rb2 + 8` 指同一位置）。[DADAO-21 §函数调用规范 §The Stack Frame]

- 当某 bank 的可用寄存器槽位用完时，该 bank 的**后续参数使用栈传递**。[DADAO-21 §传参 §栈溢出规则]
- 栈参数按**声明顺序从左到右**依次排列，8 字节对齐。[DADAO-21 §传参 §栈溢出规则]
- 三 bank **共享同一个栈增长方向**，各组溢出参数连续紧凑存放。[DADAO-21 §传参 §栈溢出规则]
- **口径（C4）——全局声明序单栈区**：所有 bank 的溢出参数（不论 bank）按其在源**声明中的全局从左到右顺序**依次放入**同一个连续栈区**，每槽 **8 字节**；callee 视角自 `incoming_sp + 0` 起、逐槽 `+8`。[DADAO-21 §传参 §栈溢出规则][ADR-0018（C4）]
- 窄溢出参数同样由 **caller** 按 §4.2 规则扩展为 8B canonical 值后写入槽。[DADAO-21 §传参 §栈溢出规则][ADR-0018（C4）]
- 栈上 `float` 及 HFA `float` 叶子按 §4.2 右对齐：值位于 8 字节槽 `bytes 4..7`，`bytes 0..3` 为填充、不作规定。[DADAO-21 §传参 §栈溢出规则][DADAO-21 §可变参数 §大端序 slot 布局]
- **16 字节值**（binary128 / `__int128` / 16 字节整数类聚合）在栈上占**两个连续 8B 槽、16B 对齐**（必要时跳过一个 8B 槽），**高半字在低地址**；所需两槽若超出该 bank 剩余槽位 ⇒ **整值使用栈传递、不拆半**，且不消耗该 bank 的槽位。[DADAO-21 §传参 §栈溢出规则][ADR-0031（D6/D7）]
- spec `§栈溢出规则` 同句含「按声明顺序从左到右」与「各组溢出参数连续紧凑存放」两种读法；取前者（全局声明序），已由用户判定固化（C4），**未在 spec 正文消歧**（建议补 spec 澄清句；本合约不改 `sdd/spec/`）。[DADAO-21 §传参 §栈溢出规则][ADR-0018（C4）]

### §4.4 返回值

- 返回值为**绝对地址**（指针）时，使用 `rb8` 作为返回值寄存器。[DADAO-21 §返回值 §标量类型返回值]
- 返回值为**浮点数**时，使用 `rf8`（`Excluded`，→ 后续阶段）；**16 字节浮点值（binary128）占 `rf8` + `rf9` 一对：`rf8` = 高半字、`rf9` = 低半字**（与 §4.2 参数同序；不足则整值改用 `sret`、不拆半）。[DADAO-21 §返回值 §标量类型返回值][ADR-0031（D6）]
- 其它情况（标量整数）使用 `rd8` 作为返回值寄存器。[DADAO-21 §返回值 §标量类型返回值]
- 返回寄存器位于各 bank 低编号区（`rd8–rd15` / `rb8–rb15` / `rf8–rf15`），与参数寄存器区（`rd16–rd31` / `rb16–rb31` / `rf16–rf31`）**不重叠**。[DADAO-21 §返回值]
- **口径（C5）**：
  - 指针返回**直接落 `rb8`**（不经 `rd8` 中转）。[DADAO-21 §返回值 §标量类型返回值][ADR-0018（C5）]
  - **窄返回扩展**：`<8B` 返回值由 **callee** 按 §4.2 的符号/零扩展规则扩展为 canonical 64 位后再 `ret`；**caller 不截断**（可假定 `rd8`/`rb8` 为 canonical 64 位）。[ADR-0018（C5）]
  - 多返回值与 `i128` 返回**不属**（→ 后续阶段；`i128` 自 0.9.5 起支持，见 §6.3）。[DADAO-21 §返回值 §多返回值][ADR-0018（C5）][ADR-0067（D5）]

### §4.5 callee-saved / caller-saved 与 CSR

- **callee-saved（被调用者保存）**：`rd32–rd63` 与 `rb32–rb63`（**连续**，`rb63` 为普通成员）；`rb2` 为 frame pointer（无条件保留），作 FP 时由 prologue/epilogue 保存/恢复旧 FP（不属通用 CSR 块，见下条）。[DADAO-21 §寄存器规范 §RD寄存器][DADAO-21 §寄存器规范 §RB寄存器]
- **caller-saved（调用者保存 / temporary）**：`rd4–rd31` 与 `rb4–rb31`（`rd4–rd7`/`rb4–rb7` 为 spec temporary regs，与 `rd8–rd31`/`rb8–rb31` 连续）。[DADAO-21 §寄存器规范 §RD寄存器][DADAO-21 §寄存器规范 §RB寄存器]
- **CSR（callee-saved / call-preserved 寄存器集合，口径 C6；并入 RF）**：`CSR = rd32–rd63 ∪ rb32–rb63 ∪ rf32–rf63`（`rb63` 为普通成员；`rb2` 不在 CSR，作 FP 时由 prologue 保存；`rf32–rf63` 自起启用、`rf0`（FCSR）不在 CSR；当时 RF 整层 `Excluded` 的历史见本节末条；供 `getCalleeSavedRegs` 与 `getCallPreservedMask` 使用）。[DADAO-21 §寄存器规范 §RD寄存器][DADAO-21 §寄存器规范 §RB寄存器][DADAO-21 §寄存器规范 §RF寄存器][ADR-0018（C6）]（用户裁定 2026-10-12：CSR 以「含 RF」为准；RF 角色见 §1.4）
- `SP`（`rb1`）**不属于 CSR**：spec 栏其 callee-saved 为 Yes（callee 必须保持其调用前后的值），但它由 prologue/epilogue 对称调整维护，**不列入通用 CSR 保存集合**。[DADAO-21 §寄存器规范 §RB寄存器][ADR-0018（C6）]
- **`rb2`（frame pointer）无条件保留**：`hasFP` 为真时作 FP，由 prologue/epilogue 保存/恢复旧值；
  为假时不参与分配。**`rb2` 不在 CSR**（保留寄存器，不进通用批量保存块）。[DADAO-21 §寄存器规范 §RB寄存器][ADR-0018（C7）]
- `rd1`/`rd2–rd3` / `rb2`/`rb3` 为 **reserved**（编译器不得分配）：`rd2–rd3` 由 spec 明文 reserved（**调试/测试保留**）；`rd1`（rderrno）、`rb2`（frame pointer，无条件保留）、`rb3`（rbtp，TP）按 C6 **保留不分配**（`rd1`/`rb3` 的 spec 栏 callee-saved 为 `-`）。[DADAO-21 §寄存器规范 §RD寄存器][DADAO-21 §寄存器规范 §RB寄存器][ADR-0018（C6）]
- `rd0`（rdzero，硬连零 / Immutable）与 `rb0`（rbip，`IP`，只读）为**特殊寄存器**，不参与通用分配。[DADAO-21 §寄存器规范 §RD寄存器][DADAO-21 §寄存器规范 §RB寄存器]
- RA（`ra0–ra63`）由 `call`/`ret` 自动管理，不属 caller/callee-saved 框架（见 §2.3）。[DADAO-21 §寄存器规范 §RA寄存器]
- RF（`rf0–rf63`）整层 `Excluded`（→ 后续阶段）——**历史陈述**；**起 RF 已启用 ⇒ CSR 含 `rf32–rf63`**（见本节 CSR 条；`rf0`（FCSR）不在 CSR）。[DADAO-21 §寄存器规范 §RF寄存器][ADR-0018（C1）]

### §4.6 `call` 的寄存器效果与 RegMask（口径，C16）

- `call` 指令的 `Defs`（显式定义）为**返回寄存器区间** `rd8–rd15`、`rb8–rb15`（整数/指针返回值区；浮点 `rf8–rf15` 在 `Excluded`）：callee 经 `rd8–rd15`/`rb8–rb15` 返回标量/指针值，调用点须声明这些寄存器被写（单值用 `rd8`/`rb8`；多返回值/聚合按声明顺序自 `rd8`/`rb8` **递增**占用，至多 8 个/bank）。[DADAO-21 §返回值 §标量类型返回值][DADAO-21 §返回值 §多返回值][ADR-0018（C16）]
- 实现**必须**提供 `getCallPreservedMask`（preserved 集合含 `rb32–rb63`）并在 `LowerCall` 附 RegMask，使跨调用存活的 callee-saved（尤其**地址类** `rb32–rb63`）不被误 clobber。[ADR-0018（C16）]
- `ret` **不加 `Defs`**：返回值定义在 `CopyToReg` + glue 链上，`ret` 不额外声明定义。[ADR-0018（C16）]
- 调用者可依赖：跨 `call` 存活的值须置于 callee-saved（`rd32–rd63`/`rb32–rb63`）或由 caller 自行保存；caller-saved（`rd8–rd31`/`rb8–rb31`）可由 callee 自由 clobber。[DADAO-21 §寄存器规范 §RD寄存器][DADAO-21 §寄存器规范 §RB寄存器]

### §4.7 栈帧布局

栈从高地址**向下增长**；`rbsp` 位于当前帧低地址端（saved regs / local vars 的下界）。[DADAO-21 §函数调用规范 §The Stack Frame]

帧与栈的组织（高→低地址）如下：[DADAO-21 §函数调用规范 §The Stack Frame]

| Position | Contents | Frame |
|----------|----------|-------|
| `rb2 + 8n + 8` | memory argument octa n | Previous |
| … | … | … |
| `rb2 + 8` | memory argument octa 0 | Previous |
| `rb2` | previous rb2 value | Current |
| `rb2 - 8` | Saved regs or local vars | Current |
| … | … | … |
| `rbsp` | Saved regs or local vars | Current |

- `rb2` 为帧指针（`FP = rb2`）、`rbsp` 为栈指针（`SP = rb1`）；spec 允许直接用 `rbsp` 访问帧上数据（省一个寄存器与入口/出口指令）。[DADAO-21 §函数调用规范 §The Stack Frame]
- 参数溢出区（§4.3）位于 `rb2 + 8` 起（帧表 `memory argument octa 0`）；SP-only 下等价于入口 `rbsp + 0` 起。[DADAO-21 §函数调用规范 §The Stack Frame]
- **口径（C7）**：
  - 帧指针策略取**标准条件式**：`hasFPImpl = DisableFramePointerElim ∨ hasVarSizedObjects ∨ isFrameAddressTaken ∨ hasStackRealignment`；
    条件不成立时默认 **SP-only**（`rbsp` 相对寻址），成立或有选项时启用 **FP = rb2**。[DADAO-21 §函数调用规范 §The Stack Frame][ADR-0018（C7）]
  - `getFrameRegister = hasFP ? rb2 : rb1`。[ADR-0018（C7）]
  - `rb2`（FP）**无条件保留**：`hasFP` 为真时作 FP（prologue 保存旧值、epilogue 恢复）；
    为假时不参与分配。`rb63` 为**普通 callee-saved 成员**（见 §4.5）。[DADAO-21 §函数调用规范 §The Stack Frame][DADAO-21 §寄存器规范 §RB寄存器][ADR-0018（C7）]

### §4.8 prologue / epilogue

- **不变量**：
  - `call` 执行时 `sp`（`rbsp`）必须 **16 字节对齐**（见 §2.2）。[DADAO-21 §传参 §栈溢出规则]
  - callee 必须保存在本函数中修改的 callee-saved 寄存器（`rd32–rd63`/`rb32–rb63`），并在返回前恢复。[DADAO-21 §寄存器规范 §RD寄存器][DADAO-21 §寄存器规范 §RB寄存器]
  - 返回时 `rbsp` 必须恢复到入口值（对称释放）；RA 无需软件保存/恢复（RegRAS 自动）。[DADAO-21 §函数调用规范 §The Stack Frame][DADAO-21 §寄存器规范 §RA寄存器]
- **两套对称策略（口径，C7）**：
  - **SP-only**（默认）：以 `rbsp` 相对访问 saved regs / local vars；入口按需下移 `rbsp`，出口对称上移；溢出参数在入口 `rbsp` 之上。[DADAO-21 §函数调用规范 §The Stack Frame][ADR-0018（C7）]
  - **FP**（条件成立或有选项时）：入口保存旧 `rb2` 并令 `rb2` 指向 saved-FP 槽，之后以 `rb2` 为帧基址（`rb2 + 8n + 8` 访问溢出参数、`rb2 - 8n` 访问 saved regs / local vars）；出口先恢复 `rbsp`，再恢复旧 `rb2`。[DADAO-21 §函数调用规范 §The Stack Frame][ADR-0018（C7）]
- 具体可汇编序列属实现，本合约不规定指令级写法。[ADR-0018（C7）]

### §4.9 栈对齐与 DataLayout（口径，C9）

- spec 要求 `call` 指令执行时 `sp`（`rbsp`）**16 字节对齐**（见 §2.2）。[DADAO-21 §传参 §栈溢出规则]
- `DataLayout` 串为 `E-m:e-p:64:64-i64:64-i128:128-n8:16:32:64-S128`（由落地）。[ADR-0018（C9）]
- `S128`（16B）与 `call` 时 SP 16B 对齐**一致**：`S128` 是 DataLayout 的**栈自然对齐上界**（16B），`call` 时 SP 16B 对齐即满足该上界；16 B 栈值的**绝对对齐无条件成立**。[DADAO-21 §传参 §栈溢出规则][ADR-0018（C9）]
- `S128` / `i128:128` / 省略 `a:` / 大端 `E` 为 C9 已判口径。[ADR-0018（C9）]

### §4.10 覆盖与交接

- 本节覆盖的事实：参数寄存器（§4.1）、标量提升（§4.2）、栈溢出区（§4.3）、返回值（§4.4）、callee-saved / CSR（§4.5）、`call` 寄存器效果（§4.6）、帧布局（§4.7）、prologue/epilogue（§4.8）、栈对齐/DataLayout（§4.9）。[DADAO-21 §函数调用规范]
- 不在本节（→ 后续阶段）：聚合返回 sret、多返回值、`i128`、RF 浮点、动态链接 / TLS、系统调用规范；**HFA/HPA、聚合传参**不属、已由用户 2026-10-09 裁定于 **收口**（见 §6.4）；**变参**已由 `ADR-0031`（`Accepted`）收口于 （见 §5 相关行）。[DADAO-21 §传参 §聚合类型参数][DADAO-21 §返回值 §多返回值][ADR-0031（D1/D2）]

---

## §5 `Excluded`（高级 ABI，→ 后续阶段）

以下内容不属标量调用约定；除已由用户裁定于 **收口**者（状态列注明，见 §6）与 **收口**的变参（`ADR-0031`，`Accepted`）外，顺延：

| 主题 | sdd/spec/ 出处 | 状态 |
|------|-----------|------|
| 可变参数（`va_list` / 保存区 / `va_start` / `va_arg`） | [DADAO-21 §可变参数] | **收口**（`ADR-0031` `Accepted`：`va_list` 七字段三游标 + callee 保存区 + `va_arg` 分类步进） |
| HFA（同质浮点聚合，RF bank；≤8 槽位/64B） | [DADAO-21 §传参 §聚合类型参数] | `Excluded`（**已定口径，见 §6.4**） |
| HPA（同质指针聚合，RB bank；≤8 槽位/64B） | [DADAO-21 §传参 §聚合类型参数] | `Excluded`（**已定口径，见 §6.4**） |
| 聚合传参（≤64B 拆 RD 块 / >64B 间接指针） | [DADAO-21 §传参 §聚合类型参数] | `Excluded`（**已定口径，见 §6.4**） |
| 聚合返回值（hidden sret，指针经 rb16） | [DADAO-21 §返回值 §聚合类型返回值] | `Excluded`（已定口径，见 §6.1） |
| 多返回值 | [DADAO-21 §返回值 §多返回值] | `Excluded`（已定口径，见 §6.1） |
| `i128` 传参 / 返回约定 | [DADAO-21 §传参 §聚合类型参数][DADAO-21 §返回值 §标量类型返回值][DADAO-21 §可变参数] | **支持**（0.9.5 解禁；见 §6.3） |
| 浮点 RF（寄存器角色除外，整层） | [contract-isa.md §6][DADAO-21 §寄存器规范 §RF寄存器] | `Excluded`（→ 后续阶段） |
| 动态链接 / TLS | （v5 spec 无） | `Excluded`（→ 后续阶段） |
| 系统调用规范（`trap`、RD15 调用号、返回值 RD8） | [DADAO-21 §系统调用规范] | `Excluded`（freestanding 无 syscall；→ 后续阶段） |

---

## §6 契约收口（：原未决项消解，rev. 2026-10-09）

**已判（不再列为未决项）**：`rd1`/`rb2`/`rb3` 分类 → reserved（C6，见 §4.5）；窄返回值扩展 → callee canonical / caller 不截断（C5，见 §4.4）；帧指针省略策略 → 条件式 `hasFPImpl` / 默认 SP-only（C7，见 §4.7）。[ADR-0018（C5）][ADR-0018（C6）][ADR-0018（C7）]

**原 §6 未决项（已消解）**：#1 已由用户 2026-10-09 裁定并**写入 `sdd/spec/DADAO-21 §返回值`**（本任务同一变更内改册 + 同步只读锁），故直接引 spec；#2 / #3 在无 spec 依据，**由用户逐条裁定**，标 `[spec-decision]`。消解后口径冻结，供实现**直接引用**。

| # | 项 | 结论（口径） | 来源 |
|---|----|----------------|------|
| 1 | 多返回值 / 聚合返回 | 按**声明顺序**依次占用返回寄存器（第 1 个 → `rd8`/`rb8`/`rf8` 起**递增**：第 2 个 → `rd9`…）；**每 bank 上限 K=8**（`rd8–rd15`/`rb8–rb15`/`rf8–rf15`）；任一 bank 超 8（或无法承载）⇒ **`sret`**（隐藏指针经 `rb16`，其后地址参数自 `rb17` 起） | [DADAO-21 §返回值 §多返回值][DADAO-21 §返回值 §聚合类型返回值] |
| 2 | red zone（128B） | **不采用** | 用户 2026-10-08 裁定（v5 `sdd/spec/` 未提及）[spec-decision] |
| 3 | `i128` 传参 / 返回 | **支持**：RD bank 两连续槽（高半偶号、低半奇号）；返回 `rd8`/`rd9`；`va_arg` 读满两槽；16B 对齐、偶数槽起 | 用户 2026-12-03 裁定（0.9.5）。[spec-decision][ADR-0067（D5）] |

**另收口（原 §5 高级 ABI 边界，非 §6 未决项）**：**聚合传参 / HFA / HPA**——用户 2026-10-09 裁定「B」后已写入 `sdd/spec/DADAO-21 §传参 §聚合类型参数`，口径见 **§6.4**。

### §6.1 多返回值 / 聚合返回值（原 #1）—— 实现依据

- **返回寄存器**：整数 `rd8`、指针 `rb8`、浮点 `rf8`（各 bank 低编号区 `rd8–rd15` / `rb8–rb15` / `rf8–rf15`），**与参数寄存器区（`rd16–rd31` / `rb16–rb31` / `rf16–rf31`）不重叠**。[DADAO-21 §返回值]
- **顺序（ABI 可观测语义）**：多返回值 / 聚合按**声明顺序**依次占用返回寄存器，各 bank **独立、自 8 递增**：第 1 个 → `rd8`（整数）/`rb8`（指针）/`rf8`（浮点），第 2 个 → `rd9`/`rb9`/`rf9`，依次类推。例：`(int x, int y, double* p)` ⇒ `x=rd8`、`y=rd9`、`p=rb8`；`(int a, double* p, float f)` ⇒ `a=rd8`、`p=rb8`、`f=rf8`。[DADAO-21 §返回值 §多返回值]
- **容量口径（K=8，每 bank 计数）**：任一 bank 的返回值占用**至多 8 个**（`rd8–rd15` / `rb8–rb15` / `rf8–rf15`）；**任一 bank 超过 8 个**，或无法用该规则承载 ⇒ **`sret`（隐藏指针）**。原「聚合总大小 ≤2 字 / >2 字（>64 位）」阈值表述**以本「每 bank K=8 计数」为准**（用户 2026-10-09 裁定「K=8」「最多 8 个寄存器」）。[DADAO-21 §返回值 §多返回值][DADAO-21 §返回值 §聚合类型返回值]
- **聚合成员 / 填充 / 位域 / union 口径**：聚合返回按 **C 声明顺序**展开为返回槽序列；struct/array 递归遍历成员，编译器插入的填充（对齐空洞与尾部填充）不是成员、不占槽；指针→RB、`float`/`double`→RF、整数/枚举→RD；具名位域按声明类型作为一个成员占对应 bank 槽（槽值为该位域的声明类型值，窄位域按声明类型的符号性符号/零扩展），匿名/零宽位域不占槽；union 不展开，按 `sizeof(T)` 向上取整 8 字节块全部占 RD 槽（每块 1 槽，末块未覆盖字节以 0 填充），`sizeof(T) > 64`（超 8 块）用 sret；16 字节标量（`long double`/`__float128`、`__int128`/`unsigned __int128`）仍按偶-奇配对规则占两个连续槽。[DADAO-21 §返回值 §聚合类型返回值]
- **`sret` 隐藏指针位置**：作为**隐藏的第一个地址参数**经 **`rb16`** 传入 callee；callee 将返回值写入 `sret_ptr` 指向的地址，返回时 **`rb16` 仍保存该地址**供 caller 读取（⇒ 该隐藏参数占用 `rb16`，后续地址参数自 **`rb17`** 起计数）。[DADAO-21 §返回值 §聚合类型返回值]

### §6.2 red zone（128B）（原 #2）

- **结论**：**不采用** red zone。leaf 函数**不得**假定 `rbsp`（`rb1`）之下存在保留区；callee 除本函数已分配的帧空间外，不拥有 `rbsp` 之下的内存。[spec-decision]
- **来源**：用户 2026-10-08 裁定「不采用」（与其保持一致：v5 `sdd/spec/` 未提及）。v5 `sdd/spec/DADAO-21-ABI` / `DADAO-11-AEE` 全文无 `red zone` / 128B 保留区定义。[spec-decision]

### §6.3 `i128` 传参 / 返回（原 #3；0.9.5 支持）

- **结论**：**支持 `__int128` / `unsigned __int128`**（解除原 `Excluded`）。参数经 **RD bank** 按 16 字节值规则传递：占两个连续槽，**高半字在偶号（低号）槽、低半字在奇号（高号）槽**，配对必须自偶号槽起（游标在奇号槽时先跳 1 槽、需 3 槽；槽位不足则整值走栈、不拆半）。返回值经 **`rd8`/`rd9`**（高半 `rd8`、低半 `rd9`，同序）。`va_arg` 按 §4.2 / §可变参数 的 16 字节值规则读满两槽。[DADAO-21 §传参 §聚合类型参数][DADAO-21 §返回值 §标量类型返回值][DADAO-21 §可变参数][ADR-0067（D5）]
- **栈上**：占两个连续 8 字节槽、16 字节对齐，高半字在低地址。[DADAO-21 §传参 §栈溢出规则]
- **来源**：用户 2026-12-03 裁定「`__int128` 支持」（0.9.5）；spec `§传参` / `§返回值` / `§可变参数` 已同步写入。[spec-decision][ADR-0067（D5）]
- **反转关系**：`ADR-0031 D6` 的「`__int128` 传参/返回不支持」判定由 `ADR-0067 D5` 反转；本合约不改 `ADR-0031` 正文。[ADR-0067（D5）]
- **注**：`DataLayout` 的 `i128:128`（§4.9，C9）是**存储布局**事实；传参/返回现已与之一致。[ADR-0018（C9）]

### §6.4 聚合传参 / HFA / HPA（口径，/ 实现依据）

- **统一槽位上限（用户 2026-10-09 裁定「B」）**：聚合类型（含**通用聚合**、**HFA**、**HPA**）传参**最多消耗 8 个寄存器槽位（64 字节）**；超过上限即改用**间接指针**。[DADAO-21 §传参 §聚合类型参数]
  - **HFA**（同质浮点，全部叶子字段为同一浮点类型）：经 **RF bank** 传递，每个叶子字段占 **1 个 RF 槽位**，自 `rf16` 起递增；叶子字段总数 ≤ 8（占 `rf16–rf23`）。RF 耗尽或 HFA 溢出到栈时，每个叶子占 1 个 8 字节栈槽；`float` 叶子值位于槽 `bytes 4..7`（`bytes 0..3` 填充、不作规定，见 §4.2）。[DADAO-21 §传参 §聚合类型参数][DADAO-21 §传参 §栈溢出规则]
  - **HPA**（同质指针，全部叶子字段为指针类型，指向的具体类型可不同）：经 **RB bank** 传递，每个叶子字段占 **1 个 RB 槽位**，自 `rb16` 起递增；叶子字段总数 ≤ 8（占 `rb16–rb23`）。[DADAO-21 §传参 §聚合类型参数]
  - **通用聚合**（非 HFA/HPA，跨 bank）：`≤ 64 字节` ⇒ 拆分为 **1–8 个 8 字节块**放入 **RD bank**（高位块先入高寄存器；**恰为 16 字节的两块值除外** —— 按 §4.2「高半字在偶号槽、低半字在奇号槽」）；**`> 64 字节` ⇒ 间接指针**（caller 在栈上分配临时空间，callee 经 RB bank 中的指针访问）。**`align > 8` 的通用聚合与 HPA 自偶号槽起**（当前槽位为奇号时跳过奇号槽），所需槽位不足 ⇒ 整值退栈、不拆半；栈上按 `max(8, align)` 对齐、大小按 8 字节向上取整。[DADAO-21 §传参 §聚合类型参数][DADAO-21 §传参 §栈溢出规则][ADR-0031（D6）]
- **判定流程不变**：flatten（递归展开嵌套 struct；`union` 直接判定为不满足）、同质检查、计数检查（叶子字段总数 ≤ 8）。聚合对齐不变；**变参路径改按 `ADR-0031`**（`va_list` 七字段三游标、`va_arg` 按 §4.2 分类与槽数步进、16 字节值按 §4.2 对序）。[DADAO-21 §传参 §聚合类型参数][DADAO-21 §可变参数][ADR-0031（D1/D4）]
- **与返回口径一致**：聚合返回同以「**每 bank 至多 8**」为容量口径（§6.1），聚合传参 8 槽位上限与其统一。[DADAO-21 §返回值 §多返回值][DADAO-21 §返回值 §聚合类型返回值]
- **实现归属**：通用（整数）聚合传参 →；HFA / HPA（RF/RB）传参 →。[DADAO-21 §传参 §聚合类型参数]
- **来源**：用户 2026-10-09 裁定原话「hfa/hpa也调整为：最多消耗 8个寄存器槽位（64字节）」+ 追问通用聚合后答「B，补充spec」（B = 通用/HFA/HPA 统一 8 槽位/64B）；已写入 `sdd/spec/DADAO-21 §传参 §聚合类型参数`（本任务同一变更内改册 + 同步只读锁 `sha256`）。[DADAO-21 §传参 §聚合类型参数]

---

## 附录 A：来源对照

| 本合约 § | 内容 | sdd/spec/ 来源 |
|----------|------|-----------|
| §1.1–§1.5 | 寄存器角色（RD/RB/RF/RA） | `DADAO-21-ABI §寄存器规范` |
| §1.5 | RA 高 16 位/低 48 位模型 | `DADAO-11-AEE §返回地址栈` |
| §1.6 | 可分配 / 不可分配集合 | `DADAO-21-ABI §寄存器规范` + `contract-isa.md §6` |
| §1.7 | 大端序 / 指针宽度 | `DADAO-21-ABI §数据表示` |
| §2.1 | SP/FP、栈向下增长 | `DADAO-21-ABI §寄存器规范`、`DADAO-21-ABI §函数调用规范 §The Stack Frame` |
| §2.2 | `call` 时 SP 16B 对齐 | `DADAO-21-ABI §传参 §栈溢出规则` |
| §2.3 | `call`/`ret` 与 RegRAS | `SimRISC-06 §函数调用`、`§函数返回`；`contract-isa.md §8.6` |
| §3 | 机器可读事实（`sdd/data/abi.yaml`） | `DADAO-21-ABI §寄存器规范`、`§函数调用规范`；`ADR-0018`（C4/C6） |
| §4.1 | 参数寄存器分配（三 bank、独立计数、类型→bank） | `DADAO-21-ABI §传参 §参数寄存器` |
| §4.2 | 标量参数提升（<8B → 8B，符号/零扩展） | `DADAO-21-ABI §传参 §标量参数`；`ADR-0018`（C4） |
| §4.3 | 寄存器溢出 / 栈溢出区（全局声明序单栈区、每槽 8B） | `DADAO-21-ABI §传参 §栈溢出规则`；`ADR-0018`（C4） |
| §4.4 | 返回值（整数→rd8、指针→rb8；窄返回 callee 扩展） | `DADAO-21-ABI §返回值 §标量类型返回值`；`ADR-0018`（C5） |
| §4.5 | callee-saved / caller-saved / CSR | `DADAO-21-ABI §寄存器规范 §RD寄存器`、`§RB寄存器`；`ADR-0018`（C6/C7） |
| §4.6 | `call` `Defs` / `getCallPreservedMask` / `ret` | `ADR-0018`（C16）；`DADAO-21-ABI §返回值 §标量类型返回值` |
| §4.7 | 栈帧布局 / FP 策略 | `DADAO-21-ABI §函数调用规范 §The Stack Frame`；`ADR-0018`（C7） |
| §4.8 | prologue / epilogue（SP-only + FP 两套） | `DADAO-21-ABI §函数调用规范 §The Stack Frame`、`§传参 §栈溢出规则`；`ADR-0018`（C7） |
| §6.3 | `__int128` 传参 / 返回 / `va_arg`（16 字节值口径） | `DADAO-21-ABI §传参 §聚合类型参数`、`§返回值 §标量类型返回值`、`§可变参数` |
| §6.4 | 聚合传参 / HFA / HPA（统一 ≤8 槽位 / 64B；>64B 间接指针） | `DADAO-21-ABI §传参 §聚合类型参数` |

---

## 附录 B：变更记录（版本不变）

- **版本仍 0.9.5**：§6.1 明确聚合返回的成员遍历口径——struct/array 按 C 声明顺序递归展开并跳过编译器填充；具名位域按声明类型作为成员占对应 bank 槽，匿名/零宽位域不占槽；union 不展开，按 `sizeof(T)` 向上取整 8 字节块全部进 RD（≤ 64 字节），> 64 字节用 sret；保留每 bank K=8、16 字节值偶-奇配对与 sret 规则；与 `DADAO-21 §3.4.3` 同步。[DADAO-21 §返回值 §聚合类型返回值]
- **版本仍 0.9.5**：§1.7/§4.2/§6.4 同步 `long double` = IEEE binary128（16 字节、16 字节对齐；`LDBL_MANT_DIG` = 113、`LDBL_MAX_EXP` = 16384、`DECIMAL_DIG` = 36；目标预定义 `__SIZEOF_LONG_DOUBLE__` = 16、`__LDBL_MANT_DIG__` = 113、`__LDBL_MAX_EXP__` = 16384）与 `align > 8` 通用聚合 / HPA 寄存器槽自偶号槽起（跳过奇号槽）规则；与 `DADAO-21 §数据表示 §Fundamental Types`/`§传参 §聚合类型参数`/`§传参 §栈溢出规则` 同步。[DADAO-21 §数据表示 §Fundamental Types][DADAO-21 §传参 §聚合类型参数][DADAO-21 §传参 §栈溢出规则]
- **版本仍 0.9.5**：§2.4 明确线程栈最小尺寸与可用栈——栈顶 64 KiB 为 MemRAS（不属可用栈）、最小可用栈 `PTHREAD_STACK_MIN` = 64 KiB（普通页大小）、默认分配在可用栈之外另加 MemRAS/元数据/guard、`pthread_attr_setstack` 自定义整块区域至少 128 KiB 且 `sp_top = addr+size` 16 字节对齐（否则 `EINVAL`）、`sysconf(_SC_THREAD_STACK_MIN)` 返回 64 KiB；与 `DADAO-21 §3.5` 同步。[DADAO-21 §3.5]
- **版本仍 0.9.5**：§2.4 扩展为进程与线程初始上下文投影——线程栈顶端 64 KiB `[sp_top-0x10000, sp_top)` 为 MemRAS（随 `sp_top` 随机化）、`sp_top = newsp + 0x10010`（`__clone` 预留 16 字节 `func`/`arg` 槽在 MemRAS 之下）、带新栈 `CLONE_THREAD` 子线程 `ra0`/`ra1`–`ra63` 初值、libc/内核/模拟器职责边界、fork 与非 `CLONE_THREAD` clone 的继承边界；与 `DADAO-21 §3.5` 同步。[DADAO-21 §3.5]
- **版本仍 0.9.5**：§4.2/§4.3/§6.4 同步栈上 `float` 右对齐口径——8 字节栈参数槽/保存槽内 `float`（binary32）占 `bytes 4..7`，`bytes 0..3` 为填充、不作规定；适用于命名栈溢出、HFA `float` 叶子栈槽与 `va_arg` 栈路径（C 默认提升 `float→double` 不变），与 RF 槽低 32 位经大端 `stm.o` 保存的位置一致；与 `DADAO-21` 同步。[DADAO-21 §传参 §标量参数][DADAO-21 §可变参数 §大端序 slot 布局]
