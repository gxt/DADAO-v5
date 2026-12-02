# m20-chipyard-012: canonical `build-bootrom` RTL 腿 strip/window（ISS-480）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m19-chipyard-018`（同组件单写者）；`m20-chipyard-011` 之前/之后均可，串行
**可并行分片**：否
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树）

## 问题（ISS-480，P3）

`make build-bootrom` 的 canonical RTL 腿在 `m20-gem5-013` 后仍红：未 strip 的 hmon ELF 为 7248 B，越过 `0x2800`–`0x4420` 的可用窗口。`m20-chipyard-010` 用入库的 `llvm-strip --strip-all` 后 hex 绕过，但 canonical 构建仍失败。

## 目标

- 让 `build-bootrom` 的 RTL 腿对 hmon ELF 统一 `llvm-strip --strip-all`（或等价）后再收进窗口；Tiny/Vast 两配置都按实际窗口。
- 不靠放宽/重排窗口掩盖；如果必须改窗口，给实际段大小依据并同步 tests。
- 验证：`make build-bootrom` rc=0；RTL hmon 可启动/探针过；`check-patch-tree` 私有树 chipyard 段 0。
- 注入：去掉 strip ⇒ 原 7248 B 超窗红；`cp`+md5 还原 ⇒ 绿。
- 不改 `WumingFP`；不综合；不改 spec/契约/版本。

## 验收

- `make build-bootrom` rc=0（两配置）；探针/注入红绿；私有树 base+1、`make_patch` 导出；不提交 git；证据 `run.sh`；完成区 ≤30 行。

## 约束

独立 worktree（分支 `m20-chipyard-012`）；等 018 释放后从 master 起；私有树；`cp`+md5；禁 `pkill -f`；号段 `ISS-m20-610`–`619`。
