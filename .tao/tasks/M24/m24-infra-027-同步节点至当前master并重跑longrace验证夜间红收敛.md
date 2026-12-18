# m24-infra-027: 同步节点至当前 master 并重跑 longrace 验证夜间红收敛

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-026`（节点同步前合入最新 master）
**可并行分片**：否（节点同步+长跑分发单写者）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

- 2026-12-18 longrace run2（报告目录 `2026-12-18-08`）rc=2：`vast-qemu-system:kselftest`、`vast-qemu-system:ltp` 红（预构建 K4 内核导致全 MISSING），根因已由 `m24-infra-023` 修复并合入；另 3 个 gem5 Minor 成员 TIMEOUT（观测记录）。
- 此后 M24 合入 llvm-003/004/005、chipyard-007/008/009、linux-005/006、spec-007/008 等，共享工具链/下游/仿真器已由 `m24-infra-024` 与主会话全量重建，longrace 产物 md5 与 run2 已不同。
- 7 个评测节点仓库停留在旧 commit（未含 M24 合入的脚本/补丁），须按「节点仓库定期同步」先 sync-node-repo 到当前 master 并做就绪冒烟，再重启 longrace 观测夜间红是否收敛。

## 目标 / 范围

1. 资源前置：核对 7 节点 `remote.py status`（可达、空闲、磁盘水位）与主控机 `check-disk`；节点仓库同步到当前 master（`sync_node_repo.sh` 显式节点清单），核每节点 `head=master`、`dirty=0`、无 `[fail]`；同步后复核节点 `check_patch_tree.py --source-state` 对语料源树输出 PASS 或合法 NOT-APPLICABLE，`preflight_nodes_source_state` 无 FAIL（按 `node_corpora.py` 动态派生期望计数，不写死）。
2. 就绪冒烟：主控机/节点小型只读冒烟（如 `remote.py status`/`preflight` 或既有节点预检最小项），确认节点工具链/qemu 可用；如发现资源不足或同步失败，如实记录不启动长跑。
3. 后台启动 longrace：用既有 singleton JSON（`LONGRACE_SINGLETONS`，路径取当前既有文件）以 `setsid`/后台方式启动 `make longrace`，记录 PID、日志、EXIT 标记、报告目录；确认启动日志包含 writer-guard start、11 个本地预检 PASS、`sync-artifacts` rc=0、`nodes-source-state` 42 PASS（或合法 NA 口径）；不把小时级长跑完成作为本任务验收前置，不伪报长跑结果/绿；记录启动时日志中 FAIL 行数为 0。
4. 写运行期证据目录内 `run.sh`（默认段核节点同步日志/节点 head/dirty/预检结果/长跑启动日志与报告目录；可达 FAIL 断言；主工作树拒绝 rc=2；变更集口径；长跑 EXIT 尚未生成仅记录 alive/absent，不判长跑失败）。
5. 跑 `sync_node_repo.sh --self-test`、相关门控（check-knowledge-refs/check-dirs/check-manifests-guard/check_task_number_refs --check/check_milestone_residue --check/check-run-artifacts），完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；不写共享源码/构建树（longrace 用独立 `.longrace` 工作区）。

## 验收标准

1. 7 节点同步到当前 master 且 clean，语料源状态预检无 FAIL（期望计数现场派生）。
2. longrace 已后台重启并留 PID/日志/EXIT/报告目录证据；启动预检全 PASS、sync-artifacts rc=0；不伪报长跑完成。
3. 证据脚本默认+独立注入可达 FAIL、主工作树拒绝 rc=2、变更集仅本任务书；门控通过或既有基线红逐行归因；完成区/审阅记录格式合规。

## 约束

- 允许改：本任务书（运行期证据/日志不入库）；不改源码/补丁/spec/contracts；不升版本号；不 commit/push（提交权归 architect）；不改 longrace 超时/预算/成员集合口径；不物理硬件操作；节点只作评测执行；日志命名符合 `<任务号>-<用途>.log`。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
