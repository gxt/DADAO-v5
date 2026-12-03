# m19-gem5-008: Tiny FS 装载路径写 SRAM 握手字（VERSION/MAILBOX）

**模块**：gem5
**项目里程碑**：M19
**依赖**：`m19-fpga-005`（`cfx_power` 轮询放核）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：待开始
**派发条件**：gem5 组件写者空闲时派（与 M20 的 gem5 任务串行）

## 背景

`m19-fpga-005` 让 `cfx_power` 按 spec §6.2.1 轮询 `VERSION`/`MAILBOX` 才放核。gem5 的 `fs_workload.cc::initState` 只写 BootROM 与应用，**头区不写** ⇒ 仿真停在轮询。

用户 2026-12-03 裁定：三个仿真平台装载器都写握手字。

## 目标

1. `src/arch/dadao/fs_workload.cc` 的 `initState`：在写完 BootROM 与应用之后、`resetThread` 之前，对 **Tiny**（`!isNode`，与既有判定一致）向 `p_sram_base + 0x0000` 写 8 B 大端 1、向 `+0x0100` 写 `0xDADA_0000_0000_ADAD`。
2. **顺序**：payload → `VERSION` → `MAILBOX`。
3. 不影响 Vast/`isNode` 路径与 K0 profile。

## 验收（逐条贴真实 rc/输出）

1. Tiny 上跑一个应用（`tests/inst` 某例，FS profile）**不带预置**：能放核并跑完（`SYS_EXIT`），给 rc 与签名。
2. 读回验证 `SRAM[0x00]=1`、`[0x100]=magic`（可在 gem5 侧加临时打印，或读 dump）。
3. Vast/`isNode` 不变：既有 Tiny/Vast 用例 rc 与签名不变。
4. **可达 FAIL ≥2**：① magic 改一字节 ⇒ 停在轮询（m5 超时、无 `SYS_EXIT`）；② 顺序颠倒 ⇒ 同样停；均 `cp`+md5 还原回绿。
5. 门控：`check-patch-tree`（gem5 段）、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs` rc=0。
6. 不改 spec/契约、不升版本号、不接板；证据脚本 §5a' 两态；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有 gem5 树（`tools/infra/private_source.sh gem5 m19-gem5-008`），共享树只读。
