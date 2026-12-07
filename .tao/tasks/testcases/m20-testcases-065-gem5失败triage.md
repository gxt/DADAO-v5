# m20-testcases-065: gem5 失败用例 triage（arch 7 / libc 21 / llvm 6）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：是（只读分析）
**预估**：2–3 h
**档位**：中改（先判断后修）
**状态**：待开始
**执行环境**：本地

## 背景（第六轮 2026-12-07）

第六轮 gem5 侧失败（非超时）：

- `vast:gem5-fs:arch`：7 FAIL（qemu 同批 50/50 PASS）；
- `user:gem5-se-atomic:libc-test`：7 FAIL；`user:gem5-se-timing:libc-test`：14 FAIL；
- `user:gem5-se-atomic/timing:llvm-ts`：各 3 FAIL。

同轮 `gem5` 的 inst（275/275）、embench（38/38）是绿的，说明不是 gem5 整体坏了。

## 任务（**先判断，不修**）

1. 逐类抽样（arch 7 全看；libc 各取 5；llvm 各取 3）取日志与失败原因，归类为：
   - **平台能力缺口**（gem5 未实现/未承载某特性，如 hmon/umon、原子、TLS、信号语义）；
   - **用例期望问题**（期望值与 qemu/RTL 不同，或与 spec 不符）；
   - **gem5 缺陷**（同一特性在 qemu 通过、gem5 结果错且可归因到 gem5 实现）。
2. 给出**判定表**：case / 平台 / 现象 / 归类 / 依据（日志行/代码位置）/ 建议（修 gem5 / 改用例 / 标 not-applicable）。
3. 对「平台能力缺口」给出是否属于既有 issue/任务（查 `issues-*.yaml` 与 `milestones`），避免重复立项。

## 验收

- 判定表覆盖全部 34 个 FAIL（或说明为何合并同类）；
- 每类至少 1 条**可复现命令 + 关键输出**；
- 结论写进任务书 ≤30 行；**不修代码**（修由后续任务按判定表派单）；
- 证据脚本「运行期证据目录内 `run.sh`」正例 PASS。

## 约束

只读分析为主；不改 `spec/`、契约、版本号；日志 `<任务ID>-<purpose>.log`；不提交 git。
