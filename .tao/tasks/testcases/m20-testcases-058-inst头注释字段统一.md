# m20-testcases-058: inst 头注释字段统一

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（任务书依赖；派发时机另受 M19 改 `tests/**` 约束，见「背景」）
**可并行分片**：否（单一写者：`tests/inst/**/*.S` 全量 274 文件机械缩减 + `Makefile` 门控 + `check_inst_headers.py` + 文档，强串行；且 M19 正并发改 `tests/**`）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
