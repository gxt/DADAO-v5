# m22-chipyard-017: GewuCache 重整（Rocket s1/s2 与独立引擎边界）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-016`（已验证：PTW 边界定稿）
**可并行分片**：否（`dadao-gewu` 补丁集单写者）
**预估**：24–32 h
**档位**：大改（HDL，复核 ≤90 min）
**状态**：已验证
**派发条件**：`m22-chipyard-016` 已验证

## 背景

- 当前 `GewuCache` 命中固定 3 拍，但请求/阵列/响应与 PTW 页表读、A-D 更新、refill/writeback/maint 之间的输出未全寄存，是 015 断点表里 21.6 ns 路径的后半段。
- Rocket `NBDcache.scala`：`s1_valid = RegNext(req.fire)`、`s1_req = Reg(...)`；s2 做 tag/响应；refill/probe/release 独立；对外 `HellaCache` req/resp。

## 目标

1. 按 015 规格重整 `GewuCache`：`req` 进 `s1_req` 寄存 → 阵列/tag 读 → `s2` 比较/响应；`resp` 寄存后回核；refill/writeback/maint 各自请求/响应的寄存与仲裁；与 PTW 的页表读口有寄存/Queue；`memData` 不再从 cache/PTW 组合直连。
2. 语义不变：`sdd/contracts/contract-cache.md` CACHE-01…29（VPO 索引/PA tag、clean/invalidate/flush、同步完成、cache-model）；命中拍数按新结构实测并记录（允许变化）。
3. 回归：`run_arch --cfx 5`（3 PASS + 1 GAP）、`--cfx 4` 不回退、arch-cache 全量 RTL、Tiny/TinyFPGA 等价；板上 cfx5 留 019 或按可用 bit 冒烟。
4. 可达 FAIL ≥2 路：① tag 比较改用 VA ⇒ 错误命中；② `invalidate` 改成 `flush` ⇒ 维护用例红；③（可选）去掉 s1_req 寄存 ⇒ 结构断言红；`cp`+md5 还原后绿。
5. 记录资源、综合时序（不设 WNS 门限）。
6. 文档同步 `docs/core-gewu-machine-state.md` 的 Cache 部分；不改 sdd/spec/contracts。

## 验收（逐条贴真实 rc/输出）

1. 结构：s1/s2 寄存器、引擎队列/仲裁位置；`grep` 证明无 PTW/cache→core 组合直连。
2. 回归：arch-cache 全量、cfx5/cfx4、Tiny 等价；`run.sh`/`--inject` rc=0。
3. 可达 FAIL 两路，注入/还原 `cp`+md5。
4. 综合/资源记录；9 门控 + manifests rc=0。
5. 不提交 git；完成区 ≤30 行；不写运行期路径；无任务号进入代码。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-017`；补丁只 `make_patch`。
- 不改 ISA/ABI/sdd 语义；只改 Gewu Cache 结构。
- 与 `m22-testcases-007` 并行：不要改 `GewuFile.scala.patch`（007 有修复）；如需改需在完成区报告。
- 完成区不写运行期路径。

## 待裁定

- 命中拍数：已实测固定 **4 拍**（含接受拍；接受拍 `sIdle` → `sS1` 阵列/tag 读 → `sS2` 比较/响应寄存 → `sResp` 输出；接受拍到 `resp.valid` 为 3 拍）。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认组与 `run.sh --inject` 均 rc=0（static 39 / rtl 37 / equiv 4 / arch 9 / inject 9 / synth 4 / docs / 9 门控全 PASS）；`run_arch --cfx 5 --platforms chipyard` rc=0 = 3 PASS + 1 GAP（`arch-cache-004`，rc=77）；`--cfx 4 --platforms chipyard` rc=0 22/22 PASS；`arch-ptw-002` 签名保持；Tiny/TinyFPGA 生成物去源位置与改前基线逐字节等价。
**修改文件**：`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/{GewuCache,GewuCacheRefill,GewuCacheWriteback,GewuCacheMaint}.scala.patch`、`docs/core-gewu-machine-state.md`、`hdl/chipyard/changelog.md`；本任务书。未改 `GewuFile.scala.patch`、`series`、`sdd/spec`、`sdd/contracts`；未提交 git。
**验收结果**：① 结构：`core`/`ptw` 请求先入 `s1Req`（`addr/vaddr/write/wdata/wmask/requester`）与 `s1Valid`；`sS1` 只用 `s1Req` 的 VPO 索引阵列/tag 读；`s2Req`/`s2Valid` 在 `sS2` 做 PA tag 比较、命中/缺失/数据选择；`respValidR`/`respDataR`/`respErrorR`/`respPtwR` 寄存后回核/PTW，store hit 在 `sResp` 用寄存数据写阵列；`sS2` 锁存 `victimLine`/`wbBase` 后经 `sEvictStart`/`sFillStart` 启动引擎。`GewuCacheRefill`/`Writeback` 的 `start` 为 `Decoupled` + `reqValid`/`reqBase`|`reqBits` 请求寄存器、`done`/`error`/`line` 寄存；`GewuCacheMaint` 命令先入 `cmd`/`cmdPending` 再查表/扫描，`wbLine` 先锁存再经寄存 `Decoupled` 写回请求启动；TL A/D 由寄存状态仲裁，单读口/单写口/单填充与单 outstanding 不变。生成 RTL `GewuCache.sv` 的 `io_core_resp_valid` 只由 `respValidR` 驱动、`io_core_resp_bits_data` 只由 `respDataR` 驱动，无 `array.io.read`/`takeBits` 到响应的组合直连。② 可达 FAIL：静态注入 `takeBits` 驱动 s1 读 ⇒ static rc=1；行为注入 PA tag 改 VA ⇒ `arch-cache-001` rc=1；`invalidate` 改 `flush` ⇒ `arch-cache-001` rc=1；三路均 `cp`+md5 还原相等并回绿。③ 命中拍数实测：`arch-cache-002` 日志接受拍 25411 → hit 拍 25414（差 3，含接受拍 4 拍）。④ 综合/资源（Vivado 2025.1，`WumingVastFPGAConfig` 50 MHz synthesis-only，exit=0，1875 s）：LUT 151569 / FF 127174 / BRAM 257 / DSP 38；50 MHz 核组 WNS +5.225 ns（0 failing），全设计 WNS −0.829 ns / TNS −7.814 落在 200 MHz MIG/AXI 组（不设门限，place/route 与板上留 019）。⑤ 文档同步 `docs/core-gewu-machine-state.md` 的 2.7/2.8/6.3/11.3/11.4 与 PTW 预算拍数；9 门控（patch-tree 0 problem、source-state、changelog、index-blobs、dirs、no-residue、knowledge-refs、tasks、manifests-guard）与 `docs/check_gewu_rocket_structure.py` rc=0。
**新发现/坑**：① `GewuCacheArray` 读口 `en` 只拉 `sS1` 一拍，线 RAM 同步读输出在 `sS2` 仍需由 `s1Req` 保持组索引（`s1Req` 在整笔成交前不复用），否则 tag 组合读漂移；② maint 写回必须先锁存 `wbLine`/`wbLineBase` 再进启动态，否则读口 `arr.lines` 会随扫描索引变化；③ 生产者口用 `Decoupled`（非 `Output(Decoupled)`），否则 `ready` 方向反置导致 elaboration 失败；④ 综合 timing 需对 `synth.dcp` 单独跑 `report_timing_summary`，synthesis-only 流程只出 `util_synth.rpt`；⑤ 016 基线 50 MHz 核组 WNS +2.154 ns，本任务重整后 +5.225 ns（设计 WNS −0.829 ns 仍在 200 MHz MIG/AXI 组）。
**遗留问题**：place/route 50 MHz 实现、bit 生成与板上 cfx5 回归按里程碑拆分由 019 承接；本轮仅记录 synthesis-only 资源/时序。

## 审阅记录

### 第 1 轮 engineer 自审（自主逐行）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 `GewuCacheMaint` `sLineLook` 注释仍写读口在 accept 拍发出（现为 `cmdPending` 命令启动拍） | ✅已修 | 改为 command-start cycle，重导出补丁 | static/rtl/equiv/arch/inject 全绿、docs 对账 rc=0 |
| F2 `maint.io.wb.start` 用 `Output(Decoupled)` 使 `ready` 方向反置，elaboration 失败 | ✅已修 | 改为 `Decoupled`（生产者口），top 驱动 ready | Vast Verilog/Verilator 重建 rc=0 |
| F3 `check.py` 注入阶段日志只查顶层 `*.log`（行为注入日志在 `rtl-*/check.log`） | ✅已修 | 改为 `rglob("*.log")` | `run.sh --inject` 全 PHASE rc=0 |
| F4 read-only 实例 DCE 掉 `victimLine`，RTL 断言误判 | ✅已修 | read-only 实例只断言 `s1Req_requester`/`s2Req_addr`/`respValidR`/`respDataR` | rtl 组 37/37 PASS |
| F5 逐行核对：s1/s2 阶段隔离、victim 锁存先于写回、maint 命令先寄存再扫描、引擎 `Decoupled` 寄存与 `done` 单拍、响应只来自寄存 | ✅已验 | 无需改动 | `run.sh` 默认 + `--inject` rc=0；`arch-cache` 3 PASS+1 GAP、`cfx4` 22/22；Tiny 等价；三路注入先红后绿 |

**判决**：F1–F4 已修、F5 已验；默认与注入证据均 rc=0，状态置 `待验收`。

### 第 1 轮 reviewer 验收

**判决：Accepted**（HDL 档亲跑；下列 4 条非阻断 finding 交 architect 收尾时处置，不另开一轮）

**重跑记录（reviewer 亲跑，仓库根；证据文件一律指运行期证据目录）**
1. `运行期证据目录内的 run.sh` ⇒ `RC=0`：七段 PHASE 全 rc=0，计数 static 39 / rtl 37 / equiv 4 / arch 9 / inject 9 / synth 4 / docs，九门控（patch-tree、source-state、changelog、index-blobs、dirs、no-residue、knowledge-refs、tasks、manifests-guard）全 rc=0，`SUMMARY: PASS`。
2. 在主工作树执行同一脚本 ⇒ `refusing to run in the main worktree`、`RC=2`（仓库根判据生效，非恒真）。
3. `run.sh --inject` ⇒ `RC=0`：`s1-comb` static rc=1→还原 rc=0；`va-tag` 注入 check rc=1→还原 rc=0（md5 `94f9302c…`==`94f9302c…`）；`invalidate-flush` 注入 rc=1→还原 rc=0（md5 `340eae0b…`==`340eae0b…`）。失败日志为真红：`TLMonitor` 断言 + 仿真器 `-6`、多条缓存日志断言缺失，非构建失败。
4. reviewer 独立注入（第 4 路，与工程师三路不同）：`s1Req.requester := takePtw`→`false.B` ⇒ `run.sh` `RC=1`（`cache/accept-captures-s1req FAIL`、`check-patch-tree rc=2`、`check-source-state rc=2`）；`cp`+md5 还原相等后 `run.sh` `RC=0`、九门控 rc=0。
5. 抽样（reviewer 自选，未接受工程师指定）：`arch-cache-002` rc=0 PASS 且日志 `hit … cycle=25414` 与记录一致；`arch-cache-004` rc=77 GAP；`arch-ptw-002` rc=0 PASS、签名三槽 `1234605616436508552 / 1234605616436508552 / 14987979560442724321` 与记录一致。
6. 输入绑定：`check-patch-tree` chipyard 0 problem；`--source-state` `OK … clean=True content=OK`；BootROM 窗口 md5 `39754eee523725c3ce3ca3b03cf0b97f` 与 canonical 一致；`check_task_number_refs --root .` rc=0（0 hits）；`docs/check_gewu_rocket_structure.py` rc=0。
7. 综合日志核对：`util_synth.rpt` LUT 151569 / FF 127174 / BRAM 257 / DSP 38，`seconds.txt`=1875，`synth.EXIT`=0；`timing_synth.rpt` 设计 WNS −0.829 / TNS −7.814 / 20 failing / 387054 endpoints，`mmcm_clkout0`（50 MHz）WNS +5.225、0 failing，`clk_pll_i`（200 MHz）−0.829 —— 与完成区逐字一致。

**约束核验**
- 结构：生成 RTL `assign io_core_resp_valid = respValidR & ~respPtwR`、`io_core_resp_bits_data = … respDataR`、`io_ptw_resp_*` 同源；resp 行含 `array_io_read`/`takeBits` 计数 0；`memData` 为 `reg` 且只 `<=` 赋值（无同拍组合）；`s1Valid/s1Req/s2Valid/s2Req/respValidR/victimLine/cmdPending/doneValid/reqValid` 均为 `reg`；`s2Tag=tagOf(p, s2Req.addr)`（PA）、`s1Idx=indexOf(p, s1Req.vaddr)`（VPO）；单 outstanding（`maxOutstandingMiss==1` 且 `readPorts/writePorts==1`）。
- 语义：`GewuCacheMaint` op1=clean（写回后 `clearDirty` 保行）、op2=invalidate（直接 `dropLine`）、op3=flush（写回后 drop）、`done` 一拍脉冲（CACHE-24 同步完成）；命令先入 `cmd`/`cmdPending` 再扫描，`wbLine` 先锁存再经 `sLineWbStart`/`sScanWbStart` 启动；`start` 均为 `Decoupled`。
- 范围：`git status -uall` 7 个文件与完成区「修改文件」逐项一致；`GewuFile.scala.patch`、`series`、`sdd/`、`docs/core-gewu-structure-rocket.md` 未改；分支无提交（`git log master..HEAD` 空）；未改完成区、只读工作树（注入全部 `cp`+md5 还原并复验）。

**非阻断 finding**
- F-a `hit-latency.json` 的 `accept_cycle: 25411` 在全部日志中 grep 0 命中，系由 `hit_cycle 25414` 按状态机回推；`hit_cycle`/resp 已由 reviewer 重跑复现，4 拍由 RTL 状态链（accept→sS1→sS2→sResp）证明为真，该字段应标 derived。
- F-b 综合在已删除的临时源树中进行，`summary.json` 未记源 md5；Vivado 3 处行号引用与当前生成 RTL 完全一致，且 Maint 补丁在综合启动 20 min 后重导出（engineer 记为注释修订）——建议补记源 md5 绑定。
- F-c 任务书「CACHE-01…29」与契约实际（含 CACHE-30）差 1，沿用 008 措辞。
- F-d `master` 领先 1 提交（只改 `.tao/knowledge/milestones-m22.md`），与本任务 7 文件不相交；但 `git merge-base --is-ancestor master <本分支>` rc=1 ⇒ 合并前必须先 rebase。

**合并风险**：与 `m22-testcases-007` 唯一相交文件是 `hdl/chipyard/changelog.md`（两边都在 `## M23` 前插条目，rebase 会冲突）；与 008/009 无文件相交（其改动在 `tdd/arch/smon|umon`、`tdd/arch.yaml`、`tdd/unit/host` 等）。建议顺序：017 先合（016 已验证、改动集闭环）→ rebase 到 master → 007 rebase，changelog 冲突按日期保留两条（12-14 在前、12-15 在后）→ 008/009 完成时同样只在 `## M23` 前追加并逐个串行 rebase。

