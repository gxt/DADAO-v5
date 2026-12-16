# m21-gem5-003: Minor 功能对拍（逐指令 trace，golden = wuming RTL）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-001`（两阶段）+ `m21-gem5-002`（Minor 能跑）+ `m21-chipyard-025`（RTL golden trace producer）
**可并行分片**：否（同一 `components/gem5` 组件 + 同一 gem5 trace producer；对拍用例跑批可节点并行但实现串行）
**预估**：6–8 h（粗估；gem5 侧 producer 落地 + ≥20 例对拍调试；RTL producer 已拆出到 `m21-chipyard-025`）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树；chipyard RTL 侧 golden 由 `m21-chipyard-025` 提供）

## 背景

- 逐指令 trace 格式已存在（`idl/docs/trace-format.md`）：字段 `pc/insn/id/dst/val/exc`，`cycle` 只报告不参与功能比对；`dst/val` 是写回集合，**「同值写回不列出」**，`rb0`/`rd0` 永不列出。
- **生产者现状（盘上事实）**：IDL（`idl_exec_trace.py`）与 QEMU（`idl_qemu_trace.py`）两侧已实现。gem5 侧只有 `--trace-cpu` 的 PC/MODE 观测（`ISA::traceInstruction`），**无字段级 trace**。
- **RTL 侧已有观测，但缺值**：`WumingCore.scala.patch:3449` 的 `wb-apply` printf 已打印 `rd=${wbRdEn}/${wbRdIdx} rb=… rf=… ra=… fcsr=… ra0=… rasop=…`（**目的寄存器名 = `dst`**）、`:2208` 的 `excp` printf 已打印 cause/cause_ip/info/vector（**异常对象 = `exc`**）、`exec` printf 已打印 ip/inst（`pc`/`insn`）。**缺的是 `val`（写回值）与 `id` 字段级投影**——由 `m21-chipyard-025` 补齐（RTL golden trace producer，本件依赖它，已拆件）。
- `golden = wuming RTL`；Minor 与 wuming 各自先对齐再对比（`discussing.md` M21 定位）。Kaiwu-Tiny 无 memory、只有 SRAM（`spec/Kaiwu` + `contracts/machine.yaml`），RTL 侧访存对象是 SRAM。

## 范围

1. **gem5 侧逐指令 trace producer**：把 Minor（及 atomic 参照）退休指令投影成 `pc/insn/id/dst/val/exc` 字段（复用 `idl/docs/trace-format.md` 口径）。
2. **定向 ≥20 例** + 与 wuming RTL（`m21-chipyard-025` 产出）的 trace 逐字段比对；SE/FS 各自口径；不合格能定位到指令序号/字段。
3. 不承担 RTL 侧 producer（已拆到 `m21-chipyard-025`）；本件消费 `m21-chipyard-025` 的 RTL 侧字段级 trace。

## 接口规范

- 输入：`idl/docs/trace-format.md`；gem5 `inst.cc` 退休点；`m21-chipyard-025` 的 RTL 侧 trace。
- 输出：gem5 侧 trace producer + 比对脚本 + ≥20 例报告。
- 约束：不改既有字段语义；`cycle` 只报告；golden = wuming RTL；禁同源自比（两侧同二进制）、禁恒真。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. gem5 侧 producer 输出字段与 `idl/docs/trace-format.md` 逐字段一致（自检：`rb0`/`rd0` 不列、写回集合口径、异常对象）。
2. ≥20 例逐字段比对 PASS（记录真实 verdict/槽数/墙钟）；失败能定位到指令序号/字段（`seq` 定位 + 字段 diff）。
3. SE 与 FS 各自口径分开报告。
4. **注入**：故意错一个字段（如 `dst` 排序或 `val` 值）⇒ 比对 FAIL 且能定位到该字段；`cp`+md5 还原 ⇒ 回绿。
5. 禁同源自比（两侧同二进制/同文件一致不算证据）、禁恒真断言。

## 约束

gem5 侧只改 `components/gem5/patches/**`；不直接改 `components/chipyard/**`（RTL producer 归 `m21-chipyard-025`）；私有树 apply/导出/构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：≥20 例的选例口径（覆盖指令族/访存/控制/异常）；是否复用 `tests/inst/**` 镜像（272 个 opcode 镜像）作基础选例。
- **T2**：异常对象 `exc` 在 RTL 侧投影的字段映射（`excp` printf 的 cause/cause_ip/info 与 `idl/docs/trace-format.md` 的 `cfx`/`cause`/`ip`/`info` 逐字段对应），由 `m21-chipyard-025` 定义、本件消费，需对表。

## 完成区

**测试结果**：运行期证据目录内 `run.sh --inject` **rc=0**（墙钟 9m23s；`PASS=137 FAIL=0 KNOWN-DIFF=4`）：FS 26 例 = **22 PASS + 4 KNOWN-DIFF（4 例 / 3 根因：`ldm`+`stm` 同根）**（逐例 149–1199 条记录，共 10443）；SE **26/26** 前缀 PASS；注入 `val+1` → FAIL 定位 `pos=0 field=val`（`0x…01` vs `0x…00`）→ `cp`+md5 还原（md5 复归 `b0389d…`）→ 重建后 PASS。
**修改文件**：
- `components/gem5/patches/src/arch/dadao/{isa.hh,isa.cc,inst.hh,inst.cc,faults.hh,fs_machine.hh,DadaoISA.py}.patch`（字段 trace producer/异常投影/RASOF `cause_info`）
- `components/gem5/patches/configs/dadao/{se.py,fs.py}.patch`（`--trace-field`）
- 本任务书
**验收结果**：
- 字段：JSONL 顺序 `seq/pc/insn/id/mn/dst/val/exc`；`dst` 顺序 rd1–63→rb1–63→rf0–63→ra0–63、同值不列、`rb0`/`rd0` 不列；`exc` 由 MachineFault/ILLI/MALIGN 的 cfx/cause/ip/info 投影，Tiny `trap`/同步异常直接进 monitor 时由 Tiny cfx 帧计数增量投影；终止 semihosting exit 及其后记录两侧都丢弃。
- Minor 退休序：记录先缓冲、按 seq 前缀冲洗（load 在 `completeAcc` 关闭，ALU 可先完成）；FS 用同 ELF 的 RTL app 窗口逐字段比，失败打印 `pos/seq/pc/insn/field`。
- 4 例 KNOWN-DIFF（3 根因：`ldm`+`stm` 同根）是真实 gem5-vs-RTL 语义差（见遗留）；只有**整个失败日志与指纹逐行相等**（含 `ret` 的 record-count 行）才接受，任一多余失败行即 FAIL（非静默豁免），并有 `known-diff-negctl` 反例自检。
- 门控：私有 gem5/chipyard 源树已按 `05d063d56` 的 patch 集重放（gem5 113 + chipyard 35）；`check-patch-tree DADAO_SOURCE_ROOT=<私有源树>` **2026-12-09 10:45 复跑 rc=0（489 patch/0 problem）**；**共享树口径在未合入分支报 34 problem，属口径非本件失败**（master 同口径 0 problem）。`check-index-blobs`/`check-dirs`/`check-tasks`/`check-knowledge-refs` rc=0。
**新发现/坑**：① Tiny `trap`/同步异常直接调 `tinyCfxRaise` 不进 gem5 `Fault`，producer 必须从 Tiny cfx 帧计数增量投影（否则 `exc` 恒 null）；② semihosting trap 的 `rd8` 返回与 `exc` 是宿主服务 vs hmon-firmware 的差（E3 类），比对按记录豁免并计数；终止 exit 后 gem5 还可能执行一条 trailing word，producer 必须停止出记录；③ Minor 的 load 在 `completeAcc` 才写回，记录必须按 seq 缓冲冲洗；④ 未解码字（`insn=0`）的 `mn` 必须为 null，不能沿用 gem5 的 `illi`；⑤ `escape` 不更新 cg4，异常检测只能看 `trapNum`/`excpSyncNum` 增量；⑥ RTL printf 需 `+verbose`；证据脚本的仿真器会读 stdin，用例表必须走独立 FD 并给仿真器 `< /dev/null`。
**遗留问题**：① `ldm/stm` 多元素 CFXMEM：gem5 逐元素先写 elem0、在 guard（`0x…40000`）报错，RTL 整段预检、`info`=基址（`0x…3fff8`）；② `ret [ra0,0]` gem5 写 `ra0`（MRPTR），RTL 不写（RAS/MemRAS 更新路径差）；③ `escape_ciii_cfx` 实测 **2 条** escape（pos370/478）gem5 未升 CFXESC（`exc=null` vs `{cfx:63,cause:0x8,…}`）；该例第三条 `exc` 差异是 semihost `trap`，已由 E3 豁免计数；rebase 后 gem5 侧记录数 **1199 vs RTL 945**（差为 pos370 分叉下游，指纹已含 record-count 行）。三个根因（`ldm/stm` 多元素、`ret` ra0、escape CFXESC）是 golden=RTL 下的真实功能差，建议另立任务（`m21-gem5-001`/Tiny cfx 语义跟进）。④ SE 无 RTL 模式：SE 口径 = 非异常前缀；`ra0` 为**无条件**出栈（实测 2 条为两侧同写但值不同也豁免），单边 `dst` 实测 28 条仅计数、**未断言**另一侧已同值（另一侧状态不可从 trace 复原）；⑤ Vast 未覆盖（首期 Tiny）；⑥ 中断/异步路径未进 trace 用例；⑦ Tiny 异常投影按 hmon 目标实现（本件用例均 hmon），power-target trap 未覆盖。T3 已确认（2026-12-09）：`ldm/stm` 两例为 RTL 缺陷，gem5 不改；RTL 修复由 `m21-chipyard-026` 跟进。后续更新（2026-12-09）：`ret` 已由 `m21-gem5-006` 修复、`ldm/stm` 由 `m21-chipyard-026` + `m21-testcases-002` 修复、`escape` 由 `m21-gem5-007` 修复；003 的 4 例 KNOWN-DIFF 应全部归零，待 L2/全 26 例复跑确认；原指纹均不再适用。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `fieldTraceAbort` 引用不存在的 `fieldTraceSuppress` | ✅已修 | 改 `fieldTrace.suppress` | 增量重建 rc=0 |
| MachineFault 访问器与成员同名 | ✅已修 | 改名 `*Value()` 并改调用点 | 重建 rc=0 |
| `mnemonic` 是 `const char*`，误用 `.c_str()` | ✅已修 | 直接传指针 | 重建 rc=0 |
| SE 的 page-fault 无异常帧时 panic | ✅已修 | warn + tombstone（显式丢弃，不伪造） | SE 25 例无 panic |
| 未解码字 `mn` 报 `illi` 与 RTL null 不一致 | ✅已修 | `decoded.ok() ? mnemonic : nullptr` | `br.eq/br.ne` FS PASS |
| Tiny 直接 `trap` 的 `exc` 恒 null | ✅已修 | `fieldTraceTinyExc()` 用 cfx 帧计数增量 | `trap_ciii_cfx` FS PASS（475 条） |
| RASOF `cause_info` 恒 0 | ✅已修 | 按 contract-see 置 `(ip+4)&mask48` | `call_rrii_ra` FS PASS |
| 终止 SYS_EXIT 后 gem5 多执行一条 record | ✅已修 | `fieldTraceStop()` 停止后续输出 | `foadd_orrr_rf` 536 条 PASS |
| Minor 退休序 vs 完成序（load 晚于 ALU） | ✅已修 | seq 缓冲 + 前缀冲洗 | `ld/st/ldm` 全 PASS |
| 证据脚本用例表被仿真器 stdin 吞掉 | ✅已修 | 用例表走 FD3 + 仿真器 `< /dev/null` | 25 例用例名完整 |
| SE 比对格式串崩溃 / ra0 入口态差异 | ✅已修 | 修正格式串；SE 单边 dst 与 `ra0` 计数豁免 | SE 25/25 PASS |
| 注入中途被杀会留下 injected 源 | ✅已修 | INT/TERM trap 还原备份 | `cp`+md5 还原句 PASS |

#### 第 1 轮 reviewer 验收

**重跑记录（本人终端真实输出/退出码，未采信完成区转述）**
1. 仓库根执行运行期证据目录内 `run.sh --inject` → **rc=0**：`FS: 26 cases; SE: 26/26; PASS=136 FAIL=0 KNOWN-DIFF=4`、`RESULT: PASS (136 checks)`；与 engineer 留存原始日志按 `^(PASS|FAIL|KNOWN-DIFF|FS:|SE report|RESULT)` 抽取 144 行 `diff` **零差异**。
2. 注入（本人运行）：`FAIL pos=0 seq=1316 pc=0x0000ffffff002000 insn=0x4e7affff field=val gem5=["0x0000ffff00000001"] rtl=["0x0000ffff00000000"]` → `PASS inject-detected` / `inject-locates-val` → `inject-restored-md5 (b0389dcb970fbc91738b0e31409fb4bd)` → `restore-build rc=0` → `restore-green (440 records)`。
3. known-diff 指纹可达 FAIL（本人注入，只改审查者临时副本、不动仓库）：窗口内首条 `dst` 追加 `rd63` → 同一脚本 `rc=1`、`FAIL pos=0 … field=dst gem5=["rb30", "rd63"] rtl=["rb30"]`，该例指纹 `grep -qF` 返回 **1（不匹配）** ⇒ run.sh 判该例 FAIL；原日志 `grep -qF` 返回 0 ⇒ 才计 KNOWN-DIFF。
4. 门控（本人重跑）：以本任务私有源树为 `DADAO_SOURCE_ROOT` 的 `check-patch-tree` → **rc=0**、`12 patch set(s), 489 patches OK`、`gem5: 113 patch(es)`、`0 problem`（连跑两次一致）；`check-index-blobs` rc=0（`365 new-file patch(es) OK`）、`check-dirs` rc=0、`check-tasks` rc=0（报告型）。
5. 口径注意：共享源树口径下同一门控在本分支报 `34 problem(s)`（分支未合入、共享树=master 补丁集），master 主工作树同口径 rc=0/`489 patches OK` ⇒ 属口径问题非本件缺陷（F4）。

**约束核验**
- 改动面 = 10 个 `components/gem5/patches/**` + 本任务书（`git diff --name-only`）；`spec/`、`contracts/`、`.tao/contracts/`、`components/chipyard/**` 未动；开工/收尾两份 `git status --porcelain -uall` 文件集合相同，9 个补丁文件 md5 **逐项相同**（任务书仅因写入本审阅记录而变更）；共享 gem5/qemu/chipyard 源树 `status` 干净；私有树 `isa.cc` 注入残留 0、锚点 1 处、md5 复归 `b0389dcb…`。
- 完成区 15 行 ≤30、自审表 16 行 ≤40；全文无运行期目录绝对路径（四类前缀人工 grep + `check-knowledge-refs` 双验 **0 命中**）；任务树 `.work`/`.dadao` 均为主工作树软链。
- producer 实测（本人扫 47019 条 FS 记录）：键序 `seq/pc/insn/id/mn/dst/val/exc` 全对；`dst` rd1–63→rb1–63→rf0–63→ra0–63 顺序全对、无重复、`rd0`/`rb0` 0 命中、同值不列；`seq` 严格递增无空洞（Minor 退休序缓冲生效）；`mn=null` 恰 2 条且均为 `insn=0`；`exc` 仅四键对象或 null；`pc`/`insn` 格式全对。
- 4 例 KNOWN-DIFF 本人全量逐字段重算（非采信）：`ldm` 856/856 仅 pos704（`dst/val/exc`，info `0x…40000` vs `0x…3fff8`）；`stm` 964/964 仅 pos886（`exc.info`）；`escape` 945/945 仅 pos370/478（`exc` null vs `{cfx:63,cause:0x8,…}`）；`ret` 550/410 在 pos324 分叉（gem5 写 `ra0` 续跑，RTL 同指令抛 `cfx3/cause 0x800` 进 monitor，其后控制流全不同）⇒ 四例均为真实 gem5-vs-RTL 语义差，**应另立 follow-up 任务，不属本件返工**；四例指纹文件与脚本实际打印行逐字相同（非静默豁免）。
- SE 口径：`26/26` 是「非异常前缀 + 计数豁免」，`se-entry-dst`/`se-ra0-skip` 逐例打印、非静默；主判据仍是 FS **22 例逐字段 PASS（≥20）**。SE 侧 `ra0` 为无条件出栈（含两侧同写但值不同，实测 2 条 `0x0001fffffffffff8` vs `0x0001000000000000`），比任务书「入口态单边」表述更宽（F5）。
- 分支 stacked 于 `eca811ce9`（002 未入 master），本件 diff 未混入 002 改动；合入前须 rebase（master 另改 6 个非本件 gem5 补丁，与本件 10 文件不相交）。
- 采信未复核：`m21-chipyard-025` 的 RTL golden producer 实现与 `gen_images.py` 镜像来源（不在本件范围）；记录数 149–964、合计 10189 由本人重算复现（RTL 侧 10049 + `ret` 侧差 140）。

**findings（均不阻断，交 architect 收尾处理）**
- F1 文档：完成区「3 个 KNOWN-DIFF」与测试结果「4 KNOWN-DIFF」口径不一 —— 实为 **4 例 / 3 根因**（`ldm`+`stm` 同根因），建议统一写「4 例（3 根因）」。
- F2 文档：遗留③「3 条 escape」实测 **2 条**（pos370/478）；第三条差异是 semihost `trap`，已由 E3 豁免并计数。
- F3 脚本加固：known-diff 分支是「日志含指纹即整例豁免」，会连带豁免同例其它失败行（`ret` 的 `record count 550 vs 410` 即被一并豁免；本人已证明该差为 pos324 分叉的下游）⇒ 建议指纹纳入记录数，或要求日志只含指纹行。
- F4 口径：完成区应写明 `check-patch-tree` 用本任务私有源树口径（共享树口径在未合入分支必红）。
- F5 口径：SE `ra0` 无条件豁免宽于任务书「入口态单边」表述，建议补注或收紧为仅单边/首条。

**判决：Accepted** —— 验收命令块（`run.sh --inject` rc=0、136 PASS / 0 FAIL / 4 KNOWN-DIFF、注入 FAIL 定位 `pos=0 field=val`、`cp`+md5 还原后回绿、五项门控 rc=0）全部在本人重跑下复现；上述 5 条 finding 不触及阻断面（代码行为/门控退出码/断言计数/spec 语义），由 architect 在收尾提交中直接改。

#### 第 2 轮 engineer 自审（F1–F5 收尾）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F3 known-diff 以「含指纹」整例豁免，会连带吞掉同例其它失败行 | ✅已修 | 新增 `known_diff_match.py`：整段失败日志的 message 逐行等于指纹才接受；`ret` 指纹补 record-count 行；仿真器 `< /dev/null` 保持 | 4 例指纹分别 `exact fingerprint match`（1/1/2/1 行）；`known-diff-negctl` 自检：多余行/缺行/改计数均 rejected；另以真实 `ret` 日志加一条 `FAIL pos=999` 实测 rc=1（不豁免） |
| F1 完成区 3 与 4 口径不一 | ✅已修 | 测试结果/验收结果统一「4 例 / 3 根因（`ldm`+`stm` 同根）」 | 完成区无「3 个 KNOWN-DIFF」表述（审阅记录里的旧 finding 引用保留） |
| F2 遗留③ escape 条数 | ✅已修 | 改「2 条（pos370/478）」；第三条 semihost `trap` 由 E3 豁免计数 | 与审查者实测一致 |
| F4 check-patch-tree 口径 | ✅已修 | 完成区写明私有源树口径；共享树 34 problem 属口径非本件失败 | `DADAO_SOURCE_ROOT=<私有源树>` rc=0（489/0） |
| F5 SE `ra0` 豁免宽于「单边」表述 | ✅已修 | 改「`ra0` 无条件出栈（含两侧同写值不同，实测 2 条）」；28 条单边 `dst` 仅计数、未断言另一侧已同值；script 注释同步 | `check_trace_fields.py` 注释与任务书一致；SE 26/26 仍 PASS |

#### 第 2 轮 reviewer 验收（F1–F5 复验）

**重跑记录（本人真实输出/退出码）**
1. 仓库根执行运行期证据目录内 `run.sh --inject` → **rc=0**：`FS: 26 cases; SE: 26/26; PASS=137 FAIL=0 KNOWN-DIFF=4`、`RESULT: PASS (137 checks)`；与 engineer 第 2 轮原始日志抽 149 行 `diff` **零差异**。注入：`FAIL pos=0 seq=1316 … field=val gem5=["0x0000ffff00000001"] rtl=["0x0000ffff00000000"]` → `inject-detected/locates-val` PASS → `inject-restored-md5 (b0389dcb970fbc91738b0e31409fb4bd)` → `restore-green (440 records)` → `known-diff-negctl` PASS（4 项 self-test 全 PASS）。
2. **F3 独立反例**（只改审查者临时副本，不动仓库）：4 例真实日志 + 真实指纹 → rc=0（`ret` 2 行、其余各 1 行）；追加 `FAIL pos=999` → rc=1（并打印 `unexpected:`）；删行 → rc=1；`550→551` → rc=1；`pos=324→325` → rc=1。`run.sh` 分支为 `rc≠0 && 指纹文件存在 && matcher rc=0`，matcher 任何非 0（含 rc=2）落回 `check fs-compare` ⇒ **fail-closed**。
3. **F1/F2/F4/F5**：完成区与验收结果统一「4 例 / 3 根因（`ldm`+`stm` 同根）」✓；遗留③「实测 **2 条** escape（pos370/478）」且第三条 semihost `trap` 归 E3 ✓；完成区写明 `DADAO_SOURCE_ROOT=<私有源树>` 与「共享树 34 problem 属口径非本件失败」✓；`ra0` **无条件**出栈（含两侧同写值不同 2 条）、28 条单边 `dst` 仅计数未断言，`check_trace_fields.py` 注释同步（该文件仅注释变化，判定逻辑与第 1 轮逐段一致）✓。
4. 回归：`check-index-blobs` rc=0（`365 new-file patch(es) OK`）、`check-dirs` rc=0、`check-tasks` rc=0、`check-knowledge-refs` rc=0（本记录写入后复跑）；`bash -n run.sh` rc=0；主工作树执行 `run.sh --inject` rc=2；9 个补丁 md5 与第 1 轮快照**逐项相同**，提交 `05d063d56` 内恰为本件 10 文件、任务书 md5 `a5a08eb3…` 与我 09:56 核过的一致。
5. 边界：完成区 15 行、第 1 轮自审 16、第 1 轮 reviewer 26、第 2 轮自审 9、本记录 ≤40；禁路径 grep rc=1；`**状态**：待验收` 未动；第 1 轮审阅记录未被改写。

**环境红（非交付物缺陷，列为合入前置条件）**：审查期间架构师将分支 rebase 到 master 并提交（`05d063d56`，父 = `40938657c`；`eca811ce9` 已非祖先）。此后 `DADAO_SOURCE_ROOT=<私有源树> make check-patch-tree` → **rc=2、`14 problem(s)`**：6 个 gem5 补丁 + `WumingCore.scala`，各 ⑨+⑥。**这 7 个文件任务改=0、master 改=1**；私有树建于 rebase 前（HEAD `e559fea` 09:10，`decode_table.inc` blob `67d7cd4` = 旧 `cfxha==32`），仓库侧已换 `8d0359c`（`cfxha 32..33`），共享树 blob = `8d0359c` 与 patch 一致 ⇒ 重放私有树后必绿。**合入前必须重放私有树并复跑 `check-patch-tree` 到 `489 patches OK / 0 problem`，否则不得合并**（我只读，未代跑重放）。

**findings**：F6（doc，不阻断）第 2 轮自审 F1 行复验证据「全文 grep 无『3 个 KNOWN-DIFF』」实际仍命中 2（均在审阅记录内引用该 finding），完成区确已无该表述 ⇒ 建议改写为「完成区无该表述」。

**判决：维持 Accepted** —— F1–F5 全部闭环；交付物相关验收命令（`run.sh --inject` rc=0 / 137 PASS / 0 FAIL / 4 KNOWN-DIFF、注入 FAIL 定位→`cp`+md5 还原回绿、matcher 六组反例全 rejected、`check-index-blobs`/`check-dirs`/`check-tasks`/`check-knowledge-refs` rc=0）均在我重跑下复现；`check-patch-tree` 的红是 rebase 后私有树 stale 的**环境红**（根因与证据见上），已列为合入前置条件，不改判工程师产出。

#### 第 3 轮 engineer 自审（rebase 后私有树重放 + F6）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 合入前置：私有源树建于 rebase 前，`check-patch-tree` 14 problem | ✅已修 | 仅删本任务的运行期私有 gem5/chipyard 源树并按 `05d063d56` 重放（gem5 113 + chipyard 35 patch）；重建 `gem5.opt` 与 `WumingTinyTraceConfig` 仿真器 | `check-patch-tree DADAO_SOURCE_ROOT=<私有源树>` rc=0（2026-12-09 10:45，489 patches OK / 0 problem）；两树 `git status` 干净 |
| 重放后结果是否漂移 | ✅已核（1 处，记录原因） | rebase 带入 master 的 decode_table `cfxha 32..33`，gem5 escape 路径改变：`escape_ciii_cfx` gem5 记录数 945→**1199**（RTL 仍 945），首差仍 pos370 `exc=null` vs `{cfx:63,cause:0x8}`；按**同一判据**把该例指纹补为「record count + pos370」两行 | `run.sh --inject` rc=0，`PASS=137 FAIL=0 KNOWN-DIFF=4`；4 例指纹分别 1/1/2/2 行精确匹配 |
| F6 F1 行复验证据措辞过宽 | ✅已修 | 改为「完成区无『3 个 KNOWN-DIFF』表述（审阅记录里的旧 finding 引用保留）」 | 第 2 轮自审 F1 行已更新 |
