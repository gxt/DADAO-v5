# m22-chipyard-016: GewuPtw 重整（Rocket 形态寄存/MCP 边界）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-015`（已验证：规格）
**可并行分片**：否（`dadao-gewu` 补丁集单写者）
**预估**：16–24 h
**档位**：大改（HDL，复核 ≤90 min）
**状态**：已验证
**派发条件**：`m22-chipyard-015` 已验证

## 背景

- 015 的断点表指出：`GewuWalker` 组合输出直喂 `GewuTlbAd`/`GewuCache`，PTE 读/A-D 请求与 cache 地址/ tag 组合同拍；`ptbr→walker→ad→cache→core memData` 为 21.6 ns 最差路径。
- Rocket `PTW.scala` 的 walker 每步经 Decoupled `mem` 口发 PTE 读、等响应；A/D 更新是独立请求；L2TLB/PTE cache 命中在寄存级判断。

## 目标

1. 按 015 规格重整 `GewuWalker`/`GewuTlbAd`/`GewuTlbCmd`/`GewuTlb`/`GewuPtw` 的模块边界：walker 的 `mem.req`、A-D 的 `mem.req`、cache 回包到 walker/A-D 均有寄存/Queue；`ptbr` 到 cache/核不再有组合通路。
2. TLB 查表输出在核的寄存边界给核；PTE 缓存按 015 形态（2×8 PLRU、只叶子、命中不读内存）保留。
3. 语义不变：`sdd/contracts/contract-tlb.md` TLB-01…37（clean/invalid/flush、回写失败保留+遇错即停、同步完成）；`arch-ptw` 22/22、cfx4 不回归。
4. 可达 FAIL ≥2 路：① 去掉 walker 出口寄存（恢复组合直连）⇒ 结构/路径断言红或时序报告重现跨界路径；② `flush`→`invalid` ⇒ 用例红；`cp`+md5 还原后绿。
5. 记录资源、综合时序（不设 WNS 门限，供 019 参考）。
6. 文档同步 `docs/core-gewu-machine-state.md` 的 PTW 部分；不改 sdd/spec/contracts。

## 验收（逐条贴真实 rc/输出）

1. 结构：寄存器/Queue 位置、端口、状态；`grep` 证明无 `ptbr→walker→cache` 组合直连。
2. 回归：`run_arch --cfx 4` 22/22、cfx5 不回退、Tiny/TinyFPGA 等价；`run.sh`/`--inject` rc=0。
3. 可达 FAIL 两路，注入/还原 `cp`+md5。
4. 综合/资源记录；9 门控 + manifests rc=0。
5. 不提交 git；完成区 ≤30 行；不写运行期路径；无任务号进入代码。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-016`；补丁只 `make_patch`。
- 不改 ISA/ABI/sdd 语义；只改 Gewu PTW 结构。
- 与 `m22-testcases-007` 并行：不要改 `GewuFile.scala.patch`（007 有 `dma_src/dst` 64 位修复），如确需改则先在完成区报告；补丁只 `make_patch`。
- 完成区不写运行期路径。

## 待裁定

- 015 规格中的 Cache 流水形态；若 016 先做，PTW 侧只加边界寄存、不假设 Cache 形态。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认组与 `run.sh --inject` 均 rc=0（static 51 / rtl 42 / equiv 4 / arch / synth / 9 门控全 PASS）；`run_arch --cfx 4 --platforms chipyard` 22/22 PASS、`--cfx 5 --platforms chipyard` 3 PASS + 1 GAP（`arch-cache-004`）rc=0；Tiny/TinyFPGA 生成物去源位置与改前基线逐字节等价；三路注入（去 walker 出口寄存、PTE 命中分支读内存、`flush`→`invalid`）均先红后 `cp`+md5 还原回绿。
**修改文件**：`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/{GewuWalker,GewuTlb,GewuTlbCmd,GewuPtw}.scala.patch`、`hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingMemUnit.scala.patch`、`docs/core-gewu-machine-state.md`、`hdl/chipyard/changelog.md`；本任务书。未改 `GewuFile.scala.patch` 与 `series`，未改 `sdd/spec`/`sdd/contracts`；未提交 git。
**验收结果**：① 结构：`GewuWalker` 加 `walkCtx` 捕获（`ptbr/asid/runMode/va/isFetch/isWrite`）、L1/L2 地址先入 `addrReg`、PTE 缓存 2×8 PLRU 只叶子且命中/数据寄存（`pteHitReg`/`pteDataReg`/`pteWayReg`），`mem.req` 寄存 Decoupled 出口、`mem.resp` 响应寄存器；`GewuTlb` 查表请求/响应寄存（`lookReqR`/`hitBitsR` Valid 输出）；`GewuTlbCmd` 先寄存命令与 `rangeEnd`、`done/error/errorAddr` 寄存；`GewuTlbAd` 独立寄存 `getReq`/`putReq` Decoupled 请求、响应与 `done/fault/pa` 寄存；`GewuPtw` 入口寄存请求上下文/命令、`sLookReq`/`sLookWait`、只在寄存请求上仲裁（walker > A-D Get > A-D Put）；`WumingMemUnit.ptw` 请求/响应寄存边界。`grep` 证明 `ptbr` 只在 walker `start` 捕入 `walkCtx`（walker 内 `io.ptbr`/`io.asid`/`io.runMode` 各 1 次），无 `ptbr→walker→A-D→cache` 组合直连；PTE 命中分支不含 `enqueueGet`。② 回归见测试结果；`arch-ptw-002` 签名 `[0x1122334455667788,0x1122334455667788,0xd00000002100ffe1]` 保持。③ 可达 FAIL：A 去 `mem.req` 寄存（改组合直连）静态 rc=1、B 命中分支加 `enqueueGet` 静态 rc=1、C `flush` 改 `invalid` 后 `arch-ptw-007` rc=37、还原后 rc=0；均 `cp`+md5 相等。④ 综合/资源（Vivado 2025.1，`WumingVastFPGAConfig` 50 MHz synthesis-only，exit=0，1862 s）：LUT 151265 / FF 125367 / BRAM 257 / DSP 38；50 MHz 核时钟组 WNS +2.154 ns（0 failing），全设计 WNS −0.829 ns 落在 200 MHz MIG/AXI 组（不设门限，place/route 与板上留 019）。⑤ 文档同步 `docs/core-gewu-machine-state.md` 的 2.3–2.6/2.8/11.3/11.4；9 门控（patch-tree/source-state/component-changelog/index-blobs/dirs/no-residue/knowledge-refs/tasks/manifests-guard）rc=0。
**新发现/坑**：① TLB 查表改为请求+响应两级寄存后 `arch-ptw` 多拍但 22/22 不回归；② `GewuTlbAd` 写回日志值须用组合 `mergedPte` 而非 `putBits.wdata` 寄存器旧值；③ walker 的 `done.asid` 若顶层不用会被优化掉，Ptw 填表改用 walker 结果 `d.asid` 后 `walkCtx_asid` 保留；④ 综合须用 `WumingVastFPGAConfig`（含 `uart_tsi` 端口），`WumingVastConfig` 的 `DigitalTop` 无该端口会 elaboration fail；⑤ `GewuTlb` 查表用寄存请求内的 `asid/runMode`，删除未用的顶层 `runMode` 端口。
**遗留问题**：place/route 50 MHz 实现、板上回归与完整 WNS/TNS 对比按里程碑拆分由 019 承接（本轮只记录 synthesis-only 资源/时序）；PTE 缓存命中不读内存由静态注入 B 与 `arch-ptw-002` 保持，未另建 forced-rewalk 行为用例。

## 审阅记录

### 第 1 轮 engineer 自审（自主逐行）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 `GewuTlbAd` 写回日志打印 `putBits.wdata` 寄存器旧值 | ✅已修 | 在 Put 捕获拍引入组合 `mergedPte`，写入与日志同源 | 静态检查 `ad/wdata-computed-at-put-capture` PASS；`arch-ptw-006/007` 槽与还原运行 PASS |
| F2 `walkCtx.asid` 因顶层未用 `d.asid` 被 DCE，生成 RTL 缺该寄存器 | ✅已修 | `GewuPtw` 填表使用 walker 结果 `d.asid` 并寄存 `fillAsid` | rtl 组 `walkCtx_asid` PASS；walkCtx 六字段齐全 |
| F3 `GewuTlb` 删除查表组合路径后 `runMode` 端口未使用 | ✅已修 | 删除 `GewuTlb.io.runMode` 及 Ptw 连线，查表上下文全部来自寄存请求 | VastVerilog/Sim 重建 rc=0；static 组 PASS |
| F4 机器状态册 `GewuTlb` 端口表残留 `mem.req/mem.resp` 旧行 | ✅已修 | 改为 A/D 端口在独立 `GewuTlbAd` 上 | `docs/check_gewu_rocket_structure.py` rc=0；static docs 检查 PASS |
| F5 注入 B 的 needle 在 L1/L2 命中分支各出现一次致脚本 rc=1 | ✅已修 | 注入 B 限定 `sLeafL1` 命中块上下文 | `run.sh --inject` 三路 PHASE 均 rc=0 |
| F6 `memResp`、TLB 查表与命令捕获在 wait 态的时序边界逐行核对 | ✅已验 | 不变量：请求/响应各一拍寄存、done 单拍、命令先寄存再扫描 | arch-ptw 22/22、cfx5 3 PASS + 1 GAP、`run.sh` 默认 + `--inject` rc=0；Tiny/TinyFPGA 等价 |

**判决**：F1–F5 已修、F6 已验；证据脚本三路可失败路径均已跑通并 `cp`+md5 还原，状态置 `待验收`。

### 第 2 轮 reviewer 验收

**重跑（全部本人执行，仓库根）**：9 门控逐一 `make -s <gate>` 全 rc=0；`check-patch-tree` = chipyard 64 patch、13 patch set 547 patches OK、0 problem；`--source-state` chipyard `OK HEAD=60c4d5c1377a count=1 clean=True expected=1 content=OK`（E1 成立）；运行期证据目录内 `run.sh` rc=0（static 51 / rtl 42 / equiv 4 / arch 5 / inject 3 / synth 4 / 门控 9 全 PASS）；运行期证据目录内 `run.sh --inject` rc=0（A 静态 rc=1、B 静态 rc=1、C `arch-ptw-007` rc=37→还原 rc=0，三路 `cp`+md5 相等）；主工作树执行 `run.sh` 与 `--inject` 均 rc=2 拒绝。
**回归**：`tdd/arch/run_arch.py --cfx 4 --platforms chipyard`（独立工作目录、`--chipyard-sim` 指本任务私有源树构建）22/22 PASS、`EXIT=0`；`--cfx 5` rc=0 = 3 PASS + 1 GAP（`arch-cache-004` rc=77 登记缺口）；`arch-ptw-002` 签名 `0x1122334455667788 / 0x1122334455667788 / 0xd00000002100ffe1` 与完成区一致；bootrom guard md5 与 canonical 相等；`docs/check_gewu_rocket_structure.py` rc=0；`check_task_number_refs.py --root .` rc=0。
**独立注入（reviewer 自选两路，非 engineer 指定）**：D 恢复 `WumingMemUnit` ptw 请求组合直连 ⇒ static rc=1（2 FAIL）；E 让 A-D Put 抢占 walker 仲裁 ⇒ static rc=1（`ptw/mem-arbitration-on-registered-requests` FAIL）；两路均 `cp` 还原后 md5 与注入前相等、static 回 rc=0。
**边界结论**：生成 RTL 中 `GewuPtw.sv` 的 `io_ptbr` 只作 `reqPtbr` 寄存器 D 端、`GewuWalker.sv` 的 `io_ptbr` 只作 `walkCtx_ptbr` D 端、`WumingMemUnit.sv` 的 `io_ptw_req_bits_addr` 只入 `ptwReqBitsR` ⇒ `ptbr→walker→A-D→cache` 组合直连已断；`walkCtx`/`addrReg`/`pteHitReg`/`pteDataReg`/`memReqValid`/`memRespValid`、`lookReqR`/`hitBitsR`、`cmd`/`rangeEndReg`/`doneValid`、`getReq`/`putReq`/`respValidR`、`reqVa`/`reqPtbr`/`cmdReg` 与 walker>Get>Put 仲裁均在源码与生成 RTL 双侧核到；PTE 缓存 2×8 PLRU 只叶子（`cacheWrite(leafPtePa,…)` 两处、命中分支无 `enqueueGet`）。
**语义**：`GewuTlbCmd` 逐条对到 TLB-17/19/21/23/25/26/37（clean 回写保留、invalid 不回写即删、flush 回写后删、回写失败条目保留并首错即停、对外同步完成）；`GewuTlbAd` 回写失败 `doneFault` 不删条目；命中不读内存由 `arch-ptw-002` 签名 + 注入 B 红双证；`contract-tlb`/`sdd/spec` 未改（变更集无 `sdd/`）。
**综合/资源**：核对 Vivado 2025.1 synthesis-only 报告原文 = LUT 151265 / FF 125367 / BRAM 257 / DSP 38、exit=0、1862 s；`mmcm_clkout0`（50 MHz 核组）WNS **+2.154** ns、0 failing；全设计 WNS **−0.829** ns、TNS −7.814、20 failing 落在 `clk_pll_i`（200 MHz MIG/AXI 组）⇒ 与完成区逐字一致，不设 WNS 门限。
**范围**：变更集 = 未提交 8 文件（`BASE`=HEAD=`a6e9dd225`），无 `GewuFile.scala.patch`、无 `series`、无 `sdd/spec`/`sdd/contracts`；HEAD 未动（未提交）；完成区 9 行、第 1 轮审阅 12 行，均合规。
**合并风险**：master 领先 3 commit（049 规格、discussing、派单），与本任务 8 文件零交集；007/008/009 分支 `master..` 计数 0（已合入，`GewuFile`/board 改动不在本任务范围）；015 改的是 `docs/core-gewu-structure-rocket.md`+其 checker，与本任务改的机器状态册不相交；但 `merge-base --is-ancestor master HEAD` rc=1 ⇒ **合并前必须先 rebase**。建议顺序：016 rebase → squash 入 master（与 007/008/009 无文件交集，冲突面仅本任务 8 文件）。
**非阻断 finding**：F-a 证据目录内 `run-inject` 记录早于 `run.sh`/`check.py` 最终修改时间（记录与脚本不同步，已由本轮亲跑覆盖）；F-b 证据目录留有首次 TinyFPGA 生成 rc=1 的重试记录（后续 rc=0，完成区未据此宣称）。
**快照对账**：验收前后 `git status -porcelain -uall` 同为 8 文件、md5 逐一相同；注入只落在运行期源树并已还原；临时目录无残留。
**判决：Accepted**（快检查全量重跑 + 长跑证据输入绑定/抽样/独立注入全过；最终接受仍由架构师终审）。
