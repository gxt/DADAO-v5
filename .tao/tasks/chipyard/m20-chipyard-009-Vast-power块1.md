# m20-chipyard-009: Vast RTL 的 cfx_power cg6 块 1（SRAM）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m19-chipyard-016`（已完成）、`m20-spec-006`（几何/口径已定）
**可并行分片**：**是（用户 2026-12-02 裁定）**：私有 `private_source.sh chipyard <task>` 树、**不综合/不跑 Vivado**，可与 `m19-chipyard-018` / `m20-chipyard-010` 并行；合并顺序由主会话串行
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地（chipyard 私有树 + Verilator）

## 背景

`m20-spec-006` 已把机型几何收敛：`cfx0` 无内部空间（umon 是内存窗口保留区）、`machine.yaml` 的 `cfx_sram` 不含 umon、Vast 的 `cfx_power` 有 **8 KiB SRAM**（块 1，`start 0x3ff_0000_0000`、`size 0x2000`、`R|W|X`、`desc 0x3`）。QEMU/gem5 与 `arch-power-001` 已按此对齐；**Vast RTL 还只描述了块 0（BootROM）**，`WumingParams.scala` 注释仍写「how to describe both windows awaits the spec ruling」——裁定已下，需落地。

## 范围

1. `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch`（及 `WumingCoreParams`/`GewuCfxParams` 如只支持单块）：为 `cfx_power` 增加**块 1 = SRAM**（`powerBase/powerSize` 已有；`start=0x3ff_0000_0000`、`size=0x2000`、`attr=R|W|X`、`desc=0x3`）；块 0 保持 BootROM（`desc=0x5`、`attr=R|X`）。Tiny 不设 power SRAM（1–15 全 0）。
2. 若 `GewuCfxParams` 只支持一个空间块，按最小改动支持两块（只给 power 用），不动其它 cfx。
3. 验证：
   - 用 chipyard 私有树构建 Vast 仿真器；跑 `arch-power-001` 的 chipyard 腿（若 `ISS-m20-303` 的 180 s 超时仍在，改用一个最小 cg6 探针读 power 块 0/1 并断言 8 个字段）；
   - 与 `machine.yaml`/Kaiwu §3 逐字段核对；不改 `arch-power-001` 的期望（那是 `m20-spec-006` 的 F 已定的 39 槽）。
4. 不改 spec/契约/QEMU/gem5/测试期望；不修 `ISS-m20-303` 的超时（另行）。

## 验收

- RTL 的 power cg6：块 0 = BootROM、块 1 = SRAM（字段与 machine.yaml/Kaiwu 一致）；Tiny 全 0；
- 至少一个可复查的 RTL 证据（`arch-power-001` chipyard 腿 PASS，或最小 cg6 探针 PASS + 注入撤块 1 ⇒ 红、`cp`+md5 还原 ⇒ 绿）；
- `check-patch-tree`（私有）chipyard 段 0 problem；`check-knowledge-refs` rc=0。

## 约束

- 独立 worktree（分支 `m20-chipyard-009`）；不提交 git；组件构建用 `private_source.sh chipyard m20-chipyard-009`；共享树只读；Vivado/综合不入本件。
- 还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内 `run.sh`。
- 新 issue 用 `ISS-m20-440`–`449`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
