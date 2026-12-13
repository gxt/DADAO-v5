# m21-chipyard-031: wuqing 功能对拍（wuming RTL golden / Minor 结构时序）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-030`（完整核能跑）+ `m21-chipyard-025`（RTL trace producer）+ `m21-gem5-003`（Minor 对拍口径）
**可并行分片**：否（对拍消费 025 的 trace producer；用例跑批可节点并行但实现串行）
**预估**：16–24 h（粗估；先 01 册再 275 全量 + 逐字段比对）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 仿真；RTL golden 由 wuming 提供）

## 背景

`m21-gem5-003` 已建立「逐指令 trace 对拍」口径（`idl/docs/trace-format.md`，字段 `pc/insn/id/dst/val/exc`）；`m21-chipyard-025` 已提供 wuming RTL 侧字段级 trace producer。本件把 wuqing 核接到同一对拍框架：先 01-load-store 定向，再全 275 inst，与 **wuming RTL（golden）** 逐字段比对，与 **Minor（结构时序参考）** 对照。

## 范围

1. 先 `01-load-store`（`ld/st/ldm/stm` 全族）定向对拍，再全 **275 全量镜像**（= **272 opcode 镜像** + 3 个非 opcode 链例，口径统一）。
2. 签名槽 + 退出码（复用 `tests/ee-tiny/run_inst_tiny.py` chipyard 腿）+ 逐指令 trace（`m21-chipyard-025` producer 或等价）。
3. 与 **wuming RTL golden** 逐字段比对（`pc/insn/id/dst/val/exc`）；与 **Minor** 结构时序对照（比值，不设阈值）。
4. 失败能定位到指令序号/字段。

## 接口规范

- 输入：`idl/docs/trace-format.md`、`m21-chipyard-025` 的 RTL trace producer、`tests/inst/**` 275 镜像、`tests/ee-tiny/run_inst_tiny.py`。
- 输出：wuqing 对拍报告（签名槽 + 逐指令 trace + 比值）+ 失败清单。
- 约束：不改既有字段语义；golden = wuming RTL；不改 `spec/`、`contracts/`、`.tao/contracts/`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `01-load-store` 全族 PASS（签名槽 + 退出码）。
2. 全 **275 全量镜像（272 opcode 镜像 + 3 非 opcode 链例）** 跑通（签名槽逐槽全等 + 退出码）。
3. 逐指令 trace 与 wuming RTL golden 逐字段一致（**N=40 例**，覆盖整数/访存/控制/异常/FP 五族）。
4. 与 Minor 结构时序对照：比值报告（记录值，不设阈值）。
5. 失败能定位到指令序号/字段（`seq` 定位 + 字段 diff）。
6. 断言固化在运行期证据目录 `run.sh`（现场计数、主工作树拒绝 rc=2、注入段）。
7. **注入**：故意错一字段（`dst` 排序/`val` 值）⇒ 比对 FAIL 且能定位；`cp`+md5 还原 ⇒ 回绿。禁同源自比、禁恒真。

## 约束

只改 `components/chipyard/{patches/**,series,changelog.md}`（对拍暴露的缺陷修复；新增/修改补丁必须登记 series、追加 changelog）+ 运行期证据（+ 本任务书）；私有 chipyard 树构建仿真，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

> **回归口径**：本链（027–032）**不进 L1/L2**；031 的「签名槽 + 逐指令 trace」证据即 wuqing 的**回归基线**（本件产出，032 复跑）。

## 待裁定

- **T1**：≥N 例的选例口径——**N 定死为 40 例**（覆盖整数/访存/控制/异常/FP 五族）；复用 `tests/inst/**` 272 opcode 镜像作基础选例（全量 275 = 272 opcode + 3 非 opcode 链例）。
- **T2**：`exc` 异常对象在 wuqing 侧的投影（与 025 的 wuming 投影对齐），需对表 `cfx`/`cause`/`ip`/`info`。

## 完成区

**测试结果**：通过 **275/275**（签名槽逐槽全等 + 退出码；wuming golden 275/275）；**01-load-store 38/38**；**40 例逐字段 trace 40/40**；Minor 比值 40/40 有数（记录值，不设阈值）；`run.sh` 默认段 **pass=32 fail=0**；`run.sh --inject` **pass=43 fail=0**（注入段两处 FAIL 且定位到 `val` 字段、`cp`+md5 还原后回绿）；028/030 回归：030 定向 **176/0**、028 static **2894/0**、028 id **6607/0**、028 front **125/0**（均用当前补丁集私有树现场重跑，运行期证据目录内的 `idfront.sh`）、表再生 diff=0；`check-component-changelog` rc=0；主工作树调用 rc=2；私有树 `check-patch-tree` 519 patches **0 problem**。
**修改文件**：`components/chipyard/patches/` 12 份（`DadaoConfigs`、`Wuqing{Buses,Core,Decode,Execute,Frontend,Id,Mdu,Memory,Params,Ras,Writeback}`.scala.patch）、`components/chipyard/changelog.md`、本任务书；运行期证据 `run.sh`/`rtl_trace.py`/`idfront.sh`；030 定向回归证据 `tb_pipe030.cpp` 的 5 条陈旧期望、028 front 的 3 组取指异常期望按本次修正语义更新（合成异常 entry），非弱化断言。
**验收结果**：本轮修 ⑱–㉚ 共 13 类缺陷（逐条见 changelog）：scoreboard 条件写释放/`lr` 目的/0 号丢弃写、`orrr` 移位量取模、`ext` 的 `hd+1` 截断、`rev` 单元倒序语义、块复制与块传送范围/重叠、`ftcls` 源窗口、rf0 目的与同拍旁路、取指异常精确化、UNDI/ILLI 区分、`fence/swym/trap/escape` 的 SBZ 与未实现 cfx、`io2fo/uo2fo` 舍入档。**275 由 193→275、01 册 33→38、40 trace 12→40**。代表例：`cs.eq_rrrr_rd`、`sc.*` 12 例、`shl/rol/shr.*orrr`、`rev.*`、`ldm.*`、`escape_ciii_cfx`、`ftcls/focls`、`io2fo/uo2fo` 全绿。
**新发现/坑**：① scoreboard 释放点必须在 **EX 出口**且按指令类过滤——纯 `!wbEn` 会在 load 写回前清掉它的目的位（临时 printf 取证：boot 破坏的全部 3838 次清理都是 `ld.o` 写 rd6）；② `lr` 的架构目的是 `srcAIdx`（表里 `dst0` 是占位），且它读回旧值做窄合并；③ `rd0/rb0` 的写被丢弃，不得为它们记忙位；④ UNDI 位图必须与 wuming 的 QFC/子表位图一致（源 `contracts/opcodes.yaml`）；⑤ 取指异常要发一条 `exc` 合成 entry 走精确异常，不能用「halt」结束仿真；⑥ 取指异常的目标 IP 在窗口外，不影响 trace；但**出错多元素访存指令的部分写回值不是架构量**，trace 两侧仅对 `ldm./stm.` 的 exc 记录投影置空 `dst/val`（其余 exc 记录与 `exc` 全部严格比）。⑦ 释放块必须排在 ID 记账**之前**（Chisel 后连）：块写只查起始槽，同拍覆盖同一寄存器时须让年轻写者胜出。
**遗留问题**：无（KNOWN-RED 清零）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 普通指令目的 scoreboard 缺失（RAW 读陈旧） | ✅已修 | `WuqingCore` 加 4×64 `nbusy` 位表 + WAW 互锁 + RA 写停顿 | `set.zw rb4; or.w rb4` 链得 `0xffffff000000`；smoke 前进了 229 条 app 记录 |
| `retD1..D4` 未按 `isRet` 门控 | ✅已修 | `WuqingExecute` 四条判定加 `isRet` | hmon `jump [rb0,1280]` 由落 +4 变为跳 0x500（EX dbg 打印 `redir=1 next=0x500`） |
| MEM 辅助读口缺 0 寄存器语义 | ✅已修 | `WuqingMemory` `auxVal`（`rb0`=IP/`ra0`/`rd0`） | 默认返回地址由 0x10 变为 `trap+4`，hmon 正常 escape 回 power stub |
| `andn.w` 误用 `~srcB` | ✅已修 | `WuqingExecute` ANDN 按 `immKind==IMMU16` 走 wyde 通道 | tohost 命令字由 0 变为 `0xff00ffffffff0140`，`WumingSemi` 开始应答 |
| `WuqingRas.phys` 6 位截断 | ✅已修 | `+&` 扩 1 位 | 首压不再同时报 `ra1/ra2`，`ld.o ra1/ra2` 的 dst 与 golden 一致 |
| `C1` 首压推进隐藏基址 | ✅已修 | `WuqingRas` `pushInPlace` | 与 wuming 环形约定一致（trace dst 集合逐条相同） |
| `D4b`/WB `setMrptr` | ✅已修 | `WuqingMemory` D4b 分支 + `WuqingWriteback` 认 `MemToWb.setMrptr/setRacnt` | 检查点 19 由红转绿（app 继续到 0x31xx） |
| `cause_info` 非指令编码 | ✅已修 | `WuqingMemory`/`WuqingExecute` trap/CFXREG/CFXESC=inst，CFXPERM=ip | 与 `spec/DADAO-12 §3.5` 及 wuming 记录字段一致 |
| 重定向未清 scoreboard 位 ⇒ 首条异常后 ID 永久停等 | ✅已修 | `WuqingCore` 重定向即整表清零 | 含 `trap`/fault 的镜像由挂死转为继续（275 由 116→137） |
| 前端排空计数漂移 ⇒ 前端停取指 | ✅已修 | `WuqingFrontend` 独立 `inflight` + 单条赋值 + `drain := inflight - respValid` | `power` 的 hmon 拷贝循环不再挂死 |
| 40 例 trace 批未跑 | ✅已跑 | `run_images.py --plusarg +verbose --plusarg +trace-field=1` + `rtl_trace.py` + `trace_report.py` | **12/40 PASS**，其余 28 例均给出首分叉 `seq`+字段 |
| `useMdu` 未排除 `ill` ⇒ 多周期非法形态不报异常 | ✅已修 | `WuqingExecute` `useMdu` 加 `!c.ill && !dstRd0Ill && !dstRb0Ill && !rrrrSameIll` | `mul.st_orrr_rd` 214/214 记录 0 mismatch、rc=0/136B |
| scoreboard 位被老写者 drain 误清 | ✅已修 | `WuqingCore` 位表加**写者 `seq` 标签**，drain 只在标签相符时清 | `lr rd2; set.zw rd2; or.w rd2` 值链不再落后一代；275 137→162 |
| 多周期 `done` 同拍取到上一拍捕获寄存器 | ✅已修 | `WuqingMdu` `*Entry.data`/`io.fflags` 未捕获时取单元 live 输出 | FP 桶 16→4；275→165 |
| 块范围判据 6 位 `+` 截断 | ✅已修 | `WuqingExecute` `d0+&blkCount`/`d0+&imm6` | `ldm.sb/st/sw` 转绿；01 册 19→22 |
| 多周期单元输入用 live issue 端口 | ✅已修 | `WuqingMdu` start 锁存 a/b/signed/rem/opWidth | `div.ub` 194/194 0 mismatch、`div.st` 245/245 0 mismatch |
| `stm` 块范围用缺省目的寄存器 | ✅已修 | `WuqingExecute` 用 `c.srcAIdx` | `stm.o_rrri_rd` 964/964 0 mismatch；01 册 22→33 |
| 窄 `shr.s*` 从 bit63 符号扩展 / 窄 `rol` 越界 | ✅已修 | `WuqingExecute` 先按宽度符号扩展、按掩码旋转 | 08/09/10 各由 8 红降到 6 红；275 187→193 |
| 40 例 trace / Minor 需用最终二进制重跑 | ⏸延后 | — | 完成区遗留⑥ |
| 注入段 / 028-030 回归未跑 | ⏸延后 | `run.sh --inject`、`phase-reg` 已写 | 完成区遗留⑧ |
| 01 册与全批仍红 159 例 | ⏸延后 | 已定位首个根因（`ld.o_rrii_ra` 检查点 19 后挂死） | 待按 `compare_trace.py` 字段 diff 继续 |

**判决**：累计修 17 类真缺陷，275 由 116→**193**、01 册 14→**33**、trace 0→12（`mul.st`/`div.st`/`ldm.o`/`stm.o` 均 0 mismatch）；剩余 82 例（`ldm` 目的子例 5、移位/rev/ext/clmul 24、`cs.*`14、`sc.*`13、control-flow 14、其余 12）按桶登记 KNOWN-RED 并给出下一条命令；注入段、028/030 回归、40 例/Minor 用最终二进制重跑仍待做——状态 `待验收`，由主会话决定是否续派。

#### 第 1 轮 reviewer 验收

**重跑（本人执行，仓库根；证据 = 运行期证据目录内的 `run.sh`）**
- `bash 运行期证据目录内的 run.sh --inject` → `=== summary: pass=42 fail=0 ===`、`RC=0`；其中 275 逐槽 `failures=0`、01 册 38/38、trace `cases_total=40 cases_failed=0`、Minor 比值 40/40、030 定向 176/0、028 static 2894/0、译码表再生 diff=0、注入 `field=val` FAIL → `cp`+md5（`14471938…`）还原回绿。
- 主工作树执行 → `refusing to run in the main worktree` **rc=2**。
- 抽样 26 例（`atomic_rmw`/`br.*`/`cs.*`/`sc.*`/`ldm`/`stm`/`ftcls`/`io2fo`/`uo2fo`/`focls`/`undi_reserved` 等）双侧独立重跑 → `compare_signatures: 26 images, 0 failing` rc=0，且与工程师记录逐槽相同；golden=`WumingTinyTraceConfig`（md5 `9c3e9403…`）vs dut=`WuqingTinyTraceConfig`（`175f280a…`），非同源自比。
- 独立注入（只改 golden 副本）：改 `val` → rc=1、`field=val`（seq/pc/insn 定位）；只改 `exc.cause` → rc=1、`field=exc` ⇒ `exc` 严格比成立。
- 去投影后双侧严格比 40 例：仅 2 处 `ldm` 故障记录 `val` 不同（`DADAO-12` §5「部分生效」允许 ⇒ 非架构量），`pc/insn/id/dst/exc` 全等 ⇒ 投影未掩盖其它差异。
- 030 定向我复跑 `SUMMARY pass=176 fail=0`，输出与工程师逐行相同；028 `static` 2894/0、译码表再生 diff=0 我复跑 rc=0。
- 私有源树口径 `check_patch_tree.py` → rc=0 `13 patch set(s), 519 patches OK`；`--source-state` chipyard `OK … content=OK`。
- 030 期望 5 条逐条核对均有依据：`rev.o` 输入 0x3f→k=8（`SimRISC-04` §2.2.1 `encode_onehot`，期望值未变）、`MemRAS racnt` 1→0（`SimRISC-00` D4b count==1 不置 RACNT）、ILLI→UNDI `0x200`（contract-isa §13.5 全零字⇒UNDI）、`trap info` 0x23→`0x7f0c0023`（contract-see CFXTRAP info=指令编码）、`io2fo` 免数 0→1（`SimRISC-00` §1.1 六档 one-hot，期望值未变）；检查项 176 前后一致、无断言删除 ⇒ **非弱化**（tb 属 030 运行期证据，非仓库文件）。

**阻断（2 条，最小修法）**
1. **门控**：`make check-component-changelog` **rc=2** —— chipyard ④ `10 节 M[13,14,16,17,18,19,20,22,23,21]，节序严格递增=False`：`## M21` 被追加在 `## M23` 之后（基线 9 节递增＝绿）。修：整节移到 `## M20` 与 `## M22` 之间，重跑该门控 rc=0。
2. **代码行为**：`WuqingCore.scala` 的 EX 出口释放块排在 ID 记账块**之后**（Chisel 后连语义 ⇒ 同拍时释放胜出）。`cs.*`（条件假）后紧跟覆盖同一寄存器的块写（`ldm`/块复制/`ftcls`；`dstBusy` 只查起始槽）时，年轻写者刚置的忙位被清，与块内注释「a later writer's bit is never touched」矛盾（源码顺序推演，未做运行期复现）。修：整块上移到 `when(idFire && idBusyCtrl.wbEn)` 之前，重导出 `WuqingCore.scala.patch` 并重跑 `run.sh`。

**必改（证据真实性）**：完成区「id 6607、front 122」本任务未重跑（为 028/030 的 12-10 日志），而本件改了 `WuqingId`/`WuqingFrontend` 补丁 ⇒ 删该两数或补跑后再写。

**非阻断 finding**：① `run.sh` 的 shared-wuming 段只查 rc（`run_images.py` 恒返 0）近恒真，建议改成 shared vs private 签名比对；② 投影作用于**全部** exc 记录（202/81067）而非仅多元素访存，建议收窄；③ 共享源树口径 `make check-patch-tree` rc=2（34 problem：gem5/llvm/buildroot 为基线既有，chipyard 24＝本件 12 补丁尚未进共享树，合入后消）。

**约束核验**：`spec/`、`contracts/`、`.tao/contracts/` 0 改；12 份补丁全在 `series`、changelog 已追加；完成区 9 行（≤30）、第 2 轮自审 23 行（≤40）、任务书无运行期路径；审前/审后 `git status -uall` 与 14 个文件 md5 逐行相同、无 `.preinject` 残留；未提交、未 push。

**判决**：Needs Revision —— 阻断 1（门控 rc=2，可复现）与阻断 2（代码行为）；其余验收项在我自己的重跑下全部通过。

#### 第 2 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 条件写 `cs.*` 为假时 scoreboard 位不释放 ⇒ 后续读该寄存器死锁 | ✅已修 | `WuqingCore` 在 EX 出口（`mem.io.in.fire`）按 `alu===CND && !wbEn` + tag 释放；数据先行用临时 printf 确认 boot 破坏全部由 `ld.o` 的 rd6 提前清引起（3838 次） | `cs.eq/ne/n/p/z` 5 例 rc=0、签名 0 mismatch |
| `lr` 的架构目的是 `srcAIdx`，记账/WAW 却用占位 `dst0` ⇒ 后续 `sc` 读到陈旧寄存器 | ✅已修 | `idWrDst0 = Mux(mem===LR, srcAIdx, dst0)` 用于置位与 `dstBusy` | `sc.*` 12 例、275 转绿 |
| `rd0`/`rb0` 的写被丢弃却仍记忙位（`cfx2rd …, rd0` 永久停等） | ✅已修 | `droppedDst` 跳过 0 号槽；块范围置位同样跳过 | `cfx2rd_crrr_cfx` rc=0/176B |
| `orrr` 移位量误做 `< width` ILLI 且未按宽度取模 | ✅已修 | `shamtOk = srcBValid || shamtRaw<widthBits`；`shamt = raw & (widthBits-1)` | `shl/rol/shr.{b,w,t,o}orrr` 全绿 |
| `ext` 的 `hd+1` 在 hd=63 截断为 0（整字复制返回 0） | ✅已修 | `extStart +& 1.U` | `ext.*` 4 例 rc=0 |
| `rev.<size>` 只做按宽度的字节反转、忽略 k | ✅已修 | 按 S 位块内 k 位单元倒序重建；k 非 one-hot 或 ≥S ⇒ ILLI | `rev.{b,w,t,o}` 4 例 rc=0 |
| 块复制（`rd2rd/rb2rb/rd2rf/rf2rf`）缺源/目的范围检查；`blkCopy` 误吞 `ldm/stm` | ✅已修 | 补 `blkCopyRange`；`blkCopy` 需 `mem===NONE` | `rd2rd/rb2rb/rd2rf/rf2rf` rc=0 |
| `ldm` 越界只比 RD bank、且漏查基址；RF/RA 起始 0 被误判 ILLI | ✅已修 | 同 bank + 基址/索引都查；仅 `rd0/rb0` 起始 ILLI | `ldm.o_{ra,rb,rf}`、`ldm.t_rf`、`stm.o_rb` rc=0/签名一致 |
| `ftcls/focls` 只查目的窗口、不查 rf 源窗口 | ✅已修 | `fpClassIll` 加 `srcAIdx +& imm6 > 64` | 2 例 rc=0 |
| 目的 `rf0` 的 `cs.*-rf`/`rf2rf` 未判 ILLI | ✅已修 | `dstRf0Ill`（例外 `ld/ldm/rd2rf/set.w`） | `cs.*_rf` 3 例转绿 |
| `set.w rf0` 刚落队时下一条 `st.o rf0` 读到旧舍入模式 | ✅已修 | `WuqingId.readValue` 的 rf0 也走同拍 WB 旁路 | `set.w_rwii_rf`、`ldm.t_rrri_rf` trace 0 mismatch |
| 取指异常被当作 halt 结束仿真（`br`/`jump` 越界、`trap` 后挂死） | ✅已修 | `WuqingFrontend` 在故障 IP 发 `exc=IALIGN/BUS` 合成 entry；`WuqingCore` 去掉 fetch-exc halt | `br.z/br.eq/call/jump/ret`、`escape_ciii_cfx` rc=0 |
| 保留编码误报 ILLI（`0x00000000`） | ✅已修 | `WuqingDecode` 加 QFC/子表保留位图与 `ctrl.undi`，EX 报 UNDI | `undi_reserved`、`br.eq` 转绿 |
| `fence`/`swym` SBZ、`trap`/`escape` 的未实现 cfx、`cfx2rd rd0` | ✅已修 | `fenceIll`/`swymIll`；trap/escape 未实现 ⇒ ILLI；`dstRd0Ill` 排除 cfx2rd | `fence/swym/trap*/escape` rc=0 |
| `io2fo`/`uo2fo` 误标 exact SBZ（应为六档舍入） | ✅已修 | `WuqingFpDecode` 改 `rounded` | `io2fo/uo2fo` rc=0；`it2fo/ut2fo` 仍 SBZ |
| 40 例 trace 对「出错多元素访存」的部分写值做严格比 | ✅已修 | `rtl_trace.py` 两侧仅对 `ldm./stm.` 的 exc 记录投影 `dst/val` 为空（部分生效非架构量；reviewer 后收窄） | 40/40、`cases_failed=0` |
| 030 定向回归 5 条陈旧期望与本次修正语义冲突 | ✅已修 | `tb_pipe030.cpp` 更新 `rev.o` k=8、D4b RACNT=0、UNDI、cause_info=指令编码、`io2fo` 六档 | 030 定向 176/0 |

**判决**：27 条 finding 全部 ✅已修（含数据先行定位），275/275、01 册 38/38、trace 40/40、030 176/0、028 2894/0、私有树 patch tree 0 problem；注入段与最终 run 由本轮收尾重跑，状态 `待验收`。

#### 第 2 轮 engineer 返工（回应 reviewer Needs Revision）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 阻断 1：changelog `## M21` 在 `## M23` 之后，门控 rc=2 | ✅已修 | 整节移到 `## M20` 与 `## M22` 之间（节内日期升序不变） | `make check-component-changelog` **rc=0** |
| 阻断 2：EX 释放块在 ID 记账之后，同拍清掉年轻块写者的位 | ✅已修 | 释放块整体上移到 `when(idFire && idBusyCtrl.wbEn)` 之前并注明 Chisel 后连语义；私有树 amend 后重导出补丁 | 私有树 HEAD `3412b74`（base+1、干净、`content=OK`）；重跑 `run.sh` 全量 |
| 必改：028 `id`/`front` 沿用旧日志 | ✅已跑 | 用当前补丁集私有树 emit `WuqingIdHarness`/`WuqingFrontHarness` 并重建 bench；028 front 的 3 组取指异常期望按本件「合成异常 entry」更新（新增 fault-entry/ip 断言，未删断言） | **id 6607/0、front 125/0**（运行期证据目录 `idfront.sh`） |
| 非阻断①：shared-wuming 只查 rc（近恒真） | ✅已修 | 增加 shared 与 private wuming 的逐例 `rc`+`slots` 比对（3 例） | `run.sh` 该检查 PASS |
| 非阻断②：异常投影作用于全部 exc 记录 | ✅已修 | 收窄为仅 `ldm.`/`stm.` 的 exc 记录置空 `dst/val`，其余 exc 记录严格比 | trace 仍 40/40、`cases_failed=0` |

**判决**：2 条阻断 + 必改项 + 2 条非阻断全部处置；默认段与 `--inject` 全量重跑结果见完成区，`**状态**` 改回 `待验收`。

#### 第 2 轮 reviewer 验收

**重跑（本人执行，仓库根；证据 = 运行期证据目录内的 `run.sh`、`idfront.sh`）**
- `bash 运行期证据目录内的 run.sh --inject` → `=== summary: pass=43 fail=0 ===`、`RC=0`：275 逐槽 `failures=0`（extra 0）、01 册 38/38、trace `cases_total=40 cases_failed=0`（比值 40/40）、`shared-vs-private wuming: 3 images, 0 differ`、030 定向 176/0、028 static 2894/0、表再生 diff=0、注入 `field=val`(seq1260) FAIL → `cp`+md5（`f9af4fb4…`）还原回绿；主工作树执行 rc=2。
- `bash 运行期证据目录内的 idfront.sh` → `emit rc=0 / build rc=0`、**front `pass=125 fail=0`**、**id `pass=6607 fail=0`**、`IDFRONT_RC=0`（当前补丁集私有树现场 emit + 重建 bench，非沿用旧日志）。
- 抽 5 例（`ldm.o_rrri_ra`/`ldm.o_rrri_rd`/`trap_ciii_cfx`/`cs.eq_rrrr_rd`/`atomic_rmw`）双侧独立重跑 → `5 images, 0 failing` rc=0，且与工程师记录逐槽相同；golden=`WumingTinyTraceConfig`（`9c3e9403…`）vs dut=`WuqingTinyTraceConfig`（`175f280a…`），非同源。
- 独立注入（只改 golden 副本）：改 `exc.cause` → **rc=1、`field=exc`**（seq/pc/insn 定位）；改非 exc 记录 `val` → rc=1、`field=val`；未改副本 rc=0。
- 投影收窄核验：40 例窗口内 17185 条记录、158 条 exc；`ldm./stm.` 的 exc 记录 `dst` 已置空（投影仍生效），非 `ldm./stm.` 的 exc 记录 `dst/val` 保留并**参与比对**，双侧逐字段（含 `exc` 四元组）**0 mismatch**。
- 现场门控：`check-component-changelog` **rc=0**（节序 M13…M20,21,22,23 递增）、`check-no-residue` rc=0、`check-dirs` rc=0、`check-knowledge-refs`（写入本记录后重跑）rc=0；私有源树 `check_patch_tree.py` **rc=0、`13 patch set(s), 519 patches OK`**，`--source-state` chipyard `OK HEAD=3412b741c175 count=1 clean=True content=OK`。

**阻断 1 已修（复现）**：`## M21` 位于 `## M20` 与 `## M22` 之间，门控 rc=0。
**阻断 2 已修（读源确认）**：`WuqingCore.scala` EX 出口释放块（补丁 321–346 行 / 私有树 331 行）**在** `when(idFire && idBusyCtrl.wbEn)`（351 / 345 行）**之前**，并注明 Chisel 后连语义 ⇒ 同拍时年轻块写者胜出。
**必改已办**：028 `id`/`front` 用当前补丁集现场重跑（`6607/0`、`125/0`）；front 由 122→125 现场计数核对为 115+5+5，4 条 fault-entry 断言均为具体等值断言（`fault entry delivered`=1、`fault entry ip`=故障 IP），无恒真、无重复计数。

**非阻断 finding**：① `m21-chipyard-028/check.py` 被本任务改写（03:59）且未留改前副本，122→125 只能按上述现场计数 + 代码审阅核（净 +3，与「未删断言」自洽）；建议下次改他任务证据先留 `.bak`；② 共享源树口径 `make check-patch-tree` rc=2（34 problem：chipyard 24＝本件 12 补丁尚未进共享树，llvm/buildroot 为基线既有，合入后消）。

**约束核验**：`spec/`、`contracts/`、`.tao/contracts/`、`tools/` 0 改；14 文件与审前快照逐行相同、md5 逐项相同；补丁无 `TODO/XXX/3838` 残留，Core 的 printf 全为 trace/plusarg 门控；无 `.preinject` 残留、源树 md5 与备份相等；完成区 9 行（≤30）、第 2 轮自审 25 行（≤40）、任务书无运行期路径；未提交、未 push。

**判决**：Accepted —— 两条阻断与必改项均在我自己的重跑下复现为已修，其余验收项全部通过。
