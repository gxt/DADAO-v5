# m25-testcases-001: 修复 br.nz/br.z 语义注记并补 br.p INT64_MIN 边界

**模块**：testcases
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（同改 `tdd/inst/06-control-flow/` 与签名/台账生成物）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-21 复核 `br.*` 测试向量时指出两项问题：

1. `tdd/inst/06-control-flow/br.nz_riii_rd.S`、`br.nz_riii_rb.S`、`br.z_riii_rd.S`、`br.z_riii_rb.S` 第 2 行均混入错误注记「条件按**整 64 位有符号**判（不是 32 位符号扩展后的值）」。`br.nz`/`br.z` 是判零指令，不是有符号比较：按 `sdd/spec/SimRISC-06-控制流.md` §1 与其 IDL 块，判据分别是 `rd[rdHA] != 64'd0`（`br.nz_riii_rd`）、`rd[rdHA] == 64'd0`（`br.z_riii_rd`）、`rb[rbHA] != 64'd0`（`br.nz_riii_rb`）、`rb[rbHA] == 64'd0`（`br.z_riii_rb`），即按整 64 位判零/非零。
2. `tdd/inst/06-control-flow/br.p_riii_rd.S` 缺少 `INT64_MIN`（`0x8000000000000000`）边界测试。按 `sdd/spec/SimRISC-06-控制流.md` §1 与 IDL 块 `br.p_riii_rd`：条件 = 第 63 位为 0 且低 63 位不全为 0；`INT64_MIN` 第 63 位为 1 ⇒ 不成立。

对照：同文件族 `br.n_riii_rd.S`/`br.nn_riii_rd.S`/`br.np_riii_rd.S` 已有 `INT64_MIN` 语义用例；`br.p_riii_rd.S` 现有 semantic 仅覆盖 `1`、`INT64_MAX`、`0`、`-1`、`0x00000000FFFFFFFF`。

## 目标 / 范围

只改以下 5 个 `.S` 与生成物，不改宏、`tdd/inst.yaml`、`inventory.md`、spec/contracts、其它册：

1. 上述 4 个 `br.nz`/`br.z` 文件第 2 行：删除错误注记「条件按**整 64 位有符号**判（不是 32 位符号扩展后的值）」及其造成语病的前后拼接；语义判据写成与 SimRISC-06 IDL 一致的形式（`rd[rdHA] != 64'd0` / `== 64'd0`；`-rb` 版 `rb[rbHA] != 64'd0` / `== 64'd0`；整 64 位判零/非零）；保留原有 `rd0` 恒假/恒真、`rb0` 读出当前 IP 等正确说明。仅改第 2 行注释，不改用例/编码/点号。
   - 注意：`br.n_riii_rd.S`/`br.nn_riii_rd.S`/`br.p_riii_rd.S`/`br.np_riii_rd.S` 第 2 行的「整 64 位有符号」是有符号比较的正确描述，**不得改动**。
2. `br.p_riii_rd.S`：semantic 段补 1 条 `INT64_MIN` 边界用例 `TEST_BR1 <pt>, br.p, rd5, 0x8000000000000000, 0`（注释 `INT64_MIN ⇒ 不成立`）；点号重排为全文件连续唯一 1..15（原 8..14 顺延，overlap/rd0/boundary/fault 点号与对应标签同步顺延；`.text` 布局与落点期望不变）。
3. 重生成入库数据（禁手改）：
   - `make inst-signature-data`（更新 `tdd/data/inst-signature/{expected.tsv,inputs.sha256}`）
   - `python3 tdd/tools/check_case_ledger.py --write`（必要时更新 `tdd/case-ledger.tsv`）
   期望值按 `sdd/spec/SimRISC-06` 独立推导（不从模拟器实测反推）。

## 验收标准

1. 5 个 `.S` 改动仅限上述范围：4 个 `br.nz`/`br.z` 第 2 行不再含「整 64 位有符号」错误注记且判据表达式与 SimRISC-06 IDL 一致；`br.p_riii_rd.S` 含 `INT64_MIN`（`0x8000000000000000` ⇒ 不成立）用例、点号 1..15 连续唯一；其余 4 个有符号 `br.*` 文件未被改动；无任务号/运行期路径/辩解型注释（遵循 `AGENTS.md` §9）。
2. 生成物按 `make inst-signature-data` / `check_case_ledger.py --write` 重生成并验证幂等；`python3 tdd/tools/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK；`make validate-vectors` rc=0；`make check-case-ledger` rc=0。
3. `make check-inst-asm` rc=0（全部 275/275 镜像 PASS；记录受影响 5 镜像的检查点数/字节数）。
4. 受影响 5 镜像在 `qemu`、`gem5`、`chipyard` 三平台实跑 PASS（`tdd/ee-tiny/run_inst_tiny.py --vectors tdd/inst/06-control-flow --id <受影响 id> --platforms chipyard,qemu,gem5`；若某平台环境不可用，保留现场并如实记录原因与替代证据，不得伪报 PASS）。
5. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原、`git diff --name-only` 非空确认）：
   - `br.p` 新增 `INT64_MIN` 用例初值改为成立侧（或期望改错）⇒ 对应镜像失败并点名该检查点；
   - 至少一个 `br.nz`/`br.z` 第 2 行回退错误注记 ⇒ 文本断言 FAIL；
   - 还原后回绿，md5 对账一致。
6. 一键证据脚本落运行期证据目录内的 `run.sh`：默认段与注入段均 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=$(git merge-base HEAD master)`）仅含本任务声明文件。
7. 门控 rc=0：`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红按逐行 diff 归因，非本任务引入须写明）。完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入本任务书。

## 约束

- 允许改：上述 5 个 `.S`、`tdd/data/inst-signature/{expected.tsv,inputs.sha256}`、`tdd/case-ledger.tsv`（若现场派生变化）、本任务书；不改宏/其它册/`tdd/inst.yaml`/`inventory.md`/`sdd/spec`/`sdd/contracts`/sdd 代码。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8；注入还原禁 `git checkout/restore/stash`；日志命名按 `AGENTS.md` §8。
- 若 `br.p` 新增用例导致 `.text` 布局/落点冲突，先按 `tests_inst_tiny.lds` 断言定位并调整，不放松断言。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**新发现/坑**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
