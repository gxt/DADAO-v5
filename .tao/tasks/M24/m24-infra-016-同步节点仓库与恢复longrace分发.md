# m24-infra-016: 同步节点仓库与恢复 longrace 分发

**模块**：infra
**项目里程碑**：M24
**依赖**：无（可与其它任务并行；节点同步写节点仓库，不动主控机共享源树）
**可并行分片**：否（节点仓库同步与回归启动）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地 + 评测节点（主会话执行节点同步）

## 背景

2026-12-18 第二次 `make longrace`（修复共享 chipyard sim 后，报告目录 `2026-12-18-07`）：11 个本地预检组全 PASS，但节点源状态预检 `nodes-source-state:*` 对 7 个节点多数语料 rc=2，仅缺源树项（ltp 部分节点）NA/PASS，控制器 fail-closed 再次跳过全部分发（26 成员全红为 fail-closed，不是实跑失败）。节点日志明确：`python3: can't open file '<节点仓库根>/sdd/flow/check_patch_tree.py': [Errno 2]`——节点仓库停留在旧目录布局（脚本仍在 `tools/infra/`），未随 `m23-sdd-004` 等迁移同步；`sync-artifacts` 只同步构建产物，不同步仓库。按 `AGENTS.md` 节点一致性：里程碑/长跑前必须 `sync-node-repo` 对齐主控机 master 并对节点语料源树重放/校态。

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

**测试结果**：通过 80/80（默认段+注入段 rc=0）；节点同步 7/7 rc=0；节点源状态预检 42/42 PASS（37 content=OK/patchless + 5 ltp 缺树 NA，0 FAIL）；longrace run2 启动证据 PASS。
**修改文件**：`.tao/tasks/M24/m24-infra-016-同步节点仓库与恢复longrace分发.md`（运行期证据脚本落运行期证据目录内的 `run.sh`，不入库）
**验收结果**：
- 同步：7 节点 head=647fd4ff2、dirty=0、`sdd/flow/check_patch_tree.py` 存在；`embench-iot/libc-test/picolibc` 全节点重放 content=OK，`ltp` 2 节点重放 OK / 5 节点缺树 NA；同步 EXIT rc=0。master 后续前进至 d5c99e8fb（相对同步点差异仅 `.tao/` 与 `sdd/spec/` 文档，非节点运行必需；本任务未另起 sync）。
- 主控机私有 linux 源树刷新后 `check_patch_tree.py --source-state linux` rc=0、`content=OK`（HEAD=a1c1cc1c9bc6），vmlinux 与 initramfs 已重建；此前 refresh 脚本 EXIT=2 系旧私有 musl 软链缺 obj（已手工修正，用工作区当前 musl 头重建 initramfs PASS，产物晚于 EXIT 标记）。
- 节点源状态预检（7 节点×6 语料）：42/42 PASS，kselftest 全节点 `content=OK`，不再出现旧布局脚本缺失；5 个 ltp 缺树为合法 NA。
- longrace run2：PID 1239660 存活、日志含 writer-guard 启动、本地 11 组预检全 PASS、`sync-artifacts` rc=0、`nodes-source-state` 42 PASS、日志 0 FAIL 行、无 workqueue FAIL；报告目录 `2026-12-18-08` 存在且 `preflight.tsv` 53/53 PASS（期望计数现场派生）；EXIT 尚未生成（长跑运行中，不伪报结果）。
- 证据脚本（运行期证据目录内 `run.sh`）：默认段 rc=0（80/80，含上述同步/预检/run2 启动/主工作树拒绝 rc=2/变更集=未提交∪`$BASE..HEAD`=本任务书）；注入段独立 phase 目录（日志 `content=OK→FAIL` 与旧布局报错样本均判红，`cp`+md5 还原回绿）。
- 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`check_run_artifacts.py` 全部 rc=0。
**新发现/坑**：节点源状态门控覆盖私有 linux 源树（kselftest），它只由主控机刷新私有源树 + sync-artifacts 对齐，`sync_node_repo.sh` 语料对齐不覆盖；linux 补丁集更新后必须刷新私有树，否则仓库修好后预检转为 content=FAIL。私有 musl 软链缺 obj 会让 initramfs 构建 rc=2，重建 initramfs 需用工作区当前 musl 头。
**遗留问题**：无（longrace run2 已由主会话后台重启并记录启动证据，不等待小时级长跑完成）。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：运行期证据目录内 `run.sh`（新增）、任务书完成区。
**逐行审查意见**：
- 脚本头主工作树拒绝 + `$BASE` 变更集口径正确；失败累计且最终非零，无 `tee` 吞码。
- 同步段逐 host 核日志 head/dirty，并以节点实测 HEAD/clean/脚本存在交叉验证；master 同步后 delta 放宽到 `.tao/`+`sdd/spec/`（规范文档）且其它路径变更可达 FAIL。
- 源状态段用生产函数现场生成 42 行，期望行数由节点/语料清单现场派生；日志谓词检查旧布局报错、content=OK、patchless、CORPUS-ABSENT，并与 verdict 交叉校验；注入段在独立 phase 目录复用同一谓词，md5 变化 + `cp` 还原对账。
- 私有 linux 刷新段核 `--source-state linux` content=OK、vmlinux/initramfs 存在及 initramfs 晚于 refresh EXIT（如实记录 EXIT=2 原因）；run2 段核 PID 存活/日志/同步产物/53 行 preflight.tsv，期望计数现场派生，EXIT 缺失按运行中处理不伪报。
- F1（第 1 轮阻塞：kselftest content=FAIL）已由主会话刷新私有树并同步解除；复跑 42/42 PASS。
- F2 helper 失败行补日志首行；F3 `log_fail` 未声明 local 已修；F4 run2 检查原为通用 PID/日志探测，已改为 run2 实际路径与派生计数断言。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 节点 kselftest 内容 FAIL（阻塞） | ✅已修（主会话处置） | 主会话刷新私有 linux 树/vmlinux/initramfs 后 sync-artifacts | 预检 42/42 PASS，kselftest 全 content=OK |
| F2 helper 失败信息不足 | ✅已修 | 打印日志首行 | 复跑输出含 first_line |
| F3 `log_fail` 未声明 local | ✅已修 | 加入 local 声明 | `bash -n` 通过；复跑正常 |
| F4 run2 证据检查泛化 | ✅已修 | 绑定 run2 PID/日志/报告目录与派生期望计数 | 默认段 80/80 rc=0 |

**结论**：无未修 finding；状态置 `待验收`。

### 第 2 轮 engineer 自审（解除阻塞后复跑）

**审查范围**：更新后的 `run.sh`、任务书完成区。
**意见**：A2 段对主控机私有树的检查只读；E 段断言均可失败（PID/日志计数/preflight.tsv 行数不符即红），EXIT 未生成时仅记录 alive 与 absent 不判长跑失败；变更集仍仅本任务书。
**结论**：阻塞已解除，复跑 rc=0；保持 `待验收`。

### 第 1 轮 reviewer 验收

**审查范围**：任务书完成区、运行期证据目录内 `run.sh`、同步/预检/run2 现场日志、独立门控。

**重跑记录**：
- `git status --short -uall` 空；`git diff --name-only 647fd4ff2..HEAD` 仅任务书；变更集 = 未提交 ∪ `$BASE..HEAD` = 本任务书。
- 运行期证据目录内 `run.sh` 默认段 rc=0（80 checks / 0 skipped）；注入段独立 phase 目录，`content=OK→FAIL` 与旧布局报错样本均判红，`cp`+md5 还原回绿。
- 主工作树拒绝 rc=2（`run.sh: refusing to run in the main worktree`）。
- 同步日志 rc=0、7 节点 head=647fd4ff2、dirty=0；SSH 抽 2 节点核 `sdd/flow/check_patch_tree.py` 存在。
- 节点源状态预检 42/42 PASS（37 content=OK/patchless + 5 ltp NA）；kselftest 全节点 content=OK。
- run2 日志：本地 11 组预检 PASS、`sync-artifacts` rc=0、nodes-source-state 42 PASS、0 FAIL、无 workqueue FAIL；preflight.tsv 53/53 PASS；PID 1239660 存活；EXIT 未生成（运行中）。
- 私有 linux 源树 `--source-state linux` rc=0、content=OK（HEAD=a1c1cc1c9bc6）；vmlinux/initramfs 存在且 initramfs 晚于 refresh EXIT。
- 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`check_run_artifacts.py` 全 rc=0。

**约束核验**：
- 仓库源码改动仅任务书：✅
- 不改测试驱动/门控/RTL：✅
- 节点同步不破坏语料源树：✅（缺树 NA，不强行造）
- 不 commit/push：✅
- 临时目录按 §8：✅
- 只清理自己的进程/PID：✅
- 任务书无宿主绝对路径/具体 `.work/**`：✅

**finding**：
- F1（文档级）：完成区「`ltp` 3 节点重放 OK / 4 节点缺树 NA」与同步日志实测（2 OK / 5 NA）不符；属数字笔误，不阻断，由 architect 收尾改。

**判决**：Accepted（80/80 rc=0，门控全绿，现场事实独立核验通过；F1 为文档级小错，不阻断）。
