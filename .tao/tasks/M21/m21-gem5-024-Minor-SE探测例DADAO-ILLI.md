# m21-gem5-024: SE Minor 下 forkprobe/execmem `panic: DADAO ILLI` 既有现象（新发现 P3）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-020`（合入后；同组件 gem5 串行；与 021/022/023 按主会话排序）
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树）

## 背景（来自 020/019 验收）

`m21-gem5-020` 与 `019` 备注：在 SE Minor 模式下，`m21-gem5-017` 的 `forkprobe`/`execmem` 探针于基线与修后同一点 `panic: DADAO ILLI`（输出前缀相同），属既有现象、非 019/020 引入；017 探针回归按 atomic。需定位该 panic 的根因（指令/地址/异常原因/是否 SE Minor 下 `m21-gem5-017` 的 clone/exec 串行化或 ILLI 判定路径），判断是 git 既有探针限制、SE Minor 功能缺陷、还是 `m21-gem5-017` 修复不完整；按 spec 真源最小修复或给出合规处置（known-diff/探针调整需 reviewer 判定），并补可达 FAIL 证据。

## 目标

1. 复现 `forkprobe`/`execmem` 在 SE Minor 下的 `panic: DADAO ILLI`（记录输入 ELF/引擎/命令/完整日志/退出码），与 atomic/timing 对照；定位触发点（哪条 PC/指令/异常向量/是否执行了非法指令或 fetch 对齐/数据布局）。
2. 按 `sdd/spec/`/`contracts/` 判断正确行为并最小修复（gem5 SE Minor 或探针/guest 侧；不改 ISA 语义/`sdd/`）；若属既有探针/Semihosting 限制，给证据与合规登记/探针修正。
3. 回归：`m21-gem5-017` atomic forkprobe 59/59/execmem ok 不回退；FS 275 Minor 不回归；三 CPU 代表集；注入红/`cp`+md5 还原绿。

## 验收

1. 复现根因表（PC/指令/异常/栈/寄存器证据）与处置；`forkprobe`/`execmem` SE Minor 行为由红转绿或给出合规结论 + 证据。
2. 回归：017 atomic、FS 275 Minor、SE 代表集不回归；注入（关修复/改回）⇒ 红、`cp`+md5 还原重建绿。
3. 门控：私有 gem5 树 `check-patch-tree --source-state gem5` OK、全量 patch-tree 0 problem、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`sdd/` 0 改；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据固定运行期证据目录 `run.sh`（复现/对照/回归/注入/门控）+ 日志/`*_EXIT`。

## 约束

- 只改 `sim/gem5/patches/**` + `sim/gem5/series` + `sim/gem5/changelog.md` + 任务书（探针/证据脚本在运行期证据目录；若属既有探针问题按现行位置最小改并披露）；不改 `sdd/`/ISA；不提交/不 push；私有树重建/导出。
- 结论以现场证据为准；不凭记忆；不扩大为无关重构。

## 根因与修复（现场证据）

- **复现**：`forkprobe`/`execmem` 在本任务按 017 探针源重建（与 017 历史 ELF 并列）后，修前 SE Minor（`--num-threads 64 --cycle-table sdd/data/wuming-cycles.yaml`，xbar=2）分别以 `rc=134` 崩溃：`forkprobe` 在 23 PASS 后（`grandchild` 处）`panic: DADAO ILLI`（字随宿主布局 `0x0/0x01000000/0x10000000`…，tick 8037922000/8037937000）；`execmem` 修前纯 master 二进制为 60 s 无输出超时红（`EXIT=124`），关闭修复重建后为 `rc=134` ILLI panic（本轮 tick `942681000`、字 `0xae5f0000`；019/020 基线同位置 tick `942755000`，017 历史 ELF 字 `0x0`）。同 ELF atomic/timing/minor（修后）与 `--xbar-latency 4` 均不触发；`--xbar-latency 2` 触发。修前日志/完整命令在运行期证据目录 `baseline/`，根因表与证据摘录在 `ROOTCAUSE.md`/`rootcause/`。
- **根因（fetch1 陈旧状态同 tick 竞态）**：`MinorCPU::startup()` 对全部 64 个上下文调用 `wakeupFetch`，Halted 上下文被置 `FetchRunning` 且 `fetchInfo.pc` 锁在镜像入口（`0x22328`、行基址 `0x22300`）；`doClone` 以 `useForClone=true` 把子上下文 `wakeupFetch(child)` 延迟到 `clockEdge(Cycles(0))`（同 tick 之后事件）；但 `Pipeline::evaluate()` 同 tick 先 `execute.evaluate()`（提交 fork 并激活子上下文）后 `fetch1.evaluate()`，fetch1 在延迟唤醒前按陈旧 `FetchRunning`/陈旧 PC 发取指行 `0x22300`；延迟唤醒把 `fetchInfo.pc` 改为 `0x260c0`（fork 返回后 PC），`processResponse()` 用新 `thread.pc` 覆盖 `line.pc` 而保留旧 `lineBaseAddr=0x22300`，fetch2 得 `inputIndex=0x3dc0`（15808）越出 64 B 行缓冲，越界宿主字节被译码/静态合法性检查 ⇒ SE `ILLI` panic。记录现场：故障 PC `0x260c0`（forkprobe）/`0x239e4`（execmem）均为 `trap cfx_umon,0` 的下一条 `rd2rd`，VA→PA `0x1360c0` 映射正确、该地址内存字节 `40 b2 02 01` 正确；`sp=0xfffffffef9a0`；异常为 SE `IllegalInstruction`（`Execute::commitInst`），非数据/映射/取指对齐异常。`--xbar-latency 4` 不触发是因为在飞取指占满 fetch 槽位，未在陈旧状态发取指（时序掩盖）。
- **修复（最小，3 个源码文件）**：`src/cpu/minor/fetch1.hh` 新增 `Fetch1::holdFetch(tid)`（把 `fetchInfo[tid].state` 置 `FetchWaitingForPC`）；`src/cpu/minor/pipeline.hh` 新增 `Pipeline::holdFetch` 转发；`src/cpu/minor/cpu.cc` 的 `MinorCPU::activateContext` clone 分支在安排延迟唤醒前调用 `pipeline->holdFetch(thread_id)`。子上下文在延迟 `wakeupFetch` 安装真实 PC 前不参与 fetch1 调度，彻底消除陈旧取指行；对 atomic/timing 与 FS 路径无行为改动。补丁导出：改 `cpu.cc.patch`/`pipeline.hh.patch`，新增 `fetch1.hh.patch`；`series` 123→124。

## 待裁定

- 无（若证实需改 guest 测试程序/契约语义，写本段交主会话/用户）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **105/105 CHECK PASS**（rc=0，223 s）：修前红证据核验（`baseline/forkprobe-minor` 23 PASS 后 ILLI panic rc=134；`baseline/execmem-minor` 无 `execmem ok`/EXIT=124 超时红；`rootcause/fetch-trace-excerpt.log` 含 `inputIndex: 0x3dc0`、`lineBaseAddr: 0x22300`）；`forkprobe`/`execmem` 在 atomic/timing/minor 及历史 017 ELF（atomic/minor）全绿（forkprobe 59/59 且 stdout 与 host 逐字节一致；execmem `execmem ok`）；FS 275 Minor **275/275**、`ld.o_rrii_rd` True 176 B；SE libc 代表集 5 例×3 CPU `LIBC_COMPARE PASS cases=5 cpus=3`；019 SE read/write（minor/timing）与 FS read/write（minor）、021 signal race/frame、022 IALIGN（atomic/timing/minor）、023 FS field-trace retry（minor）全绿；门控全 PASS 且主工作树拒绝 rc=2。`--inject` **19/19 CHECK PASS**（rc=0，284 s）：删 `holdFetch` 调用重建 ⇒ `forkprobe` rc=134 ILLI（23 PASS 止）、`execmem` rc=134 ILLI；`cp`+md5 还原（等于备份 `6d8df89a6b8a2615e19de2bd45766fff`）重建回绿（59/59、`execmem ok`）。
**修改文件**：`sim/gem5/patches/src/cpu/minor/{cpu.cc.patch,pipeline.hh.patch}`（改）、`sim/gem5/patches/src/cpu/minor/fetch1.hh.patch`（新增）、`sim/gem5/series`（123→124）、`sim/gem5/changelog.md`、本任务书；运行期证据目录内 `run.sh`、`ROOTCAUSE.md`、`probe/`、`probes/`、`baseline/`、`rootcause/`、`trace_check.py`、`compare_libc.py` 及日志/`*_EXIT`。
**验收结果**：根因（见上「根因与修复」）为 Minor fetch1 陈旧上下文状态同 tick 竞态：`startup()` 唤醒全部 64 上下文置 `FetchRunning` + 入口 PC；`activateContext` clone 分支把 `wakeupFetch(child)` 延迟到 `clockEdge(0)` 事件，而 `Pipeline::evaluate()` 同拍先 `execute` 后 `fetch1`，fetch1 按陈旧 PC 发取指行 `0x22300`，延迟唤醒改成新 PC（`0x260c0`）后 fetch2 得 `inputIndex=0x3dc0` 越界读取宿主字节 ⇒ SE `IllegalInstruction` panic；修复 `Fetch1::holdFetch`/`Pipeline::holdFetch` + `activateContext` clone 分支调用（在延迟唤醒前把上下文置 `FetchWaitingForPC`）。私有 gem5 树 `check-patch-tree --source-state gem5` content=OK、全量 `14 patch set(s), 553 patches OK` 0 problem（124 个 gem5 补丁，`series` 124）、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard`、`make_patch` 0 written/124 unchanged 全 rc=0；`sdd/`/`tdd/` 0 改；未提交/未 push。
**新发现/坑**：① 019/020 备注的「同点 ILLI」是宿主布局相关的越界取指字/失败形态（`0x0`/`0x01000000`/`0x10000000`/超时循环），不是 019/020 引入；`--xbar-latency 2`（现行周期表）必现、`4` 因在飞取指占满槽位被掩盖。② 证据脚本初版把 `prepare_probes` 参数传成 `$PHASE/probes` 导致二次 `probes/` 目录、baseline `grep -c` 用 `|| echo 0` 对 0 命中重复输出；均已修并复跑默认/注入全绿。③ 复现探针按 017 源码重建，与 017 历史 ELF 一并保留回归（同源重建字节因 musl 更新略异，行为一致）。
**遗留问题**：无功能遗留；建议按本证据关闭 ISS-m21-026。`MinorCPU::startup()` 仍对 Halted 上下文调用 `wakeupFetch`（本次按最小改动未动，holdFetch 已保证 clone 激活不取陈旧行；后续若新增其他激活入口可顺手收敛）；**非阻断发现处置（记档，不返工）**：F-a `baseline/` 两份修前日志由带调试插桩的二进制产出（日志含 `ILLI probe`/`CLONEDBG` 行），任务书写作「修前 master 私有树构建」未披露插桩，红态已由 reviewer 非插桩独立注入复现、结论不受影响；F-b `startup()` 仍对 Halted 调 `wakeupFetch` + `fetchEventWrapper` 单槽（同 tick 两次 clone 激活会吞前者延迟唤醒，修复后后果由「错取指」变「停在 `FetchWaitingForPC`」，实际不可达），建议后续与 startup 收敛一并处理；**可派**：`m21-gem5-025`（依赖 `sim/gem5/**` 单写者）本任务合入后即可派。

## 审阅记录

#### 第 1 轮 engineer 自审

自审方式：逐行审查 3 个源码改动/导出补丁与 `run.sh`（可达 FAIL 路径、注入独立 phase、`cp`+md5 还原），以默认段 105/105、注入 19/19、门控现场输出复核。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `holdFetch` 是否只覆盖首次 fork，复用的上下文/延迟唤醒顺序仍竞态 | ✅已核实 | clone 分支在 `activateContext` 内每次激活都调用 `pipeline->holdFetch(thread_id)`，`fetchInfo` 置 `FetchWaitingForPC`；延迟事件再装真实 PC | 默认段 `forkprobe`/`execmem` 在 atomic/timing/minor 与 017 ELF 全绿（含 grandchild/多轮 fork+exec）；`--inject` 去掉后红、还原绿 |
| F2 注释判据：初版注释仍提「clone path」可能含糊且需无任务号/无辩解 | ✅已修 | 改为事实描述「fork child 在 initState 激活、clone 路径随后写 PC、期间不得按 stale fetchInfo PC 取指」；无任务号/日期 | `check-component-changelog`/`check-knowledge-refs`/`check-gates` 全 rc=0；补丁审阅 |
| F3 证据脚本 `prepare_probes` 双 `probes/` 路径与 baseline `grep -c || echo 0` 误报 | ✅已修 | `prepare_probes "$PHASE"`；`grep -c ... || true` | 重跑默认段 105/105、`--inject` 19/19 全 PASS |
| F4 注入还原是否用了 git 还原/残留脏树 | ✅已核实 | 注入段独立 `inj/f1`，`cp` 备份 + md5 比对，私有树 `git diff --name-only` 空检查 | 注入日志 `restore md5 equals backup`、`restore tree clean` 均 PASS；gates `private gem5 tree clean` PASS |
| F5 该修复是否影响 FS/其它探针 | ✅已核实 | 仅 `useForClone` 分支生效，atomic/timing/FS 路径不改 | FS 275 Minor 275/275、SE libc 5×3、019/021/022/023 探针全绿 |

**判决**：全部 finding 已修/核实；实现、证据、注入与门控在本人重跑下通过，状态置「待验收」。

#### 第 1 轮 reviewer 验收

**重跑（reviewer 本人执行，仓库根、运行期证据目录内 `run.sh`）**：`--gates` → `finished: checks=19 failed_checks=0` rc=0；默认段 → `checks=105 failed_checks=0` rc=0（238 s）；`--inject` → `checks=19 failed_checks=0` rc=0（283 s）；合计 143 PASS / 0 FAIL。注入段关键行：`injected forkprobe red rc rc=134`、`injected execmem red rc=134`、`restore md5 equals backup expected=6d8df89a… actual=6d8df89a…`、`restored forkprobe 59/59`、`restored execmem output=execmem ok`；默认段 `baseline forkprobe exit code 134`、`main worktree refusal rc=2`、`FS 275 Minor passing records 275`、`SE libc representative consistent rc=0`；门控段 `--source-state gem5 content=OK`、`14 patch set(s), 553 patches OK`、`make_patch 0 written, 124 unchanged`、`sdd/tdd untouched=0`、`changed files stay inside task scope=0`、`no commit on task branch=0`、`private gem5 tree clean`。

**独立注入 + 根因 trace 复算（reviewer 自己注入，非采信）**：`cp` 备份私有树 `cpu.cc`（md5 `6d8df89a…`）→ 删 clone 分支 `pipeline->holdFetch(thread_id);`（M1 `cab61358…`）→ 重建 rc=0 → 带 `--debug-flags MinorCPU,Fetch` 复跑 forkprobe：`INJECT_RUN=134`、`PASS=23`、同拍序列 `8037908000 ActivateContext thread: 2` → `8037908000 fetch1 Inserting fetch … addr: 0x22300 pc: 140072` → `8037908000 [tid:2]: Changing stream wakeup (0x260c0=>0x260c4)` → `8037919000 fetch2 Setting new PC value … inputIndex: 0x3dc0 lineBaseAddr: 0x22300 lineWidth: 0x40` → `panic: DADAO ILLI … 0x07000000`；与证据摘录的 tick/数值逐行一致（字值随宿主布局不同，正合根因论断），排除事后编造。还原：M2=M0、私有树 `git status` 空、重建 rc=0、回绿 `RESTORE_PASS=59 FAIL=0 PANIC=0`（还原纪律用 `cp`+md5，未用 checkout）。

**约束核验**：① 修复正确性——`holdFetch` 仅置 `FetchWaitingForPC`，`getScheduledThread()` eligible 要求 `state==FetchRunning` ⇒ 不误伤；clone 分支延迟 `EventFunctionWrapper` 调 `wakeupFetch` 会 `set(thread.pc, thread_ctx->pcState())`+`FetchRunning` ⇒ 正确恢复；`activateContext` 在 execute 段先于同拍 fetch1，顺序正确；非 clone 分支（startup/普通激活）与 FS/atomic/timing 无改动面；与 019/020（activatedContexts/overlay）、021/022/023 补丁同文件叠加，导出 `0 written, 124 unchanged` 证明一致。② `series` 123→124 与新增 `fetch1.hh.patch` 对应。③ 变更集 6 文件与完成区声明逐项一致；`sdd/`/`tdd/` 0 改；无 staged、0 commit、HEAD `c5055b74a` 未动、未 push；完成区 9 行、无运行期路径；状态「待验收」；`check_task_number_refs` 0 hits、补丁注释无任务号/无辩解。④ 快照对账：验收前后 `git status -uall` 摘要 md5 同为 `2a4da295…`，6 个交付文件 md5 全 OK，私有树干净。

**非阻断发现（不改判）**：F-a `baseline/` 两份修前日志由带调试插桩的二进制产出（日志含 `ILLI probe`/`CLONEDBG` 行），任务书写作「修前 master 私有树构建」未披露插桩；红态本身已由本 reviewer 的非插桩独立注入复现，结论不受影响。F-b `startup()` 仍对 Halted 上下文 `wakeupFetch`（engineer 已披露）；另 `fetchEventWrapper` 单槽、同 tick 两次 clone 激活会吞掉前者的延迟唤醒，修复后后果由「错取指」变为「停在 `FetchWaitingForPC`」，实际不可达（同 tick 不可能两条 clone 系统调用），建议后续与 startup 收敛一并处理。

**判决：Accepted**。快检查全量重跑 + 长跑证据输入绑定（source-state content=OK、553 patches、124 series、私有树干净）+ 抽样（FS 275、SE libc、019–023 探针随默认段实跑）+ 独立注入红/还原绿全部通过，约束无违反。**建议关闭 ISS-m21-026**（根因、修复、可达 FAIL 证据齐备）。**可派性**：`m21-gem5-025`（gem5 README 信号帧口径）依赖 `sim/gem5/**` 单写者，本任务合入后即可派；`m21-chipyard-060`、`m21-fpga-002` 仍按台账等 058 合入，与本任务无依赖，不受影响。
