# m23-spec-003: contract-see 补 cfx33 与 BLK 异步源

**模块**：spec
**项目里程碑**：M23
**依赖**：`m23-spec-001`（cfx_blk 契约）、`m23-qemu-001` + `m23-gem5-002`（Vast 两平台已实现，均已验证）
**可并行分片**：否（单合约文件 + 引用面）
**预估**：3–5 h
**档位**：大改/契约（复核 ≤40 min）
**状态**：待开始

## 背景

`m23-spec-001` 把 `cfx_blk`（cfxha 33）写进 `spec/DADAO-12 §4.12`；QEMU/gem5 的 Vast 实现已合入并验证。但 `.tao/contracts/contract-see.md` 仍是旧口径：

- §3 的 `Kaiwu-Vast` 实现范围**未列 cfx33**（只列 cfx0/1/2/3/63、cfx4、cfx32、cfx15、cfx61、cfx62、cfx5）；
- 异步源表仍只有 `TIMER`=15、`PMEM_DMA`=32、`UART`=61，**无 `BLK`=33**（§3 多条、§6.3/§6.4、mask 位说明）；
- `tests/data/cfx/cfx-platform-applicability.tsv` 的 `cfx61 uart` note 还写「contract-see §3 未列 cfx_uart」（M20 遗留漂移，现行 §3 已列）。

本任务只补合约投影，不改 spec 正文、不改实现。

## 目标

1. `contract-see §3` 的 Vast 实现范围加入 **`cfx33`（blk）**：寄存器面 `cg8`/`cg15`/`cg16`、命令 `INFO/READ/WRITE/FLUSH`、DMA 与中断面；**无核内 SRAM 窗口**（空间描述全 `exists=0`）；范围外未实现 cfx 仍 ⇒ `CFXREG`。
2. 所有异步源清单/位说明加入 **`BLK` = 33**（源侧 `cfx_blk cg16 rc16/17/18`；handler 回源读 `cfx_blk cg15 rc6`（status）/`rc7`（err_code））；涉及 §3 的「异步源接口」「异步边界」「统一异步中断」、§6.3/§6.4 与 mask 位索引说明。
3. 同步修 `cfx61 uart` 的旧 note（改为「§3 已列 cfx61」），措辞与现状一致。
4. `contract-see` 文末变更记录追加一行；**版本号不变**（spec-sourced 合约版本仍投影已发布 SEE 0.8.4，内容随 0.8.5-rc 在研段；若门控要求升号，停下报告，不自行升）。
5. 若合约投影有生成物（`contract-*.md` 生成链），按现有生成方式重跑；不手改生成物。

## 接口规范

- 输入：`spec/DADAO-12 §4.12`、`m23-spec-001`/`m23-qemu-001`/`m23-gem5-002` 的已定语义、现有 `contract-see` 结构。
- 输出：`contract-see` 的 cfx33/BLK 条目 + 变更记录；`cfx61` note 修正。
- 约束：只改 `.tao/contracts/contract-see.md`（必要时其生成输入）；不改 spec 正文、实现、`tests/data/cfx`（矩阵翻转归 `m23-testcases-002`）。

## 验收标准（逐条贴真实 rc/输出）

1. `grep` 断言：`contract-see` 中 `cfx33`/`BLK`=33 出现在 §3 实现范围、异步源清单、§6.3/§6.4、mask 位索引；每处至少一条，且语义一致（贴各节原文行）。
2. `cfx61` 旧 note 0 处（grep）。
3. `check-spec-drift`/`check-contract-spec-facts`/`check-spec-numbering`/`check-spec-refs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
4. 版本号未变（`git diff .tao/contracts/contract-see.md` 无版本头/号变化）；变更记录有本行。
5. **可达 FAIL**：删除任一 `BLK`/`cfx33` 提及 ⇒ 第 1 条 grep 断言红；`cp`+md5 还原后回绿。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 不 commit、不 push；失败保留现场继续推进；临时目录 `/tmp/opencode/m23-spec-003/`。
- 若发现 spec 与合约语义不一致，停下写「待裁定」，不自行改 spec。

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
