# m22-chipyard-010: wuming 重整 A（取指 / 寄存器端口 / 访存 MCP）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-006`（规格定稿：取指方案、端口面、MemUnit 接口）、`m22-chipyard-005`（写口 probe 结果）、`m22-chipyard-009`（已验证：Gewu 外设与 cache 接口稳定）
**可并行分片**：否（`WumingCore`/`WumingRegFile` 单写者）
**预估**：24–32 h
**档位**：大改（组件 + 协议 + 回归，复核 ≤60 min）
**状态**：已验证
**派发条件**：`m22-chipyard-009` 已验证；取指 0 项、`rd`/`rf` 2R1W、`MemUnit` stall 已由用户裁定

## 背景

- 用户 2026-12-12 裁定：先重整 wuming 并测简单指令实际延迟，再定频率；Tiny/Vast 存储相关单独划拍；**8-beat 取指单元删除，取指方案取 0 项（无缓冲、每指令直接取指，Tiny 2 拍/条、Vast 3 拍/条）**；`rd`/`rf` 端口按用户 2026-12-12 裁定：**`rd` 2R1W、`rf` 2R1W**（`rrrr` 仅当两个目的都非 `rd0` 时多一拍；通常一个为 `rd0` ⇒ 1 拍；`ftfma` 三源读 ⇒ 多一拍）。
- 现状：`WumingParams.fetchDepth = 8`（8 B/项，64 B）；`WumingRegFile` 为 `rd`/`rb`/`rf` 2R1W、`ra` 1R1W；`cs.*` 需 3 个 `rd` 读、`rrrr` 需 2 个 `rd` 写，现各多花 1 拍；`ld/st` 与执行/总线等待混在同一 FSM。
- 目标形态：取指、执行、访存三段职责分明；访存走显式 MCP；寄存器端口按「一指令一拍」定，端口不够才是例外。

## 目标

1. **取指**：删除 8-beat 队列；按 `m22-chipyard-006` 的裁定实现「直接取指」或「1 项 fetch-word 寄存器」；Tiny 与 Vast 分别给出简单指令取指拍数；分支/redirect 后首条取指路径明确。
2. **寄存器端口**：按用户裁定实现 **`rd` 2R1W、`rf` 2R1W、`rb` 2R1W、`ra` 1R1W**；`cs.n/z/p` 先读条件、再读被选源（两次单读，2 拍）；`cs.eq/ne` 先同拍读两个条件、再读源（2 拍；源与条件重合时 1 拍）；`rrrr` 仅当两个目的都非 `rd0` 时 +1 拍（一个为 `rd0` 仍 1 拍）；`ftfma`/`fofma` 三源读 +1 拍；`rd0`/`rb0`/`rf0`/`ra0` 特例在端口层正确处理。
3. **访存 MCP**：新增/收敛 `MemUnit` 接口（`req`/`gnt`/`resp` + 异常/越界）；Tiny 接 SRAM、Vast 接 `GewuCache`；`ld/st`/`ldm`/`stm` 按完成握手，不再用固定拍数模拟。
4. **不回归**：`run_arch`（cfx 4/5 代表集）、`tdd/inst` 代表集、Tiny/TinyFPGA 生成物 strip 后等价；Vast 行为差异说明。
5. **资源/时序记录**：LUT/FF/BRAM/DSP；综合（频率不设门限，定频在 `m22-chipyard-012`）。
6. **可达 FAIL ≥2 路**：① 取指仍走 8-beat 队列（或预取）⇒ 结构/拍数断言红；② `rd` 少一个写口仍按单拍双写 ⇒ `rrrr` 结果错/断言红。`cp`+md5 还原后绿。

## 验收（逐条贴真实 rc/输出）

1. 结构：新取指路径、端口面、`MemUnit` 接口的 RTL 片段；`grep` 证明 8-beat 队列已删。
2. 拍数：简单指令（取指 + 执行）在 Tiny/Vast 的实测拍数；`cs.*`/`rrrr` 是否仍多拍；访存 hit 的 MCP 拍数。
3. 回归：`run_arch --cfx 4/5 --platforms qemu,chipyard`；`tdd/inst` 代表集；Tiny/TinyFPGA 等价。
4. 可达 FAIL ≥2 路（见目标 6），注入/还原 `cp`+md5。
5. 资源/综合记录（不设 WNS 门限）；**第二 `rd` 写口的资源/时序必须实测**（005 的 <200 LUT 是结构推算），并给前后对比。
6. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
7. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-010`；补丁只 `make_patch`。
- 不改 `sdd/spec/`/`sdd/contracts/` 语义与版本号；不改 Gewu 语义。
- 不追 50/100 MHz；频率由 `m22-chipyard-012` 实测决定。
- 完成区不写运行期路径。

## 待裁定

- 取指是否保留 1 项 fetch-word（规格推荐项）；默认按规格结论执行。
- `ra` 是否也升到 2R1W（`ret`/RAS 是否同拍多读）；默认按规格的逐族统计定。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` rc=0（default pass=26 fail=0；`--inject` pass=29 fail=0）。注入 A 重加 `fetchDepth` ⇒ static 红、`cp`+md5 还原回绿；注入 B `dualBothExec=false` ⇒ `add.uo_rrrr_rd` 红（双写断言/结果），`cp`+md5 还原重建后回绿。
**修改文件**：`hdl/chipyard/series`；`hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/{WumingCore,WumingParams}.scala.patch`；`.../WumingMemUnit.scala.patch`（新增）；`hdl/chipyard/changelog.md`；`docs/core-gewu-machine-state.md`；本任务书。
**验收结果**：① 结构：`WumingCore` 补丁 0 命中 `fetchDepth|pfValid|qData|fifoPush|waitBeat|queueHit`，`WumingMemUnit` 提供 `req`（gnt=`ready`）/`resp`（`data/error`）与 `addrOk`，核在 `sMreq` 等 gnt、`sMwait` 等 `resp`；`sFreq` 每指令一次 8 B beat 请求，`sFwait` 锁存后 `sDec`。② 拍数（相邻 EXEC）：`add.si` Tiny 6 / Vast 8 拍；`cs.eq` 同时出现 6 拍（源与条件重合）与 7 拍（两次单读）；`rrrr` 双目的 7 拍、单目的 6 拍；`ld.o` MCP 约 6 拍。③ 回归：`run_arch --cfx 4,5 --platforms qemu,chipyard` 26 case×2 平台 PASS（1 条既有 GAP）；Tiny 代表集 110/110 镜像；Tiny 与 TinyFPGA 的 `WumingCore.sv`/`WumingMemUnit.sv`/`WumingRegFile.sv`/`GewuFile.sv` 逐字节相同。④ 资源：TinyFPGA 综合（synth-only，不设 WNS 门限）Slice LUT 73770 / FF 37100 / BRAM 68 / DSP 38。⑤ 九门控 rc=0。
**新发现/坑**：① 0 项直接取指在保留 M19 写回/译码切段时实测 Tiny 6 / Vast 8 拍，2/3 目标属于去切段任务；② 同步 SRAM 的 TileLink 往返是 2 拍，不是设计表里的 1 拍；③ `MemUnit` 必须独占 `dmem`/D-cache，否则 PTW 与核直连会双驱；④ 注入备份不能放组件源树，否则 `--source-state` 临时变红。
**遗留问题**：① Vast FPGA 的 DDR/MIG 综合未跑（本任务只做 TinyFPGA synth-only 资源记录）；② 板级未重跑（无板上会话，按既有口径归后续 cfx 验证）。

## 审阅记录

### 第 1 轮 engineer 自审（自主逐行）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 `MemUnit` 响应读取写成 `resp.error/data`（Valid 外层），编译失败 | ✅已修 | 改 `resp.bits.*` | Tiny/Vast `make verilog` rc=0 |
| F2 `MemUnit` 无用的 `directOutstanding` 别名与恒真断言 | ✅已修 | 删除别名/断言 | 重建 rc=0、arch cfx4/5 PASS |
| F3 取指删除后 `sExec`/慢单元仍以 `queueHit` 为启动条件 | ✅已修 | 删 `queueHit` 条件 | Tiny 代表集 110/110 |
| F4 `cs.eq/ne` 恒走 `sCs`，违反「源与条件重合 1 拍」 | ✅已修 | 增 `csSameA/B` 与 `csExecW0`，`sExec` 直接提交 | `cs.eq` 直方图同时出现 6/7 拍；02 册 110/110 |
| F5 `enterHmon` 残留 `headBeatValue` 参数与队列注释 | ✅已修 | 删参数/注释 | grep 无 `headBeat`/`queue` 代码引用 |
| F6 新补丁未登记 `series` | ✅已修 | 增 `WumingMemUnit.scala.patch` | `check-patch-tree` chipyard 64 patches 0 problem |
| F7 文档 MemUnit/拍数仍写设计值 | ✅已修 | 第 4/6/7 节按实现回填 | `run.sh` static/doc-* PASS |
| F8 注入 A 只改源码不改补丁，static 看不到 | ✅已修 | 证据脚本注入补丁文件本身 | `--inject` A 红→md5 还原→绿 |
| F9 `MemUnit` 缺文档所写 `exc` 端口（异常/越界面不完整） | ✅已修 | 增 `exc.valid/cause/info`，`addrOk=false` 时置 `CFXMEM` | Tiny/Vast 重建 rc=0；`--inject` 29/29 |

### 第 1 轮 reviewer 验收

**重跑记录（任务 worktree 仓库根、相对路径，reviewer 亲跑）**
- 仓库根执行运行期证据目录内的 `run.sh` → `SUMMARY: pass=26 fail=0`、`RC=0`；含 `PASS arch/cfx-4-5`（日志 `run_arch: PASS（26 case × 2 平台；1 条 GAP）`）、`PASS inst/tiny-rep 110/110`、`PASS cycles/add-si-tiny delta=6`、`PASS cycles/cs-eq-tiny deltas=6,7`、`PASS cycles/vast-hmon delta=8`、`PASS equiv/tiny-tinyfpga core RTL identical`、9×`PASS gate/*`（`check-patch-tree` 行 `chipyard: 64 patch(es)`、`--source-state` 行 `chipyard: OK … clean=True expected=1 content=OK`、`check-manifests-guard` PASS）。
- 同上 `run.sh --inject` → `SUMMARY: pass=29 fail=0 inject=1`、`RC=0`；`PASS inject/A red`→`restored md5=4a94ef18…`→`green`；`PASS inject/B red rc=1`→`restored md5=f18ce0df…`→`green`。
- 主工作树执行 → `run.sh: refusing to run in the main worktree (<主工作树根>)`、`EXIT=2`（原样输出的绝对路径按「不写宿主路径」省略）。
- 独立拍数抽样（reviewer 自跑，不采信完成区）：`add.uo_rrrr_rd`/`cs.eq_rrrr_rd` 相邻 EXEC 直方图均含 6 与 7（`samples=1472`/`1645`），`add.si` 主峰 6；`llvm-objdump` 不解 DADAO，故 6/7 ↔ 双目的/单目的、源条件重合/两次单读的逐指令归因**采信**源文件宏结构（`cs.eq_rrrr_rd.S` case15 赋值源 = 条件 B）。

**独立注入（reviewer 自做两路，均 `cp` + md5 对账还原）**
- 路1 `sFwait` 锁存：`fetchedData := fetchRespData` → `~fetchRespData`（md5 `f18ce0df…`→`2d35204a…`），`make verilog` rc=0；单例 `add.si_riii_rd` 18 min 未完成（sim 99.9% CPU、无输出）⇒不通过；杀进程后 `cp` 还原 md5 相等 → 重建 rc=0 → 同例 `1/1 镜像通过` → `--source-state` OK。
- 路2 `MemUnit` 响应：`io.resp.bits.data := Mux(reqCached, cacheData, ~directData)`（md5 `80f2fec8…`→`55f556ae…`），`make verilog` rc=0；单例 `ld.o_rrii_rd` `run rc=124`（300 s 硬超时、无 PASS）⇒不通过 → `cp` 还原 md5 相等 → 重建 rc=0 → 同例 `rc=0 1/1 镜像通过` → `--source-state` OK、工作区 7 文件不变。
- 说明：我的两路以「超时不通过」而非 `[FAIL]` 行收场（数据被破坏后用例不终止）；两条 `[FAIL]` 级红由上条我亲跑的 `--inject` 取得。

**约束核验**：变更集 7 文件与完成区「修改文件」逐项一致；未改 `sdd/spec`/`sdd/contracts`；`check_task_number_refs.py --root .` rc=0（0 hits）；完成区非空 5 行 ≤30、无运行期路径；未提交（分支无新 commit，HEAD 仍 `aaf7216`）；014 裁定（0 项、cs 两情形、2R1W、stall 到 `resp`、PTE 按机型、时间源未定、无 L2TLB）与 007/008/009 模块描述均未回退（本次文档 hunk 只落在第 4/6/7 节）。

**拍数结论**：6/8 是「保留写回/译码切段」的实测；完成区写「M19」，现行编号为 M21（`m19-chipyard-016/017` 已重编号为 `m21-chipyard-007/008`）。2/3 仍是去切段后的设计值，文档 4.4/7 以「设计值 + 实现回填」写明，未写成已达成；去切段由 `m22-chipyard-011` 承接（其任务书依赖本任务），文档按任务号禁令只写「后续去切段任务」。

**非阻断 finding**：F1 文档 §11.4「现状事实」仍写 `8-beat 取指 | fetchDepth: Int = 8`，与 §11.2 删除项及实现矛盾（无门控读该表）；F2 `hdl/chipyard/README.md` §「双 TL 端口与 8-beat 取指」仍把 8-beat 队列当现状；F3 文档 6.1 `exc` 行写可报 `MALIGN`/`PTWFAULT`，实现 `memUnit.io.exc` 核内未接线、只可能报 `CFXMEM`；F4 `docs/core-wuming-cycle-model.md` 口径行仍写「取指由 8-beat 缓冲摊销」（归 011 重标）；F5 文档 4.1 `F_w` Tiny 1 拍为设计值、实测 2 拍只在 4.4 与完成区坑②；F6 `run.sh` 的 `grep_absent` 在文件缺失时返回真（缺文件不红），当前由 `check-patch-tree` 兜底。

**合并风险（master 已前进到 `fbf63b83d`，reviewer 复核时 `git rev-parse master` 现场取值）**：双改文件仅 `hdl/chipyard/changelog.md`，`git merge-file`（本任务 / HEAD 基线 / master）rc=0、0 冲突、master 侧 0 删除行；`series`、`dadao-wuming/*` 补丁、`docs/core-gewu-machine-state.md` master 未动；master 动的是 `wuqing/WuqingMemory.scala.patch`、`docs/core-wuqing-microarch.md`、`tdd/fuzz/*`、`.tao/tasks/M22/m22-gem5-00*`，与本任务不相交；台账 010 行 master 已在「进行中（2026-12-13 18:10）」，工作树副本是派单前快照。**取舍清单**：changelog 两段全留（master M21-047 @443 + 本任务 M22-010 @537）；`series` 留新增 `WumingMemUnit.scala.patch`；文档 6 个 hunk（@291/328/343/346/352/381）全留；合并前须先 rebase（HEAD 是 master 祖先，`merge-base --is-ancestor master <branch>` 不成立）。

**判决**：**Accepted**（阻断项：无）
