# m23-spec-002: DADAO-12 §5.4 测试机 escape 例外注记

**模块**：spec
**项目里程碑**：M23
**依赖**：`m23-qemu-001`（用户 2026-12-09 裁定：Tiny `escape` 到未实现 cfx 按 `Kaiwu §3/§4.4` ⇒ `ILLI`）
**可并行分片**：否（单点 spec 正文）
**预估**：1–2 h
**档位**：中改（复核 ≤20 min）
**状态**：待开始

## 背景

两册冲突（`m23-qemu-001` reviewer 实测）：

- `spec/DADAO-12 §5.4` 步骤 0：`escape` 的 `cfxha` 非 reserved 但**非当前 cfx** ⇒ `CFXESC`；目标 cfx 未实现也 ⇒ `CFXESC`。
- `spec/Kaiwu §3/§4.4`：`Kaiwu-Tiny` 对**未实现 cfx** 的 `trap`/`escape` ⇒ `ILLI`。

用户 2026-12-09 裁定：**按 Kaiwu**（Tiny `escape` 到未实现 cfx ⇒ `ILLI`）；Vast 维持 `DADAO-12`（cfx33 已实现；cfx1 等未实现 ⇒ `CFXESC`）。QEMU 据此改（`m23-qemu-001` 返工）。

## 目标

1. 在 `spec/DADAO-12 §5.4` 步骤 0 的判序后补一条**测试机例外注记**：
   - `Kaiwu-Tiny`（测试机）对**已分配但未实现**的 cfx 执行 `escape` ⇒ `ILLI`（依据 `Kaiwu §3/§4.4`）；
   - `Kaiwu-Vast` 不适用该例外（未实现 cfx 仍按本步 `CFXESC`）；
   - 保留 cfx 的 `ILLI` 判定不变（先于本例外）。
2. 在 `spec/DADAO-12` 文末变更记录追加一行（0.8.5-rc 段；**版本号不变**，同一在研段）。
3. 不改 `Kaiwu` 正文（其表述已正确）；不改契约/实现。

## 接口规范

- 输入：`spec/DADAO-12 §5.4`、`spec/Kaiwu §3/§4.4`、用户 2026-12-09 裁定。
- 输出：`DADAO-12 §5.4` 一条注记 + §附录变更记录一行。
- 约束：只改 `spec/DADAO-12`；不升版本号；不改合约（`contract-see` 若需投影另议）。

## 验收标准

1. `grep` 能在 §5.4 找到该例外注记，且明确「Tiny ⇒ ILLI / Vast ⇒ CFXESC / reserved 仍 ILLI」三态。
2. `check-spec-drift`/`check-spec-changelog`/`check-spec-numbering`/`check-spec-refs` rc=0。
3. 变更记录 0.8.5-rc 段有本行；版本号未变（`git diff spec/ | grep 版本` 无新号）。
4. **可达 FAIL**：删注记行 ⇒ 第 1 条 grep 断言红；`cp`+md5 还原后回绿。
5. `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 不 commit、不 push；失败保留现场。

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
