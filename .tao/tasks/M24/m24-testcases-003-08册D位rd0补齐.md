# m24-testcases-003: 08 册二进制 rd 源 D 位 rd0 用例补齐（12 文件）

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-testcases-001`（判据与写法）
**可并行分片**：否（同改 `tests/inst/` 与其生成物）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

按「每个 rd 源位有一个孤立 rd0 用例（另一源非 rd0）」审计 `tests/inst`，本册 12 个二进制 `orrr` 文件只有「rd0 作源 C」，缺**孤立 D=rd0**：

`add.st`、`add.ut`、`cmp.st`、`cmp.ut`、`mul.st`、`mul.ut`、`rol.t`、`shl.t`、`shr.st`、`shr.ut`、`sub.st`、`sub.ut`

（本册 `div.st/ut`、`rem.st/ut` 已有除数为 rd0 用例，无需再补。）

## 目标 / 范围

只改 `tests/inst/08-arith-logic-tetra/` 下 12 个 `.S`，每个补 1 条 `TEST_AR_ORRR` 链例（C 非零、D=rd0），点号插在 `__TEST_END` 之前、fault 段点号顺延 1；不改宏、不改其它文件正文。

期望值按 `spec/SimRISC-08` 的 **tetra（32 位）** 语义独立手算，逐族规则：

- `add.st/ut`：`x + 0 = x`（结果按有符号/零扩展写满 64 位）
- `sub.st/ut`：`x − 0 = x`
- `mul.st/ut`：`x × 0 = 0`
- `cmp.st/ut`：`cmp(x, 0)` ⇒ 有符号 −1/0/1；无符号 0/1
- `shl.t` / `shr.st` / `shr.ut`：移位量为 0 ⇒ 结果 = 源值（按宽度语义）
- `rol.t`：循环量为 0 ⇒ 结果 = 源值

另需重生成入库数据（禁止手改）：
- `make inst-signature-data`（`expected.tsv`、`inputs.sha256`）
- `python3 tools/infra/check_case_ledger.py --write`（`tests/case-ledger.tsv`）

## 验收标准（逐条贴真实 rc / 输出）

1. `make validate-vectors` rc=0。
2. `make inst-signature-data` 后 `python3 tools/testcases/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tests/data/inst-signature/inputs.sha256` 全 OK。
3. `python3 tools/infra/check_case_ledger.py --write` 后 `make check-case-ledger` rc=0。
4. `make check-inst-asm` rc=0（275/275 镜像，检查点计数含新增 12 点）。
5. 本任务 12 个镜像在 **qemu、gem5** 实跑 PASS；chipyard 单例 <5 min 时同样实跑，超时记 `NOT-APPLICABLE` + 原因。
6. 可达 FAIL：至少抽 2 个文件（含 1 个算术、1 个移位）把新增期望改错 ⇒ 对应镜像 rc=1 且退出码点名该点；`cp` 备份 + md5 对账还原后回绿（禁 `git checkout/restore`）。证据脚本固定写「运行期证据目录内的 `run.sh`」，主工作树执行 rc=2 拒跑。
7. `make check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs` rc=0。

## 约束

- 只改上述 12 个 `.S`、3 个生成物与本任务书；不碰 `spec/`、`.tao/contracts/`、宏层、其它册、`components/`、`Makefile`。
- 点号唯一、连续、≤127；fault 点号顺延，`.faulttab` 不留洞。
- 不 commit、不 push；完成区不写运行期路径；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 全量重跑 **112/112 检查通过（FAIL=0，rc=0）**；覆盖 HAND 表（12 文件 × 6 项）、L1 生成物幂等、L2 全量 `.S`、qemu/gem5/chipyard 实跑、双注入反例与变更集对账。
**修改文件**：
- `tests/inst/08-arith-logic-tetra/` 12 个 `.S`（各补 1 条 `TEST_AR_ORRR`，D=rd0、C=rd6 非零；点号插在 `__TEST_END` 前、fault 点号顺延 1）：`add.st_orrr_rd.S`、`add.ut_orrr_rd.S`、`cmp.st_orrr_rd.S`、`cmp.ut_orrr_rd.S`、`mul.st_orrr_rd.S`、`mul.ut_orrr_rd.S`、`rol.t_orrr_rd.S`、`shl.t_orrr_rd.S`、`shr.st_orrr_rd.S`、`shr.ut_orrr_rd.S`、`sub.st_orrr_rd.S`、`sub.ut_orrr_rd.S`
- `tests/data/inst-signature/expected.tsv`、`tests/data/inst-signature/inputs.sha256`（`make inst-signature-data` 生成）
- `tests/case-ledger.tsv`（`check_case_ledger.py --write` 生成）
- 本任务书

**验收结果**（rc 均取被检命令自身）：
- `make validate-vectors` rc=0（156/156 M1 identities；275 `.S` 载体）。
- `make inst-signature-data` rc=0（275 镜像 / 4768 槽 = 原 4756 + 12；重跑 expected/inputs md5 不变）；`check_inst_sig.py --data-only` rc=0（静态期望 4729 / 运行期关系 39）；`sha256sum -c inputs.sha256` 287/287 OK。
- `check_case_ledger.py --write` rc=0（md5 幂等）；`make check-case-ledger` rc=0（5980 条：asm 5414 / lit 566）。
- `make check-inst-asm` rc=0：275/275 镜像（链例 + 故障链 646 例）；12 个镜像检查点逐个点名 18/18/18/17/18/18/21/21/22/20/17/17（字节 = 点号×8）。
- `run_inst_tiny.py --platforms qemu,gem5` rc=0：12/12 PASS（逐镜像 `rc {'qemu': 0, 'gem5': 0}`）；chipyard 12/12 PASS（rc=0，单批 <300 s）。
- `check-inst-headers` / `check-inst-macro-scope` / `check-tests-index` / `check-knowledge-refs` 均 rc=0。
- 注入：`add.st` 点 18 期望 0xFFFFFFFF80000000→0xFFFFFFFF80000001 ⇒ rc=1 且 `rc {'qemu': 18}`；`shl.t` 点 21 期望末位 EF→EE ⇒ rc=1 且 `rc {'qemu': 21}`；`cp` 还原后 md5 与起始快照逐字节相等、各自回绿 rc=0；15 个被改文件终态 15/15 md5 OK。
- 变更集（`BASE=$(git merge-base HEAD master)`=`9673bd4e9`，未提交 ∪ `$BASE..HEAD`，滤任务书/证据）== 12 `.S` + 3 生成物（15 文件）；主工作树执行 `run.sh` rc=2 拒跑。

**新发现/坑**：按 `m24-testcases-002` 的坑序执行：`make inst-signature-data` → `check_case_ledger.py --write` → `check_inst_sig.py --data-only`，顺序正确否则 `--data-only` 的槽数派生会报差 12。检查点字节数 = 末个链例点号 × 8，新增点后逐个镜像现场核对。`shl.t`/`shr.st`/`shr.ut` 的 fault 注释编号原本已与行号漂移，本次按任务要求顺延 fault 行号并同步注释。生成器写出的 12 个新槽与独立手算值逐项一致（未据此反推手算值）。
**遗留问题**：无

## 审阅记录

### 第 1 轮 engineer 自审

自主逐行审查 12 个 `.S` 的 diff、3 个生成物与证据脚本：

- 语义（按 `spec/SimRISC-08` tetra 语义独立手算，D=rd0 读 0、C=rd6 非零）：add.st `0x80000000+0` 符号扩展；add.ut `0xFFFFFFFF+0` 零扩展；sub.st/sub.ut 同理；mul.st/ut `x×0=0`；cmp.st `cmp(-1,0)=-1`、cmp.ut `cmp(max,0)=1`；rol.t/shl.t 量 0 ⇒ 低 32 位零扩展；shr.st 量 0 ⇒ 低字符号扩展；shr.ut 量 0 ⇒ 低字零扩展。无平台输出反推。
- 宏参数序与 `TEST_AR_ORRR(pt,mnem,dst,dstinit,c,cval,d,dval,exp)` 一致；D=rd0 ⇒ 宏内跳过装载；目的初值取非期望值（mul.ut 取全 1 证明覆盖）。
- 点号：12 文件链例 `1..N` 唯一连续且 ≤127（脚本现场扫描 `TEST_AR_*`/`__CHECK_RD`/`__VERIFY_RD`），fault 恰为 `N+1` 无洞。
- 生成物：只由两条命令产生，重跑 md5 幂等；未手改。
- 证据脚本：主工作树 rc=2 拒跑；逐项打印期望/实际/rc；计数现场派生；注入用独立 phase 目录；`cp`+md5 还原；变更集用「未提交 ∪ merge-base..HEAD」；无 `tee` 吞码。
- 交叉核对：`expected.tsv` 12 个新槽 == 手算值；`case-ledger` 新增 12 条 asm 行（5968→5980）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 原 12 文件只有 rd0 作 C，缺孤立 D=rd0 | ✅已修 | 12 个 `.S` 各补 1 条 D=rd0 链例 | `run.sh` 112/112；HAND 12 项形状/值全 OK |
| fault 段点号需顺延且注释有历史漂移 | ✅已修 | fault 行号 +1 并同步 `@@ [N]` 注释 | 点号扫描 12/12 无洞、≤127 |

### 提交留痕（architect）

- 档位：`WIP:`（任务 `待验收`，reviewer 未验收）。
- 提交：`939688693`，显式逐路径 staging 16 文件（12 `.S` + `expected.tsv` + `inputs.sha256` + `case-ledger.tsv` + 本任务书），与完成区「修改文件」逐项一致，无越界、无 untracked。

#### 第 1 轮 reviewer 验收

**重跑记录**（全部本人在任务 worktree 执行，rc 取被检命令自身；不采信完成区）：

- `make validate-vectors` **rc=0**（156/156 M1 identities、275 `.S` 载体）。
- `make inst-signature-data` **rc=0**（275 镜像 / 4768 槽）；与审查起始快照比对，`expected.tsv`、`inputs.sha256`、`case-ledger.tsv` 三者重跑前后 **md5 全等** ⇒ 生成物由命令产出、非手改。
- `python3 tools/testcases/inst/check_inst_sig.py --data-only` **rc=0**（4768 槽 = 静态 4729 / 运行期关系 39）；`sha256sum -c tests/data/inst-signature/inputs.sha256` **rc=0，287/287 OK**。
- `python3 tools/infra/check_case_ledger.py --write` **rc=0** ⇒ `make check-case-ledger` **rc=0**（现场 5980 条 = asm 5414 / lit 566；BASE 版 5968 +12 对账相符）。
- `make check-inst-asm` **rc=0**：275/275 镜像、链例+故障链 646 例；`check-inst-headers` / `check-inst-macro-scope` / `check-tests-index` / `check-knowledge-refs` **均 rc=0**。
- 12 镜像实跑：`DADAO_TEST_PROFILE=tiny python3 tests/ee-tiny/run_inst_tiny.py --books-root tests/inst --platforms qemu,gem5 --id <12 stem>` **rc=0、12/12 PASS**，检查点 `18/18/18/17/18/18/21/21/22/20/17/17`；chipyard 另跑 **rc=0、12/12 PASS（10 s < 300 s）**。
- **独立反例注入**（`cp -p` 备份 + md5 对账，禁 checkout）：`add.st` 点 18 期望 → `0xFFFFFFFF80000001` ⇒ **rc=1**、日志 `rc {'qemu': 18}`；`shl.t` 点 21 → `0x00000000DEADBEEE` ⇒ **rc=1**、`rc {'qemu': 21}`；`cp` 还原 md5 `OK`、复跑 **rc=0** 双 PASS。
- **证据脚本**：先逐行审「运行期证据目录内的 `run.sh`」（HAND 手算为硬编码独立期望、各断言均有可达 FAIL、计数现场派生、注入用独立 phase 目录、无 `tee` 吞码）⇒ 重跑 **rc=0 = 112/112**；再**独立注入** `add.st` 点 18 → `0xFFFFFFFF80000002` 后重跑同一脚本 ⇒ **rc=1、102/113、FAIL=11**（HAND/幂等/check-inst-asm/qemu/gem5/chipyard/终态全红），`cp` 还原 + 两条生成命令重生成 3 生成物后 md5 回到起始快照、复跑 **rc=0 = 112/112**；**主工作树执行 `run.sh` ⇒ `refusing to run in the main worktree` rc=2 拒跑**（只跑这一次）。
- **点号**（本人脚本现场扫描 12 文件，非采信 run.sh）：链例唯一连续 `1..18/18/18/17/18/18/21/21/22/20/17/17`，fault 恰为末点+1、无洞，全部 ≤127。
- **手算 12 条**（依据 `spec/SimRISC-08` §1.1–1.3 与 §移位值语义，独立于实现）：add/sub.st `0x80000000−/+0 ⇒ 0xFFFFFFFF80000000`；add/sub.ut `0xFFFFFFFF ⇒ 0x00000000FFFFFFFF`；mul.st/ut `x×0 = 0`（mul.ut 目的初值全 1 证覆盖）；cmp.st `cmp(−1,0) = −1 ⇒ 全 1`、cmp.ut `cmp(max,0) = 1 ⇒ 1`；rol.t/shl.t 量 0 ⇒ `0x00000000DEADBEEF`；shr.st 量 0 ⇒ 按 bit31 符号扩展 `0xFFFFFFFF80000000`；shr.ut 量 0 ⇒ 零扩展 `0x00000000FFFFFFFF` —— 与 12 个 `.S` 及 `expected.tsv` 三方逐项一致。
- **文件集**：`git show --stat 939688693` = 16 文件（12 `.S` + 3 生成物 + 本任务书），与完成区「修改文件」逐项一致；`BASE = 9673bd4e9`，变更集（未提交 ∪ `$BASE..HEAD`）恰 15 文件、未提交 0，未碰 `spec/`、`.tao/contracts/`、宏层、其它册、`components/`、`Makefile`。

**约束核验**：只改 12 `.S` + 3 生成物 + 本任务书 ✅；点号唯一连续 ≤127、fault 无洞 ✅；不 commit/push（HEAD 仍 `939688693`，我未提交）✅；任务书无运行期目录/宿主绝对路径引用 ✅；注入还原全程 `cp`+md5 ✅；主工作树只读、仅跑一次拒跑 ✅。

**判决：Accepted**（验收命令块在本人重跑下全绿、约束无违反）

**finding（文档级，不阻断，交 architect 收尾改）**：
1. 「提交留痕」记提交 `eb21912e0`，实际 HEAD 为 `939688693`（`eb21912e0` 为同信息游离前次提交、非 HEAD 祖先）——提交号笔误。
2. 任务书与 `run.sh` 称「按 `spec/SimRISC-04` 的 tetra 语义手算」，但 `.st/.ut`（add/sub/cmp/mul）与 `shl.t/rol.t/shr.{st,ut}` 的 32 位值语义正文在 **`spec/SimRISC-08`**（`SimRISC-04` 中这些助记符出现 0 次，仅在移位节指回 08/09/10）；12 条期望值本身经我按 08 手算全对，仅引用章号需订正。
3. 环境观察（非本任务产物、非我所改）：主工作树存在 2 个未提交修改（`components/chipyard/changelog.md`、`components/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingRas.scala.patch`），系并行会话痕迹，供 architect 留意。

