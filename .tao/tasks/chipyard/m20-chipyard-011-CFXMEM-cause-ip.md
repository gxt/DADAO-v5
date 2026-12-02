# m20-chipyard-011: RTL `CFXMEM` 的 `excp_cause_ip` 必须是取指地址（ISS-544）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m19-chipyard-018`（同组件单写者；等其完成/合并）；`spec/contract` 现有语义
**可并行分片**：否
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + Verilator）

## 问题（ISS-544，P1）

`CFXMEM` 的 `excp_cause_ip` 三平台不一致：

- QEMU/gem5：记录**指令地址**（如 `0xffffff00201c`）；
- chipyard RTL：记录**出错的有效地址 EA**（`0x1000`）——`WumingCore.enterMemFault(addr) → enterHmonMem(addr, addr)`。

spec 的 `excp_cause_ip` 是“触发异常的指令地址”，不是 fault EA；三平台必须一致。

## 目标

1. RTL 的 `CFXMEM`（含非 PTW 来源）入口记录改为当前指令地址（`excp_cause_ip`），不再把 `addr` 写进 cause_ip；PTW 路径的 cause_ip 仍按 ADR-0062/契约。
2. 检查 `enterMemFault`/`enterHmonMem`/`enterHmon` 的调用点，避免把 EA 误传到 cause_ip；需要 EA 的地方用 `cause_info`。
3. 探针：构造函数让 `CFXMEM` 在已知 IP 触发，断言 `cg4 rc3`/hmon 帧 cause_ip = 指令地址（不是 EA）；QEMU/gem5 同例一致。
4. 注入：把 cause_ip 改回 EA ⇒ 探针红；`cp`+md5 还原 ⇒ 绿。
5. 与 `m20-chipyard-008` 的 power/架构探针不冲突；不改 `WumingFP`；不综合。

## 验收

- 三平台同例 cause_ip 一致（给 QEMU/gem5/RTL 三个值）；
- `check-patch-tree`（私有树）chipyard 段 0；探针/注入红绿；不改 spec/契约/版本；
- 私有树单 commit、`make_patch` 导出；不提交 git；证据 `run.sh`；完成区 ≤30 行。

## 约束

独立 worktree（分支 `m20-chipyard-011`）；等 018 释放后从 master 起；私有树；`cp`+md5；禁 `pkill -f`；号段 `ISS-m20-590`–`599`。
