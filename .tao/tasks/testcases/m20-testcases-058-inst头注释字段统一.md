# m20-testcases-058: inst 头注释字段统一

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（任务书依赖；派发时机另受 M19 改 `tests/**` 约束，见「背景」）
**可并行分片**：否（单一写者：`tests/inst/**/*.S` 全量 274 文件机械缩减 + `Makefile` 门控 + `check_inst_headers.py` + 文档，强串行；且 M19 正并发改 `tests/**`）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待验收
**执行环境**：本地（纯静态门控 `check-inst-headers`，不跑 guest；无 QEMU/gem5/chipyard 依赖）

## 背景

用户 2026-12-04 裁定 **N18 选 A**：`tests/inst` 头注释**只统一字段、尽量缩减、不引入生成器**。

现状事实（现场统计为准，勿写死）：

- `tests/inst/**/*.S` 载体 **274 个**（`tests/inst.yaml` 清单 274 条；`tests/inst/README.md` 旧记 272，已过时——`m20-testcases-051` 等追补后以现场/清单为准）。
- 每个 `.S` 顶部有一段 `@@` 头注释（首个 `.include` 之前的连续 `@@` 块），字段标签各异且大量重复：`大类`/`形式`/`opc`/`mask`/`value`/`目的银行`/`合法性`/`编码`/`数据块`/`链接布局`/`用例`/`失败点号`/`链例…`/`探针`/`边界`/`覆盖` 等。首块头注释合计约 3,600 行，全部 `@@` 注释（含正文行内）约 3,749 行，约占全文（27,778 行）13%。
- 重复的根源：这些字段的内容已由**清单与契约**唯一承载——`tests/inst.yaml`（`id`/`file`/`platforms`/`level`/`requires`）、`tests/inst/inventory.md`（`format` + 类级覆盖矩阵）、`contracts/opcodes.yaml`（`opc`/`mask`/`value`/字段位域）、`contracts/legality_rules.yaml`（合法性）、`tests/inst/README.md`（链接布局/失败点号/链例/数据块等册级共同口径）。头注释再写一遍 = 漂移源。
- **派发约束（用户 2026-12-04，`discussing.md`）**：M19 正在改 `tests/**`，本任务**暂缓派发**，等 M19 相关 tests 改动结束再开（建书不派）。

## 目标 / 口径（N18 选 A）

只统一头注释的**字段集合 + 顺序 + 必填**，把每个 `.S` 的头注释压到**最小字段集**；不引入任何生成器、不比对正文、不触碰 `.S` 的代码/指令内容。**清单（`tests/inst.yaml`）是唯一真源**——头注释不再重复清单已承载的字段。

## 范围

1. **定义最小头注释字段集**（本任务书固定，engineer 据此实现，reviewer 据此验收）：
   - 必填 3 字段，固定顺序、各 1 行：
     - `id`：`<stem>.S — <助记符> <格式>`（身份行；`stem` 即 `contracts/opcodes.yaml` 的 `id`，与 `tests/inst.yaml` 的 `file` basename、`tests/inst/inventory.md` 的 `id` 列一致）。
     - `语义`：被测指令/载体的一句话语义（= 用途一句）。
     - `清单`：固定指针模板——`清单字段见 tests/inst.yaml（id/file/platforms/level/requires 唯一真源）；覆盖率矩阵见 tests/inst/inventory.md`。
   - **禁止**在头注释出现以下字段标签（内容由清单/契约唯一承载）：`大类`/`形式`/`opc`/`mask`/`value`/`目的银行`/`合法性`/`编码`/`数据块`/`链接布局`/`用例`/`失败点号`/`链例`/`探针`/`边界`/`覆盖` 等清单/契约已有字段。
   - **可保留**：不带字段标签的 `@@` 自由注释行（人工说明/必要约束注释），如「初值经 `set.rd` 拼常量，被测指令不参与造初值」（防自参照 oracle）、「MALIGN 不写目的」等**语义/约束**注释；只许出现在 3 必填字段之后。
2. **机械缩减 274 个 `.S` 头注释**：只动**头注释块**（首个 `.include` 之前的连续 `@@` 行），其余**正文（`.include` 之后：指令、`.dd.t32` 编码字、行内 `@@` 用例注释）逐字节不动**。保留人工说明与必要约束注释，不删语义注释。
3. **新增 L1 静态检查 `check-inst-headers`**（建议落 `tools/testcases/check_inst_headers.py`，Makefile 注册进 L1 `check`（现约 85 行）与 `_locked-check`（现约 1312 行）+ help 文本）：
   - 判据（缺/多/乱序 ⇒ 红）：每个 `.S` 头注释块含恰 3 个必填字段、按固定顺序；任何白名单之外的字段标签行 ⇒ 红；`清单` 行内容符合固定模板。
   - **不做生成、不比对正文**（不读 `.include` 之后内容）；`--selfcheck` = 干净基线 + 注入（删字段/加多余字段/乱序）各可达 FAIL。
4. **文档**：`docs/Process-09-测试组织规范.md` §5（根级索引）或 `tests/inst/README.md` 写清头注释最小字段约定 + 「`tests/inst.yaml` 清单是唯一真源」口径（头注释不重复 `file`/`platforms`/`level`/`requires`/`format`/覆盖率等）。

## 验收标准

1. 274 个 `.S` 全部符合最小字段集（`check-inst-headers` rc=0；现场统计的载体数 == `tests/inst.yaml` 清单数，勿写死条数）。
2. 注入（删必填字段 / 加多余字段 / 乱序）⇒ `check-inst-headers` 红（可达 FAIL，计数现场派生）；`cp`+md5 还原回绿（禁 git 还原）。
3. `check-tests-index` / `validate-vectors` / `check-patch-tree` / `check-issues` rc=0。
4. 缩减行数给出实测：删前/删后 `@@` 头注释行数对比（目标**显著低于**当前 ~3,749 行）；并给出「正文零改动」证据——每个 `.S` 首个 `.include` 之后与改前逐字节一致（`diff` 证明，不得触碰代码/指令内容）。
5. 证据 `run.sh`（运行期证据目录内）；不提交 git；完成区 ≤30 行；日志命名 `<TASK-ID>-<purpose>.log`（如 `m20-testcases-058-check-inst-headers.log`）。

## 约束

独立 worktree（分支 `m20-testcases-058`）；只改 `tests/inst/**/*.S`（头注释块）+ `tools/testcases/check_inst_headers.py`（新增）+ `Makefile`（门控注册）+ `docs/Process-09` / `tests/inst/README.md`（文档）+ 本任务书；**不改** spec/契约/RTL 语义/期望值（`contracts/`、`spec/`、`components/` 零改动）、不改 `.S` 正文（指令/编码字/行内用例注释）；不引入生成器、不生成头注释；`cp`+md5 还原，禁 git 还原；不提交 git；任务树 `.work`/`.dadao` 必须主工作树软链；完成区 ≤30 行、无运行期路径。

## 完成区

**测试结果**：通过 7/7（`run.sh` 全 PASS；`--selfcheck` 6/6；275 文件 1066 头注释行）。
**修改文件**：`tests/inst/**/*.S`（275 个，仅首个 `.include` 之前的头注释块）；`tools/testcases/check_inst_headers.py`（新增）；`Makefile`（L1 `_locked-check` + help）；`tests/inst/README.md`（字段约定）；本任务书。
**验收结果**：`check-inst-headers` rc=0；载体 275 == `tests/inst.yaml` 275（现场派生）；正文首个 `.include` 之后 275/275 与 HEAD 逐字节一致（body_mismatch=0）；头注释行 3640→1066（-70%）；真实注入删字段/加字段/乱序各 rc=1，`cp`+md5 还原（md5 55921609…）后 rc=0；`check-tests-index`/`validate-vectors`/`check-patch-tree`/`check-issues` 均 rc=0。证据：仓库根执行运行期证据目录内的 `run.sh`。
**新发现/坑**：任务书正文仍写 274 与 `platforms`；现场 275、`tests/inst.yaml`（m20-testcases-057）实为 `profiles`，按用户裁定与现场清单落地为 `id/file/profiles/level/requires`。`探针`/`GAP`/写宽等必要约束改为 3 字段后的无标签散文保留。
**第 1 轮返工处置**：阻断 = 完成区含具体运行期路径（`check-knowledge-refs` rc=2）；修法 = 改为「运行期证据目录」/「运行期日志」措辞并全文复扫；复验 = `check-knowledge-refs` rc=0、`check-inst-headers` rc=0。
**遗留问题**：无。未提交 git；日志为运行期日志。
**复核**：第 1 轮 Needs Revision（任务书路径）→ 第 2 轮 Accepted（2026-12-04；275 文件、正文 body_mismatch=0、3640→1066、selfcheck 6/6）。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 `check_inst_headers.py`：字段顺序/模板/id↔`opcodes.yaml`/白名单/非 opcode 分支均有可达 FAIL，`--selfcheck` 6 项 PASS；275 个文件正文零改动，真实注入三类均红、`cp`+md5 回绿。无 finding 需延后。

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑记录（命令均在任务 worktree 仓库根执行，输出为本人终端实测）**
- `python3 tools/testcases/check_inst_headers.py` → `OK（275 文件，1066 头注释行）` rc=0；`--selfcheck` → `selfcheck PASS（6 项）` rc=0（baseline 0 / 删·加·乱序·模板漂移·重复 id 各 1）。
- `bash 运行期证据目录内的 run.sh` → `RESULT: PASS (7 checks)` rc=0（carriers=275==index 275、body_mismatch=0、3640→1066、注入三类 rc=1、`cp`+md5 还原 md5 相等、四门控 rc=0）。
- **独立注入（换载体 `tests/inst/10-arith-logic-byte/rol.b_orri_rd.S`）**：删字段/加字段/乱序/重复 id 各 rc=1；另两支：3 字段后插 `@@ 探针：…` → `出现白名单外字段标签 探针` rc=1；改 `id` 助记符 → `!= 合约 fosub orrr` rc=1；`cp`+md5 还原（721cab68… 前后相等）→ rc=0。
- **独立全量正文比对**（自写比对，非采信）：275 文件首个 `.include` 之后与 HEAD 逐字节一致 `body_mismatch=0`（抽样 10 个逐文件列出核过）；头注释行 before=3640 after=1066。
- 门控：`make check-tests-index` rc=0（载体 275/索引 275/缺 0 多 0）、`make validate-vectors` rc=0（156/156，275 carriers/17 non-id）、`make check-patch-tree` rc=0（`12 patch set(s), 485 patches OK`）、`python3 tools/infra/check_issues.py` rc=0（4 open/205 closed）、`make check-inst-headers` rc=0；`make help` 第 71 行含本门控，`.PHONY` 与 `_locked-check` 均已注册。
- **`make check-knowledge-refs` → rc=2 FAIL**：`ISS-352 具体运行期目录引用 … 本任务书:58`（完成区写了具体证据路径）。

**约束核验**：字段 3 必填固定顺序各 1 行、白名单外标签红 ✓；正文零改动全量 ✓；README 写清字段约定与「`tests/inst.yaml` 是唯一真源」✓；口径（任务书 274/`platforms` vs 现场 275/`profiles`）实现按现场、完成区已说明 ✓；变更集 = 275 `.S` + `Makefile` + `tests/inst/README.md` + 本任务书 + 新增 `tools/testcases/check_inst_headers.py`（status 279 行，`contracts/`/`spec/`/`components/` 零改动）；验收前后快照逐行一致；未提交 git；无 `pkill`/git 还原。

**判决：Needs Revision**（唯一阻断项 = `check-knowledge-refs` rc=2）
改法：完成区 L58 的具体运行期证据路径改为「证据：仓库根执行运行期证据目录内的 `run.sh`」，L60 日志改「运行期日志」措辞；改后 `make check-knowledge-refs` 须 rc=0（HEAD 版本任务书无此引用，基线绿）。其余各项我已独立重跑全绿，无其它 finding。

### 第 2 轮 reviewer 验收（2026-12-04 18:04，返工仅改任务书措辞）

- `make check-knowledge-refs` → `结果: PASS (0 具体 … 引用; 0 悬空…)` **rc=0**；任务书全文复扫（具体运行期目录 / 系统临时目录 / 家目录路径）无命中。
- 返工范围：`find … -newermt '18:03'` 仅命中本任务书 1 个文件；`git status` 快照 279 行与第 1 轮逐行相同 ⇒ 275 个 `.S`/`Makefile`/`README`/`check_inst_headers.py` 未再改动（第 1 轮未留 md5，本轮记档：Makefile 25141097…、README 811e0a47…、脚本 b381512d…、275 `.S` 汇总 f13a9f98…）。
- `make check-inst-headers` → `OK（275 文件，1066 头注释行）` rc=0；独立全量正文比对 `files=275 body_mismatch=0` rc=0。
- **判决：Accepted**（第 1 轮唯一阻断项已消除，其余第 1 轮已验项本轮未变）。
