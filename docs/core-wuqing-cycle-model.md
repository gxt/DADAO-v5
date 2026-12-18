# wuqing 核的指令周期模型（`WuqingTinyTraceConfig` / Kaiwu-Tiny 实测；Kaiwu-Vast 未测）

> **定位**：本册记录 `dadao-wuqing` 核（Rocket 式五功能段顺序流水线、单发射）在 **`Kaiwu-Tiny`（无 cache / 无 MMU / 无 PTW，SRAM 直连）平台**每条（族）指令的**周期实测模型**，是**实现口径**，不是 ISA 规范；`Kaiwu-Vast`（PA RAM + PTW/TLB/PTE 缓存 + 64 KiB/侧 L1 I/D `GewuCache` + 64 KiB smon/hmon）不同，本册 Tiny 拍数不套用 Vast，Vast 逐指令周期**未测、不得外推**（平台口径见 §0、结构见 `docs/core-wuqing-microarch.md` 附录 F）。
> **真源关系**：指令**语义**以 `sdd/spec/SimRISC-0x`、`sdd/spec/DADAO-12` 为准；**流水线结构、级间边界与结构判据**以 `docs/core-wuqing-microarch.md` 为准；**周期数值仅以本册为权威**（微架构册 §6.3 只保留摘要并指向本册，§7 是与 Minor 的参数同源面；`WuqingParams` 的周期类初值与本册 S 表同步）。`sdd/data/wuming-cycles.yaml` 属 wuming/gem5 侧契约，不是 wuqing 的周期来源。本册不改任何语义、不新增拍数规格，也不改 `sdd/`。
> **口径**：测量配置为 `WuqingTinyTraceConfig`（Tiny，无 cache/MMU，取指/访存直连 SRAM、共享 SRAM 端口仲裁）；`latency` = 该指令 **EX 入口**（`trace-ex`）到**最后一次**写口排空（`trace-wr`）的拍差；`first_write` = 到**首次**写口排空的拍差；`gap` = 顺序后继的 EX 拍差（仅保留「顺序后继且两侧均非控制转移」的样本）；块传送用 `retire − exec` 占用拍。逐 id 取值给样本**中位**，并附 `min–max/n` 表示上下文方差。
> **状态**：**新结构实测重标（2026-12-14 Rocket 结构重整后的 275 镜像校准；2026-12-16 FP 加减乘独立等待参数对齐）**；S5–S18（含 S16b `fpAddMulLatency`）、逐 id 实测与聚合 CPI 均来自最终结构。旧结构数值仅作历史，见 `docs/core-wuqing-microarch.md` §6.4（不作目标/判据/门控通过依据）。
> **数值来源（唯一权威口径）**：本册数值取自 **chipyard wuqing RTL 仿真**的 `WuqingTinyTraceConfig` + trace producer 实测（275 镜像、263 个 ISA id、537680 条解码指令）；仅 Kaiwu-Tiny 平台，`WuqingVastConfig` 的 Vast 逐指令周期**无实测、不得用 Tiny 值外推**；gem5/QEMU 的数字不得反填本册（三平台一致只作功能旁证）。`WuqingTinyAsyncConfig` 的异步剖面（`asyncIntrProfile=true`：额外加入 `cfx_hart` 与核内 `archTime` 每拍自增）**测试专用，不入生产参数，也不作为本册标定输入**。

## 0. 平台口径（Kaiwu-Tiny / Kaiwu-Vast）

| 项 | Kaiwu-Tiny | Kaiwu-Vast |
| --- | --- | --- |
| 存储组成 | BootROM 8 KiB + 主 SRAM 256 KiB + hmon SRAM 8 KiB | BootROM 64 KiB + PA RAM 1 GiB（VA 经 PTW）+ smon/hmon 各 64 KiB + 7×8 KiB cfx SRAM（ptw/cache/hart/pmem/uart/time/power） |
| cache / MMU / PTW | 无 cache / 无 MMU / 无 PTW / 无 TLB | 每侧 64 KiB L1 I/D `GewuCache`（VPO 索引/PA tag，I 只读、D 写回+写分配，8 beat 行填充/回写）；共享 `GewuPtw`/TLB/叶子 PTE 缓存（2×8 PLRU） |
| 取指 / 访存路径 | 直连同步 SRAM（`sramLatency=4`；取指与访存共享 SRAM 端口仲裁） | 取指四路径：BootROM、hmon/mode SRAM 旁路（`VA[47:42]≠0`）、内存窗口 TLB+I-cache 命中、I-cache 缺失行填充（页表走查经 A/D）；访存经 TLB+D-cache 命中/缺失/写回或直接物理 beat；核内窗口直连 |
| 本册适用性 | 实测（`WuqingTinyTraceConfig`，275 镜像） | **未测、不得外推**（无 Vast 逐指令周期实测；Tiny 的 `latency`/`gap`/S5–S18 不适用于 Vast） |

- 本册 §1–§6、§2.2 S5–S18 与附录 A 的全部数值均来自 `WuqingTinyTraceConfig`（Tiny 无 cache/MMU/SRAM 直连）；`Kaiwu-Vast` 的 PTW 走查、TLB 查表、I-cache 缺失/8 beat 填充、D-cache 命中/写回与 PA RAM 往返都会改变拍数，当前无 Vast 周期实测，**不得用 Tiny 值外推**。
- Vast 接入的存储/流水行为见 `docs/core-wuqing-microarch.md` 附录 F（`WuqingVastFetch`/`WuqingVastMem`）；平台存储集中对照见 `docs/core-gewu-machine-state.md` §1.4，wuming 平台拍数对照见 `docs/core-wuming-cycle-model.md` §8。

## 1. 测量方法与口径

### 1.1 载体与 trace producer

- **配置与开关**：`WuqingTinyTraceConfig` 打开 `WuqingParams.traceField=true`（生产 `WuqingTinyConfig`/`WuqingTinyFPGAConfig` 保持 `false`，不建影子寄存器堆/影子 RAS），运行加 `+trace-field=1` 才打印；`+trace-ex`/`+trace-wr`/`+trace-retire` 为同一次运行的三个观测点。
- **镜像**：`tdd/inst/**/*.S` 的 **275 个镜像**（263 条 ISA id 各一镜像 + 12 个定向/伪指令/异常补充镜像），由 `llvm-mc` 汇编、`ld.lld` 链接、`+loadmem=` 装入 `WuqingTinyTraceConfig` 全核准跑；每个镜像独立 `+semiout` 与日志。
- **trace 观测点**（按程序序 `seq` 归并，指令按 ISA 解码器解码；解出 **263 个 id**）：
  - `trace-ex seq ip insn cycle`：指令进入 **EX** 的拍（EX 入口）。
  - `trace-wr seq bank idx old val cycle`：**WB 写口排空**一条目的拍（多目的指令每个写口条目各一条；按 `seq` 归并到指令）。
  - `trace-retire seq pc insn exc cycle`：**WB 提交/退休**拍（`commit`，含 `exc`）；多周期单元结果晚于退休落库时按 `seq` 标签归并。
- **统计范围**：275 镜像合计解码 **537680** 条指令；总 span **3503093** 拍（逐镜像 `last EX − first EX` 之和）。较上次重标 +1 条解码记录来自 `ftsub_orrr_rf` 在 `SYS_EXIT` 后一拍进入 EX 的 1 条未退休记录（275/275 功能签名与旧基线逐槽相同）。逐镜像 `n`/`span`/`CPI` 清单见运行期证据目录的 `cycle-record.json`。

### 1.2 度量定义

| 度量 | 定义 | 用途 / 说明 |
|---|---|---|
| `latency` | 该指令最后一次 `trace-wr` 的 `cycle` − `trace-ex` 的 `cycle` | EX 入口到**最后一次**写口排空；多目的指令取最后一个目的落地；附录逐 id 表主列 |
| `first_write` | 该指令首次 `trace-wr` 的 `cycle` − `trace-ex` 的 `cycle` | 首个结果可见（WB→ID 旁路在排空同拍可见）；S12–S16 参数标定用 |
| `gap` | 下一条指令的 `trace-ex` − 本条 `trace-ex` | 仅保留 `next.ip == cur.ip + 4` 且两侧均非控制转移（`br.`/`jump`/`call`/`ret`/`trap`/`escape`/`swym`）；反映发射间距/吞吐，不是单条指令延迟 |
| 控制转移重定向 `gap`（S5） | 跳转成立的控制转移（`br.*` taken、`jump`、`call`、`ret`）到下一提交指令的 EX 拍差 | 重定向惩罚标定；不进入逐 id 的普通 `gap` 列 |
| 同步异常/`escape` handler `gap`（S5） | `trap`/`escape` 提交后到下一条指令的 EX 拍差 | 覆盖 `sCheck+sEvent+holding+wbq 排空+redirect` 路径 |
| 块传送占用（S18） | 该指令 `retire − exec`（按元素数 `N` 分桶） | 拟合 `blockModel`；与 `first_write`/`gap` 分开 |

- **无写目的 / 无样本**：`trace-wr` 只在写口条目 `old ≠ new` 时打印（覆盖 `rd`/`rb`/`rf`、FCSR 与 RAS 事件）；`latency` 列记 `—` 表示该 id 无 `trace-wr` 样本（无写目的如 `st.*`/`stm.*`/`cfx2rc`/`trap`/`escape`/`fence`/`swym`，或写 RA 组/写值未变未产生该 trace 记录如 `ld.o ra`/`ldm.o ra`/`rd2ra`，或控制转移类）；`gap` 列记 `—` 表示被过滤（两侧含控制转移/异常）或无样本。控制转移与 `trap`/`escape` 的重定向代价由 S5 另列（逐 id 表不重复）。
- **多目的与写口排空**：`wbq` 是 WB 写口缓冲，按程序序 FIFO，**每 bank 每拍最多 1 写**；`rrrr` 双目的、`ldm`/块复制/分类/`ra2rd`/`rd2ra` 最多 63 个目的在提交后拆成写口条目摊成多拍。因此多目的指令的 `latency − first_write` 反映目的落地拍数，`latency` 不是单元内部延迟；`ldm`/`stm` 的部分生效与异常不产生回滚（`DADAO-12`），块传送另按 S18 模型计。
- **块模型 `blockModel = (1, 6, 3)`**：`stm.*` 占用 = `1×N + 6×beats + 3`；`beats = ⌈(addr % 8 + N·w) / 8⌉`（8 B beat；窄元素按起址相位打包，`addr % 8` 为起址相位）；`ldm.*` 同式再加 **1 拍**结果 push 偏置。最大 N（63）实测/模型比 ≤ 1.04（实测最大 1.032，`ldm.sb` N=16）。
- **样本统计与上下文方差**：逐 id 统计聚合该 id 在**全部 275 镜像**中的所有出现（`n` 为样本数，可从个位数到十万级；同一 id 在不同镜像/前后指令/操作数/地址相位/端口竞争下拍数不同）。因此给「中位 + min/max + n」，中位用于标定，`min–max` 只表示观测到的上下文范围，不是静态上下界。典型上下文现象：`ld.o` 目的为 `rd`（n=43498）中位 10、目的为 `rb`（n=2776）中位 18（共享 SRAM 端口竞争）；`ld.*` 逐样本 `first_write` min 9 / max 19；`cfx2rd` `first_write` 4–11（单 `addr` 端口/在途写 stall）；块传送最大 N=63 时 `latency` 可达 515 拍。校准值一律取中位或设定口径，不把 `max` 当固定拍数。
- **上下文方差与标定值的区分**：逐 id 附录的中位是「该 id 在混合上下文中的中位」；参数标定（S12–S16 的 `first_write` 最小值/逐样本中位、S17 的 `gap` 中位、S18 的固定样本 `N` 桶）在 §2 明确写出取样口径，二者不可互相替代。

### 1.3 旧结构数值

旧结构（ID 双拍、旧 F1/F2、旧 MEM 逐元素迭代等）的 S5–S18 数值与频率记录只保留在 `docs/core-wuqing-microarch.md` §6.4 历史记录，仅作历史事实，不作目标、判据或门控通过依据。

## 2. 分类与结构模型

按**流水执行/结构特性**分类（不按 ISA 册号）；逐册/逐 id 数据见 §3 与附录 A。

### 2.1 结构类与实测特征

| 类 | 指令族（按助记符） | 实测特征（中位；范围见附录） | 结构原因 |
|---|---|---|---|
| 简单整数/逻辑/比较/条件写/移位位操作/扩展 | `add.*`/`sub.*`/`aip.*`/`cmp.*`/逻辑与移位/轮转/`rev.*`/`ext.*`/`ctlz`/`ctpop`/`cttz`/`clmul`/`orr*`/`set.*`/`or.w`/`andn.w`/`cs.*`（`rd`） | `latency` 中位 4–11、`gap` 中位 1–8；单目的 `first_write` 最小 4；`rrrr` 双目的 `latency` 5–8（第二目的多一拍排空） | 单拍 EX + EX→MEM→WB 寄存边界；结果经 WB 写口入 `wbq` 排空，WB→ID 前推同拍可见；1A 第三源（`cs.*`/FMA）在 ID stall 1 拍 |
| 控制转移 | `br.*`/`jump`/`call`/`ret` | 逐 id `gap` 被过滤为 `—`；S5 控制转移重定向 issue gap 中位 **12**（`br.*` 12、`jump` 14、`call` 13、`ret` 15） | EX 算条件/目标 → 寄存进 `ex2mem` → **由 MEM 发起 redirect**（`ret` MemRAS 目标在 MEM 读出），重定向清前端 s1/s2/fq/IBuf/ID/EX；`ret` 逐 id `latency` 仅 2 个样本（4 拍），控制代价以 S5 为准 |
| 多周期整数 `mul`/`div`/`rem` | `mul.*`/`div.*`/`rem.*` | `mul` `first_write` 最小 13（中位 14）、`gap` 中位 3；`div`/`rem` `first_write` 15/23/39/71（8/16/32/64 位）、`gap` 中位 3 | EX 发射到统一写回队列（MDU）；单元内部延迟 9/67（窄 `W+3` = 11/19/35/67）不变；WB 单一提交 + `wbq` push/drain 偏置 **+4** |
| FPU 各单元 | `ft*`/`fo*`（`ftfma`/`fofma`、`ftdiv`/`fodiv`、`ftroot`/`foroot`、`ftrem`/`forem`、FP 加减乘、转换、分类、比较、min/max、符号、缩放/取整）、`cs.* rf`、`set.w rf` | FMA `first_write` 最小 15；`ftdiv`/`ftroot` 34、`fodiv`/`foroot`/`forem` 63；FP 加减乘 `first_write` 最小 11（latency 中位 13）；转换/缩放/取整 11；min/max/cmp 5–7；分类 6–14；符号 7；`gap` 中位 1–65 | 统一写回队列 + WB 单一退休点；FP 结果队列偏置 **+2**；FP 加减乘独立等待参数 `fpAddMulLatency`（= wuming B4 7 + wuqing 发射到结果寄存偏置 2）；`ft` 窄写只改低 32 位（`MASK` 条目）；`fpSlow` rounder `split=2` 结构不变 |
| 单次访存 `ld`/`st` | `ld.*`/`st.*`（非 `ldm`/`stm`） | `ld` `first_write` 中位 10（逐样本 46593 个，min 9/max 19；窄 `ld` 中位 12；`ld.o rb` 18）；`st` 无写目的 `latency` 为 `—`；`gap` 中位 1–14 | MEM 单次访存子块直连 SRAM（`sramLatency=4`），响应入寄存边界；取指与访存共享 SRAM 端口仲裁造成上下文波动；`ldLatency=10` 为标定上界 |
| 多元素/块传送/复制/分类 | `ldm.*`/`stm.*`、块复制 `rd2rd`/`rb2rb`/`rb2rd`/`rd2rb`/`rf2rd`/`rd2rf`/`rf2rf`/`ra2rd`/`rd2ra`、`ftcls`/`focls` | S18 模型 `1×N + 6×beats + 3`（`stm` 残差中位 0；`ldm` +1 拍 push 偏置）；`ldm` `latency` 中位 14–21.5（最大 N=63 可达 515）；复制 `latency` 6–10、分类 8；`gap` 中位 1–10 | MEM 独立迭代器子块每拍 1 元素/beat，按 8 B beat 打包/拆包（起址相位）；`wbq` 多目的按序落地；分类/打包只取 `auxCaptured` 寄存 |
| 原子 `lr`/`sc` | `lr.*`/`sc.*` | `lr` `latency` 中位 12（min 12/max 18）、`gap` 中位 3–13；`sc` `latency` 中位 10（4–12）、`gap` 中位 3 | MEM 单次访存内「重读—比较—写」；`lr` 走写口 lane 写；1 项保留寄存器 |
| cfx/Gewu/同步异常/异步中断边界 | `cfx2rd`/`cfx2rc`/`trap`/`escape`/`fence`/`swym` | `cfx2rd` `latency` 中位 11（4–11）、`gap` 中位 **12**（S17）；`cfx2rc` 无写目的、`gap` 中位 1；`fence` `gap` 3；`trap`/`escape` handler gap 中位 20/25（S5）；`swym` 不取中断、`swym N` 占 `1+N` 拍 | cfx 读在 ID/EX（Gewu 组合读捕获到核寄存器），写/事件统一在 WB 提交；Gewu 寄存输出 `redirect.valid` 前 holding ≥2；单 `addr` 端口仲裁/在途写 stall；异步中断只在 WB 指令边界按 §5.5.2 不变量进入 |

### 2.2 S5–S18 新结构实测表

> 参数初值 = `WuqingParams.scala` 源码默认值 = elaboration 打印的 `WuqingCore: params`（S16b `fpAddMulLatency` 为 `WuqingMdu` 源码常量 9，不在 `WuqingParams`）；实测 = 最终 275 镜像 `WuqingTinyTraceConfig` trace（§1）；偏置 = 实测 − 参数（多值按位）。微架构册 §6.3 只保留本表摘要，§7 为同源参数面。

| 项 | 参数初值 | 新实测 | 偏置 | 口径 / 来源 |
|---|---|---|---|---|
| S5 `redirectPenalty` | 12 | 12 | 0 | 控制转移重定向 issue gap 中位 12（`br.*` 12 n=65707 min 11/max 33、`jump` 14 n=5381 min 12/max 32、`call` 13 n=21 min 11/max 28、`ret` 15 n=20 min 11/max 31；275 镜像 trace） |
| S6 `wbToIdBypass` | 1 | 1 | 0 | WB 路径依赖对 44,949 个：消费者在产者写口排空后 1 拍发射（中位 1，n(delta=1)=40,025） |
| S7 EX/MEM→ID 三档前推 | 开（`memToExBypass=false`） | 1 | — | 相邻依赖对（早于产者写口排空的前推路径）最小 issue gap 1 拍（early-forward 81,660 对中 gap=1 有 16,031 对；EX 档旁路标签在 EX 从 `ex2mem` 取数） |
| S12 `ldLatency` | 10 | 10 | 0 | `ld.*`（非 `ldm`）逐样本 `first_write` 中位 10（46,593 样本，min 9/max 19；窄 `ld.*` 中位 12；`ld.o rb` 长上下文 18 由共享 SRAM 端口竞争） |
| S13 `mulLatency` | 9 | 13 | +4 | 8 个 `mul.*` 的 `first_write` 最小 13（偏置 = WB 提交 + `wbq` push/drain；单元内部延迟 9 不变） |
| S14 `divLatency` / `rem` | 67 | 71 | +4 | 64 位 `div`/`rem` 的 `first_write` 最小 71；窄 8/16/32 位 = 15/23/39（偏置同为 +4；单元内部延迟 `W+3` = 11/19/35/67） |
| S15 `fpDivLatency` | (32, 61) | (34, 63) | (+2, +2) | `ftdiv`/`ftroot` 最小 34、`fodiv`/`foroot` 最小 63（WB 结果队列偏置） |
| S16 `fmaLatency` | 13 | 15 | +2 | `ftfma`/`fofma` 的 `first_write` 最小 15 |
| S16b `fpAddMulLatency` | 9 | 11 | +2 | `ftadd`/`ftsub`/`ftmul` 与 `foadd`/`fosub`/`fomul` 的 `first_write` 最小 11（中位 13，n=117）、latency 中位 13；参数 = wuming B4 7 + wuqing 发射到结果寄存偏置 2，实测偏置为 WB 结果队列 +2 |
| S17 `cfxLatency` | 12 | 12 | 0 | `cfx2rd` `gap` 中位 12（n=5508，min 1/max 12；`first_write` min 4/中位 11/max 11）；生产 Tiny 无异步源；含单 `addr` 端口仲裁/在途写 stall |
| S18 `blockModel` | (1, 6, 3) | (1, 6, 3) | 0 | MEM 迭代器模型 `1×N + 6×beats + 3`（8 B beat，窄元素按起址相位打包）；`stm.*` 残差中位 0、`stm.b` N=1/8 中位 10/17、`stm.o` N=1/2 中位 10/17；`ldm.*` 加 1 拍结果 push 偏置（实测残差中位 +1）；最大 N 实测/模型 ≤1.04 |

### 2.3 控制转移、同步异常/`escape` 与结构偏置

- **S5 控制转移**：重定向由 MEM 在控制转移结果（EX 计算、寄存进 `ex2mem`）后发起，清前端 s1/s2/fq/IBuf 与 ID/EX 年轻条目，目标取指重新走 s0/s1/s2/fq/IBuf；`br.*` 不成立走顺序路径无惩罚。`jump` 比 `br.*` 多约 2 拍来自取指目标/前端重填上下文；`call`/`ret` 样本少（n=21/20），中位只作观测。
- **同步异常 / `escape` 提交路径**：WB 提交路径 = `sCheck(1)+sEvent(1)+holding(≥2，等 Gewu 寄存 redirect)+wbq 排空+单拍 redirect`（旧 MEM 提交口径作废）；275 镜像实测 handler issue gap：`trap_ciii_cfx` 中位 20（n=847，min 18/max 25）、`escape_ciii_cfx` 中位 25（n=1228，min 18/max 25）；定向 `+trace-gewu=1` 实测 holding ≥2 拍。同步异常不产生架构写；`ldm`/`stm` 已生效元素按 `DADAO-12` 保留。
- **结构偏置（WB 单一提交 + `wbq`）**：整数 MDU 单元内部延迟 `mulLatency=9`/`divLatency=67`（`W+3` 窄）不变，但结果经统一结果队列到 WB commit，再由 `wbq` push/排空 ⇒ `first_write = 参数 + 4`（S13/S14）。FP 单元结果经 WB 结果队列/提交 ⇒ 偏置 +2（S15/S16/S16b；S16b 的 FP 加减乘独立走 `fpAddMulLatency`）。`ldLatency` 是标定上界/中位（S12）而不是额外等待参数；`cfxLatency` 反映 `gap` 中位（S17）而不是单次组合读延迟。
- **块模型偏置（S18）**：`stm.*` 占用 `1×N + 6×beats + 3`；`ldm.*` 加 1 拍结果 push（残差中位 +1）；窄元素按 8 B beat 打包时 `beats` 含起址相位，非 8 B 相位组可能多 1 beat；最大 N 实测/模型比最大 1.032（≤1.04）。`ldm`/`stm` 部分生效元素不回滚。
- **异步中断边界**：只在 **WB 提交点的指令边界**进入；进入前停发射并等待所有老指令提交/排空（多目的写、MDU 退休、store/fence、wbq 空、Gewu 老写提交）；**不 flush/abort `wbq`**，只按 `seq` 杀年轻；`swym` 期间不取中断；源 pending 只在软件 ack（W1C）清；入口走 `intr.valid`/`intr.ack`/`intr.vector` 寄存协议。生产 Tiny 无异步源（`intr.valid` 恒 0），异步入口拍数不进入生产参数；`WuqingTinyAsyncConfig`（`asyncIntrProfile=true`）只用于覆盖 Gewu timer/pending/ack/入口帧真实路径的测试剖面。

### 2.4 为什么 wuqing 的 `latency`/`gap` 与 wuming 执行拍数不同

- **口径不同**：`docs/core-wuming-cycle-model.md` 的 §3 给的是 **wuming 执行/写回拍数**（`EXEC`→`wb-apply`/单元 `done`），其相邻 `EXEC` 差另含取指往返（从 `EXEC` 到写回完成，不含下一条取指；取指单独列 §5）。本册 `latency` 从 **EX 入口到 `wbq` 写口排空**，`gap` 是相邻 EX 入口差（吞吐间距，含结构冒险/上下文，不是单条执行拍）。
- **结构不同**：wuqing 为 Rocket 式五功能段，所有指令经 `EX→MEM→WB` 寄存边界（无跳过 MEM 直通）；WB 是唯一提交点，结果经 `wbq` 按 bank 每拍 1 写落地，依赖可见性受 WB→ID 旁路与 scoreboard 约束；wuming 执行/写回结构更短、无双目的 `wbq` 摊拍与 MEM 独立迭代器等。例如：wuming `add` 执行/写回 1 拍，wuqing 单条 `latency` 中位 4–11、`gap` 中位 1–8（上下文依赖）；wuming `ld` 6 / `st` 7（`EXEC` 之后到写回完成，不含 `EXEC` 拍；含 `EXEC` 为 7/8，取指另计），wuqing `ld` 中位 10（含 SRAM 往返与 EX→MEM→WB 寄存边界）；wuming `mul` 执行 1 拍（双目的 2；整条 Tiny 5–6）/ `div` 65（执行；整条 Tiny 69），wuqing `mul` 13 / `div` 71（单元内部延迟同源参数 + 新结构 WB/wbq 偏置）；wuming 块传送 `1×N + 5×beats`，wuqing `1×N + 6×beats + 3` + `ldm` 1 拍 push。
- 因此不得用 wuming 表值反填 wuqing，也不得把 wuming 的相邻 EXEC 差与本册 `gap` 直接逐拍相等比较；两侧只作参考比值（见 `docs/gem5-minor-cycle-layering.md`，不设阈值）。

### 2.5 已知观察与参数口径

1. **FP 加/减/乘独立等待参数**：`WuqingMdu` 的 `fpWait` 对 FP 加减乘取 `fpAddMulLatency`（源码常量 9）；该值 = wuming 模型 B4 的加减乘 7 + wuqing 发射到结果寄存边界 2（与 `WuqingParams` 的 `mulLatency`/`divLatency`/`fpDivLatency`/`fmaLatency` 及 `fpCvtLatency`/`fpClassLatency`/`fpShortLatency` 同一口径）。新结构 275 镜像实测 `ftadd`/`ftsub`/`ftmul` 与 `foadd`/`fosub`/`fomul` 的 `first_write` 最小 11（中位 13，n=117）、latency 中位 13，偏置 +2 来自 WB 结果队列/提交；FMA 保持 `fmaLatency`（实测 15）、DIV/ROOT/REM 保持 `fpDivLatency`（实测 34/63）、浅层 FP 保持 `fpShallowLat`。
2. **标定参数面与 RTL 等待计数输入的区别**：`WuqingParams` 的 `mulLatency`/`divLatency`/`fpDivLatency`/`fmaLatency` 进入 `WuqingMdu` 等待计数；`ldLatency`/`cfxLatency`/`redirectPenalty`/`wbToIdBypass`/`blockModel` 只出现在参数定义与 `WuqingCore: params` dump（标定值/文档对齐面），RTL 逻辑不读取它们作等待计数；`sramLatency` 出现在参数面及 `WuqingBench` 的仿真 beat memory 模型，核心流水逻辑不读取它作等待计数。实际拍数由流水线结构决定，参数面须与实测/文档保持一致。
3. **S5 分族 `ret` 中位**：最终 275 镜像（含最终校准）实测 `ret` 重定向 gap 中位 15（n=20，min 11/max 31）；旧摘要中的 14.5 是前一次校准值，已按最终实测更新。
4. **`ld.o rb` 中位 18**：由共享 SRAM 端口竞争/上下文造成（`ld.o rd` 中位 10、n=43498；`ld.o rb` n=2776），不是按目的 bank 分档的独立参数，统一由 S12 的逐样本中位 10 与上下文范围描述。
5. **样本稀疏项**：`ret` 逐 id `latency` 只有 2 个样本（4 拍）、`trap`/`escape`/`swym` 无逐 id `gap`（handler 代价由 S5 例外列给出）；这些项不拿稀疏样本当族常量。

## 3. 逐族/逐指令实测汇总

### 3.1 按 `sdd/data/opcodes.yaml` 的 `spec` 册汇总

| 册 | id 数 | latency 中位范围 | gap 中位范围 |
|---|---|---|---|
| SimRISC-01 | 38 | 10–21.5 | 1–14 |
| SimRISC-02 | 17 | 4–10 | 1–10 |
| SimRISC-03 | 8 | 4–6 | 1–8 |
| SimRISC-04 | 33 | 4–71 | 1–5 |
| SimRISC-05 | 6 | 4–11 | 1–6 |
| SimRISC-06 | 15 | 4–4 | — |
| SimRISC-07 | 50 | 7–65 | 3–65 |
| SimRISC-08 | 21 | 6–39 | 3–3 |
| SimRISC-09 | 21 | 4–23 | 1–3 |
| SimRISC-10 | 21 | 4–15 | 1–3 |
| SimRISC-11 | 5 | 11–11 | 1–12 |
| SimRISC-12 | 28 | 4–12 | 1–13 |

> 注：`SimRISC-06`（控制转移）的 `latency` 中位范围仅来自 `ret` 的 2 个样本；控制转移成本以 S5 为准。逐 id 中位、min–max 与样本数见附录 A（覆盖全部 263 个 id，无遗漏）。

### 3.2 族/类汇总

- **简单整数/逻辑/比较/移位/位操作/条件写**：`latency` 中位 4–11，多数单目的 `first_write` 4；`gap` 中位 1–8（上下文依赖）。
- **控制转移**：`br.*` 重定向 gap 中位 12、`jump` 14、`call` 13、`ret` 15（§2.2 S5）；逐 id `gap` 被过滤为 `—`。
- **整数乘/除/取余**：`mul` `first_write` 13–14、`gap` 中位 3；`div`/`rem` 按宽度 15/23/39/71、`gap` 中位 3（§2.2 S13/S14）。
- **FPU**：FMA 15–17；`ft`/`fo` 除开方/取余 34/63；FP 加减乘 `first_write` 最小 11（latency 中位 13，§2.5）；转换/缩放/取整 11；min/max/cmp 5–7；分类 6–14；`gap` 随单元且与延迟近似同步。
- **单次访存**：`ld` 10–18（逐样本中位 10）、`st` 无写目的 `latency` `—`；`gap` 1–14。
- **多元素/块传送/复制/分类**：S18 模型 `1×N+6×beats+3`（`ldm` +1 push 偏置），最大 N 实测/模型 ≤1.04；块复制 6–10、分类 8；`gap` 1–10。
- **原子 `lr`/`sc`**：`lr` 12、`sc` 10；`gap` 3–13。
- **cfx/Gewu/系统**：`cfx2rd` `gap` 12（`first_write` 11）、`cfx2rc` 无写目的；`trap`/`escape` handler gap 20/25；`fence` `gap` 3；`swym` 占 `1+N` 拍。

## 4. 聚合 CPI 与逐镜像分布

- **总计数**：275 镜像总 span **3503093** 拍、解码指令 **537680** 条；平均 CPI = `3503093 / 537680 = 6.5152 ≈ 6.515`（**记录值，不是阈值/判据**；逐镜像 CPI 按 `span/(n−1)` 定义，与总口径有细微差别）。
- **逐镜像 CPI 分布（275 个镜像）**：min **6.327**（`clmul.o_rrrr_rd`）、p25 **6.408**、中位 **6.457**、p75 **6.512**、max **12.756**（`swym_oiii_imm`，含 `swym` 等待）；均值 **6.515**。除 `swym_oiii_imm` 外最高约 **7.173**（`div.so_orrr_rd`）、**7.101**（`div.uo_orrr_rd`）、**7.085**（`rem.so_orrr_rd`）、**7.034**（`rem.uo_orrr_rd`）。镜像指令数 `n` 范围 1581–2726、中位 1890（`ftsub_orrr_rf` 1932→1933 含 1 条 `SYS_EXIT` 后未退休 `trace-ex`）；逐镜像 `n`/`span`/`CPI` 清单见运行期证据目录的 `cycle-record.json`（275 项与总计数逐项一致）。
- **口径区别**：逐镜像 CPI 是整段应用窗口（含每个镜像的公共序言/尾声、循环、控制转移重定向、取指与访存共享 SRAM 端口仲裁）的 `span/(n−1)`，与 §1 的单条 `latency`/`gap` 不同口径，不能把 CPI 当作某条指令拍数；同样，wuming/ Minor 的全程 CPI 与本窗口 CPI 不是同窗口比值（见 `docs/gem5-minor-cycle-layering.md`，不设阈值）。

## 5. 维护、复测与同步规则

- **谁改**：实现/重构改变流水线结构或周期等待的任务，更新本册 §2 S 表与受影响逐 id/族数据；全量复测任务（275 镜像 trace）在收口点重跑并更新 §2/§3/§4 与附录 A；涉及 `WuqingParams` 参数或微架构结构变化时同步 `docs/core-wuqing-microarch.md` §1.3/§6.3/§7 与 `WuqingParams` 源码默认值；主会话收尾复核。
- **怎么改**：
  - 只改周期/参数/实测数据与口径说明；**不得**在本册定义或修改指令语义（语义归 `sdd/spec/`）；`sdd/`、`sdd/contracts/`、`sdd/data/` 不因本册改动而改版本号。
  - 所有数值必须以 **chipyard wuqing RTL trace 实测**为准（唯一权威）；**不得**从 gem5/QEMU 反填，不得把 `WuqingTinyAsyncConfig` 异步剖面拍数写进生产参数/本册标定。
  - 若实测与参数/预期不一致（如 §2.5 的观察），记入「已知偏差/观察」并在任务书「待裁定」列出，**不擅自改 RTL 或口径**；旧值/旧结构只留在 `docs/core-wuqing-microarch.md` §6.4 历史。
  - 每批全量复测须注明**镜像数（275）、解码指令数、id 数（263）、样本数、取值口径**；与旧值差异须说明上下文/结构原因，不得静默改数字。
- **复测与对账**：在 `WuqingTinyTraceConfig` 上跑 275 镜像（`+trace-field=1`）→ 生成逐镜像 `cycle-record` 与逐 id 统计（`latency`/`first_write`/`gap`/块样本）→ 现场重算 S5–S18（含 S16b）→ 核对 `WuqingParams.scala` 源码默认值与 `WuqingMdu` `fpAddMulLatency` = elaboration 打印 `WuqingCore: params` = 微架构册 §1.3/§6.3/§7 = 本册 §2.2 S 表与附录 A；核对总计数（3503093/537680/6.515）与 `cycle-record` 逐项一致。
- **门控**：运行期证据目录内的 `run.sh`（默认段 + 注入段，注入改动数值/删除 id 行/删除引用须 FAIL，`cp`+md5 还原回绿）校验本册 263 id 覆盖、S 表与 `WuqingParams`/elab/§7 一致、聚合数、无运行期路径/任务号、索引与引用；L1 门控 `check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs`、`check-comment-refs` 须 rc=0。
- **与微架构册/参数同步**：本册是周期数值权威；`docs/core-wuqing-microarch.md` §6.3 保持摘要并指向本册，§7 为与 Minor 的参数同源面（S1–S18，含 S16b；其中 S12–S18 仅 wuqing 侧门控），§1.3 给参数初始值；`WuqingParams` 的周期类默认值与 `WuqingMdu` `fpAddMulLatency` 必须与 §2.2 S 表、微架构册 §7 同值。

## 6. 核型号分层与 gem5 Minor 关系

- **wuqing（RTL，`WuqingTiny*`）**：周期数值以本册为权威（自有 `WuqingTinyTraceConfig` RTL trace 实测，**仅 Tiny 平台**）；不借用 `wuming` 表的 263 id 拍数，也不借用 Minor 的周期表值；Kaiwu-Vast（`WuqingVastConfig`）有 RTL 配置但**无逐指令周期实测、不得用本册 Tiny 值外推**（结构见 `docs/core-wuqing-microarch.md` 附录 F）。异步剖面 `WuqingTinyAsyncConfig` 仅测试用。
- **wuming（RTL）**：以 `docs/core-wuming-cycle-model.md` 的 263 id 表为源（RTL/契约历史口径；gem5 不再消费该表，2026-12-16 用户裁定）。
- **Minor（`DadaoMinorCPU`）**：跨核型号分层见 `docs/gem5-minor-cycle-layering.md`（RTL/契约历史分层口径；gem5 Minor 运行期只计结构时序与内存系统，不读表、不施加表值）；Minor 是功能/时序参考，不承诺逐拍与 wuqing 相等、不做逐拍回填、比值不设阈值。
- **共享参数面**：两侧共享的参数同源表在 `docs/core-wuqing-microarch.md` §7（S1–S18，含 S16b；S8/S10 与契约同值同源，S9/S11 不同源登记，S5–S7 设计/未对齐口径，S12–S18 仅 wuqing 门控）。本册改变只更新 wuqing 侧周期实测，不改 Minor 的表值或分层口径。

## 附录 A 逐 id 实测（全部 263 id）

> **读数**：两列均为「中位/min–max/n」；`—` 表示该 id 在该度量下无样本。
> `latency` 无样本 = 无 `trace-wr` 记录（无写目的如 `st.*`/`stm.*`/`cfx2rc`/`trap`/`escape`/`fence`/`swym`，或写 RA 组/写值未变未产生该 trace 记录如 `ld.o ra`/`ldm.o ra`/`rd2ra`，及控制转移类）；
> `gap` 无样本的族为控制转移/异常/`escape`/`swym`/`trap`（被顺序非控制转移过滤；控制转移与异常另见 S5）。

### A.1 SimRISC-01（38 id）— 访存与多元素传送（ld/st/ldm/stm）

| id | 助记符 | latency 中位/min–max/n | gap 中位/min–max/n |
|---|---|---|---|
| `ld.o_rrii_ra` | `ld.o` | — | 14/3–20/47 |
| `ld.o_rrii_rb` | `ld.o` | 18/10–19/2776 | 9/3–14/1699 |
| `ld.o_rrii_rd` | `ld.o` | 10/9–19/43498 | 11/1–20/71184 |
| `ld.o_rrii_rf` | `ld.o` | 12/10–18/140 | 5/3–14/185 |
| `ld.sb_rrii_rd` | `ld.sb` | 12/10–13/24 | 3/1–14/26 |
| `ld.st_rrii_rd` | `ld.st` | 12/10–13/24 | 3/1–14/27 |
| `ld.sw_rrii_rd` | `ld.sw` | 12/10–13/26 | 3/1–14/29 |
| `ld.t_rrii_rf` | `ld.t` | 12/10–13/25 | 13/3–14/26 |
| `ld.ub_rrii_rd` | `ld.ub` | 12/10–17/30 | 3/1–19/35 |
| `ld.ut_rrii_rd` | `ld.ut` | 12/10–13/26 | 3/1–14/31 |
| `ld.uw_rrii_rd` | `ld.uw` | 12/10–13/24 | 3/1–14/27 |
| `ldm.o_rrri_ra` | `ldm.o` | — | 3/3–32/36 |
| `ldm.o_rrri_rb` | `ldm.o` | 21/13–516/32 | 3/1–29/39 |
| `ldm.o_rrri_rd` | `ldm.o` | 21.5/13–515/34 | 3/1–45/41 |
| `ldm.o_rrri_rf` | `ldm.o` | 21/13–515/33 | 3/3–227/39 |
| `ldm.sb_rrri_rd` | `ldm.sb` | 15/13–49/18 | 3/1–14/25 |
| `ldm.st_rrri_rd` | `ldm.st` | 15/13–45/18 | 3/1–14/26 |
| `ldm.sw_rrri_rd` | `ldm.sw` | 15/13–61/18 | 3/1–14/26 |
| `ldm.t_rrri_rf` | `ldm.t` | 14/11–327/36 | 3/3–22/41 |
| `ldm.ub_rrri_rd` | `ldm.ub` | 15/13–179/32 | 3/1–21/38 |
| `ldm.ut_rrri_rd` | `ldm.ut` | 15/13–327/32 | 3/1–33/39 |
| `ldm.uw_rrri_rd` | `ldm.uw` | 15/13–229/32 | 3/1–27/39 |
| `st.b_rrii_rd` | `st.b` | — | 3/1–3/30 |
| `st.o_rrii_ra` | `st.o` | — | 1/1–3/42 |
| `st.o_rrii_rb` | `st.o` | — | 3/1–9/5718 |
| `st.o_rrii_rd` | `st.o` | — | 1/1–10/82563 |
| `st.o_rrii_rf` | `st.o` | — | 1/1–56/137 |
| `st.t_rrii_rd` | `st.t` | — | 3/1–9/24 |
| `st.t_rrii_rf` | `st.t` | — | 3/1–3/21 |
| `st.w_rrii_rd` | `st.w` | — | 3/1–8/24 |
| `stm.b_rrri_rd` | `stm.b` | — | 1/1–3/48 |
| `stm.o_rrri_ra` | `stm.o` | — | 1/1–3/34 |
| `stm.o_rrri_rb` | `stm.o` | — | 1/1–3/34 |
| `stm.o_rrri_rd` | `stm.o` | — | 1/1–3/36 |
| `stm.o_rrri_rf` | `stm.o` | — | 1/1–3/35 |
| `stm.t_rrri_rd` | `stm.t` | — | 1/1–3/48 |
| `stm.t_rrri_rf` | `stm.t` | — | 1/1–3/34 |
| `stm.w_rrri_rd` | `stm.w` | — | 1/1–3/48 |

### A.2 SimRISC-02（17 id）— 寄存器复制/块写与条件选择

| id | 助记符 | latency 中位/min–max/n | gap 中位/min–max/n |
|---|---|---|---|
| `cs.eq_rrrr_rd` | `cs.eq` | 5/4–5/13 | 2/1–8/19 |
| `cs.n_rrrr_rd` | `cs.n` | 5/4–6/17 | 2/1–9/18 |
| `cs.n_rrrr_rf` | `cs.n` | 4/4–4/14 | 5/1–5/16 |
| `cs.ne_rrrr_rd` | `cs.ne` | 5/4–5/12 | 2/1–9/19 |
| `cs.p_rrrr_rd` | `cs.p` | 5/4–6/17 | 2/1–9/18 |
| `cs.p_rrrr_rf` | `cs.p` | 4/4–4/15 | 5/1–5/17 |
| `cs.z_rrrr_rd` | `cs.z` | 5/4–6/17 | 2/1–8/18 |
| `cs.z_rrrr_rf` | `cs.z` | 4/4–4/14 | 5/1–5/16 |
| `ra2rd_orri_ra` | `ra2rd` | 6/6–130/68 | 1/1–89/79 |
| `rb2rb_orri_rb` | `rb2rb` | 10/6–72/573 | 5/1–68/581 |
| `rb2rd_orri_rb` | `rb2rd` | 7/6–132/944 | 8/1–91/891 |
| `rd2ra_orri_ra` | `rd2ra` | — | 3.5/1–134/56 |
| `rd2rb_orri_rb` | `rd2rb` | 8/6–455/33 | 9/3–450/38 |
| `rd2rd_orri_rd` | `rd2rd` | 6/6–68/618 | 1/1–59/634 |
| `rd2rf_orri_rf` | `rd2rf` | 8/6–132/1229 | 10/1–76/1538 |
| `rf2rd_orri_rf` | `rf2rd` | 6/6–138/1865 | 8/1–253/1930 |
| `rf2rf_orri_rf` | `rf2rf` | 8/6–94/23 | 7/3–66/29 |

### A.3 SimRISC-03（8 id）— 16 位字节操作（set/or/andn.w）

| id | 助记符 | latency 中位/min–max/n | gap 中位/min–max/n |
|---|---|---|---|
| `andn.w_rwii_rb` | `andn.w` | 4/4–4/12 | 1/1–8/15 |
| `andn.w_rwii_rd` | `andn.w` | 4/4–4/1347 | 1/1–9/1352 |
| `or.w_rwii_rb` | `or.w` | 4/4–4/23562 | 1/1–9/23052 |
| `or.w_rwii_rd` | `or.w` | 4/4–4/13865 | 6/1–9/13028 |
| `set.ow_rwii_rd` | `set.ow` | 4/4–72/2090 | 3/1–73/2212 |
| `set.w_rwii_rf` | `set.w` | 4/4–12/2878 | 1/1–13/4687 |
| `set.zw_rwii_rb` | `set.zw` | 6/4–515/14973 | 8/1–517/14987 |
| `set.zw_rwii_rd` | `set.zw` | 6/4–514/21617 | 6/1–511/23284 |

### A.4 SimRISC-04（33 id）— 八元组算术/逻辑/比较/乘除

| id | 助记符 | latency 中位/min–max/n | gap 中位/min–max/n |
|---|---|---|---|
| `add.si_riii_rd` | `add.si` | 6/4–8/54474 | 1/1–12/596 |
| `add.so_rrrr_rd` | `add.so` | 8/5–8/17 | 3/1–3/20 |
| `add.uo_rrrr_rd` | `add.uo` | 7/5–8/23 | 3/1–8/27 |
| `and.o_orrr_rd` | `and.o` | 4/4–6/856 | 1/1–5/858 |
| `clmul.o_rrrr_rd` | `clmul.o` | 8/7–8/25 | 3/3–3/27 |
| `cmp.si_rrii_rd` | `cmp.si` | 4/4–4/13 | 1/1–3/15 |
| `cmp.so_orrr_rd` | `cmp.so` | 6/4–6/15 | 3/1–3/16 |
| `cmp.ui_rrii_rd` | `cmp.ui` | 4/4–4/13 | 1/1–3/15 |
| `cmp.uo_orrr_rd` | `cmp.uo` | 6/4–6/3628 | 3/1–3/16 |
| `div.so_orrr_rd` | `div.so` | 71/71–71/19 | 3/2–71/20 |
| `div.uo_orrr_rd` | `div.uo` | 71/71–71/18 | 3/2–71/19 |
| `ext.so_orri_rd` | `ext.so` | 5/4–6/12 | 3/1–3/13 |
| `ext.so_orrr_rd` | `ext.so` | 6/4–6/23 | 3/1–3/24 |
| `ext.uo_orri_rd` | `ext.uo` | 4/4–6/1020 | 1/1–3/1335 |
| `ext.uo_orrr_rd` | `ext.uo` | 6/4–6/23 | 3/1–3/24 |
| `mul.so_rrrr_rd` | `mul.so` | 14/13–14/17 | 3/2–3/21 |
| `mul.uo_rrrr_rd` | `mul.uo` | 14/13–14/20 | 3/2–15/23 |
| `or.o_orrr_rd` | `or.o` | 6/4–6/16 | 3/1–3/17 |
| `rem.so_orrr_rd` | `rem.so` | 71/71–71/20 | 3/2–71/22 |
| `rem.uo_orrr_rd` | `rem.uo` | 71/71–71/17 | 3/2–71/19 |
| `rev.o_orri_rd` | `rev.o` | 6/4–6/26 | 3/1–3/31 |
| `rol.o_orri_rd` | `rol.o` | 6/4–6/14 | 3/1–3/15 |
| `rol.o_orrr_rd` | `rol.o` | 6/4–6/17 | 3/1–3/18 |
| `shl.o_orri_rd` | `shl.o` | 6/4–6/658 | 5/1–5/659 |
| `shl.o_orrr_rd` | `shl.o` | 6/4–6/20 | 3/1–3/21 |
| `shr.so_orri_rd` | `shr.so` | 4/4–6/13 | 1/1–3/14 |
| `shr.so_orrr_rd` | `shr.so` | 6/4–6/19 | 3/1–3/20 |
| `shr.uo_orri_rd` | `shr.uo` | 6/4–6/287 | 3/1–3/288 |
| `shr.uo_orrr_rd` | `shr.uo` | 6/4–6/19 | 3/1–3/20 |
| `sub.so_rrrr_rd` | `sub.so` | 8/6–8/15 | 3/1–3/18 |
| `sub.uo_rrrr_rd` | `sub.uo` | 8/6–8/15 | 3/1–8/19 |
| `xnor.o_orrr_rd` | `xnor.o` | 6/4–6/15 | 3/1–3/16 |
| `xor.o_orrr_rd` | `xor.o` | 6/4–6/16 | 3/1–3/17 |

### A.5 SimRISC-05（6 id）— 二元算术与地址

| id | 助记符 | latency 中位/min–max/n | gap 中位/min–max/n |
|---|---|---|---|
| `add.o_orrr_bbd` | `add.o` | 4/4–6/659 | 6/1–6/660 |
| `add.si_riii_rb` | `add.si` | 11/4–13/112627 | 3/1–9/107824 |
| `aip.si_riii_rb` | `aip.si` | 4/4–4100/145 | 1/1–4097/138 |
| `cmp.uo_orrr_dbb` | `cmp.uo` | 6/4–6/1389 | 3/3–3/14 |
| `sub.o_orrr_bbd` | `sub.o` | 4/4–6/13 | 1/1–3/14 |
| `sub.o_orrr_dbb` | `sub.o` | 6/6–6/35 | 3/2–3/41 |

### A.6 SimRISC-06（15 id）— 控制转移（br/jump/call/ret）

| id | 助记符 | latency 中位/min–max/n | gap 中位/min–max/n |
|---|---|---|---|
| `br.eq_rrii_rd` | `br.eq` | — | — |
| `br.n_riii_rd` | `br.n` | — | — |
| `br.ne_rrii_rd` | `br.ne` | — | — |
| `br.nn_riii_rd` | `br.nn` | — | — |
| `br.np_riii_rd` | `br.np` | — | — |
| `br.nz_riii_rb` | `br.nz` | — | — |
| `br.nz_riii_rd` | `br.nz` | — | — |
| `br.p_riii_rd` | `br.p` | — | — |
| `br.z_riii_rb` | `br.z` | — | — |
| `br.z_riii_rd` | `br.z` | — | — |
| `call_iiii_ra` | `call` | — | — |
| `call_rrii_ra` | `call` | — | — |
| `jump_iiii_rb` | `jump` | — | — |
| `jump_rrii_rb` | `jump` | — | — |
| `ret_riii_ra` | `ret` | 4/4–4/2 | — |

### A.7 SimRISC-07（50 id）— 浮点（rf 组）

| id | 助记符 | latency 中位/min–max/n | gap 中位/min–max/n |
|---|---|---|---|
| `fo2ft_orri_rf` | `fo2ft` | 11/9–11/29 | 11/8–11/33 |
| `fo2io_orri_rf` | `fo2io` | 11/9–11/25 | 11/8–11/29 |
| `fo2it_orri_rf` | `fo2it` | 11/9–11/24 | 11/8–11/28 |
| `fo2uo_orri_rf` | `fo2uo` | 11/9–11/25 | 11/8–11/30 |
| `fo2ut_orri_rf` | `fo2ut` | 11/9–11/25 | 11/8–11/29 |
| `foadd_orrr_rf` | `foadd` | 13/11–13/26 | 13/9–13/28 |
| `focls_orri_rf` | `focls` | 8/6–14/17 | 3/1–9/22 |
| `fodiv_orrr_rf` | `fodiv` | 65/63–65/20 | 65/8–65/22 |
| `fofma_rrrr_rf` | `fofma` | 17/15–17/31 | 17/8–17/35 |
| `fomax_orrr_rf` | `fomax` | 7/5–7/19 | 7/7–8/23 |
| `fomin_orrr_rf` | `fomin` | 7/5–7/17 | 7/7–8/23 |
| `fomul_orrr_rf` | `fomul` | 13/11–13/15 | 13/8–13/17 |
| `foqcmp_orrr_rf` | `foqcmp` | 7/5–7/13 | 7/7–9/19 |
| `forem_orrr_rf` | `forem` | 65/63–65/17 | 65/8–65/21 |
| `fornd_orri_rf` | `fornd` | 11/11–11/31 | 11/8–11/35 |
| `foroot_orri_rf` | `foroot` | 65/63–65/15 | 65/8–65/20 |
| `fosclb_orrr_rf` | `fosclb` | 11/11–11/22 | 11/8–11/23 |
| `foscmp_orrr_rf` | `foscmp` | 7/5–7/16 | 7/7–9/19 |
| `fosgnj_orrr_rf` | `fosgnj` | 7/7–7/15 | 7/7–8/16 |
| `fosgnn_orrr_rf` | `fosgnn` | 7/7–7/14 | 7/7–8/16 |
| `fosub_orrr_rf` | `fosub` | 13/11–13/18 | 13/9–13/20 |
| `ft2fo_orri_rf` | `ft2fo` | 11/9–11/15 | 11/8–11/18 |
| `ft2io_orri_rf` | `ft2io` | 11/9–11/24 | 11/8–11/28 |
| `ft2it_orri_rf` | `ft2it` | 11/9–11/30 | 11/8–11/34 |
| `ft2uo_orri_rf` | `ft2uo` | 11/9–11/25 | 11/8–11/30 |
| `ft2ut_orri_rf` | `ft2ut` | 11/9–11/26 | 11/8–11/30 |
| `ftadd_orrr_rf` | `ftadd` | 13/11–13/25 | 13/8–13/28 |
| `ftcls_orri_rf` | `ftcls` | 8/6–14/21 | 3/1–8/27 |
| `ftdiv_orrr_rf` | `ftdiv` | 36/34–36/20 | 36/8–36/22 |
| `ftfma_rrrr_rf` | `ftfma` | 17/15–17/29 | 17/9–17/33 |
| `ftmax_orrr_rf` | `ftmax` | 7/5–7/18 | 7/7–9/22 |
| `ftmin_orrr_rf` | `ftmin` | 7/5–7/16 | 7/7–8/22 |
| `ftmul_orrr_rf` | `ftmul` | 13/11–13/15 | 13/9–13/17 |
| `ftqcmp_orrr_rf` | `ftqcmp` | 7/5–7/13 | 7/7–9/19 |
| `ftrem_orrr_rf` | `ftrem` | 36/34–36/15 | 36/9–36/21 |
| `ftrnd_orri_rf` | `ftrnd` | 11/11–11/28 | 11/8–11/32 |
| `ftroot_orri_rf` | `ftroot` | 36/34–36/15 | 36/8–36/20 |
| `ftsclb_orrr_rf` | `ftsclb` | 11/11–11/22 | 11/8–11/23 |
| `ftscmp_orrr_rf` | `ftscmp` | 7/5–7/16 | 7/7–8/19 |
| `ftsgnj_orrr_rf` | `ftsgnj` | 7/7–7/15 | 7/7–8/16 |
| `ftsgnn_orrr_rf` | `ftsgnn` | 7/7–7/14 | 7/7–8/16 |
| `ftsub_orrr_rf` | `ftsub` | 13/11–13/18 | 13/8–13/20 |
| `io2fo_orri_rf` | `io2fo` | 11/9–11/17 | 11/8–11/21 |
| `io2ft_orri_rf` | `io2ft` | 11/9–11/17 | 11/8–11/21 |
| `it2fo_orri_rf` | `it2fo` | 11/11–11/11 | 11/8–11/14 |
| `it2ft_orri_rf` | `it2ft` | 11/9–11/17 | 11/8–11/21 |
| `uo2fo_orri_rf` | `uo2fo` | 11/9–11/16 | 11/8–11/20 |
| `uo2ft_orri_rf` | `uo2ft` | 11/9–11/16 | 11/8–11/20 |
| `ut2fo_orri_rf` | `ut2fo` | 11/11–11/11 | 11/8–11/14 |
| `ut2ft_orri_rf` | `ut2ft` | 11/9–11/16 | 11/8–11/20 |

### A.8 SimRISC-08（21 id）— 四元组（tetra）算术/逻辑/移位/乘除

| id | 助记符 | latency 中位/min–max/n | gap 中位/min–max/n |
|---|---|---|---|
| `add.st_orrr_rd` | `add.st` | 6/4–6/17 | 3/1–3/19 |
| `add.ut_orrr_rd` | `add.ut` | 6/4–6/16 | 3/1–3/19 |
| `cmp.st_orrr_rd` | `cmp.st` | 6/4–6/15 | 3/1–3/19 |
| `cmp.ut_orrr_rd` | `cmp.ut` | 6/4–6/14 | 3/1–3/18 |
| `div.st_orrr_rd` | `div.st` | 39/39–39/19 | 3/2–3/22 |
| `div.ut_orrr_rd` | `div.ut` | 39/39–39/15 | 3/2–3/19 |
| `mul.st_orrr_rd` | `mul.st` | 13/13–13/14 | 3/2–3/19 |
| `mul.ut_orrr_rd` | `mul.ut` | 13/13–13/15 | 3/2–3/19 |
| `rem.st_orrr_rd` | `rem.st` | 39/39–39/15 | 3/2–3/22 |
| `rem.ut_orrr_rd` | `rem.ut` | 39/39–39/13 | 3/2–3/19 |
| `rev.t_orri_rd` | `rev.t` | 6/4–6/18 | 3/1–3/26 |
| `rol.t_orri_rd` | `rol.t` | 6/4–6/16 | 3/1–3/20 |
| `rol.t_orrr_rd` | `rol.t` | 6/4–6/20 | 3/1–3/22 |
| `shl.t_orri_rd` | `shl.t` | 6/4–6/15 | 3/1–3/20 |
| `shl.t_orrr_rd` | `shl.t` | 6/4–6/19 | 3/1–3/22 |
| `shr.st_orri_rd` | `shr.st` | 6/4–6/14 | 3/1–3/21 |
| `shr.st_orrr_rd` | `shr.st` | 6/4–6/18 | 3/1–3/23 |
| `shr.ut_orri_rd` | `shr.ut` | 6/4–6/14 | 3/1–3/19 |
| `shr.ut_orrr_rd` | `shr.ut` | 6/4–6/17 | 3/1–3/21 |
| `sub.st_orrr_rd` | `sub.st` | 6/4–6/14 | 3/1–3/18 |
| `sub.ut_orrr_rd` | `sub.ut` | 6/4–6/14 | 3/1–3/18 |

### A.9 SimRISC-09（21 id）— 双字（wyde）算术/逻辑/移位/乘除

| id | 助记符 | latency 中位/min–max/n | gap 中位/min–max/n |
|---|---|---|---|
| `add.sw_orrr_rd` | `add.sw` | 4/4–6/11 | 3/1–8/17 |
| `add.uw_orrr_rd` | `add.uw` | 4/4–6/11 | 3/1–8/16 |
| `cmp.sw_orrr_rd` | `cmp.sw` | 6/4–6/12 | 3/1–8/18 |
| `cmp.uw_orrr_rd` | `cmp.uw` | 6/4–6/12 | 3/1–8/18 |
| `div.sw_orrr_rd` | `div.sw` | 23/23–23/18 | 3/2–3/21 |
| `div.uw_orrr_rd` | `div.uw` | 23/23–23/14 | 3/2–3/19 |
| `mul.sw_orrr_rd` | `mul.sw` | 13/13–13/12 | 3/2–8/18 |
| `mul.uw_orrr_rd` | `mul.uw` | 13/13–13/12 | 3/2–8/18 |
| `rem.sw_orrr_rd` | `rem.sw` | 23/23–23/13 | 2.5/2–3/20 |
| `rem.uw_orrr_rd` | `rem.uw` | 23/23–23/11 | 2.5/2–3/18 |
| `rev.w_orri_rd` | `rev.w` | 6/4–6/18 | 3/1–3/29 |
| `rol.w_orri_rd` | `rol.w` | 4/4–6/14 | 1/1–3/20 |
| `rol.w_orrr_rd` | `rol.w` | 4/4–6/15 | 1/1–3/19 |
| `shl.w_orri_rd` | `shl.w` | 4/4–6/10 | 1/1–8/17 |
| `shl.w_orrr_rd` | `shl.w` | 6/4–6/14 | 3/1–9/19 |
| `shr.sw_orri_rd` | `shr.sw` | 4/4–6/9 | 1/1–8/17 |
| `shr.sw_orrr_rd` | `shr.sw` | 6/4–6/12 | 3/1–8/18 |
| `shr.uw_orri_rd` | `shr.uw` | 4/4–6/10 | 1/1–8/18 |
| `shr.uw_orrr_rd` | `shr.uw` | 6/4–6/14 | 3/1–8/20 |
| `sub.sw_orrr_rd` | `sub.sw` | 6/4–6/11 | 3/1–8/17 |
| `sub.uw_orrr_rd` | `sub.uw` | 5/4–6/10 | 3/1–8/16 |

### A.10 SimRISC-10（21 id）— 字节（byte）算术/逻辑/移位/乘除

| id | 助记符 | latency 中位/min–max/n | gap 中位/min–max/n |
|---|---|---|---|
| `add.sb_orrr_rd` | `add.sb` | 6/4–6/15 | 3/1–3/17 |
| `add.ub_orrr_rd` | `add.ub` | 6/4–6/14 | 3/1–3/17 |
| `cmp.sb_orrr_rd` | `cmp.sb` | 6/4–6/12 | 3/1–3/16 |
| `cmp.ub_orrr_rd` | `cmp.ub` | 6/4–6/15 | 3/1–3/16 |
| `div.sb_orrr_rd` | `div.sb` | 15/15–15/16 | 3/2–3/17 |
| `div.ub_orrr_rd` | `div.ub` | 15/15–15/16 | 3/2–3/17 |
| `mul.sb_orrr_rd` | `mul.sb` | 13/13–13/16 | 3/2–3/17 |
| `mul.ub_orrr_rd` | `mul.ub` | 13/13–13/16 | 3/2–3/17 |
| `rem.sb_orrr_rd` | `rem.sb` | 15/15–15/16 | 3/2–3/17 |
| `rem.ub_orrr_rd` | `rem.ub` | 15/15–15/16 | 3/2–3/17 |
| `rev.b_orri_rd` | `rev.b` | 4/4–6/14 | 1/1–3/17 |
| `rol.b_orri_rd` | `rol.b` | 4/4–6/12 | 1/1–3/15 |
| `rol.b_orrr_rd` | `rol.b` | 6/4–6/15 | 3/1–3/16 |
| `shl.b_orri_rd` | `shl.b` | 4/4–6/12 | 1/1–3/15 |
| `shl.b_orrr_rd` | `shl.b` | 6/4–6/16 | 3/1–3/17 |
| `shr.sb_orri_rd` | `shr.sb` | 4/4–6/12 | 1/1–3/15 |
| `shr.sb_orrr_rd` | `shr.sb` | 6/4–6/15 | 3/1–3/16 |
| `shr.ub_orri_rd` | `shr.ub` | 4/4–6/12 | 1/1–3/15 |
| `shr.ub_orrr_rd` | `shr.ub` | 6/4–6/15 | 3/1–3/16 |
| `sub.sb_orrr_rd` | `sub.sb` | 6/4–6/16 | 3/1–3/17 |
| `sub.ub_orrr_rd` | `sub.ub` | 6/4–6/16 | 3/1–3/17 |

### A.11 SimRISC-11（5 id）— 系统/cfx（cfx2rd/cfx2rc/trap/escape/fence）

| id | 助记符 | latency 中位/min–max/n | gap 中位/min–max/n |
|---|---|---|---|
| `cfx2rc_crrr_cfx` | `cfx2rc` | — | 1/1–8/1267 |
| `cfx2rd_crrr_cfx` | `cfx2rd` | 11/4–11/5475 | 12/1–12/5508 |
| `escape_ciii_cfx` | `escape` | — | — |
| `fence_ciii_cfx` | `fence` | — | 3/1–3/21 |
| `trap_ciii_cfx` | `trap` | — | — |

### A.12 SimRISC-12（28 id）— 原子/位操作/等待（lr/sc/swym/ctlz/clmul 等）

| id | 助记符 | latency 中位/min–max/n | gap 中位/min–max/n |
|---|---|---|---|
| `ctlz_orri_rd` | `ctlz` | 4/4–6/20 | 1/1–3/21 |
| `ctpop_orri_rd` | `ctpop` | 4/4–6/19 | 1/1–3/20 |
| `cttz_orri_rd` | `cttz` | 4/4–6/20 | 1/1–3/21 |
| `lr.b.an_orrr_rd` | `lr.b.an` | 12/12–12/17 | 3/3–5/20 |
| `lr.b.ar_orrr_rd` | `lr.b.ar` | 12/12–12/17 | 3/3–5/20 |
| `lr.b.nn_orrr_rd` | `lr.b.nn` | 12/12–17/79 | 13/3–19/82 |
| `lr.o.an_orrr_rd` | `lr.o.an` | 12/12–13/17 | 3/3–5/21 |
| `lr.o.ar_orrr_rd` | `lr.o.ar` | 12/12–13/17 | 3/3–5/21 |
| `lr.o.nn_orrr_rd` | `lr.o.nn` | 12/12–18/82 | 6.5/3–14/88 |
| `lr.t.an_orrr_rd` | `lr.t.an` | 12/12–13/17 | 3/3–5/21 |
| `lr.t.ar_orrr_rd` | `lr.t.ar` | 12/12–13/17 | 3/3–5/21 |
| `lr.t.nn_orrr_rd` | `lr.t.nn` | 12/12–18/71 | 13/3–14/77 |
| `lr.w.an_orrr_rd` | `lr.w.an` | 12/12–12/17 | 3/3–5/21 |
| `lr.w.ar_orrr_rd` | `lr.w.ar` | 12/12–12/17 | 3/3–5/21 |
| `lr.w.nn_orrr_rd` | `lr.w.nn` | 12/12–18/70 | 13/3–14/74 |
| `sc.b.ar_orrr_rd` | `sc.b.ar` | 10/4–12/9 | 3/1–3/21 |
| `sc.b.nn_orrr_rd` | `sc.b.nn` | 10/4–12/33 | 3/1–3/67 |
| `sc.b.nr_orrr_rd` | `sc.b.nr` | 10/4–12/9 | 3/1–3/21 |
| `sc.o.ar_orrr_rd` | `sc.o.ar` | 10/4–12/9 | 3/1–3/22 |
| `sc.o.nn_orrr_rd` | `sc.o.nn` | 10/4–12/35 | 3/1–3/71 |
| `sc.o.nr_orrr_rd` | `sc.o.nr` | 10/4–12/9 | 3/1–3/22 |
| `sc.t.ar_orrr_rd` | `sc.t.ar` | 10/4–12/9 | 3/1–3/22 |
| `sc.t.nn_orrr_rd` | `sc.t.nn` | 10/4–12/32 | 3/1–3/63 |
| `sc.t.nr_orrr_rd` | `sc.t.nr` | 10/4–12/9 | 3/1–3/22 |
| `sc.w.ar_orrr_rd` | `sc.w.ar` | 10/4–12/9 | 3/1–3/22 |
| `sc.w.nn_orrr_rd` | `sc.w.nn` | 10/4–12/31 | 3/1–3/60 |
| `sc.w.nr_orrr_rd` | `sc.w.nr` | 10/4–12/9 | 3/1–3/22 |
| `swym_oiii_imm` | `swym` | — | — |
