# m19-infra-004: 共享 Tiny/Vast Verilator sim 重建与 BootROM md5 同步

**模块**：infra
**项目里程碑**：M19
**依赖**：`m19-chipyard-025`（新 BootROM `cf101a80…`）已合入
**可并行分片**：否（共享源树/构建）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：`m19-qemu-004` 与 `m19-integ-005` 合入后（避免组件构建冲突）

## 背景（`m19-integ-005` 复核实测）

共享 chipyard 的 Tiny/Vast Verilator sim 内嵌固件与 canonical 不一致：

- Tiny：共享 sim `d89f7267…` ≠ canonical `cf101a80…`（窗口 8192 B 差 507 B）
- Vast：共享 `51f62459…` ≠ `b56439fd…`
- 连带：`check_tiny_hmon` **1/306 FAIL**（`tests/unit/gem5/tiny_hmon/expected.yaml` 的 `shared_bootrom_md5` 与实际不符）

原因：`m19-chipyard-025` 改了 BootROM（`bootrom.tiny.hex.patch`），共享源树已 replay，但 sim 未重新 elaborate/编译。

## 目标

1. 在共享树（主工作树动作）重建 **Tiny** 与 **Vast** 的 `WumingTinyConfig`/`WumingVastConfig` Verilator sim（`make verilog` + `make CONFIG=...`），记录 md5。
2. 同步 `tests/unit/gem5/tiny_hmon/expected.yaml` 的 `shared_bootrom_md5`（Tiny）与任何 Vast 对应项。
3. `check_tiny_hmon` 回到 **306/306 PASS**；`m19-integ-005` 的四方回归在共享 sim 上不再需要私有 sim。
4. 节点一致性：把新 sim/BootROM 产物按 `sync_node_artifacts.sh` 同步（或用「commit+补丁集+工具链版本+单例冒烟」判等价）。
5. 记录重建消耗与 md5（sim、BootROM）；更新 `nodes.md`（若涉及）。

## 验收（贴真实 rc/输出）

1. 两个 sim 的 md5、内嵌 BootROM md5 == canonical；`bootrom_guard` 检查 ok。
2. `check_tiny_hmon` 306/306 PASS；`trap_semihosting` 四方（含共享 sim）rc=0。
3. 节点同步后的单例冒烟（1 例）通过。
4. 不改 RTL/spec/测试源码（只重建与 expected 同步）；不升版本号；不提交 git；完成区 ≤20 行。

## 约束

共享树构建；与组件补丁任务串行（QEMU/gem5 任务期间不做）。
