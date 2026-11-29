# m20-linux-002: linux async_trap.S 读序（先刷新 cg15 再读现场）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-001`（cfx/PTW 迁移已完成；非阻塞）
**可并行分片**：否（linux 组件写者）
**预估**：2–4 h（含私有树 rebuild + K 系门控）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景（ISS-m20-015）

`components/linux/patches/arch/dadao/kernel/async_trap.S.patch` 读序与 master 相反：

- 第 2 步（约 L114-118）：`set.rb rb4, dadao_async_cause_ip` + `ld.o` 读 `frame.ip`；`set.rb rb4, dadao_async_prev_mode` + `ld.o` 读 `frame.status` —— **早于**从 `cg15` 刷新。
- 第 4 步（约 L133-157）：`cfx2rd cfx_hart, cg15, rc0/rc1/rc2/rc4` 读入口记录，**覆盖** `dadao_async_prev_mode`/`dadao_async_prev_cfx`/`dadao_async_cause_ip`/`dadao_async_src_frame` 全局。

故第 2 步读到的是**上一异步入口的旧值**（cg15 尚未刷新）。master 是先刷新 cg15 再读。`m20-linux-001` 复核确认
K6 红集非本件引入（master 48/68、本件 50/68、交集 18、本件独有 0），不阻断，但读序可能导致异步现场取旧值。
处置：与 master 对齐为先刷新 cg15 再读现场，或加 K6 异步探针现场断言。

## 目标

1. `async_trap.S` 改为**先刷新 cg15 入口记录（第 4 步）再读 `frame.ip`/`frame.status`（第 2 步）**，与 master 对齐；`frame.ip`/`frame.status` 取当次异步入口的 `cause_ip`/`prev_mode`。
2. K6 异步探针加现场断言（异步入口后 `frame.ip`/`frame.status` == cg15 刷新值，负控可达 FAIL）。

## 范围（真源与落点）

- `components/linux/patches/arch/dadao/kernel/async_trap.S.patch`（改 patch 源，不直接改工作源码树）。
- K6 探针（`tests/unit/linux/` 或 `tools/linux/` 对应断言脚本）。
- `components/linux/changelog.md`、本任务书。

## 约束

1. 独立 worktree（分支 = `m20-linux-002`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
2. 私有树：`tools/infra/private_source.sh linux m20-linux-002` → 改补丁 → 删源树 → fetch → apply_series → `build-linux`；判据 `check-patch-tree` linux 段 0 problem + K 系门控（`check-linux-k0/k1/k2/k5/k6`）。
3. 不改 qemu/gem5/RTL/LLVM/spec/契约；期望值以 `DADAO-12 §5.2/§5.3` + `ADR-0061`（异步帧）为准。

## 验收（逐条贴真实 rc）

1. 修复前复现：异步入口后 `frame.ip`/`frame.status` 取旧值（留真实输出/探针）。
2. 修复后：K6 异步探针断言 `frame.ip`/`frame.status` == cg15 刷新值 PASS；`check-linux-k6`（及受影响 K 系门控）rc=0。
3. `check-patch-tree` linux 段 0 problem；`check-component-changelog` rc=0。
4. **可达 FAIL ≥1 路**：注入把读序改回（先读后刷新）⇒ 探针红；`cp`+md5 还原重建回绿。
5. 基线红判据：K6 红集若属基线（master 48/68），证据按「与基线逐行相同」登记 KNOWN-RED，不假绿。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
