# m24-testcases-005: FP 整数→浮点转换 + rd2rf 的 rd0 源补齐（9 文件）

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-testcases-001`（判据与写法）
**可并行分片**：否（同改 `tests/inst/` 与其生成物）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

按「rd 源位要有 rd0 用例」审计 `tests/inst`，以下 9 个文件的 rd 源**完全没有 rd0 用例**（不是 C/D 分位问题，而是单源整体缺失）：

- 8 个整数→浮点转换：`io2fo`、`io2ft`、`it2fo`、`it2ft`、`uo2fo`、`uo2ft`、`ut2fo`、`ut2ft`（`orri`，源在 rd）
- `rd2rf`（`orri`，rd→rf 复制，源在 rd）

这些文件目前只用「普通寄存器装值 0」测零值，未测「寄存器号 = rd0（硬连零）」。

## 目标 / 范围

每个文件补 1 条链例，点号插在 `__TEST_END` 之前、fault 段点号顺延 1：

1. **8 个转换文件**：源寄存器用 `rd0`，期望 = **+0.0**（`fo` 目的 `0x0000000000000000`、`ft` 目的 `0x00000000`），无异常、FCSR 标志 0。
   - 现有 `TEST_FPCVT_I2F` 宏会无条件 `set.rd \src, \sval`；源为 rd0 时写 rd0 会 ILLI。最小改法：在该宏（`tests/inst/07-floating-point/07-floating-point.inc`）给 `set.rd` 加 `.ifnc \src, rd0` 守卫（与 `TEST_AR_*` 的既有写法一致）；改后需确认 `check-inst-macro-scope` 仍绿，并重生成入库数据（宏层在 `inputs.sha256` 内）。
   - 若守卫方案导致宏作用域/行数问题，也可在 `.S` 内手写该例（直接 `\mnem` + `__FP_CHECK`），但不得复制被测指令做期望。
2. **`rd2rf`**：补 `rd2rf {rfN:rfN}, {rd0:rd0}`（N 取未占用寄存器），用同组 `st.o` 落 SCRATCH 后 `__CHECK_MEM` 判 = 0；合法性已由 `contracts/opcodes.yaml` 确认（仅 `immu6 != 0`、`rdhc + immu6 <= 64`）。

期望值按 `spec/SimRISC-07`（浮点转换）/ `spec/SimRISC-02`（组复制）独立手算，不从实现实测反推。

另需重生成入库数据（禁止手改）：
- `make inst-signature-data`（`expected.tsv`、`inputs.sha256`）
- `python3 tools/infra/check_case_ledger.py --write`（`tests/case-ledger.tsv`）

## 验收标准（逐条贴真实 rc / 输出）

1. `make validate-vectors` rc=0。
2. `make inst-signature-data` 后 `python3 tools/testcases/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tests/data/inst-signature/inputs.sha256` 全 OK。
3. `python3 tools/infra/check_case_ledger.py --write` 后 `make check-case-ledger` rc=0。
4. `make check-inst-asm` rc=0（275/275 镜像，检查点计数含新增 9 点）。
5. 本任务 9 个镜像在 **qemu、gem5** 实跑 PASS；chipyard 单例 <5 min 时同样实跑，超时记 `NOT-APPLICABLE` + 原因。
6. 可达 FAIL：至少抽 2 个文件（1 个转换、1 个 rd2rf）把新增期望改错 ⇒ 对应镜像 rc=1 且退出码点名该点；`cp` 备份 + md5 对账还原后回绿（禁 `git checkout/restore`）。证据脚本固定写「运行期证据目录内的 `run.sh`」，主工作树执行 rc=2 拒跑。
7. `make check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs` rc=0。

## 约束

- 只改上述 9 个 `.S`（必要时加 `tests/inst/07-floating-point/07-floating-point.inc` 的 rd0 守卫）、3 个生成物与本任务书；不碰 `spec/`、`.tao/contracts/`、其它册、`components/`、`Makefile`。
- 点号唯一、连续、≤127；fault 点号顺延，`.faulttab` 不留洞。
- 不 commit、不 push；完成区不写运行期路径；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` **86/86 检查通过（FAIL=0，rc=0）**：宏守卫 4 项、HAND 表 45 项（9 文件 × 5）、L1 生成物、L2 275 镜像、qemu/gem5/chipyard 实跑、2 处注入反例、终态 md5 与变更集。环境并发干扰 1 次（另一会话在跑 `build-bootrom`，chipyard 步 writer-guard 拒跑 rc=75），**第 1/3 次重试后通过**，非实现缺陷。
**修改文件**：
- `tests/inst/07-floating-point/{io2fo,io2ft,it2fo,it2ft,uo2fo,uo2ft,ut2fo,ut2ft}_orri_rf.S`、`tests/inst/02-reg-copy/rd2rf_orri_rf.S`（各补 1 条链例，点号插在 `__TEST_END` 之前、fault 段顺延 1）
- `tests/inst/07-floating-point/07-floating-point.inc`（`TEST_FPCVT_I2F` 增 `.ifnc \src, rd0` 守卫，源为 rd0 时跳过 `set.rd`）
- `tests/data/inst-signature/expected.tsv`、`tests/data/inst-signature/inputs.sha256`（`make inst-signature-data` 生成）
- `tests/case-ledger.tsv`（`check_case_ledger.py --write` 生成）
- 本任务书

**验收结果**（rc 均取被检命令自身）：
- `make validate-vectors` rc=0（156/156 M1 identities；275 `.S` 载体）；`make inst-signature-data` rc=0（275 镜像 / 4795 槽；重跑 expected/inputs md5 不变）；`check_inst_sig.py --data-only` rc=0（静态期望 4756 / 运行期关系 39）；`sha256sum -c inputs.sha256` 287/287 OK；`check_case_ledger.py --write` rc=0（md5 幂等）；`make check-case-ledger` rc=0（6007 条）。
- `make check-inst-asm` rc=0：275/275 镜像、646 例；9 个新增检查点逐个点名 18/18/11/18/17/17/11/17/13（字节 = 点号×8）。
- `run_inst_tiny.py --platforms qemu,gem5` rc=0：9/9 PASS（逐镜像 `rc {'qemu': 0, 'gem5': 0}`）；chipyard 9/9 PASS（单批约 10 s，< 5 min）。
- `check-inst-headers`（275 文件 / 1071 头注释行）、`check-inst-macro-scope`、`check-tests-index`（517 条）、`check-knowledge-refs` 均 rc=0；`check-run-artifacts` rc=0（A3：9453 个新文件 0 非法）。
- 注入：`io2fo` 点 18 期望改 `0x3FF0000000000000` ⇒ rc=1 且 `rc {'qemu': 18}`；`rd2rf` 点 13 期望改 `0x0000000000000001` ⇒ rc=1 且 `rc {'qemu': 13}`；`cp` 还原后 md5 与起始快照逐字节相等、各自回绿 rc=0。
- 证据脚本在主工作树执行 rc=2 拒跑（未写任何产物）；13 个被改文件终态 md5 13/13 OK；变更集 == 9 `.S` + 册宏 + 3 生成物（未提交 ∪ `BASE..HEAD`，`BASE` = merge-base）。

**新发现/坑**：`make check-inst-asm` 的 make 输出只 tail 采样少数 `[PASS]` 行，逐镜像检查点必须读它的固定明细日志（`INST_ASM_LOG`），并用「mtime ≥ 本次开始」证明不是旧文件。注入脚本重建被改行时若丢掉 `a[0]`（含点号）会生成缺点的行，`run_asm_suite` 报「检查点号不是 1..N 连续」rc=2（不是点号点名），重建须显式写回点号。`rd2rf` 的 `{rd0:rd0}` 窗口源在库内是首例：`contracts/opcodes.yaml` 该指令 legality 只有 `mreg_zero`/`mreg_range_overflow`，源起点 0 + 个数 1 合法；宏守卫口径与 `__FP_RD2`/`TEST_AR_*` 的既有 `.ifnc \x, rd0` 一致。`check-run-artifacts` A3 判运行期日志根下新文件的 basename：`run_inst_tiny` 的逐镜像日志（`<id>.<platform>.log`）落该根必红 ⇒ `--log-dir` 一律指到运行期证据目录，汇总日志只留 `<任务号>-<purpose>.log`（禁 `.out` 后缀）。
**遗留问题**：无

## 审阅记录

### 第 1 轮 engineer 自审

自主逐行审查 9 个 `.S`、册宏 diff、3 个生成物与证据脚本：

- 语义（按 `spec/SimRISC-07` IDL 独立手算，未用任何平台输出反推）：8 条整数→浮点转换的源为 rd0（硬连零读出 0），IDL 对 `mag == 0` 一律写 `+0`（fo `rf[rfHB]=0`；ft `rf[rfHB][31:0]=0`，整数无 −0），且不进舍入/标志路径 ⇒ 期望 `0x0000000000000000`、标志 0；`it2fo`/`ut2fo` 为 SBZ 精确转换（immu6=0）、其余六档用 RNE（0x01）。
- `rd2rf` 点 13：`{rf40:rf40} ← {rd0:rd0}` 整 64 位复制 0（SimRISC-02 IDL `rf[d] = rd[rdHC+k]`），先用 `set.fo rf40, 0xDEADBEEFCAFEF00D` 预置非 0 旧值 ⇒ 判「旧值被覆盖」而非「未写」；合法性（immu6≠0、0+1 ≤ 64）按 `contracts/opcodes.yaml`。
- 宏守卫只包住 `set.rd`，`__FP_ENV`/被测指令/断言未动；`check-inst-asm` 275/275 与 646 例说明其余 103 处既有用法（本宏共 111 处调用，含新增 8 处）未受影响。
- 点号：9 文件链例 `1..N` 唯一连续、fault 恰为 `N+1..N+3`（脚本现场扫描），故障链 27 例实跑通过 ⇒ `.faulttab` 无洞。
- 生成物仅由 `make inst-signature-data` 与 `check_case_ledger.py --write` 产生，重跑 md5 幂等；`--data-only`、sha256 与 case-ledger 三重对账一致。
- 证据脚本：主工作树 rc=2 拒跑（实测）；每项打印期望/实际/rc；计数现场派生（`.S` 数、sha 行数、快照行数）；注入用独立 `inj/<tag>/run1|run2` 目录、`cp`+md5 还原、无 `git checkout/restore/stash`、无 `tee` 吞码；变更集 = 未提交 ∪ `$BASE..HEAD`。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 首轮 `run.sh` 13 项 FAIL：逐镜像检查点读 make 输出（无明细行） | ✅已修 | 改读 `INST_ASM_LOG` 明细日志，并加「mtime ≥ 本次开始」断言 | 复跑 86/86、rc=0；9 项检查点逐项 OK |
| 首轮注入重建行丢掉 `a[0]`（含点号）⇒ 镜像 rc=2、非点号点名 | ✅已修 | 两处注入重建显式写回点号，文本断言改 `grep -F` 精确注入文本 | 复跑注入 rc=1 且 `rc {'qemu': 18}` / `{'qemu': 13}` |
| HAND 表 `rd2rf` 曾用 `emit(True, …)` 恒真断言 | ✅已修 | 改为实比 `__CHECK_MEM` 期望值，并把「rd2rf/__CHECK_MEM/set.fo 各 1 条」作为形状断言 | HAND 45 项全 OK；形状计数 1/1/1 |
| 逐镜像日志放运行期日志根的子目录 ⇒ `check-run-artifacts` A3 判非法名（2 项） | ✅已修 | `--log-dir` 全改到运行期证据目录；汇总日志改 `.log` 后缀（不用 `.out`） | `make check-run-artifacts` rc=0（A3 0 非法） |

### 提交留痕（architect 文件集审核）

- 档位：`WIP:`（reviewer 未验收，`待验收`）。
- commit：`de5e5cda94f77f9915ebeaedef569882c7f23a2e`（`WIP: m24-testcases-005 FP 转换与 rd2rf 的 rd0 源补齐`，14 files，+150/−70）。
- 文件集对账：`git diff --cached --name-only` 14 项与完成区「修改文件」逐项一致（1 任务书 + 9 `.S` + 1 `.inc` + 3 生成物）；`git status -uall` 无未跟踪残留；无越界（`spec/`、`.tao/contracts/`、`components/`、`Makefile`、其它册均未改）。
- 终态 commit（reviewer Accepted 后正常提交）：`88e629165f07fdb627a91609e2eafb989035ec9c`（`m24-testcases-005 FP 转换与 rd2rf 的 rd0 源补齐（reviewer Accepted）`，1 file 任务书：状态→已验证 + 笔误修正 + 第 1 轮 reviewer 验收记录；代码/测试内容与 `de5e5cda9` 无差）。

#### 第 1 轮 reviewer 验收

**重跑记录（全部本人执行，rc 取被检命令自身；HEAD=`de5e5cda9`，起始 `git status --porcelain -uall` 为空）**
- `make validate-vectors` rc=0（156/156 M1、275 `.S` 载体）；`check_inst_sig.py --data-only` rc=0（275 镜像 / 4795 槽 = 静态 4756 + 运行期 39）；`sha256sum -c inputs.sha256` rc=0（287/287 OK，`wc -l`=287）；`make check-case-ledger` rc=0（现场身份 6007 条）。
- `make check-inst-asm` rc=0（33 s）：`run_asm_suite: 275/275 镜像通过（646 例）`，运行期明细日志 mtime 晚于本次开始；9 个新增检查点逐个点名 `18/18/11/18/17/17/11/17/13`（字节=点号×8），与完成区一致。
- 9 镜像 `run_inst_tiny.py --platforms qemu,gem5` rc=0：`9/9 PASS`、`rc {'qemu': 0, 'gem5': 0}` 命中 9 行、`27 例`；chipyard 模拟器存在 ⇒ 加跑 rc=0：`9/9 PASS`、`rc {'chipyard': 0}` 9 行，10 s < 5 min。
- 4 门控均 rc=0：`check-inst-headers`（275 文件 / 1071 头注释行）、`check-inst-macro-scope`、`check-tests-index`（517 条）、`check-knowledge-refs`（0 具体运行期目录引用）。
- 证据脚本：在**主工作树**执行运行期证据目录内的 `run.sh` ⇒ **rc=2 拒跑**、未写产物（唯一一条主树执行）；同一脚本在任务 worktree 重跑 ⇒ rc=0、`86/86 检查通过 FAIL=0`，与完成区数字逐字一致。

**独立反证（本人注入，`cp` 备份 + md5 对账，全程未用 `git checkout/restore/stash`）**
- `io2fo` 点 18 期望改 `0x3FF0000000000000` ⇒ 镜像 rc=1、`[FAIL] io2fo_orri_rf.S … 检查点 18 / rc {'qemu': 18}`；`cp` 还原后 `md5sum -c` OK（`86d8ffb2…`），复跑 rc=0 回绿。
- `rd2rf` 点 13 期望改 `0x0000000000000001` ⇒ 镜像 rc=1、`[FAIL] rd2rf_orri_rf.S … 检查点 13 / rc {'qemu': 13}`；还原后 `md5sum -c` OK（`a2e47001…`），复跑 rc=0 回绿。终态 `git status --porcelain -uall` 为空。

**语义独立核（按 spec 手算，不看平台实测）**
- `spec/SimRISC-07` IDL：`io2fo/uo2fo` 与 `it2fo/ut2fo` 均 `mag==0 ⇒ fo[rfHB]=64'd0`；`io2ft/uo2ft` `mag==0 ⇒ rf[rfHB][31:0]=32'd0`；`it2ft/ut2ft` 走 `i32_to_ft/ui32_to_ft`（spec 注「0 精确」）⇒ 8 条期望 `0x0000000000000000`、标志 `0x00`（0 不进舍入/标志分支）；`__FP_CHECK` 对 `ft` 先 `ext.uo …,31` 再比，故 64 位期望 0 正确。`it2fo/ut2fo` immu6=`0x00`（SBZ）、其余 6 条 `0x01`（RNE），与 §1.1/§1.2 一致。
- `spec/SimRISC-02` `rd2rf` IDL：`immu6=1`、`dst_end=41≤64`、`src_end=1≤64` ⇒ 无 ILLI；`d=40≠0 ⇒ rf[40]=rd[0]=0`；先 `set.fo rf40, 0xDEADBEEFCAFEF00D` 预置非 0 ⇒ 判「覆盖」而非「未写」；`contracts/opcodes.yaml` 该指令仅 `mreg_zero`/`mreg_range_overflow`，`rf40` 在本文件仅出现在新增 4 行。
- 点号：9 文件现场扫描 chain `1..N` 唯一连续、fault 恰 `N+1..N+3`、max ≤127、无洞；新增例均在 `__TEST_END` 之前。
- 宏守卫：`.inc` 仅 `+4/−1`（`.ifnc \src, rd0` + `.endif` + 2 行注释，`set.rd` 落在守卫体内）；`TEST_FPCVT_I2F` 共 111 处调用、rd0 源恰 8 处（即新增），既有 103 处不受影响（`check-inst-asm` 275/275 全绿）；`.ifnc \x, rd0` 与 `inst_test.inc` 既有写法同口径。
- 生成物非手改：重跑 `make inst-signature-data`、`check_case_ledger.py --write` 均 rc=0，3 个生成物 md5 逐一 `OK`；`expected.tsv` 相对 BASE 恰 +9 行（值全 `0x0000000000000000`）、`case-ledger.tsv` 6002→6011 行（+9）。

**约束核验**：变更集（未提交 ∪ `BASE..HEAD`，`BASE`=merge-base `99ea3cbfe`）= 9 `.S` + 册宏 + 3 生成物，`git show --stat HEAD` 14 files 与完成区逐项对账一致；未碰 `spec/`、`.tao/contracts/`、其它册、`components/`、`Makefile`；`.inc` 属任务书明文允许；任务书 grep 无运行期路径；工作树干净、未 commit/push。
**Finding（文档级，不阻断）**：「提交留痕」写 commit `ba43e48ea…` / `+144/−70`，HEAD 实为 `de5e5cda9…` / `+150/−70`（两者仅任务书 6 行之差、文件集同为 14）⇒ 请 architect 收尾改笔误。
**判决：Accepted** —— 验收标准 1–7 全部在我本人重跑下通过，约束无违反。

