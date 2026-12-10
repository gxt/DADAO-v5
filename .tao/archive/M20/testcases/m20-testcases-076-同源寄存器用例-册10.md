# m20-testcases-076: 同源寄存器用例补齐（册 10-arith-logic-byte）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-073`
**可并行分片**：是（与 074/075 文件不相交）
**预估**：1.5–2 h
**档位**：小改
**状态**：已验证
**执行环境**：本地

## 背景

`check_inst_same_source` 的 `reg` 缺口中，byte 册占 4 个：`div.sb_orrr_rd.S`、`div.ub_orrr_rd.S`、`rem.sb_orrr_rd.S`、`rem.ub_orrr_rd.S`（TEST_AR_ORRR：源 c,d）。

## 范围

1. 每文件补 **1 条** `c==d`（同寄存器同值）用例，取非 0、非边界特殊值（如 `0x5A` 符号/无符号同值）；期望：`div` 同值 ⇒ 1（按字节宽度写回），`rem` 同值 ⇒ 0；
2. 点数 ≤127，点号顺延、fault 段可顺延；
3. 只改这 4 个 `.S`；**不要**改 `tests/case-ledger.tsv`、`tests/data/inst-signature/*`。

## 验收

- `check_inst_same_source --check` 对本片 4 组不再报 `reg` 缺口；
- 4 个文件 `run_inst_tiny.py --platforms qemu,gem5,chipyard --only <id>` 实跑 PASS；
- 注入（改错期望）⇒ FAIL ⇒ `cp`+md5 还原回绿；证据 `run.sh` 正例 PASS；
- 变更集只含 4 个 `.S` + 任务书。

## 约束

不改 spec/契约/版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

## 完成区

**测试结果**：证据脚本 16/16 PASS；`check_inst_same_source` 本册 4 组 GAP 归零（全局缺口 30→26，本册 `16 / 16 / 0 / 203`）；4 文件三平台实跑 4/4 PASS；注入点 15 期望改错 ⇒ qemu FAIL（rc=15）⇒ `cp`+md5 还原 ⇒ PASS。
**修改文件**：
- `tests/inst/10-arith-logic-byte/div.sb_orrr_rd.S`
- `tests/inst/10-arith-logic-byte/div.ub_orrr_rd.S`
- `tests/inst/10-arith-logic-byte/rem.sb_orrr_rd.S`
- `tests/inst/10-arith-logic-byte/rem.ub_orrr_rd.S`
- `.tao/tasks/testcases/m20-testcases-076-同源寄存器用例-册10.md`（状态 + 本区 + 审阅记录）

**验收结果**：
- 每文件新增点 15：`rd6/0x…5A` 同源同值；div ⇒ 1、rem ⇒ 0（字节宽度写回，目的初值全 1 验证写满）。故障链顺延点 16，点号 1..16 连续唯一。
- `check_inst_same_source --report`：本册 `files=16 with_same=16 gaps=0 calls=203`；`--check` 中 4 组目标文件 `[GAP]` 行数 0（其余册缺口仍在，全局 rc=1 属预期）。
- `run_inst_tiny --platforms qemu,gem5,chipyard`：4/4 镜像 PASS，检查点 15、三平台各 120 B、三方 rc 全 0。
- 注入/还原：临时树注入点 15 期望 1→2 ⇒ qemu `[FAIL]`、guest rc=15；`cp` 还原后 md5 与注入前一致 ⇒ `[PASS]`；真实 4 个 `.S` md5 全程不变。
- `make check-inst-headers check-inst-macro-scope` rc=0。变更集仅 4 个 `.S` + 任务书；主工作树 0 行；未提交 git。

**新发现/坑**：
1. 任务书写 `--only <id>`，`run_inst_tiny.py` 实际参数为 `--id`；且必须配 `--vectors tests/inst/10-arith-logic-byte`（默认载体是 01 册，只给 `--id` 会报「0 个载体」rc=2）。
2. `TEST_AR_ORRR` 在 c==d 时跳过 d 装载（`.ifnc`），故 `cval`/`dval` 两个实参必须写成完全相同的字符串（检测器也按字符串相等判同源）。
3. 新增非故障检查点会改变签名槽数（15 槽 = 120 B），`tests/data/inst-signature/*` 与 `tests/case-ledger.tsv` 未改动，按任务约定由主会话合并后统一重生成。

**遗留问题**：无（合并后由主会话统一重生成 case-ledger 与 inst-signature）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 任务书 `--only` 与工具实际 `--id` 不符 | ✅已核实 | 实跑统一用 `--id` + `--vectors` | 4/4 PASS；仅 `--id` 时 rc=2（0 载体） |
| F2 c==d 时宏跳过 d 装载，`dval` 须与 `cval` 相同 | ✅已验 | 两实参均写 `0x000000000000005A` | 三平台签名 15 槽逐字节一致 |
| F3 新增点 15 与故障点 15 冲突 | ✅已修 | 故障点 15→16 | 4 文件点号均 1..16 连续唯一 |
| F4 注入是否真红、还原是否真回绿 | ✅已验 | 临时树注入 + `cp`+md5 对账 | 注入 rc=1、`[FAIL]`、guest rc=15；还原 md5 相同、`[PASS]` |
| F5 期望值是否手算正确 | ✅已验 | `0x5A/0x5A=1`、`0x5A%0x5A=0` | qemu/gem5/chipyard 三方实测一致 |

### 第 1 轮 reviewer 验收（2026-12-09，全部本人重跑）

1. `check_inst_same_source --report`：主树基线缺口 **30**（本册 `16 / 12 / 4 / 199`）→ 任务树 **26**（本册 `16 / 16 / 0 / 203`；`TEST_AR_ORRR` 缺口 5→1、调用 874→878）；`--check` rc=1、`[GAP]` 26 行、本册目标 4 组 0 行。
2. 本人实跑 `run_inst_tiny.py --vectors tests/inst/10-arith-logic-byte --platforms qemu,gem5,chipyard --id <4 个>`：rc=0，4/4 `[PASS]`，检查点 15、三平台各 120 B、rc 全 0。
3. 运行期证据目录内 `run.sh` 重跑：**16/16 PASS、rc=0**；在主工作树执行 ⇒ `refusing to run in the main worktree` **rc=2**（拒绝生效）。
4. 独立注入（临时树改 div.sb 点 15 期望 `…0001`→`…0002`）：`[FAIL]`、`rc {'qemu': 15}`、run rc=1；`cp` 还原 md5 `918301fb1eee5674c6a46455bbd14544` 相等 ⇒ `[PASS]` rc=0；真实 4 个 `.S` md5 全程未变。
5. `make check-inst-headers check-inst-macro-scope` rc=0（宏层 S9 仅 WARN）。
6. 用例核对：4 文件各 +1 条 `rd6/rd6`、`0x5A`（非 0、非边界），`div⇒1`、`rem⇒0` 手算与 `spec` 字节写回口径一致（sign/zero-extend ⇒ `0x1`/`0x0`，目的初值全 1 验写满）；点号 1..16 连续唯一、≤127，故障点 15→16 与同册 add/mul/shl/sub 一致。
7. 范围：`git diff --numstat` = 4 个 `.S`（各 5+/1−）+ 任务书（engineer 改动 37+/1−，含本轮审阅记录后 51+/1−）共 5 文件；`case-ledger`/`inst-signature` 未动；主树本任务 0 行（主树仅他会话 `m22-fpga-001` 任务书在改，开工快照已记）；`.work`/`.dadao` 为软链；未提交 git；任务书无运行期路径（grep 无命中）。

**阻断级提示（供 architect 定夺，非 engineer 缺陷）**：因任务书明令不改两份生成物，现红两处——`make check-case-ledger` **rc=2**（缺 8 行 / 多 4 行）、`make check-idl` **rc=2**（恰本册 4 例 `槽 14` FAIL、271/275；`expected.tsv` 各 14 槽 vs 现场 15 槽）。合并前必须 `python3 tools/infra/check_case_ledger.py --write` + `make inst-signature-data` 重生成，否则 L1/L2 不绿；完成区已披露该遗留。

**判决：Accepted**（验收 6 项全部本人重跑通过；上述红项源于任务书自身「不改 `case-ledger`/`inst-signature`」约束，engineer 无处置空间且已如实披露）。
