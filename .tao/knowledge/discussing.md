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

# M19

> **定位**：FPGA-Tiny（Genesys2 `XC7K325T`，无 DDR、裸机）——先打通 Vivado 流程 + 板上签名回传 + 真实周期/资源实测；**第一次只上 wuming**。任务与状态见 `milestones-m19.md`，open issue 见 `issues-m19.yaml`。

## N46. `cfx_uart`（**开启已定；仅剩寄存器表待补**）

> 2026-12-04 审计：开启决定已落地——Vast 实现 `cfx61`（UART32/33 + `cg16` 中断面）、Tiny 不实现；`exist=1` 与矩阵一致；物理 USB-UART 归 TSI，Tiny 不实例化 `cfx_uart`，无复用冲突。

- **仍成立**：`DADAO-12 §4.11` 对 UART32/33 只写「参照硬件协议」，**无寄存器字段/波特率/status 定义**，也没有对应的 UART 契约。Linux 驱动已迁（`m20-linux-001`），但 spec 正文仍空。需补寄存器表并考虑是否新立 UART 契约。

## N51. M19 剩余三条裁定（用户 2026-12-03）

- **ISS-548（TSI 失帧后只能重烧）**：**全量 274 跑完之后**再派 `m19-chipyard-022`，且**先做根因分析**（为什么接收 FSM 永久停住），根因未定不选方案。
- **ISS-549（RASOF 用例 tohost 客户端用 `call` 打转）**：选 **A —— 客户端改非 `call` 入口**（直接跳转 + 手工保存返回点），ABI 与仿真 trap 路径不变。任务 `m19-testcases-010`。
- **100 MHz 收敛**：**现在恢复**（当前 −7.702）。先派 architect 设计两刀（live 译码/写回锥、fpSlow 段 C），再立册实现；不得未设计就立任务。

## N48. 三平台迁移的遗留（**仅剩 Tiny 动态堆预算**）

> 2026-12-04 审计：迁移清单已完成（`contracts/machine.yaml`/`exec-envs.yaml`/`tests-matrix.yaml`、`runtime.yaml`、`machine-tiny.inc`、`tests_inst_tiny.lds`、三平台几何）。QEMU/gem5 保留各自 loader 已由 `exec-envs.yaml` 的 `load.kind` 固化（TSI 仅用于 Tiny 板上通道）。栈已冻结（Tiny 24 KiB、SP=0x3F000）。

- **仍成立**：Tiny **动态堆（malloc/sbrk）** 在 256 KiB 内的区域/上限与 24 KiB 栈的关系未定；`tests_freestanding_tiny.lds` 明写静态镜像无堆、动态堆需另行布局；`SYS_HEAPINFO` 目前返回 0（Tiny 未定）。

# M20

> **定位（用户 2026-11-25 重定）**：把当前能修的 issue 修完 + 定四方差分与夜跑基准；原「gem5 Minor + wuqing」已移入「待立册 → 流水线核」。
>
> 本册**当前无待裁项**：任务面与状态见 `milestones-m20.md`；open issue 见 `issues-m20.yaml` 与 `issues-left.yaml`。

# 待立册

> 两类：**方向**（还缺里程碑或前置条件）与**待立任务**（已定方向/已批准，只差任务书）。
> **2026-12-04 起**：「待立任务」不再常驻——已定事项当场立册；确有短暂中间态时写在本节，**当天必须转任务或删**。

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
- **地址图改造（原条目不编号；是否立 ADR 待详细讨论）**：`m16-chipyard-007` 已把 Vast 的 PA RAM `[0,2 GiB)` 从 AXI4 + `SimDRAM` 改为 **TileLink 从端口**（理由：`+loadmem` 同时喂 fesvr；TL→AXI 单拍写会触发 ToAXI4 计数断言），RISC-V 外设移出/去掉（Vast 侧已无 debug/UART），`+loadmem` 改为双窗口装载（实测 9 段、7925/7925 字回读一致）。改动本身照现状保留；是否立 ADR 及 D1–D3（PA RAM 接入方式 / 外设取舍 / `+loadmem` 双窗口契约）等你得空讨论后再定。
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

> 本节只记**仍有效**的裁定；已落 spec/任务书且执行完毕的条目一律删除（git 历史可回溯）。

### N50. M20 收尾口径（2026-12-03，用户裁定）

- **M20 要把能修的 issue 全修掉**；`m20-linux-009`（mode-switch 首因，`ISS-086`）**留在 M20 做**，不转 M21。
- `m20-linux-010`（defconfig 缺 SYSVIPC/NET，`ISS-100`）在 M20 做。
- 只有「需用户裁定 / 外部依赖 / 明确不可修」的 issue 才可留到 M21，并逐条写明理由。
- `raise-race` livelock 已立 `ISS-m20-380`。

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

### N56. 100 MHz 的 026 可与其它 chipyard 任务并行（2026-12-04，用户裁定）

- 撤销「026 单列独占」；改为**按文件/补丁不相交并行**：026（`WumingCore`/`WumingRegFile`）可与 028（`testchipip uart.cc`）、022（TSI）、025（power/BootROM）同时进行。
- 同文件冲突时，后完成者以 master 为 base **重导出补丁**（整文件补丁禁手工拼接）。
- 节点综合可并行，但槽位 owner 分开、载荷目录不同。
