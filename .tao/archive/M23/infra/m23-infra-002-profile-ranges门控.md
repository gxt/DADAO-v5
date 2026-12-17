# m23-infra-002: profile 实现范围门控（contract/spec ↔ 矩阵）

**模块**：infra
**项目里程碑**：M23
**依赖**：`m23-spec-004`（Vast 范围已对齐）、`m23-testcases-002`（矩阵 Vast 已翻转）
**可并行分片**：否（单门控脚本）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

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

**测试结果**：`check_cfx_coverage.py` 11/11 PASS（旧 10 + 新 `profile-ranges`，PASS 数从 `rep.check(` 现场派生）；运行期证据目录 `run.sh` 16/16 OK，rc=0。
**修改文件**：`tools/testcases/integ/check_cfx_coverage.py`、`tests/data/cfx/README.md`（检查器清单一行）。
**验收结果**：`python3 tools/testcases/integ/check_cfx_coverage.py` rc=0，含 `PASS profile-ranges: tiny={3,63} vast={0,2,3,4,5,15,32,33,61,62,63}`；注入 cfx1 加回 Kaiwu §3 Vast 串后 `FAIL profile-ranges ... (missing {}, extra {1}; Kaiwu={0,1,...})` rc=1，`cp`+md5 还原（md5 一致）后回绿 rc=0；`check-dirs`/`check-knowledge-refs`/`check-tasks` 均 rc=0。
**新发现/坑**：`spec/Kaiwu §3` 全册未提 `cfx33`/`blk`，仅 `contract-see §3` 与矩阵列有，故门控按两文档实现范围**并集**与矩阵双向比较（否则现状即红）；解析需排除括注内的「不实现 cfx1」（contract-see Vast 的否定夹在正向列表中间），用括号配对排除 + 裸否定截断，`cfx2rd/cfx2rc` 用数字后边界排除。
**遗留问题**：建议另立 spec 任务在 `Kaiwu §3` 补 `cfx33`，届时可把门控收紧为逐文档一致；本任务按要求**未挂 L1**（保持可独立运行），是否入 L1 另议。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 `check_cfx_coverage.py` 新增解析/检查与 README 改动，并实测基线与注入。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `cfx2rd`/`cfx2rc` 可能被当作 cfx2 计入 | ✅已修 | `CFX_TOKEN_RE` 加 `(?![A-Za-z0-9])` 边界 | Tiny={3,63}、Vast 集合精确，无 2 混入 |
| contract-see Vast 的「不实现 cfx1」在括注中，正向列表在其后 | ✅已修 | `enclosing_paren` 排除括注内 token，裸否定才截断 | Vast 解析含 4/32/33/5/15/61/62，不含 1 |
| Kaiwu §3 缺 cfx33 致逐文档比较现状红 | ✅已修 | 两文档实现范围取并集后与矩阵比较；并记录补 spec 建议 | PASS 行含 33，rc=0 |
| 需可达 FAIL 且能还原 | ✅已修 | 注入 Kaiwu Vast 串加 cfx1；`cp`+md5 还原 | 注入 rc=1 + `extra {1}`；还原 md5 一致后 rc=0 |
| 证据计数可能写死 | ✅已修 | `run.sh` 用 `grep -c 'rep\.check('` 现场派生期望数 | 11 = 11 |

#### 第 1 轮 reviewer 验收

**判决：Accepted**（2026-12-09 18:35，reviewer 独立重跑，未改检查器/未提交）

**分析的文件**：`check_cfx_coverage.py`（`enclosing_paren`/`profile_range_region`/`profile_impl_set`/`parse_profile_ranges`/`profile_ranges`，300–415、510–536 行）、`spec/Kaiwu §3`（181–184 行）、`contract-see §3`（56 行）、`cfx-platform-applicability.tsv`、README diff、证据脚本 `run.sh`。

**重跑记录**（任务 worktree、相对路径执行）
- `python3 tools/testcases/integ/check_cfx_coverage.py` ⇒ rc=0；`grep -c '^PASS '`=11、`grep -c 'rep\.check('`=11、`^FAIL `=0；`PASS profile-ranges: tiny={3,63} vast={0,2,3,4,5,15,32,33,61,62,63}` 逐字命中。
- 证据脚本：仓库根执行运行期证据目录内 `run.sh` ⇒ 16/16 OK、`EVIDENCE PASS`、rc=0；**同一脚本在主工作树执行 ⇒ 拒绝**（`refusing to run in the main worktree`）rc=2（ISS-left-019 已生效）；断言均有可达 FAIL（注入段期望 rc=1、md5 对账、计数现场 `grep -c`），注入阶段用与默认段分离的独立日志目录（ISS-m20-161）。
- `make check-dirs` / `check-knowledge-refs` / `check-tasks` ⇒ rc=0 / 0 / 0。
- **注入①**（Kaiwu §3 Vast 串加回 `cfx1`，`cp` 备份+md5）⇒ `FAIL profile-ranges ... (missing {}, extra {1}; Kaiwu={0,1,...,63}, contract-see={0,2,...,33,...})` rc=1；`cp` 还原、md5 `d290bbdce201bb01e6372dcd9fedee58` 相等 ⇒ rc=0 回绿。
- **注入②**（contract-see §3 删 `cfx33`（`blk`））⇒ `FAIL profile-ranges ... missing {33}` rc=1；`grep -c cfx33 spec/Kaiwu`=0 / `contract-see`=2，证明**并集两侧都参与**（Kaiwu 缺 33 需 contract-see 补）；还原 md5 相等 ⇒ rc=0。
- **注入③**（矩阵 TSV cfx33 vast→not-applicable）⇒ `FAIL profile-ranges ... extra {33}` rc=1（矩阵侧参与，非恒真）；还原 md5 `7f2fbac046efb74e1d23134f6b2aff8b` 相等 ⇒ rc=0、11/11 PASS。

**约束核验**
- 不 commit/push：`git log` 仍 `01a5548a8`；检查器 md5 `6bc59cfe49f4d5d398b15ac08bfd5878` 与开工快照一致。
- 文件集 3 项 = 任务书 + `tools/testcases/integ/check_cfx_coverage.py` + `tests/data/cfx/README.md`（`git diff --name-only 63773b308..HEAD` ∪ 未提交），与完成区一致、无越界；还原后 `git status -uall` 仅任务书 1 项 ` M`（architect 留痕），md5 与注入前快照逐一相等。
- 完成区 5 条 ≤30 行，只出现仓库相对路径与「运行期证据目录」措辞，无运行期目录、宿主绝对路径；三次注入均 `cp`+`md5`，未用 checkout/restore/stash。

**finding（不阻断，交 architect 定夺）**：门控按两文档**并集**与矩阵比较——单文档独有项被另一文档补偿时不红（如只删 contract-see 的 63 而 Kaiwu 仍写 63 则不报）；系 Kaiwu §3 缺 `cfx33` 所迫（逐文档比较现状即红），完成区已披露并建议另立 spec 任务补 `Kaiwu §3 cfx33`，补后收紧为逐文档一致。

#### 提交审计（architect）
- **档位**：`WIP:`（reviewer 判决尚未产生，任务书状态 `待验收`）。
- **提交号**：`01a5548a8`（`WIP: m23-infra-002 profile 实现范围门控`）。
- **文件集对账**：暂存 3 项 = 本任务书 + `tools/testcases/integ/check_cfx_coverage.py` + `tests/data/cfx/README.md`；完成区「修改文件」声明 2 实现文件，任务书自证第 3 项，`git status -uall --short` 恰好 3 项，无漏提/多提/越界。
- **抽核 rc**：`check_cfx_coverage.py` 11/11 PASS rc=0（含 `profile-ranges: tiny={3,63} vast={0,2,3,4,5,15,32,33,61,62,63}`）；注入 cfx1 加回 Kaiwu §3 Vast 串 ⇒ `FAIL profile-ranges ... extra {1}` rc=1；`cp`+md5 还原（md5 一致）⇒ 回绿 rc=0；`check-dirs`/`check-knowledge-refs`/`check-tasks` 均 rc=0。
- **Kaiwu §3 缺 cfx33 判断**：确认属实——`grep -c 'cfx33\|cfx_blk' spec/Kaiwu-测试机运行环境.md` = 0；注入输出 `Kaiwu={0,1,2,3,4,5,15,32,61,62,63}`（无 33）vs `contract-see={0,2,3,4,5,15,32,33,61,62,63}`（含 33）。门控按两文档并集绕过，建议另立 spec 任务补 Kaiwu §3 `cfx33`（补后门控可收紧为逐文档一致）。

#### 验收后提交（architect）
- **交叉复核结论**：独立重跑基线 rc=0、`rep.check(`=11、11 项 PASS + 汇总 `PASS all checks`，`profile-ranges: tiny={3,63} vast={0,2,3,4,5,15,32,33,61,62,63}` 逐字命中；三次注入均 `cp` 备份 + `md5` 还原后回绿：① Kaiwu Vast 串加 `cfx1` ⇒ rc=1 `extra {1}`（md5 `d290bbdc…` 一致）；② contract-see §3 删 `cfx33` ⇒ rc=1 `missing {33}`（Kaiwu 缺 33、contract-see 补，证并集两侧都参与）；③ 矩阵 TSV cfx33 vast→not-applicable ⇒ rc=1 `extra {33}`（证矩阵侧参与、非恒真）。检查器 md5 `6bc59cfe…` 与 reviewer 快照一致（未改）；主树拒绝 rc=2 属 §5a' 既有门控。小注（非阻断）：reviewer 记录 `grep -c '^PASS '`=11 实为 12（多计汇总行 `PASS all checks`），「11/11」判定本身正确。
- **finding 记录（并集弱化，非阻断）**：门控按两文档实现范围**并集**与矩阵双向比较——单文档独有项被另一文档补偿时不红，根因是 `spec/Kaiwu §3` 缺 `cfx33`（全册 grep=0）。`m23-spec-005`（Kaiwu 补 cfx33）已在 master 立（`3780b5a96`），补后可另立 infra 小项把门控收紧为逐文档一致；**本件不修**。
- **验收提交号**：`924ecaf02`（`m23-infra-002: 第 1 轮验收记录（reviewer Accepted）`）。
