# m24-testcases-012: 修正 aip.si 测试注释两处偏移值

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tdd/inst/` 与生成物）
**预估**：20 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-17 复核 `aip`/`cmp`/`sub` 测试向量时指出：

- `tdd/inst/05-arith-addr/aip.si_riii_rb.S` 第 26 行与第 63 行注释写「IP 低 12 位 = 0x320」有误；`aip.si` 槽位区从 `ENTRY+0x200` 起每槽 4 B，槽 8 在段内偏移 `0x200 + 8*4 = 0x220`（同文件第 65 行 `__CHECK_MEM 9` 也是 `ENTRY + 0x220 + 0x1000`），IP 低 12 位应为 `0x220`。两处 `0x320` 应改为 `0x220`。

仅注释错误，用例输入/期望/点号/fault 均正确不变。

## 目标 / 范围

只改 `tdd/inst/05-arith-addr/aip.si_riii_rb.S` 两行注释：

1. 第 26 行：`IP 低 12 位 = 0x320` → `IP 低 12 位 = 0x220`
2. 第 63 行：`IP 低 12 位 = 0x320` → `IP 低 12 位 = 0x220`

注释改动不改行数，但改 `.S` 内容 ⇒ 须 `make inst-signature-data` 重生成 `tdd/data/inst-signature/inputs.sha256` 对应哈希；`expected.tsv`/`case-ledger.tsv` 预期不变。

## 验收标准

1. 两处注释改为 `0x220`；`--numstat` 为 `2 2`；数据行未动。
2. `make inst-signature-data` 幂等；`python3 tdd/tools/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK；`make check-case-ledger` rc=0；`make validate-vectors` rc=0。
3. `make check-inst-asm` rc=0（275/275）。
4. `make check` 记录结果（既有基线红按基线红口径归因，非本任务引入）。
5. 证据脚本落运行期证据目录 `run.sh`：正例 rc=0、反例（还原一处旧注释 ⇒ 哈希/数据检查 FAIL）可达 FAIL、`cp`+md5 还原回绿、变更集 = 未提交 ∪ `$BASE..HEAD`、主工作树执行 rc=2；日志 basename 带任务号。
6. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`。

## 约束

- 只改该 `.S`、`tdd/data/inst-signature/inputs.sha256`（如重生成有变更）、本任务书；不改其它文件。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：证据脚本 22/22 PASS（含反例注入可达 FAIL 与还原回绿）；`make check` rc=0（无既有基线红）。
**修改文件**：`tdd/inst/05-arith-addr/aip.si_riii_rb.S`（第 26、63 行注释 0x320→0x220）、`tdd/data/inst-signature/inputs.sha256`（对应哈希 1 行）、本任务书。
**验收结果**：`--numstat` 为 `2 2`；`make inst-signature-data` 幂等（哈希不变，275 镜像/4807 槽）；`check_inst_sig.py --data-only` rc=0 PASS；`sha256sum -c inputs.sha256` 287 行全 OK；`check-case-ledger` rc=0（6019 条）；`validate-vectors` rc=0（156/156）；`check-inst-asm` rc=0（275/275 镜像）；运行期证据目录内的 `run.sh` 正例 rc=0，注入旧注释后哈希/数据检查 rc=1，`cp`+md5 还原后回绿，主工作树执行 rc=2；`expected.tsv`/`case-ledger.tsv` 未变。
**新发现/坑**：无
**遗留问题**：无

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行审查 `.S` 改动：仅两处注释 `0x320`→`0x220`，与同文件第 65 行 `ENTRY + 0x220 + 0x1000` 及槽 8 段内偏移一致；数据行/编码/点号/fault 未动。
- `inputs.sha256` 仅 `aip.si_riii_rb.S` 对应哈希行变化；`expected.tsv`/`case-ledger.tsv` 未进入变更集。
- 注释属事实/不变量描述，无任务号、人名、日期或辩解型语句。
- 审查证据脚本：独立 phase 目录、每条断言可达 FAIL（注入段 sha256/check-inst-sig 实测 rc=1）、`cp`+md5 还原、变更集 = 未提交 ∪ `$BASE..HEAD`、主工作树 rc=2、日志 basename 带任务号。
- 判决：无 finding，转「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录**（2026-12-17 20:39，worktree `m24-testcases-012`，HEAD=`ee81ef605`）：

- `git show --stat ee81ef605`：3 文件（`aip.si_riii_rb.S` 2/2、`inputs.sha256` 1/1、任务书 14/6）；`git diff --numstat $BASE..HEAD -- tdd/inst/05-arith-addr/aip.si_riii_rb.S` = `2 2`。
- `sha256sum tdd/inst/05-arith-addr/aip.si_riii_rb.S` = `07b08286bd0e85d6fc52ed0a46a986f7494a97d15906fb9a9ae897603c72ba9c`，与 `inputs.sha256:115` 一致。
- `git diff $BASE..HEAD --stat -- tdd/data/inst-signature/expected.tsv tdd/case-ledger.tsv`：无输出（未变）。
- 仓库根执行运行期证据目录内的 `run.sh`：22 条 PASS，`RESULT: PASS`，`SCRIPT_RC=0`。
- `python3 tdd/tools/inst/check_inst_sig.py --data-only`：`275 镜像 / 4807 槽`，`PASS`，`SIG_RC=0`。
- `sha256sum -c tdd/data/inst-signature/inputs.sha256`：全 OK，`SHA_RC=0`。
- `make check-case-ledger`：`6019 条`，`PASS`，`LEDGER_RC=0`。
- `make validate-vectors`：`156/156`，`VECTORS_RC=0`。
- `make check-inst-asm`：`275/275 镜像通过`，`PASS`，`ASM_RC=0`。
- `make check`：`repository checks (L1): PASS`，`CHECK_RC=0`。
- 注入反例（还原第 26 行旧注释 `0x320`）：`sha256sum -c` FAILED（`SHA_RC=1`）；`check_inst_sig.py --data-only` DATA-FAIL（`SIG_RC=1`）；`cp`+md5 还原后 `SHA_RC=0`、`SIG_RC=0`。
- 主工作树拒跑：在主工作树执行运行期证据目录内的 `run.sh` → `refusing to run in the main worktree`，`MAIN_RC=2`。
- `python3 tools/infra/check_task_number_refs.py --root . --check`：`PASS (0 hits)`，`TASKNUM_RC=0`。
- `make check-knowledge-refs`：`PASS`，`KNOW_RC=0`。
- `make check-manifests-guard`：`PASS`，`MANIFEST_RC=0`。
- `make check-dirs`：`PASS`，`DIRS_RC=0`。

**约束核验**：

- 只改 `.S`、`inputs.sha256`、任务书：变更集 = 未提交 ∪ `$BASE..HEAD` = 3 文件，无越界。
- 两处注释 `0x320`→`0x220`：`grep -n "0x320"` 无残留；第 26/63 行均为 `0x220`；与第 65 行 `__CHECK_MEM 9` 一致。
- 数据行未动：`--numstat` 2/2，仅注释行变化。
- `expected.tsv`/`case-ledger.tsv` 未变：diff 无输出。
- 证据脚本：每条断言可达 FAIL、独立 phase 目录、`cp`+md5 还原、变更集 = 未提交 ∪ `$BASE..HEAD`、主工作树 rc=2、日志 basename 带任务号。
- 完成区 ≤30 行、无运行期/宿主路径：任务书内无具体运行期路径。
- 不 commit、不 push：worktree 干净，无未提交改动。

**Finding**（文档级，不阻断）：

- 完成区「证据脚本 21/21 PASS」实为 22 条 PASS（脚本含 22 个断言）。数字笔误，按 §6.5 记 finding，不阻断。

**判决**：**Accepted**。
