# m21-chipyard-050: wuqing 前端按 Rocket 重整（Frontend s0/s1/s2 + fq + IBuf）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-049`（Rocket 规格重整，T1，须已验收）；同组件写者互斥（本链串行）
**可并行分片**：否（`WuqingFrontend`/`WuqingBuses`/`WuqingCore`）
**预估**：12–20 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树）

## 背景与口径

M21 目标已改为“清晰的流水线划分”（用户 2026-12-14 裁定），本任务实现 T2：wuqing 前端按 Rocket `Frontend.scala`/`IBuf.scala` 的结构重整，规格以 `docs/core-wuqing-microarch.md`（T1 重写后）为准。拍数按新结构实测重判，不以旧值为约束；100 MHz 不作目标、50 MHz 不作退化目标；跨模块/长组合锥一律寄存或 MCP。

本件只改前端与取指接口，不动 ID/EX/MEM/WB 的功能语义。

## F1 裁定（2026-12-15，主会话按 Rocket 对照落实）

- Rocket `Frontend.scala` 真实前端结构 = `s0/s1/s2` + `fq`（`ShiftQueue(new FrontendResp, 5, flow=true)`）+ `IBuf`，约束 `fetchWidth*coreInstBytes == icacheParams.fetchBytes`；Rocket **没有** `fetch_beats`/`xbar_latency` 这两个核内参数。
- `sdd/data/wuming-cycles.yaml` 的 `fetch_beats=1`/`xbar_latency=2` 是 M22 去切段后的 **wuming 直接取指/内存系统建模口径**，与 Rocket 前端结构不是同一参数；`xbar_latency` 是 gem5 Minor 侧 `NoncoherentXBar` 参数，wuqing RTL 当前只在参数 dump 打印、逻辑未使用；`fetchBeats` 是 wuqing 自身为覆盖 SRAM 4 拍延迟的 outstanding fetch slot 数（`require(fetchBeats>=2)`），不等价 wuming 的 1 beat。
- 落实：**F1 判「不同源（未对齐登记）」**，不把 S9/S11 改成 2/1；前端实现**按 Rocket 结构**（s0/s1/s2 + fq/ShiftQueue + IBuf；fq 的切字/大端重排归 fq；不保留旧 F2 切字职责）；
- 本件开工先回填（只改文档）：`docs/core-wuqing-microarch.md` §1.3/§7/§7.1/§7.2 把 S9/S11 从“待用户裁定”改为“不同源（未对齐登记）”，写明上述 Rocket/wuming/语义差异，S9 标未使用/属 Minor 内存系统建模，S11 标 wuqing 自身 outstanding slot 结构参数；ADR-0069 D1/ADR-0068 D7 同步措辞；不动 `sdd/`。然后实现前端。

## 目标

1. 按 Rocket 前端结构整理：`s0`（请求/流控）→ `s1`（地址/请求寄存）→ `s2`（响应/重排）+ `fq`（切字/大端重排）+ `IBuf`（解耦 FIFO）；`F2` 不再兼做切字职责；明确每个寄存器边界与 stall/flush/redirect 规则。
2. 适配 Tiny 无 ICache/TLB、SRAM 4 拍响应：请求/响应用寄存/队列/MCP 吸收，不假设单拍组合返回；保持 `fetchBeats=8`/`beatBytes=8` 等已有契约参数。
3. 保持 IBuf 到后端的指令/ip/异常候选语义与冲刷语义正确；支持新的 WB 提交边界重定向（接口可先保持现有端口，待 051 接入）。
4. 不改 `spec/`/`contracts/`；不改后端 RTL 语义。

## 验收

1. 功能：275/275 签名（golden = wuming RTL）+ 40/40 逐字段 trace 零差；取指/冲刷/跨 beat/重定向/异常候选专项（含 `ip[1:0]≠0` IALIGN、总线错）；新结构拍数按实测记录（不要求保持旧值，T7 统一重标）。
2. 结构：给出 Rocket 对照表与每个寄存边界；证明无 `F2` 旧切字职责、无组合跨级直通；reachable FAIL 注入（如删 s1/s2 寄存或恢复旧切字）⇒ 断言红；`cp`+md5 还原回绿。
3. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；只改 chipyard wuqing 补丁 + `changelog.md` + `docs/core-wuqing-microarch.md`（如需要）+ 任务书；不改 `sdd/`；不提交/不 push。
4. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 最小修改；一次只做一件事；不改后端模块；Rocket 只作结构参考，不复制代码。
- 组件补丁走私有树 `make_patch` 重导；运行期证据目录内 `run.sh` + 日志 + `*_EXIT`；后台长跑有 PID/日志。
- 若发现规格与实现冲突，写任务书「待裁定」交主会话，不自行改口径。

## 待裁定

- 无。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 rc=0：275/275 签名（golden = wuming RTL）零差、40/40 逐字段 trace 零差、前端定向检查 125+188 项全过。`run.sh --inject` rc=0：3 路注入（删 s2 响应寄存 / 去 redirect IBuf flush / 恢复单字提取）结构与功能断言红，`cp`+md5 还原后重建与检查回绿。新结构周期实测（report-only，T7 重标）：275 镜像总 span 3008286（历史 2804278，仅记录不作判据）、重定向到首条输出 25 拍、`mul` first_write 11 / `div·rem64` 69 / `ftdiv` 33 / `fodiv` 62 / `ftfma·fofma` 14 / `ld` 中位 8 / `cfx2rd` gap 3、`stm.o` gap（N=1/2/3/5/8）= 8/14/20/32.5/52、`ldm.o` = 8/15/22/36/57.5。
**修改文件**：`docs/core-wuqing-microarch.md`；`.tao/adr/adr-0069-wuqing-microarchitecture.md`；`.tao/adr/adr-0068-gem5-minor-integration.md`；`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingFrontend.scala.patch`；`WuqingCore.scala.patch`；`WuqingBench.scala.patch`；`WuqingParams.scala.patch`；`hdl/chipyard/changelog.md`；本任务书。
**验收结果**：私有 chipyard 树 `make verilog/sim CONFIG=WuqingTinyTraceConfig` rc=0（%Error 0）；elaboration dump：`stages=5 issueWidth=1 bpEnable=false fetchBeats=8 beatBytes=8 sramLatency=4 xbarLatency=4 ... stageRegs=s0,s1,s2,fq,IBuf,ID,EX,MEM,WB`。结构（源码 + 生成的 `WuqingFrontend.sv`）：s0/s1/s2/fq 与 slot 表寄存边界齐、请求地址来自 s1、响应经 s2 落 slot、fq 为 `ShiftQueue fq`、无旧 F1/F2 路径。门控：私有树 `check-patch-tree` 0 problem（547 patches OK）、`--source-state` chipyard base+1 clean content=OK、changelog/index-blobs/knowledge/manifests rc=0、`sdd/` 0 改；主仓未提交/未 push。
**新发现/坑**：① 证据脚本 source `env.sh` 后 chipyard conda 的 python3（3.10、无 `tomllib`）会顶替系统 python，L1 门控须显式 `PYTHON=/usr/bin/python3`（已修入 `run.sh`）。② 旧 F1/F2 多个总线错响应会依次覆盖 `excIp`，本件改为保留最早故障 beat（最低地址）并由 tail-bus 专项覆盖；重定向按 `drain` 丢弃在飞响应后才重取，惩罚随结构增长（25 拍记录，交 T7 重标）。③ IBuf flush 在普通 redirect 时序下可能无旧条目可漏，去 flush 注入由深反压后重定向（`bp_redir`）检出。④ Core 既有 `fetchDenied` 单 pending 接线未改（本件只改前端与参数/调试接线）。
**遗留问题**：无。ID 单拍（036）与 `auxCaptured`（046）按 T1 由后续 RTL 任务退出；S12–S18/redirectPenalty 正式重标交 T7。

## 审阅记录

#### 第 1 轮 engineer 自审
逐行审查 `WuqingFrontend.scala`（s0/s1/s2/fq/IBuf）、`WuqingCore.scala` 接线、`WuqingBench.scala` FrontHarness、`WuqingParams.scala` 与文档/ADR 改动，并核对 `run.sh` 默认段与注入段真实输出。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 旧逻辑多个总线错响应会以最后响应覆盖 `excIp` | ✅已修 | 仅在更低 beat 地址时更新 `excIp`/`excKind=BUS` | tail_bus 专项：4 条缓冲指令后 fault 落在最早 beat `+0x2000`，EXC 1 条 |
| IBuf flush 普通 redirect 单测可能不命中旧条目 | ✅已修 | 增加深反压后重定向 `bp_redir` 检查 | flush 注入下 `bp_redir[0]` ip/insn FAIL；还原后 188/188 绿 |
| `stages` 参数仍按旧 7 级口径 | ✅已修 | 改 `stages=5`、`require(stages==5)`、dump 改 `stageRegs=s0,s1,s2,fq,IBuf,ID,EX,MEM,WB` | struct_check + elaboration dump `stages=5` |
| 参数 `fetchBeats`/`xbarLatency` 注释仍写同源 | ✅已修 | 注释标 S11/S9 不同源与 RTL 未使用；文档/ADR 同步 | doc_checks 17/17、struct_check 16/16 |
| 响应寄存器/槽表动态写同拍冲突与 load 覆盖优先级 | ✅已修（核对） | s2 写 alloc 槽、collector/s1Cancel 释放 alloc 槽、s0 分配 free 槽集合互斥；`when(load)` 置于末尾清空 | 生成 SV `s2Valid <= ~load & respTake`；s2reg 注入 FAIL 且还原绿 |
| 非顺序响应未专项覆盖 | ✅已修 | FrontHarness 增 `oooResp`（按最新源返回），front_extra 增 `ooo_seq`/`ooo_redir` | front_extra 188/188 绿（含 OOO） |
| IALIGN 检查需在 fq 头按 `fqIp[1:0]` 判定 | ✅已修（核对） | `fqMisaligned` 在 fq 输出路径判定，reload 记 `excIp` | boot 直跳 `+2` 与重定向 `+2` 两专项均绿 |
| 旧 F1/F2 残留、任务号/辩解型注释 | ✅已修（核对） | 删除旧 F1/F2 切字路径与 f1Ip/f2Ip；同步 Core/Bench 注释 | struct_check 无旧标记；源码无任务号；`check-task-number-refs` 0 hits |
| IBuf 到后端接口语义 | ✅已修（核对） | 入口仍 `{ip,inst,exc}`；`WuqingFetchReq/Resp` 字段不变；后端 ID/EX/MEM/WB 零改 | 275/275 + 40/40 trace 零差（golden = wuming RTL） |

判决：无未修 finding；任务状态置「待验收」。

#### 第 1 轮 reviewer 验收

**重跑（全部本人执行，命令在仓库根）**
1. 仓库根执行运行期证据目录内的 `run.sh` → rc=0，`=== summary: pass=22 fail=0 ===`：`doc_checks 17/17`、`struct_check 16/16`、前端定向 `125/125` + `188/188`、`compare_signatures: 275 images, 0 failing`、`trace_report: 40 cases, 0 failing`、cycle `span 3008286`/`redirect 25`、6 项门控（changelog/index-blobs/knowledge/manifests、`check-patch-tree 13 patch set(s), 547 patches OK`、`--source-state chipyard HEAD=8014324049fb count=1 clean content=OK`）+ 3 项 scope 全过。
2. 同上加 `--inject` → rc=0，`injection summary: pass=28 fail=0`：三路注入结构+功能断言红（`front[seq][0] insn … actual=00000000`、`bp_redir[0] ip … actual=0000ffffffff0000`、`front[seq][1] insn … actual=4c7c0000`），`cp`+md5 还原（`ca92c1521ae168316efaff3d9e8e161f`）后重建与检查回绿、私有树 `git status --porcelain` 空。
3. **独立注入②**（自选，engineer 三路之外）：fq 队头大端字节重排改恒等（md5 `d46344b0b3ee…`）⇒ `check.py front` rc=1 `pass=95 fail=30`（`front[seq][0] insn expected=4c7c0000 actual=00007c4c`）、`front_extra.py` rc=1 `pass=149 fail=39` ⇒ **红**；`cp` 还原 md5 回 `ca92c152…`、私有树 clean、`check.py` 125/125、`front_extra` 188/188、`struct_check` 16/16 ⇒ **回绿**。
4. **独立注入①**（自选）：`s0Valid` 去掉 `drain === 0.U`（md5 `080b4eaaff04…`）⇒ 125/125 与 188/188 **仍绿**（探针仅时序差：HOLD+OOO 重定向首条输出 209 vs 229、reqCount 19 vs 22）⇒ 该门在定向套件下**不可达 FAIL**（见 finding 1）；已 `cp` 还原回绿。
5. **抽样 2 例**（自选 `trap_ciii_cfx`、`ftdiv_orrr_rf` 单跑）：slots/bytes 与 wuming golden（275 records，golden = wuming RTL）逐字段相等。
6. **输入绑定**：`struct_check.py` 指向**本次新 emit** 的 `WuqingFrontHarness.sv` → 16/16 rc=0（源↔SV 同源）；补丁集 `check-patch-tree` 547 OK、`--source-state` content=OK；golden 为 wuming RTL（非自比）。

**Rocket 对照**：`rocket/Frontend.scala` 实有 `fq = ShiftQueue(new FrontendResp, 5, flow=true)` + `s0_valid/s1_valid/s2_valid`、`s1_pc`/`s2_pc`、`require(fetchWidth*coreInstBytes == fetchBytes)`；`Frontend.scala`/`IBuf.scala` grep `fetch_beats|xbar_latency` 0 hit；gem5 `se.py` 的 `xbar_latency` → `NoncoherentXBar(frontend_latency=…)`；现场契约 `fetch_beats:1`/`xbar_latency:2`/`mem_latency:4`/`beat_bytes:8` ⇒ 文档 S9/S11「不同源（未对齐登记）」、S8/S10「同值同源（4/8）」与事实一致；`待用户裁定` 在 spec/ADR-0069/ADR-0068 均 0 hit。

**约束核验**：变更集（未提交 ∪ `BASE..HEAD`，BASE = HEAD = `fe377a633`）= 9 文件，与完成区逐项一致；`sdd/` 0 改（`git diff sdd/` 空）；`WuqingCore.scala.patch` 仅头注释 + `stageRegs=s0,s1,s2,fq,IBuf,ID,EX,MEM,WB` 字符串（`git diff -U0` 7 hunk 全落在注释/字符串），IBuf→ID `{ip,inst,exc}` 接线未动、后端零改，`WuqingFetchReq/Resp/Entry` 字段未变；未提交未 push（HEAD = 基线）；完成区 5 行 ≤30、无运行期路径、`**状态**：待验收`；`check-task-number-refs` 0 hits、`check-knowledge-refs` rc=0；还原全程 `cp`+md5，未用 checkout/restore。

**findings（非阻断）**
1. `s0Valid` 的 `drain === 0.U` 门在 125+188 定向套件下不可达 FAIL（注入①不红）⇒ 建议补一条「drain 期间在飞响应不得污染新路径」的定向断言（HOLD+OOO+重定向可构造）。
2. 本分支基线 `fe377a633` 已落后 master ⇒ 合并前按合并前置规则核 `merge-base`/rebase。
3. 周期仅记录：275 总 span 3008286（历史 2804278）、redirect→首条输出 25 拍；不作判据。

**判决：Accepted**。`m21-chipyard-051`（ID/EX 主干）**可派**：IBuf→ID 接口与后端寄存边界未动、275/40 与前端定向全绿；风险：新前端拍数与 span 变化，S12–S18/`redirectPenalty` 不得沿用旧值（交 T7 重标），051 接入重定向须以现有 `redirectValid`/`flushAll` 接口为准。
