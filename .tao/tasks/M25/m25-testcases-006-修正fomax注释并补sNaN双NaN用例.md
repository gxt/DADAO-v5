# m25-testcases-006: 修正 fomax 注释并补 fomax/fomin sNaN+sNaN 用例

**模块**：testcases
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（两个向量文件与签名生成物）
**预估**：20–40 min
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-25 复核 `fomax`/`fomin`/`fomul`/`foqcmp` 测试向量时指出两项问题：

1. `tdd/inst/07-floating-point/fomax_orrr_rf.S` 第 39 行注释 `max(qNaN, sNaN) = canonical qNaN + NV` 左右源写反：第 40 行实际操作数为 `rf6=0x7FF0000000000001`（sNaN）、`rf7=0x7FF8000000000000`（qNaN），应为 `max(sNaN, qNaN) = canonical qNaN + NV`。
2. `fomax_orrr_rf.S` 与 `fomin_orrr_rf.S` 缺少 `sNaN + sNaN`（双源均为 signaling NaN）测试；`SimRISC-07 §2.4`（双 NaN 定义）与 `contract-fp §19`：双 NaN 任意 qNaN/sNaN 组合返回 canonical quiet NaN（fo `0x7FF8000000000000`），任一输入为 sNaN ⇒ 置 NV（`0x01`）；现有双 NaN 用例仅覆盖 `qNaN + qNaN`（点 12）与 `qNaN/sNaN` 混合（点 13），缺 `sNaN + sNaN`。

## 目标 / 范围

1. `fomax_orrr_rf.S` 第 39 行注释改为 `max(sNaN, qNaN) = canonical qNaN + NV`；第 40 行用例不动。
2. `fomax_orrr_rf.S` 与 `fomin_orrr_rf.S` 各补 1 条 `sNaN + sNaN` 双 NaN 用例：两源均取 sNaN（如 `0x7FF0000000000001`、`0x7FF0000000000002`），期望 `0x7FF8000000000000`（canonical qNaN）+ `0x01`（NV）；点号放在收窄补点之后、legality 之前，全文件点号重排为连续唯一（现有点 1..22 + 新增 23 + legality 顺延 24）；使用 `TEST_FP3`，注释写明双 NaN 任意 sNaN 组合规则并引 `SimRISC-07 §2.4`/`contract-fp`。
3. 重生成入库数据（禁手改）：`make inst-signature-data`（更新 `tdd/data/inst-signature/{expected.tsv,inputs.sha256}`；两文件各新增一个结果槽，`expected.tsv` 应出现新点 23 的期望与点号顺延）、`python3 tdd/tools/check_case_ledger.py --write`（更新 `tdd/case-ledger.tsv`）。
4. 不改 `fomul_orrr_rf.S`/`foqcmp_orrr_rf.S` 及其它文件、宏、`tdd/inst.yaml`、`inventory.md`、spec/contracts/RTL。

## 验收标准

1. `fomax_orrr_rf.S` 第 39 行含 `max(sNaN, qNaN)` 且不含 `max(qNaN, sNaN)`；两份文件各含 1 条 sNaN+sNaN 用例（期望 `0x7FF8000000000000`、flags `0x01`），点号 `1..24` 连续唯一；其余行除点号顺延外无改动；`fomul`/`foqcmp` 文件与 BASE 无 diff。
2. 生成物按 `make inst-signature-data` / `check_case_ledger.py --write` 重生成并幂等；`python3 tdd/tools/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK；`make check-vectors` rc=0；`make check-case-ledger` rc=0。
3. `make check-inst-asm` rc=0（275/275 镜像）；受影响 `fomax_orrr_rf`/`fomin_orrr_rf` 两镜像在 `qemu`、`gem5`、`chipyard` 三平台实跑 PASS（`tdd/ee-tiny/run_inst_tiny.py --vectors tdd/inst/07-floating-point --id <id> --platforms chipyard,qemu,gem5`；如某平台暴露实现缺陷，如实记录不得伪报 PASS）。
4. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原）：① 回退 `fomax` 第 39 行旧注释 ⇒ 文本断言 FAIL 并点名；② 将 fomin 新增点 23 的 flags 改为 `0x00`（或期望改错）⇒ 文本/数据断言 FAIL 并点名点 23；还原后回绿且 md5 一致；`git diff --name-only` 非空确认。
5. 一键证据脚本落运行期证据目录内的 `run.sh`：默认段与注入段 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=$(git merge-base HEAD master)`）仅含声明文件。
6. 门控 rc=0：`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs`（基线红 `discussing.md` 悬空 `contract-uart.md` 按逐行 diff 归因，勿写死行号）、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有红逐行归因）。完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；不 commit/push。

## 约束

- 允许改：`tdd/inst/07-floating-point/{fomax_orrr_rf,fomin_orrr_rf}.S`、`tdd/data/inst-signature/{expected.tsv,inputs.sha256}`、`tdd/case-ledger.tsv`、本任务书；不改其它文件。
- 不 commit/push；注入还原禁 `git checkout/restore/stash`；临时目录与日志命名按 `AGENTS.md` §8；注释按 `AGENTS.md` §9。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**新发现/坑**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
