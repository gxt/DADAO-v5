# m24-gem5-012: 修复 gem5 prctl 语义与 fork 继承

**模块**：gem5
**项目里程碑**：M24
**依赖**：第三轮复审报告第 2 节第 3 项；`m24-gem5-011`（已合入 prctl 子集/LR 清除修复）
**可并行分片**：否（共享 gem5 补丁与测试）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

第三轮复审发现（低）：gem5 `se_workload.cc` 的 `prctl` 模型两处与 Linux 不同：
1. `PR_SET_DUMPABLE` 接受 `arg2 == 2`，Linux 只接受 0 和 1（其余返回 `-EINVAL`）；
2. fork 子进程继承了 `pdeathsig` 与 `childSubreaper`，Linux 不继承（`PR_SET_PDEATHSIG` 在 fork 子进程清零，`PR_SET_CHILD_SUBREAPER` 不被 fork/clone 子进程继承；请核实各 clone/线程/execve 路径的 Linux 语义并只修正确路径，不改 execve 保留语义等合法行为）。

## 目标 / 范围

1. 修复 `sim/gem5/patches/src/arch/dadao/se_workload.cc.patch`（及必要 `process.hh.patch`）：
   - `PR_SET_DUMPABLE` 只接受 0/1，其余 `-EINVAL`；`PR_GET_DUMPABLE` 一致；
   - fork 子进程不继承 `pdeathsig`/`childSubreaper`（初始化清零/false）；核实 clone 线程/进程与 execve 的语义边界，按 Linux 规则处理；不改变其他 prctl 既有子集行为。
2. 新增/扩展现有 gem5 SE 探针/测试（覆盖 `PR_SET_DUMPABLE 2` 返回 `-EINVAL`、0/1 成功；fork 后 `PR_GET_PDEATHSIG`/`PR_GET_CHILD_SUBREAPER` 不继承；必要时 execve 保留对照），期望值独立派生；补丁经 `make_patch` 重导出、`series` 不变、版本不升。
3. 私有源/构建验证 gem5（不写共享源/共享安装根；私有源构建，真实日志/EXIT）：重建 gem5 后运行新增/既有相关探针（独立注入至少 1 路：回退 dumpable 或继承字段→红灯→`cp`+md5 还原重建回绿；禁 git checkout/restore/stash）；门控 `check_patch_tree` 私有源口径、`check-gem5-*`/`make check`（L1；环境红逐行归因）。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主树拒绝 rc=2、变更集口径）；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不改 qemu/llvm/内核/其它组件；不 commit/push。

## 验收标准

1. `PR_SET_DUMPABLE` 0/1 成功、2/其他 `-EINVAL`；fork 子进程 `pdeathsig=0`、`childSubreaper=false`，相关既有 prctl 行为不回归；测试独立实跑通过且注入可达 FAIL→还原回绿。
2. 补丁经 `make_patch` 重导出、`series` 不变、私有源 `check_patch_tree` OK；门控/证据合规。
3. 无 spec/contracts/版本改动、无越界/共享根污染；完成区/自审格式合规。

## 约束

- 允许改：本任务书、`sim/gem5/patches/src/arch/dadao/se_workload.cc.patch`（及必要 gem5 补丁/测试）、`sim/gem5/changelog.md`、相关测试文件、运行期证据目录。
- 不写共享源/构建/安装根；不物理硬件操作；不 commit/push；临时目录按 `AGENTS.md §8`；勿用 `git checkout/restore/stash`/`git add -A`；日志命名规则。

## 完成区

**测试结果**：通过 63/63（运行期证据目录内的 `run.sh`：默认段 30/30、注入段 33/33；任务书补齐后默认段复跑 30/30）。prctl 跨引擎探针 host/gem5 SE/qemu-user 42 条共享断言逐行一致、三侧 `SUMMARY fails=0`；host+gem5 execve 保留 6 条断言一致。注入 I1（回退 `PR_SET_DUMPABLE` 接受 2）⇒ gem5 `FAIL D3-set-2-einval expected=errno 22 actual=0` 与 `D3-get-unchanged`/`D5-get-unchanged` 红；I2（恢复 fork `pdeathsig`/`childSubreaper` 继承）⇒ `FAIL F2-fork-pdeathsig-cleared expected=0 actual=10`、`FAIL F3-fork-subreaper-cleared expected=0 actual=1`；均 `cp`+md5 还原、重建回绿（md5 一致、私有源树 clean）。
**修改文件**：`sim/gem5/patches/src/arch/dadao/{process.hh,se_workload.cc}.patch`（私有源树 `make_patch.py` 重导出，幂等复跑 0 written / 118 unchanged (skipped)，`series` 118 不变，版本未升）、`tdd/tools/se/{prctl_probe.c,check_se_prctl.py}`（新增跨引擎探针/驱动）、`sim/gem5/changelog.md`、本任务书。
**验收结果**：私有源树构建 `build_gem5.py --jobs 32` rc=0；`check_patch_tree`（私有源根 555 patches 0 problem）与 `--source-state gem5` content=OK；`make_patch` 0 written；`check_index_blobs`/`check_component_changelog`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check` rc=0；`make -k check` L1 rc=2 失败项为 `check-patch-tree` 4 problem（共享源树 gem5 未同步本任务补丁，主会话合并后 replay 会绿）；`check-milestones-fresh` 已 PASS（主会话派单后台账已更新）；其余 L1 全绿）。证据脚本主工作树拒绝 rc=2；变更集=未提交∪分叉点..HEAD 为 6 个声明文件；未写共享源/构建/安装根，未 commit/push。
**新发现/坑**：① 当前内核 `PR_SET_DUMPABLE` 与 `task_exec_state` 语义：`TASK_DUMPABLE_OFF/OWNER=0/1` 之外 `-EINVAL`；`exec_state` 在 CLONE_VM 共享、非 CLONE_VM fork 继承；`childSubreaper` 属 `signal_struct`（CLONE_THREAD 共享、fork 新实例 false、execve 保留）；`pdeath_signal` 在 `copy_process` 对所有 clone 清零、execve 保留（secureexec 除外）。② qemu-user 对 guest ELF 的 `execve` 返回 `ENOEXEC`，execve 保留对照仅取 host 与 gem5 两引擎（驱动已注明）。③ 原 `ThreadState` 存 `dumpable`/`childSubreaper` 导致线程间不共享，已一并移到 `Process`。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`se_workload.cc::doPrctl`（DUMPABLE 校验与 GET、PDEATHSIG、CHILD_SUBREAPER 值规范化）、`doCloneThread`/`doClone`/`doExecve` 的 `pdeathsig`/`childSubreaper`/`dumpable` 继承路径、`process.hh` 字段归属与注释、`prctl_probe.c`/`check_se_prctl.py` 断言可达 FAIL 与跨引擎 oracle、证据脚本与补丁导出。

**判决**：通过（finding 全部已修；无未修项）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `PR_SET_DUMPABLE` 接受 2（应为仅 0/1） | ✅已修 | 条件改为 `arg2 != 0 && arg2 != 1`，失败不写状态 | 旧 gem5 实测 `D3-set-2-einval` 红；注入 I1 回退后 `D3-set-2-einval`/`D3-get-unchanged` 红、还原回绿 |
| F2 fork 子进程继承 `pdeathsig`/`childSubreaper` | ✅已修 | fork 路径不再拷贝 pdeathsig、新 `Process` 默认 `childSubreaper=false`；execve 仍保留二者 | 探针 `F2`/`F3` 绿；注入 I2 恢复继承 ⇒ 两项精确红、还原回绿 |
| F3 clone 线程/进程继承边界与进程级属性 | ✅已修 | `pdeathsig` 留在 `ThreadState` 且 clone（含线程）不拷贝（默认 0）；`dumpable`/`childSubreaper` 移到 `Process`（CLONE_THREAD 共享、fork 继承 dumpable、fork 重置 subreaper、execve 保留） | 探针 `T2`/`T8`/`T9`/`T10` 与 host/qemu 逐行一致 |
| F4 测试独立 oracle 与 qemu execve 限制 | ✅已修 | 新增跨引擎探针与驱动，host 作 oracle，execve 子项仅 host/gem5（qemu-user 返回 `ENOEXEC` 已在驱动注明） | 驱动 30/30 checks passed、三侧 42 条共享断言逐行一致、host/gem5 exec 6 条一致 |
| F5 注释/路径/格式合规 | ✅已修 | 注释只留事实约束、无任务号/运行期路径；补丁经 `make_patch` 重导出、`series` 不变 | §9 与门控 rc=0；证据脚本默认+注入绿、主工作树拒绝 rc=2 |

### 第 1 轮 architect 提交 + 文件集审核

**档位**：WIP（reviewer 尚未验收，状态 `待验收`）。
**提交**：`b0b531176b67c46e7532a5f22eec5ce070b0c015`（`WIP: m24-gem5-012 修复 gem5 prctl 语义与 fork 继承`；rebase 到 master `fab256b5db564efbfd48860334f03223158ea37c` 后，rebase 前为 `656aea4f438dc5a313d611f21dd1c333df2bc26b`，6 文件内容等同）。
**文件集对账**：显式 staging 6 文件（`process.hh.patch`/`se_workload.cc.patch` + 新增 `tdd/tools/se/{prctl_probe.c,check_se_prctl.py}` + `changelog.md` + 本任务书）与完成区「修改文件」逐项一致；无漏提/多提/越界；变更集即这 6 文件。
**受管清单**：`tdd/.manifests.toml` 无顶层 `files`/`subdirs` 亦无 `tools` 子树 ⇒ `tdd/tools/se/*` 不在清单双向集合管控内，新增无需登记；`sim/.manifests.toml` 为 component 级（patch_dir/patch_series），补丁为修改、`series` 118 不变 ⇒ 无需登记；`check_manifests_guard` PASS（10 清单/受检 10 目录/子树 6）。
**关键核验**：
- 语义：`PR_SET_DUMPABLE` 仅 0/1 其余 `-EINVAL`；`dumpable`/`childSubreaper` 移入 Process（CLONE_THREAD 共享、fork 继承 dumpable、fork 子进程 subreaper=false/pdeathsig=0、execve 保留三者）；`pdeathsig` 留 ThreadState（doCloneThread 重置 ThreadState ⇒ 默认 0）。与 Linux task_struct/signal_struct/mm 语义一致，未改 execve 保留等合法行为。
- 补丁：私有源 `check_patch_tree` 555 patches OK、`--source-state gem5` content=OK（HEAD=32a126ee2ec7 count=1 clean=True expected=1）；`check_index_blobs` 403 new-file OK/152 modification skipped；`series` 118 不变、版本未升。
- 门控：`check_knowledge_refs` PASS（0 悬空 `.work/**`）、`check_component_changelog` PASS、`check_task_number_refs --check` PASS。
- 测试：host Linux 独立 oracle，probe 断言可达 FAIL，注入 I1/I2 红→cp+md5 还原回绿（证据落运行期目录；未重跑 gem5 全量构建，符合架构师边界）。
**台账红线（非交付缺陷）**：`check-milestones-fresh` 4 项红（本任务任务书=待验收 vs 台账=待开始，及 R1 本任务+并发两任务台账未随派单移入「进行中」），由主会话收尾处理；架构师不改主台账。

### 第 1 轮 reviewer 验收

**判决**：Accepted（F1–F5 为文档/范围外/测试质量 finding，非阻断）。

**重跑记录（真实命令/输出/退出码）**：
- `python3 sdd/flow/check_patch_tree.py`（共享源根）rc=1：`check-patch-tree: 4 problem(s)`（gem5 `process.hh`/`se_workload.cc` 的 HEAD diff 与 index blob 4 项；共享源树未同步本任务补丁，主会话合并后 replay 会绿）。`DADAO_SOURCE_ROOT=<运行期私有源根> python3 sdd/flow/check_patch_tree.py` rc=0：`14 patch set(s), 555 patches OK`；同参数 `--source-state gem5` rc=0：`gem5: OK HEAD=32a126ee2ec7 count=1 clean=True expected=1 content=OK`。
- `make -k check` rc=2：失败项为 `check-patch-tree`（上述 4 problem）；`check-milestones-fresh` 现 PASS（待开始1/进行中7/已验证115）。与完成区“仅 check-milestones-fresh 4项”不一致，见 F1。
- 仓库根执行运行期证据目录内的 `run.sh --default` rc=0：`checks=30 failed_checks=0`；`make-patch: 0 written, 118 unchanged (skipped)`；`14 patch set(s), 555 patches OK`；`content=OK`；驱动 `30/30 checks passed`，host/gem5/qemu 各 42 条共享断言、exec 各 6 条逐行一致；主工作树执行同脚本 rc=2（`refusing to run in the main worktree`）。
- 仓库根执行运行期证据目录内的 `run.sh --inject` rc=0：`checks=33 failed_checks=0`（I1 `D3` 红、I2 `F2/F3` 红→cp+md5 还原→重建回绿）。
- 独立注入（非 engineer 两路）：改 `PR_GET_DUMPABLE` 返回 `dumpable+1`，`build_gem5.py --jobs 32` rc=0，驱动 rc=1 `26/30 checks passed`（`FAIL D1-get-1 expected=1 actual=2` 等 8 条 dumpable FAIL）；`cp`+md5 还原（md5 `8e4af225f52c0f24c3344d5813e1602b` 一致、私有源 clean），重建 rc=0，驱动 rc=0 `30/30 checks passed`。
- host oracle：独立编译 `prctl_probe.c`（cc rc=0），host `check` 42 PASS/0 FAIL/`SUMMARY fails=0`，`exec` 6 PASS/`SUMMARY fails=0`。
- 静态门控：`check_knowledge_refs`/`check_component_changelog`/`check_manifests_guard`/`check_index_blobs`/`check_dirs`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0（`check-index-blobs` 403 new-file OK/152 modification skipped）。
- 补丁：`check_index_blobs` rc=0；index hash 重算 `50787b8796a2f2d0363d37788c5d3ef22ef29f3d`/`0b2828a405ef9f719938bd13c0a2a0dffa0c534f` 与补丁头匹配（367/8859 行）；`series` 118 行；版本/spec/contracts/qemu/llvm/linux 无改动。

**约束核验**：变更集=未提交 ∪ `BASE..HEAD` 6 文件，与完成区一致；验收前 `git status --porcelain -uall` 空，写入本记录后为：

```text
 M .tao/tasks/M24/m24-gem5-012-修复gem5-prctl语义与fork继承.md
```

`git diff --name-only BASE..HEAD`：

```text
.tao/tasks/M24/m24-gem5-012-修复gem5-prctl语义与fork继承.md
sim/gem5/changelog.md
sim/gem5/patches/src/arch/dadao/process.hh.patch
sim/gem5/patches/src/arch/dadao/se_workload.cc.patch
tdd/tools/se/check_se_prctl.py
tdd/tools/se/prctl_probe.c
```

`git rev-parse HEAD`=`5b92a88766eca622dafa7875c2c8184d52a870f6`、WIP=`4c34b682d973eb70f4cd0f8732e701b9cb375b81`、BASE=`8861aa9d5c30a5fefde6785e705b2974c6b3f68d`；未写共享源/构建/安装根，未 commit/push，未用 checkout/restore/stash；新文件无任务号/日期/人名。

**非阻断 finding**：
- F1 完成区“make -k check 仅 check-milestones-fresh 4项”与现场不一致（现场失败项为 check-patch-tree 4 problem，milestones-fresh 已因主会话更新台账转绿）；文档数字待收尾修正。
- F2 任务书 architect 段提交号 `656aea4f438dc5a313d611f21dd1c333df2bc26b` 为 rebase 前 WIP，当前 WIP/HEAD 为 `4c34b682d973eb70f4cd0f8732e701b9cb375b81`/`5b92a88766eca622dafa7875c2c8184d52a870f6`，6 文件内容等同；文档级。
- F3 changelog/注释“Linux … execve 保留 dumpable”与 Linux execve 重置 dumpable 不符（host 6.8/Linux 7.2 均重置）；实现按任务书保留，CLONE_VM 非线程 dumpable 共享未覆盖，属范围外；建议收尾改措辞或另立任务。
- F4 完成区“2 written / 118 unchanged”与现场 `0 written, 118 unchanged (skipped)` 不一致（初次导出/幂等复跑差异）。
- F5 探针 T5–T7 线程 prctl 失败时 errno 在主线程求值，失败信息可能不准（断言仍可达 FAIL）。
**判决**：Accepted。

### 第 1 轮 architect 交叉复核

**判决**：确认 reviewer Accepted（无遗漏关键验收项、无约束违反、判决不过严不过松）。

**关键核验**：
- 变更集 `git diff master...HEAD` = 6 文件，与完成区「修改文件」一致；未提交 diff 仅本任务书（reviewer 验收记录 + 本复核记录）。
- 提交：rebase 后 `b0b531176b67c46e7532a5f22eec5ce070b0c015`（6 文件修复）+ `91b36a5f3166133ba323a1b62b812908170f46bd`（审核记录），基于 master `fab256b5db564efbfd48860334f03223158ea37c`。
- 补丁语义复读：`PR_SET_DUMPABLE` 仅 0/1 其余 `-EINVAL`；`dumpable`/`childSubreaper` 移 Process（CLONE_THREAD 共享、fork 继承 dumpable、fork 子进程 subreaper=false/pdeathsig=0、execve 保留三者）；`pdeathsig` 留 ThreadState（clone 线程默认 0）。补丁注释无「execve 保留 dumpable」错误表述（dumpable 注释仅写 fork 继承 + CLONE_THREAD 共享）。
- 私有源 `check_patch_tree` 555 patches OK、`--source-state gem5` content=OK（HEAD=32a126ee2ec7 count=1 clean=True）；`check_index_blobs` 403 OK；`check_manifests_guard`/`check_knowledge_refs`/`check_component_changelog`/`check_task_number_refs --check` 复跑 rc=0。

**F1–F5 处置（文档级/范围外/测试质量，非阻断，按 reviewer.md §6.5 由 architect 收尾改）**：
- F1（完成区/changelog 写「make -k check 仅 check-milestones-fresh 4 项」与现场不符）：已改为「失败项 check-patch-tree 4 problem（共享源树未同步，合并后 replay 会绿），check-milestones-fresh 已 PASS」。
- F2（architect 段提交号为 rebase 前 `656aea4f…`）：已改为 rebase 后 `b0b531176b…`（6 文件内容等同，保留 rebase 前号）。
- F3（execve 保留 dumpable 与 Linux 重置不符 + CLONE_VM 非线程 dumpable 共享未覆盖）：changelog 措辞已改「当前实现 execve 亦保留 dumpable，与 Linux 普通 execve 重置为 1 不符，待 m24-gem5-013 对齐」；语义修正与 CLONE_VM 共享口径归 `m24-gem5-013`（已立册）。
- F4（完成区「2 written」vs 现场「0 written (skipped)」）：已改为「幂等复跑 0 written / 118 unchanged (skipped)」。
- F5（探针 T5–T7 线程 errno 诊断路径不准，断言仍可达 FAIL）：归 `m24-gem5-013`（已立册）。
- 未改补丁/测试/语义；`sim/gem5/changelog.md` 仅措辞修正。
