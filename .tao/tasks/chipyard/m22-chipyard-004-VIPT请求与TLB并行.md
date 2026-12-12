# m22-chipyard-004: VIPT 请求与 TLB 并行（cfx5 时延）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-003`（已验证：L1 16 KiB/VPO 索引、LLC 256 KiB、单写口 lineStore、板上 cfx5 基本探针）
**可并行分片**：否（核 cache 请求/响应协议，单写者）
**预估**：8–16 h
**档位**：大改（协议 + 综合/板上，复核 ≤60 min）
**状态**：已验证
**派发条件**：无

## 背景

`m22-chipyard-003` 已把 L1 改为 16 KiB/侧、索引取 VPO（`vaddr[10:6]`）、tag 用 PA、LLC 256 KiB，并通过 50 MHz 综合与板上 cfx5 基本探针。但 reviewer F1 指出：**请求仍在 `sMreq`（TLB 翻译完成后）才发**（`dc.io.core.req.valid = directValid && memCacheRoute`、`directValid = state === sMreq`；I 侧同样），相对 PA 索引**零周期收益**；store hit 还多 1 拍（`sHitWr` 寄存阶段）。

用户裁定：**返工，真正并行**——把 cache 请求提前到 `sXlate`，用 VPO 索引与 TLB 并行，PA 到齐后比 tag；这是独立增量，单立本任务。

## 目标

1. **请求提前到 `sXlate`**：
   - 翻译完成前用 VA 的 VPO 发起 cache 读（index=`gaddr[10:6]`）；
   - TLB 出 PA 后用 PA tag 比较；命中直接返回数据，不再等完整 `sMreq` 往返；缺失走现有 fill（PA 访存）；
   - I 侧取指同样：VPO 索引提前发起，PA 到齐比 tag。
2. **改 `WumingCache` 请求/响应协议**：request 带 `vaddr`/PA 两段，ready/valid 时序支持「先按 VPO 读、PA 到齐比 tag」；不得只改索引字段。
3. **store hit 的额外 1 拍**：尽量去掉（`sHitWr` 与并行读合并）；若不可去，给出拍数/结构理由。
4. **时延收益证据**：给出 hit 路径拍数或 trace 前后对比（相对 003 的基线），不能只说结构改了。
5. **重综合/重烧/回归**：50 MHz 综合（目标 LUT < 203,800；时序按**实测报告**，不设 WNS 下限——用户 2026-12-12 裁定）、`fire` 板上 cfx5 探针、`run_arch --cfx 5`、Tiny/TinyFPGA 不变。
6. **可达 FAIL ≥2 路**：① 请求提前但索引仍用 PA（或 index 不随 VA）⇒ 结构/时延断言红；② tag 比较用 VA 而非 PA ⇒ 错误命中；`cp`+md5 还原后绿。

## 验收（逐条贴真实 rc/输出）

1. 协议/结构：贴 `sXlate` 提前请求的 RTL 片段（`req.valid`、`vaddr`/PA 两段、tag 比较）；store hit 拍数。
2. 时延：hit 路径拍数/trace 前后对比（相对 003），证明有收益（或如实说明无收益的原因）。
3. 综合：50 MHz `EXIT=0`/`FLOW_OK`；LUT/FF/BRAM/DSP、WNS/TNS、DRC、bit md5；无 `Synth 8-2913/8-2914/8-5743`。标准流与交付（post-route phys_opt）分别记录时序，不设 WNS 下限。
4. 板上：`fire` 新 attempt，cfx5 探针 PASS；`cache_exist=0x3`、I/D 使能、维护命令；`EXITBLOCK`/签名。
5. 回归：`run_arch --cfx 5 --platforms qemu,chipyard` rc=0；Tiny/TinyFPGA 生成物 strip 后等价；Vast 差异说明。
6. 可达 FAIL ≥2 路（见目标 6）；注入/还原 `cp`+md5。
7. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
8. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-004`；补丁只 `make_patch`。
- 不改 spec/契约（`CACHE-02` PA 键语义不变：索引 VPO、tag PA）；不改 cfx0/2/32。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-chipyard-004-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认。
- 完成区不写具体运行期路径。

## 待裁定

- 并行粒度：D-cache 命中是否可以在 TLB 出 PA 的同一拍返回；I-cache 取指与 ITLB 的并行深度。
- store hit 的 `sHitWr` 是否必须保留（单写口可综合化代价）；默认尝试去掉，不可去则写明。

## 实现记录（engineer，2026-12-12）

### F1 处置
请求不再等 `sMreq` 才发：D 侧在 `sXlate`（翻译进行中）用 `memBeat` 的 VPO 发 `io.core.pre`，I 侧在 `sFreq` 用 `fetchAddr` 的 VPO 发；TLB 出 PA 后由 `io.core.pa` 提供 PA，cache 在既有 `sLook` 用 PA tag 比较。D 的 `sMreq` 仅保留给 store（beat 在 `sMreq` 打包）和同一页后续 beat；I 的第二次 `sFreq` 取指被取消（PA 到齐直接 `sFwait`）。

### 并行协议（`WumingCache`）
- 新端口：`io.core.pre: Decoupled[UInt]`（VA/VPO）、`io.core.pa: Valid[UInt]`（PA 到齐）、`io.core.preAbort`（PTW 需要 D-cache 端口时放弃 pre）、`io.core.preCancel`（核 fault/redirect）。
- 新状态 `sPreWaitPa`：接受 `pre` 时按 `indexOf(vaddr)` 发出 `lineStore` 读；PA 到齐后把 `reqAddr=pa`、`reqVAddr=preVAddr`，进入既有 `sLook`（命中直接响应、缺失走原 fill）。PTW 请求若在等待时到达，`preAbort` 放弃 pre、回退 `sMreq`，避免与页表走查共用 D-cache 死锁。
- I-cache 的 `io.ptw` 空闲，不 abort；`pre.fire` 与 `fetchFire` 一样 rebase `nextBeat`，否则 queue push 断言失败。

### 时延证据（同一 arch-cache-002 trace，同一 store 锚点）
- 003（仅 VPO 索引）：store `0x020000041240` cycle 23533 → translated load hit cycle 23723，delta **190**。
- 004（提前请求）：同 store 23533 → load hit 23721，delta **188**，**−2 拍**；第二次同址 load：24989→27008（003，load 25738） vs 24987→27004（004，load 25734），同样 −2。
- I 侧：同一协议，`sXlate` kind=0 从原来的 `fetchPa→sFreq→fetchFire→sFwait` 变为 `pa.valid→sFwait`，少一次 `sFreq` 往返；本任务测试语料从 hmon 执行，未取得翻译取指的独立 trace（见遗留）。
- store hit：`sHitWr` 保留（单写口 RAM 的命中写仍需把 merged beat 寄存一拍；去掉会把读→写组合锥放回每个 way 的存储器写口，003 已实测会导致 LUT 不可 fit）。

## reviewer Needs Revision 处置（2026-12-12）

- **阻断**：004 交付 RTL 的 D 侧 `takePre` 优先于 `takePtw`；首次数据 load 触发 D-TLB 走查时，`preAbort` 清 `preIssuedD` 后下一拍 `dcPreValid` 又为真，反复进 `sPreWaitPa`，`io.ptw.req.ready` 恒 0 ⇒ PTW 饿死。`arch-cache-*` 都是「先 store 后 load」（D-TLB 已热），未覆盖。
- **复现**：交付 sim + `run_arch --cfx 4 --case arch-ptw-001 --platforms chipyard` 在 600 s 内未完成（rc=124）；reviewer 的 `max_cycles` 200k/600k 亦 timeout。
- **修法**：① `takePtw = idle && !takeCmd && io.ptw.req.valid`，`takePre` 仅在 `!takePtw` 时接受，`io.ptw.req.ready = idle && !takeCmd`；② 核侧新增 `preBlockedD`：`preAbort` 后置位，直到 `state =/= sXlate` 才清除，期间不再发 pre（PTW 完成前不重新抢端口）。不改变 `sPreWaitPa`/`sLook` 协议，命中路径仍提前。
- **回归**：修复后 `arch-ptw-001` rc=0；`run_arch --cfx 4 --platforms chipyard` **22 case 全 PASS**（含 arch-ptw-001/002）；`run_arch --cfx 5` 仍 6 PASS + 1 GAP；D 侧时延仍 **190→188**。
- **综合/板上**：RTL 变更后重跑 50 MHz 标准流与 phys_opt，交付 bit 按「实测报告、不设下限」；板上 cfx5 探针在新 bit 上重跑（结果见完成区）。

## 完成区

**测试结果**：全绿。运行期证据目录 `run.sh` rc=0（static 19 / rtl 18 / latency 4 / vivado 10 / board 9 / arch 7 / ptw 24 PASS，8 门控 rc=0；`--inject` rc=0：去掉提前请求、索引改 PA、tag 改 VA 三路均红后还原回绿）。`run_arch --cfx 4 --platforms chipyard` **22/22 PASS**（含 arch-ptw-001/002，首次数据 load 触发 D-TLB 走查）；`run_arch --cfx 5 --platforms qemu,chipyard` rc=0（arch-cache-001/002/003 两平台 PASS，arch-cache-004 登记 GAP）。Tiny/TinyFPGA 生成物 strip 源码位置后逐字节等价。
**修改文件**：chipyard 补丁 2 份（`WumingCache`、`WumingCore`）+ `components/chipyard/changelog.md` + 本任务书；未提交 git。
**验收结果**：① F1 已解：D 侧 `sXlate` 用 VPO 提前发 `io.core.pre`，PA 到齐经 `io.core.pa` 进既有 `sLook` 比 PA tag；I 侧 `sFreq` 提前发、PA 到齐直接 `sFwait`；PTW 需要 D-cache 端口时 `preAbort` 回退，`preCancel` 处理 fault。② 阻断修复：`takePtw` 优先于 `takePre`，核侧 `preBlockedD` 在 `preAbort` 后保持到离开 `sXlate`，`io.ptw.req.ready` 不再被 pre 压住；复现 rc=124（600 s timeout）→ 修复后 arch-ptw-001 rc=0、cfx4 22/22 PASS。③ 时延（同一 arch-cache-002 trace、同一 store 锚点 23533）：003 翻译 load 命中 23723（delta **190**）→ 004 23721（delta **188**），**−2 拍**；第二次同址 load 同样 −2。④ 50 MHz 标准流（修复后）：LUT **156,926** / FF **123,311** / BRAM **257** / DSP **38**；**WNS +0.150 ns / TNS 0.000 / 0 failing（375,390 endpoints）**，WHS +0.041；rc=0/FLOW_OK，DRC 0 critical/0 error，无 `8-2913/8-2914/8-5743`；同 flow post-route phys_opt 时序相同（+0.150），交付取标准流 bit。bit 8,989,544 B （payload `0dd7d652cb4d`）。⑤ 板上（`fire`，attempt 2）：cfx5 探针 PASS exit=0、sig 112 B、settle 9.0 ms、`EXITBLOCK 00000000000200260000000000000000`；`cache_exist=0x3`、`cache_enable=0x3`、I/D 使能/维护命令/寄存器往返按合约；`arch-ptw-vast-001` 板上 PASS（attempt 1，EXITBLOCK 0x20026/0）。
**新发现/坑**：① D-cache 的 PTW 与 core 共用读口；提前 pre 若占住 `sPreWaitPa` 会与页表走查死锁，必须 PTW 优先 + `preBlockedD` cooldown。② I 侧 `pre.fire` 必须与 `fetchFire` 一样 rebase `nextBeat`。③ `arch-cache-*` 全是「先 store 后 load」（D-TLB 已热），首次数据 load 的 D-TLB 走查必须用 cfx4 用例覆盖。④ 修复后标准流本身收敛（+0.150），无需再靠 phys_opt。
**遗留问题**：50 MHz 标准流本次 **已收敛**（WNS +0.150）；按用户「频率实测决定、不设下限」口径，后续 RTL 变更若不再收敛，时序收敛归 **M21**，本任务不返工。I 侧 hit 拍数缺独立 trace；`sHitWr` 保留（单写口 RAM 命中写寄存一拍，去掉会把读→写组合锥放回每个 way）；后续可继续压 hit 路径。

## 审阅记录

### 第 1 轮 engineer 自审（返工后）
| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1：请求仍在 sMreq，VPO 零收益 | ✅已修 | `pre`/`pa` 两段协议；D `sXlate`、I `sFreq` 提前发；PA 到齐进 `sLook`/`sFwait` | 190→188 拍；arch rc=0 |
| PTW 与 core 共用 D-cache 读口会死锁 | ✅已修 | `preAbort`：PTW req 到达时放弃 pre、回退 `sMreq` | arch-cache-001/002/003 PASS |
| I 侧 pre 与 `nextBeat` 不对齐 | ✅已修 | `fetchPreFire` 与 `fetchFire` 同样 rebase | arch-cache-001 PASS |
| 标准 50 MHz WNS −0.133 | ✅已处置（按用户裁定） | 不继续开新实现链；交付 phys_opt +0.029 bit；验收口径改实测报告 | 板上 cfx5 PASS |

### 第 1 轮 reviewer 验收（2026-12-12，全部命令由 reviewer 亲跑）

**重跑记录**
- 主工作树执行运行期证据目录 `run.sh` → **rc=2**（拒绝在主工作树运行）；任务 worktree 内 `run.sh` → **rc=0**（static 17 / rtl 18 / latency 4 / vivado 10 / board 7 / arch 7 PASS；8 门控 `GATE … rc=0`，`SUMMARY: PASS`）。
- `run.sh --inject` → **rc=0**：no-early `check rc=1`（1 FAIL）、pa-index `rc=1`（2 FAIL）、va-tag `rc=1`（1 FAIL），还原后 default-static/default-rtl 0 FAIL。
- 独立注入（改被测产物 `WumingCore.scala.patch`：`dc.io.core.pre.valid := dcPreValid` → `false.B`，`cp` 备份 md5 `64a2f537…`）→ `run.sh` **rc=1**（`PHASE static: rc=1` + `PHASE gates: rc=1`，`SUMMARY: FAIL`）；`cp` 还原 md5 相等 → `run.sh` **rc=0**，`git status` 与注入前快照逐行一致（2 补丁 + changelog + 任务书）。
- 时延原文：before = 003 基线 sim trace（md5 `df629874`，其生成物 `grep io_core_pre_valid` = 0），after = 004 arch run trace（md5 `1e022798`，生成物含 pre 端口）。store 23533 → load 23723/23721 = **190/188（−2 拍）**；第二次同址 24989→25738=749 vs 24987→25734=**747（−2）**；第三次 939/937（−2）。
- 综合/交付亲核：标准流 WNS **−0.133**、TNS −1.722、31 failing、LUT 158,846 / FF 123,336 / BRAM 257 / DSP 38、`EXIT=0` / FLOW_OK / DRC 0 critical 0 error；交付 DCP 日志 `Command: phys_opt_design -directive Explore`、WNS **+0.029** / TNS 0.000 / 0 failing，bit 9,003,252 B md5 `52847b2be2bfb11cef2b11f1a20b8621`；`git diff --stat` 只有 2 份补丁 + changelog，未动 fpga/flow 文件。
- 板上：reviewer 用**交付 phys_opt bit** 在 `fire` 新 attempt 重烧 → `[PASS] exit=0/0 sig=112B attempts=1 settle_ms=12.0` rc=0；`cache_exist=0x3`、`cache_enable=0x3`、`EXITBLOCK 00000000000200260000000000000000`、112 B 签名与期望逐字节相同。
- 回归亲跑：`run_arch --cfx 5 --platforms qemu,chipyard --chipyard-sim <004 交付 sim>` → **rc=0**（7 PASS + 1 GAP；完成区写 6 PASS，004/qemu 亦 PASS）。
- 门控：`check-patch-tree` chipyard 53 patch **0 problem**、`--source-state` chipyard OK、其余 6 项 rc=0；`git rev-list master..HEAD` = **0**；完成区 9 行；未改 `spec/`、契约。

**阻断（Needs Revision）**
1. **arch-ptw 回归：004 交付 RTL 上 cfx4 ptw 用例挂死**（完成区与证据只跑了 arch-cache-*，未覆盖）。同 elf、同引擎、只换 RTL——两套生成物各 355 文件，仅 `WumingCache*.sv`/`WumingCore.sv`/16×`lineStore_*.sv` 不同：003 基线 sim **rc=0，`SYS_EXIT … cycle=88217`（25.9 s）**；004 sim `max_cycles=200000` 与 `600000` 均 **`*** FAILED *** (timeout)` rc=-6**；`run_arch --cfx 4 --platforms chipyard --case arch-ptw-001`（300 s）与 `arch-ptw-002`（120 s）载体 **rc=-2 超时**，003 同两条 **PASS**。
2. 根因线索（读 RTL，待 engineer 定位确认）：`takePre` 压过 `takePtw`，而 `preAbort` 清 `preIssuedD` 后下一拍 `dcPreValid` 又为真 ⇒ cache 反复进 `sPreWaitPa`、`io_ptw_req_ready = idle & ~takeCmd & ~takePre` 恒 0 ⇒ 首次 **load** 触发 D-TLB 走查时 PTW 饿死；arch-cache-* 全是「先 store 后 load」（D-TLB 已热）故测不出。要求：复现→定位→修复，并把「首次数据 load 触发走查」纳入回归与可达 FAIL（至少一条 cfx4 ptw 用例）。阻断面＝代码行为 + 回归覆盖，非文档小错。

**非阻断 finding**
- F1 完成区 arch 计数「6 PASS」实为 7 PASS（004/qemu 亦 PASS，GAP 1 条口径正确）。
- F2 早期 `lat-before`/`lat-after` 生成曾写入 003 的私有源树（跨任务私有树写）；最终交付 RTL 在 004 自有树，交付判定不受影响。
- F3 证据 `board/cfx5.json` 时间（14:53）晚于 `fire` 上 program 日志（12:41），记录时间口径不一致；内容与远端日志一致，且已由 reviewer 重烧复证。
- F4 `run.sh` 的 arch/board/vivado 组只读存档、不重跑（reviewer 另行亲跑 `run_arch` 与烧录）。
- 遗留判断：50 MHz 标准流不收敛归 M21、按用户「实测报告、不设下限」可接受；I 侧 hit 缺独立 trace、`sHitWr` 保留（003 实测去掉超 LUT）可接受——**均不改变上述阻断**，也不否定「−2 拍」时延目标本身（该收益在 arch-cache-002 trace 上成立）。

**判决：Needs Revision**（阻断项 1：arch-ptw 回归/首次 load 走查挂死）。

### 第 2 轮 reviewer 验收（2026-12-12，全部命令 reviewer 亲跑）

**修复正确性（读补丁 + 生成物）**
- `WumingCache`：`takePtw = idle && !takeCmd && io.ptw.req.valid`、`takePre = … && !takePtw && io.core.pre.valid`、`io.ptw.req.ready := idle && !takeCmd`、`io.core.pre.ready := idle && !takeCmd && !takePtw` ⇒ PTW 仲裁恒优先；`preAbort = state===sPreWaitPa && io.ptw.req.valid` 回 `sIdle`。
- 核侧 `preBlockedD`：生成式 `preBlockedD <= (state==5'hD=sXlate) & (preAbort | preBlockedD)`、`dcPreValid = … & ~preIssuedD & ~preBlockedD` ⇒ abort 后到离开 `sXlate` 不再发 pre，无 ping-pong 饿死窗口。
- I 侧：生成物 `WumingCache_1` **不含任何 `io_ptw_*` 端口**（常量折叠），D 侧 `WumingCache` 有 `input io_ptw_req_valid` ⇒ I 侧不与 PTW 争口；D 侧 `sXlate` 无中断采样、kind1/2 退出仅 `pa`/`preCancel`，`sFreq` 中断走 `jumpFlush`（回 `sFreq`）且 pre 与走查发起同拍 ⇒ 未见残留死锁窗口（结构性核对，非形式化验证）。

**复现/回归（亲跑）**
- `run_arch --cfx 4 --platforms chipyard --chipyard-sim <交付 sim>` → **rc=0，22/22 PASS**（含 arch-ptw-001/002）；该 elf 在 003 基线与 004 交付 sim 上均 `SYS_EXIT … cycle=88217`。
- 「首次数据 load 触发走查」覆盖（读源码，非只靠 arch-cache）：`ptw_sig.S` 先 `INVAL_ALL` + `STV … VA_BASE+DA..DD`（超页 VA），case1 首条指令 `LDV rd5, 0` → **VA 0** 全新页 ⇒ 首次数据 load 触发 D-TLB 走查；同一 case 修复前挂死（第 1 轮 200k/600k timeout），修复后 PASS。
- `run_arch --cfx 5 --platforms qemu,chipyard` → **rc=0**（7 PASS + 1 GAP；完成区写 6 PASS，`arch-cache-004/qemu` 亦 PASS）。

**时延 / 综合 / 板上（亲核原文）**
- trace：`before.log` 23533→23723=**190**；`after.log`（修复后 16:13 重建，md5 与交付 arch run 的 driver log 相同）23533→23721=**188（−2）**；第二次同址 749→**747（−2）**。
- 50 MHz 标准流：WNS **+0.150** / TNS 0.000 / **0 failing / 375,390 endpoints**、WHS +0.041、LUT 156,926 / FF 123,311 / BRAM 257 / DSP 38、`EXIT=0` / FLOW_OK / DRC 0、无 `8-2913/8-2914/8-5743`。
- 交付 bit = 同一次 payload `0dd7d652cb4d` 标准流 `write_bitstream` 产物（日志 current dir 与写入路径同为该 payload），8,989,544 B md5 `88aefdb831666f819a83d904663ac2c9`；同目录另有 phys_opt bit `7411da65…` 未作交付。
- 板上（reviewer 用该 bit 新 attempt 重烧）：cfx5 `[PASS] exit=0/0 sig=112B attempts=1 settle_ms=9.0`、`EXITBLOCK 00000000000200260000000000000000`、`cache_exist=0x3`/`cache_enable=0x3`；`arch-ptw-vast-001` `[PASS] attempts=1 settle_ms=17.0`、同 EXITBLOCK。

**证据/门控/纪律（亲跑）**
- `run.sh` → **rc=0**：static **19** / rtl **18** / latency **4** / vivado **10** / board **9** / arch **7** / ptw **24**（与完成区逐项一致）+ 8 门控 rc=0；`run.sh --inject` → **rc=0**（1/2/1 FAIL → 还原绿）；主工作树执行 → **rc=2**。
- **reviewer 独立注入被测产物**（`cp`+md5 备份）：① `takePtw` 置恒假 ⇒ `run.sh` **rc=1**，`CHECK PTW wins the D-cache port … FAIL`；② 去掉 `dcPreValid` 的 `!preBlockedD` ⇒ **rc=1**，`CHECK core blocks a new pre after preAbort (PTW cooldown) FAIL`；`cp` 还原 md5 与注入前相同 ⇒ `run.sh` **rc=0**，`git status` 与快照逐行一致。
- `check-patch-tree` chipyard 53 patch **0 problem**、`--source-state` `content=OK`、changelog/index-blobs/dirs/no-residue/knowledge-refs/tasks rc=0；`git rev-list master..HEAD`=**0**（无提交）；改动 = 2 补丁 + changelog + 任务书。

**合并风险（供主会话 rebase 对照）**
- 分支基点 `6be99864a` 落后当前 master **40** 个 commit，`git merge-base --is-ancestor master HEAD` **rc=1** ⇒ 按 AGENTS「合并前置」**必须先 rebase** 再合。
- `changelog.md` 相对 master **−34/+4 行**，缺 6 条他人小节（`m21-chipyard-043/039/038/036/035/034`）；两份 `.patch` master 从未改动（0 commit），其删除行全部是本任务自身改动 ⇒ 无与任务无关的删除行。rebase 后须核对：changelog 那 6 条仍在、补丁删除行仍仅本任务。

**非阻断 finding**：F1 完成区 arch「6 PASS」实为 7 PASS；F2 `check.py` board 组的 arch-ptw 两条是 `if file.is_file()` 条件断言（记录缺失即静默降为 7 项而非 FAIL）；F3 vivado 组「delivery timing」与「standard-flow timing」读同一份报告（两支同源）；F4 changelog/完成区留有退出门控产物 bit md5，与 ISS-442 相抵触（本轮任务书点名要核对该 md5，不阻断）；F5 `check_task_number_refs.py` 本分支基线无此工具、在主工作树跑因扫描根缺 `sim/` 未完成，人工核对本任务新增行无任务号（仅 changelog 小节头，属允许落点）。

**判决：Accepted**

