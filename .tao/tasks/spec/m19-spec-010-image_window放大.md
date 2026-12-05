# m19-spec-010: Tiny `image_window` 放大到 200 KiB（0x3_2000）

**模块**：spec
**项目里程碑**：M19
**依赖**：`m19-spec-009`、`m19-testcases-018`（堆布局）
**可并行分片**：是（只动 spec/）
**预估**：1 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：无

## 背景（用户 2026-12-05 裁定）

主 SRAM 已确认 **256 KiB**；现 `image_window = 0x2_0000`（128 KiB）太小：`m20-testcases-061` 查明 picolibc 7 例 FP 测试镜像 **145–197 KB**，QEMU/gem5 装载即拒（`outside the image window`），而 chipyard/板级因不检查窗口而“能跑”。

用户裁定：**放大 image_window**。

## 目标

1. `spec/Kaiwu` 地址表与 §6.2.1：
   - `ENTRY` / image window 行：`0x2_0000` → **`0x3_2000`（200 KiB）**，窗口覆盖 `+0x2000`–`+0x33FFF`；
   - 说明 `+0x34000`–`+0x37FFF` 保留给堆（与 `tests_freestanding_tiny.lds` 的 `__heap_end=0x38000` 一致），`+0x38000..0x38FFF` 为 `guard_lo` 保留区（spec-009）。
2. `spec/.manifests.toml` sha256 更新；**不升版本号**（0.4.11），变更记录追加条目。
3. 复核取值依据：当前最大镜像 197,440 B（`test-cpow`）= 0x30340，200 KiB 留 7.2 KiB 余量；>200 KiB 的镜像不支持，由装载器拒绝。

## 验收（贴真实 rc/输出）

1. grep 显示 `image_window` 为 `0x3_2000`，窗口范围文字一致；旧值 0x2_0000 不再作为现行值（历史变更记录可保留）。
2. 门控：`check-spec-refs/numbering/changelog/purity/codeblocks`、`check-contracts-*`、`check-manifests-guard`、`check-knowledge-refs` rc=0。
3. **可达 FAIL**：改回 0x2_0000 ⇒ 断言红；还原回绿。
4. 不改实现；不提交 git；完成区 ≤15 行。

## 约束

独立 `git worktree`；**不提交 git**。
