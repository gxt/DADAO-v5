# m20-spec-004: semihosting `SYS_ELAPSED`/`TICKFREQ` 时基口径（ISS-545 选 A）

**模块**：spec
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景（用户 2026-12-01 裁定 A）

`ISS-545`：`SYS_ELAPSED`/`SYS_TICKFREQ` 的时基三平台不可比——**QEMU 返回宿主单调时钟**（`semihosting/arm-compat-semi.c`：`get_clock() - clock_start`，`TICKFREQ = 1e9`），**gem5 返回仿真 tick**（`BaseSemihosting::callElapsed64` 走 `curTick()`；本仓 DADAO 同样 `elapsedTicks(curTick())`）。其它 ISA（ARM/RISC-V）也是这个格局，没有统一时基。

用户裁定 **A**：契约明确「tick 由实现定义、允许宿主时钟」，测试侧改用 `cfx_time`/指令数做判据。这与既有 `ADR-0058 D1` 一致。

## 目标

1. **契约措辞**（`.tao/contracts/contract-semihosting.md §3`）：
   - `SYS_ELAPSED` 的 tick **由实现定义**，允许返回宿主时钟；`SYS_TICKFREQ` 描述该 tick；
   - **不得**把 `SYS_ELAPSED`/`SYS_TICKFREQ` 用作性能或超时判据；性能判据用 guest 自有时基（`cfx_time`，1 count = 1 ns）或指令数；
   - 引用 `ADR-0058 D1`（原文已裁定），不重复立 ADR。
   - **版本号不升**（用户未认可；只记内容，若需升号另问）。
2. **测试侧清理**：
   - `tests/ee-tiny/run_ansibench_tiny.py`：确认无「按 semihosting 秒」的判定（注释里 coremark 语料的 `>=10 s` 自校验属**语料自身**，不改语料）；若驱动里有基于 `clock()` 的阈值，改为不判定或按 `cfx_time`；
   - 在脚本 docstring 写明「coremark 的 `>=10 s` 自校验依赖宿主时基 ⇒ 在 gem5/chipyard（仿真 tick）上可能报 invalid，属**预期分类**，不作为移植失败」。
3. **机械门控（可选但建议）**：`check-rule-refs` 或小脚本断言「测试代码不得把 `SYS_ELAPSED`/`TICKFREQ` 返回值与秒/超时阈值比较」；若实现成本高，至少加一条 grep 白名单式检查（列出已知合法用途：日志/时间戳）。

## 验收

1. 契约 diff 只改 §3 的两行 + 引用；`check-contract-spec-facts`、`check-spec-drift`、`check-rule-refs` rc=0。
2. 驱动侧：`run_ansibench_tiny.py` docstring 与判定口径一致；`python3 tests/ee-tiny/run_ansibench_tiny.py --self-test`（若有）或最小 filter 跑 rc=0。
3. 若加门控：注入「把 elapsed 当秒比较」的样例 ⇒ 必须红；还原回绿。
4. 不改 spec 正文（`spec/`）以外的语义；不改 `ADR-0058`（已是 Accepted）。

## 约束

独立 worktree（分支 = `m20-spec-004`）；不提交 git；不改组件/引擎；版本号不升；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-210`–`219`。
