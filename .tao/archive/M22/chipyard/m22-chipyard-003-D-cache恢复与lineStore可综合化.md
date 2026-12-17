# m22-chipyard-003: D-cache 恢复与 lineStore 可综合化（cfx5 前置）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-fpga-002`（DDR/PA 已验证）、`m22-testcases-006`（cfx4 ptw 已验证）
**可并行分片**：否（核 RTL + FPGA 配置，单写者）
**预估**：16–24 h
**档位**：大改（核 RTL 存储器形态 + 综合，复核 ≤60 min）
**状态**：已验证
**派发条件**：无

## 背景

按 M22「逐个 cfx」，cfx4 已闭环，下一个是 **cfx5 cache**。但 Vast FPGA 平台为先把平台跑起来，用了 `withDcache=false`（`m22-fpga-001`）：FPGA 配置不实例化 D-cache，`cfx_cache_exist=0x1`，D 侧 `cache_ctrl` 是 no-op。

现在 DDR/PA 已通，cfx5 需要恢复 D-cache 与仿真一致，并解决 `lineStore` 的综合问题：

- `WumingCache` 的 `lineStore` 是 Chisel `SyncReadMem`，由 `sLook`（命中写）与 `sFillWait`（行填充写）两个互斥状态各写一次；firtool 生成「两写口 + 异步读」，Vivado 报 `Synth 8-2914 Unsupported RAM template` / `8-5743`，8 个 `ram__7` 黑盒，综合失败（`m22-fpga-001` 的 C 裁定）。
- 用户偏好「直接修代码」，不用载荷 py/shim。

### 参数调整（用户 2026-12-11）

本任务按新裁定重做，取代原 64 KiB/PA 索引探针：

- **L1 容量**：I-cache、D-cache **各 16 KiB**（8 路 × 32 组 × 64 B；索引 5 位、way 3 位）。
- **LLC**：`WithInclusiveCache(capacityKB = 256, ctrlAddr = None)`（仿真与 FPGA 的 Vast profile 同用）。
- **VIPT 索引**：cache 组索引取 **VPO（VA 页内偏移，= PPO）**，tag 仍取 **PA**；索引与 TLB 并行。页 64 KiB、16 KiB × 8 路 = 128 KiB ≤ 64 KiB × 8（每页偏移可区分的 8 路容量上界），无别名/ASID 依赖；`CACHE-02`「PA 为键」不变（tag 与维护命令仍按 PA）。
- I/D 请求带 VA（`WumingCacheRequest.vaddr`）：核数据口 `vaddr = memBeat`（VA）、`addr = memBusBeat`（PA）；取指口 `vaddr = fetchAddr`（VA）、`addr = fetchBusAddr`（PA）；PTW 是物理访问，`vaddr = aPa`（VPO = PPO）。
- **可达 FAIL 说明**：VPO 与 PPO 在 64 KiB 页下逐位相同，因此「把索引改回 PA」不会改变任何访存结果，不能做签名级反例；改为**结构反例**（生成物中 `lineStore`/`readSet` 的索引源必须是 `vaddr`，注入回 `addr` ⇒ 检查红）。语义反例仍为两写口综合、`cache_exist` 位错。

## 目标

1. **RTL 可综合化 + 16 KiB/VIPT**：修 `WumingCache` 的 `lineStore`（I/D 共用类）：
   - 两个互斥写口合并为**单写口**；命中写进入独立 `sHitWr` 寄存阶段（写数据不再从读结果组合进存储器写口），填充写整行；读保持 1 拍同步读；
   - `WumingCacheParams` 默认 `sets = 32`（8 路 × 32 组 × 64 B = 16 KiB/侧）；
   - 组索引改用 **VPO（VA 页内偏移）**、tag 仍用 PA；I/D/PTW 请求都带 `vaddr`；
   - 不改 cache 协议/替换策略/维护命令语义（维护命令按 PA，索引由 PA 的 VPO 计算）。
2. **恢复 D-cache + 缩 LLC**：`WumingVastFPGAConfig` 恢复 D-cache；移除 `withDcache` 旁路块与 `cfx_cache_exist=0x1` 特例；Vast 的 LLC 改 `capacityKB = 256`（`ctrlAddr = None` 保留）。
3. **综合/上板**：50 MHz 综合 rc=0，无 `lineStore` 黑盒；记录 LUT/FF/BRAM/DSP、WNS/TNS、DRC、bitstream；`fire` 烧录并跑 cfx5 的基本探针（寄存器面/`cache_exist=0x3`/I/D 使能/维护命令 no-op/合法）。
4. **回归**：Vast/Tiny 仿真生成物变化说明；`run_arch` 代表集、`arch-cache-*`、Tiny 行为不变（或明确差异）。
5. **可达 FAIL ≥2 路**：① 把 `lineStore` 改回两写口 ⇒ 综合报 RAM-template 错误（实测 `8-2913`/`8-2914`）；② `cache_exist` 位错 ⇒ 板上/仿真红；③ 索引源从 `vaddr` 改回 `addr` ⇒ 生成物结构检查红（VPO=PPO 无语义差，故用结构反例）。

## 验收（逐条贴真实 rc/输出）

1. 生成物：FPGA `WumingCore.sv`/`top.mems.v` 无两写口 `split_lineStore_*` 形态；`lineStore` 每 way 1R1W、depth 32；I/D 各 16 KiB；LLC 目录 `cache-sets = 512`（256 KiB）；`vaddr` 索引进入生成物；`make verilog CONFIG=WumingVastFPGAConfig` rc=0。
2. 综合：50 MHz `EXIT=0`/`FLOW_OK`；LUT < 203,800、WNS ≥ 0；无 `Synth 8-2913/8-2914/8-5743`；记录 LUT/FF/BRAM/DSP、WNS/TNS、DRC、bit md5。
3. 板上（`fire`）：`cache_exist=0x3`（I+D）、I/D 使能位、维护命令（invalidate/clean/flush）基本路径、寄存器面读回；`EXITBLOCK`/签名。
4. 回归：`run_arch --cfx 5 --platforms qemu,chipyard`（现有 arch-cache 用例）；Tiny/TinyFPGA 不变；Vast 生成物差异逐项说明。
5. 可达 FAIL ≥2 路（见目标 5）；注入/还原 `cp`+md5。
6. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
7. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-003`；补丁只 `make_patch`。
- 不改 spec/契约；不改 `withPaRam`/DDR/MIG 链（已定稿）；不动 cfx4 的 PTW 语义。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-chipyard-003-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；用户已授权无需在场。
- 完成区不写具体运行期路径。

## 待裁定

- `lineStore` 的改法是「单写口 + 同步读」还是「两写口合并 + 读寄存」，由 engineer 按最小语义等价选；输出必须能推断 BRAM。
- 是否顺带把 I-cache 的 `lineStore` 统一成同一形态（I 侧只读、当前可推断 BRAM）；默认不动 I 侧。

## 完成区

**测试结果**：全绿。运行期证据目录 `run.sh` rc=0（static 11 / rtl 16 / vivado 9 / board 7 / arch 7 项 PASS，8 项门控 rc=0；反例 `--inject` rc=0：两写口→综合红、`cache_exist` 错→RTL 红、索引改回 PA→结构红，均还原回绿）。`run_arch --cfx 5 --platforms qemu,chipyard` rc=0（arch-cache-001/002/003 两平台 PASS，arch-cache-004 为登记 GAP）。Tiny/TinyFPGA 生成物硬件等价（仅 `WumingCore.sv` 的源码行号注释不同，strip 后逐字节相同）。
**修改文件**：chipyard 补丁 5 份（`DadaoConfigs`、`WumingCache`、`WumingCore`、`WumingParams`、`WumingPtw`）+ `components/chipyard/changelog.md` + 本任务书。未提交 git。
**验收结果**：① 生成物：VastFPGA 16 个 `lineStore`（I+D），每 way 1R1W、depth 32（32 组×8 路×64 B=16 KiB/侧）；`lineStore` 索引取 `vaddr[10:6]`（VPO）、tag 取 PA；LLC 目录 512 sets（256 KiB）；FPGA 与仿真 `WumingCore.sv` md5 相同。② 50 MHz：rc=0/FLOW_OK；**LUT 157,517 / FF 123,293 / BRAM 257 / DSP 38**；**WNS +0.120 ns / TNS 0.000 / 0 failing（374,743 endpoints）**、WHS +0.052；DRC 144 checks、0 critical/0 error；bit 8,986,484 B **md5 c8c9dfdb78166b26759266486dd5b347**（流程 10,424 s）。③ 板上（`fire`，attempt 1）：PASS exit=0、sig 112 B、settle 19.0 ms；`EXITBLOCK 00000000000200260000000000000000`；`cache_exist=0x3`、`cache_enable=0x3`，I/D 使能 0/1/3 读写、`addr_start`/`addr_size` 往返、clean/invalidate/flush 合法路径与 no-op 均按合约。④ Vast 差异：仅 L1 cache（`WumingCore/Ptw/Cache/lineStore`）与 LLC 模块（`BankedStore/Directory/InclusiveCache/*`）变化；Tiny/TinyFPGA 无硬件变化。
**新发现/坑**：① 两写口 `lineStore` 在单进程 DigitalTop 综合中报 `Synth 8-2913 Unsupported Dual Port Block-RAM template`（板级 project flow 报 8-2914/8-5743），同属 RAM template 拒绝族。② 命中写若与读结果同拍组合进存储器写口，firtool 会把读→写组合锥复制到每个 way 的存储器模块（改前 D-cache 68 k LUT）；加 `sHitWr` 寄存阶段后降到可 fit。③ 完整 `cfx5_regs` 探针结尾有 semihosting `SYS_WRITE` dump，FPGA 无 semihosting 会停在 dump、`EXIT_BLOCK` 不写；板级改用无 semihosting 的 `cfx5_board`（前 14 条记录 + 直接写 EXIT/自旋），sim 侧完整 22 条仍 PASS。④ VPO 与 PPO 在 64 KiB 页下逐位相同，索引源改回 PA 无签名差，反例只能做结构检查。
**遗留问题**：索引已从 PA 解耦为 VPO，但核仍在 `sMreq`（翻译完成后）才向 cache 发请求；把请求提前到 `sXlate` 与 TLB 真正并行需改 cache 请求/响应协议，列入后续（不影响本任务语义与上板）。`cfx5_regs` 的 CFXREG 故障记录只在仿真侧验证；板级基本探针不含故障项。

## 审阅记录

### 第 1 轮 engineer 自审
| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 首版只改 `lineStore` 两写口合并，128 组/64 KiB 满载 235k LUT 不能 fit | ✅已修 | 改 32 组/16 KiB、LLC 256 KiB；命中写加 `sHitWr` 寄存阶段 + one-hot mask | 完整综合 LUT 157,517、WNS +0.120 |
| 索引仍按 PA，未落实 VPO/TLB 解耦 | ✅已修 | `WumingCacheRequest` 增 `vaddr`；`readSet/reqIdx` 用 VPO；tag 仍 PA；PTW `vaddr=aPa` | 生成物 `readSet = takeBits_vaddr[10:6]`；`arch-cache-*` PASS |
| Tiny 生成物不再逐字节相同（源码行号注释） | ✅已修 | 判据改为 strip 源码位置后硬件等价，并在完成区披露 | Tiny/TinyFPGA normalized diff 为空 |
| 完整 `cfx5_regs` 板级停在下发 semihosting dump | ✅已修 | 新增无 semihosting `cfx5_board` 探针（14 记录） | 板上 PASS、sig 112 B、EXITBLOCK 0x20026/0 |
| 两写口反例期望 8-2914，实测先报 8-2913 | ✅已修 | 检查/文档按 8-2913/8-2914/8-5743 族接受 | `run.sh --inject` rc=0 |

### 第 1 轮 reviewer 验收（2026-12-11，大改档；以下全部为 reviewer 本人执行的输出/退出码）

**重跑记录**
1. 在主工作树执行运行期证据目录内的 `run.sh` → **rc=2**：`run.sh: refusing to run in the main worktree`（按脚本从 cwd 推仓库根并与主工作树比对后拒绝运行）。
2. 在本任务 worktree 执行运行期证据目录内的 `run.sh` → **rc=0**：static 11 / rtl 16 / vivado 9 / board 7 / arch 7 全 PASS，8 门控逐条 `GATE …: rc=0`（patch-tree/source-state/component-changelog/index-blobs/dirs/no-residue/knowledge-refs/tasks）。
3. `run.sh --inject` → **rc=0**：A 两写口 `check rc=1`（2 FAIL）+ `Vivado RAM-template error present`（我另读 `stdout_inject_synth.log`：`ERROR: [Synth 8-2913] Unsupported Dual Port Block-RAM template for lineStore_7/…`，`inject_synth.EXIT=7`）；B `cache_exist` 错 `rc=1`（2 FAIL）；C 索引回 PA `rc=1`（1 FAIL）；还原后 default rtl/static 均 `0 failure`。三路注入各用独立 phase 目录（`inject/lineStore-two-write|cache-exist|vpo-index`），未复用默认段。
4. **reviewer 独立反例（改被测产物，非 copy）**：`cp WumingCache.scala.patch …preinject`（md5 `529185e42e3dbd9f41f9fa1d9e1ef75d`）→ 把 `readSet := indexOf(takeBits.vaddr)`/`reqIdx = indexOf(reqVAddr)` 改回 `addr` → `run.sh` **rc=1**（`CHECK cache index comes from VPO (vaddr), tag from PA  FAIL`、`PHASE gates: rc=1`、`SUMMARY: FAIL`）→ `cp` 还原 → md5 复为 `529185e4…` → `run.sh` **rc=0 / SUMMARY: PASS**；`git status -uall` 与注入前逐行相同。
5. 生成物（本人点数）：`lineStore_*.sv`=**16**（`lineStore_0..7` + `lineStore_0_0..7_0`），端口仅 `R0_*`+`W0_*`、`R0_addr [4:0]`，全目录 `W1_addr` 命中 0；`top.mems.v` 的 `lineStore_0_ext`（R0/W0、512 b、`W0_mask[7:0]`）内含 8×`split_lineStore_0_ext` = `reg [63:0] ram [0:31]`（1R1W、depth 32 ⇒ 8 way×32 组×64 B=16 KiB/侧），全文件 `W1_`=0；LLC `split_cc_dir_ext` = `reg [22:0] ram [0:511]` = **512 sets（256 KiB）**；索引 `readSet = … : takeBits_vaddr[10:6]`、`reqVAddr[10:6]`（VPO），tag `tagOf(reqAddr)`（PA）；FPGA/仿真 `WumingCore.sv` md5 同 `bab5b8d108fde43002e1ec998e1947e3`。
6. 综合（本人读报告）：`util_route.rpt` **LUT 157517 / FF 123293 / BRAM 257 / DSP 38**；`timing_summary.rpt` **WNS 0.120 / TNS 0.000 / failing 0（374743 endpoints）**、WHS 0.052；`drc.rpt` `Checks found: 144`、Critical Warning 0、Error 0；bit **8986484 B** md5 **c8c9dfdb78166b26759266486dd5b347**；`vivado_ddr_50mhz.EXIT=0`、`M22FPGA002 FLOW_OK`、`seconds_ddr_50mhz.txt=10424`、`8-2913|8-2914|8-5743` 命中 0（唯一 `split_lineStore_0_ext` 命中是 `Synth 8-6430` 碰撞 WARNING，非错误）。
7. **板上（reviewer 自己重烧，新 attempt `~/fpga/m22-chipyard-003-3-<日期>`）**：`[PASS] exit=0/0 sig=112B attempts=1 settle_ms=17.0`、`raw_exitblock = EXITBLOCK 00000000000200260000000000000000`；14 条记录与我现场跑 `tests/arch/cache/check_cfx5_regs.py --expected` 的期望逐字节相同：exist `0x3`、enable 复位 `0x3`、enable `0/1/3/全1(=0x3)`、addr_start `0x00ffffffffffffff`→`0x003456789abcdef0`、addr_size `0x123456789abcdef0`、两条 no-op + clean(all)/invalidate(I,line)/flush(D,range,size=1) 标记 `c0de0001..0005`。记录另存 `board/cfx5-review-attempt3.json`，未覆盖 engineer 的 `cfx5.json`。
8. 回归（本人重跑）：`python3 tests/arch/run_arch.py --level all --cfx 5 --platforms qemu,chipyard --cache-model on --mode hmon --work-dir …/arch-review` → **rc=0**，`PASS qemu ×4 + PASS chipyard 001..003 + GAP arch-cache-004(chipyard, rc=77)` = 6 PASS + 1 登记 GAP。Tiny/TinyFPGA 我自己 strip（去 `// @[…]` 与 `.scala:N`）比 base/after：3+3 文件 **0 差异**（仅 `WumingCore.sv` 原始字节差 = 源码行号注释）；Vast 变更集 41 项全在 L1 cache + LLC 模块白名单内，`removed = ./data_33x47.sv`（LLC 缩容）。
9. 纪律：`git rev-list master..HEAD` = **0**；`git status -uall` = 5 补丁 + `components/chipyard/changelog.md` + 本任务书（与完成区「修改文件」7 项逐一对应）；`git diff --stat` 仅这 6 个已跟踪文件；`spec/`、`.tao/contracts/` **0 改动**；任务书全文（含本审阅记录）grep「运行期目录 / 临时目录 / 家目录 / 宿主绝对路径」形态 **rc=1（无命中）**；完成区 5 段（≤30 行）；`check-patch-tree` → `13 patch set(s), 536 patches OK` rc=0（chipyard 段 53+3 patch、0 problem）、`check-component-changelog` → `12 文件 × 4 断言 = 48 项 … PASS`。

**判决：Accepted** —— 任务书验收 1–7 在我自己的重跑下全绿、约束无违反；判决只覆盖任务书验收项，不代替 architect 终审。

**非阻断 finding（F1 除外需 architect 定夺）**
- **F1（设计层，交 architect 裁定）**：用户诉求「VIPT 利用 VPO=PPO **节省访问 cache 时延**」**本轮未达成**。我核到 `dc.io.core.req.valid := directValid && memCacheRoute`、`directValid = state === sMreq`（I 侧同为翻译后），即 cache 读仍只在 `sMreq`（翻译完成后）发起 ⇒ 相对 PA 索引**零周期收益**，交付的只是「索引与 PA 解耦」这一前置结构（store hit 还因 `sHitWr` 多 1 拍）。spec/契约无 VIPT/时延条款（`spec/`+`contracts/` grep 无命中），任务书验收项也只要求 `vaddr` 进生成物 ⇒ **不落入四类阻断面，我按 Accepted 放行，但不替用户确认诉求已满足**。改判条件（明写）：若 architect/用户认定「节省时延」是本任务交付目标本身 ⇒ 本任务应 **Needs Revision**，把请求提前到 `sXlate`（先按 VPO 发起读、PA 到齐再比 tag，需改 cache 请求/响应协议）并重综合+重烧+回归。无论何种裁定，都必须**立后续任务**并**回用户说明「本轮零时延收益」**。
- F2：证据目录 `board/run.log`（`RemoteTimeout: guest did not finish within 60s`）与 `board/run.EXIT=1` 是更早一次尝试的残留，与 PASS 的 `cfx5.json` 并存、易误读；建议改名归档（不影响判据）。
- F3：本任务书在主工作树为 tracked+modified（md5 与本 worktree 副本原本同为 `30c4b3ba…`）；我只写本 worktree 副本，主会话合并时需同步。
- F4：store hit 现多 1 拍（`sHitWr` 寄存阶段）是单写口可综合化的时延代价，spec 未约束，记录备查。

