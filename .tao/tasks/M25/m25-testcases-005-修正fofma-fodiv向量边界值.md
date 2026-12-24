# m25-testcases-005: 修正 fofma/fodiv 向量边界值

**模块**：testcases
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（两个向量文件与签名生成物）
**预估**：15–30 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-24 复核 `foadd`/`focls`/`fodiv`/`fofma` 测试向量时指出：

1. `tdd/inst/07-floating-point/fofma_rrrr_rf.S` 第 20 行期望值 `0x3C9FFFFFFFFFFFFE` 有误，应为 `0xB970000000000000`。
   - 该行注释：`双精反例：(1+2^-52)(1-2^-52) - 1 = -2^-104（单次舍入）`；`SimRISC-07 §2.5` 要求单次舍入，`-2^-104` 的 binary64 位型为 `0xB970000000000000`。
   - 实测核对（`Fraction` 精确计算）：当前 rf7 操作数（第 2 乘数）`0x3FEFFFFFFFFFFFFF` 实为 `1 - 2^-53`（不是 `1 - 2^-52`），故当前输入精确结果为 `+2^-53 - 2^-105 = 0x3C9FFFFFFFFFFFFE`；要让该行与注释 `(1+2^-52)(1-2^-52)-1` 一致，须同时把 rf7 操作数（第 2 乘数）`0x3FEFFFFFFFFFFFFF` 改为 `0x3FEFFFFFFFFFFFFE`（= `1 - 2^-52`），期望改为 `0xB970000000000000`。该输入/期望与 gem5 自带单次舍入测试（`sim/gem5/patches/src/arch/dadao/exec/b7_test.cc.patch` 的 `fofma single rounding: -2^-104 (0xB970...)`，其 rf3=`0x3FEFFFFFFFFFFFFE`、期望 `0xB970000000000000`）一致。
2. `tdd/inst/07-floating-point/fodiv_orrr_rf.S` 第 19 行注释 `-6.0 ÷ 4.0 = -1.5` 错误：第 20 行实际输入 `rf6=0x4018000000000000`（+6.0）、`rf7=0x4010000000000000`（+4.0）、期望 `0x3FF8000000000000`（+1.5），注释应改为 `+6.0 ÷ 4.0 = +1.5`。

## 目标 / 范围

1. `fofma_rrrr_rf.S` 第 20 行：rf7 操作数 `0x3FEFFFFFFFFFFFFF` → `0x3FEFFFFFFFFFFFFE`；期望值 `0x3C9FFFFFFFFFFFFE` → `0xB970000000000000`；其余输入（rf6=`0x3FF0000000000001`、rf8=`0xBFF0000000000000`）、rm=0、flags=`0x00`、点号与注释保留不动。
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

**测试结果**：通过 25/25（默认段）+ 17/17（注入段）；`make check` rc=2 仅既有基线红（`check-knowledge-refs` 与 BASE 逐行 diff 相同，悬空 `contract-uart.md`），其它门控全绿。
**修改文件**：`tdd/inst/07-floating-point/fofma_rrrr_rf.S`（第 20 行 rf7 操作数改 `0x3FEFFFFFFFFFFFFE`、期望改 `0xB970000000000000`）；`tdd/inst/07-floating-point/fodiv_orrr_rf.S`（第 19 行注释改 `+6.0 ÷ 4.0 = +1.5`）；`tdd/data/inst-signature/expected.tsv`、`tdd/data/inst-signature/inputs.sha256`、`tdd/case-ledger.tsv`（生成物，`make inst-signature-data` / `check_case_ledger.py --write` 重生成且幂等）；本任务书。
**验收结果**：
- 文本/数据断言通过；`check_inst_sig.py --data-only` rc=0；`sha256sum -c inputs.sha256` 287/287 OK；`make check-vectors`、`make check-case-ledger` rc=0。
- `make check-inst-asm` rc=0（275/275 镜像，qemu）；`fofma_rrrr_rf`（检查点 34）/`fodiv_orrr_rf`（检查点 21）在 chipyard/qemu/gem5 三平台 JSON ok=True、rc 全 0。
- `check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check` rc=0；`check-knowledge-refs` 当前输出与 BASE 逐行 diff 相同（既有红：`discussing.md` 悬空 `contract-uart.md`）。
- 运行期证据目录内的 `run.sh`：默认段 rc=0、注入段 rc=0、主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD` 仅含声明文件（内容文件 5 个 + 本任务书）。
- 注入（独立 phase 目录，`cp`+md5 还原）：① 回退 fofma 第 20 行旧期望 ⇒ 文本断言 FAIL 点名 `fofma_rrrr_rf.S:20`，三平台实跑 rc 全为 4（点名点 4），还原后 md5 一致且回绿；② 回退 fodiv 第 19 行旧注释 ⇒ 文本断言 FAIL 点名 `fodiv_orrr_rf.S:19`，还原后 md5 一致且回绿。
**新发现/坑**：fodiv 旧注释回退后该文件内容等于 BASE，`git diff --name-only -- <file>` 为空，注入生效判定须用 md5 变化 + 全文 `git diff --name-only` 非空（不能要求单文件 diff 非空）；`make check` 的失败尾行是 `make[1]: *** ... check-knowledge-refs`，脚本匹配需兼容 `make[1]`。
**遗留问题**：无。既有基线红 `check-knowledge-refs`（`discussing.md` 悬空 `contract-uart.md`）与 `make check` 同因，非本任务引入。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`fofma_rrrr_rf.S` 第 20 行、`fodiv_orrr_rf.S` 第 19 行、生成物差异、证据脚本 `run.sh`/`check.py`。
**结论**：发现 2 项证据脚本缺陷已修，实现改动无新增问题；判决：可交验收。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 注入段 fodiv 判定要求单文件 `git diff --name-only` 非空；回退旧注释即 BASE 内容 ⇒ 单文件 diff 必为空，假失败 | ✅已修 | `run.sh` 改为 md5 变化 + 全文 `git diff --name-only` 非空，并注释口径 | 注入段重跑 `PASS=17 FAIL=0`，rc=0 |
| `make check` 失败尾行为 `make[1]: ***`，正则只匹配 `make:` ⇒ 误报非基线红 | ✅已修 | `run.sh` 正则改为 `make(\[[0-9]+\])?` | 默认段重跑 `PASS=25 FAIL=0`，rc=0 |
| 数值核对：a=1+2^-52、b=1-2^-52、c=-1 精确结果 = -2^-104，位型 `0xB970000000000000`（单次舍入），与 gem5 b7_test 一致 | ✅已确认 | 无 | `Fraction` 精确计算输出一致 |

### 第 1 轮 architect 提交与文件集审核

- 档位：WIP（任务 `待验收`，reviewer 尚未验收）。
- 文件集对账：`git status -uall` 6 文件（本任务书、`tdd/inst/07-floating-point/{fofma_rrrr_rf,fodiv_orrr_rf}.S`、`tdd/data/inst-signature/{expected.tsv,inputs.sha256}`、`tdd/case-ledger.tsv`）与完成区「修改文件」逐项一致；无漏提/多提/越界。
- 数值核验：`fofma` 第 20 行 rf7 操作数=`0x3FEFFFFFFFFFFFFE`（=1−2^-52，第 2 乘数）、rf6 操作数=`0x3FF0000000000001`（=1+2^-52，第 1 乘数）、rf8 操作数=`0xBFF0000000000000`（=−1，加数）、期望 `0xB970000000000000`；独立 `Fraction` 精确计算 rf6×rf7+rf8 = −2^-104，binary64 位型 `B970000000000000`，与 `SimRISC-07 §2.5`（单次舍入）及 gem5 `b7_test`（rf3=`0x3FEFFFFFFFFFFFFE`、期望 `0xB970000000000000`）一致；`fodiv` 第 19 行注释 `+6.0 ÷ 4.0 = +1.5` 与第 20 行输入（rf6=+6.0、rf7=+4.0）/期望（+1.5）一致。
- 生成物幂等：`check_inst_sig.py --write` + `check_case_ledger.py --write` 重跑后 `git status -uall` 仍为同一 6 文件、`git diff --stat` 不变；`expected.tsv` 仅 fofma 点 4 一行变化（`0x3c9ffffffffffffe`→`0xb970000000000000`）。
- 门控抽核 rc=0：`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`check_inst_sig.py --data-only`；`check-knowledge-refs` rc=1 仅既有基线红 `.tao/knowledge/discussing.md:45` 悬空 `contract-uart.md`（非本任务变更集）。
- 提交号：`7f4205b1f9897af985c0b8b6e0564cca2b64f3c0`

### 第 1 轮 reviewer 验收

**重跑记录（全部由 reviewer 本人执行；长跑与注入均在任务 worktree 内、独立 phase 目录）**：
- 快检查：证据脚本三模式 `check.py text|data|changeset` rc=0（14/17/8 条断言 PASS，changeset n=6）；`make inst-signature-data` + `check_case_ledger.py --write` 重生成后三生成物 md5 不变 ⇒ 幂等；`sha256sum -c inputs.sha256` rc=0（287 OK / 0 非 OK）；`make check-vectors`、`make check-case-ledger` rc=0。
- 门控：`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`check_inst_sig.py --data-only` 全 rc=0；`check-knowledge-refs` 当前树与 BASE 抽出树输出 `cmp rc=0`、`diff rc=0`（两侧同为 rc=1，唯一红 = `discussing.md:45` 悬空 `contract-uart.md`）；`make check` rc=2，失败尾行 `make[1]: *** … check-knowledge-refs`，与基线同因、逐行相同。
- 一键证据脚本：运行期证据目录内的 `run.sh` 默认段 `PASS=25 FAIL=0` rc=0、注入段 `PASS=17 FAIL=0` rc=0；在主工作树执行被拒绝 rc=2（脚本以 cwd 推仓库根并与主工作树首项比较）。
- 长跑：`make check-inst-asm` rc=0（275/275 镜像、链例+故障链 654 例）；`fofma_rrrr_rf`（检查点 34）与 `fodiv_orrr_rf`（检查点 21）在 chipyard/qemu/gem5 三平台 `ok=true`、rc 全 0、字节数三平台一致。
- 独立注入（reviewer 自选的第 3 路，非 engineer 的两路）：把 `expected.tsv` 的 fofma 点 4 期望回退旧值 ⇒ 重跑同一 `run.sh` rc=1、`PASS=23 FAIL=2`，FAIL 点名 `expected.tsv fofma point 4`；`cp`+md5 还原（`9986838c…` 与注入前一致）后重跑 rc=0、`PASS=25 FAIL=0` 回绿。
- 快照对账：写入本记录前 `git status --porcelain -uall` 为空；写入后仅本任务书为已修改（reviewer 本次唯一写入），变更集（未提交 ∪ `$BASE..HEAD`）仍为同一 6 文件；5 个内容文件 md5 与验收前逐项相同（`48594b88…`/`9986838c…`/`a9e79201…`/`9a083e1a…`/`92782bf5…`），`HEAD=7f4205b1f9897af985c0b8b6e0564cca2b64f3c0` 未变，证据脚本 md5 未变；本次 reviewer 未 commit、未改权限配置。

**约束核验**：变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=58c36664caf8724b569a6db6e3956d2d67985f24`）仅 6 文件、与完成区「修改文件」逐项一致；`fofma` 第 20 行 b=`0x3FEFFFFFFFFFFFFE`、期望 `0xB970000000000000` 经独立 `Fraction` 精确复算 = `-2^-104`，与 `SimRISC-07` 单次舍入口径及 gem5 `b7_test`（rf3=`0x3FEFFFFFFFFFFFFE`、期望 `0xB970000000000000`）一致；`fodiv` 仅第 19 行注释改 `+6.0 ÷ 4.0 = +1.5`，其余行与 BASE 无 diff；两 `.S` 文件仅目标行变更；注入段与自选注入均用独立 phase 目录、`cp`+md5 还原；无越界改动。

**Findings（文档级，不阻断，交 architect 收尾）**：① 上节 architect 段 `提交号：<TBD>` 非 `git rev-parse HEAD` 实值，收尾时补 `7f4205b1f9897af985c0b8b6e0564cca2b64f3c0`；② 任务书写「rf7 的 b 值」与该文件头注释编码口径 `b=rf6 / c=rf7` 错位一档，属措辞。

**判决：Accepted**（验收命令全量本人重跑、长跑证据输入绑定+抽样+注入齐备、硬约束无违反；architect 终审）。


### 第 1 轮 architect 交叉复核（/complete 步骤 2.5）

**复核范围**：reviewer 第 1 轮 Accepted 判决（6 文件范围、数值与真源/gem5 b7_test 一致、生成物幂等、check-inst-asm 275/275、三平台、注入还原、基线归因）。

**独立抽核（关键命令，非全量重跑）**：
- HEAD=`7f4205b1f9897af985c0b8b6e0564cca2b64f3c0`、BASE=`58c36664caf8724b569a6db6e3956d2d67985f24`（=`git merge-base HEAD master`）；`git show HEAD --stat` = 6 文件（本任务书、2 `.S`、3 生成物）与完成区「修改文件」逐项一致。
- 数值独立复算（`Fraction` + `struct.pack`）：a=1+2^-52、b=1-2^-52、c=-1 ⇒ 精确 = -2^-104，binary64 位型 `0xb970000000000000`。
- gem5 真源：`b7_test.cc.patch` `fofma single rounding` rf[2]=`0x3FF0000000000001`（1+2^-52）、rf[3]=`0x3FEFFFFFFFFFFFFE`（1-2^-52）、rf[4]=`0xBFF0000000000000`（-1）、期望 `0xB970000000000000`，与向量 rf6/rf7/rf8 一致。
- 生成物：`expected.tsv` 点 4 = `0xb970000000000000`，旧值 `0x3C9FFFFFFFFFFFFE` 全仓 grep 不存在；`case-ledger.tsv` 点 4、`inputs.sha256` 两 `.S` 行变更与目标一致。
- 5 内容文件 md5 前缀与 reviewer 快照逐项一致（92782bf5/9a083e1a/9986838c/a9e79201/48594b88）⇒ reviewer 验收后内容文件无再改动。
- 门控抽核 rc=0：`check-manifests-guard`（PASS，清单 10/受检目录 10）、`check_task_number_refs.py --check`（0 hits）。

**finding 处置**：① 「第 1 轮 architect 提交与文件集审核」末行 `提交号：<TBD>` 补 `7f4205b1f9897af985c0b8b6e0564cca2b64f3c0`；② 「rf7 的 b 值/b 操作数/第 20 行 b 值/a,b,c 数学符号」统一改为「rf7/rf6/rf8 操作数（第 2/第 1 乘数/加数）」口径，与文件头编码口径 `b=rf6 / c=rf7 / d=rf8` 对齐；reviewer 段主体按约定未动。

**文件集对账**：本次变更仅本任务书 1 文件（reviewer 验收段 + 交叉复核段 + 上述 finding 处置），无漏提/多提/越界。

**档位**：正常提交（reviewer 判决 Accepted，验收完成）。
**提交号**：`54e8cd42a80268f804d60c5dd44cbc2a4edd4e34`（本次交叉复核留痕提交，`git rev-parse HEAD` 原值）。
