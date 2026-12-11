# m22-chipyard-003: D-cache 恢复与 lineStore 可综合化（cfx5 前置）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-fpga-002`（DDR/PA 已验证）、`m22-testcases-006`（cfx4 ptw 已验证）
**可并行分片**：否（核 RTL + FPGA 配置，单写者）
**预估**：16–24 h
**档位**：大改（核 RTL 存储器形态 + 综合，复核 ≤60 min）
**状态**：待开始
**派发条件**：无

## 背景

按 M22「逐个 cfx」，cfx4 已闭环，下一个是 **cfx5 cache**。但 Vast FPGA 平台为先把平台跑起来，用了 `withDcache=false`（`m22-fpga-001`）：FPGA 配置不实例化 D-cache，`cfx_cache_exist=0x1`，D 侧 `cache_ctrl` 是 no-op。

现在 DDR/PA 已通，cfx5 需要恢复 D-cache 与仿真一致，并解决 `lineStore` 的综合问题：

- `WumingCache` 的 `lineStore` 是 Chisel `SyncReadMem`，由 `sLook`（命中写）与 `sFillWait`（行填充写）两个互斥状态各写一次；firtool 生成「两写口 + 异步读」，Vivado 报 `Synth 8-2914 Unsupported RAM template` / `8-5743`，8 个 `ram__7` 黑盒，综合失败（`m22-fpga-001` 的 C 裁定）。
- 用户偏好「直接修代码」，不用载荷 py/shim。

## 目标

1. **RTL 可综合化**：修 `WumingCache` 的 `lineStore`（I/D 共用类，但只改 D 侧形态或统一）：
   - 两个互斥写口合并为**单写口**（W1 优先/状态互斥，语义等价）；
   - 读改**同步读**（1 拍），TileLink/cache FSM 的时序相应调整；
   - 或等价的 Chisel 单写口 `SyncReadMem` 形态；不改 cache 协议/替换策略/维护命令语义。
2. **恢复 D-cache**：`WumingVastFPGAConfig` 改回 `withDcache=true`；移除 `m22-fpga-001` 的旁路块（PTW 与核数据共享 dmem、PTW 优先）与 `cfx_cache_exist=0x1` 特例；Vast 仿真配置不受影响（仍 `withDcache=true`）。
3. **综合/上板**：50 MHz 综合 rc=0，无 `lineStore` 黑盒；记录 LUT/FF/BRAM/DSP、WNS/TNS、DRC、bitstream；`fire` 烧录并跑 cfx5 的基本探针（寄存器面/`cache_exist=0x3`/I/D 使能/维护命令 no-op/合法）。
4. **回归**：Vast/Tiny 仿真生成物变化说明；`run_arch` 代表集、`arch-cache-*`、Tiny 行为不变（或明确差异）。
5. **可达 FAIL ≥2 路**：① 把 `lineStore` 改回两写口 ⇒ 综合报 `8-2914`；② `cache_exist` 位错 ⇒ 板上/仿真红。

## 验收（逐条贴真实 rc/输出）

1. 生成物：FPGA `WumingCore.sv`/`top.mems.v` 无两写口 `split_lineStore_*` 形态（或结构说明）；`make verilog CONFIG=WumingVastFPGAConfig` rc=0。
2. 综合：50 MHz `EXIT=0`/`FLOW_OK`；无 `Synth 8-2914/8-5743`；LUT/FF/BRAM/DSP、WNS/TNS、DRC、bit md5。
3. 板上（`fire`）：`cache_exist=0x3`（I+D）、I/D 使能位、维护命令（invalidate/clean/flush）基本路径、寄存器面读回；`EXITBLOCK`/签名。
4. 回归：`run_arch --cfx 5 --platforms qemu,chipyard`（现有 arch-cache 用例）；Tiny/TinyFPGA 不变；Vast 生成物差异逐项说明。
5. 可达 FAIL ≥2 路（见目标 5）；注入/还原 `cp`+md5。
6. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
7. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-003`；补丁只 `make_patch`。
- 不改 spec/契约；不改 `withPaRam`/DDR/MIG 链（已定稿）；不动 cfx4 的 PTW 语义。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-chipyard-003-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；用户已授权无需在场。
- 完成区不写具体运行期路径。

## 待裁定

- `lineStore` 的改法是「单写口 + 同步读」还是「两写口合并 + 读寄存」，由 engineer 按最小语义等价选；输出必须能推断 BRAM。
- 是否顺带把 I-cache 的 `lineStore` 统一成同一形态（I 侧只读、当前可推断 BRAM）；默认不动 I 侧。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
