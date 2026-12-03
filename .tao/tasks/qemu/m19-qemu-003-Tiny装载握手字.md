# m19-qemu-003: Tiny 装载路径写 SRAM 握手字（VERSION/MAILBOX）

**模块**：qemu
**项目里程碑**：M19
**依赖**：`m19-fpga-005`（`cfx_power` 轮询放核）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：待开始
**派发条件**：qemu 组件写者空闲时派（与 M20 的 qemu 任务串行）

## 背景

`m19-fpga-005` 让 `cfx_power` 按 spec §6.2.1 轮询 `VERSION`（`SRAM+0x0000`，8 B=1）与 `MAILBOX`（`SRAM+0x0100`，8 B=`0xDADA_0000_0000_ADAD`）才放核。QEMU 的 `dadao_machine_init` 目前**不写头区**，且旧 mailbox 常量还停在 `0x0020` ⇒ 一合入就停在轮询。

用户 2026-12-03 裁定：三个仿真平台装载器都写握手字。

## 目标

1. `hw/dadao/dadao-machine.c` 的 `dadao_machine_init`：在 Tiny 两个分支返回前，各调用一次新增的 `dadao_tiny_release_handshake(prof)`：
   - 用 `dadao_wr_be64`（或等价大端写）向 `SRAM+0x0000` 写 1、向 `SRAM+0x0100` 写 `0xDADA_0000_0000_ADAD`
   - **顺序**：先 `VERSION` 后 `MAILBOX`
2. `target/dadao/cpu.h` 里旧的 `0x0020` mailbox 常量改正为 `0x0100`（若无人使用则删除或注明退役）。
3. 不影响 Vast/K0 路径与其他机器。

## 验收（逐条贴真实 rc/输出）

1. Tiny 上跑一个应用（`tests/inst` 某例）**不带预置**：能放核并跑完（`SYS_EXIT`），给 rc 与签名。
2. 读回验证：测试里读 `SRAM[0x00]=1`、`[0x100]=magic`（或 `qemu` 的 monitor 读取）。
3. Vast/K0 不变：既有 Vast 用例 rc 与签名不变。
4. **可达 FAIL ≥2**：① mailbox 改一字节 ⇒ 停在轮询（超时、无 `SYS_EXIT`）；② 顺序颠倒 ⇒ 同样停；均 `cp`+md5 还原回绿。
5. 门控：`check-patch-tree`（qemu 段）、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs` rc=0。
6. 不改 spec/契约、不升版本号；证据脚本 §5a' 两态；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有 qemu 树（`tools/infra/private_source.sh qemu m19-qemu-003`），共享树只读。
