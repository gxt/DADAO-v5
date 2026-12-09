# m23-infra-003: profile-ranges 从并集收紧为逐文档一致

**模块**：infra
**项目里程碑**：M23
**依赖**：`m23-infra-002`（并集门控）、`m23-spec-005`（Kaiwu §3 已列 cfx33）
**可并行分片**：否（单检查器）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`m23-infra-002` 的 `profile-ranges` 把 `spec/Kaiwu §3` 与 `contract-see §3` 的实现范围取**并集**再与矩阵比较；当时因 Kaiwu 缺 cfx33 而采用并集绕过。`m23-spec-005` 已把 cfx33 补进 Kaiwu，两份文档现在应与矩阵**逐文档一致**。并集会掩盖「单文档缺失但另一文档补偿」的漂移（reviewer F1）。

## 目标

1. 把 `profile-ranges` 收紧为**逐文档比较**：
   - `Kaiwu §3` 的 Tiny/Vast 集合 == `applicability` 的 tiny/vast `implemented` 集合；
   - `contract-see §3` 的 Tiny/Vast 集合 == 同上；
   - 任一侧缺失/多出都红，并分别打印 `kaiwu-tiny/kaiwu-vast/contract-tiny/contract-vast` 差异。
2. 保留现有解析（否定括注、`cfx2rd/cfx2rc` 边界）与「解析失败/空集 ⇒ 红」。
3. 更新 `tests/data/cfx/README.md` 检查器清单（如描述「并集」需改为「逐文档」）。

## 验收标准

1. `check_cfx_coverage.py` rc=0；`PASS profile-ranges` 输出逐文档两侧一致（Tiny `{3,63}`、Vast `{0,2,3,4,5,15,32,33,61,62,63}`）。
2. **可达 FAIL ×3**：① 只删 Kaiwu 的 cfx33 ⇒ 红（并集版本会绿，证明收紧生效）；② 只给 Kaiwu 加 cfx1 ⇒ 红；③ 只删 contract-see 的 cfx33 ⇒ 红；`cp`+md5 还原后均回绿。
3. 旧检查 10 项仍 PASS（11/11）；`check-dirs`/`check-knowledge-refs`/`check-tasks` rc=0。
4. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tools/testcases/integ/check_cfx_coverage.py`（必要时 README 一行）；不改 spec/契约/矩阵数据；不新增 L1 挂载。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-infra-003/`。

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
