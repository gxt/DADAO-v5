# m23-spec-002: DADAO-12 §5.4 测试机 escape 例外注记

**模块**：spec
**项目里程碑**：M23
**依赖**：`m23-qemu-001`（用户 2026-12-09 裁定：Tiny `escape` 到未实现 cfx 按 `Kaiwu §3/§4.4` ⇒ `ILLI`）
**可并行分片**：否（单点 spec 正文）
**预估**：1–2 h
**档位**：中改（复核 ≤20 min）
**状态**：已验证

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

**测试结果**：通过 21/21（运行期证据目录内的 `run.sh` 全绿，SCRIPT_RC=0）；无失败。
**修改文件**：
- `spec/DADAO-12-SEE-主管系统运行环境.md`（§5.4 步骤 0 后加测试机例外注记；0.8.5-rc 变更记录追加一行）。
- `spec/.manifests.toml`（清单 sha256 同步：DADAO-12 更新为 `8b8c48a2…`；数据同步，非 spec 语义）。
**验收结果**：
- 三态 grep：Tiny ⇒ `ILLI`、Vast ⇒ `CFXESC`、reserved 仍 `ILLI`，三项均命中（rc=0）。
- `check-spec-drift`/`check-spec-changelog`/`check-spec-numbering`/`check-spec-refs` rc=0。
- 版本号未变：册头仍 `0.8.5-rc`；`git diff spec/` 无新增 `> **版本` 行。
- 注入删除注记行 ⇒ `tiny-note-count` 由 1 变 0、grep 断言红；`cp`+md5 还原后回绿（前后 md5 一致）。
- `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
**新发现/坑**：`edit`/`write` 工具按会话 cwd（主工作树）解析相对路径，非任务 worktree；须用绝对路径，改后立即 `git -C <worktree> status` 核对（本轮曾误改主工作树，已 `cp` 还原并用 md5 对账，主工作树 clean）。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 初稿把例外只挂在 `rc1`「返回目标未实现」支；而 `escape cfx33` 实际走 `cfxha != inner_cfx_code` 支 | ✅已修 | 注记改为覆盖两类分支（`cfxha` 指向未实现 cfx、返回目标 `rc1` 为未实现 cfx） | 三态 grep + 4 个 spec 门控 rc=0 |
| 相对路径编辑落点错误（命中主工作树） | ✅已修 | 还原主工作树文件并与任务 worktree 原件 md5 对账；后续编辑改用绝对路径 | 主工作树 `git status` clean、md5 与 clean 件一致 |
| 版本号/契约/实现越界风险 | ✅核对 | 未升版本、未改 `Kaiwu`/契约/实现 | `git diff --stat` 仅 1 个 spec 文件 |
| 注记范围过宽：把「`rc1` 返回目标未实现」也纳入 Tiny ⇒ `ILLI`，与用户裁定/`Kaiwu` 只覆盖 `cfxha` 不符 | ✅已修 | 注记收窄为仅「指令 `cfxha` 指向未实现 cfx ⇒ `ILLI`」，明确 `rc1` 返回目标未实现仍 `CFXESC`；变更记录同步收窄；证据脚本加 `rc1-target-not-exempt` 断言 | `run.sh` 21/21；注入删注记仍红、`cp`+md5 还原回绿 |

#### 第 1 轮 reviewer 验收
（待填）

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 未验收 ⇒ WIP）。
- 文件集对账：`git status -uall --short` 实改 3 项 = 任务书完成区声明（`spec/DADAO-12-SEE-…md`、`spec/.manifests.toml`）+ 任务书自身；无漏提/多提/越界。
- 门控：`check-manifests-guard` 首跑 FAIL（DADAO-12 sha256 不符）⇒ 按实际值更新 `spec/.manifests.toml` ⇒ 复跑 rc=0；`check-spec-drift`/`check-spec-changelog`/`check-spec-numbering`/`check-spec-refs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 均 rc=0。
- 版本号核验：册头仍 `0.8.5-rc`；`git diff` 无新增 `**版本` 行（仅变更记录一条，末句「本册版本号不变」）。
- 提交：`WIP: m23-spec-002 DADAO-12 测试机 escape 例外注记`。
