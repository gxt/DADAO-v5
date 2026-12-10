# m20-testcases-019: testcases/工具小修批（faults 正则 / picolibc math_test link + skip 掩盖 / check_converge 基线）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（`m20-testcases-011`（A4/A5 边界，`TEST_FAULT_*` 宏来源）已合入，非阻塞）
**可并行分片**：否（动 `tools/testcases/`、`tools/gem5/check_converge.py`、picolibc harness，与任何动这些文件的任务串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（picolibc 若需重建走官方目标）

## 背景（3 个 issue，逐条现状 + 真源）

### ① ISS-m20-006：`run_inst_tiny.scan_source` 的 faults 正则不识别自定义故障宏

`tools/testcases/`（`run_inst_tiny`）的 `scan_source` 的 `faults` 正则不识别 `TEST_FAULT_{LD,ST}_*` 自定义宏
（如 `TEST_FAULT_*_MALIGN_KEEP*` 等变体）⇒ 这类故障例**不进 case-ledger 身份清单、不进 check-inst-asm 的计数**。
后果：删除整例时 `inst-signature-data --write` + `check_case_ledger.py --write` 后 `case-ledger.tsv`/`expected.tsv`
逐字节不变、全部门控仍绿（`m20-testcases-011` 实测）⇒ 故障例可被静默删除（哨兵盲区）。处置：`scan_source` 增加
`TEST_FAULT_(LD|ST)_[A-Z0-9_]+` 族识别并纳入 faults/ledger 计数，并验证 008/011 的 6 例进入清单。

### ② ISS-m20-020：picolibc `math_test` 稳定 link error 且 skip 掩盖成 PASS

`run_picolibc_tests_tiny.py --only math_test --force` 必现 `blocked link error (unclassified)` rc=1（`m20-llvm-006`
复核实测），但普通 `make check-picolibc-tests` 会因 `in flight in another runner pool` 被 **skip 掩盖**成 PASS。
输入指纹（picolibc 源 + libc.a/crt0/bootrom/lds）与 LLVM E2E 无交集 ⇒ 独立缺陷。处置：定位 link error 根因
（bootstrap 的 `-Wl,--defsym`/`-lclang_rt.builtins` 组合或 math_test 自身符号），并修 harness 让 skip 不再掩盖该例
（至少该例 FAIL 时不计 PASS）。

### ③ ISS-left-001：`check_converge.py` 的 `PASS_BASELINE` 过期

`tools/gem5/check_converge.py` 的 `PASS_BASELINE` 已过期（改前即红）：改前源码树实测 b1=2196 / b6=1414 / b7=2960，
表内 2156/1384/2955；b5 因 `m16-gem5-027` 新增环形断言 1292→1316。该脚本未挂 Makefile 门控，属潜伏红。处置：
现场重算七项基线后重冻（复核给出参考 2196/1160/4318/3696/1316/1414/2960）并更新文件头重冻日期注释。

## 目标

1. ① `scan_source` 识别 `TEST_FAULT_(LD|ST)_*` 族并纳入 faults/ledger；008/011 的 6 个故障例进入 `case-ledger.tsv`/`expected.tsv` 清单。
2. ② 定位 `math_test` link error 根因（给证据链）；修复（或登记为 KNOWN-FAIL 并给 basis）；harness 的 skip 不再掩盖该例 FAIL。
3. ③ `check_converge.py` 七项基线现场重算并重冻 + 更新日期注释。

## 范围（真源与落点）

- ① `tools/testcases/`（`run_inst_tiny` 的 `scan_source` 及相关 ledger 生成）；② picolibc harness（`tools/testcases/` 的 picolibc runner / `run_picolibc_tests_tiny.py`，重建走官方 `build-picolibc` 目标）；③ `tools/gem5/check_converge.py`。
- 可能涉及生成物：`tests/case-ledger.tsv`、`tests/expected.tsv`（`--write` 重生成，不得手改计数）。
- **不碰** `spec/`、`.tao/contracts/`、引擎（qemu/gem5/RTL/linux/llvm 语义）；③ 只重算基线值，不改判定语义。

## 约束

独立 `git worktree`（分支 = `m20-testcases-019`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径；还原一律 `cp`+md5；picolibc 若需重建走官方目标（`build-picolibc`），不做手工 `cp` 进安装根。

## 验收（逐条贴真实 rc）

1. ① 真跑：`scan_source` 后 `check_case_ledger.py --write` + `check-inst-asm` 计数含 008/011 的 6 例（现场派生）；删除整例的注入 ⇒ `case-ledger.tsv`/`expected.tsv` 逐字节变化、门控红。
2. ② `math_test` 单例复现 link error（留 rc/log）；修复后该例 PASS，或登记 KNOWN-FAIL + basis；`make check-picolibc-tests` 中该例不再被 skip 掩盖成 PASS。
3. ③ `check_converge.py` 现场重算七项基线，`check_converge` 重跑 rc=0（或与基线逐行相同登记 KNOWN-RED）。
4. **可达 FAIL ≥2 路**：注入①把 `TEST_FAULT_(LD|ST)_*` 正则改窄 ⇒ 6 例不进清单红；注入③把基线值改回过期值 ⇒ `check_converge` 红；均 `cp`+md5 还原回绿。
5. 证据脚本含注入/还原，落运行期证据目录内 `run.sh`。

## 完成区

**测试结果**：① `scan_source` 故障例 639→645（+6：01-load-store 的 LD/ST MALIGN KEEP* 六例）；`make check-inst-asm` 274/274 rc=0；`check-case-ledger`/`check-tests-index`/`check_inst_sig --data-only` 均 rc=0。② 修前 `--only math_test --force` blocked link error rc=1（实测 `.rodata` 溢出 1307656 B）；修后该例 excluded rc=0，`make check-picolibc-tests` 20 例 pass=17 excluded=3 blocked=0 skipped=0 rc=0。skip 注入：旧 harness rc=0 PASS（skipped=1）→ 新 harness rc=1 FAIL。③ `check_converge` rc=0：B0 263/391/30/2，b1..b7=2196/1160/4318/3696/1316/1436/2960。证据脚本 24 检查全 PASS、rc=0。
**修改文件**：`tests/ee-tiny/run_inst_tiny.py`（FAULT_LDST_RE + scan_source）、`tools/infra/check_case_ledger.py`（同一正则加入身份行）、`tests/case-ledger.tsv`（--write 重生成 +6 行）、`tests/ee-tiny/run_picolibc_tests_tiny.py`（math_test 结构排除 + skipped 解析/fail-closed）、`tools/gem5/check_converge.py`（现场重测注释）。
**验收结果**：`make check-inst-asm` rc=0（274/274，故障链 645 例）；`make check-picolibc-tests` rc=0；`python3 tools/gem5/check_converge.py` rc=0；`check-case-ledger` rc=0（5895 条身份）；`check-tests-index` rc=0（503 条）。删除 `TEST_FAULT_LD_MALIGN_KEEPDST 27` 整例 ⇒ `check-case-ledger` rc=1（清单多 1 行）→ `cp`+md5 还原后 rc=0；b6 基线改回 1414 ⇒ `check_converge` rc=1（`1436/1414`）→ 还原后 rc=0。
**新发现/坑**：① `expected.tsv` 是**槽**期望（只由 `__NCHECK` 派生），六个故障例无签名槽，故只进 `case-ledger.tsv`，不进 `expected.tsv`；`check_inst_sig --data-only` 证明槽数与新 ledger 对账一致（4687 槽）。② `math_test` 不是 link-flag 问题：单镜像 `.text+.rodata` ≈1.5 MiB，Tiny 主 SRAM 仅 244 KiB；`-Dsplit-large-tests=true` 已实测（17 片）每片仍约 0.8–0.9 MiB（公共 `dvec`/`iconv`/`test_is`/`string` 不切分）⇒ 结构性不可运行，故按 EXCLUDED 记 basis，不是掩盖后端缺口。③ ISS-left-001 的参考值 b6=1414 早于 `m19-gem5-001` 的 swym 断言；现场 `check_b6.py` 为 1436（与现行表一致），七项基线本次重测未变。
**遗留问题**：无。可关：ISS-m20-006（faults 族识别+删除哨兵已实测）、ISS-m20-020（根因=镜像超 Tiny SRAM；skip 已 fail-closed）、ISS-left-001（七项现场重测+注释重冻，门控 rc=0）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `FAULT_LDST_RE` 分组序号与既有 `m.group(1)=pt` 约定不一致 | ✅已修 | 本正则 group1=故障名、group2=pt，分支内显式取 group(2) | 01-load-store 全册 `pts_ok=True`；全量 274/274、645 例 |
| 只改 `scan_source` 会让 ledger 仍漏 6 行（`check_case_ledger` 自己维护正则元组） | ✅已修 | `_ASM_CASE_RES` 加入 `FAULT_LDST_RE` 后 `--write` | `check-case-ledger` rc=0（5895 条）；`check_inst_sig --data-only` rc=0 |
| 删整例是否仍可静默通过 | ✅已修 | 注入删除 `TEST_FAULT_LD_MALIGN_KEEPDST 27` | ledger rc=1“多 1 行”→ cp+md5 还原 rc=0；证据脚本 24/24 |
| `math_test` 是否只是 link flag/符号问题 | ✅已修 | 不用 defsym 猜测：实测镜像 1.5 MiB、Tiny 244 KiB；split 后每片 0.8–0.9 MiB | `.rodata` 溢出 1307656 B；`--only math_test --force` 修前 rc=1、修后 excluded rc=0 |
| skip 解析存在并发竞态（另一池尚未写 `.done`） | ✅已修 | 只在 fingerprint 匹配时采纳 `.done`；未解析的 skipped 一律 rc=1 | 旧 harness skipped=1 仍 PASS；新 harness 同注入 rc=1 FAIL |
| 基线按 issue 写 1414 会立即红 | ✅已修 | 现场 `check_b6.py` 实测 1436，注释记录 1414 为 m19 前旧值 | `check_converge` rc=0；注入 1414 ⇒ rc=1（1436/1414）→ 还原 rc=0 |
| 证据脚本命令替换后的 `$?` 可能被覆盖 | ✅已修 | 每处先存 `rc=$?` 再 `report` | `bash -n` 通过；整脚本 rc=0、PASS=24 FAIL=0 |

判决：全部 finding 已处置；未改 spec/契约/引擎/Makefile，状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录（仓库根；均为 reviewer 亲跑的真实 rc）**
- 证据脚本：仓库根执行运行期证据目录内的 `run.sh` ⇒ `PASS=24 FAIL=0` rc=0（317 s）；跑后 `git status -uall` 与 6 文件 md5 与注入前逐行/逐项相同。
- `make check-case-ledger check-tests-index check-inst-macro-scope` rc=0（现场身份 5895 条；`.S` 274 / 死宏 0）。
- `make check-inst-asm` rc=0：`run_asm_suite: 274/274 镜像通过（274 个 id；链例 + 故障链 645 例）`。
- `make check-picolibc-tests` rc=0：`total=20 pass=17 fail=0 excluded=3 blocked=0 skipped=0`。
- `python3 tools/gem5/check_converge.py` rc=0；`make check-gem5-decode` rc=0（263/391/30/2，failures 0）。
- `check_inst_sig --data-only` rc=0（274 镜像 / 4687 槽，与 case-ledger 对账一致）。
- `make check-knowledge-refs` **FAIL（基线红；`make` rc=2 / 脚本 rc=1）**：2 处具体引用全在另一任务书 `m20-infra-007`（该文件在 HEAD、本任务未改、无 diff），本任务书 0 处；写入审阅记录前后两次运行的红行 `diff` 为空、扫描文件数均 123 ⇒ 错误集与基线逐行相同、非本任务引入；建议 architect 收尾处置。

**独立注入（reviewer 自跑；注入前记 md5+mtime，还原前复查一致再 `cp`）**
1. `FAULT_LDST_RE` 的 `LD|ST` 后缀改窄 ⇒ `check-case-ledger` rc=1「缺 0 行 / **多 6 行**」→ 还原 rc=0（5895 条）。
2. 删整例 `TEST_FAULT_ST_MALIGN_KEEPMEM 24` ⇒ rc=1「多 1 行」→ 还原 rc=0。
3. 去掉 `test-ffs` 的 `.done` 并留 `.claim`（模拟另一池在跑）⇒ 新 harness rc=1 `FAIL (1 test(s) skipped …)`，还原 rc=0 `pass=1`；对照 HEAD 版无 `skipped>0` 分支 ⇒ 旧行为 rc=0，skip 曾掩盖 PASS。
4. `PASS_BASELINE` 的 b6 改回 1414 ⇒ `check_converge` rc=1 `[FAIL] check_b6 -- rc=0, [PASS] 1436/1414` → 还原 rc=0。

**约束核验**
- 范围：`git status -uall` 仅 6 文件（本任务书、`case-ledger.tsv`、`run_inst_tiny.py`、`run_picolibc_tests_tiny.py`、`check_converge.py`、`check_case_ledger.py`）；无 `spec/`、契约、引擎、`Makefile`，无未跟踪文件。
- 完成区 5 行（≤30）、任务书与审阅记录全文无运行期路径；证据脚本落运行期证据目录。
- 尺寸 basis 独立复算：运行期构建树 `math_test.elf` text=1,557,512 B，lds `ram LENGTH 0x0003d000`=249,856 B（244 KiB），差 = **1,307,656 B**，与「`.rodata` 溢出」逐字节吻合 ⇒ EXCLUDED 是尺寸证据，非「跑不过就排除」。
- 七项现场 `check_b1..b7` = 2196/1160/4318/3696/1316/1436/2960 与表内逐项相同；B0 263/391/30/2。
- 639→645：现场 645、`case-ledger.tsv` +6 行、故障族行数现数 6；`expected.tsv` 未改（槽期望，4687 槽对账 rc=0）。
- 采信未复跑项：`-Dsplit-large-tests=true` 每片 0.8–0.9 MiB（engineer 实测，复跑需重配 picolibc 构建树，超 40 min 档限）；即便按该值也仍 3 倍于 244 KiB，不改变结构性结论。

**非阻塞 finding（记账，不返工）**：证据脚本 `check-inst-asm (full)` 只比 scan/全量两次故障数、未门控镜像数（`274/274` 仅打印），`blocked=0 skipped=0` 与 basis grep 属字符串匹配 —— 已由 reviewer 的 `make check-inst-asm`、`make check-picolibc-tests` 与尺寸复算独立覆盖。

**判决：Accepted**
