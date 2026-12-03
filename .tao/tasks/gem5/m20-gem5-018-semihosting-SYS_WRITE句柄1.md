# m20-gem5-018: gem5 semihosting SYS_WRITE(handle 1) 不达 console（ISS-m20-190）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-gem5-016`、`m20-gem5-017`（`components/gem5` 单写者串行；016 的 PA 直通是 `SYS_WRITE` 缓冲指针可读的前提）
**可并行分片**：否（`components/gem5` 单写者）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min；组件 semihosting 改动 + 三平台验证）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + qemu/RTL 三平台对照）

## 背景（ISS-m20-190，P2；qemu 侧已修，本件只修 gem5）

semihosting `SYS_WRITE(handle 1)` 在 `qemu-system-dadao` 与 gem5 不落 chardev（`SYS_WRITEC` 正常、chipyard RTL 正常）。**qemu 侧已由 `m20-qemu-005` 修复**（`SYS_WRITE(1)` 落 chardev、与 RTL 逐字节一致），并把 gem5 同因登记为「后续 gem5 任务」——本件即该任务。gem5 现码：`BaseSemihosting` 只占位 `files[0]`，`SYS_WRITE` 走通用 `callWrite(1)` ⇒ `EBADF`（`src/arch/dadao/semihosting.cc` 的 `calls` 表把 `SYS_WRITE` 指向 `&Semihosting::callWrite`）。

## 范围

1. 按 `contract-semihosting §3` 对齐 handle 语义：句柄 1 = stdout/console sink（与 qemu `common_semi_std_out`、RTL `init_gfiles()` 同口径）。落点 `src/arch/dadao/semihosting.cc`：预开 0/1/2，或对**未打开**的 1/2 回退到 DADAO console sink（`get_guestfd` 命中已打开句柄时以打开者优先，避免抢占 `SYS_OPEN(":tt")` 后的句柄，参照 m20-qemu-005 的「不占号位」结论）。
2. 三平台验证：qemu（已修，验证不回退）、gem5（本件修）、chipyard RTL（oracle，逐字节一致）。
3. 不改 `contract-semihosting`；qemu/RTL 零改动。

## 验收

1. gem5 上 `SYS_WRITE(handle 1)` 落 console：去回落探针 gem5 console 非 0 B，且与 chipyard RTL 同一消息逐字节一致（qemu 亦一致）。
2. `check-patch-tree`（私有树）gem5 段 0 problem；私有树 base+1；不提交 git；证据 `run.sh`；完成区 ≤30 行。
3. 注入：关掉 handle 1 的 console 回退 ⇒ gem5 console 0 B 复现（红）；`cp`+md5 还原 ⇒ 非 0 B（绿，贴真实 rc）。

## 约束

独立 worktree（分支 `m20-gem5-018`，从 016/017 起 stacked）；私有 gem5 树；`cp`+md5 还原；不写共享源树；不提交 git；证据脚本固定名 `run.sh`；新 issue 号段 `ISS-m20-650`–`659`（派单口径）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
