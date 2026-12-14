# m22-chipyard-018: Gewu 其余模块与核接入边界收敛

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-017`（已验证：Cache 重整）
**可并行分片**：否（`dadao-gewu`/`dadao-wuming` 补丁集单写者）
**预估**：16–24 h
**档位**：大改（HDL，复核 ≤90 min）
**状态**：已验证
**派发条件**：`m22-chipyard-017` 已验证

## 背景

- 015 断点表第二条：`core/ip_reg[45]` → `core/gewu/trapNum_7_reg[*]/CE`，slack ≈ −1.90 ns。
- `GewuFile` 的异常帧/计数器副作用、`GewuPmem` DMA、`GewuTime`、外设端口及核侧 `WumingMemUnit`/LSU 边界尚未统一为 Rocket 风格的寄存/Decoupled 形态。

## 目标

1. `GewuFile`：`trapNum`/`syncNum`/`excp`/`escape` 等跨核副作用出口寄存/握手（断 `ip→trapNum CE` 及类似路径）；寄存器读语义不变。
2. `GewuPmem`/`GewuTime`/`GewuUart`/`GewuBlk`/`GewuLlc`：端口统一 `Decoupled`/`Valid` 边界并寄存输出；中断同步打拍；`GewuTime` tick 源保持参数化（时间源仍未定）。
3. 核侧 `WumingMemUnit`/LSU ↔ Gewu：`req`/`resp` 寄存边界，`memData` 来自寄存响应；不跨 Gewu 组合。
4. 语义不变：cfx 寄存器、pmem/time/中断语义按 `sdd/contracts`；回归 `run_arch --cfx 4/5/32/62/15`、`tdd/inst` 代表集、Tiny/TinyFPGA 等价、gem5/QEMU 不受影响。
5. 可达 FAIL ≥2 路：① 去掉 `trapNum` 出口寄存（或恢复 `ip` 直连 CE）⇒ 结构/路径断言红；② 越界不置 `PA_FAULT` 或 `DONE` 不置位 ⇒ 用例红；`cp`+md5 还原后绿。
6. 文档同步 `docs/core-gewu-machine-state.md` 对应章节；不改 sdd/spec/contracts。

## 验收（逐条贴真实 rc/输出）

1. 结构：各模块寄存/握手位置；`grep` 证明无上述跨界组合直连。
2. 回归：cfx4/5/32/62/15、inst 110/110、Tiny 等价；`run.sh`/`--inject` rc=0。
3. 可达 FAIL 两路，注入/还原 `cp`+md5。
4. 综合/资源记录；9 门控 + manifests rc=0。
5. 不提交 git；完成区 ≤30 行；不写运行期路径；无任务号进入代码。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-018`；补丁只 `make_patch`。
- 不改 ISA/ABI/sdd 语义；不改时间源裁定。
- 与 `m22-testcases-007` 并行：007 在 `GewuFile.scala.patch` 有 `dma_src/dst` 64 位修复（未合入）；你只改异常/计数/外设边界相关行，勿动 `dma_src`/`dma_dst` 字段，合并时由主会话三方归并。
- 完成区不写运行期路径。

## 待裁定

- `GewuFile` 出口采用纯寄存器还是 Decoupled 握手；默认按 015 规格。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认组与 `run.sh --inject` 均 rc=0（static 39 / rtl 33 / equiv 5 / arch 11 / inst 1 / inject 6 / synth 4 / docs / 9 门控全 PASS）；`run_arch` chipyard 单平台：`--cfx 4` 22/22、`--cfx 5` 3 PASS + 1 GAP（`arch-cache-004`, rc=77）、`--cfx 15` hmon/smon/umon 全 PASS、`--cfx 32` hmon/smon/umon 全 PASS、`--cfx 62` 2/2；Tiny 代表集 110/110；Tiny/TinyFPGA 生成核心 Verilog 逐字节相同；gem5/QEMU 无改动。
**修改文件**：`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/{GewuFile,GewuPeripherals,GewuPmem}.scala.patch`、`hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/{WumingCore,WumingMemUnit,WumingTile}.scala.patch`、`docs/core-gewu-machine-state.md`、`hdl/chipyard/changelog.md`；本任务书。未改 `sdd/spec`、`sdd/contracts`、`series`、`GewuFile` 的 `dma_src`/`dma_dst` 字段；未提交 git。
**验收结果**：① 结构：`GewuFile` 增加 `excpValidR`/`excpTargetSelR`/`excpTargetHaR`/`excpCauseR`/`excpCauseIpR`/`excpInfoR`、`escapeValidR`/`escapeHaR`/`escapeLegalLatR` 输入寄存器，`escapeCommit = escapeValidR && escapeLegalR`；异常帧、`trapNum`/`syncNum` CE 仅由 `excpValidR && commitEntryHa`/`excpCauseR` 驱动，`escapeNum`/模式恢复由 `escapeCommit` 驱动，异步进入在 `intrCommitR` 寄存拍提交；`redirectValidR/TargetR/CauseR/CauseIpR/InfoR/IsEscapeR` 寄存输出；`pmem` 命令由 `pmemCmdValidR`/`pmemCmdR` 经 `Decoupled` 输出。`GewuPmem` 的 `start` 为 `Flipped(Decoupled(GewuPmemRequest))` 并捕获 `srcR/dstR/sizeR`，`respValidR/respDataR/respErrR` 寄存 D 响应，TL A 只由寄存状态驱动，`busy/done/error` 寄存输出。`WumingMemUnit` 的 `req` 在 `sIdle` 全额寄存，`resp`/`exc` 来自 `respValidR/respDataR/respErrorR/excValidR/excCauseR/excInfoR`；`WumingCore` 新增 `sRedir` 等待 `gewu.io.redirect.valid` 并跳 `redirect.target`，`memData` 只从寄存响应 `dataRespBeat` 捕获。`GewuLlcIO.maint` 为 `Flipped(Decoupled(GewuLlcMaintReq))` + 寄存 `done`；`GewuUartIO`/`GewuBlkIO` 维持端口定义并补目标形态，`GewuTime` 保持 tick 源参数化并由计数寄存器输出。运行期结构 grep 记录见运行期证据目录。② 可达 FAIL：A `trapNum` CE 改回核输入直连 ⇒ static rc=1、`cp`+md5 `46226aa4…` 还原后 rc=0；B 越界不置 `PA_FAULT` ⇒ `arch-pmem-001` rc=1（RTL 因非法 BootROM 写退出 `-6`）、`cp`+md5 还原后 rc=0；两路还原 md5 相等。③ 综合/资源（Vivado 2025.1，`WumingVastFPGAConfig` 50 MHz synthesis-only，`stop_stage=1`，exit=0，1795 s）：LUT 146544 / FF 127579 / BRAM 257 / DSP 38；50 MHz 核组 `mmcm_clkout0` WNS +5.028 ns（0 failing），全设计 WNS −0.829 ns / TNS −7.814 落在 200 MHz `clk_pll_i` 组（不设门限，place/route 与板上留 019）。④ 文档同步 `docs/core-gewu-machine-state.md` 的 1.3/2.1/2.2/2.9–2.12/6/8/11.3/11.4；9 门控（patch-tree chipyard 0 problem、source-state `HEAD=60f31dc29ab8` clean/content OK、component-changelog、index-blobs、dirs、no-residue、knowledge-refs、tasks、manifests-guard）与 `docs/check_gewu_rocket_structure.py` rc=0。
**新发现/坑**：① `WumingMemUnit` 的 `io.exc` 在 Vast 生成 RTL 中被 FIRRTL DCE（`WumingCore` 原未消费），源级 `excValidR/...` 寄存边界仍保留，行为不变；② 异常/`escape` 入口改为寄存提交后，核必须用 `sRedir` 等 `redirect.valid`，多 2 拍不影响架构签名（arch/Tiny 110 全绿）；③ `GewuPmem` 命令寄存器后 `dma_status.BUSY` 需把 `pmemCmdValidR` 并入 busy 读回与 cg15 写冻结，否则 START 后一拍窗口会漏写；④ 注释修订不改变生成的 VastFPGA netlist 字节（366 个共同文件 md5 全同），综合输入与最终补丁树绑定。
**遗留问题**：place/route 50 MHz 实现、bit 生成与板上 cfx5/cfx32/cfx4/cfx62/cfx15 回归按里程碑拆分由 019 承接；本轮仅记录 synthesis-only 资源/时序；`GewuFile.scala.patch` 与并行 `dma_src`/`dma_dst` 修复的文件级归并交主会话。

## 审阅记录

### 第 1 轮 engineer 自审（自主逐行）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 `enterHmon`/`sExec` 旧注释仍写 `entryVector` 直跳、`GewuFileIO` 注释未提寄存 redirect | ✅已修 | 更新注释为 `sRedir` 消费寄存 `redirect.valid/target`；重导出补丁（netlist 366 文件 md5 全同） | `run.sh` 默认/`--inject` rc=0；docs/九门控 rc=0 |
| F2 `WumingMemUnit` 的 `excValidR` 在 Vast 生成 RTL 中被 DCE | ❌不修 | `WumingCore` 原即未连接 `io.exc`；源级寄存边界保留，不新增端口/消费路径 | static 检查通过；arch/Tiny 110 与注入还原全绿 |
| F3 证据静态检查按首个 `for (e <- cfxEntries)` 取块误命中写循环 | ✅已修 | 改为取含 `trapNum` 的计数器块；新增 RTL/源级注册事件断言 | `check.py --group static` 39/39、rtl 33/33 PASS |
| F4 `run.sh` 在 `build_env` 后默认 `python3` 落到无 `tomllib` 的环境 Python | ✅已修 | 默认 `PYTHON=/usr/bin/python3` | `run.sh --inject` rc=0，B 路真实 `arch-pmem-001` rc=1→还原 0 |
| F5 逐行核对输入寄存/寄存提交、Decoupled 端口、响应寄存与 `memData` 捕获同源 | ✅已验 | 无需改动 | `run.sh` 默认 7 段全 PASS；`run.sh --inject` 两路先红后绿 |

**判决**：F1/F3/F4 已修、F2 有据不改、F5 已验；默认与注入证据均 rc=0，状态置 `待验收`。

### 第 1 轮 reviewer 验收

**重跑记录（全部本人在仓库根执行，2026-12-15 02:45–03:24）**

1. 运行期证据目录内 `run.sh`：**rc=0**；static 39 / rtl 33 / equiv 5 / arch 11 / inst 1 / inject 6 / synth 4 全 PASS，docs PASS，9 门控逐条 rc=0。
2. 运行期证据目录内 `run.sh --inject`：**rc=0**（脚本末尾 `INJECT_RC=0`）；A 路 `trapNum` CE 改回核事件直连 ⇒ static **rc=1**、`cp`+`md5sum` 还原后 rc=0；B 路去掉 `paTargetBad` ⇒ `arch-pmem-001` **rc=1**（`stream truncated: got 0 slots, expected 48`）、还原后 rc=0，两路还原 md5 与注入前逐字节相等。
3. `run.sh` 在主工作树执行 ⇒ `refusing to run in the main worktree`，**rc=2**（仓库根守卫生效）。
4. `python3 tdd/arch/run_arch.py --cfx 62,15,32,4,5 --platforms chipyard --cache-model on --mode hmon`（`--chipyard-sim` 与证据记录同一二进制）：30 例 = 27 PASS + 1 GAP（`arch-cache-004` rc=77）+ 2 FAIL；该 2 FAIL 是我把 `run.sh --inject` 与仿真并发导致（run.log 原文「仿真器二进制 md5 前后不一致」），属我的并发干扰而非交付缺陷。有据重试 1 次：单独 `--cfx 4` ⇒ **rc=0、22/22**；`--mode smon`（cfx15/32）**rc=0、2/2**；`--mode umon` **rc=0、5/5**。
5. Tiny 抽样（**我自选** `escape_ciii_cfx`/`trap_ciii_cfx`/`cfx2rc_crrr_cfx`/`undi_reserved`/`fence_ciii_cfx`，私有 Tiny 仿真器 md5 与记录一致）：**5/5 PASS、rc=0**；全量 110/110 采信记录日志，交 longrace。
6. **独立注入两路**（超出「另做一路」）：① 源级 `memData := dataRespBeat` → `:= memUnit.io.resp.bits.data` ⇒ static **rc=1**（唯一 FAIL = `core/memdata-from-registered-response`），`cp` 还原 md5 相等 ⇒ rc=0；② 生成 RTL `assign io_redirect_valid = redirectValidR` → `= io_excp_valid` ⇒ rtl **rc=1**（唯一 FAIL = `rtl/gewu-file/redirect-from-registers`），还原 md5 相等 ⇒ rc=0。
7. `python3 docs/check_gewu_rocket_structure.py` **rc=0**；`make -s check-patch-tree` **rc=0**（chipyard 段 0 problem、547 patches OK）；`make -s check-source-state` **rc=0**（chipyard `HEAD=60f31dc29ab8 clean content OK`）；`check_task_number_refs.py --root .` **0 hits、rc=0**。
8. 行为抽样（我自跑，非采信）：`tdd/arch/pmem/check_pmem_rtl.py --only arch-pmem-001 --mode hmon` ⇒ **rc=0（48 槽 PASS）**。
9. 综合（从原始 Vivado 报告独立读数）：util 报表 LUT 146544 / FF 127579 / BRAM 257 / DSP 38；时序报表 `mmcm_clkout0`（50 MHz）WNS **+5.028、0 failing**，`clk_pll_i`（200 MHz）WNS −0.829 / TNS −7.814 / 20 failing；`synth.EXIT=0`、1795 s —— 与完成区一致，**未设 WNS 门限**。
10. 输入绑定：本任务改动的 4 个 `.sv` 在 Vast（由当前源重建）与 VastFPGA（综合输入）两配置 md5 逐个相同；Tiny/TinyFPGA 同名核心文件 md5 相同（equiv 5 项）；仿真器、BootROM 与记录一致；源树 md5 注入前后相等（已核）。

**约束核验**：未提交（`git log master..HEAD` 空）；改动集 9 文件与完成区「修改文件」逐项一致，验收前后 `git status` 快照 **IDENTICAL**；未改 `sdd/spec`、`sdd/contracts`、`series`、gem5/QEMU；`dmaSrc`/`dmaDst` 字段在本任务 diff 中零改动；完成区 9 行 ≤30；无任务号、无运行期路径进入代码与任务书（两门控 rc=0）。**结构**：`excp`/`escape` 输入寄存，异常帧与 `trapNum`/`syncNum`/`escapeNum`/`asyncNum` 由寄存事件驱动，`redirect*` 寄存输出，`ip→trapNum CE` 组合直连已断（生成 RTL 的 `trapNum_7` 增量行 0 处含 `io_excp`，源级无 `io.ip`）；`GewuPmem` `Decoupled` start + D 响应寄存；`WumingMemUnit` req/resp 寄存、`WumingCore` `sRedir` 等寄存 redirect、`memData` 只取 `dataRespBeat`；`GewuLlcIO.maint` 改 `Flipped(Decoupled)`、`GewuTime` tick 仍参数化。**语义**：计数/帧/异步在寄存拍提交且同拍优先级不变，`dma_status.BUSY` 已把 `pmemCmdValidR` 并入（满足 `BUSY=1` 冻结 cg15 的契约），`PA_FAULT` 判定未动，`entryWindow` 增列 `escape.valid`，`sRedir` 只加等待拍（arch/Tiny/我抽样全绿）。

**判决：Accepted**（2 条非阻断 finding，见下）

**非阻断 finding**：F-a 综合输入是执行机上 02:05 生成的网表，早于 02:21 的最后一处源改（`WumingCore`/`GewuFile` 注释修订），完成区「366 个共同文件 md5 全同」没有留下可复核产物，我只能验到「当前 FPGA 生成物 ≡ 当前源重建的 Vast 生成物」⇒ 请 019 或合并后用最终补丁树重出一次综合记录。F-b 证据脚本 `check.py` 的 `gewu-file/dma-src-dst-untouched` 写死 `gp.paBits.W`，007 的 64 位 `dma_src/dst` 一合入即转红，合并时须同步改该断言。

**合并风险与顺序**：007 与本任务同改 `GewuFile.scala.patch`、`hdl/chipyard/changelog.md`（007 只动 `dmaSrc`/`dmaDst` 宽度+注释与 pmem 测试），三方归并须**两边都留**——018 的寄存/`Decoupled` 改动 + 007 的 64 位修复；建议**先合 018 再合 007**（007 改动局部、易重放），合完改 F-b 断言并重跑证据脚本。008/009 只动 `tdd/arch/**`、`tdd/unit/host/board_cfx_run.py` 与各自任务书，与 018 **无同文件冲突**；008/009 彼此同改 `board_cfx_run.py`（须串行），且它们新增的 cfx2/cfx0 用例不在本轮回归内，合入后需补跑。
