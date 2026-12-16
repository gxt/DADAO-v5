# m21-chipyard-048: MEM 例外杀停改 wbq tag 丢弃（杀停锥）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-039`/`040`/`044`（数据与同族结论）
**可并行分片**：否（`WuqingCore`/`WuqingMemory`/`WuqingWriteback` 单写者；与 041 同改 `WuqingWriteback`/`WuqingCore` ⇒ **048 先，041 后**）
**预估**：12–16 h（含一次 100 MHz P&R + 功能/周期回归）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景

039/040/042/044 已切掉 ID 合法性锥、写口锥（nbusy/ntag/RAS entries）与 `ipPlus4`/kill 边界的一部分。042 之后写口族已从两 flow 的 top-100 消失，当前限制族是**scoreboard 写/杀停链**：

- M19 flow（canonical）：**−0.245**，worst `id2ex_ipPlus4 → nbusy` 96 条、9.960 ns；
- 032/044 flow：**−0.586**，worst `mdu/fpDone → ntag CE` 97 条。

与 032 §6.3 的切段点②同源：**MEM 例外 → 忙位/结果杀停**仍是一条同拍组合链。开工前先按当前网表确认以哪条 flow 为主（上板判据用 M19/canonical flow）。

## 目标

按 032 切段点②实现「**MEM 例外杀停改到 wbq 按 tag 丢弃**」：

1. MEM 例外只标记/排队该指令（带 `seq`），由 WB 提交点统一发 `redirect`；
2. wbq 增加按 `seq/tag` 丢弃的入队门（替代 MEM 直接清 `nbusy`/压 `*Killed` 的同拍路径）；
3. 忙位释放统一在 WB 提交/丢弃点，重定向整清只作为兜底；
4. 保持精确异常语义（fault 指向该指令、年轻指令不写回）与 RAS/`cs.*` 行为。

## 验收

- 先给杀停链的逐段分解（重定向整清、`escapeIp`、`res_redirectTarget`、`nbusy`）与切点。
- 功能：275/275 + trace 40/40 + 96 例（ldm/stm/块复制/分类/RAS）+ `trap/escape/cfx2*` 专项；三态。
- 周期：同镜像 A/B 逐镜像相等；若改拍数必须显式重标 S12–S18。
- 100 MHz P&R（同 flow）：记录 WNS/TNS/failing；与 canonical 最新数比较；族换源统计；目标是**杀停族从 top-100 消失**，WNS 是否改善按 candidate 记录。
- 注入：回退改动 ⇒ 杀停族回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；只改 `hdl/chipyard/{patches/**,series,changelog.md}` + `docs/core-wuqing-microarch.md` + 任务书；不改 `sdd/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。
- P&R/仿真后台 + 日志 + `*_EXIT`；一次收不了口写「进度/待续」。

## 参考（只读）

- `docs/core-wuqing-microarch.md §6.3` 切段点②；
- `m21-chipyard-038/039/040/044` 的 probe 与遗留；
- `m21-chipyard-037` 的 A/B 口径。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **pass=100 fail=0**、`--inject` **pass=20 fail=0**。三态（post / 源回退 / `cp`+md5 还原）：275/275 签名（golden = wuming RTL）+ 40/40 trace + 44 例 `cs.*`/`sc.*`/control-flow + 5 例 `trap`/`escape`/`cfx2rd`/`cfx2rc` + 96 例 ldm/stm/块复制/分类/RAS（1713 检查点、321 故障槽）全绿；S12–S18 20/20 且三态 asserted families 全等；同镜像 A/B 275/275 逐镜像零拍差（exec `{0:103262}`、gap `{0:102987}`、末条退休拍合计 13061617），还原态模拟器与 post 逐字节相同（`b3d8e982…`）。
**修改文件**：6 个 `hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/{WuqingCore,WuqingMemory,WuqingWriteback,WuqingMdu,WuqingExecute,WuqingBench}.scala.patch`、`hdl/chipyard/changelog.md`、`docs/core-wuqing-microarch.md`、本任务书；脚本/日志/三臂 sim/三份 routed dcp 在运行期证据目录。
**验收结果**：
- 分解（base routed）：`id2ex_ipPlus4→nbusy` 9.960 ns / 26 级（S1 `→callFold` 0.94、S2 `→entryCauseR` 1.62、S3 `→gewu/cfxPermDenied` 4.38、S4 `→excpValid/flushYoung` 0.92、S5 `→id2exKill/nbusy D` 1.63；`escapeIp`/`res_redirectTarget` 已不在该 sample 的 top-200）；`fpDone→ntag CE` 10.574 / 23（T1 1.16、T2 tag 减法比较 2.39、T3 `→rf0InFlight` 1.00、T4 `→ID` 3.54、T5 `→ntag CE` 1.90）。切点 = S5 的同拍 `flushYoung→nbusy` 整清与 T2 的 `pushKilled→wbqPush.valid`。
- 改动：MEM 例外只登记该指令的写回结果（`exc`/`redirectAtWb`/`curSeq`），删除 `WuqingMemory.flushYoung`、`redirectPending` 与 Core 的同拍杀停/整清；wbq 入队口按程序序 tag 丢弃年轻写（`redirectNow && isYounger(push.tag, commit.seq)`），重定向指令自身与块传送部分效果保留；MDU 的 `pushKilled` 比较只留在 `fcsrWe`/`retired` 副作用抑制（`pushYoung`），`*Killed` 只做占位释放；忙位统一在 WB drain/丢弃点，重定向整清兜底。`WuqingBench` 同步。**0 拍**。
- 100 MHz（032/044 flow，pre server207 / post zzx202）：**−0.704 / −351.919 / 1814 / 83967 / 47775 → −0.212 / −0.983 / 7 / 83854 / 47870**（ΔWNS **+0.492**、failing **−99.6%**）；M19 flow postc（zzx202）**+0.054 / TNS 0 / 0 failing / 88012 / 48104**（canonical 最新 −0.245 / 312 ⇒ 同 flow **+0.299**，**100 MHz 达标**）。
- probe/族：`id2ex_ipPlus4→nbusy` 10.210→**6.977（+2.959）**、`fpDone→ntag` 9.634→**9.771（+0.222）**、`ras→nbusy` 10.396→6.860；post 违例 top-100 的 `fpDone→ntag`/`nbusy`/`ntag` 终点**全为 0**，换源到 `id2ex_ipPlus4→id2ex_srcA` 9.834 / 19 级（−0.212）；M19 `id2ex_ipPlus4→nbusy` **96 → 0**（postc 0 违例）。pre 违例族为 `racntReg→{escapeIntrMask 56, syncNum 12, escapeIp 10, nbusy 7, res_redirectTarget 5, …}` 共 96（前五族 90 + 尾 6；文档基线 `fpDone→ntag` 97）。
- 注入：源回退 ⇒ `redirectPending`/`pushKilled` 标记回来、载荷回 `223fb5e1bcf6`；`cp`+md5 还原 ⇒ 载荷回 `6bc0975b29d4`、标记归零。
- 门控：私有树 `check-patch-tree` **0 problem（13 集 547 补丁）**、`--source-state` chipyard **base+1 clean content=OK**；changelog/index-blobs/knowledge/manifests rc=0；`sdd/` 0 改；未提交/未 push。
**新发现/坑**：① wbq“接受并丢弃”年轻 push 后，MDU 必须自行压掉该结果的 `fcsrWe`/`retired`（否则重定向后年轻 FP 的 ffs 会写进 FCSR）；`pushYoung` 只做这两个副作用抑制，不再挂入队有效位。② pre/post 用的是不同空节点（server207 / zzx202，同 flow），WNS A/B 含放置响应，按 candidate 记录。③ `fpDone→ntag` 的残余非违例路径（+0.222）与 pre 的 `racntReg` 族说明其门级深度仍在，本件只切掉“违例”与同拍支。④ post 的有效载荷/网表比含注释行号，`WuqingId.sv` 的差异只是 `WuqingExecute` 行号。
**遗留问题**：① 032/044 flow post 仍差 **0.212 ns / 7 endpoints**（candidate；M19 flow 已 0 违例）；② 新限制族 `id2ex_ipPlus4→id2ex_srcA`（ID 第二拍读口）不在杀停链，**并入既有 `m21-chipyard-045`**（同终点、同 ID 第二拍读口，不新开号）；③ 只测 100 MHz；④ `--source-state` 的私有树 HEAD 为本任务补丁导出的单提交；⑤ FCSR 修复（`pushYoung` 抑制 `fcsrWe`/`retired`）**无定向用例**，需补「年轻 FP 入 wbq 后被丢弃、ffs 不写 FCSR」的定向例。

## 审阅记录

#### 第 1 轮 engineer 自审
**方式**：自主逐行审查（全局 `subagent_depth=1`）。对象 = Core/Memory/Writeback/Mdu/Execute/Bench 的杀停/丢弃改动、生成的 `WuqingCore.sv`/`WuqingWriteback.sv`/`WuqingMdu.sv`、证据脚本与 docs/changelog 回填。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 把 `pushKilled` 从 `wbqPush.valid` 移走后，wbq“接受并丢弃”年轻 push；MDU 的 `fcsrWe`/`retired` 仍按 `pushFire` 触发，年轻 FP 的 ffs 会在重定向后写入 FCSR | ✅已修 | `WuqingMdu` 保留 `pushYoung`（`killValid && isYounger(pushTag,killSeq)`），只压 `io.fcsrWe` 与三处 `io.retired` | 重建 sim；275/40/96/专项三态全绿；`fpDone→ntag` 仍 met（+0.222） |
| F2 `run.sh --inject` 开头用“实时生成目录”判断 post 标记，此时该目录还是 pre 网表 ⇒ 两条假红 | ✅已修 | 改为检查已保存的 post 网表 `state-fpga-post`；注入后仍检查实时目录 | `--inject` 20/20 PASS |
| F3 `named_coverage.py` 仍按 `pre` 标签找 `phase-calib-pre`，与实际 `inject` 臂不符 | ✅已修 | 标签改为 `inject/post/restored` | 96/96/1713 三态 |
| F4 `family_count` 把 met 路径也计入 top-100；post 只有 7 条违例，出现 `fpDone→ntag` 的 +0.222 met 路径 | ✅已修 | 只统计 `Slack (VIOLATED)` 的 top-100 | post `fpDone→ntag`=0、`nbusy`/`ntag` 终点=0 |
| F5 pre 载荷硬编码 042 的 `6cfe9cb278f0`；当前 master 的 `GewuFile.sv` 已变，pre 载荷实为 `223fb5e1bcf6` | ✅已修 | `PRE_PAYLOAD` 从 pre P&R 日志取；核心 Wuqing 网表仍与 042 逐字节相同 | binding 全 PASS |
| F6 pre 的 k1/k2 slack 会随放置变化（server207 的 k2 为 met） | ✅已修 | pre 只断言路径存在；post 断言 slack ≥0 | pre k1/k2 path、post met |
| F7 注释/任务号：新注释不含任务号/日期；`mcFlush` 历史说明已删 | ✅已修 | 按 `AGENTS.md`「注释与出处」瘦身 | `check_task_number_refs` 0 hits |

**判决**：F1–F7 已修并复验；无未修 finding，状态置 `待验收`。pre/post 跨空节点（server207 / zzx202，同 flow）；post 0 违例、杀停族消失的结论不受影响。

#### 第 1 轮 reviewer 验收
**方式**：独立重跑 + 逐行结构审阅 + reviewer 自行注入；只读交付物，未改交付文件、未提交。全部命令在仓库根、退出码实测。
**重跑**：① 证据脚本默认段 `run.sh` → `EXIT=0`、`=== summary: pass=100 fail=0 ===`，与 engineer 完成区 `run.out` `diff` 空（逐字节相同）；② `run.sh --inject` → `EXIT=0`、`pass=20 fail=0`（源回退→重 elaborate→`cp` 还原，2 m56 s）；③ reviewer 自选 4 例（`trap_ciii_cfx`/`escape_ciii_cfx`/`ftfma_rrrr_rf`/`cs.n_rrrr_rf`）用 post 模拟器从零重跑：rc 与签名 slot 与 wuming golden 全等、且与 post 臂记录一致；④ 自行注入①：向 post top-100 报告追加一条 violated `…→nbusy_*` 路径 → `run.sh` `EXIT=1`、`pass=99 fail=1`（`family: post violated top-100 has no nbusy-destination path (expected=0 actual=1)`），`cp` 还原 + md5 相等 → 回绿；⑤ 自行注入②：向 post 网表 `WuqingCore.sv` 追加 `redirectPending` 标记 → `run.sh --inject` `EXIT=1`、`pass=19 fail=1`（`post netlist has no same-cycle MEM kill register (expected=0 actual=1)`），`cp` 还原 + md5 相等 → 末次 `run.sh` 100/0。
**独立复算（不经 engineer 脚本）**：直读三份 routed `timing_summary.rpt` = pre −0.704/−351.919/1814/LUT 83967/FF 47775、post −0.212/−0.983/7/83854/47870、postc +0.054/0/0/88012/48104；canonical（042 postc，同 zzx202 同 flow）−0.245/−18.199/312 ⇒ 同 flow **+0.299**。族独立计数：pre `racntReg` top-100 违例 96（escapeIntrMask 56/syncNum 12/escapeIp 10/nbusy 7/res_redirectTarget 5）、M19 pre `id2ex_ipPlus4→nbusy` 96 → postc 0、post 违例 7 且 `fpDone→ntag`/`nbusy`/`ntag` 终点全 0、worst `ipPlus4→id2ex_srcA` 9.834 ns/19 级/−0.212；probe k1 10.210(−0.350)→6.977(+2.959)、k2 9.634→9.771(+0.222)；末条退休拍合计三态各 **13061617**（275 张逐图重算）、exec/gap `{0:103262}`/`{0:102987}`；S12–S18 三态 20 项 0 fail、families 全等；275/40/44/5/96/1713/321 原始日志核对一致；post 与 restored 模拟器 md5 同为 `b3d8e982…`。
**结构**：`mem.flushYoung`、`redirectPending`、MEM 项 `id2exKill`、`nbusy` 整清 MEM 项、`ex.mcFlush` 全部移除；`redirectNow = fire && redirectAtWb` 与 `wbRedirect` 恒等 ⇒ 覆盖 fault/trap/escape/`cs.*` 全部重定向；MDU `pushYoung` 与队首丢弃同 `fire`、同 `seq` 源（`wbSeq = c.seq`）、同 tag mux ⇒ `fcsrWe`/`retired` 抑制与入队丢弃严格同拍；`fpKilled` 使 killed-but-done 单元次拍起不再 push；忙位主释放在 WB drain、整清仅兜底；`faultResult` 携带该指令 ip/inst/seq，年轻指令被 `id2exKill`/`mem.hold`/`mem.flush` 挡住 ⇒ 精确异常语义保持（由 44/5 专项三态佐证）。
**约束**：`git status -uall` 验收前后逐行相同（9 文件，与完成区「修改文件」一致）、交付物 md5 前后相同；HEAD 仍 `79e9ef6ce`、无新提交、无 push；`sdd/` 0 改；完成区 15 行 ≤30；任务书与新增正文无运行期路径；`check_task_number_refs` 0 hits；私有树 6 个源文件 md5 = post 臂；`check-patch-tree` 13 集 547 补丁 0 problem、`--source-state chipyard … content=OK`、changelog/index/knowledge/manifests PASS。
**findings（均不阻断）**：① `hdl/chipyard/changelog.md` 写「还原 ⇒ 载荷回 post `562ec1746733`」，证据为 `6bc0975b29d4`（完成区正确，`562ec…` 仅见早期日志）⇒ 收尾改；② FCSR 修复（自审 F1）**无定向用例**——证据脚本全无 `fcsr`/`fflags` 断言，建议补「FP 紧邻 trap/escape 后校验 FCSR ff 字段」；③ `run.sh` 的 `CYCLE … exec-histogram []`/`CYCLE … total:` 恒为空（sed 模式与 `diff_cycles` 实际行不匹配），底层断言不受影响；④ `run.sh` 中 `probe post k2 …` 断言重复两次，pass 数虚 1；⑤ 完成区 pre 族花括号只列 90 条，96 = `racntReg` top-100 违例总数（复算成立）；⑥ 观察（pre 版即存在、非本件引入）：`rasConflict` 令重定向晚一拍时 `redirectNow=0`，该拍就绪的年轻 MDU 写会入队，建议 041/后续确认。
**结论**：postc `+0.054 / 0 failing` 与 canonical **同节点同 flow、同 payload** 对比 `+0.299` ⇒ **可作 100 MHz candidate**（合并后按 canonical flow 复测）；032/044 flow `−0.704→−0.212` 跨节点（server207/zzx202）只按 candidate 记录，probe A/B 同在 server207 可采信。041 依赖已满足、可接着做（048 先已落）。新族 `id2ex_ipPlus4→id2ex_srcA` **并入已存在的 `m21-chipyard-045`（同终点、同 ID 第二拍读口，状态待开始）**，不新开号，由 architect 定。
**判决**：**Accepted**（快检查全量重跑 + 长跑证据输入绑定/抽样/两次独立注入全过；findings 按文档级与遗留处置）。
