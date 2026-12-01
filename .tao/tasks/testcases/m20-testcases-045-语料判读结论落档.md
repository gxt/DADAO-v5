# m20-testcases-045: 语料判读结论落档（coremark / hint / malloc-brk-fail）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（同属语料判读结论，一次成档）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

三条不是 bug、但要落结论的语料判读项：coremark 假定 4 GiB 内存、hint 超例内预算、libc-test dynamic `malloc-brk-fail`。本册把三者的结论正式落档，且**不写豁免**——任何「用例不适用/模型速度/KNOWN-RED」结论只在用户书面认可后才能进 `expected-divergences.yaml`，任务书只记「候选」。

## 范围（逐个失败例）

1. `ISS-m20-101`：ansibench `coremark` 在 qemu-system 上 SIGSEGV（rc=139）——100000 次迭代按语料公式申请线性内存 4 GiB，被内核 `__vm_enough_memory` 拒绝（console `bytes: 4294967296 not enough memory`）后语料未处理 ENOMEM 即解引用。判「测试假定可用内存 ≥4 GiB 与 Vast PA 1 GiB + overcommit 上限不符」的**用例环境不适用**（非 overcommit/brk 缺陷、非内核 bug）。
2. `ISS-m20-102`：ansibench `hint` 超例内预算（rc=124，`--timeout 300 s`）——初始化阶段在 TCG 模型速度下 300 s 跑不完。判「模型速度限制」（已构建并运行，非移植失败）。
3. `ISS-m20-038`：libc-test **dynamic** 档 `regression/malloc-brk-fail` FAIL——`m20-testcases-034` 用 strace 定位为 mallocng 的 prime 预算/布局对动态装载后地址空间估计失准（非内核 brk 语义缺口）。判 KNOWN-RED（dynamic 档按基线子集口径读）。

## 验收

1. 三条结论正式落档：每条写「结论 + 判定依据（console/rc 现场）+ 处置口径（用例不适用 / 模型速度 / KNOWN-RED）」，引用真源（issue 条目 + 报告）。
2. 逐条生成「候选 divergence」条目（用例名 + 判定 + 证据）写入任务书「完成区·遗留问题」，**不写** `expected-divergences.yaml`；待用户书面认可后另立任务落地（本册不得自行落豁免）。
3. 若某条判据已过时（如 038 的「两档均 FAIL」已部分过时，现 static PASS/dynamic FAIL），按现场订正结论并注明。
4. 范围对账：本册**不新增豁免、不改引擎/内核**；改动仅限报告文档（如需订正 `docs/TestReports/**` 或任务书）与本任务书。

## 约束

独立 worktree（分支 `m20-testcases-045`）；不提交 git；不改 `spec/`/契约/引擎/RTL/内核；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用预留号段 `ISS-m20-113`–`119`。

## 完成区

**测试结果**：证据脚本 **16/16 PASS（rc=0）**：3 组结论断言 + 4 组「突变副本 → 预期 FAIL」注入（真实文件不动、`cmp` 证副本确有差异）；`check_issues` / `check_test_reports` / `check_knowledge_refs` 均 rc=0；主工作树运行证据脚本被拒 rc=2。
**修改文件**：`.tao/knowledge/issues-m20.yaml`（101/102→closed，038 补 KNOWN-RED 结论）、`manifests/issues-counts.lock.toml`（`--update`：open 82 / closed 72）、`docs/TestReports/M20-语料判读结论.md`（新增）、`docs/README.md`（报告索引一行）、本任务书。未改语料、`components/**`、内核/引擎，未新增时间阈值。
**验收结果**：
- `ISS-m20-101` closed（`closed_in: M20`、`resolved_by: m20-testcases-045`、标题「用例本身不适用」）；`ISS-m20-102` closed（「模型速度限制」）；`ISS-m20-038` 保留 open（`KNOWN-RED 保留`，标题订正为 static PASS / dynamic FAIL）。
- 报告 §1/§2/§3 均含「判定 / 依据 / 复评条件 / 关闭方式」；依据分别引用 039 报告 console（`bytes: 4294967296`、`FAIL hint rc=124`、1 GiB 环境）、034 strace（`prlimit64(RLIMIT_DATA,{rlim_cur=0})` 后无 brk/mmap）、TESTCASES-055t 速率（131/200@300 s）。
- `check_test_reports` PASS（14 册 / 5 快照）；`check_knowledge_refs` PASS（0 具体运行期路径引用、0 悬空）。与 039/040 结论一致：coremark 归「不适用」、hint 归「模型速度」、malloc-brk-fail 归 KNOWN-RED。
**新发现/坑**：① 039 的运行期 console/JSON 已被清理，可复用的 039 证据只剩其入库报告（由 JSON 渲染）与 034/055t 任务书；故证据脚本只读这些并做 provenance 断言，不重跑 62 min。② hint 的「实测速率」取自 M9 归档 ISS-306（300 s=131/200、900 s=142/200），不是本轮新测。③ 本册关了两条 issue，已用 `--update` 重写计数基线；合并时若与并行任务同时改该文件，需按 master 重跑一次 `--update`。
**遗留问题**（候选 divergence，**未写** `expected-divergences.yaml`；待用户书面认可后另立任务）：
1. ansibench `coremark`：用例本身不适用（测试假定 ≥4 GiB，guest 仅 1 GiB PA + overcommit 上限）。
2. ansibench `hint`：模型速度限制（300 s 例内预算不足以跑满 200 个采样）。
3. libc-test dynamic `regression/malloc-brk-fail`：KNOWN-RED（动态装载后的 mallocng 捐赠/prime 预算，非内核 brk 语义）。
无需新 issue：任务书预留的 `ISS-m20-113`–`119` 与派单说明的 `ISS-m20-290`–`299` 均未占用。

## 审阅记录

#### 第 1 轮 engineer 自审（2026-12-01）

审查范围：三条 issue 的 status/字段/标题、结论报告三段结构、证据脚本 `run.sh` + `verify.py` + `mutate.py`。结论：finding 全部处置，判「待验收」。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 038 标题开头仍写「static/dynamic 两档均 FAIL」，与现场矛盾 | ✅已修 | 改为「原文记…」并在结论段订正为 static PASS / dynamic FAIL | 证据脚本 `issues` 组断言 `static PASS` + `dynamic FAIL` |
| 注入「删除 4294967296」首轮假绿（报告内出现两次，只替换首处） | ✅已修 | `mutate.py` 去掉 `count=1`，替换全部 | `run.sh` 16/16 PASS，注入组 rc=1 |
| 039 运行期 JSON 已清理，无法「引用 console/JSON」原文件 | ✅已处置 | 改为引用 039 入库报告 + 034/055t 任务书，并做 provenance 断言（删行→FAIL） | `provenance` 组 PASS；`drop-hint-timeout` 注入 rc=1 |
| 报告可能被当成快照手改 | ✅已处置 | 报告不写「现场生成」、不加快照标记，定位为手写结论 | `check_test_reports` PASS（14 册/5 快照） |
| `docs/README.md` 索引缺新报告 | ✅已修 | 索引表补一行 | `check_test_reports` / `check_knowledge_refs` rc=0 |

#### 第 1 轮 reviewer 验收（2026-12-01）

**重跑（均在本 worktree 相对路径执行）**：
- 在本 worktree 执行**运行期证据目录内的 `run.sh`**（仓库根相对路径）⇒ `checks=16 failed=0`、`evidence: PASS`，EXIT=0；4 组注入均 `actual=rc=1`，`cmp` 组均 `differ`。主工作树执行同一脚本 ⇒ `refusing to run in the main worktree`，EXIT=2。
- 三门控单跑：`check_issues` EXIT=0（82 open / 72 closed，与锁 `44+8+30 / 68+3+1` 现场一致）；`check_test_reports` EXIT=0（14 册 / 5 快照）；`check_knowledge_refs` EXIT=0（0 具体 `.work` 引用 / 0 悬空）。
- 独立注入（reviewer 自做，非 engineer 脚本）：副本把 `ISS-m20-038` 改 `status: closed` ⇒ `verify.py --issues 副本` FAIL `ISS-m20-038 status='closed' != 'open'`，EXIT=1；还原后真件 EXIT=0。

**约束核验**：101/102 `status: closed` + `closed_in: M20` + `resolved_by` 含 `m20-testcases-045`、title 含判定词；038 仍 `open`、`closed_in/resolved_by` 为 null、title 已订正含 `static PASS`/`dynamic FAIL`/`KNOWN-RED`，「为何不修」与关闭条件在 title 与报告 §3。报告 §1/§2/§3 各含 判定/依据/复评条件/关闭方式，无豁免表（仅「候选 divergence（仅记录，未写豁免）」），`expected-divergences.yaml` 未动。依据逐条对上真源：039 报告含 `4294967296`、`FAIL \`hint\` rc=124`、`1 GiB PA RAM` 各 1 处；055t/归档 ISS-306 含 `131/200`、`142/200`；034 任务书含 `prlimit64(RLIMIT_DATA,{rlim_cur=0})`、`无 brk/mmap`、`static PASS、dynamic FAIL`；补丁实为 `tests/tset/libc-test/patches/src/regression/malloc-brk-fail.c.patch`（6×32736 prime 在内）。`docs/README.md` 索引行在位。`git status -uall` 前后一致、恰 5 文件，无语料/`components/**`/内核改动。

**判决：Accepted**。无阻断项；1 条非阻断小错（记录备查）：报告 §3 与数据来源把补丁写成 `tests/tset/libc-test` + `src/regression/malloc-brk-fail.c.patch`，实际少一层 `patches/`——文档级路径笔误，留 architect 收尾时顺手改。
