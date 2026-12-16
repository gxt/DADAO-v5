# m22-chipyard-024: Wuqing Vast 平台配置与 50 MHz FPGA bit

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-023`（Wuqing Vast 核心接入）已合入；`m22-chipyard-021/022`、`m22-linux-001/002/003/004` 的 Vast 平台/bit/BootROM/semihost 基线可用
**可并行分片**：否（FPGA 配置/综合/板上单写者；与 010 可部分并行但共享 config 改动须协调）
**预估**：8–16 h
**档位**：大改（综合 + 板上，复核 ≤90 min）
**状态**：待开始
**派发条件**：无

## 背景

- 023 负责 Wuqing Vast core 的 VM/TLB/PTW/cache/Gewu Vast 面接入；本任务把 Wuqing Vast 接入实际 FPGA 平台：唯一 Vast FPGA config、50 MHz TSI/DDR/MIG bit、BootROM、semihosting 宿主通道，并做板上最小冒烟。
- 继承 M22 已定口径：Vast 全 profile 用 `WithDadaoIncoherentCoherence`（无系统 LLC）；唯一 `WumingVastFPGAConfig` 使用 `bootrom.vast.linux.fpga.img` + `hmon+0x2000` legacy 兼容入口；Wuqing Vast 不自造第二套 BootROM/Linux 链，直接复用 `bootrom.vast.linux.fpga.img`、TSI→DDR host loader、`dpi_stubs.sv` 的 Vast semihost 邮箱实现与 003 的 Linux 镜像/内核维护口径。
- 当前 `WuqingConfigs.scala` 已由 023 加入 `WuqingVastConfig`（sim 基线；reviewer finding③指出当前缺 `WithDadaoNoAtomicNoInterrupts`，本任务在共享 Wuqing Vast 配置补齐）；本任务新增 **唯一的 `WuqingVastFPGAConfig`**（不保留 `WuqingVastFPGALinuxConfig` 一类冗余 config），并复用/整理 `WuqingVastConfig`。
- 当前 master 的 Vast 平台基线：bit 生产/板级用唯一 `WumingVastFPGAConfig` + `bootrom.vast.linux.fpga.img`（legacy cfx 入口）、无系统 LLC、64 KiB L1、semihost hmon 邮箱、003/004 的镜像/显式 shell 入口；Wuqing 应复用这些平台组件与 003 镜像（内核/ABI 与核无关）做最小板级冒烟，不改 Linux 镜像/BootROM。

## 目标

1. **WuqingVastConfig（sim）**：基于 023 的核心/config 接入 `WithDadaoVastAddressMap`、`WithDadaoIncoherentCoherence`、`WithNoUART/WithNoDebug/WithNoBusErrorDevices/WithSerialTLTiedOff` 等 Vast SoC 公共配置；`WithNWuqingTiles(1, WuqingParams(useVM=true, useCache=true, ...))` 与 Vast BootROM/PA RAM/load Windows/semihost 配置（复用 021/022 语义）；确认 elaborate/生成物包含 PTW/cache/pmem/time 等 Gewu 模块。
2. **WuqingVastFPGAConfig（唯一 FPGA config）**：50 MHz uniform bus（`WithDadaoFPGA50MHz`）+ TSI-over-UART（`WithUARTTSIClient(115200)`）+ Vast FPGA BootROM `bootrom.vast.linux.fpga.img`（复用 Linux BootROM 与 legacy cfx 入口，不新增镜像/第二 config）+ DDR/MIG PA RAM 端口 + pass-through coherence + Vast semihost 宿主通道；复用 `board_vast_linux`/`board_cfx_run`/`board_vast_semihost` 现有板级工具，必要时增加 core/config 选择参数（最小改动、不破坏 wuming 路径）。
3. **50 MHz bit**：用 `WuqingVastFPGAConfig` 在 server208（或空闲节点）做全实现（`--route-dir RuntimeOptimized`；place/synth 按当前最优流程），记录 50 MHz 核组/全设计 WNS/TNS/资源/关键路径、bit 大小/md5/payload；绑定当前 Wuqing Vast RTL；若复用 021/022/003 基础只改 config 不改变已有 Gewu RTL，须在完成区说明差异与 bit 绑定。
4. **板上最小冒烟**：新 bit 在 `fire` 新 attempt（Board 锁）上跑最小 Wuqing Vast payload：优先复用现有 Linux marker（`board_vast_linux` 的 marker/`marker_kernel_k0_vast.S` 或 003 的 boot image 最小脚本）验证 `power → hmon_k0 → smon_k0 → Wuqing kernel` 能进入;并跑 Wuqing Vast 基础 cfx/权限/semihost 冒烟（与 `010` 的 RTL 测试口径对应）；失败留现场；完整 Linux shell 由 `m22-linux-005` 负责。
5. **测试入口**：让 `run_arch`/chipyard driver 或 Wuqing 专用脚本能选择 `WuqingVastConfig`（或 sim config 名称/参数），供 010 和后续任务复用；不破坏默认 wuming 平台选择。
6. **可达 FAIL ≥1 路**：如旧/未绑定 Wuqing bit、错误 config/缺 PTW 配置或篡改期望 ⇒ 检查/板上红；`cp`+md5 还原后绿。证据脚本（运行期证据目录内 `run.sh`）：config/elab、综合/bit 绑定、板上冒烟、门控、注入。
7. **文档/门控**：更新 `hdl/chipyard/README.md`/`changelog.md`、相关 Wuqing 文档最小事实；不改 `sdd/spec`/`sdd/contracts` 语义与版本；`check-patch-tree`（私有源树）/`--source-state`、9 门控+manifests rc=0；完成区 ≤30 行、不写运行期路径；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. `WuqingVastConfig`/`WuqingVastFPGAConfig` elaborate/`make verilog` rc=0；Tiny 配置不回归；生成物核对 Vast 地址图/无 LLC/PTW/cache/Gewu 面齐全；无多余 Wuqing linux 专用 config。
2. 50 MHz 综合/实现：EXIT/FLOW_OK、50 MHz 核组/全设计 WNS/TNS/资源/关键路径、bit 大小/md5/payload；bit 绑定当前 RTL；与 021/022/003 基线比较说明差异。
3. 板上新 attempt：bit 本地=板端 md5；Wuqing Vast marker/最小启动与基础 cfx/semihost 冒烟结果（逐项 PASS/失败现场）；Board 锁/重烧记录完整。
4. 测试入口可跑 Wuqing Vast sim config（贴命令/rc）；可达 FAIL ≥1 路（注入→红→还原→绿）。
5. 门控 9+manifests+patch-tree/source-state rc=0；完成区≤30 行、无运行期路径、不提交 git；变更集对账与给 010/005 的交接说明。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-024` + `make_patch`；板级按 `Process-07`：JTAG 烧录可远程自动，上下电/拔插/复位须用户确认；Board 锁；server208/fire 与其它任务串行。
- 不改 `sdd/spec`/`sdd/contracts` 语义与版本号；不改共享 `Gewu*` 内部语义（需要时由 023 统一处理）；不改 Linux 镜像/镜像工具（除非 config 选择必需的最小适配并披露）。
- 不新增第二 Vast FPGA config/BootROM；复用 `bootrom.vast.linux.fpga.img` 与既有 semihost/TSI 实现；Tiny 保持可用。
- 新文件落点沿现有 `chipyard config` 补丁树、`hdl/tools/chipyard/`、`tdd/unit/host/`；临时目录 `/tmp/opencode/m22-chipyard-024/`；完成区不写运行期路径。

## 待裁定

- 若 Wuqing Vast 需要与 Wuming Vast 不同的 BootROM/TSI/semihost 行为（预期不需要），先停下说明，不自行建第二 config；50 MHz 失败按既有口径留现场并报告（不自行降频/改容量）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
