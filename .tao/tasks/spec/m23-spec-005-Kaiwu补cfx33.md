# m23-spec-005: Kaiwu §3 补 cfx33（blk）

**模块**：spec
**项目里程碑**：M23
**依赖**：`m23-spec-001`（cfx_blk 契约）、`m23-qemu-001`/`m23-gem5-002`（Vast 已实现）
**可并行分片**：否（单 spec 章节）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待验收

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

**测试结果**：门控 8/8 通过（`check-spec-drift`/`check-contract-spec-facts`/`check-spec-numbering`/`check-spec-refs`/`check-manifests-guard`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 均 rc=0）；另 `check-spec-changelog` rc=0；证据脚本 rc=0（FAILS=0）。
**修改文件**：`spec/Kaiwu-测试机运行环境.md`、`spec/.manifests.toml`
**验收结果**：Kaiwu §3「测试机 cfx 实现范围」的 `Kaiwu-Vast` 条目新增 `cfx33`（`blk`）：`cg8` 几何 / `cg15` 命令与自带 DMA / `cg16` 中断面、`INFO`/`READ`/`WRITE`/`FLUSH`、**无核内 SRAM 窗口**（`cg6` 16 块全 `exists=0`）；`cg6` 一节同步补「`cfx33` 无核内空间（数据只经 DMA）」；文末 0.4.11 段加变更记录一行；版本号仍 0.4.11；manifest sha256 同步。反例自检：删 Vast 行 `cfx33`（`blk`）子句 ⇒ 证据脚本断言按预期 FAIL；`cp` 备份还原并经 md5 对账后全绿。
**新发现/坑**：契约投影与 `DADAO-12 §4.12` 已列 `cfx33`，Kaiwu 原只在 `cg6` 缺提、实现范围缺失，属文档缺口。反例探针须锚定「Vast 实现范围」行本身：changelog 行含同样的 `cfx33`/`blk`/`无核内 SRAM 窗口` 关键词，用整文件 grep 会假绿。
**遗留问题**：无

## 审阅记录

#### 第 1 轮 engineer 自审

逐行核对改动（spec/Kaiwu 两处正文 + 文末一行；manifest 一项）：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| Vast 实现范围未列 `cfx33`，与 contract-see §3 / DADAO-12 §4.12 不一致 | ✅已修 | 在 `cfx32` 之后插入 `cfx33`（`blk`）子句（`cg8`/`cg15`+DMA/`cg16`；INFO/READ/WRITE/FLUSH；无 SRAM 窗口） | 证据脚本 G1 PASS；契约投影对照一致 |
| 「各已实现 cfx（`cfx0` 除外）SRAM 几何按 §1.1」对 `cfx33` 不成立 | ✅已修 | 改为「`cfx0`/`cfx33` 除外」 | 同段语义自洽；G1/G2 PASS |
| `cg6` 一节仅述 `cfx0` 无核内空间 | ✅已修 | 追加 `cfx33` 亦无核内空间（16 块全 `exists=0`，数据只经 DMA） | G2 PASS |
| 变更记录缺项、易误升版本号 | ✅已修 | 0.4.11 段顶部加一行「内容改，版本仍 0.4.11」；册头版本未动 | G3/G4 PASS；`check-spec-changelog` rc=0 |
| manifest sha256 会漂移 | ✅已修 | 按实际 sha256 更新 Kaiwu 条目 | G5 PASS；`check-manifests-guard` rc=0 |
| 反例探针可能假绿（changelog 行含同关键词） | ✅已修 | 探针改为锚定「`Kaiwu-Vast`：实现」行后逐项判定；注入删子句后该行失配 | 注入段「按预期 FAIL」PASS；还原 md5 一致 |

判决：finding 全部已修，无未修项；状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**范围分析**：`git diff ca84630c7..HEAD --stat` = 3 文件（Kaiwu 正文 6 行改动、`.manifests.toml` 1 行、任务书），与完成区「修改文件」一致，无越界。

**内容核验（逐项）**：
- Vast 实现范围行（§3「测试机 cfx 实现范围」）新增 `cfx33`（`blk`）：`cg8` 几何 / `cg15` 命令与自带 DMA / `cg16` 中断面、`INFO`/`READ`/`WRITE`/`FLUSH`、**无核内 SRAM 窗口**（`cg6` 16 块全 `exists=0`）⇒ 与 `contract-see §3` 第 56 行逐项一致；`DADAO-12 §4.12 cfx_blk` 存在。
- 同段「各已实现 cfx 的 SRAM 几何按 §1.1」改为 `cfx0`/`cfx33` 除外；`cg6` 节同步补「`cfx33`（`blk`）亦无核内空间（16 块全 `exists=0`，数据只经 DMA）」。
- 文末 0.4.11 段**新增 1 行**变更记录（`git diff` 显示 +2 行含空行）；册头第 3 行版本仍 `0.4.11`，无 `0.4.12`。
- manifest：`sha256sum spec/Kaiwu-测试机运行环境.md` = `f46f1b5b8fbfe8655641c287036fb5cfaeda2f017e1aada1e2772541934636a1`，与 `spec/.manifests.toml` 第 28 行一致。

**证据脚本审核**（运行期证据目录内的 `run.sh`）：G1 锚定 `Kaiwu-Vast` 实现行本身（非整文件 grep，规避 changelog 同关键词假绿）；G2–G5 各有可达 FAIL；注入段用独立 phase 目录，`python` 锚点 `assert count==1` 非空；主工作树拒跑实测 `rc=2`（`run.sh: refusing to run in the main worktree`）。

**重跑记录（reviewer 独立执行）**：
- 9 门控逐条 `make <gate>; echo $?`：`check-spec-drift`/`check-contract-spec-facts`/`check-spec-changelog`/`check-spec-numbering`/`check-spec-refs`/`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard` **全部 rc=0**。
- 证据脚本基线重跑：`rc=0`，`FAILS=0`（G1–G5 PASS + 8 门控 PASS）。
- **独立注入**（reviewer 自做，非采信 engineer 自检）：`cp` 备份并记 md5；python 删 Vast 行 `cfx33` 子句（changelog/cg6 行保留，整文件 `cfx33` 仍 3 行）⇒ 重跑同脚本 **rc=1、FAILS=6**，含 `FAIL: default G1 Vast 范围缺失 cfx33(blk) 或无 SRAM 窗口口径（line=183）`、G5 sha 不一致、`check-manifests-guard rc=2`。
- 还原：`cp` 回 + `md5sum -c` 三文件全 `OK`，`git status --porcelain -uall` 空；重跑脚本 **rc=0、FAILS=0** 回绿。

**约束核验**：未 commit/push（HEAD 仍 `64d2c1143`）；未改实现/矩阵/契约（diff 仅上述 3 文件）；临时文件只落 reviewer 任务专属临时目录；完成区 5 行 ≤30、无运行期路径；工作树快照与验收前逐行一致。

**判决：Accepted**（门控 9/9 rc=0、脚本基线绿、注入红/还原绿均本人实测；无阻断 finding，仅记录 1 条非阻塞观察：脚本注入段只校验「锚点已删」而非复跑 G1 取 FAIL，其 FAIL 路径已由本次独立注入证明可达）。

#### 提交审计（architect）

- 档位：`WIP:`（任务尚未 reviewer Accepted，实现+自审完成，`待验收`）。
- 提交号：`22f373edf`（分支 `m23-spec-005`）。
- 文件集对账：显式暂存 3 项 = `spec/Kaiwu-测试机运行环境.md`、`spec/.manifests.toml`、任务书；与 `git status -uall --short` 一致，无漏提/多提/越界，无 untracked。
- 抽核：9 门控全 rc=0（check-manifests-guard/check-spec-drift/check-contract-spec-facts/check-spec-changelog/check-spec-numbering/check-spec-refs/check-tasks/check-knowledge-refs/check-dirs）；Vast 范围 grep 到 `cfx33`（blk）；cg6 节同步；变更记录一行；版本仍 0.4.11；manifest Kaiwu sha256 `f46f1b5b…` 与文件 `sha256sum` 一致。
- 未 push。
- 验收后提交：`e246e6da6`（reviewer Accepted 后，交叉复核通过，正常档提交）。
