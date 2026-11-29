# m19-chipyard-006: 移除 Kaiwu-Tiny 的 L2 / 一致性存储

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-fpga-001`、`m19-chipyard-005`
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：待开始

## 背景

`m19-fpga-001` 实测 `WumingTinyConfig` 的 BRAM 占用 **200/445**，其中 **132 tiles** 是 `coh_wrapper/l2`（4 bank InclusiveCache，`nWays=8`、`512 KiB`）。它来自 chipyard 默认 `AbstractConfig`（`AbstractConfig.scala:124` 无条件 `WithInclusiveCache`），不是 Tiny 的需要。

用户 2026-11-28 裁定：**Kaiwu-Tiny 无外存/DRAM、单核，不需要任何 cache**。

## 目标（方案 1：保留总线拓扑，去 L2 存储）

1. 在 `WumingTinyConfig` 追加一个 DADAO 自有片段（`DadaoConfigs.scala`），把 `SubsystemBankedCoherenceKey.coherenceManager` 换成 `CoherenceManagerWrapper.incoherentManager`（纯 `TLNameNode` 直通，无存储/缓冲，已确认实现）。
2. **不改 Vast**：`WumingVastConfig` 仍保留 L2（Vast 将来上 DDR 需要一致性）；Vast 的 BRAM/资源不受影响。
3. SRAM/hmon 仍在 **MBUS**（`busWhere = MBUS` 不变），TSI 路径 `FBUS → SBUS → MBUS → SRAM` 结构不变。
4. L2 控制地址不再映射：在组件 README 记一句「Tiny 无 L2，`L2ControlAddress` 访问 ⇒ unmapped」，不改软件。

## 验收（逐条贴真实 rc）

1. 功能等价：改前 RTL 钉为 oracle，`tests/inst` 代表例 + `swym`/`div` 等与改前**逐值相等**（禁止同源自比）；Verilator 跑通 `power → hmon → 应用`。
2. 资源：重跑综合（同 `m19-fpga-001` 方法、`-directive runtimeoptimized`、节点三台），BRAM tile **应 ≈68**（64 主 SRAM + 4 hmon）；给 LUT/FF/DSP 与 **50 MHz、100 MHz 两档 WNS**（用户 2026-11-29：目标 100 MHz）。
3. TSI/加载路径：`+loadmem` 与 SerialTL 结构不变（不要求上板），确认 harness binder 未因拓扑改动而失效。
4. `check-patch-tree`（私有树）chipyard 段 0 problem、`check-component-changelog` rc=0。
5. **可达 FAIL ≥2 路**：① 把 coherenceManager 改回 L2 ⇒ BRAM 回到 200、资源断言红；② 把 SRAM 误挪到 SBUS ⇒ 地址/加载断言红；均 `cp`+md5 还原回绿。
6. 不改其它指令语义、不改 spec、版本号未升、不接板。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-006` 的私有树，共享树只读；综合可派 `server207/208`、`zzx-NF5280`；完成区不写具体 `.work/**` 路径。
