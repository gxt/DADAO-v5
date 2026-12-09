# m23-testcases-001: cfx_blk 寄存器矩阵与覆盖检查

**模块**：testcases
**项目里程碑**：M23
**依赖**：`m23-spec-001`（已验证：`DADAO-12 §4.12` 定义 `cfx_blk` 寄存器面）
**可并行分片**：否（单数据文件 + 覆盖脚本）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

`m23-spec-001` 新增 `DADAO-12 §4.12 cfx_blk`（cfxha 33，`cg8`/`cg15`/`cg16`）。`tests/data/cfx/cfx-register-matrix.tsv` 是 cfx 寄存器覆盖数据，但**尚无 `cfx_blk` 行**；`tests/data/cfx/README.md` 已同步保留区间 `34–60`。

## 目标

1. 按 `spec/DADAO-12 §4.12` 的寄存器表，把 `cfx_blk` 的每条寄存器（`cfx_blk_exist`、`sector_size`、`total_sectors_lo/hi`、`flags`、`max_transfer`、`lba_lo/hi`、`count`、`dma_addr_lo/hi`、`cmd`、`status`、`err_code`、`irq_mask/pending/ack`）逐条加入 `tests/data/cfx/cfx-register-matrix.tsv`（列口径与现有行一致）。
2. 让 `tests/data/cfx/check_cfx_coverage.py`（或现有覆盖脚本）识别 `cfx_blk`：按 spec 表行数/别名核对，缺行即红；若该脚本尚未入门控，本任务只保证脚本可独立跑并 rc=0，**不新增 L1 门控**（是否入 L1 另议）。
3. `tests/data/cfx/README.md` 如有覆盖说明，补 `cfx_blk` 一句。

## 接口规范

- 输入：`spec/DADAO-12 §4.12`、`.tao/contracts/contract-cfx-aliases.md`（生成物）、现有 `cfx-register-matrix.tsv` 列/行格式。
- 输出：更新的矩阵 TSV；覆盖脚本对 `cfx_blk` 的核对；完成区证据。
- 约束：不改 spec/契约；不改 `components/`；数据只从 spec 投影，不从实现反推。

## 验收标准（逐条贴真实 rc/输出）

1. 覆盖脚本 rc=0，且输出计数包含 `cfx_blk` 的寄存器件数（现场派生，与 spec 表行数一致；贴两侧值）。
2. `cfx-register-matrix.tsv` 行数/列数与现有格式解析通过（贴解析器输出）。
3. **可达 FAIL**：删 `cfx_blk` 任一行 ⇒ 覆盖脚本 rc≠0 并指名缺失；`cp`+md5 还原后回绿。
4. `check-dirs`/`check-knowledge-refs`/`check-tasks` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只动 `tests/data/cfx/**`；不 commit、不 push；失败保留现场继续推进。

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
