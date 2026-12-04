# m19-qemu-004: 删除 QEMU 的 `ram_guard` 人工洞（随 spec-009）

**模块**：qemu
**项目里程碑**：M19
**依赖**：`m19-spec-009`（guard_lo 改保留区）、`ISS-m19-004/005`
**可并行分片**：是（只动 `components/qemu`）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：spec-009 裁定已落（用户已裁 ①）

## 背景

`components/qemu/patches/target/dadao/cpu.c.patch` 按旧 spec 字面给 Tiny 配了 `ram_guard_offset = DADAO_TINY_GUARD_LO_OFF` / `ram_guard_size`，在 `tlb_fill` 把 `0x38000..0x39000` 判为洞（且 16 KiB 页粒度导致漏检）。用户 2026-12-05 裁定：**guard_lo 是保留区，不做地址解码**，QEMU 应与连续 SRAM 一致。

## 目标

1. 删除/置零 `ram_guard_offset/size` 与 `tlb_fill` 中的洞判定（Tiny profile）；相关注释同步。
2. 回归：写/读 `0x38FF8`、`0x39000` 均正常（与 RTL 一致）；`m19-testcases-018` 的 canary 若放 `0x38FF8` 也不再挂（可顺带验证，但不必改 018）。
3. 五例/代表集回归：`trap_semihosting`、arch 4 例、inst 子集不变。
4. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/`changelog`/`index-blobs` rc=0。

## 验收（贴真实 rc/输出）

1. `grep` 证明 qemu 补丁中 `ram_guard` 逻辑已删/置零；`0x38FF8` 写读正常（给 QEMU 探针输出）。
2. **可达 FAIL**：恢复洞判定 ⇒ 写 `0x38FF8` 变 CFXMEM/超时；还原回绿。
3. 回归：`trap_semihosting` 正反向 + arch 4 例 rc=0。
4. 关闭 `ISS-m19-004`（`ISS-m19-005` 由 spec-009 关闭）。
5. 不改 RTL/spec；不升版本号；不提交 git；完成区 ≤20 行。

## 约束

独立 `git worktree`；**不提交 git**；与 spec-009 并行（不同目录）。
