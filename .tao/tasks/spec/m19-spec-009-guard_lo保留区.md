# m19-spec-009: `guard_lo` 改为「保留区、不做地址解码」

**模块**：spec
**项目里程碑**：M19
**依赖**：`ISS-m19-005`（用户 2026-12-05 裁定 ①）
**可并行分片**：是（只动 `spec/`）
**预估**：1 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：无

## 背景（用户裁定）

主 SRAM 是**连续 256 KiB、无地址翻译**；spec 现写 `guard_lo`（`+0x38000`，4 KiB）「不映射 ⇒ CFXMEM」与机器模型矛盾——没有地址解码就没有「不映射」。`m19-chipyard-026/027` 的 RTL 按连续窗口实现（写入正常落 SRAM）；QEMU 按 spec 字面用 `ram_guard_*` 人工挖洞，导致 `0x38FF8` 在 QEMU 挂、RTL 不挂（`ISS-m19-004/005`）。

用户 2026-12-05 选 **①**：`guard_lo` 改为**保留区（软件不得使用）**，不做地址解码、访问不报 CFXMEM。

## 目标

1. `spec/Kaiwu` 地址表与 §6.2.1：`guard_lo` 一行改为「保留区（4 KiB），软件不得读写/取指；**不做地址解码，访问按普通 SRAM 行为**」；删除「不映射 ⇒ CFXMEM」表述。
2. 同步 §6.2 相关句子（若有「洞」「不映射」联动）。
3. **不升版本号**（用户未批准升号）；在变更记录追加一条（版本仍 0.4.11）。
4. 不改 `.tao/contracts/`（若 `contract-memory` 等引用该洞，同步文字但不升号）。

## 验收（贴真实 rc/输出）

1. `grep` 证明 `Kaiwu` 中 `guard_lo` 不再有「CFXMEM/不映射」表述；新表述可 grep。
2. 门控：`check-spec-refs/numbering/changelog/purity/codeblocks`、`check-contracts-dir/pending`、`check-manifests-guard`、`check-knowledge-refs` rc=0；`spec/.manifests.toml` sha256 更新。
3. **可达 FAIL**：把「不做地址解码」删掉 ⇒ 断言红；还原回绿。
4. 不改实现/RTL；不提交 git；完成区 ≤15 行。

## 约束

独立 `git worktree`；**不提交 git**。
