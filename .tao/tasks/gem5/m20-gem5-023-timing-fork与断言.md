# m20-gem5-023: gem5 SE timing 模式 fork 不可用（num-threads=1）+ t64 触发 completeIfetch 断言

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-065`
**可并行分片**：否
**预估**：3–5 h
**档位**：大改
**状态**：待开始
**执行环境**：本地

## 背景（065 判定）

- `se.py` 里 `args.num_threads = 1 if timing else 64` ⇒ timing 下 fork 直接 `EAGAIN`（探针实测 `fork errno=11`）；
- 给 `--num-threads 64` 后，8 例实测撞 `src/cpu/simple/timing.cc:837`：`Assertion '_status == IcacheWaitResponse' failed`（rc=134）。

## 范围

1. 定位 timing 模式 `num-threads` 与 fork 的关系（Workload/`Process` 的 thread context 分配），让 timing 下 fork 能工作（至少不因 t1 直接 EAGAIN）；
2. 修 `timing.cc:837` 断言（或给出为何不该在 fork 路径进入该状态的证据 + 正确修法）；
3. 覆盖 065 归到 fork 的 8 例 + `ipc_sem`/`daemon-failure`/`ipc_shm`（065 未落盘的两条现场要补）。

## 验收

- timing 下 fork 探针 rc=0、子进程正确；
- 8+3 例在 gem5-se-timing 上 PASS（或明确给出仍不支持的证据与原因，由 architect 决定是否标 not-applicable）；
- 证据 `run.sh` 正例 PASS + 注入 FAIL。

## 约束

不改 `spec/`、契约；日志 `<任务ID>-<purpose>.log`；不提交 git。
