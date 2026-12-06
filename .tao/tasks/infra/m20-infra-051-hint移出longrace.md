# m20-infra-051: `ansibench:hint` 移出 longrace 阵容

**模块**：infra
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：10 min
**档位**：小改
**状态**：已验证
**执行环境**：本地

## 背景

`ansibench:hint` 原为独立成员（用户 2026-12-05 定「不调参、不筛选，每轮跑一遍」，成员级 timeout 14400 s）。

用户 2026-12-06 22:26 重新裁定：**hint 与其它 case 无区别**；超时的不放进 longrace，不设超时例外。

## 实测

- 2026-12-06 22:17–22:47，主控机 `run_ansibench_user.py --engine qemu --only hint --jobs 1`：
  **30 min 17 s 仍未结束**（无结果 JSON，`-DRUNTM=0.01`）。
- qemu 的 case 超时是 **1800 s**，已超；gem5/RTL 只会更慢。
- 历史三次 longrace 的 `ansibench:hint` wall 分别 2.9 s / 0 / 0，全是构建失败，无可用基准。

## 处置

1. 从 `tools/testcases/longrace_matrix.py` 删除 `ansibench:hint` 成员（含 `_mk(...)` 追加与注释）；
2. 保留 `run_ansibench_user.py` 的 `SEPARATE_MEMBERS = {"hint": ...}`——防止 hint 作为普通 case 重新进入 ansibench catalog 后被 1800 s 掐死；
3. 不新增 case 级超时覆盖（用户裁定：超时就不放）。

## 验收

- `longrace.py --dry-run`：成员 28 → **27**，items 3656 → **3655**，`zero-case items: 0`；
- `check-longrace-report --self-test`、`longrace --self-test` 仍绿；
- 不再出现任何 `ansibench:hint` 派单项。

## 完成区

**结论**：hint 整体移出，靠「超时即不放」的规则，不给超时例外。

**验证**

- dry-run：`items total: 3655`、`zero-case items: 0`；
- `longrace --self-test` 37/37、`longrace_sched --self-test` 76/76；
- 移出前实测 30 min 17 s 未跑完（本机 22:17–22:47，日志保留在运行期证据目录）。

## 遗留

hint 若要重新纳入，需先解决单例耗时（例如缩短 `-DRUNTM` 或单独立项跑 marathon），不在本轮范围。
