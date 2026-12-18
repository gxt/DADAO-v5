# m24-infra-017: 修复节点同步中途断线假 PASS

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（单脚本 `sdd/flow/sync_node_artifacts.sh`）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #12（局部复现，高）：`sdd/flow/sync_node_artifacts.sh:156,168,216-223` 在逐节点 `sync_one` 后台并行后，仅用 `wait "${pids[@]}"` 并 grep 日志 FAIL 判定结果。中途 ssh/rsync 断线、单节点 job 非零退出或日志不完整时，可能漏判或读到空日志仍报 `sync_node_artifacts: PASS`（假绿）。修复建议：逐个 `wait` PID 并检查每个节点退出码，增加完成标记（整节点所有同步/校验/运行库检查成功后才写；缺标记/非零一律失败）；勿改同步对象与远端布局。

## 目标 / 范围

1. 修改 `sdd/flow/sync_node_artifacts.sh`：每个节点后台 job 独立记录退出码/完成标记；逐个 `wait` 对应 PID，任何节点失败、无完成标记、日志缺项或异常退出都使最终退出码非零且不得打印 PASS；保留 `DRY_RUN=1`、`TOOLCHAIN=0`、`LONGRACE_PRIVATE=0` 等既有开关行为；不改变同步清单、md5 校验口径与远端目录语义。
2. 本地可重复复现/自检：用隔离的 stub（不连真实节点、不写共享目标）模拟三类：① 两节点都成功；② 一个节点 ssh/rsync 中途失败或提前退出；③ 一个节点 job 被杀/未完成无标记；断言前两类（失败场景）脚本 rc 非零且不出现 PASS，成功场景 rc=0 且 PASS。测试可用临时 PATH 下的假 `ssh`/`rsync`/`scp` 与仓库副本/小产物，不依赖真实节点；若脚本适合加 `--self-test` 或独立测试脚本，按现有脚本风格落地并避免破坏生产入口。
3. 可达 FAIL 注入：在测试 fixture 中把完成标记/退出码检查去掉或模拟断线，断言测试红；`cp`+md5 还原后回绿（独立 phase 目录，禁 `git checkout/restore/stash`）。
4. 静态/语法/门控：`bash -n sdd/flow/sync_node_artifacts.sh` rc=0；相关 `check_writer_guards`/`check_run_artifacts`/`check_dirs`/`check_knowledge_refs`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）。

## 验收标准

1. 脚本逐节点等待并校验退出码 + 完成标记；任一节点失败/断线/无标记 ⇒ rc≠0 且不得输出 `sync_node_artifacts: PASS`；全部成功才 rc=0 PASS。
2. 本地 stub 三类测试全过且可重复；修复前现象（原脚本对模拟断线报 PASS 或漏判）有留档，修复后拒绝；至少 1 路注入红→还原→回绿，md5 对账一致。
3. 不触碰真实节点、不改共享测试产物/共享 longrace；`git status` 仅声明文件。
4. 门控 rc=0（同上）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅含声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `sdd/flow/sync_node_artifacts.sh`（及必要的测试/本任务书）；不改其它流程脚本/Makefile/spec/contracts；不 commit/push；临时目录按 `AGENTS.md` §8。
- 注释遵循 `AGENTS.md` §9；不改同步语义与远端路径常量。

## 完成区

（待填写）

## 审阅记录

（待填写）
