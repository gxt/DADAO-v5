# m23-spec-004: Vast 的 cfx1/jmon 实现范围对齐

**模块**：spec
**项目里程碑**：M23
**依赖**：无（用户 2026-11-29 已有裁定）
**可并行分片**：否（spec + 合约两处文档）
**预估**：2–4 h
**档位**：中改/契约（复核 ≤40 min）
**状态**：待开始

## 背景

`m23-qemu-002` 审计发现文档漂移（证据充分）：

- `spec/Kaiwu §3`（约 183 行）写「`Kaiwu-Vast`：实现 `cfx0`/`cfx1`/…（umon/**jmon**/…）」；
- `.tao/contracts/contract-see.md` §3（约 56 行）写「`Kaiwu-Vast` 为 `cfx0/1/2/3/63`…」；
- 但用户 2026-11-29 裁定 Vast **不实现** `cfx1`（jmon）；QEMU `dadao_cfxha_map` 无 1、RTL 无 cfx1、`tests/data/cfx` 矩阵 cfx1 各平台 `not-applicable`；
- 同一批文本内部亦矛盾：`contract-see §3` 68/143 行又写「jail→jmon 不存在 ⇒ `CFXESC`」。

## 目标

1. `spec/Kaiwu §3` 与 `contract-see §3` 的 Vast 实现范围**移除 cfx1/jmon**，或明确标「不实现（用户 2026-11-29 裁定）」，与 QEMU/RTL/矩阵一致。
2. 清理相关自相矛盾措辞（jmon「已实现」vs「不存在」），统一为「Vast 不实现 jmon；jail 目标 ⇒ `CFXESC`」。
3. 变更记录各补一行；**版本号不变**（Kaiwu 0.4.11 在研、contract-see 0.8.4 投影；若门控要求升号，停下报告）。
4. **不改实现**（QEMU/gem5/chipyard 已按不实现处理）；不改矩阵（已是 `not-applicable`）。

## 接口规范

- 输入：用户 2026-11-29 裁定、`m23-qemu-002` 审计证据、`contract-see §3`/`spec/Kaiwu §3`。
- 输出：两处文档对齐 + 变更记录。
- 约束：只改 `spec/Kaiwu` 与 `.tao/contracts/contract-see.md`；不改实现/矩阵/spec 其他册。

## 验收标准

1. `grep`：`Kaiwu §3` 与 `contract-see §3` 的 Vast 实现范围不含 cfx1/jmon（或明确标不实现）；「jmon 不存在」表述与之一致，0 处自相矛盾。
2. `check-spec-drift`/`check-contract-spec-facts`/`check-spec-numbering`/`check-spec-refs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
3. 版本号未变；两册变更记录各一行。
4. **可达 FAIL**：把 cfx1 加回 Vast 实现范围 ⇒ 第 1 条 grep/门控红；`cp`+md5 还原后回绿。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 不 commit、不 push；失败保留现场；临时目录 `/tmp/opencode/m23-spec-004/`。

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
