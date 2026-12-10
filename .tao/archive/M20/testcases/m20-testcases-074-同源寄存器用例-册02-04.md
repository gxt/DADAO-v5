# m20-testcases-074: 同源寄存器用例补齐（册 02-reg-copy + 04-arith-logic-octa）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-073`（检测器与清单）
**可并行分片**：是（与 075/076 文件不相交）
**预估**：2–3 h
**档位**：中改
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-09：`tests/inst` 很多双源指令缺「两个源寄存器相同」的用例。`check_inst_same_source` 给出 24 个 `reg` 缺口，本片负责其中 10 个：

- `02-reg-copy/`：`cs.eq_rrrr_rd.S`、`cs.ne_rrrr_rd.S`（TEST_CS2：源 a,b）；`cs.n_rrrr_rd.S`、`cs.p_rrrr_rd.S`、`cs.z_rrrr_rd.S`（TEST_CS1：源 tc,td）；`cs.n_rrrr_rf.S`、`cs.p_rrrr_rf.S`、`cs.z_rrrr_rf.S`（TEST_CS1_RF：源 tc,td）
- `04-arith-logic-octa/`：`clmul.o_rrrr_rd.S`（TEST_AR_DUAL：c,d）、`rol.o_orrr_rd.S`（TEST_AR_ORRR：c,d）

## 范围

1. 每个文件补 **1 条**「两源同寄存器、同值」用例（点数 ≤127，点号顺延、fault 段可顺延，保持 1..N 连续唯一）；
2. 期望值按各自语义手算并在注释写明，例：
   - `cs.*`：比较 0 次（a==b / tc==td）⇒ 对应条件为真/假按指令语义（`eq` ⇒ 真，`ne` ⇒ 假，`n/p/z` 同理），目的写入规则照现有用例；
   - `clmul.o`：`x ⊗ x`（GF(2) 多项式乘法）手算两半；
   - `rol.o`：`x rol x` 的移位量取寄存器低 6 位（按 spec 核对），手算旋转结果；
3. 只改这些 `.S`；**不要**改 `tests/case-ledger.tsv`、`tests/data/inst-signature/*`（主会话合并后统一重生成）。

## 验收

- `python3 tools/testcases/check_inst_same_source.py --check` 对这 10 个 (file,macro) 组不再报 `reg` 缺口（其余缺口仍可存在）；
- 每个改动文件用 `tests/ee-tiny/run_inst_tiny.py --vectors tests/inst/<册> --platforms qemu,gem5,chipyard --id <id>` 实跑 PASS（chipyard 单文件约 1–2 s/点；该脚本无 `--only`，且不给 `--vectors` 会默认 01 册）；
- 抽样注入：改错一条期望 ⇒ 该点 FAIL，`cp`+md5 还原回绿（证据脚本 `run.sh` 正例 PASS + 注入 FAIL）；
- 变更集只含 10 个 `.S` + 任务书。

## 约束

不改 spec/契约/版本号；不改驱动/宏；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

## 完成区

**测试结果**：10/10 文件 × 三方（qemu/gem5/chipyard）实跑 PASS；证据脚本 29 项全 PASS（rc=0）；`check_inst_same_source --check` 缺口 30→20（本片 10 组全部转绿，其余缺口属其它分片）。

**修改文件**：
- `tests/inst/02-reg-copy/`：`cs.eq_rrrr_rd.S`、`cs.ne_rrrr_rd.S`、`cs.n_rrrr_rd.S`、`cs.p_rrrr_rd.S`、`cs.z_rrrr_rd.S`、`cs.n_rrrr_rf.S`、`cs.p_rrrr_rf.S`、`cs.z_rrrr_rf.S`
- `tests/inst/04-arith-logic-octa/`：`clmul.o_rrrr_rd.S`、`rol.o_orrr_rd.S`
- 本任务书（状态 + 完成区 + 审阅记录）

**验收结果**：
- 新点位置：cs.eq/ne/n/p/z（rd 形态）均 p16、fault 顺延到 p17；cs.n/z（rf 形态）p15、fault p16；cs.p（rf）p16、fault p17；clmul p25、fault 26/27；rol p17、fault 18。`--scan-only` 逐文件确认点号 1..N 连续、≤127。
- 语义手算：cs 两源同寄存器同值 ⇒ 比较 0 次（eq 成立 / ne 不成立）或按条件选中同一候选侧（n/p/z），目的写入规则照现有用例；clmul `x ⊗ x`（x=0x0123456789ABCDEF）高半 0x0001040510111415、低半 0x4041444550515455；rol `x rol x`（x=0xA5C396F1DEADBEEF，旋转量=x[5:0]=47）⇒ 0xDF77D2E1CB78EF56；两值另用位级重算独立复核一致。
- 实跑：02 册 8 例 PASS、04 册 2 例 PASS（逐例 PASS，三方 rc 全 0，签名流字节数=8×检查点）。
- 注入：临时树把 rol 新点期望改错（末位 …56→…57）⇒ rc=1 且红在新增点 17；`cp`+md5 还原（d6c0af91…）⇒ 重跑回绿 PASS；真实树 10 文件聚合 md5 全程不变。
- 未动 `tests/case-ledger.tsv`、`tests/data/inst-signature/*`、宏、spec/契约/版本号；主工作树 0 行；未提交 git。

**新发现/坑**：
1. `run_inst_tiny.py` 没有 `--only`，逐 id 用 `--id <id>`，且必须给 `--vectors tests/inst/<册>`（不给则默认 01 册，0 载体 rc=2）。
2. `TEST_CS1_RF` 的同源判据是「rf 寄存器 + 偏移」都相同；同 rf 同偏移会重复 `__SET_MEM`，幂等无害。
3. `TEST_AR_DUAL`/`TEST_AR_ORRR` 装载时对与 `\c` 同名的 `\d` 跳过 `set.rd`，故同源用例必须 `cval == dval` 才自洽（检测器同口径）。

**遗留问题**：无（`tests/case-ledger.tsv` 与 `tests/data/inst-signature/*` 按任务约定由主会话合并后统一重生成）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 点号顺延后是否 1..N 连续唯一、≤127 | ✅已验 | 新点取各文件末点+1，fault 顺延 | `--scan-only` 10 文件均“点号 1..N 连续；≤127” |
| F2 cs 同源期望是否按语义手算正确 | ✅已验 | eq/ne 比较 0 次、n/p/z 选同一候选侧 | 三方实跑 PASS；与既有“候选同值”点 12 对照一致 |
| F3 clmul `x⊗x` 期望是否独立可信 | ✅已验 | 位级 GF(2) 重算高/低半 | 重算 = 0x0001040510111415 / 0x4041444550515455，与点 1/8 一致 |
| F4 rol `x rol x` 期望与旋转量取位 | ✅已验 | 按 spec §2.2.2 位串旋转重算 amount=x[5:0]=47 | 重算 = 0xDF77D2E1CB78EF56；实跑 PASS |
| F5 `TEST_AR_DUAL/ORRR` c==d 时宏装载是否自洽 | ✅已验 | 同源用例令 cval==dval | 宏 `.ifnc \d, \c` 跳过第二次装载，值仍为 cval |
| F6 rf 同源偏移口径与检测器一致 | ✅已验 | tc/td 同 rf、同 offset（0x30） | TSV 命中点 15/16/15，both_same=1 |
| F7 注入是否可达 FAIL 且落在新增点 | ✅已验 | 改错 rol 新点期望末位 | 注入后 rc=1、`rc {'qemu': 17}`；cp+md5 还原后 rc=0 |
| F8 变更集与纪律 | ✅已验 | 只改 10 个 `.S` + 任务书 | C4：`tests/inst` 10 行、宏/清单/签名/spec/契约 0 行、真实树 md5 不变 |
| F9 完成区禁具体运行期路径 | ✅已验 | 统一写“运行期证据目录” | `make check-knowledge-refs`（L1）rc=0 |

### 第 1 轮 reviewer 验收（2026-12-09，中改档 ≤35 min）

**重跑记录（本人命令 + 真实输出/退出码）**
1. 检测器：主树 `check_inst_same_source.py --check` → `FAIL（30 个缺口）` rc=1；任务树 → `FAIL（20 个缺口）` rc=1；差集恰为本片 10 组、**新增缺口 0**；`--report --tsv` rc=0，10 组 TSV 均 `both_same=1`，点号 16/16/16/16/16/15/16/15/25/17 与注释一致。
2. `run_inst_tiny.py --vectors <册> --id <id> --scan-only` ×10：均「点号 1..N 连续；≤127」（16+1、15+1、25+2、17+1），fault 段顺延正确。
3. 证据脚本（**绝对路径调用**）：`checks=29 fail=0 rc=0`；C2 10 例 × qemu/gem5/chipyard 全 PASS（签名 8×检查点）；C3 注入 `rc {'qemu': 17}` → `cp`+md5 还原回绿。
4. 本人单 id 实跑 4 例（`cs.eq_rrrr_rd`/`cs.n_rrrr_rf`/`clmul.o_rrrr_rd`/`rol.o_orrr_rd`，`--platforms qemu,gem5,chipyard`）：均 rc=0、三平台 rc 全 0；其余 6 例核 C2 日志 `[PASS]`。
5. **独立注入**（改被测 `.S` 期望 …56→…57，先 `cp`+md5 备份）：脚本 rc=1，`[FAIL] rol.o_orrr_rd.S 检查点 17 / rc {'chipyard':17,'qemu':17,'gem5':17}`；`cp` 还原 md5 与注入前相等、全仓无残留标记；重跑回 `checks=29 fail=0 rc=0`。
6. 范围：任务树 `git status -uall` = 10 个 `.S` + 任务书（11 行），10 文件聚合 md5 与脚本基线一致；`master..HEAD` 0 提交；ledger/签名/宏/spec/契约 diff 0 行；主树本任务 0 行。
7. 逐点手算（独立于完成区）：cs.eq/ne 同源 ⇒ 目的=赋值源 `0xBBBB…` / 保持初值 `0x1111…`；cs.n/p/z 同源 ⇒ 选中 tc（rd 与 rf 形态同理），rf 形态期望 = RDATA+0x30 = `0x8000000000000000`（对宏数据段核对）；clmul `0x0123456789ABCDEF` ⊗ 自身 ⇒ 高 `0x0001040510111415` / 低 `0x4041444550515455`；rol 移位量 = `0xEF & 63 = 47` ⇒ `0xDF77D2E1CB78EF56`。均与注释及宏语义一致；`cval==dval` 自洽（宏 `.ifnc` 跳过重复装载）。

**阻断 finding**
- **R1（证据脚本路径缺陷）**：`run.sh` 用 `dirname "$0"` 推 phase 目录且为**相对路径**，注入段又先 `cd` 到注入树再传相对 `--vectors` ⇒ 双重相对路径。按本项目约定的「运行期证据目录内的 `run.sh`」形态（相对路径调用）必红：`run_asm_suite: ERROR: 0 个载体（<注入树>/tests/inst/04-arith-logic-octa）` rc=2，C3 四项 FAIL。已 A/B 复现（同脚本、同树）：相对调用 rc=2 / 绝对调用 rc=0 PASS。改法：`PHASE="$(cd "$(dirname "$0")" && pwd)/phase"`（脚本第 16 行）；预期相对调用亦 `checks=29 fail=0 rc=0`。
- R2（环境，不阻断）：首轮重跑 C2 被**另一会话并发 gem5 构建**的 writer-guard 拒（rc=75）；重试 1 次（第 2/2 次）转绿，已记录，非交付物缺陷。

**判决：Needs Revision**（仅 R1 一行脚本修复后复验；实质项 1–7 全部通过）

### 第 2 轮 reviewer 终检（2026-12-09）

1. **R1 已修**：`run.sh` 第 16 行改为绝对推导 `PHASE="$(cd "$(dirname "$0")" && pwd)/phase"`，全文仍 157 行（其余未动）。以**相对路径**从仓库根调用该脚本 ⇒ C3 六项全 PASS：注入 md5 变化 yes、`rc {'qemu': 17}` 红在新增点 17、`cp` 还原 md5 `d6c0af91…` 与注入前相等、还原后 rc=0/PASS=1。
2. **但整体未绿（新阻断 R3）**：相对路径调用两次实跑 `checks=29 fail=2 rc=1` 与 `checks=29 fail=7 rc=1`，红全在 C4——`tests/inst 变更文件数 期望 10 / 实际 24`、`变更集 == 10 个目标 .S 期望 same / 实际 diff`、`宏/清单/签名未动 期望 0 / 实际 3`。根因：C4 三处用**移动 ref `master`** 作基线（`git diff --name-only master -- …`）；期间 075/076 合入与 ledger/签名重生成落 master（`HEAD..master` 6 个 commit），diff 把 07/10 册 14 个与 ledger/签名 3 个**反向差异**算进本任务变更集。
3. **改法**：按 AGENTS「基线取分叉点或固定 commit，禁移动 ref」，令 `BASE=$(git merge-base HEAD master)`，C4 三处 `master` 换 `$BASE`。我用分叉点口径现场重算：变更集 = 恰 10 个 `.S`、集合与 `pairs.txt` 一致；预期相对路径调用 `checks=29 fail=0 rc=0`（master 继续前进不再红，同时消除「他改我同」被掩成 0 的假绿方向）。
4. **环境项（不阻断）**：第二次实跑 C2 红 `rc=75`（他会话 gem5 构建持 writer 锁），与第 1 轮同因；两轮里 C1 与 C3 均全绿（C3 六项含注入翻转/还原/回绿），锁释放后重试即可。
5. 10 个 `.S` 聚合 md5 `305b552a…` 与第 1 轮快照**相同**（路径修复未动被测文件）；主树本任务 0 行（仅他任务 fpga 任务书 1 行）；注入备份已 `cp` 还原、全仓无残留标记。
6. 实质项（逐点手算、点号 1..N 连续 ≤127、检测器 30→20 差集恰 10 组且无新增、10 例三方 PASS、独立注入翻转+还原回绿）沿用第 1 轮结论，本轮无新问题。

**判决：Needs Revision**（仅 R3：C4 基线固定到分叉点后复验）

### 第 3 轮 reviewer 终检（2026-12-09）

1. **相对路径从仓库根调用证据脚本（本人实跑）**：`checks=29 fail=0`、**rc=0**、29 项全 PASS——C1 12 项、C2 6 项（02 册 8 例 + 04 册 2 例，`[PASS]` 10 行且 `rc {'chipyard':0,'qemu':0,'gem5':0}` 全 0）、C3 6 项、C4 5 项；本次未遇 writer 锁，无需重试。
2. **R3 已修**：`BASE=$(git -C "$ROOT" merge-base HEAD master)`（143 行），三处 diff 基线均为 `"$BASE"`（145/152/155 行），全文不再有裸 `master` 作 diff 基线，`git status` 并集仍在；C4 现场值 `变更文件数 10/10`、`变更集 == 10 个目标 .S same`、`宏/清单/签名未动 0`、`spec/契约未动 0`、`真实 10 文件 md5 未变`。
3. 10 个 `.S` 聚合 md5 = `305b552a…`，与第 1/2 轮快照**相同**；`git status -uall` = 10 个 `.S` + 任务书（11 行）；全仓无注入残留标记。
4. 主树本任务 **0 行**（全量仅他任务 fpga 任务书 1 行）；任务书无具体运行期路径，`make check-knowledge-refs` PASS。
5. 第 1 轮实质项维持：逐点手算、点号 1..N 连续 ≤127、检测器 30→20 差集恰 10 组且无新增、10 例三方 PASS、独立注入翻转 + `cp`/md5 还原回绿；本轮无新问题。
**判决：Accepted**（R1/R3 均已修并经我以相对路径复验 29/29 绿；本 Accepted 为「工程师达标」证据，终审在 architect）

### 返工说明（第 1 轮 reviewer Needs Revision，1 项）

**问题**：证据脚本的 phase 目录由 `$(dirname "$0")/phase` 取得相对路径；从仓库根以相对路径调用时，注入段先 `cd` 进临时树、再传相对 `--vectors`，相对路径被二次解析 ⇒ 报告 0 个载体（rc=2），注入段 8 项红。
**处置**：改为 `PHASE="$(cd "$(dirname "$0")" && pwd)/phase"`（绝对化），其余检查/注入/还原逻辑不动。
**复验**：从仓库根以相对路径调用证据脚本 ⇒ 29 项全 PASS（rc=0）；注入仍真翻转（rol 新增点 17 红）且 `cp`+md5 还原后回绿；10 个 `.S` 与 ledger/签名未动、主工作树 0 行。
**复验备注**：首次相对路径复验时遇他会话 gem5 构建持 writer 锁（环境红，rc=75），待其结束后**重试 1 次**即 29/29 PASS，非本脚本缺陷。

### 返工说明（第 2 轮，reviewer 终检：C4 基线用了移动 ref）

**问题**：C4 三处以移动 ref `master` 作基线；本任务期间 master 前进 6 个 commit（075/076 + case-ledger/签名重生成），把他人 14 个 `.S` + 3 个生成物计入本任务变更集（期望 10 / 实际 24、宏/清单/签名误红）。
**处置**：先取 `BASE=$(git merge-base HEAD master)`，C4 三处基线全部改用 `$BASE`（变更集 = 未提交 ∪ `$BASE..HEAD`）；注入/还原逻辑与 10 个 `.S` 均未动，未使用裸 `git status`（仍按路径/分叉点差集判定）。
**复验**：仓库根相对路径调用证据脚本 ⇒ 29 项全 PASS（rc=0）；同刻对照 `vs BASE = 10`、`vs master = 24`（master 领先 6 commit），口径修正生效。
