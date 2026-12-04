# 讨论项

> **维护规则（2026-11-13 立；用户 2026-11-19、2026-11-29 重申）**：本文件**只记未裁决项**。裁定一旦落成 `spec/`、ADR、任务书、`AGENTS.md` 或 `docs/DDLN/`，**从本文件删除**（git 历史可回溯）——该迁的迁、无保留价值的直接删；过程快照、已完成任务的方案叙述、过期队列状态一律不留。issue 一律进 `issues-*.yaml`，本文件不复述。
>
> **组织方式（2026-11-29 重排，四个一级标题）**：
>
> - `未决项`：无里程碑归属或跨里程碑的待裁/待办；
> - `M19` / `M20`：该册的待裁项，以及「已定但尚未进 spec/任务书」的口径；
> - `待立册`：尚未立册的方向，以及「已批准但还没立任务书」的事项。
>
> 标记：**待裁** = 需用户拍板；**待办** = 方向已定、只差执行；**暂缓** = 用户明确要求以后再说。

# 未决项
## semihosting 标准句柄 1/2 的 sink 归属（**已裁 B**；用户 2026-12-04，`ISS-m20-554`）

- 现状：RTL `SYS_WRITE(handle 2)` 落**宿主 stderr**；qemu/gem5 把 handle 1/2 都写 `--console-out`（同 `SYS_WRITEC`）。`contract-semihosting` §3 与 `spec/SimRISC-11 §5.3` 都未定义 1/2 的 sink。
- 选项：**A** 1/2 都进 console（改 RTL 对齐 qemu/gem5，测试口径不变）；**B** 1→console、2→宿主 stderr（改 qemu/gem5 对齐 RTL，console 文件不再含 handle2）；**C** 都进 console 且 handle2 额外镜像到宿主 stderr（三方都改，测试需按 A 比对、另断言镜像）。
- 影响：`m20-gem5-018` 已按 A 实现 gem5 侧；裁定后需写进契约并统一三引擎；未定前测试不判红也不静默放行。
- **裁定（2026-12-04，用户）：B —— handle 1 → console，handle 2 → 宿主 stderr。** RTL 现行为即 B，不改；需改 qemu/gem5 的 handle2 走向，契约写明，测试按「console 比 handle1、stderr 比 handle2」两路断言。落点：`m20-integ-014`。

## `tools/` 顶层目录治理（**待裁**；用户 2026-12-01「先不动，我想好了再说」）

- 现状：`tools/` 9 个目录混三种职责——组件专属（chipyard/gem5/qemu/llvm/linux）、测试驱动（testcases 114 文件、integ）、仓库工具（infra/spec）。
- 根因：① `check-dirs` 不校验 `tools/*` 顶层集合 ⇒ `integ` 在「已删除」后又被建回；② 按「谁建的」分类而非职责；③ `Process-09 §4` 的 P6 整理决定无机械约束。
- 候选方案（未定）：加 `tools/infra/dir_registry.toml` + `check-dirs` 断言「未登记顶层目录 ⇒ rc=1」；四条归属规则入 `Process-09 §4`；`testcases/` 历史债列清单留 M20 后。
- 已做：`tools/integ/cfx3` → `tools/testcases/integ/cfx3` 随 `m20-integ-010` 迁移（对齐既有文档）。


## N43. `escape` 重编码提案（**暂缓**，用户 2026-11-24）

**2026-11-24 追加（用户原话，仅记录、暂不讨论）**：`escape` 的格式**可能改为** `escape cfxHA, cgHB, rcHC, immu6`；**后六位（`immu6`）是 one-hot**。
> 与下面的「6 位 one-hot + 12 位载体（占满 `imms18`）」是**两种并列的候选**，取舍待将来讨论；本条只落记录。

`escape` 增加 **6 位 one-hot**，每种取值一种退出方式，其后 **12 位为载体**；`6 + 12 = 18` 正好占满 `imms18`。用户列出的 6 种：

1. 同步异常、**权限降低**、返回原位置，后 12 位 = 地址偏移；
2. 同步异常、**权限不变**、返回原位置，后 12 位 = 地址偏移，且有限制「只允许最低位不为 0」；
3. 同步异常、权限不变、**不返回原位置**，后 12 位待定；
4. 异步中断、返回原位置，后 12 位应为 0；
5. 异步中断、**不返回原位置**，改为 **smon/hmon 的调用**，后 12 位待定（调用号）；
6. 保留。

**性质（记录，未讨论）**：这是 `escape` 的破坏性重编码——现行 `imms18[0]`（字节偏移 bit2）、`imms18[1]`（帧选择位）、`imms18[17:2]` SBZ、合法 `{0,1,2}`/`3 ⇒ ILLI`、汇编层 `imms20 ∈ {0,4,8}` 全部作废；影响面 `spec/SimRISC-11`（正文 + IDL 渲染块）、`idl/SimRISC-11.idl`、`spec/Toolchain-01`、`contract-isa`/`contract-asm`/`opcodes.yaml`/`legality_rules.yaml`/`gen_asm_list.py`、LLVM 汇编/反汇编 + lit、IDL 执行器/向量、QEMU、RTL、`11-cfx` 的 escape 向量。

**待确认（未讨论）**：one-hot 放 `imms18[17:12]` 还是低 6 位、是否严格"恰好一位"（0/多位 ⇒ `ILLI`）；载荷单位（字节或 4 字节）与 kind 2 的「只允许最低位不为 0」是否等价于只允许 `+4`、载荷 0 是否合法；kind 1「权限降低」由谁决定（回到 `prev_run_mode` 还是强制降一级）、kind 2「权限不变」是否强制留在当前模式；kind 3 的新 IP 来源（12 位待定 ⇒ 取自哪里）；kind 5 的目标是 smon 还是 hmon、调用号对应哪张入口表；与 `cfxha`（当前 cfx）的关系；版本是否升号。

**现状订正（2026-11-29）**：`m18-spec-007`（0.8.0）起 `escape` 的 `imms18` 必须为 0，五个实现均已对齐；「`imms18[1]` 帧选择位」的说法已失效。本提案仍挂起。

## N28. Vast 地址图改造是否立 ADR（**暂缓**；用户 2026-11-20）

- **内容**：Vast 的 PA RAM `[0,2 GiB)` 由 AXI4+SimDRAM 改为 **TileLink 从端口**（理由：`+loadmem` 同时喂 fesvr；TL→AXI 单拍写触发 ToAXI4 计数断言）；RISC-V 外设移出/去掉（**Vast 侧已无 debug/UART**）；`+loadmem` 改双窗口装载（实测 9 段、7925/7925 字回读一致）。
- **用户裁定（原话）**：「这是个大问题，等我有时间了详细讨论」⇒ **暂不立 ADR**，改动本身照现状保留（已随 `m16-chipyard-007` 实施）。
- **重启条件**：讨论后决定立 ⇒ 拟编号 0058（0057 为现有最大），D1–D3（PA RAM 接入方式 / 外设取舍 / `+loadmem` 双窗口契约）逐条确认后才 `Accepted`。

## `cfx0`（umon）SRAM 的地址归属（**已裁 C**；2026-12-03 用户裁定）

- **裁定：C —— `cfx0` 没有 SRAM**；U 态测试改用 `smon`/`hmon` 的 SRAM。以下为原待裁记录（保留）：

- 按 SRAM 通式 `(cfxha << 42) | 0x3FF_0000_0000`，umon 的 64 KiB SRAM 落在 `0x03ff_0000_0000`；但该地址的 `addr[47:42] = 0`，正是**内存窗口**（Vast 的 PA RAM 只能经 PTW 从 partition 0 的 VA 访问）。
- 冲突点：`cfx0` 的内部空间与「partition 0 = 内存窗口」的重叠如何区分？候选：
  - A：内存窗口只映射 PA `[0,1 GiB)`，`0x3FF_0000_0000` 以上的 partition-0 地址由硬件按 cfx0 内部空间解释（PTW 不接管）；
  - B：`cfx0` 的 SRAM 改放到别的编号段（但那就不再是 cfx0 的内部空间）；
  - C：`cfx0` 不设 SRAM，U 态测试改用 `smon`/`hmon` 的 SRAM。
- 已按 A 的解读先行实现（`spec-003` / `chipyard-004` / `qemu-004`），若裁定为 B/C 需回头改这四处的基址。

## `check-arch-smoke` 与 `check-arch` 的代表集重选（**待办**；用户 2026-11-22 选 A）

- 现状：smoke/arch 共用同一代表集，`cache-model=off`；cfx5 的 `on` 用例走按需 `check-arch-vast`，RTL 仿真不进 L2/L3。
- 待办：`tests/arch` 成型后重选 smoke 代表集——不需要多、覆盖面稍广、**三个平台分开**（QEMU/gem5/RTL 各自代表），并控制时长（QEMU smoke ≤5 min）；选完由用户确认再立任务，现在不预选。

# M19

> **定位**：FPGA-Tiny（Genesys2 `XC7K325T`，无 DDR、裸机）——先打通 Vivado 流程 + 板上签名回传 + 真实周期/资源实测；**第一次只上 wuming**。任务与状态见 `milestones-m19.md`，open issue 见 `issues-m19.yaml`。

## 已定口径

- **spec 变更记录写法（用户 2026-12-04）**：版本与变更记录条目**不写章节号**（禁 `§x.y`）、**不写「某章节同步」**；只写改了什么内容。门控由 `check_spec_changelog` 断言。落点 `m20-spec-016`。

- **目标板卡 / 器件**：Genesys2（Digilent），`XC7K325T-2FFG900C`（Kintex-7，-2 速度等级）；**50,950 logic slices**（≈203,800 LUT6 / 407,600 FF）、**445 × RAMB36 = 16,020 Kb ≈ 1.91 MiB**、840 DSP、板载 **1 GiB DDR3**（32-bit / 1800 Mbps）、32 MiB 配置 Flash。
- **BRAM 记账（64 位宽：1 块 RAMB36 = 4 KiB）**：主 SRAM 256 KiB = 64 块 + ROM 8 KiB = 2 块 + hmon SRAM 8 KiB = 2 块 ⇒ **68 / 445（15.3%）**，余 377 块。
- **Tiny 软件布局（2026-11-27 已定）**：
  - **Boot = TL ROM 8 KiB**（`0xFFFF_FFFF_0000`）：power `0x0000–0x07FF`、hmon 源 `0x0800–0x13FF`、table `0x1F00`；不是 ITCM 取指口；
  - **hmon SRAM 8 KiB**（`0x0FFF_0000_0000`）：code `0x0000–0x0BFF`、data `0x0C00–0x0CFF`、stack `0x0D00–0x1FFF`（SP=`0x2000`）；
  - **主 SRAM 256 KiB**（`0xFFFF_FF00_0000`）：VERSION@0x00、MAILBOX@0x20、EXIT_BLOCK@0x30、DUMP@0x800（0x800，`pt_regs`）、SIGNATURE@0x1000（0x800）、**ENTRY/raw@0x2000**；
  - guard_lo `0x38000–0x39000`、**STACK `0x39000–0x3F000`（24 KiB，SP=`0x3F000`）**、**MemRAS `0x3F000–0x40000`（4 KiB，MRPTR=`0x40000`）**；MemRAS 与栈之间不设 guard_hi。
- **空间预算（实测/估计）**：`tests/inst` 单镜像 ≈40 KiB；Embench 实测最大 **66.2 KiB**（`nsichneu` O0）；栈建议 16 KiB、堆建议 32 KiB ⇒ 峰值 ≈ **114 KiB < 256 KiB**。
- **目标时钟（2026-11-29 已定）**：目标是 **100 MHz**；综合/时序评测同时给 **50 MHz 与 100 MHz** 两档，100 MHz WNS ≥ 0 为通过判据（50 MHz 为回退档）。
- **特殊 0 号移出寄存器堆（2026-11-30 已定）**：`rd0`/`rb0`/`rf0`/`ra0` 的特殊语义**不放在寄存器堆内部**；寄存器堆只做纯阵列，特殊语义在操作数选择/写回层单独处理（RAS 状态归 RAS 模块，FCSR 独立模块）。纳入 `m19-chipyard-013`。
- **寄存器堆端口（2026-11-30 已定）**：四个 bank **完全分开**（bank 专用端口），`rd`/`rf`/`rb` 为 **2 读 1 写**、`ra` 为 **1 读 1 写**；超预算的冷指令（`cs.*` 三读、`rrrr` 双写、FMA 三读）用 +1 拍串行化。评测任务 `m19-chipyard-013`。

- **VERSION 写者（2026-11-28 已定）**：`VERSION=1` 由**宿主测试工具**（`tools/testcases` 的镜像构建/运行脚本，在交付模拟器前写平坦镜像）写入；三平台装载语义不变，天然一致。
- **已知漏项**：chipyard 的 `fpga/fpga-shells/xilinx/` **没有 Genesys2**（只有 vc707/arty/arty_a7_100/nexys_video/vcu118/zcu102/alinx_axku040）⇒ 需新写 shell。

## N10. CFX 审计保留的未决项（**已裁**；`cfx_pmem_exist` 位图 + 条件寄存器）

> 2026-12-04 审计：IPI、TLB fill、UART 实例语义均已解决。`cfx_pmem_exist` 用户裁定：

- **位图**：`cfx_pmem_exist`（cg8 rc0，RO，64 位），bit i = 区域 i 存在；
- **条件寄存器**：`cg12/13/14` 仅对 exist 置位的 rc 可访问，否则 **CFXREG**（不再固定 64×3 个寄存器）；
- **删除**「最多支持 64 个不连续 PM 区域」的表述；
- PM 区域数 = `popcount(pmem_exist)`（SBI TODO 同步定稿）。
- 落点：`m20-spec-015`（spec）+ 引擎实现任务（待建）。

## N44. TSI ↔ cfx_power 的交互（**已定 2026-12-01**）

- **已定（用户 2026-12-01）**：
  - 选 **A = SRAM mailbox**：host 经 TSI 写 SRAM 握手字，power 轮询；不新增 TL 从口/CSR 窗口。
  - **magic = `0xDADA_0000_0000_ADAD`**（64 位，写满 `MAILBOX` 8 B；用户 2026-12-01 最终值）。**刻意不用对称值**：高半 `0xDADA0000`、低半 `0x0000ADAD`：字序写反、字内字节序反、乃至逐字节全反转都会得到不同值，从而**提早暴露**、停在轮询；内存字节序（大端）= `DA DA 00 00 00 00 AD AD`。
  - **`VERSION` 宽度 = 8 B**（用户 2026-12-01 确认，spec 原「推定」转正）。
  - **轮询不到时无限等待**（不设超时、不 park 标记）。
  - **Kaiwu-Tiny 下 TSI 只允许读写 `cfx_power` 的 SRAM**；BootROM / hmon SRAM / 其它 cfx 一律拒绝（host 不得改固件）。
- **写入顺序（spec 已写死）**：payload → `VERSION=1` → `MAILBOX` 低半 `0x0000ADAD` → 高半 `0xDADA0000`；`MAILBOX` 是最后提交字，power 只比较完整 8 B；未满足则停在轮询，不复制 hmon、不跳应用。
- **约束**：TSI 是 TL master，不能直接写 cfx cg/rc；Tiny 无 MMIO 窗口；TSI 无中断线，power 只能轮询。

## N45. tohost/fromhost 与测试结果协议（**已选 C，细节待定**）

- **用户 2026-12-01 选 C**：实现 **HTIF 风格 `tohost/fromhost`**（8 B 命令字、host 轮询、syscall 代理），不采用「EXIT 原因码当完成标志」的最小方案。
- **已定框架**：
  - 位置在主 SRAM（与 N44 的 TSI 只读写 SRAM 一致）；宽度 64 位；大端。
  - guest 用 8 B 对齐 store 写 `tohost`，host 轮询并写 `fromhost` 应答；8 B 写不得被 32 位 chunk 撕裂。
- **已定（用户 2026-12-01，最新）**：
  - **magic（= N44 的 `MAILBOX`，从 `0x20` 迁来）= `0x0100`**；`tohost = 0x0110`、`fromhost = 0x0118`、参数块 = `0x0140` 起 8×64 位；中间空洞全 0 保留；原 `0x20` 归保留
  - **Kaiwu-Tiny：以上都在主 SRAM**（`SRAM_BASE = 0xffff_ff00_0000`，绝对 `+0x100/+0x110/+0x118/+0x140`）
  - **Kaiwu-Vast：hmon/smon/umon 各一份**，基址分别为 `0x0fff_0000_0000` / `0x0bff_0000_0000` / `0x03ff_0000_0000`（偏移同上）
  - 协议沿用 **fesvr 方式、大端**；**device = `0xff`**（先实现 semihosting，其它 device 待定）；参数块 8 字：word0 = semihosting 服务号（`SYS_*`），word1–7 = 参数；`cmd=0` 为请求，宿主回显 `device/cmd`、`payload=1` 作完成应答
  - 完成/应答/退出参考 RISC-V：guest 写 `tohost`，host 执行后清 `tohost` 并写 `fromhost`；**退出只走 `SYS_EXIT`/`SYS_EXIT_EXTENDED`，不使用 HTIF 的 `payload&1` 带标志退出码**
  - 与现有 `EXIT_BLOCK`/`SIGNATURE` **并存**
  - 强调：不是 DDR/外部内存；与 N44 的「TSI 只读写 SRAM」一致
- **仍待定（需用户裁）**：
  1. device/cmd 字段布局（沿用 fesvr 的高字节 device/cmd + 低 48 位 payload？）与端序（大端）
  2. device 集合：只做 device 0（syscall 代理）还是加 device 1（console）；退出是否统一走 syscall `SYS_exit`
  3. host 侧形态：先写一个 Python TSI 轮询器，还是直接移植 fesvr（与 N47 合并讨论）
  4. `BLOCKED`/超时语义（host 侧超时，板上不超时）
  5. 与现有 semihosting `SYS_EXIT`/signature 的关系（并存迁移，还是逐步替换）

## N46. `cfx_uart`（**开启已定；仅剩寄存器表待补**）

> 2026-12-04 审计：开启决定已落地——Vast 实现 `cfx61`（UART32/33 + `cg16` 中断面）、Tiny 不实现；`exist=1` 与矩阵一致；物理 USB-UART 归 TSI，Tiny 不实例化 `cfx_uart`，无复用冲突。

- **仍成立**：`DADAO-12 §4.11` 对 UART32/33 只写「参照硬件协议」，**无寄存器字段/波特率/status 定义**，也没有对应的 UART 契约。Linux 驱动已迁（`m20-linux-001`），但 spec 正文仍空。需补寄存器表并考虑是否新立 UART 契约。

## N47. fesvr 移植范围与 TSI 64 位/大端口径（**已定 2026-12-01**）

- **已定（用户 2026-12-01）**：宿主侧用 **fesvr**，改为**大端**并**增加 semihosting**；范围「一次做到位」= 含 UART 传输与 semihosting **全表**服务。
- **实现方式：零补丁**（不改 fesvr 源码）：
  - 大端 = 覆写 `chunked_memif_t::get_target_endianness()` 返回 `endianness_big`（该函数本就是虚函数、默认 little；`htif.h` 的 `from_target/to_target` 按它转换 64 位字）；
  - device `0xFF` = **自写轮询循环**（`device_list_t::register_device` 按注册顺序编号，`0xFF` 需 255 次注册）。
- **不启用** `--enable-dual-endian`：该开关只影响 ELF loader（`elfloader.cc` 硬拒大端 ELF），我们走平坦镜像，不用 ELF 装载。
- **TSI 宽度**：保持 **32 位 chunk**（`tsi_t::chunk_align()=4`），不改 `TSI.WIDTH`。
- **传输**：UART（复用 testchipip `uart_tsi`）+ `mock` 文件镜像（测试/无板验证）。
- **任务**：`m19-infra-003`（`tools/host/` + `tests/unit/host/`）。

## M19 目标调整：50 MHz 优先，尽快打通 FPGA 上板通道（用户 2026-12-02）

- **已定**：M19 的近期目标改为 **50 MHz 打通 Genesys2 上板测试通道**；100 MHz 收敛**暂缓**（数值保留，不作为当前判据）。
- **依据**：018（fpSlow rounder `split=2`）落地后，无 shell 50 MHz 已 **+0.147**（TNS 0）；带 shell + Explore 在 017 RTL 上是 +0.024，018 合入后预计 ~+0.8 ns，足够支撑上板。
- **优先级重排**：① 018 合入后的 50 MHz 单档重测；② `m19-fpga-002`（板级构建）收尾；③ TSI 端口配置（`m19-chipyard-019`）；④ UART 引脚接线 + 宿主工具真机往返（`m19-fpga-004`）；⑤ power 握手固件 + 端到端（`m19-fpga-005`）。
- **100 MHz 相关的三刀（live 译码/写回锥、fpSlow 段 C、写回 mux 重组）登记为后续，不排进当前批次。**

## M19 时序收敛批次：暂停点（用户 2026-12-02）

- **已定**：`m19-chipyard-018`（fpSlow rounder split=2）的 100 MHz 结果回来后，**不立刻派下一个时序任务**（019）；等 **M20 的 chipyard 任务完成**后再继续。
- **本批次可收尾的部分**：018 仍走完「复核 → 合入 → 台账」，不新派 019。
- **继续条件**：M20 `m20-chipyard-008`（Vast power 超时/孤儿进程）与 `m20-chipyard-009`（Vast cfx_power cg6 块 1，等 `m19-chipyard-016`——已于 2026-12-02 合入，依赖已解除）全部完成。
- **期间可做（不新增 RTL 任务）**：契约批量更新（`ISS-546`，等 018 周期定稿）、docs/知识沉淀、issue 复核。

## N49. Genesys2 上板：参考复用与目录（用户 2026-12-02）

- **`.cache/refs/vivado-risc-v` 的代码允许复用**（用户明确放开；该仓库 MIT，保留版权声明）。借鉴其工程组织：`board/<板名>/` 放板级常量（part/board part/flash/时钟）+ 每版本的 Vivado Tcl + XDC；顶层用 Tcl 建工程。
- **不照搬其 Block Design**：它是 BD + RocketChip IP + MIG/DDR + AXI SmartConnect；Tiny 无 DDR、无 PCIe，只需 `DigitalTop` + 时钟 + UART。
- **时钟用原语不用 IP**：`IBUFDS` + `MMCME2_ADV`（chipyard `Series7MMCM` 同款），200 MHz 差分（AD12/AD11）→ 目标频率；避免 clk_wiz IP 与 BD。
- **TSI over UART 不需要厂商 UART IP**：testchipip `UARTToSerial`（`UARTRx`/`UARTTx` + `div = clockFreq/baud`）+ `TSIToTileLink` + `SerialWidthAdapter` 均为纯 RTL；宿主 `uart_tsi` 按 8N1 直连。参考仓库的 `uart.v` 是 AXI4-Lite 控制台 UART，与 TSI 无关，Tiny 也不需要（`cfx_uart` 已自带 MMIO UART）。
- **目录**：仓库根 `fpga/genesys2/`（板级常量、XDC、薄 wrapper、build/program tcl、README、NOTICE）；chipyard 侧只加 config fragment（`WithUARTTSIClient`）到 `DadaoConfigs.scala.patch`。
- **板级事实（来自该仓库 `board/genesys2/`）**：器件 `xc7k325tffg900-2`、board part `digilentinc.com:genesys2:part0:1.1`、系统差分时钟 AD12/AD11 200 MHz（LVDS）、复位 R19、风扇 W19、USB-UART TXD=Y23/RXD=Y20（LVCMOS33）、Flash `s25fl256s` 32 MiB SPIx4。

## N50. 板上 semihosting 通路：A（guest 直接写 tohost）（用户 2026-12-03）

- **先选 B（hmon 转发），后改 A**。改的理由是 B 在现语义下**没有触发入口**：spec `Kaiwu §4.3` 规定 semihosting（`immu18 ∈ [0x3FF00,0x3FFFF]`）在**译码阶段短路**、根本不进任何 cfx 向量，hmon 收不到它；要在 hmon 转发就得改 ABI 或改译码短路语义。
- **A 的实现口径**：guest 侧运行时直接写 `tohost@0x110`（device `0xFF`、大端、参数块 `0x140` 8×64）并轮询 `fromhost@0x118`；**不进 trap 路径**。仿真侧保持 trap/DPI（两条路并存，与 `m19-spec-005` 一致）。
- **板上语义**：`dpi_stubs` 的 `resp_valid=0` 只在「板上仍走 trap semihosting」时才会死锁；A 方案下板上不产生这种状态。该限制已在 `fpga/README.md` 的 Known pitfalls 里写明。
- **验收边界**：A 的端到端只能在板上验（`m19-fpga-004/005`）；仿真侧用单元级 mock（内存镜像 + 应答桩）验客户端逻辑。

## N51. M19 剩余三条裁定（用户 2026-12-03）

- **ISS-548（TSI 失帧后只能重烧）**：**全量 274 跑完之后**再派 `m19-chipyard-022`，且**先做根因分析**（为什么接收 FSM 永久停住），根因未定不选方案。
- **ISS-549（RASOF 用例 tohost 客户端用 `call` 打转）**：选 **A —— 客户端改非 `call` 入口**（直接跳转 + 手工保存返回点），ABI 与仿真 trap 路径不变。任务 `m19-testcases-010`。
- **100 MHz 收敛**：**现在恢复**（当前 −7.702）。先派 architect 设计两刀（live 译码/写回锥、fpSlow 段 C），再立册实现；不得未设计就立任务。

## N48. 三平台迁移的遗留（**仅剩 Tiny 动态堆预算**）

> 2026-12-04 审计：迁移清单已完成（`contracts/machine.yaml`/`exec-envs.yaml`/`tests-matrix.yaml`、`runtime.yaml`、`machine-tiny.inc`、`tests_inst_tiny.lds`、三平台几何）。QEMU/gem5 保留各自 loader 已由 `exec-envs.yaml` 的 `load.kind` 固化（TSI 仅用于 Tiny 板上通道）。栈已冻结（Tiny 24 KiB、SP=0x3F000）。

- **仍成立**：Tiny **动态堆（malloc/sbrk）** 在 256 KiB 内的区域/上限与 24 KiB 栈的关系未定；`tests_freestanding_tiny.lds` 明写静态镜像无堆、动态堆需另行布局；`SYS_HEAPINFO` 目前返回 0（Tiny 未定）。

# M20

> **派发约束（用户 2026-12-04）**：M19 正在改 `tests/**`（`m19-testcases-*` 在跑），**M20 的 testcases 任务暂缓派发**（2026-12-04 已解除：M19 相关 tests/inst 改动已收尾，056/057 已派；058 待 057 合入后派，避免同改 `tests/inst`）。`m20-infra-037`（心跳）**不暂缓**（用户 2026-12-04），已派单，且只覆盖长跑入口（不含 `run_arch`/`run_inst_tiny`）。`m20-infra-026/027` 不改 `tests/**`，可继续。

> **定位（用户 2026-11-25 重定）**：把当前能修的 issue 修完 + 定四方差分与夜跑基准；原「gem5 Minor + wuqing」已移入「待立册 → 流水线核」。
>
> 本册**当前无待裁项**：任务面与状态见 `milestones-m20.md`；open issue 见 `issues-m20.yaml` 与 `issues-left.yaml`。

# 待立册

> 两类：**方向**（还缺里程碑或前置条件）与**待立任务**（已定方向/已批准，只差任务书）。
> **2026-12-04 起**：「待立任务」不再常驻——已定事项当场立册；确有短暂中间态时写在本节，**当天必须转任务或删**。历史条目见文末「已转任务（归档）」。

## 方向（等里程碑）

### 流水线核（gem5 Minor + chipyard wuqing）

> 原 M20 的两项内容于 2026-11-25 转出，**不占号**，立册时按「golden = wuming RTL、Minor 与 wuqing 各自先对齐再对比」重写。

- **gem5 Minor 接入**（原 `m20-gem5-001`，估 4–6 天）：`initiateAcc`/`completeAcc` + `ldm/stm` 微操作 + trace；与 wuming 对拍 ≥20 例。前置：逐指令 trace 格式、访存时序。
- **wuqing 微架构规格与 generator 骨架**（原 `m20-chipyard-001`，估 5–7 天）：规格先行；资源与 Genesys2 预算对账。前置：`m16-chipyard-010`、M19 的 FPGA 资源实测。
- **周期表必须重标**：现有 264 行按 `TimingSimpleCPU` + Wuming SRAM 标定，不能搬到 Minor/wuqing。
- **前置能力：随机指令流差分**（用户 2026-11-19 追加）——在接入 Minor/wuqing **之前**先具备「随机生成合法指令流 + 多模型逐指令比对」，否则流水线核差异会被定向向量掩盖。
  - **TestRIG**（RISC-V International 官方项目，比 `riscv-dv` 更接近我们要的形态）：QuickCheck 生成随机指令流，经 **DII 接口**喂两个实现，比对 **RVFI** 式逐指令 trace，不一致时**自动收缩**出最小反例。可借两点：① RVFI 式逐指令 trace 作比对载体（能定位到哪条指令、哪个字段）；② 属性测试 + 自动收缩。
  - 待定：合法性约束来源（从 `contracts/opcodes.yaml` + `legality_rules.yaml` 派生，**不照抄 RISC-V 约束**）；比对模型组合；谁是 golden；**是否先立一个 infra 任务定义「DII 等价接口 + 逐指令 trace 格式」**（没有它这套方法论落不了地）。
  - 语言选择：若随机差分规模上到 >10⁷ 步/例或需并行 fuzz，再把**执行核**换 Rust（边界用 JSON/子进程隔离，前端不动）；否则不引入 Rust 工具链。
- **待定**：Minor 的 `initiateAcc`/`completeAcc` 两阶段先在 `TimingSimpleCPU` 上验证（`ADR-0057`）；迁到 Minor 时周期表哪些行仍生效。

### 架构符合性测试套件（参考 `riscv-arch-test` / ACT）

- **参考对象**：`riscv-arch-test`（ACT）——每条指令一组自检用例，结果写进固定**签名区**，与参考签名比对；用例用统一宏表达，天然适配「换一个核就重跑」。
- **为什么单列**：IDL reference model + `tests/inst` 能测语义，但**缺一个「规范符合性」的对外可交付物**；ACT 的形态是现成模板。
- **不能照搬**：ACT 的用例是 RISC-V 指令与 RISC-V 陷阱/CSR 模型，与 DADAO（四组寄存器、16 位立即数分片、`rd0/rb0`、cg/cfx 模型）全不同 ⇒ **只借方法论与框架形态**，用例须从 `contracts/opcodes.yaml` + `spec/SimRISC-*` 重新派生。
- **待定**：① 覆盖口径（全 263 id 还是按册分层）；② 签名格式与存放位置；③ 比对组合（IDL/QEMU/RTL 谁做 golden）；④ 与 `tests/inst/**` 的分工（避免两套向量重复维护）。

### 乱序处理器核（gem5-o3 / chipyard wuxing）

- **当前状态**：O3 与 `wuxing` 均未开始；gem5 O3 的访存两阶段与 `ADR-0057` 的 bundle 续跑模型需重新评估。
- **开启条件**：`wuxing` RTL 可用。
- **待定**：乱序下每指令延迟钩子是否还成立（钩子假设顺序退休），或改为对拍式建模。

### 向量支持

- **当前状态**： spec 与 encode 层尚未定义向量扩展。
- **主要目标（用户 2026-11-19）**：支持各类密码算法（国密 SM 系、ZUC、FIPS 系等）——分组密码、杂凑、流密码、大数模运算的数据并行部分。
- **立项时需补**：先由 spec 定义（长度/掩码/寄存器组语义），再谈编码、`.idl` operation、测试向量与差分（三方能力矩阵）。
- **测试向量候选（待评估）**：CAVP（NIST 的已知答案 KAT，覆盖标准算法）；开源实现交叉 oracle（GmSSL、Tongsuo 自带向量）；Wycheproof（Google，重点是**畸形输入/拒绝路径**，补 CAVP 只有「正确答案」的缺口）。
- **候选用途（未裁定）**：① 密码/PQC（含 NTT 蝶形）；② 内存搬移（`memcpy`/`memset`/页清零/`uaccess`）；③ 窄整数点积；④ 字符串与位操作；⑤ 端序转换（本核大端）；⑥ 数据库类过滤与 compress；⑦ 浮点向量（二期）。
- **立项时必须同时定的三件**：① **状态保存**——向量寄存器组是否进 `switch_to` 与信号帧、是否惰性保存；② **ABI**——caller/callee-saved 划分（需立 ADR）；③ **异常语义**——部分生效、越界 lane、非对齐访问的 fault 口径逐条进 spec。
- **评价要点**：两类向量来源都只覆盖**算法结果**，不覆盖**向量 ISA 自身**（编码/掩码/越界/原子性）——后者仍须自建（一能力一向量）。Wycheproof 多落在算法 API 的输入校验层，用处是等密码库跑起来后验「拒绝路径」。

### LFS

- **当前状态**：尚无内容。
- **立项时需补**：定位（构建缓存 / 大文件载体）、与 `.cache/` + `manifests/` 锁的关系、容量与清理策略。

### FPGA-Vast（不预留里程碑号）

- **内容**：DDR3（MIG）接入、cache（256/512 KiB）、Linux 外设（UART/定时器/设备树）、资源预算实测后校正。
- **前置**：M19 的 Genesys2 shell 与资源实测（复用同一 shell 骨架）、`m16-chipyard-009/010`、M18 的 Linux 套件。
- **存储划分（用户 2026-11-19 纠正）**：Vast **不设主 SRAM**——主存就是 DDR3（PA RAM 从 2 GiB 缩到 **1 GiB**），BootROM 从 4 MiB 缩到 **64 KiB**；片上 SRAM 只给各 cfx 使用（合计约 **512 KiB**）；此外要加 **TLB + cache**（256 或 512 KiB）。
- **BRAM 记账**：BootROM 64 KiB = 16 块；cfx SRAM 512 KiB = 128 块；cache 256 KiB = 64 块 ⇒ 208/445（47%）；cache 512 KiB = 128 块 ⇒ 272/445（61%）。余量还要容纳核（~2 万 LUT）、**MIG**（DDR3 控制器 + FIFO）、UART、调试。
- **N36 待裁：Vast 的 DDR 怎么接**（用户 2026-11-20「今天不讨论」）：
  - 现状：仿真侧核心看到的是 **TileLink 从端口**（`m16-chipyard-007`），PA RAM 已从 AXI4+`SimDRAM` 改 TL（理由：`+loadmem` 同时喂 fesvr、TL→AXI 单拍写触发 ToAXI4 断言）；
  - 上板约束：Genesys2 的 DDR3 只能经 **MIG**（AXI4 slave）⇒ 必然要有一段 TL→AXI4；
  - 两条候选（未裁）：A = 核心保持 TL、桥放 FPGA harness（`TLToAXI4` + 位宽/burst 适配 → MIG），核与仿真同构；B = 核心改回 AXI4（与 `m16-chipyard-007` 结论冲突）；
  - 若选 A 还需定：DDR 映射 PA `[0,1 GiB)`、MIG UI 位宽（32/64）与时钟比、outstanding 深度、DMA 是否共用端口、板上加载通道（UART/JTAG/Flash）。

### SBI 的设计与开发（里程碑号待用户定）

- **裁定（用户 2026-11-24）**：新增里程碑「SBI（主管系统二进制接口）的设计与开发」，**参考 OpenSBI**；**号位由用户定**（当前活册用到 M20，M21 不自动占用）。
- **现状**：`spec/DADAO-22-SBI`（0.8.0-rc）已给出调用约定与 umon/jmon、smon、`cfx_ptw`、`cfx_cache`、`cfx_hart`、`cfx_llc`、`cfx_pmem`、`cfx_time`、`cfx_uart` 各节，但**只有规范 + 最小探针**；仓库无独立固件层实现，OpenSBI 仅出现在 chipyard 子模块锁与只读参考 `.cache/refs/vivado-risc-v`，**未作为 `components/` 组件接入**。
- **首期范围（用户 2026-11-24 二次裁定）**：**先做扩展层，不做独立固件**——按 `DADAO-22-SBI` 把各核芯功能扩展的调用语义逐条做实，挂在现有 monitor/探针路径上验证；不做 M-mode 固件、不改引导链、不 fork OpenSBI（只作设计参考）。
- **缩小后仍需裁定**：① 扩展优先级顺序（建议先 `cfx_time`/`cfx_uart`/`cfx_pmem`，再 `cfx_hart`/`cfx_ptw`/`cfx_cache`/`cfx_llc`）；② 每扩展的验收平台（QEMU 单平台先行，还是三方一致）；③ 与 RISC-V SBI 扩展清单的取舍。
- **立册前仍要定**（缩小后仍悬置）：① 参考方式（fork OpenSBI / 只借分层 / 混合）；② 与 RISC-V SBI 扩展清单的关系；③ 目标平台与形态（QEMU / gem5 FS / chipyard RTL / Genesys2；tiny 与 vast 是否同源）；④ 与现有 hmon/smon 的关系（替换/并存/分阶段）；⑤ 交付与验收判据；⑥ 是否新增 `components/opensbi`（锁 + 补丁集 + `.cache` 镜像 + 节点 synced）与许可记录。
- **另挂**：只有测试专用 provider，生产 provider、`DONE/ERROR` W1C、`WAIT` 属 Linux 集成阶段（原 N9，挂本方向，不再按旧里程碑表述）。

## 裁定与索引

> 2026-12-04 清账：原「待立任务」节的 N12/N15/N18 已全部转任务并验证，条目移到文末「已转任务（归档）」；本节只保留裁定与索引。

> 2026-12-04 核对：本节原有 3 项（N12/N15/N18）均已转任务并验证，见各条末尾 `→`；本节现在应为空，新的「已定方向、只差任务书」事项才写入。

### N50. M20 收尾口径（2026-12-03，用户裁定）

- **M20 要把能修的 issue 全修掉**；`m20-linux-009`（mode-switch 首因，`ISS-086`）**留在 M20 做**，不转 M21。
- `m20-linux-010`（defconfig 缺 SYSVIPC/NET，`ISS-100`）在 M20 做。
- 只有「需用户裁定 / 外部依赖 / 明确不可修」的 issue 才可留到 M21，并逐条写明理由。
- `raise-race` livelock 已立 `ISS-m20-380`。

### N51. M20 待建任务 backlog（2026-12-03，防丢）

判据：用户要求「能修的 issue 全修」+ ABI 审计裁定。以下任务书已于 2026-12-03 建好并合入（`N51` 保留为索引）：

1. `ISS-m20-161`（futex 证据脚本注入覆盖默认日志）
2. `ISS-m20-301`（`check_cfx02_regs.py` 期望表旧寄存器图）
3. `ISS-m20-281`（`SYS_ISTTY(1/2)` 三平台不一致）
4. **qemu/gem5 ABI 非破坏批**（D16 `sigaction.sa_mask`、D17 `sin6_scope_id`、D18 `getsockopt` 端序、D19 `MINSIGSTKSZ`（qemu/gem5 侧）、D20 `target_shminfo`）——一份任务书
5. **kernel/musl/picolibc 收尾批**（D01 `MINSIGSTKSZ`（kernel）、D02 `ucontext_t` 对齐、D06 picolibc `rusage`）——一份任务书

已有任务书但未派：`m20-gem5-017/018`、`m20-infra-026`、`m20-llvm-010`。

### N52. 语义裁定（2026-12-03，用户）

- **`SYS_CLOSE(1/2)`：A = no-op**——关闭标准句柄返回 0，句柄仍可写；qemu/gem5 改为不释放，chipyard 现状即 no-op。落 `contract-semihosting §3`。
- **`SYS_ELAPSED`/`TICKFREQ`：A = 允许宿主时钟**——契约明确 QEMU 可返回宿主时钟、gem5/chipyard 返回仿真 tick；测试侧改按指令数/周期自检，不逐秒比对。
- 两者并入 `m20-integ-012`，SEE/SBI 组 **0.8.3 → 0.8.4**（Kaiwu 随 chipyard-013 的 0.4.10-rc 后再升 0.4.11-rc）。


### N53. 主会话执行纪律：禁止「说了不做」（2026-12-04，用户两次点名）

事故：多个回合里写了「已派 / 我直接派」，但同轮没有工具调用，任务实际未派；用户空等。

**三条硬规则（可机械自检）**：
1. **完成态必须同轮有工具返回**：写「已派/已建/已合/已删」之前，同轮必须存在对应的工具输出；否则只能写「待派/下一步」。
2. **派单成立判据**（三者齐才算派）：台账「进行中」有该行且含派单时间 + worktree 实际存在 + subagent 返回 sessionID。
3. **回合收尾自检**：列出本轮承诺的动作，对照工具调用；差集非空则本回合不得结束，先执行。
4. 语气与事实一致：动作未执行不得用完成语气；反之已执行的不要用「要不要我…」的征询句式。

### N54. picolibc 上板暂停（2026-12-04，用户裁定）

- `m19-fpga-014` 板级跑到 **104/215**（95 PASS / 9 FAIL；9 例中 7 例 FP 数学的期望是 QEMU 失败运行 0B/exit=1，属 oracle 无效，另 `test-posix-time` 需时间字段归一）。
- 用户裁定：**先停，做其它任务**。恢复条件与入口：从第 105 例续跑（runner 断点清单），7 例 FP 改用 chipyard/gem5 重取 oracle；板级载荷已清。
- **2026-12-04 追加裁定**：`m19-fpga-014` **退回「未开工」**；等 M19 其它任务全部结束后，先**重新编译 picolibc 及其测试**，再上板；上轮 104/215 只作参考，不承认为证据。

### N55. 100 MHz 任务单列（2026-12-04，用户裁定）

- `m19-chipyard-026`（100 MHz 第三刀）**单列独占**：从派单到合入，chipyard 组件不得并行其它任务（028 uartpty、022 TSI、025 多放核、integ-005 的 chipyard 部分全部后置）。
- qemu/gem5 侧（integ-005 的 qemu+gem5 部分）不受限，可并行。
- 节点槽位只归 026；重跑综合前先确认无其它 chipyard 综合在跑。

### N56. 修正 N55：026 可与其它 chipyard 任务并行（2026-12-04，用户裁定）

- 撤销「026 单列独占」；改为**按文件/补丁不相交并行**：026（`WumingCore`/`WumingRegFile`）可与 028（`testchipip uart.cc`）、022（TSI）、025（power/BootROM）同时进行。
- 同文件冲突时，后完成者以 master 为 base **重导出补丁**（整文件补丁禁手工拼接）。
- 节点综合可并行，但槽位 owner 分开、载荷目录不同。


## 已转任务（归档）

> 2026-12-04 从「待立任务」移入；内容仅为追溯，任务本身见各条 `→`。

### N12. 长仿真「证明它还在跑」的心跳（**待办**，已裁 A+C）

- **问题**：单例内部零信息（只有 `ps` 和完成行），无法区分「慢」与「挂死」。已核事实：chipyard/Verilator 的 `trace_count`/`+cycle-count` 只在结束时打印，`+verbose` 是逐周期 printf（代价过高）；gem5 stats 只在结束时写 `m5out/stats.txt`。
- **已裁（用户 2026-11-29）**：**不允许改 chipyard `TestDriver.v`**（B 否决，sim md5 与冻结基线不动）；采用 **A + C**，频率 **60 s**，落运行期日志。
  - **A**：宿主 runner 每 60 s 写一行 JSONL（在跑例 + 已跑时长 + `/proc/<pid>/stat` utime + `semi.out` mtime）；
  - **C**：gem5 `configs/dadao/se_timing.py` 用分块 `m5.simulate(chunk)` 循环，每块打印 `curTick()`（零 C++ 改动）；
  - **D**：三种心跳统一格式 `ts / task / case / cycles_or_utime / eta`，由看板汇总。
- **判据**：① 心跳不改仿真结果（chipyard 只写 stderr、不进 `semi.out`；gem5 走配置层分块）；② 降速 < 1%（开/关对比）；③
**→ 已转 `m20-infra-037`（已验证）** 必须能区分「慢」与「挂死」（最近 N 分钟周期/utime 增量 = 0 ⇒ 判挂）；④ 与单二进制纪律兼容。

### N15. `tests/inst.yaml` 的 `platforms:` 字段去留（**已裁 B**；用户 2026-12-04）

- `m15-infra-001` 已把机型/引擎/套件的真源迁到 `contracts/machine.yaml` + `exec-envs.yaml` + `tests-matrix.yaml`，但 `tests/inst.yaml` 里 **273 处 `platforms:`** 仍在，与 `exec-envs.yaml` 的 `engines` 语义重叠。
- 待裁：① 保留（改名 `engine`/`mode`）还是废弃、用例适用范围统一用 per-case `profiles:`；② `user`（qemu-user / gem5-se）在执行环境契约里已归独立 env，是否还需 per-case 标注。

**裁定（用户 2026-12-04，B + 语义细则）**：废弃 `platforms:`，改 per-case `profiles:`，取值 `tiny` / `vast` / `user`，并逐条重判 `system`（不做批量映射）：

- `tiny`：Kaiwu-Tiny FS，**只能裸机/内核**，不得与 `user` 组合。
- `vast`（单独）：Vast 上**裸机**跑，不需要内核。
- `vast` + `user`：**需要在 Vast 上启动内核**后再跑用户态程序（也覆盖 qemu-user / gem5-se 的用户态执行）。
- `user` 本身隐含 `vast`：校验器须拒绝「只有 `user` 没有 `vast`」；`tiny` + `user` 非法。
- 引擎/模式不再写在用例上，由 `contracts/exec-envs.yaml` 决定。
**→ 已转 `m20-testcases-057`（已验证）**

### N18. `tests/inst` 头注释模板化（**已裁 A**；用户 2026-12-04）

- 272 个文件的头注释重复约 3,780 行（占 13%）；收益最大但会引入生成器。
- 需用户先定「只统一字段」还是「加自动生成」。

**裁定（用户 2026-12-04）**：**只统一字段、尽量缩减、不引入生成器**。字段名/顺序/必填项统一，用静态检查保一致；头注释
**→ 已转 `m20-testcases-058`（已验证）**保留人工说明，不做生成。落点 `m20-testcases-058`。
