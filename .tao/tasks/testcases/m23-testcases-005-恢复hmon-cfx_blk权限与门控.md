# m23-testcases-005: 恢复 hmon_k0_vast.S 的 cfx_blk 权限 + 永久门控

**模块**：testcases
**项目里程碑**：M23
**依赖**：`m23-testcases-003`（最初补入该行）、`m22-testcases-001`（重写 BootROM，丢行）
**可并行分片**：否（单源 + 门控）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`m23-testcases-003` 在 `tests/ee-vast/hmon_k0_vast.S` 的 `OPEN_SUPV_ALL` 块加了 `OPEN_SUPV_REGS cfx_blk`（内核 `cfx_blk` 驱动的 BootROM 前置）。`m22-testcases-001`（BootROM 无表生成链与固件）重写该文件时**丢掉了这一行**（master 已确认 `grep` MISSING）；`m23-userland-003` 用 `boot.py --hmon-src` 启动时首次访问 `cfx_blk` 即 `CFXPERM`。

当前 K6 使用新生成的长 BootROM（`.hex`），仍 111/111；但 `hmon_k0_vast.S` 是 `--hmon-src`/测试路径的源，必须与实现范围一致，且需要门控防再次丢失。

## 目标

1. 在 `tests/ee-vast/hmon_k0_vast.S` 的 `OPEN_SUPV_ALL` 块恢复 `OPEN_SUPV_REGS cfx_blk`（位置与 `m23-testcases-003` 一致：cfx_time 之后、cfx_power 之前）；若 `m22-testcases-001` 的生成链有新源，改**生成链源**并同步生成物，保证最终固件含该行。
2. **永久门控**：在现有门控（`check-inst-asm` 或 K6 的固件断言）中加一条「`hmon_k0_vast.S`（或生成源）含 `OPEN_SUPV_REGS cfx_blk`，且 `OPEN_SUPV_ALL=0` 负例不含」；门控必须可达 FAIL（删行即红）。
3. 回归：`check-linux-k0` 146/146、`check-linux-k6` 111/111、`check-inst-asm`/`check-arch-self-test` rc=0。

## 验收标准（逐条贴真实 rc/输出）

1. `grep` 命中 `OPEN_SUPV_REGS cfx_blk`（位置正确；`OPEN_SUPV_ALL=0` 反汇编 0 处）。
2. 新增门控 rc=0；删该行 ⇒ 门控红并指名；`cp`+md5 还原后回绿。
3. K0/K6 rc=0（111/111）；`check-inst-asm`/`check-arch-self-test` rc=0。
4. 用 `boot.py --hmon-src` 跑 `m23-userland-003` 的最小启动路径（或等价权限探针）⇒ 不再 `CFXPERM`。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tests/ee-vast/**` 与门控脚本；不改内核/QEMU/gem5/userland/spec；不 commit/push；临时目录 `/tmp/opencode/m23-testcases-005/`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
