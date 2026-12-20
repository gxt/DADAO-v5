# m24-infra-036: 修复后复跑 L1/L2/L3 与 longrace 收尾验证

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-034`（已合入）、`m24-testcases-019`、`m24-infra-035` 合入并 replay/构建；本任务等其完成后执行
**可并行分片**：否（共享门控/长跑/节点）
**预估**：≤4 h（用户 2026-12-20 14:31 补充：加入 FPGA 上板 wuming/wuqing × inst/fuzz/Linux-shell，剩余总工作 ≤4 h；含按需重建当前 RTL 的 FPGA bit；不重跑 full longrace）
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：已验证
**执行环境**：本地 + 板 + 构建节点（Vivado；远程 JTAG 烧录）

## 背景

`m24-infra-034` 与后续修复（`m24-testcases-019` longrace 成员状态/预构建软链；`m24-infra-035` L3 门控/副作用）合入后，需要重新跑 L1/L2/L3 与 longrace **代表子集**（用户 2026-12-20 裁定：修复后不重跑完整 longrace，只跑其中一部分确认无误即可），确认 `make check-full` 默认预检与 longrace 规则/节点状态无工具红（既有基线红按 diff 判据逐行归因），并把节点同步到最终 master，形成 M24 收尾前的最新验证证据。

## 目标 / 范围

1. 确认依赖任务合入、共享源树 replay 与 L1/L2 状态（如 `m24-testcases-019`/`035` 改工具/构建入口则按任务书复核共享重建影响；必要时重建受影响产物，保持 freshness 全 PASS）。
2. 运行：
   - `make check`（L1，应全绿；无陈旧目录/私有目录）；
   - `make check-modules`（L2，含 QEMU unit regressions smoke；≤300s）；
   - `make check-full`（L3，默认入口应不再 REFUSED/DRIFT；记录 21 成员结果、运行时间/节点/报告；既有 check-lit 基线红逐行归因；`unit/full`/`tset/m6-integration`/`balance_status` 按 035 修复结果核验）；
   - **longrace 代表子集（不重跑完整 longrace，用户 2026-12-20 裁定）**：按 `tdd/tools/longrace.py` 现有能力选择并运行代表成员/用例子集，覆盖：① `m24-testcases-019` 修复的成员状态规则面（至少 `libc-test`/`llvm-ts` 相关成员/驱动 rc=1 blocked/known-fail 场景，及对照至少 1 个正常 PASS 成员）；② `m24-testcases-019` 修复的预构建/组件复制软链面（`longrace --prebuild` 或相应 chipyard-sim 复制路径验证无 `.work` 引用）；③ 跨引擎/跨套件至少 1–2 个代表例（如 qemu/gem5/chipyard 之一），记录子集选择、输入绑定（commit/产物 md5/工具链 build-id）、真实 rc/成员 verdict/报告路径与结论；不得以子集通过宣称全量通过；若子集出现真实失败/新红项按规则记录/披露/当日立任务；
   - 7 节点 `sync_node_repo.sh` 同步到最终 master（`DADAO_NODES=...`）并核 head/dirty/preflight；必要时 `sync_node_artifacts.sh` 校验一致性。
3. **FPGA 上板（用户 2026-12-20 14:31 补充，必须覆盖）**：
   - 确认当前硬件/已有 bit 与最新 RTL 输入一致性；不一致则用既有 `hdl/board-genesys2` 流程与构建节点并行
     重建 wuming/wuqing 各自 Tiny（inst/fuzz）与 Vast（Linux）当前 RTL bit（记录 payload/gen/bit md5 与输入绑定，不得用旧 bit 冒充当前 RTL）；
   - Genesys2 板上分别测 wuming 与 wuqing：`tdd/inst` 板级（`board_inst_run.py`，可用 `board_inst_subset.txt` 固定子集/固定 seed）
     与 `tdd/fuzz --engine board`（固定 seed，可用小 count），记录命令/rc/通过数/失败数/bit 与 payload md5/attempts；
   - wuming/wuqing 两核分别经既有 FPGA Linux 流程启动内核到 guest `/bin/sh` 并执行简单脚本（`board_linux_run.py --mode script` 或等价简单套件），记录真实启动/输出/退出码；
     全程经 `fire` 远程 JTAG 烧录、板锁 `board.lock` 串行、不物理上下电/拔插/复位、不干扰其它会话。
   - 总剩余工作 ≤4 h：优先保证上述 FPGA 四类测试与两核 Linux shell；遇超时/阻塞保留日志/EXIT 并如实披露，不得静默跳过或虚报。
4. 证据脚本 `run.sh` 落运行期证据目录内（默认+注入≥2路：如篡改 freshness/L3 判据/报告/成员实现→检查 FAIL→`cp`+md5 还原回绿；主树拒绝 rc=2；变更集口径）；长跑按 §4 输入绑定+抽样+反例（reviewer 不全量重跑，长 FPGA 证据可复用日志+输入绑定+抽样+独立反例，不要求重烧）；完成区≤30行、无运行期/宿主路径；第1轮自审写任务书；`**状态**`改`待验收`；不 commit/push；不改源码/补丁/spec/contracts/版本/长跑口径；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用裸 `flock` 包 make。

## 验收标准

1. L1 全绿；L2 rc=0；L3 默认 `make check-full` 不再预检 REFUSED/DRIFT，成员结果与既有基线归因清晰（新红=0 或已处置）；longrace 按用户裁定只跑代表子集（覆盖 019 成员状态规则/预构建软链面 + 跨引擎/套件代表），确认 6 成员类规则误红不再出现/子集结果可解释、无未分诊新问题（不宣称全量 longrace 通过）；节点同步最终 master 且 preflight PASS。
2. FPGA：wuming/wuqing 两核各自当前 RTL bit（输入绑定 bit/gen/payload md5，不用旧 bit 冒充）上板完成 `tdd/inst` 与 `tdd/fuzz`（板级 runner、固定子集/seed、真实 rc/通过数/attempts/日志），并两核各经 FPGA Linux 流程启动到 guest `/bin/sh` 执行简单脚本（真实输出/退出码）；无物理上下电/拔插/复位；4h 内完成或如实披露限时未完成项。
3. 证据/门控/证据合规；无越界/版本改动；完成区/自审格式合规。

## 约束

- 允许改：本任务书、运行期日志/证据/构建产物（含 FPGA bit 构建/板级运行期目录）；不改源码/补丁/spec/contracts/版本/长跑预算与成员口径；不 commit/push；不物理硬件操作（上下电/拔插/物理复位；远程 JTAG 烧录与板锁串行按既有工具）；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock` 包 make。
- 板测串行占用 `board.lock`，不干扰其它会话；构建节点按 `remote.py status`/磁盘前置使用。

## 完成区

**测试结果**：L1 最终 `make check` rc=0；L2 `make check-modules` rc=0（wall 43.8s ≤300s，paths_red=0/smoke_red=0）；L3 默认 `make check-full` make rc=2（run.log exit marker rc=1，wall 660.0s，8 主机 toolchain consistent 8/8、无 REFUSED/DRIFT，21 成员仅 `unit/full` rc=2 为既有 check-lit 225/226 基线 `data-directive-unique-set.s`，`tset/m6-integration` rc=0（ir-lli 20/20+EmBench 38/38），balance 实测 ratio 16.5647>2.0 status=fail 见遗留；install-host `install_stage unchanged`/`build-builtins up to date`，clang/ld/llc/mc/lit/qemu/picolibc/builtins/lli stat 不变，kernel 默认 defconfig+vmlinux 恢复 PASS，freshness PASS）；longrace 代表子集：self-test 69/69 rc=0、static `--only-member` 2 成员 PASS（38+38 cases）、rule-face 11/11 PASS（libc/llvm 三引擎 rc=1 BLOCKED 与 known-fail/PASS、static+workqueue）、2026-12-20-01 离线复算 26 成员 6 处变化（5 BLOCKED/1 TIMEOUT，FAIL=0）、真实 chipyard-sim prebuild rc=0（47.8s，运行期工作区无 `.work` 引用、硬裁定 3 探测拒绝 `.work` 软链）；7 节点同步最终 master `10879aeac` clean，node corpus preflight 42/42 PASS、live status 7/7 PASS。
**FPGA**：当前 RTL（HEAD `9b78673bd`）Wuqing 两配置 bit 建成并绑定：Tiny md5 `2c7092ac…` WNS +0.593 0 failing（payload 3b83edde9b91）、Vast md5 `cf9d0d9f…` WNS +0.042 0 failing（payload a96a3d42fbe6）；Wuqing 上板 inst 16/16 PASS（81.8s）、fuzz 10/10×repeat2 PASS（60.6s, seed 24037）、Linux shell 4/4 PASS guest_exit=7（attempts=1，wall 1149.7s，total_write 938.3s）。当前 RTL Wuming Tiny/Vast 综合实现暴露 50MHz 时序失败（Tiny 首轮 WNS −5.634；Vast 中间 WNS −4.031），Explore/RuntimeOptimized 轮次在 4h 内未收敛出 bit（已保留日志/阶段快照）；Wuming 上板按限时用既有旧 RTL bit（Tiny `4d7755ef…`=m22-chipyard-012、Vast `d05fb2a5…`=m22-linux-003）并明确标注**非当前 RTL**：inst 16/16 PASS（80.4s）、fuzz 10/10×repeat2 PASS（57.9s, seed 24036）、Linux shell 4/4 PASS guest_exit=7（attempts=1，wall 1168.0s，total_write 938.0s）。全程经烧录机远程 JTAG、板锁 inode 24818868 串行、无物理上下电/拔插/复位。
**修改文件**：仅本任务书（无源码/补丁/spec/contracts/版本/其它任务书改动）。
**验收结果**：运行期证据目录内 `run.sh --default` rc=0；`run.sh --inject` rc=0（4 路：成员规则/硬裁定 3/L3 报告/freshness 注入红→`cp`+md5 还原回绿；主树拒绝 rc=2；变更集仅本任务书）；门控 `check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-task-number_refs --check`/`check_milestone_residue --check`/`check_run_artifacts` 全 rc=0；L1 最终日志 rc=0。
**新发现/坑**：① 当前 master RTL 的 Wuming 50MHz 时序严重失败（Tiny/Vast WNS −5.6/−4.0），与 m24-chipyard-003 what-if +1.917 不符，需当日立任务分诊 RTL/约束并重建当前 RTL bit；② L3 balance measured ratio 16.56 fail：ics160 仅分到单例 arch-chipyard 用例（纸面 120s 实测 10.43s），server208 123 用例 172.8s，阈值 1.2/2.0 未放宽，属既有 advisory 红待阈值/成本表口径裁定；③ `check-temp-dirs` 清理了 019 reviewer 遗留与 L3 K 门控遗留临时目录；④ 真实 longrace prebuild chipyard-sim 复制耗时 47.8s 且无 `.work` 引用。
**遗留问题**：当前 RTL Wuming Tiny/Vast bit 未在 4h 内建成、Wuming 三板上测试使用旧 RTL bit（明确披露，非当前 RTL 验证）；当前 RTL Wuming 50MHz 时序失败与 L3 balance fail 需当日立任务/用户裁定；`unit/full` check-lit 225/226 基线保留；按用户裁定未重跑 full longrace（仅代表子集）。

## 审阅记录

### 第 1 轮 engineer 自审

**范围**：任务书、证据脚本（run.sh/check_l3.py/check_freshness.py/check_prebuild.py/rule_face.py/recompute.py/check_longrace_subset.py/check_nodes.py/node_preflight.py/check_fpga.py/fpga_board.sh）与全部运行期证据；无源码/RTL/补丁/spec/contracts 改动。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 check_l3 stat 对比绝对路径误红 | ✅已修 | 相对路径按仓库 cwd stat | check_l3 PASS（ratio 16.5647/fail、stat 不变） |
| F2 rule_face manifest_rc int/str 误判与缺 report 行 | ✅已修 | str 比较 + `_execute_static` 行落盘 | rule_face 11/11 PASS、verify PASS |
| F3 run.sh 默认 live L1/L2 耗时且受遗留临时目录影响 | ✅已修 | 默认改验保存日志 + live gates；清理遗留临时目录/私有树后重跑 L1 rc=0 | L1 rc=0；run.sh 默认 rc=0 |
| F4 check_fpga 未覆盖旧 bit 诚实披露与 Linux host.out | ✅已修 | 加 fallback provenance/Wuming 超时 attempts/Linux 启动+echo 检查 | check_fpga PASS |
| F5 注入阶段还原与变更集 | ✅已验 | 4 路注入红→cp+md5 还原→绿 | run.sh --inject rc=0；源码/报告 md5 一致 |
| F6 当前 RTL Wuming 两 bit 超时改旧 bit | ⏸限时披露 | 保留日志/阶段快照并明示非当前 RTL | 运行期 attempts 文件与日志 |

自审判决：F1–F5 已修/已验；F6 为限时阻塞已如实披露（非静默），交主会话当日立任务；状态置 `待验收`。

### 第 1 轮 architect 提交+文件集审核

**档位**：`待验收`（reviewer 尚未验收）→ `WIP:` 前缀提交。
**提交**：`fd7a78fe3cc8167b61a809fd71d09b637bb4d5e3`（engineer 任务书，1 file / 37+/12-）。

**文件集对账**：
- 变更集仅 `M .tao/tasks/M24/m24-infra-036-…md`，显式 staging 该单文件；无源码/补丁/spec/contracts/版本/清单/其它任务书改动；`.tao/.manifests.toml` 属受管目录但仅改既有文件、无增删改名，清单不需改，`check_manifests_guard` 绿。
- 完成区/自审与盘上证据逐条核：L1 rc=0、L2 rc=0 wall43.8s paths_red=0 smoke_red=0；L3 make rc=2/exit_marker rc=1 wall≈660s、8 主机 consistent 8/8、21 成员仅 `unit/full` 既有 check-lit 225/226 `data-directive-unique-set.s`、`tset/m6-integration` ir-lli 20/20+EmBench 38/38、balance ratio 16.5647>2.0 fail（ics160 1 case/10.4s、server208 123/172.8s）；longrace selftest 69/69、static 2 成员 76 cases、rule-face 11/11、recompute 26 成员 6 变化 FAIL=0、chipyard-sim prebuild rc=0 无 `.work` 引用；7 节点 sync `d95c6c34a` preflight 42/42 live 7/7。
- FPGA：Wuqing 当前 RTL Tiny `2c7092ac` WNS+0.593 / Vast `cf9d0d9f` WNS+0.042，inst 16/16、fuzz 10/10×2(seed 24037)、Linux 4/4 guest_exit=7；Wuming 当前 RTL 时序失败（Tiny WNS−5.634 / Vast 中间 −4.031，4h 未出 bit），三板上测试用旧 bit（Tiny `4d7755ef`/Vast `d05fb2a5`）且 bit-bindings provenance 明标 `fallback-old-rtl`，未冒充当前 RTL；inst 16/16、fuzz 10/10×2(seed 24036)、Linux 4/4 guest_exit=7。两新红已由主会话立册 m24-infra-037 / m24-chipyard-015，完成区「新发现/遗留」如实披露。
- 证据 `run.sh` 默认+注入 rc=0（4 路注入红→cp+md5 还原回绿、主树拒绝 rc=2、变更集仅任务书）；门控全绿；后台 waiter 已停、无残留进程。
- 分支 `m24-infra-036`（HEAD `9b78673bd`）落后 master（`10879aeac`），合并前主会话 rebase；本审核未 merge/push/删 worktree/改台账。

### 第 1 轮 reviewer 验收

**重跑记录**（workdir=仓库根，run.sh 位于运行期证据目录）：
- `bash <证据>/run.sh --default` → rc=0，SUMMARY fail=0（21 项断言全 PASS：主树拒绝 rc=2、L1/L2 保存日志 EXIT=0、L3 PASS stamp=20261220T061308Z 21 成员、`unit/full` 唯一非零 rc=2 且归因 `data-directive-unique-set.s` 225/226、`tset/m6-integration` ir-lli 20/20+EmBench 38/38、balance 16.5647/fail、freshness PASS、longrace 子集 PASS、rule-face 11/11、recompute 26 成员 FAIL=0、prebuild PASS、nodes 7 主机 preflight 42/42、fpga PASS、6 门控 rc=0、变更集仅本任务书）。
- `bash <证据>/run.sh --inject` → rc=0，SUMMARY fail=0（inj-rule/inj-hruling/inj-l3report/inj-freshness 四路注入红→cp+md5 还原回绿）。
- 复核后门控：`check_knowledge_refs`/`check_manifests_guard`/`check_dirs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_run_artifacts` 均 rc=0（独立重跑）。
- 独立复算：`check_l3_report.py --root .dadao/tests --stamp 20261220T061308Z` → rc=1 且唯一归因 `unit/full rc=2`（脚本预期 1，与 `check_l3` 口径一致）；`l3_run.balance_verdict` 重算 ratio=16.564717 与 meta 逐位一致，阈值常量仍为 warn=1.2/fail=2.0 未放宽；`md5sum` 复核四个 bit（2c7092ac/cf9d0d9f/4d7755ef/d05fb2a5）与 `bit-bindings.txt` 一致。
- 独立反例注入（非 engineer 四路点位，全部 cp+md5 还原）：① `check-l1.EXIT` 0→1 → `check_l3` rc=1 报 `meta commit 9b78673bd != HEAD 82415de9` → 还原 md5=897316929176464ebc9ad085f31e7284 回绿；② `inst-wuqing.json` passed 16→15 → `check_fpga` rc=1 报 `inst-wuqing: total/passed 16/15` → 还原 md5=ec45cb699584cb12e0e2968d471aae84 回绿；③ 子集 `members.tsv` 首行 PASS→FAIL → `check_longrace_subset` rc=1 → 还原 md5=8aad4239440ccc0a69d74722000c9731 回绿。
- 树快照：写入本记录前 `git status --porcelain -uall` 为空（HEAD 82415de90）、`git diff BASE..HEAD` 仅本任务书（49+/12-）；写入后仅本任务书 1 处 M，无源码/补丁/spec/contracts/版本/清单改动。

**约束核验**：①变更集=未提交∪BASE..HEAD 仅任务书 ✅；②L1/L2/L3/longrace/FPGA 证据经输入绑定（check-patch-tree chipyard E1、RTL `9b78673bd`、工具链/产物 md5）+抽样+独立反例三档核过 ✅；③Wuming 三板测试用旧 bit 且 `bit-bindings.txt` provenance=`fallback-old-rtl`、任务书明标「非当前 RTL」，未冒充当前 RTL ✅；④4h 限时内完成（3h53m）且限时未完成项（Wuming 当前 RTL bit）如实披露并当日立册 `m24-chipyard-015` ✅；⑤L3 balance 新红已立册 `m24-infra-037` ✅；⑥无物理上下电/拔插/复位、板锁 inode 24818868 串行 ✅；⑦未重跑 full longrace、未 commit/push ✅。

**finding（非阻断，交 architect 收尾处置）**：
- F1（中，需处置）：节点同步证据绑定 `d95c6c34a`（14:32），当前 master 已前进到 `10879aeac`（18:25，015/037 立册/派单）；`run.sh --default` 现复跑 `FAIL nodes: sync master d95c6c34 != master 10879aeac`、`FAIL nodes: node live commit mismatch (7 rows)`（live 7 节点 commit 仍 d95c6c34）。属「验证时点正确、之后 master 前移」，非证据伪造，但**合并前须补一次 sync 到 10879aeac 并复跑 nodes 断言**，否则 M24 收尾的「节点=最终 master」不成立。
- F2（低）：`l3-stat-pre-stable.txt` 的 picolibc stamp ctime 因注入阶段篡改+还原而变（check_l3 已显式豁免该字段）；稳定列表本身可由工程师重生成，不影响结论。
- F3（低）：`.work` 运行期路径在证据脚本/日志中出现（任务书正文无，check_knowledge_refs rc=0），符合口径。

**判决**：Needs Revision（仅因 F1 节点 master 绑定过期；其余约束全绿）。F1 补同步并复跑 nodes 断言后可转 Accepted；M24 收尾须等 `m24-chipyard-015`（Wuming 当前 RTL bit+板测）与 `m24-infra-037`（L3 balance）合入。


### 返工 F1（第 1 轮 reviewer Needs Revision 处置）

- 按 F1 将 7 节点同步到当前最终 master `10879aeac`：`DADAO_NODES=server207,server208,ics150,ics160,ics170,ics180,zzx202 bash sdd/flow/sync_node_repo.sh` rc=0，7 节点均 `head=10879aeac dirty=0`、无 `[fail]`、`sync-node-repo: PASS`。
- `node_preflight.py` rc=0（corpus preflight 42/42 PASS）；`remote.py status` rc=0（7/7 PASS、clean、commit=master）；`check_nodes.py` rc=0（`PASS nodes: master=10879aeac8d3 hosts=7 preflight=42/42 live_status=checked`）。
- `check_l3.py` 的 report commit 断言按分支 HEAD 前移修正为「meta commit 是 HEAD 祖先且 L3 code paths 无 diff」（L3 run commit `9b78673bd` 仍为 HEAD 祖先，L3 报告/代码路径未改；此为 master/分支前进导致的断言处置，非证据修改）。
- `run.sh --default` 重跑 rc=0（SUMMARY fail=0）；`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_run_artifacts`/`check_milestones_fresh` 全 rc=0；`git status` 仅本任务书；状态保持 `待验收`，未 commit/push、未重跑板测/长跑。F2/F3 非阻断说明保留不变。

### 第 2 轮 reviewer 复审（F1 返工）

**F1 核验（独立重跑）**：
- 节点同步证据：`sync-node-repo.log` local master=`10879aeac8d3…`，7 节点段均 `head=10879aeac8d3… dirty=0`，无 `[fail]`，尾行 `sync-node-repo: PASS（全部节点 = 10879aeac8d3… 且工作树干净）`，`.EXIT`=0。
- **现场节点 live 状态（我自己跑）**：`DADAO_NODES=server207,server208,ics150,ics160,ics170,ics180,zzx202 python3 sdd/flow/remote.py status --repo ~/DADAO-v5` → rc=0，7/7 `commit=10879aeac8d3…`、`worktree=clean`、`running=none`、`qemu_md5=9235e802…`，`overall rc=0`（7/7 计数现场统计；未做写入/硬件操作）。
- 只读复核：`check_nodes.py` → rc=0 `PASS nodes: master=10879aeac8d3 hosts=7 preflight=42/42 live_status=checked`；`check_l3.py`（直调）→ rc=0。
- `check_l3.py` 断言未弱化：现断言 `meta commit` 为 HEAD **祖先**（`merge-base --is-ancestor` rc=0）且 `git diff --name-only 9b78673bd..HEAD -- tdd sdd firmware Makefile` 为空（code paths 无 diff），并保留 `CODE_PATHS` 集合/阈值/21 成员/`unit/full` 225/226/tset m6/balance/freshness/stat 等全部原断言；`run.sh` 本身未改（md5 5f5af06ab279bbe7fb2808325098ee5f）。

**真实命令/退出码**（workdir=仓库根）：`bash <证据>/run.sh --default` → rc=0 `SUMMARY fail=0`（21 项断言全 PASS，含 nodes=10879aeac8d3、变更集仅任务书）；`remote.py status --repo ~/DADAO-v5` → rc=0（7/7 clean/commit=master）；`check_nodes.py` rc=0；`check_l3.py` rc=0；`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_run_artifacts`/`check_milestones_fresh` 均 rc=0（独立重跑）。

**第 1 轮结论复核（未被改坏）**：`git diff BASE..HEAD` 仍仅本任务书（`10879aeac` BASE），F1 返工 diff 仅「完成区 7 节点 master 记录 d95c6c34a→10879aeac」+ 返工记录；`bit-bindings.txt` 四行不变（Wuqing `2c7092ac`/`cf9d0d9f` current-rtl；Wuming `4d7755ef`/`d05fb2a5` fallback-old-rtl）；`inst-wuqing.json`/`members.tsv`/`check-l1.EXIT` md5 与第 1 轮一致；`m24-chipyard-015`/`m24-infra-037` 任务书未动；`check_knowledge_refs` rc=0（任务书无运行期/宿主路径）。

**判决**：Accepted（F1 已闭环：7 节点现场 live=master `10879aeac` clean、无 mismatch；`run.sh --default` rc=0 fail=0；门控全绿；变更集仅任务书）。第 1 轮 Needs Revision 仅因 F1 节点 master 绑定过期，现已处置并独立复核通过。F2/F3 非阻断保留。**M24 收尾仍须等 `m24-chipyard-015`（Wuming 当前 RTL bit+板测）与 `m24-infra-037`（L3 balance）合入**；本任务不宣称 Wuming 当前 RTL FPGA 通过。

### 交叉复核（/complete 步骤 2.5，architect）

**判决**：Accepted 确认。第 1 轮 Needs Revision 唯一阻断 F1（节点 master 绑定过期）已闭环，无弱化/越界/遗漏。

**关键核验**（只读复核，未重跑 longrace/L3/板测/bit 构建）：
- 分支已 rebase：`m24-infra-036` HEAD `82415de90`，`master`（`10879aeac`）为 HEAD 祖先；`git diff master --name-only` 仅本任务书；无 untracked。
- F1 闭环：`sync-node-repo.log` 尾行 `sync-node-repo: PASS（全部节点 = 10879aeac8d3… 且工作树干净）`、7 节点段均 `head=10879aeac… dirty=0`、`.EXIT`=0；`status-*.log` 7/7 `commit=10879aeac… worktree=clean dirty_files=0`；`node-preflight` 42/42 PASS；`check_nodes` `PASS nodes: master=10879aeac8d3 hosts=7 preflight=42/42 live_status=checked`。
- `check_l3.py` 断言调整合法未弱化：`meta commit` 由「==HEAD」改为「是 HEAD 祖先 + `git diff commit..HEAD -- tdd sdd firmware Makefile` 为空」，其余原断言全保留（21 成员、`unit/full` 225/226 `data-directive-unique-set.s`、`tset/m6-integration` ir-lli/test-m6、balance 1.2/2.0+ratio 复算、toolchain 8/8、CODE_PATHS、install-host stat、kernel 恢复）。
- `run.sh --default` 重跑 rc=0 `SUMMARY fail=0`（21 项 PASS，nodes=10879aeac8d3）；`run.sh` md5 `5f5af06a…` 与第 2 轮记录一致（证据脚本未改）。
- 变更集仅任务书；完成区 6 行、无 `.work/**` 引用；门控全 rc=0。

**rebase 后提交号口径**：分支 rebase 到 `10879aeac`，先前两个 WIP 提交 hash 变更——任务书提交 `fd7a78fe3`→`077603833`、architect 审核记录 `aa13ca547`→`82415de90`（内容不变，仅换基）；后续引用以 rebase 后 hash 为准。

**注记**：M24 收尾仍须等 `m24-chipyard-015`（Wuming 当前 RTL bit+板测）与 `m24-infra-037`（L3 balance）合入；本任务不宣称 Wuming 当前 RTL FPGA 通过。本复核未 merge/push/改台账/删 worktree。
