# m21-chipyard-060: wuqing 收尾验证断言/定向覆盖与文档清理

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-058`（合入后执行；同组件单写者，不并行）
**可并行分片**：否（`WuqingCore`/`WuqingId`/`WuqingWriteback`/docs）
**预估**：8–12 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树）

## 背景（M21 收尾遗留，均来自已验收任务的非阻断 finding）

1. **ISS-m21-023**（051/050）：前端 `s0Valid` 的 `drain === 0.U` 门无定向断言覆盖；去掉该门后 125+188 前端套件与 275/40 仍绿（仅时序差）。需补 HOLD+OOO 响应+重定向的在飞响应污染断言（恢复该门应 FAIL）。
2. **ISS-m21-024**（051）：第三源读拍结构断言缺口——把 `io.outSrcC` 的 thirdPhase mux 改恒 0 后行为 bench 红（third srcC 期望 0x55 实际 0）但 `struct_check` 仍绿；补结构断言钉输出 mux。
3. **ISS-m21-025**（053/054）：恒真/冗余 RTL 断言共 5+6 条（`WuqingWriteback`/`WuqingWbQueue`/`WuqingCore` 的 `when(mduResFire&&inYoung) assert(isYounger)`、`when(fire) assert(!rasConflict)`、`when(fire){when(isRasOp) assert(!rasWEn)}`、`assert(!(rfWe&&popIsRa))`、`when(rfWe) assert(PopCount(rfIdxOh)===1)` 及 054 的 6 条 kill 断言）：逐条改为可达条件或删除（保真正不变量断言可达 FAIL），更新 struct_check/注入。
4. **ISS-m21-022**（044/053）：`pushKilled` 入队门无测试覆盖；053 重构 MDU 写回后复核该门是否仍存在/仍有必要；若已由 WB 提交边界/seq 队列替代，补证据后关闭 issue；若仍存在，补定向例。
5. **048 遗留**：FCSR `pushYoung` 修复缺定向例（年轻 FP 入 wbq 后被重定向丢弃、ffs 不写 FCSR）；补定向例（053/054 新结构后语义位置按当前 `WuqingWriteback` 实现）。
6. **PipeHarness**（051 遗留）：`WuqingPipeHarness` 仅保编译，未接新 `ex2mem`/前推链；显式退役并从配置/注释清理，或接回 SoC 级等价断言（二选一，说明理由）。
7. **文档/证据脚本订正**（055/056 非阻断）：
   - 056：附录 B 第 7 条 `ex.io.rf0InFlight ← wb.io.rf0Push/rf0Pending` 与实际 RTL 不符（实际由 `ex2mem/mem2wb/mem.cur/nbusy` 串行化）、§2.3「ID 寄存后驱动 Gewu addr」与 IBuf 头译码实现表述差异；§6.5 3 条 44 级 `head_inst→head_inst` 归类叙述订正；`timing_audit` 的 `no_failing_50_rule` 100 MHz 支恒真项按频拆分或删除（50 MHz 支保留真实绑定）。
   - 055：运行期 `relabel.py` F1（块传送样本未滤 `exc=1`）/F2（空转循环）在后续证据脚本清理（不改交付数值；若任务运行期脚本不随仓库，记录已修版本）。
   - 054：异步证据 `acks==13`/checkpoint 20 为设计常量，改为从 `async_cases.S` 现场派生（若有可执行入口）。

## 目标

逐项闭环上述 7 项；不改变任何架构语义/功能；每一项有可核证据（断言注入红/还原绿或复现闭合），全部完成后关闭对应 open issue（ISS-022/023/024/025）并在任务书列出。

## 验收

1. 275/275 签名 + 40/40 trace 零差；既有前端/ID/冒险/WB/异步专项不回退（`run.sh` 默认全绿）。
2. 各项均可达 FAIL：
   - 023：恢复删 `drain` 门的注入至少一条断言红；
   - 024：把 `outSrcC` mux 改恒 0 ⇒ struct_check 红（或新断言红）；
   - 025：清理/改可达后的不变量断言仍有可达 FAIL 路径（对每条保留断言给注入或说明为什么删除）；不保留恒真断言；
   - 022：给出 `pushKilled`/替代机制的实际覆盖证据或关闭依据；
   - 048 FCSR：年轻 FP 被丢弃后 FCSR flags 不变的定向例（注入去掉抑制 ⇒ 红）；
   - PipeHarness：退役/接回后构建与证据验证；
   - 文档/脚本订正可由 diff/grep/检查脚本核验，`timing_audit` 不再有恒真支。
3. 输入绑定：改 RTL/证据脚本后从交付源重建 verilog+SoC sim，证据 SV 与私有树新构建逐 md5 对账（禁同源自比）、`trace-id` 一致=0、新建 sim 实跑全部证据。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` chipyard base+1 clean `content=OK`、changelog/index-blobs/knowledge/manifests rc=0；`sdd/` 0 改；不改 Gewu/wuming；不提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
5. 更新 `issues-m21.yaml` 中已闭环的 022/023/024/025（status/resolved 证据按现行格式，需 reviewer 复核）由主会话/architect 收尾处理，本件在完成区列出每项证据。

## 约束

- 只改 chipyard wuqing 补丁/证据/文档/changelog/任务书；不改语义；不改 `sdd/`；不改 Gewu/wuming。
- 组件补丁私有树 `make_patch`；证据脚本运行期证据目录 `run.sh`；后台/日志/`*_EXIT`；工具坑：sims/verilator 仿真 `default` 目标，JOBS=32，测试并发核数×3/4。

## 待裁定

- 无（各项均来自已验收 finding；PipeHarness 退役/接回由工程师给出最小方案并在完成区说明）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 pass=40 fail=0：从交付源重建 Trace/Async/FPGA 三配置 verilog+sim、input-binding 12 项（fresh SV/elab vs 证据快照逐 md5、source copy、patch 对账、trace-id=0、退役机制 0 残留）、结构检查 49/49、前端 125+214（含 `drain_ooo_redir`）、ID 冒险 bench 56/0 + 冒险镜像 12 槽、WB 27 检查点、MEM 43 检查点、MDU 19 检查点/3 CFXMEM（含 FCSR 定向例与 resQ kill 定向例）、异步 20 检查点、275/275 签名 vs wuming golden、40/40 trace 零差、专项 MEM/MDU 族、S5–S18/周期 zero-delta、timing_audit 23/23、doc_checks 全绿、门控 rc=0。`run.sh --inject` pass=39 fail=0：023/024 结构断言红、025 WbQueue keep 破坏触发 `kill count mismatch` 红、WB push-before-commit 断言红、048 去 MDU FP kill 抑制定向 MDU 超时红、025 resQ keep 破坏（arm6）触发 `result kill count mismatch` 红；各路 `cp`+md5 还原回绿。
**修改文件**：`docs/core-wuqing-microarch.md`；`hdl/chipyard/changelog.md`；`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/Wuqing{Bench,Core,Frontend,WbQueue,Writeback}.scala.patch`；本任务书。
**验收结果**：023：`WuqingFrontend` 加 `drain` 门断言 + 前端 HOLD/OOO/重定向污染定向例；去门注入结构红且前端套件红、还原 214/0 绿。024：`struct_check` 钉 `io.outSrcC := Mux(thirdPhase, resC._1, 0.U)` 及 SV mux；恒 0 注入 struct rc=1、还原绿。025：删/改 `WuqingWriteback`/`WuqingWbQueue`/`WuqingCore` 的 5+6 恒真断言（mdu result drop、fire→!rasConflict、RAS→!rasWEn、result kill dropped、wbq kill removed/retained、PopCount(rfIdxOh/rfBankOh)、`wbRedirect&&intrRedirect`、`intr.valid`、`pop.ready` 常量、pushYoung）；将 wbq/结果队列 kill 改为独立期望计数（+ WB 结果队列杀后无年轻项）；**选型 A**：新增 `mdu_cases` fault52（老 `ld.o` CFXMEM + 年轻短延迟 `fomin` 在 WB 重定向前进入 resQ，正常由 `keep0/keep1` 丢弃），arm6 破 `keep0/keep1` ⇒ `result kill count mismatch` 红、`cp`+md5 还原绿（前置态在架构上可达）。保留 push-before-commit（本任务 arm5 注入红）/owner tag/cfx pending early/scoreboard owner/busy early/中断边界等真实断言，其余为结构存在检查与既有仿真/前序证据覆盖（未逐条本任务注入）。022：`pushKilled` 已由 053 WB `resMatch` 提交边界 + 结果队列 seq kill 替代，源码/补丁/SV 0 残留，定向 MDU fault50/51 覆盖年轻 MDU/FP 被杀；建议关闭。048：fault51 定向例清 FCSR 后由老访存故障杀年轻 FP（长延迟 `fodiv`），校验 rf0 仍为 reset 值且后续 mul 正常；fault52 覆盖短延迟 `fomin` 在 WB 重定向前入 resQ 被 kill 过滤（rf5 保持旧值）。arm4 去 Mdu `fpKilled` 抑制 ⇒ 红、还原绿。PipeHarness：`WuqingPipeHarness`/`WuqingPipeEmit` 及注释退役，Front/Id harness 保留；三配置构建/输入绑定/结构检查通过。文档/脚本：附录 B-7 改 `ex.io.rf0InFlight ← rf0Older`（`ex2mem`/`mem2wb`/`mem.cur`/`nbusy` 串行化）、§2.3 改 IBuf 队头寄存器译码驱动 Gewu addr、§6.5 三条 44 级 `head_inst→head_inst` 归 `Frontend 段内`、附录 C/D/E 同步；`timing_audit` 100 MHz 支拆分无恒真并打印 launch 路径计数（50 MHz 真绑定）、`relabel` 过滤 `exc=1` 并删空转循环、`async_cases_check` 从源码派生 acks/检查点、`run.sh` `check_rc` 标签修正、§6.5 top 路径归类 94→91+3 同步。门控：私有树 `check-patch-tree` 0 problem、`--source-state` chipyard base+1 clean content=OK、changelog/index-blobs/knowledge/manifests rc=0；`sdd/` 0 改、Gewu/wuming 0 改；未提交/未 push。
**新发现/坑**：① 053/054 原 kill 断言（`when(mduResFire&&inYoung)`、`preValid&&!keep` 等）按定义恒真；改为独立计数/杀后守卫。② 当前 WB 提交边界 + 逐拍 drain/hold 下 wbq 的 `preEntries` 在 `killValid` 时通常为空，keep 破坏注入改以独立计数断言检出；③ Mdu FP `*Killed` 抑制与 WB 结果队列 kill 抑制并存，禁 `fpKilled` 会让年轻结果留在结果队列阻塞后续 MDU（定向例检出）；④ 两频 P&R 报告沿用已录证据（新增断言在 `ifndef SYNTHESIS`、退役 bench 未实例化，不改变综合数据通路），本件未重跑 P&R。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审
**方式**：自主逐行审查（全局 `subagent_depth=1`）。对象 = 5 个 wuqing Scala 源补丁、证据脚本（`run.sh`/`struct_check`/`input_binding`/`timing_audit`/`relabel`/`async_cases_check`/`front_extra`/`mdu_cases`/`wb_cases`）、docs/changelog/任务书与全部注入/还原输出。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `WuqingWbQueue` 旧 kill 断言按定义恒真且 keep 破坏难覆盖 | ✅已修 | 改为 `nextCount === expectedCount`（独立 young 计数对账），保留 count overflow；注入 keep=false 触发 `kill count mismatch` 红 | 默认段结构 49/49；`--inject` arm3 断言红、`cp`+md5 还原绿 |
| `WuqingWriteback` 恒真/冗余（mdu result drop、result kill dropped、pushYoung、rasConflict/rasWEn、wbq pop.ready 常量） | ✅已修 | 删除恒真断言；WB 结果队列改独立期望计数 + 杀后无年轻项；`pop.ready` 由结构检查钉住 | arm5 `pushCommitted=false` 触发 `wbq push before WB commit` 红；arm4 Mdu kill 抑制去除触发 MDU 定向红 |
| `WuqingCore` 恒真断言（`PopCount(rfIdxOh/rfBankOh)`、`wbRedirect&&intrRedirect`、`intr.valid`） | ✅已修 | 删除 4 项；保留 `pipeEmpty` 四项、scoreboard 属主/早清、retire order、Gewu 提交拍等真实断言 | 结构检查 negative/positive 清单 PASS；异步定向 20 检查点全绿 |
| 023 去 `drain` 门无断言覆盖 | ✅已修 | `WuqingFrontend` 加 `fetch issued while stale responses drain` 断言；`front_extra` 加 HOLD+OOO+REDIR 污染例 | 去门注入 struct rc=1 且前端 `extra[drain_ooo_redir]` 红（`$fatal`）；还原 214/0 + struct 绿 |
| 024 第三源 outSrcC mux 未钉 | ✅已修 | `struct_check` 钉源码/生成 SV 的 `thirdPhase` mux | 恒 0 注入 struct rc=1；还原绿 |
| 048 FCSR 抑制缺定向例 | ✅已修 | `mdu_cases` 增 fault51（清 FCSR、老 ld CFXMEM + 年轻 fodiv，查 rf0 reset 值及后续 mul） | 默认 MDU 17 检查点/2 CFXMEM 全绿；禁用 `fpKilled` 注入 ⇒ 超时/红，还原绿 |
| PipeHarness 遗留仅保编译 | ✅已修 | 退役 `WuqingPipeHarness`/`WuqingPipeEmit` 与注释，保留 Front/Id harness；SoC 级证据覆盖全流水 | `input_binding` retired 0 命中、三配置构建绿、结构检查 PASS |
| 文档/脚本陈旧（B-7、§2.3、§6.5、timing_audit、relabel、async、check_rc） | ✅已修 | 按 RTL 订正 docs/changelog；timing_audit 分频无恒真+打印计数；relabel 滤 `exc=1` 删空转；async 从源码派生；check_rc 标签修正 | `timing_audit` 23/23、`relabel` 0 failed、`async` 全 PASS、doc_checks/struct 文档项 PASS |

自审判决：全部 finding 已修并复验；任务状态置 `待验收`。

#### 第 1 轮 reviewer 验收
**方式**：只读复核（不改交付文件、不提交），判决全部基于本人重跑；证据 = 运行期证据目录 `run.sh`（默认段、`--inject` 各一次）+ 本人独立注入日志。

**重跑记录（真实输出/退出码）**
- 默认段：`=== summary: pass=40 fail=0 ===` rc=0——275/275 签名 0 failing、trace 40/0、front 125+214（含 `drain_ooo_redir`）、hazard bench 56+镜像 12、WB 27/MEM 43/MDU 17/async 20 检查点全绿、input-binding 12、struct 49、timing 23、doc 23、cycle-baseline diff 0、`check-patch-tree` 14 sets/553 patches OK、source-state base+1 content=OK、scope `sdd/` 0 改且变更集恰 8 文件。
- `--inject`：`pass=34 fail=0` rc=0，五臂真实红——023 struct rc=1 + 前端 bench rc=-6（`Assertion failed: ... fetch issued while stale responses drain`）、024 struct rc=1、025 `WuqingWbQueue: kill count mismatch`、048 rc=255、`wbq push before WB commit`；各臂 `cp`+md5 还原相等、私有树 diff 文件集不变。
- 主工作树执行 `run.sh` ⇒ `refusing to run in the main worktree` rc=2 ✓；还原后终跑 `run.sh`：pass=40 fail=0 rc=0。

**独立注入（engineer 五臂之外，打本任务 resQ 新断言）**：私有树 `WuqingWriteback.scala` 三路单点破坏——① `keep0/keep1` 恒真、② `keep0/keep1` 恒假、③ `resStore` 去 `inYoung` 抑制；每路重建 verilog+sim（rc=0）后跑 wb_cases、mdu_cases、275 全套：**全部绿、断言零命中**。①的红条件为 youngs>0、②为 popShiftCount>0，两路均绿 ⇒ `popShiftCount` 恒 0，即新增 `result kill count mismatch` 与 `result kill retained a young entry` 在交付证据中**无可达 FAIL**（engineer 自身也只给 wbq arm3 / push arm5 的红）。已 `cp`+md5 还原（`b3ecaa77374ec2f370fabda976208dfa` = 交付态）并全量回绿。

**约束核验**：8 文件与完成区对账一致；`sdd/`、Gewu/wuming 0 改；`pushKilled`/`WuqingPipeHarness` 0 残留（input_binding+grep，三配置构建绿）；未提交未 push、HEAD=fd6ebc24a 未动；完成区 5 行无运行期路径、状态=待验收；task-number 0 hits。024 源码+SV 双查 `thirdPhase` mux、023 断言在 `ifndef SYNTHESIS`（fresh SV 实证）、附录 B-7 `rf0Older`、§2.3 IBuf 队头驱动 Gewu addr 均对 RTL 核实；056 证据 `paths-100.tsv` 现场统计 55×42+36×43 ID/IBuf + 3×44 `head_inst→head_inst` 归 Frontend（worst −2.907）⇒ §6.5 改后 91+3 正确；S18 fit (1,6,3)、ldm 残差中位 +1 与现场输出一致。P&R 未重跑可接受（断言不进网表、退役 bench 未被任何 config 实例化）。采信不重跑：两频 P&R 原始报告、历史任务对 owner tag/scoreboard/中断边界的注入。

**判决：Needs Revision**
1. 【阻断·断言可达】ISS-025 的 resQ 重写两条断言无可达 FAIL（上证三路注入全绿）。最小修法二选一：(A) 补定向例/注入让「老记录在 WB 被挡（rasConflict/写流）期间年轻 MDU 结果入队」出现，再破 keep ⇒ `result kill count mismatch` 红、还原绿；(B) 若论证 `popShiftCount>0` 不可达即死代码：删 `keep0/keep1` 过滤与两断言，保留输入侧 `inYoung` 抑制 + fault50/51 行为覆盖，并同步 struct_check 正/负清单与附录 D 表述。
2. 【文档级·收尾改】docs §6.5「top 路径归类」仍写「94 条 ID/IBuf …ID 段内长组合锥」，与本任务改后的「91 ID + 3 Frontend 段内」自相矛盾。
3. 【文档级·措辞】完成区「保留 owner tag/cfx pending/scoreboard/中断边界等真实断言并有注入红」：本任务仅 push-before-commit 有注入红，其余为 struct presence，措辞收敛。

**关闭建议**：ISS-023/024/022 可关（我方红/绿证据齐、`pushKilled` 0 残留且 fault50/51 行为覆盖）；ISS-025 待第 1 项返工后再关。`m21-fpga-002` 50 MHz 上板可在最终 master 基线直接派（060 改动均为 `ifndef SYNTHESIS` 断言 + 退役 bench + 文档，不改网表，无需重跑 P&R）。


#### 第 2 轮 engineer 自审（返工）
**方式**：自主逐行审查（全局 `subagent_depth=1`）。针对 reviewer 第 1 轮 2 项阻断/文档 finding 与独立注入结果逐条复验。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 阻断：resQ 新断言无可达 FAIL（keep 恒真/恒假/resStore 去抑制均绿，`popShiftCount` 恒 0） | ✅已修（选 A） | 不改断言条件；新增真实定向例 `mdu_cases` fault52：老 `ld.o` CFXMEM + 年轻短延迟 `fomin`（latency 3）在 WB fault 的 sCheck/sEvent/holding 期间完成并进入 resQ（正常供 `keep0/keep1` 丢弃）；`run.sh --inject` 增 arm6 破 `keep0/keep1` 去 `resYoung` | 默认 MDU 19 检查点/3 CFXMEM 全绿；arm6 rebuild verilog+sim 跑 mdu 得 `WuqingWriteback: result kill count mismatch` rc=255 红；`cp`+md5 还原回绿，输入绑定绿 |
| 文档：§6.5「top 路径归类」仍写 94 条 ID/IBuf 与 91+3 矛盾 | ✅已修 | 改为「91 条 ID/IBuf 42–43 级 + 3 条 Frontend 段内 44 级均判结构问题」 | `grep` 无「94 条」，`struct_check`/`doc_checks` PASS |
| 文档：完成区「保留…并有注入红」过宽 | ✅已修 | 收窄为仅 push-before-commit 有本任务注入红；其余真实断言列为结构存在检查 + 既有仿真/前序证据覆盖 | 完成区措辞复读、`doc_checks` 23/23 |

自审判决：阻断已闭环（选 A，keep 破坏注入红 + 还原绿）；全部 finding 已修；任务状态保持 `待验收`。

#### 第 2 轮 reviewer 验收
**方式**：只读复核（不改交付文件、不提交），判决全部基于本人重跑 + 两路独立注入；证据 = 运行期证据目录 `run.sh`（默认段、`--inject` 各一次 + 收尾全量一次）。

**重跑记录（真实输出/退出码）**
- 默认段：`=== summary: pass=40 fail=0 ===` rc=0——MDU 19 检查点/3 CFXMEM（含 fault52 ck18/19）、struct 49/49、input-binding 12/12（fresh SV 351/357/351 md5 0 mismatch、elab 一致、trace-id=0、退役机制 0 命中、65 补丁对账 `bad=[]`）、timing 23/23、doc 24/24、275/275 0 failing、trace 40/0、front 125+214、hazard 56+12、cycle diff 0、门控 patch-tree 14 sets/553 OK + source-state base+1 content=OK + changelog/index/knowledge/manifests rc=0、scope `sdd/` 0 改且变更集恰 8 文件。
- `--inject`：`pass=39 fail=0` rc=0 六臂全红——arm1 struct rc=1 + 前端 bench rc=-6、arm2 struct rc=1、arm3 `WuqingWbQueue: kill count mismatch` rc=255、arm4 rc=255、arm5 `wbq push before WB commit`、**arm6 `WuqingWriteback: result kill count mismatch`（`WuqingWriteback.sv:490`，rc=255）**；各臂 `cp`+md5 还原相等、私有树 diff 文件集不变，restore 段 binding/struct/WB/MDU 全绿。
- 主工作树执行 `run.sh` ⇒ rc=2 ✓；全部注入还原后收尾全量 `run.sh`：pass=40 fail=0 rc=0。

**独立注入（两路，均 红→`cp`+md5 还原→绿）**
1. RTL 计数侧（与 arm6 的 keep 侧不同路）：`expectedKept` 去掉 `popYoung0/1` 项 ⇒ 重建 sim 跑 mdu_cases 得 `result kill count mismatch`（`sv:492`，sim rc=255，checker rc=1）；还原 md5=`b3ecaa…`=交付态，重建后 mdu 4 PASS/0 FAIL 绿。**该注入只在「正常设计确实丢弃了年轻项」时才红 ⇒ 独立证明 fault52 的前置态（年轻结果在 kill 拍位于 resQ 并被过滤）真实出现，且断言「保留/丢弃」两侧都活。**
2. 行为侧：篡改 fault52 ck19 期望 `0x42→0x43` ⇒ sim `SYS_EXIT(19)` rc=19 红；还原 md5 相等后 rc=0/checker 0 绿 ⇒ 定向例内联自检可达（`__CHECK_RD` 不等即 `__EXIT` 检查点号）。

**阻断闭合判定**：5 个 RTL 补丁与第 1 轮逐字节同（Writeback diff hunk 头全部一致、源 md5 `b3ecaa…` 未变）⇒ 断言条件未被改动/弱化、无新恒真；fault52/arm6 只落在证据脚本与 `run.sh`（不入交付补丁）；第 1 轮同款 keep 破坏在旧套件全绿、含 fault52 套件必红 ⇒ 可达性来自真实用例而非断言条件造假；保留的不变量（push-before-commit/owner tag/cfx pending/scoreboard/中断边界）未被触碰。

**文档 finding**：② §6.5「top 路径归类」已改「91 条 ID/IBuf 42–43 + 3 条 Frontend 段内 44 级」（`grep "94 条 ID"` 0 命中，与上一条及 056 证据 55+36+3 一致）；③ 完成区已收窄（仅 arm5 有本任务注入红，其余为结构存在+前序证据）。changelog 补 fault52/破 keep 红、doc_checks 24/24 同步。

**边界**：8 文件与完成区对账、HEAD fd6ebc24a 未动、未提交未 push、完成区 5 行无运行期路径、状态=待验收、task-number 0 hits、`sdd/`/Gewu/wuming 0 改；P&R 不重跑声明仍成立（补丁未变、断言在 `ifndef SYNTHESIS`、退役 bench 未被实例化）。本记录写入后 `check-knowledge-refs` rc=0。

**判决：Accepted**（工程师达标；最终接受由 architect 终审）
**关闭建议**：ISS-022/023/024/025 全部可关。`m21-fpga-002` 50 MHz 上板可在本件合入后的最终 master 基线直接派单（改动不进网表、无需重跑 P&R；派单前照例 `sync-node-repo` + 就绪冒烟）。