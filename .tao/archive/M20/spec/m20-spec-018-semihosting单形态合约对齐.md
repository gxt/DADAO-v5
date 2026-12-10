# m20-spec-018: semihosting 交付机制对齐「Tiny 单形态」

**模块**：spec
**项目里程碑**：M20
**依赖**：`m19-chipyard-030`（semihosting 单形态收敛，已验证并归档）
**可并行分片**：否（一处合约 + 台账）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（只改 `.tao/contracts/` 与台账；不动 spec 正文——见「待裁定」）

## 背景（用户 2026-12-07 指出）

用户指出：`contract-semihosting §1` 仍写「**仿真实现层译码短路 / FPGA 经 hmon 转发**」两形态，而 `m19-chipyard-030`（2026-12-05 用户裁定「chipyard DPI 短路方式只是过渡」）之后 **Tiny 已是单形态**：仿真与 FPGA 走同一条 `trap` → hmon → `tohost`/`fromhost` 路径，`semiHostShortCircuit` 已从 core config 删除（任务书完成区：`grep semiHostShortCircuit components tests tools` = 0）。

真实分布是**三种实现、一套 ABI**：

- **Tiny**（chipyard 仿真与 FPGA 相同）：`trap cfx_hmon` → hmon 向量 → `cfx_hmon` 转发四步 → `tohost`/`fromhost`；返回经 `escape cfx_hmon`（`excp_escape_ip = cause_ip + 4`）。
- **Vast**：其 hmon 无 tohost 转发器，仍 `semiHostDirect=true`（直答）。
- **QEMU/gem5**：模拟器不跑 BootROM，直接应答。

原「两形态」把 Tiny 的仿真与 FPGA 当成两种机制，已与实现不符。

## 改动（已完成）

`.tao/contracts/contract-semihosting.md`：

1. `§1` 的「交付机制两形态」改写为「交付机制（同一 ABI，按平台实现不同；Tiny 已单形态）」，逐平台写清 Tiny / Vast / QEMU·gem5；
2. `§4` 返回机制按平台重排：Tiny 经 hmon `escape`；Vast/模拟器直答、`IP += 4`、无 `escape`；
3. `§5` 退出后行为按平台重排：Tiny 允许返回放核轮询；Vast/模拟器停机；
4. 文末索引表 §1/§4/§5 三行同步；
5. 版本记录追加 `2026-12-07` 条，写明「合约版本不变（0.8.4，随 spec 已发布版本）」。

## 验收（真实输出）

1. `make check-contract-spec-facts` ⇒ `PASS`（A 类双侧抽取一致；代码无可执行手抄漂移）；
2. `make check-knowledge-refs` ⇒ `PASS`；
3. `make check-contracts-pending` ⇒ `PASS`（所有待定标记均带 ADR-/ISS- 指针）；
4. `grep -c "两形态" contract-semihosting.md` ⇒ 仅剩 **1** 处，位于 2026-12-04 的历史版本记录条目（历史不改写）；
5. 文本事实与本仓实现一致：`components/chipyard` 的 `semiHostShortCircuit` 计数为 0（`m19-chipyard-030` 完成区已核）。

## 正文同步（已完成，版本号不动）

用户 2026-12-07 裁定「**不必动版本号**」⇒ `spec/Kaiwu-测试机运行环境.md` 就地改写、**版本仍 0.4.11**：

- `4.1` 判定表：两行「仿真交付 / FPGA 交付」改为「**Tiny 交付（仿真与 FPGA 相同）**」+「**直答交付（Vast / QEMU / gem5）**」；
- `5` 引子与 `5.1` 判定节：删「仿真译码短路」表述，改为 Tiny 单形态 + Vast/模拟器直答；「hmon 转发四步」限定为 Tiny；
- `5.4` 返回机制、`5.5` 停机：按 Tiny / 直答两种形态重排（Tiny 经 hmon `escape` 回 `trap+4`；直答 `IP += 4`、无 `escape`）；
- `6.4` 与 trap 通道关系、`6.2.1` 的 `SYS_EXIT` 返回放核段：同步为 Tiny / 直答；
- 变更记录 0.4.11 段新增条目，注明「内容改，版本仍 0.4.11（用户 2026-12-07）」；
- `spec/.manifests.toml` 的 sha256 更新为 `c3fd9828…`。

## 补充验收

- `check-spec-changelog` / `check-spec-drift` / `check-contract-spec-facts` / `check-spec-purity` / `check-spec-numbering` / `check-manifests-guard` / `check-knowledge-refs` / `check-contracts-pending` **全 PASS**；
- `grep "译码短路"` 在 `spec/Kaiwu-测试机运行环境.md` 只剩历史变更记录条目（不改写）。
