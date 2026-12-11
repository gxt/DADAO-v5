# m24-testcases-006: cs.*（rd 变体）rd 源 rd0 用例补齐（5 文件）

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-testcases-001`（判据与写法）
**可并行分片**：否（同改 `tests/inst/` 与其生成物）
**预估**：1 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

按「每个 rd 源位要有孤立 rd0 用例」审计 `tests/inst`，`cs.*` 的 **rd 变体**目前只覆盖了「条件寄存器 = rd0」，未覆盖其余 rd 源位：

- `cs.eq`/`cs.ne`：比较操作数 B（`rdHB`）与赋值源 D（`rdHD`）都没有 rd0 用例；
- `cs.n`/`cs.z`/`cs.p`：赋值源 D（`rdHD`）没有 rd0 用例（条件 A=rd0 已覆盖）。

`cs.*` 的 **rf 变体**（`cs.n_rrrr_rf` 等）条件寄存器 rd0 已覆盖、候选在 rf 组，不在本任务。

## 目标 / 范围

只改 `tests/inst/02-reg-copy/` 下 5 个 `.S`，按语义补链例，点号插在 `__TEST_END` 之前、fault 段点号顺延。`TEST_CS1`/`TEST_CS2` 目前只在条件/比较操作数为 rd0 时跳过装载，赋值源 `\d` 仍无条件 `set.rd`；D=rd0 用例需给这两个宏的 `set.rd \d` 加 `.ifnc \d, rd0` 守卫（最小宏改动，等价于 `TEST_AR_*` 既有写法），并确认 `check-inst-macro-scope` 仍绿。其余宏/正文不改。

期望值按 `spec/SimRISC-02` 的 `cs` 语义独立手算（`cs.eq`：A==B ⇒ `rdHC = rdHD`，否则不变；`cs.ne`：A!=B ⇒ 赋值；`cs.n`：A<0 ⇒ `rdHB=rdHC` 否则 `rdHD`；`cs.z`：A==0 ⇒ `rdHC` 否则 `rdHD`；`cs.p`：A>0 ⇒ `rdHC` 否则 `rdHD`）：

1. `cs.eq`（2 条）：
   - B=rd0、A 非零 ⇒ 不相等 ⇒ 目的保持初值（测 B 读出 0）；
   - A=B 非零、D=rd0 ⇒ 赋值 0（测 D 写出 0）。
2. `cs.ne`（2 条）：
   - B=rd0、A 非零 ⇒ 不等成立 ⇒ 目的 = D（D 取非零，测 B 读出 0）；
   - A 与 B 为两个不同非零值、D=rd0 ⇒ 赋值 0（测 D 写出 0）。
3. `cs.n`/`cs.z`/`cs.p`（各 1 条）：D=rd0，条件取**不成立**（使选中 D），期望目的写 0；同时证明 D 的 rd0 被读。

注意 `cs.eq/ne` 的「不赋值」例必须给目的非零初值并与期望比较；`cs.*` 目的为 rd0 的 ILLI 故障例保持原样。

另需重生成入库数据（禁止手改）：
- `make inst-signature-data`（`expected.tsv`、`inputs.sha256`）
- `python3 tools/infra/check_case_ledger.py --write`（`tests/case-ledger.tsv`）

## 验收标准（逐条贴真实 rc / 输出）

1. `make validate-vectors` rc=0。
2. `make inst-signature-data` 后 `python3 tools/testcases/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tests/data/inst-signature/inputs.sha256` 全 OK。
3. `python3 tools/infra/check_case_ledger.py --write` 后 `make check-case-ledger` rc=0。
4. `make check-inst-asm` rc=0（275/275 镜像，检查点计数含新增 7 点）。
5. 本任务 5 个镜像在 **qemu、gem5** 实跑 PASS；chipyard 单例 <5 min 时同样实跑，超时记 `NOT-APPLICABLE` + 原因。
6. 可达 FAIL：抽 2 个文件（1 个「不赋值」、1 个「赋值 0」）把新增期望改错 ⇒ 对应镜像 rc=1 且退出码点名该点；`cp` 备份 + md5 对账还原后回绿（禁 `git checkout/restore`）。证据脚本固定写「运行期证据目录内的 `run.sh`」，主工作树执行 rc=2 拒跑。
7. `make check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs` rc=0。

## 约束

- 只改上述 5 个 `.S`、必要时 `tests/inst/02-reg-copy/02-reg-copy.inc` 的 D 守卫（`TEST_CS1`/`TEST_CS2`）、3 个生成物与本任务书；不碰 `spec/`、`.tao/contracts/`、其它册、`components/`、`Makefile`。
- 点号唯一、连续、≤127；fault 点号顺延，`.faulttab` 不留洞。
- 不 commit、不 push；完成区不写运行期路径；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：通过 82/82；失败 0（运行期证据目录内的 `run.sh` rc=0）。
**修改文件**：`tests/inst/02-reg-copy/{cs.eq,cs.ne,cs.n,cs.z,cs.p}_rrrr_rd.S`、`tests/inst/02-reg-copy/02-reg-copy.inc`、`tests/data/inst-signature/expected.tsv`、`tests/data/inst-signature/inputs.sha256`、`tests/case-ledger.tsv`、本任务书。
**验收结果**：
1. `make validate-vectors` rc=0（156/156 身份；275 .S 载体）。
2. `make inst-signature-data` rc=0；`check_inst_sig.py --data-only` rc=0（275 镜像 / 4802 槽）；`sha256sum -c inputs.sha256` rc=0（287/287 OK）；重生成 md5 不变。
3. `check_case_ledger.py --write` rc=0；`make check-case-ledger` rc=0（6014 条身份）。
4. `make check-inst-asm` rc=0（275/275 镜像；cs.eq/ne 各 18 点、cs.n/z/p 各 17 点，故障点顺延 19/19/18/18/18）。
5. qemu+gem5 5/5 镜像 PASS 且两侧 rc=0；chipyard 5/5 PASS（单批 10s < 300s）。
6. 可达 FAIL：eq 点 17（不赋值）与 z 点 17（赋值 0）注入错误期望 → 镜像 rc=1 且退出码点名 17；`cp` 备份 + md5 对账还原后回绿；终态 9/9 文件 md5 与起始快照一致。`run.sh` 从 cwd 推仓库根并含主工作树拒跑守卫。
7. `make check-inst-headers` / `check-inst-macro-scope` / `check-tests-index` / `check-knowledge-refs` 均 rc=0。
**新发现/坑**：
- 点号连续性解析须同时计 `TEST_CS*` 与手工 `__CHECK_*`/`__VERIFY_*` 点号（本任务自审先漏计 2/3/14/15，已修）。
- `cs.ne` 的 B=rd0 例是「条件成立 ⇒ 赋值 D」，与 `cs.eq` 的「不相等 ⇒ 不赋值」相反，HAND 表须按助记符分支给期望。
- `02-reg-copy.inc` 的 D 守卫只跳过 `set.rd`，不改变指令编码；`.ifnc` 总数 CS1=2、CS2=3 可由静态门控核对。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 证据脚本 HAND 表把 `cs.ne` 的 B=rd0 例按「不赋值」判期望，与语义相反 | ✅已修 | 按助记符分支：eq 期望=初值，ne 期望=D 值 | `run.sh` 82/82；`cs.ne` 点 17 exp=0xBBBB… 通过 |
| 点号连续性只扫 `TEST_CS*`，漏手工 `__CHECK_*`/`__VERIFY_*`（点 2/3/14/15） | ✅已修 | CHAIN 正则并入三类用例行并去重 | 日志 `1..18`/`1..17` 连续全 OK |
| 宏守卫只查 `.ifnc` 存在，未查 `set.rd` 是否在守卫体内 | ✅已修 | 增 `guard<set.rd<endif` 与 `.ifnc` 总数（CS1=2/CS2=3）断言 | 守卫段 8 项全 OK |
| 生成物须覆盖新增 7 点且不可手改 | ✅已验 | 仅用 `make inst-signature-data` 与 ledger `--write` 重生成 | `--data-only` rc=0；`sha256sum -c` 287/287 OK |
| 注入阶段可能复用默认段目录致失败现场被覆盖 | ✅已避免 | 注入用 `inj/<tag>/run1|run2`，默认段用 `run/` | 注入两例红→绿，默认段日志保留 |

### 第 1 轮 architect 提交与文件集审核

- 档位：`WIP:`（reviewer 未验收，任务状态 `待验收`）
- 提交号：`438b38ce2`
- 文件集对账：`git diff --cached --name-only` 10 项与完成区「修改文件」+ 任务范围逐项一致；无漏提/多提/越界（不涉 `spec/`、`.tao/contracts/`、其它册、`components/`、`Makefile`）；无未跟踪残留。
- diff 性质：7 个新检查点（eq/ne 各 2、n/z/p 各 1）+ fault 点号顺延（eq/ne 17→19、n/z/p 17→18）+ `02-reg-copy.inc` 的 D 装载守卫（`.ifnc \d/\td, rd0` 仅包 `set.rd`）+ 3 个生成物重生成，均与任务书范围一致。

#### 第 1 轮 reviewer 验收

**判决：Accepted**（以下均为 reviewer 本人重跑，取被检命令自身 rc；不采信完成区声明）

- **重跑记录**：
  - `make validate-vectors` rc=0（`156/156 M1 identities … 275 .S carriers`）。
  - `make inst-signature-data` rc=0（`275 镜像 / 4802 槽`）与 `check_case_ledger.py --write` rc=0 重生成后，5 个 `.S`+册宏+3 生成物共 9 项 md5 与起始快照逐项相同 ⇒ **生成物非手改、生成幂等**。
  - `check_inst_sig.py --data-only` rc=0；`sha256sum -c inputs.sha256` rc=0（`OK 287`、非 OK 行 0）；`make check-case-ledger` rc=0（`现场身份 6014 条`）。
  - `make check-inst-asm` rc=0：`run_asm_suite: 275/275 镜像通过（275 个 id；链例 + 故障链 646 例）`，明细 `[FAIL]` 0 行；5 镜像 `chain 检查点 18/18/17/17/17 · rc {'qemu': 0}`（144/144/136/136/136 B）。
  - 4 个 L1 门控本人各跑：`check-inst-headers` rc=0（275 文件）、`check-inst-macro-scope` rc=0（PASS，仅 S9 WARN）、`check-tests-index` rc=0（517 条 PASS）、`check-knowledge-refs` rc=0（悬空 0）。
  - 运行期证据目录内的 `run.sh` 重跑 rc=0：`run.sh: 82/82 检查通过；FAIL=0`；其中 qemu+gem5 5/5 `rc {'qemu': 0, 'gem5': 0}`、chipyard 5/5 `rc {'chipyard': 0}`（10s < 300s）、终态 9/9 md5 == 起始快照、变更集 9 文件 == 5 `.S`+册宏+3 生成物（base=分叉点）。
  - 主工作树执行同一 `run.sh`（仅此一次）：`run.sh: refusing to run in the main worktree (<主工作树>)`，**rc=2**；主树 `git status` 仍干净。
- **独立反证（reviewer 改被测产物，非脚本自检）**：`cs.eq` 点 17 期望改成 `0xBBBB…` ⇒ `[FAIL] cs.eq_rrrr_rd.S chain 检查点 18 / rc {'qemu': 17}`、rc=1；`cs.z` 点 17 期望改成 `0xAAAA…` ⇒ `rc {'qemu': 17}`、rc=1；`cp` 备份还原后 md5 与起始相同，重跑 rc=0。全程未用 `git checkout/restore`。
- **独立语义核（对照 `spec/SimRISC-02` §2 + IDL 逐条手算）**：eq17 `0x2A != rd0(0)` ⇒ 保持初值 `0x1111…`；eq18 `A==B` ⇒ 写 `rdHD=rd0` ⇒ 0；ne17 `0x2A != 0` ⇒ 写 `0xBBBB…`；ne18 `0x2A != 0x63` ⇒ 写 0；n17 条件 1 非负 ⇒ else 写 rd0=0；z17 条件 1 非零 ⇒ else 写 0；p17 条件 0 非正 ⇒ else 写 0 —— 7 条与盘上期望（内联 + `expected.tsv`）逐一相同。点号 1..18/17 唯一连续（`__VERIFY_*`/`__CHECK_*` 同点去重）、fault 19/19/18/18/18 顺延无洞、≤127。
- **守卫核**：`02-reg-copy.inc` 只在 `set.rd \d/\td, …` 外包 `.ifnc …, rd0`（CS1 `.ifnc`=2、CS2=3，逐条确认仅包 `set.rd`）；旧版 `d/td=rd0` 用例 0 条、新版恰 5 条 ⇒ **既有用例不受影响**；`check-inst-macro-scope` rc=0。
- **文件集**：`git show --stat 438b38ce2` 10 项与完成区 10 项逐项一致；`.inc` 属任务书允许范围；无 `spec/`、`.tao/contracts/`、其它册、`components/`、`Makefile`；树干净、无未跟踪残留；HEAD 仍 `438b38ce2`（reviewer 未提交）。
- **finding（非阻断，文档级）**：本任务书「第 1 轮 architect 提交与文件集审核」写提交号 `929fe6f7d`，当前 HEAD 实为 `438b38ce2`（前者为 amend 前的悬空提交）⇒ 提交号笔误，请 architect 收尾时改正。
- **证据脚本审核**：各断言均有可达 FAIL 路径（守卫体序、HAND 手算对照、mtime、镜像数现场派生、注入 rc 点名、md5 对账、变更集 diff）；注入用独立 phase 目录（`inj/<tag>/run1|run2`）不复用默认段；根判据由 cwd 推仓库根并与主树比对，实跑确认 rc=2。
