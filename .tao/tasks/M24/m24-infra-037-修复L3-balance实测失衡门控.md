# m24-infra-037: 修复 L3 balance 实测失衡门控

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-035`（balance 权重/罚因子修正）已合入；`m24-infra-036` L3 复跑发现（实测 ratio 16.56>2.0）
**可并行分片**：否（共享 `tdd/tools/l3_run.py`/调度权重/门控）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m24-infra-036` 在最新 master 上复跑 L3 默认 `make check-full`：预检一致 8/8、无 REFUSED/DRIFT；`tset/m6-integration` 已 PASS、`install-host` 无副作用、freshness PASS；但 **`balance_status=fail` 实测 ratio 16.5647 > 阈值 2.0**（阈值未放宽）。现象：`ics160` 单例 `arch-chipyard` 纸面计划 120s、实测 10.43s；`server208` 123 用例 172.8s；纸面/实测偏差导致实际负载比远高于预测 ratio。这是当日新红，需修复/校准使 L3 balance 判据反映真实调度负载（不得简单放宽阈值掩盖）。

## 目标 / 范围

1. 分析 `m24-infra-036` L3 报告/调度/计划权重与实际 wall 数据（`l3_run.py` / `tdd/tools/l3_run.py` 相关权重、case wall 测量表/节点 class 罚因子、分配算法），定位预测 ratio=1.003 与实测 16.56 差异根因（单例 paper wall 偏差、worker 分配权重、pinned case/node 限制、worker 数/并发槽位等）。
2. 修复计划/调度权重或分配算法（必要时修正 case wall 估计/使用实测历史/约束/节点亲和性），使实际 L3 负载均衡满足既有阈值（1.2 warn/2.0 fail）并保留真实失衡检测（不得将阈值调宽；自测需证明旧失衡场景仍 fail/新权重让实测场景合理）；补/改 `l3_run.py` self-test 与必要文档/测量数据。
3. 验证：`l3_run --self-test` 全过；定向/完整默认 `make check-full`（约 11 min；若必要重跑，留日志/EXIT，不重跑 longrace；注意 L3 会触发现有 install_stage 无副作用/内核恢复）确认 `balance_status` PASS 或明确有据（若受外部节点负载/环境导致波动，须在任务书披露数据/复测）；L1 `make check`、L2 `check-modules` 不回归；证据 `run.sh` 落运行期证据目录（默认+注入≥2路：回退权重/balance 判据→自测/L3 报告检查 FAIL→`cp`+md5 还原回绿；主树拒绝 rc=2、变更集口径）；完成区≤30行、无运行期/宿主路径；第1轮自审写任务书；`**状态**`改`待验收`；不 commit/push；不改源码/补丁/spec/contracts/版本/长跑口径；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock` 包 make。

## 验收标准

1. `balance_status` 真实 L3 复跑通过/或按有据口径收敛且阈值未放宽；`l3_run --self-test` 覆盖旧失衡与新数据场景；`tset/m6-integration`/`unit/full` 既有基线状态不回归。
2. 证据/门控/L1/L2 合规；无越界/版本/spec/contracts 改动；完成区/自审合规。

## 约束

- 允许改：本任务书、`tdd/tools/l3_run.py` 及必要相关测试/测量数据/文档、运行期日志/证据；不改组件源码/补丁/spec/contracts/版本；不 commit/push；不重跑完整 longrace；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock` 包 make。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
