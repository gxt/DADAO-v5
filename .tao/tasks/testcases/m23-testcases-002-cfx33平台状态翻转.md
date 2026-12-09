# m23-testcases-002: cfx33 平台状态翻转（Vast implemented）

**模块**：testcases
**项目里程碑**：M23
**依赖**：`m23-spec-003`（contract-see §3 已列 cfx33 与 BLK 源）
**可并行分片**：否（单数据文件 + 派生）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`m23-testcases-001` 建立 cfx_blk 矩阵时，Vast 实现尚未落地，cfx33 三平台标 `not-applicable`（`basis_vast=contract-see §3`），并在 README/note 写明「M23 实现落地并随契约补列后翻 implemented」。现在：

- `m23-qemu-001`/`m23-gem5-002` 已在 Vast 实现 cfx_blk，均已验证；
- `m23-spec-003` 已把 cfx33/`BLK` 补进 `contract-see §3`。

## 目标

1. `tests/data/cfx/cfx-platform-applicability.tsv` 的 `33 blk`：`vast=implemented`（basis_vast 可留 `contract-see §3` 作为依据，或 `—` 若已无例外），note 改为「Vast 已实现（QEMU/gem5，M23）」。
2. 矩阵 82 行 cfx33 的 `vast` 列按检查器派生翻为 `implemented`（不手改派生值，改适用性表后重跑）。
3. README 的 cfx33 段/平台期望改为「Vast 已实现；Tiny/QEMU user 不适用」；删除「待契约补列后翻」的悬置说明。
4. 顺带修 `cfx61 uart` 的旧 note（若 `m23-spec-003` 未改到这里）——与实际契约一致。
5. `check_cfx_coverage.py` rc=0（平台计数现场派生，不写死）。

## 接口规范

- 输入：`m23-spec-003` 后的 `contract-see §3`、`m23-testcases-001` 的矩阵/工具。
- 输出：适用性 TSV、矩阵 TSV（派生）、README、覆盖脚本输出。
- 约束：只改 `tests/data/cfx/**`；不改 spec/契约/实现。

## 验收标准

1. `check_cfx_coverage.py` rc=0，`INFO cfx33 blk: tiny=0, vast=64, qemu_user=0`（或按实现态现场值；`vast` 计数与 spec 表 64 行一致）。
2. 矩阵 cfx33 的 `vast` 列全 `implemented`（`awk` 去重 1 值），`basis_vast` 可解析或 `—`。
3. README/note 无「待契约补列后翻」字样；`cfx61` 旧 note 0 处。
4. **可达 FAIL**：把 `33 blk` 的 vast 改回 `not-applicable` ⇒ 覆盖脚本派生不一致红；`cp`+md5 还原后回绿。
5. `check-dirs`/`check-knowledge-refs`/`check-tasks` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tests/data/cfx/**`；不 commit/push。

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
