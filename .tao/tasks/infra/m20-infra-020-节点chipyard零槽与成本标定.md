# m20-infra-020: 节点 chipyard 零槽缺陷 + 节点侧单例成本标定

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-018/019`
**可并行分片**：是（按节点）
**预估**：1–2 天
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：主控机 + ics

## 背景（`m20-infra-019` 实测暴露，两个问题）

1. **节点产 0 槽（正确性问题）**：`arch-hart-001`（chipyard hmon）在 `ics150` 上 **4.3 s 且 `stream truncated: got 0 slots`**；主控机同例 **82.4 s / 124 槽**。⇒ 节点上的 chipyard 跑 arch 时**签名流为空**，L3 在节点上会得到假结果（这是比 balance 更严重的问题）。
2. **成本表偏差（平衡问题）**：`cost-model-cases.yaml` 在主控 8 并发测得，节点实测偏差 **ptw +34% / cache −87% / hart-002 −99%**；用本轮实测成本做 oracle 重排 ⇒ ratio **1.16**（可均衡）。即「表=主控、执行=节点」才是 2/3 seed 超 2.0 的根因。

## 目标

1. **修 0 槽**：定位节点与主控的差异（sim 二进制？`generated-src`？`+loadmem` 输入？`semiout` 路径？`LD_LIBRARY_PATH`？），修复后用 `arch-hart-001` 在 ics150/160 复现「非 0 槽且与主控逐槽一致」。
2. **节点侧成本标定**：在 ics（40 核）与主控（64 核）各测一遍 arch 单例，生成 `cost-model-cases.node.yaml`（按 host class：`local64` / `ssh40`），L3 按 host class 选表；同 seed 仍可复现。
3. **复验**：3 个 seed（含 `20261201T081649Z`、`20261201T120000Z`、`20261201T140000Z`）的 L3 ratio **≤2.0**；节点侧 chipyard arch 不再 0 槽。
4. 若 0 槽根因在节点 sim 构建/产物（非代码），修 `sync_node_artifacts.sh`/重建流程并写清判据；**不许**用「节点不跑 chipyard」绕过。

## 验收

- ics150/160 `arch-hart-001` 槽数 == 主控（逐槽 md5 一致）；
- 3 seed ratio ≤2.0，最长单例 ≤120 s；`timeouts=0`；
- `run.sh` 证据；`check-dirs`/`check-knowledge-refs` rc=0；不改 `components/**`（若必须改 chipyard sim，走组件补丁并声明）。

## 约束

独立 worktree（分支 = `m20-infra-020`）；不提交 git；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue `ISS-m20-340`–`349`。
