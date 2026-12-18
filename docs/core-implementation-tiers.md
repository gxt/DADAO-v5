# 核实现分层（core implementation tiers）

> **定位**：本册定义 `dadao-wuming` / `wuqing` / `wuxing` 三个**核实现型号**的分层口径、平台映射与不变量；是**实现口径**，不是 ISA 规范。
> **真源关系**：ISA 可见语义以 `sdd/spec/` 为准；平台存储几何真源为 `sdd/data/machine.yaml` 与 `sdd/spec/Kaiwu-测试机运行环境.md`；本册只回答「有哪些核型号、各自对应什么微架构、在哪些平台验证」。
> **周期细节**：Tiny/Vast 存储差别大，周期逐册见 `docs/core-wuming-cycle-model.md`（Tiny 实测 + §8 平台对照）、`docs/core-wuming-latency-and-fmax.md`（Tiny/Vast 实测）、`docs/core-wuqing-cycle-model.md`（仅 Tiny 实测）与 `docs/core-wuqing-microarch.md` 附录 F（Vast 结构、无周期实测）；本册不复制周期表，也不把 Tiny 表当 Vast 通用值。
> **状态**：口径已冻结（2026-11-13 用户裁定）；`wuqing` 已有 RTL 实现（Tiny/Vast 配置），`wuxing` 尚无 RTL 实现。

## 1. 两条正交轴

- **轴 A：微架构类别**——决定 RTL 结构与验证重点（见「三个核型号」）。
- **轴 B：机器能力**——Tiny / Vast；决定存储几何、cache / MMU / PTW / 中断与可见拍数。
- 两轴独立组合：机器能力不随核型号改变，核型号不隐含机器能力。Linux bring-up 只依赖轴 B 的 Vast + MMU，不被核演进阻塞。

### 1.1 平台存储与拍数口径（轴 B 事实表）

| 项 | Kaiwu-Tiny | Kaiwu-Vast |
| --- | --- | --- |
| 存储组成 | BootROM 8 KiB + 主 SRAM 256 KiB + hmon SRAM 8 KiB（48 位核内地址） | BootROM 64 KiB + PA RAM 1 GiB（VA 经 PTW）+ smon/hmon 各 64 KiB + 7×8 KiB cfx SRAM（ptw/cache/hart/pmem/uart/time/power） |
| cache / MMU / PTW | 无 cache / 无 MMU / 无 PTW / 无 TLB | 每侧 64 KiB L1 I/D `GewuCache`（VPO 索引/PA tag，I 只读、D 写回+写分配，8 beat 行填充/回写）；共享 `GewuPtw`/TLB/叶子 PTE 缓存（2×8 PLRU） |
| 取指 / 访存路径 | 直连同步 SRAM（无 cache/TLB 维护语义） | 取指四路径：BootROM、hmon/mode SRAM 旁路（`VA[47:42]≠0`）、内存窗口 TLB+I-cache 命中、I-cache 缺失行填充（页表走查另经 A/D）；访存经 TLB+D-cache 命中/缺失/写回或直接物理 beat |
| 拍数口径 | `wuming`/`wuqing` 逐族均以 Tiny 实测为源（`WumingTinyConfig`、`WuqingTinyTraceConfig`） | `wuming` 仅 hmon SRAM 路径有全族实测（BootROM 仅简单指令；内存窗口重整后未重测）；`wuqing` Vast 逐指令周期**未测、不得外推** |

- 读数指引：`wuming` 的 Tiny/Vast 典型族对照见 `docs/core-wuming-cycle-model.md` §8 与 `docs/core-wuming-latency-and-fmax.md` §2/§3；`wuqing` 周期册仅覆盖 Tiny（`docs/core-wuqing-cycle-model.md` §0），Vast 结构见 `docs/core-wuqing-microarch.md` 附录 F。
- 集中对照（存储、取指/访存路径与实测引用）：`docs/core-gewu-machine-state.md` §1.4。

## 2. 三个核型号

### `dadao-wuming` — 非流水化 / 多周期

- 无流水寄存器，逐拍推进；「单周期」只是历史称呼，**不是每条指令 1 拍**——多寄存器、`ldm`/`stm`、FP 除法/开方都为多周期。
- 现状：chipyard 有 `WumingTinyConfig`（`Kaiwu-Tiny`，无 cache/MMU）与 `WumingVastConfig`（`Kaiwu-Vast`，PTW/TLB + 64 KiB/侧 L1 I/D + PA RAM）；同一指令在 Tiny/Vast 上取指与访存拍数不同（见 §1.1、周期册 §8 与 latency 册 §3）。
- 不在本核上做流水化改造。

### `dadao-wuqing` — 顺序流水线 / 单发射

- 经典 IF-ID-EX-MEM-WB；重点是**可时序评估**。
- 现状：已有 RTL 实现（`WuqingTinyConfig` / `WuqingVastConfig`，五功能段与微架构见 `docs/core-wuqing-microarch.md`）；周期册仅覆盖 `WuqingTinyTraceConfig` 实测。
- 后续可扩为**顺序多发射**（宽度参数化，不新建 generator）。
- 结构溯源：DADAO 参考实现的 5 级核（Sodor 血统，仅结构参考，不复制代码）。

### `dadao-wuxing` — 乱序执行

- 对标 BOOM 类乱序核；**设计复杂度与发射宽度现在不讨论**；**尚无 RTL 实现**。
- 可参考的参数区间（chipyard BOOM）：Small decode 1 宽 / ROB 32；Medium 2 / 64；Large 3 / 96；Mega 4 / 128。

## 3. 平台映射

- **gem5 现行 CPU 模型**（tiny/vast 两 profile；SE 只有 user）：`AtomicSimpleCPU` 为功能/语义参考，`MinorCPU` 为时序参考（结构时序与内存系统，不承诺逐拍等于 RTL，也不消费 wuming 周期表）；`TimingSimpleCPU` 已退役，`o3` 未实现。
- **chipyard RTL**：`wuming`（Tiny/Vast）与 `wuqing`（Tiny/Vast）均有 RTL 实现；`wuxing` 尚无 RTL。
- 同一核型号在 chipyard RTL 与 gem5 模型上要求一致：**语义一致 = 同向量同结果**；周期数值以 chipyard RTL 的 `docs/core-*` 周期册为准，gem5 时序参考不做逐拍回填、不设阈值。
- 读拍数前先看平台：Tiny/Vast 存储与取指/访存路径不同，同一条指令整条拍数可差数拍以上（见 `docs/core-wuming-latency-and-fmax.md` §3/§9 与 `docs/core-gewu-machine-state.md` §1.4）。

## 4. 不变量

1. 分层只改 RTL/config 命名与验证目标，**不改 ISA / ABI / spec 可见语义**。
2. 一个 ELF machine；不复制 binutils 的 `bfd_mach_dadao_*` 三编号；不按型号分 `-mcpu` 语义。
3. 同一微架构族参数化（BOOM 式），不做多套独立 RTL 树。

## 5. 与其他文档的关系

- `sdd/spec/`：ISA / ABI / 机器语义的唯一真源；本册不重复。
- `sdd/spec/Kaiwu-测试机运行环境.md` 与 `sdd/data/machine.yaml`：Tiny / Vast 的机器定义与存储几何。
- `docs/core-wuming-cycle-model.md` / `docs/core-wuming-latency-and-fmax.md`：wuming 周期模型（Tiny 实测）与 Tiny/Vast 实测报告（含未测项）。
- `docs/core-wuqing-cycle-model.md` / `docs/core-wuqing-microarch.md`：wuqing Tiny 周期实测与 Tiny/Vast 微架构（Vast 见附录 F）。
- `docs/core-gewu-machine-state.md` §1.4：平台存储、取指/访存路径与拍数口径集中对照。
- `docs/core-gewu-structure-rocket.md`：Gewu 结构重整（Vast 约束与存储前提）。
