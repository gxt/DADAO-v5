# m21-gem5-015: Minor 单发射宽度对齐（`*Width`/`*Limit` 设 1）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-002`（`DadaoMinorCPU` 类）+ `m21-chipyard-024`（wuqing 规格，同源表 S2 标 ⏳）
**可并行分片**：否（`DadaoCPU.py`/Minor 配置单写者）
**预估**：2–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + 275 FS + SE 337 复跑）

## 背景（024 同源表 S2）

`m21-chipyard-024` 的 `docs/core-wuqing-microarch.md` §7 同源表 **S2（发射/提交宽度）** 标 ⏳：gem5 `BaseMinorCPU` 上游默认 decode/execute 宽 2、issue/commit 2，`DadaoMinorCPU`（`m21-gem5-002`）未覆盖这些参数 ⇒ Minor 实际 **2**，与 `ADR-0069` D2「单发射宽度 1」冲突。

## 范围

1. `DadaoMinorCPU`（`components/gem5/patches/src/arch/dadao/DadaoCPU.py.patch`）设 `decodeInputWidth`/`executeInputWidth`/`executeIssueLimit`/`executeCommitLimit` = 1。
2. 补同源断言（Minor 侧宽度现场 = 1）或依赖 024 门控 S2 转 PASS。
3. 不改 `spec/`、`contracts/`、`.tao/contracts/`；只改 `components/gem5/patches/**` + 本任务书。

## 接口规范

- 输入：`DadaoCPU.py.patch`、`docs/core-wuqing-microarch.md` §7 S2、`m21-gem5-002` 的 `DadaoMinorCPU`。
- 输出：Minor 宽度=1 + 回归证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `components/gem5/patches/**` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. Minor 宽度现场 = 1（读 `m5out/config.ini` 或等效，`decodeInputWidth`/`executeInputWidth`/`executeIssueLimit`/`executeCommitLimit` 均 1）。
2. `docs/core-wuqing-microarch.md` 同源表 S2 转 PASS（或本件补同源断言）。
3. 不回归：275 FS + SE 337（重点原子 `atomic_rmw`、两阶段 `statvfs`、Minor 全量）——宽度 1 后行为不变（或明确差异并归因）。
4. **注入**：把宽度改回 2 ⇒ S2 FAIL / 现场宽度=2；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：宽度 1 是否会影响 `m21-gem5-010`/`-014` 的 pending-store overlay 语义（单发射下 store buffer 时序）——按回归结果判定，若有差异归因并登记。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
