# m20-infra-015: 节点 gem5 源重同步与重建（ISS-m20-133；Vivado 节点让路）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-013`（节点就绪基座）
**可并行分片**：是（按节点）
**预估**：1–2 h（4 台并行；Vivado 节点按空闲窗口）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：主控机发起，节点执行

## 背景（用户 2026-12-01 授权）

`m20-infra-012` 的 L3 扇出在 server207 上实测 gem5 格 `rc=2`：节点 gem5 源树缺 `fs.py --cpu-type` 补丁（`ISS-m20-133`）。用户已授权「node sync/rebuild 该做就做」，但明确：**三台带 Vivado 的节点（`server207`、`server208`、`zzx-NF5280`）应优先满足 M19 需求**。

## 目标

1. **优先 4 台非 Vivado 节点**（`ics150/160/170/180`）：`sync_node_repo --reset-components`（gem5）→ `replay_source.sh gem5` → `build-gem5` → `sync_node_artifacts.sh`；判据：`gem5.opt` md5 与主控一致 + 1 例 gem5 FS / 1 例 gem5 SE 冒烟与主控逐行一致。
2. **Vivado 节点（207/208/zzx）**：**只在 `loadavg < 4`、无 `vivado`/`xsim` 进程且 M19 无在跑任务时**才做同步；一旦发现 M19 负载或 Vivado 进程，**立刻让路并记录跳过原因**，不得抢占。
3. 产出逐节点表：同步/重建是否完成、md5、冒烟 diff、跳过原因（Vivado 节点）。

## 验收

1. `ics150–180` 全部：md5 一致、两例冒烟一致、`git -C .work/source/gem5 status --porcelain` 为空。
2. Vivado 3 台：给出「已同步 / 因 M19 或 Vivado 让路（附 `loadavg` 与进程证据）」的逐台结论。
3. 注入：把某节点 gem5.opt 换旧版 ⇒ md5 或冒烟必须红；`cp`+md5 还原回绿。
4. 不改主控仓库、不改 `components/**`；节点只读主控产物；日志走 `.work/`；禁 `/tmp`。
5. 清理只按自己的 PID/进程组，**禁 `pkill -f` / `pgrep -f | xargs kill`**。

## 约束

独立 worktree（分支 = `m20-infra-015`）；不提交 git；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-180`–`189`。
