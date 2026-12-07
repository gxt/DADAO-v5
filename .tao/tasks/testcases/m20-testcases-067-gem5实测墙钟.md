# m20-testcases-067: gem5 实测墙钟（llvm-ts 排除 5 个、ansibench 排除 nbench）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-infra-059`（gem5 预算先提到 4 h）
**可并行分片**：是（按节点分片）
**预估**：4–6 h（含等待）
**档位**：中改
**状态**：待开始
**执行环境**：节点

## 背景（用户 2026-12-07 裁定）

- **llvm-ts**：qemu 上 **>120 s 的 5 个不跑**（`mafft` 1054.6 s、`lua` 696.4 s、`XSBench` 325.8 s、`SimpleMOC` 207.2 s、`nbench` 167.0 s），其余在 gem5 上实测墙钟；
- **ansibench**：除 `nbench`（qemu 268.3 s）外，其余（`linpack`、`stream`）在 gem5 上实测墙钟。

目的：用真实数据判断「gem5 4 h 预算」是否够，以及哪些 case 必须退出 longrace。

## 范围

1. 在 gem5 上（`gem5-se-atomic` 与 `gem5-se-timing` 各一套）逐 case 跑上述集合，timeout 用新预算 4 h；
2. 记录每 case：`engine / case / rc / wall_s / verdict / 是否超时`；
3. 输出两张表：llvm-ts（排除 5 个）与 ansibench（排除 nbench），并给出「<4 h 通过 / ≥4 h 超时」的分界清单。

## 验收

- 每个 case 一行真实数据（节点名 + 命令 + rc + wall）；
- 明确列出仍会超 4 h 的 case（若有），供用户决定剔除；
- 不修改测试语义与期望；证据脚本「运行期证据目录内 `run.sh`」正例 PASS。

## 约束

节点执行；不提交 git；日志 `<任务ID>-<purpose>.log`；禁 `pkill -f`。
