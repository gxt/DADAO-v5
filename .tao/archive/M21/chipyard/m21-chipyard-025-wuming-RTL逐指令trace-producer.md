# m21-chipyard-025: wuming RTL 逐指令 trace producer（golden 侧，字段级 `pc/insn/id/dst/val/exc`）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：无（可立即派；可先与 IDL/QEMU producer 交叉验证）
**可并行分片**：否（单一 `WumingCore.scala` 单写者）
**预估**：4–6 h（无同类、粗估；扩展现有 printf 观测 + 补 `val` 读通路）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 仿真）

## 背景

- `idl/docs/trace-format.md` 定义逐指令 trace 字段 `pc/insn/id/dst/val/exc`（`cycle` 只报告不参与功能比对）；**生产者只有 IDL 与 QEMU**。`golden = wuming RTL`，Minor 与 wuqing 对拍都缺 RTL 侧字段级 trace。
- **RTL 现状（盘上事实）**：`WumingCore.scala.patch` 已有 printf 观测，但**缺字段级投影**：
  - `:3393 exec` printf → `pc`（ip）+ `insn`（inst 字）✅；
  - `:3449 wb-apply` printf → 目的寄存器名 `rd/rb/rf/ra` 的 en/idx + `fcsr/ra0/rasop`（= **`dst` 的名字**）✅，但**无写回值**；
  - `:2208 excp` printf → cause/cause_ip/info/vector（= **`exc` 对象**）✅；
  - **缺 `val`（写回值）与 `id`（由 inst 经 `contracts/opcodes.yaml` 译码的契约 id）字段级投影**。
- **关键难点：`同值写回不列出` 需要旧值**。`idl/docs/trace-format.md §1` 要求 `dst`/`val` 只列**值发生变化的**寄存器；判断「是否变化」需要写回前的旧值，而盘上 `WumingCore` 无现成「写回前读回 RF」通路。

## 范围

1. 扩展 `WumingCore.scala` 观测，产出字段级 trace：`pc`/`insn`（已有）、`id`（inst 经 `contracts/opcodes.yaml` 译码，或复用现有 decode 结果）、`dst`/`val`（写回寄存器名 + 值，**只列值变化的**）、`exc`（已有 excp printf 投影）。
2. **补「写回前旧值」读通路**，二选一并写明影响：
   - **方案 A：仿真专用影子 RF**（只 `+verbose`/trace 使能时综合，不占功能路径时序；BRAM/LUT 开销按影子 RF 深度估算，对照 M19 资源基线 LUT 68551/FF 37858/BRAM36 64/DSP 38）；
   - **方案 B：复用读口 mux**（借现有 RF 读口在写回同拍读出旧值，需确认 RF 端口余量，不新增存储但可能影响读口时序）。
   - 首选 A（仿真专用、不侵入功能路径），并在完成区给出资源增量实测。
3. 与 IDL/QEMU producer 交叉验证：同一镜像在 RTL/IDL/QEMU 三侧的 trace 字段语义对齐（`rb0`/`rd0` 不列、写回集合口径、异常对象）。

## 接口规范

- 输入：`idl/docs/trace-format.md`；`WumingCore.scala` 现有 printf 观测；`contracts/opcodes.yaml`（`id` 译码）。
- 输出：RTL 侧字段级 trace（JSONL，字段与 `idl/docs/trace-format.md` 一致）+ 与 IDL/QEMU producer 的交叉验证报告。
- 约束：不改既有 `exec`/`wb-apply`/`excp` printf 语义（其它任务的周期测量依赖它们）；新增 trace 通道用独立开关（如 `+trace-field`）；不改 `spec/`、`contracts/`、版本号。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. RTL 侧 trace 字段与 `idl/docs/trace-format.md` 逐字段一致（自检：`rb0`/`rd0` 不列、写回集合、异常对象、`id` 由同一张 `contracts/opcodes.yaml` 译码）。
2. **`dst`/`val` 只列值变化的**：定向例（写回同值/异值的寄存器）验证「同值不列、异值列」，双侧 dump 写回前后实际值（禁同源自比、禁恒真）。
3. 与 IDL/QEMU producer 交叉验证：同一镜像三侧 trace 的 `pc/insn/id/dst/val/exc` 逐字段对齐（≥5 例）。
4. 既有周期测量不回归：`exec`/`wb-apply`/`excp` printf 输出逐字不变（`m21-chipyard-001..023` 的周期测量依赖）。
5. **注入**：把 `val` 字段改成恒写（或把「同值不列」改成「恒列」）⇒ 交叉验证/自检 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/chipyard/patches/**`（`WumingCore.scala` 观测 + 可能的影子 RF）（+ 本任务书）；私有 chipyard 树构建仿真，共享树只读；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：影子 RF（方案 A）vs 读口 mux（方案 B）的取舍——由资源增量实测与读口时序决定；若 A 的资源增量超预算（BRAM 紧张），退 B 并披露时序影响。
- **T2**：`id` 译码在 RTL 侧用现有 decode 结果（`WumingDecoder` 已产出的 id）还是离线由 inst 经 `contracts/opcodes.yaml` 译码（避免在 RTL 里再摆一张表）。建议离线译码（trace 后处理），不在 RTL 内译 `id`。

## 完成区

**测试结果**：返工后功能 **6/6 镜像**三侧全 PASS（`rtl=idl=qemu` 记录数 **21/13/20/17/17/14**）；`exc` 覆盖 1 条、`rf0` 覆盖 1 条；同值/`exc` 两次注入均 FAIL→还原 PASS；L1 门控全 PASS。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/{WumingCore,WumingRegFile,WumingParams}.scala.patch`、`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`、本任务书。
**验收结果**：
- **D1**：`RET_RE` 的 `cfx=(\d+)` 改 `cfx=\s*(\d+)`（Chisel 右对齐）；`cause/excip/info` 段已复查（`0x` 后无空格）。`fault` 例三侧同记录 `pc=0x2018` 的 `exc` 全等：`{cfx:3, cause:0x2, ip:0x…2018, info:0x1000000000}`；`inject-exc` 把 `cause` 改 0 ⇒ FAIL（0 vs 0x2），`cp`+md5 还原 ⇒ 重建后 PASS。
- **D2**：覆盖改为实测——`fault` 例应用写 hmon 数据页 `+0x18` 返回槽后触发 **CFXMEM**，hmon 记录现场并 `escape` 回应用，故故障指令记录带 `exc` 且之后应用记录继续比对；`fpflags` 改 `ftdiv 1.0/0.0`（DZ），`ftdiv` 记录在 `dst` 列 `rf0`、值 `0x7ff800007fc00002`（三侧一致）。原「qNaN 无 flag」「trap 退出」两处缺覆盖已删除。
- **D3**：采用「可返回异常」口径：三侧都执行到故障并进入 hmon，再从 `+0x18` 返回应用；终止 semihosting exit 指令按 IDL `records.pop()` / QEMU 无后状态记录的「执行前终点」口径由 RTL producer 一并丢弃（**不套 E2**：该指令有指令字，非取指异常）。六例末条均为 `set.zw rd16,0x18`，三侧记录数相等。
- 其它：`pc/insn/id/mn/dst/val/exc` 逐字段相等；同值不列双侧 dump（0x1234→0x1234 不列、→0x1235 列）；`rb0`/`rd0` 禁列断言；基线 vs trace `exec/wb-apply/excp` 2379 行逐字相同；资源仍 **+16384 bit FF / +0 BRAM**（生成 Verilog 实例计，比较器 LUT 未计）。
- 一键：运行期证据目录内 `run.sh --inject` **rc=0**（含与基线构建、六例、两次注入）；门控 patch-tree/source-state/dirs/tasks/knowledge-refs PASS。
**新发现/坑**：Chisel `printf` 对 UInt 右对齐补空格（`cfx= 3`/`idx= 5`/`cycle=   N`），所有字段正则须 `\s*`（D1 根因）；IDL/QEMU 都丢弃终止 semihosting exit 指令（执行前终点），RTL 需同样的 producer 口径；可返回故障经 hmon `+0x18` 返回槽（`rb2rd`+`add.si 16` 算落地地址，免重定位）；quiet NaN 不置 flag，需 1.0/0.0 除零；app 窗口应**过滤**而非截断（保留 handler 返回后的应用记录）；挂死的 QEMU `-d cpu` 日志会写满 tmpfs。
**遗留问题**：T1 **方案 A**（+16384 FF/+0 BRAM，未退 B）；T2 **离线译码**；同指令同寄存器重复写仍按逐次事件比（现编码表无合法形态）。

## 审阅记录

#### 第 2 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| D1 `RET_RE` 不容忍 `cfx= 3`，`exc` 恒 null | ✅已修 | `cfx=\s*(\d+)`；复查 cause/excip/info 段 | `fault` 三侧 `exc` 全等；`inject-exc` FAIL→还原 PASS |
| D2 完成区「trap exc」「FP flags」覆盖不实 | ✅已修 | 新增可返回 `fault` 例；`fpflags` 改 `ftdiv 1.0/0.0`；checker 加 `--require-exc/--require-fcsr` | 覆盖计数 1/1，三侧值相等 |
| D3 修 D1 后 RTL 比 IDL/QEMU 多一条 exit trap | ✅已修 | 镜像改可返回故障 + RTL 丢弃 semihosting exit 记录（IDL/QEMU 同口径，非 E2） | 六例记录数相等，末条 `set.zw rd16` |
| checker 截断窗口会丢 handler 返回后的应用记录 | ✅已修 | `window()` 改过滤；加 `len>0` 防空窗口空过 | `fault` 例 17 条含返回后记录 |
| F2 repo 白名单泛化 | ✅已修 | 只留本任务书与 `components/chipyard/patches/*` | `repo: only task book + chipyard patches changed` |
| F3 残留日志（失败首跑/无配对 EXIT/空 inject 日志） | ✅已修 | 清旧 `run-driver*`/`exp/`/旧镜像，最终单套日志 | 证据目录只留本次 `run-driver.log`+`.EXIT` 与分阶段日志 |
| 挂死 QEMU 写满 tmpfs 导致构建失败 | ✅已修 | 清理挂死 QEMU 的 `qemu-cpu-*` 调试日志后重建 | 构建 rc=0 |
| 同指令同寄存器重复写 | ⏸延后 | 口径说明 | 编码表无合法形态（reviewer F4 已核对） |

**判决**：D1/D2/D3 与 F2/F3 已修并实测；可交独立复核（状态已改「待验收」）。

#### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 仓库根执行；`<EV>` = 运行期证据目录）：
1. `bash <EV>/run.sh` → **rc=0**（29 s）：六例 `check_trace_fields: PASS` 记录数 **21/13/20/17/11/17**（rtl=idl=qemu）；`legacy printf verbatim: PASS (2379 lines)`；`delta: +16384 register bits`（`WumingRegFile` 16384→32768、`WumingCore` 4551 不变）；`repo: only task book + chipyard patches changed`。
2. 不经脚本独立复算：三侧 jsonl `wc -l` = 21/13/20/17/11/17；`grep -E 'WumingCore: (exec|wb-apply|excp) '` 基线/trace 各 **2379 行**，`diff` rc=0、0 字节、两侧 md5 同；基线二进制 01eab68f… ≠ trace 70dc9e67…（非同源自证）；`rb0`/`rd0` 全 6 例 0 次出现。
3. 门控独立重跑：`check-patch-tree` rc=0（12 patch set / 486 patches OK、无 problem）、`check-source-state` rc=0（chipyard `content=OK`）、`check-dirs`/`check-tasks`/`check-knowledge-refs` 均 rc=0。
4. **独立注入**（我改被测产物，不复用脚本内注入）：私有源树 `WumingCore.scala` 过滤条件改「恒列」（md5 007b9b22…→a7c814e0…）→ 删仿真器与生成目录 → 跑同一 `run.sh` → **rc=1**，arith/fpflags/sameval 三例 FAIL：`pc=0xffffff002004: rd5 must not be listed, got old=0x1234 val=0x1234`、`pc=0xffffff00200c: … old=0x1235 val=0x1235`（双侧 dump 齐）；注入期二进制 264bccec… ≠ 固定版 70dc9e67…（可区分）。`cp` 回写 + md5 复归 007b9b22… → 重建后同脚本 **rc=0**、二进制 md5 复归 70dc9e67…。
5. 主工作树守卫实跑 → **rc=2**（refusing to run in the main worktree）；trace 二进制不带 `+trace-field` 实跑 → `trace-wr`/`trace-retire` 各 **0** 行、`exec` 仍 1430 行（关断生效）。
6. 快照对账：审查前后 `git status -uall` 均为「任务书 + 4 个 patch」共 5 项、5 项 md5 逐一相同；私有源树 `WumingCore.scala` md5 复归；`spec/`、`contracts/`、`.tao/contracts/`、`series`（35 条）未动。

**阻断缺陷（Needs Revision）**：
- **D1 代码行为** — `<EV>/rtl_field_trace.py:37` 的 `RET_RE` 用 `cfx=(\d+)`，不容忍 Chisel 右对齐补空格（日志实为 `cfx= 3`；同文件 `idx=`/`cycle=` 已写 `\s*`）。实测 `trap` 日志：旧正则匹配 1426/1428 条 retire，**恰好丢掉 2 条 `exc=1`**；改为 `cfx=\s*(\d+)` 后匹配 1428 条、窗口内 12 条且含异常对象。⇒ **RTL 侧 JSONL 的 `exc` 恒为 null**，而原始日志里对象齐全（`pc=0xffffff00202c insn=0x7f0fff18 exc=1 cfx=3 cause=0x…01 excip=0xffffff00202c info=0x7f0fff18`）。违反接口规范「JSONL 字段与 `idl/docs/trace-format.md` 一致」与验收标准 1 的「异常对象」自检。**修**：`cfx=\s*(\d+)` 并复查 `cause/excip/info` 段；随后给出「三侧同一条记录 `exc` 非 null 且相等」的实测 + 对该字段一次注入→FAIL→还原。
- **D2 断言/覆盖不实** — 完成区第 60 行称覆盖「`trap`（exc 对象）」与「FP flags（`rf0` 变化）」。现场实测：六例 × 三侧 `exc` 非 null 记录数 **全 0**；六例日志 `bank=rf idx= 0`（fcsr）事件 **全 0**（`fpflags` 全程 `fcsr=0`、950 次 wb-apply 无一变化，rf 事件只有 idx 5/6/7/8）。**修**：D1 修完补真实覆盖后改写该行，或删去这两处声明。
- **D3 修 D1 后的连锁** — IDL/QEMU 六例均 `steps = 记录数+1` 且 `halted=True`、停在 `trap` 指令**之前**（如 trap 例止于 0x2028），RTL 则执行到 0x202c；单修正则会使六例全部变成 rtl N+1 vs idl/qemu N → FAIL。**修**：对齐三侧尾部口径（改镜像让三侧都执行到 trap / 调整两 producer 对「触发异常的指令」的出记录口径 / 按 E2 明确折叠规则——注意 E2 只覆盖取指异常，本例有指令字），并在完成区写明取舍。

**非阻断 finding**：
- F1 资源口径：`+16384 FF/+0 BRAM` 由生成 Verilog 声明寄存器位现场计数推出、未跑综合，与 M19 LUT/FF/BRAM/DSP 基线无数值对照（完成区已披露「按生成 Verilog 实例计、比较器 LUT 未计」）；T1 决定性判据「BRAM 不增」成立。
- F2 `<EV>/run.sh` 的 `repo()` 白名单含 `.tao/tasks/chipyard/*`（泛化到任意任务书，本次实际改动集正确）；`check_trace_fields.py` 无 `len>0` 断言（ELF 窗口整体失配时三侧同为空可空过）。
- F3 证据目录残留首跑失败的 `run-driver.EXIT=2`、无配对 `.EXIT` 的 `run-driver-final2.log`、空的 `inject/build-*.log`，建议收尾清理。
- F4 口径（非缺陷）：`contracts/opcodes.yaml` 中 7 条 `rrrr` 双目的的 `legality` 明令 `!(rdha == rdhb && rdha != rd0)`（`dst_dual_same` → ILLI），确无「同指令同寄存器两次写」合法形态，按口径说明处理正确。

**已核对通过的其余约束**：影子 RF 仅在 `params.traceField` 分支、生产配置 `false`（基线二进制 0 条 trace 行、`WumingRegFile` 仍 1 实例）；影子读口为组合读且只进 trace 分支，功能 RF 读写通路未改（虚拟行 0 只影响被排除的 idx0）；`id`/`mn` 由 `contracts/opcodes.yaml` 离线译、RTL 补丁无编码表；`WumingRaRing.phys` 与原 `raPhysOf` 逐字同式；反射修复后 `WumingTinyFPGAConfig`（`new WumingTinyConfig`）与 `WumingVastConfig` 均无参构造、随两次全量编译 rc=0；4 个 patch 的 blob hash 与私有源树 `git hash-object` 逐一相符 + `--source-state content=OK` ⇒ 非手改发散；RA 环形全 64 槽（63 + `ra0`）按值 diff 由 callret 例三侧对齐验证；完成区 13 行 ≤30、自审 12 行 ≤40、任务书无运行期/临时/家目录绝对路径。

**判决：Needs Revision** —— 指名失败项：**D1**（`<EV>/rtl_field_trace.py` 的 `RET_RE` 无法解析 `exc=1`，`exc` 字段面不可达）、**D2**（完成区两处覆盖声明与现场计数不符）、**D3**（修 D1 后六例记录数将 12 vs 11 等不齐，须先定尾部口径）。验收命令块、注入→FAIL→还原→回绿、门控与约束在我自己的重跑下均通过；T1=方案 A、T2=离线译码与任务书一致，未发现读口时序或生产配置误生成影子 RF 的隐藏风险。返工后须重跑 `<EV>/run.sh`（含注入）并回填本节。

#### 第 2 轮 reviewer 验收

**重跑记录**（均在任务 worktree 仓库根执行；`<EV>` = 运行期证据目录）：
1. `bash <EV>/run.sh --inject` → **rc=0**（6m26s）：六例 PASS **21/13/20/17/17/14**（rtl=idl=qemu）；`exc coverage: 1`（fault）、`fcsr coverage: 1`（fpflags）；`legacy printf verbatim: PASS (2379 lines)`；`delta: +16384`（`WumingRegFile` 16384→32768）；恒列注入 → FAIL（`pc=0xffffff002004: rd5 must not be listed, got old=0x1234 val=0x1234`）→ 还原 PASS；`inject-exc`（cause→0）→ FAIL（`record 7 vs IDL/QEMU … cause 0x0000000000000000 vs 0x0000000000000002`）→ 还原 PASS，两次还原 md5 均复归 241bbf08…；`repo: only task book + chipyard patches changed`。
2. **D1 已修**：`RET_RE` 现为 `cfx=\s*(\d+)`；同一 `fault` 日志旧正则 1459 条/`exc=1` **0** 条、新正则 1461 条/`exc=1` **2** 条 ⇒ 根因消除。三侧同一条 `pc=0x…2018` 记录 `exc` **全等** `{cfx:3, cause:0x…02, ip:0x…2018, info:0x…1000000000}`（我方独立复算 `equal3=True`）。
3. **D2 已修（真实覆盖）**：`fault` 真执行故障→hmon→返回——故障 retire cycle 6633 与落地 6807 之间夹 **28 条 handler retire**（0xfff0… 区），RTL 窗口内 17 条含**返回后 10 条**，IDL 45 条 = 17 应用 + 28 handler；`fpflags` 的 `ftdiv 1.0/0.0` 三侧均列 `rf0`，值 `0x7ff800007fc00002`（旧 `0x7ff800007fc00000`→DZ），原始日志 `bank=rf idx=0` 事件**恰 1 条**。覆盖断言可达 FAIL（我用 arith 实跑 `--require-exc`/`--require-fcsr` → rc=1：`no non-null exc record` / `no rf0 write record`）。
4. **D3 已修（非截断）**：三侧记录数逐例相等、六例末条均为 `set.zw rd16,0x18`、三侧均无 `trap` 记录；`window()` 改**过滤**（fault 返回后应用记录保留），丢弃只针对终止 semihosting exit 且落在 RTL 硬件内（`traceSemiExit`：`d.isTrap && cfxHa==3 && inst[17:8]==0x3ff && rd16∈{0x18,0x20} && 异常已进`）；**实证该抑制非死码**：终止 trap 已执行（其后 101/99 条 handler retire，cycle 均 > 末条应用记录），而 trap pc 处 retire 行 **0 条**；IDL 侧 `records.pop()`（`idl_exec_trace.py:127-128`）与 QEMU 无该条为独立同口径。`len>0` 防空过实跑：空窗口 → `FAIL empty app window … rtl=0 idl=17 qemu=17` rc=1；非空但条数不等 → 记录数 FAIL rc=1。
5. **独立注入（我改被测产物，非脚本内注入）**：私有源树 `WumingCore.scala` 把 `excip=0x${Hexadecimal(excpCauseIp)}` 改 `0.U`（md5 241bbf08…→a533a383…）→ 删仿真器重建（二进制 9804bd50…→cfd738eb…，可区分）→ 同一 `run.sh` **rc=1**，`fault` FAIL：`ip 0x0000000000000000` vs `0x0000ffffff002018`（IDL/QEMU 双侧 dump）；`cp` 还原 md5 复归 241bbf08… → 重建后 **rc=0**、二进制复归 9804bd50…。
6. **回归/边界**：门控独立重跑 `check-patch-tree` rc=0（12 set/486 OK、0 problem）、`check-source-state` rc=0（`content=OK`）、`check-dirs`/`check-tasks`/`check-knowledge-refs` rc=0；主工作树守卫 **rc=2**；`spec/`、`contracts/`、`.tao/contracts/`、`series` 未动；4 个 patch 的 blob hash 与私有源树逐一相符；影子 RF 仍只在 trace 配置（基线二进制 0 条 trace 行）；证据目录仅一套（`run-driver.log`+`.EXIT` 配对、inject 日志非空、无 `run-driver-final*`）；交付物 5 项 md5 审查前后逐一相同、私有源树 md5 复归；完成区 12 行 ≤30、自审 14 行 ≤40、任务书无运行期/临时/家目录绝对路径。

**非阻断 finding**：
- N1 证据目录日志区的 `build.log` 为空（`step build` 重定向 build 脚本 stdout，真实输出在 `build-sim-*.log`+`.EXIT`）——本轮由我的注入重建产生，建议同 inject 做法写一行指针。
- N2 `gen_images.py` 的 BODIES 头注释陈旧：「a legal trap (exc object)」「a load of an unwritten slot …」与现镜像不符（`exc` 来自 CFXMEM fault；`mem` 例全为已写槽）。
- N3 资源仍为生成 Verilog 声明位计数、未跑综合（沿用第 1 轮 F1，完成区已披露）；D3 丢弃落在 RTL 硬件侧，后续若出现「rd16=0x18 的 cfx3/0x3FFxx trap 但非终止」形态需重估。

**判决：Accepted** —— D1/D2/D3/F2/F3 在我自己的重跑下全部复现通过，独立注入（`excip`→0）FAIL→还原回绿，硬约束无违反；T1=方案 A、T2=离线译码与任务书一致。终审归 architect。
