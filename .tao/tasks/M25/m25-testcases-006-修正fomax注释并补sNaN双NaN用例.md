# m25-testcases-006: 修正 fomax 注释并补 fomax/fomin sNaN+sNaN 用例

**模块**：testcases
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（两个向量文件与签名生成物）
**预估**：20–40 min
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-25 复核 `fomax`/`fomin`/`fomul`/`foqcmp` 测试向量时指出两项问题：

1. `tdd/inst/07-floating-point/fomax_orrr_rf.S` 第 39 行注释 `max(qNaN, sNaN) = canonical qNaN + NV` 左右源写反：第 40 行实际操作数为 `rf6=0x7FF0000000000001`（sNaN）、`rf7=0x7FF8000000000000`（qNaN），应为 `max(sNaN, qNaN) = canonical qNaN + NV`。
2. `fomax_orrr_rf.S` 与 `fomin_orrr_rf.S` 缺少 `sNaN + sNaN`（双源均为 signaling NaN）测试；`SimRISC-07 §2.4`（双 NaN 定义）与 `contract-fp §19`：双 NaN 任意 qNaN/sNaN 组合返回 canonical quiet NaN（fo `0x7FF8000000000000`），任一输入为 sNaN ⇒ 置 NV（`0x01`）；现有双 NaN 用例仅覆盖 `qNaN + qNaN`（点 12）与 `qNaN/sNaN` 混合（点 13），缺 `sNaN + sNaN`。

## 目标 / 范围

1. `fomax_orrr_rf.S` 第 39 行注释改为 `max(sNaN, qNaN) = canonical qNaN + NV`；第 40 行用例不动。
2. `fomax_orrr_rf.S` 与 `fomin_orrr_rf.S` 各补 1 条 `sNaN + sNaN` 双 NaN 用例：两源均取 sNaN（如 `0x7FF0000000000001`、`0x7FF0000000000002`），期望 `0x7FF8000000000000`（canonical qNaN）+ `0x01`（NV）；点号放在收窄补点之后、legality 之前，全文件点号重排为连续唯一（现有点 1..22 + 新增 23 + legality 顺延 24）；使用 `TEST_FP3`，注释写明双 NaN 任意 sNaN 组合规则并引 `SimRISC-07 §2.4`/`contract-fp`。
3. 重生成入库数据（禁手改）：`make inst-signature-data`（更新 `tdd/data/inst-signature/{expected.tsv,inputs.sha256}`；两文件各新增一个结果槽，`expected.tsv` 应出现新点 23 的期望与点号顺延）、`python3 tdd/tools/check_case_ledger.py --write`（更新 `tdd/case-ledger.tsv`）。
4. 不改 `fomul_orrr_rf.S`/`foqcmp_orrr_rf.S` 及其它文件、宏、`tdd/inst.yaml`、`inventory.md`、spec/contracts/RTL。

## 验收标准

1. `fomax_orrr_rf.S` 第 39 行含 `max(sNaN, qNaN)` 且不含 `max(qNaN, sNaN)`；两份文件各含 1 条 sNaN+sNaN 用例（期望 `0x7FF8000000000000`、flags `0x01`），点号 `1..24` 连续唯一；其余行除点号顺延外无改动；`fomul`/`foqcmp` 文件与 BASE 无 diff。
2. 生成物按 `make inst-signature-data` / `check_case_ledger.py --write` 重生成并幂等；`python3 tdd/tools/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK；`make check-vectors` rc=0；`make check-case-ledger` rc=0。
3. `make check-inst-asm` rc=0（275/275 镜像）；受影响 `fomax_orrr_rf`/`fomin_orrr_rf` 两镜像在 `qemu`、`gem5`、`chipyard` 三平台实跑 PASS（`tdd/ee-tiny/run_inst_tiny.py --vectors tdd/inst/07-floating-point --id <id> --platforms chipyard,qemu,gem5`；如某平台暴露实现缺陷，如实记录不得伪报 PASS）。
4. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原）：① 回退 `fomax` 第 39 行旧注释 ⇒ 文本断言 FAIL 并点名；② 将 fomin 新增点 23 的 flags 改为 `0x00`（或期望改错）⇒ 文本/数据断言 FAIL 并点名点 23；还原后回绿且 md5 一致；`git diff --name-only` 非空确认。
5. 一键证据脚本落运行期证据目录内的 `run.sh`：默认段与注入段 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=$(git merge-base HEAD master)`）仅含声明文件。
6. 门控 rc=0：`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs`（基线红 `discussing.md` 悬空 `contract-uart.md` 按逐行 diff 归因，勿写死行号）、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有红逐行归因）。完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；不 commit/push。

## 约束

- 允许改：`tdd/inst/07-floating-point/{fomax_orrr_rf,fomin_orrr_rf}.S`、`tdd/data/inst-signature/{expected.tsv,inputs.sha256}`、`tdd/case-ledger.tsv`、本任务书；不改其它文件。
- 不 commit/push；注入还原禁 `git checkout/restore/stash`；临时目录与日志命名按 `AGENTS.md` §8；注释按 `AGENTS.md` §9。

## 完成区

**测试结果**：通过 25/25（默认段）+ 16/16（注入段）；无失败。`make check-inst-asm` rc=0（275/275 镜像，654 例）；`fomax_orrr_rf`/`fomin_orrr_rf` 在 chipyard/qemu/gem5 三平台各 rc=0（检查点 23）；生成物重生成幂等，`check_inst_sig.py --data-only`/`sha256sum -c`/`check-vectors`/`check-case-ledger` rc=0；`make check` 仅在基线红 `check-knowledge-refs`（`discussing.md` 悬空 `contract-uart.md`）退出，与 BASE 逐行 diff 为空。

**修改文件**：
- `tdd/inst/07-floating-point/fomax_orrr_rf.S`
- `tdd/inst/07-floating-point/fomin_orrr_rf.S`
- `tdd/data/inst-signature/expected.tsv`
- `tdd/data/inst-signature/inputs.sha256`
- `tdd/case-ledger.tsv`
- `.tao/tasks/M25/m25-testcases-006-修正fomax注释并补sNaN双NaN用例.md`

**验收结果**：
- `fomax_orrr_rf.S` 第 39 行为 `max(sNaN, qNaN) = canonical qNaN + NV`；两文件各新增点 23（sNaN `0x7FF0000000000001`、`0x7FF0000000000002` ⇒ `0x7FF8000000000000` + `0x01`），点号 1..24 连续唯一、legality 顺延 24；`fomul`/`foqcmp` 与 BASE 无 diff。
- 生成物：`expected.tsv` +2 行（两文件点 23）；`inputs.sha256` 两向量哈希更新；`case-ledger.tsv` 两文件点 23 新增、legality 23→24；重生成前后 md5 不变。
- 注入（独立 phase 目录，`cp`+md5 还原）：① 回退 fomax 第 39 行旧注释 ⇒ 文本断言 FAIL 且点名 `fomax_orrr_rf.S:39`；② fomin 点 23 flags 改 `0x00` ⇒ 文本/数据断言 FAIL 且点名点 23；还原后 md5 一致并回绿，注入后 `git diff --name-only` 非空。
- 证据脚本：运行期证据目录内的 `run.sh` 默认段 rc=0、注入段 rc=0；主工作树拒绝 rc=2；变更集（未提交 ∪ `$BASE..HEAD`）仅含声明文件。
- 门控：`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check` 均 rc=0；`check-knowledge-refs` 与 BASE 逐行 diff 为空；`make check` 仅该基线红。

**新发现/坑**：无。

**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

- 语义：新增点 23 两源均为 sNaN，按 `SimRISC-07 §2.4` 第 5 条 / `contract-fp §19` 双 NaN 返回 canonical qNaN `0x7FF8000000000000`、任一输入 sNaN 置 NV `0x01`；点号 1..24 连续唯一、legality 24；旧点与合法性编码未动；`fomul`/`foqcmp` 未动。
- 注释：第 39 行左右源与第 40 行操作数一致（rf6=sNaN、rf7=qNaN）；新增注释含双 NaN 规则与规范指针，无任务号/日期/辩解语。
- 数据与脚本：`expected.tsv` 源行号由生成器重算、`inputs.sha256` 与现场哈希一致、`case-ledger.tsv` 仅相关行变更；注入段用独立 phase 目录，还原用 `cp`+md5，变更集含未提交与 `$BASE..HEAD`，无 `tee` 吞码。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 注入①断言在 `check.py` 中名为 `fomax line 39 ...`，未按约定点名 `fomax_orrr_rf.S:39`（首轮注入段 rc=1） | ✅已修 | `check.py` 两条第 39 行断言改为 `fomax_orrr_rf.S:39 ...` | 重跑注入段 rc=0（16/16 PASS），见运行期日志目录 |


### 第 1 轮 architect 提交与文件集审核

- 档位：WIP（任务 `待验收`，reviewer 尚未验收）。
- 文件集对账：`git status --porcelain` 6 文件（本任务书 + 2 `.S` + `expected.tsv`/`inputs.sha256`/`case-ledger.tsv`）与完成区「修改文件」逐项一致；无漏提/多提/越界；`tdd/inst.yaml`/`inventory.md`/宏/`fomul`/`foqcmp`/spec/contracts/RTL 未动。
- 注释语义核验：`fomax_orrr_rf.S` 第 39 行 `max(qNaN, sNaN)`→`max(sNaN, qNaN)`（与第 40 行 rf6=sNaN、rf7=qNaN 一致）；两文件各补点 23 sNaN+sNaN（`0x7FF0000000000001`、`0x7FF0000000000002` ⇒ `0x7FF8000000000000` + `0x01` NV），与 `SimRISC-07 §2.4` 第 5 条（双 NaN 任意组合 ⇒ canonical qNaN、任一 sNaN ⇒ NV）、`contract-fp §19` 一致；点号 1..24 连续唯一、legality 顺延 24。
- 生成物幂等：`make inst-signature-data`（275 镜像/4811 槽）与 `check_case_ledger.py --write` 重跑后 `expected.tsv`/`inputs.sha256`/`case-ledger.tsv` md5 三份不变；`expected.tsv` +2 行（两文件点 23）、`case-ledger.tsv` 点 23 新增 + legality 23→24。
- 门控抽核 rc=0：`check-manifests-guard`、`check-task-number-refs`、`check-milestone-residue`、`check-case-ledger`、`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`；`check-knowledge-refs` 唯一红 `discussing.md` 悬空 `contract-uart.md`（基线红、非本任务引入）。
- 提交号：`438617c5d439d5a7e74bc09f5ff80866080c099c`


### 第 1 轮 reviewer 验收

- **重跑记录（reviewer 亲自执行，退出码取自被检命令本身）**：
  1. 证据脚本默认段（仓库根执行运行期证据目录内的 `run.sh`）：`default: PASS`，`PASS=25 FAIL=0`，rc=0。其中：`make inst-signature-data` 与 `check_case_ledger.py --write` 重生成后三生成物 md5 不变（幂等）；`check_inst_sig.py --data-only` rc=0；`sha256sum -c` 287/287 OK、非 OK 0；`check-vectors`/`check-case-ledger` rc=0；`check-inst-headers`/`check-inst-macro-scope`/`check-tests-index`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check` 全 rc=0；`check-knowledge-refs` 当前与 BASE 抽取树逐行 diff 为空（两侧同为唯一红 `discussing.md` 悬空 `contract-uart.md`，rc 均 1）；`make check` rc=2 且仅停在该基线红；`check-inst-asm` rc=0（275/275 镜像、654 例）；`fomax_orrr_rf`/`fomin_orrr_rf` × chipyard/qemu/gem5 各 rc=0、JSON 核检查点 23、三平台 rc 全 0；变更集（未提交 ∪ `ad3a74243..HEAD`）= 6 文件全在声明内。
  2. 注入段 `run.sh --inject`：rc=0，`PASS=16 FAIL=0`；两路注入均可达 FAIL 且点名（`fomax_orrr_rf.S:39`、`fomin_orrr_rf.S point 23`），`cp`+md5 还原后回绿。
  3. 主工作树执行同一脚本：`refusing to run in the main worktree`，rc=2。
  4. **独立反例注入（reviewer 自选，非脚本内置两路）**：把 fomax 点 23 第二源改为 `0x7FF0000000000003`（注入前 `cp` 备份 + 记 md5）⇒ 重跑同一 `run.sh --inject` rc=1，报 `FAIL fomax_orrr_rf.S point 23 max(sNaN, sNaN) canonical qNaN + NV` 并点名被改行；`cp` 还原后 md5 与注入前相等（`42099cc6442f918d3c9159dde987ec88`），重跑 rc=0（16/0）。
- **快检查**：`fomax_orrr_rf.S:39` = `max(sNaN, qNaN) = canonical qNaN + NV` 且不含旧串；两文件点 23 均 sNaN `0x7FF0000000000001`+`0x7FF0000000000002` ⇒ `0x7FF8000000000000` + `0x01`，点号 1..24 连续唯一、legality 顺延 24；`fomul`/`foqcmp`/`tdd/inst.yaml`/`inventory.md` 与 BASE 零 diff；语义对 `SimRISC-07 §2.4` 双 NaN 第 5 条、`contract-fp §19`（minmax 节）核对一致。
- **对账**：验收前后目标 5 文件 md5 与开跑前快照逐项相等，`git status --porcelain -uall` 除本任务书（即本记录）外无任何改动；architect 留痕提交号 `438617c5d439d5a7e74bc09f5ff80866080c099c` 与 `git cat-file -t` 的真实 commit 相符（HEAD `11e90c60b74f5aaff1649cb71f8a49e8edd941a2`）；完成区「修改文件」6 项与变更集逐项一致；完成区数字（25/25、16/16、275/275、三平台 rc=0）与本人重跑一致。
- **过程披露**：首轮注入段曾与默认段前约一分钟并行启动（reviewer 误操作）；该窗口只可能造成假红、不可能造成假绿，且事后 5 文件 md5 与开跑前快照逐项相等、文本/数据断言在后续串行重跑中复验全绿。
- **判决：Accepted**。验收命令块全过（快检查全量重跑 + 三平台与 275 镜像重跑 + 脚本注入与独立注入可达 FAIL 并还原回绿），约束无违反。

### 第 1 轮 architect 交叉复核（/complete 步骤 2.5）

- **独立抽核（退出码取自被检命令本身，均原样复核）**：
  1. 语义对表：`fomax_orrr_rf.S:39` = `max(sNaN, qNaN) = canonical qNaN + NV`，与第 40 行操作数（rf6=0x7FF0000000000001=sNaN、rf7=0x7FF8000000000000=qNaN）一致；两文件点 23 均 `0x7FF0000000000001`+`0x7FF0000000000002` ⇒ `0x7FF8000000000000`+`0x01`，与 `SimRISC-07 §2.4` 第 5 条（双 NaN 任意组合 ⇒ canonical qNaN、任一 sNaN ⇒ NV）、`contract-fp §19` minmax 逐字一致。
  2. 点号 1..24 连续唯一：两文件均 `TEST_FPENC` 1,2 + `TEST_FP3` 3..23 + `TEST_FAULT_FP` 24（legality 23→24）；`fomul`/`foqcmp`/`tdd/inst.yaml`/`inventory.md` 不在变更集。
  3. 变更集 6 文件（`git diff --name-only master..HEAD`）与完成区「修改文件」逐项一致，无漏提/多提/越界；`git cat-file -t 438617c5d439d5a7e74bc09f5ff80866080c099c`=commit、`11e90c60b74f5aaff1649cb71f8a49e8edd941a2`=commit（HEAD），提交号真实。
  4. 生成物：`expected.tsv` +2 行（两文件点 23 canonical qNaN）、`inputs.sha256` 两向量哈希更新且与 `git show` 现场哈希逐字节相等、`case-ledger.tsv` 点 23 新增 + legality 23→24；`check_inst_sig.py --data-only` rc=0（275 镜像/4809 槽）、`check-case-ledger` rc=0（6031 条）。
  5. 门控抽核 rc=0：`check-manifests-guard`、`check-task-number-refs`、`check-case-ledger`、`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`（275/275）、`check-dirs`、`check-milestone-residue`；`check-knowledge-refs` 唯一红 = `.tao/knowledge/discussing.md:45` 悬空 `contract-uart.md`（该文件不在变更集，逐行 diff 归因 = 基线红、非本任务引入）。
- **过程披露确认**：reviewer 首轮注入段曾与默认段前约一分钟并行启动（已自陈），该窗口仅可能假红、不可能假绿；事后 5 文件 md5 与开跑前快照逐项相等 + 后续串行重跑全绿，复核采信。
- **对账**：本复核新增记录仅落本任务书；`git status --porcelain -uall` 除本任务书外无改动；完成区数字（25/25、16/16、275/275、三平台 rc=0）与 reviewer 重跑一致，未发现遗漏验收项或约束违反。
- **结论：确认 Accepted**。reviewer 判决不过严不过松，六项验收标准全覆，约束无违反。
