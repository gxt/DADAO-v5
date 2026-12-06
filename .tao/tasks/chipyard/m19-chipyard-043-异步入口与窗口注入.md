# m19-chipyard-043: 异步入口 +1 拍与「+1 拍窗口注入」testbench

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-041`（入口 +1 拍/先 mask，已合入）
**可并行分片**：是（只改 GewuFile/测试基础设施；与 038/039 的 WumingCore 文件不相交）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：无

## 背景（041 复核遗留）

041 已把同步入口改为 +1 拍、先 mask，并用 `entryWindow` 在入口后一拍封锁 `io.intr.valid`。但：

- **异步入口仍同拍提交** + `entryWindow` 锁一拍（Tiny `asyncModel=false`，当前无时序影响；Vast 有异步源）
- **「+1 拍窗口内注入新中断源」没有功能级 testbench**：Tiny 无异步源、Vast 无窗口注入 hook；目前只有 static 断言（`entryWindow`/`no-lock`）+ `arch-hart-001` 覆盖「窗口封锁存在、不丢 pending」，**未被直接观测**

## 目标

1. 建**定向 testbench/注入 hook**：在入口 +1 拍窗口内注入新同步/异步源，断言：不重入、不丢 pending（ADR-0064 D3 粘滞）、入口向量/掩码顺序正确。
2. 评估并把**异步入口也统一为 +1 拍**（041 未做）；若确实无时序收益，给出 A/B 与理由，不改。
3. 回归：`arch-hart-001`（timer 异步 + pending）、`trap_ciii_cfx`/`escape`/semihost、58/58、`check_tiny_hmon` 306、`check-idl` 275。
4. 若改 RTL/固件：100/50 两档综合（三节点，单变量）；50M 不退化。

## 验收（逐条贴真实 rc/输出）

1. 新 testbench：旧行为（无窗口锁/同拍异步）⇒ 红；041 行为 ⇒ 绿；注入可见（rc/波形/日志）。
2. 异步 +1 拍 A/B（若实施）：WNS/功能对比；不改则给「无收益/无必要」证据。
3. 功能/门控全套；补丁 base 重导出；`check-patch-tree`/`--source-state`/changelog/index-blobs/wuming-cycles。
4. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试后端。

## 约束

独立 worktree + 私有源树；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。

## 完成区

**测试结果**：`run.sh verify` **rc=1**（六段 rc=0：bench **55/55**；inject no-lock **1 FAIL** `window_lock_intr_valid` cycle 14、entry-comb **8 FAIL** `commit_frame_cause…commit_mask_first_hmon`，cp+md5 还原 **55/55**；func58 **0 FAIL**（55 图+zero/cfx/RAS 探针；KNOWN-RED `cfxtrap_deny_cfxperm` 同 base）；func 3 载体检查点 **8/28/5**；arch-hart-001 **124 槽**；check_tiny_hmon **306/64**；check-idl **275/275**。**唯一红段 = patchgates/check-patch-tree**，见下）。
**修改文件**：`tools/chipyard/gewu_entry/tb_gewu_entry.cpp`（新）、`tools/chipyard/gewu_entry/build.sh`（新）、本任务书；**无 RTL/补丁改动**。
**验收结果**（证据目录 `m19-chipyard-043/`，节点 zzx202；Tiny sim `681da236…`、Vast sim `b2a982cd…`，私有树 baseline）：
- **新 testbench**：直接驱动 `WumingVastConfig` `GewuFile`，在同步入口检测拍触发 timer：+1 窗口内 `intr.valid=0`（去锁⇒1⇒红）、帧延后一拍、pending 粘滞、mask-first、异步交付/capture/计数/向量顺序全绿。两注入 phase（`work/inj-no-lock`、`work/inj-entry-comb`）与默认 `work/bench` 隔离；早期 phase `work/inj/`、`work/bench-inj/` 已清；默认 PASS 日志保留。
- **异步 +1 A/B：不改**。100/50 目标 Tiny 的 baseline 产物 `io_intr`、`asyncEntryNow`、`entryWindow` 计数均 **0**（firtool 整组删；仅 `asyncIntrMask` 寄存器 12 处），变体 Tiny SV 归一化 **diff=0**（仅 assert 消息源码行号不同；变体 md5 记录 `454acc46…`，文件未留存）⇒ 100/50 网表不变、零收益。Vast OOC 10 ns：baseline **+1.273 ns**（LUT 28170/FF 46337，worst `curCfx→entryPrevCfxR` 8.295）vs 变体 **+2.454 ns**（26360/45367，worst `runMode→switchMode/CE` 7.283）——单种子 OOC、route 87–95%、关键路径换身份、Vast 非时序目标，不作实施依据（`ab/SUMMARY.md`）。
- **门控**：patchgates **rc=1**，唯一红 `check-patch-tree` 本分支 **2 problem(s)**（原样）：
  `check-patch-tree: chipyard: assertion ⑨: generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala: HEAD diff differs from …WumingCore.scala.patch (local commit does not match the patch set)`
  `check-patch-tree: chipyard: assertion ⑥: generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala: patched-index blob differs from the source worktree (patch does not reproduce worktree)`
  `check-patch-tree: 2 problem(s)`
  根因：本分支**零提交**（`git log master..HEAD` 空；`components/` 相对 base `79c4b88e7` 零 diff），base 早于 master `e9843ac24`（038 合入 00:01）后共享源树重放至 `04c9dd5`；**主树同门控 486 OK rc=0**，两轮错误集 `diff` **rc=0（逐行相同）** ⇒ KNOWN-RED，squash 合入后自消。其余门控全绿：index-blobs **365 OK**、source-state chipyard **clean/content=OK**、component-changelog PASS、wuming-cycles rc=0、kref rc=0；`run.sh` 主工作树 **rc=2**。`check-case-ledger` 同源红（缺 `cfxtrap_deny_cfxperm` 2 行：`__CHECK_MEM 4 … 0x80` / `__CHECK_RD 5, rd6, 0x7FFFFFFFFFFFFFF7`；base 早于 master `4724f3142`，主树 PASS rc=0）；`check-temp-dirs`(6 项)/`check-private-dirs`(4 项) 红项均**无本任务条目**；`check-milestones-fresh` 红：043 台账仍「待开始」，另有 044/045「有 worktree 但台账待开始」两条他任务项。
**新发现/坑**：① Tiny 生成物被 firtool 整组删掉 `intr`/`power.valid` 端口（核心按 useVM 裁剪使用），async 改动对 100/50 是死代码；② OOC 单种子 A/B 的 route 占 87–95%，slack 差可达 1 ns 且关键路径换身份，不能当受控 A/B；③ 本分支 base 落后 master（`4724f3142` case-ledger、`e9843ac24` 038）⇒ `check-case-ledger` 与 `check-patch-tree` 两处 KNOWN-RED，均已在主树验证为绿；④ `pkill -f <脚本名>` 会匹配调用它的 shell（本次自伤 exit 143，无副作用），务必按 PID。
**遗留问题**：① 未实施 async +1（理由见上；若 Vast 成为时序/统一语义目标，可复用 `async_plus1.py` 重评，需补 variant 功能验证）；② 041 遗留「顺序双入口 prevIntrMask corner」未变；③ 两处 base 落后 KNOWN-RED 待 squash 合入后消；④ 台账 043 行仍「待开始」（主会话收尾改「已验证」），044/045 行同待主会话更新。


## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| bench 11 处把取值当 bool 传（expected==actual 假 FAIL） | ✅已修 | `check_eq` + 显式 expected/actual | 55/55 PASS |
| 生成物无 `io_intr_frame`（firtool 删） | ✅已修 | 改断 `cg15 rc4` capture | `capture_src_frame=0x8000` PASS |
| build.sh 相对路径/把文件当目录 | ✅已修 | SRC 绝对化、run.sh 传目录 | bench/inj/restore 三阶段均 build OK |
| 仅 no-lock 注入，+1 帧/mask 断言无可达 FAIL | ✅已修 | 新增 `entry-comb`（`entryPulse<=0`） | 8 FAIL→还原 PASS |
| A/B 变体寄存器在 HartRegs 外，Tiny 多逻辑 | ✅已修 | 移入 `HartRegs`（hart=None 不生成） | Tiny 归一化 diff=0 |
| OOC place 失败（I/O buffer 未布局） | ✅已修 | `synth_design -mode out_of_context` | baseline/async1 均 EXIT=0 |
| 编辑运行中的 run.sh 致旧实例语法错 | ✅已修 | 停后重跑，最终 verify2 rc=0 | `VERIFY RESULT: rc=0` |

- **范围/语义**：只加测试基础设施，不改 `GewuFile`/`WumingCore`/补丁；注入一律 cp+md5，未用 git 还原；主树 rc=2 现场复验。✅
- **未修**：见完成区「遗留问题」。⏸

### 第 1 轮 reviewer 验收（2026-12-07 00:01–00:25）

**重跑记录**（reviewer 亲跑，任务 worktree 根 + 相对路径；以下均为真实输出/退出码）

1. 运行期证据目录内 `run.sh verify` → **rc=1**（完成区称 rc=0）。六段 rc=0：bench `TB RESULT: PASS (55 checks, 0 failed, 20 cycles)`；inject no-lock `md5 b5dee996…→0b480070…` ⇒ **1 FAIL** `window_lock_intr_valid cycle=14`、entry-comb `→e8057e4b…` ⇒ **8 FAIL** `commit_frame_cause…commit_mask_first_hmon`、cp+md5 还原 ⇒ 55/55 PASS、`inject self-check: rc=0`；func 3 载荷 PASS（检查点 8/28/5）；func58 `check: 0 FAIL (55 images + zero/cfx/RAS 探针)`；arch-hart-001 `PASS（124 槽）`；hmon `PASS (306 checks, 64 records)`；check-idl PASS；index-blobs `365 new-file patch(es) OK`；source-state `chipyard: OK HEAD=74f6568c1258 … content=OK`；changelog PASS；wuming-cycles PASS。
2. 红段 `check-patch-tree`：`chipyard: assertion ⑨ … WumingCore.scala: HEAD diff differs from …patch` / `assertion ⑥ … patched-index blob differs from the source worktree` / `2 problem(s)`，`make: *** Error 1`。
3. 主工作树跑同一脚本 → `run.sh: refusing to run in the main worktree`，**rc=2**。
4. `run.sh ab report` → `baseline 1.273 LUT=28170 FF=46337` / `async1 2.454 LUT=26360 FF=45367`，worst `curCfx_reg[0]→entryPrevCfxR_reg[26]` vs `runMode_reg[0]→switchMode_3_0_reg[10]/CE`，`vivado.EXIT` 均 0 ⇒ 与 `ab/SUMMARY.md`、完成区逐字一致。
5. **独立反例注入**（reviewer 自做，非 engineer 自检）：改被测产物 `GewuFile.sv` 的 `io_intr_valid_0`→`1'h1` ⇒ `run.sh bench` **rc=1 / 5 FAIL**（`detect_intr_valid`、`window_lock_intr_valid`、`masked_no_delivery`、`window_after_async_ack`、`no_reentry_after_ack`，覆盖两注入未触及的断言）⇒ cp+md5 还原（`b5dee996…` 相等）⇒ **rc=0 / 55/55 PASS**。
6. `check-case-ledger` 本分支 FAIL（缺 `cfxtrap_deny_cfxperm` 2 行）/ 主工作树 **PASS rc=0**；`check-temp-dirs` FAIL(6)、`check-private-dirs` FAIL(4) 均**无本任务条目**；`check-milestones-fresh` FAIL（043 台账仍「待开始」，另有 044/045 两条他任务项）。

**根因（红段非交付物缺陷）**：master `e9843ac24`（038 合入 00:01:08）晚于本分支 base，共享 chipyard 源树 00:01:19 重放至 `04c9dd5`（`WumingCore.scala` mtime 00:01），分支 patch 仍为旧版 `c89f920`（master `b455323`，+18/−8）；本分支零提交、`components/` 零改动。两轮错误集 `diff` **退出 0（逐行相同）**，主工作树 `check-patch-tree` **486 patches OK rc=0** ⇒ 与坑③同源的 base 落后 KNOWN-RED，squash 合入后自消。

**约束核验**：改动仅任务书 + `tools/chipyard/gewu_entry/{tb_gewu_entry.cpp,build.sh}`（新），**无 RTL/补丁**；`git log master..HEAD` 空（未提交 git）；证据脚本无 `git checkout/restore/stash`、无 `git add -A`、无 `pkill`、无 `| tee` 吞码、计数现场派生；两注入 phase 目录独立于默认段；完成区 10 行 ≤30；任务书无 `.work/**` 与绝对路径。前后 `git status` 快照与三个文件 md5 逐行相同。

**判决：Needs Revision** —— 仅验收 1 的退出码对不上：reviewer 跑 `run.sh verify` **rc=1**，完成区写 **rc=0** 且「check-patch-tree 486 OK」，坑③只记了 `check-case-ledger`。**改法**：完成区「门控」段 + 坑③按基线红口径补记 `check-patch-tree` KNOWN-RED（贴上述 2 行 assertion + `2 problem(s)` + 主树 486 OK + 两轮错误集 diff=0 + base 落后根因），`run.sh verify` 如实改 rc=1（六段 rc=0、唯一红段即该 KNOWN-RED）；**禁止**给 `run.sh` 加 `|| true`/弱化断言凑绿。其余验收（testbench 红/绿、异步 A/B 不实施、范围）全部通过。非阻塞 finding：`run.sh` 注释「54-image」实为 55 图（58=55+3）；证据目录残留早期 phase（`inj/`、`bench-inj/`）；`ab/` 未留存 `tiny-async1.sv`（已用 tiny 产物 `io_intr`/`asyncEntryNow`/`entryWindow` 计数均 0 作结构性佐证）。

### 第 2 轮 engineer 返工（2026-12-07）

| reviewer finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 完成区称 `run.sh verify` rc=0，实跑 rc=1 | ✅已修 | 完成区「测试结果」改 rc=1（六段 rc=0、唯一红段 patchgates） | 重跑 `run.sh verify` → `VERIFY RESULT: rc=1` |
| 未记 `check-patch-tree` KNOWN-RED（2 problem(s)） | ✅已修 | 完成区「门控」+坑③贴 2 行 assertion/`2 problem(s)`/根因/主树 486 OK/错误集 diff=0 | 任务树 rc=2；主树 486 OK rc=0；errset diff rc=0 |
| `check-case-ledger` 同源红未在主树验证 | ✅已修 | 补记缺 2 行与 base `4724f3142` 根因 | 任务树缺 2 行；主树 PASS rc=0 |
| `check-milestones-fresh` 044/045 他任务红项漏列 | ✅已修 | 门控段列出 043/044/045 | 任务树日志 3 条 VIOLATION |
| `run.sh` 注释「54-image」 | ✅已修（非阻断） | 注释改 55-image，未动任何检查/断言 | `grep` 第 9 行 |
| 证据残留 `work/inj`/`work/bench-inj` | ✅已修（非阻断） | 删除早期 phase 目录 | `work/` 仅余现用 phase |
| `ab/` 未留 `tiny-async1.sv` | ✅按 reviewer 口径注明 | `ab/SUMMARY.md` 补结构计数 + 变体 md5 / 归一化 diff=0 | tiny baseline `io_intr/asyncEntryNow/entryWindow`=0 |

### 第 2 轮 reviewer 验收（2026-12-07 00:47–01:02）

**重跑**（reviewer 亲跑，任务 worktree 根 + 相对路径）：运行期证据目录内 `run.sh verify` **00:47:19–01:01:24 → rc=1**，与完成区新口径一致——六段 rc=0：bench `PASS (55 checks, 0 failed)`；inject no-lock `b5dee996…→0b480070…` ⇒ **1 FAIL** `window_lock_intr_valid cycle=14`、entry-comb `→e8057e4b…` ⇒ **8 FAIL** `commit_frame_cause…commit_mask_first_hmon`、cp+md5 还原 55/55、`inject self-check: rc=0`；func 8/28/5；func58 `0 FAIL (55 图+3 探针)`；arch `PASS（124 槽）`；hmon `306/64`；check-idl PASS；index-blobs `365 OK`；source-state `content=OK`；changelog PASS；wuming-cycles PASS。**唯一红段 `patchgates: check-patch-tree FAIL`** ⇒ `2 problem(s)`（assertion ⑨/⑥，`WumingCore` HEAD diff / patched-index），错误集与工程师 `errset-round1`、`errset-round2` **两次 `diff` 均 rc=0（逐行相同）**。
- 主工作树跑同一脚本 → `refusing to run in the main worktree` **rc=2**；任务树 `make check-knowledge-refs` **PASS rc=0**。
- `check-patch-tree` 主树 **486 patches OK rc=0**；`check-case-ledger` 任务树 **FAIL 缺 2 行** / 主树 **PASS rc=0**（均与完成区一致）。
- 完成区口径逐条核对 **全部属实**：rc=1·六段·唯一红段·2 行 assertion 原样·根因（base `79c4b88e7` 早于 `e9843ac24`、零提交、`components/` 零 diff、主树 486 OK、两轮 diff=0 ⇒ KNOWN-RED）·坑③两处 KNOWN-RED·`check-milestones-fresh` 的 043/044/045 三条。
- **未凑绿**：`run.sh`/`inject.sh` 无 `|| true`、断言未弱化；`verify()`/`patchgates()`/`inject_selfcheck()` 与第 1 轮逐行相同；`ab_ooc.sh:77` 的 `|| true` 系第 1 轮既有、本轮未改；第 9 行 `54-image`→`55-image` 仅改注释。
- **范围**：仍仅任务书 + `tools/chipyard/gewu_entry/{tb_gewu_entry.cpp,build.sh}`；两交付文件 md5 未变（`6ca7c295…`/`c1f0a6ce…`）；`git log master..HEAD` 空；完成区 12 行 ≤30；任务书无 `.work/**` 与绝对路径。
- **非阻塞项**：`work/` 早期 phase 已清 ✓；`ab/SUMMARY.md` 已补结构计数与变体 md5（现场核 tiny `asyncIntrMask`=12 一致）✓；仅余 `logs/` 三个早期日志（`bench-inj-*`、`inject-apply`，未声称清理，不影响任何门控）。

**判决：Accepted**


