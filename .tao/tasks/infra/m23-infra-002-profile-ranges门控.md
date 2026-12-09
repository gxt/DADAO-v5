# m23-infra-002: profile 实现范围门控（contract/spec ↔ 矩阵）

**模块**：infra
**项目里程碑**：M23
**依赖**：`m23-spec-004`（Vast 范围已对齐）、`m23-testcases-002`（矩阵 Vast 已翻转）
**可并行分片**：否（单门控脚本）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`m23-spec-004` reviewer 发现：`spec/Kaiwu §3` 与 `contract-see §3` 的**平台实现范围串**（如 `cfx0/2/3/63`、Tiny `cfx63+cfx3`）没有永久门控覆盖——把 `cfx1` 加回时只有一次性 grep 能抓到，`check_cfx_coverage.py`/`check-contract-spec-facts` 都不红。现已对齐，但需要机械门控防止再漂移。

## 目标

1. 在 `tools/testcases/integ/check_cfx_coverage.py` 新增 **`profile-ranges`** 检查（或等价）：
   - 从 `spec/Kaiwu §3` 与 `.tao/contracts/contract-see.md §3` 解析 **Tiny / Vast 的实现 cfx 集合**（按现有范围写法，允许 `cfx0/2/3/63`、`cfx63+cfx3` 等；解析失败 ⇒ 红）；
   - 与 `tests/data/cfx/cfx-platform-applicability.tsv` 的 `tiny/vast = implemented` 集合逐项比较；
   - 双向：多、少、解析为空都红，并打印两侧集合与差异。
2. 保持其它检查不变；`--self-test`/注入覆盖加一条「把 cfx1 加回 Vast 范围 ⇒ 红」。
3. 若该脚本未入 L1，本任务**不新增** L1 挂载（只保证可独立跑）；是否入 L1 另议，在完成区说明。

## 接口规范

- 输入：`spec/Kaiwu §3`、`contract-see §3`、`cfx-platform-applicability.tsv`、现有检查器。
- 输出：`profile-ranges` 检查 + 可达 FAIL 注入；更新 `tests/data/cfx/README.md` 检查器清单（一行）。
- 约束：不改 spec/契约/矩阵数据；只改 `tools/testcases/integ/check_cfx_coverage.py`（必要时 `tests/data/cfx/README.md`）。

## 验收标准

1. `check_cfx_coverage.py` rc=0；新增 `PASS profile-ranges: tiny={3,63} vast={0,2,3,4,5,15,32,33,61,62,63}`（现场派生，不写死）。
2. **可达 FAIL**：把 `cfx1` 加回 Vast 范围字符串 ⇒ `profile-ranges` 红并打印差异；`cp`+md5 还原后回绿。
3. 旧检查全部仍 PASS（10/10 + 新 profile-ranges）；`check-dirs`/`check-knowledge-refs`/`check-tasks` rc=0。
4. 完成区 ≤30 行、不写运行期路径。

## 约束

- 不 commit、不 push；临时目录 `/tmp/opencode/m23-infra-002/`。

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
