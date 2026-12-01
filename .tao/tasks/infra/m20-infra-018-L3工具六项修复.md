# m20-infra-018: L3 工具六项修复（并发扇出 / LPT 粒度 / 日志 / meta / k2 / seed）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-017`（首轮真 L3 与复跑证据；其 `l3_run.py` 并发扇出改动随件合入）
**可并行分片**：否
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景（首轮真 L3 暴露的缺陷，用户已确认要修）

`m20-infra-017` 跑了三轮（r1 与同 seed A 完全一致；异 seed B 判定一致、计数差异可归因抽样），但同时暴露六个工具缺陷。**判据不许放宽**，只修实现。

## 目标

1. **并发扇出正式落库**：`l3_run.dispatch()` 由「逐台阻塞 ssh」改并发（每台一个 worker 组），判据（idle-host/coverage/balance/fail-closed）不变；**每台独立 work/log 目录**，不得共享文件名；异常时 kill 自己的进程组（禁 `pkill -f`）。
2. **LPT 改用例级增量**：现按「格」估时长（inst 抽样 28.1 s/例）导致 arch 三格全塞给两台、其余空转（三轮 balance 1.99/2.09/1.66 全 FAIL）。改成按 `tests/data/cost-model.yaml` 的**单例耗时**做 LPT 增量；目标最慢/最快 ≤1.5（≥1.2 告警）。
3. **日志与汇总分离**：收尾把 `logs/<scope>-<suite>.log` 覆盖成一行（`unit-full.log` 211 KB→48 B），导致红因不可诊断。改为：成员日志**永不截断**，汇总写 `summary.tsv`/`manifest.tsv`；`check-l3-report` 读前者。
4. **`meta.command` 与门控一致**：现记 argv，`check_l3_report` 要求含 `check-full` ⇒ **全绿也红**。二选一并写清：① `meta` 增 `entrypoint: check-full`（argv 保留）；② 门控接受 `l3_run.py` 直调形态并校验参数等价。
5. **`linux:k2` 状态污染**：嵌套重跑 k0 得 143/146，单独 `make check-linux-k0` rc=0。先与 `ISS-m20-046` 查重；同因归并，不同因则修（例如 k2 的嵌套调用需独立 env/token 或隔离构建目录），**不许用豁免掩盖**。
6. **长尾隔离（用户 2026-12-01 追加）**：L3 **不得被一两个慢例拖长**。按 `tests/data/cost-model.yaml` 的单例中位：
   - **隔离阈值**：单例中位 **> 90 s** 的例不进 L3（归夜跑），L3 报告标 `deferred-longtail` 并给名单；
   - **单例硬超时**：`min(max(60 s, 3×中位), 120 s)`——180 s 的 hang（如 power-001/002）在 120 s 被切断并记 `timeout`，不拖整轮；
   - **按例成本分片**（与第 2 条合并）：最慢的例先派，避免末尾出现「一台还在跑 72 s 例、其余空转」；
   - 报告打印「本轮最长单例耗时 / 因超时被切断的例」。
7. **`--seed` 可从 `make check-full` 透传**：加 `L3_SEED` 环境变量，便于复现（017 证明同 seed 逐项一致）。

## 验收

1. 5 台跑一轮：balance ratio ≤1.5（贴两轮数据）；每台 wall 差 ≤30%；`skipped-subset` 仅为未纳入型号；**最长单例 ≤120 s**、无「个别例拖整轮」现象（贴最长例与其所在节点）。
2. 同 seed 两次：成员 rc、coverage 逐格 ran、每台 cases **逐项相同**（脚本化 diff，不靠肉眼）。
3. 日志：跑完 `<member>.log` 大小 > 汇总；注入一个成员红 ⇒ 其日志保留完整现场（可 `grep` 到失败行）。
4. `make check-l3-report` 在全绿报告上 rc=0；有红成员时 rc=1（可达两态都验）。
5. k2：修复后 `make check-linux-k2` rc=0，且**单独** `check-linux-k0` 仍 rc=0（双向不回归）。
6. `L3_SEED=<seed>` 透传生效（两次同 seed 的 `seed.json` 相同）。
7. 证据 `run.sh`；`make check`、`check-dir` 相关门控 rc=0；不改 `components/**`、spec/契约。

## 约束

独立 worktree（分支 = `m20-infra-018`）；不提交 git；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-240`–`249`；清理只按自己的 PID/进程组。
