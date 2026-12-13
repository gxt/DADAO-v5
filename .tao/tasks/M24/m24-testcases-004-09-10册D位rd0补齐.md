# m24-testcases-004: 09/10 册二进制 rd 源 D 位 rd0 用例补齐（18 文件）

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-testcases-001`（判据与写法）
**可并行分片**：否（同改 `tests/inst/` 与其生成物）
**预估**：3–4 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

按「每个 rd 源位有一个孤立 rd0 用例（另一源非 rd0）」审计 `tests/inst`，本任务 18 个二进制 `orrr` 文件缺**孤立 D=rd0**：

- **09 册（wyde，2）**：`cmp.sw`、`cmp.uw`（现有用例只有「两源同 rd0」，无法区分 C/D 源口）
- **10 册（byte，16）**：`add.sb`、`add.ub`、`cmp.sb`、`cmp.ub`、`div.sb`、`div.ub`、`mul.sb`、`mul.ub`、`rem.sb`、`rem.ub`、`rol.b`、`shl.b`、`shr.sb`、`shr.ub`、`sub.sb`、`sub.ub`

其中 `div.sb`、`div.ub`、`rem.sb`、`rem.ub` 正是「rd0 作除数」缺失（与 `m24-testcases-001` 的 `rem.so` 同一个坑）。

## 目标 / 范围

只改上述 18 个 `.S`（09 册 2 个、10 册 16 个），每个补 1 条 `TEST_AR_ORRR` 链例（C 非零、D=rd0），点号插在 `__TEST_END` 之前、fault 段点号顺延 1；不改宏、不改其它文件正文。

期望值按 `spec/SimRISC-04` 的**wyde（16 位）/ byte（8 位）**语义独立手算，逐族规则：

- `add.*`：`x + 0 = x`（按有符号/零扩展写满 64 位）
- `sub.*`：`x − 0 = x`
- `mul.*`：`x × 0 = 0`
- `cmp.*`：`cmp(x, 0)` ⇒ 有符号 −1/0/1；无符号 0/1
- `div.*`：`x / 0` ⇒ §1.4 定值表（`div.sb/sw/st/so` 全 1；`div.ub` 0xFF、`div.uw` 0xFFFF、`div.ut` 0xFFFFFFFF、`div.uo` 全 1，均零扩展写满）
- `rem.*`：`x mod 0` ⇒ 被除数（有符号符号扩展 / 无符号零扩展写满 64 位，§1.4 定值表）
- `shl.*` / `shr.*`：移位量为 0 ⇒ 结果 = 源值（按宽度语义）
- `rol.b`：循环量为 0 ⇒ 结果 = 源值

另需重生成入库数据（禁止手改）：
- `make inst-signature-data`（`expected.tsv`、`inputs.sha256`）
- `python3 tools/infra/check_case_ledger.py --write`（`tests/case-ledger.tsv`）

## 验收标准（逐条贴真实 rc / 输出）

1. `make validate-vectors` rc=0。
2. `make inst-signature-data` 后 `python3 tools/testcases/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tests/data/inst-signature/inputs.sha256` 全 OK。
3. `python3 tools/infra/check_case_ledger.py --write` 后 `make check-case-ledger` rc=0。
4. `make check-inst-asm` rc=0（275/275 镜像，检查点计数含新增 18 点）。
5. 本任务 18 个镜像在 **qemu、gem5** 实跑 PASS；chipyard 单例 <5 min 时同样实跑，超时记 `NOT-APPLICABLE` + 原因。
6. 可达 FAIL：至少抽 3 个文件（1 个 cmp、1 个 div/rem、1 个移位）把新增期望改错 ⇒ 对应镜像 rc=1 且退出码点名该点；`cp` 备份 + md5 对账还原后回绿（禁 `git checkout/restore`）。证据脚本固定写「运行期证据目录内的 `run.sh`」，主工作树执行 rc=2 拒跑。
7. `make check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs` rc=0。

## 约束

- 只改上述 18 个 `.S`、3 个生成物与本任务书；不碰 `spec/`、`.tao/contracts/`、宏层、其它册、`components/`、`Makefile`。
- 点号唯一、连续、≤127；fault 点号顺延，`.faulttab` 不留洞。
- 不 commit、不 push；完成区不写运行期路径；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 全量重跑 **142 项检查通过（FAIL=0，rc=0）**；覆盖 18 文件 HAND 独立手算（形状+值+点号连续）、`expected.tsv` 同值、生成物幂等、L1/L2 门控、qemu/gem5/chipyard 实跑、三处注入反例与变更集对账。
**修改文件**：
- `tests/inst/09-arith-logic-wyde/` 2 个 `.S`：`cmp.sw_orrr_rd.S`、`cmp.uw_orrr_rd.S`（各补点 16：D=rd0、C=rd6 非零；fault 16/17 → 17/18）
- `tests/inst/10-arith-logic-byte/` 16 个 `.S`：`add.sb`、`add.ub`、`cmp.sb`、`cmp.ub`、`div.sb`、`div.ub`、`mul.sb`、`mul.ub`、`rem.sb`、`rem.ub`、`rol.b`、`shl.b`、`shr.sb`、`shr.ub`、`sub.sb`、`sub.ub`（各 `_orrr_rd.S`；补 1 条 D=rd0 链例，fault 点号 +1；`cmp.*`/`rol.b`/`shr.*` 新点为 15，其余为 16）
- `tests/data/inst-signature/expected.tsv`、`tests/data/inst-signature/inputs.sha256`（`make inst-signature-data` 生成）
- `tests/case-ledger.tsv`（`check_case_ledger.py --write` 生成）
- 本任务书

**验收结果**（rc 均取被检命令自身）：
- `make validate-vectors` rc=0（156/156 M1 identities；275 `.S` 载体）。
- `make inst-signature-data` rc=0（275 镜像 / 4786 槽 = 原 4768 + 18；重跑 expected/inputs md5 不变）；`check_inst_sig.py --data-only` rc=0（静态期望 4747 / 运行期关系 39）；`sha256sum -c inputs.sha256` 287/287 OK。
- `check_case_ledger.py --write` rc=0（md5 幂等）；`make check-case-ledger` rc=0（5998 条：asm 5432 / lit 566，BASE 5980 + 18）。
- `make check-inst-asm` rc=0：275/275 镜像（链例 + 故障链 646 例）；18 个镜像检查点 13×16 + 5×15（字节 = 点号×8），逐个点名通过。
- `run_inst_tiny.py --platforms qemu,gem5` 18/18 PASS（逐镜像 `rc {'qemu': 0, 'gem5': 0}`）；chipyard 18/18 PASS（rc=0，单批约 10 s < 300 s）。
- 注入：`cmp.sw` 点 16 `0x1→0x2` ⇒ rc=1 且 `rc {'qemu': 16}`；`div.ub` 点 16 `0xFF→0xFE` ⇒ rc=1 且 `rc {'qemu': 16}`；`shr.ub` 点 15 `0x80→0x81` ⇒ rc=1 且 `rc {'qemu': 15}`；`cp`+md5 还原（与起始快照一致）后各自回绿 rc=0。
- `check-inst-headers`（275 文件）/ `check-inst-macro-scope` / `check-tests-index`（517 条）/ `check-knowledge-refs` 均 rc=0。
- 变更集（`BASE=$(git merge-base HEAD master)`，未提交 ∪ `$BASE..HEAD`）恰 22 文件 = 18 `.S` + 3 生成物 + 本任务书；主工作树执行 `run.sh` rc=2 拒跑。
- `check-run-artifacts` 已复核 **rc=0 / PASS**（A1 3、A2 2570、A3 `9433 new file(s) checked, 0 illegal`）：此前 001/002/003 的遗留日志名已按 `<任务号>-<purpose>` 规范修正（运行期文件，不入库）；本任务证据与实跑日志文件名均带任务号前缀。

**新发现/坑**：`check-inst-asm` 与 `run_inst_tiny` 的检查点行在镜像名与 `chain` 之间是**多空格对齐**（`grep -F "名 chain"` 会漏匹配），解析须用 `grep -E "\[PASS\] +<stem> +chain "`。`expected.tsv` 的期望列是大写 hex、手算核对须按整数比较（`%#x` 小写会造文本不等）。新点插在链尾时若把空白行也复制，`__TEST_END` 前会出现双空行（与 08 册 diff 格式不符），需把注释块插在既有空行之前。`div/rem` 的「rd0 作除数」与既有「除数寄存器装 0」是两条不同用例，前者才判 D 源口读出 0。运行期日志须落 `.work/log/<任务号>/` 且**文件名本身**以任务号前缀（`check-run-artifacts` A3 判 basename，目录名不算），`run_inst_tiny` 的 `--work-dir/--log-dir` 指向运行期临时目录以免其自带日志名违规。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

自主逐行审查 18 个 `.S` 的 diff、3 个生成物与证据脚本：

- 语义（按 `spec/SimRISC-09` wyde / `spec/SimRISC-10` byte 值语义独立手算，D=rd0 读出 0、C nonzero）：cmp.sw `cmp(0x7FFF,0)=+1`、cmp.uw `cmp(0x8000,0)=+1`；add/sub.sb `0x80±0` 符号扩展、add/sub.ub `0xFF±0` 零扩展；mul.sb/ub `x×0=0`（目的初值全 1 证覆盖）；cmp.sb `cmp(−1,0)=−1`、cmp.ub `cmp(0xFF,0)=+1`；div.sb 除零全 1、div.ub 0xFF、rem.sb 被除数符号扩展、rem.ub 零扩展（均 SimRISC-04 §1.4 定值表 + SimRISC-10 §1.3 IDL）；rol.b/shl.b 量 0 ⇒ 低 8 位零扩展原值；shr.sb 量 0 ⇒ 按 bit7 符号扩展、shr.ub ⇒ 零扩展。无平台输出反推。
- 宏参数序与 `TEST_AR_ORRR(pt,mnem,dst,dstinit,c,cval,d,dval,exp)` 一致；D=rd0 ⇒ 宏内 skip 装载；目的初值均 ≠ 期望（覆盖可辨）。
- 点号：18 文件链例 `1..15/16` 唯一连续、fault 紧随末点 +1（09 册两条 fault 17/18）无洞、≤127；`@@ [n]` 注释号同步且唯一（脚本现场扫描）。
- 生成物仅由两条命令产生，重跑 md5 幂等；新槽与手算值逐项一致（先手算后生成）。
- 证据脚本：主工作树 rc=2 拒跑；逐项打印期望/实际/检查 rc；计数现场派生；注入用独立 `inj/` phase 目录（harness/log 亦分离）；`cp`+md5 还原、无 `git checkout/restore/stash`、无 `tee` 吞码；变更集用「未提交 ∪ merge-base..HEAD」。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 18 文件只有 rd0 作 C，缺孤立 D=rd0 | ✅已修 | 18 个 `.S` 各补 1 条 D=rd0 链例 | `run.sh` 18×HAND + 18×SIG 全 PASS |
| fault 点号需顺延、注释需同步 | ✅已修 | `TEST_FAULT_ALU3` +1，09 册 `@@ [n]` 同步 | 点号现场扫描无洞、≤127 |
| 自建证据脚本首版有解析缺陷（md5 行、空格对齐、文本期望比较） | ✅已修 | 修 collect/gen-start/grep/期望串 | `run.sh` 全绿（FAIL=0） |

### 第 1 轮 architect 提交与文件集审核

- 档位：`WIP:`（状态 `待验收`、reviewer 未验收）
- 提交号：`8c729fa62`（`WIP: m24-testcases-004 09/10 册二进制 rd 源 D 位 rd0 用例补齐`，22 files changed）
- 文件集对账：staged 22 文件 = 18 `.S`（09 册 2 + 10 册 16）+ 3 生成物（`expected.tsv`/`inputs.sha256`/`case-ledger.tsv`）+ 本任务书，与完成区「修改文件」逐项一致；无越界（无 `spec/`/`.tao/contracts/`/宏层/其它册/`components/`/`Makefile` 改动）；无未跟踪残留。
- diff 性质：每 `.S` +1 条 `TEST_AR_ORRR` 链例（D=rd0、C 非零）+ fault 点号顺延 1；点号唯一连续、无洞、≤127；div/rem 除零定值按 `SimRISC-04 §1.4` 引用正确（`div.sb` 全 1、`div.ub` 0xFF、`rem.sb` 被除数符号扩展、`rem.ub` 零扩展）；18 条期望按 `SimRISC-09/10` 手算一致。

#### 第 1 轮 reviewer 验收

**重跑记录（全部本人执行，rc 取被检命令自身）**
- `make validate-vectors` rc=0：`156/156 M1 identities covered OK (… 275 .S carriers, 17 non-id carriers)`。
- `make inst-signature-data` rc=0（`275 镜像 / 4786 槽 relation=39 table=8 value=4739`）；重跑后 `expected.tsv`/`inputs.sha256`/`case-ledger.tsv` md5 与跑前逐字节同（`0678d013…`/`89ab0a3f…`/`630448d0…`）⇒ 生成物非手改、幂等。
- `check_inst_sig.py --data-only` rc=0（`275 镜像 / 4786 槽（静态期望 4747 / 运行期关系 39）`）；`sha256sum -c inputs.sha256` rc=0、`: OK` 287/287。
- `check_case_ledger.py --write` rc=0（md5 不变）；`make check-case-ledger` rc=0（`5998 条（asm 5432 / lit 566）`）。
- `make check-inst-asm` rc=0：`275/275 镜像通过（275 个 id；链例 + 故障链 646 例）`；其运行期日志中本任务 18 镜像全 `[PASS]`，检查点 13×16 + 5×15，与完成区一致。
- 4 个 L1 均 rc=0：`check-inst-headers`（275 文件/1071 头注释行）、`check-inst-macro-scope`（PASS，含既有 S9 WARN）、`check-tests-index`（517 条）、`check-knowledge-refs`（0 具体 `.work/**`）。
- 实跑（本人命令、独立 work/log 目录）：`run_inst_tiny --books-root tests/inst --platforms qemu,gem5` 18/18 PASS、逐镜像 `rc {'qemu': 0, 'gem5': 0}`；`--platforms chipyard` 18/18 PASS、`rc {'chipyard': 0}`。
- 证据脚本全量重跑 rc=0：`run.sh: 142 项检查，FAIL=0`（`[PASS]` 142 / `[FAIL]` 0），跑后工作树干净、18 个 `.S` md5 与起始快照全同。
- 主工作树执行（仅此一次）：在主工作树仓库根执行运行期证据目录内的 `run.sh` ⇒ 打印 `refusing to run in the main worktree (<主工作树根>)` **rc=2**。

**独立反证（`cp` 备份 + md5 对账，未用 checkout/restore）**
- `cmp.sw` 点16 `0x1→0x2` ⇒ rc=1、`[FAIL] cmp.sw_orrr_rd.S chain 检查点 16 / rc {'qemu': 16}`；还原 md5 `6a3e6075…` 与快照同，回绿 rc=0。
- `div.ub` 点16 `0xFF→0xFE` ⇒ rc=1、`rc {'qemu': 16}`；还原 `2b20df6b…`，回绿 rc=0。
- `shr.ub` 点15 `0x80→0x81` ⇒ rc=1、`rc {'qemu': 15}`；还原 `0c87db88…`，回绿 rc=0。
- 终态：`git status --porcelain -uall` 空；09/10 册 42 个 `.S` md5 全 OK；3 个生成物 md5 复原。

**独立语义手算（按 spec，不采信实现/平台输出）**：18 条逐条核 `SimRISC-09 §1.2`（cmp.sw `cmp(0x7FFF,0)=+1`、cmp.uw `cmp(0x8000,0)=+1`，−1/0/1 写满 64 位）、`SimRISC-10` IDL（add/sub.sb 符号扩展、add/sub.ub 零扩展、mul×0=0、cmp.sb `−1→0xFF…FF`、cmp.ub `0xFF→1`、shl.b/rol.b 量 0 ⇒ 低 8 位零扩展 `0x81`、shr.sb 量 0 ⇒ `0xFF…FF80`、shr.ub ⇒ `0x80`）、`SimRISC-04 §1.4` 定值表（`div.sb` 全 1、`div.ub` `0xFF`、`rem.sb` 被除数符号扩展 `0xFF…FFFB`、`rem.ub` 零扩展 `0xFB`）——18/18 与 `.S` 内联期望及 `expected.tsv` 新增 18 行一致；宏参数序 = `(pt,mnem,dst,dstinit,c,cval,d,dval,exp)`，D=rd0 由 `.ifnc` 跳装载读出 0，18 条 dstinit ≠ exp。
- 点号现场扫描：链例 `1..N` 连续、fault 紧随无洞、`@@ [n]` 唯一、max ≤127、孤立 D=rd0 恰 1 条 ⇒ `BAD=0/18`。
- 文件集：`git show --name-only 8c729fa62 ∪ b5759eba8`（22 文件）与「未提交 ∪ `$(git merge-base HEAD master)`..HEAD」**逐行相同**；18 `.S`+3 生成物+本任务书，无 `spec/`/`.tao/contracts/`/宏层/`Makefile`/其它册越界。

**约束核验**：完成区 25 行 ≤30；无具体 `.work/**`、`/tmp/`、家目录路径（`.work/log/<任务号>/` 属 `<>` 形豁免，且 `check-knowledge-refs` rc=0）；未 commit/push，HEAD 仍 `b5759eba8`；验收前快照 `git status` 空 + 本任务书 md5 `218ce956…`，验收后仅本任务书 1 处改动（本记录）。

**Finding（不阻断，交 architect 收尾改）**：完成区称 `check-run-artifacts`「整体 rc=2（180 条来自 001/002/003 遗留日志）」——本人重跑两次均 **rc=0 / `check-run-artifacts: PASS` / 0 FAIL**（A1 3 PASS、A2 2570 PASS、A3 `9433 new file(s) checked, 0 illegal`）。该门控不在本任务 7 条验收标准内，其「本任务日志 0 违规」一句本人核为真，方向偏保守（声称红、实测绿），建议按实测改写。

**判决：Accepted** —— 7 条验收标准与全部硬约束在我本人重跑下通过；仅上述 1 条文档级口径待 architect 修正。
