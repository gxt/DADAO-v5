# m25-testcases-004: 修正 fo2ft/fo2it/fo2ut 边界注释

**模块**：testcases
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（三个向量文件与签名生成物）
**预估**：15–30 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**新发现/坑**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
