# m21-chipyard-029: wuqing EX/MEM/WB + 访存 + 写回队列 + RAS + 精确异常

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-028`（前端 F1/F2/IBuf + ID）
**可并行分片**：否（`WuqingCore` 单写者；是 030 的前置）。派单时可拆 `029a` EX/控制/异常、`029b` MEM/原子/帧、`029c` WB/wbq/RAS/提交（编号另行），本件不现在重编号
**预估**：32–56 h（粗估；写回队列 + 多元素访存 + 精确异常是大件）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树）

## 背景

`docs/core-wuqing-microarch.md` §2.5–2.7 定义 EX/MEM/WB 三级；§3 差异 W2（`rd0`/`rb0`/`rf0`/`ra0` 特殊）、W3（`rrrr` 双目的）、W4（`ldm`/`stm` 多元素 + 写回队列）、W9（Tiny 无 cache/MMU 直连 SRAM）、W13（`lr`/`sc` 原子）；§5.2（写回队列）、§5.4（控制转移冲刷）、§5.5（精确异常三段切）。本件让「单周期整数 + 访存 + 控制转移 + 精确异常」的**基础核**能跑指令。

## 范围

1. **EX（execute）**：整数 ALU（加/减/逻辑/比较/移位/轮转/位操作/扩展）、地址生成（`rb[47:0]+imms12`）、控制转移目标（`ip+(imms18<<2)` / `rbHA+rdHB+(imms12<<2)`，整 64 位写 `rb0`）、8 种条件判定、RAS 压/弹判定、发射到多周期单元（030 的占位接口）。
2. **MEM（memory）**：单元素 `ld.*`/`st.*`（大端车道 + MALIGN）、`ldm`/`stm` 多元素迭代（部分生效不造回滚）、`lr`/`sc` 原子（1 项保留 `resv{addr,width}`）、`fence` 排空屏障、`trap` 帧写 + `cfx2rc` 写 + `escape` 出口意图读（Gewu 端口）、**MemRAS**（`ra0.MRPTR≠0` 条目读、`ret` 目标在 MEM 得出）。
3. **WB（writeback）**：写口仲裁（每 bank 1 写/拍）、特殊 0 号（`rd0` 丢弃/`rb0` 由 ip 另路/`rf0` 掩码写/`set.w` 等 16 位 lane 写）、**写回队列 `wbq`**（`rrrr` 2 目的、`ldm`/块复制 N 目的摊拍）、RAS 更新（`ra63`/`RACNT`）、提交（`ip` 顺序 +4 / 控制转移、Gewu 提交事件、中断边界、`redirect`）、**接收 Gewu `redirectReq`/`redirectTarget` 并在 WB 转 `redirect`/flush**（`ADR-0053` D4）。
4. **精确异常**：ILLI/MALIGN/RASOF/RASUF/CFXMEM/CFXPERM，三段切（EX 判定 → MEM 写帧 → WB 提交 + flush）。

## 接口规范

- 输入：`docs/core-wuqing-microarch.md` §2.5–2.7/§3 W2–W4/W9/W13/§5.2/§5.4/§5.5、`spec/SimRISC-01/04/06/12`、`ADR-0053`（Gewu）、`ADR-0054`（`lr`/`sc`）。
- 输出：`generators/dadao-wuqing/src/main/scala/wuqing/{Execute.scala,Memory.scala,Writeback.scala,WbQueue.scala}.patch`（或等价拆分）。
- 约束：只结构参考 Rocket/wuming，不复制代码；不改 `spec/`、`contracts/`、`.tao/contracts/`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 单周期整数指令（`add`/`sub`/逻辑/比较/移位）流水执行、结果正确。
2. `ld.*`/`st.*` 访存正确（大端 + 各宽度 + MALIGN 投递）。
3. `ldm`/`stm` 多元素迭代 + 部分生效（越界先写已处理元素）。
4. `lr`/`sc` 原子（1 项保留、命中/未命中）。
5. 控制转移 `br`/`jump`/`call`/`ret` 目标正确 + 冲刷（惩罚 4 拍）；MemRAS 条目读、`ret` 目标 MEM 得出。
6. 写回队列：`rrrr` 双目的 / `ldm` N 目的正确摊拍写回。
7. 精确异常：ILLI/MALIGN/RASOF/RASUF 三段切、commit 前指令完成、之后全 flush。
8. **用例集限单周期整数/访存/控制/异常**，排除 `mul/div/rem/fp*/fpSlow/FMA`（030 范围）；撞上按 **KNOWN-GAP** 登记不判红。
9. 验收引用 `m21-chipyard-027` 的 `WuqingTinyConfig` Verilator harness；§7 参数（`redirectPenalty`/`wbToIdBypass`/`memToExBypass`/`block_model`）按 027 参数面取值、不硬编码；断言固化在运行期证据目录 `run.sh`（现场计数、主工作树拒绝 rc=2、注入段）。
10. **注入**：回退某修复（如 MALIGN 改回 panic / `rrrr` 单写回）⇒ 断言 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/chipyard/{patches/**,series,changelog.md}`（+ 本任务书）；新增/修改补丁必须登记 `components/chipyard/series`、追加 `components/chipyard/changelog.md`；私有 chipyard 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：`ldm`/`stm` 的写回队列深度 `wbqDepth=4` 是否够最坏 63 元素——单发射 + 每拍 1 元素，队列只缓冲「已进 MEM 未出 WB 的条目」，深度 4 应够；若实测不够再调（§5.2 已注明 `wbqDepth=4` 是初值）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` rc=0（顶层 `pass=113 fail=0`；directed pipe `pass=76 fail=0`；SoC `WuqingTinyConfig` 构建/运行 rc=0，BootROM 前 230 条提交后 `+halt-on-exc` 收尾、首条 `ip/insn` 对固件 hex；两段注入的预期 FAIL 由「注入断言被报出」核对，不计入顶层计数）；主工作树调用 ⇒ rc=2 并打印 `refusing to run in the main worktree`。**028 回归**：`gen_decode_table.py` 重生成与 029 表 `diff rc=0`；028 `check.py static` **2894/0**、`front` **122/0**、`id` **6607/0**（均用 029 当前补丁集私有树现场 emit/编译，不复用旧 out）。
**修改文件**：`components/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/{WuqingBuses,WuqingExecute,WuqingMemory,WuqingRas,WuqingWbQueue,WuqingWriteback}.scala.patch`（6 新增）、`{WuqingCore,WuqingId,WuqingRegFile,WuqingBench}.scala.patch`（4 修改）、`components/chipyard/{series,changelog.md}`、本任务书；`WuqingDecodeTable.scala.patch` 与 028 基线逐字一致（029 不修改译码表）。
**验收结果**：
- 整数：`add.uo/sub.so` 双结果、逻辑/比较/移位/轮转/位扫描/`ext`/`rev`/`set.*`/`or.w`/`andn.w`/`add.si`/`aip.si` 定向全绿；`mul/div/rem/fp` 显式 ILLI（030 KNOWN-GAP，不静默写 0）。
- 访存：`ld.*/st.*` 大端车道 + 各宽度 + MALIGN 全绿；`ldm/stm` 3 元素、越界第二元素 ⇒ 首元素生效 + `CFXMEM` info=0x4000；`lr/sc` 命中/未命中/清除；`lr.t` 高位保持。
- 控制：`br.z` 跳/不跳、`jump`、`call`、`ret`、RAS 折叠/RASOF/RASUF、MemRAS 读与目标全绿；EX 冲刷与重定向脉冲现场观测。
- 写回队列：`rrrr` 双目的、`ldm` N 目的摊拍；注入「`rrrr` 单写回」⇒ `add.uo low`/`sub.so lo` FAIL。
- 精确异常：MALIGN/ILLI/RASOF/RASUF 的 EX 判定 → MEM 帧（Gewu `cg4`）→ WB redirect/flush；`trap` CFXTRAP 帧与目标、`escape`/CFXESC、`cfx2rc`/`cfx2rd`、`fence cfx0/3` 全绿。
- 注入/还原：MALIGN 关闭 ⇒ 5 条 `FAIL`（含 `MALIGN cause`）；`rrrr` 单写回 ⇒ 2 条 `FAIL`；`cp`+md5 还原后 76/76 回绿。
**新发现/坑**：① `contracts/opcodes.yaml` 的 `lr.*` 把 `rdhb` 标成 dst，spec 实际目的在 `rdhc`；EX 对 `lr` 重映射。② `add.si`/`aip.si` 是读改写，但 028 生成器/oracle 约定 `src0=4`（absent）；路线 B：表保持 028 基线，ID 用 RegFile 新增 `z` 辅助读口取旧目的、经 `dstOld` 随流水到 EX（不改 contracts/028 oracle）。③ `ctpop/ctlz/cttz` 的 `hd+1` 必须加宽（63+1 在 6 位回绕）。④ MEM 的宽度掩码与对齐掩码不同；`beatValue` 字节序、harness 的 8 位 lane mask 需展开为 64 位。⑤ RAS push 必须写 `{count=1, addr}`；`+halt-on-exc` 是 SoC smoke cease（hmon SRAM 未装载）。⑥ Verilator settle 需 `ulimit -s unlimited`；Chisel 自读 `out.nextIp` 会造组合环。
**遗留问题**：030 的 scoreboard/`mul`/`div`/`rem`/`fp*`/`fpSlow`/FMA（本件显式 ILLI，未实现值）；`redirectPenalty`/`wbToIdBypass`/`memToExBypass` 仅按 027 参数面存在，未做拍数标定；fence 排空拍数、`ra0` 写与块复制 N 的边界未单列周期断言；SoC 的 hmon 映像由 `+halt-on-exc` 截断（hmon SRAM 装载留 031/032）；台账三表待主会话补行。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| EX 的 `nextIp`/`exRedirect` 自读造组合环 | ✅已修 | 局部 `baseNextIp`/`exRedirectVal`，单次赋值 | emit rc=0；pipe 75/75 |
| MEM `escapeHa` 依赖 `escapeLegal` 造组合环 | ✅已修 | `escapeHa` 无条件取 `ib.cfxHa` | emit rc=0；trap/escape 用例 |
| `rrrr` 第二目的丢失（wbq push 方向/单写回） | ✅已修 | WB 内逐字段连 queue push；MEM 双条目 pending | `add.uo low` PASS；注入单写回 ⇒ FAIL |
| 大端 load 字节序/宽度掩码错 | ✅已修 | `beatValue` 升序 `Cat`；`widthMask=8<<size`；对齐掩码 `(1<<size)-1` | `ld.o/ub/sw/sb`、`ldm.o` 全 PASS |
| harness lane mask 8 位未展开、memArr 未初始化 | ✅已修 | 每 lane `Fill(8,bit)` 展开 + `RegInit` | `st.o/st.w/stm.o/sc.o` 全 PASS |
| `ctpop/ctlz/cttz` `hd+1` 6 位回绕 | ✅已修 | `scanBits=hd+&1` | `ctpop` PASS |
| `aip.si` 未左移 12 | ✅已修 | `aipRes = ip + (imm<<12)` | `aip.si=0x2000` PASS |
| `add.si`/`aip` 读改写丢旧值 | ✅已修（第 2 轮改路线 B） | ID `z` 辅助读口 + `dstOld` 流水字段；表保持 028 基线 | `add.si=7`、`aip.si=0x2000`；028 id 6607/0、再生 diff=0 |
| `lr` 目的被写成 hb（rd0） | ✅已修 | EX 对 `lr` 用 `srcAIdx`（hc） | `lr.o/lr.t` PASS |
| RAS push 未写 count=1 | ✅已修 | WB `Cat(1, addr)` | `call top`/`ras fold` PASS |
| `ldm/stm` 首元素提前 commit | ✅已修 | 仅最后一元素 `finish` | `ldm partial` cause/info PASS |
| `sc`/`st` harness 掩码只清低位 | ✅已修 | lane mask 展开 64 位 | `sc.o memory`、`st.w` PASS |
| `fence cfx0` 被误判 ILLI | ✅已修 | reserved 集改 6–14/16–31/34–60 | `fence cfx0/3`、`cfx2rd` CFXREG PASS |
| `mul/div/rem/fp` 静默写 0 | ✅已修 | `unsupportedAlu` ⇒ ILLI | `mul.uo is ILLI` PASS |
| Verilator settle 栈溢出（无符号位） | ✅已修 | 证据脚本 `ulimit -s unlimited` | VPipe/SoC rc=0 |
| SoC BootROM 进 hmon 后死循环 | ✅已修（smoke） | `+halt-on-exc` 首个提交异常 cease | 230 条提交、rc=0 |

判决：16 条 finding 全部 ✅已修（含 smoke 口径）；`run.sh` 最终 rc=0，状态与「待验收」对账一致。


#### 第 1 轮 reviewer 验收

**重跑记录（仓库根执行，全部为 reviewer 自己的输出/退出码）**
- 运行期证据目录内 `run.sh`：rc=0，`=== summary: pass=98 fail=0 ===`；顶层 `FAIL: …(expected=…)` 格式 **0 条**（7 条无括号 `FAIL:` 全部嵌在注入段 `actual=` 里）。`pipeline default rc=0 / inject-malign rc=1 / inject-rrrr rc=1 / restore rc=0`；directed default 与 restore 各 `SUMMARY pass=76 fail=0`（76 PASS / 0 FAIL）。
- 注入：MALIGN 关闭 ⇒ run.log `FAIL:` **5** 条（MALIGN cause/info/no write/frame cause/frame ip）；`rrrr` 单写回 ⇒ `FAIL: add.uo low`、`FAIL: sub.so lo` **2** 条；两次 `source really changed=1`、`restore md5 …` 两侧 md5 相等。
- SoC 段：`soc: verilog rc / %Error / simulator build / run rc / no timeout` 全 0；提交数 reviewer 现场 `grep -c` = **230**；首条 `wb ip=0x0000ffffffff0000 insn=0x4c7c0000` 对 BootROM 首字；`*** PASSED *** Completed after 1876 simulation cycles`。
- 主工作树执行同一脚本：**rc=2**，`refusing to run in the main worktree`。
- `check-patch-tree`（源根指本任务私有树）：**rc=0、0 problem、517 patch(es)**（首跑 rc=1 系 reviewer 与 run.sh 注入段并发、私有树当时被注入改写；注入还原后复跑 rc=0，非交付物缺陷）。
- `check-knowledge-refs` rc=0；`check-component-changelog` rc=0（12 文件 × 4 断言 = 48 项）；`git diff c29af114d -- spec contracts .tao/contracts` **空**；series +6 行（6 新增补丁登记齐）、changelog +5 行；完成区 15 行、自审 22 行，均 ≤限长，任务书无具体运行期路径。

**回归核验（阻断）**
- 028 验收断言「committed table == regenerated」在当前树 **FAIL**：用 028 证据目录内 `gen_decode_table.py` 按 `contracts/opcodes.yaml` 重生成、与 029 改后的 decode 表比对 ⇒ **`diff rc=1`**，差异恰为 `add.si_riii_rd` / `aip.si_riii_rb` / `add.si_riii_rb` 三行 `src0` 4→3（`aip.si` 另 `src0Grp` 0→1）。
- 用**当前补丁集**的私有树重新 emit + 编译 028 的 `WuqingIdHarness`，跑 028 `check.py id` ⇒ **`rc=1，pass=6604 fail=3`**（028 基线 6607/0）：`FAIL: id[add.si_riii_rd] srcA (expected=…1004 actual=…102f)`、`id[aip.si_riii_rb]`、`id[add.si_riii_rb]` 同型 3 条。⇒ 028 的 17613 不再绿；029 的 98 checks 不含译码再生/id 263，未覆盖该回归；029 未重跑、也未把缺口写入「遗留问题」或 issue（仅「坑②」一句「生成器需同规则」）。
- 归因：实现符合 `spec/SimRISC-00`「`add.si` … **源=目的**」，分歧在 `contracts/opcodes.yaml` 与 028 的生成器/oracle 未同步同规则 ⇒ 属路线层，交 architect 定夺（A：同步 028 生成器与 oracle 规则、用当前补丁集重跑 028 全套转绿，并登记契约缺口待用户认可；B：decode 表回到契约可再生形态，EX 用本件已加的 RegFile 辅助读口实现读改写）。

**非阻断 finding**：changelog 该条写「pipe 71/71」，reviewer 重跑为 **76/76**（文档笔误，architect 收尾一并改）。

**判决：Needs Revision** —— 失败项 = 028 回归（`gen_decode_table` 再生 diff rc=1；`check.py id` 6604/3）。029 自身验收（98/76、两段注入 FAIL、cp+md5 还原回绿、主树 rc=2、私有树 517/0、changelog/knowledge-refs、spec·contracts 零改动）均经 reviewer 亲测通过。

#### 第 2 轮 engineer 自审

| finding（reviewer Needs Revision） | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 029 改 `WuqingDecodeTable` 三行 `src0` 4→3，破坏 028「table == regenerated」与 `check.py id` 6607 | ✅已修（路线 B） | 三行恢复 028 基线（`src0=4`/`src0Grp=0`）；`WuqingRegFile` 新增 `z` 旧目的读口，ID 输出 `dstOld`、`id2ex` 携带、EX 对 `add.si`/`aip.si` 用 `dstOld` 读改写；不改 contracts/028 oracle | 028 `gen_decode_table.py` 重生成与 029 表 `diff rc=0`；028 `static` 2894/0、`front` 122/0、`id` 6607/0（当前 029 补丁集私有树现场 emit/编译） |
| 029 自身 98/76、SoC 230、注入/还原需在路线 B 后保持 | ✅已修 | 同上；`run.sh` 重跑 | 顶层 `pass=113 fail=0`；pipe 76/76；SoC 230 提交 rc=0；MALIGN 5 FAIL / rrrr 2 FAIL、`cp`+md5 还原 76/76 回绿 |
| 028 `soc` 1333 未重跑 | ⏸延后（口径变化，非回归） | 029 已用全流水替换 028 骨架，`+trace-id`/窗口末 halt 语义不存在；029 SoC 以 230 条提交 + `+halt-on-exc` 收尾作证据 | 028 `soc` 未在本轮重跑；如需保留 028 骨架 trace，应由 architect 另立兼容/归档任务 |
| changelog 笔误「pipe 71/71」 | ✅已修 | changelog 029 条目改为 76/76 | `grep 76/76` |

判决：阻断项（028 回归）已按路线 B 修复，028 id/static/front 与 029 全部复绿；028 `soc 1333` 因 029 已替换骨架未重跑，登记为口径变化。状态与「待验收」对账一致。

#### 第 2 轮 reviewer 验收

**重跑记录（仓库根执行，均为 reviewer 自己的输出/退出码）**
- 运行期证据目录内 `run.sh`：**rc=0**，`=== summary: pass=113 fail=0 ===`；顶层 `FAIL: …(expected=…)` 格式 **0 条**（7 条无括号 `FAIL:` 全嵌在注入段 `actual=` 内）。`pipeline default rc=0 / inject-malign rc=1 / inject-rrrr rc=1 / restore rc=0`；directed default、restore 各 `SUMMARY pass=76 fail=0`（76 PASS / 0 FAIL）。
- 新增 028 回归段 **15 项全 PASS**：`regenerate rc=0`、`table == regenerated`、`static 2894/0`、`id 6607/0`、`front 122/0`（现场由 029 私有树 emit/编译，非复用旧产物；我另独立跑 `check.py static` 亦 2894/0）。
- 注入：MALIGN 关闭 ⇒ run.log `FAIL:` **5** 条；`rrrr` 单写回 ⇒ **2** 条；两次 `source really changed=1`、`restore md5` 两侧相等；还原后 76/76。
- SoC：`verilog / %Error / build / run / no timeout` 全 0；提交数现场 `grep -c` = **230**，首条 `wb ip=0x0000ffffffff0000 insn=0x4c7c0000` 对 BootROM 首字，`*** PASSED ***`。
- 主工作树执行同一脚本：**rc=2** + `refusing to run in the main worktree`。
- 门控：`check-patch-tree`（源根指本任务私有树）**rc=0 / 0 problem / 517 patch(es)**、私有树 `git status` 0 脏；`check-chipyard-decode` rc=0（6 opc rows / 4 tables OK）；`check-knowledge-refs` rc=0；`check-component-changelog` rc=0（12 文件 × 4 = 48 项）。
- 范围：`git diff c29af114d -- spec contracts .tao/contracts` **空**；series +6 全登记；changelog「71/71」已订正为 76/76；`WuqingDecodeTable.scala.patch` 与 028 基线 `git diff` **空**；修改文件 = 6 新增 + 4 修改（Bench/Core/Id/RegFile），与完成区声明一致；审查前后 components/series/changelog md5 逐项一致，reviewer 未改交付文件。

**路线 B 核验**
- 三行恢复 `src0=4`/`src0Grp=0`；`gen_decode_table.py` 重生成 **diff rc=0**；`contracts/opcodes.yaml` 与 028 的 `gen_decode_table.py`/`check.py` 均未改（mtime 仍在返工前）。
- 实现链：`WuqingRegFile` 增 `zGrp/zIdx/zData` 旧目的读口 → `WuqingId` `rf.io.zGrp := dec.dst0Grp / zIdx := dec.dst0` → `outDstOld` → `WuqingCore` `id2ex.dstOld` → `WuqingExecute` `Mux(c.alu === AIP.U, in.dstOld, srcA)`；定向 `add.si`/`aip.si` PASS。

**口径（028 `soc 1333` 未重跑）：判定可接受** —— 029 的 `WuqingCore` 已无 `+trace-id`/`WuqingCore: id ` 打点（只剩 `WuqingCore: wb `，reviewer 现场 grep 确认），该段依赖的 ID 窗口 trace 语义随骨架替换消失，非掩盖失败；028 `front 122`/`id 6607` 仍全绿，BootROM 首条与无超时由 029 soc 段以 230 条提交覆盖。**覆盖缺口（非阻断）**：028 soc 段「窗口外零填充 `dec=511/ill=1`、窗口末 `fetch-exc` 收尾」在 029 下无等价断言，建议 031/032 装 hmon 时恢复，或由 architect 决定补一条 wb 级窗口断言。

**判决：Accepted** —— 113/0、directed 76/76、两段注入 FAIL、`cp`+md5 还原回绿、主树 rc=2、028 回归 2894/6607/122、私有树 517/0 及全部门控均经 reviewer 亲测通过；第 1 轮阻断项（028 回归）已按路线 B 闭环，`spec/`/`contracts/` 零改动。此为「工程师达标」证据，最终接受由 architect 终审。
