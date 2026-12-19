# ADR-0067: ABI 0.9.5——stat64 与类型口径修订 + `__int128` 支持

**状态**：Accepted
**日期**：2026-12-03
**决策者**：用户（2026-12-03 裁定 0.9.5，不升 1.0；2026-12-03 逐条确认 D1–D6）
**关联**：`ADR-0031`（其 `D6`「`i128` 不支持」由本 ADR `D5` 反转，**不就地改正文**）、`m20-spec-013`（0.9.5 落点）、`m20-infra-026`（stat64 实现）、`m20-infra-025`（ABI 类型宽度审计，前置盘点）
**规范/文档落点**：`spec/DADAO-21 §2.1/§2.2/§传参/§返回值`、`.tao/contracts/contract-abi §1.7/§6.3`、`spec/DADAO-11`（AEE↔ABI 互锁版本）、`.tao/contracts/contract-syscall`（版本行）、根 `README.md` 版本表

## Context

DADAO 原生 64 位（LP64：`long`/指针/`size_t` 8B）。spec/契约现状存在若干与主流 LP64 不一致或限制过严处：

- `struct stat` 家族类型（`nlink_t`/`blksize_t`/`blkcnt_t`/`ino_t`/`dev_t`/`off_t`）宽度未统一 64 位；
- `size_t` 文字写作 `unsigned long long`（`spec/DADAO-21 §2.1`、`contract-abi §1.7`）；
- 聚合体一律「至少 8 字节对齐」（`spec/DADAO-21 §2.2`）；
- enum 固定 4B（`spec/DADAO-21 §2.1` 表）；
- `__int128` 被 `contract-abi §6.3` 与 `ADR-0031 D6` 判「不支持」。

用户 2026-12-03 裁定发布 **0.9.5**（不升 1.0），一次性收敛：① 与主流 LP64 对齐的三 ISA 一致项；② DADAO 限制放宽（`__int128` 支持）；③ 版本号 0.9.4 → 0.9.5。

## Decision

### D1 `struct stat` 家族 64 位

- `nlink_t` / `blksize_t` / `blkcnt_t` / `ino_t` / `dev_t` / `off_t` 统一 **64 位**（三家 LP64 一致），相应结构大小/偏移随之更新。
- 落点：`spec/DADAO-21 §2.1`（类型宽度口径）+ `contract-abi §1.7`（基础数据布局）；实现由 `m20-infra-026` 在 kernel UAPI / musl / picolibc 落地。

### D2 `size_t` 文字口径

- `size_t` 明确为 `unsigned long`（8B，LP64）；`unsigned long long` 作兼容说法保留（同为 8B，等价）。

### D3 聚合对齐

- 聚合体由「至少 8 字节对齐」改为「**按成员自然对齐；ABI 结构单独规定 8B**」。

### D4 enum 宽度

- enum 默认 **4B**；值域需要时（超出 32 位可表示范围）**8B**。

### D5 `__int128` 支持

- `__int128` 由「不支持」改为「**支持**」：参数 / 返回 / `va_arg` **读满两槽**（高半偶号槽、低半奇号槽）、**16B 对齐 / 偶数槽起**。
- 反转 `contract-abi §6.3` 与 `ADR-0031 D6` 的「不支持」；其半字顺序/槽位规则（高半偶号槽、低半奇号槽、16B 对齐）沿用既有 16 字节值规则，不另立。
- **不就地改 `ADR-0031`**；待本 ADR `Accepted` 后由主会话在 `ADR-0031 D6` 加「由 ADR-0067 反转」注记。

### D6 版本号 0.9.4 → 0.9.5（互锁版本组）

- `spec/DADAO-11`（AEE）、`spec/DADAO-21`（ABI）、`.tao/contracts/contract-abi`、`.tao/contracts/contract-syscall` 与根 `README.md` 版本表**五处一起升 0.9.5**（AEE↔ABI 互锁组内版本必须一致；contract-syscall 随 ABI 册版本线）。

## 实施落点（0.9.5）

- **D1**：`spec/DADAO-21 §2.1`（`struct stat` 家族 64 位）+ `contract-abi §1.7`。
- **D2**：`spec/DADAO-21 §2.1`（`size_t` = `unsigned long`）+ `contract-abi §1.7`。
- **D3**：`spec/DADAO-21 §2.2`（自然对齐；ABI 结构 8B）。
- **D4**：`spec/DADAO-21 §2.1`（enum 默认 4B，值域需要时 8B）。
- **D5**：`spec/DADAO-21 §2.1` / `§3.2.3` / `§3.2.4` / `§3.3` / `§3.4.1` + `contract-abi §6.3`。
- **D6**：`spec/DADAO-11` / `spec/DADAO-21` / `contract-abi` / `contract-syscall` / 根 `README.md` 版本表 → 0.9.5。

> 本 ADR 已于 2026-12-03 经用户逐条确认 D1–D6，状态 `Accepted`；已在 `ADR-0031 D6` 加「由 ADR-0067 反转」注记（不改其正文）。

## Consequences

- `m20-spec-013` 按 D1–D6 落 spec/契约；`m20-infra-026` 按 D1 实现 stat64。
- `ADR-0031 D6` 的「不支持」判定被反转（不改其正文，仅加注记）；半字顺序/槽位规则沿用。
- AEE↔ABI 互锁版本一致约束收紧到 0.9.5；`check-spec-drift` 以 0.9.5 为基准。
- LLVM/QEMU/gem5 的 `i128` 实现（M6 曾标 `Excluded`）随本 ADR 解禁，实现任务后续另立。

## 已拒绝方案

- **就地修订 `ADR-0031 D6`**：反转一个已 `Accepted` 决策按 Process-03 应新立 ADR；就地修订须用户另行明确授权，本 ADR 不就地改 `ADR-0031`。
- **升 1.0**：用户已裁 **0.9.5**（版本语义 `x=0` 表「尚未正式发布」，故不升 1.0）。
- **`__int128` 保持不支持**：与用户 2026-12-03 裁定相悖，弃。
