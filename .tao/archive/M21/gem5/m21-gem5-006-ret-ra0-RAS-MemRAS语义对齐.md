# m21-gem5-006: `ret [ra0,0]` / RAS / MemRAS 语义对齐（gem5 vs wuming RTL）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-003`（Minor 功能对拍，验收中；003 合入并验证后再派本件）
**可并行分片**：否（同一 `components/gem5` 组件，共享 `inst.cc`/`exec/b5` 核心；与 `m21-gem5-005/007` 同组件单写者，串行/stacked）
**预估**：3–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + chipyard RTL 参照）

## 背景（003 证据）

`m21-gem5-003` 逐指令对拍在 `ret [ra0,0]` 场景（pos324）发现 gem5 与 wuming RTL 的 **RAS/MemRAS 语义不一致**：

- gem5：写 `ra0`（= `MRPTR`，MemRAS 指针）并**继续执行**；
- RTL：同指令**抛 `cfx3` 异常、`cause 0x800`** 进 monitor，pos324 之后控制流**全部不同**。

需查 `spec/SimRISC-00 §2.4`（`ra0` = RAS 状态、`RACNT`/`MRPTR`、RegRAS/MemRAS 划分）与 `spec/SimRISC-06 §控制流`（`ret rdHA, imms18`、`ret rd0,0` 合法、`ret` 边界）原文，确认哪一侧错：`ra0` 作 `ret` 的操作数/目的究竟合法还是非法，`ret` 的 RegRAS/MemRAS 回跳边界在哪里。

## 范围

1. 查 `spec/SimRISC-00 §2.4`（RAS 硬件栈、`ra0` 结构、RegRAS vs MemRAS）+ `spec/SimRISC-06 §控制流`（`ret rdHA, imms18`/`ret rd0,0`）原文，确定：① `ra0`（`MRPTR`）作 `ret` 操作数/目的的合法性；② `ret [ra0,0]` 的正确语义（续跑 vs 抛异常）。
2. 以 **spec + IDL 为语义 golden**，wuming RTL 为参考实现；判定 **gem5 还是 RTL 需改**，给出 trace diff + spec 引用证据。
3. 修 gem5（`inst.cc`/`exec/b5` 的 RAS/`ret` 语义），或明确 RTL 错并另立 chipyard 任务。
4. 改后 `m21-gem5-003` 的 `ret [ra0,0]` 对拍应 PASS；或明确登记有意偏离（需用户确认）。

## 接口规范

- 输入：`spec/SimRISC-00 §2.4`、`spec/SimRISC-06 §控制流`、`idl/docs/trace-format.md`、`m21-gem5-003` 的对拍证据（pos324）。
- 输出：语义判定结论（哪侧错）+ 修复 + 003 对拍回归证据。
- 约束：不改 `spec/`、`.tao/contracts/`、版本号；语义 golden = spec/IDL。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 逐条溯源 `spec/SimRISC-00 §2.4` + `spec/SimRISC-06 §控制流` 原文，明确 `ra0`/`MRPTR`/RegRAS/MemRAS/`ret` 边界语义。
2. 判定结论有证据：trace diff（pos324 前后 gem5 vs RTL 的写回集合/异常对象）+ spec 引用。
3. 修复后 003 的 `ret [ra0,0]` 对拍 PASS（pos324 后控制流一致），或明确登记有意偏离（需用户确认）。
4. **注入**：把修复回退（如恢复 gem5 写 `ra0` 续跑）⇒ 003 对拍 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树 apply/导出/构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1（已判明，无需用户裁定）**：`spec/SimRISC-06 §控制流` 的 `ret rdHA, imms18` 只有 rd 寄存器操作数（`ret rd0,0` 合法、无需返回值），`ra0` 不是 `ret` 的操作数/目的；`ra0` 出现在 `dst` 是 `SimRISC-00 §2.4.2 D4b` 的 `MRPTR += 8` 架构写回。`ra0` 高 16 位的 `RACNT`/`MRPTR` 语义见 §2.4。
- **T2（已判明）**：本件判定 **gem5 Minor 错、wuming RTL 对**，不改 `components/chipyard/**`，无需 chipyard follow-up；修复在 gem5（见完成区）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh --inject` **rc=0（16 PASS / 0 FAIL）**。修复后 gem5 Minor 与 RTL 同一 ELF 的 D4b `ret`（`__fc_22+0x58`）逐项一致：app 记录 **410 = RTL 410**（409 exec + 2 无 exec 的 ILLI 异常 − 终止 semihost 1），该 ret `exc={cfx:3,cause:0x800}`，完整 410 条 app PC 序列与 RTL 逐项相等（其后前 8 个 `0x…6000` 起 = `__pad`）；注入「ret 不做内存引用」⇒ app **550**、该 ret `exc=null`、next `0x…3400`（旧旁路）⇒ `DETECTED`；`cp`+md5 还原（`c724085b…`）⇒ 重建 ⇒ 回绿。
**修改文件**：
- `components/gem5/patches/src/arch/dadao/exec/b5.{cc,hh}.patch`（`probeRet`/`finishRet`，D4b 读可注入）
- `components/gem5/patches/src/arch/dadao/inst.cc.patch`（`ret` 纳入 IsLoad；initiateAcc/completeAcc 两阶段 D4b 读；无内存 RASUF 前置；retSkip）
- `components/gem5/patches/src/arch/dadao/isa.{cc,hh}.patch`（`retSkipCount` + 序列化）
- 本任务书
**验收结果**：
- 语义（spec+IDL golden）：`spec/SimRISC-06 §控制流` 的 `ret rdHA,imms18` 无 RA 操作数（`ret rd0,0` 合法）；`ra0` 的 `dst` 是 `SimRISC-00 §2.4.2 D4b` 的 `MRPTR += 8`。pos324/325 的 MemRAS 条目为 0（前一条 `st.o` 写 0），D4b ⇒ **RASUF**。RTL（`excp cause 0x800`）与 gem5 Atomic 正确；gem5 Minor 错：D4b 读走 `functionalFsAccess`，绕过 LSQ store buffer，读到上例残留 `{count:1, 0x…3400}` ⇒ 写 `ra0` 续跑。
- 引用：`ret` 操作数/`ret rd0,0` 合法性见 `spec/SimRISC-06 §控制流`；`ra0`/`RACNT`/`MRPTR`/RegRAS/MemRAS/D4b 见 `spec/SimRISC-00 §2.4`/§2.4.2。
- 修复：Minor/O3 上 `ret` 作为 memory-ref，D4b 读经 LSQ 排序；无内存 pop 延后到 completeAcc；无内存 RASUF 在 initiateAcc 前置（Minor 丢弃 failed-request 的 completeAcc 返回值）。
- 一致性交叉：修复后 Minor 的 410 条 app 记录与同 ELF 的 Atomic trace `pc/insn/id/mn/dst/val/exc` **逐字段相同**（Atomic 路径未改），且 PC 序列与 RTL 逐项相同。
- 门控：`check-patch-tree DADAO_SOURCE_ROOT=<私有源树>` rc=0（489 patch / 0 problem）；`check-gem5-decode` rc=0；`tools/gem5/check_b5.py` rc=0（29/29）。
- F2：`ret` 的 `done` 分支补 `countInstMirror(xc)`；TimingSimple 的 memref 无 packet 路径只 `postExecute`/`instCnt++`、不调 `countInst()`，镜像只加一次；Minor 的 ExecContext 非 `SimpleExecContext`，镜像 no-op，completeAcc/commit 仍单计（无双计）。未构造 deterministic SE+timing 边界例，按代码路径核验。
- `run_inst_tiny --platforms gem5 --cpu-type minor` 三例：`call_iiii_ra` PASS；`ret_riii_ra`/`call_rrii_ra` 签名 0 B，**基线 gem5.opt 同样 0 B**（003 用自有 comparator，非本件回归）。
**新发现/坑**：① Minor 的 `handleMemResponse` 对无 packet 的 failed request **忽略 completeAcc 返回的 Fault** ⇒ 无内存 RASUF 必须在 initiateAcc 抛；② `ret` 需设 `MemAccPredicate=false` 才让 Minor 走 failed-request 的 completeAcc；③ 003 的 pos324/325 是批次记录号，实际 pos324=`rd2ra` 写 `ra0`、pos325=`ret`（0x3658）；④ 只有 Minor/O3 需要两阶段路径，Atomic 保持 `execute()`（`xc->readMem` 同步可见 prior stores）。
**遗留问题**：① 003 的完整比较脚本未入库，本件按同一 trace 口径重建最小 comparator（同一 ELF/字段/fail-closed），未重跑 003 全 26 例；② 003 ret 的 KNOWN-DIFF 指纹（550 vs 410 + pos324）不再复现，需主会话在 003 证据侧删除该指纹；③ Minor D4b MemRAS **翻译故障**（CFXMEM）走 Minor 的 translationFault 分支，completeAcc 不调用、field-trace 记录不闭合（本件用例 MRPTR 均指向 SRAM，未触发）；④ SE Minor 未单独复跑（003 SE comparator 未入库）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 首版把无内存 RASUF 放在 completeAcc，0x35d0 未跳转 | ✅已修 | `probeRet` 预判 D1/D4a，`initiateAcc` 直接抛 fault | 0x35d0 RASUF 后 next=`0x…6000`，app 410 |
| 首版无内存 valid ret 在 Minor 不进入 completeAcc | ✅已修 | `setMemAccPredicate(false)` 走 failed-request 的 completeAcc | D2/D3 ret 的 `dst`/branch 与 RTL 一致 |
| 误以为 pos324 是 ret | ✅已修 | comparator 改按 `__fc_22+0x58` 定位，不依赖批次序号 | 0x3658 首现即 RASUF，8 PC 对齐 |
| `ret` 变 IsLoad 是否影响 Atomic | ✅已核 | Atomic 仍走 `execute()`；`run_inst_tiny` call_iiii PASS | Atomic trace 410 / D4b RASUF 不变 |
| 注入是否可达旧语义 | ✅已核 | 只回退 `flags[IsLoad]`，旧 `functionalFsAccess` 旁路复现 | 550 / `exc=null` / next `0x…3400` |
| `dynamic_cast<BaseSimpleCPU*>` 缺完整类型 | ✅已修 | 加 `#include "cpu/simple/base.hh"` | 私有树重建 rc=0 |
| 两阶段路径 field-trace 关合时机 | ✅已核 | initiateAcc（fault/skip）与 completeAcc 均按状态 finish | app 记录 410 与 RTL 一致 |
| `retSkipCount` 多 ret 在飞风险 | ✅已核 | fetch2 在 control 后停取指，最多一个；按提交序消耗 | fixed/injected/restored 多次实跑无异常 |
| `check-patch-tree` / decode / B5 单测 | ✅已核 | 私有树导出后复跑 | rc=0 / rc=0 / 29/29 |

**判决**：全部 finding 已修/已核；语义判定为「RTL 对、gem5 Minor 错」，修复在 gem5，交独立复核。

#### 第 1 轮 reviewer 验收

**重跑记录（本人执行，仓库根）**
- 运行期证据目录内 `run.sh --inject` → **rc=0**：16 PASS / 0 FAIL；`compare_ret: PASS (7 checks, 0 FAIL)`；`gem5 app_records=410 ret_pc=0xffffff003658 exc=0x800 next=[0xffffff006000..0x601c]`、`rtl app_exec=409 expected_records=410 ret_exc=0x800`；注入段 `app_records=550 exc=null next0=0xffffff003400 → DETECTED`；`restore md5 … 5f37de6bab9ca6aed7f5d7dc3502d003`、重建 rc=0、回绿。
- **独立反例注入（不走脚本内置 `--inject` 分支）**：`cp` 备份 + 记 md5 → 把 `flags[IsLoad]` 改回 `isLoadWord(decoded)`（md5 变 `61c10649…`）→ 重建 rc=0 → 同一 `run.sh` **rc=1**（`FAIL compare fixed trace against RTL`，comparator 6/7 FAIL：550 / exc=null / next 0x3400）→ `cp` 还原、md5 复归 `5f37de6b…` → 重建 rc=0 → `run.sh` **rc=0** 回绿。
- 同 ELF 另跑 Atomic（`--cpu-type atomic`，其余同参）：app **410**，与 Minor trace **原始文件逐字节相同**、`pc/insn/id/mn/dst/val/exc` 逐字段 **0 差异**；ret 记录 `dst=[] exc={cfx:3,cause:0x800}`。
- 归属核验（trace 现场）：`st.o`（其前 rd5 最后写入 `0x0`）→ `rd2ra` 写 `ra0=0x0000ffffff008f00`（RACNT=0、MRPTR=0xffffff008f00）→ 下一条 `ret`（`__fc_22+0x58`=0xffffff003658，批次号 pos325）⇒ D4b 读 count=0 ⇒ RASUF；RTL `excp cause=0x800 cause_ip=0xffffff003658`。
- 门控：`check-patch-tree DADAO_SOURCE_ROOT=<本任务私有源树>` **rc=0**（`12 patch set(s), 489 patches OK`，0 problem）；`check-gem5-decode` rc=0（positive 263/263、negative 391/391、failures 0）；`tools/gem5/check_b5.py` rc=0（29/29）；`check-knowledge-refs`/`check-dirs`/`check-tasks`/`check-index-blobs` 均 rc=0。
- 证据脚本审核：`run.sh` 由 cwd 推仓库根并与主工作树比较，**在主工作树执行 → rc=2 拒绝**；comparator 7 条断言均有可达 FAIL（本人注入下 6 条转 FAIL，非恒真、两支不写同结果）；注入段用独立 outdir，`cp`+md5 还原可验证。

**约束核验**
- 只改 5 个 `components/gem5/patches/**` + 本任务书：验收前后两次 `git status -uall` 逐行相同（6 行）、6 文件 md5 前后一致；`spec/`、`contracts/`、`.tao/contracts/` 改动数 0。
- 完成区 17 行（≤30）、engineer 自审 16 行（≤40）；全文无运行期目录（构建树/临时目录/家目录/宿主绝对路径）的具体路径；任务树 `.work`/`.dadao` 均为主工作树软链。
- 语义 golden 溯源（本人读原文）：`SimRISC-00 §2.4`（`ra0`=RACNT/MRPTR、压栈/弹栈先判定后改写、异常时 RA 与内存不变）+ `§2.4.2 D4b`（读 `MRPTR` 条目、计数=0 ⇒ **RASUF**、`MRPTR` 暂不修改）⇒ 判「RTL 对、Atomic 对、Minor 错」成立（修复前后实测差 = 旧 `functionalFsAccess` 旁路读残留）。

**判决：Accepted**
- 采信未重跑（写明）：完成区「`run_inst_tiny` 三例」——避免与并行任务争用共享安装根；003 全 26 例——本件验收标准只点名 `ret` 例，已用同一 trace 口径逐项对齐。
- finding（不阻断，交 architect 收尾改）：**F1** 「`ra0` 非 `ret` 操作数」缺 spec 出处，真实出处是 `SimRISC-06 §控制流`（`ret rdHA, imms18`、`ret rd0,0` 合法）；任务书验收标准 1 写的 `SimRISC-12` 全文无 `ret`/RAS 内容（grep 0 命中）⇒ 建议改指 SimRISC-06 并在完成区补引用。**F2** `inst.cc` ret 的 `done` 分支只在 LSQ CPU 上 `addRetSkip`，非 LSQ（TimingSimple）既不 skip 也不 `countInstMirror` ⇒ SE+timing 下边界中断吞掉一条 ret 时 `numInst/numOp` 少计 1（仅统计，PC 行为不变）；建议该分支补 `countInstMirror(xc)`。
- follow-up / 待主会话裁定（非本件缺陷）：① 003 全 26 例与 SE Minor 未重跑；② 003 证据侧 `ret` KNOWN-DIFF 指纹（550/410 + pos324）已不再复现，须随合并删除，否则 003 的 `run.sh` 期望计数失配；③ Minor D4b 翻译故障（CFXMEM）路径未覆盖（读码判断该类 translationFault/field-trace 关合问题对普通 load 同样存在，未实测）。
- 未跑：`make check` / `check-modules`（非本件验收项；后者装共享安装根，与在跑任务互斥）。

#### 第 2 轮 engineer 自审（F1/F2 收尾）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 任务书 `SimRISC-12` 指向 `ret`/RAS，但该册无此内容 | ✅已修 | 背景/范围/接口输入/验收标准 1/T1/完成区统一改指 `spec/SimRISC-06 §控制流`（`ret rdHA, imms18`、`ret rd0,0` 合法），并在完成区补引用行 | `grep SimRISC-12` 仅剩 reviewer 记录与本行引用；`check-knowledge-refs` rc=0 |
| F2 非 LSQ `done` 分支漏计 `numInst/numOp` | ✅已修 | `ret` 的 `done` 分支补 `countInstMirror(xc)` | TimingSimple memref 无 packet 路径不调 `countInst()`，镜像是唯一增量；Minor 非 `SimpleExecContext` ⇒ 镜像 no-op，completeAcc/commit 单计；`run.sh --inject` rc=0 |
| F2 是否与其它分支双计 | ✅已核 | 仅 `done` 分支新增；非 done 的 inline 分支保持 fault==NoFault 才镜像；LSQ 分支镜像 no-op | 三处 `countInstMirror` 互斥路径（done / inline-noFault / B1 原路径），无重叠 |
| F2 是否有 deterministic 用例 | ⏸说明 | 未构造 SE+timing 信号恰好落在 `ret` 的边界例 | 按 `timing.cc`/`handleMemResponse`/`countInstMirror` 代码路径核验，未实测计数 |

**判决**：F1/F2 均已处置；`run.sh --inject` 仍 rc=0（16 PASS），`check-patch-tree` rc=0（489/0）；交第 2 轮复核。

#### 第 2 轮 reviewer 验收

**重跑记录（本人执行，仓库根）**
- 运行期证据目录内 `run.sh --inject` → **rc=0**：16 PASS / 0 FAIL；`compare_ret: PASS (7 checks, 0 FAIL)`；`gem5 app_records=410 exc=0x800 next=[0xffffff006000..0x601c]`、`rtl app_exec=409 expected_records=410 ret_exc=0x800`、`full application PC sequence matches RTL (410 records)`；注入段 `app_records=550 exc=null next0=0xffffff003400 → DETECTED`、注入源 md5 与修复值不同；`restore md5 … c724085b9b0c50d47fa7703ee93355ff`、重建 rc=0、回绿。
- 门控：`check-patch-tree DADAO_SOURCE_ROOT=<本任务私有源树>` **rc=0**（`12 patch set(s), 489 patches OK`，0 problem）；`check-gem5-decode` rc=0（positive 263/263、negative 391/391、failures 0）；`tools/gem5/check_b5.py` rc=0（29/29）；`check-knowledge-refs`/`check-dirs`/`check-tasks`/`check-index-blobs` 均 rc=0。
- 快照对账：改动仍为 5 个 patch + 本任务书（`git status -uall` 6 行）；较第 1 轮仅 `inst.cc.patch`（`fc6b31ce…`）与本任务书 md5 变化，b5/isa 四件 md5 不变；`spec/`、`contracts/`、`.tao/contracts/` 改动 0；私有源树 `inst.cc` 复原 `c724085b…`。

**F1 复验 ✅闭环**：背景 / 范围 1 / 接口输入 / 验收标准 1 / T1 / 完成区语义行均改指 `spec/SimRISC-06 §控制流`（`ret rdHA, imms18`、`ret rd0,0` 合法），完成区新增引用行；`grep SimRISC-12` 全文 2 处且均落在「审阅记录」内；`check-knowledge-refs` rc=0。

**F2 复验 ✅闭环**：`inst.cc.patch` 的 ret `done` 分支在 LSQ 条件之后**无条件** `countInstMirror(xc)`（补丁与私有源树一致，`countInstMirror` 共 7 处 = 定义 1 + 本次新增 1 + 原有 5）。互斥性逐条核过：`done` 分支与 inline no-memory 分支各自 `return` 只走其一、镜像仅在 `fault == NoFault` 时加、`completeAcc` 的 ret 分支不镜像 ⇒ 无双计；TimingSimple memref 无 packet 路径只 `postExecute`/`instCnt++` 不调 `countInst()` ⇒ 镜像是唯一增量（与改前 `countInst()` 恰好各 1 次）；LSQ CPU 的 ExecContext 非 `SimpleExecContext` ⇒ 镜像 no-op、commit 侧单计；Atomic 不进 `initiateAcc`。只触 `numInst/numOp`，不动 PC/架构状态；SE+timing 边界例未构造已披露（按代码路径核验）。

**判决：维持 Accepted** —— F1/F2 均闭环，验收命令块在本人重跑下全绿；约束无违反（只改 5 个 patch + 本任务书、完成区 18 行 ≤30、本轮记录 ≤40、无运行期具体路径、`cp`+md5 还原可验）。未跑 `make check`/`check-modules`（非本件验收项，后者与并行任务互斥）。
- 未变 follow-up（同第 1 轮，非本件缺陷）：003 全 26 例与 SE Minor 未重跑；003 证据侧 `ret` KNOWN-DIFF 指纹须随合并删除，否则其期望计数失配；Minor D4b 翻译故障（CFXMEM）路径未覆盖；完成区 `run_inst_tiny` 三例仍采信未重跑（避免争用共享安装根）。
