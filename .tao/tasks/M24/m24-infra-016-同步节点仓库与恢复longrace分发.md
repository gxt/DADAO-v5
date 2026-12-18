# m24-infra-016: 同步节点仓库与恢复 longrace 分发

**模块**：infra
**项目里程碑**：M24
**依赖**：无（可与其它任务并行；节点同步写节点仓库，不动主控机共享源树）
**可并行分片**：否（节点仓库同步与回归启动）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地 + 评测节点（主会话执行节点同步）

## 背景

2026-12-18 第二次 `make longrace`（修复共享 chipyard sim 后，报告目录 `2026-12-18-07`）：11 个本地预检组全 PASS，但节点源状态预检 `nodes-source-state:*` 对 7 个节点多数语料 rc=2，仅缺源树项（ltp 部分节点）NA/PASS，控制器 fail-closed 再次跳过全部分发（26 成员全红为 fail-closed，不是实跑失败）。节点日志明确：`python3: can't open file '/home/ubuntu/DADAO-v5/sdd/flow/check_patch_tree.py': [Errno 2]`——节点仓库停留在旧目录布局（脚本仍在 `tools/infra/`），未随 `m23-sdd-004` 等迁移同步；`sync-artifacts` 只同步构建产物，不同步仓库。按 `AGENTS.md` 节点一致性：里程碑/长跑前必须 `sync-node-repo` 对齐主控机 master 并对节点语料源树重放/校态。

## 目标 / 范围

1. 将 7 个评测节点（`server207`、`server208`、`ics150`、`ics160`、`ics170`、`ics180`、`zzx202`）的仓库同步到主控机当前 master（`sdd/flow/sync_node_repo.sh`：git bundle fetch/reset/clean + 语料源树默认对齐；必要时按需 `--reset-components` 重放组件/语料源树；注意 `ics150–ics180` 无外网但该脚本走本地 bundle）。先核对主控机 `git status` clean 且待同步 master；记录同步日志、退出码、各节点最终 HEAD/dirty。
2. 复核节点 `check_patch_tree.py --source-state`：对节点语料源树（embench-iot/libc-test/picolibc/ltp/kselftest/llvm-ts）输出应为解析正常 PASS 或合法 NOT-APPLICABLE（缺源树）；`preflight_nodes_source_state` 无 FAIL。
3. 预检通过后由主会话后台重启 `make longrace`（带 `LONGRACE_SINGLETONS` 既有参数；`setsid`，记录 PID/日志/退出标记/报告目录），不等待小时级长跑完成；若仍有 red 项如实登记并按需续任务。
4. 证据落运行期证据目录内 `run.sh`：校验节点同步结果/关键节点文件存在（如 `sdd/flow/check_patch_tree.py`）、节点源状态预检 PASS/NA、longrace 启动/PID/日志标记、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`（任务分支仅任务书/运行期证据）；注入（把预检输出节点脚本路径改旧或造 FAIL 样本 ⇒ 校验红，`cp`+md5 还原回绿，独立 phase）。

## 验收标准

1. 7 节点仓库与当前 master 同步且工作树干净；节点语料源树按 `sync_node_repo.sh` 对齐；节点源状态预检输出解析正常（无 rc=2/FAIL）。
2. longrace 预检本地 11 组 + nodes-source-state 全 PASS（或合法 NA）；后台已重启 `make longrace` 并记录启动证据，不伪报长跑结果。
3. 证据脚本默认+注入 rc=0；门控 `check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_run_artifacts.py` rc=0；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 仓库源码改动仅本任务书（节点同步/运行期证据不入库）；不改测试驱动/门控/RTL；节点同步不得破坏节点语料源树已有合法内容（缺源树不强行造）；不 commit/push；临时目录按 `AGENTS.md` §8；只清理自己的进程/PID，不影响其它会话。
- 如节点同步耗时较长（`sync-node-repo` 逐节点 replay）先报预计耗时/记录 PID/日志/EXIT，不在会话内干等。

## 完成区

（待填写）

## 审阅记录

（待填写）
