# m23-spec-005: Kaiwu §3 补 cfx33（blk）

**模块**：spec
**项目里程碑**：M23
**依赖**：`m23-spec-001`（cfx_blk 契约）、`m23-qemu-001`/`m23-gem5-002`（Vast 已实现）
**可并行分片**：否（单 spec 章节）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`m23-infra-002` 发现：`spec/Kaiwu §3` 的 Vast 实现范围**全册未提 `cfx33`/`blk`**，而 `contract-see §3` 与 `tests/data/cfx` 矩阵已列 cfx33。当前门控用两文档并集与矩阵比较才不红；这是 Kaiwu 的文档缺口。

## 目标

1. `spec/Kaiwu §3` 的 `Kaiwu-Vast` 实现范围补 **`cfx33`（`blk`）**：`cg8`/`cg15`/`cg16` 寄存器面、`INFO/READ/WRITE/FLUSH`、DMA 与 `cg16` 中断面、**无核内 SRAM 窗口**（`cg6` 全 `exists=0`）；与 `DADAO-12 §4.12`、`contract-see §3` 一致。
2. 文末变更记录一行；**版本号不变**（Kaiwu 0.4.11 在研；若门控要求升号，停下报告）。
3. 同步 `spec/.manifests.toml` 的 Kaiwu sha256；跑 `check-manifests-guard` rc=0。
4. 不改实现/矩阵/契约。

## 验收标准

1. grep：Kaiwu §3 Vast 范围含 `cfx33`（blk）且写明无 SRAM 窗口；与 contract-see §3 的 cfx33 描述一致。
2. `check-spec-drift`/`check-contract-spec-facts`/`check-spec-numbering`/`check-spec-refs`/`check-manifests-guard`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
3. 版本号未变；变更记录一行；manifest sha 一致。
4. **可达 FAIL**：删 cfx33 行 ⇒ grep 断言红；`cp`+md5 还原后回绿。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `spec/Kaiwu` + `spec/.manifests.toml`；不 commit/push；临时目录 `/tmp/opencode/m23-spec-005/`。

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
