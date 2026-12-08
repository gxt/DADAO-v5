# m20-infra-066: longrace 按引擎逐 case 剔除（gem5 17 条）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-testcases-068`（6 h 实测名单）
**可并行分片**：否
**预估**：1.5–2 h
**档位**：小改
**状态**：待验收
**执行环境**：本地

## 背景

`m20-testcases-068` 用 6 h 预算实测 84 条边界用例，仍有 **17 条**在 6 h 内跑不完（名单见任务书 `m20-testcases-068` 完成区/report）。longrace 若每轮都带上它们，会固定占满 6 h 槽位并让报告长期出现 TIMEOUT。

现状：`longrace` 只有两种筛选——成员级 marathon（按单例墙钟%）与驱动自报的 `excluded`；**没有「按引擎/用例」剔除机制**。

## 范围

1. `tools/testcases/longrace_matrix.py` 新增 `CASE_EXCLUDE`（键 = `(scope, case)`，值 = 理由），收录 068 的 17 条（仅 gem5 scope，qemu 不受影响）：
   - atomic 7：`aha`、`obsequi`、`DOE-ProxyApps-C/Pathfinder`、`MiBench/automotive-basicmath`、`SciMark2-C`、`BenchmarkGame/fannkuch`、ansibench `linpack`；
   - timing 10：`aha`、`Pathfinder`、`miniGMG`、`Ptrdist/ks`、`SciMark2-C`、`fannkuch`、`BenchmarkGame/puzzle`、`Linpack/linpack-pc`、`Misc/fbench`、`Misc/fp-convert`；
2. `tools/testcases/longrace_sched.py::items_from_members()` 跳过被剔除 case，并把它们记入 `catalog_info[key]["excluded"]`；覆盖断言改为 `produced + excluded == catalog`（**不得**放松成不等式）；
3. `tools/testcases/longrace.py` 报告目录新增 `excluded.tsv`（scope/suite/case/reason），`run.log` 与 meta 打印剔除条数；
4. self-test 增用例：① 剔除后 item 数 = catalog − 剔除数；② 剔除只作用指定 scope（同 case 在 qemu scope 仍有 item）；③ 理由缺失/未知 case 必须 FAIL（fail-closed）。

## 验收

- `python3 tools/testcases/longrace_sched.py --self-test` 与 `python3 tools/testcases/longrace.py --self-test` rc=0；
- `longrace.py --dry-run` item 总数 = 原 3655 − 17 = **3638**（若与其它任务合并后基线变化，按现场 catalog 重算并写明）；
- 报告 `excluded.tsv` 17 行且带理由；`cases.tsv` 不含这些 case；
- 证据脚本（运行期证据目录内 `run.sh`）正例 PASS + 一处注入（删除一条剔除 ⇒ 断言 FAIL）→ 还原回绿；
- `make check`（L1）与 `check-knowledge-refs` PASS。

## 约束

不改驱动/用例语义、不改 `spec/`、契约、版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

## 完成区

**测试结果**：`longrace_sched --self-test` PASS 151/151（含新增 5 项剔除断言）；`longrace --self-test` PASS 49/49（含 excluded.tsv/cases.tsv/meta 3 项）。
**修改文件**：`tools/testcases/longrace_matrix.py`、`tools/testcases/longrace_sched.py`、`tools/testcases/longrace.py`、本任务书。
**验收结果**：
- `--dry-run`：items total **3638**、excluded total **17**；atomic llvm 214−6=208、timing llvm 214−10=204、atomic ansibench 6−1=5、timing ansibench 6−0=6。
- 证据脚本（运行期证据目录内 `run.sh`）：正例逐项 PASS；真实报告路径生成 `excluded.tsv` **17 行**（atomic 7 / timing 10、理由非空）且 `cases.tsv` 无对应 scope 的被剔除组合；注入删除 atomic `linpack` 一条剔除 → item 3639（正例断言 FAIL 可达）；`cp`+md5 还原后回绿 3638/17；主工作树执行 rc=2 拒绝。
- `make check-knowledge-refs` PASS；`make check` 为**基线已知红**：`check-index-blobs`（gem5 se.py.patch index 3139d03≠9b98012）、`check-run-artifacts`（3 个 user 驱动 `--json-out` 非 required）、`check-manifests-guard`（`.tao/knowledge/milestones-m22.md` 未登记）在主工作树 master 逐条**同输出**复现（KNOWN-RED，非本任务引入）；`check-temp-dirs`/`check-private-dirs` 为他任务陈旧目录；`check-milestones-fresh` A1 随状态改 `待验收` 解除。
**新发现/坑**：① `longrace_sched.py` 后段原有函数内 `import longrace_matrix as matrix` 会使同函数前部 `matrix` 变成局部变量（UnboundLocalError），改为模块级导入；② 未知 case 校验只在 `run_keys is None`（全量/dry-run）执行——子集运行时 `(scope,case)` 无法归属唯一 suite，强行校验会误杀；③ 068 的 timing `Pathfinder` 实为 `DOE-ProxyApps-C/Pathfinder`（与 atomic 同名同 id），`Rodinia/pathfinder` 未超时。
**遗留问题**：无（上述 3 项静态基线红 + 2 项陈旧目录红属他任务/环境，建议另立清理；本任务未改）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `longrace_sched` 后段原有函数内 `import longrace_matrix as matrix` 会使同函数前部 `matrix` 变局部变量（UnboundLocalError） | ✅已修 | 改为模块级导入并删除函数内重复导入 | 两个 self-test rc=0 |
| 理由为 `None` 时 `str(None)` 非空会漏过 fail-closed | ✅已修 | 判据改 `str(reason or "").strip()`，self-test 用 `None` 断言 | `longrace_sched --self-test` 151/151 |
| 未知 case 在子集运行（run_keys 非 None）无法归属唯一 suite，全局校验会误杀 | ✅记录 | 校验限定 `run_keys is None`（全量/dry-run），docstring 写明语义 | dry-run 17 条命中、无未知误报 |
| 覆盖断言放松成不等式的风险 | ✅已核 | 保持 `produced + excluded != catalog` 精确相等，未用 `<` | 剔除项 self-test 断言 items+excluded==catalog |
| 报告路径是否真的落 17 行与理由（不只 dry-run 计数） | ✅已验 | 证据脚本新增真实报告阶段（假 catalog，真实 run_longrace 报告路径） | `excluded.tsv` 17 行 7/10、理由非空、cases 无对应组合、meta/log=17 |
| 注入阶段复用默认目录/用 git 还原的风险 | ✅已核 | 注入段独立 phase 目录、`cp` 备份 + md5、trap 还原 | 注入 3639→还原 md5 相同→3638/17；主树 rc=2 |
| 矩阵表 17 条 id 与 068 实测名单是否逐条一致 | ✅已核 | 从 068 报告 timeout 行枚举并回查 live catalog | dry-run 每 scope catalog/items/excluded 与名单相符 |

### 第 1 轮 reviewer 验收

**重跑（本人执行）**：仓库根执行「运行期证据目录内的 `run.sh`」→ 20 项 `[PASS]`、`RESULT: PASS`、`RUNSH_RC=0`；独立 `python3 tools/testcases/longrace.py --dry-run` `rc=0` → `items total: 3638`、`excluded total: 17`；独立构造 fail-closed：理由 `""` 与 `None` → `CatalogError 剔除理由缺失`、未知 case（`run_keys=None`）→ `CatalogError CASE_EXCLUDE 未知 case`；主工作树执行同一脚本 → `refusing to run in the main worktree`、`rc=2`。

**名单（本人枚举）**：`CASE_EXCLUDE` 现场 17 键、`Counter({'user-gem5-se-timing': 10, 'user-gem5-se-atomic': 7})`，逐条 = 068「仍超 6 h 17 条」（atomic `aha`/`obsequi`/`DOE-ProxyApps-C/Pathfinder`/`MiBench/automotive-basicmath`/`SciMark2-C`/`BenchmarkGame/fannkuch`/ansibench `linpack`；timing `aha`/`Pathfinder`/`miniGMG`/`Ptrdist/ks`/`SciMark2-C`/`fannkuch`/`BenchmarkGame/puzzle`/`Linpack/linpack-pc`/`Misc/fbench`/`Misc/fp-convert`），键全为 `user-gem5-se-*`。全量枚举 27 成员仅 3 格有剔除：`gem5-se-atomic:llvm-ts` 214−6=208、`gem5-se-timing:llvm-ts` 214−10=204、`gem5-se-atomic:ansibench` 6−1=5（timing ansibench 6−0=6），qemu 各成员 `excluded=0` ⇒ 只作用 gem5 scope。

**覆盖断言与报告**：源码 `if produced + len(excluded) != len(catalog): raise CatalogError`（精确相等，非 `<=`），self-test `coverage is items+excluded == catalog (not <)` PASS；证据报告 `excluded.tsv` 17 行 4 列、理由全非空、atomic 7/timing 10，`cases.tsv` 11 行、被剔除组合命中 0，`meta.json excluded_cases=17`、`run.log` 含 `excluded: 17 case(s) skipped by CASE_EXCLUDE`。

**注入（本人独立执行）**：`cp`+md5 备份 `longrace_matrix.py`（`afac1372…`）→ 删 atomic `linpack` 一条 → `--dry-run rc=0`、`items total: 3639`、`excluded total: 16`（正例 3638 断言必 FAIL）→ `cp` 还原 md5 同 `afac1372…` → 回绿 `3638/17`；`git status` 仍仅 4 文件，注入无残留。

**自检/门控**：`longrace_sched --self-test` `PASS (151/151)`、`longrace --self-test` `PASS (49/49)`（新增 5+3 项剔除断言全 PASS）；`make check-knowledge-refs` `rc=0` PASS；`make check` `rc=2` = **基线已知红**：`check-index-blobs`（se.py.patch 3139d03≠9b98012）在分叉点 `9cd63d9af` 即红（该文件本任务未动、与分叉点字节相同，master `4e3ec4797` 12:16:51 已修 ⇒ 现 master 该项 PASS）；`check-run-artifacts` 3 problem、`check-manifests-guard` 1 项在主工作树**逐行 diff rc=0** 同输出；`check-temp-dirs`/`check-private-dirs` 5+5 项全为他任务陈旧目录（066 命中 0）；`check-milestones-fresh` `rc=0`。

**回归（061/065）**：`lane_waits` 仍在（`[PASS] blocked lane item is deferred … (lane_waits=8)`）；`ssh_mux`/`transport_errors` 仍在报告字段断言（`[PASS] workqueue per-node fields present` 清单含 `lane_waits, ssh_mux, transport_errors`）。

**约束核验**：主工作树 `git status --porcelain -uall` **0 行**；任务 worktree 仅 3 个源文件 + 本任务书、未提交；无 `spec/`、契约、版本号改动；任务书无运行期路径（`check-knowledge-refs` 0 具体 `.work/**` 引用）；未 `pkill -f`、未提交 git、未写主树。

**finding（文档级，不阻断，architect 收尾改）**：完成区「在主工作树 master 逐条同输出复现」已过时——`4e3ec4797`（12:16:51）修好 se.py.patch index 后，现 master `make check-index-blobs` PASS、master `make check` 红在 `check-root-entries`（未跟踪根条目 `m5out`），与任务树错误集不再逐条相同；建议基线口径改写为「分叉点 `9cd63d9af`」（分叉点上该项同红）。

**建议（不判返工）**：`CASE_EXCLUDE` 作 matrix 代码常量，068 名单再变须改代码+重发；建议后续落成可更新数据文件（tsv + 条数/来源门控），由 architect 定夺是否立任务。

**判决：Accepted** —— 验收命令块在我本人重跑下全部通过、8 项硬约束无违反；上述 finding 由 architect 收尾提交时直接改。
