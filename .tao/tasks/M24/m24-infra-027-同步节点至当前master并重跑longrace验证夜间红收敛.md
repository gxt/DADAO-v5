# m24-infra-027: 同步节点至当前 master 并重跑 longrace 验证夜间红收敛

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-026`（节点同步前合入最新 master）
**可并行分片**：否（节点同步+长跑分发单写者）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：通过 84/84（默认段+注入段 rc=0）；节点同步 7/7 rc=0；节点语料源状态预检 42/42 PASS（37 content=OK/patchless + 5 ltp 缺树 NA，0 FAIL）；longrace 启动预检 53/53 PASS（11 本地 + 42 节点）。
**修改文件**：仅本任务书（运行期证据脚本落运行期证据目录内的 `run.sh`，不入库）。
**验收结果**：
- 资源前置：7 节点 `remote.py status` 可达/空闲/磁盘 49–78%（<90%），clang 23.1.3 / qemu-dadao 11.1.1；主控机 check-disk 78% ok。
- 节点同步：`sync_node_repo.sh` 显式 7 节点 rc=0，head=5700602db、dirty=0、无 `[fail]`、`sdd/flow/check_patch_tree.py` 存在；语料 embench-iot/libc-test/picolibc 全节点重放 content=OK，ltp 2 节点重放 OK / 5 节点缺树 NA；`sync_node_repo.sh --self-test` rc=0。
- 私有 linux 刷新：因 m24-linux-005/006 合入后控制器私有 longrace linux 源树停留旧补丁集/K4 配置（content=FAIL），按既有预构建流程在私有工作区刷新源树并重建 K6 内核+initramfs rc=0；`--source-state linux` content=OK、内核配置含 `CONFIG_DADAO_K6_SHELL=y` 与 initramfs。
- 节点产物同步：`sync_node_artifacts.sh` 7 节点 rc=0（含 LLVM 工具链/私有内核等）；复核 `preflight_nodes_source_state` 42/42 PASS（期望计数现场派生：7 节点×6 语料）。
- 就绪冒烟：`remote.py preflight` 如实记 FAIL（节点缺 ltp/busybox/buildroot 源树、gem5 源树旧，既有基线，不强行重建）；状态快照确认节点工具链/qemu 可执行。
- longrace run1：主工作树 `setsid nohup make longrace` 携带既有 singleton JSON 启动（PID 存活），日志含 writer-guard start、本地 11 组预检全 PASS、sync-artifacts rc=0、nodes-source-state 42 PASS、0 FAIL 行、0 workqueue FAIL；报告目录 `2026-12-19-08` 生成且 preflight.tsv 53/53 PASS；EXIT 未生成（长跑运行中，不伪报长跑结果）。
- master 并发前进说明：节点同步时 master=5700602db；其后 m24-linux-007 合入至 d8bbe231（仅 `.tao` 文档 + kernel 单测探针），未在长跑运行中重同步以免 replay 语料源树干扰在跑用例；证据断言同步点 master 为当前 master 祖先且增量仅限文档+单测探针（运行时代码变更可达 FAIL）。
- 证据脚本（运行期证据目录内 `run.sh`）：默认段+独立注入段 rc=0；注入源状态 `content=OK→FAIL` 与节点同步日志 head/dirty 篡改（独立 phase 目录、`cp`+md5 还原回绿）均判红；主工作树拒绝 rc=2；变更集=未提交∪`$BASE..HEAD`=仅本任务书。
- 门控：check_knowledge_refs / check_dirs / check_manifests_guard / check_task_number_refs --check / check_milestone_residue --check / check_run_artifacts 全 rc=0。
**新发现/坑**：① Linux 补丁集更新后（本次 m24-linux-004/005/006）控制器私有 longrace linux 源树/内核必须刷新重建（K6 配置+initramfs），否则 kselftest 预检 content=FAIL 且 Linux 套件退回 K4 MISSING；② `sync_node_artifacts.sh` 同步重编后 LLVM 工具链（约 12 GiB/节点）经反向隧道节点整轮耗时约 60 min，需预留窗口；③ 节点 `remote.py preflight` 因未 fetch 的组件源树（ltp/busybox/buildroot）与旧 gem5 源树见红属既有基线，不代表节点工具链不可用。
**遗留问题**：master 在同步后前进至 d8bbe231（m24-linux-007，仅文档+单测探针），节点 HEAD=5700602db 差该 3 文件；如需完全一致可在 longrace 结束后补一次 `sync_node_repo.sh`（本次避免在跑长跑期间 replay 语料源树未执行）。长跑小时级结果由后续观测，不属本任务完成前置。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：任务书完成区、运行期证据目录内 `run.sh`（新增）、运行期同步/刷新/长跑启动证据。
**逐行审查意见**：
- 任务书完成区无具体运行期/宿主路径；状态机与完成区对齐；证据脚本无 `tee` 吞码、失败累计后非零退出、主工作树拒绝 rc=2 在写任何文件前执行。
- 节点同步段：head/dirty/fail 与节点现场 ssh 交叉校验，期望主机数由节点清单现场派生；`sync_node_repo.sh --self-test` 独立复核；主控机私有 linux 源树信息与节点源状态行数（7×6）均由现场函数派生而非写死。
- 长跑段：本地预检组数、节点源状态行数由 `PREFLIGHT_GROUPS`/`node_corpora`/节点清单现场派生；EXIT 缺失仅记录 alive/absent 不判失败；报告 `preflight.tsv` 行数与全 PASS 校验绑定派生计数。
- 注入段：独立 phase 目录，先备份 `cp`+md5 对账，篡改后断言必须失败，还原 md5 一致且回绿；不触碰真实运行日志（同步日志/源状态日志均用副本）。
- F1：master delta 检查最初仅白名单 `.tao/`+`sdd/spec/`，并发合入 m24-linux-007（kernel 单测探针）会误红 → 改为断言同步点 master 为当前 master 祖先 + 仅文档/单测探针可增量（其它运行时路径变更可达 FAIL）。
- F2：delta 检查曾含 `else check_eq ... "" ""` 恒真分支 → 删除，只保留一条有可达 FAIL 的增量断言。
- F3：私有 linux 源树刷新与 K6 重建不在任务书显式清单，但不刷新则 kselftest preflight content=FAIL、longrace 无法全 PASS；按既有一键流程在私有工作区执行（不改共享源/构建树、不改补丁）并在完成区与「新发现/坑」披露。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 master 并发前进致 delta 误红 | ✅已修 | 证据脚本改为祖先检查 + 文档/单测探针白名单 | 默认段复跑 PASS |
| F2 delta 断言曾含恒真分支 | ✅已修 | 删除 else 恒真断言 | 脚本逐行复查+复跑 PASS |
| F3 私有 linux 树需刷新后预检才绿 | ✅已修（按既有流程执行并披露） | 私有工作区刷新源树+重建 K6 内核/initramfs | `--source-state linux` content=OK；节点预检 42/42 PASS |

**结论**：无未修 finding；状态置 `待验收`。

### 第 1 轮 architect 提交与文件集审核

**档位**：`待验收`（reviewer 尚未验收）⇒ `WIP:` 前缀。
**文件集对账**：`git status --porcelain -uall` 仅 ` M .tao/tasks/M24/m24-infra-027-…md`；`$BASE..HEAD`（BASE=5700602db）为空，变更集 = 未提交（仅本任务书）∪ 空 = 仅任务书，与完成区「修改文件」及任务范围一致；无声明外源码/补丁/脚本改动。`check-manifests-guard` PASS（`.tao/tasks/` 不在任何清单 files/subtree 登记，任务书无需清单变更）。完成区 17 行（≤30）、自审记录 19 行（≤40），无运行期/宿主绝对路径，格式合规。
**提交**：`git rev-parse HEAD` = `2dd075bb85882d4c2be97f47c1d8e57cd4331e0e`（仅 commit，未 push）。
**节点落后一提交评估**：可接受。同步点 master=5700602db 为当前 master d8bbe231 的祖先，增量仅 m24-linux-007 的 `.tao` 文档 + kernel 单测探针；长跑运行中不重放语料源树避免干扰在跑用例，判断合理。后续注意：longrace 结束后补一次 `sync_node_repo.sh` 使 7 节点 HEAD 与 master 完全一致。

### 第 1 轮 reviewer 验收

**重跑记录**（worktree 内 `git rev-parse HEAD` = b6de7b2adefbcb739ba2b4d3fa8d25b555ca102c；主工作树 master = d8bbe231b82c16160fbd8fca3beb12a83493d637；BASE=5700602db81034b536400e236057c67451f83371）：
- 变更集 `git status --porcelain -uall` = 空；`$BASE..HEAD` = 仅本任务书 ⇒ 与完成区「修改文件」一致，无声明外改动。
- 同步日志：EXIT=0、PID 有；`sync-node-repo: local master = 5700602db…`，7 个节点段各 `head=5700602db… dirty=0`，0 条 `[fail]`；`sync-node-repo: PASS（全部节点 = 5700602db… 且工作树干净）`。
- `sync_node_repo.sh --self-test` 复跑 rc=0；linux-refresh EXIT=0、`private-source: ready`、`make_defconfig: PASS`、`make_vmlinux: PASS`、私有 linux `--source-state` rc=0 content=OK、`.config` 含 `CONFIG_DADAO_K6_SHELL=y` 与 `CONFIG_INITRAMFS_SOURCE`；`sync_node_artifacts.sh` EXIT=0、`sync_node_artifacts: PASS`、7 节点段、`verify: OK` ×7。
- 共享产物 md5 复算与 longrace 启动日志 writer-guard 逐项一致：qemu-system-dadao c36f02f2…、qemu-dadao 8bcd44c3…、gem5.opt 42e3129a…、chipyard Tiny c161393d…/Vast ec6c545e…、bootrom_tiny 83fbe572…、bootrom_step5 9b5bc6a5…。
- longrace 输入绑定：PID 1544813 存活（bash -c make longrace LONGRACE_SINGLETONS=…）；EXIT 未生成（长跑中，不判失败）；日志含 `writer-guard: start longrace`、`sync-artifacts ran=True … rc=0`、本地预检 11 组全 PASS、nodes-source-state 42 行全 PASS、0 条 preflight FAIL 行、0 条 workqueue FAIL；报告目录 `2026-12-19-08` 的 preflight.tsv 53 行全 PASS（11 本地 + 42 节点，现场派生）。
- 节点现场只读核：`remote.py status --hosts 7节点 --repo …` overall rc=0，7 节点 `commit=5700602db…`/`worktree=clean`、`qemu_md5=c36f02f2…` 与主控机一致、磁盘 48–78%；节点 vmlinux/内核 md5 与主控机私有树一致（23cefebb…/63036a9f…）。
- 快检查门控：check_knowledge_refs PASS rc=0；check_dirs PASS rc=0；check_manifests_guard PASS rc=0；check_task_number_refs --check PASS rc=0；check_milestone_residue --check PASS rc=0；check_run_artifacts PASS rc=0（A3 12370 新文件 0 违规，PASS 行 2628、FAIL 行 0）；check_temp_dirs/check_private_dirs PASS rc=0。
- 独立注入（不触真实日志，均在副本/临时目录）：① 节点源状态日志 `content=OK→FAIL` ⇒ `--log` rc=1 `FAIL: verdict/content not OK`，`cp`+md5 还原后 rc=0；② preflight.tsv 单行 PASS→FAIL ⇒ 校验脚本 rc=1（rows=53 fail=1），还原后 rc=0；主工作树执行 `run.sh` ⇒ 拒绝 rc=2（采信默认段留档日志）。
- 长跑结果（小时级）未在复核窗内完成，EXIT 缺失仅记 alive，不判长跑绿/红；补同步节点与 master 完全对齐已在完成区「遗留问题」记录。

**采信项**：节点同步（7/7 head/dirty/fail）、语料源状态 42/42 PASS（37 OK + 5 ltp NA，现场派生）、sync-artifacts 7 节点 PASS、longrace 预检 53/53 PASS、证据脚本默认段 84/84 PASS 与注入段（均取自运行期日志并逐项复算/交叉验证），未重跑节点同步与长跑全量（长跑证据规则）。

**判决**：**Accepted** —— 验收标准 1/2/3 均满足；约束无违反（仅改本任务书、无 commit/push、不升版本号、无运行期/宿主绝对路径、门控全绿、注入可达 FAIL→回绿）。findings：0 阻断；节点落后一提交（仅文档+kernel 单测探针）可接受，长跑结束后补一次 `sync_node_repo.sh` 已记录。

### 交叉复核（/complete 步骤 2.5）

**结论**：维持 reviewer 判决 **Accepted**。变更集 / commit 号 / 约束 / 格式逐项复核，无遗漏关键验收项、无约束违反、无过严过松；findings 0 阻断。

**关键核验**：
- 变更集：`git status --porcelain -uall` 仅 ` M .tao/tasks/M24/m24-infra-027-…md`；`git diff master...HEAD`（BASE=5700602db）仅本任务书（+41/−6），无声明外源码/补丁/脚本改动，与完成区「修改文件」一致。
- commit 号逐字核验（`git rev-parse --verify` 全部命中）：HEAD=b6de7b2adefbcb739ba2b4d3fa8d25b555ca102c、master=d8bbe231b82c16160fbd8fca3beb12a83493d637、BASE=5700602db81034b536400e236057c67451f83371、architect 提交=2dd075bb85882d4c2be97f47c1d8e57cd4331e0e。
- master 增量：`git diff 5700602db..d8bbe231` 仅 3 文件（milestones-m24.md、m24-linux-007 任务书、kernel/tests/unit/linux/suite_rebuild_probe.py），即「文档 + kernel 单测探针」，不含运行时代码/补丁，与 reviewer「节点落后一提交可接受」判定一致。
- 格式：完成区正文 15 行（≤30）、审阅记录每轮 ≤40 行；全文件无运行期/宿主绝对路径命中（临时目录/家目录/构建树/源码树/安装树均未出现）；`**状态**`=`待验收`。

**节点落后一提交注意**：节点 HEAD=5700602db 落后 master d8bbe231（仅文档+kernel 单测探针，不涉运行时/补丁语义）；longrace 结束后须补一次 `sync_node_repo.sh` 使 7 节点与 master 完全对齐，已在完成区「遗留问题」登记。
