# m20-spec-013: ABI 0.9.5（stat64 与类型口径修订）

**模块**：spec
**项目里程碑**：M20
**依赖**：用户 2026-12-03 裁定（0.9.5，不升 1.0）；`ADR-0067`（`Proposed`，待用户逐条确认后 `Accepted`）
**可并行分片**：否（单一 spec/契约版本线与类型口径，集中改、互锁组一致）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-03 裁定发布 **0.9.5**（不升 1.0），把两类内容一次性落 spec/契约：

1. **三 ISA 一致项**（与主流 LP64 对齐）：`struct stat` 家族 64 位、`size_t` 文字口径、聚合对齐、enum 默认宽度。
2. **DADAO 限制放宽**：`__int128` 由「不支持」改「支持」。

本任务只改 spec/契约/任务书，不写实现代码；stat64 的实现落地另立 `m20-infra-026`（依赖本任务 0.9.5 语义先落）。

## 范围（逐条）

1. **`struct stat` 家族 64 位**：`nlink_t` / `blksize_t` / `blkcnt_t` / `ino_t` / `dev_t` / `off_t` 统一 64 位（三家 LP64 一致），相应结构大小/偏移口径更新。
2. **`size_t` 文字口径**：明确为 `unsigned long`（8B，LP64）；`unsigned long long` 作兼容说法保留（同为 8B）。
3. **聚合对齐**：由「至少 8 字节对齐」改为「按成员自然对齐；ABI 结构单独规定 8B」（即「聚合自然对齐」口径）。
4. **enum**：默认 4B；值域需要时（超出 32 位可表示范围）8B（即「enum 4/8B」口径）。
5. **`__int128` 支持**：参数 / 返回 / `va_arg` 读满两槽（高半偶号槽、低半奇号槽）、16B 对齐 / 偶数槽起——放宽 `contract-abi §6.3` 与 `ADR-0031 D6` 的「不支持」。
6. **版本号 0.9.4 → 0.9.5（互锁版本组一起升）**：`spec/DADAO-11`（AEE）、`spec/DADAO-21`（ABI）、`.tao/contracts/contract-abi`、`.tao/contracts/contract-syscall` 与根 `README.md` 版本表**五处一起升 0.9.5**（AEE↔ABI 互锁组内版本必须一致；contract-syscall 随 ABI 册版本线）。

## 落点（建议）

- `spec/DADAO-21`：§2.1（Fundamental Types 表 + `size_t` 文字）→ 项 1/2/4；§2.2（聚合对齐）→ 项 3；§2 / §3.2.3 / §返回值（`__int128` 传参 / 返回 / `va_arg`）→ 项 5；文末「附录：版本与变更记录」新增 `### 0.9.5（2026-12-03）` 段 → 项 6。
- `.tao/contracts/contract-abi.md`：§1.7（`size_t` 文字）→ 项 2；§6.3（`i128`）→ 项 5；版本行 0.9.4 → 0.9.5 → 项 6。
- `spec/DADAO-11`：版本行 + 变更记录（AEE↔ABI 互锁，组内版本必须一致）→ 项 6。
- `.tao/contracts/contract-syscall.md`：仅版本行 0.9.4 → 0.9.5（随 ABI 册版本线）→ 项 6。
- 根 `README.md`：版本表 `AEE / ABI` 行 0.9.4 → 0.9.5 → 项 6。
- `spec/.manifests.toml`：改动 spec 册 sha256 重算。

## 验收

1. 六条语义逐条有 spec/契约落点（可 grep 溯源到具体册/节）。
2. 版本号一致：AEE/ABI 均 0.9.5，contract-abi / contract-syscall 版本行 0.9.5，根 README 表 0.9.5；无 0.9.4 残留（0.9.4 只留 changelog 历史段）。
3. `check-spec-numbering` / `check-spec-changelog` / `check-contract-spec-facts` rc=0（仓库根 `make <target>`，贴各尾行）。
4. 不写实现代码（不改组件 / 内核 / libc / LLVM / QEMU / gem5）。
5. **注入可达 FAIL**：任一处回退旧口径（如 `size_t` 文字改回 `unsigned long long`、聚合对齐改回「至少 8 字节」、`i128` 改回「不支持」）⇒ 对应门控 / 文本核对红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。

## 约束

- 只改 spec/契约/任务书；版本升级已获用户批准（2026-12-03，0.9.5）。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期具体路径。
- 不提交 git（由主会话 / architect 收尾）。
- 决策依据 = `ADR-0067`（`Proposed`，见 `.tao/adr/adr-0067-abi-0.9.5-stat64与int128.md`）：D1 stat64 / D2 size_t 文字 / D3 聚合对齐 / D4 enum / D5 `__int128` 支持 / D6 版本组升 0.9.5。**不就地改 `ADR-0031`**（其 `D6`「i128 不支持」由 ADR-0067 反转，待 `Accepted` 后由主会话加反转注记）。ADR-0067 须用户逐条确认后才可 `Accepted`。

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
