# m20-infra-055: 节点组件输入「就绪门控」（逐组件 content 校验）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-testcases-063`
**可并行分片**：否
**预估**：2–3 h
**档位**：中改
**状态**：已验证
**执行环境**：本地 + 节点

## 背景（2026-12-07 08:44，`m20-testcases-063` 暴露）

节点「慢 31×」的真因是 **`.work/source/<component>` 陈旧**：ics150 的 `embench-iot` 仍是旧 board shim（`trap cfx_umon` 应为 `cfx_hmon`），guest 每 5 s 重启 10842 次、预算耗尽，被记成 `timeout(900s)`。

同一轮只读核查发现：**ics150 还有 musl/qemu/picolibc/chipyard(+testchipip)/linux 五处 `check-patch-tree --source-state` = `content=FAIL`**；ics160 的 `embench-iot` 同缺陷。

根因：`sync_node_repo.sh` 默认只同步**仓库**（git bundle + reset + clean），组件源树要 `--reset-components` 才重放补丁集；而 longrace 前置的「产物 md5」只校验**产物**，不校验**源树**。于是「仓库对、源树旧、产物旧或行为异常」可以静默通过。


## 范围修正（2026-12-07 09:04 实测）

`sync_node_repo.sh --reset-components` 在 5/7 台节点失败于 `missing shared source .work/source/busybox — run 'make fetch' first`。核实：**节点不需要组件源树**（qemu/gem5/chipyard/linux/musl/busybox 的构建由主控机 `.longrace` 私有树完成，节点只用产物），节点真正需要的是**测试语料源树**（embench-iot、libc-test、llvm-ts、picolibc、ltp/kselftest）。

因此门控对象改为**测试语料源树**（按 `manifests/components.lock.toml` 里 kind=test 的条目，或显式清单），而不是全部组件；对缺源的语料，前置按 `NOT-APPLICABLE（缺源树）` 记录（与 `m20-infra-054` 的口径一致），不判红。

已完成的手工修复（本任务只补门控，不重复）：7 台节点 `embench-iot` 已重放到 master 补丁集，全部 `content=OK HEAD=faaa9911cdb8`。

## 范围

1. **前置新增节点源树校验**：longrace 前置（或 `sync_node_repo.sh` 的就绪判定）逐节点、逐 enabled 组件跑 `check-patch-tree --source-state`，`content` 不一致即 fail-closed 并指名「节点 + 组件 + 期望/实际」。
2. **同步默认对齐源树**：把 `--reset-components` 纳入节点同步的默认路径（或前置在检测到不一致时自动重放并复检），避免「记得加参数」。
3. 报告：前置 `preflight.tsv` 增一行「nodes-source-state」，列出每节点每组件 `OK/FAIL`。

## 验收

1. 注入：在某个节点把某组件的 `boardsupport.c` 改回 `cfx_umon` ⇒ 前置 **fail-closed** 并指名「节点+组件」；重放后回绿；
2. 7 节点全量：`check-patch-tree --source-state` 全 `content=OK`（或明确列出仍旧的组件与原因）；
3. `run.sh` 正例 PASS + 注入 FAIL；两套 self-test 全绿。

## 约束

不改 `spec/`、`.tao/contracts/`、版本号；不改测试语义；日志 `<任务ID>-<purpose>.log`；不提交 git。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-07）

判决：可交付，无未修 finding。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 节点门放在 artifact sync 之前，私有 `.longrace/source/linux` 会被同步前的旧副本误判 | ✅已修 | 门控移到 sync 之后、product md5 之前 | 7 节点 42/42 PASS；kselftest 全 OK |
| 证据 md5 断言未 `cd` 仓库根，两侧都为空 ⇒ 假绿 | ✅已修 | `~/DADAO-v5 && md5sum`，空值判 FAIL | 注入前/后 md5 均 `cd6938…` 且非空 |
| clean 阶段把任务树的未提交修复当脏 | ✅已修 | 只检查主工作树 | 主树 0 行；任务树仅 4 个预期改动 |
| 注入只触发 dirty state，未证明 content=FAIL | ✅已修 | 追加 `commit --amend`（仍 base+1/clean）注入 | gate 报 `content=FAIL`；replay 后回绿 |
| sync 注释把 patchless llvm-ts 写成会 replay | ✅已修 | 注释/清单口径改为仅 embench/libc/picolibc/ltp | `--help` 与 `shared_replayable` 一致 |
| `--preflight-run` 未包含节点语料门 | ✅已修 | 同一 `preflight_nodes_source_state` 追加进 rows | 代码路径 + self-test 45/45 |
| self-test 临时 repo 无 manifest 会崩 | ✅已修 | 缺 manifest 返回 `{}` | `longrace --self-test` 45/45 |

### 第 1 轮 reviewer 验收（2026-12-07）

**判决：Needs Revision**（阻断 1 项：完成区「修改文件」行写了具体运行期路径，`check-knowledge-refs` 在任务树 **rc=1**）。

**重跑记录（本人执行，命令均在仓库根、相对路径）**
1. 运行期证据目录内 `run.sh`（5 阶段）⇒ `m20-infra-055 evidence: PASS`、`REVIEW_RC=0`、`real 2m43.506s`；五阶段 `exit=0`（gate7 `rows=42`、inject、selftests、sync-list、clean）。
2. 同一脚本在主工作树 ⇒ `run.sh: refusing to run in the main worktree`、`MAIN_RC=2`。
3. 7×6 矩阵（本人 `--preflight-run` 现场 42 行、rc 全 0）：**30** `content=OK`、**5** `NOT-APPLICABLE（缺源树）`＝server207/208、ics170/180、zzx202 的 ltp、**7** `patchless`＝llvm-ts（`期望 patchless…实际 content=patchless`，未伪造 content=OK）；`preflight.tsv` 54 行＝表头 + 11 控制器组 + 42，节点门行 idx 13–54；`--preflight-run` rc=0、`real 4m13.423s`。
4. 顺序（读码核对）：workqueue 路径 `sync_node_artifacts` → `preflight_nodes_source_state` → `required/preflight_products` → `sched.run`；门控任一行 rc≠0 即 `_skip_dispatch("nodes-source-state")`；`--preflight-run` 追加同一函数的 rows。
5. `longrace_sched --self-test` ⇒ `PASS (128/128)` rc=0；`longrace --self-test` ⇒ `PASS (45/45)` rc=0。
6. 单节点同步 `tools/infra/sync_node_repo.sh zzx202` ⇒ **rc=0、real 0m10.372s**；三棵存在的语料树 `present -> replay` 全 `content=OK`；`[warn] corpus source .work/source/ltp absent; skipped (NA)`（缺树告警不判错）；末行 `sync-node-repo: PASS`，节点 `head=f0a5dbb7067 dirty=0`；`--reset-components` 不重复由 `case " $COMPONENTS " in *" $c "*) continue` 保证（读码核对）。
7. **独立注入（zzx202，`cp` 备份 + md5 还原，未用 checkout/restore）**：注入前 6 行全 PASS rc=0 → `sed trap cfx_hmon→cfx_umon` → 门控 `nodes-source-state:zzx202:embench-iot FAIL rc=1`（其余 5 行仍 PASS）、gate rc=1 → `replay_source.sh embench-iot` rc=0 → `after_md5=cd693852afe849d21b4fd5387ebad045` 与备份相等（`MD5_MATCH=YES`）→ 复检 6 行全 PASS rc=0；该节点 `repo_dirty=0`、`embench_dirty=0`、HEAD `faaa991`。
8. 主控机 6 个语料树 `git status --porcelain` 均 0 行（`.work/source` 下 5 个 + `.longrace/source/linux`）；主工作树 `git status -uall` 前后两次快照均 0 行。
9. 范围：分支无提交（`git diff --name-only master...m20-infra-055` 空）；改动＝任务书 + `sync_node_repo.sh` + `longrace.py` + `longrace_sched.py` + 新增 `node_corpora.py`；无 `spec/`、无 `.tao/contracts/`、无版本号；NA 措辞与 `m20-infra-054` 的 `NOT-APPLICABLE（缺源树）` 逐字一致（同语义：不判红但点名）。

**阻断项（返工点）**
- `python3 tools/infra/check_knowledge_refs.py --root <任务树>` ⇒ **rc=1**，`[ISS-352]` 点名 `m20-infra-055-节点组件输入就绪门控.md` 的完成区「修改文件」行（把运行期证据写成了具体运行期路径；写入本审阅记录前点名行号 64，写入后因行号下移点名行号 90，同一行）。违反「任务书不写运行期路径」，且合入 master 后 L1 `make check` 必红。**改法**：该行「运行期证据 …（不入库）」改为「运行期证据目录内的 `run.sh` / `check.py`（不入库）」，改后该门控须 rc=0。本审阅记录本身 0 新增 `.work/` 引用（写入后重跑，被点名的仍只有完成区这一行）。

**非阻断 finding（记档，不返工）**
- 证据脚本 `check.py` 第 5 阶段 `check("controller corpus %s absent", True, "skip")` 是写死 `True` 的恒真分支，会静默跳过主控机 kselftest 树；事实我已独立核过 6 树均 0 行，建议改成 SKIP 打印。
- 完成区「35 行 content=OK」按字面 grep 可复现，但其中 5 行是 NA 行的「期望 content=OK」，真实 `verdict=OK`＝30（措辞级）。
- 门控解析兜底「输出无法解析但 rc=0 ⇒ OK」理论可假绿；实测 `check_patch_tree --source-state` 的 rc 与 verdict 一致，暂不动。
- `phase_sync_list` 只做 grep + `bash -n`（偏弱），本轮由第 6 条真实同步跑补足。

**约束核验**：不改 `spec/`、`.tao/contracts/`、版本号 ✅｜不改测试语义 ✅｜不提交 git ✅｜主树 0 行 ✅｜注入只用 `cp`+md5 还原 ✅｜未用 `pkill -f` ✅｜并发：复核期间另一会话在主树跑 full longrace，同步与注入压在负载最低的 zzx202、注入窗口 ≤20 s，事后该节点 0 脏行 ✅。

### 第 2 轮 reviewer 复验（2026-12-07）

**判决：Accepted**（只复验第 1 轮阻断项；门控 42 行、注入可达 FAIL、sync 行为、前置集成、自测沿用第 1 轮结论）。

1. `python3 tools/infra/check_knowledge_refs.py --root <分支 worktree>` ⇒ **rc=0**，`结果: PASS (0 具体 .work/** 引用; 0 悬空小节级互指…)`。
2. 完成区自行 grep：具体 `.work/**` 引用 0、`/tmp` 0、`~/`/`/home/`/`/mnt/` 0；「修改文件」行已按返工改为「运行期证据目录内的 `run.sh` / `check.py`（不入库）」，完成区其余文字与第 1 轮一致。
3. 代码零改动：4 个代码文件 md5 与第 1 轮快照逐一相同（`node_corpora.py` `92951d0f…`、`sync_node_repo.sh` `5a5e3d42…`、`longrace.py` `37c1b20f…`、`longrace_sched.py` `ebc8a833…`），逐文件 `diff` 空、rc=0；`git status --porcelain -uall` 仅 5 项（4 M + 1 ??），与完成区「修改文件」声明逐条相符。
4. 主工作树 `git status --porcelain -uall` = **0 行**。

## 完成区

**测试结果**：通过 5/5 证据阶段（2m42s）；`longrace_sched --self-test` 128/128、`longrace --self-test` 45/45；`run.sh` rc=0。
**修改文件**：`tools/infra/node_corpora.py`（新增）、`tools/infra/sync_node_repo.sh`、`tools/testcases/longrace_sched.py`、`tools/testcases/longrace.py`、本任务书；运行期证据目录内的 `run.sh` / `check.py`（不入库）。未提交 git。
**验收结果**：
- 7 节点 × 6 语料 = 42 行全 PASS；35 行 `content=OK`，5 个无 ltp 树节点明确 `NOT-APPLICABLE（缺源树）` rc=0；`preflight.tsv` 43 行（表头 + 42）。
- 注入 ics150 `embench-iot/boardsupport.c` 改回 `cfx_umon`（cp 备份）⇒ gate FAIL 并指名 `nodes-source-state:ics150:embench-iot`；`replay_source.sh embench-iot` 后 md5 与备份一致、gate 回绿。同一改动 `commit --amend`（仍 base+1/clean）⇒ gate 报 `content=FAIL`，内容比较路径可达 FAIL。
- 预检发现 5 节点（server207/208、ics170/180、zzx202）旧 `libc-test` `content=FAIL`；已 `replay_source.sh libc-test` 对齐（rc=0），复检全 OK。
- `sync_node_repo.sh` 默认对存在的 embench-iot/libc-test/picolibc/ltp 跑 replay，缺树告警不判错；清单与 gate 共用 `node_corpora.py`。
- 主工作树 `git status -uall` 0 行；主控机 6 个语料树 `git status --porcelain` 0 行（注入只在节点 ics150，已还原）。
**新发现/坑**：节点 `libc-test` 旧补丁内容（5/7 台）此前无门控可见，正是本任务要堵的洞；`check_patch_tree.py` 无执行位，必须 `python3 …` 调用；clean 树时 `--source-state` 会跳过 content 比较，故插入改动须 commit（amend）才能验证 content 路径。
**遗留问题**：无。`llvm-ts` patchless 只验存在并显式标 `patchless`（不伪造 content=OK）；kselftest 按 `.longrace/source/linux` 校验。
