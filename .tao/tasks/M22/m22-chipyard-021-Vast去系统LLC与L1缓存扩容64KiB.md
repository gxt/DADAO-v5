# m22-chipyard-021: Vast 去系统 LLC 与 L1 I/D cache 扩至 64 KiB

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-linux-001`（TSI→DDR 装载与 Linux BootROM，已合入）、`m22-chipyard-020`（上一代 cfx 50 MHz bit，将被本任务新 bit 取代）
**可并行分片**：否（chipyard 配置/RTL + 综合 + 板级单写者）
**预估**：8–16 h
**档位**：大改（RTL/config + 综合 + 板上，复核 ≤90 min）
**状态**：已验证
**派发条件**：无

## 背景

- 用户 2026-12-15 裁定：**Kaiwu-Vast 不需要系统 LLC**；把 Vast 统一改为 `WithDadaoIncoherentCoherence`（pass-through coherence root，去系统 LLC），并把 **L1 I-cache / D-cache 暂定各扩到 64 KiB**。
- 规范依据：`sdd/spec/Kaiwu §6.3` 与 `contract-linux-boot` 明写 `cache / LLC | 不引入、不假设一致性`；`DADAO-12` DMA 与 D-cache 不做硬件一致性（软件 `clean`/`invalidate`）；`cfx_llc` 已从规范删除；`GewuLlc` 仅端口预留、无数据面；Wuming 核/PTW/pmem/TSI 主口只发非一致 `Get`/`PutPartial`，无 `Acquire`/probe。
- 历史原因：Vast PA RAM 改 AXI4 `ExtMem` 后，Rocket 默认 `broadcastManager` 的 `TLMonitor` 对 AXI4 ExtMem 响应报错，先前用 `WithInclusiveCache(ctrlAddr=None, capacityKB=256)` 作现成 coherence root；`m22-linux-001` 因既有 LLC FPGA 路径在大流 TSI 写入/回读时出现 32 B 块级置换/重复，临时新增 `WumingVastFPGALinuxConfig`（`WithDadaoIncoherentCoherence` + Linux BootROM）作为规避，既有 `WumingVastConfig`/`WumingVastFPGAConfig` 仍带 LLC。
- 用户 2026-12-15 追加裁定：**BootROM 应使用 `bootrom.vast.linux.fpga.img`**；`bootrom.vast.fpga.img` 只是中间阶段性测试产物，**不应保留单独的 config**；且 **Linux BootROM 完全可以覆盖旧测试所需功能**，单一配置同时承担 Linux 与 cfx 板级测试入口。因此 `WumingVastFPGAConfig` 直接采用 Linux BootROM 镜像，删除 `WumingVastFPGALinuxConfig` 类；旧 `bootrom.vast.fpga.img` 仅历史/中间产物，不再被任何配置引用。
- 现状 L1 几何：`GewuCacheGeometry` 默认 `sets=32, ways=8, lineBytes=64`（16 KiB/侧）；`WumingCore`（icache）与 `WumingMemUnit`（dcache）用默认值；数据阵列是 `SyncReadMem`、tag/valid/dirty/LRU 是 `RegInit(VecInit(...))`；`indexBits+offsetBits=11<16`（64 KiB 页内 VIPT 无别名）。目标 64 KiB/侧 = `sets=128, ways=8, lineBytes=64`（indexBits=7 + offsetBits=6 = 13 < 16；tagBits=43）。

## 目标

1. **Vast 统一去系统 LLC**：让所有 Vast 配置（`WumingVastConfig` 仿真、`WumingVastFPGAConfig` cfx FPGA、`WumingVastFPGALinuxConfig`/替代配置）都用 `WithDadaoIncoherentCoherence`（pass-through `TLNameNode`，无 `InclusiveCache`/`TLCacheCork`/LLC 控制设备/LLC 存储）；Tiny 保持现状；生成物中不再出现 `InclusiveCache.sv`/`TLCacheCork.sv`（结构断言可核）。
2. **配置去重（单一 Vast FPGA 配置）**：把 `WithDadaoIncoherentCoherence` 移入 `WumingVastBaseConfig` 的 Vast 路径；`WumingVastFPGAConfig` 改用 `bootrom.vast.linux.fpga.img`（`linuxFpgaBootROMImage`/等价单一字段），**删除** `WumingVastFPGALinuxConfig` 类与多余的 linux 专用 config；旧 `bootrom.vast.fpga.img` 不再被任何配置引用（中间测试历史产物）。Linux BootROM 必须继续能跑 cfx 板级测试所需功能；若旧 `board_cfx_run` 载荷入口与 Linux BootROM 的 hmon_k0/smon_k0 链不同，在单一配置内做 BootROM 兼容入口或测试侧适配，**不得新增第二 config**；不改 `m22-linux-001` 已通过的 Linux 启动链语义。
3. **L1 缓存完全参考 RocketChip 实现并扩至 64 KiB/侧**：用户 2026-12-15 裁定 L1 I-cache/D-cache **完全参考 RocketChip 实现**（不再采用当前 GewuCacheArray 把 tagStore/ages 全做成寄存器阵列再直接放大的做法）；目标 64 KiB/侧（128 sets × 8 ways × 64 B，或与 RocketChip 结构一致的等价几何），数据/tag/metadata 按 RocketChip 的 SRAM/DescribedSRAM/SyncReadMem、valid/dirty/metadata 位图与 replacement 存储方式组织，保持 DADAO 契约（56 位 PA、64 KiB 页 VIPT 索引、cfx5 软件维护 `clean`/`invalidate`/`flush`、无 probe/无硬件 DMA 一致性）。用户已确认：按 RocketChip 流水执行（s0/s1/s2，命中拍数随结构变化，同步更新 `check_vasticache`/`check_vastdcache`/周期文档/期望）；替换默认用 RocketChip `TrueLRU`（保留既有 LRU 判据；不采用 random）；ECC/AMO/coherence/probe 按 DADAO 规格不引入。先产出 RocketChip ICache/DCache 与本设计结构对照/实施计划（含接口、PTW/cfx5 维护、拍数变化），再实现；若导致跨 WumingCore/MemUnit 大改或 50 MHz 风险，保留数据停下请示。Tiny 仍不实例化 cache。
4. **测试更新**：更新受几何影响的 Vast cache 驱动/期望/表生成器（如 `hdl/tools/chipyard/{i,d}cache/*`：现有 32 组/6 位组索引假设需扩到 128 组/7 位索引，仍验证同组 8 路、LRU 淘汰、跨组不干扰、命中不访存/写回时机）；更新 `tdd/arch/cache` 的 cfx5 寄存器/维护用例若受几何影响；不得改 `sdd/spec`/`sdd/contracts` 语义与版本号（capacity 本身由实现决定；若发现规范冲突停下写待裁定）。
5. **综合/bit 与板上回归**：在 server208（或空闲节点）以唯一的 `WumingVastFPGAConfig`（Linux BootROM）做 50 MHz 全实现（`--route-dir RuntimeOptimized`），记录 50 MHz 核组与全设计 WNS/TNS/资源（LUT/FF/BRAM/DSP）/关键路径/bit md5/payload；板上用同一新 bit 跑 Linux marker（`board_vast_linux.py`）以及既有 cfx 板级回归（registry 14 例 + cfx5 22 槽探针；通过 Linux BootROM 所需兼容入口/测试适配实现，不保留第二 config）；通过即接受 50 MHz；失败留现场。若 50 MHz 或资源不可接受，**保留数据停下请示**，不自行降 L1 容量或降频。
   - 去 LLC 后 Vast 仿真出现的 TLMonitor source 错位（ExtMem AXI idBits=4 相关）**不得通过改 AXI ID 位宽/板壳/MIG 解决**（用户明确不改 AXI ID）；必须在 TL 侧修复（如 `TLSourceShrinker`/源重映射/echo 还原等），保持 ExtMem/板壳 AXI ID 4 bit 不变；若需改上游 rocket-chip 适配，按组件补丁流程并给注入/回归证据。
6. **可达 FAIL ≥1 路**：例如恢复 LLC 或把 I/D 几何改回 32 组 ⇒ 结构/几何/cf5 测试红；`cp`+md5 还原后绿。提交证据脚本（运行期证据目录内 `run.sh`：RTL/几何、综合/bit 绑定、板上、门控、注入）。
7. **文档**：更新 `hdl/chipyard/README.md`、`hdl/chipyard/changelog.md`、`docs/core-gewu-machine-state.md`（去掉“系统级 LLC 256 KiB”为现役的描述；L1 改为 64 KiB/侧；`GewuLlc` 保留为未实例化/预留并说明）；其它相关文档如被引用同步；完成区 ≤30 行、不写运行期路径。

## 验收（逐条贴真实 rc/输出）

1. 配置/生成物：Vast 三 profile（或去重后的配置）gen-collateral 无 `InclusiveCache.sv`/`TLCacheCork.sv`；`WumingVastConfig`、`WumingVastFPGAConfig`、Linux 配置均能 elaborate；Tiny/TinyFPGA 生成物不回归（或说明无变化）。
2. L1 几何：`GewuCacheGeometry`/Vast I/D 参数为 128 sets × 8 ways × 64 B；结构/几何断言通过；现有 `tdd/arch/cache`（cfx5 寄存器/维护）、`hdl/tools/chipyard/{i,d}cache` 及代表性 `run_arch --cfx 4,5,32`（qemu/chipyard）rc=0，失败项按新几何修正并给真实输出。
3. 综合/时序：EXIT/FLOW_OK、50 MHz 核组/全设计 WNS/TNS/资源/关键路径、bit 大小/md5/payload；量化相对 020 bit（LLC 256 KiB、L1 16 KiB）的 BRAM/FF/LUT/WNS 变化。
4. 板上：新 bit（单一 `WumingVastFPGAConfig` + Linux BootROM）、新 attempt、bit 绑定一致；Linux marker PASS + cfx registry 14 例/cfx5 22 槽探针 PASS（同一 bit；兼容入口/测试适配证据）与失败现场；cfx5/PTW/pmem 等 RTL/chipyard 仿真回归 PASS；至少一路可达 FAIL（注入→红→`cp`+md5 还原→绿）。
5. 文档/门控：相关文档/changelog 更新；9 门控 + manifests + 结构/几何检查 rc=0；`check-patch-tree`（私有源树）+ `--source-state` 说明；完成区 ≤30 行、无运行期路径；不提交 git。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-021`，补丁只 `make_patch`；不提交 git。
- 不改 `sdd/spec`/`sdd/contracts` 语义与版本号；不改 Linux semihosting/host ABI/BootROM 行为（除非任务书允许的最小配置去重）；不改 Tiny 行为。
- 板级按 `Process-07`：烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认；Board 锁；与其它综合/板级任务串行。
- 新文件落点：测试/表沿现有 `hdl/tools/chipyard/{i,d}cache/` 与 `tdd/arch/cache/`；脚本/证据按现有运行期约定；不新建无关目录；注释只写事实/契约，代码中不写任务号。
- 完成区不写运行期路径/宿主绝对路径。

## 待裁定

- 无（按用户 2026-12-15 裁定：单一 `WumingVastFPGAConfig` 用 `bootrom.vast.linux.fpga.img`，Linux BootROM 覆盖旧测试功能，旧 cfx BootROM 仅历史中间产物、不留 config；若需改 BootROM/测试入口以兼容旧 cfx 载荷，应在单一配置内解决）。
- L1 已定按 RocketChip 流水（s0/s1/s2）执行，允许命中拍数变化并同步测试/文档；替换默认 TrueLRU；若 64 KiB 在 50 MHz/资源失败，保留数据停下请示（32 KiB/改结构/频率由用户裁定）。
- 不改 AXI ID 位宽（用户已定）；TL 侧修复方案由 engineer 先给最小验证。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **rc=0**（RTL 23 / sim 8 / synth 22 / board 12 / bind 8 / docs 7 = 80 checks 全 PASS）；`run.sh --inject` **rc=0**（FIRRTL 几何改回 64 组注入 ⇒ structure 检查 rc=1，`cp`+md5 还原后 rc=0；020 旧 bit 对 bind ⇒ rc=1；交付 bit ⇒ rc=0；还原全量 80 checks PASS）；9 门控 + `check-manifests-guard` 全 rc=0；`check-patch-tree` 14 集 549 patches OK，`--source-state` chipyard/testchipip/rocket-chip 均 base+1 clean/content OK；`docs/check_gewu_rocket_structure.py` PASS；`run_arch --cfx 4,5,32 --platforms qemu,chipyard` 27 case × 2 平台 PASS（1 GAP：arch-cache-004 off 分支）。
**修改文件**：`hdl/chipyard/{README.md,changelog.md}`、`hdl/README.md`、`docs/core-gewu-machine-state.md`、`docs/core-wuming-latency-and-fmax.md`、`firmware/README.md`、`hdl/.manifests.toml`、`hdl/chipyard/patches/generators/chipyard/src/main/scala/config/{DadaoConfigs,WumingConfigs}.scala.patch`、`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/{GewuCache,GewuCacheMaint,GewuCacheRefill}.scala.patch`、`hdl/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.vast.linux.fpga.hex.patch`、`hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/{WumingCore,WumingMemUnit}.scala.patch`、`hdl/chipyard/submodules/testchipip/patches/src/main/resources/testchipip/vsrc/SimDRAM.v.patch`、新增 `hdl/chipyard/submodules/rocket-chip/{series,patches/src/main/scala/subsystem/Ports.scala.patch}`、`hdl/tools/chipyard/icache/check_vasticache.py`、`tdd/arch/cache/cfx5_maint.S`、`tdd/ee-vast/hmon_k0_vast.{S,lds}`、`tdd/unit/host/check_vast_linux_bootrom.py`、本任务书。
**验收结果**：① 配置/生成物：`WumingVastConfig`/`WumingVastFPGAConfig` gen-collateral 及 FIRRTL 无 `InclusiveCache`/`TLCacheCork`；`WumingVastBaseConfig` 统一 `WithDadaoIncoherentCoherence`；唯一 `WumingVastFPGAConfig` 用 `linuxFpgaBootROMImage`（`WumingVastFPGALinuxConfig`/`WumingVastFPGABaseConfig` 已删，旧 `fpgaBootROMImage` 不被配置引用），内嵌 SparseTLROM 窗口 md5=canonical `25747f0f…`（2504 B diff=0）；tiny/tinyfpga elaboration rc=0 且无 cache/LLC 实例。② L1：`GewuCacheGeometry` 128×8×64、tag/data `DescribedSRAM`（`UInt<43>[8][128]`/`UInt<64>[8][128]`）、`validBits`/`dirtyBits` `UInt<1024>`、TrueLRU `UInt<28>[128]`；结构性/几何断言与自检 PASS；`check_vasticache` 12 记录（15 命中/块、命中延迟≤2、缺失≥10）、`check_vastdcache` 35 记录、`cfx5_regs` 22 记录、`cfx5_maint` 31 记录均 PASS；`run_arch` qemu/chipyard 53 PASS + 1 GAP（27 case×2 平台）。③ 综合/时序（server208，7206 s，FLOW_OK）：50 MHz 核组 `mmcm_clkout0` WNS **+0.528 ns**/TNS 0/0 failing（304872 endpoints，Fmax 51.36 MHz，10% 余量 46.69），最差核路径 `core/gewu/runMode_reg[1]_rep → core/memData_reg[56]` 19.255 ns（logic 2.758/route 16.497，37 级）；全设计 WNS **−0.067 ns**/TNS −0.102/4 failing（335304 endpoints，4 条均在 200 MHz `clk_pll_i` MIG/AXI 组，最差 `u_axi_dw/...aw.aw_pipe/m_payload_i_reg[45] → u_mig/...bid_fifo_0/cnt_read_reg[0]` slack −0.067）；LUT 127433/FF 108870/BRAM 205/DSP 38，较 020：LUT −12440/FF −17864/BRAM −52/DSP 0，核组 WNS +0.694→+0.528，全设计 +0.134→−0.067；bit 8,958,444 B md5 `904063c4181f694e96fd3b442d36befc`，payload `408f5eb70f70`（manifest md5 `408f5eb70f70db144fd3c380b53086e3`），DRC 0 error/0 critical warning；板上通过按用户口径接受 50 MHz。④ 板上（同一 bit md5，新 attempt）：Linux k0 marker PASS（32 B marker_got==marker_want，host/read rc=0）；cfx5 22 槽 176 B 签名全等合约 oracle PASS；registry 14/14 PASS（power/hmon/time/hart/ddr/ptw/pmem/smon/umon 各 attempts=1、EXITBLOCK 0x20026/0）；三次板级 bit md5 一致。⑤ TL 侧修复：rocket-chip `TLSourceShrinker(1 << idBits)` 加在 `TLToAXI4()` 与 `TLWidthWidget` 间（ExtMem/板壳/DigitalTop AXI ID 仍 4 bit），testchipip `SimDRAM.v` ready/valid 握手修复导出；PA RAM 仿真读回 3937/3937、vasticache/vastdcache 读写正确。⑥ 文档/门控：内容更新且 9 门控 + manifests + 结构对账 PASS；可达 FAIL 两路（结构几何 64 组 rc=1；020 旧 bit bind rc=1）均 `cp`+md5 还原后回绿。
**新发现/坑**：① TL 去 LLC 后 `TLMonitor_15` 源错位根因是 MBUS 5-bit source 与 ExtMem AXI idBits=4 不匹配，`TLSourceShrinker(1<<idBits)` 在 TL 侧收窄即可，避免改 AXI ID/板壳/MIG；此前 UserYanker `need_bypass` 试改无效已回退。② `SimDRAM.v` 暴露 ready/valid 寄存器与内部 `mm` tick 握手不同步会导致重复/提前 AW 接收、数据错位及 UserYanker echo 源错；需 reset ready=1、暴露 ready 与 `~reset` 门控、DPI valid 用暴露 ready 门控（仅仿真模型）。③ RocketChip 形 s0 读/ sS1 比较响应使命中 2 拍；WumingCore 每 4 B 指令一次取指 ⇒ 每 16 条指令/块 15 命中（`check_vasticache` 期望与结构断言已改），TrueLRU 无效路优先。④ 单 Linux BootROM 兼容 cfx 板级载荷必须把 `hmon+0x2000` 载荷以 **cfx_power/hypv** 交付（`escape cfx_hmon` 设 cg5 rc0=3/rc1=63/rc3=payload），直接 jump 会留在 cfx_hmon 致 hart-001 `prev_cfx_code`/`cfg` 期望 63 实得 3 且 ddr 失败；旧 power 阶段即此交付。⑤ 板级 runner 必须用当前 `hdl/host` 现建 `dadao_tsi_host`（旧构建无 `--linux-kernel` 会 rc=2）。⑥ Hmon legacy 保存-跳转放在 `hmon+0x500`（rb0 相对存 rb63 到 +0xC28 需 12-bit 立即数）；`hmon_k0` 体 ≤0x500 且 `hmon+0x2000` 在 Linux 链保持零。⑦ `validBits` 动态位选/移位的 1024-bit barrel shifter 使 opt_design 约 32 min 且全设计 200 MHz MIG/AXI 组有 4 条 −0.067 ns 端点；50 MHz 核组仍 +0.528 ns/0 failing，板上通过；若后续需全设计 WNS 正可改位图按 way/组组织（本任务未改架构/容量/频率）。⑧ 综合中 WumingAddRecFN 的 `Synth 8-295` timing loop 与 020 相同（既有），非本件引入。
**遗留问题**：无阻塞；非阻断说明：全设计 200 MHz `clk_pll_i` MIG/AXI 组 WNS −0.067/4 failing（核组 50 MHz +0.528/0 failing，板级通过按用户口径接受 50 MHz）；旧 `bootrom.vast.fpga.img` 资源仍由构建器/历史测试产出但无配置引用。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 hmon_k0 legacy 直接 jump 使载荷停留在 cfx_hmon(3)，板上 hart-001/ddr 期望 cfx_power(63) ⇒ FAIL | ✅已修 | legacy_entry 写 cg5 rc0=3/rc1=63/rc3=hmon+0x2000 后 `escape cfx_hmon` 以 cfx_power/hypv 交付；重出 BootROM hex/补丁并重建 bit | IDL `check_vast_linux_bootrom` 73/73（含 cfx=63 mode=3）；最终 bit 板级 registry 14/14、cfx5 22 槽、Linux marker PASS |
| F2 板级 Linux marker 首跑调用旧 host（无 `--linux-kernel`）rc=2 | ✅已修 | `board/run_board.sh` 每次从 `hdl/host` 现建 `dadao_tsi_host` 到任务私有构建目录 | host `--help` 含 `--linux-kernel`；最终 bit marker PASS、host/read rc=0 |
| F3 `check_vasticache.py` 仍按 8 beat/7 hit、旧结构/4 拍延迟断言 | ✅已修 | 期望改 16 指令/15 命中、命中≤2、缺失≥10；结构断言核 `DescribedSRAM`/bitmap/TrueLRU/无 `tagStore`/`ages`，自检/结构自检同步 | vasticache PASS（12 记录）、self-test 14/0 surprise、structure-test 3/0 surprise |
| F4 docs 仍写 LLC 现役、`WumingVastFPGALinuxConfig`、4 拍/16 KiB/age 列 | ✅已修 | 更新 chipyard README、hdl README、machine-state/latency、firmware README、changelog，并回填 2.14 新 bit/板级数据 | docs 检查 7/7、`check_gewu_rocket_structure.py` PASS |
| F5 `cfx5_maint.S` 宏层 Tiny 地址与 Vast hmon 窗口不符 | ✅已修 | 覆盖 `PROBE_ENTRY/TEST_BUF/TEST_EXITB/TEST_PAD/TEST_DATA/FAULTV/FAULTTAB` 到 hmon | `check_cfx5_maint`: PASS（31 records/131 cache events） |
| F6 源注释/行号变更会使生成 RTL 与已综合 payload 不一致 | ✅已修 | 保持源文件行数与综合 payload 生成源对齐，改动后重生成 gen-collateral 并逐文件 md5 对账 | payload 335 entries 全等、bind 8/8 PASS、fresh gen diff=0 |

### 第 1 轮 reviewer 验收（大改档 ≤90 min；命令一律在仓库根以相对路径执行，输出为本人终端真实结果）

1. 仓库根执行运行期证据目录内 `run.sh` → `SUMMARY: PASS`；分组 `rtl 23 / sim 8 / synth 22 / board 12 / bind 8 / docs 7` = 80 checks，`PHASE gates: rc=0`，9 门控逐项 `rc=0`（patch-tree / source-state / component-changelog / index-blobs / dirs / no-residue / knowledge-refs / tasks / manifests-guard）。**rc=0**
2. 同脚本 `--inject` → `INJECT structure: red_rc=1 green_rc=0 restored=0`、`INJECT old-bit: bind rc=1 (old=6b712c8… new=904063c4…)`、`INJECT new-bit: bind rc=0`、`PHASE restored-all: rc=0`（80 checks PASS）。**rc=0**
3. 主工作树执行同脚本 → `run.sh: refusing to run in the main worktree`，**rc=2**（仓库根判据保护有效）。
4. 独立反例注入三路（`cp` 备份 + md5 前后相等 + 还原回绿，未用 checkout/restore/stash）：① FIRRTL `gewu_dcache_tag_array [8] [128]→[8] [64]` ⇒ `check.py --group structural` **rc=1**、还原 **rc=0**；② `WumingConfigs` 补丁把 pass-through 改回 `WithInclusiveCache` ⇒ `--group rtl` **rc=1**（`Vast base uses pass-through coherence` FAIL）、还原 **rc=0**；③ 板级 bit md5 记录改写 ⇒ `--group bind` **rc=1**、还原 **rc=0**；备份全删，`git status -uall` 仍 24 行、与开工快照逐行一致。
5. 综合/时序亲读报告：设计行 `WNS −0.067 / TNS −0.102 / failing 4 / 335304`；`mmcm_clkout0 0.528 / 0.000 / 0 / 304872`；`clk_pll_i −0.067 / −0.102 / 4 / 29161`；`util_route.rpt` LUT 127433、FF 108870、BRAM 205、DSP 38；bit `8958444` B、md5 `904063c4181f694e96fd3b442d36befc`；`vivado_ddr_50mhz.EXIT=0`、`FLOW_OK freq=50`、DRC `| Error |=0 / Critical Warning=0`；worst 核路径 `core/gewu/runMode_reg[1]_rep → core/memData_reg[56]` 19.255 ns（logic 2.758/route 16.497/37 级）；较 020 记录 LUT −12440、FF −17864、BRAM −52、DSP 0、核组 +0.694→+0.528、全设计 +0.134→−0.067 —— 与完成区逐字一致。
6. payload 绑定：manifest 335 条**全量重算**与当前树 **0 mismatch**，manifest md5 `408f5eb70f70db144fd3c380b53086e3` = 记录 `payload_id 408f5eb70f70`；020/019/007 bit 实测 `6b712c8…`/`8d4fa41…`/`e6f8e1f…` 与交付 bit 均不同。
7. AXI ID 确为 4 bit：板壳 `top_genesys2_vast.v` **零改动**（`git diff` 空）且 `wire [3:0] dut_mem_awid/arid`；生成 `DigitalTop.sv` `output [3:0] mem_axi4_0_{aw,ar}_bits_id`；`DadaoConfigs` `idBits = 4`；变更集内无 IdIndexer / dwidth / clock-converter / MIG 位宽改动；TL 侧 `Ports.scala.patch` = `:= TLToAXI4() := TLSourceShrinker(1 << idBits) := TLWidthWidget(...)`；私有源树 `check-patch-tree` `14 patch set(s), 549 patches OK`、`--source-state` chipyard/testchipip/rocket-chip `base+1 clean=True content=OK`；`hdl/.manifests.toml` 新增 rocket-chip 段与 `series`/补丁文件同批，`check-manifests-guard` PASS。
8. RTL/结构：`WumingVastFPGAConfig` gen-collateral 330 SV 无 `InclusiveCache/TLCacheCork`；FIR `smem gewu_{i,d}cache_tag_array : UInt<43>[8] [128]`、`gewu_*_data_array_0..7 : UInt<64>[8] [128]`、`regreset validBits/dirtyBits : UInt<1024>`、`lruStates : UInt<28>[128]`（I 侧 0 dirtyBits/0 `wb` printf、D 侧有），无 `tagStore/ages`；`WumingVastFPGALinuxConfig`/`fpgaBootROMImage` 仅存于叙述文档、无代码引用；`check_vast_linux_bootrom` 73/73（legacy 分派 cfx=63/mode=3，且零窗口 full handshake 仍进 hmon）；tiny/tinyfpga elaboration rc=0 且无 GewuCache/LLC 实例。
9. 板上（长跑：输入绑定 + 自选抽样）：三处板目录 bit 实测 md5 均 `904063c4…`、size 8958444，远端各 `program*.log` `grep -c 'PROGRAM OK'` = 2（cfx5 1、registry 14、marker 1 全中）；cfx5 签名 176 B 与 `check_cfx5_regs.expected_records` 合约 oracle 逐字节相等；registry **自选 8 例**（time-001/power-001/ddr-001/smon-001/umon-vast-001/ptw-vast-001/pmem-vast-001/hmon-001）以 `board_cfx_run.expected_signature` 现场重算与记录**全等**，`attempts=1`、`EXITBLOCK 0000000000020026…`；marker `marker_want` 按 `contract-linux-boot` boot_info 现场重算 = 记录值且 `marker_got==marker_want`。
10. 独立抽样 `run_arch --cfx 5 --platforms chipyard --case arch-cache-002`（绑本任务私有源树 sim）→ `PASS` **rc=0**；同例默认绑共享源树旧 sim（12-11 构建、0 条 GewuCache 日志）报 `check_cache_rtl: FAIL`（见 F3）。
11. 约束：`sdd/spec`、`sdd/contracts` 零改动；`check_task_number_refs` 0 hits；完成区 7 行、本轮审阅 ≤40 行、无运行期/宿主绝对路径；变更集 24 项与完成区「修改文件」逐项相等；`HEAD=9324658cd…` 未提交；注释无任务号/人名/日期。

**判决：Accepted**（阻断 0）。非阻断 findings：**F1** 全设计 200 MHz `clk_pll_i`（MIG/AXI）组 WNS 由 020 的 +0.134 回退到 −0.067/4 failing——本任务引入（`validBits` 1024 位 barrel shifter），完成区已披露；核组 50 MHz +0.528/0 failing、板上 Linux/registry/cfx5 全过，按用户口径接受 50 MHz，建议另立任务按 way/组织位图复评。**F2** 全量 `make check` 在本 worktree **rc=2**（卡 `check-patch-tree` 53 problems：chipyard 段=本任务未提交补丁集 vs 共享源树 master 态；gem5/musl/wuqing 段=分支基线落后 master；同树在 master 上 rc=0）⇒ 合入前口径、非交付物缺陷；合并须先 rebase 到 master（`merge-base --is-ancestor master <branch>` 现不成立）再 `replay_source.sh chipyard` 后重跑主树口径，完成区只写私有树口径、未写合入后 replay 说明（文档级，architect 收尾补）。**F3** `run_arch` 默认 `--chipyard-sim` 指向共享源树旧仿真器，默认 chipyard 腿即红，建议登记（非本件引入）。**F4** 合并冲突面：`hdl/chipyard/changelog.md` 与本任务书同文件双改（master 已前进 M21/M23/M24 的 gem5/docs/manifests 等改动，与本变更集仅此两处重叠，预计可自动合但须人工核对，squash 前核共享文件无无关删除行）。**F5** 本任务私有源树（约 1.1 G）被证据绑定保留，收尾按 `check-private-dirs` 清理。
