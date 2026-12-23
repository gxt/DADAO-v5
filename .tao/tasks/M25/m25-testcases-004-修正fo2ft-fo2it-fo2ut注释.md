# m25-testcases-004: 修正 fo2ft/fo2it/fo2ut 边界注释

**模块**：testcases
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（三个向量文件与签名生成物）
**预估**：15–30 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-23 复核浮点转换测试向量时指出 3 处注释错误：

1. `tdd/inst/07-floating-point/fo2ft_orri_rf.S` 第 47 行「1.5×2^-149（= 3×2^-150）RNE → 2^-149」有误：RNE 到偶数的结果编码为 `0x00000002` = 2×2^-149 = **2^-148**，注释应为 `2^-148`（第 49 行「2^-149 恰为最小次正规」保持正确）。
2. `tdd/inst/07-floating-point/fo2it_orri_rf.S` 第 33 行「越界（> 目标最大值）→ 饱和 max + NV，不置 NX」有误，应改为只置 NX；该文件第 37 行「越界（< 目标最小值）→ 饱和 min + NV」同理。原因：两例输入分别为 `2147483647.0000002`（`0x41DFFFFFFFC00001`）与 `-2147483648.0000005`（`0xC1E0000000000001`），按 RNE 舍入后结果仍为目标范围内的 max/min（`0x7FFFFFFF` / `0xFFFFFFFF80000000`），属 inexact 而非越界，期望标志 `0x10`（仅 NX，不置 NV）。
3. `tdd/inst/07-floating-point/fo2ut_orri_rf.S` 第 33 行同上：输入 `4294967295.0000005`（`0x41EFFFFFFFE00001`）RNE 舍入到 max（`0x00000000FFFFFFFF`），期望标志 `0x10`（仅 NX，不置 NV）。

真源：`sdd/spec/SimRISC-07-浮点运算.md` §1.3 / `sdd/contracts/contract-fp.md` §2/§3（浮点→整数：越界/NaN/Inf ⇒ NV + 饱和且不置 NX；有限值 inexact ⇒ 置 NX；按目标格式 RNE 舍入回范围内时为 inexact）。同册其余 `fo2io`/`fo2uo`/`ft2*` 的「越界」例输入为真正越界值（如 2^63 或 2^31），其 NV 注释正确，不在本任务范围。

## 目标 / 范围

1. 只改上述 3 个 `.S` 的第 2 行以外目标注释行（注释之外**不改**期望值、输入值、编码、标志、检查点）：
   - `fo2ft_orri_rf.S` 第 47 行：结果改为 `2^-148`，保留「1.5×2^-149（= 3×2^-150）」输入与 UF|NX 说明；
   - `fo2it_orri_rf.S` 第 33 行与第 37 行：改为「强制舍入后仍落入目标范围（inexact）⇒ 饱和/结果为 max(max)/min + **仅 NX**（不置 NV）」的准确表述，不再写 NV/越界；可参考「略超目标最大值（RNE 舍入到 max）⇒ max + 仅 NX（不置 NV）」与「略低于目标最小值（RNE 舍入到 min）⇒ min + 仅 NX（不置 NV）」；
   - `fo2ut_orri_rf.S` 第 33 行：改为「略超目标最大值（RNE 舍入到 max）⇒ max + 仅 NX（不置 NV）」类准确表述。
2. 重生成入库数据（禁手改）：`make inst-signature-data`（更新 `tdd/data/inst-signature/{expected.tsv,inputs.sha256}`；仅注释变化时 `expected.tsv` 应无变化，如实记录）；`python3 tdd/tools/check_case_ledger.py --write`（如变化则更新）。
3. 不改宏、`tdd/inst.yaml`、`inventory.md`、其它 `.S`、spec/contracts/RTL。

## 验收标准

1. 三文件仅目标注释行与 BASE 有 diff；`fo2ft` 第 47 行含 `2^-148` 且不含 `RNE → 2^-149`；`fo2it` 第 33/37 行与 `fo2ut` 第 33 行不再写「越界」或「NV」，明确为「仅 NX/不置 NV」且与期望标志 `0x10` 一致；输入/期望/编码/检查点全未变。
2. 生成物按 `make inst-signature-data` / `check_case_ledger.py --write` 重生成并幂等；`python3 tdd/tools/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK；`make check-vectors` rc=0；`make check-case-ledger` rc=0。
3. `make check-inst-asm` rc=0（275/275 镜像）；受影响 `fo2ft_orri_rf`/`fo2it_orri_rf`/`fo2ut_orri_rf` 三镜像在 `qemu`、`gem5`、`chipyard` 三平台实跑 PASS（`tdd/ee-tiny/run_inst_tiny.py --vectors tdd/inst/07-floating-point --id <id> --platforms chipyard,qemu,gem5`；平台不可用如实记录）。
4. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原）：回退一处注释为旧错误措辞（如 fo2ft 第 47 行或 fo2it 第 33 行）⇒ 文本断言 FAIL 并点名该行/文件，还原后回绿且 md5 一致；`git diff --name-only` 非空确认。
5. 一键证据脚本落运行期证据目录内的 `run.sh`：默认段与注入段 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=$(git merge-base HEAD master)`）仅含声明文件。
6. 门控 rc=0：`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs`（基线红 `discussing.md` 悬空 `contract-uart.md` 按逐行 diff 归因）、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有红逐行归因）。完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；不 commit/push。

## 约束

- 允许改：`tdd/inst/07-floating-point/{fo2ft_orri_rf,fo2it_orri_rf,fo2ut_orri_rf}.S`（仅目标注释行）、`tdd/data/inst-signature/{expected.tsv,inputs.sha256}`（若生成变化）、`tdd/case-ledger.tsv`（若生成变化）、本任务书；不改其它文件。
- 不 commit/push；注入还原禁 `git checkout/restore/stash`；临时目录与日志命名按 `AGENTS.md` §8；注释按 `AGENTS.md` §9。

## 完成区

**测试结果**：通过 25/25（默认段）+ 7/7（注入段）；主工作树执行拒绝 rc=2；失败原因：无（`make check` 既有红见验收结果）。
**修改文件**：`tdd/inst/07-floating-point/fo2ft_orri_rf.S`（仅第 47 行）、`tdd/inst/07-floating-point/fo2it_orri_rf.S`（仅第 33/37 行）、`tdd/inst/07-floating-point/fo2ut_orri_rf.S`（仅第 33 行）、`tdd/data/inst-signature/inputs.sha256`、本任务书；`expected.tsv` 与 `tdd/case-ledger.tsv` 重生成后无变化。
**验收结果**：文本断言三文件仅目标行与 BASE 有 diff；`fo2ft` 第 47 行含 `RNE → 2^-148` 且保留 `1.5×2^-149（= 3×2^-150）`/`UF|NX`，无 `RNE → 2^-149`；`fo2it` 第 33/37 行与 `fo2ut` 第 33 行为「略超/略低于目标边界（RNE 舍入到 max/min）⇒ max/min + 仅 NX（不置 NV）」，无「越界」或「+ NV」，与期望标志 `0x10` 一致（真源 `sdd/spec/SimRISC-07-浮点运算.md` §1.3、`sdd/contracts/contract-fp.md` §2/§3）；输入/期望/编码/检查点未变。`make inst-signature-data` rc=0（275 镜像/4809 槽）与 `check_case_ledger.py --write` rc=0 且重跑 md5 幂等，`expected.tsv`/`case-ledger.tsv` 无变化；`check_inst_sig.py --data-only` rc=0，`sha256sum -c inputs.sha256` 287/287 OK，`make check-vectors`/`make check-case-ledger` rc=0。门控 `check-inst-headers`/`check-inst-macro-scope`/`check-tests-index`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check` 均 rc=0；`check-knowledge-refs` 与 BASE 逐行 diff rc=0（base_rc=cur_rc=1，基线红实际为 `discussing.md:45` 悬空 `contract-uart.md`，不影响逐行 diff 归因）。`make check-inst-asm` rc=0（275/275 镜像，275 id，链例+故障链 654 例）；三镜像三平台实跑 rc=0：`fo2ft_orri_rf` 30 检查点/240 B、`fo2it_orri_rf` 24/192 B、`fo2ut_orri_rf` 25/200 B（chipyard/qemu/gem5 各 rc=0）。注入回退旧措辞（`fo2ft` 第 47 行、`fo2it` 第 33 行）⇒ 文本断言 rc=1（7 项 FAIL）并点名 `fo2ft_orri_rf.S:47`、`fo2it_orri_rf.S:33`，`cp`+md5 还原后 md5 一致且回绿；`git diff --name-only` 非空。运行期证据目录内的 `run.sh` 默认段/注入段 rc=0、主工作树拒绝 rc=2、变更集（未提交 ∪ `$BASE..HEAD`）仅声明文件。`make check` rc=2，唯一红 `check-knowledge-refs`（基线红逐行 diff rc=0）；`make -k check` 另红 `check-musl-freshness`（2 项 FAIL 行与 master 基线逐行 diff rc=0）。
**新发现/坑**：仅改 `.S` 注释仍会改变 `inputs.sha256` 中对应文件 sha，须重生成；`expected.tsv`/`case-ledger.tsv` 不变。`check-knowledge-refs` 基线红 `discussing.md` 悬空 `contract-uart.md` 实测行号为 `:45`（BASE 与当前一致），归因用逐行 diff 而非写死行号。`make -k check` 的 `check-musl-freshness` 既有红与 master 基线 FAIL 行逐行一致，属预存非本任务引入。
**遗留问题**：无（未修 finding 0；本任务临时目录收尾已清理）。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行核对三个 `.S`：`fo2ft` 仅第 47 行结果 `2^-148`（`0x00000002` = 2×2^-149 = 2^-148），第 49 行「2^-149 恰为最小次正规」保留；`fo2it` 第 33/37 行与 `fo2ut` 第 33 行改为「略超/略低于目标边界（RNE 舍入到 max/min）⇒ max/min + 仅 NX（不置 NV）」，与真源 `sdd/spec/SimRISC-07-浮点运算.md` §1.3 及 `sdd/contracts/contract-fp.md` §3（有限值 inexact ⇒ NX；NaN/Inf/真正超界 ⇒ NV+饱和且不置 NX）一致，期望标志 `0x10` 未改。
- 核对范围：三文件仅目标注释行与 BASE 有 diff，用例/输入/期望/编码/检查点未动；`expected.tsv`/`case-ledger.tsv` 不变，`inputs.sha256` 仅该三文件三行哈希变化；无新增任务号/日期/辩解型注释。
- 核对生成物：`make inst-signature-data` 与 `check_case_ledger.py --write` 重跑 md5 幂等；`check_inst_sig.py --data-only`、`sha256sum -c inputs.sha256`（287/287）、`make check-vectors`、`make check-case-ledger` 均 rc=0。
- 核对证据脚本：主工作树拒绝 rc=2 先于写盘；默认段/注入段 phase 目录独立；注入用 `cp` 备份 + md5 还原，回退旧措辞有可达 FAIL 并点名行号；变更集取未提交 ∪ `$BASE..HEAD` 且仅声明文件；日志 basename 规范；无运行期/宿主路径写入任务书。
- 核对门控：受影响门控均 rc=0；`check-knowledge-refs` 基线红按逐行 diff 归因；`make check`/`make -k check` 既有红与 master 基线逐行一致。
- 自审判决：无未修 finding，可标待验收。

### 第 1 轮 architect 提交与文件集审核

- 档位：WIP（任务 `待验收`，reviewer 尚未验收）。
- 文件集对账：`git status --short` 5 文件（本任务书、`tdd/data/inst-signature/inputs.sha256`、`tdd/inst/07-floating-point/{fo2ft,fo2it,fo2ut}_orri_rf.S`）与完成区「修改文件」逐项一致；`expected.tsv`/`case-ledger.tsv` 确认无变化；无漏提/多提/越界。
- 注释语义核验：三 `.S` 仅目标注释行与 BASE 有 diff（输入/期望/编码/标志/检查点未变）；`fo2ft` 第 47 行 `RNE → 2^-149`→`2^-148`（`0x00000002` = 2×2^-149，RNE 到偶）；`fo2it` 第 33/37 行、`fo2ut` 第 33 行「越界→饱和+NV」→「RNE 舍回范围内 ⇒ 仅 NX（不置 NV）」；与 `SimRISC-07 §1.3`（有限值 inexact ⇒ NX；NaN/Inf/超范围 ⇒ NV+饱和且不置 NX）及 `contract-fp §3` 一致，期望标志 `0x10` 相符。
- 生成物幂等：`make inst-signature-data` 重生成后 `inputs.sha256`/`expected.tsv` md5 不变；三文件新哈希与 `inputs.sha256` 记录一致。
- 门控抽核 rc=0：`check-manifests-guard`/`check-inst-headers`/`check-inst-macro-scope`/`check-tests-index`/`check-task-number-refs`/`check-milestone-residue`/`check-case-ledger`/`check-vectors`/`check_inst_sig --data-only`。
- 提交号：`07f44eeb9`

### 第 1 轮 reviewer 验收

- 判决：**Accepted**。以下均为本人实测（命令 + 真实输出/退出码），不采信完成区转述。
- 快检查（仓库根重跑）：证据脚本三模式 `text`/`data`/`changeset` rc=0（20/4/3 项 PASS；变更集 n=5 与完成区「修改文件」逐项一致）；`make inst-signature-data` rc=0（275 镜像/4809 槽）、`check_case_ledger.py --write` rc=0，重跑后 `expected.tsv`/`inputs.sha256`/`case-ledger.tsv` md5 三份不变（幂等）、`git status --porcelain -uall` 空；`check_inst_sig.py --data-only` rc=0；`sha256sum -c` rc=0（287 OK / 0 非 OK）；`make check-vectors` rc=0（156/156）；`make check-case-ledger` rc=0（现场 6029 条）。
- 门控 rc=0：`check-inst-headers`（275 文件/1071 行）、`check-inst-macro-scope`、`check-tests-index`（521 条）、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`（0 hits）、`check_milestone_residue.py --check`（0 hits）。
- `check-knowledge-refs`：base_rc=1、cur_rc=1、逐行 `diff` rc=0，唯一红 `discussing.md:45` 悬空 `contract-uart.md` ⇒ 基线红、非本任务引入。`make check` rc=2 且唯一红即该项（与完成区一致）；`make -k check` rc=2 另红 `check-musl-freshness`（2 项 FAIL），在主工作树（= BASE）跑同脚本 base rc=1、与当前输出 `diff` rc=0 ⇒ 同为基线红，该脚本不读本任务变更集文件。
- 长跑证据按分档核（不重跑全量）：输入绑定=变更集与生成物对账通过、BootROM guard md5 一致；抽样=仓库根执行运行期证据目录内的 `run.sh` 默认段 rc=0（25 PASS / 0 FAIL），其内 `make check-inst-asm` rc=0（275/275 镜像、275 id、链例+故障链 654 例，`[PASS]` 计数 275），三镜像三平台 `fo2ft` 30 检查点/240 B、`fo2it` 24/192 B、`fo2ut` 25/200 B、chipyard/qemu/gem5 rc 全 0 —— 与完成区数字逐项相符。
- 证据脚本审核：每条断言走 `expect_rc`/`expect_nonzero` 双向、有可达 FAIL；注入段用独立 phase 目录（默认段与注入段不复用）；注入 `cp` 备份 + md5 还原。脚本自带注入段 rc=0（7 PASS / 0 FAIL）：回退旧措辞 ⇒ 文本断言 rc=1（7 项 FAIL）并点名 `fo2ft_orri_rf.S:47`、`fo2it_orri_rf.S:33`，还原后 md5 一致且回绿 rc=0。
- 主工作树执行拒绝：`run.sh` rc=2（`refusing to run in the main worktree`），拒绝先于任何写盘。
- 我方独立注入（自选 `fo2ut_orri_rf.S:33`，脚本注入段未覆盖该行）：`cp` 备份记 md5 `961ec027d73a22e620866af982ea6ea1` → 回退为旧「越界…+ NV」→ 文本断言 rc=1（4 项 FAIL 点名 `fo2ut_orri_rf.S:33`）→ `cp` 还原 md5 相等 → 回绿 rc=0、`git status --porcelain -uall` 空、无备份残留。
- 注释语义：三 `.S` 与 BASE 仅第 47 / 33+37 / 33 行有 diff（输入、期望标志 `0x10`/`0x18`、编码、检查点全未变）；`fo2ft:47` 为 `RNE → 2^-148`（`0x00000002` = 2×2^-149）且保留输入与 `UF|NX`；`fo2it` 33/37、`fo2ut` 33 为「略超/略低于边界（RNE 舍入到 max/min）⇒ max/min + 仅 NX（不置 NV）」，与 `SimRISC-07 §1.3`、`contract-fp §3`（有限值 inexact ⇒ NX；NV 仅 NaN/Inf/舍入后越界）一致，且与期望标志 `0x10` 相符。
- 提交号对账：`07f44eeb9dd107fde6393ae7ded08c2aee5ff620`、HEAD `5e89ffa87ade06d2c7751449589151aa20f3bf4b` 均为 `commit`，与任务书引用一致。
- 快照对账：验收前后 `git status --porcelain -uall` 均为空；变更集 = 未提交 ∪ `BASE..HEAD`（`e5cf5cddc1c76e593fdc0325ad2463ad6cb23c39`）= 5 文件，与完成区声明逐项一致；无任务私有目录残留；日志 basename 全为 `<任务号>-<用途>` 形。
- finding（文档级，不阻断，请 architect 收尾改）：完成区写「任务书所写 `discussing.md:15`」，但任务书（含 BASE 版）并无该文本，基线红实为 `:45`；归因本身用逐行 diff、不受影响。
- 约束核验：允许改的 5 个文件即全部变更集、无越界改动；未改宏/`inst.yaml`/`inventory.md`/其它 `.S`/spec/contracts/RTL；注入还原未用 `checkout/restore/stash`；完成区 5 行 ≤30 行、无运行期/宿主路径；`**状态**` 已改 `待验收`；本轮不 commit/push。

### 交叉复核（architect，/complete 步骤 2.5）

- 判决：reviewer 第 1 轮 **Accepted** 复核无误、同意合入；1 条文档级 finding 已纠正。以下为本人实测。
- 变更集核验：`git diff --name-only master..m25-testcases-004` = 5 文件（本任务书、`tdd/data/inst-signature/inputs.sha256`、`fo2ft/fo2it/fo2ut_orri_rf.S`），与完成区「修改文件」逐项一致；`expected.tsv`/`case-ledger.tsv` 不在变更集（无变化）；无漏提/多提/越界。
- 注释语义核验：三 `.S` 与 master 仅第 47 / 33+37 / 33 行 diff，输入/期望标志 `0x10`/`0x18`/编码/检查点全未变；`fo2ft:47` `RNE → 2^-149`→`2^-148`（`0x00000002` = 2×2^-149，RNE 到偶）；`fo2it` 33/37、`fo2ut` 33 「越界→饱和+NV」→「略超/略低于边界（RNE 舍入到 max/min）⇒ 仅 NX（不置 NV）」，与 `SimRISC-07 §1.3`（有限值 inexact ⇒ NX；NaN/Inf/超出整型范围 ⇒ NV 不置 NX）及 `contract-fp §3` 一致。
- 生成物幂等核验：`git show m25-testcases-004:<三 .S>` sha256 与分支 `inputs.sha256` 三行逐一相等（fo2ft `54c3b3ac…`、fo2it `0c913d29…`、fo2ut `ad404ae3…`）。
- 基线归因复核：直跑 `check_knowledge_refs.py` 悬空 1 = `.tao/knowledge/discussing.md:45 contract-uart.md`（非 `:15`）；`discussing.md` 不在变更集 ⇒ 基线红、非本任务引入。
- finding 处置：完成区「任务书所写 `discussing.md:15`」两处（验收结果、新发现/坑）已最小纠正为「`discussing.md:45` 悬空 `contract-uart.md`」（任务书 §6 本未写行号），结论主体不变；未改 reviewer 记录。
- 长跑证据按分档不重跑（reviewer 已抽样 + 输入绑定，关键输入 diff 范围 / sha256 / 基线红行号均复现一致）。
- 档位：正常提交（reviewer 已 Accepted）。提交号：`eb4bd52781d45c139a3b36d331037caa6bcc77ad`。
