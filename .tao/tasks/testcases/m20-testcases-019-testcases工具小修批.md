# m20-testcases-019: testcases/工具小修批（faults 正则 / picolibc math_test link + skip 掩盖 / check_converge 基线）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（`m20-testcases-011`（A4/A5 边界，`TEST_FAULT_*` 宏来源）已合入，非阻塞）
**可并行分片**：否（动 `tools/testcases/`、`tools/gem5/check_converge.py`、picolibc harness，与任何动这些文件的任务串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
