# m22-chipyard-023: Wuqing Vast 核心接入（VM/TLB/PTW 与 L1 cache）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-021/022`、`m22-linux-001/002/003/004` 均已合入 master；本任务可派单
**可并行分片**：否（wuqing RTL/Gewu 核接口单写者）
**预估**：16–24 h
**档位**：大改（RTL/Gewu/核接入，复核 ≤90 min）
**状态**：待开始
**派发条件**：无

## 背景

- rtl-wuqing 已在 Kaiwu-Tiny 上验证完成（M21 归档）；当前 `WuqingParams` 仍硬编码 Tiny-only：`require(!useVM && !useCache)`，`useVM/icache/dcache` 固定为 None；`WuqingGewuParams` 只配 `cfx_hmon`/`cfx_power`（加测试用 `cfx_hart`）；`WuqingTile` 只有取指/访存两个 TileLink 主口，无 `GewuCache`/`GewuPtw`/`GewuPmem`/`GewuTime` 等 Vast 面。
- M22 已有可复用的共享 Gewu 实现：`GewuFile`、`GewuPtw`（TLB/walker/PTE 缓存）、RocketChip 形 64 KiB/侧 `GewuCache`（命中 2 拍、TrueLRU）、`GewuPmem`、`GewuTime` 等；Vast 无系统 LLC、pass-through coherence（021 已定）；Vast `hmon_k0`/`smon_k0`、Linux ABI、semihosting 宿主通道和外部 initramfs 镜像链已在 M22 打通。
- 本任务只做 **Wuqing core 的 Vast RTL 接入**（仿真可 elaborate/跑通），不建 FPGA bit、不改 Linux 镜像/宿主链；FPGA bit/板上冒烟归 `m22-chipyard-024`，Vast RTL 覆盖率归 `m22-testcases-010`，Linux 启动归 `m22-linux-005`。
- 当前 master 已合入 003/004：Wuming 已能在 Vast FPGA 启动 Linux 到 shell（bit `d05fb2a5…`/vmlinux `61f85ccc…`/minifs 425 applets，显式 `fpga-linux-shell` 入口可用）；003 的 `GewuFile` 异步入口 `intr.valid&&ack` 同拍 `runMode/curCfx` 修复、`cfx_cache` supv 权限/内核 cache 维护、smon_k0 DMA 修复等共享基线与 021（去 LLC、64 KiB L1）均已落地；Wuqing Vast 应复用这些 Gewu/BootROM/镜像链，不重复实现。

## 目标

1. **放开 Tiny-only 参数并保持 Tiny 不回归**：`WuqingParams` 允许 `useVM=true/useCache=true`；`WuqingParams` 的 Vast 配置接入 Vast 地址图/PA RAM/load windows（复用 `WithDadaoVastAddressMap`/`WithDadaoIncoherentCoherence`，不引入系统 LLC）；Tiny 配置仍 require 无 VM/cache，生成物/行为不回归。
2. **核内取指/访存接入 VM/TLB/PTW/缓存**：按 `docs/core-wuqing-microarch.md` + 共享 `GewuPtw`/`GewuCache` 接口（ADR-0069 D3）接：
   - 取指路径接 I-cache（64 KiB/侧，RocketChip 形、命中 2 拍）与 PTW/翻译；`s0/s1/s2/fq`、outstanding fetch/redirect 与 PTW 查询协同；
   - MEM 单次访存/迭代器接 D-cache（64 KiB/侧，write-back/write-allocate，PTW 第二请求口）、PTW/walker 与同步 `cfx5` clean/invalidate/flush 维护（all/单行/区间，PA 区间语义）；PTW 页表访问/页表写入可见性按 003 的 cache 维护规则；
   - 页权限/异常（PTWFAULT/CFXMEM/CFXPERM/MALIGN 等）在 WB 提交边界保持精确；核内窗口（SRAM/hmon/BootROM/cfx）与内存窗口路由按 Vast/Tiny 既有口径；
   - 缓存/PTW 访问与核内 `cfx2rd/cfx2rc` 单 `addr` 端口仲裁保持 Gewu 协议；不复制/私改 Gewu 内部实现（共享模块需要的最小通用扩展须在完成区/待裁定说明）。
3. **Vast Gewu cfx 面**：`WuqingGewuParams` 增加 Vast profile：按 `sdd/spec/Kaiwu` 的 Vast 实现集（cfx0/2/3/4/5/15/32/61/62/63；cfx33 blk 按 FPGA 现有范围不实现/配置化）配置 `GewuFile` 寄存器行、复位/权限/supv 权限面，接入 `GewuPmem/Time/Uart` 端口预留与 `GewuPtw/Cache` 状态；hmon/smon/kernel 启动链所需权限与 `GewuFile` 接口保持一致。
4. **验证桥接准备**：提供 `WuqingVastConfig`（sim 基线）或在 `WuqingConfigs` 中可 elaborate 的 Vast 配置（供 024 扩展 FPGA 配置、010 跑测试）；确保 `make verilog`/elaboration 无 error，Vast 生成物具备 PTW/cache/PMEM/TIME 等 Gewu 模块。
5. **可达 FAIL ≥1 路**：例如把 Vast 配置误改回 `require(!useVM)`/缺 PTW/D-cache 维护错误 ⇒ elaboration/结构或功能测试红；`cp`+md5 还原后绿；保留证据脚本（运行期证据目录内 `run.sh`）。
6. **文档/门控**：最小更新 `docs/core-wuqing-microarch.md`/`hdl/chipyard/README.md`/`changelog.md` 的 Vast 接入事实；不改 `sdd/spec`/`sdd/contracts` 语义与版本号；`check-patch-tree`（私有源树）、`--source-state`、9 门控 + manifests rc=0；完成区 ≤30 行、不写运行期路径；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. `WuqingVastConfig`/Tiny config 均能 elaborate；Tiny/TinyFPGA 生成物与行为不回归（列出对照）；Vast 生成物中 `GewuPtw`/`GewuCache`/`GewuPmem`/`GewuTime`/GewuFile 连接与参数可核。
2. VM/PTW/cache/cfx5 维护/cfx 权限的 RTL 结构/功能基本验证通过（可编写或沿用最小 chipyard smoke；完整 Vast 代表集归 `m22-testcases-010`）；关键接口/参数表与 `docs/core-wuqing-microarch.md`/ADR-0069 对照。
3. 可达 FAIL ≥1 路（注入→红→`cp`+md5 还原→绿）；`run.sh` 默认/注入 rc=0。
4. 门控 9 项 + manifests + `check-patch-tree`/`--source-state`（私有源树口径）rc=0；未改 sdd/spec/contracts、未提交 git；完成区 ≤30 行、无运行期路径。
5. 变更集与完成区「修改文件」逐项对账；给出给 024/010/005 的接口/配置交接说明。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-023`，补丁只 `make_patch`；不提交 git。
- 不改 `sdd/spec`/`sdd/contracts` 语义与版本号；不改 Linux BootROM/semihosting guest ABI/镜像（归 003/005）；不新增第二 Vast FPGA config（024 负责唯一 `WuqingVastFPGAConfig` 规划）。
- 复用共享 `dadao-gewu` 模块，不造私有 wrapper/私有 Gewu 接口；Tiny 行为不回归；现有 `WuqingTinyConfig`/`WuqingTinyFPGAConfig` 保持可用。
- 新文件落点：chipyard 生成器补丁按现有 `dadao-wuqing`/`chipyard config` 树；测试/驱动若要临时落点沿现有 `hdl/tools/chipyard/`、`tdd/unit/host/`；不新建无关目录。
- 临时目录 `/tmp/opencode/m22-chipyard-023/`；完成区不写运行期路径/宿主绝对路径；代码注释不写任务号。

## 待裁定

- 若 Vast 接入需要共享 `Gewu*` 模块新增通用参数/端口（影响 wuming/已有测试），先记录最小接口方案；若触及 Gewu 语义/契约变更停下请示，不私自改共用行为。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
