# m24-chipyard-008: 修复 Wuming 与 Wuqing 剩余审查问题

**模块**：chipyard
**项目里程碑**：M24
**依赖**：无（chipyard 组件单写者；与 m24-chipyard-006/007/009 串行）
**可并行分片**：否（chipyard 补丁集与 RTL 构建单写者）
**预估**：3–5 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 6/7 节；证据为核对/推理；**RTL 条目均无仿真证据，须先建立/跑出可失败的复现仿真或最小自检确认，再修**）：

1. **#35**：Wuming 访存没有截到低 48 位（`hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch:1009,1055-1062`）；按规范地址有效位截断后再比较窗口/做访存。
2. **#52**：Wuqing 联合刷新后可能留下旧指令行（`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingCore.scala.patch:292-323`）；修复刷新逻辑清除/失效旧指令行。
3. **#56**：`SYS_ELAPSED` 用宿主时钟，约 5.1 小时后回绕（`hdl/chipyard/patches/generators/dadao-wuming/src/main/resources/wuming/csrc/WumingSemi.cc.patch:729`）；按规范改用核 cycle/不回绕时基或按既有契约修正（先核对 `sdd/spec/Kaiwu`/semihosting 契约）。

## 目标 / 范围

1. 逐项先核对 `sdd/spec/` 语义并建立最小可失败 RTL 仿真/自检/单测复现（可用现有 chipyard/Verilator 或 C 单测；若共享仿真器受限，记录具体阻塞与替代证据，不伪报）；确认后修改对应源码。
2. 用 `sdd/flow/private_source.sh chipyard m24-chipyard-008` 建私有源树，修改上述 Wuming/Wuqing/Host-Semi 源文件，用 `make_patch.py` 重导出补丁（禁手改 `.patch`；必要时同组件补丁/changelog 同步）；不写共享源树。
3. 私有/可用的 chipyard RTL 构建或最小自检验证三项修复（不回归既有 Wuming/Wuqing 指令与 semi 行为）；记录真实命令/退出码/日志。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥3 路）撤修复后对应复现红，还原回绿。
5. 门控：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
6. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；无法复现/规范不明写「待裁定」交主会话，不直接问用户。

## 约束

- 允许改：`hdl/chipyard/patches/generators/dadao-wuming/**`、`dadao-wuqing/**` 对应源码补丁（私有树导出）、必要同组件补丁/changelog/测试/本任务书；不改 spec/contracts/QEMU/gem5/LLVM/内核/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 rc=0（pass=35 fail=0）；`--inject` rc=0（pass=26 fail=0，三项修复各撤→重建红→`cp`+md5 还原→重建回绿，独立 phase 目录）；主工作树直接运行 rc=2。私有源根 `check-patch-tree` 0 problem、`--source-state chipyard` base+1 clean、`make_patch` 幂等 0 written；私有源树 WuqingVast/WumingVast/WumingTiny 重建 rc=0。探针：#35 `probe_mem48` 修复前 rc=9/slots 空、修复后 2 槽一致；#56 `probe_elapsed` 修复前 t0=0x1243ac2b0 对比 `cfx_time` 0x45ee..0x461b、修复后 t0=0x4604/t1=0x5805，`semi_elapsed_test` 4 档 cycle（含 0xFFFFFFFFFFFFFFF0/…FF）逐值等且 TICKFREQ=0x3b9aca00；#52 `probe_jointflush`（`ID|flush|all`）Wuming 0x2222、Wuqing 修复前 0x1111（I 失效后 D 写回前回填旧行：icache miss/fill 早于 dcache wb）、修复后 0x2222。回归：Wuqing `arch-cache-001/002` hmon、Wuming `arch-cache-001` hmon、Tiny `01-load-store` 38/38、`semi_close_elapsed` 均 rc=0。
**修改文件**：
- `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`
- `hdl/chipyard/patches/generators/dadao-wuming/src/main/resources/wuming/csrc/WumingSemi.cc.patch`
- `hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingCore.scala.patch`
- `hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingFrontend.scala.patch`
- `hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingBench.scala.patch`
- `hdl/chipyard/changelog.md`
- 本任务书
**验收结果**：#35 `memAddrNow=(srcA+...)(47,0).pad(64)` 截低 48 位后再判窗口/访存；#52 缓存维护期间 `cacheHold` 冻结前端（`WuqingFrontend.io.hold`）、I 侧命令等 `vf.feReqReady` 再发且 Issue→Wait 用 `valid && ready`，避免 I 失效与 D 写回窗口回填旧 I 行（`WuqingBench` 驱动 `hold := false.B`）；#56 `step_elapsed` 写 `S.cycle`（direct `req_cycle`/mailbox `hostCycle` 均为仿真周期），`step_tick_freq` 保持 1e9（`contract-see` cfx_time 1 GHz 口径）。
**新发现/坑**：① #52 需 `ID|flush|all` 稳定复现：单行刷新时 D 写回与 I 回填竞速结果可新可旧；`all` 下 I 侧全失效后前端在长 D 扫描期回填旧行，命令日志可证（修复前 icache miss/fill 17017/17052 早于 dcache wb 18103）；② 组件源树 `make` 缓存 jar 不跟踪 `csrc` 资源与 `cp -p` 还原的旧 mtime ⇒ 注入/还原后须删 `chipyard.jar` 并 touch 源文件；③ `SYS_ELAPSED` 探针须与 `cfx_time_value` 同窗读数比对，只断言单调会被宿主时钟假绿。
**遗留问题**：无功能遗留；`make check` rc=2 为既有基线红：`check-patch-tree` 28 problem = chipyard 5 文件（本任务补丁尚未 replay 入共享源树，断言⑨/⑥ 各 5）+ linux `fault.c` 2 + llvm-project 8 文件 16（共享源树未重放他任务补丁）；`check-isa-coverage` 2（llvm-isa-backend-matrix tsv/md 行号陈旧，未触碰 toolchain）；`check-cfx-aliases` 1（DADAO-12:464/465 行号漂移，未触碰 spec）；`check-milestones-fresh` 2（m24-linux-004/m24-llvm-005 worktree 未入「进行中」，他任务）；`check-run-artifacts` 3（m24-llvm-004 三个非法命名文件，他任务）；`check-temp-dirs` 5（他任务陈旧临时目录）。合并后主会话需 replay chipyard 共享源树并重建共享仿真器。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：5 份重导出补丁（`WumingCore` 低 48 位 EA、`WumingSemi` elapsed/tickfreq、`WuqingCore` 缓存维护 hold/握手、`WuqingFrontend` hold、`WuqingBench` hold 驱动）、changelog、运行期证据脚本与三探针/单测、注入还原逻辑；逐行自审。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 #52 初版仅把 I 侧 `icMaintValid` 用 `vf.feReqReady` 门控，Issue→Wait 仍按裸 `ready` 推进：vf 非空闲时命令未发出却进 Wait，核心挂死（探针超时、arch-cache-001 超时） | ✅已修 | `fired = Mux(toIR, icMaintValid && vf.io.maint.cmd.ready, dcMaintValid && vm.io.maint.cmd.ready)` | WuqingVast 重建后 `probe_jointflush` 0x2222、`arch-cache-001/002` rc=0 |
| F2 新增 `WuqingFrontendIO.hold` 后 `WuqingFrontHarness` 未驱动该输入 | ✅已修 | `WuqingBench.scala` 加 `fe.io.hold := false.B`，重导出补丁 | 补丁静态断言 `fe.io.hold := false.B` PASS；私有树 `--source-state`/`check-patch-tree` rc=0 |
| F3 注释出处名不精确（`contract-see` 无「cfx 与权限」、`SimRISC-01` 节名不全） | ✅已修 | 改为 `contract-see`「cfx_time」、`spec/SimRISC-01`「形式化语义（IDL）」 | 补丁重新导出、静态断言 PASS；无任务号/日期 |
| F4 初版证据脚本 `assemble_jointflush` 未 mkdir；注入阶段 `cp -p` 还原旧 mtime + 缓存 jar 不跟踪 `csrc` 资源导致重建空转（假绿/假红） | ✅已修 | 脚本 mkdir；`rebuild` 前删 `chipyard.jar` 并 touch 改动源文件 | 默认段 rc=0（35/0）；`--inject` rc=0（26/0）；三次注入均重建生效、红→绿、md5 对账一致 |
| F5 `cacheHold` 覆盖全体缓存维护（含 D-only clean），属保守冻结，无功能/回归影响 | ❌不修（非缺陷） | 保留统一 freeze 窗口 | 探针与 `arch-cache-001/002`、Tiny 回归全绿 |
| F6 `step_elapsed` 的 tick 由 `S.cycle` 提供：direct 用 `req_cycle`、mailbox 用 `hostCycle`，两者均为仿真周期计数；`step_tick_freq` 1e9 与 `cfx_time` 1 GHz 口径一致 | ✅已核对 | 无改动（注释写明口径） | `semi_elapsed_test` 含 2^64-16/−1 逐值等；Tiny `semi_close_elapsed` rc=0（t0=77934/t1=307490） |

**判决**：F1–F4 已修并有复验证据，F5/F6 已判定非缺陷；无未修 finding；状态置 `待验收`。

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（reviewer 尚未验收，状态 `待验收`）。

**文件集对账**：变更集（`git status --porcelain -uall` = 7 文件）与完成区「修改文件」及任务范围逐项一致：
- `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`（`memAddrNow` 截低 48 位）
- `hdl/chipyard/patches/generators/dadao-wuming/src/main/resources/wuming/csrc/WumingSemi.cc.patch`（`step_elapsed` 改仿真 tick）
- `hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingCore.scala.patch`（缓存维护 `cacheHold`/握手）
- `hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingFrontend.scala.patch`（`hold` 输入）
- `hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingBench.scala.patch`（`fe.io.hold := false.B`）
- `hdl/chipyard/changelog.md`（新增 M24 `m24-chipyard-008` 条目）
- 本任务书
无未跟踪文件、无越界改动（spec/contracts/QEMU/gem5/LLVM/内核/userland 零变更）；`hdl/chipyard/series` 未变（5 份补丁均改既有条目、无新增/删除/改名）；`hdl/.manifests.toml` recursive=false 不逐文件登记 chipyard 子树，`check_manifests_guard.py` PASS rc=0。

**提交**：`WIP: m24-chipyard-008 修复 Wuming 与 Wuqing 剩余审查问题`（engineer 6 文件，补丁 5 + changelog）；提交号 `62c93849734bc539c48ac48ee8c7d8a5e225a114`。仅 commit 未 push、未 merge master、未删 worktree、未改主工作树台账。


### 第 1 轮 reviewer 验收

**变更集对账（reviewer 实测）**：`BASE=$(git merge-base HEAD master)=bff4788a93953709dee88608a5f72bc7d12f209f`，`$BASE..HEAD` = 2 commit；reviewer 本轮向本任务书追加审阅记录（未提交）后未提交 1 文件、`changeset` 仍为 7 文件（`62c93849734bc539c48ac48ee8c7d8a5e225a114` 实现 + `5367a8213cf5e78fc4b020877dff74ddea9b5ba7` 审核记录，`git rev-parse HEAD` 与任务书一致）；追加审阅记录前未提交 0 文件；变更集 7 文件与完成区「修改文件」逐条一致，`hdl/chipyard/series` md5 `e3eb15a32ae95143433bc79bfd87059d` 未变、无新增/删除/改名补丁，`hdl/.manifests.toml` recursive=false 不逐文件登记 chipyard 子树；无 spec/contracts/QEMU/gem5/LLVM/内核/userland 改动、无版本号变更；补丁由私有源 `make_patch` 重导出（禁手改成立），无任务号/日期/辩解型注释，无运行期或宿主绝对路径。

**主工作树拒绝（必跑）**：在主工作树执行运行期证据目录内 `run.sh` ⇒ `run.sh: refusing to run in the main worktree` / rc=2。

**默认段重跑（reviewer 亲跑）**：运行期证据目录内 `run.sh` 默认段 ⇒ `SUMMARY phase=default pass=35 fail=0` / rc=0。关键实测：`patch-source-state` rc=0（私有源树 base+1 clean）、`check-patch-tree` rc=0（14 集 553 补丁 OK）、`make_patch` 幂等 0 written；`probe_mem48` rc=0 slots=[0xcafebabe12345678, 0x1122334455667788]；`probe_elapsed` rc=0 t0=0x4604 c0=0x45ee c1=0x461b t1=0x5805 c2=0x57ef c3=0x581c；`semi_elapsed_test` 4 档 cycle（含 0xFFFFFFFFFFFFFFF0/…FF）逐值等且 TICKFREQ=0x3b9aca00；`probe_jointflush` rc=0 rd20=['0x2222']；回归 Wuqing arch-cache-001/002、Wuming arch-cache-001、Tiny 01-load-store 38/38、`semi_close_elapsed` 均 rc=0；门控 `check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0。

**注入段重跑（engineer 脚本）**：`run.sh --inject` ⇒ `SUMMARY phase=inject pass=26 fail=0` / rc=0（#35/#56/#52 三路：改 md5 变化→重建→探针红→`cp`+md5 还原→md5 相等→重建回绿，独立 phase 目录 `phase-inject`）。

**reviewer 独立注入（不沿用 engineer 注入点）**：对 #52 在私有源树 `WuqingCore.scala` 去掉 `&& vf.io.feReqReady`（`cp` 备份 md5 4ec7482b4bef1ebb4e28ef1f0ab2ac3c → 改后 11d85e6bca96cd7a77c1965e66229983，`git diff` 1 文件 7 行）；删 `chipyard.jar` + touch 源文件后 `make verilog/make WuqingVastConfig JOBS=32` ⇒ `MAKE_RC=0`（约 5 min）；同一探针命令重跑 ⇒ 检查器报 `FAIL rc=0 rd20=['0x2222'] | rd20=0x2222 != 0x1111` / rc=1（探针红）。再按 F1 口径改 `fired` 去掉 `icMaintValid`/`dcMaintValid` 门控 ⇒ 重建 `MAKE_RC=0`、探针 `PASS rc=0 rd20=['0x2222']`（falsification 阴性对照，证明单撤一项不足以红，engineer 的 F1 处置正确）。`cp` 备份还原后 md5 相等、`git status` 0、重建 `MAKE_RC=0`、探针回绿 rc=0；模拟器 md5 回到 `1815b3890c1d177cb03a77483f5dd053`。

**技术核对**：#35 `memAddrNow=(srcA+...)(47,0).pad(64)`（`memWindow(x)=x(47,42)===0.U` 一致），Wuqing `WuqingMemory.scala` 各 EA 均 `(47,0)` 截低 48 位、`target=Cat(0.U(16.W), v(47,0))`、高位清零无污染，CFXMEM 拒绝路径保留；#52 `cacheHold` 冻结前端（`WuqingFrontend.io.hold`，`WuqingBench` 驱动 `false.B`）、I 侧命令等 `vf.feReqReady` 再发、`fired=Mux(toIR, icMaintValid && vf.io.maint.cmd.ready, dcMaintValid && vm.io.maint.cmd.ready)`，修复后 Wuqing 0x1111→0x2222；#56 `step_elapsed` 写 `S.cycle`（direct `req_cycle`/mailbox `hostCycle`）、`step_tick_freq`=1e9（`contract-semihosting`「服务表」chipyard 返回仿真 tick；`contract-see`「cfx_time」1 count = 1 ns），64 位无截断；未改其它核/指令行为（Tiny 01-load-store 38/38、arch-cache 三例全绿）。

**约束核验**：不写共享源树（私有树 `git status` 0）；不升版本号；不 commit/push；临时目录合规；无越界文件。`make check` 未跑全量（长跑证据按 §4 交夜间 `longrace`）；完成区「遗留问题」所述基线红已由主工作树 `check-patch-tree` 现状（`--source-state chipyard` 报 5 处 assertion ⑥，与完成区描述一致）佐证为既有基线。

**判决**：**Accepted**。命令/退出码均为 reviewer 亲跑实测，注入→红→还原→回绿闭环完整；无阻断 finding。

### 第 1 轮 architect 交叉复核（/complete 步骤 2.5）

**复核范围**：5 份补丁 diff、changelog、完成区/审阅记录、变更集与「修改文件」对账、约束核验（独立复核，非转述 reviewer）。

**关键核验**：
- 变更集 `git diff master...HEAD`（BASE=`bff4788a9`）7 文件与完成区「修改文件」逐条一致；未提交仅本任务书 1 文件；无越界（spec/contracts/QEMU/gem5/LLVM/内核/userland 零变更）；无版本号变更。
- `hdl/chipyard/series` md5 `e3eb15a32ae95143433bc79bfd87059d` 未变，无新增/删除/改名补丁；`hdl/.manifests.toml` recursive=false 不逐文件登记 chipyard 子树。
- 补丁技术核对：#35 `memAddrNow=(srcA+Mux(isMulti,srcB,d.memOff))(47,0).pad(64)` 截低 48 位；#52 `cacheHold` 冻结前端 + `icMaintValid` 加 `vf.io.feReqReady` + `fired` 改 `valid&&ready`，`hold` 输入贯通 Frontend/Core/Bench；#56 `step_elapsed` 写 `S.cycle`（direct `req_cycle` 与 mailbox `hostCycle` 均 64 位 stamp），`step_tick_freq` 1e9 不变。
- 注释纪律：新增注释均为 spec/contract 指针（`spec/SimRISC-01`/`contract-semihosting`/`contract-see`/`contract-cache`）或信号描述，无任务号/日期/署名/辩解型；补丁由 `make_patch` 重导出（index/行数变化一致，非手改）。
- 完成区 14 行 ≤30；无运行期/宿主绝对路径；commit `62c938497`/`5367a8213` 真实存在（`git cat-file -t`=commit）；`**状态**` 仍 `待验收`（终态由主会话 `/complete` 置 `已验证`）。

**判决**：**确认 Accepted**。reviewer 验收无遗漏关键验收项、无约束违反、判决不过严不过松（独立注入含阴性对照证明 F1 处置正确）；无阻断 finding。
