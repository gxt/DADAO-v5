# m22-chipyard-002: Vast ExtMem + SimDRAM + loadmem（与 Rocket 同构）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-infra-001`（fesvr 大端补丁树，已验证）
**可并行分片**：否（SoC 配置 + 仿真装载链，单写者）
**预估**：16–24 h
**档位**：大改（SoC 内存端口 + 仿真后端，复核 ≤60 min）
**状态**：待开始
**派发条件**：`m22-infra-001` 已验证

## 背景

用户 2026-12-10 裁定：Vast 与 Rocket 同构——PA RAM 走 `ExtMem`（AXI4 外部内存），仿真后端 `SimDRAM`、FPGA 后端 MIG；`+loadmem` 走 fesvr/SimDRAM（`+loadmem_be`）。

现状：
- `WithDadaoVastAddressMap` 把 PA RAM 作为 `BankedScratchpad`（TL 从设备，TLRAM）挂在 MBUS；
- `ExtMem`/`ExtTLMem` 被显式设为 `None`（`m16-chipyard-007`）；
- `WumingLoadMem` 是自研 loader，写 TL 窗口；`m16-chipyard-007` 记录了 TL→AXI 单拍写断言与 fesvr 双端问题。

本任务把 SoC 侧切到 Rocket 同构；FPGA MIG 是下一件 `m22-fpga-002`。

## 目标

1. **SoC 端口**：DADAO 的 Vast SoC 类混入 Rocket 的 `CanHaveMasterAXI4MemPort`（或等价），在 SoC 内例化 `TLToAXI4`，顶层暴露 `MEM_AXI4`。
2. **地址图**：`WithDadaoVastAddressMap` 设 `ExtMem = Some(MemoryPortParams(base=0, size=1 GiB, ...))`、`ExtTLMem = None`；从 `BankedScratchpadKey` 移除 `kaiwu-vast-pa-ram`；PA `[0,1 GiB)` 与 `WumingVastParams.paRamBase/paRamSize` 契约不变。
3. **仿真后端**：`WumingVastConfig` 的仿真 harness 由 `WithBlackBoxSimMem` 自动接 `SimDRAM`；Vast 的 `+loadmem_be` 走 fesvr/SimDRAM（大端）；Tiny 继续用 `WumingLoadMem`（SRAM），行为不变。
4. **多 master**：核、PTW、pmem DMA 等经 MBUS/TLXbar 汇聚到 `TLToAXI4`；`WithExtMemIdBits` 按并发调；不得丢请求/死锁。
5. **回归**：Vast arch/inst 代表集、Tiny/TinyFPGA 生成物与行为不变（除 Vast 的 ROM/内存端口必要差异，需逐项说明）。

## 验收（逐条贴真实 rc/输出）

1. `make verilog CONFIG=WumingVastConfig` rc=0，顶层出现 `MEM_AXI4`（或等价 AXI4 端口）；`ExtMem`/`ExtTLRAm` 配置生效；PA 不再由 `kaiwu-vast-pa-ram` 提供。
2. Vast `+loadmem_be` 装载一个大端 ELF 到 PA/SimDRAM：rc=0、`entry` 正确、回读字节一致；Tiny `+loadmem` 仍走 `WumingLoadMem`、行为不变（贴对照）。
3. `run_arch`/`run_inst` 的 Vast 代表集在 SimDRAM 后端上 PASS；Tiny 回归 PASS；跨平台签名一致。
4. **可达 FAIL ≥2 路**：① PA 越界（`[1 GiB, …)`）⇒ 拒绝/错误，不回绕；② `+loadmem` 不带 `_be`（或回退大端）⇒ 大端 ELF 加载失败；`cp`+md5 还原后绿。
5. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-002`；补丁只 `make_patch` 导出。
- 不改 `spec/`/契约；不改 Tiny 的 SRAM/loader 语义；不动 cfx5/D-cache。
- 仿真与 FPGA 共用同一 `MEM_AXI4` 端口；FPGA MIG 不在本任务。
- 完成区不写具体运行期路径。

## 待裁定

- `WumingLoadMem` 对 Vast 是否完全停用（PA 在 SimDRAM），还是保留一个兼容路径；默认停用 Vast、Tiny 保留。
- `ExtMem` 的 `idBits`/outstanding 初值（按 master 数：核/PTW/pmem DMA，未来 Ethernet 预留）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
