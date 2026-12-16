# m21-chipyard-051: wuqing ID/EX/MEM 主干与冒险按 Rocket 重整

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-049`（规格，T1）、`057`（Gewu 复用接口规格）、`050`（前端，T2）；同组件串行
**可并行分片**：否（`WuqingId`/`WuqingCore`/`WuqingExecute`）
**预估**：24–40 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树）

## 背景与口径

用户 2026-12-14 裁定：按 Rocket 结构重整 wuqing，拍数按实测重判；与 Rocket 不冲突的直接照做。本件实现 T3：

- 取消 ID 第二拍（退出 036 `idSecondCycle`/ID1→ID2），ID 恢复单拍：译码 + 读口 + 冒险；
- 立即数生成在 EX；ILLI 合法性仍在 ID 用指令位判定；
- 三档前推 EX/MEM/WB→ID，ID 显式 `id_ex`/`id_mem`/`id_wb`/`id_sboard`/`id_load_use` 冒险；scoreboard 置位边界移到 WB；
- 控制转移在 EX 算、**MEM 重定向**；所有指令经 EX→MEM→WB 寄存边界；EX 单级组合；
- 第三源（`cs.*`/FMA）用 **ID 显式第三源读拍**（stall 1 拍），删除 `second` 重放（如与 050 接口变化需同步）；
- 保留 040/042 的写口按 bank/槽结构、041 的 RegFile 写口按 bank 结构与 WB 入口预译码（适配新的 ID 单拍/scoreboard 置位 WB 位置）；
- 046 的 `auxCaptured` 在 MEM 本件不动，由 T5（052）退出。
- 重定向接入沿用前端现有 `redirectValid`/`flushAll` 接口；Gewu 交互按 057 规格复用现有接口（组合读捕获、寄存提交/等待，不造 wrapper）。

## 目标

1. `WuqingParams`/`WuqingConfigs` 去除/废弃 `idSecondCycle` 与 `wbSecondCycle` 现行机制；ID 单级。
2. 读口/前推选择：EX/MEM/WB 三档（仅单结果普通写；多目的/MDU 走 WB 排空，见后续 T6）；写回前推端口与 bank 写口一致。
3. 冒险判定：显式三档 + scoreboard（置位在 WB；清位/属主 tag 规则写清）；WAR/RAW/WAW/load-use 专项。
4. 控制转移：EX 计算比较/目标并寄存，MEM 统一重定向；冲刷惩罚按实测重标（不要求保持旧值）。
5. 异常检测分布：ID（ILLI）、EX（MALIGN/RASOF/RASUF 等）、MEM（访存/帧相关检测）；仅 WB 提交（Gewu 写点在 T6/054 迁移；本件保持异常汇总到 WB 的接口清晰可替换）。
6. 结构证据：无跨级组合直通（列出现有直通并逐个消除或说明）；保留 040/041/042 收益，量化 LUT/FF 与旧基线对比（仅记录）。

## 验收

1. 275/275 签名 + 40/40 trace 零差；冒险专项（背靠背 RAW/WAW/WAR、EX/MEM/WB 前推、load-use、第三源、`cs.*`/FMA、分支/跳转/返回、异常边界、冲刷）。
2. 周期：新结构逐镜像拍数记录（T7 重标，不以旧值作判据）；语义零差是硬判定。
3. 结构：`idSecondCycle`/`second` 重放不再作为现行机制；无 ID1/ID2；冒险/前推/scoreboard 边界与规格逐条一致；注入“去掉一档前推/恢复 ID 第二拍/漏 hazard 判定/scoreboard 仍 ID 置位”⇒ 对应断言红；`cp`+md5 还原回绿。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；不改 `sdd/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 chipyard wuqing 补丁 + `docs/core-wuqing-microarch.md`（回填实现偏差）+ `changelog.md` + 任务书；Rocket 只结构参考。
- 组件补丁私有树 `make_patch`；证据脚本运行期证据目录 `run.sh`；后台/日志/`*_EXIT`。
- 若与 T1 规格有未覆盖冲突，写「待裁定」，不擅自选。

## 待裁定

- 无。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 pass=29 / fail=0（新增 input-binding 检查）：275/275 签名零差（`compare_signatures: 275 images, 0 failing`）、40/40 trace 零差（`trace_report: 40 cases, 0 failing`）、ID 定向 bench 56 检查点全过（`pass=56 fail=0`）、SoC 定向冒险镜像 12 检查点全等且 MALIGN 异常边界退休记录存在、input-binding `trace-id` 计数均为 0；`run.sh --inject` pass=56 / fail=0（4 路注入对应断言红、`cp`+md5 还原后 bench/struct/hazard 镜像回绿）。
**修改文件**：`docs/core-wuqing-microarch.md`；`hdl/chipyard/changelog.md`；`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/Wuqing{Id,Core,Buses,Execute,Memory,Decode,Params,Bench}.scala.patch`；`hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WuqingConfigs.scala.patch`；本任务书。
**验收结果**：从交付源重建 `make verilog CONFIG=WuqingTinyTraceConfig` rc=0、Verilator 默认目标 rc=0；证据 state-trace 的 sim（md5 `f06ee74f21ecfae1cade266982f8cdd8`）、365 个生成 SV（`WuqingCore.sv` md5 `1f4da4dc639420d262d066cced8bb8bd`、`WuqingMemory.sv` md5 `e2c189d66a5b0054b771ee1b53408b10`）与 elaboration 日志（md5 `4face1a49fa8c4d1506a12dd2d073963`）已同步；`grep -c trace-id` 交付补丁/源/证据 SV/elaboration 日志均为 0（证据目录 `input-binding.log`）；`struct_check: checks=45 fail=0`；275/275 + 40/40 + 冒险镜像全绿；周期记录写入运行期证据目录的 `cycle-record.json`（`total_instruction_spans=3117156`、`total_instructions=537546`、`mul_first_write_min=11`、`div_rem64_first_write_min=69`、`cfx2rd_gap_median=11.0`；report-only）；门控 `check-patch-tree`（13 补丁集 / 547 patches OK）、`check-source-state`（chipyard: OK HEAD=d84dc59ae4c8 count=1 clean=True expected=1 content=OK）、`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-manifests-guard` rc=0；`sdd/` 零改动；变更集仅本任务 scope 内文件。
**新发现/坑**：① 源字段 4 同时是真实寄存器值，译码必须用 `srcAValid/srcBValid/srcCValid` 区分缺省与寄存器 4（`srcCIdx =/= 4` 会误判）；② Memory `curValid` 必须含 `state===PUSH && pushAfter=/=IDLE`，否则 block load 中间 push 周期漏 dest hazard；③ `cfx2rd` 须在 `id2ex`/`ex2mem` 存在 `CFX2RC`/`TRAP`/`ESCAPE` 时由 `cfxWriteBusy` stall，防紧跟写后读旧 Gewu 值；④ 多周期 MDU 发射需 `mcOlderBusy` 等待更老 EX/MEM/MEM-cur 指令提交以保程序序；⑤ Memory accept 顶部统一处理 `ib.exRedirect` 才能覆盖 C3b SPILLPUSH call，MemRAS 成功时需补 ret 目的写条目；⑥ ID harness 暴露阶段输入/冒险输出后，前推/load-use/第二拍可直接做 0 拍级 RTL 断言；⑦ 证据期旧 sim 曾残留 simulation-only `trace-id` 打印导致交付源/证据输入不一致，重建后 `run.sh` 增加 input-binding 检查（补丁/源/证据 SV/elaboration 日志 `trace-id` 均须 0 并记录 md5）。
**遗留问题**：✅已修 reviewer 阻断（输入绑定）：从交付源重建 sim（`make verilog` rc=0 + Verilator 默认目标 rc=0）并同步证据 state-trace sim/365 生成 SV/elaboration 日志，重跑默认段 29/0 与 `--inject` 56/0；✅非阻断：附录 B 允许表补 `mem.io.curValid/curDstInfo → ID`、`ex.io.rf0InFlight ← wb.io.rf0Push/rf0Pending`，删除 dead `drainFwd` 并更新 struct_check；`WuqingPipeHarness` 仅保编译，建议后续显式退役或接回 SoC 级等价断言；周期 `cfx2rd` gap 3→11 / spans +11.2% 为结构性代价，交 T5/T7 重标。

## 审阅记录

#### 第 1 轮 engineer 自审
自主逐行审查改动（`WuqingId/Core/Buses/Execute/Memory/Params/Decode/Bench` + `WuqingConfigs.scala`）后的 finding 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| ID 读取用 `srcBIdx/srcCIdx =/= 4` 判源有效性（寄存器 4 被误当缺省） | ✅已修 | `WuqingCtrl`/`WuqingDecode` 增 `srcAValid/srcBValid/srcCValid`，ID/EX 改用 validity 位 | 275/275 签名零差；ID bench `special`/`fma` 检查通过 |
| `WuqingMemory.curValid` 未覆盖 `PUSH && pushAfter != IDLE`，block load 中间 push 周期漏 hazard | ✅已修 | `curValid` 条件补 PUSH 分支；ID `curHit`/`curDstInfo` 纳入 RAW/WAW/load-use | 275/275（`ldm.o_rrri_ra` slot5 等）零差；ID bench `cur-hazard` 通过 |
| `cfx2rd` 与在飞 `cfx2rc`/`trap`/`escape` 同 Gewu 写口竞争，可读旧值 | ✅已修 | Core 增 `cfxWriteBusy`（`id2ex`/`ex2mem` 写类），ID `cfxHold` stall | 275/275 中 `cfx2rc`/`cfx2rd`/cfxtrap 镜像零差 |
| MDU 多周期发射可越过更老 EX/MEM 指令，破坏退休程序序 | ✅已修 | Execute `mcOlderBusy` 输入置 `mcCan`，Core 接 `ex2memValid || mem2wbValid || mem.io.curValid` | 275/275 与 40/40 trace 零差 |
| EX 重定向未覆盖 Memory accept 的通用路径（C3b SPILLPUSH call 漏重定向）、MemRAS ret 目的写条目缺失 | ✅已修 | Memory accept 顶部统一 `ib.exRedirect`→`ctrlRedirectValid/Target`；MemRAS 成功补 `cur.wbEn` 目的写条目 | 275/275（`call_rrii_ra`、`ret_riii_ra` 等）零差；hazard 镜像 call/ret 通过 |
| 结构检查 token 误扫注释中的 `replay`（契约说明被当违规标识） | ✅已修 | `struct_check.py` 先去 Scala 注释再查代码标识，并加跨级前推来源允许表/禁止直连模式检查 | `struct_check: checks=43 fail=0`；注入 4 路均对应断言红 |

#### 第 1 轮 reviewer 验收

**重跑记录（全部本人在仓库根执行，贴真实输出/退出码）**
1. 运行期证据目录内 `run.sh` → `EXIT=0`、`=== summary: pass=28 fail=0 ===`；`compare_signatures: 275 images, 0 failing`、`trace_report: 40 cases, 0 failing`、`=== hazard bench: pass=56 fail=0 ===`、`hazard: all checkpoints match slots=12`、`struct_check: checks=43 fail=0`、`cycle_record: {..., "cfx2rd_gap_median":11.0}`；`check-patch-tree / check-source-state(content=OK) / check-component-changelog / check-index-blobs / check-knowledge-refs / check-manifests-guard` 全 rc=0；`scope: sdd/ zero change`、变更集 12 文件 —— 与完成区逐项相符。
2. 运行期证据目录内 `run.sh --inject` → `EXIT=0`、`=== injection summary: pass=56 fail=0 ===`；4 路均结构断言红 + 行为断言红（`FAIL: fwd-mem: srcA value`、`FAIL: base: outValid`、`FAIL: load-use: stalled`、`scoreboard-set-anchor-at-wb-commit`），`restored source md5` 与基线相等、`git diff name set unchanged`，回绿 56/0 + `struct rc=0` + 冒险镜像绿；注入用独立 `phase-*` 目录，不与默认段共用。
3. 独立注入（reviewer 自选，非上述 4 路）：`WuqingId` 的 `val wbFwd = …` 改 `false.B` ⇒ `struct_check rc=1`（`FAIL: id-three-tier-forwarding missing=val wbFwd = !exHit && !memHit && wbHitS && io.wbDst.single`）、`bench rc=1`（`FAIL: fwd-wb: srcA value expected=0xbbb actual=0x111`，`pass=55 fail=1`）；`cp` 还原 ⇒ md5 与基线相等、`git diff` 名集不变、`bench 56/0`、`struct rc=0`。
4. 结构：现行路径 grep 无 `idSecondCycle/wbSecondCycle/ID1/ID2/second/replay`（仅历史节与旧任务书）；ID 单拍，`thirdPhase` 次拍只读 srcC、不重放首拍；`imm` 在 EX；`exRedirect` 在 EX 算、MEM 接受拍统一重定向且被 `wbRedirect` 屏蔽；`mem.io.in.valid := ex2memValid` 全指令过 EX→MEM→WB；Core 内无 `ex.io.* → id.io.*` 组合弧，其余跨级弧均源自级间/状态寄存。
5. 证据脚本审核：以 `git rev-parse --show-toplevel` 推根并与主工作树比对，本人在主工作树实跑 → `run.sh: refusing to run in the main worktree`、`EXIT=2`（主树 status 0 行）；覆盖计数现场派生（checkpoint 数现场 `re.findall`）、变更集 = 未提交 ∪ `BASE..HEAD`；各断言均有可达 FAIL（4+1 路注入实证）。
6. 周期探查：同图 `gap` 直方图 1:443 / 2:553（无全局串行化）、`EX→retire` 双峰 2–3 与 8–11 各镜像同形；`cfx2rd` 依赖方在写口排空下一拍才发射（排空 44331 → ID 44332）；MEM 接受条件与旧结构仅 `resValid→mem2wbValid` 改名 ⇒ 非死锁、非本件新增串行化（见非阻断③）。
7. 快照对账：验收前后 `git status -uall` 均 12 文件、逐文件 md5 不变；`HEAD=418542657`，未提交未 push；`sdd/` 0 改；`check_task_number_refs --root .` PASS 0 命中；任务书与完成区无运行期路径、`**状态**`=待验收。

**阻断（输入绑定）**：交付源 ≠ 被测 sim。`grep -c trace-id`：交付补丁 0、证据目录生成 SV 1、由当前树新跑 `make verilog` 0；把证据期构建与新构建的生成 SV 目录 365 个文件逐 md5 比，仅 `WuqingCore.sv`（少一条 simulation-only `trace-id` 打印，`$fwrite` 76→75）与 `WuqingMemory.sv`（仅源位置注释）不同，`WuqingCore: params` 逐字相同；证据日志内确有 `trace-id` 行，而证据目录记录的 elaboration 输入已无该打印（输入/输出自相矛盾）⇒ 275/40/冒险镜像全部由旧 sim 跑出，交付补丁从未被该 sim 覆盖。按「输入不一致 ⇒ 证据无效」判 **Needs Revision**。

**最小修法（二选一）**：① 从交付源重建 SoC sim（本人已验证私有 chipyard 树 `make verilog CONFIG=WuqingTinyTraceConfig` rc=0、默认目标 `make CONFIG=WuqingTinyTraceConfig` rc=0；该树无 `sim` 目标，`make sim` rc=2）→ 同步证据目录的 sim / 生成 SV / elaboration 日志 → 重跑 `run.sh` 默认段与 `--inject` 并更新完成区（约 25 min）；② 若该 `trace-id` 调试打印本应保留，加回 `WuqingCore.scala`、重新导出补丁并过 `check-patch-tree`/`check-source-state`。本人已用重建 sim 抽 `cs.eq_rrrr_rd`、`ldm.o_rrri_rd` 两例：`compare_signatures: 2 images, 0 failing`（rc=0、18/21 槽全等、无未写槽）⇒ ① 低风险；为保持只读复核，重建产物已还原为验收前状态（sim md5 与验收前一致）。

**非阻断 findings**：① 附录 B 允许表未逐条列 `mem.io.curValid/curDstInfo → ID`（状态寄存来源）与 `ex.io.rf0InFlight ← wb.io.rf0Push/rf0Pending`，建议补两行；② `WuqingPipeHarness` 176 项定向覆盖（029/030/044 的 FP/kill/RAS 专项）本件仅保编译不再运行，建议接回或显式退役并补 SoC 级等价断言；③ `cfx2rd` gap 3→11、`first_write` 中位 10、spans 3117156（历史 2804278，+11.2%）是「非 single 结果不前推、依赖方等 WB 提交 + 写回队列排空」的结构性代价，周期项已全标「待重标」不作判据，建议 T7/055 评估 cfx2rd 是否加前推档；④ `WuqingId` 的 `drainFwd` 只定义未使用（值经 `readValue` 的 `wbHit` 进 `baseVal`）而结构检查要求该串，建议加注或删。

**判决：Needs Revision** —— 仅「输入绑定」一项不过；其余验收命令与硬约束（范围 12 文件、`sdd/` 0 改、不提交不 push、门控 rc=0、注入可红可绿、快照一致）全部通过。

#### 第 2 轮 engineer 自审（返工）
| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| reviewer 阻断：交付源/证据 sim 输入不一致（旧 sim 含 simulation-only `trace-id` 打印） | ✅已修 | 从交付源执行 `make verilog CONFIG=WuqingTinyTraceConfig` + Verilator 默认目标重建 sim；同步证据 `state-trace` 的 sim/365 生成 SV/elaboration 日志；`run.sh` 增 input-binding 检查、`struct_check` 增 trace-id 检查 | `trace-id` 计数：交付补丁/源/证据 SV/日志=0；默认段 `pass=29 fail=0`；`--inject pass=56 fail=0` |
| 非阻断① 附录 B 允许表漏 2 条 | ✅已修 | 补 `mem.io.curValid/curDstInfo → ID`、`ex.io.rf0InFlight ← wb.io.rf0Push/rf0Pending` | `doc_checks` PASS；默认段 29/0 |
| 非阻断② PipeHarness 仅保编译 / ④ dead `drainFwd` | ✅已修/登记 | 任务书完成区与遗留记录 PipeHarness 仅保编译、建议后续退役或接回；删除 `WuqingId.drainFwd` 与 struct_check 旧串并加无死码断言，重新导出补丁 | `struct_check: checks=45 fail=0`；patch-tree/source-state 等门控 rc=0 |
| 非阻断③ `cfx2rd` gap 3→11 / spans +11.2% | ❌不修（按 reviewer 结论） | 不改语义：非 single 结果不前推 + 依赖方等 WB 提交/写回队列排空的结构性代价 | cycle record report-only，交 T5/T7 重标 |

#### 第 2 轮 reviewer 验收

**重跑与输入绑定（全部本人执行）**
1. 输入绑定独立重建：私有 chipyard 树 `make verilog CONFIG=WuqingTinyTraceConfig` rc=0、`make default CONFIG=WuqingTinyTraceConfig JOBS=32` rc=0；新构建 **365 个生成 SV 与证据目录生成 SV 逐 md5 全等（DIFF=0）**，`WuqingCore: params` 逐字相同；`grep -c trace-id` 交付补丁/交付源/证据 `WuqingCore.sv`/`WuqingMemory.sv`/elaboration 日志/记录的 elaboration 输入 **均 0**；证据 275 与冒险镜像日志 `trace-id seq` **0 命中**；证据 sim 二进制内 `e-id seq=` **0**（`e-ex/e-retire/e-semi/e-wr` 各 1；字符串被链接器切分，须按片段查）⇒ 该 sim 确由交付源构建；证据 sim 与私有树 sim md5 均 `f06ee74f…`。本人独立构建得 `a8ef22c9…`：SV 输入逐字节相同，差异只在并行编译/链接步骤，按仓库口径 md5 只判复制产物，不作不一致。注：`run.sh` 的 input-binding 段只钉 trace-id 计数与 md5 记录、不比对 SV↔源，本次由本人重建比对补足（建议后续补一条 SV md5 对账）。
2. 运行期证据目录内 `run.sh` → `EXIT=0`、`=== summary: pass=29 fail=0 ===`（含 `input-binding … PASS`）；`compare_signatures: 275 images, 0 failing`、`trace_report: 40 cases, 0 failing`、`hazard bench: pass=56 fail=0`、`all checkpoints match slots=12`、`struct_check: checks=45 fail=0`、cycle record 同数（spans 3117156 / instructions 537546 / mul 11 / div 69 / cfx2rd gap 11.0）；`check-patch-tree` 13 补丁集 547 patches OK、`check-source-state` `HEAD=d84dc59ae4c8 count=1 clean=True content=OK`、changelog/index-blobs/knowledge-refs/manifests-guard rc=0、scope 三段空、变更集 12 文件。
3. `run.sh --inject` → `EXIT=0`、`=== injection summary: pass=56 fail=0 ===`；4 路结构+行为断言红（`FAIL: fwd-mem: srcA value`、`FAIL: base: outValid`、`FAIL: load-use: stalled`、`scoreboard-set-anchor-at-wb-commit`），`restored source md5=b3a68a01…` 与基线相等、`git diff name set unchanged`、回绿 56/0 + `struct rc=0` + 冒险镜像绿；注入用独立 `phase-*` 目录。
4. 独立注入（自选，非其 4 路）：`WuqingId` 的 `io.outSrcC := Mux(thirdPhase, resC._1, 0.U)` → `0.U` ⇒ `bench rc=1`、`pass=53 fail=3`（`FAIL: third: srcC read expected=0x55 actual=0x0`、`third: srcC still third`、`fma: srcC rf8`）；`cp` 还原 ⇒ md5 与基线相等、`git diff` 名集不变、`bench 56/0`、`struct rc=0`。该处结构仍绿：`id-third-source-explicit-read` 未钉 `outSrcC` 输出 mux，属可补的断言缺口（非阻断；`run.sh` 默认段会因同一 bench 在 `hazard: ID bench: bench fail count` 转红）。
5. 清理与文档：`grep drainFwd` 交付补丁 0、交付源 0，`wbDrainHit` 仍在 `sbBlk/fcsrHaz/hazSb` 使用（语义不变）；`struct_check` 增 `id-no-dead-drainFwd`、`delivered-no-retired-trace-id`（43→45）；附录 B 允许表 5→7 条，新增第 6/7 条即第 1 轮两条 finding；PipeHarness 仅保编译、周期跳变按非阻断登记，未擅改语义。
6. 边界与快照：12 文件集合不变、除本记录外逐文件 md5 与本轮开工快照相同；`sdd/` 0 改、`HEAD=418542657` 未动、未提交未 push、完成区 9 行且全任务书 0 处运行期路径、`**状态**`=待验收；主工作树实跑 `run.sh` → rc=2；`check-run-artifacts` PASS、`check_task_number_refs` PASS 0 命中、`check-temp-dirs` PASS；相对第 1 轮仅 3 个交付文件变化（任务书 / docs / `WuqingId` 补丁），与返工声明一致。

**判决：Accepted** —— 第 1 轮阻断项「输入绑定」已闭合（生成 SV 逐字节同源 + sim 二进制无 `trace-id` + 证据日志无 `trace-id` 记录 + 275/40/冒险镜像由该 sim 跑绿）；其余验收命令与硬约束（12 文件、`sdd/` 0 改、不提交不 push、门控 rc=0、注入可红可绿、快照一致）全过。

**052（MEM 拆分）可派性**：051 验收后即可派，同组件 `WuqingMemory` + 同一私有树写者互斥 ⇒ **串行**（先合 051，不与 051 修复并行）。接口约束：① `io.in.ready = state===IDLE && !mem2wbValid && !io.hold` 的「WB 空才接受」语义不可破，三档前推的 `memValid/wbStageValid` 分层依赖它；② `curValid/curDstInfo` 必须覆盖拆分后的全部在途子状态（含 `PUSH && pushAfter != IDLE`），否则漏 dest hazard 且 `mcOlderBusy := ex2memValid || mem2wbValid || curValid` 会放过多周期发射；③ `ctrlRedirectValid` 仍是接受拍 / `ret MemRAS` 响应拍的组合脉冲且须继续被 `wbRedirect` 屏蔽；④ Gewu 单端口 `cfxAddrEn`/`cfxWriteBusy`/`cfxPortBusy` 仲裁时序不变；⑤ `struct_check` 的 `memory-cur-valid`/`memory-accept-redirect`/`memory-ctrl-redirect-paths>=2`/`sv-memory-mem2wb-register` 按源码串匹配，拆分后须同步改；⑥ **本件新增**：改 `WuqingMemory` 后必须从交付源重建 sim 并同步证据生成 SV/elaboration 日志（SV 与补丁不同源即打回），`input-binding` 段与 `WuqingMemory.sv` md5 记录随之更新。
