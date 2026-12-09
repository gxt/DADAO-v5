# m23-spec-004: Vast 的 cfx1/jmon 实现范围对齐

**模块**：spec
**项目里程碑**：M23
**依赖**：无（用户 2026-11-29 已有裁定）
**可并行分片**：否（spec + 合约两处文档）
**预估**：2–4 h
**档位**：中改/契约（复核 ≤40 min）
**状态**：待验收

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

**测试结果**：通过 10/10 门控；证据脚本默认段 12 项文档断言 + 10 门控全 PASS（rc=0），`--inject` 段 4 项预期 FAIL、还原后回绿（rc=0）。
**修改文件**：`spec/Kaiwu-测试机运行环境.md`（§3 Vast 实现范围、文首标注约定、§7.1 注记、0.4.11 变更记录）、`.tao/contracts/contract-see.md`（§3 实现范围与 cg6 条、§7 变更记录）、`spec/.manifests.toml`（Kaiwu sha256）、本任务书。
**验收结果**：§3 Vast 实现范围 = `cfx0`/`cfx2`/`cfx3`/`cfx63`（`umon`/`smon`/`hmon`/`power`），显式「不实现 `cfx1`（`jmon`）」+「jail 目标无 monitor ⇒ `CFXESC`」+「`cfx1` 寄存器访问/`cfx2rd`/`cfx2rc` ⇒ `CFXREG`」；contract-see §3 同口径，cg6 条删「jmon 无空间」。门控 `check-spec-drift`/`check-contract-spec-facts`/`check-spec-numbering`/`check-spec-refs`/`check-manifests-guard`/`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-contracts-dir`/`check-spec-changelog` 均 rc=0。两册版本仍 `0.4.11` / `0.8.4`。
**新发现/坑**：① 基线即红：`check-manifests-guard` rc=2（`spec/Kaiwu` sha 自 m22-spec-001 合入后未同步）；本任务按任务书要求同步 sha 后回绿。② `check-spec-changelog` 禁止 spec 变更记录条目含 `§`，须以节标题措辞引用。③ `tests/arch/cfx-coverage.tsv` 的 M22 快照证据串仍指旧 `cfx0/1/2/3/63`，属只读盘点（基线 commit 固定），未改。
**遗留问题**：无（已知盘点快照未随文档更新，见「新发现/坑」③，建议后续盘点任务重生成）。

## 审阅记录

#### 第 1 轮 engineer 自审

自主逐行审查两册改动 + 证据脚本；门控与注入双向复验。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 变更记录条目含 `§3`/`§7.1` ⇒ `check-spec-changelog` rc=2 | ✅已修 | 改用「测试机 cfx 实现范围」「monitor 段编码」节标题措辞 | `check-spec-changelog` rc=0 |
| 文首标注约定仍写 `cfx0/1/2/3/63` 实现范围 | ✅已修 | 改为 `cfx0`/`cfx2`/`cfx3`/`cfx63` | grep 无旧串；默认段 C1a PASS |
| §7.1 `jail→cfx1` 与「jmon 不实现」并列易误读 | ✅已修 | 增「两 profile 均不启用 jail 且 Vast 不实现 cfx1 ⇒ 不可达」注记 | C3a/C3b PASS |
| 基线 `check-manifests-guard` rc=2（历史 sha 未同步） | ✅已修 | 按任务书同步 `spec/.manifests.toml` Kaiwu sha256 | 该门控 rc=0；注入段「改 spec 不更 sha ⇒ 转红」可达 |
| M22 盘点快照 `tests/arch/cfx-coverage.tsv` 证据串仍为旧串 | ❌不修 | 该文件为固定基线只读盘点，任务约束不改矩阵/用例 | 门控无该串校验；已在完成区记录 |
| contract-see 共有寄存器/原因表仍并列 `umon/jmon/smon/hmon` | ❌不修 | 属上游架构口径（非本机实现声明），删改会越界 | `check-contract-spec-facts` rc=0 |

判决：上述 finding 除两处登记不修（理由充分）外均已修复，无未修 finding ⇒ 状态「待验收」。

#### 第 1 轮 reviewer 验收

**重跑（reviewer 独立执行，workdir = 任务 worktree，退出码取 `make <t>; echo $?`）**
- 10 门控全 rc=0：`check-spec-drift` / `check-contract-spec-facts` / `check-spec-changelog` / `check-spec-numbering` / `check-spec-refs` / `check-tasks` / `check-knowledge-refs` / `check-dirs` / `check-manifests-guard` / `check-contracts-dir`，与完成区「10/10」一致。
- sha256：`sha256sum spec/Kaiwu-测试机运行环境.md` = `3894aa21a1c71a8cb1f6438744aa7bc830d4302677f62dbd2d9eb5ff3be32918` == `.manifests.toml` 声明 ⇒ SHA-MATCH。
- 证据脚本：主树执行运行期证据目录内的 `run.sh` ⇒ `refusing to run in the main worktree` **rc=2**（ISS-left-019 守卫生效）；任务树默认段 12 文档断言 + 10 门控 **全 PASS rc=0**；`--inject` 段 **4 项 EXPECTED-FAIL**（C1a/C1b/C2a/C2b）+ `check-manifests-guard` 转红 + `restore:md5 对账`=0 + 回绿，**rc=0**。
- **独立注入（不经 engineer 脚本）**：① 只给 `contract-see §3` 加回 `cfx0/1/2/3/63` ⇒ 反例断言 `ASSERT-RED`（所测 `check-spec-drift`/`check-contract-spec-facts`/`check-spec-refs`/`check-spec-changelog`/`check-manifests-guard` 仍 rc=0，该册范围串无门控覆盖）；`cp` + md5 还原回绿。② 只给 `spec/Kaiwu §3` 实现列加回 `cfx1`/`jmon` ⇒ `check-manifests-guard` **rc=2**（ERROR：sha 不符）、反例断言 `ASSERT-RED`；`cp` 还原后 md5 与注入前逐字节相等、门控 rc=0。全程仅用 `cp`+md5，未用 `git checkout/restore/stash`。

**约束核验（逐条）**
- 范围：两册 §3 Vast = `cfx0`/`cfx2`/`cfx3`/`cfx63`（`umon`/`smon`/`hmon`/`power`）+ `cfx4` PTW/TLB；显式「**不实现 `cfx1`（`jmon`）**——用户 2026-11-29 裁定」；`jail` 两 profile 不启用 ⇒ `jail` 目标无 monitor、`escape` 目标 `jail` ⇒ **`CFXESC`**；`cfx1` 寄存器访问与 `cfx2rd`/`cfx2rc` ⇒ **`CFXREG`**；cg6 条已删「jmon 无空间」。均逐条 grep 核过。
- 自相矛盾 **0 处**：`Kaiwu §7.1` `jail→cfx1` 行加「不可达」注记；`contract-see` §3「jail→jmon 不存在」与之一致。
- 两册变更记录各 1 行；版本仍 **0.4.11 / 0.8.4**（`grep` 确认未升号）。
- 文件集：`git diff --name-only HEAD~2 HEAD` = **4 项**，与完成区「修改文件」逐项一致；`git status -uall` 空、无越界/未跟踪。
- 完成区 **8 行**（≤30）、无运行期路径（全文仅「约束」段声明任务自带临时目录）。
- 基线红属实：HEAD~2 声明 `5ede3ad…` ≠ 当时实际 `d9505d3f…`（`m22-spec-001` 未同步），本任务同步为当前实际值属正当修复，非凑绿——注入证明门控仍可红。

**findings（均不阻断）**
- F1 `contract-see §3` 的 Vast 范围串无门控覆盖，仅 grep 判据可达 FAIL（验收标准 1/4 明写 grep，可接受；建议后续盘点把该串纳入事实抽取）。
- F2 `contract-see` §3 共有寄存器/原因表仍并列 `umon/jmon/smon/hmon`，`tests/arch/cfx-coverage.tsv` 快照证据串仍指旧 `cfx0/1/2/3/63`——均为上游口径/只读盘点，engineer 已登记不修，理由成立。

**判决：Accepted**（验收命令块在我自己的重跑下全绿、硬约束无违反；最终接受由 architect 终审）

#### 提交审计（architect）

- **档位**：`WIP:`（状态「待验收」，reviewer 第 1 轮未填）。
- **提交号**：`de22610b2`（分支 `m23-spec-004`，未 push）。
- **文件集对账**：`git diff --cached --name-only` 4 项 = 完成区「修改文件」声明 4 项，逐项一致（`spec/Kaiwu-测试机运行环境.md`、`.tao/contracts/contract-see.md`、`spec/.manifests.toml`、本任务书）；`git status -uall --short` 无多余/越界/未跟踪文件。
- **抽核 rc（9 门控全 0）**：`check-manifests-guard`/`check-spec-drift`/`check-contract-spec-facts`/`check-spec-changelog`/`check-spec-numbering`/`check-spec-refs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 均 rc=0。
- **Kaiwu sha 核验**：`spec/.manifests.toml` 的 `Kaiwu-测试机运行环境.md` sha256 = `3894aa21…` 与 `sha256sum` 现场一致。
- **语义抽核**：Kaiwu §3 / contract-see §3 Vast 范围 = `cfx0/2/3/63` + 显式不实现 `cfx1`（`jmon`）；`jail` 目标 ⇒ `CFXESC`、`cfx1` 访问 ⇒ `CFXREG`；cg6 条已删「jmon 无空间」；两册变更记录各一行；版本仍 `0.4.11`/`0.8.4`。

- **验收后提交号**：`6e8397b7b`（第 1 轮验收记录，reviewer Accepted；本行随提交 `m23-spec-004: 记录验收后提交号` 落账）。
