# m20-infra-066: longrace 按引擎逐 case 剔除（gem5 17 条）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-testcases-068`（6 h 实测名单）
**可并行分片**：否
**预估**：1.5–2 h
**档位**：小改
**状态**：待开始（实现中）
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
