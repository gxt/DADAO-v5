# m20-infra-022: 削减交叉引用与重复注释

**模块**：infra
**项目里程碑**：M20
**依赖**：无（阶段 A 可先做；阶段 B 等当前 ADR-0065 迁移合并）
**可并行分片**：否（跨 `components/**`/`tests/**`/`tools/**` 的注释清扫，串行）
**预估**：2–3 天
**档位**：中改（复核 ≤40 min）
**状态**：待验收
**执行环境**：本地

## 背景

用户 2026-12-02 指出：仓库里交叉引用与重复注释过多。

- 代码/测试/工具中引用 `§5.x` 的文件 **171 个**；一次章节换序就要全仓扫，成本过高。
- 大量注释重复 spec/契约原文，而不是“为什么这样做”；规范一改，注释就过期。

根因：每个任务/补丁/测试都机械加 `[DADAO-12 §x]`、把 spec 段落抄进注释，没有机械约束。

## 规则（本任务要固化）

1. **代码/测试/工具/`docs/` 注释不得写数字章节引用**（`§5.2`、`§5.3`…）；要指规范就写**章节标题**（如 `DADAO-12「同步异常进入流程」`）或稳定锚点。
2. **不重复 spec 段落**：注释只写“为什么/约束/坑”，不抄规范正文；规范真源只在 `spec/`。
3. **规范/契约/IDL 的规范性引用**保留数字（它们与 spec 同源、同版本维护）；ADR/历史任务书/archive **不改写**（历史事实）。
4. 新增**报告式**盘查工具 `check-comment-refs`（**不入 L1**）：默认打印 `components/**`、`tests/**`、`tools/**`、`docs/**` 的分目录统计与命中，退出 0；`--check` 才在命中时返回 1（阶段 B 收尾用）。豁免 `spec/`、`.tao/contracts/`、`contracts/`、`idl/`、`.tao/adr/`、`.tao/tasks/`、`archive/`。

## 阶段 A（现在可做）

1. **盘点**：统计各目录 `§[0-9]` 的出现文件/行数；给出“保留（规范/契约）/ 改标题 / 删引用”的分类与数量。
2. **盘查工具**：实现 `tools/infra/check_comment_refs.py` + Makefile 报告式目标；自测（注入 `§5.4` ⇒ `--check` rc=1、移除 ⇒ rc=0）。
3. **规则落点**：`docs/Process-09` 或 `AGENTS` 加一条“代码/测试/工具/`docs` 不写数字章节引用”的约束（一行指针，不复制规范正文）。
4. 不改任何代码/测试语义；阶段 A 只加报告式工具与盘点。

## 阶段 B（等迁移合并后，分批，不承诺一次清零）

> **2026-12-02 分工**：`tests/**` 的测试程序注释/数字 `§` 清理移交 `m20-testcases-047`；本件只做 `components/**`、`tools/**`、`docs/**`，避免重复清同一文件。

5. 只处理**注释/文档正文**里的数字 `§`：替换为章节标题或删除；重复 spec 段落删到“为什么/坑”一行。
6. **排除**：机器数据（`*.tsv` 的 `contract_ref` 列、`tests/data/**` 生成数据）、changelog/历史 README、`.patch` 里的源注释（组件补丁归各组件任务，本任务不手改）。
7. 优先顺序：`docs/`（28 文件/388 处）→ `tests/arch`/`tools` 注释 → 其它；分批交付，每批可独立复核。
8. 不改行为、不改断言、不改 spec/契约/IDL/ADR/历史任务书。

## 验收

- 阶段 A：报告式工具实现 + 自测双向可达（`--check` 注入 ⇒ rc=1、删除 ⇒ rc=0）；盘点数字现场派生；默认 `make check-comment-refs` rc=0 且 `make check` 不因其红；不改代码语义。
- 阶段 B：按批次把范围内的注释/文档正文清到 0；机器数据/补丁/历史不在范围；每批 `check-comment-refs --check` 对剩余批次可见。
- 工具必须能失败：`--check` 注入一处 `§5.4` ⇒ rc=1，删除 ⇒ rc=0。

## 约束

- 独立 worktree（分支 `m20-infra-022`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 阶段 B 与引擎/内核迁移串行，不得趁迁移未合入时大批改同一文件。
- 不新增 issue（清理由本任务跟踪）。

## 完成区

**测试结果**：`--self-test` rc=0（注入 `§5.4` ⇒ `--check` rc=1、删除 ⇒ rc=0、空扫描面 ⇒ rc=2）；默认报告 rc=0；`--check` 基线 rc=1；`make check-comment-refs` rc=0。运行期证据目录内 `run.sh` **25/25 PASS、rc=0**（grep 加 `-I` 后 `expected=1095 actual=1095`）。
**修改文件**：新增 `tools/infra/check_comment_refs.py`；`Makefile`（`.PHONY`/help/目标，**未入 `_locked-check`**）；`docs/Process-09-测试组织规范.md`（§1 一行规则）；本任务书规则/阶段/验收/完成区。
**验收结果**：基线 **1095 文件/8796 行/11059 处**——components 276/3693/4674、tests 598/3648/4563、tools 193/1167/1434、docs 28/288/388（`grep -I` 独立复核逐项相等）。分类口径＝按命中行归类（文件可跨类；机器数据/补丁/历史不计入改标题）：
- `改标题`（注释/文档正文）：**812 文件/4090 行/5060 处**
- `删引用`（`[TAG §N]` 机械标签行）：**6 文件/42 行/63 处**
- `保留-生成数据`（`tests/data/**`、`*.tsv`、`decode-assertions.tsv`）：13/1334/1686
- `保留-历史`（`changelog.md`）：11/257/529
- `保留-补丁`（`.patch`，归组件任务）：259/3073/3721
- `保留-规范/契约/IDL/ADR/tasks/archive`：247/4010/6239
- 校验：三类 in-scope 行数 4090+42+1334+257+3721 = **8796**、处数 **11059**，与报告总数相等；in-scope 去重文件 1095。
**新发现/坑**：① 机器数据不能按注释清扫：`tests/data/GEM5-002t-semantic-matrix.tsv` 的 `contract_ref` 列被 `tools/gem5/{check_b6,check_b7,gen_decode_table,refresh_matrix_notes}.py` 消费，`components/gem5/decode-assertions.tsv` 与 `decode_*.inc.patch` 由其生成 ⇒ 阶段 B 排除，补丁清理归组件任务。② 工具自身文字写具体数字引用会自指命中；用 `§N`/`\u00a7` 拼装（首版曾因 docstring 示例多计 1 处）。③ `.patch` 259 文件/3721 处是最大单一来源，本任务不手改。④ 实跑 `make check` rc=2 停在无关的 `check-temp-dirs`（他人陈旧临时目录 `m19-chipyard-017`/`m19-017-backup`），全输出 0 次提及本工具；未删他人目录。
**合入状态**：阶段 A 已合入（本提交）；阶段 B（按 `docs/` → `tests/arch`/`tools` → 其它，清注释/文档正文数字 `§`）**待派**。
**遗留问题**：阶段 B 按新范围分批：`docs/` 388 处 → `tests/arch`/`tools` 注释 → 其它；排除 `.tsv`/`tests/data` 生成数据、changelog/历史 README、`.patch`。不承诺一次清零，不新增 issue（本任务跟踪）。
- 非阻断 finding（第 2 轮，终审后归档）：① `--classify` 的 `IN-SCOPE-TOTAL files=` 是「扫描文件数」（2194）而非「命中文件数」（1095），口径易误读，建议改名或另打 `hit-files=`；② `keep-generated` 以 `.tsv` 后缀兜底、`keep-history` 只匹配 `changelog.md`，阶段 B 排除的「历史 README」未覆盖，动手前按实际文件复核口径；③ `keep-normative`（247/4010/6239）不在扫描面内、无断言，且不可与 in-scope 五桶相加。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 脚本 docstring/自测 fixture 直接含 `§5.4`，会被门控自指命中 | ✅已修 | 改用 `SIGN="\u00a7"` 拼装，脚本内无字面 `§[0-9]` | `--all` 输出无 `check_comment_refs.py` |
| F2 目录分组把 `docs/<file>.md` 当成目录 | ✅已修 | `key` 仅在深度 >2 时取二级目录 | 复核输出 `docs 13 files/228 occ` |
| F3 扫描根存在但零文件时 vacuous PASS | ✅已修 | `scan()` 返回已读文件数，0 ⇒ rc=2 | `--self-test` 空树 rc=2 |
| F4 Makefile help 初稿用 `(section-sign-N)` 占位不直观 | ✅已修 | 改为 `§N`（`N` 非数字，不自指） | `make help` 实际输出 |
| F5 `.tsv` 数据列被生成链消费，阶段 B 直接改会破 | ⏸延后 | 阶段 A 不改数据；记入「遗留问题」 | 消费方 grep：`check_b6/check_b7/gen_decode_table` |

### 第 2 轮 engineer 自审（用户裁定：改为报告式）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F6 L1 硬门控使 `make check` 立即全红（1095 文件，非 171） | ✅已修 | 从 `_locked-check` 移除；默认报告 rc=0，`--check` 才 rc=1 | `make check-comment-refs` rc=0；`make -n check` 无该工具；`--check` rc=1 |
| F7 阶段 B 范围过宽（9.3k 替换） | ✅已修 | 任务书改为只清注释/文档正文，排除数据/补丁/历史，分批优先级 | 任务书阶段 B 第 5–8 条 |
| F8 不得登记 issue | ✅已修 | 删除完成区与约束中的 issue 计划 | 任务书「约束」末条 |
| F9 docs/Process-09 仍写「L1」 | ✅已修 | 改为报告式 + 阶段 B `--check` | `grep` 规则行 |

### 第 1 轮 reviewer 验收（2026-12-02，小改档）

**重跑记录（均本人在任务 worktree 仓库根执行）**
1. 仓库根执行运行期证据目录内的 `run.sh` ⇒ **EXIT=1，19 PASS / 1 FAIL**，末行 `EVIDENCE: FAIL`；唯一红项 `[FAIL] files (gate vs grep) expected=1125 actual=1095`。完成区「20/20 PASS、rc=0」**不可复现**。
2. 同一脚本在主工作树执行 ⇒ `refusing to run in the main worktree`，**rc=2**（仓库根判据有效，已实跑）。
3. `make check-comment-refs` ⇒ rc=0，`TOTAL files=1095 lines=8796 occurrences=11059`；`--check` ⇒ rc=1；`--self-test` ⇒ rc=0（注入 `§5.4` ⇒ rc=1、删除 ⇒ rc=0、空扫描面 ⇒ rc=2 逐条 PASS）。
4. `make -n check` 输出 0 处提及该工具；目标在 `.PHONY`，不在 `_locked-check` 前置、不在 `GATE_LOCKED_TARGETS`；`make help` 有该行。
5. 独立 grep 复核（`grep -rlIE`）：components 276/3693/4674、tests 598/3648/4563、tools 193/1167/1434、docs 28/288/388，与工具 `--all` HIT 派生**逐项相等**（合计 1095/8796/11059）；抽查组 `tests/arch` 报告 `files=92 occurrences=1088` == grep `92 / 1088`。
6. 独立注入（`cp` 备份 + md5，未用 git 还原）：把工具 `--check` 的 `return 1` 改 `return 0` ⇒ 重跑 `run.sh` **5 FAIL**（`fixture injected hit --check`、`baseline --check`、`self-test` 等）；还原后 md5 `5fbb2386802ff2f02db505f989057dcf` 相等，重跑回到与注入前**完全相同的 19/20**。另自建干净树：0 命中 rc=0 → 注入 `§5.4` rc=1 → 删除 rc=0；空扫描面 rc=2。
7. 快照对账：`git status --porcelain -uall` 4 项与完成区「修改文件」一致；注入前后工具 md5 一致。
8. 约束：`docs/Process-09` 规则恰 1 行；变更集仅 Makefile / Process-09 / 本任务书 / 新工具，未动 `components/**`、`tests/**`；阶段 B 已收窄为「仅注释/文档正文」并排除 `.tsv`/生成数据/changelog/历史 README/`.patch`。

**阻断**
- **B1 证据脚本红**：`run.sh` §3 两处 `grep -rlE`（第 54、68 行）未加 `-I`，把 30 个 gitignored `__pycache__/*.pyc`（二进制、含 `§` 字节、mtime 晚于原证据运行）计入 ⇒ 1125≠1095；行数/处数因 grep 对二进制静默而恰好相等，故只 files 项暴露。**改法**：两处改 `grep -rlIE`（或加 `--exclude-dir=__pycache__`），预期 `expected=1095 actual=1095`、20/20 PASS rc=0（`-I` 口径已实测合计 1095）。
- **B2 盘点分类缺失**：阶段 A 第 1 条要求「保留（规范/契约）/ 改标题 / 删引用」的**分类与数量**，完成区与证据目录均无（只有总数与分目录统计）。**改法**：完成区补三类各多少处，现场派生并注明口径。

**非阻断 finding**
- `EXEMPT_TOP`/`EXEMPT_PREFIXES` 为死代码（扫描面固定四棵，`rel.parts[0]` 永不命中），`--self-test` 中 spec/.tao/contracts 两条断言删掉豁免逻辑照样 PASS（无区分力）；真正生效的豁免只有 `archive` 段。建议自测只断言 `archive`，docstring 注明其余靠扫描面结构性排除。
- 报告按二级目录分组、完成区按一级根汇总，复核需自行归并（数字本身已核对一致）。

**判决：Needs Revision** —— B1、B2 修后重跑 `run.sh` 应 20/20 rc=0 即可复审；其余核项本轮全部通过。

### 第 2 轮 reviewer 验收（2026-12-02，小改档）

**重跑记录（均本人在任务 worktree 仓库根执行）**
1. 仓库根执行运行期证据目录内的 `run.sh` ⇒ **25/25 PASS、EXIT=0**（`files (gate vs grep) expected=1095 actual=1095`、`lines 8796`、`occurrences 11059` 全绿）；主工作树执行仍 `refusing to run in the main worktree`、rc=2。
2. `make check-comment-refs` rc=0；`--check` rc=1；`--self-test` rc=0；`make -n check`、`_locked-check` 前置、`GATE_LOCKED_TARGETS` 三处均 0 处提及该目标；`make help` 有该行。
3. 分类**现场派生**：`--classify` 实跑 retitle 812/4090/5060、delete-tag 6/42/63、keep-history 11/257/529、keep-generated 13/1334/1686、keep-patch 259/3073/3721、keep-normative 247/4010/6239；in-scope 五桶 4090+42+257+1334+3073=**8796**、5060+63+529+1686+3721=**11059** 与报告 TOTAL 相等；`run.sh` 内 grep 无 1095/8796/11059/812 等写死值。
4. 独立复算：桶文件**并集 == 1095**（与报告命中文件集合逐个相等），桶文件数之和 1101 ⇒ 跨类 6 个文件，完成区「文件可跨类」口径成立。
5. 抽查 grep（`-I`）：`tests/arch` 报告 92 files/1088 occ == grep 92/1088；`docs` 28/288/388；四根 276/3693/4674、598/3648/4563、193/1167/1434、28/288/388 与工具逐项相等。
6. 独立注入 ×3（`cp` 备份 + md5，未用 git 还原）：① `--check` 的 `return 1→0` ⇒ 4 FAIL；② `_bucket` 改返 `retitle-x` ⇒ `bucket lines/occurrences sum` 2 FAIL（8796→4706、11059→5999）；③ 只改 `scan()` 漏 `.patch` ⇒ 5 FAIL（含 `classify … cover report`）。三次还原后 md5 `7ea7e96c224eff0177f5f2552c698172` 相等，均回到 25/25 rc=0。
7. 约束：`EXEMPT_TOP`/`EXEMPT_PREFIXES`/`_is_exempt` 已删除、docstring 改为「扫描面结构性排除」；`docs/Process-09` 恰 1 行规则；`git status` 仅 4 项、无 `components/**`、`tests/**` 改动，与验收前快照逐项一致。

**非阻断 finding**
- `IN-SCOPE-TOTAL files=2194` 是「扫描文件数」，与报告 `files=1095`（命中文件）口径不同，易误读；建议改名或另打 `hit-files=`。
- `keep-generated` 以 `.tsv` 后缀兜底（`GENERATED_FILES` 项冗余），未来非生成 `.tsv` 会被一并划入保留；`keep-history` 只匹配 `changelog.md`，阶段 B 排除的「历史 README」未覆盖 ⇒ 阶段 B 动手前按实际文件复核口径。
- `keep-normative` 247/4010/6239 不在扫描面内、`run.sh` 未对其设断言，且不可与 in-scope 五桶相加。
- 桶 sum 断言只对「桶键漂移」敏感，对「归类错误」不敏感，归类正确性仍靠人工抽查。

**判决：Accepted** —— 阶段 A 各核项在本人重跑下全部通过，B1/B2 已修且修复处均经注入证明可达 FAIL。

### 第 3 轮 engineer 自审（复核 Needs Revision）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F10 `run.sh` 的 `grep -rlE` 把 `__pycache__/*.pyc` 计入（1125 vs 1095） | ✅已修 | 所有 grep 加 `-I` | `run.sh` 25/25，files expected=1095 actual=1095 |
| F11 缺三类盘点数量 | ✅已修 | 工具新增 `--classify`；完成区给出按命中行的三类+保留细项 | 分桶行/处数求和 == 8796/11059 |
| F12 `EXEMPT_TOP/EXEMPT_PREFIXES` 为死代码 | ✅已修 | 删除；扫描面固定四棵，仅保留 `archive/` 段豁免 | 脚本无该常量，`--self-test` 通过 |
| F13 `--self-test` 中 `spec/`、`.tao/contracts` 两条断言无区分力 | ✅已修 | 保留并注明“不在扫描面”；`docs/archive` 承担豁免可达性 | 注释 + baseline 3 hits（若豁免失效则为 4） |
| F14 `--classify` 首版与报告总数差 1 | ✅已修 | 脚本 docstring 的字面 `§5.2` 改为 `§N`（自指） | 分类覆盖断言 lines=8796/occ=11059 |
