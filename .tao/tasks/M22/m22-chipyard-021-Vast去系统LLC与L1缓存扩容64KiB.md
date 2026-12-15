# m22-chipyard-021: Vast 去系统 LLC 与 L1 I/D cache 扩至 64 KiB

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-linux-001`（TSI→DDR 装载与 Linux BootROM，已合入）、`m22-chipyard-020`（上一代 cfx 50 MHz bit，将被本任务新 bit 取代）
**可并行分片**：否（chipyard 配置/RTL + 综合 + 板级单写者）
**预估**：8–16 h
**档位**：大改（RTL/config + 综合 + 板上，复核 ≤90 min）
**状态**：待开始
**派发条件**：无

## 背景

- 用户 2026-12-15 裁定：**Kaiwu-Vast 不需要系统 LLC**；把 Vast 统一改为 `WithDadaoIncoherentCoherence`（pass-through coherence root，去系统 LLC），并把 **L1 I-cache / D-cache 暂定各扩到 64 KiB**。
- 规范依据：`sdd/spec/Kaiwu §6.3` 与 `contract-linux-boot` 明写 `cache / LLC | 不引入、不假设一致性`；`DADAO-12` DMA 与 D-cache 不做硬件一致性（软件 `clean`/`invalidate`）；`cfx_llc` 已从规范删除；`GewuLlc` 仅端口预留、无数据面；Wuming 核/PTW/pmem/TSI 主口只发非一致 `Get`/`PutPartial`，无 `Acquire`/probe。
- 历史原因：Vast PA RAM 改 AXI4 `ExtMem` 后，Rocket 默认 `broadcastManager` 的 `TLMonitor` 对 AXI4 ExtMem 响应报错，先前用 `WithInclusiveCache(ctrlAddr=None, capacityKB=256)` 作现成 coherence root；`m22-linux-001` 因既有 LLC FPGA 路径在大流 TSI 写入/回读时出现 32 B 块级置换/重复，临时新增 `WumingVastFPGALinuxConfig`（`WithDadaoIncoherentCoherence` + Linux BootROM）作为规避，既有 `WumingVastConfig`/`WumingVastFPGAConfig` 仍带 LLC。
- 用户 2026-12-15 追加裁定：**BootROM 应使用 `bootrom.vast.linux.fpga.img`**；`bootrom.vast.fpga.img` 只是中间阶段性测试产物，**不应保留单独的 config**。因此 `WumingVastFPGAConfig` 直接采用 Linux BootROM 镜像，删除 `WumingVastFPGALinuxConfig` 类；旧 `bootrom.vast.fpga.img` 作为历史/中间产物保留（或仅保留旧 bit 证据），不再被任何配置引用。
- 现状 L1 几何：`GewuCacheGeometry` 默认 `sets=32, ways=8, lineBytes=64`（16 KiB/侧）；`WumingCore`（icache）与 `WumingMemUnit`（dcache）用默认值；数据阵列是 `SyncReadMem`、tag/valid/dirty/LRU 是 `RegInit(VecInit(...))`；`indexBits+offsetBits=11<16`（64 KiB 页内 VIPT 无别名）。目标 64 KiB/侧 = `sets=128, ways=8, lineBytes=64`（indexBits=7 + offsetBits=6 = 13 < 16；tagBits=43）。

## 目标

1. **Vast 统一去系统 LLC**：让所有 Vast 配置（`WumingVastConfig` 仿真、`WumingVastFPGAConfig` cfx FPGA、`WumingVastFPGALinuxConfig`/替代配置）都用 `WithDadaoIncoherentCoherence`（pass-through `TLNameNode`，无 `InclusiveCache`/`TLCacheCork`/LLC 控制设备/LLC 存储）；Tiny 保持现状；生成物中不再出现 `InclusiveCache.sv`/`TLCacheCork.sv`（结构断言可核）。
2. **配置去重（单一 Vast FPGA 配置）**：把 `WithDadaoIncoherentCoherence` 移入 `WumingVastBaseConfig` 的 Vast 路径；`WumingVastFPGAConfig` 改用 `bootrom.vast.linux.fpga.img`（`linuxFpgaBootROMImage`/等价单一字段），**删除** `WumingVastFPGALinuxConfig` 类与多余的 linux 专用 config；旧 `bootrom.vast.fpga.img` 不再被任何配置引用（中间测试历史产物）。不得改动 Linux BootROM 的协议/行为或 `m22-linux-001` 的板级启动链语义。
3. **L1 缓存 64 KiB/侧**：把 Vast I/D 两个 `GewuCacheGeometry` 实例改为 `sets=128, ways=8, lineBytes=64`（64 KiB/侧）；确认 VIPT 无别名、tag 位宽/维护扫描/替换/LRU 逻辑全参数化；`cfx_cache` 维护 `all`/单行/区间在新几何下正确；Tiny 仍不实例化 cache。
4. **测试更新**：更新受几何影响的 Vast cache 驱动/期望/表生成器（如 `hdl/tools/chipyard/{i,d}cache/*`：现有 32 组/6 位组索引假设需扩到 128 组/7 位索引，仍验证同组 8 路、LRU 淘汰、跨组不干扰、命中不访存/写回时机）；更新 `tdd/arch/cache` 的 cfx5 寄存器/维护用例若受几何影响；不得改 `sdd/spec`/`sdd/contracts` 语义与版本号（capacity 本身由实现决定；若发现规范冲突停下写待裁定）。
5. **综合/bit 与板上回归**：在 server208（或空闲节点）以唯一的 `WumingVastFPGAConfig`（Linux BootROM）做 50 MHz 全实现（`--route-dir RuntimeOptimized`），记录 50 MHz 核组与全设计 WNS/TNS/资源（LUT/FF/BRAM/DSP）/关键路径/bit md5/payload；板上用 `tdd/unit/host/board_vast_linux.py`（marker 模式，Linux BootROM 链）验证新 bit（通过即接受 50 MHz；失败留现场）。旧 `board_cfx_run` 载荷依赖 `bootrom.vast.fpga.img` 的 step5 hmon+0x2000 路径，不再作为单一最终配置的板级入口；cfx5/PTW/pmem 功能仍须在 `run_arch`/chipyard RTL 仿真回归，若要旧 cfx 载荷在新 bit 复跑先停下说明方案。若 50 MHz 或资源不可接受，**保留数据停下请示**，不自行降 L1 容量或降频。
6. **可达 FAIL ≥1 路**：例如恢复 LLC 或把 I/D 几何改回 32 组 ⇒ 结构/几何/cf5 测试红；`cp`+md5 还原后绿。提交证据脚本（运行期证据目录内 `run.sh`：RTL/几何、综合/bit 绑定、板上、门控、注入）。
7. **文档**：更新 `hdl/chipyard/README.md`、`hdl/chipyard/changelog.md`、`docs/core-gewu-machine-state.md`（去掉“系统级 LLC 256 KiB”为现役的描述；L1 改为 64 KiB/侧；`GewuLlc` 保留为未实例化/预留并说明）；其它相关文档如被引用同步；完成区 ≤30 行、不写运行期路径。

## 验收（逐条贴真实 rc/输出）

1. 配置/生成物：Vast 三 profile（或去重后的配置）gen-collateral 无 `InclusiveCache.sv`/`TLCacheCork.sv`；`WumingVastConfig`、`WumingVastFPGAConfig`、Linux 配置均能 elaborate；Tiny/TinyFPGA 生成物不回归（或说明无变化）。
2. L1 几何：`GewuCacheGeometry`/Vast I/D 参数为 128 sets × 8 ways × 64 B；结构/几何断言通过；现有 `tdd/arch/cache`（cfx5 寄存器/维护）、`hdl/tools/chipyard/{i,d}cache` 及代表性 `run_arch --cfx 4,5,32`（qemu/chipyard）rc=0，失败项按新几何修正并给真实输出。
3. 综合/时序：EXIT/FLOW_OK、50 MHz 核组/全设计 WNS/TNS/资源/关键路径、bit 大小/md5/payload；量化相对 020 bit（LLC 256 KiB、L1 16 KiB）的 BRAM/FF/LUT/WNS 变化。
4. 板上：新 bit（单一 `WumingVastFPGAConfig` + Linux BootROM）、新 attempt、bit 绑定一致；`board_vast_linux.py` marker PASS 与失败现场；cfx5/PTW/pmem 等 RTL/chipyard 仿真回归 PASS；至少一路可达 FAIL（注入→红→`cp`+md5 还原→绿）。
5. 文档/门控：相关文档/changelog 更新；9 门控 + manifests + 结构/几何检查 rc=0；`check-patch-tree`（私有源树）+ `--source-state` 说明；完成区 ≤30 行、无运行期路径；不提交 git。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-021`，补丁只 `make_patch`；不提交 git。
- 不改 `sdd/spec`/`sdd/contracts` 语义与版本号；不改 Linux semihosting/host ABI/BootROM 行为（除非任务书允许的最小配置去重）；不改 Tiny 行为。
- 板级按 `Process-07`：烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认；Board 锁；与其它综合/板级任务串行。
- 新文件落点：测试/表沿现有 `hdl/tools/chipyard/{i,d}cache/` 与 `tdd/arch/cache/`；脚本/证据按现有运行期约定；不新建无关目录；注释只写事实/契约，代码中不写任务号。
- 完成区不写运行期路径/宿主绝对路径。

## 待裁定

- 无（按用户 2026-12-15 裁定：单一 `WumingVastFPGAConfig` 用 `bootrom.vast.linux.fpga.img`，旧 cfx BootROM 仅历史中间产物、不留 config；旧 cfx 载荷板级路径不复用，若需复跑另议）。
- L1 64 KiB 为暂定目标；若 50 MHz 综合/板上失败或资源不可接受，保留数据停下请示（可讨论 32 KiB/改 tag 存储/频率，不自行决定）。注意 RocketChip L1 的 tag 阵列本是 `DescribedSRAM`/`SyncReadMem`，本设计 tag/age 用寄存器是为组合读简化；64 KiB 下若 FF/时序吃紧，可评估把 tag/age 改为 RAM/LUTRAM（可能增加流水级/命中拍数）并在待裁定报告。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
