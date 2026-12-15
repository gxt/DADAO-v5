# m21-chipyard-052: wuqing MEM 拆分（单次访存 / 迭代器 / 异常传递）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-049`（规格 T1）、`051`（主干 T3）；同组件串行
**可并行分片**：否（`WuqingMemory`/`WuqingCore`）
**预估**：16–24 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树）

## 背景与口径

当前 `WuqingMemory` 是 7 态单 FSM，混了单次访存、多元素/块传送/块复制/分类、fence、spill/MemRAS、帧写/escape、wbq 生产者等职责（见 `docs/core-wuqing-microarch.md` 与 RTL 源码）。T1 规格按 Rocket 重整：MEM 为单次访存级 + 独立迭代器子块 + 异常检测/向 WB 传递；Gewu 架构写在后续 T6（054）迁 WB。

本件实现 T4：按规格拆分 MEM，退出 046 的 `auxCaptured` 时序切段；允许改拍数（按实测重标）。窄元素打包（S18）在本件顺带修。

## 051 接口约束（必须保持；来自 051 验收）

1. `io.in.ready = state===IDLE && !mem2wbValid && !io.hold` 的「WB 空才接受」语义不可破坏（三档前推 `memValid`/`wbStageValid` 分层依赖）。
2. `curValid`/`curDstInfo` 必须覆盖拆分后全部在途子状态（含 `PUSH && pushAfter != IDLE`），否则会漏目的冒险且 `mcOlderBusy := ex2memValid || mem2wbValid || curValid` 放过多周期发射。
3. `ctrlRedirectValid` 保持接受拍/`ret MemRAS` 响应拍的组合脉冲且被 `wbRedirect` 屏蔽；接口语义不变。
4. Gewu 单端口 `cfxAddrEn`/`cfxWriteBusy`/`cfxPortBusy` 仲裁时序不变（复用 Gewu 现有接口，见 057 规格）。
5. `struct_check` 中 `memory-cur-valid`/`memory-accept-redirect`/`memory-ctrl-redirect-paths>=2`/`sv-memory-mem2wb-register` 四条源码串匹配断言须随拆分同步更新。
6. **输入绑定**：改 `WuqingMemory` 后必须从交付源重建 SoC sim 并同步证据生成 SV/elaboration 日志；证据 sim/生成 SV 必须与交付补丁同源（`trace-id` 计数一致=0、新构建 SV 与证据 SV 逐 md5 对账，`run.sh` 检查）。

## 目标

1. **单次访存级**：Rocket 式单次 `ld/st`/`lr`/`sc` 请求-响应接口（寄存/MCP 边界，不组合跨级）；大端车道、对齐/MALIGN、`fence` 语义不变。
2. **迭代器子块**：`ldm/stm`、块复制、分类独立子模块/清晰状态边界，每拍 1 元素/beat；修窄元素打包使 `ldm.ub/uw/sb/sw`、`stm.b/w` 不再 >2× 模型（按新规格模型实测记录）；保留部分生效语义。
3. **异常/帧传递**：MEM 只检测/汇总（访存 fault/CFXMEM、MemRAS、spill 等），输出到 WB 提交接口；不在 MEM 写 Gewu（T6 接管）；`ret` MemRAS 目标处理保持 DADAO 语义。
4. **退出 046**：移除 `auxCaptured` 切段寄存器（它原为 100 MHz 切段），按新结构恢复/重写辅助读口；功能零差。
5. 不改语义、不改 `sdd/`。

## 验收

1. 275/275 签名 + 40/40 trace 零差；访存/块传送/块复制/分类/lr-sc/fence/部分生效/MemRAS 专项；S18 块模型新实测记录（不要求旧值）；窄元素打包修复有可达 FAIL（恢复逐元素往返 ⇒ 断言红）。
2. 周期：逐镜像拍数记录（T7 重标）；功能零差硬判据。
3. 结构：单次访存与迭代器边界清晰；`auxCaptured` 删除；无跨级组合直通；注入“恢复旧 FSM/去掉窄打包/坏部分生效” ⇒ 红；`cp`+md5 还原回绿。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；不改 `sdd/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 chipyard wuqing 补丁 + `docs/core-wuqing-microarch.md`（回填）+ `changelog.md` + 任务书；Rocket 只结构参考。
- 组件补丁私有树 `make_patch`；证据脚本运行期证据目录 `run.sh`；后台/日志/`*_EXIT`。

## 待裁定

- 无。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 pass=27 / fail=0（含重建与输入绑定 6 项）：先由交付源重建 Verilog + Verilator simulator，再由该新构建 simulator 运行全部证据；275/275 签名零差（`compare_signatures: 275 images, 0 failing`）、40/40 逐字段 trace 零差（`trace_report: 40 cases, 0 failing`）、访存专项 7 族 79 镜像全匹配（single ld/st 19、block ldm/stm 19、block copy 5、classify 2、lr/sc 24、fence 1、MemRAS/RAS 9）、定向 MEM 镜像 43 检查点全写且 2 次 CFXMEM `info` = 首失败元素地址；S18 新实测（`retire−exec` / 相位 0 模型）最大 N 窄元素 `ldm.ub` 1.086×、`ldm.uw` 1.131×、`ldm.sb` 1.143×、`ldm.sw` 1.132×、`stm.b` 1.076×、`stm.w` 1.117×，8 B `ldm.o` 1.187× / `stm.o` 1.182×（均 ≤2×）；`run.sh --inject` pass=35 / fail=0（4 路注入：恢复旧单 FSM、去窄元素 beat 打包、破坏异常/部分生效路径（行为臂重建+定向镜像红）、破坏 WB 空才接受；③ 的注入臂与还原臂均使用当次重建 simulator，`cp`+md5 还原后结构/定向回绿）。逐镜像拍数写入运行期证据目录的 `cycle-record.json`（`total_instruction_spans=3108948`、`total_instructions=537539`、`mul_first_write_min=11`、`div_rem64_first_write_min=69`、`cfx2rd_gap_median=11.0`；report-only）。
**修改文件**：`docs/core-wuqing-microarch.md`；`hdl/chipyard/changelog.md`；`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/Wuqing{Memory,Core,Bench}.scala.patch`；本任务书。
**验收结果**：从交付源重建 `make verilog CONFIG=WuqingTinyTraceConfig` rc=0、Verilator 默认目标 rc=0，并由新构建 simulator 运行全部证据；input-binding 6 项 PASS：新构建 Verilog/Verilator rc=0、补丁/源/证据 SV/新构建 SV/日志 `trace-id` 均 0、交付补丁=私有树 diff、证据源副本=交付源、**新构建 `gen-collateral` 352 个 `.sv/.v` 与证据 SV 快照逐文件 md5 相等（set_diff_rc=0 mismatch=0，缺失/差异即 FAIL）**、新构建 simulator 存在可执行并在证据中实际使用（记录新构建与证据快照 sim md5；不假设跨独立构建 md5 相等，口径写入绑定日志）；可达 FAIL 现场：向证据快照 `WuqingMemory.sv` 临时追加差异 → `run.sh --binding` rc=1、pass=4/fail=1（`FAIL: input-binding: fresh build SV equals evidence SV (逐 md5)`，`md5-diff:WuqingMemory.sv`）→ `cp`+md5 还原 → rc=0、pass=5/fail=0（证据落运行期目录 `binding-inject/`）。`struct_check: checks=63 fail=0`；门控 `check-patch-tree`（13 补丁集 / 547 patches OK）、`check-source-state`（chipyard: OK base+1 clean `content=OK`）、`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-manifests-guard` rc=0；`sdd/` 零改动；变更集仅在 scope 内；未提交/未 push。
**新发现/坑**：① `WuqingMemIter` 的 `stm` `done` 必须与 `respFire` 同拍（否则 gather 后 `elemCur>=blkCount` 在响应前成立，提前完成并吞最后响应，后续指令挂死）；② 窄元素 beat 打包需 Core/Bench 共同支持非零 `wmask`（显式字节掩码），`wmask=0` 保持旧 `size/addr` 推导掩码；③ `block_model` 的 width 字段是 size 码（bytes=1<<width），模型 `1·N+5·ceil(N·w/8)+2` 取相位 0 严格口径，旧逐元素基线同口径 4.28× 可作断言可达红参照；④ `mem_cases` 故障检查须按十六进制值解析 `cause`/`info`（trace 打印补零）；⑤ 051 四条源码匹配断言随 MEM 状态拆分更新为 SINGLE/ITER/PUSH 形式，`memory-ctrl-redirect-paths` 改为两路径来源计数。
**遗留问题**：reviewer finding ② 已收尾——运行期 `struct_check` 的 `sv-core-wmask-override` 由「只匹配 `memReq_bits_wmask` 端口名」收窄为「匹配 SV 内 wmask 选择表达式 `_mem_io_memReq_bits_wmask : sizeMask`」（真判据 `src-core-wmask-mask-mux` 保留，check 数不变）；周期/拍数按新结构已记录（report-only），交 T5/T7 重标；频率不作目标或退化目标。

## 审阅记录

#### 第 1 轮 engineer 自审
自主逐行审查改动（`WuqingMemory.scala` 拆分三子块 + `WuqingCore`/`WuqingBench` wmask 通路 + 证据脚本/文档）后的 finding 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `WuqingMemIter` 的 `stm` `done` 未带 `respFire`：gather 结束即 `elemCur>=blkCount`，在 `itWait` 响应前误判完成，导致顶层提前结束并吞响应、后续指令挂死 | ✅已修 | `done` 条件改为 `respFire && !error && isBlkStore && elemCur>=blkCount` | 重建 sim 后定向 MEM 镜像 43 检查点全绿、275/275 + 40/40 零差 |
| 窄元素打包的整 beat Put 需核数据口与 bench 掩码支持 | ✅已修 | `WuqingCore` 数据口 `mask = Mux(wmask≠0, wmask, sizeMask)`；`WuqingBench` beat memory 同规则 | 定向 stm.b/stm.w 相位跨 beat 与 275 stm 全绿；结构断言 `src-core/bench-wmask-mask-mux` PASS |
| 证据脚本 `struct_check` 用不存在的子模块 stem 取源码导致源检查空匹配 | ✅已修 | 改为从 `WuqingMemory.scala` 文本检查三子块与 051 四条断言的新串 | `struct_check: checks=63 fail=0`；4 路注入对应断言红 |
| `block_model` 模型把 size 码当字节宽导致 8 B 元素误报 >2× | ✅已修 | `bytes=1<<width`，按助记符聚合窄元素/8 B 最大 N 记录 | `block_model` 断言 PASS（窄元素 1.076–1.143×、8 B 1.182–1.187×） |
| 注入行为臂检查日志路径漏 `/mem/` 且 `mem_cases_check` cause 解析要求无补零 | ✅已修 | 修正注入日志路径与十六进制值解析 | `run.sh --inject` pass=33 / fail=0；还原后默认段 25/0 |
| 文档 `窄元素打包` 措辞与变更记录缺项 | ✅已修 | 修订 §2.5 DADAO 要点、增附录 C（三子块/`auxCaptured` 退出/051 约束/S18 记录），补 changelog 条目 | `doc_checks` 6/6 PASS；整体默认段 25/0 |

#### 第 1 轮 reviewer 验收

**重跑记录**（任务 worktree 仓库根执行；`BASE=$(git merge-base HEAD master)` = `HEAD` = `dc586dad8`，`git status -uall` 恰 6 文件、未提交/未 push；验收窗口内主仓由 `dc586dad8` 前进到 `0746054d9`（他方合入 `m23-userland-010`，主仓工作树 0 改动），`BASE` 与变更集均不变）：

- `bash 运行期证据目录内的 run.sh` → `rc=0`、`=== summary: pass=25 fail=0 ===`；内含 `compare_signatures: 275 images, 0 failing`、`trace_report: 40 cases, 0 failing`、`struct_check: checks=63 fail=0`、专项 7 族 19/19/5/2/24/1/9 全匹配、定向 MEM `43` 检查点全写且 2 次 CFXMEM `info`=首失败元素地址、`block_model` 窄元素 1.076–1.143× 与 8 B `ldm.o` 1.187×/`stm.o` 1.182×、`cycle_record: total_instruction_spans=3108948 total_instructions=537539`、7 项门控 + 3 项 scope 全 rc=0 —— 与完成区数字逐项一致。
- `bash 运行期证据目录内的 run.sh --inject` → `rc=0`、`=== injection summary: pass=33 fail=0 ===`（4 路注入各自红，`restored source md5` 与基线 `3a5599a8182535336bd73b058aaddef4` 相等，还原后结构/定向回绿）。
- 主工作树执行 `run.sh` → `rc=2`、`run.sh: refusing to run in the main worktree`。
- **独立注入①（结构，engineer 四路之外）**：删 `curValid` 的 `state === WuqingMemState.SINGLE.U ||` 项 → `struct_check: checks=63 fail=1`、`FAIL: memory-cur-valid missing=io.curValid := state === WuqingMemState.SINGLE.U ||`；`cp` 还原后 md5 回基线。
- **独立注入②（行为）**：删 `WuqingMemSingle` 窄 RF 合并 `Mux(narrowRf, (io.auxData & ~m) | (v & m), v)` → `struct rc=0`（行为臂）；按 `run.sh` 同一 `run_mem_image_raw` 命令重建 sim 跑定向镜像 → `sim rc=10`、`host exit status 10`（`mem.sig` 空 ⇒ 该 `check_eq … 0 rc` 必 FAIL）；`cp`+md5 还原并重建 → `sim rc=0`、`mem-cases` 4 项全 PASS（回绿），最终 md5 = 基线。
- **输入绑定（补做 `run.sh` 漏掉的那半）**：由交付源新构建的 15 个 `Wuqing*.sv` 与证据 SV **逐 md5 0 mismatch**；`trace-id` 计数在新构建 SV / 证据 SV / 私有源 / 补丁 / elab 日志均 `0`；私有树 diff 名集与注入前 `SAME`。

**约束核验**：① 变更集（未提交 ∪ `$BASE..HEAD`）= 任务书 + docs + changelog + 3 补丁，`sdd/` 0 改；② `**状态**`=待验收、完成区 9 行 ≤30、全篇无运行期目录/宿主绝对路径（`check-knowledge-refs` rc=0）；③ `check_task_number_refs` rc=0，新增注释与文档正文无任务号/人名/日期（`§` 指针均为 051 及以前既有写法）；④ 051 六条逐条核过：`in.ready = IDLE && !mem2wbValid && !io.hold` 未变；`curValid/curDstInfo` 覆盖 SINGLE/ITER/(PUSH&&pushAfter≠IDLE)，与旧 7 态 MEM/BLK/FENCE/COPY/CLASSIFY 覆盖一一对应；`ctrlRedirectValid = acceptRedirect || singleRedirect` 且 Core 侧 `&& !wbRedirect` 未动；Gewu 单口 `cfxAddrEn/cfxWEn/excp*/escape*` 时序未动（Core 补丁仅 wmask 一处）；`struct_check` 四条断言已改写为 SINGLE/ITER/PUSH 形式且可达 FAIL（见注入①）；SV 对账见判决 1。
- ⑤ 结构：顶层 7 态 → 4 态（IDLE/SINGLE/ITER/PUSH）+ `WuqingMemSingle`(4 态)/`WuqingMemIter`(8 态)/`WuqingMemExcept`(纯组合) 三子块，边界在源与 elaborated SV 双侧断言；`auxCaptured`/`pushAuxKind` 在 RTL grep 0（docs 仅历史段）；Gewu 架构写迁 WB 属 054（其任务书自认「不出现 MEM 直接写 Gewu 的路径」），本件保持现状并在附录 C/changelog 明示。
- ⑥ 语义抽查：`resvClear` 清除集 = 异常/`trap`/`escape`/`cfx2rc` 故障/`sc`/响应故障，与 051 一致且普通 store 不清；块对齐由逐元素判改基址判（等价，MALIGN `info` 仍为首失败元素地址）；beat 写路径 `placeBeat`（元素字节落 lane `7-i-off`）+ Core/Bench `size=3` 字节反转 + 非零 `wmask` 掩码，与读侧 `beatValue`（lane `off+i`）自洽，`wmask=0` 仍走 `size/addr` 推导。

**判决：Needs Revision**

1. **（阻断）`run.sh` 输入绑定第 4 项恒真**：`GEN` 指向证据 SV 快照目录，断言却是 `md5("$GEN/$b") == md5("<同一快照目录>/$b")` —— 同文件自比、**无可达 FAIL 路径**（违 AGENTS §4「禁恒真 / 禁同源自比」），而任务书约束 6 明写「新构建 SV 与证据 SV 逐 md5 对账，`run.sh` 检查」。后果：证据源副本已同步、但 SV/sim 忘了重建时，默认段仍全绿（`run.sh` 默认段不重建 sim，SV 对账又恒真）。**最小修法**：比对右端换成**私有 chipyard 树新构建的 `generated-src/<Config>/gen-collateral`**（目录/文件缺失即 FAIL），或由 `run.sh` 先把新构建产物落到独立快照目录再比；顺带把证据 `sim` 与新构建 simulator 也做一次 md5 判定（现只打印不判）。
2. （顺带）注入③的还原臂跑的是证据 `sim`（从未被注入），刚重建的 baseline simulator 没被运行；改跑重建产物即可。
3. （文档）`docs/core-wuqing-microarch.md` 首段与 §5.5 仍写「036/046 按新结构由后续 RTL 任务退出」，046 已由本件退出（036 已由 051 退出），改成现状描述。

除第 1 条外全部实测通过（SV/SIM 同源性我已独立重建核对为真）；修完第 1 条重跑 `run.sh` 与 `--inject` 即可再验。

**053 可派**（依赖 051 已合；与 052 仅 `WuqingMemory/WuqingCore` 交接，可 stacked 开工）。接口注意点：053 改 `mem.io.out`/`wbqPush` 必须保住 `in.ready` 的 WB 空才接受与 `curValid/curDstInfo` 全覆盖；`pushAfter` 现恒为 `IDLE`（顶层 PUSH 只剩双条目排空），若 053 让 PUSH 回流到别的子状态，须同步扩 `curValid` 并更新 `memory-cur-valid` 断言；Gewu 架构写迁 WB 归 054，053 不要提前动 `cfxWEn/excp*/escape*`。

#### 第 2 轮 engineer 自审（返工）
针对 reviewer 第 1 轮 Needs Revision 的逐项处置（仅阻断 1 项 + 顺带 2 项；交付文件不变，本轮改运行期证据脚本与文档/任务书）：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| （阻断）`run.sh` 输入绑定第 4 项在证据快照目录内同文件自比、恒真 | ✅已修 | 默认段先重建 Verilog/sim；`run_input_binding` 将新构建 `gen-collateral` 与证据 SV 快照逐文件（352 个 `.sv/.v`）比对 md5，目录/文件缺失、文件集差异或 md5 差异均 FAIL；`--binding` 复用同一函数 | 默认段 `sv-compare: fresh=352 evidence=352 set_diff_rc=0 mismatch=0`、PASS=27/0；临时差异注入 `WuqingMemory.sv` → `rc=1/pass=4 fail=1`（`md5-diff:WuqingMemory.sv`），`cp`+md5 还原 → `rc=0/pass=5 fail=0`（运行期 `binding-inject/injected-phase/`） |
| （顺带）证据 sim 只打印 md5 不判定 | ✅已修 | 默认段重建 simulator 并由其运行全部证据（定向/275/40）；绑定日志记录新构建 sim 与证据快照 sim md5 及「不假设跨独立构建 md5 相等」口径；新构建 sim 缺失/不可执行即 FAIL | 默认段 `fresh-sim md5 == evidence-sim-snapshot md5`（本次同值，仅记录不判）；input-binding 6 项 PASS；275/40 均在新构建 sim 上重跑零差 |
| （顺带）注入③还原臂跑未注入过的证据 sim | ✅已修 | `partial-restored` 与 `inject-restored` 改用当次重建的私有树 baseline simulator（并新增存在性断言） | `run.sh --inject` pass=35/0：`partial-restored: baseline source rebuilds simulator`、`rebuilt baseline simulator present`、还原定向镜像全绿 |
| （文档）首段/§9/附录 A 仍写 036/046 由后续任务退出 | ✅已修 | 改为 036/046 已退出（分别由 ID/EX 主干重整与 MEM 拆分落地），历史段保留；§5.5 范围内的现状表述同步核对 | `doc_checks` PASS；默认段 `doc_checks` 通过 |

复验摘要：默认段 27/0、`--inject` 35/0、输入绑定 6/6、绑定可达 FAIL/还原 PASS 真实输出已落运行期证据目录；`git status` 仍为原 scope 文件（本轮改动 docs + 任务书，补丁/`changelog` 未变），未提交/未 push。

#### 第 2 轮 reviewer 验收

**背景**：第 1 轮判 Needs Revision（阻断 = `run.sh` 输入绑定第 4 项同文件自比恒真，另 2 项顺带 + 1 项文档）。返工期间证据脚本与文档被并发改写（`run.sh` 12:56:22 重写、`docs` 12:56:25、任务书 13:04:11 追加返工自审），我按**改后产物**重新全量核验；改写窗口内我曾读到半写文件得 `rc=2`（`syntax error near unexpected token ')'`），属并发干扰，`bash -n` 与后续两次重跑均正常，不计交付物缺陷。

**重跑记录（本轮全部由我执行）**：

- `bash 运行期证据目录内的 run.sh` → `rc=0`、`=== summary: pass=27 fail=0 ===`：`fresh verilog+Verilator rebuild from delivered source` PASS、`fresh build SV equals evidence SV (逐 md5)` PASS、`sv-compare: fresh=352 evidence=352 set_diff_rc=0 mismatch=0`、`fresh-sim md5` 与 `evidence-sim-snapshot md5` 同为 `b29f12e2…`（仅记录不判，证据全部跑在当次新构建 sim 上）、`struct_check: checks=63 fail=0`、`compare_signatures: 275 images, 0 failing`、`trace_report: 40 cases, 0 failing`、专项 7 族 79 镜像、定向 43 检查点、`block_model` 窄元素 1.076–1.143× / 8 B 1.187·1.182×、`cycle_record` 3108948/537539、7 门控 + 3 scope 全 rc=0。
- `bash 运行期证据目录内的 run.sh --inject` → `rc=0`、`=== injection summary: pass=35 fail=0 ===`（4 路注入各自红、还原 md5 与基线 `3a5599a8…` 相等、还原定向镜像改用**当次重建**的 baseline sim 全绿）。
- **独立注入（针对返工后的新断言）**：向证据 SV 快照 `WuqingMemory.sv` 追加一行 → `run.sh --binding` → `rc=1`、`FAIL: input-binding: fresh build SV equals evidence SV (逐 md5) (expected=0 actual=1)`、`md5-diff:WuqingMemory.sv new=d4bea285… ev=5c77ba58…`；`cp` 还原后 md5 回 `d4bea285…`（相等）→ `run.sh --binding` → `rc=0`、`pass=5 fail=0`。
- 第 1 轮已记录且本轮仍有效（交付源与 `struct_check.py` 未变）：主工作树跑 `run.sh` → `rc=2`、`refusing to run in the main worktree`；独立结构注入（删 `curValid` 的 SINGLE 项）→ `checks=63 fail=1`、`FAIL: memory-cur-valid`；独立行为注入（删窄 RF 合并）→ 定向镜像 `host exit status 10` 红、还原重建后 `mem-cases` 4 项绿且 md5 回基线；由交付源新构建 15 个 `Wuqing*.sv` 与证据 SV 逐 md5 0 mismatch、`trace-id` 4 处均 0。

**约束核验（终态）**：变更集恰 6 文件（任务书/docs/changelog/3 补丁）、`sdd/` 0 改、`HEAD=dc586dad8` 未动、未提交未 push、`**状态**`=待验收、完成区 9 行 ≤30、任务书无运行期目录/宿主绝对路径（`check-knowledge-refs` rc=0）、`check_task_number_refs` rc=0、`check-patch-tree` 13 补丁集 547 OK、`check-source-state` chipyard `OK … content=OK`；051 六条接口约束、三子块边界、`auxCaptured`/`pushAuxKind` RTL 0 命中、Gewu 单口时序未动等结论与第 1 轮一致（本轮返工只动证据脚本与文档）。

**判决：Accepted** —— 第 1 轮阻断项与顺带项已按最小修法修复，且由我独立注入证明新断言可达 FAIL、还原回绿；证据、门控、范围、接口约束全部实测通过。

**非阻断 finding（交 architect 收尾改）**：① 完成区「input-binding 5 项 PASS」与现脚本 6 项（新增 fresh rebuild / fresh sim present）不一致；② `struct_check` 的 `sv-core-wmask-override` 只匹配 `memReq_bits_wmask` 端口名、不判 Mux 本体（真判据在 `src-core-wmask-mask-mux`），建议改为匹配 SV 内的 wmask 选择表达式。

**053 可派**（与 052 仅 `WuqingMemory/WuqingCore` 交接，可 stacked 开工）：改 `mem.io.out`/`wbqPush` 必须保住 `in.ready` 的 WB 空才接受与 `curValid/curDstInfo` 全覆盖；`pushAfter` 现恒为 `IDLE`（顶层 PUSH 只剩双条目排空），若 053 让 PUSH 回流须同步扩 `curValid` 并更新 `memory-cur-valid` 断言；Gewu 架构写迁 WB 归 054，053 不要提前动 `cfxWEn/excp*/escape*`。
