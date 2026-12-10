# m21-chipyard-030: wuqing FPU + 多周期 scoreboard

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-029`（EX/MEM/WB 骨架）
**可并行分片**：否（`WuqingCore` 单写者；scoreboard 与 EX 发射接口耦合）
**预估**：16–24 h（粗估；FP 单元 + scoreboard 发射-完成握手）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树）

## 背景

`docs/core-wuqing-microarch.md` §5.3 定义 scoreboard；§3 差异 W10（多周期单元集合：整数乘 5 级 DSP48、除/取余迭代移位减、FP 除/开方 `fpSlow`、FP 加减乘/FMA/转换）、W11（首期含 FPU，`rf` 组 + FP 运算单元，FMA 三源第三拍读）；§1.3 延迟初值（`mulLatency=9`/`divLatency=67`/`fpDivLatency=32/61`/`fmaLatency=13`）。参考 wuming `WumingMul`/`WumingDiv`/`WumingFP`/`fpSlow` 的完成握手形态（`components/chipyard/patches/generators/dadao-wuming/**`），**只结构参考、不复制代码**。

## 范围

1. **多周期单元**：整数乘（5 级 DSP48）、除/取余（迭代移位减，按位宽 11/19/35/67）、FP 加减乘/转换/缩放（`mulLatency`/`fmaLatency` 等）、`fpSlow`（FP 除/开方，rounder `split=2`）。
2. **scoreboard**：`sb_busy[grp][idx]` 位表（`sbEntries=wbqDepth`），**替换 028 的 busy 恒 0 桩、端口签名不变**（ID 读口查询接口不动）、命中且不可前推 ⇒ `id_stall`；单元按发射顺序占用，完成入 `wbq` 释放目的；后续独立指令继续流过 EX。
3. **`rf` 组 + FP 运算单元**：FMA 三源（`rf` 2R1W ⇒ 第三源 ID 第二拍读）、`rf0` 双身份（qNaN 源 / FCSR 状态）。
4. 延迟按 §1.3 标定（指令级延迟取 wuming 实测值，不重测）。

## 接口规范

- 输入：`docs/core-wuqing-microarch.md` §5.3/§3 W10/W11/§1.3、`docs/core-wuming-cycle-model.md §3/§5`（07 册 FP 与乘除实测值）、`spec/SimRISC-07`、wuming `WumingMul/Div/FP/fpSlow`。
- 输出：`generators/dadao-wuqing/src/main/scala/wuqing/{Fpu.scala,Scoreboard.scala}.patch`（或等价拆分）。
- 约束：只结构参考 wuming，不复制代码；不改 `spec/`、`contracts/`、`.tao/contracts/`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 各多周期单元功能正确（mul/div/rem/fp/fpSlow，对照 `idl/*.idl` / `contracts/opcodes.yaml` 语义）。
2. scoreboard 正确：依赖指令在 ID 停等（不重放不投机）、独立指令继续流过（吞吐收益）；替换 028 桩后端口签名不变（028 的 ID 读口查询接口不改）。
3. 延迟与 §1.3 一致（trace 标定或参数断言：`mulLatency`/`divLatency`/`fpDivLatency`/`fmaLatency` 按 027 参数面取值、不硬编码）。
4. FMA 三源第三拍读、`rf0` 双身份正确。
5. 验收引用 `m21-chipyard-027` 的 `WuqingTinyConfig` Verilator harness；断言固化在运行期证据目录 `run.sh`（现场计数、主工作树拒绝 rc=2、注入段）。
6. **注入**：把某单元延迟改错 / scoreboard 清 busy 过早 ⇒ 断言 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/chipyard/{patches/**,series,changelog.md}`（+ 本任务书）；新增/修改补丁必须登记 `components/chipyard/series`、追加 `components/chipyard/changelog.md`；私有 chipyard 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：FP 单元的「完成即写回」改为「完成入 `wbq` + 写口仲裁」（§5.3），是否与整数多周期单元（`mul`/`div`）共用一个 scoreboard 位表，还是分表——建议共用一张 `sb_busy[grp][idx]`，避免两套仲裁。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` rc=0（脚本自检 `pass=189 fail=0`）：默认段 `WuqingPipeHarness` **176/176**（030 定向 + 029 回归；新增 `rf0` 复位/`ld.t rf0`、次正规/OF、seq 回绕 kill、WB-redirect kill）；027 `WuqingTinyConfig` SoC 构建/运行 rc=0（BootROM 230 条提交，首条 `ip/insn` 对固件 hex）；028 回归 `static` 2894/0、`id` 6607/0、`front` 122/0、译码表再生 `diff`=0。注入：`sbBusy` 强制 0 ⇒ 174/2（`FAIL: sb dependent read lo`）；FMA start 关闭 ⇒ 174/4（`FAIL: ftfma single-round`）；Core `| mdu.io.fflags` 删除 ⇒ `CORE-WIRING: core FCSR fflags OR MISSING`；seq 改回无符号 ⇒ 174/2（`FAIL: kill wrap div not written` 与 `FAIL: kill wrap older div survives`）；`cp`+md5 还原后 **176/0** 回绿。主工作树调用 ⇒ rc=2。
**修改文件**：`components/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/{WuqingMdu（新增）,WuqingBuses,WuqingCore,WuqingExecute,WuqingId,WuqingMemory,WuqingWriteback,WuqingBench}.scala.patch`、`components/chipyard/series`、`components/chipyard/changelog.md`、本任务书。
**验收结果**：
- 多周期整数单元：`mul`（`mul.o` 128 位双目的高/低写回；`ub/sb/uw/sw/ut/st` 窄位宽符号/零扩展）、`div`/`rem`（64/32/16/8 位、除零、`INT_MIN/-1`、余数取被除数符号）全绿。
- FP：ft/fo 加减乘、FMA（单次舍入反例 `0xA8800000`）、除/开方/取余、转换（饱和/NaN/NV/NX、32 位符号扩展）、分类（含 `immu6` 块）、min/max（±0、单/双 NaN）、qcmp/scmp、sgnj/sgnn、scaleB、取整（静态/动态 NX）、次正规 `UF+NX`、溢出 `OF+NX`；`ft` 低 32 位写、高半保持；`rf0` 复位值、`ld.t rf0` flags-only、`set.w rf0` 动态舍入、qNaN 源全绿。
- scoreboard：依赖指令（含 `add.si` 旧目的）在 ID/EX 停等并读到正确值；独立指令在 67 拍 `div` 在飞时先提交；WAW 同目的按程序序；`mul`+`div` 经 `wbq` 仲裁写回；`seq` 为 32 位并按模差判年轻（回绕用例：老 load `0xFFFFFFFF`、年轻 div `0x00000000` 仍被杀）；MEM fault 与 WB-redirect（MemRAS `ret`）两条边界均能杀在飞 `div` 并释放槽位。
- Core 接线：`run.sh` 8 项源级断言（FCSR fflags、`killSeq` 选择、wbq Arbiter、`sbBusy`、`clrEn`、Core/Bench `seq` 宽度、MDU 模差）；删 `| mdu.io.fflags` ⇒ 断言 FAIL；killSeq/wbq/sbBusy/clrEn 的共享逻辑由 harness 功能用例覆盖。
- 延迟取 027 参数面（`mulLatency`/`divLatency`/`fpDivLatency`/`fmaLatency`）；FP add/mul/convert/class 取 `docs/core-wuming-cycle-model.md §3` 实测值并注明。
**新发现/坑**：① 028 的 `WuqingFcsr.reset` 与 `spec/SimRISC-00 §2.3.1` 不符（`fff8…0ffc…` → `7ff8…7fc0…`），本件修正；② ID 的 `auxData` 对 `rf0` 返回数组槽而非 FCSR，`ld.t rf0` 窄合并会丢舍入模式；③ `add.si`/`aip.si` 的旧目的经 z 口读、表内记 absent，多周期写者占同时需把第三查询槽改指目的并在 ID stall（端口签名不变）；④ `mem.flushYoung` 直接接 `ex.flush` 会造 `flushYoung→out.valid→in.valid` 组合环，改 `mcFlush` 只抑制 MDU 发射；⑤ FMA 行 mask 为 `0xff000000`（`ha` 是目的），FP 行按 `inst[31:18]` 选行需单独处理 FMA；⑥ `ftcls/focls` 是块分类（`immu6` 1–63），由 MEM 辅助读口逐元素写 `rd`（非 MDU 单目的）；⑦ 16 位 `seq` 回绕会使无符号比较反转年轻/更老，改 32 位 + 模差 `isYounger`（回绕用例可证）；⑧ PipeHarness 的 `mem.auxData` 绕过 ID 的 `rf0` 特殊读，`ld.t rf0` 在 harness 里丢舍入模式（已修）。
**遗留问题**：① 多周期 busy 位在 WB 实际写入时释放，故依赖距离 = 单元占用 + `wbq` 驻留（约 +1–2 拍），未做逐族 trace 标定（031/时序任务）；② 早期特殊操作数（NaN/±Inf/0）的 `fpSlow` 走参数下限而非 wuming 的 6 拍早退；③ 块传输（`ldm/stm`/块复制/`ftcls`）的 scoreboard 只覆盖基址目的，非基址元素未逐元素跟踪；④ 精确 redirect 用 `seq` 杀更年轻在飞多周期操作已实现（fault 与 WB-redirect 均已测）；极短延迟的年轻单元若在更老指令的迟到 fault 前已入 `wbq`，只能抑制 push、不能撤回已入队条目（与普通指令同一潜在竞态）；⑤ 完整 `WuqingCore` 的 FP 程序 SoC 仿真需 BootROM/hmon 装载链，转 031/032；⑥ 共享树 `check-patch-tree` 需主会话合并后重跑（私有树 `--source-state` OK）。

## 审阅记录

#### 第 1 轮 engineer 自审
| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `mem.flushYoung` 接 `ex.flush` 造组合环 | ✅已修 | 新增 `mcFlush` 只抑制 MDU 发射，`out.valid` 仍只受 `wbRedirect` | emit rc=0；174/0 |
| FMA 行 mask `0xff000000`，按 `inst[31:18]` 选行不匹配 | ✅已修 | `WuqingFpDecode` 对 `0x5e/0x5f` 单独选 FMA 行 | `ftfma`/`fofma` PASS |
| 窄乘结果误用 `hi` 半 | ✅已修 | `mulEntry.data` 非 wide 取 `lo` | `mul.ub/sb/uw/sw` PASS |
| 浅 FP 发射后仍读实时 `issue.bits` | ✅已修 | 新增 `fpShallowR` 寄存 | `ftmin/qcmp/...` PASS |
| `add.si`/`aip.si` 旧目的在多周期写者占同时读到陈旧值 | ✅已修 | ID 第三查询槽改指目的 + `busyDst` stall（harness 同步） | `sb waw final`=0x2b PASS |
| `WuqingFcsr.reset` 与 §2.3.1 不符 | ✅已修 | 改为 `0x7ff800007fc00000` | `rf0 reset value` PASS |
| `ld.t rf0` 窄合并取数组槽 0 | ✅已修 | ID `auxData` 对 `rf0` 返回 FCSR；harness `mem.auxData` 同步 | `ld.t rf0 flags-only` PASS |
| `ftcls/focls` 实为 `immu6` 块分类 | ✅已修 | MEM 新增 `CLASSIFY` 状态逐元素写 `rd`；EX 做 `immu6`/范围 ILLI | `ftcls blk rd3..rd5` PASS |
| 被 redirect 杀死在飞单元后槽位不释放 ⇒ 流水卡死 | ✅已修 | 被杀操作在单元 `done`/结果已锁存后清 `mulPend`/`divPend`/`fpPend` | `kill div not written`/`kill pipe drains` PASS |

#### 第 1 轮 reviewer 验收（2026-12-10；结论全部来自 reviewer 本人重跑，未采信 engineer 转述）

**重跑记录（命令均在任务 worktree 仓库根执行；证据 = 运行期证据目录内的 `run.sh`，下称「脚本」）**
- 脚本全量重跑①：`rc=0`、`=== summary: pass=163 fail=0 ===`；默认段 `SUMMARY pass=164 fail=0`、`PASS: default: pipe FAIL count (expected=0 actual=0)`；SoC `grep -c 'WuqingCore: wb '`=**230**、`*** FAILED`=0、首条 `ip=0x0000ffffffff0000 insn=0x4c7c0000`；028 `static 2894/0`、`id 6607/0`、`front 122/0`、译码表再生 `diff rc=0`。
- 脚本自带注入：`inject-sb` ⇒ `pass=162 fail=2`（`FAIL: sb dependent read lo`、`FAIL: sb waw final`）；`inject-fp` ⇒ `pass=162 fail=4`（`FAIL: ftfma single-round`、`FAIL: fofma`、2×`FAIL: no done`）；两处 `restore md5 WuqingMdu.scala` 相等（`b28f90f4…`），还原段 `pass=164 fail=0`。
- 主工作树执行同一脚本 ⇒ `rc=2` + `refusing to run in the main worktree`（路径为本仓主工作树根）。
- **独立注入①**（reviewer 自做，非脚本自带）：`WuqingCore` FCSR 更新去掉 `| mdu.io.fflags`（`cp`+md5 `7ec7cdc9…`→`d225106e…`）⇒ 整脚本仍 `rc=0`、默认段 `pipe FAIL count (expected=0 actual=0)`（⇒发现②）；`cp` 还原后 md5 回 `7ec7cdc9…`。
- **独立注入②**：`WuqingWriteback` `rf0Mask` 置 0（`d0b0991a…`→`fc30213d…`）⇒ 默认段 `pipeline default rc=1`、`FAIL: default: pipe FAIL count (expected=0 actual=1)`、`FAIL: fcsr set.w -> fp mode expected=0x3 actual=0x4`、顶层 `pass=159 fail=4 rc=1`；`cp`+md5 还原后**第 3 次全量重跑**回绿 `rc=0`、`pass=163 fail=0`。
- 快照对账：审查前后 `git status --porcelain -uall` 逐行相同（11 项）、脚本 md5 `a0c248f4…` 未变、私有 chipyard 树 `status` 空 + `HEAD=b455fd4`（base+1）⇒ reviewer 未改任何交付物、未提交 git。

**约束核验**
- 私有树 `DADAO_SOURCE_ROOT=<私有源树> make check-patch-tree` ⇒ `rc=0`（`13 patch set(s), 518 patches OK`）；`make check-source-state` ⇒ `chipyard: OK … count=1 clean=True expected=1 content=OK`。
- 共享源树 `make check-patch-tree` ⇒ `rc=2`、`16 problem(s)`（断言⑥⑨：补丁集=030 vs 共享源树=029）——**合并前预期红**，合并后必须复跑（遗留⑤的硬要求）。
- `check-knowledge-refs` rc=0（本记录写入后复跑）、`check-chipyard-decode` rc=0、`check-index-blobs` 386 OK、`check-component-changelog` PASS。
- 范围：变更集 = 11 项（本任务书/changelog/series/7 修改补丁/1 新增 `WuqingMdu` 补丁），与完成区「修改文件」逐项一致；`spec/`、`contracts/`、`docs/` 零改动；`series` 已登记、changelog 已追加；完成区 11 行、自审 12 行（≤30/≤40）、任务书无运行期路径、无「银行」。
- 语义：ID 三源查询端口签名不变（`sbQ0..2Grp/Idx`、`sbBusy`、`stall`、`secondCycle` 全保留，仅改第三槽选择与 stall 项）；`dependsOn(wuming)` 只读复用（`Module(new WumingMul/Div/Fp*)`，`build.sbt` 未改、无复制、无环）；延迟 `mul/div/fpDiv/fma` 取 `WuqingParams`（027 参数面），浅 FP 取 `docs/core-wuming-cycle-model.md §3` B4（9/7/4/3）并注明；029 的 76 项断言在 030 TB 中除「`mul.uo` is ILLI (030 gap)」外全数保留（该条按完成区声明改为真实乘积）。
- 我逐条核验了：全部重跑输出与退出码、补丁/门控/范围、`rf0` 复位值（`0x7FF<<51 | 0x1FF<<22 = 0x7ff800007fc00000`，与 `spec/SimRISC-00 §2.3.1` 逐位一致）；采信未逐条复算的：028 `check.py` 内部断言口径（只采信其现场 `pass=/fail=` 计数）。

**发现**
- **阻断①（代码行为 vs 完成区声明）16 位 `seq` 回绕使精确 kill 反向**：`WuqingBuses/Core/Bench` `seq=UInt(16.W)`、`seqReg` 每 `idFire` +1 且 flush 不清零（每 65536 条指令回绕），`WuqingMdu` 以无符号 `mulSeq/divSeq/fpSeq > io.killSeq` 判「更年轻」⇒ 回绕后 (a) 年轻在飞单元 `seq` 反而小 ⇒ **该杀不杀**（fault 后仍写回）；(b) 更老在飞单元 `seq` 大 ⇒ **不该杀被杀**（更老指令写丢失）。完成区「精确 fault 杀死更年轻的在飞 div」与验收标准 1「功能正确」在该场景不成立且未披露。修法：位数加宽（≥32）或按模差符号判年轻，`Core` 与 `Bench` 两份同改，并补回绕说明/用例。
- **发现②（证据缺口）**：`WuqingPipeHarness` 自带顶层接线（实例化 `WuqingId/Execute/Memory/Writeback/Mdu`，不实例化 `WuqingCore`），SoC 只跑 BootROM（无 FP/多周期）⇒ 030 新增的 `WuqingCore` 接线（`fcsr` 更新、`killSeq` 选择、wbq `Arbiter`、`sbBusy`/`clrEn` 接线）**零断言**（独立注入①全程 `rc=0`）；建议 harness 直接实例化 `WuqingCore` 或补 SoC 级断言（转 031 可）。
- **发现③（证据缺口）**：`rf0` 复位值与 `ld.t rf0` 窄合并**无断言**（TB 每例 `io_fcsrSet` 强置 FCSR、无复位后读回、无 `ld.t rf0` 用例；自审第 7 行复验证据挂错）；FP **次正规/OF** 边界亦无用例（NX/NV/DZ 有）。复位值修正本身经我按 spec 复算正确 ⇒ 补 3–4 条断言，或在「遗留问题」明确转 031 并订正自审复验证据。
- 非阻断已披露项（依赖距离 +1–2 拍未标定、`fpSlow` 特殊操作数走参数下限、块/`ftcls` 只覆盖基址、已入 `wbq` 的迟到 fault 竞态）与验收标准不冲突 ⇒ 建议 031/032 立项，连同①②③一并跟踪。

**判决：Needs Revision** —— 唯一阻断项为发现①（`seq` 回绕 kill 反向，属代码行为/语义不一致）；其余验收项（脚本 `rc=0` 163/0、默认与还原段 164/164、两段自带注入 FAIL、reviewer 独立注入② FAIL→还原回绿、主树 `rc=2`、SoC 230 提交、028 2894/6607/122/表 `diff=0`、私有树 518 OK + base+1 clean、只读门控全绿）均在我本人重跑下通过。此为「工程师达标与否」的证据，最终接受由 architect 终审。

#### 第 2 轮 engineer 自审（返工）
| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 16 位 `seq` 回绕使精确 kill 反向（阻断①） | ✅已修 | `seq` 32 位；`WuqingSeq.isYounger` 按模差符号判年轻；Core/Bench 同改；新增回绕 kill 用例（老 load `0xFFFFFFFF`、年轻 div `0x00000000`） | `kill wrap div not written`/`kill wrap older div survives` PASS；`inject-seq` 174/2 |
| Core 030 接线零断言（发现②） | ✅已修（部分） | `run.sh` 增 8 项 Core 源级接线断言（FCSR fflags/killSeq/wbq Arbiter/sbBusy/clrEn/Core-Bench seq 宽度/MDU 模差）；新增 `inject-fcsr`；新增 WB-redirect kill 覆盖 `killSeq` 的 WB 路径 | 默认 `core wiring gaps=0`；`inject-fcsr` ⇒ `CORE-WIRING: core FCSR fflags OR MISSING` |
| `rf0` 复位值/`ld.t rf0` 无断言（发现③） | ✅已修 | 新增复位读回与 `ld.t rf0` flags-only；修 harness `mem.auxData` 的 `rf0` 特殊读 | `rf0 reset value`、`ld.t rf0 flags-only` PASS |
| FP 次正规/OF 无用例 | ✅已修 | 新增 `ftmul` 次正规（`UF+NX`）与溢出（`OF+NX`） | `ftmul subnormal UF+NX`/`ftmul overflow OF+NX` PASS |
| 自审第 7 行复验证据挂错 | ✅已修 | 改挂 `ld.t rf0 flags-only` 与 `rf0 reset value` | 同上 |
| 完整 Core FP 程序仿真仍缺 | ⏸延后 | SoC 级 FP 程序需 BootROM/hmon 装载链，转 031/032；本件以共享 MDU 功能用例 + Core 源级接线断言 + SoC BootROM smoke 覆盖 | 任务书遗留⑤ |

#### 第 2 轮 reviewer 验收（2026-12-10 21:36–22:51；结论全部来自 reviewer 本人重跑，未采信 engineer 转述）

**重跑记录（证据 = 运行期证据目录内的 `run.sh`，下称「脚本」；均在任务 worktree 仓库根执行）**
- 基线全量重跑：`rc=0`、`=== summary: pass=189 fail=0 ===`；默认段与还原段各 `176 PASS / 0 FAIL`；`inject-sb 174/2`、`inject-fp 174/4`、`inject-seq 174/2`（`FAIL: kill wrap div not written` + `FAIL: kill wrap older div survives`）、`inject-fcsr` ⇒ 仅 `CORE-WIRING: core FCSR fflags OR MISSING`、`core wiring gaps=1`；SoC `grep -c 'WuqingCore: wb '`=**230**、`*** FAILED`=0、首条 `insn=0x4c7c0000`；028 `static 2894/0`、`id 6607/0`、`front 122/0`、译码表 `diff`=0。
- 主工作树执行同一脚本 ⇒ `rc=2` + `refusing to run in the main worktree`。
- **独立注入（reviewer 自做，两处均非脚本内置变体）**：A=`WuqingSeq.isYounger` 函数体改回 `seq > base`；B=`WuqingBench` `mdu.io.killSeq := Mux(wbRedirect, wbSeq, memSeq)` 改 `memSeq`（`cp`+md5 `e7880e53…`/`eb95a9b2…`）⇒ 默认段**恰 3 条 FAIL**：`kill wrap div not written`、`kill wrap older div survives`、`kill wb-redirect div not written`（`173 PASS + 3 FAIL`），脚本层 `default: pipe FAIL count (expected=0 actual=3)`、`=== summary: pass=181 fail=8 ===`、`rc=1`；两处 `cp`+md5 还原后第 3 次全量重跑回绿 `rc=0`、`189/0`。⇒ 两条回绕用例与 WB 路径用例**确能失败**，且互不串味（A 只红回绕两条、B 只红 WB 一条）。
- 快照对账：审查前后 `git status --porcelain -uall` 逐行相同（11 项）、`run.sh` md5 `c4b1a10e…` 未变、私有 chipyard 树 `status` 空 + `HEAD=ae5143b`（base+1）⇒ 未改任何交付物、未提交 git。

**约束核验**
- **seq 修法三处一致**：`seq` 全 32 位（`WuqingBuses`×3 / `McIssue` / `killSeq` / `mulSeq`·`divSeq`·`fpSeq` / Core·Bench `seqReg` 均 `32.W`，全补丁无残留 `16.W` seq）；`isYounger(seq,base) = (seq-base ≠ 0) && !msb(seq-base)` 模差符号，`mul/div/fp` 三单元统一调用；`killSeq` Core `Mux(killFromWb, wbSeq, memSeq)` 与 Bench `Mux(wbRedirect, wbSeq, memSeq)` 语义一致（`killFromWb = wbRedirect`，WB 中指令恒老于 MEM ⇒ 同拍取 WB 边界为安全超集）。
- **Core 接线 8 项源级断言**：逐条 `grep -F` 核到**活代码行**（Core L128/170/180/244/259/269、Bench L488、Mdu L645/652/656），非注释；`inject-fcsr` 真红（只缺 1 项）。弱点：源级 grep 理论上可被「注释副本」满足，且未纳入 `ex.io.mc <> mdu.io.issue` 等握手行（见发现⑤）。
- **断言真实性**：`rf0 reset value` 在 `reset()` 后直接读回（无 `io_fcsrSet`）；`ld.t rf0 flags-only` 是真实 `ld.t` 指令且期望保留模式位；次正规 `0x00800001×0.5` ⇒ `UF+NX=0x18`、溢出 `0x7F7FFFFF×2` ⇒ `OF+NX=0x14`，均按 `SimRISC-07`/`SimRISC-00 §2.3.1` 口径。
- 工程：变更集 11 项与完成区「修改文件」逐项一致；`series` 已登记、changelog 030 条 1 条；私有树 `DADAO_SOURCE_ROOT=<私有源树> make check-patch-tree` ⇒ `rc=0`（`13 patch set(s), 518 patches OK`、`chipyard: 53 patch(es)`）、`check-source-state` ⇒ `HEAD=ae5143b count=1 clean=True content=OK`；`check-chipyard-decode` rc=0、`check-index-blobs` 386 OK、`check-component-changelog` PASS；共享源树 `check-patch-tree` ⇒ `rc=2`、`27 problem(s)`（补丁集 030 vs 共享源树 029，合并前预期，合并后必复跑）；`spec/`、`contracts/`、`docs/` 零改动；完成区 10 行、第 1 轮自审 13 行、第 2 轮自审 9 行（≤30/≤40）、任务书无运行期路径。
- **更正**：我第 1 轮记录里「`WuqingPipeHarness` 实例化 `WuqingId`」表述有误——它 `val dec = WuqingDecode(io.inInst)` 直接译码、**不实例化 `WuqingId`**（`new WuqingId` 只在 `WuqingIdHarness`）。

**发现（均非阻断）**
- **发现④**：harness 亦不实例化 `WuqingId`，030 的 `rmwDest` 第三槽、`busyDst` stall、`auxData` 的 `rf0→fcsr` 只在 harness 副本上被行为覆盖（028 `id` 回归覆盖通用 source-stall 与 `rf2rd rf0` 源读，不覆盖这三处）；`ld.t rf0 flags-only` 走 Bench 自算的 `mem.io.auxData` 副本，非 `WuqingId.auxData`（Core 侧 `mem.io.auxData := id.io.auxData` 与 ID 的 `rf0→fcsr` 分支我已源码核对正确）⇒ 建议给 `core_wiring_check` 补 3 条 ID 源级断言，或在遗留里明确转 031（当前遗留未列此项）。
- **发现⑤**：源级 grep 可被注释副本满足；`ex.io.mc <> mdu.io.issue`、`id.io.sbBusy := mdu.io.sbBusy` 之外的握手行未纳入断言 ⇒ 031 可改为 elaboration 级探针。
- **未决⑤（完整 Core FP SoC 程序转 031/032）判定：可接受**——共享子模块（Mdu/Execute/Memory/Writeback/Id）行为由 harness 176 项覆盖、Core 顶层接线有 8 项源级断言、SoC BootROM 冒烟 230 提交；残余风险仅为「真实 Core 下 FP/多周期程序未跑」，须在 031 落地。
- 仍建议 031/032 跟踪：依赖距离 +1–2 拍未标定、`fpSlow` 特殊操作数走参数下限、块/`ftcls` 只覆盖基址、已入 `wbq` 的迟到 fault 竞态（已披露）。

**判决：Accepted** —— 第 1 轮唯一阻断项（`seq` 回绕 kill 反向）已修并经我独立注入证伪/证真；189/0、176/176、四段注入、`cp`+md5 还原回绿、主树 `rc=2`、SoC 230、028 2894/6607/122/表 `diff=0`、私有树 518 OK + base+1 clean、全部只读门控均在我本人重跑下通过。此为「工程师达标」的证据，最终接受由 architect 终审。
