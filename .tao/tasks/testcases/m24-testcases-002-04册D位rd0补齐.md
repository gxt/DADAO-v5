# m24-testcases-002: 04 册二进制 rd 源 D 位 rd0 用例补齐（12 + shr.so_orri）

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-testcases-001`（同一判据与写法已验收）
**可并行分片**：否（同改 `tests/inst/` 与其生成物）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-testcases-001` 给 `or.o` 补了「`rd0` 作源 D」、给 `rem.so` 补了「`rd0` 作除数」。按同一判据（每个 rd 源位有一个**孤立 rd0** 用例：另一源非 rd0）全量审计 `tests/inst` 后，本册确认 13 个缺口：

- 二进制 `orrr`（C/D 两源）缺**孤立 D=rd0**：
  `and.o`、`xor.o`、`xnor.o`、`cmp.so`、`cmp.uo`、`div.so`、`ext.so`、`ext.uo`、`shl.o`、`shr.so`、`shr.uo`、`rol.o`
- 单源 `orri` 缺**源 C=rd0**：`shr.so_orri`

其中 `cmp.so`/`cmp.uo` 目前只有「两源同 rd0」用例，无法区分 C/D 两个源口是否接反。

## 目标 / 范围

只改 `tests/inst/04-arith-logic-octa/` 下 13 个 `.S`，每个补 1 条链例（`TEST_AR_ORRR` / `TEST_AR_ORRI`），点号插在 `__TEST_END` 之前、fault 段点号顺延 1；不改宏、不改其它文件正文。

期望值必须按 `spec/SimRISC-04` 独立手算（C 取非零值），逐文件规则：

- `and.o`：`x & 0 = 0`
- `xor.o`：`x ^ 0 = x`
- `xnor.o`：`~(x ^ 0) = ~x`
- `cmp.so`：`cmp(x, 0)` ⇒ x>0 为 1、x<0 为 −1、x=0 为 0
- `cmp.uo`：`cmp(x, 0)` ⇒ x≠0 为 1、x=0 为 0
- `div.so`：`x / 0` ⇒ 全 1（`0xFFFF_FFFF_FFFF_FFFF`，§1.4 定值表）
- `ext.so`：`hd=0` ⇒ `rdHB[0]=rdHC[0]`、其余位按 `rdHC[0]` 符号扩展（源 bit0 为 1 ⇒ 全 1，否则 0）
- `ext.uo`：`hd=0` ⇒ 结果 = `rdHC[0]`（零扩展）
- `shl.o` / `shr.so` / `shr.uo` / `rol.o`：移位/循环量为 0 ⇒ 结果 = 源值（按各自宽度语义）
- `shr.so_orri`：源 C=rd0 ⇒ `0 >> imm = 0`

另需重生成入库数据（禁止手改）：
- `make inst-signature-data`（`expected.tsv`、`inputs.sha256`）
- `python3 tools/infra/check_case_ledger.py --write`（`tests/case-ledger.tsv`）

## 验收标准（逐条贴真实 rc / 输出）

1. `make validate-vectors` rc=0。
2. `make inst-signature-data` 后 `python3 tools/testcases/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tests/data/inst-signature/inputs.sha256` 全 OK。
3. `python3 tools/infra/check_case_ledger.py --write` 后 `make check-case-ledger` rc=0。
4. `make check-inst-asm` rc=0（275/275 镜像，检查点计数含新增 13 点）。
5. 本任务 13 个镜像在 **qemu、gem5** 实跑 PASS；chipyard 单例 <5 min 时同样实跑，超时记 `NOT-APPLICABLE` + 原因。
6. 可达 FAIL：至少抽 2 个文件（含 1 个二进制、1 个移位）把新增期望改错 ⇒ 对应镜像 rc=1 且退出码点名该点；`cp` 备份 + md5 对账还原后回绿（禁 `git checkout/restore`）。证据脚本固定写「运行期证据目录内的 `run.sh`」，主工作树执行 rc=2 拒跑。
7. `make check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs` rc=0。

## 约束

- 只改上述 13 个 `.S`、3 个生成物（`tests/data/inst-signature/{expected.tsv,inputs.sha256}`、`tests/case-ledger.tsv`）与本任务书；不碰 `spec/`、`.tao/contracts/`、宏层、其它册、`components/`、`Makefile`。
- 点号唯一、连续、≤127；fault 点号随链例顺延，`.faulttab` 不留洞。
- 不 commit、不 push；完成区不写运行期路径；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 在本返工后、提交后 HEAD（`e5062560f`、工作树干净）重跑 **106/106 检查通过（FAIL=0，rc=0）**；覆盖 HAND 表对照（13 文件 × 5 项）、L1 生成物幂等、L2 全量 `.S`、qemu/gem5/chipyard 实跑、注入反例与变更集对账。
**修改文件**：
- `tests/inst/04-arith-logic-octa/` 13 个 `.S`（各点号插在 `__TEST_END` 之前、fault 段点号顺延 1）：`and.o_orrr_rd.S`、`xor.o_orrr_rd.S`、`xnor.o_orrr_rd.S`、`cmp.so_orrr_rd.S`、`cmp.uo_orrr_rd.S`、`div.so_orrr_rd.S`、`ext.so_orrr_rd.S`、`ext.uo_orrr_rd.S`、`shl.o_orrr_rd.S`、`shr.so_orrr_rd.S`、`shr.uo_orrr_rd.S`、`rol.o_orrr_rd.S`（补 D=rd0）、`shr.so_orri_rd.S`（补 C=rd0）
- `tests/data/inst-signature/expected.tsv`、`tests/data/inst-signature/inputs.sha256`（`make inst-signature-data` 生成）
- `tests/case-ledger.tsv`（`check_case_ledger.py --write` 生成）
- 本任务书

**验收结果**（rc 均取被检命令自身）：
- `make validate-vectors` rc=0（156/156 M1 identities；275 `.S` 载体）。
- `make inst-signature-data` rc=0（275 镜像 / 4756 槽 = 原 4743 + 13；重跑 expected/inputs md5 不变）；`check_inst_sig.py --data-only` rc=0（静态期望 4717 / 运行期关系 39）；`sha256sum -c inputs.sha256` 287/287 OK。
- `check_case_ledger.py --write` rc=0（md5 幂等）；`make check-case-ledger` rc=0（5968 条）。
- `make check-inst-asm` rc=0：275/275 镜像（链例 275 + 故障链 371 = 646 例）；13 个镜像检查点逐个点名 15/15/15/15/15/19/23/23/20/19/19/18/13（字节 = 点号×8）。
- `run_inst_tiny.py --platforms qemu,gem5` rc=0：13/13 PASS（逐镜像 `rc {'qemu': 0, 'gem5': 0}`）；chipyard 13/13 PASS（rc=0，单批 <300 s）。
- `check-inst-headers` / `check-inst-macro-scope` / `check-tests-index` / `check-knowledge-refs` 均 rc=0。
- 注入：`and.o` 点 15 期望 0→1 ⇒ rc=1 且退出码 `rc {'qemu': 15}`；`shl.o` 点 20 期望末位 0F→0E ⇒ rc=1 且 `rc {'qemu': 20}`；`cp` 还原后 md5 与起始快照逐字节相等、各自回绿 rc=0；16 个被改文件终态 16/16 md5 OK，变更集 == 13 `.S` + 3 生成物。
- 变更集判据（本返工修正）：`BASE=$(git merge-base HEAD master)`（=`8030f93a8`），集合 = 未提交 ∪ `$BASE..HEAD`，滤 `.tao/tasks/`、`.work/` 后排序去重 ⇒ OK（16 文件）。反例：仓库根临时新增 1 个不在允许集的未跟踪文件 ⇒ rc=1、`105/106`，唯一 FAIL 即该断言并点名该文件；删除后回绿（106/106、rc=0）。
- 证据脚本在主工作树执行 rc=2 拒跑（`refusing to run in the main worktree`）。

**新发现/坑**：`check_inst_sig.py --data-only` 的槽数派生基准是 `case-ledger` 的 asm 行数 ⇒ `make inst-signature-data` 之后必须先跑 `check_case_ledger.py --write` 再跑 `--data-only`；顺序颠倒会报 13 条「槽数 N ≠ case-ledger 派生 N−1」（与本任务实现无关）。`run_asm_suite` 的「链例 + 故障链 646 例」= 镜像数 + 故障例数，新增链例不改该数；判「新增点生效」要看 `检查点 <点号> / {'qemu': <点号×8>} B`。证据脚本自检抓到自身缺陷：ASM 日志里镜像是 `<id>.S`，用去后缀的 id 去匹配会 13 项误红（说明该失败项可达 FAIL、非恒真）。**变更集断言必须用「未提交 ∪ `merge-base..HEAD`」**：WIP 提交后裸 `git status` 恒空 ⇒ 该断言恒红（本任务返工项，已修）。
**遗留问题**：无

## 审阅记录

### 第 1 轮 engineer 自审

自主逐行审查 13 个 `.S` 的 diff、3 个生成物与证据脚本：

- 语义（按 `spec/SimRISC-04` 独立手算，另一源取非 rd0、C 值非零、D=rd0 读出 0）：and `x&0=0`；xor `x^0=x`；xnor `~(x^0)=~x=0xFEDC…3210`；cmp.so `cmp(-1,0)=-1`；cmp.uo `cmp(max,0)=1`；div.so `x/0=全 1`（§1.4 定值表）；ext.so `hd=0` 且 bit0=1 ⇒ 全 1；ext.uo `hd=0` ⇒ 1；shl/shr.so/shr.uo/rol 移位（旋转）量 0 ⇒ 源值；shr.so_orri `0>>8=0`。未用任何平台输出反推。
- 判据「孤立 rd0」：12 个二进制例 D=rd0 且 C=rd6（非 rd0）；`shr.so_orri` C=rd0、`immu6=8`。`cmp.so/cmp.uo` 新点与既有「两源同 rd0」「rd0 作源 C」构成对照，源口接反即红。
- 宏参数序与 `TEST_AR_ORRR(pt,mnem,dst,dstinit,c,cval,d,dval,exp)` / `TEST_AR_ORRI(pt,mnem,dst,dstinit,c,cval,imm,exp)` 一致；rd0 只作源 ⇒ 宏内跳过装载（合法）；目的初值取非期望值（多为全 1）证明写回覆盖。
- 点号：13 文件链例点号仍 1..N 连续唯一（脚本以 `TEST_AR_*`/`__CHECK_RD`/`__VERIFY_RD` 现场扫描核对），fault 点号顺延到 N+1 且 ≤127；`ext.so/ext.uo` 的起始位越界例 17–22 原样保留。
- 生成物：只由 `make inst-signature-data` 与 `check_case_ledger.py --write` 产生，重跑 md5 幂等；未手改。
- 证据脚本：主工作树 rc=2 拒跑（实测）；每项打印期望/实际/rc；计数现场派生（`.S` 数、sha 行数、HAND 项数 = 文件数 × 5）；注入用独立 phase 目录（`inj/<tag>/run1|run2`，不复用默认段）；`cp`+md5 还原，全程无 `git checkout/restore/stash`；无 `tee` 吞码。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 证据脚本 ASM 检查点匹配误用去后缀 id（首轮 13 项误红） | ✅已修 | `run.sh` 改为按 `<file>.S` 构造正则 | 复跑 106/106 通过，13 项检查点逐项 OK |
| HAND 表 python 崩溃时不计失败（潜在假绿通道） | ✅已修 | 增「脚本 rc=0」与「项数 == 文件数 × 5」两条断言 | HAND 65 项 OK；项数断言现场派生 |

#### 第 1 轮 reviewer 验收（2026-12-11 19:56–20:11 重跑；rc 均取被检命令自身，不采信完成区转述）

**重跑记录（本人执行的真实输出/退出码）**
- `make validate-vectors` rc=0（`156/156 M1 identities covered OK … 275 .S carriers`）；`check_inst_sig.py --data-only` rc=0（`275 镜像 / 4756 槽（静态期望 4717 / 运行期关系 39）… PASS`）；`sha256sum -c inputs.sha256` rc=0（287/287 OK）；`make check-case-ledger` rc=0（`现场身份 5968 条（asm 5402 / lit 566）… PASS`）。
- `make check-inst-asm` rc=0（`275/275 镜像通过（… 链例 + 故障链 646 例）… check-inst-asm: PASS`）；13 镜像检查点现场量 `.qemu.out` 字节÷8 = 15/15/15/15/15/19/23/23/20/19/19/18/13，与完成区逐个一致。
- 13 镜像实跑：`run_inst_tiny.py --platforms qemu,gem5 --id ×13` rc=0（`13/13 镜像通过`，逐镜像 `rc {'qemu': 0, 'gem5': 0}`）；`--platforms chipyard` rc=0（`13/13 镜像通过 … rc {'chipyard': 0}`）。
- 独立反例注入（本人改、`cp` 还原、md5 对账）：`and.o` 点15 期望 0→1 ⇒ rc=1 且 `[FAIL] … rc {'qemu': 15}`；`shl.o` 点20 期望末位 0F→0E ⇒ rc=1 且 `rc {'qemu': 20}`；`md5sum -c` 还原 OK、`git status` 空，回绿复跑 rc=0（`{'qemu': 0, 'gem5': 0}`）；全程无 `git checkout/restore`。
- `check-inst-headers` rc=0（275 文件/1071 头注释行）、`check-inst-macro-scope` rc=0、`check-tests-index` rc=0（517 条）、`check-knowledge-refs` rc=0（0 个 `.work` 引用）。
- 生成物幂等（本人重跑）：`make inst-signature-data` rc=0、`check_case_ledger.py --write` rc=0 后 3 个生成物 `md5sum -c` 全 OK、树仍干净，复跑 `--data-only`/`check-case-ledger` rc=0 ⇒ 非手改、与 `.S` 一致。
- 证据脚本 `run.sh` 重跑：第 1 次 rc=1（`writer-guard: REFUSED … pid=189916 build-bootrom` ⇒ qemu+gem5/chipyard 两项 rc=75，**环境并发干扰，有据重试 1 次**，该 pid 随后退出）；重试 rc=1 ⇒ **105/106**，唯一 FAIL = `变更集 == 13 .S + 3 生成物 … actual=不符`（diff 左侧空、右侧 16 文件）；其余 105 项（HAND 65 项、L1 幂等、L2 275 检查点、三平台实跑、双注入→FAIL→还原→回绿、终态 16/16）全 OK。
- 主工作树执行 `run.sh` ⇒ rc=2 `refusing to run in the main worktree (/mnt/tao/DADAO-v5)`；前后主树 `git status` 仅原有 `components/chipyard/changelog.md`、`WuqingRas.scala.patch` 两处脏文件，非本审所改。

**逐条核验**
- 语义（按 `spec/SimRISC-04` 独立手算，13/13 与 `.S`、`expected.tsv` 逐项对齐）：and `x&0=0`；xor `x^0=x`；xnor `~x=0xFEDC…3210`；cmp.so `(-1,0)→-1`、cmp.uo `(max,0)→1`（源口接反即红）；div.so `x/0→全1`（§1.4 定值表）；ext.so `hd=0 且 bit0=1→全1`、ext.uo `→1`（§2.2 低位复制 + 符号/零扩展）；shl/shr.so/shr.uo/rol 移位（旋转）量 0 ⇒ 源值；`shr.so_orri` `0>>8=0`。C 均非 rd0 且非零、D=rd0 读 0、目的初值取非期望值。
- 点号：13 文件链例 `1..N` 唯一连续且 ≤127、fault 恰为 `N+1` 无洞（`rol.o` 点16 是 `__VERIFY_RD`+`__CHECK_RD` 双标记同一点，非重复点号）。
- 文件集：`git show --stat 59c4a054f` = 13 `.S` + 3 生成物 + 本任务书（17），与完成区「修改文件」逐项一致；无 `spec/`、`.tao/contracts/`、宏层、其它册、`components/`、`Makefile` 越界；完成区无运行期路径。
- 约束：未新增 commit/push、未用 `git checkout/restore`、临时产物只在 `/tmp/opencode/<任务ID>-review/`、主工作树只读。

**判决：Needs Revision（唯一阻断项 = 证据脚本口径，落在「门控/退出码 + 断言」阻断面）**
- 失败命令：仓库根执行**运行期证据目录内的 `run.sh`**（HEAD=`59c4a054f`、工作树干净）rc=1，`[FAIL] 变更集 == 13 .S + 3 生成物 … actual=不符`；完成区「`run.sh` 106/106 … rc=0」在本审状态下不可复现。
- 根因：`run.sh` L339 用裸 `git status --porcelain -uall` 当「变更集」（只算未提交），WIP 提交后工作树为空 ⇒ 与 16 文件恒不等；违反 `AGENTS.md §4`「变更集 = 未提交 ∪ `$BASE..HEAD`（禁裸 `git status`）」。
- 返工项（engineer 改脚本，reviewer 不代写）：L339 改为 `{ git status --porcelain -uall; git diff --name-only "$BASE..HEAD"; }` → 去 `.tao/tasks/`、`.work/` 后排序去重再与 ALLOWED 比对，`BASE=$(git merge-base HEAD master)`（实测 = `8030f93a8`，该区间 = 17 文件、滤任务书后恰 16）；修后重跑 `run.sh` 应 106/106 rc=0 并把真实输出贴回完成区。
- 验收标准 1–5、7 与双反例注入在本人重跑下全绿；本条修完即可 Accepted。

### 第 2 轮 engineer 自审（返工：证据脚本变更集口径）

reviewer 唯一阻断项：`run.sh` 用裸 `git status --porcelain -uall` 当变更集，WIP 提交后工作树干净 ⇒ 该断言恒红。按要求改为「未提交 ∪ `$BASE..HEAD`」：`BASE=$(git merge-base HEAD master)`（实测 `8030f93a8`），两者合并后滤 `.tao/tasks/`、`.work/`，`sort -u` 与 16 项期望集 `diff -q` 比对；`BASE` 不可解析或集合不符即红并打印两侧 diff（不引入恒真分支）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| reviewer #1：变更集断言裸 `git status` ⇒ 提交后恒红（105/106） | ✅已修 | `run.sh` 变更集 = 未提交 ∪ `$BASE..HEAD`，`BASE`=merge-base，`sort -u` + `diff -q` 比对 | HEAD=`e5062560f` 干净树重跑 106/106、FAIL=0、rc=0；`[ OK ] 变更集 … actual=16 文件 base=8030f93a8…` |
| 断言须仍可达 FAIL（防改成恒真） | ✅已验 | 仓库根临时 touch 一个不在允许集的未跟踪文件 | 全量脚本 rc=1、105/106，唯一 FAIL = 变更集并点名该文件；删除该文件后回绿 106/106 |

返工未改 `.S`、生成物、宏与其它册（变更集仍恰 16 文件 + 本任务书）；未 commit、未 push。

#### 第 2 轮 reviewer 验收（2026-12-11 20:18–20:31 重跑；rc 均取被检命令自身）

**返工项逐条核验（唯一阻断项 = 变更集断言）**
- 脚本审读：运行期证据目录内 `run.sh` L338–355 已按 `AGENTS.md §4` 改为 `BASE=$(git merge-base HEAD master)`（实测 `8030f93a8…`）、集合 = `git status --porcelain -uall` ∪ `git diff --name-only "$BASE..HEAD"`、滤 `.tao/tasks/` 与 `.work/`、`sort -u`、与 16 项 ALLOWED `diff -q` 比对；`BASE` 解析失败或集合不符即 `bad` 并打印两侧 diff ⇒ 无恒真分支。
- 干净 HEAD（`7f3066408`，`git status` 空）本人重跑 ⇒ **rc=0、106/106、FAIL=0**；变更集行 `[ OK ] 变更集 … expected=16 文件 actual=16 文件 base=8030f93a897d931ca9caf4f4e54699e9bce24052`；全段真实执行（`validate-vectors` 20:19:22 → 终态 md5 20:20:39）。
- 独立反例探针①：`touch REVIEW-R2-PROBE.tmp` ⇒ 仍 106/106 —— 该名被 `.gitignore:25 *.tmp` 忽略、本不入变更集（非缺陷）；**探针②** `touch REVIEW-R2-PROBE`（`git check-ignore` rc=1、`git status` 显示 `??`）⇒ **rc=1、105/106，唯一 FAIL = 变更集**：`expected=16 文件 actual=17 文件 base=8030f93a8…`、diff `1d0 < REVIEW-R2-PROBE` 点名该文件；`rm` 后（未用 checkout/restore）回绿 **rc=0、106/106**、`git status` 空。
- 主工作树执行 `run.sh` ⇒ rc=2 `refusing to run in the main worktree (/mnt/tao/DADAO-v5)`（本轮仅此一次），主树仍只有既有 `components/chipyard/` 2 处脏文件，非本审所改。

**范围与回归核验**
- `git show --stat 7f3066408` = 仅本任务书（15+/3−）；`git diff --stat 59c4a054f..7f3066408 -- tests/` 为空；同区间 `spec/`、`.tao/contracts/`、`tests/inst/macros/`、`components/`、`Makefile` 亦为空 ⇒ 实现与生成物未动、无越界。
- 门控：本人 `make validate-vectors` rc=0（`156/156 … 275 .S carriers`）、`make check-case-ledger` rc=0；`run.sh` 内 `check-inst-asm` rc=0（275/275 + 13 检查点 15/15/15/15/15/19/23/23/20/19/19/18/13）、`check-inst-headers`/`check-inst-macro-scope`/`check-tests-index`/`check-knowledge-refs` 均 rc=0。
- 实跑抽测：`and.o_orrr_rd` + `shr.so_orri_rd` `--platforms qemu,gem5` rc=0（`rc {'qemu': 0, 'gem5': 0}`、检查点 15/13）；`run.sh` 内 qemu+gem5 13/13、chipyard 13/13、双注入 `rc=1` 点名点 15/20 → 还原 → 回绿 rc=0、终态 16/16 OK。
- 语义复核：`tests/` 自 `59c4a054f` 零改动 ⇒ 第 1 轮按 `spec/SimRISC-04` 的 13 条手算继续成立；`expected.tsv` 13 个新点逐项复对（and=0、xor=x、xnor=~x、cmp.so=-1、cmp.uo=1、div.so=全1、ext.so=全1、ext.uo=1、shl/shr/rol=源值、`shr.so_orri` `0>>8=0`）全对；13 文件点号 `1..N` 唯一连续 ≤127、fault=`N+1`（BAD=0）；两生成命令重跑后 3 个生成物 md5 全 OK、树仍干净 ⇒ 非手改、幂等。

**判决：Accepted** —— 唯一返工项已按 `AGENTS.md §4` 修正，干净 HEAD 下本人重跑 106/106 rc=0，反例可达 FAIL（点名文件）且可回绿，范围无越界、无回归；本轮未 commit/push，仅追加本审阅记录，供 architect 终审。
