# ADR-0004: SimRISC M1 裸机测试机（Test Machine）

**状态**：Accepted（rev. 2026-09-13: D1 内存映射改为核内地址空间模型；rev. 2026-10-06: D2.2/D2.3 启动/加载扩展为 ELF + raw-bin 双路径；rev. 2026-10-07: 新 bootrom 加载模型（与 M4 ELF 路径并存）、`SYS_EXIT` 取代 exit-port、RAM 基址改全 0 + C1 双映射两步；rev. 2026-10-11: RAM 基址改 `0xFC00_0000_0000`（cfx63 段）；rev. 2026-11-02: 测试机几何改由 `spec/Kaiwu` 的 Tiny/Node 两 profile 规定；rev. 2026-11-05: D5.7/D5.8 退出码改为三分 + 指针，见 `## 修订`；同轮全册活 decision 的旧码字面统一改指针（`spec/Kaiwu §7.1`），D3/Consequences 的 guest 分区同步三分；rev. 2026-11-11: guest 分区改为 PASS 仅 `0x00`、FAIL `0x01`–`0x7F`（失败点序号 1–127），见 `## 修订`；rev. 2026-12-01: D5.6 BootROM 对齐 store 由 `ILLI` 改为 `CFXMEM`（`spec/DADAO-12 §5`），见 `## 修订`）
**日期**：2026-09-13
**关联**：ADR-0001（greenfield 重建）、ADR-0003（object ABI / artifact pipeline，`SPEC-005t`）、任务 `SPEC-006t`、`.tao/contracts/contract-isa.md`（SimRISC 0.5.4）、`.tao/contracts/contract-abi.md`（AEE·ABI 0.9.2）、`contracts/legality_rules.yaml`、`contracts/opcodes.yaml`

## Context（背景）

M1 的 QEMU 实现必须在**裸机**（bare-metal）环境执行 ISA 语义/合法性/边界向量：无 OS、无 SEE、无异常向量。测试断言必须完全依赖 **QEMU 进程退出码**或 **guest 可见寄存器状态**，不得依赖 host 日志、QEMU stderr 或超时判定 pass/fail（零 host 依赖约束）。

`spec/`（SimRISC 0.5.4）只定义了部分 ISA 语义：`rb0` 复位值为 `cfx_power_hypv_excp_vector`（SEE 概念，M1 无 SEE）[SimRISC-00 §基址寄存器]、`rf0`（FCSR）位布局 [SimRISC-00 §浮点状态寄存器]、RA 进程入口初值 [SimRISC-00 §返回地址栈]、以及 MALIGN/ILLI/UNDI/IALIGN/RASOF/RASUF 的触发条件与精确异常承诺 [contract-isa §15]。`spec/` **不定义**测试机的内存映射、exit 协议、硬件复位值全集、fault 退出码或启动协议——这些属本 ADR 的**原始架构决策**，均标注「无 spec 依据，架构自定义」。

本 ADR 与 ADR-0003（object ABI / artifact pipeline）配合：ADR-0003 冻结 `.o → objcopy --only-section=.text -O binary → flat binary`，本 ADR 冻结该 flat binary 如何被 QEMU 加载并进入，以及 guest 可见的全部可观测行为。测试机地址图采用 spec 的**核内地址空间模型**（cfxha），整体占用最高段 cfxha 63（power）——见 D1。遗留 `dadao-virt` 内存布局（ROM `0x0010_0000` / UART `0x1000_0000` / RAM `0x8000_0000`）仅作**只读对照**，本 ADR 不沿用。

依赖 oracle：`.tao/contracts/contract-isa.md`（0.5.4，异常/对齐/地址模型）、`.tao/contracts/contract-abi.md`（`SP = rb1`、栈向下增长）、`contracts/legality_rules.yaml`（异常触发条件）。指令助记符一律使用 0.5.4 命名。

## Decision（决策）

### D1 内存映射

M1 测试机（`dadao-m1`）地址图采用 spec 的**核内地址空间模型**（`spec/DADAO-12 §2.1`）：48 位核内地址的高 6 位 `bits[47:42]` 为核芯功能扩展编号（cfxha）。M1 无 cfx、无 MMU，测试机整体占用**最高段 cfxha 63（power）**的核内地址空间 `[0xFC00_0000_0000, 2^48)`——因为硬件复位向量 `cfx_power_hypv_excp_vector` 正位于该段。

| 区域 | 起始 | 结束 | 大小 | 属性 | 说明 |
|------|------|------|------|------|------|
| RAM | `0xffff_0000_0000` | `0xffff_00ff_ffff` | 16 MiB | 读写、可执行 | 测试程序、栈、数据 |
| Exit port | `0xffff_8000_0000` | `0xffff_8000_0007` | 8 B | MMIO，只写 | exit 协议（D3） |
| boot ROM | `0xffff_ffff_0000` | `0xffff_ffff_ffff` | 64 KiB | 只读、可执行 | 复位 trampoline、常量数据；= `cfx_power_hypv_excp_vector` |
| 其余全部地址 | — | — | — | 未映射 | 访问/取指 → 当前运行模式 monitor 的 `CFXMEM`（退出码见 `spec/Kaiwu §7.1`；D5） |

- 所有区域地址均为 48-bit 核内有效地址：`bits[63:48] = 0`，高 16 位在地址计算时被硬件忽略 [contract-isa §1.5]。三个区域与未映射判定均按有效地址低 48 位进行。
- **boot ROM 起址 `0xffff_ffff_0000` 即 spec 的 `cfx_power_hypv_excp_vector`**（cfxha 63 / power，64 KiB）[DADAO-12 §2.1][DADAO-23 §3]。M1 **仅借用该复位地址**作为 boot ROM，**不复现** spec 的复位运行模式（`inner_run_mode=hypv`、`inner_cfx_code=cfx_power`、`inner_cfx_mask=全 1`）等 HBI/SEE 语义（M1 无 SEE/HBI/hypv）。
- RAM 与 Exit port 亦位于 cfxha 63 段内（`bits[47:42]=63`）。`spec/` 的核内地址空间属 cfx 访问域，而 RAM 属 64-bit 物理地址空间；M1 无 MMU（VA=PA）、无 cfx，故测试机把这些地址统一作裸机地址使用——属**测试机约定**，非 spec 的 cfx 语义。
- boot ROM 64 KiB 足以容纳最小 trampoline（D6，实际约 5 条指令）；未使用 ROM 读为零（**全零字现为保留编码**：`OPC-MISC` 子表的 op 为 `0111-0111`（`0x77`）⇒ 全零字若被执行触发 **UNDI**，但 trampoline 会在越过有效代码前跳转离开，见 D6）。（2026-10-01 就地修订：依据 `SPEC-068t`，`OPC-MISC` 编码 `0000-0000`→`0111-0111`；**已经用户逐条确认**）（2026-10-06 注记同步：依据 `ADR-0012 D3.5`，OPC-MISC 子表编码调整——原 `000-000` 指令删除、`fence` 移至 `000-000`（`0x77000000`）、`swym` 移至 `100-010`（`0x77880000`））
- RAM 16 MiB 提供测试程序 + 栈 + scratch 空间；栈位于 RAM 高地址端、向下增长（`SP = rb1`）[contract-abi §2.1]。
- 所有区域边界均 8 B 对齐，因此**任何自然对齐的访问都不会跨越区域边界**（跨边界只可能发生在未对齐访问上，按 D4 归 MALIGN）。
- 「无 spec 依据，架构自定义」：RAM/Exit port 的具体地址、以及「测试机整体占用 cfxha 63 段」均为测试机约定；`spec/` 只规定 cfxha 63 的复位向量 `0xffff_ffff_0000`。

### D2 复位向量与入口点

#### D2.1 硬件复位值（power-on reset）

| 寄存器组 | 复位值 | 依据 |
|----------|--------|------|
| RD `rd0` | `0` | spec：`rd0` 硬连零、只读 [contract-isa §1.3.1] |
| RD `rd1`–`rd63` | `0` | 无 spec 依据，架构自定义（消除未初始化状态的非确定性） |
| RB `rb0` | `0xffff_ffff_0000`（ROM 基址 = `cfx_power_hypv_excp_vector`） | spec：`rb0` 复位初值 = `cfx_power_hypv_excp_vector` [SimRISC-00 §基址寄存器][DADAO-12 §2.1] |
| RB `rb0[63:48]` | `0` | spec：`rb0[63:48]` 恒为 0 [contract-isa §1.3.2] |
| RB `rb1`–`rb63` | `0` | 无 spec 依据，架构自定义 |
| RA `ra0`–`ra63` | `0`（`RACNT` = 0 ⇒ 无有效条目；条目内容全 0；`MRPTR` = 0 ⇒ 仅 RegRAS） | 架构自定义：RegRAS 在进程入口须全零 [contract-isa §1.3.4]；`MRPTR=0` 表示无 MemRAS，M1 调用深度 ≤ 63（RegRAS 容量）故无需 MemRAS |
| RF `rf0` | `0x7FF8_0000_7FC0_0000` | 位布局来自 spec [SimRISC-00 §浮点状态寄存器]；R/W 位复位为 0 属架构自定义 |
| RF `rf1`–`rf63` | `0` | 无 spec 依据，架构自定义 |

（2026-09-30 就地修订：依据 ADR-0012 D7，复位有效性判据表述由「ra[63:48]=0」改为「RACNT = 0」，MemRAS 指针统一称 MRPTR）

**复位 PC（`rb0`）**：M1 直接取 spec 的 `cfx_power_hypv_excp_vector = 0xffff_ffff_0000` 作为复位值（即 boot ROM 基址，D1）[SimRISC-00 §基址寄存器][DADAO-12 §2.1]。M1 **仅借用该地址**，不复现 spec 的复位运行模式（`inner_run_mode=hypv`、`inner_cfx_code=cfx_power`、`inner_cfx_mask=全 1`）等 HBI/SEE 语义（M1 无 SEE/HBI/hypv）。

**`rf0` 复位常量推导**（从 0.5.4 `SimRISC-00 §浮点状态寄存器` 位布局**独立推导**，不照抄任何旧实现）（2026-09-30 就地修订：依据 ADR-0012 D6，舍入位 `[17:16]`→`[33:32]`、SBZ 合并为 `[50:34]`/`[21:5]`）：

| 位域 | 属性 | spec 规定值 | 复位取值 |
|------|------|------------|---------|
| `[63:51]` | 只读 | `0111 1111 1111 1`（13 位）= `0xFFF`，fo 格式 Quiet NaN（符号位 0，E 全 1，尾数最高位 1） | `0xFFF` |
| `[50:34]` | SBZ | 应为零 | `0` |
| `[33:32]` | R/W | 舍入模式 | `0`（复位） |
| `[31:22]` | 只读 | `0111 1111 11`（10 位）= `0x1FF`，ft 格式 Quiet NaN | `0x1FF` |
| `[21:5]` | SBZ | 应为零 | `0` |
| `[4:0]` | R/W | 异常状态（NV/DZ/OF/UF/NX） | `0`（复位） |

组合：`rf0 = (0xFFF << 51) | (0x1FF << 22) = 0x7FF8_0000_0000_0000 | 0x0000_0000_7FC0_0000 = 0x7FF8_0000_7FC0_0000`。
校验：`bits[62:52]` 全 1（fo 指数）、`bit51=1`（fo 尾数最高位）；`bits[30:23]` 全 1（ft 指数）、`bit22=1`（ft 尾数最高位）；其余为 0。

**RF 边界**：M1 **不实现任何 RF 指令语义**（RF 存取/运算、`set.w`、`set.ft`/`set.fo` 等）；执行 RF 编码指令按 D5 触发 **ILLI**。M1 只按上表**确定性复位** `rf0`/`rf1`–`rf63`，保证无浮点状态引发不确定行为。

#### D2.2 加载方法与入口

（2026-10-06 就地修订：依据本 ADR `## 修订` rev. 2026-10-06，**两条路径并存**——新增 ELF 路径并保留 raw-bin 路径；M4 ELF 支持由 `LLVM-056t`/`QEMU-042t` 实现）

- **路径 A —— ELF（M4 新增）**：测试程序可为 **`ET_EXEC` ELF** 镜像；QEMU **解析 `Elf64_Ehdr`/`Elf64_Phdr`**（大端），按 **VA=PA**（D1；`contract-elf §5.2`）把 **`PT_LOAD`** 段装载到其 `p_vaddr` 对应区域（`p_filesz` 字节取自文件，`p_memsz − p_filesz` 的 `.bss` 尾部零填充），**入口取 `e_entry`**（可与 RAM 基址 `0xffff_0000_0000` 不同）。头字段校验依 `contract-elf §1`：`EI_CLASS=ELFCLASS64`、`EI_DATA=ELFDATA2MSB`、`e_machine=EM_DADAO(0x0DA0)`、`e_flags[7:0]=1`。
- **路径 B —— raw-bin（保留；M1–M3 既有路径）**：测试程序以 flat binary 提供，QEMU 不做 ELF 解析、不读取 `e_entry`；入口固定为加载基址。与 ADR-0003 一致：`.o → objcopy --only-section=.text -O binary → flat binary`，无 LLD、无 `ET_EXEC`、无 `e_entry` 加载语义。此路径**不得回归**（M3 `make test-codegen` 依赖）。
- **加载地址 / RAM 基址：`0xffff_0000_0000`**（路径 B 的固定入口；路径 A 中 `.text` 默认链接于该基址，见 `SPEC-104k`）。

#### D2.3 启动协议（冻结；两条路径并存）

（2026-10-06 就地修订：依据本 ADR `## 修订` rev. 2026-10-06，新增单 ELF 启动路径并保留双镜像 raw-bin 路径；标题由「唯一启动协议」改为「启动协议」）

- **路径 A —— 单 ELF（M4 新增）**：`qemu-system-dadao -machine dadao-m1 -kernel image.elf`
  - **入口**：取 ELF `e_entry`（D2.2 路径 A）；段按 `PT_LOAD` + VA=PA 装载。
  - **ROM**：本路径**不使用**外部 `-bios` ROM blob（入口由 `e_entry` 直接给出，无需 ROM trampoline）。
- **路径 B —— 双镜像 raw-bin（保留；M1–M3 既有路径）**：ROM trampoline blob 由 `-bios` 加载，测试 flat binary 由 `-kernel` 加载，**两者必须同时提供**。
  - **命令行**：`qemu-system-dadao -machine dadao-m1 -bios rom.bin -kernel test.bin`
  - **ROM blob 布局**：flat binary，链接基址 `0xffff_ffff_0000`，trampoline 代码位于 blob 偏移 0；加载到 ROM 区域起点。blob 大小上限 64 KiB。
  - **RAM entry**：`0xffff_0000_0000`（固定；trampoline 跳转目标，D6）。
  - 此路径**不得回归**（M3 `make test-codegen` 依赖）。
- **oversize / error 行为（两路径共同）**（2026-10-06 就地修订：扩展至 ELF 段装载越界）：ROM blob > 64 KiB、或 RAM 侧镜像超限（路径 B 的 test binary > 16 MiB；路径 A 的任一 `PT_LOAD` 段装载区间越出映射区域、或含 `.bss` 的 `p_memsz` 超出 RAM 16 MiB）、或缺少必需镜像参数时，QEMU 机器在**启动加载阶段报错并以非零状态退出**，不得静默截断、部分加载或继续执行。此类为**工具/加载错误**，与 guest fault（D4/D5）分属不同层，不参与 `$?` 的 guest 协议。
- **路径 A/B 为 M4 起的可自动化启动路径**；ADR-0003 冻结 flat binary 的生成，本 ADR 冻结其加载与入口。

### D3 Exit Port 协议

> **Superseded by `ADR-0020 D8`**（2026-10-07，经用户授权）——semihosting `SYS_EXIT` 取代 exit-port 作为停机协议；取代声明亦见本 ADR `## 修订` rev. 2026-10-07 `R2`；本节点内正文未改写（rev. 2026-11-05 仅同步 guest 写入值分区，见下）。

- **地址**：`0xffff_8000_0000`，区域 `[0xffff_8000_0000, 0xffff_8000_0007]`，8 B 对齐。
- **宽度**：**恰好 8 字节**，由一条 `st.o`（rrii，RD store，op `0x21`）写入，有效地址须为 `0xffff_8000_0000`。
- **编码**：

  | 写入值低字节 `bits[7:0]` | 含义 |
  |--------------------------|------|
  | `0x00` | PASS——测试成功 |
  | `0x01`–`0x7F` | FAIL——失败点序号 1–127（guest 自定义） |
  | `0x80`–`0xFF` | 机器 fault——测试程序**不得**写入（该段保留给机器产生的 fault 码，D5） |

  **rev. 2026-11-05**：guest 写入值分区同步 `D5.7`/`spec/Kaiwu §7.1`；地址/宽度/编码机制不变。

  **rev. 2026-11-11**：PASS 收窄为 `0x00`、FAIL 扩为 `0x01`–`0x7F`（值 = 失败点序号 1–127），同步 `D5.7`/`spec/Kaiwu §7.1`；地址/宽度/编码机制不变。

  高 56 位（`bits[63:8]`）可用于编码测试编号/调试信息，harness **只检查低字节**。
- **QEMU 行为**（机制级冻结）：
  1. 检测到对 exit port 的 8 B 对齐 store，读出被写入的 8 B 值；
  2. 取低字节 `value & 0xFF` 作为 QEMU 进程退出状态；
  3. 以 clean shutdown 请求退出，并把该退出码传播到 host `$?`。
  4. **写入后立即停止 guest 执行**（`ADR-0011` D4 补充）：exit-port handler 必须在写入退出码后**强制 vCPU 返回主循环**（`cpu_loop_exit()`，即 `longjmp` 回 `cpu_exec` 的 `setjmp` 点），**不再执行任何后续 guest 指令**——保证「**首次写入 exit port 即锁定退出码**」为确定性行为。仅置 `exit_request`/`EXCP_INTERRUPT`（`cpu_exit()`）**不足**：外层 `cpu_exec` 循环不会停止，后续指令（FAIL store / UNDI 终止符）仍会覆盖退出码（实测 40 次中 5 次不一致，见 `ADR-0011` Context）。
  实现使用**带退出码**的 API/设备机制（如 `qemu_system_shutdown_request_with_code(reason, code)` 或等价机制），**不使用**不携带退出码的 `qemu_system_shutdown_request()`。最终 API 以锁定的 QEMU baseline 为准（ADR-0002/组件锁）；Phase 3 bringup 必须增加**进程级验收测试**，对 guest 经 exit port 写入 `0x00`/`0x01`/`0x7F` 及 `0x80`–`0xFF` 段内的若干值，分别验证 host 观察到**完全相同**的 8-bit status。该 bringup 测试直接验证「读 8 B → 取低字节 → 传播到 `$?`」机制对**任意 8 位值**的忠实传播；它与下述「测试程序不得写 `0x80`–`0xFF`」的**约定**不冲突——约定用于保证常规测试的 `$?` 分区无歧义，bringup 测试在已知写入来源的前提下单独验证机制。
- **非 8B 访问**：对 exit port 的 `st.b`/`st.w`/`st.t`、多寄存器 store（`stm.*`）、以及任何 load（`ld.*`）→ **ILLI**（退出码见 `spec/Kaiwu §7.1`）。理由：opcode 合法（非保留编码），违反的是 MMIO 区域的访问种类/宽度约束，属**非法操作数/非法访问**（ILLI），而非未识别编码（UNDI 仅用于 ISA 表空白单元格）。
- **零 host 依赖**：harness 运行 `qemu-system-dadao -machine dadao-m1 -bios rom.bin -kernel test.bin` 并检查 `$?`；`0x00` = pass，`0x01`–`0x7F` = fail，`0x80`–`0xFF` = fault。pass/fail 判定**只依赖 `$?`**，不做日志解析、不读 stderr。harness 另设**墙钟超时兜底**（默认 **9 s**，可经环境变量覆盖）：超时即杀掉 QEMU 并记为 **harness 错误（inconclusive）**，**不**参与 guest pass/fail 判定。该超时仅用于防止死循环/不终止的测试永久挂起 harness，不违反零 host 依赖原则。

### D4 MALIGN 可观测行为

MALIGN 为精确异常 [contract-isa §15.2][contract-isa §3.1.1]。M1 无 OS 异常向量，本 ADR 选择 **QEMU 直接把 fault 映射为退出码**（不安装 handler，D6）。

- **退出码**：MALIGN 的退出码按 **monitor 段**编码（`bit3:0` = DADAO 异常位索引 12），完整范围/位域见 `spec/Kaiwu-测试机运行环境.md §7.1`。所有 M1 对齐异常（16/32/64 位；byte 天然对齐不触发）统一归 MALIGN：`ld.sw`/`st.w`/`ld.uw`/`ldm.sw`/`ldm.uw`/`stm.w`（2 B）、`ld.st`/`st.t`/`ld.ut`/`ldm.st`/`ldm.ut`/`stm.t`（4 B）、`ld.o`/`st.o`（RD/RB/RA）、`ldm.o`/`stm.o`（8 B）[contract-isa §3.1.1][contract-isa §3.1.2][contract-isa §3.2][contract-isa §3.3]。
- **退出时 guest 可见状态**（精确异常承诺）：
  - **faulting PC**：`rb0` = 触发异常的指令地址（PC 未前进到下一指令）。
  - **目标寄存器不提交**：目的寄存器（RD/RB/RA）**不被写入**；源操作数可能已被读取，但无任何架构状态提交。
  - **内存不提交**：store 类指令不产生内存写。
  - 其余 RD/RB/RA/RF 状态与异常前一致。
- **测试断言方式**：常规断言由 `$?` 命中 MALIGN 退出码判定（码值见 `spec/Kaiwu §7.1`）；如需验证精确状态（faulting PC / 不提交），使用**机器可读的 guest 寄存器读取路径**：QEMU GDB stub（`-S -gdb tcp::<port>` + GDB batch `info registers`）或 QMP（`human-monitor-command {"command-line":"info registers"}`），由 harness 解析寄存器值。该路径读取的是 guest 寄存器状态，**不是** host 日志/stderr/超时，满足零 host 依赖约束。

### D5 ILLI / UNDI / SBZ / IALIGN / RASOF / RASUF 可观测行为

与 D4 同构：QEMU 直接把 fault 映射为退出码，无 handler，目的寄存器不提交，`rb0` = faulting PC，无内存提交。

#### D5.1 ILLI（非法指令；退出码见 `spec/Kaiwu §7.1`）

触发集合（`spec/` 语义见 [contract-isa §15.1]；机器层附加项标注「架构自定义」）：

- `rd0` 作为目的（除 rrrr 双目的允许一个为 rd0、`ret rd0, 0` 外）；`rb0` 作为目的 [contract-isa §1.3.1][contract-isa §1.3.2]。
- 多寄存器指令 `immu6 = 0`、或起始寄存器 + `immu6 > 64`（超出 rd63/rb63/ra63）[contract-isa §3.1.2][contract-isa §3.2][contract-isa §4.2][contract-isa §3.3]。
- `ld`/`st`（RD）目的 `rdha` 为 `rd0`；`ld.o`/`st.o`/`ldm.o`/`stm.o`（RB）`rbha` 为 `rb0` [contract-isa §3.1.1][contract-isa §3.2]。
- 移位量 `shamt > N`；扩展起始位 `hd > N` [contract-isa §6.4.1][contract-isa §6.4.2]。
- 除法除数为零；`div.s` 的 `INT_MIN ÷ −1` [contract-isa §6.1.5]。
- `add.uo`/`add.so`/`sub.uo`/`sub.so`/`mul.uo`/`mul.so` 双目的同时为 `rd0`，或为同一非 `rd0` 寄存器 [contract-isa §6.1.1][contract-isa §6.1.4]。
- 固定位宽算术/比较/乘除余指令 `rdhb` 为 `rd0` [contract-isa §6.1.2][contract-isa §6.2.2][contract-isa §6.1.5]。
- **32 位全零字 `0x00000000` 现为保留编码 ⇒ UNDI**；原 `op = 0x77` 的专门非法指令已删除（`ADR-0012 D3.5`），其原编码字 `0x77000000` 现为 `fence`（`scope: excluded`，decode ILLI）[contract-isa §13.5][contract-isa §14.1]。
- **SBZ 字段非零**（见 D5.3）。
- **M1 排除但 0.5.4 已定义的编码**（架构自定义）：RF 指令（RF 存取/运算、`set.w`、`set.ft`/`set.fo`）、LR-SC 原子指令（`lr_*.o`/`sc_*.o`）、特权 cfx 指令（`cfx2rd`/`cfx2rc`/`cfxld`/`cfxst`/`escape`/`trap`）[contract-isa §9][contract-isa §14.2][contract-isa §14.3]。理由：这些编码在 0.5.4 中**已定义**（非保留单元格），但 M1 机器不实现，执行即非法指令（ILLI）；UNDI 专用于架构显式留空的编码。
- **机器访问约束违反**（架构自定义）：对 exit port 的非 8 B/多寄存器 store 与任何 load；完整判定见 D5.6 矩阵。（对 BootROM 的 store 不是 ILLI，属核内地址空间非法访问 ⇒ `CFXMEM`，见 D5.6。）

#### D5.2 UNDI（未定义指令；退出码见 `spec/Kaiwu §7.1`）

- 执行 QFC 主表或 MISC 子表中**空白单元格**（reserved 编码）[contract-isa §2.7][contract-isa §2.9][contract-isa §13.4]。
- UNDI 与 ILLI 的边界：**编码未定义** → UNDI；**编码已定义但操作数/访问非法** → ILLI [contract-isa §13.5]。

#### D5.3 SBZ 字段非零 → ILLI（退出码见 `spec/Kaiwu §7.1`）

**无 spec 依据，架构自定义**（`spec/` 未规定 SBZ 非零的异常类型）。理由：

- SBZ 出现在**已知合法 opcode** 内部：指令格式已被识别，只是「应为零」的字段非零。
- 这类比**非法操作数**（ILLI），而非未识别编码（UNDI）。汇编器可静态拒绝 SBZ 违例（如同拒绝 `rd0` 目的）。
- UNDI 保留给架构**显式留空**的 opc/opx 单元格；SBZ 是已定义单元格上的字段约束。

M1 范围内的 SBZ 字段示例：`fence` 的 `immu18 bits[17:4]` [contract-isa §14.1]、移位指令中 shamt 位域之外的高位（如 `shl.ub` 的 `hd[5:3]`、`shl.uw` 的 `hd[5:4]`）[contract-isa §6.4.1]。

#### D5.4 IALIGN（取指未对齐；退出码见 `spec/Kaiwu §7.1`）

- 取指时 `PC[1:0] ≠ 00` → IALIGN [contract-isa §2.1]。
- 精确异常：不提交任何架构状态，`rb0` = 未对齐的取指地址。

#### D5.5 RASOF / RASUF（退出码见 `spec/Kaiwu §7.1`）

（2026-09-30 就地修订：依据 ADR-0012 D7，取消 MemRAS 引用计数并重定义 RASOF/RASUF 判据）

- **RASOF**：压栈**需溢出**（`RACNT == 63`）且 **MemRAS 未启用**（`MRPTR == 0`）。**MemRAS 容量耗尽不由硬件检测**（交 OS）。[contract-isa §8.6.1]
- **RASUF**：弹栈时栈顶无效（`RACNT > 0` 且栈顶递归计数 = 0）；或 RegRAS 与 MemRAS 均空（`RACNT == 0` 且 `MRPTR == 0`）；或 MemRAS 弹出条目无效（递归计数 = 0）。[contract-isa §8.6.2]
- 二者均为精确异常：RA 寄存器保持异常前状态（push/pop 未提交），`rb0` = 触发异常的 `call`/`ret` 指令地址 [contract-isa §1.3.4][contract-isa §15.2]。
- 退出码按 monitor 段编码，RASOF/RASUF 的异常位索引见 `spec/Kaiwu §7.1`；三分结论见 D5.8。

#### D5.6 内存区域 × 访问种类/宽度 矩阵（含 fault 优先级）

**判定优先级**（依次判定，先命中先返回）：
1. **地址映射**：有效地址不在 ROM/Exit/RAM 任一区域 → **`CFXMEM`**（未映射访问/取指归当前运行模式 monitor，见 `spec/Kaiwu §7.1`）；取指仅 ROM/RAM 有效，其余（含 exit port）→ `CFXMEM`。
2. **对齐**：映射内且访问宽度未自然对齐 → **MALIGN**。
3. **访问种类/宽度约束**：映射内、对齐，但违反该区域约束 → 该区域指定的 fault（BootROM store ⇒ `CFXMEM`；Exit port 违反 ⇒ `ILLI`）。
4. 否则执行访问。

| 区域 \ 访问 | 取指 | 对齐 load | 对齐 store | 未对齐 load/store |
|------------|------|----------|-----------|------------------|
| boot ROM `0xffff_ffff_0000`–`0xffff_ffff_ffff`（64 KiB，只读） | 允许（`PC[1:0]≠0` → IALIGN） | 允许（任意宽度） | **`CFXMEM`**（只读核内区，`DADAO-12 §5`） | **MALIGN** |
| Exit port `0xffff_8000_0000`–`0xffff_8000_0007`（8 B，只写） | 不允许 → `CFXMEM` | **ILLI**（只写区域） | 仅 8 B 对齐 `st.o` → 正常退出（D3）；非 8 B `st.b/w/t` 或 `stm.*` → **ILLI** | **MALIGN** |
| RAM `0xffff_0000_0000`–`0xffff_00ff_ffff`（16 MiB，读写） | 允许（`PC[1:0]≠0` → IALIGN） | 允许（任意宽度） | 允许（任意宽度） | **MALIGN** |
| 其余（未映射） | `CFXMEM` | `CFXMEM` | `CFXMEM` | `CFXMEM` |

- 因所有区域边界 8 B 对齐，**对齐访问永不跨区域边界**；跨边界只可能由未对齐访问触发，按优先级 2 归 MALIGN。
- 「Exit port load → ILLI」「Exit port 非 8 B/multi → ILLI」「取指到 exit port/未映射地址 → `CFXMEM`」均为**无 spec 依据，架构自定义**（`spec/` 不定义物理区域访问种类）。
- **BootROM store → `CFXMEM` 有 spec 依据**：BootROM 属 `cfx_power`（cfxha 63）的核内地址空间（`spec/DADAO-12 §2.1`），「对核内地址空间进行非法访问时，会触发对应核芯功能扩展的 `CFXMEM` 异常」（`spec/DADAO-12 §2.1` + `§5`）；只读区写入属非法访问，归 `CFXMEM`、`cause_info` = 被访问地址。ROM 的对齐 load/取指仍按上表允许。

#### D5.7 区分 fault 与正常 exit

退出码分区（见 D5.8）：`0x00` = PASS，`0x01`–`0x7F` = FAIL（值 = 失败点序号 1–127；均来自 exit port），`0x80`–`0xFF` = 机器 fault 段。harness 判定：`$?` 为 `0x00` 即 pass；落在 FAIL 区间为 fail；`$? ≥ 0x80` 视为 fault/协议外。期望 fault 但得到 guest 段值则报失败。测试程序**不得**向 exit port 写入 `0x80`–`0xFF`，以保持该分区无歧义。

#### D5.8 Exit code 汇总

机器 fault 退出码采用**三分**：guest pass（`0x00`）、guest fail（`0x01`–`0x7F`，值 = 失败点序号 1–127）、机器 fault（`0x80`–`0xFF`）。机器 fault 再按来源分段：其它 cfx 段（`0x80`–`0xBF`，`bit5:0` = `cfxHA`）与 monitor 段（`0xC0`–`0xFF`，`bit5:4` = 运行模式、`bit3:0` = DADAO 异常位索引）。完整位域、monitor 的 11 个异常位索引，以及 `CFXTRAP`/`CFXESC` 进入目标/当前 cfx 时的编码见 `spec/Kaiwu-测试机运行环境.md §7.1`。[ADR-0020 D15]

- 本决策只保留三分与分段结论；**不再维护逐码表，也不再定义从 spec cause 位派生退出码的公式**。具体码值、位域与落点以 `spec/Kaiwu` 为唯一正文。

### D6 测试签名规范

#### D6.1 fault 如何 surface：QEMU 直接映射 fault → exit code

M1 **不安装、也不支持 guest 异常 handler**：无 SEE 异常向量、无异常 ABI（异常入口/返回/保存恢复属 M2+）。本 ADR 冻结「QEMU 检测到 fault 即以对应退出码直接退出」。理由：避免预设未来异常模型，符合 M1 最小化；且 handler 方案需要定义 handler 地址、fault info 结构、返回机制，均依赖 M1 不具备的异常 ABI。注意：spec 的 `trap`/`escape` 是**特权 cfx 陷入/退出指令**，与本 ADR 的异常 handler 机制无关；M1 不实现 cfx，执行它们按 D5.1 归 **ILLI**，不构成任何陷入/处理路径。

#### D6.2 语义测试 pattern

寄存器约定：`rb16` = exit port 地址，`rd16`/`rd17`/`rd18` = 被测/期望/比较结果（目的绝不用 `rd0`，否则 ILLI）。逐条地址手算：

```asm
; 入口 _start（0xffff_0000_0000）：rb0=0xffff_0000_0000，rb1=0xffff_00ff_0000（trampoline 设栈），
;   rb2=0xffff_0000_0000，其余 RD/RB/RA=0，rf0=0x7FF8_0000_7FC0_0000（D2）。

; 1. 构造 exit port 地址 rb16 = 0xffff_8000_0000
;    set.zw rb16, wp2, 0xffff：写 wyde2（bits[47:32]）=0xffff，其余 48 位清 0 → 0xffff_0000_0000
;    or.w  rb16, wp1, 0x8000：wyde1（bits[31:16]）|= 0x8000 → 0xffff_8000_0000
set.zw  rb16, wp2, 0xffff      ; rb16 = 0xffff_0000_0000
or.w    rb16, wp1, 0x8000      ; rb16 = 0xffff_8000_0000

; 2. 被测：rd16 = 42，再就地加 7 → 49
set.zw  rd16, wp0, 42          ; rd16 = 0x2A（set.zw 写 wyde0，其余清 0）
add.si  rd16, 7                ; rd16 = 42 + 7 = 49（riii 就地全 64 位加）

; 3. 期望值 rd17 = 49
set.zw  rd17, wp0, 49          ; rd17 = 0x31

; 4. 比较：cmp.so rd18, rd16, rd17 → rd18 = cmp(rd16, rd17)（-1/0/1，orrr）
cmp.so  rd18, rd16, rd17       ; 相等时为 0；目的 rd18≠rd0
br.nz {rd18}?, [rb0, fail] ; rd18 != 0 → 跳 fail

; 5. PASS：写 0 到 exit port（rd0 恒为 0，直接作源）
st.o rd0, [rb16, 0] ; mem64[0xffff_8000_0000] = 0 → host $? = 0x00

fail:
set.zw  rd16, wp0, 1           ; rd16 = 1
st.o rd16, [rb16, 0] ; mem64[0xffff_8000_0000] = 1 → host $? = 0x01
```

#### D6.3 异常测试 pattern

```asm
; 1. 构造 exit port 地址 rb16 = 0xffff_8000_0000
set.zw  rb16, wp2, 0xffff
or.w    rb16, wp1, 0x8000      ; rb16 = 0xffff_8000_0000

; 2. 构造 RAM 基址 rb17 = 0xffff_0000_0000
set.zw  rb17, wp2, 0xffff      ; rb17 = 0xffff_0000_0000

; 3. 触发 MALIGN：8B load 到 0xffff_0000_0001（非 8B 对齐）
ld.o rd16, [rb17, 1] ; 有效地址 = 0xffff_0000_0000 + 1 = 0xffff_0000_0001 → MALIGN → host $? = MALIGN 退出码（见 `spec/Kaiwu §7.1`）

; 4. 若执行到此，说明 fault 未发生 → FAIL
set.zw  rd16, wp0, 1           ; rd16 = 1
st.o rd16, [rb16, 0] ; host $? = 0x01
```

harness 期望 `$?` 命中 MALIGN 退出码（monitor 段，见 `spec/Kaiwu §7.1`）；得到 `0x00`–`0x7F` 表示 fault 未发生。若需验证 `rb0` = faulting PC 与目的寄存器未提交，使用 D4 的 GDB/QMP 寄存器读取路径。

ILLI 测试 pattern（以 `fence` 指令为例——`scope: excluded`，decode ILLI）：

```asm
; 1. 构造 exit port 地址 rb16 = 0xffff_8000_0000
set.zw  rb16, wp2, 0xffff
or.w    rb16, wp1, 0x8000      ; rb16 = 0xffff_8000_0000

; 2. 触发 ILLI：fence cfx0, 0x1000（op=0x79；hb=immu18[17:12]=1 非零 ⇒ ILLI）
fence   cfx0, 0x1000           ; → ILLI → host $? = ILLI 退出码（见 `spec/Kaiwu §7.1`）

; 3. 若执行到此，说明 fault 未发生 → FAIL
set.zw  rd16, wp0, 1
st.o rd16, [rb16, 0] ; host $? = 0x01
```

harness 期望 `$?` 命中 ILLI 退出码。RASOF/RASUF、UNDI、IALIGN 的测试同构：构造触发条件后断言对应 fault 退出码（码值见 `spec/Kaiwu §7.1`）。

#### D6.4 ROM trampoline

```asm
; ROM trampoline — flat blob 链接于 0xffff_ffff_0000，由 QEMU -bios 加载。
; 入口：rb0=0xffff_ffff_0000（reset vector = cfx_power_hypv_excp_vector），其余寄存器=0（D2）。

; 1. 设栈指针 rb1（SP/rbsp）到 RAM 高地址端附近
;    set.zw rb1, wp2, 0xffff → 0xffff_0000_0000；or.w rb1, wp1, 0x00ff → 0xffff_00ff_0000
set.zw  rb1, wp2, 0xffff       ; rb1 = 0xffff_0000_0000
or.w    rb1, wp1, 0x00ff       ; rb1 = 0xffff_00ff_0000（RAM 顶部 0xffff_00ff_ffff 附近）

; 2. 构造 RAM 入口地址 rb2 = 0xffff_0000_0000
set.zw  rb2, wp2, 0xffff       ; rb2 = 0xffff_0000_0000

; 3. 绝对跳转（rrii）：Addr = rbha + rdhb + (imms12<<2) = rb2 + rd0 + 0 = 0xffff_0000_0000
;    ROM→RAM 相距 0x0000_ffff_0000（≈4 GiB），远超 jump imms24（PC 相对 ±32 MiB）范围，
;    故必须先构造绝对 RB 地址再用 rrii jump。
jump [rb2, rd0, 0i] ; PC ← 0xffff_0000_0000
```

#### D6.5 三个入口时刻的状态（冻结）

| 时刻 | `rb0` | 其他寄存器 |
|------|-------|-----------|
| power-on reset（执行任何指令前） | `0xffff_ffff_0000` | `rd0`–`rd63`=0；`rb1`–`rb63`=0；`ra0`–`ra63`=0；`rf0=0x7FF8_0000_7FC0_0000`；`rf1`–`rf63`=0（D2） |
| ROM 第一条指令（在 `0xffff_ffff_0000` 执行时） | `0xffff_ffff_0000` | 同 power-on reset |
| RAM `_start` 第一条指令（在 `0xffff_0000_0000` 执行时） | `0xffff_0000_0000` | `rb1=0xffff_00ff_0000`（SP）、`rb2=0xffff_0000_0000`，其余 RB=0；RD/RA/RF 同 power-on reset |

- `rb0` 在指令执行时等于**当前指令地址**（PC 语义）[contract-isa §1.3.2]；`_start` 第一条指令 retire 后 `rb0` 变为 `0xffff_0000_0004`。
- trampoline 修改过的 `rb1`/`rb2` 使「`_start` 时除 `rb1`/`rb2` 外其余 RB 为 0」成立；测试程序可依赖 D6.5 冻结状态。

## Rationale（理由）

- **内存映射采用核内地址空间模型**：M1 无 cfx、无 MMU，测试机整体占用最高段 cfxha 63（power）的核内地址空间，使 boot ROM 正好落在 spec 的硬件复位向量 `cfx_power_hypv_excp_vector = 0xffff_ffff_0000`，从而 `rb0` 复位值**直接符合 spec**、无需偏离。RAM/Exit port 作为测试机约定放在同一段内的独立地址（`0xffff_0000_0000` / `0xffff_8000_0000`），三者互不重叠且 8 B 对齐。遗留 `dadao-virt`（ROM `0x0010_0000`/UART `0x1000_0000`/RAM `0x8000_0000`）仅作只读对照，v5 不沿用。
- **raw-bin 与 ELF 双路径并存（2026-10-06 就地修订：依据本 ADR `## 修订` rev. 2026-10-06）**：M1–M3 的 **raw-bin 双镜像**路径继续保留——D1 要求 ROM 容纳最小 trampoline、D6 需要 ROM trampoline，由 `-bios` 提供外部 ROM blob 使 QEMU 机器保持简单，且不必把 ISA 二进制内建进 QEMU 源码；与 ADR-0003 一致，测试产物是 `.o → objcopy .text → flat`，由 `-kernel` 加载到 RAM 基址、从该基址进入，`e_entry` 不参与；此路径为 M3 `make test-codegen` 所依赖，**不得回归**。M4 引入 DADAO LLD（`ADR-0019`）产出 `ET_EXEC` ELF 后，**新增单 ELF 路径**（D2.2 路径 A / D2.3 路径 A）：QEMU 解析 `Ehdr`/`Phdr`、按 VA=PA 装载 `PT_LOAD` 段、以 `e_entry` 进入——因入口由 `e_entry` 直接给出，该路径默认不提供外部 `-bios` ROM。两条路径并存，使既有 raw-bin 向量与 M4 ELF 向量各有自然启动方式，不为一个目标牺牲另一个。
- **直接 exit 而非 handler**：无 OS 时 handler 方案需要 handler 地址、fault info 布局与返回机制，依赖 M1 没有的异常 ABI；直接退出更简单、可自动化，且不预设未来异常模型。M1 中 `trap`/`escape` 等特权 cfx 指令**不提供陷入/退出机制**，按 D5.1 归 **ILLI**，同样走直接退出路径。
- **fault 码与 guest 码分区**：`0x00`–`0x7F` 为 guest（pass/fail），`0x80`–`0xFF` 为机器 fault（再分「其它 cfx」与「monitor」两段）；使 `$?` 单值即可无歧义区分 pass/fail/fault，满足零 host 依赖；分段/位域见 `spec/Kaiwu §7.1`。
- **fault 码沿用 spec 的异常原因索引**：`spec/` 定义异常原因 `excp cause id = 1<<n`（ILLI=8、UNDI=9、RASOF=10、RASUF=11、MALIGN=12、IALIGN=13）[DADAO-12 §cfx_umon 异常原因表][DADAO-13 §HEE 异常原因表]；monitor 段的 `bit3:0` 取该异常位索引，使测试机 fault 码**可回溯到 spec**，而非任意编号。未映射访问与 A/D 回写失败统一归 monitor 的 `CFXMEM`；完整位域见 `spec/Kaiwu §7.1`。
- **SBZ → ILLI 而非 UNDI**：SBZ 是已识别 opcode 内的字段约束，类比非法操作数；UNDI 专用于架构留空编码。
- **M1 排除但已定义的编码 → ILLI**：编码在 0.5.4 中已定义（非留空），机器不实现即非法指令；与「UNDI = 空白单元格」的契约定义一致。
- **非 8B exit port 访问 → ILLI**：opcode 合法，违反 MMIO 宽度/种类约束属非法操作数，不是未识别编码；修正了将 MMIO 宽度违规误归 UNDI 的旧做法。
- **RF 仅复位不实现**：M1 排除 RF 指令语义；按 spec 位布局确定性复位 `rf0`，避免未初始化浮点状态导致不确定行为，同时不引入 RF 指令实现。
- **`rf0` 常量独立推导**：从 0.5.4 `SimRISC-00 §浮点状态寄存器` 的位段直接组合（只读 QNaN 位固定、SBZ 与 R/W 位复位为 0），得到 `0x7FF8_0000_7FC0_0000`，不照抄任何旧实现的常量。
- **保留区显式 fault**：未映射访问给出确定的 `CFXMEM` 退出码（见 `spec/Kaiwu §7.1`），而非静默 no-op/host abort/超时。

## Consequences（影响）

- **零 host 依赖成立**：所有 pass/fail/fault 分类均可由 `$?` 判定；精确异常状态（faulting PC、不提交）由机器可读的 guest 寄存器读取路径（GDB/QMP）验证，不依赖日志/stderr/超时。
- **下游约束**：QEMU `hw/dadao/` 机器须实现本 ADR 的内存映射、复位值、exit port、fault→退出码映射与**双路径加载（raw-bin 双镜像 + ELF 单镜像，D2.2/D2.3）**；test harness/向量须按 `0x00` / `0x01`–`0x7F` / `0x80`–`0xFF` 分区断言（具体 fault 码见 D5.8）；测试程序不得向 exit port 写 `0x80`–`0xFF`。
- **诊断局限**：退出码只编码 fault 类别，不编码 faulting 地址/操作数；需要精确 PC/状态验证的测试须使用 D4 冻结的寄存器读取路径。
- **`rb0` 复位符合 spec**：`rb0` 复位取 `cfx_power_hypv_excp_vector = 0xffff_ffff_0000`（= boot ROM 基址），与 spec 一致；M1 仅借用该地址，不复现 hypv 复位运行模式等 HBI/SEE 语义。
- **架构自定义项**：RAM/Exit port 的具体地址、「测试机整体占用 cfxha 63 段」、复位值（`rd1`–`rd63`/`rb1`–`rb63`/`ra*`/`rf0` 的 R/W 位/`rf1`–`rf63`）、退出码、SBZ→ILLI、MMIO 访问矩阵均无 `spec/` 依据；若未来 `spec/` 给出规定，须修订本 ADR。
- **SBZ = ILLI 为前瞻性决策**：若 `spec/` 后续规定 SBZ → UNDI，须修订。
- **与 ADR-0003 / ADR-0019 一致（两条端到端路径）**（2026-10-06 就地修订：依据本 ADR `## 修订` rev. 2026-10-06）：**raw-bin 路径**——ADR-0003 冻结 object → flat 的转换（无 LLD/`ET_EXEC`/`e_entry` 加载），本 ADR 冻结 flat → QEMU 的加载/入口（入口固定基址）；**ELF 路径**——ADR-0019 冻结 M4 重定位（`SHT_RELA`/`R_DADAO_*`），DADAO LLD 产出 `ET_EXEC`，本 ADR 冻结 ELF → QEMU 的加载/入口（按 `PT_LOAD` + VA=PA 装载、入口取 `e_entry`）。两条端到端路径并存。
- **RF 指令不可用**：M1 测试程序不得执行 RF 指令（执行即 ILLI）；RF 支持留后续阶段。

## 状态说明

**Accepted**（2026-09-13 首次评审通过；rev. 2026-09-13 经用户授权就地修订，见 `## 修订`）。决策变更时新增 ADR 或标注 `Superseded`，不直接改写已 `Accepted` 的决策。评审确认项：D1–D6 全覆盖且无未决项、fault/exit 码分区无歧义、rf0 常量位段推导可独立复核、双镜像启动协议与 ADR-0003 一致、MMIO × 访问矩阵对每个组合给出确定结果。

## 修订

**rev. 2026-09-13（用户决定）**：D1 内存映射由「遗留 `dadao-virt` 布局（ROM `0x0010_0000` / Exit `0x1000_0000` / RAM `0x8000_0000`）」改为「**核内地址空间模型**：测试机整体占用最高段 cfxha 63（power），RAM `0xffff_0000_0000`（16 MiB）、Exit port `0xffff_8000_0000`（8 B）、boot ROM `0xffff_ffff_0000`（64 KiB，= `cfx_power_hypv_excp_vector`）」。

- **动机**：与 spec 的核内地址空间模型（`DADAO-12 §2.1`，`bits[47:42]` = cfxha）一致，并让 boot ROM 落在 spec 的硬件复位向量 `cfx_power_hypv_excp_vector` 上——`rb0` 复位值随之**符合 spec**，消除原「偏离 spec」的架构自定义。
- **变更范围**：D1 地址图；D2.1 `rb0` 复位值（`0x0010_0000`→`0xffff_ffff_0000`）及其依据；D2.2 加载地址、D2.3 ROM blob 链接基址/RAM entry；D3 exit port 地址；D5.6 矩阵地址；D6.2–D6.5 示例与入口状态；Rationale/Consequences 相关表述。**D2 其余复位值、D3 协议语义、D4/D5 fault 语义、D6 测试 pattern 结构均不变。**
- **RAM 容量**：128 MiB → **16 MiB**（M1 单 TU 测试足够）。
- **exit port 宽度**：仍为**恰好 8 字节**（`st.o`），不变。
- **地址构造**：新地址高 wyde 全为 `0xffff`，示例用 `set.zw rbha, wp2, 0xffff` + `or.w rbha, wp1, immu16` 逐 wyde 构造（`0xffff` 在 wyde2）。
- **流程说明**：本 ADR 于 2026-09-13 刚 `Accepted` 且尚无实现依赖，按用户明确决定**就地修订并加本修订说明**（`adr-authoring.md` 一般规则为「不直接改写已 `Accepted` 的决策」，此处为经授权的例外；`**状态**` 行已标 `rev. 2026-09-13`）。

**rev. 2026-09-13（用户决定）：D3 零 host 依赖补充「harness 墙钟超时兜底」**：pass/fail 仍只由 `$?` 判定；harness 另设默认 **9 s**（可经环境变量覆盖）的墙钟超时，超时即杀掉 QEMU 并记为 **harness 错误（inconclusive）**，**不**参与 guest pass/fail。原 D3「无超时」措辞改为上述机制（与 Context「不得用超时判定 pass/fail」一致）。

**rev. 2026-09-13（用户决定）：D4/D5 机器 fault 退出码改为由 spec cause 位派生**：机器 fault 退出码改为 **`0x80 | spec_cause_bit_index`**——ILLI=`0x88`、UNDI=`0x89`、RASOF=`0x8A`、RASUF=`0x8B`、MALIGN=`0x8C`、IALIGN=`0x8D`（原为 `0x81`–`0x86`，与 spec 位序无对应）；unmapped=`0x87`（测试机约定，与 spec cause 位无关）。依据 `spec/DADAO-12:408-413`（cfx_umon 异常原因表）/`spec/DADAO-13:38-43`（HEE 表）的 `excp cause id = 1<<n`。D4、D5.1–D5.6、D5.8 码表与 D6 示例同步更新。

**rev. 2026-09-30（术语统一，`SPEC-058t`）**：D5.3「minor-opcode」→「opx」、D6.3「minor-opcode」→「opx」（就地措辞修订，decision 语义不变）。

**rev. 2026-10-06（用户 2026-10-06 逐条确认，`SPEC-107t`）**：加载与启动协议由「**仅** flat binary / 唯一双镜像 raw-bin」**扩展为「ELF 与 raw-bin 双路径并存」**，以支持 M4 引入的 DADAO LLD 链接 + ELF 产物。

- **D2.2 加载方法与入口**：新增 **ELF 路径**——QEMU 解析 `Elf64_Ehdr`/`Elf64_Phdr`（大端），按 **VA=PA** 装载 **`PT_LOAD`** 段（`p_filesz` 数据 + `.bss` 零填充），**入口取 `e_entry`**；**保留** raw-bin 路径（`.o → objcopy --only-section=.text -O binary → flat binary`，入口固定加载基址 `0xffff_0000_0000`）。
- **D2.3 启动协议**：新增 **单 ELF** `-kernel image.elf` 路径（入口 `e_entry`、不用 `-bios`）；**保留** 原双镜像 `-bios rom.bin -kernel test.bin` raw-bin 路径（M3 `make test-codegen` 不回归）。标题由「唯一启动协议」改为「启动协议」。
- **oversize / error**：由「ROM blob > 64 KiB / test binary > 16 MiB」扩展为「**ELF 段装载越出映射区域**（RAM 16 MiB / ROM 64 KiB）亦在**启动加载阶段报错并非零退出**」。
- **用户逐条确认（2026-10-06）**：主会话提案四条（D2.2 扩展 ELF + 保留 raw-bin；D2.3 允许单 ELF + 保留双镜像；oversize 扩展 ELF 段越界；就地修订），用户答「**继续**」= 确认四条；原话（问答摘要）见 `.tao/tasks/spec/SPEC-107t-ADR-0004调整.md` 完成区。
- **变更范围**：D2.2、D2.3、Rationale（双路径条目）、Consequences（下游约束、与 ADR-0003/ADR-0019 一致条目）、`**状态**` 行 rev 日期；配套同步 `.tao/contracts/contract-elf.md §5/§6` 与文件头范围说明。**不变**：D1 内存映射、D2.1 复位值、D3 exit port、D4/D5 fault、D6 测试 pattern。
- **流程说明**：本次为经用户逐条确认的**就地修订**（`Process-03` 一般规则为「决策变更时新增 ADR 或标注 `Superseded`，不直接改写已 `Accepted` 的决策」，此处为经授权的例外；`**状态**` 行已标 `rev. 2026-10-06`）。Context 段「冻结该 flat binary 如何被 QEMU 加载并进入」的 flat-only 措辞由本修订取代（D2.2/D2.3 为准）。

**rev. 2026-10-07（用户 2026-10-07 逐条确认，`SPEC-113t`；配套 `ADR-0020`）**：按 M5 新 bootrom 与 semihosting 落地口径，补充「新 bootrom 与加载模型」并修订停机协议与 RAM 基址。**`D1`/`D2.1`/`D3`/`D4`/`D5`/`D6` 决策正文不改**——以下通过本 `## 修订` 条目表达**取代 / 覆盖关系**（`Process-03`：不直接改写已 `Accepted` 的决策）。

- **R1 — 加载/入口模型（新增口径；并存，非替代）**：新增「**SEE 启动 = bootrom 固件（初始权限/向量配置）→ 跳应用**」加载模型——**用 `-bios` 加载 bootrom**、**复位向量不变**（`0xffff_ffff_0000`）、bootrom **hypv → user 直跳、本版不启用 supv**。**并存关系**：`-bios` bootrom 路径与既有 **M4 ELF 路径（D2.2/D2.3 路径 A，不用 `-bios`）【并存】、非替代**——两条启动路径各自可自动化，互不替代。依据 `ADR-0020 D12`、`spec/DADAO-12 §2.1:68`；实现归 `QEMU-047t`。
- **R2 — 停机协议（取代关系）**：semihosting **`SYS_EXIT` 取代本 ADR `D3`（Exit Port 协议）** 作为停机协议；**迁移范围 = 全部**（M1–M4 所有依赖 exit-port 的向量/harness 全迁 `SYS_EXIT`）。**取代关系**：**本 ADR `D3` 由 `ADR-0020 D8` 取代**（`D3` 节内标 **`Superseded`**，见 `D3` 标题下方标记）；本 rev **仅加该标记、不改写 `D3` 协议正文**。依据 `ADR-0020 D8`、`ADR-0011`；迁移归 `TESTCASES-034t`。
- **R3 — RAM 基址（覆盖关系）+ C1 双映射两步过渡**：**RAM 基址改为全 0（`0x0000_0000_0000`）**；复位向量/ROM（`0xffff_ffff_0000`，64 KiB）与 exit port（`0xffff_8000_0000`）**不变**。
  - **覆盖关系**：本 ADR **`D1` 内存映射表中「RAM 起始 `0xffff_0000_0000`」**由本条目**覆盖**（新基址 `0x0000_0000_0000`）；`D2.2`/`D2.3`/`D6.4`/`D6.5` 中以旧基址 `0xffff_0000_0000` 表述 RAM 入口/基址者，**在 step2 迁移前因双映射仍有效**（见下），故本 rev **不改写 `D1` 正文**、也不改写其它既有段落。地址图与越界异常语义见 **`ADR-0020 D15`**。
  - **C1 双映射两步过渡**：
    - **step1（M5，`QEMU-049t`）**：机器模型**同时映射 RAM@0（新，供 bootrom/SEE）+ 保留旧 RAM 段（`0xffff_0000_0000`，供既有测试）** + `-bios` bootrom；`check-interface` **新增 RAM@0 段断言（旧断言保留）** ⇒ **每任务门控保持全绿**。
    - **step2（另立，M5 之外）**：既有向量/harness/`crt0`/e2e 迁到 `0` + 删旧 RAM 段（`0xffff_0000_0000`）+ 收紧断言。
  - **依据**：`ADR-0020 D15`；`ADR-0004 D5.8` 码表**冻结不重排**；实测位置 `components/qemu/patches/target/dadao/cpu.h.patch:63-64`（`DADAO_RAM_BASE=0xffff00000000ULL`/`DADAO_RAM_SIZE=(16*1024*1024)`）、`hw/dadao/dadao-machine.c.patch:183`、`tools/integ/check_interface_alignment.py:319-320/351`。
- **用户逐条确认（2026-10-07）**：主会话提案 `R1`（`-bios` bootrom 与 ELF 并存）、`R2`（`SYS_EXIT` 取代 exit-port）、`R3`（RAM 基址改全 0 + C1 双映射两步）三条及每条的实现归属，用户逐条确认（原话见 `.tao/tasks/spec/SPEC-113t-ADR决策落地.md` §四与完成区）。

**rev. 2026-10-11（用户 2026-10-11 逐条确认；`INTEG-033k`/`QEMU-056t`）**：**RAM 基址由全 0（`0x0000_0000_0000`，`R3` 口径）改为 `0xFC00_0000_0000`**——`bits[47:42] ≡ 63`（cfxha 63 / `power` 段）的核内地址空间；**复位向量/ROM（`0xffff_ffff_0000`，64 KiB）与 RAM 容量（16 MiB）均不变**。**`D1`/`D2.1`/`D3`/`D4`/`D5`/`D6` 决策正文不改**——以下通过本 `## 修订` 条目表达**覆盖关系**（`Process-03`：不直接改写已 `Accepted` 的决策）。

- **覆盖关系（覆盖 `R3` 的 RAM 基址口径）**：本 ADR `R3` 中「**RAM 基址改为全 0（`0x0000_0000_0000`）**」由本条目**覆盖**（新基址 `0xFC00_0000_0000`）；`D1` 内存映射表中「RAM 起始」、`D2.2`/`D2.3`/`D6.4`/`D6.5` 中以旧基址表述 RAM 入口/基址者，**本 rev 不改写其正文**（历史原文保留；**现行口径以本条目 + `spec/Kaiwu` 为准**）。
- **动机（用户原话，2026-10-11）**：「不想在此阶段引入其它 cfx 支持 ⇒ **有效地址空间只能在 `[47:42]` 为全 1 的情况下进行**；RAM 通常从 0 寻址 ⇒ **改为 `0xFC00_0000_0000`**；后续加 cfx 后此配置可不变」。即：不实现 cfx 的当前阶段，核内有效地址须落在 `[47:42]` 全 1（cfxha 63）的段内，故把 RAM 基址从核内全 0 段（cfxha 0）移到 cfxha 63 段内的 `0xFC00_0000_0000`。
- **RAM 容量不变**：仍 **16 MiB**（用户原话：「**16 MiB 够用 ⇒ 不改大**」）；依据（用户 2026-10-11 提供）：Embench 最大基准静态占用 ≈43 KB、栈 ≤13 KB、堆 ≤8 KB，合计余量 ≥250×；picolibc 自带 test 更小。
- **不改规范正文**：地址图正文归 `spec/Kaiwu §1`，其同步（含 `sha256` 锁）归 `QEMU-056t`（`Process-03`：ADR 不承载规范正文）。
- **配套与下游**：`QEMU-056t`（QEMU 机器映射 + `dadao.lds`/`crt0`/异常向量/harness/`check-interface` 断言 + `Machine-01` 与锁同步）；`R3` 中「C1 双映射两步」**已收口**（`QEMU-053t`：RAM@0 为唯一 RAM 段），本次只是**把唯一 RAM 段的基址**从 `0` 移到 `0xFC00_0000_0000`。
- **流程说明**：本次为经用户逐条确认的**就地修订**（`Process-03` 一般规则为「决策变更时新增 ADR 或标注 `Superseded`，不直接改写已 `Accepted` 的决策」，此处为经授权的例外；`**状态**` 行已标 `rev. 2026-10-11`）。

**修订（2026-10-24，`INFRA-103t`；仅订正事实性陈述，`D1`–`D6` 决策正文不改）**：本 ADR 中 `0x77000000` 的语义已两次迁移——`ADR-0034 D1/D5` 把 `fence` 迁至 `0x77800000`、并把 `0x77000000` 分给 `lr.o.nn`；`SPEC-164t` 再把 `OPC-MISC` 迁至 `op 0x47`（`fence` = `0x47800000`）。因此 `D1` 的注记、`D5.1` 末句与 `D5.6` 的 ILLI 示例中「`0x77000000` 现为 `fence`（`scope: excluded`）」均属**历史快照**；**现行口径** = `fence`/`lr`/`sc` 均已实现（`scope: m9`，执行非 ILLI），测试侧 ILLI 毒饵改用 `cfxld`（`0x7C000000`，唯一剩余 `scope: excluded` 族）。源 = `ISS-308`；历史正文保留（`Process-03`）。

**rev. 2026-11-02（用户 2026-11-02 逐条确认，`SPEC-183t`）：测试机几何改由 `spec/Kaiwu-测试机运行环境.md` 的 `Kaiwu-Tiny` / `Kaiwu-Node` 两个 profile 规定。** 用户原话（经主会话转达）：「Tiny：地址高 6 位恒 `0x3F`；无任何 cfx（含 cfx_power）；不能进入 user 模式；允许 semihosting」「Node：BootROM 4 MiB `0xffff_ffc0_0000`..、复位 `0xffff_ffff_0000`；PA RAM 2 GiB；hmon 建 L1 4×512 MiB 超页、`SPF=0xFF`、PTW/hypv」「不做双映射；不保留旧 Machine-01 几何」「用户已逐条确认 ADR-0004/0039/0040/0043 四项修订」。

- **覆盖关系（覆盖 `D1` 地址表、`R3` 与 rev. 2026-10-11 的 RAM 基址/容量口径）**：`D1` 表中 RAM / Exit port / boot ROM 行、`D2.2`/`D2.3` 的加载基址（`0xffff_0000_0000`）、`R3` 的全 0 基址、rev. 2026-10-11 的 `0xFC00_0000_0000` 与 16 MiB 容量，**均不再作为现行规范**；现行几何 = `spec/Kaiwu §1`（Tiny：BootROM 64 KiB `0xffff_ffff_0000` 起、SRAM 8 MiB `0xffff_ff00_0000` 起、无 PTW/无 cfx；Node：BootROM 4 MiB `0xffff_ffc0_0000` 起、PA RAM 2 GiB `[0, 2 GiB)`、hmon/PTW/hypv）。历史正文保留（`Process-03`）。
- **不变**：`-bios` 64 KiB 复位窗口语义、`SYS_EXIT` 停机协议（`R2`）、fault 码表 `D5.8`（`0x87`–`0x8D` 冻结不重排）、`D6` 测试 pattern 结构、复位地址 `0xffff_ffff_0000`、raw/ELF 两条启动路径并存。
- **用户逐条确认（2026-11-02）**：本 ADR 与 `ADR-0039`/`ADR-0040`/`ADR-0043` 四项修订逐条确认；逐条口径与原始记录见 `.tao/tasks/spec/`.tao/archive/M11/spec/SPEC-183t-Machine-v5-Tiny-Node规范收口.md`（归档不改名）`。
- **流程说明**：本次为经用户逐条确认的**就地修订**（`Process-03` 一般规则为「决策变更时新增 ADR 或标注 `Superseded`，不直接改写已 `Accepted` 的决策」，此处为经授权的例外；`**状态**` 行已标 `rev. 2026-11-02`）。

**rev. 2026-11-05（用户已定稿；退出码迁移）：D5.7/D5.8 改为三分 + 指针。** 保留「guest pass / guest fail / 机器 fault」三分决策（机器 fault 再分「其它 cfx」与「monitor」两段）；退出码分段与位域以 `spec/Kaiwu §7.1` 为准，本 ADR 不复述。

- **D5.8 指针化**：删除逐码表与从 spec cause 位派生退出码的公式；完整位域、monitor 的 11 个异常位索引、`CFXTRAP`/`CFXESC` 进入目标/当前 cfx 的编码，以及未映射/A-D 回写失败/reserved cfx 的落点，均以 `spec/Kaiwu-测试机运行环境.md §7.1` 为唯一正文。
- **D5.7 分区同步**：退出码分段与位域以 `spec/Kaiwu §7.1` 为准，本 ADR 不复述；harness 判定只看 `$?`。
- **不变**：D1–D4、D5.1–D5.6、D6 的其余决策正文；历史条目保留（`Process-03`）。
- **流程说明**：本次为经授权的**就地修订**（`Process-03` 一般规则为「决策变更时新增 ADR 或标注 `Superseded`」的例外；`**状态**` 行已标 `rev. 2026-11-05`）。

**rev. 2026-11-11（用户 2026-11-11 裁定；退出码 guest 分区重划）：PASS 收窄为 `0x00`，FAIL 扩为 `0x01`–`0x7F`（值 = 失败点序号 1–127）。** 用户原话（经主会话转达，落纸于任务书 §用户裁定）：「machine-v5的7.1，PASS需要64个吗？是不是0为PASS，1-7f是fail更合适，这样我们可以在每个测试文件中放127个测试用例，哪个出错报哪个的号即可。而原来的PASS，除了0之外，1-3f应该都没有用」「1、改；2、就地修订ADR-0004；3、1-7f都用做失败点；4、不用动riscv-tests，后续会全部改为新格式，当前这个问题不影响」。

- **新分区**：guest pass = `0x00`（唯一值）、guest fail = `0x01`–`0x7F`（值 = 失败点序号 1–127）、机器 fault = `0x80`–`0xFF`（其它 cfx `0x80`–`0xBF` / monitor `0xC0`–`0xFF`，编码与位域不变）。`D3` 表、`D5.7`、`D5.8`、`Consequences` 的 guest 分区表述同步；逐码表与位域仍以 `spec/Kaiwu §7.1` 为唯一正文。
- **动机**：PASS 只需一个值，原 `0x01`–`0x3F` 无用途；FAIL 原只有 64 个点，限制了单个测试 ELF 的检查点数。现单个 ELF 最多 127 个检查点，哪个点失败就报它的序号。
- **不变**：`0x80`–`0xBF`/`0xC0`–`0xFF` 两段编码、位域与 monitor 11 个位索引；D1/D2/D4/D5.1–D5.6/D6 决策正文；历史条目保留（`Process-03`）。
- **不涉及**：riscv-tests 语料（用户裁定后续整体改为新格式，本笔不动）。
- **流程说明**：本次为经用户裁定的**就地修订**（`Process-03` 一般规则为「决策变更时新增 ADR 或标注 `Superseded`」的例外；`**状态**` 行已标 `rev. 2026-11-11`）。

**rev. 2026-12-01（用户 2026-11-30/12-01 裁定 B，`ISS-m20-040`，`m20-spec-005`）：D5.6 的「BootROM 对齐 store」由 `ILLI` 改为 `CFXMEM`。** 用户裁定：ADR/契约按 spec 改，QEMU / gem5 / chipyard RTL 三方统一为 `CFXMEM`。

- **决策变更**：D5.6 矩阵 boot ROM 行的「对齐 store」一格 `ILLI（只读区域）` ⇒ **`CFXMEM`（只读核内区）**；未对齐 store 仍按优先级 2 归 `MALIGN`；D5.1 的 ILLI 触发集合删除「对 ROM 的 store（只读区域）」。
- **依据（spec-first）**：BootROM 属 `cfx_power`（cfxha 63）的核内地址空间（`spec/DADAO-12 §2.1` 核内地址空间表）；`spec/DADAO-12 §2.1 + §5` 明定「对核内地址空间进行非法访问时，会触发对应核芯功能扩展的 `CFXMEM` 异常」（`§5` 路由表行「核内地址空间或内部存储故障（非 PTW）| CFXMEM」同义）——只读区写入属非法访问，故 `CFXMEM`、`cause_info` = 被访问地址。本 ADR 原「ROM store → ILLI」自注「无 spec 依据」，现按 spec 收口。
- **不变**：BootROM 的对齐 load/取指仍允许；`MALIGN` 优先级高于访问种类；Exit port 的两条 `ILLI` 与「取指到 exit port/未映射 → `CFXMEM`」等架构自定义项不变；D1–D5.5、D5.7/D5.8、D6 决策正文不变；历史条目保留（`Process-03`）。
- **流程说明**：本次为经用户裁定的**就地修订**（`Process-03` 一般规则为「决策变更时新增 ADR 或标注 `Superseded`」的例外；`**状态**` 行已标 `rev. 2026-12-01`）。
