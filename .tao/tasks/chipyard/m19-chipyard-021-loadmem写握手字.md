# m19-chipyard-021: `+loadmem` 写 SRAM 握手字（VERSION/MAILBOX）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-fpga-005`（`cfx_power` 轮询放核）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：待开始

## 背景

`m19-fpga-005` 让 `cfx_power` 按 spec §6.2.1 轮询 `VERSION`/`MAILBOX` 才放核。但 chipyard 的 `+loadmem`（`WumingLoadMem.cc`）只按 ELF `PT_LOAD` 写，**SRAM 头区 `[0x00]`/`[0x100]` 没人写** ⇒ 仿真会停在轮询。

用户 2026-12-03 裁定：**三个仿真平台（QEMU/gem5/chipyard）的装载器都写握手字**，不加编译期开关。本任务是 chipyard 那一腿。

## 目标

1. `generators/dadao-wuming/src/main/resources/wuming/csrc/WumingLoadMem.cc`：
   - 识别 Tiny：`windows.size()==1 && entry == base + 0x2000`（与现有 Tiny 判定一致）
   - 在应用 payload 的写 op **之后**、readback 之前，追加两条写 op：`SRAM+0x0000 = 1`（`VERSION`，8 B 大端）、`SRAM+0x0100 = 0xDADA_0000_0000_ADAD`（`MAILBOX`，8 B 大端）
   - **顺序红线**：必须是 app payload → `VERSION` → `MAILBOX`；**不能**把这两个字塞进 `std::map image`（会排到 app 之前）
2. 不改 Vast/K0 路径：用 `bootrom_required`/`windows.size()==1` 之类条件限定；Vast 不动。
3. 日志：`+loadmem` 的 `stream`/`verify_bytes` 计数会 +2/+16，如实更新期望（不要为凑旧数字去掉 readback）。

## 验收（逐条贴真实 rc/输出）

1. `make verilog CONFIG=WumingTinyConfig` 后跑一个 Tiny 应用（如 `tests/inst` 某例）**不带任何预置**：仿真**能放核并跑完**（有 `SYS_EXIT`），证明握手字写入了；给出 rc 与签名。
2. 顺序可证：日志里 app 写 op 在 `VERSION`/`MAILBOX` 之前；`SRAM[0x00]=1`、`[0x100]=magic` 在 readback 中验证。
3. Vast 不变：`WumingVastConfig` 生成物与既有回归逐字节/rc 相同。
4. **可达 FAIL ≥2**：① 把 `MAILBOX` 改一个字节 ⇒ 仿真停在轮询（无 `SYS_EXIT`、超时）；② 把两字顺序颠倒（先 MAILBOX 后 VERSION）⇒ 同样停（power 只在两者齐备后放核）；均 `cp`+md5 还原回绿。
5. 私有树 `check-patch-tree` chipyard 段 0、`--source-state` base+1 clean、`check-component-changelog`、`check-index-blobs` rc=0。
6. 不改 spec/契约、不升版本号、不接板；证据脚本 §5a' 两态（任务 worktree rc=0 / 主工作树 cwd rc=2）。
7. 完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有树（`tools/infra/private_source.sh chipyard m19-chipyard-021`），共享树只读；综合按需（本任务以 RTL 仿真为准）。
