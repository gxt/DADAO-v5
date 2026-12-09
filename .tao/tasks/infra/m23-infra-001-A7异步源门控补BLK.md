# m23-infra-001: A7 异步源门控补 BLK=33

**模块**：infra
**项目里程碑**：M23
**依赖**：`m23-spec-003`（contract-see 已含 `BLK`=33）
**可并行分片**：否（单门控脚本）
**预估**：0.5–1 h
**档位**：小改（复核 ≤20 min）
**状态**：待验收

## 背景

`tools/infra/check_contract_spec_facts.py` 的 A7 `ext_async_pairs` 只识别 `TIMER|PMEM_DMA|UART`；`m23-spec-003` 已把 `BLK`=33 写进 `contract-see`（§3/§6.1/§6.3/§6.4/附录 A），但该异步源**没有永久门控**覆盖，未来漂移不会被抓。

## 目标

1. 扩展 A7 的异步源对表/regex：加入 `BLK`=33（源 `cfx_blk`，子事件 bit0；handler 回读 `cfx_blk cg15 rc6/rc7`），与 `contract-see`/`DADAO-12 §4.12` 一致。
2. 保持现有 `TIMER`/`PMEM_DMA`/`UART` 行为不变；A7 输出仍为「一致/不一致」可判。
3. 自检：`--self-test` 增加一条「BLK 缺失 ⇒ 红」的注入；不改变默认通过面。

## 接口规范

- 输入：`contract-see`（已含 BLK）、`spec/DADAO-12 §4.12`、现有 A7 实现。
- 输出：`tools/infra/check_contract_spec_facts.py` 的 A7 扩展 + 自检注入。
- 约束：只改该门控脚本（必要时其数据表）；不改 spec/契约/实现。

## 验收标准

1. `check-contract-spec-facts` rc=0（A7 覆盖 4 个异步源：TIMER/PMEM_DMA/BLK/UART）。
2. `--self-test` 含「删 BLK 对 ⇒ 红」的注入且通过；旧 3 源注入仍通过。
3. **可达 FAIL**：把 `contract-see` 中 `BLK`=33 的某处删掉 ⇒ A7 红并指名；`cp`+md5 还原后回绿。
4. `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tools/infra/check_contract_spec_facts.py`；不 commit/push。

## 完成区

**测试结果**：通过 6/6（运行期证据目录内的 `run.sh`）；`--self-test` 19/19；默认门控 rc=0；注入单处 BLK 缺失 ⇒ rc=1 点名 A7/残缺；删全部 BLK 对 ⇒ rc=1 点名 A7 字典不等；两次 cp+md5 还原后均回绿。`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
**修改文件**：`tools/infra/check_contract_spec_facts.py`（唯一源码改动）
**验收结果**：
- A7 抽取扩到 `TIMER/PMEM_DMA/BLK/UART`：DADAO-12 与 contract-see 均为 `{TIMER:15, PMEM_DMA:32, BLK:33, UART:61}`，且与合约分配 `hart/pmem/blk/uart` 相等；新增「多源同行异步源清单完整」断言。
- 旧 3 源行为不变（TIMER/PMEM_DMA/UART 注入均红）；`--self-test` 增加「删首处 BLK 对 ⇒ 红」注入。
- 顺带修复 spec-003 保留集改 34–60 后遗留的同文件自检旧锚点（A2 注入、A9 fixture），否则 `--self-test` 基线即崩。
**新发现/坑**：契约同一 `BLK`=33 对在正文重复登记 5 处（全文含变更记录 6 处），只删单处不改变派生字典；故增加「同行 ≥2 源必须四源齐全」断言，使单处删除可红并指名残缺行。
**遗留问题**：无

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 diff：`_ASYNC_PAIR_RE` 复用、`ext_async_pairs` 旧 3 源行为保持；`_incomplete_async_lines` 只看现行正文（附录/变更记录不误报）；自检注入目录加 idx 防同名覆盖。反向核对：单处删除→残缺断言红，全删→字典断言红，两条断言各自可达 FAIL；还原用 cp+md5，未用 git。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| A7 只比派生字典，单处删除不可达 FAIL | ✅已修 | 新增同行四源完整性断言 + 单处 BLK 注入 case | 单处注入 rc=1，打印 `残缺行=[(52, ['TIMER','PMEM_DMA','UART'])]` |
| self-test A2/A9 锚点随保留集 34–60 失效（基线即崩） | ✅已修 | A2 锚点改 34–60/34–59；A9 fixture 改 35–61/34–60 | `--self-test` 19/19 |
| 多个 A7 case 共用 `inj-A7` 目录致 FileExistsError | ✅已修 | 注入目录名加 `idx` | `--self-test` 19/19 |
| 全删注入用的 `_mutate_re_all` 收尾无调用 | ✅已修 | 改单处注入后删除该 helper | `grep` 无引用，自检通过 |

#### 第 1 轮 reviewer 验收

**重跑（本人执行，退出码如实）**
- `python3 tools/infra/check_contract_spec_facts.py --self-test` ⇒ rc=0，尾行 `--self-test: 19/19 符合预期`，含 `PASS  A7 删首处 BLK 对 ⇒ rc=1 且点名 A7（残缺）`。
- `make check-contract-spec-facts` ⇒ rc=0；两侧 A7 均为 `{'TIMER': 15, 'PMEM_DMA': 32, 'BLK': 33, 'UART': 61}`，4 项 A7 断言全 PASS（字典相等 / == 合约 hart/pmem/blk/uart / DADAO-12 多源完整 / contract-see 多源完整）；合约分配表 `cfx_hart 15、cfx_pmem 32、cfx_blk 33、cfx_uart 61` 与之相等。
- `make check-tasks` ⇒ rc=0（提示「完成区已填但状态仍待验收」为报告型不阻断）；`make check-knowledge-refs` ⇒ rc=0（悬空 0）；`make check-dirs` ⇒ rc=0。
- 证据脚本：仓库根执行运行期证据目录内的 `run.sh` ⇒ `fails=0`、6/6 PASS、rc=0，跑后 `git status --porcelain -uall` 为空；在主工作树执行同一脚本 ⇒ `refusing to run in the main worktree`、rc=2（仓库根判据有效）。

**独立注入（cp 备份 + md5 对账；未用 git checkout/restore/stash）**
- 删 contract-see 首处 `` `BLK`⇒33、 ``（全文唯一）⇒ 脚本 rc=1，唯一失败项 `[FAIL] A7 contract-see 多源同行异步源清单完整 — 残缺行=[(52, ['TIMER', 'PMEM_DMA', 'UART'])]`，两条字典断言仍 PASS；cp 还原后 md5 `3a0e1d5d8545a400d0b657631a1b260c` 与注入前相同、回绿 rc=0。
- 旧 3 源各改一码：`TIMER`⇒15→14、`PMEM_DMA`⇒32→31、`UART`⇒61→60 ⇒ 三次均 rc=1 且 `[FAIL] A7 … 源 cfxha 相同` 指名 spec/contract 差异；每次还原后 md5 均复原。
- 证据脚本「删全部 BLK 对」分支 ⇒ `removed=6`、rc=1、点名 A7 字典不等；还原后 md5 复原、rc=0。

**约束核验**
- 「同行 ≥2 源必须四源齐全」非恒真：基线多源同行 DADAO-12 3 行、contract-see 4 行（`_current_body` 截附录/变更记录后 `incomplete=[]`），条件确实被触发；注入后该行变 3 源即红 ⇒ 可达 FAIL。与字典断言**响应不同**（单删只红完整性、全删才红字典），非两支同结果。
- 变更集 = `92aa6d943..HEAD` ∪ 未提交 0 项 = 2 文件（本任务书 + `tools/infra/check_contract_spec_facts.py`）；`git diff --unified=0` 全部落在 A7 段（旧 674–696）与 `self_test()`（旧 ≥1068），A2 `assert_reserved_cfx`（307–362）与基线逐行相同、A9 `scan_code`/`assert_code_literals` 无 hunk，门控逻辑内无 33/34 字面量，派生保留集 = 6–14、16–31、34–60 ⇒ A2 锚点与 A9 fixture 的 33→34 仅是随 spec-003 的自检数据适配，未改门控语义。
- 完成区 9 个非空行（≤30）、全书无构建树/源码安装树/临时目录/家目录/宿主绝对路径等运行期路径；契约 `BLK`=33 全文 6 处、正文 5 处与完成区一致；本人未 commit/push、未改门控逻辑。

**判决：Accepted**
finding（非阻断，交 architect 收尾）：① 证据脚本把自检尾行写死为 `19/19`（新增 case 会假红，方向偏严、不可凑绿）；② `--self-test` 临时树仍用脚本既有默认临时目录前缀，未按全局规则改用任务专属前缀（既有行为，非本任务引入）；③ 完成区「修改文件」列 1 项源码，实际变更集 2 项含任务书本身，已由提交审计对账。

#### 提交审计（architect）
- **档位**：`WIP:`（reviewer 尚未验收，任务书状态 `待验收`）。
- **提交号**：`399ac01b9`（`WIP: m23-infra-001 A7 异步源门控补 BLK=33`）。
- **文件集对账**：暂存 2 项 = 本任务书 + `tools/infra/check_contract_spec_facts.py`，与完成区「修改文件」逐项一致，无漏提/多提/越界。
- **抽核 rc**：`--self-test` 19/19 rc=0；`make check-contract-spec-facts` rc=0；独立注入单处 BLK 缺失 ⇒ rc=1 点名 `残缺行=[(52, ['TIMER','PMEM_DMA','UART'])]`，cp+md5 还原后回绿。
- **内容核验**：A7 抽取 `{TIMER:15, PMEM_DMA:32, BLK:33, UART:61}` 与 contract-see/DADAO-12 一致；新增「多源同行四源齐全」断言可达 FAIL；A2/A9 锚点改动仅限 `self_test()` 自检 fixture（保留集 33→34 随 spec-003），A2/A9 门控断言逻辑未改，不越界。

#### 验收后提交（architect）
- **交叉复核结论**：独立重跑 `--self-test` 19/19 rc=0、`make check-contract-spec-facts` rc=0；`git diff --unified=0` 全部 hunk 落在 A7 段（旧 674–696）与 `self_test()`（旧 ≥1087），A2 `assert_reserved_cfx`/A9 扫描函数无 hunk，门控逻辑（非 self_test，行 1–1070）grep `\b33\b|\b34\b` 0 命中 ⇒ A2/A9 仅 fixture 适配、未改门控语义；上一轮独立注入单删 BLK ⇒ rc=1 点名残缺行，与 reviewer 记录一致。finding ①`run.sh` 写死 19/19、②临时树默认前缀、③完成区列 1 项源码均非阻断，记录不改。Accepted 松紧合理。
- **验收提交号**：`d98f08676`（`m23-infra-001: 第 1 轮验收记录（reviewer Accepted）`）。
