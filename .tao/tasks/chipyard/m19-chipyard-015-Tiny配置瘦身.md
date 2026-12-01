# m19-chipyard-015: Tiny 配置瘦身（去 TL 原子自动机 + CLINT + PLIC）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-006`
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：待开始

## 背景与用户结论

层级利用率（`m19-integ-002` 的 50 MHz routed）显示 Tiny 里有三块「没有用户」的默认件：

- **TL 原子自动机**（cbus 416 LUT + pbus 415 LUT + 398 FF）：服务 TileLink AMO；本 ISA **没有 AMO**，LR/SC 是核内保留 + 普通 load/store，不经过它
- **CLINT**（88 + 耦合器 105 LUT、165 FF）：RISC-V 定时器/IPI；Tiny 的定时器由 `cfx_hart cg16` 覆盖
- **PLIC**（32 LUT、51 FF）：外设中断聚合；Tiny 的异步源走 `cfx_uart`/`cfx_pmem`/`cfx_hart` 的 `cg16` + `cfx_hart cg15` 入口，不经 PLIC

用户 2026-12-01 结论：**Kaiwu-Tiny 去掉这三块，Vast 保持默认**。

## 目标

1. **去 atomics**：Tiny 配置里 `PeripheryBusKey` 与 `ControlBusKey` 的 `atomics = None`；Vast 不变。
2. **去 CLINT/PLIC**：Tiny 配置里 `CLINTKey`/`PLICKey` 置 `None`（或等价），并处理由此产生的悬空中断源（如 chipyard `TLUART` 的 `intout`），不得让 elaboration 失败；Vast 不变。
3. 保留 `cfx_uart` 路径说明：**它不依赖 PLIC**（中断走 `cfx_uart cg16` → `cfx_hart cg15`）；本任务不实现 `cfx_uart` RTL，只在 README/任务书注明。
4. `TLUART` 暂保留（上板控制台候选）；其中断线若不接 PLIC 需显式 tie-off 并记录「Tiny 无 PLIC，TLUART 中断不可用，控制台按轮询」。

## 验收（逐条贴真实 rc）

1. **Elaboration**：`make verilog CONFIG=WumingTinyConfig` rc=0；Vast `make verilog CONFIG=WumingVastConfig` rc=0 且层次中仍有 CLINT/PLIC/atomics。
2. **层级核对**：Tiny 的 `report_utilization -hierarchical` 中 **0 处** `TLAtomicAutomata`/`CLINT`/`TLPLIC`；给 LUT/FF/BRAM/DSP 与改动前（78,963 LUT / 38,494 FF）的差值。
3. **功能**：`tests/inst` 代表例、LR/SC 用例、特殊 0 号、FMA/cs/stm、`check_arith/fma/mul/fpcvt/div` 全绿；LR/SC 打 SRAM 不受影响。
4. **负例**：访问原 CLINT/PLIC 地址 ⇒ unmapped/错误（不是静默别名）；对 UART 地址发 TL 原子 ⇒ 不支持/错误。
5. **可达 FAIL ≥2 路**：① 把 atomics 加回 ⇒ 层级断言红；② 把 PLIC 加回 ⇒ 层级断言红；`cp`+md5 还原回绿。
6. 综合 50/100 MHz（candidate 口径，按 `Process-07 §5c` 私有树载荷 + 节点目录；server208 若被占用用 207/zzx），给 WNS 与资源；节点目录用完即清。
7. `check-patch-tree`（私有树）chipyard 段 0；不改 spec/契约、版本未升、不接板。
8. 完成区写清「Vast 未受影响」的证据（Vast 地址图/层级对比）。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-015` 的私有树，共享树只读；综合按 `Process-07 §5c`；完成区不写具体 `.work/**` 路径。

## 合并顺序

`m19-chipyard-006`（移除 L2）先合入；本任务在其后，避免 `DadaoConfigs` 并行冲突。
