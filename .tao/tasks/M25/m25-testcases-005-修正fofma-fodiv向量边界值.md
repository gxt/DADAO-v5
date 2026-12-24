# m25-testcases-005: 修正 fofma/fodiv 向量边界值

**模块**：testcases
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（两个向量文件与签名生成物）
**预估**：15–30 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-24 复核 `foadd`/`focls`/`fodiv`/`fofma` 测试向量时指出：

1. `tdd/inst/07-floating-point/fofma_rrrr_rf.S` 第 20 行期望值 `0x3C9FFFFFFFFFFFFE` 有误，应为 `0xB970000000000000`。
   - 该行注释：`双精反例：(1+2^-52)(1-2^-52) - 1 = -2^-104（单次舍入）`；`SimRISC-07 §2.5` 要求单次舍入，`-2^-104` 的 binary64 位型为 `0xB970000000000000`。
   - 实测核对（`Fraction` 精确计算）：当前 b 操作数 `0x3FEFFFFFFFFFFFFF` 实为 `1 - 2^-53`（不是 `1 - 2^-52`），故当前输入精确结果为 `+2^-53 - 2^-105 = 0x3C9FFFFFFFFFFFFE`；要让该行与注释 `(1+2^-52)(1-2^-52)-1` 一致，须同时把 rf7 的 b 值 `0x3FEFFFFFFFFFFFFF` 改为 `0x3FEFFFFFFFFFFFFE`（= `1 - 2^-52`），期望改为 `0xB970000000000000`。该输入/期望与 gem5 自带单次舍入测试（`sim/gem5/patches/src/arch/dadao/exec/b7_test.cc.patch` 的 `fofma single rounding: -2^-104 (0xB970...)`，其 rf3=`0x3FEFFFFFFFFFFFFE`、期望 `0xB970000000000000`）一致。
2. `tdd/inst/07-floating-point/fodiv_orrr_rf.S` 第 19 行注释 `-6.0 ÷ 4.0 = -1.5` 错误：第 20 行实际输入 `rf6=0x4018000000000000`（+6.0）、`rf7=0x4010000000000000`（+4.0）、期望 `0x3FF8000000000000`（+1.5），注释应改为 `+6.0 ÷ 4.0 = +1.5`。

## 目标 / 范围

1. `fofma_rrrr_rf.S` 第 20 行：rf7 b 值 `0x3FEFFFFFFFFFFFFF` → `0x3FEFFFFFFFFFFFFE`；期望值 `0x3C9FFFFFFFFFFFFE` → `0xB970000000000000`；其余输入（a=`0x3FF0000000000001`、c=`0xBFF0000000000000`）、rm=0、flags=`0x00`、点号与注释保留不动。
2. `fodiv_orrr_rf.S` 第 19 行注释改为 `+6.0 ÷ 4.0 = +1.5`；其余行（含第 20 行输入/期望）不动。
3. 重生成入库数据（禁手改）：`make inst-signature-data`（更新 `tdd/data/inst-signature/{expected.tsv,inputs.sha256}`；`expected.tsv` 的 fofma 点 4 期望应从 `0x3c9ffffffffffffe` 变为 `0xb970000000000000`）、`python3 tdd/tools/check_case_ledger.py --write`（如 `tdd/case-ledger.tsv` 变化则更新）。
4. 不改其它 `foadd`/`focls`/`fodiv`/`fofma` 行、不改宏/`tdd/inst.yaml`/`inventory.md`/其它 `.S`/spec/contracts/RTL。

## 验收标准

1. `fofma_rrrr_rf.S` 第 20 行含 `rf7, 0x3FEFFFFFFFFFFFFE` 与 `0xB970000000000000`，不含 `0x3C9FFFFFFFFFFFFE` 与 `0x3FEFFFFFFFFFFFFF`；`fodiv_orrr_rf.S` 第 19 行含 `+6.0 ÷ 4.0 = +1.5` 且不含 `-6.0 ÷ 4.0 = -1.5`；除上述目标行外与 BASE 无 diff。
2. 生成物按 `make inst-signature-data` / `check_case_ledger.py --write` 重生成并幂等；`python3 tdd/tools/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK；`make check-vectors` rc=0；`make check-case-ledger` rc=0。
3. `make check-inst-asm` rc=0（275/275 镜像）；受影响 `fofma_rrrr_rf`/`fodiv_orrr_rf` 两镜像在 `qemu`、`gem5`、`chipyard` 三平台实跑 PASS（`tdd/ee-tiny/run_inst_tiny.py --vectors tdd/inst/07-floating-point --id <id> --platforms chipyard,qemu,gem5`；如某平台暴露实现差异，保留现场如实记录，不得伪报 PASS 或回退期望）。
4. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原）：① 回退 `fofma` 第 20 行期望为旧值 `0x3C9FFFFFFFFFFFFE` ⇒ 三平台/文本断言 FAIL 并点名点 4，还原后回绿且 md5 一致；② 回退 `fodiv` 第 19 行旧注释 ⇒ 文本断言 FAIL，还原后回绿；`git diff --name-only` 非空确认。
5. 一键证据脚本落运行期证据目录内的 `run.sh`：默认段与注入段 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=$(git merge-base HEAD master)`）仅含声明文件。
6. 门控 rc=0：`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs`（基线红 `discussing.md` 悬空 `contract-uart.md` 按逐行 diff 归因，勿写死行号）、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有红逐行归因）。完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；不 commit/push。

## 约束

- 允许改：`tdd/inst/07-floating-point/{fofma_rrrr_rf,fodiv_orrr_rf}.S`（仅目标行）、`tdd/data/inst-signature/{expected.tsv,inputs.sha256}`、`tdd/case-ledger.tsv`（若生成变化）、本任务书；不改其它文件。
- 不 commit/push；注入还原禁 `git checkout/restore/stash`；临时目录与日志命名按 `AGENTS.md` §8；注释按 `AGENTS.md` §9。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**新发现/坑**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
