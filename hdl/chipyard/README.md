# chipyard 组件（chipyard）

Chipyard 是 DADAO 的 **RTL SoC 仿真平台 + 核迁入目标**（带 v5 补丁集，非 `patchless`）。上游基线与补丁序列由 `一级 .manifests.toml 的 [[component]] 段` 锁定（主仓 commit + `hdl/.manifests.toml` 的 `[submodules]` 子模块快照）；工作树由 `make fetch` + `make apply-series` 在运行期组件源目录建立。基线变更只改清单 + 本组件 `changelog.md`。

## 基线策略

- **锁定方式**：主仓锁精确 commit（`shallow_ref` 只用不可变 tag），子模块快照独立成册；tag 可 force-move 且不含子模块 SHA，而上游要求 fresh clone。全部身份值以 `.manifests.toml` 为唯一真源。
- **lite 子集**：只初始化所需子模块，禁止全量 `--recursive`；实装集合由首次成功构建现场导出后固定（`[submodules]` 的 `lite` / `dadao_extra` 标记决定实装项），不预先写死。
- **工具链隔离**：v5 的 `gcc`/`llvm`/`picolibc` 与 Chipyard conda 工具链互不替换——构建 Chipyard 时只在子壳内前置其 conda `PATH`/`RISCV`，不得改写 v5 默认 `PATH` 或覆盖 v5 工具链；Verilator 由我方安装 ≥ `5.022` 并随环境记录（apt 5.020 不满足），环境版本清点见 `.tao/knowledge/nodes.md`。

## 与其它 generator 的差异盘点（参考）

`chipyard-diff-vs-rocket.md`：只读盘点的结论索引——`dadao-gewu`/`dadao-wuming` 对照 **`rocket`**，**覆盖 tiny / vast 两机型**；`wuqing` 按同一口径接入共享 `GewuFile`/`GewuPtw`/`GewuCache`/`GewuPmem`/`GewuTime` 与 `WumingLoadMem`/`WumingSemi`。**只读分析的结论汇总，不是实现判据**。

## 补丁集

- 形态：**树形补丁集**（`patches/<上游相对路径>.patch`，一文件一补丁），清单见 `series`；规范见 `sdd/process/Process-01-组件补丁组织与构建编排.md`。
- 内容：`generators/dadao-wuming/**` 新增文件（DADAO「wuming」Tile 外壳 + 最小启动执行器 + 参数/配置片段 + Tiny bootrom 的 hex 资源与解码 + `+loadmem=` 加载器）、两处上游文件修改（根 `build.sbt` 的 `wuming` 项目接线、`generators/chipyard/.../config/fragments/PeripheralFragments.scala` 的 BootROM 资源名参数）。另有 `generators/dadao-gewu/**`（cfx 寄存器堆 generator），根 `build.sbt` 的三个项目接线在同一份 `build.sbt.patch` 里。
- **子模块补丁集**：子模块自身的源码改动不在本目录，而在 `submodules/<子模块 path>/{series,patches/}`，由 `一级 .manifests.toml 的 [[component]] 段` 的 `[[component.submodule_patch]]` 声明（base = 子模块 lock 的 pin）；`make apply-series` 在子模块内生成自己的 `base+1` commit，本组件 commit 记录该 gitlink。规范见 `sdd/process/Process-01「子模块（submodule）的获取、镜像与补丁集」`。当前只有一条：`generators/testchipip`（`SimDRAM.cc` / `SimDRAM.v`，见下）。
- 构建与调试在主控机执行（用户裁定；`.tao/knowledge/nodes.md`）；长仿真仍归节点。

## testchipip 子模块补丁

- `src/main/resources/testchipip/csrc/SimDRAM.cc`：`loadmem_memif_t::get_target_endianness()` 原固定返回 `endianness_little`，fesvr 开 `--enable-dual-endian` 后大端 ELF 仍会命中「system uses a little-endian memory system」并 throw。改为 **`+loadmem_be` plusarg 显式打开**才返回 `endianness_big`；**默认保持 little**，stock RISC-V 配置（小端）行为不变。
- `src/main/resources/testchipip/vsrc/SimDRAM.v`：`MEM_BASE` 参数原为无位宽默认值 `0`（按 32 位有符号推断），48 位基址经 DPI 传 `longint mem_base` 会被截断；改为 `64'h0` 使其为 64 位。
- 用途：把 `+loadmem=<elf>` 的预装通路接到 DADAO 的大端 ELF；本阶段 Tiny 配置不用 stock `SimDRAM`（主存是 banked scratchpad，见下节），补丁是为后续带 AXI 后备内存的配置准备。
- `src/main/resources/testchipip/csrc/uart.cc`：`uartpty<N>` 软链原建在**进程 cwd**，Verilator 仿真在仓库根启动就会留下垃圾。改为由 `DADAO_UARTPTY_DIR` 指定目录（缺省 `${TMPDIR:-/tmp}/dadao-uartpty`，目录不存在则创建），**不再写 cwd**，打印实际路径；需要 `./uartpty<N>` 的交互场景设 `DADAO_UARTPTY_DIR=.`。仓库根出现 `uartpty*` 由 L1 `check-dirs` 判 FAIL（检测，不用 `.gitignore` 隐藏）。firechip 的同名 bridge（`generators/firechip/bridgestubs/**`）不参与 Tiny/Vast Verilator 构建（生成物中没有它），未改。

## 地址图（`Kaiwu-Tiny`，`sdd/spec/Kaiwu「核内地址空间划分（测试机约定）」`）

- **BootROM** `0xffff_ffff_0000` / **8 KiB** / 复位向量 = 起始；**SRAM** `0xffff_ff00_0000` / **256 KiB** / 唯一可写主存；**hmon SRAM** `0x0fff_0000_0000` / **8 KiB**。三者都是 **48 位核内地址**；核 `useVM=false`（无 MMU/TLB），无 PTW。几何按 `sdd/spec/Kaiwu` 重冻结（旧值 64 KiB / 8 MiB / 64 KiB 作废）。
- **实现方式 = 改 fragment 的既有字段，不新增 `AddressMap`**：chipyard 的地址图由 `BootROMLocated` + `BankedScratchpadKey` + 后备内存端口 `ExtMem`/`ExtTLMem` 三个来源拼出，`generators/chipyard/src/main/scala/config/DadaoConfigs.scala` 里的 `WithDadaoTinyAddressMap` 正好重定向这三处：
  - BootROM 几何/复位向量/镜像名经 `chipyard.config.WithBootROM`（`address`/`hang`/`contentFileName`）；该 fragment 另把 `appendDTB` 关掉（Tiny 的 BootROM 只有复位/启动 stub，无 DTB、无段表）。
  - SRAM 用 testchipip 的 **banked scratchpad**（`BankedScratchpadParams`，`busWhere = MBUS`、`dtsEnabled = true`）替换 chipyard 默认的 64 KiB scratchpad（`0x0800_0000`）；它就是 TileLink 从端口，不再另设内存模型。hmon SRAM 是同类的第二个 TL 从端口（8 KiB）。
  - `ExtMem` / `ExtTLMem` 都置 `None`：不开 AXI/TL 后备内存端口（Tiny 无 DRAM），harness 里的 `SimDRAM` 也随之消失。
- **BootROM 镜像**：补丁集不能携带二进制，故 Tiny bootrom 以 `generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.tiny.hex`（文本 hex）入库，`wuming` 项目的 `resourceGenerators`（根 `build.sbt`）在构建时解码成 classpath 资源 `/dadao/bootrom/bootrom.tiny.img`；镜像内容与 `loadmem` 闭环见下文。该 hex 由 `firmware/build/build_tiny_bootrom.py` 重生成（`LD64`/`LOAD_ADDR` 宏用规范伪指令 `set.rd`/`set.rb`）⇒ power 段 292 B（旧 344 B，宏展开指令数减少）、hmon 段 44 B/对齐 48 B。
  - **现行 8 KiB 布局（`sdd/spec/Kaiwu §6.1/§6.2`）**：镜像 = power + hmon 两段 flat binary，按 8 字节对齐顺序拼接；段偏移/大小由 `firmware/build/build_tiny_bootrom.py` 计算并以 `--defsym` 写入 power，运行期不解析表。`VERSION`/`MAILBOX` 放核握手已实现（`sdd/spec/Kaiwu §6.2.1`）。hex 由该构建器 `--hex-out` 生成。
  - **改 hex 后必须删 `.classpath_cache/chipyard.jar`**：仿真器只把 Scala/Verilog 源当依赖，资源变更不会让缓存 jar 失效 ⇒ 不删就会拿旧固件重新 elaborate（假绿）。
- **实测**：`WumingTile` 的 elaboration 行打印协商值，`Generated Address Map` 打印全图（Tiny 行：`ffffffff0000-ffffffff2000 R X rom`、`ffffff000000-ffffff040000` 与 `fff00000000-fff000002000` 两段 `memory`）。
- **`+loadmem` 契约（窗口表）**：`WumingLoadMem` 收到
  `windows = [(SRAM base, 256 KiB, entry 0xffff_ff00_2000)]` 与
  `readOnly = [BootROM, hmon SRAM]`。`e_entry` 必须恰等于窗口的固定入口；每条
  `PT_LOAD` 必须整段落在**一个**可装载窗口（Tiny 即整段 256 KiB SRAM）内，且不得与任何
  read-only 窗口重叠；`image_window` = 200 KiB，从 entry 起算
  `[0xffff_ff00_2000, 0xffff_ff03_4000)`（`sdd/spec/Kaiwu「Kaiwu-Tiny 的主 SRAM 布局与放核握手」`）。

## 无一致性 L2 / LLC（Tiny 与 Vast 全 profile）

- chipyard 的 `AbstractConfig` 无条件加 `WithInclusiveCache`（`AbstractConfig.scala:124`），原 Tiny 也带一个 4 bank / `nWays = 8` / 512 KiB 的 inclusive L2，综合占 **132 个 Block RAM tile**（`coh_wrapper`）。Tiny 无外存、单核、且没有任何 cache（用户裁定），这份存储没有用途。
- `WumingTinyConfig` 与全部 Vast profile（`WumingVastConfig`、`WumingVastFPGAConfig`，经 `WumingVastBaseConfig`）混入 `WithDadaoIncoherentCoherence`（`DadaoConfigs.scala`）：把 `SubsystemBankedCoherenceKey.coherenceManager` 换成 `CoherenceManagerWrapper.incoherentManager`（`TLNameNode` 直通），无 `InclusiveCache`/`TLCacheCork`、无 LLC 存储/控制设备。**总线拓扑不变**——TSI 仍 `FBUS → SBUS → MBUS`，九个核内 SRAM 仍 `busWhere = MBUS`，`+loadmem` 仍走 tile 自己的装载器；只是 coherence 根不再有存储/缓冲/控制设备。
- 后果：两机型的 `L2ControlAddress`（原 `0x0201_0000` 的 `cache-controller`）**不再映射**；elaboration 的 `Generated Address Map` 不再出现该行。软件侧无访问 `L2ControlAddress` 的路径，不改软件。
- 判据：Tiny 改前/改后的 `tdd/inst` 代表例逐值相同；综合 `Block RAM Tile` **200 → 68**（64 主 SRAM + 2 hmon + 2 BootROM）。Vast 各 profile 的 gen-collateral 无 `InclusiveCache.sv`/`TLCacheCork.sv`，L1 I/D 为 64 KiB/侧（`GewuCacheGeometry` 默认 128 组 × 8 路 × 64 B）。

## Tiny 无 TL 原子 / CLINT / PLIC

- 用户裁定：Tiny 去掉三块「无用户」的默认件，**Vast 保持默认**。`WumingTinyConfig` 混入 `WithDadaoNoAtomicNoInterrupts`（`DadaoConfigs.scala`）：`PeripheryBusKey`/`ControlBusKey` 的 `atomics = None`（删 cbus/pbus 的 `TLAtomicAutomata`），`CLINTKey`/`PLICKey = None`。
- **为什么没有用户**：DADAO 没有 AMO 指令——`lr`/`sc` 是核内保留（精确地址 + 宽度）加普通 `Get`/`Put`，不走 TileLink 原子；Tiny 的定时器是 `cfx_hart cg16`，异步源走 `cfx_uart`/`cfx_pmem`/`cfx_hart` 的 `cg16` 与 `cfx_hart cg15` 入口，从不经过 RISC-V CLINT/PLIC。`cfx_uart` 的中断路径因此**不依赖 PLIC**。
- **悬空中断源显式 tie-off**：chipyard 的 `TLUART` 仍保留（上板控制台候选），但 `UARTAttachParams` 把它经 `ibus.fromSync` 挂到子系统中断总线；没有 PLIC 时 `ibus.toPLIC` 无人消费。`Subsystem.scala` 在「有 tile 且 `PLICKey = None`」时给中断总线加 `IntSinkNode` 终止（显式 tie-off），`WithNMITiedOff` 同时把 PLIC-less 根上下文暴露的 `meip`/`seip` 输入接 0。⇒ **Tiny 无 PLIC，TLUART 中断不可用，控制台按轮询**（软件不得依赖 UART 中断）。CLINT 的 `msip` 写路径在 `testchipip` 的 custom-boot-pin 里，故 Tiny 同时 `WithNoCustomBootPin`（启动走固定 BootROM 入口）。
- **eager 时钟域**：没有 CLINT/PLIC 时 `CanAttachTile.connectInterrupts` 的 `msipDomain`/`meipDomain` 会回落到没有隐式时钟的根子系统；`WumingTileAttachParams` 在「CLINT 与 PLIC 都为空」时把这几组（常量）同步器放进 tile 自己的时钟域，Vast 仍走原路径。
- 后果：原 CLINT（`0x0200_0000`）与 PLIC（`0x0C00_0000`）地址**不再映射**，核访问它们按 `CFXMEM` 报错（`cause_info` = 地址），不会静默别名到 SRAM/UART；UART（`0x1002_0000`）仍映射但 manager 不支持原子（`a=false`），且总线上已无原子自动机。Tiny `2^42` 以下的地址本来就被核判 `CFXMEM`（`addr[47:42]=0`），本条保证的是 SoC 端也不再存在这两块设备。
- **`WumingVastConfig` 不受影响**：fragment 只混入 Tiny；Wuming Vast 的 `CLINT`/`TLPLIC`/`TLAtomicAutomata_cbus` 仍在层级里、地址图仍有 `clint@ff0000000000` 与 `plic@ff0100000000`。Wuqing Vast 与 Wuqing Tiny 同口径也混入该 fragment（Vast 没有中断源时 `Subsystem.scala` 给 `ibus` 接一级常量 0 的 `NullIntSource`，避免无源 PLIC-less 中断总线让 `intSink` 无向内绑定）。
- 判据：改前 RTL 钉 oracle，49 个 `tdd/inst`（含 8 个 `lr`/`sc`）+ 特殊 0 号探针签名流逐字节相同；`ldm.o`/`stm.o` 仍 18/19 拍；综合 Tiny 层级 0 处 `TLAtomicAutomata`/`CLINT`/`TLPLIC`。

## Kaiwu-Vast 地址图重定

- **几何**：`WumingVastAddressMap` 全部显式拼出、不继承 Tiny——PA RAM `[0, 1 GiB)`；
  BootROM **64 KiB** `0xffff_ffff_0000`（复位向量 = 起始 = base，镜像偏移 0）；
  9 个核内 SRAM（基址 `(cfxha << 42) | 0x3ff_0000_0000`）：smon/hmon 各 64 KiB，
  ptw/cache/hart/pmem/uart/time/power 各 8 KiB（见 `WumingVastAddressMap` 常量表；
  没有 cfx0/umon 窗口，`0x03ff_0000_0000` 按内存窗口 VA 处理）。
  **删除**了模型遗留的 8 MiB `kaiwu-vast-sram` 回归窗口与 `appEntry = 0xffffff010100`。
- **`BankedScratchpadKey`**：9 个核内 SRAM（PA RAM 不是 TL 从端口，
  见下节「Kaiwu-Vast ExtMem/SimDRAM」），全部 `dtsEnabled = false`（与旧 hmon/smon/pmem 口径一致；
  机器内存由测试侧运行布局描述，DTS 不再有 `memory` 节点）。
- **`+loadmem` 多窗口多入口**：`WumingLoadMemParams(windows, readOnly, paBase, paSize)`，
  `LoadWindow(base, size, entry)` 每个窗口带自己的固定入口。
  Vast 实参 = `windows [(smon, smon+0x2000), (hmon, hmon+0x2000)]`
  （64 KiB mode SRAM 入口 `base + 0x2000`，`sdd/spec/Kaiwu §6.1` 的 flat 段布局）、
  `readOnly [BootROM, ptw, cache, hart, pmem, uart, time, power]`、PA `(0, 1 GiB)`。
  `parse_elf` 规则：`e_entry` 必须等于某个 `LoadWindow.entry`（报错列出全部允许入口，**不含
  机型名**）；每条 `PT_LOAD` 整段落在**一个**窗口或 PA RAM（禁跨窗口）；不得与任何
  read-only 窗口重叠；elaboration 期 `require` 校验窗口非空/入口互异/两两不重叠/
  read-only 与可装载窗口及 PA 不重叠。窗口表按定长展平（`N_LOAD` + 4×`{base,size,entry}`、
  `N_RO` + 8×`{base,size}`）传给 DPI-C，Verilator 合法、无默认窗口。
- **核内窗口判定**（`WumingCore` 的 CFXMEM 检查）：Tiny = 主 SRAM + hmon + BootROM；
  Vast = 9 个 SRAM + BootROM（`addr[47:42] != 0` 路径），PA RAM 只经 walker。
  **semihosting 读取窗口**取可装载窗口的包围区间（smon/hmon 两 mode SRAM）；实际能否访问仍由
  TileLink 图判定。**延后**：`WumingSemi` 仍单窗口（包围区间
  `[0x0bff_0000_0000, 0x0fff_0001_0000)`），未按 mode SRAM 拆多窗口 DPI，待 spec 装载语义定稿。
- **BootROM 镜像 64 KiB**：power / hmon / smon 三段 flat binary
  按 8 字节对齐顺序拼接（`sdd/spec/Kaiwu §6.1`），段偏移/大小由
  `firmware/build/build_step5_bootrom.py` 计算并以 `--defsym` 注入固件；无段表。
  `build.sbt` 的 `resourceGenerators` 解码尺寸 `4 * 1024 * 1024 → 64 * 1024`；RTL 的 power
  变体（`POWER_RTL_BODY=1`）额外装 smon，并把 hmon 保存-跳转槽 `HMON_TARGET+0xC18`
  指回 `trap+4`、由 power 跳到 **hmon mode SRAM 入口 `0x0fff_0000_2000`**。hex 由该
  构建器 `--hex-out` 生成。
- **稀疏 ROM**：上游 `TLROM` 会把整窗内容展开成 packed 信号；`DadaoSparseBootROM` 保留
  完整 TileLink 地址范围、只物化非零区段（64 KiB 镜像约 15k 词），零间隙返回 0（与整镜像
  逐字节等价）；`System.scala` 仅对 `bootrom.vast` 资源走该路径。
- **回归面**：Tiny 的几何/镜像/入口不变，`+loadmem` 改为同一窗口表的单窗口实参（探测跑通
  并 `SYS_EXIT(0)`）；Vast 的 RTL 启动链从 `0xffff_ffff_0000` 起、按构建期段常量把 hmon/smon
  装入各自 SRAM，测试体经 `+loadmem` 落 hmon mode SRAM `+0x2000`。

## Kaiwu-Vast FPGA 平台

- **单一 FPGA 配置**：`WumingVastFPGAConfig` = `WithDadaoFPGA50MHz` +
  `WithUARTTSIClient(115200)` + `WumingVastBaseConfig(withPaRam = true,
  bootROMImage = linuxFpgaBootROMImage)`；50 MHz 下 `UARTToSerial` 分频 =
  `50e6 / 115200 = 434`。不再有 `WumingVastFPGALinuxConfig` 或额外的 FPGA base
  类。
- **PA RAM 与 cache**：PA `[0, 1 GiB)` 是 AXI4 `MEM_AXI4` 端口，板上经
  `top_genesys2_vast.v` 接 DDR3/MIG；九个核内 SRAM（smon/hmon 64 KiB + 七个
  8 KiB）保留。I/D cache 均由 `GewuCache` 实例化（各 64 KiB），`cfx5` 维护命令
  接到两侧阵列，`cfx_cache_exist = 0b11`。coherence root 为 pass-through，无 LLC。
- **异步入口模式时序**：`GewuFile` 在 `intr.valid && intr.ack` 当拍即写入
  `runMode`/`curCfx`（不再延后到 `intrCommitR`），使核下一拍对异步向量的首次
  取指翻译已用入口模式（`cfx_hart`/supv）；否则用户态定时器中断时首取指按旧
  U 模式检查内核页 ⇒ `PTWFAULT` + `cfx_ptw cg8 rc4` 的 `NUPERM`。帧写入与
  `cg7` 异步计数仍按 `intrCommitR` 保持原语义。
- **FPGA BootROM 内容**：唯一 FPGA 镜像为 `bootrom.vast.linux.fpga.img`
  （`power → hmon_k0 → smon_k0 → kernel`，含 hmon 窗口 `+0x0000`/`+0x0100` 的
  `VERSION`/`MAILBOX` 放核轮询，flat 无 index table 布局）。`hmon_k0` 在入口处检查
  `hmon + 0x2000`：非零（板级 `board_cfx_run` 在 release 前装入 cfx 载荷）则用
  `escape cfx_hmon` 把该窗口当作 **cfx_power/hypv** 交付（与旧 power 阶段一致），
  并把 `hmon_k0` 留在 `hmon_base` 作 cfx 保存-跳转处理体；为零则走原 Linux 链。
  `hmon_k0` 为 smon/kernel 打开 `cfx_cache`（cfx5）supv 权限，使内核可在
  semihosting 指针交给宿主前用 `cfx_cache_ctrl` 清理 D-cache 行（FPGA TSI
  宿主内存路径不 snoop CPU D-cache）；`smon_k0` 的 `cfx_pmem` DMA 每次 `START`
  前 W1C 清 sticky `DONE`/`ERROR`，`START` 后等 `BUSY=0` 且 `DONE`/`ERROR`
  置位（`DADAO-12「cfx_pmem - physical memory management」`）；
  `bootrom.vast.linux.fpga.hex` 随固件源重建并重导补丁。
  旧 `bootrom.vast.fpga.hex` 仅为历史中间产物，不被任何配置引用。ROM 本体仍是
  `DadaoSparseBootROM`/`SparseTLROM`（Vast/Tiny 同一路径），非零内容只有几 KiB，
  稀疏 ROM 只物化约 512 个 word。
- **`WumingVastBaseConfig`** 是把 `WumingVastConfig` 的函数体参数化后的基类
  （`WumingVastConfig extends WumingVastBaseConfig(true)`）；`withPaRam`/`bootROMImage`
  默认值保持仿真生成物逐字节不变；所有 Vast profile 统一混入
  `WithDadaoIncoherentCoherence`。
- **Wuqing Vast 平台配置**：`WuqingVastBaseConfig(withPaRam, bootROMImage = bootrom.vast.img)`
  与 `WuqingVastConfig extends WuqingVastBaseConfig(true)` 是仿真基线，
  `WuqingVastFPGAConfig` 是**唯一** Wuqing Vast FPGA 配置（`WithDadaoFPGA50MHz` +
  `WithUARTTSIClient(115200)` + `WuqingVastBaseConfig(withPaRam = true,
  bootROMImage = linuxFpgaBootROMImage)`；无 `WuqingVastFPGALinuxConfig` 或第二 BootROM
  镜像）。它与 Wuming Vast 同构：PA `[0, 1 GiB)` 为 AXI4 `MEM_AXI4`（板上 DDR3/MIG）、
  pass-through coherence 无 LLC、64 KiB/侧 `GewuCache`、同一 `bootrom.vast.linux.fpga.img`
  与 `hmon+0x2000` legacy cfx 入口、同一 `top_genesys2_vast.v` 板壳和 `dpi_stubs.sv`
  的 Vast semihost 邮箱；差异是 Wuqing core/TLB/PTW 端口、`WithDadaoNoAtomicNoInterrupts`
  与 Wuqing 的 Vast Gewu cfx 面。

## cfx0（umon）无 SRAM（用户裁定 N28 = C）

- **口径**：`cfx0` 没有 42 位内部空间，`cg6` 16 块全 `exists = 0`（`sdd/spec/DADAO-12「cg6 - 内部空间描述寄存器」`、
  `contract-see`、`sdd/spec/Kaiwu「cfx 与权限」`）。`0x03ff_0000_0000` 起的 64 KiB 是**内存窗口顶部的 umon
  保留区（VA，经 PTW）**，不是 cfx0 的核内 SRAM。此前的候选 A 方案给 cfx0 配的
  64 KiB SRAM（`spaceDesc = 0x3`）由本件撤销。
- **RTL 改动**：`WumingParams` 的 cfx0 描述归零（`spaceDesc/spaceSize/spaceAttr = 0`）；
  `WumingVastAddressMap` 删 `umonBase`/`umonSize`，`BankedScratchpadKey` 10 → 9；
  `WumingLoadMem` 可装载窗口 3 → 2（smon/hmon），`WumingCore` 的 CFXMEM 窗口表与
  `WumingSemi` 包围区间同步；`cfx0` 的 `cg3 rc15` 复位值取保留区地址 `0x03ff_0000_0000`
  （`DADAO-13` 对无 SRAM cfx 由平台定义，与 qemu 同值）。
- **验证**：Vast/Tiny 重建 `%Error` = 0，Vast 地址图 9 个 SRAM 且无 `03ff…` 设备；
  `check_cfx02_regs` 179/179 通过（29–32 由红转绿）；注入「cfx0 空间复活」⇒ 失败集恰为
  29–32，`cp`+md5 还原重建后回绿；`arch-ptw` chipyard 代表集 22/22 PASS。

## Kaiwu-Vast 的 4 MiB BootROM（历史）

- 4 MiB 窗口（`0xffff_ffc0_0000`）与「复位在末 64 KiB 起点」已被
  现行 64 KiB 几何取代（64 KiB @ `0xffff_ffff_0000`，复位 = 起始）。`SparseTLROM`
  的稀疏实现与 `System.scala` 的资源路由沿用。

## cfx_time 的寄存器面

- **面**：`DADAO-12「cfx_time - 全局时间计数器」` —— `cg10 rc0 = time_freq`（RO，测试机 1 GHz ⇒ 1 count =
  1 ns，`contract-see「cfx 与权限」`）、`cg10 rc1 = time_value`（RO，64 位自由运行）、
  `rc2`–`rc63` 保留（读写 ⇒ `CFXREG`）。**没有中断**：per-hart 的比较/`TIMER`
  仍在 `cfx_hart`，本 cfx 不 arming、不比较、不投递。
- **实现方式 = 计数器不是 cfx 状态**：`GewuTimeParams(cfxId, freq, tickSource)` 带频率常量与 tick 源；`GewuTime` 在 tile 内实例化并把计数器的 `timeValue` 注入 `GewuFile`，`WumingCore`/`WuqingCore` 只经 `io.timeValue` 接线。**时间源定为核 cycle（`GewuTimeCoreCycle`）**：每核时钟 1 count，单 hart 下 `cfx_time_value` 与 `cfx_hart cg8 rc4 cycle` 同源同基准，多核共享时间基准后续处理；`GewuTimeDivider(n)` 仅保留为参数化备选，任何配置不启用。Tiny 不实例化（`time = None` ⇒ 行 `CFXREG`、无端口无触发器）。
- **权限面**：`cfx_time` 打开 `commonRows`（`cg0`–`cg2` 模式行、`cg3 rc12`），
  并落在通用 `cg4`–`cg7` 共享面上，U/S 的两轴判定才有行可开（`DIV-09` 的 cfx34 部分由此关闭）；
  与 QEMU/gem5「每个 cfx 都有通用 `cg0`–`cg7` 面」一致。
- **验证**：`tdd/arch/time/` —— `arch-time-001`（三模式，7 槽：freq/RO 再读/
  单调/严格递增/增量有界/epoch/与 `cycle` 同基准）与 `arch-time-002`（只 hmon，
  6 槽：保留 rc 与 RO 写 ⇒ `CFXREG`）由 `run_arch.py --platforms
  qemu,gem5,chipyard` **三方逐槽**比较（无差异登记）；RTL 侧另从 `+verbose` 的
  `cfx2 …` trace 独立复核原始读数（`delta = 0xf3e` 级）与访问模式。

## `cfx_power_ctrl` 写侧

- **寄存器行**（`DADAO-12`）：`cfx_power cg8 rc1` 是 **WO**。`GewuCfxParams`
  新增 `powerCtrl`（默认 `false`；`require` 限制为「复位 cfx、至多一个」）；
  `GewuFile` 把它加进 `writeOk` 的写集、不加进任何读集 ⇒ 读仍是 `CFXREG`。
- **事件**：写被接受时 `io.power.valid` 一周期有效，`action` 编码
  0 = POWEROFF（bit0）、1 = HARD_RESET（bit1）、2 = SOFT_RESET（bit2），bit0
  优先（QEMU/gem5 同序）；写 0（或只有 ≥3 位）被接受但无事件。
- **落动作**：`WumingCore` 收到事件即 `state := sHalt`（`io.halted` →
  `WithWumingCeaseSuccess` → TestDriver `$finish`）。测试机没有板级断电/复位：
  bit0/1/2 一律**结束仿真**，复位 = 结束 + harness 重启（gem5 `DADAO_POWER_*`
  同口径）；`+verbose` 打 `WumingCore: power … action=<n>` 说明结束原因。
- **范围**：`WumingGewuParams` 只在 `useVM`（Kaiwu-Vast）打开；`Kaiwu-Tiny` 按
  `sdd/spec/Kaiwu「cfx 与权限」` 保持未实现 ⇒ 读写都 `CFXREG`（与 QEMU 的 profile 门控同口径）。
- **验证**：`arch-power-001` 35 → 36 槽（新增「写 0 被接受」，
  QEMU/gem5/RTL 三方逐槽）；`check_power_rtl.py --write-side` 四例：
  写 0 接受 + 读 `CFXREG`、bit0/1/2 各「写 ⇒ 仿真结束」（rc=0、无 `SYS_EXIT`、
  有 `WumingCore: power` trace）。注入「写仍报 `CFXREG`」「去掉 halt」均真重建后红，
  `cp`+md5 还原重建回绿。

## 缺面补齐：cfx_power 公共面 / cfx5 模式面 / 56 位 `addr_start`（历史：0.8.1 布局前）

> 本节为 0.8.1 布局前的历史记录（当时 `cg4` = 配置/计数、`cg6` = scratch、`cg7` = 空间描述）；现行布局见「cfx 0.8.1 迁移」与 spec。

- **`cfx_power`（cfx63）公共面**（`ISS-524`、`DADAO-12「cg4 - 同步异常现场寄存器」/「cg6 - 内部空间描述寄存器」`）：Vast 上
  `GewuCfxParams.commonRows = p.useVM` ⇒ `cg4` 的 `cfx_id=63`/`version`/四个计数
  与 `cg6` scratch（默认 4 个）可访问；`cg7` 的 BootROM 空间描述与 `cg8` 语义不动。
  Tiny 的寄存器面曾保持不开（回归判据）；**现行两机型都开**（`DADAO-12「cg0 - user mode 寄存器」`–「cg3 - hypv mode 寄存器」 的 mode 面属每个 cfx）。
- **`cfx5` 模式面**（`DIV-16`）：`cfx_cache` 打开 `commonRows` ⇒ `cg0`–`cg2`
  `*_cfxreg` 行、`cg3 rc12` deleg、`cg4/cg5 rc5/cg6` 共享面存在；S/U 访问要按
  `contract-see「cfx 与权限」` 的两轴放行，`cg8` 维护命令（`CACHE-*`）语义零改动。
- **56 位 `cache_addr_start`**（`ISS-534`、`CACHE-18`）：`GewuCacheGeometry.tagBits`
  与 `tagOf`/`lineBaseOf` 改为 `PA[55:0]`（此前 `PA[47:0]`）；维护范围比较/日志
  不再丢 `PA[55:48]`。TileLink 端口仍是 48 位，只有总线请求在那里收窄。
- **验证**：`tdd/arch/power/` 把 `cg4/cg6` 纳入 `arch-power-001`（35 槽，删
  `DIV-13`）；`tdd/arch/cache/` 的 `arch-cache-001/002` 三模式全部由 RTL 承载
  （删 `DIV-16`），`cfx5_maint.S` 新增高 48 位别名向量（`check_cfx5_maint.py`
  断言寄存器读回与「低地址行未被别名删除」）。注入口「关掉 power/cfx5 common
  face」与「tag 截回 48 位」均红，`cp`+md5 还原重建后回绿。

## mode 面补齐与 index 收口（历史：0.8.1 布局前）

> 本节为 0.8.1 布局前的历史记录（`cg15 rc3` 为旧 monitor 掩码、`cg4 rc3`/`cg5 rc3` 为旧字段序）；现行口径见「cfx 0.8.1 迁移」与 spec。

- **面**（`DADAO-12「cg0 - user mode 寄存器」`–「cg3 - hypv mode 寄存器」）：`GewuCfxParams.commonRows` 在每个
  已实现 cfx 上打开 —— Vast `hmon`/`ptw`/`power`、Tiny `hmon`/`power` ⇒ `cg0`–`cg2`
  的 `rc0`–`rc3`/`rc14`/`rc15` 与 `cg3 rc12` 都可访问（此前 `hmon`/`ptw` 与 Tiny 的
  两个 cfx 返回 `CFXREG`，而 QEMU/gem5 通过）。`require` 相应接受 `cfx_ptw`。
- **async mask 存储与异步模型解耦**：`cfx0`–`cfx3 cg15 rc3` 的存储不再依赖
  `cfx_hart`（Tiny 无 `cfx_hart` 也有该行，复位全 1、RW，只是不参与进入判定）。
- **Tiny 单模式口径**：`commonRows` 在 Tiny 打开后，`cg3 rc14`
  的写必须按 `sdd/spec/Kaiwu「运行模式」` **接受并忽略**（`modeEntry=false` 时不落盘，读回保存值
  3）；`cg4 rc3`/`cg5 rc3` 的入口 mask 快照始终取**当前运行模式 monitor 的
  `cg15 rc3`**（`DADAO-12「异常进入流程」` 第 4 步），无异步模型不等于快照恒全 1。
- **补丁 index 行**：3 份 new-file 补丁的 `index 0000000..` 行陈旧（`ISS-left-026`）；
  `make_patch` 的比较会归一化 `index` 行 ⇒ 单纯重导不会刷新，须删除目标补丁
  后重导（本轮 5 份：上述 3 份 + 本轮改的 2 份），`check-index-blobs` 359 份全绿。
- **验证**：新增 `hdl/tools/chipyard/cfx/{moderows.S,moderows-vast.lds,moderows-tiny.lds,
  check_moderows.py}`（两机各 81 槽，期望现场从矩阵派生、每次访问带 cause 捕获 ⇒
  缺行时逐槽报 `CFXREG` 而非陷入固件重试）；`run_probe.py --engines chipyard`
  vast+tiny 的 cfx3/cfx4/cfx63 范围内 0 差异（125 个采样点，矩阵派生）。注入
  「`cfx_ptw` 的 `commonRows` 改回未开」⇒ 探针红（`ptw_cg0_rc0_read.cause`
  期望 0、实际 0x4），`cp`+md5 还原重建回绿。

## 启动与 `+loadmem`

- **启动约定 = 固定入口**：Tiny BootROM 是静态平铺 trampoline（`tdd/shared/bootrom/bootrom.S`：装 SP、装应用入口、`jump`），入口取 `machine-tiny.inc` 的 `ENTRY = 0xffff_ff01_0100`。**不用 ELF `e_entry`**：ROM 里没有 ELF 解析器/段表/DTB，无法在运行时得知 `e_entry`；固定入口与 `QEMU kaiwu-tiny` 的 raw-kernel 约定（`kernel_base + kernel_reserved`）同源，应用链接脚本（`tdd/shared/bootrom/tiny_smoke.lds`）用同一常量。
- **`+loadmem=<elf>` 窗口**：**窗口表**（`WumingCoreParams.loadWindows/loadReadOnly`，**无默认值**，未配置即 elaboration 报错）：Tiny = 主 SRAM `0xffff_ff00_0000` + 256 KiB，固定入口 `0xffff_ff00_2000`，read-only = BootROM + hmon SRAM；`e_entry` 不等入口、`PT_LOAD` 跨窗口/落 read-only 均为装载错误；`p_memsz - p_filesz` 尾部零填（`contract-elf「段对齐与 VA=PA」/「端到端 artifact pipeline」`）。
- **实现方式 = tile 内 TL 主端口上的加载器**（`WumingLoadMem`）：解析 ELF64 大端 `PT_LOAD`，把每个 8 字节字作为 TileLink 请求写到与核相同的端口（不足 8 字节的字用 `PutPartial` 掩码），随后**逐字回读比对**；只有回读全等才拉高 `initDone` 释放核（`WumingCoreStub.bootEnable`）。装载/回读失败打印 `[WumingLoadMem] ERROR:` 并以非零退出（load-stage error 语义）。
- **为什么不用 stock `SimDRAM`**：① 当前 Tiny 设计**没有 `SimDRAM` 实例**——主存是 `BankedScratchpadKey → ScratchpadBank → TLRAM`（on-chip TL slave，不经 AXI），`ExtMem`/`ExtTLMem = None` 时 `WithBlackBoxSimMem` 无 AXI4 端口可绑；`+loadmem` 的写入目标是 SimDRAM 的 **host mmap backing**（`SimDRAM.cc` 的 `loadmem_memif`），写不到 SRAM。② fesvr 的 `load_elf` 在未开 `RISCV_ENABLE_DUAL_ENDIAN` 的构建里直接拒绝大端 ELF（本工具链 `config.h` 为 `#undef`，DADAO ELF 是 `ELFDATA2MSB`）；即便开启，`SimDRAM.cc` 的 `loadmem_memif_t::get_target_endianness()` 仍返回 little、dual-endian 分支仍 throw。故加载器自带 ELF 解析并用**绝对** `p_paddr`（无 `mem_base` 减法）。子模块补丁能力已补齐（见上「testchipip 子模块补丁」），该缺口不再挡路——Tiny 不用 stock `SimDRAM` 的**结构性理由仍是①**（无 `SimDRAM` 实例、`+loadmem` 只写 host backing）。
- **可观测出口**：Tiny 无 cfx/semihosting，最小程序 `tdd/shared/bootrom/tiny_smoke.S` 以**未定义指令**收尾 ⇒ `WumingCoreStub` halt → `reportCease`。chipyard 默认不把 tile cease 接到 TestDriver，故 `WithWumingCeaseSuccess` 把 `HasTileNotificationSinks.tileCeaseSinkNode` 暴露成 `SuccessPort`，由 `WithTraceGenSuccess` 驱动 `chiptopSuccess` ⇒ TestDriver `$stop`（`$finish`，rc=0）；`+max-cycles` 仅作有界兜底。程序内的 SRAM 写/读回与每条取指/执行都经 `printf` 打印（需 `+verbose`）。

## semihosting 应答者

- **通道 = DPI 导出端口**（不是预留 MMIO）。核内 `WumingCoreStub` 命中 `trap cfx_hmon, 0x3FF00+op`（判定 `cfxha == 3` 且 `immu18[17:8] == 0x3FF`；其余 cfx/区间按一般 trap 进目标 cfx 向量）时，只把 `(op=immu18[7:0], arg=rb16, ret=rd8, pc=IP)` 抬到 tile 边界并等待一个 64 位标量；**核内没有任何宿主调用**。理由：请求/应答天然同步，无需地址图新增 MMIO 区间与轮询；应答者还要读 guest 内存（字符串/参数块），DPI 桥可像 `+loadmem` 加载器一样自带 TileLink 主端口，MMIO 方案仍需要这条总线且多一层协议。
- **实现**：`WumingSemi.scala`（LazyModule + TL 读引擎）+ `wuming/vsrc/WumingSemi.v`（DPI 桥）+ `wuming/csrc/WumingSemi.cc`（宿主模型）。应答者与核、加载器共用 tile 的 TL 端口 xbar；返回写 `rd8` 后核自行 `IP += 4`（`sdd/spec/Kaiwu「返回机制」`，无 `escape`）。
- **服务集（最小 5 个，table-driven）**：`SYS_WRITEC(0x03)` / `SYS_WRITE0(0x04)` / `SYS_WRITE(0x05)` / `SYS_CLOCK(0x10)` / `SYS_EXIT(0x18)`。
  - `SYS_WRITEC`/`SYS_WRITE0` 逐字节写 stdout（不截断、不重编码）；无定义返回值按 gem5/QEMU 约定写 `0xdeadbeef`。
  - `SYS_WRITE` 读参数块〔句柄, 缓冲区指针, 字节数〕；**本阶段未实现 `SYS_OPEN`**，故句柄 `1`=stdout、`2`=stderr 是本 harness 的约定（非 spec 断言），其它句柄返回 `-1` 并告警。
  - `SYS_CLOCK` = 自进程启动的宿主 CPU 百分秒（与 QEMU `clock()/(CLOCKS_PER_SEC/100)` 同式），返回值单调不减（实现内做下界钳制）。
  - `SYS_EXIT` 读参数块〔原因码, 子码〕：原因码 `0x20026` 时宿主退出码 = 子码（分段与位域以 `sdd/spec/Kaiwu「退出码（测试机约定）」` 为准，本 harness 不复述），否则为 1；以进程退出实现**有界停机**，不依赖 TestDriver 超时。
  - **未实现服务号 ⇒ 明确报错并给出服务号（十六进制）后以非零退出**，不静默返回 0。
- **三平台**：`tdd/shared/bootrom/semihost_smoke.S` 的同一 ELF 在 QEMU `kaiwu-tiny`、gem5 FS `tiny` 与本 harness 上 stdout 逐字节一致、退出码一致；`semihost_fail.elf` 验证 guest FAIL 段映射，`semihost_unimpl.elf` 验证未实现服务号报错，`semihost_write.elf` 覆盖 `SYS_WRITE`（QEMU/gem5 的 raw stdout 句柄语义不同——gem5 未 `SYS_OPEN` 时 `files[1]` 越界崩溃、QEMU 需先开 `:tt`——故 `SYS_WRITE` 单独成像，不进入三平台比对集）。

## semihosting 单形态：仿真也走 hmon/tohost

- 用户裁定「DPI 短路只是过渡」：`Kaiwu-Tiny` 的仿真与 FPGA 现在走**同一条真实路径**——`trap cfx_hmon, 0x3FFxx` 不在译码处短路，而是进入 cfx_hmon 向量，hmon 固件把请求转成 SRAM `tohost`（`MAIN_SRAM_BASE+0x110`）/`fromhost`（`+0x118`）协议；`WumingTinyConfig` 不再有形态开关，`WumingTinyFPGAConfig` 只额外加 `WithDadaoFPGA50MHz` + `WithUARTTSIClient`（core 部分与仿真相同）。
- **仿真侧应答者**：`WumingSemi` 在 `semiMailbox = Some((tohost, fromhost))` 时改为轮询 `tohost`（每 8 拍一次），复用 `WumingSemi.cc` 的服务引擎，按板级协议把结果写回参数块 word0、清 `tohost`、再置 `fromhost`；首次轮询前先把两个邮箱字清零（SRAM 复位值不确定）。协议与 `hdl/host/dadao_tsi_host.cc` 一致。`semiMailbox = None` 时保留旧的核内请求/应答通道（`Kaiwu-Vast` 的 hmon 尚无 tohost 转发器，是唯一剩余用户）。
- **测试口径**：`tdd/inst/00-isa-design/trap_semihosting.S` 的调用点永远发原始 `trap`（`DADAO_SEMIHOST_VIA_HMON` 已删）；帧断言按运行期区分——hmon 路径把 `cause_id`/`cause_info` 写成 CFXTRAP + 指令编码，QEMU/gem5 直接应答时帧保持哨兵，所以只有 chipyard/FPGA 断言帧（QEMU/gem5 跳过）。`board_inst_run.py` 的板级镜像只保留 `DADAO_SEMIHOST_TOHOST=1`。

## 整数执行

- **结构**：`WumingCoreStub` 退役，改为 `WumingCore`（取指/执行状态机）+ `WumingRegFile`（`rd`/`rb` 双 bank，各 64×64；`rd0` 读 0、写丢弃，`rb0` 读**当前指令地址**且只读）+ `WumingDecoder`（格式/合法性/操作数选择）+ `WumingALU`（组合逻辑整数运算）+ `WumingDiv`（迭代移位减除法）。
- **覆盖**：`orrr`/`orri`/`rrrr`/`riii`/`rrii`/`rwii`；SimRISC-04 的 `and/or/xor/xnor`、`shl/rol/shr.{uo,so}`、`ext.{uo,so}`、`cmp.{uo,so}`、`add.o/sub.o`（bbd/dbb）、`div/rem.{uo,so}`、`rrrr` 的 `add/sub/mul.{uo,so}`（128 位 `{hi,lo}`）；SimRISC-05 的 `add.si`（rd/rb）、`aip.si`、`cmp.uo` dbb；SimRISC-08 的 32 位同族（`.ut`/`.st`）。语义按规范（**不套 RISC-V**）：窄位宽结果按值语义零/符号扩展、**`rrrr` 无符号加减的高半是进位/借位（0 或 1）**、有符号加减的高半是 128 位和/差的高 64 位、乘法的两个变体都是完整 128 位积的高半、除零与 `INT_MIN/−1` 取规范定值。`div`/`rem` 由 `WumingDiv` 的恢复余数循环产生（`sDiv`，每拍一位，总 `W+1` 拍），`WumingALU` 不再含组合 `/`/`%`；整数乘由组合 `WumingMul` 在 `EXEC` 拍产生（窄档单拍，`mul.uo`/`mul.so` 双目的低半走 `sDual`）。
- **非实现编码 = 显式异常，不是 NOP**：`sdd/data/legality_rules.yaml` 的 `dst_rd0`/`dst_rb0`/`dst_dual_same`/`encode_sbz` 触发 **ILLI**；`opcodes.yaml` 已定义但本里程碑未实现的编码（其他 ld/st 宽度、分支/call/ret、16/8 位子表、FP、原子/位操作）触发 **ILLI**；QFC 主表/子表空白单元格触发 **UNDI**。核在 `printf` 中打印 `fault ... ILLI|UNDI` 并 halt（cease）。
- **闭环不回归**：`ld.o`/`st.o`、`jump rrii`、semihosting `trap` 语义沿用；BootROM→`+loadmem`→应用→`SYS_EXIT` 的路径不变。

## 双 TL 端口与 0 项直接取指

- **两个独立 TileLink 客户端**（用户裁定「取指和访存应该用两个 tilelink」）：`WumingTile` 声明 `fetchMasterNode` 与 `dataMasterNode`（各 `IdRange(0, 3)`），都并入 tile 内 `portXbar`；`WumingCore` 对应两个 `TLBundle`（`imem` / `dmem`），各自独立 A/D 通道与状态。数据访问在 `sMreq`/`sMwait` 停多久都不影响取指端口推进。
- **source 编号**：按端口本地分配——取指 `0` = 需求取指；访存 `0`。跨节点由 xbar 重映射，不冲突。
- **取指（0 项，无队列/预取）**：`sFreq` 每指令发一次 8 B beat 请求，`sFwait` 锁存响应、译码并读操作数，`sExec` 执行并写回。`fetchresp latency` 实测 Tiny 2–3 拍、Vast I-cache 命中 2 拍（核内窗口直连 3 拍）；没有 `fetchDepth`/队列/预取槽。
- **状态机**：`IDLE/FREQ/FWAIT/EXEC/TRAP/SEMI/EXC/MREQ/MWAIT/SLOW/FAULT/HALT` 加 `sCopy`/`sCls`/`sFpSlow`/`sXlate`/`sSwym`/`sDiv`/`sFma`/`sFpAdd`/`sFpMul`/`sFpCvt`/`sCs`/`sFmaSrc`/`sDual`。R1 = C：移位/位域运算走 `SLOW`（2 拍），简单算术 1 拍；整数乘窄档与简单算术同拍（`mul.uo`/`mul.so` 双目的低半走 `sDual`）；寄存器堆 `rd`/`rb`/`rf` 2R1W、`ra` 1R1W，`cs.*`/`rrrr`/FMA 三源超预算时串行。
- **诊断**：每条 `printf` 末尾带 `cycle=`（仿真时间戳，供周期验收直接量取）；`fault ... ILLI|UNDI|IALIGN|CFXMEM` 格式不变。

## 访存

- **单元素 `ld`/`st`**（`sdd/spec/SimRISC-01「存取RD寄存器」–「存取RF寄存器」`）：`ld.{ub,uw,ut,sb,sw,st}`、`st.{b,w,t}` 与 `ld.o`/`st.o` 的 rd/rb/ra 三种寄存器组（RF 寄存器组见「FP 基础设施」）；地址 = `rbHB + imms12`，按访问宽度做 `MALIGN`，写回按宽度零/符号扩展。
- **`ldm`/`stm`**（`rrri`，1–63 个寄存器）：地址 = `rbHB + rdHC`（用**原始** `rdHC`），元素 i 在 `addr + i·W`；**按 8 字节 TileLink beat 分组**（元素自然不跨 beat）——`stm` 用整拍 `Put` + byte mask 打包，`ldm` 用整拍 `Get` 后逐元素提取。整段（对齐 + 地址窗口）在 `EXEC` **预检**、第一拍之前判定 ⇒ 精确 `MALIGN`/`CFXMEM`；中途 `denied`/`corrupt` ⇒ `CFXMEM` 进 hmon（非精确，软件可重入整条指令）。
- **地址合法性 = Tiny 三段窗口**（`sdd/spec/Kaiwu「核内地址空间划分（测试机约定）」`：BootROM / SRAM / hmon SRAM）：窗口之外一律 `CFXMEM`。不能只看 `TLXbar` 协商出的 manager 集合——chipyard 在地址 0 还有 debug-controller 等外设，会让未映射访问被当成合法总线访问；取指/预取用同一口径。
- **`ra` 寄存器组**：`WumingRegFile` 增加第三组 64×64 寄存器（`ra0` 可读写）；RAS 的溢出/下溢与 `call`/`ret` 语义见「控制流与 RAS」。
- **字节序**：所有总线访问按 8 字节 beat 对齐，大端在 beat 内逐字节重组（`addressOrder`/`laneOrder`）；`st.b/.w/.t` 用 byte mask 只写目标字节，邻字节不变。

## 控制流与 RAS

- **控制流全形式**（`sdd/spec/SimRISC-06`）：`br.{eq,ne}`（`rrii`，比较两个 rd）、`br.{n,nn,z,nz,p,np}`（rd 与 rb 形式）、`jump`（`iiii` 相对 / `rrii` 绝对）、`call`（`iiii`/`rrii`）、`ret rdHA, imms18`。目标地址按 `rb0 = 当前 IP` 做 64 位加法后取低 48 位；`ret` 的目的 rd 写符号扩展的 `imms18`，`rd0` 配非零立即数 ⇒ `ILLI`。
- **返回地址 = 当前 `call` 的地址 + 4**（两种形式一致），压栈/弹栈流程是 `sdd/spec/SimRISC-00「压栈流程（call 指令）」/「弹栈流程（ret 指令）」` 的 C1/C2/C3a、D1/D2/D3，全部在 `EXEC` 组合完成（1 拍）。
- **RegRAS 状态在 `WumingRegFile` 内**：`ra1`–`ra63` 为 63 槽（`ra63` 是栈顶，`[63:48]` 递归计数、`[47:0]` 返回地址），`RACNT`（6 位）与 `MRPTR`（48 位）是独立寄存器，`ra0` 读出为 `{SBZ, RACNT, MRPTR}`、写入按 `[53:48]`/`[47:0]` 拆分（`[63:54]` 写无效）。压/弹由 `WumingRasOp` 单周期语义完成（PUSH/FOLD/SPILL/POP/DEC/REFILL/CONSUME）。
- **MemRAS**：C3b 把最旧条目写到 `MRPTR-8`（数据端口一次 8 字节 `Put`），D4b 从 `MRPTR` 读一条（一次 `Get`）再按条目递归计数决定 RASUF/consume/refill。两种情况都**先完成全部判定再改 RA 或内存**，中途 `denied`/`corrupt` 或窗口外 ⇒ `CFXMEM` 且 RAS 保持原状（精确异常）。
- **RASOF（`1<<10`）/RASUF（`1<<11`）** 是精确同步异常进 hmon：`call` 的 `cause_info` 是压不进去的返回地址，`ret` 的为 0，`excp_cause_ip` 停在触发指令。

## 位操作 / 原子 / 杂项

- **位操作**（`sdd/spec/SimRISC-04「无进位乘法」/「Bit manipulating：位操作指令」`、`SimRISC-08/09/10`、`SimRISC-12「位扫描与位计数 ctlz/cttz/ctpop（orri 格式）」`）：`rev.o/.t/.w/.b`（块内单元顺序反转，`k` 须 one-hot 且 `k < S`，否则 `encode_onehot` ⇒ ILLI）、`rol.o/.t/.w/.b`（`orrr` 取 `rdHD` 低位 / `orri` 立即数越界 ⇒ ILLI）、`ctpop`/`ctlz`/`cttz`（`immu6` 是有效位上界 `hd`，全 0 时前导/末尾零 = `hd+1`）与 `clmul.o`（GF(2) 64×64→128，结果写 `{rdHA, rdHB}`）。`OPC-tetra/wyde/byte` 子表的 add/sub/cmp/mul/div/rem/shl/shr 一并补齐：窄位宽结果按值语义零/符号扩展，除法定值按宽度（除零 = 宽度掩码 / 全一，有符号溢出 = 宽度 `INT_MIN` 符号扩展），比较结果 −1 写 64 位全一。
- **原子**（`sdd/spec/SimRISC-12「原子指令」`）：`lr`/`sc` 全部 24 条形式（`<lr|sc>.<b|w|t|o>.<nn|an|ar|nr>`）。地址 = `rbHD`，数据 = `rdHC`；`sc` 的成败写 `rdHB`（`rdHB = rd0` ⇒ ILLI），`lr` 的 `rdHB` 是 SBZ 字段（非零 ⇒ ILLI）。保留标记的键 = **精确地址 + 访问宽度**；`lr` 另存下读到的 8 字节字，`sc` 命中时重读该字比对，不一致即失败（spec 允许的 spurious failure，与 QEMU `ADR-0034 D6` 的字粒度+值比对一致）。异常进入、`sc` 的成败、另一条 `lr` 都清除标记；只有真正访存时才判 `CFXMEM`，对齐按访存宽度（`MALIGN`）先判。
- **窄 `lr` 高位保持（`sdd/spec/SimRISC-12「LR-SC指令」` + 用户裁定）**：`lr.{t,w,b}`（`.nn`/`.an`/`.ar` 共 9 条）只替换 `rdHC` 的低 32/16/8 位、**高位保持原值**（既不零扩展也不符号扩展）；`lr.o` 仍整 64 位写。写在解包拍的同一拍完成：`r2` 端口读目的寄存器旧值，写回数据 = `(old & ~mask) | (elem & mask)`（`memLdElemNarrow`），不增加状态与拍数；oracle = `idl/SimRISC-12.idl` 对应 9 条 body，与 QEMU `store_rd_narrow`、gem5 `executeLr` 同式。
- **`swym` / `fence`**：`swym N` 是 1 拍 no-op（时延由实现定义）；`fence cfxHA, immu18` 校验 `immu18[17:12]`（SBZ）与 `cfxha` 是否保留 ⇒ ILLI，合法即 no-op（顺序单周期核天然满足屏障语义，`pred = succ = 0` 合法）。
- **杂项 / 整数补齐**（`sdd/spec/SimRISC-02`）：`cs.n/.z/.p`（第一类：**总是**把两个源之一写进目的）与 `cs.eq/.ne`（第二类：条件成立才写）与寄存器块赋值 `rd2rd`/`ra2rd`/`rd2ra`/`rb2rb`/`rd2rb`/`rb2rd`（`immu6` 个连续寄存器，一拍一个，新增 `sCopy` 状态：12 态 → 13 态）；`mreg_zero`/`mreg_range_overflow`/`mreg_range_overlap`/**`mreg_range_addr_overlap`**（`ldm`/`stm` 的地址寄存器落入传送范围；`stm` 允许、RA/RF 不适用）/`dst_rd0`/`dst_rb0` 全部静态判 ILLI。
- **周期**：执行/写回拍数与相邻 EXEC 实测见 `docs/core-wuming-cycle-model.md`（去切段后简单指令执行/写回 1 拍；`ld`/`st` 走 `MemUnit` MCP；整数乘 `mul.*` 组合单拍在 `EXEC` 写回，双目的 +1 `sDual`；`div`/FP 走 `start`/`done`）。

## FP 基础设施

- **内部表示 = recFN**（`berkeley-hardfloat` 的语义，**不引入其依赖**，代码自写）：`sign ## exp(expWidth+1) ## sig(sigWidth-1)`，比 IEEE 多一位指数 ⇒ 次正规数在内部保持规格化，只有编解码面处理反规格化。`WumingFP.scala` 提供 `recFNFromFN`/`fNFromRecFN`/`rawFloatFromFN`/`rawFloatFromRecFN`（ft = 8/24、fo = 11/53）与 `signInject`。
- **单一舍入原语** `WumingRoundAnyRawFNToRecFN`（`sdd/spec/SimRISC-07「合法性」`）：五档方向（RNE/RTZ/RDN/RUP/RNA，编码同 hardfloat 便于逐例对照）+ `immu6` 六档解码（`0x01`/`0x02`/`0x04`/`0x08`/`0x10`/`0x20`，`0x20` 读 `rf0[33:32]`，其余值 ILLI，`ADR-0050` D2）；**tininess 取舍入后**；下溢只在「舍入后 tiny 且 inexact」置 `UF`，与 `NX` 独立；NaN 结果一律 **canonical quiet NaN**（符号 0、payload 全零；输入 payload 不传播、窄化丢弃位不 OR 进末位），sNaN 另置 `NV`。
- **`rf0`（FCSR）**（`sdd/spec/SimRISC-00「浮点状态寄存器」`）：`WumingFcsr` 保存 `[33:32]` 与 `[4:0]`，其余位读出为固定值（只读 qNaN 位 + SBZ），写入按 `[33:32]`/`[4:0]` 掩码；FP 操作抬起的标志按 `rf0[4:0]` 顺序**累积（sticky）**，软件写 `rf0` 即清零。`rf` 寄存器组（64×64）就位，`rf0` 由 FCSR 承担。**单精写入**：写口带一位「本次写是 ft 结果」标志，只改 `[31:0]`、`[63:32]` 保持；因此 `ld.t`/`ldm.t` 写 `rf0` 只落到 `[4:0]`（`[33:32]` 舍入模式不动），见下文「单精写入宽度」。
- **分类与符号**：`ftcls`/`focls`（块形式，一拍一个元素，新增 `sCls` 状态：13 → 14 态；`SimRISC-07「浮点分类指令」` 位序 bit0 sNaN … bit9 +Inf，`[63:10]` 清零）；`ftsgnj`/`ftsgnn`/`fosgnj`/`fosgnn`（`copySign`/取反符号，`hd = rf0` 即 `abs`/`-abs`）。
- **rf 寄存器组的形式**：`ld/st/ldm/stm` 的 `rf` 变体（`ld.t rf` 只写低 32 位、高 32 位保持原值——不符号扩展也不零填）、`set.w rf`（只替换所选 wyde；`rf0` 上 `wp2` = 舍入模式、`wp0` = 标志、`wp1`/`wp3` 写无效）、`cs.* rf`、`rd2rf`/`rf2rd`（`rf0` 作源或目的均合法，目的侧走 FCSR 掩码；64 位二进制搬移）。其余 FP 形式（算术/转换/取整/最小最大/FMA/除开方）仍 ILLI，见后文。
- **周期（trace 实测）**：`ftcls`/`focls` = 1 + 元素个数；`ftsgnj`/`ftsgnn`/`fosgnj`/`fosgnn`、`set.w rf`、`cs.* rf` 1 拍；`rd2rf`/`rf2rd` = 1 + 个数；`ld.o rf` 13 拍（单拍数据往返）。
- **验证**：`idl/tools/idl_fp.py`（独立模型 + 精确有理数 oracle）、`hdl/tools/chipyard/fp_sweep.py`（分类/符号/rf 访存/FCSR/故障 5 组镜像）、`hdl/tools/chipyard/fp_unit/`（Verilator 单元台：同一组向量同时喂本实现与 hardfloat 实例，逐例比对值 + 标志）。

## FP 转换族

- **单元**（`WumingFP.scala`，语义对齐 berkeley-hardfloat 的 `RecFNToIN` / `INToRecFN` / `rawFloatFromIN`，仍未引入其依赖）：`WumingRecFNToIN`（floa→整，`signedOut` 运行时选择，**饱和**而非报错——NaN/Inf/超范围 ⇒ 最大/最小值 + `NV`，`NX` 只用于有限的 inexact 结果）、`WumingINToRecFN`（整→浮，整数幅值规格化后交给**同一个舍入原语**，结构上不会 tiny/overflow ⇒ 只可能 `NX`）、`WumingF2F`（`ft2fo` 精确、`fo2ft` 六档；`fo2ft` 的**溢出按舍入方向**给出结果，见下文「`fo2ft` 溢出按舍入方向」）。三者合成 `WumingFPConvert`，`kind` 选单元、`signedOp` 选有无符号。
- **解码**（`WumingDecoder`）：20 条转换 = 15 条舍入六档（`immu6` one-hot，`0x20` 动态读 `rf0[33:32]`，其他值 ⇒ ILLI）+ 3 条 SBZ（`ft2fo`/`it2fo`/`ut2fo`，非 0 ⇒ ILLI）+ 2 条窗口复制（`ft2ft`/`fo2fo`，复用 `sCopy` 计数形式，`dst_rf0`/`mreg_zero`/两处范围/重叠均 ILLI）。f2i 目的为 `rd`（`dst_rd0`），其余目的为 `rf`（`dst_rf0`）。
- **标志**：`WumingCore` 在 `EXEC` 把转换单元的 5 位标志接到 `rf.io.fflags`，`WumingFcsr` 累积（sticky），软件写 `rf0` 清零 —— **`NV` 的硬件抬升路径真实存在**；`DZ` 的通道（舍入原语的 `infiniteExc`）在单元台单独比对，其真实生产者是除法。
- **周期（trace 实测）**：单寄存器转换 1 拍；`ft2ft`/`fo2fo` = 1 + 个数（与其它块复制一致）。
- **验证**：`idl/tools/idl_fp.py` 的 `f2i_exact`/`i2f_exact`/`f2f_exact`（精确值 + 一次舍入 + 饱和/标志判定，独立于 RTL）、`fp_unit/`（同一组向量喂本实现与 hardfloat `RecFNToIN`/`INToRecFN`，逐例比值与 5 位标志；另含 `infiniteExc`/DZ 通道）、`fp_sweep.py` 的 9 个 `cvt_*` 组（整核上跑并回读 `rf0`）、`inst_case_run.py`（把 `tdd/inst/fp/convert.yaml` 驱动到本核，并与 QEMU 同镜像逐字节比对）。
- **与 QEMU 的一处已知差异**：sNaN 作 `ft2fo` 输入时本核（同 hardfloat / gem5）返回**规范 qNaN**，QEMU/softfloat 保留输入的 payload；spec 只要求「返回 qNaN」，故该组不进 QEMU 对照（`cvt_snan`）。

## FP 算术族

- **单元**（`WumingFP.scala`，语义对齐 berkeley-hardfloat 的 `AddRecFN` / `MulRecFN` / `MulAddRecFN` / `CompareRecFN`，仍未引入其依赖）：`WumingAddRecFN`（加减）、`WumingMulRecFN`（乘）、`WumingMulAddRecFN`（融合乘加）、`WumingCompareRecFN`（quiet/signaling 比较）、`WumingMinMax`（最小最大），由 `WumingFPArith` 按 `kind`+`isFo` 选出。三种舍入运算都先把精确结果做成**定点整数**，再经**同一个**舍入原语 `WumingRoundAnyRawFNToRecFN` 一次舍入：加/减在对齐窗口（大于数精确、小数只丢到 sticky 位）内求和取 floor + sticky；乘法用 `2*sigWidth` 位精确积；FMA 用 `2*sigWidth+guard` 位窗口把精确积与加数对齐到同一刻度求和 —— 因此**只在最后舍入一次**（`sdd/spec/SimRISC-07「融合乘加（fusedMultiplyAdd）」`），与「先乘后加」不同（`tdd/inst/fp/arith.yaml` 用 spec 的 ft 反例与其 fo 类比各留一例对照）。
- **NaN 口径**：所有族的 NaN 结果都是 **canonical quiet NaN**（符号 0、payload 全零，`SimRISC-07「合法性」`；加/减/乘/除也不传播 qNaN payload），sNaN 或无效运算（`0×Inf`、`Inf+(−Inf)`）⇒ `NV` + canonical qNaN；FMA 的 NaN 结果按 `「融合乘加（fusedMultiplyAdd）」` **恒为 canonical qNaN**（与 QEMU 的 default-NaN 模式一致），**NaN 乘数即使另一因子是 Inf 也使积为 NaN**（Inf 规则的前提是「Inf × 有限非零数」），故 `qNaN×Inf+(−Inf)` 不置 `NV`。比较：无序 ⇒ **四种比较一律返回 canonical quiet NaN**（`sdd/spec/SimRISC-07「浮点比较指令」`；signaling 形式不再返回 sNaN）；`NV` 按 IEEE 754-2019「signaling 比较」 / 只由 signaling 形式对任何无序置、quiet 形式仅含 sNaN 时置（QEMU 同口径）。最小最大：单 NaN 返回那个数、双 NaN 返回 canonical qNaN、`−0 < +0`、sNaN 输入 ⇒ `NV`、不涉舍入（`「最小最大值（minimumNumber / maximumNumber）」`）。
- **解码**（`WumingDecoder`）：`orrr` 的 `ftadd/ftsub/ftmul`、`foadd/fosub/fomul`、`ftmin/ftmax/fomin/fomax`、`ftqcmp/ftscmp/foqcmp/foscmp`（目的 `rf0`/`rd0` ⇒ ILLI），以及 `rrrr` 单目的 `ftfma/fofma`（`opc 0x5E/0x5F`，`rfHA` 目的、三个源可与其重叠）。舍入方向恒取 `rf0[33:32]`。
- **标志**：`WumingCore` 把算术单元的 5 位标志接到 `rf.io.fflags` —— **`OF`/`UF`/`NX` 首次由算术指令抬起**（`NV` 的算术路径随 sNaN/无效运算一并到位），sticky 累积与软件清零沿用 `WumingFcsr`。
- **周期（trace 实测）**：`foadd`/`fomul`/`fofma`/`foqcmp`/`fomin`/`fomax` 各 **1 拍**。
- **验证**：`fp_unit/` 把同一组向量同时喂本实现与 hardfloat 的 `AddRecFN`/`MulRecFN`/`MulAddRecFN`/`CompareRecFN`（值 + 5 位标志逐例比对；hardfloat 的 signaling 比较对无序给 sNaN，本核给 canonical quiet NaN，故比较的**值**按 `lt/eq/gt` + canonical 常数比对照、**标志**严格比）并比对 `idl_fp` 的精确 oracle（加/乘/FMA 用**精确整数尾数 + 指数**、比较/最小最大用单调键）；`fp_sweep.py` 的 12 个 `arith_*` 组（含 FMA 特殊值组）+ `cmp_nan` 组在整核上跑并回读 `rf0`，同一镜像在 QEMU 上逐字节比对（仅 `arith_nan` 因 sNaN payload 口径为模型only）；`tdd/inst/fp/arith.yaml` 28 例（含 3 条 ILLI）在本核与 QEMU 上逐字节一致。

## FP 除法 / 开方 / 取余

- **单元**（`WumingFP.scala`）：`WumingDivSqrtRecFN`（除法与开方共用一个数字迭代状态机，`start` 一个脉冲开始、`done` 一个脉冲结束）、`WumingRemRecFN`（IEEE 754 remainder），由 `WumingFpSlow` 按 `kind`+`isFo` 选出（`DIV`/`SQRT`/`REM`）。六个实例（每格式每操作一个）**只有被选中的那个被 `start`**，否则另一格式的长循环会让本格式的下一条指令静默丢掉。
- **算法**：除法把商的**精确截断** `Q = floor(|a|/|b| · 2^N)`（`N = sigWidth+2`）与「被截掉的那部分是否非零」一起交给同一舍入原语 —— 前者是 round 位以上的真数字、后者是 sticky，因此仍然只舍入一次；先取掉 `ma >= mb` 的整数商位（比值的整数部分只可能是 0/1），剩下 `< |b|` 的余数才开始移位。开方逐位做 restoring 开方（每位消耗两个基数位），radicand 按 `sigWidth+2+p` 移位、`p` 取使 `(ea−sigWidth−2−p)` 为偶数的奇偶位，`rem != 0` 即无理尾。取余是 restoring 长除：`rem = |a| mod |b|` 出来后只要「`2·rem` 与 `|b|` 比大小 + 商的奇偶」就能定就近取偶；**结果精确，不置 `NX`/`OF`/`UF`**。`d = ea − eb < 0` 时 `|a/b| < 2`，商只可能是 0 或 1（`d = −1` 时比较 `ma > mb`），**不进循环**。
- **特殊值**：`0/0`、`Inf/Inf`、`sqrt(负数)` ⇒ canonical qNaN + `NV`；**有限非零被除数 / ±0 ⇒ ±Inf + `DZ`**（`infiniteExc` 单独给 `DZ`，且该路径 `sExp=0` 时指数已由 `infiniteExc || in.isInf` 钉到 Inf；不置 `DZ` 的 ±Inf 结果（无穷被除数、`sqrt(+Inf)`）由 `rounder.in.isInf` 给 —— 两者各管一类形状，hardfloat 同法）—— 这是本族成为 `DZ` 首个**端到端**生产者；`Inf/0` 与 `NaN/0` 都不置 `DZ`；NaN 结果一律 canonical quiet NaN（不传播 qNaN payload，含除法/开方/取余），sNaN ⇒ canonical qNaN + `NV`；`forem` 的三个边界（`rfHC` 为 ±Inf、`rfHD` 为 ±0、sNaN）⇒ `NV` + qNaN，`rfHD` 为 ±Inf 或 `rfHC` 为 ±0 ⇒ 原样返回被除数；`rootn(±0, 2) = +0`（`SimRISC-07「S1D1」` = IEEE 754-2019「rootn」），`−0` 源的开方结果符号被清 0、不置标志（与 hardfloat `squareRoot(−0) = −0` 是唯一有意的值差异）。
- **解码**（`WumingDecoder`）：`orrr` 的 `ftdiv/ftrem/fodiv/forem`、`orri` 的 `ftroot/foroot`（`immu6` = n，**仅 n = 2**，其他 ⇒ ILLI）；六条都禁止 `rf0` 作目的（ILLI）。
- **核**（`WumingCore`）：新增第 14 个状态 `sFpSlow`；`EXEC` 一拍发 `start`、`sFpSlow` 等 `done`，`done` 那一拍写回 `rf` 并把 5 位标志送 `rf.io.fflags`（`nv`/`dz`/`of`/`uf`/`nx` 都由此族在指令级到达）。
- **周期（trace 实测）**：fo 的 `fodiv`/`foroot` **56 拍** = `sigWidth + 3`，与操作数无关（4 组除法 + 3 组开方逐例相同；ft 为 27）；`forem` = `sigWidth + (ea − eb) + 1` 拍（`ea − eb` = 1/10/100/1000 时实测 55/64/154/1054；余数提前为 0 时早退，但那是精确整除路径）。单元台自测的 tick 数同量级（div ft 26 / fo 55、rem 最长 1866）。
- **验证**：`fp_unit/` 把 div/sqrt 的三方对照（本实现 / hardfloat `DivSqrtRecFN_small` / `idl_fp` 精确 oracle）跑满（值 + 标志），`forem` 只有 oracle（hardfloat 无 remainder 模块）；`fp_sweep.py` 增 `div_ft/div_fo/sqrt_ft/sqrt_fo/rem_ft/rem_fo/divrem_special` 七组（均入 QEMU 三方对照）+ `divrem_nan` 组（模型only）+ 10 条合法性镜像；`tdd/inst/fp/divrem.yaml` 32 例（26 语义 + 6 ILLI）在本核与 QEMU 上逐字节一致（sNaN payload 一例模型only）。

## `fo2ft` 溢出按舍入方向

- **条款**（`sdd/spec/SimRISC-07「合法性」` = IEEE 754-2019「overflow」）：溢出 = **以无限指数范围**按所选方向舍入后的幅值大于 `ft_max = (2 − 2^−23) × 2^127`；结果形态由方向决定 —— RNE/RNA、正向 RUP、负向 RDN ⇒ `±Inf`，其余三格（RTZ 双向、正向 RDN、负向 RUP）⇒ `±ft_max`；两种情况都置 `OF|NX`。**因此「结果变成 Inf」与「溢出」不等价**：轻微溢出（`ft_max` 之上、`2^128` 中点之下）在把幅值舍下来的方向上只置 `NX`、不置 `OF`。
- **RTL**（`WumingF2F` → 舍入原语 `WumingRoundAnyRawFNToRecFN`）：`common_overflow = sRoundedExp >> (outExpWidth − 1) >= 3`（进位后的无界指数），`val pegMaxFiniteMagOut = overflow && !overflow_roundMagUp` 把方向决定落到「Inf 还是最大有限幅值」；旧的 `forceInfOnOverflow` 覆写已删除。
- **模型**（`idl/tools/idl_fp.py`）：`round_dyadic`/`_round_mag` 就是该条款的唯一实现，`f2f_exact` 不再有「恒 ±Inf」覆写参数。
- **向量**：单元台 `f2f fo2ft ovf` 40 例 = 8 形状（最大 double / 中点上方 1 ulp / 中点 tie / 恰为 `ft_max`，各双符号）× 5 档，期望值是从条款**逐格抄写**的常量表（不取自 oracle），与 RTL、hardfloat 三方对照；核上 `fp_sweep.py` 的 `cvt_ff_ovf` 38 例（severe 10 + mild 10 + 中点 10 + 动态 `0x20` 四码双向 8）逐例比 `rd` 与 `rf0`。
- **验证**：`make_patch chipyard` 从源树重导补丁（仓库补丁曾落后于源码，`ISS-405`）；`make check-patch-tree` / `check-source-state` / `apply-series` 幂等、L2 全绿。

## 融合乘加溢出按舍入方向

- **条款**（`sdd/spec/SimRISC-07「融合乘加（fusedMultiplyAdd）」` = IEEE 754-2019「overflow」）：溢出 = 以**无限指数范围**按 `rf0[33:32]` 所选方向舍入后的**精确和**幅值大于该格式最大有限值（`ft_max = (2 − 2^−23) × 2^127`、`fo_max = (2 − 2^−52) × 2^1023`）。形态由「精确和的符号 × 方向」共同决定 —— RNE、正向 RUP、负向 RDN ⇒ `±Inf`；RTZ 双向、正向 RDN、负向 RUP ⇒ `±max`；两种情况都置 `OF|NX`。轻微溢出（方向把幅值舍回 `max`）**不是溢出**，给 `±max` 且**只置 `NX`**；RNE 分界为 `max + ulp/2`（ft `2^103`、fo `2^970`）。融加族无 RNA 档。
- **RTL**（`WumingMulAddRecFN` → 舍入原语 `WumingRoundAnyRawFNToRecFN`）：精确积与加数在同一 `2*sigWidth+guard` 位窗口内求和后**一次**舍入，溢出由原语的 `common_overflow = sRoundedExp >> (outExpWidth − 1) >= 3`（进位后）与 `pegMaxFiniteMagOut = overflow && !overflow_roundMagUp` 决定 —— **RTL 不另设 Inf 覆写**（`fo2ft` 那套 `forceInfOnOverflow` 从未出现在本族），因此**无需改行为**；实测 96 格（两格式 × 12 形状 × 双符号 × 四档）与条款逐格一致。模块注释已写明该条款并禁止再加 Inf 覆写（防回退）。
- **模型**（`idl/tools/idl_fp.py`）：`fma_exact` 走 `round_dyadic`/`_round_mag` 的同一套方向规则（无「恒 ±Inf」分支），`fma_exact` 文档注明轻微溢出只置 `NX`。
- **向量**：单元台新增 `fma ovf` 96 例 = 12 形状（最大乘 2 的严重溢出、`max` 上方 1/4 ulp 的轻微溢出、RNE 中点上下、恰为 `max`、精确 `2^128`/`2^1024`；各双符号）× 四档，期望值从条款**逐格抄写**成常量表（不取自 oracle），与 RTL、hardfloat、`idl_fp` 四方对照；核上 `fp_sweep.py` 的 `arith_fma_ft`/`arith_fma_fo` 各增 12 个溢出三元组（同形状、四档 × 双符号），逐例比 `rd` 与 `rf0`（各 92 例）。
- **验证**：单元台 `fma ovf` table/hf-value/hf-flag/oracle 四差 0；核上 `arith_fma_ft`/`arith_fma_fo` 逐字节一致；注入「溢出恒 ±Inf」与「轻微溢出也置 `OF`」两路 ⇒ 对应格红、模型注入 ⇒ oracle 红。

## 结果 NaN 统一 canonical 与 `rootn(±0,2)=+0`

- **条款**（`sdd/spec/SimRISC-07「合法性」` /「S1D1」，用户裁定 R1/R2）：凡结果应为 quiet NaN 的情形一律 **canonical quiet NaN** —— 符号位 0、payload 全零（ft `0x7FC0_0000`、fo `0x7FF8_0000_0000_0000`）；`rootn(±0, 2)` 收严为 IEEE **`+0`**（`sdd/spec/SimRISC-07` 的 NOTE 明确它与 `squareRoot(−0) = −0` 不同）。IEEE 的 payload 传播只是 *should*、不规定结果符号 ⇒ canonical 是允许的实现选择，不是偏离。
- **RTL**（`WumingFP.scala`）：舍入原语 `WumingRoundAnyRawFNToRecFN` 的 NaN 尾数只置 quiet 位（删掉 payload 计算）；`WumingAddRecFN`/`WumingMulRecFN`/`WumingRemRecFN`/`WumingDivSqrtRecFN` 不再向原语注入首 NaN 的 payload（`nanSrc`/`nanSig`/`nanSigZ` 全删）；`WumingDivSqrtRecFN` 的 root 零结果 `sign = rawA.sign && !rawA.isZero`。**不适用**（保持原状）：`ft2ft`/`fo2fo` 复制、min/max 单 NaN 返回数。比较的 signaling 形式也是 canonical quiet NaN（`sdd/spec/SimRISC-07「浮点比较指令」`）。
- **模型**（`idl/tools/idl_fp.py`）：`round_bits` 的 `nan_fract = quiet_bit`、`round_exact` 的 NaN 分支取 `_canon_qnan`、`add/mul/div/rem/sqrt_exact` 的 qNaN 分支取 canonical、`sqrt_exact` 的零分支返回 `+0`；自检 `selfcheck` 增「NaN 编码就是 canonical」的位级断言。
- **验证**：单元台新增 `spec points` 20 例（期望值**逐条从条款抄写**、不取自 oracle）：root ±0（四档方向）、root(负数) ⇒ canonical + `NV`、`ftadd(0x7FC1_2345,1.0)=0x7FC0_0000`、fo 侧带 payload 且负号 qNaN 的 `foadd`、`fo2ft(0xFFF8_0000_0000_0123)=0x7FC0_0000`、`ft2fo(qNaN payload)`、`foscmp(qNaN,1.0)=canonical`+`NV`（此前为 sNaN）、`foqcmp` 无序 canonical、min 单 NaN 返回数/双 NaN canonical；核上 `fp_sweep.py` 新增 `cvt_nan` 组 18 例并扩 `arith_nan`（ft+负号 qNaN）与 `divrem_nan`（root ±0 四档 × 双格式 × 双符号、qNaN payload 各类）。

## 边界
- **保留** rocket-chip 库（Diplomacy / TileLink / `BaseTile`）与 chipyard 仿真设施（Verilator harness / BootROM / 内存模型 / `loadmem`）。
- **抛开** Rocket 核与 RISC-V 语义（CSR / misa / PMP / MMU / TLB / 异常码）；`WumingCoreParams` 不继承 `CoreParams`。

## 校验

```
make apply-series
make check-source-state
make check-patch-tree
```

- **sim 重建（后台任务）**：`nohup … &` 起的构建会随工具壳层退出被回收——日志停在
  `[info] done compiling`、进程已无 ⇒ 须用 harness 的后台任务/受管 shell 起构建；
  构建环境（chipyard `.conda-env` 的 `PATH`/`RISCV`、`cp -p` 还原后 `touch`）见下文
  各「sim 重建」条目。

## FP 取整 / 缩放 / 符号

- **单元**（`WumingFP.scala`）：`WumingFpRound`（`roundToIntegral`，`sdd/spec/SimRISC-07「取整（roundToIntegral）」` / IEEE 754-2019「一般运算」）与 `WumingFpScale`（`scaleB`，`「S2D1」` / IEEE 754-2019「推荐运算」），由 `WumingFpMisc` 按 `op`+`isFo` 选出，单拍完成。
- **取整**：值 `sig * 2^qExp`；`qExp >= 0`（对 p 位有效数即 `|x| >= 2^p`）原样返回，否则用 `WumingFPAlu.place` 把 `2|x|` 截到整数刻度，得整数部分 + round 位 + sticky 位，按六档方向决定是否加一，再把整数精确编码回原格式（`±0` 保留输入符号）。`immu6` 是六档 one-hot（`0x01` RNE / `0x02` RNA / `0x04` RTZ / `0x08` RUP / `0x10` RDN / `0x20` 读 `rf0[33:32]`），只有 `0x20` 且结果 ≠ 输入才置 `NX`；NaN 一律 canonical qNaN（sNaN 另置 `NV`）；不置 `OF`/`UF`/`DZ`。
- **缩放**：只把 recoded 指数加上 `rd` 组的有符号 64 位整数 `n`（饱和到远超出可表示范围的两端，故不会改变结果），有效数与其余字段原样交给**同一个**舍入原语 `WumingRoundAnyRawFNToRecFN` ⇒ 全程只舍入一次（这正是 `scaleB` 与「乘一个 2 的幂」的区别：后者在 `2^n` 不可表示时会二次舍入）。`OF`/`UF`/`NX` 是原语的 IEEE 判据；`rd0` 读作零 ⇒ 指数 0；sNaN 置 `NV`（结果 payload 归一，softfloat/QEMU 保留 quieted payload，属已声明差异）。
- **符号**：`ftsgnj/j`、`fosgnj/j` 沿用 ALU 位操作路径（`WumingRecFN.signInject`），纯位操作、**不置任何标志**（含 sNaN 输入），`tdd/inst/fp/sign.yaml` 逐例用 `rf2rd rd6, rf0` 断言 `rf0` 不动。
- **验证**：单元台 op 47–50（`rnd` 对精确 oracle 且断言静态档不受 `rf0[33:32]` 影响；`sclb` 在 `2^n` 可表示范围内对 hardfloat `MulRecFN` 值/标志全等，全程对 oracle）；核上 sweep（`fp_sweep.py` 的 `rnd_*` / `sclb_*` / `sign_flags`）与同镜像 QEMU 逐字节一致；`tdd/inst/fp/roundint.yaml`、`sign.yaml` 经 `make check-inst` 门控（QEMU）。

## 单精写入宽度

- **条款**（`sdd/spec/SimRISC-01「存取RF寄存器」` 注、`sdd/spec/SimRISC-07「异常与标志」`「单精（ft）结果的写入宽度」、`contract-fp「全局环境（FCSR 与寄存器模型）」`；用户裁定）：**凡以 ft 寄存器为目的的指令只写低 32 位、`[63:32]` 保持原值**（不符号扩展、不零填）——`ld.t`/`ldm.t`、算术/取余/开方/取整/缩放/最小最大/转换到 ft、符号注入以及 **`ft2ft`** 复制；**不适用**：`fo2fo`、跨组复制 `rd2rf`/`rf2rd`、`ld.o`/`ldm.o`（64 位二进制搬移）。写 `rf0` 时低 32 位里只有 `[4:0]` 在可写域 ⇒ `[33:32]`（舍入模式）、`[31:22]`（只读 qNaN）与 `[21:5]`（SBZ）全部保持原值。
- **实现**：`WumingRegFile` 的 w0 写口新增 `w0Ft`：`sf(idx) := Cat(sf(idx)(63,32), data(31,0))`；`rf0` 侧 `WumingFcsr` 新 `writeFlagsOnly` 只更新 `[4:0]`（舍入模式不动）。`WumingDecoder` 逐族置 `w0Ft`：`ld.t`/`ldm.t`（RF 寄存器组的 tetra 装载，且 `memSigned` 改 false ⇒ 不再符号扩展）、`fpArith`/`fpFma`/`fpSlow`/`fpRoundInt`/`fpScaleB`/`signInject`/`cvtI2F` 的 ft 变体、`cvtF2F` 的 `fo2ft`、`fpCopy(false)`（`ft2ft`）；`fo2fo` 走 `fpCopy(true)` 保持 64 位。`ft2fo`（fo 结果）、`rd2rf`/`rf2rd`、`ld.o`/`ldm.o` 不置该位。
- **验证**（`fp_sweep.py` 新增 `ftwidth` 组 29 例，期望值按条款手写、每例先把目的高半填非零图案）：`ld.t rf0 ← 0xFFFF_FFFF ⇒ 0x7FF8_0000_7FC0_001F`；`ld.t rf5 ← 0xFFFF_FFFF/0x7FFF_FFFF/0` 高半保持；`ldm.t {rf0:rf1}`；`ftadd/ftsub/ftmul/ftfma/ftdiv/ftrem/ftroot/ftrnd/ftsclb/ftmin/ftmax/it2ft/ut2ft/io2ft/fo2ft/ftsgnj/ftsgnn` 各一例；`ft2ft` 单例与三元素块复制；反向对照 `ld.o`/`ldm.o`/`fo2fo`/`rd2rf`/`rf2rd` 仍 64 位。旧实现的同一镜像 24/29 例红（5 个反向对照绿），新实现 29/29 逐字节；四册 `tdd/inst` 与 `fp_unit` 全绿。

## cfx 独立为 `dadao-gewu` generator

- **形态**（`ADR-0053 D1/D2`）：cfx（机器级控制面：寄存器堆 + 判权 + 异常帧 + 向量 + `escape`/`power`/`hmon`）不再内联在 `WumingCore.scala`（原 152 行 cfx 相关代码、9 组寄存器），改为 in-tree generator `generators/dadao-gewu/`（sbt 项目名 `gewu`、包 `gewu`、`src/main/scala/gewu/GewuFile.scala` 含 `GewuFileIO` + `GewuFile extends Module`），根 `build.sbt` 三处接线：`lazy val gewu = freshProject("gewu", …).dependsOn(rocketchip)`、`baseProjects` 加入 `gewu`、`wuming` 改为 `.dependsOn(rocketchip, gewu)`。**依赖单向**：`generators/dadao-gewu/` 内 `wuming` 出现 0 次（静态 grep），后续核只需 `dependsOn(gewu)` 并接端口。
- **IO 契约**（`D3`，`GewuFileIO` 19 个字段）：cfx 读/写（`cfxha`/`cg`/`rc` 地址、`wdata`/`wEn`、`rdata`、`readOk`/`writeOk`）、异常入口（`excp.cause`/`causeIp`/`info`）、`escape`（`ha`/`off` → `escapeOk`）、重定向请求（`redirect.valid`/`target`/`cause`/`causeIp`/`info`/`isEscape`）、以及核侧要用的状态输出（`monitorHa`/`vector`/`frameValid`/`causeId`/`causeIp`/`causeInfo`/`prevMode`/`runMode`/`intrMask`）。输入**只接架构级事件**（「这条 cfx 写提交」「进入这条异常」「这条 `escape` 返回」），不接流水内部信号。
- **重定向归核**（`D4`）：`Gewu` 只出 `redirectReq`/`redirectTarget`，`ip`/flush 仍由 `WumingCore` 驱动；异常入口的落点是 `Gewu` 的 `vector` 寄存器输出（`enterHmon` 用 `ip := gewu.io.vector`），`escape` 提交走 `finish(gewu.io.redirect.target)`。两者不共用同一个 mux 选择信号：若入口落点也走「按 `escapeOk` 选目标」的 `redirect.target`，`escape` 目标 IALIGN 失败时同一拍会跳错地址并让 `finish` 的取值与 `excp` 事件形成组合环。
- **参数化**（`D5`）：新增 `GewuParams`（cfx 描述序列、帧归属 `monitor`、`dataBits`/`modeBits`/`sourceMaskBits`、`runModeReset`/`hypvMode`/`switchModeValue`），由 `WumingGewuParams` 从地址图注入；`gewu` 源码内**无**机器常量（无 `Seq.fill(`、无 mask 字面量、无 `cfx_hmon`/`cfx_power`/地址基址）。实现集与帧数即 `cfx` 序列长度。
- **术语**（`D6`）：模块/文件 `Gewu`，**寄存器名保持 `cfx_*`**（`sdd/spec/Kaiwu「cfx 与权限」`、`ADR-0046`）；`GewuFile.scala` 文件头写明「Gewu ≡ cfx 寄存器堆（类比 Rocket `CSRFile`）」；`sdd/spec/` 不改名。**范围**（`D7`）：`WumingDecoder.scala` 的 cfx 指令类解码（35 行 / 42 处 `cfx`）留在核内，作为 `Gewu` 的输入信号。
- **sim**：新 md5 `bd5e75b3a64044b4cb69d20c298f080d`（`make verilog CONFIG=WumingTinyConfig -j32` + `make CONFIG=WumingTinyConfig -j32`，`JOBS=32`，两次独立重建字节相同；旧基线 `4e072a71…` 作废）。
- **验证**：改前/改后两版二进制跑同一批 **37** 个镜像（首轮 5 个 id / 29 镜像，补入 `cfx2rd_crrr_cfx` 后为 6 个 id / 37 镜像：`trap_ciii_cfx`/`escape_ciii_cfx`/`cfx2rc_crrr_cfx`/`cfx2rd_crrr_cfx`/`fodiv_orrr_rf`/`add.so_rrrr_rd`，链例 + 故障例）⇒ `semi.out` 逐字节、退出码、每一条 `cycle=` 值 **全部相同**；注入 5 路（`cfxVector` 写回 +4、`escape` 去掉当前-cfx 判据、`GewuParams` 帧归属/运行模式复位值、`redirectTarget` 接 0）均为真实重编后观测到的红，`cp`+md5 还原并重建后逐字节回绿；`escape` 的「帧有效」判据在本 profile 不可观测（帧无清零路径，`tdd/inst/11-cfx/escape_ciii_cfx.S` 自记 GAP ③）。

## 寄存器复制 `rf2rf` 取代 `ft2ft`/`fo2fo`

- **条款**（`sdd/spec/SimRISC-02「寄存器组之间块赋值」` + `sdd/data/opcodes.yaml::rf2rf_orri_rf`）：`rf2rf {rfHB:rfHB+immu6-1}, {rfHC:rfHC+immu6-1}` 是 `orri`/`rf`、`opc = 0x40`（OPC-octa）、`ha = 111-100`；**整 64 位逐位复制**（不换算、不舍入、不置标志），源 `rf0` 读出完整 64 位。ILLI（**在处理任何元素之前判定**、目的寄存器未被修改）：`immu6 = 0`（`mreg_zero`）、目的或源 `起始 + immu6 > 64`（`mreg_range_overflow`）、源/目的**任何**交集含完全重合（`mreg_range_overlap`）、**目的范围含 `rf0`**（`dst_rf0`）。同组复制 ⇒ 最多 31 个元素。
- **实现**：`WumingDecoder.blockCopy` 增 `forbidRf0Dst` 参数 —— 目的窗口自 `hb` 升序 ⇒ 含 `rf0` 当且仅当 `hb == 0`，故该规则就是对 `hb === 0` 的 ILLI；`0x40/0x3C` 用 `blockCopy(WumingBank.RF, WumingBank.RF, forbidRf0Dst = true)`。`rd2rf`/`rf2rd` 不变（`rf0` 可作目的，写入走 FCSR 掩码）。执行沿用 `sCopy`：每拍读源（r0 口）写目的（w0 口），`w0Ft` 不置 ⇒ `sf(idx) := data` 整 64 位落盘，六类非法在 `EXEC` 的 `execFault`（`d.ill`）里先于 `sCopy` 生效 ⇒ 精确、不部分生效。
- **删两条旧译码**：`0x44/0x02`（`ft2ft`）与 `0x44/0x0A`（`fo2fo`）回到空置槽位 ⇒ **UNDI（`0xF9`）**，与 QEMU（`insn.decode` 空白单元格 ⇒ UNDI）和 gem5（`FaultUNDI`）同口径；子表位图同步为 `octaRows[7] = 0x7F`（本行 7 格已定义，`0x40/0x3F` 仍空置）、`rfRows = 0x4B, 0x4B, 0x7F, …`（前两行去掉 000-010 / 001-010）。
- **sim**：新 md5 `4e072a711afdca8a36788f9a9958e896`（`make verilog CONFIG=WumingTinyConfig` 67 s + Verilator 增量重编 44 s，`JOBS=32`，旧基线 `079ae015…` 作废）。
- **验证**：`tdd/inst/02-reg-copy/rf2rf_orri_rf.S` 三平台 7/7 镜像（链例 11 点 / 88 B 三方 rc=0 且字节流逐字节相同；6 个故障例三方 rc=`0xF8`）；chipyard 侧 n=3 探针（三元素逐位 + 源不变）三方 48 B 全等；退役编码探针 `0x44080000`/`0x44280000` 三方 rc=`0xF9`；注入 3 路（放行目的 `rf0` ⇒ 点 12 红；重叠放宽为「仅完全重合」⇒ 点 16 红；`0x02` 单元重新译码 ⇒ 退役编码探针红）均真实重编后观测、`cp`+md5 还原后回绿。

## 测试机整机名 `Kaiwu`

- **补丁**：13 份随全仓改名机械替换（`Kaiwu`/`Kaiwu-Tiny`/`Kaiwu-Vast`、`sdd/spec/Kaiwu §…` 注记；`DadaoConfigs.scala` 的两处 SRAM 名 `kaiwu-tiny-sram`/`kaiwu-tiny-hmon-sram`）——**语义、几何、编码零改动**；`dadao-wuming`/`dadao-gewu` generator 名与类名不变。
- **sim 重建（必须）**：SRAM 名进 elaboration ⇒ 生成物变了，旧二进制不对应当前补丁态。`make verilog CONFIG=WumingTinyConfig -j32` + `make CONFIG=WumingTinyConfig -j32` ⇒ 新 md5 **`71574df4dbd0033b6c0a7b133239b95a`**（旧 `bd5e75b3…` 作废）。
- **构建环境坑**：必须在 chipyard 自带 conda 环境里构建（`PATH` 前置 conda `bin`、`RISCV=<conda>/riscv-tools`）——系统 JDK 21 下 sbt 1.8.2 报 `bad constant pool index`、`RISCV` 未设时生成物含 `-I/include` 且缺 `fesvr/*.h`。
- **验证**：`trap_ciii_cfx`/`escape_ciii_cfx` 2 个 id / 16 个镜像（链例 + 故障例）chipyard ↔ QEMU **逐字节相同**（`semi.out` + 退出码），新 sim 语义与改前一致。

## `excp_cause_id` 子原因 wyde

- **编码**（`ADR-0056` D1–D4，`contract-see` = `DADAO-12「cg5 - 退出异常现场寄存器」`）：`[15:0]` 大类 one-hot、`[31:16]` 留给未来大类的保留段、子原因放进**该 cause 独占的 16 位 wyde** —— `CFXPERM` → wyde2 `[47:32]`（低字节 8 位权限类，`[47:40]` 保留）、`CFXMEM` → wyde3 `[63:48]`（低字节 8 位缺失类、`[56] ADWBFAIL`、`[57] NONPTW`、`[63:58]` 保留）。wyde 归属互斥：另一 wyde 与非 `CFXMEM`/`CFXPERM` 的 cause 的两个 wyde **必须全 0**。
- **单一真源 = `gewu` 生成器**：`GewuCauseId` 持有 18 位表（wyde2 8 + wyde3 10，含 `encode`（按 cause 选 wyde）与 `wellFormed`（结构判据））。核只传 **wyde-local 位号**，因此子原因**不可能被手放到错的 wyde**；`WumingCore.CFXMEM_BIT`/`CFXPERM_BIT` 也引用该表，不再各写一份字面量。
- **写帧点校验（具名失败）**：`GewuFile` 是 `cg5 rc2` 的唯一写点；`excp.valid` 那拍调 `wellFormed`，违规由 `chisel3.assert` 具名致命（RTL 为 `$error("Assertion failed: GewuFile: malformed excp_cause_id 0x…")` + `$fatal`，仿真 rc=255）。漏填子原因、子原因放错 wyde、wyde 内两位、保留位被占都会**当场停仿真**，不会静默写进帧。
- **本 profile 的可达面**：`WumingTinyConfig` 无 MMU/TLB/PTBR（`WumingParams` 无 PTW 字段、核无 `cfx_ptw` 访问）⇒ `ptw_enable = 0` 恒成立 ⇒ **每一处 `CFXMEM` 都是 `[57] NONPTW`**（`enterHmonMem` 的默认，8 个判定点：取指窗口两处、`call` spill 目标、`ret` refill 目标、`lr`/`sc`、`ld`/`ldm` 预检、中途 `denied`/`corrupt`）。页表缺失 8 类与 `[56] ADWBFAIL` 在此 profile **结构性不可达**，也不发 `CFXPERM`（无来源掩码判权）⇒ 这些位需等 TLB 实现另立任务；表与校验器已就位，届时只需在判定点传对应位号。
- **`cause_info` 语义不变（D4）**：`CFXMEM` 恒为地址（中途失败用**该 beat 的地址**`memBeat`；`beatOf` 已按 8 B 对齐），`MALIGN` 为访存地址，`IALIGN` 为非法 IP，其余大类保持各自的指令编码语义。
- **sim 重建**：`make verilog CONFIG=WumingTinyConfig -j32` + `make CONFIG=WumingTinyConfig -j32`（`JOBS=32`，约 5 min）⇒ 交付二进制 md5 **`2fb79602f30916c363ecff17eb3c33c8`**（旧 `71574df4…` 作废）。**注意**：同一源码的 `make clean-sim` + 重建可产出不同字节（本次观测到 `e7234109…` 与 `2fb79602…`，同 RTL、同链接库、**行为逐字节相同**）⇒ `sim md5` 只作记录，身份判据取**行为**（`ISS-453`）。
- **验证载体**：`hdl/tools/chipyard/excp/causeid.S`（8 类异常各一例：数据/取指 `CFXMEM`、`ILLI`、`UNDI`、`MALIGN`、`CFXREG`、`CFXTRAP`、`IALIGN`；用 `aip.si` 现场写固件 hmon 的返回槽 `+0xF8`，回落点读 `+0xE0`/`+0xF0` 各记 8 B）+ `check_causeid.py`（**现场从合约解析位号**并与 `spec` 逐位互校；断言全 64 位相等、`[31:16]` 保留、非 `CFXMEM` 两 wyde 全 0、`cause_info` 恒为地址）。同一 ELF 在 chipyard / QEMU / gem5 上 **128 B 字节流逐字节相同**（`CFXMEM` ⇒ `0x0200000000000002`）。
- **既有工具的已知问题**：`hdl/tools/chipyard/excp/app.S` 在**改前基线**就失败（`rc=69`）：它按旧固件「`escape` 恒回 `trap+4`」写，而现行固件从 hmon `+0xF8` 取返回地址、`app.S` 从不写该槽 ⇒ 第一个异常就跳回 BootROM 并重启程序；另有 `cg3 rc0–rc3` 在 `GewuFile` 里被并成一份 mask（`DADAO-12「cg0 - user mode 寄存器」` 是四个独立 mask）导致读回互相污染。两处均与本次清理无关，待各自任务修。

## `escape` 恢复 `inner_cfx_code`

- **条款**（`sdd/spec/DADAO-12「cg5 - 退出异常现场寄存器」` + `「异常进入流程」` 步骤 5–6 + `「异常退出流程」` 步骤 0–2）：`cg5 rc1` = `cfx_⟨cfxname⟩_excp_prev_cfx_code`（RW，初值 0）；异常进入时**在改写 `inner_cfx_code` 之前**保存它；`escape` 步骤 0 通过（`cfxha == inner_cfx_code` 且当前 cfx 的帧有效）后按步骤 2 恢复 `inner_cfx_code ← excp_prev_cfx_code`；`CFXESC`（帧/目标错误）**交给当前 cfx**，不属 monitor 路由。
- **核实结论 = 部分实现**（改动前）：`GewuFile.scala` 的 cg5 只有 `rc0`（`prevMode`，`isPrevMode` 判据），`cg5 rc1` 落到 CFXREG；**没有 `inner_cfx_code` 状态**——`escapeOk` 恒以 `io.monitorHa` 为"当前 cfx"、以 monitor 的帧为判据，`escape` 只从 `prevMode` 恢复运行模式；`enterHmon` 恒跳 monitor 的 `vector`（`CFXESC` 也交 monitor）。
- **实现**：`WumingParams`/`WumingGewuParams` 注入 `runCfxReset = cfx_power(63)`（复位地址是 `cfx_power_hypv_excp_vector`，`sdd/spec/Kaiwu「内存映射与复位」`）；`GewuFile` 新增 `curCfx`（6 位 `inner_cfx_code`）与 per-cfx `prevCfx`（64 位寄存器：软件写整 64 位、恢复时取 `[5:0]`；与 `prevMode` 同在异常帧里）；异常进入 `prevCfx(entryIdx) := curCfx` → `curCfx := entryHa`；`escapeOk = ha === curCfx && curImplemented && hasFrame(curCfx 的帧)`，恢复 `runMode ← prevMode(curIdx)`、`curCfx ← prevCfx(curIdx)`；帧视图（`frameValid`/`cause*`/`prev*`）改为**当前 cfx 的帧**（未实现的当前代码回退 monitor，只影响 trace）。
- **`CFXESC` 交当前 cfx**：`GewuFileIO.excp` 增 `toCurrent`，新增输出 `entryVector`（= 入口目标 cfx 的 `cg3 rc10`）；`WumingCore.enterHmon` 增 `toCurrent` 参数并用 `entryVector` 落点（`escape` 失败那条传 `toCurrent = true`）。hmon 固件（`power → hmon → 应用`）与"应用再 `escape cfx_hmon` 必判 CFXESC"两条路径因此都按 spec 落点。
- **同拍定序**：`escape` 提交那拍若返回地址 IALIGN，硬件在同一拍「先恢复、再进入」。`GewuFile` 在 `excp.valid && escapeOk` 时把帧写成**恢复后**的 `prevCfx/prevMode`（否则该帧会声称来自 handler，下一次 `escape` 把核留在 hmon）。QEMU 同序（先恢复再 raise）。
- **sim 重建**：先 `export PATH=<chipyard>/.conda-env/bin:$PATH` + `export RISCV=<chipyard>/.conda-env/riscv-tools`（**必须**，见上条构建环境坑；系统 `java` 是 21，sbt 1.8.2 会报 `bad constant pool index`），再 `make verilog CONFIG=WumingTinyConfig -j32` + `make CONFIG=WumingTinyConfig -j32`（`JOBS=32`）⇒ 交付二进制 md5 **`df16728eac30323445a4e3ee5b7eca95`**（在 `.conda-env` 下重建；旧 `9b6928e0…`/`eb5220f9…` 作废；`ISS-453`：md5 只作记录，身份判据取行为——重建后 `tdd/inst/11-cfx` 5/5 通过）。**坑**：`cp -p` 还原源文件会带回旧 mtime ⇒ chipyard 的 classpath 缓存按时间戳判定会**不重编**（生成物仍是注入版）；还原后必须 `touch` 再重建。
- **验证**：`hdl/tools/chipyard/excp/prevcfx.S` + `check_prevcfx.py`（判据现场从 `sdd/spec/DADAO-12` 解析 `CFXTRAP`/`CFXESC` 位号、从 `sdd/contracts/contract-see.md` 解析 Tiny 的 `cfx_power`/`cfx_hmon` 编号）——断言 `cg5 rc1` boot 值 = 63、RW 往返、hmon 帧 `escape` 回应用、应用再 `escape cfx_hmon` 判 `CFXESC`（cause_ip = 被拦 `escape` 的地址、到达次数 = 2）；同一 ELF 在 chipyard 与 QEMU 上 **48 B 逐字节相同**。`tdd/inst/11-cfx` 的 `cfx2rd`/`cfx2rc`/`trap`/`fence` 4 个载体 chipyard↔QEMU 逐字节相同；注入 2 路（不保存 `rc1`、不恢复 `curCfx`）为真实重编后的红，`cp`+md5+`touch` 还原后回绿。
- **既有差异**：`tdd/inst/11-cfx/escape_ciii_cfx.S` 链例 12 把 hmon SRAM `+0xC0/+0xC8` 当"未调用/到达计数"哨兵，而本 profile 的 TLRAM 上电不为 0（实测 `+0xC8` = 随机值、QEMU = 0）⇒ 该链例在 chipyard 上结构性红；把两个槽显式清零的同一副本在 chipyard/QEMU 上 **96 B 逐字节全绿**（即语义已对齐，差别只在 SRAM 上电口径）。`hdl/tools/chipyard/excp/causeid.S` 在宏层改造（故障链 + `__TEST_SECTIONS`）后**缺 `__TEST_SECTIONS` ⇒ 链接期 `undefined symbol: __fault_chain`**（与本次改动无关；该载体的 CFXREG 例已从 `cg5 rc1` 换成明写 reserved 的 `cg5 rc63`）。`trap cfx_power` 仍报 ILLI（`tdd/inst/11-cfx/trap_ciii_cfx.S` 已记 GAP），不在本件范围。

## Kaiwu-Vast ExtMem/SimDRAM

- **PA RAM = AXI4 `ExtMem`**（Rocket 同构）：`WithDadaoVastAddressMap` 设
  `ExtMem = Some(MemoryPortParams(MasterPortParams(base = 0, size = 1 GiB,
  beatBytes = MBUS.beatBytes, idBits = 4), nMemoryChannels = 1))`、`ExtTLMem = None`；
  `BankedScratchpadKey` 只剩 9 个核内 SRAM，`kaiwu-vast-pa-ram` 删除。
  `ChipyardSystem` 已有的 `CanHaveMasterAXI4MemPort` 生成 `TLToAXI4`，顶层端口为
  `DigitalTop.mem_axi4_0_*` / `ChipTop.axi4_mem_0_*`（64 位数据、30 位地址、4 位 ID；
  地址图 `0 - 0x4000_0000 ARWXC memory@0`）。`WumingVastParams.paRamBase/paRamSize`
  契约不变（`[0, 1 GiB)`）。`withPaRam = false`（FPGA 配置）仍取
  `ExtMem = None`，板级 MIG 由 FPGA 流程接入。
- **一致性根 = pass-through**：Vast 所有 profile 混入
  `WithDadaoIncoherentCoherence`（`TLNameNode` 直通，无 `InclusiveCache`/
  `TLCacheCork`、无 LLC 存储/控制设备）；核、PTW、pmem DMA、宿主装载器与
  semihosting 经同一个 tile 端口和 MBUS 汇聚到 `TLToAXI4`。单核与宿主 TSI
  只发 8 字节 `Get`/`PutPartial`，不 probe，DMA 一致性由软件 `clean`/
  `invalidate` 负责。
- **仿真后端**：`AbstractConfig` 的 `WithBlackBoxSimMem` 自动把 `SimDRAM` 绑到
  `AXI4MemPort`（`mems.conf` 1 GiB）。两个宿主装载器按地址域分工：
  - `+wuming_loadmem=<elf>` → tile 的 `WumingLoadMem`（smon/hmon mode SRAM 窗口；
    它优先于 `+loadmem=`，避免 stock fesvr 收到核内段）；
  - `+loadmem=<pa-elf>` / `+loadmem_pa=<pa-elf>` + `+loadmem_be` → fesvr/`SimDRAM`
    的 PA 装载（`+loadmem_pa` 是本件新增的 PA-only 入口，优先于 `+loadmem`）。
  `SimDRAM.cc` 的 loadmem memif 现在**越界即拒绝**（段不落在 `[mem_base, +size)` ⇒
  `[SimDRAM] ERROR: ... outside the memory window`、进程非零退出），不再做无界 `memcpy`。
  `+loadmem_be` 走 `hdl/fesvr` 的大端 libfesvr；不带 `_be` 时
  `load_elf` 以大端/little 不匹配失败（可达 FAIL）。
- **测试侧**：`chipyard_engine.run` 与所有 Vast RTL 直调脚本把 `+loadmem=` 换成
  `+wuming_loadmem=`（Tiny 不变）；`run_arch` 的 Vast 代表集（ptw/pmem/hmon/time/cache/hart）
  在 SimDRAM 后端 PASS；PA 页表/映射目标由 `WumingLoadMem` 经 TL 写入（与核同一个
  `TLToAXI4` 路径），或由 `+loadmem_pa` 交给 fesvr 预先装入。
- **Tiny 不变**：`WumingTinyConfig` 仍是 256 KiB SRAM + hmon SRAM、`ExtMem/ExtTLMem = None`、
  `+loadmem=`/`WumingLoadMem` 与旧命令行逐字节一致。

## Kaiwu-Vast 的两级页表走查

- **条款**（`DADAO-12「超页的地址转换」–「异常检查优先级」`/`「cfx_ptw - page table walker」`，`contract-tlb` TLB-12…TLB-24/TLB-31…TLB-37）：`L1 = VA[41:29]`、`L2 = VA[28:16]`、页内 `VA[15:0]`（**64 KiB 页**）；`SP = 1` 的 L1 条目是 **512 MiB 超页**并在 L1 结束走查（`SPF` 按 `VA[28:26]` 选 64 MiB 片段）；PTE **8 字节大端**；页表访问一律用 PA，且只许落在 PA RAM / BootROM。子原因按 spec 顺序 **缺页 → 小页缺失 → HSJU → R/W/X**，位号只从 `gewu.GewuCauseId` 取（`ADR-0056`，核里没有第二份表）。
- **形态**：新增 `WumingPtw.scala`（`WumingTile` 里每核一份，**只有 `useVM` 的机器实例化**）。走查器**借用核的数据端口**：核在 `sXlate` 里停住时数据口空闲，因此没有第三条 TileLink 客户端，也不需要地址图协商新端口。L1/L2 各一次 8 字节 `Get`；A/D 只用一次整拍 `Put`（原子 OR 后的 PTE）。
- **A/D（本地 + 回写）**：每个访问侧一个直通槽（I/D 各一），槽里保存整条叶子 PTE。填充时 `A_local = PTE.A`、`D_local = PTE.D`、挂起位清零（**填充不产生回写**）；访问（命中与触发填充同样）在 `A_local = 0` 时置本地 A 与挂起位，store 另置 D。挂起位只在 **clean / flush / 槽替换**时以原子 OR 回写内存，`invalid` 不回写；回写被总线拒绝 ⇒ `CFXMEM [56] ADWBFAIL`，`cause_info` = **PTE 物理地址**，条目与挂起位保留。`cfx_ptw_tlb_control` 的编码校验在核里（scope=`11` 或 `range`+`size=0` ⇒ `CFXREG`，`TLB-24`），`none` 无条件 no-op（`TLB-22`）；命令在写指令上同步完成（`TLB-37`）。
- **范围**：只做到「走查 + 一个直通槽」，**不是** 2×8 + 4 超页 I/D 表；每次访存仍是一次真实的两级走查（命中槽时省略）。Vast 上**不发射投机预取**（投机取指不应触发走查），逐拍需求取指。
- **地址图（Vast 物理半边）**：PA RAM `[0, 1 GiB)` 作为 **TileLink 从端口**挂在 MBUS（`BankedScratchpad`，`kaiwu-vast-pa-ram`）——**现行改为 AXI4 `ExtMem` + `SimDRAM`（见上节）**，本段只保留历史背景。为把 `[0, 1 GiB)` 腾出来，RISC-V 的 CLINT/PLIC、debug 模块、bus error device、UART、boot-addr 寄存器、PRCI/clock-gater、tile-reset 控制全部移出该窗口或按 profile 去掉（DADAO 核从不访问它们，只有自己的窗口能到总线）；Vast 所有 profile 现用 pass-through coherence（无系统 LLC）。**Tiny 的地址图一字未改**（同一份 `DadaoConfigs.scala` 里另立 `WithDadaoVastAddressMap`）。
- **装载器**：`+loadmem=` 的 PT_LOAD 落在**可装载窗口表**中的某一个窗口（Tiny 主 SRAM；Vast 的 smon/hmon mode SRAM）或 PA RAM，页表/映射目标因此能在核启动前由宿主装入；另有 `+wuming_loadmem=` 优先别名（给「`+loadmem` 同时会喂 stock SimDRAM」的机器用）。
- **验证**：`tdd/arch/ptw/ptw_walk.S`（+ `ptw_walk.lds`）把 L1/L2/超页/故障表放在 PA 的固定地址，`gen_ptw_walk_tables.py` 是**几何与期望 PTE 值的单一真源**，`check_ptw_walk.py` 现场从 `contract-see` / `ADR-0056` 解析位号并与 `sdd/spec/DADAO-12「cg5 - 退出异常现场寄存器」` 互校（`--self-test` 19 条可达 FAIL）。判据：31 条 8 字节记录逐位相等 + 同一 PTE 上**恰好两次** A/D 回写（clean 各一次，值 A=1/D=0 与 A=1/D=1）。实测（同一 ELF）：走查 `VA = PA + 2 TiB` 普通页、512 MiB 超页两片段、经翻译取指；故障 `DGPTRAP`/`DSPTRAP`/`DSPFTRAP`/`DGPFTRAP`、`NHPERM`/`NWPERM`/`NXPERM`、`CFXREG` 逐条与 spec 一致。**`ADWBFAIL` 机器级不可达**（本机 PA RAM 全可写，`contract-tlb「门控建议（13 条 tdd/arch 探针；本节只设计，不含实现）」` ⑦），由实现层注入覆盖：强制回写失败 ⇒ 报 `CFXMEM [56]` 且 `cause_info` = PTE PA；同一注入再加「静默丢弃」⇒ 判据红。
- **Tiny 零增益**：`WumingPtw` 只在 `useVM` 时实例化，Tiny 的 FIRRTL 里 `WumingPtw` 出现 **0** 次；首册 38 个镜像在改前/改后 Tiny 二进制上**逐字节相同**。

## Kaiwu-Vast 的 I/D TLB

- **口径**（用户裁定，`contract-tlb` TLB-01/TLB-02/TLB-38）：**只设一级 TLB、分 I/D**（I/D 分离是设计）；普通页 **2 组 × 8 路**（组号 = `VA[16]`，64 KiB 页号 LSB），无 sectored；超页 **4 条全相联**；两者都按 **LRU** 替换（无效条目优先）；**无特殊条目**（rocket 的 special entry 为 PMP，DADAO 无 PMP）。TLB 属 `cfx_ptw`、per-hart，核内实例、类可复用。
- **形态**：新增 `WumingTlb.scala`（`WumingTlb` 参数化模块），`WumingPtw` 里实例化两份（`instruction = true/false`）。**I 表完全没有 D 状态**：条目 bundle 只有本地 A，D 的 `dLocal`/`dPend` 只在数据侧实例创建（FIRRTL 里 I 模块 **0** 个 `dLocal`/`dPend` 寄存器，D 模块有）；FIRRTL 结构由证据脚本逐模块判定。查找是**组合**的（命中在 2 拍内答复，不读 PTE）。
- **A/D 与回写**：填充把 PTE 的 A/D 复制成本地值并清挂起位（填充不回写）；命中/触发填充的访问在 A（store 另加 D）为 0 时置本地位与挂起位；挂起位只在 clean/flush/替换时回写。回写是 **PTE 的读—改—写 OR**（先 `Get` 当前 PTE，OR 上挂起位再 `Put`）——I、D 两表可能对同一 PTE 各持挂起位，覆盖式写回会抹掉对方刚写入的位（探针用「I 置 A、D 置 A+D 后 clean ⇒ PTE A=1,D=1」抓这个）。回写失败 ⇒ `CFXMEM [56] ADWBFAIL`、`cause_info` = PTE PA、条目与挂起位保留。
- **`cfx_ptw_tlb_control` 双表**：spec 里只有一个 TLB（没有 I/D 选择位），因此命令**先扫 I 表、再扫 D 表**（各 20 条：16 普通 + 4 超页）；`clean` 回写后保留、`invalid` 不回写直接删、`flush` 回写后删（失败不删）；`asidAny = 0` 只碰 `G = 0` 且 ASID 匹配的条目；**条目级 + 遇错即停**（`TLB-37`）。
- **LRU 实现**：每组一条 age 列（0 = MRU），不变量 = 有效条目的 age 恰为 `0..(有效数-1)` 的一个排列；命中把该条置 0、更年轻的 +1；填充把新条置 0、其余有效条 +1（**不能沿用被替换条的旧 age**，否则首次若干次填充都留在 0、淘汰顺序丢失——实测第一版即此现象）；删除时把更老的 −1 以保持排列。淘汰 = 同组内 age 最大，若有无效条目则优先用它。
- **核数据口纪律**：`sFreq` 的需求取指现在要求「地址已定」——`atDemand = state===sFreq && (!memWindow(ip) || vx.fetchDone)`。此前 Vast 在**请求翻译的同一拍**就把**上一次的** `fetchPa` 发上总线：走查要十几拍，假请求的 D 早已回收，看不出来；TLB 命中只要 2 拍，假请求还在飞、真取指又用 source 0 ⇒ TileLink「A channel re-used a source ID」。Tiny 不受影响（`useVM = false` 时该条件恒真，FIRRTL 正文逐字节不变）。
- **零增益**：`WumingTlb`/`WumingPtw` 都只在 `useVM` 时实例化，Tiny 的 FIRRTL 里两者出现 **0** 次；首册 38 个镜像在改前/改后 Tiny 二进制上仍逐字节相同。
- **验证**：`tdd/arch/ptw/ptw_tlb.S`（+ `ptw_tlb.lds`）以 PA 固定地址放页表与数据，`gen_ptw_tlb_tables.py` 是几何、PTE 与数据 magic 的**单一真源**，`check_ptw_tlb.py` 比对 42 条 8 字节记录 + 日志（淘汰受害者序列、OR 回写次数与值、ADWBFAIL 帧结构；`--self-test` 21 条可达 FAIL）。覆盖：命中不重读 PTE（改内存 PTE 后仍读旧数据）、`invalid`+VA 后重步查、同 set 8 条共存 / 第 9 条淘汰 LRU、超页 4 条 + LRU（5 个超页交替 ⇒ 淘汰 S2 并重步查）、I 侧取指只置 A（clean 后 D 仍为 0）、I/D 双表 OR 合并（两次写回）、`invalid`/`clean`/`flush` × I/D 的 2×3 矩阵。注入：改全相联 / 去 I 侧 A 置位 / flush 只清 D 表，均判据红；ADWBFAIL 注入（D 侧命令回写不落地）⇒ 两次 `clean` 各报一次、PTE 停在 A=1/D=0、条目保留。

## Kaiwu-Vast 的 cfx0/cfx2 寄存器面（历史：0.8.1 布局前）

> 本节记录 0.8.1 布局前的寄存器面（旧 `cg4` 配置/计数、`cg6` scratch、`cg7` 空间、monitor `cg8 rc1`）；现行布局见「cfx 0.8.1 迁移」与 spec。

- **范围**：只做 cfx0（umon）/ cfx2（smon）的**寄存器面**；U/S 模式进入路由
  与异常进入主控制流见「运行模式进入路由」。
- **cfx 序列**：`WumingCfxHa` 新增 `umon = 0`、`smon = 2`；`WumingGewuParams` 只在
  `useVM`（Vast）时加入这两个 cfx（Tiny 不变）。cfx2 的空间块按
  `contract-see「cfx 与权限」` 落为 64 KiB SRAM（地址图新增 `0x0bff_0000_0000` 的
  `kaiwu-vast-smon-sram`；`WumingCore.inSpecWindow` 同步放行该窗口）。
- **公共面**：`GewuCfxParams` 新增 `commonRows`（仅 cfx0/cfx2 打开）——
  `cg0`–`cg2` 的模式行（rc0–4 四个独立同步 mask + intr mask、rc8
  `switch_run_mode`、rc10 `excp_vector`，写丢低 2 位）、`cg3 rc12`
  `hypv_cg_reg_deleg`（复位全 1、bit3 恒 1）、`cg4` 的 id/version/计数/
  `scratch_regs_num`、`cg5 rc5 pending`、`cg6` 四个暂存寄存器、`cg8 rc1
  global_cfx_intr_mask`；保留 rc 与写 RO ⇒ `CFXREG`。cfx3/63 仍走原寄存器子集，
  行为不变。
- **两轴权限**：`cg0`–`cg3` 的四个同步 mask 由「四个名字共用一个向量」改为
  **四个独立寄存器**（`DADAO-12「共有寄存器设计规范」`；`cfxreg` = rc2）。`cfx2rd`/`cfx2rc` 的
  `cfxreg` 轴**强制判定（`CFXPERM`）未启用**：chipyard 的 BootROM 链以
  `cfx_power` 运行测试体，规范复位掩码只允许 `cfx_hmon`（bit3），启用后
  cfx0/cfx2（以及既有 cfx4/cfx5）全部不可达；判定随进入链/环境准备落地。
- **验证**：`tdd/arch/umon/cfx02_regs.S` + `check_cfx02_regs.py`（47 条记录，
  期望现场取自 `sdd/spec/DADAO-12`「核内地址空间」/「cg0 - user mode 寄存器」/「cg2 - supv mode 寄存器」/「cg3 - hypv mode 寄存器」/「cg5 - 退出异常现场寄存器」–「cg7 - 核芯功能扩展配置与暂存寄存器」 与
  `contract-see「cfx 与权限」/「excp_cause_info 的覆盖范围（12 项同步 cause；PTW 细节在 cfx_ptw cg8 rc4）」`）；注入「Vast 去掉 cfx0」「Vast 去掉 cfx2」均判红，
  `cp`+md5 还原重建后回绿；Tiny `11-cfx`/`01-load-store` 与 cfx5 寄存器面/维护命令探针不回归。

## Kaiwu-Vast 的运行模式进入路由（历史：0.8.1 布局前）

> 本节为 0.8.1 布局前的历史记录（旧 monitor 异步掩码 `cg8 rc1`/`cg5 rc5` 待投位与旧向量字段）；现行口径见「cfx 0.8.1 迁移」与 spec。

- **范围**：补 `DADAO-12「异常进入流程」/「异常退出流程」` 的主控制流——同步异常 / 异步中断进入
  **异常前运行模式的 monitor**（U→cfx0 umon、J→cfx1（未实现 ⇒ 回退帧
  monitor）、S→cfx2 smon、H→cfx3 hmon）；第 6 步 `inner_run_mode` 取**目标
  cfx** 的 `<mode>_switch_run_mode`；第 7 步向量取 `<mode>_excp_vector`（common
  cfx 的 `cg0`–`cg3 rc10`，legacy cfx 仍 cg3）。`trap` 按目标 cfx 路由（reserved
  ⇒ ILLI、已分配未实现 ⇒ CFXREG、目标 `<mode>_cfxtrap` 拒绝 ⇒ `CFXPERM`、
  合法 ⇒ 目标 cfx 的 `CFXTRAP`）。
- **`switch_run_mode`**：common cfx 的 `cg0`–`cg2 rc8` 之外，`cg3 rc8`（hypv
  行）也变成真实寄存器（复位 3）；没有 common face 的 cfx 保持
  `switchModeValue` 常量。三模式环境用 `trap cfx_umon` + 写 `cg3 rc8` 从 hypv
  进入 U/S。
- **两轴判权**（承接 019 遗留①）：`cfx2rd`/`cfx2rc` 访问按**目标 cfx** 的
  `<mode>_cfxreg` 源掩码（位索引 = 源 cfx = `inner_cfx_code`）+ `cg3 rc12`
  `cg_reg_deleg`（S 行，位索引 = 目标 cg，无 self 豁免）判定；拒绝 ⇒
  `CFXPERM` + `[39] NCFXPERM`（`cause_info` = 指令地址）。`trap` 只查
  `<mode>_cfxtrap`。self 只绕 cfx 轴。**强制范围 = U/S 行**：固定 BootROM
  （`sdd/spec/Kaiwu「Kaiwu-Tiny 的 BootROM 布局与 hmon 装载契约」`）以 `cfx_power` 在 hypv 运行测试体、规范复位掩码只允许
  `cfx_hmon`，强制 hypv 会让既有探针整体不可达（`tdd/arch/expected-divergences.yaml`
  DIV-07；QEMU 的 BootROM 有 hmon 阶段故可全模式强制）。U/S 访问**无 `<mode>`
  行**的 cfx（3/4/5/63…）fail-closed ⇒ `CFXPERM`（DIV-09）。
- **异步 monitor-first**（`DADAO-12「异步中断进入与退出」` 步骤 3 /（四））：pending 记录在当前模式
  monitor 的 `cg5 rc5`；TIMER（`1<<10`，源 cfxha 15）先于 PMEM_DMA（`1<<8`，
  源 32）；两级源掩码（`<mode>_cfx_intr_mask` + `global_cfx_intr_mask`，按源
  cfxha）过滤，被屏蔽时保留 pending，放开后在指令边界投递；同一 monitor 的
  帧有效期间不嵌套（`frameLive` 按**入口模式 monitor** 置位，`escape` 清除）。
  投递在 `sFreq`/`sExec` 两处边界检查：`continueAt` 在快路径上会直接进
  `sExec`，只查 `sFreq` 会漏；投递拍用 `jumpFlush`（清队列后重取）并**关掉该
  拍的需求取指 A 通道**，否则重定向后的取指会与在飞请求复用 source 0
  （TileLink “A channel re-used a source ID”）。硬件源（cfx15/32）的 DIV-08 登记见
  `tdd/arch/expected-divergences.yaml`。
- **不回归**：Tiny（`modeEntry = false`）保持模式路由落地前的行为；`11-cfx` 5 镜像与
  `01-load-store` 38 镜像与此前基线逐字节相同；`cfx02_regs` 探针在 hypv 不强制的前提下
  继续全绿。
- **验证**：`tdd/arch/umon/mode_entry.S` + `mode_entry.lds` +
  `check_mode_entry.py`（一份 case，链接期 `--defsym TMODE=0/2/3` 出三个镜像；
  14/21/14 条签名槽，期望现场从 `sdd/spec/` + `contract-see` 派生；H/U/S
  三模式各跑一次）。注入 2 路（去掉模式路由 ⇒ U 异常进 hmon 的检出器 0xE2 红；
  忽略 `switch_run_mode` ⇒ U 体在 hypv 跑、走 0xE3 红），`cp`+md5 还原并强制
  重建后回绿。

## Kaiwu-Vast 的 cfx5 寄存器面

- **范围**：接 `cfx_cache`（cfx5）的**寄存器文件**（`contract-cache` CACHE-03…CACHE-18/27）
  与维护命令；命令经核的 `cfx5` 定序器下发到两侧 `GewuCache` 的 `maint` 端口。
- **寄存器**：`cg8 rc0 cache_exist`（RO，I/D 两位，Vast 读 `0b11`）、`rc8 cache_enable`
  （RW，复位 = exist、写按 exist 掩码）、`rc9 cache_ctrl`（WO，写即执行；
  `[15:14]` 选侧 / `[1:0]` 操作 / `[3:2]` 范围，判序与 no-op 按 CACHE-11…14，
  非法编码 ⇒ `writeOk=false` ⇒ `CFXREG`）、`rc10 cache_addr_start`（RW，只存
  `PA[55:0]`）、`rc11 cache_addr_size`（RW，整 64 位）。
- **归属**：寄存器状态在 `gewu`（`GewuCacheParams`）；`WumingParams` 只在 `useVM`
  的 Kaiwu-Vast 上把 cfx5 加入 cfx 序列，Tiny 保持 `cache = None` ⇒ 行未实现、
  `cfx2rd`/`cfx2rc` 报 `CFXREG`（CACHE-28）。`GewuFile.io.cache` 把 enable/
  addr_start/addr_size/命令脉冲交给核的 `cfx5` 定序器，再下发到两侧 `GewuCache`。
- **验证**：`tdd/arch/cache/cfx5_regs.S` + `check_cfx5_regs.py`（22 条记录，期望
  现场取自 `contract-cache`/`contract-see「excp_cause_info 的覆盖范围（12 项同步 cause；PTW 细节在 cfx_ptw cg8 rc4）」`/`sdd/data/opcodes.yaml`；`--self-test`
  对每条记录做可达 FAIL 证明）；注入「Vast 去掉 cfx5」/「addr_start 只存 42 位」
  均判据红，`cp`+md5 还原重建后回绿；Tiny 的 `11-cfx`（含 cfx5 ⇒ `CFXREG`）与
  `01-load-store` 改前/改后逐镜像字节相同。

## Kaiwu-Vast 的 cfx5 维护命令

- **范围**：把 `cache_ctrl`（`cg8 rc9`，写即执行）接到两侧 `GewuCache` 的
  `maint` 端口；**不改**填充/替换算法，**不改** cfx5 寄存器面的位域。
- **控制字**（`contract-cache`「控制字编码与判序」，`CACHE-09`…`CACHE-14`）：`[1:0]` 操作
  （none/clean/invalidate/flush）、`[3:2]` 范围（all/PA 单行/PA 区间/reserved）、
  `[15:14]` 选择（bit15 = I、bit14 = D）；非法编码仍由 `gewu` 的 `writeOk`
  拒绝 ⇒ `CFXREG`，核在 `sExec` 的 `cfxFault` 路径先走掉，命令不会产生。
- **执行**：核在 `sXlate` 里用一个子状态机（`kind = 4`）执行：消费 `gewu` 的
  写脉冲 → 按判序选侧（先 I 后 D，`CACHE-21`）→ 等 `cmdDone` → 下一条侧，
  全部完成才 `finish(ip+4)`（同步完成，`CACHE-24`）。`cache_enable` 对应位为 0
  的侧**不发出命令**（`CACHE-08`），I 侧 `clean` 是 no-op、根本不发（`CACHE-19`）。
  不新增核 FSM 状态（`Enum(16)` 不变 ⇒ Tiny 的 FSM 宽度不变）。
- **缓存侧**：`GewuCacheMaintCmd` 带 `scope`/`size`（`op` 语义不变）；
  `scope = 1` 按 set/tag 直接查一行；`scope = 0/2` **枚举全表**并按行的
  重建 PA 过滤（`all` 全收；区间按 `[addr, addr+size)` 相交，与 gem5 的
  tag-store 枚举同法，不随操作数大小扫地址空间）；`invalidate` 只丢不写回，
  `clean` 写回并保留，`flush` 写回后丢（`CACHE-19`/`CACHE-20`）。写回被总线
  拒绝时保留脏行并抬 `cmdError`/`cmdErrorAddr`，核报 `CFXMEM [56] ADWBFAIL`
  （本机全部可缓存内存都是可写 PA RAM，该路径不可达）。
- **维护丢弃不重排替换状态**：`dropLine` 只清 `valid`/`dirty`；被丢的 way 是下一次
  填充的首选（无效路优先），分配时再 `touch` 更新该组 TrueLRU 三角矩阵。替换策略
  由实现决定（`CACHE-05`），填充/淘汰路径的 LRU 语义未改。
- **不可缓存/MMIO**（`CACHE-22`）：只有翻译后的内存窗口 beat 进缓存，
  核内窗口（SRAM/hmon/BootROM）从不成行；命令按 PA 枚举现有行，落在
  这些 PA 上自然无效果、不报异常。
- **验证**：`tdd/arch/cache/cfx5_maint.S`（+ `gen_cfx5_maint_tables.py`
  单一真源、`check_cfx5_maint.py` 判据）。31 条记录 + 缓存日志时序；D 侧
  「是否写回」以**取指端口**为独立观测量（改代码行 → 命令 → `I|invalidate` →
  跳转执行到的立即数即内存内容），日志另断言 invalidate 无 `wb`、flush 后
  重新缺失、I|clean 不进 I 侧且 I 行仍在、`enable=0` 的命令未发出。注入
  「invalidate 先写回」与「I 侧不维护」各判红，`cp`+md5 还原并强制重建后回绿；
  Tiny 的 `11-cfx`/`01-load-store` 改前/改后逐镜像字节相同。

## Kaiwu-Vast 的 I-Cache

- **口径**（用户裁定）：I/D 各 **8 路 × 128 组 × 64 B = 64 KiB**（I 侧）；**只读、无 dirty、无写回、无写穿**（与 I-TLB 无 D 位同构）；**索引位在 64 KiB 页内**（line offset 6 + 组索引 7 = 13 < 16 ⇒ VIPT 无别名、每路 8 KiB）；缺失按 **8 个 64 位 beat** 填充；阻塞式（单未决缺失）。
- **类与参数**：`GewuCache`/`GewuCacheGeometry`（`dadao-gewu`；**类定义只有一处**，核内两处实例化参数不同），默认 `sets = 128, ways = 8, lineBytes = 64`（tagBits = 43，VIPT 索引 + 行偏移 13 < 16）。参数 `sets/ways/lineBytes/writeBack/withDirty/readOnly/label`；`readOnly = true` 在**展开期**去掉 dirty 位（tag bundle 里没有该字段）、淘汰回写、clean 回写和写穿 Put，A 通道只剩 `Get`；对只读实例发写请求会被显式拒绝（错误响应），不静默当成读。
- **接线**：`WumingCore` 在 `useVM` 时实例化（`GewuCacheGeometry(sets = 128, ways = 8, lineBytes = 64, writeBack = false, withDirty = false, readOnly = true, label = "icache")`），缓存的 TileLink 主端口取代核的取指端口（`io.imem`），核的需求取指变成缓存请求；**翻译后**的取指走缓存，核内窗口（SRAM/hmon/BootROM）的取指仍直连总线（与 D 侧同一路由口径）。Vast 上仍不发射投机预取，因此同时只有一个请求在飞。缓存实例的第二请求口（PTW）与 clean/invalidate 口接空。
- **日志**：两个实例的 `printf` 带 `label`（`GewuCache[icache]` / `GewuCache[dcache]`），判据按标签各取一侧——两个实例在同一份日志里可分辨，这是 I 侧"取指命中不访存"能被独立观测的前提。
- **零增益**：缓存只在 `useVM` 的机器实例化，Tiny 的 FIRRTL 里 `GewuCache` 出现 **0** 次；首册 38 个镜像在改前/改后 Tiny 二进制上仍逐字节相同。
- **验证**：`hdl/tools/chipyard/icache/vasticache.S`（+ `vasticache.lds`）在 PA 固定地址放十段**各 64 B = 一行**的代码块（A1..A8 同组 8 路、A9 同组第 9 行、C1 另一个组），`gen_vasticache_tables.py` 是几何/PTE/magic 的**单一真源**（`--check-geometry` 另核「A 行同组、C1 组 0、二者 6 位组相同」），`check_vasticache.py` 比对 12 条记录 + 日志事件（每条 4 B 指令一次 8 B 取指 ⇒ 每块每次访问 1 填充 + 15 命中、8 路共存无淘汰、A9 淘汰 A1、A1 重填淘汰 A2、C1 不淘汰 A 行、组索引 64/0、无写事件、核内 SRAM 行 0 事件；`--self-test` 14 条可达 FAIL、`--structure` 结构断言、`--structure-test` 判据自检）。**命中不访存**的独立证据 = 核自己的 `fetchresp latency=`：块首条（缺失）≥ 10 拍，命中访问与其余取指 ≤ 2 拍。
- **结构断言**：Vast FIRRTL 里两侧都是 RocketChip 形 SRAM 阵列：tag `UInt<43>[8][128]` `DescribedSRAM`、8 个按 beat 分 bank 的 `UInt<64>[8][128]` 数据 `DescribedSRAM`、`validBits : UInt<1024>`、`lruStates : UInt<28>[128]`（TrueLRU 三角矩阵，按组）；I 侧模块 **0** 个 `dirtyBits`、**0** 条写回路径（`wb` 打印/状态不生成），D 侧有 `dirtyBits` 与写回路径（对照，防恒真）；无 `tagStore`/`ages` 寄存器阵列。注入「I 侧改 `withDirty = true, writeBack = true`」或几何缩回 64 组 ⇒ 结构断言红（可达 FAIL）。

## Kaiwu-Vast 的 D-Cache

- **口径**（用户裁定）：I/D 各 **8 路 × 128 组 × 64 B = 64 KiB**（D 侧）；**索引位在 64 KiB 页内**（line offset 6 + 组索引 7 = 13 < 16 ⇒ VIPT 无别名、每路 8 KiB；tagBits = 43）；**写回 + 写分配**、每行一个 dirty 位；**PTW 的页表读走 D-Cache 端口**；阻塞式（单未决缺失）；Tiny 不实例化。
- **形态**：`GewuCache`（`GewuCache.scala`，`GewuCacheGeometry(sets=128, ways=8, lineBytes=64, writeBack/withDirty/readOnly, ...)`；I/D 共用同一参数化类，D 侧 `writeBack = true, withDirty = true`）。按 RocketChip 结构组织：tag 与 8 个数据 bank（每 bank 每组 8 路 × 64 bit）用 `DescribedSRAM` 同步读；valid/dirty 是每侧 `UInt<1024>` 位图，替换用 RocketChip `TrueLRU` 每组的 28-bit 三角矩阵（无效路优先）；无 ECC、无 AMO、无 coherence/probe。s0 接受请求并同拍发 SRAM 读，s1 比较 PA tag/选路并寄存响应（**命中 2 拍**），缺失按 8 个 64 位 beat **流式**写入对应 bank、末拍后写 tag/valid/LRU；写命中只改 beat 并置 dirty；写缺失先写分配（填充后合并）；脏行在**淘汰或 clean** 时整行写回；写操作先看 manager 是否支持 `PutPartialSafe`（只读目标如 BootROM ⇒ 错误返回、不静默进缓存）。
- **接线**：`WumingMemUnit` 拥有数据 TileLink 端口与 D-cache（`GewuCacheGeometry(sets = 128, ways = 8, lineBytes = 64, writeBack = true, withDirty = true, label = "dcache")`）；核只经 `req`/`resp` 访问，翻译后 beat 走缓存、核内窗口（SRAM/hmon/BootROM，`addr[47:42] ≠ 0`）直连总线。PTW 页表读与 A/D 读—改—写走 `ptw` 端口，核与 PTW 共享每条物理行的唯一缓存副本。
- **维护**：`GewuCacheMaint` 实现 `cfx5` 的 `clean`/`invalidate`/`flush` × `all`/单行/PA 区间，命令先入命令寄存器再查表/扫描，同步完成；`all`/区间按 `p.sets * p.ways`（128×8=1024）枚举全表并按行的重建 PA 过滤；维护丢弃不重排 TrueLRU 状态，无效路仍是下一次填充的首选。
- **验证**：`hdl/tools/chipyard/dcache/vastdcache.S`（+ `vastdcache.lds`）把页表、同组 8 行数据、代码页与 PTW 新旧目标放在 PA 固定地址；`gen_vastdcache_tables.py` 是几何/PTE/magic/组索引的**单一真源**（cause one-hot 从 `contract-see「excp_cause_info 的覆盖范围（12 项同步 cause；PTW 细节在 cfx_ptw cg8 rc4）」` 现场解析），`check_vastdcache.py` 比对 35 条 8 字节记录 + 日志事件（组索引、受害者序列、写回顺序、PTW 命中；`--self-test` 11 条可达 FAIL）。覆盖：同址 1 缺失 + 4 命中；同组 8 行共存、第 9/10 行按 LRU 淘汰（受害者 B1→B2）；写后读命中不回内存；**写回时机以取指端口为独立观测量**（写回落地后先按 LRU 把取指行挤出 I-Cache 再跳）：把 `trap cfx_hmon` 指令字经缓存写入代码页后，淘汰前取指仍读到旧值（UNDI），强制淘汰（同组 8 次填充）后取指读到 `trap`（CFXTRAP）；PTW 读到核内经缓存写入的新 PTE（改 L2 PTE → `invalid/all` → 重走查 ⇒ 新映射的数据）。注入：替换策略改 MRU / `writeBack = false` / 组索引 6 位 ⇒ 均判据红；`cp`+md5 还原并强制重建后回绿。

## cfx_pmem：64 KiB SRAM + SRAM↔PA DMA + PMEM_DMA 完成投递（历史：0.8.1 布局前）

> 本节为 0.8.1 布局前的历史记录（含旧 `commonRows` 编号与 `dma_ctrl` `IRQ_EN`）；现行布局见「cfx 0.8.1 迁移」与 spec。

- **范围**：`DADAO-12「cfx_time - 全局时间计数器」` 的 `cfx_pmem`（cfxha 32）——寄存器面、DMA 与完成事件；地址图取 `sdd/spec/Kaiwu「核内地址空间划分（测试机约定）」`（SRAM `0x83ff_0000_0000`、内部偏移 `0x3ff_0000_0000`）。
- **寄存器面**（`gewu`）：`cg8 rc0 pmem_exist`（RO，64 个 PM 区域位图）；`cg12/13/14 rc0–63` 的 `pmem_start/size/attr`（RW）；`cg15 rc0–4` 的 `dma_src/dst/size/ctrl/status`（`dma_size` 只存 30 位；`dma_ctrl` 的 START 自清、DIR/IRQ_EN 读回；`dma_status` 的 BUSY 只读、DONE/ERROR 粘滞 W1C（ERROR 一并清 ERR_CODE）、ERR_CODE one-hot `[15:3]`）。`BUSY=1` 期间 cg15 的写（含 START 与 W1C）被接受但无效果；读不受影响。cg15 其余 rc 与 `cg8 rc1` 保留 ⇒ `CFXREG`。`cfx_pmem` 打开 `commonRows`（`<mode>` 掩码/deleg/cg4/cg5 rc5/cg6），否则 U/S 访问会按两轴规则 fail-closed（`DIV-09`），SBI `PMEM_DMA` 就无法从 smon 调用。
- **DMA**：`START` 周期做四类校验（`SIZE`（0 或 >2^29）/`CFX_RANGE`/`PA_RANGE`/`PA_FAULT`），失败**不置 BUSY**、只置 ERROR+ERR_CODE；成功则把命令交给 `WumingPmemDma`（tile 的第三个 TL client，`WumingTile.pmemMasterNode`，仅 Vast 创建）。搬运逐字节：源拍按地址取 8 B，目的拍先读、只替换本次传输的字节后整拍写回 ⇒ 非对齐起点/部分拍不破坏邻居字节；PA 侧 RAM 可读可写、BootROM 只可读，其余 PA 归 `PA_FAULT`。总线拒绝/损坏 ⇒ 立即 ERROR（`PA_FAULT`）。
- **完成投递**：完成（`DONE` 或 `ERROR`）置 `cfx_pmem cg16 rc17` 的 bit0（事件置位、ack 才清；源身份 = 源 cfxha 32）；放行 = `(pending & ~mask) != 0` 且当前运行模式 monitor 的 `cg15 rc2[32] == 0`；异步进入 `cfx_hart`，`cg15 rc4` = 源集合（含 bit32）、`rc5` = pending 汇总；`cfx_pmem cg16 rc18` W1C 是源 ack（`dma_status` 的 W1C 仍清 DONE/ERROR/ERR_CODE）；事件在 `gewu` 内打一拍（`RegNext`）以避免 `wEn → intr.valid` 组合环。
- **不回归**：Tiny 不实现 cfx_pmem（`useVM=false`）：无 cfx32 行、无 pmem SRAM/端口/寄存器，`inSpecWindow` 不放行该窗口；cfx_hart 的仲裁由「仅 TIMER」扩到「TIMER|PMEM」，cfx15 三模式与 cfx5 寄存器面、PTW 15 例均不变。
- **验证**：`tdd/arch/pmem/pmem.S` + `check_pmem.py`（H 85 槽；S/U 各 8 槽）全绿；注入「DMA 不搬运」「完成投 monitor」「pending 记 18」三路均红，`cp`+md5 还原并强制重建后回绿；Tiny `11-cfx` 4/5（`escape_ciii_cfx` 为 `DIV-11` 既有口径）、`01-load-store` 38/38。

## cfx_hart 异步捕获缓冲（R2，历史）：每次进入整体覆盖 + `escape` 不返回

> 本节为 R2 阶段历史记录；`cg9`/monitor `cg8 rc1` 与旧 `escape` 帧选择/偏移已被后续版本取代（现行：`cfx_hart cg15`、monitor `cg15 rc2`、源 `cg16`；`escape cfxHA` 单操作数、`imms18` 必须 0），现行口径见本节后的「cfx 0.8.1 迁移」与 spec。

- **范围**：`cg9` 是**进入瞬间的捕获缓冲**（`DADAO-12「cfx_hart - hart management」`/`「异步中断进入与退出」`）；pre-R2 的 `src_frame != 0` 防重入与 `escape` 释放帧语义不适用。
- **仲裁去帧门控**：删除 `src_frame != 0` 的「只置 pending / 不进入」分支（`io.intr.valid` 只看 `asyncAllowed`）；同一指令边界把 `pending & ~mask` 一次投递并**整体覆盖** `cg9`（`prev_*`/`cause_ip`/`src_frame`），`src_pending` 扣除、`excp_async_num` 每次进入 +1。没有帧活动期、没有 `frame_valid`、没有软件清 `src_frame`。
- **`escape`**：`imms18[1] = 1`（汇编 `imms20 = 8`）编码合法但**不是异步返回** ⇒ 按所选帧无效报当前 cfx 的 `CFXESC`，不改变 cfx/运行模式/`cg9`；`imms18 = 3` / `[17:2] ≠ 0` ⇒ `ILLI`；同步 `cg5` 帧语义不变（`escapeCg9Ok` 删除，`escapeOk = escapeCg5Ok`）。
- **掩码/pending 不变**：掩码仍是当前运行模式 monitor 的 `cg8 rc1`（按 `inner_run_mode` 取行、全 1 复位）；pending 跟随源（投递即清、源 ack 即落），两个位图软件只读。
- **不回归**：Tiny 无 cfx_hart，异步模型整体不接线；两轴判权、cfx5/cfx02 探针不变。
- **验证**：`tdd/arch/hart/cfx15.S` + `check_cfx15.py` 改到 R2（H 74 槽 / U/S 各 34 槽；捕获快照、**覆盖语义**、`escape imms18=2 ⇒ CFXESC` 且 `cg9` 不变、`3`/`4` ⇒ `ILLI`、掩码/pending/ack、RO、三模式）；注入「恢复 `src_frame != 0` 门控」「恢复 `escape imms18=2` 的 cg9 返回」两路均红，`cp`+md5 还原并强制重建后回绿；Tiny `11-cfx`/`01-load-store` 结果字节不变。

## cfx_hart 异步模型修订：cg9 七槽 + 掩码归 monitor + 源位图（历史）

> 本节为 ADR-0061 阶段历史记录；`cg9`/monitor `cg8 rc1` 与旧 `escape` 帧选择/偏移已被 0.8.1-rc 取代（现行：`cfx_hart cg15`、monitor `cg15 rc2`、源 `cg16`；`escape cfxHA` 单操作数、`imms18` 必须 0），现行口径见「cfx 0.8.1 迁移」与 spec。

- **范围**：`ADR-0061`（Accepted）取代 `ADR-0060` 的 cg9 表、掩码归属与释放语义；上一节的 16 槽/五掩码/`1 << 17` 已**作废**，保留为历史记录。
- **cg9 = 七槽**（`DADAO-12「cfx_hart - hart management」`）：`rc0 async_prev_run_mode`、`rc1 async_prev_cfx_code`、`rc2 async_cause_ip`（= 提交后的 `rb0`）、`rc3 async_src_frame`（64b，**HW/RO**，位 = 源 cfxha，非 0 = 有效帧）、`rc4 async_src_pending`（64b，**HW/RO**）、`rc5 async_excp_vector`、`rc6 async_switch_run_mode`（固定 supv = 2）；`rc7`–`rc15` reserved ⇒ `CFXREG`。删除 `async_cause_id`、`async_saved_global_intr_mask` 与五个来源掩码；两个位图的**软件写忽略、读回不变、不报异常**。
- **掩码归 monitor**：`cfx0`/`cfx1`/`cfx2`/`cfx3` 的 `cg8 rc1` = 本运行模式的异步来源掩码（位 = 源 cfxha、`0=允许`/`1=屏蔽`、复位全 1），投递时按 `inner_run_mode` 选行；`trap`/`escape` 不保存/不恢复它。`cg0`–`cg3 rc4`（旧 `<mode>_cfx_intr_mask`）在异步机器上作废（保留，访问 ⇒ `CFXREG`）。
- **仲裁**：同一指令边界把所有 `pending && !masked` 的源一次性投一帧（`src_frame` = 位并集、`src_pending` 扣除、`excp_async_num` 每帧 +1），不逐源循环、不串行；`src_frame != 0` 时新事件只置 pending（无嵌套）。
- **pending 跟随源**：`timer_cmp` 到期（条件上升沿）置 bit 15；投递即清；源 ack（重写 `timer_cmp`）即落；软件不写。`timer_ctrl` 的 IMASK 是源本地门，屏蔽期仍记录 pending。
- **返回**：`escape cfx_hart, [async_cause_ip, 8]`（`imms18 = 2`，汇编层 `imms20 = 8`）合法返回即恢复 mode/cfx 并由硬件清 `src_frame` 释放帧；`imms18 = 3` / `[17:2] ≠ 0` ⇒ `ILLI`。编码集不变。
- **不回归**：Tiny 无 cfx_hart，异步模型整体不接线（寄存器面保持旧行为）；cfx3/4/5 的既有行与两轴判权不变。
- **验证**：`tdd/arch/hart/cfx15.S` + `check_cfx15.py` 改到新模型（H 56 槽 / U/S 各 16 槽；掩码写各自模式 monitor 的 `cg8 rc1` 放行 bit15、七槽逐项、`src_frame`/`src_pending` 只读、ack 后 pending 落）；`tdd/arch/umon/cfx02_regs.S` 的 `cg0`/`cg3 rc4` 改为 `CFXREG` 用例；`mode_entry.S` 移除 monitor-first 异步段（DIV-10 条目删除）；注入「掩码留在 cfx_hart（投递不看 monitor 行）」「pending 位记 17」两路均红，`cp`+md5 还原并强制重建后回绿；Tiny `11-cfx`/`01-load-store` 结果字节不变。

## cfx_hart：cg8 管理 + cg9 异步现场 + TIMER（历史）

> 本节为 ADR-0060 阶段历史记录；`cg9` 十六槽布局与旧 `escape` 帧选择位已作废，现行口径见「cfx 0.8.1 迁移」与 spec。

- **范围**：`ADR-0060`（hart-first）的 RTL 落点。`cfx_hart`（cfxha 15）新增 `cg9` 异步现场，`cg8` 的定时器到期后**统一投 cfx_hart 的 supv 单向量**（与当前运行模式无关）。
- **cg8**（`DADAO-12「cfx_hart - hart management」`）：`rc0 hart_id = 0`、`rc2 cycle`（= 核的 `cycles`，与 `cfx_time_value` 同基准）、`rc3 insn`（退休脉冲计数）、`rc4 timer_cmp`、`rc5 timer_ctrl`（bit0 ENABLE / bit1 IMASK / bit2 ISTATUS 只读）。`rc1`/`rc6`/`rc7` 保留。
- **cg9**（`ADR-0060` D2，16 rc）：`async_prev_run_mode`(2b)、`async_prev_cfx_code`(6b)、`async_cause_ip`(48b)、`async_cause_id`(64b，非 0=有效帧)、`async_saved_global_intr_mask`、`async_pending`（位 = cause id，TIMER = `1 << 17`）、`async_excp_vector`(48b)、`async_switch_run_mode`（固定 supv=2，写忽略）、`async_global/user/jail/supv/hypv_intr_mask`（位索引 = 源 cfxha 15）；`rc13–15` 保留 ⇒ `CFXREG`。
- **投递/返回**：TIMER 到期置 `ISTATUS`；`IMASK=0` 且两级 mask（`rc8` + 当前模式行）允许且无活动帧时投递。进入写 `rc0–rc4`、`async_global_intr_mask` 保存后置全 1、`runMode := supv`、`curCfx := cfx_hart`；帧活动期只置 pending。`escape` 的 `imms18` bit1 选 cg9（偏移恒 0），恢复 mode/cfx/global mask 并释放帧；`imms18 = 3` 或 `[17:2] ≠ 0` ⇒ `ILLI`。该 frame selector 只在实现 cfx_hart 的机器上生效（Tiny 无 cfx15，保留旧 SBZ 规则 `imms18[17:1] ≠ 0` ⇒ `ILLI`，既有编码集不变）。
- **范围**：cfx_hart 只在 `Kaiwu-Vast` 实现（Tiny 无 cfx15）；它打开公共模式行以支持 `contract-see「异步中断的内核入口（hart-first：TIMER/PMEM_DMA → cfx_hart 的 supv 单向量）」` 的两轴放行，`cg8 rc1` 仍仅 cfx0–cfx3。PMEM_DMA 源由 cfx_pmem 提供。
- **验证**：`tdd/arch/hart/cfx15.S` + `check_cfx15.py`（`TMODE=3/2/0` 三个镜像，H 58 槽 / U/S 14 槽）；H/S/U 三模式投递目标均为 cfx_hart+supv；`cfx5_regs`/`cfx02_regs` 不回归；Tiny `11-cfx`/`01-load-store` 与此前基线逐镜像字节相同；注入 2 路（投 monitor、pending 记 cfxha 位）均红，`cp`+md5 还原并强制重建后回绿。

## `excp_cause_id` 扁平位图 + 关闭 `DIV-07`（历史：0.8.1 布局前）

> 本节为 0.8.1 布局前的历史记录（旧扁平 cause 位图与 `cg5 rc2` 写帧点）；现行口径见「cfx 0.8.1 迁移」与 spec。

- **编码**（`ADR-0062` D1–D3；`contract-see「excp_cause_info 的覆盖范围（12 项同步 cause；PTW 细节在 cfx_ptw cg8 rc4）」/` = `DADAO-12「cg5 - 退出异常现场寄存器」`）：一条异常在 64 位内**恰一位**。`[15:0]` 同步 cause：`CFXMEM`（1<<1）只表示**非 PTW 的核内访存故障**、`CFXPERM`（1<<7）只表示 **cfx 来源掩码拒绝**，二者置位时 `[63:32]` 全 0；PTW 权限 `[38:32]`、缺失 `[55:48]`、A/D 回写失败 `[56]` 各一位且 `[15:0]` = 0；删除 `[39] NCFXPERM` 与 `[57] NONPTW`（保留恒 0）。上一节的「大类 + wyde 子原因」已**作废**，保留为历史记录。
- **单一真源**：`gewu.GewuCauseId` 的常量改为**绝对位号**（`[32]`–`[38]`、`[48]`–`[56]`），并持有 `wellFormed`（恰一位 + 保留位全 0）、`bit(n)` 与 `encodePtw(bitmap)`（任何 PTW 故障位——权限或缺失/回写——都单独成立、低位 cause = 0；无位 ⇒ plain `CFXMEM`）。核与 PTW/TLB 只传 64 位位图，不各自维护位号。
- **写帧点校验（具名失败）**：`GewuFile` 是 `cg5 rc2` 的唯一写点；违反扁平不变式（两位同置、`[39]`/`[57]` 或其它保留位被占）由 `chisel3.assert` 具名致命（Verilator `$error` + `$fatal`，仿真 rc=255），不静默写进帧。
- **非 PTW 面**：`WumingCore.enterMemFault` 只发 plain `CFXMEM` —— 核内地址窗口非法访问/取指、`ptw_enable = 0` 的访存、翻译后未 backing 的存储故障；`WumingPtw` 的「PTE 地址不在 PA RAM/BootROM 窗口 / 总线失败」也由旧的 `NONPTW` 改为 plain `CFXMEM`（QEMU 对同场景 fail-loud，RTL 无退出通道 ⇒ 属规范未定义路径，登记在运行期证据）。
- **两轴判权（`DIV-07` 关闭）**：`GewuFile` 的 `cfxreg`/`cfxtrap` 判定**在所有运行模式强制**（不再 `modeEntry && runMode != hypv`）。hypv 的掩码行 = 该 cfx 的 legacy `cg3 rc0`–`rc3`（Kaiwu-Tiny 只有这一行，测试体以 `cfx_power` 运行；Vast 交付链把测试体以 `cfx_hmon` 交付，两者都由复位掩码放行 `cfx_hmon`）；U/J/S 行仍用 monitor common face 的 `<mode>` 行，无行则 fail-closed（`DIV-09` 不变）。`trap` 在 Tiny 分支也查目标 cfx 的 `hypv_cfxtrap` ⇒ `CFXPERM`（`cause_info` = 触发指令地址）。
- **测试侧准备**（`DIV-07` 的 `close_when`，用户裁定）：新增 `tdd/shared/asm/perm_hypv.inc`。以 `cfx_power` 交付的测试体先把 `cfx_hmon` 的 hypv 向量暂指向放行块、`switch_run_mode` 写 hypv 并 `trap cfx_hmon`；放行块以 **cfx_hmon**（源 cfx = 3，复位掩码对所有 cfx 都是 0 = 允许）把目标 cfx 的四类 hypv 源掩码写 0、`cg3 rc12` 写 8，再 `escape` 回 `trap + 4`（恢复 `cfx_power`/hypv）；`PERM_OPEN[_DELEG]` 按目标 cfx 声明。不改 BootROM/交付链、不新增使能位。
- **验证**（详见运行期证据）：Tiny 的 `cfxreg`/`cfxtrap` 拒绝载体在 RTL 上各得 `CFXPERM` + `cause_info` = 指令地址、`cause_id` 无 `[39]`；Vast 的 PTW 权限/缺失/回写故障按高位位图逐位与 QEMU/gem5 一致（`arch-ptw-*` RTL 承载）；`tdd/arch` 的 cfx4/5/15/32/34 RTL 承载与 Tiny `01-load-store` 38 例字节流不回归；注入「去掉两轴判权 / `cause_info` 写编码 / 加回 `[57]`」三路均红，`cp`+md5 还原并强制重建后回绿。

## `swym N`：12 位时延、1 + N 拍、原子

- **条款**（`sdd/spec/SimRISC-12「空转指令」`）：`N = immu18[11:0]`（12 位）、`immu18[17:12]` 为 SBZ（非 0 ⇒ `ILLI`，`sdd/data/legality_rules.yaml::encode_sbz`）；`swym 0` 总时延 1 拍、`swym N` 总时延 1 + N 拍（无上限，N ≤ 4095）；执行期间不取中断，pending 中断在该指令完成后的下一个指令边界才投递。
- **RTL**：`WumingDecoder` 在 `ha = 0x22` 分支增加高位 SBZ 判定（`imm18(17,12) != 0 ⇒ d.ill`），`N` 取自 `inst[11:0]`。`WumingCore` 新增第 17 个状态 `sSwym` 与 12 位 `swymN`/`swymLeft`：`swym 0` 仍在 `sExec` 一拍 `finish`；`swym N` 进入 `sSwym` 数完 N 个额外拍后 `finish(ip+4)`。`sSwym` 不采样 `gewu.io.intr`、不置 `intrAck`，`asyncTake`/`intrFreqTake` 仍只在 `sExec`/`sFreq` ⇒ 执行期间不可能投递。trace 增 `n=` 与 `swym-done`（`done - start + 1` = 总拍数）。
- **周期口径**：`docs/core-wuming-cycle-model.md` 同步为 `1+N（N=immu18[11:0]）`，`sdd/data/wuming-cycles.yaml` 由生成器重派生（`cycles: '1+N'`、`dynamic: 'N'`）；gem5 侧的周期表消费见其模型。
- **验证**（`hdl/tools/chipyard/swym/`）：`swym.S` + `swym.lds` + `check_swym.py` 在 `WumingTinyConfig` 上以 `+verbose` trace 判：N = 0 / 1 / 4095 ⇒ **1 / 2 / 4096 拍**；三个 `immu18[17:12] != 0` 原始编码（`0x47881000` / `0x478BFFFF` / `0x478A0007`）各触发 `ILLI`，`cause_id = 1<<8`、`cause_ip`/`cause_info` 与 ELF 符号/指令字逐条相等；判据的规格值现场从 `sdd/spec/SimRISC-12`、`sdd/data/opcodes.yaml`、`sdd/contracts/contract-see.md` 派生（`--self-test` 5 路合成坏流全红）。**原子性**：Kaiwu-Tiny 无任何中断源（无 cfx_hart/TIMER/外部 IRQ），按披露口径以 RTL 静态检查替代（`check_swym.py` 的 E 段：`asyncTake`/`intrFreqTake` 的定义位置 + `sSwym` 块无中断采样），Vast/gem5 的行为对照待 gem5 模型。

## cfx 0.8.1 迁移：cg4/cg5/cg6/cg7、PTWFAULT/PTWACCERR、UART/time

- **布局**（`DADAO-12「cg4 - 同步异常现场寄存器」–「cg7 - 核芯功能扩展配置与暂存寄存器」`）：`cg4` = 同步现场 `rc0`–`rc5`（prev mode/cfx/intr mask/ip + cause id/info，HW/RO）；`cg5` = 出口意图 `rc0`–`rc3`（mode/cfx/mask/ip，HW/RW）；`cg6` = 16 个内部空间块 × 4 字（RO；块值按 cfx 而定：power 块 0 = BootROM、块 1 = SRAM，umon 16 块全 `exists=0`，其余已实现 cfx 块 0 = SRAM）；`cg7` = `cfx_id/version/计数×4/scratch_regs_num`（`rc0`–`rc6`，HW/RO）+ scratch 窗口（`N = rc6`，2..16，从 `rc63` 向下，索引 `63-rc`）。`cg4`–`cg7` 对**每个**已实现 cfx 生效；`commonRows` 只决定 `cg0`–`cg2`/`cg3 rc12` 是否实现。旧的 `cg5 rc8`–`rc11`、`cg4` 配置面、`cg3 rc4` intr mask 不再实现（访问 ⇒ `CFXREG`）。
- **cause/PTW**：`GewuCauseId` 只保留 `[15:0]` 的五类同步 cause 与 `PTWFAULT = 1<<15`；高位位图删除，`[63:16]` 保留。PTW 细节是独立寄存器 `cfx_ptw cg8 rc4`（16 位 one-hot，`PTWACCERR = bit15`），由核在故障拍经 `GewuFileIO.ptw.faultValid/faultDetail` 写入，软件只读。`WumingPtw`/`WumingTlb` 的响应改带 16 位 detail；`WumingCore` 对 detail=0 的 walker 故障仍发 `CFXMEM`（页表页不在 backing 窗口），其余统一 `PTWFAULT` + detail。
- **编号与 UART**：`cfx_time` = 62，新增 `cfx_uart` = 61（`cg8 rc1 exist`、`cg32`/`cg33` 各 64 个 64 位寄存器、`cg16` bit32/33 mask/pending/ack），异步源身份 = cfxha 61 并入 `cfx_hart` 的源并集；测试机无 UART 设备，pending 恒 0（寄存器面与源位仍在）。decoder 的可实现集 = `0–5/15/32/61–63`，保留集 = `6–14/16–31/33–60`（无 LLC cfx）。
- **BootROM**：`bootrom.tiny.hex`/`bootrom.vast.hex` 跟随新槽 hmon 重生成；`firmware/vast/power_vast.S` 的 `POWER_RTL_BODY` 返回槽由 `HMON_BASE+0xF8` 修正为 `HMON_BASE+0xC18`（hmon 数据页在 `0xC00`）。
- **验证**：`hdl/tools/chipyard/cfx/` 的 27 槽探针在 `WumingVastConfig` 上逐槽等于现场从 `sdd/spec/`/`sdd/contracts/` 派生的期望（time 编号/配置/scratch、UART 寄存器面、PTW 故障 cause+info+detail、保留行/窗口外/保留 cfxha）；Tiny `01-load-store` 三个代表例字节流不回归。私有树 `check-patch-tree` 464 patches OK；注入旧 `cg5 rc8` 出口槽 ⇒ 红，`cp`+md5 还原重建 ⇒ 回绿。`tdd/arch/**` 的旧 cfx/PTW 期望迁移见对应任务（不改其向量）。

## wuqing（Kaiwu-Tiny / Kaiwu-Vast）

- **配置**：`WuqingConfigs.scala` 的 `WuqingTiny*`（Tiny）、`WuqingVastBaseConfig`/`WuqingVastConfig`（Kaiwu-Vast 仿真基线）与唯一 `WuqingVastFPGAConfig`（50 MHz/TSI-over-UART/DDR-MIG/Linux BootROM）。`WuqingVastBaseConfig` 使用 `WithDadaoVastAddressMap(withPaRam)`（PA RAM `[0,1 GiB)` 为 AXI4 `ExtMem`/`SimDRAM` 或板上 DDR3/MIG）、`WithDadaoIncoherentCoherence`（pass-through，无系统 LLC）、`WithDadaoNoAtomicNoInterrupts`（无 TL 原子/CLINT/PLIC）、`WithNoUART`/`WithNoDebug`/`WithNoBusErrorDevices`/`WithSerialTLTiedOff`/`WithNoBootAddrReg`/`WithNoCustomBootPin`、`WuqingVastParams`（smon/hmon load 窗口、只读 SRAM/BootROM、PA RAM、direct semihost）；`bootROMImage` 选仿真镜像 `bootrom.vast.img` 或唯一 Linux FPGA 镜像 `bootrom.vast.linux.fpga.img`。Tiny/TinyTrace/TinyAsync/TinyFPGA 保持原地址图与行为。
- **核**：`WuqingParams` 的 `useVM`/`useCache` 在 Vast 为 true（Tiny 配置期 require false）。Vast 取指/访存分别由 `WuqingVastFetch`/`WuqingVastMem` 适配：核内窗口直连 TileLink，内存窗口经共享 `GewuPtw` 翻译，再经 64 KiB/侧 RocketChip 形 `GewuCache`（I 只读、D 写回+写分配、PTW 第二请求口）；取指/访存/`tlb_control` 共享单 `GewuPtw` 请求仲裁。`WuqingMemory` 单次/迭代器透传 `cause/info/ptwDetail`，异常在 WB 精确提交。`WuqingGewuParams` 在 Vast 配齐 cfx0/2/3/4/5/15/32/61/62/63 及 `cfx_power` power SRAM/`powerCtrl`/`modeEntry`（cfx33 blk 不实现，访问 `CFXREG`）；`WuqingTile` 实例化 `GewuTime`/`GewuPmem`（`pmemMasterNode`）并对核提供 PMEM/time 端口，`cfx5` 维护与 `cfx4`/`cfx5` 写即执行由核内序列器在 WB 提交前完成，Vast semihost 走 direct 请求/应答（`rd16`/`rb16`/`rd8`）。
- **生成物核对**：`make -C sims/verilator verilog CONFIG=WuqingVastConfig` 与 `CONFIG=WuqingVastFPGAConfig` 产出 `GewuFile`/`GewuPtw`/`GewuCache`（I/D 两实例）/`GewuPmem`/`GewuTime`/`WuqingVastFetch`/`WuqingVastMem`，`WuqingTile` 含 `GewuTime`/`GewuPmem` 实例，gen-collateral 无 `InclusiveCache`/`TLCacheCork`/`CLINT`/`TLPLIC`/`TLAtomicAutomata`；FPGA 生成的 `UARTToSerial` 分频 `434`（50 MHz/115200）且地址图为 PA `[0,1 GiB)` + 9 个核内 SRAM。
- **测试入口**：`hdl/tools/lib/chipyard_engine.py` 的 `loadmem_plusarg` 对 `WumingVast`/`WuqingVast` 都选 `+wuming_loadmem=`（Tiny 保持 `+loadmem=`）；`tdd/arch/run_arch.py` 增加 `--chipyard-config <Config>`（缺省 `WumingVastConfig`，可传 `WuqingVastConfig`；`--chipyard-sim` 仍直接覆盖路径）。`board_cfx_run.py --sim-preflight` 走 `chipyard_engine`，对 Wuqing 仿真器可用。
