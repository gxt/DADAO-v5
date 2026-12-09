# m21-gem5-011: `atomic_rmw` 点号 4 在 Minor 下失败（先判定是否与 010 同源）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-009`（已验证；本件承接其 `atomic_rmw` rc=4 失败）
**可并行分片**：否（`inst.cc`/`exec/b6` 单写者；与 `m21-gem5-010` 按根因独立但同组件串行/stacked）
**预估**：2–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树）

## 背景（009 证据）

`m21-gem5-009` 275 镜像中 1 例 `atomic_rmw` 在 Minor 下 **rc=4**：`atomic_rmw.S:65 __CHECK_RD 4, rd7, 0x0`（点号 4 = `fetch_sub` 段）；atomic/timing 下通过（120 B）。

## 范围

1. 先判定：是 **Minor 原子 / `lr`/`sc` 语义独立缺陷**，还是与 `m21-gem5-010`（semihosting store 可见性）**同源**（`fetch_sub` 结果经 store 写回，被后续 semihosting 读 0）。
2. **同源则并入 `m21-gem5-010`**（本件关闭）；**独立则修**（Minor 原子 / `lr`/`sc` 路径）。
3. 不回归 atomic/timing。

## 接口规范

- 输入：`src/arch/dadao/inst.cc` / `exec/b6.cc`（`atomic_rmw`、`lr`/`sc`）、`m21-gem5-009` 的 `atomic_rmw` 证据。
- 输出：根因判定 +（独立缺陷时）修复 + 复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `components/gem5/patches/**` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 根因判定有证据（trace/值 dump，区分「store 可见性」vs「原子语义」）。
2. `atomic_rmw` 在 Minor 下 **PASS**（120 B，`__CHECK_RD` 全过）；或明确「并入 010」并关闭本件。
3. 不回归 atomic/timing（`atomic_rmw` 仍 120 B）。
4. **注入**：独立缺陷修复则注入「绕过修复」⇒ FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若判定同源（并入 010），本件是否仍独立保留（作为「atomic_rmw 专项复验」）还是直接关闭——由判定结论决定。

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
