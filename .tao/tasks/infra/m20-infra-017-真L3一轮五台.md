# m20-infra-017: 真 L3 一轮（主控机 + ics×4；30 min 目标）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-012`（L3 扇出实现）、`m20-infra-013`（节点就绪）
**可并行分片**：否（同一批节点）
**预估**：2–4 h（含同步与排错）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：主控机 + `ics150/160/170/180`

## 背景

`m20-infra-012` 交付了分布式 L3（四引擎并集、QEMU 全量、gem5/chipyard 每型号抽样、加权 LPT、覆盖三态），但**从未在真节点上跑过一轮完整 L3**——`check-l3-report` 仍 rc=2（最新报告早于新成员表）。`m20-infra-015` 已把 4 台 ics 的 `gem5.opt` 对齐主控机（md5 `765491eb…`），`m20-infra-016` 在补 chipyard Vast 与 JDK。本件执行**第一轮真 L3**。

## 目标

1. 4 台 ics `sync-node-repo` 到当前 master（判据「任务所需文件内容一致」，不必 reset 组件）；逐台确认 gem5/chipyard/qemu md5 与主控一致、`loadavg` 空闲。
2. 以 **主控机 + ics150/160/170/180（5 台）** 跑 `make check-full`（新 L3，分布式）；记录**总墙钟**（目标 ≤30 min）。
3. 产出：
   - `.dadao/tests/l3/<UTC>/` 报告（`manifest.tsv`/`meta.json`/`run.log`）通过 `make check-l3-report`；
   - **覆盖矩阵**（平台 × 型号 × corpus）逐格例数与现场枚举对账；`skipped-subset` 只能来自本件未纳入的型号（Vivado 三台未参与时，说明哪些格未跑）。
4. 失败按「真缺陷 / 已知缺口（`ISS-m20-150..157`）/ 环境」分类；已知缺口不算失败但与基线逐 id 对账。

## 验收

1. `make check-full` rc 与总墙钟（贴 START/END 时间戳）；`make check-l3-report` rc=0。
2. 覆盖矩阵与枚举对账（QEMU `inst 274` / `arch 45` 全量；gem5/chipyard 每型号 seed 抽样条数 = 配额，seed 落盘）。
3. 每台分到的例数与墙钟（证明 LPT 生效）；最慢/最快比 ≤1.5（>1.2 告警）。
4. 节点失联/缺产物 ⇒ rc≠0（fail-closed）——抽一台人为断开或改名产物验证一次。
5. 不改 `components/**`、spec/契约；主控机 `git status` 干净；节点只读主控产物；日志走 `.work/`；禁 `/tmp`；清理只按自己的 PID/进程组。
6. 证据 `run.sh`（可重跑）。

## 约束

独立 worktree（分支 = `m20-infra-017`）；不提交 git；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-230`–`239`。

**注意**：`m20-infra-016` 可能正在同一批节点装 JDK/同步；**先查 `loadavg` 与 apt 进程**，若某台在装包就等它结束后再纳入，或本次先排除并在报告里写明。
