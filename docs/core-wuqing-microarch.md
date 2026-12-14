# wuqing 核微架构规格（顺序五级流水线，参考 Rocket）

> **定位**：本册是 `dadao-wuqing`（`docs/core-implementation-tiers.md §2`「顺序流水线 / 单发射」）的**微架构规格**：流水级划分、DADAO 相对 Rocket 的结构差异、与 gem5 Minor 的**参数同源表**、50/100 MHz 频率预算。
> **真源关系**：指令**语义**以 `sdd/spec/SimRISC-0x` 为准；周期**数值**以 `docs/core-wuming-cycle-model.md` 为准；cfx 归属以 `ADR-0053` 为准；本册只回答「wuqing 怎么搭、每级放什么、参数取什么值」，不改任何语义、不新增任何拍数。
> **状态**：**规格稿（M21）**。wuqing 尚无 RTL（`core-implementation-tiers.md §2`）；本册的 RTL 参数名是**待实现的 `dadao-wuqing` generator 参数名**，不是既有代码。
> **约束**：参考 Rocket 只作**结构**参考（`.cache/refs/**` 只读，不复制代码）；首期只面向 Tiny（无 cache / 无 MMU），含 FPU（`ADR-0069` D5）。
> **门控**：§7 的同源表由 `run.sh`（运行期证据目录内）对照 `sdd/data/wuming-cycles.yaml`、`docs/core-wuming-cycle-model.md`、`.tao/adr/adr-0069-*.md` 与 `sim/gem5/patches/src/arch/dadao/DadaoCPU.py.patch` 现场校核；§3 的差异清单逐条校核语义来源文件存在性。

## 1. 总览

### 1.1 设计目标与已确认口径

- **D1 共享规格**（`ADR-0069` D1 / `ADR-0068` D7）：一份规格同时约束 **Minor 配置**（gem5 参数）与 **wuqing RTL**（chipyard 参数），同源项 = 阶段数 / 发射宽度 / 旁路 / scoreboard / 分支惩罚 / SRAM 延迟 / 多周期单元延迟 ⇒ 落地为 §7 的表。
- **D2 流水线结构**（`ADR-0069` D2）：五级 **F1/F2/IBuf/ID/EX/MEM/WB**；初版**关分支预测器**、**单发射宽度 1**（参数化，可扩多发射）。
- **D3 Gewu 边界**（`ADR-0069` D3 / `ADR-0053` D1–D7）：**Gewu = cfx 寄存器堆 + 判权/帧/escape/power/hmon + redirect 请求**，**不是流水级**；译码留在核内；Gewu **不驱 PC/flush**（核心驱）。首期 `cfx2rd`/`cfx2rc` = **组合读 + wuqing 写回**，M22 的 request/done 握手后置。
- **D4 频率**（`ADR-0069` D4）：保 **50 MHz**、冲 **100 MHz**，切段沿用 M19/M21 结论（§6）。
- **D5 首期范围**（`ADR-0069` D5）：只 Tiny（无 cache / 无 MMU，SRAM 主存），**含 FPU**。

### 1.2 流水线骨架

```
        ┌────┐  ┌────┐  ┌──────┐  ┌────┐  ┌────┐  ┌─────┐  ┌────┐
 ip ──▶ │ F1 │─▶│ F2 │─▶│ IBuf │─▶│ ID │─▶│ EX │─▶│ MEM │─▶│ WB │──▶ 写口(rd/rb/rf/ra)
        └────┘  └────┘  └──────┘  └────┘  └────┘  └─────┘  └────┘
          │                            │        │        │       │
       取指请求                      scoreboard  多周期单元  SRAM   Gewu 提交事件
     (8 beat 缓冲)                     + 前推     (mul/div/   (4 拍    + RAS 更新
                                                   fp/fpSlow)  往返)   + ip 提交 + redirect
```

- **每拍能力**：发射/提交 **1 条**（单发射）；WB **每 bank 1 写**；MEM 单次 SRAM 访问（`ld`/`st`）或 1 个元素（`ldm`/`stm`）。
- **级数口径**：Rocket 的 5 个**功能段**（fetch/decode/execute/memory/writeback）在本设计展开为 **7 个级寄存器点**（fetch 拆 F1/F2，decode 前加 IBuf）；`ADR-0069` D2 的「五级」指功能段数，§7 同源项 S1 的 `Stages = 7` 指级寄存器点数——两者不是同一个计数，禁止混用。
- **EX 与 MEM 可并行**：非访存指令的 MEM 为**直通拍**（把 EX 结果送 WB 队列），与下一个「访存/长延迟」指令的 MEM 重叠；这是 5 级流水相对 wuming 多周期 FSM 的吞吐收益来源（`ADR-0068` D7 的「比值对时序」即比这一项）。

### 1.3 参数表（wuqing generator 初值）

| 参数 | 初值 | 作用 / 扩容口径 |
|---|---|---|
| `issueWidth` | 1 | 每拍发射指令数；扩 2/4 时同步扩 ID 读口组数与 IBuf 出队宽度（`ADR-0069` D2） |
| `bpEnable` | false | 初版关分支预测器；RAS 仍是**架构状态**，与预测器无关 |
| `fetchBeats` | 8 | 取指缓冲 beat 数（同源 S11） |
| `beatBytes` | 8 | 取指/访存总线 beat 宽度（同源 S10） |
| `sramLatency` | 4 | SRAM 往返拍数（同源 S8） |
| `xbarLatency` | 4 | 互连三档延迟（同源 S9） |
| `wbqDepth` | 4 | 写回队列深度；`sbEntries = wbqDepth` |
| `rasDepth` | 63 | RegRAS 槽数（`ra1`–`ra63`，`sdd/spec/SimRISC-00 §2.4`） |
| `mulLatency` / `divLatency` | 9 / 67 | 64 位整数乘 / 除（同源 S13/S14） |
| `fpDivLatency` | (32, 61) | ft / fo 除法与开方（同源 S15） |
| `fmaLatency` | 13 | FP FMA（同源 S16） |
| `cfxLatency` | 3 | `cfx2rd`/`cfx2rc`（同源 S17） |
| `ldLatency` | 8 | 单次访存指令标定上界（同源 S12） |
| `idSecondCycle` | false（Tiny 置 true） | ID 译码/操作数读切两拍（§6.2；Tiny 启用；`false` 保留单拍模式供时序 A/B） |

## 2. 逐级划分

命名约定：`f1_ip`/`f2_inst` 等为**级间寄存器**；`id2ex_*`/`ex2mem_*`/`mem2wb_*` 为级间总线；`ip` 为架构指令指针（= `rb0` 的读出内容，`sdd/spec/SimRISC-00 §2.2`）。

### 2.1 F1（fetch1，PC 生成与取指请求）

- **职责**：持有 `ip`，每拍向 SRAM 主存发 1 个 `beatBytes` 的取指请求，填 `fetchBeats` 深的取指缓冲。
- **入口寄存器**：`ip`（来自 WB 提交或 EX 重定向）、`f1_valid`。
- **出口寄存器**：`f1_ip`（64 位）、取指 FIFO 写指针。
- **控制信号**：`f1_req{addr[47:0], len=8}`、`f1_stall`（缓冲满）、`flush_all`（重定向：清 FIFO）、`f1_exc`（总线错 / `ip[1:0] ≠ 0` ⇒ IALIGN，`sdd/spec/SimRISC-00 §3`）。
- **DADAO 要点**：地址只发 `ip[47:0]`（`ADR-0012` D8.7）；顺序推进 = `ip + 4`（指令恒 32 位，`sdd/spec/SimRISC-00 §3`），**无 ±4 流水偏置**。

### 2.2 F2（fetch2，指令字提取与大端重排）

- **职责**：从取指缓冲取队头 beat，按 `f1_ip[2:0]` 选出 32 位指令字并把**大端**字节序重排为内部表示；做 4 字节对齐检查。
- **入口寄存器**：取指 FIFO 队头（`fq_head_data`、`fq_head_ip`）。
- **出口寄存器**：`f2_inst`（32 位）、`f2_ip`、`f2_valid`、`f2_exc`。
- **控制信号**：`f2_stall`（FIFO 空）、`flush_all`。
- **DADAO 要点**：指令字**大端**存储——`bits[31:24]` 在**最低**地址（`sdd/spec/SimRISC-00 §3`）⇒ 重排为 `{b0,b1,b2,b3}`；初版**不做**分支预测（`bpEnable=false`），F2 无预测器查询与 `predict` 端口。

### 2.3 IBuf（指令缓冲）

- **职责**：吸收取指抖动与 EX 停等，向 ID 每拍供 1 条（`issueWidth=1`）。
- **入口寄存器**：`f2_inst/f2_ip`（1 条/拍）。
- **出口寄存器**：队头 `ib_head_inst`、`ib_head_ip`、`ib_head_exc`。
- **控制信号**：`ib_full`（反压 F2/F1）、`ib_empty`（ID 停等）、`flush_all`（清空）。
- **对应**：Rocket `IBuf.scala`（其 `require(decodeWidth == 1)` 与 `issueWidth=1` 同口径）。

### 2.4 ID（译码 + 操作数读 + 冒险检查）

- **职责**：
  1. **译码**：`opc`（8 位）+ 可能的 `opx`（`ha`）→ 控制包 `ctrl`：ALU 操作码、位宽、符号性、条件码（8 种，`sdd/spec/SimRISC-00 §3.2`）、目的组与目的数、写使能、访存尺寸、是否控制转移、cfx 类别。
  2. **立即数拼装**：6 位分片重组 + 左移 2（`SimRISC-00 §3.1`、`SimRISC-06`）——`imms12`=`hc‖hd`、`imms18/immu18`=`hb‖hc‖hd`、`imms24`=`ha‖hb‖hc‖hd`、`immu6`=`hd`、`immu16`=`hb[3:0]‖hc‖hd`（`rwii` 的 4+6+6 分片）。
  3. **寄存器读**：四组各按端口预算（`rd`/`rb`/`rf` 2 读、`ra` 1 读）；`rd0` 读 0、`rb0` 读 **`id_ip`**（不是现场 `ip`）、`rf0` 读 FCSR（`sdd/spec/SimRISC-00 §2.3.1`）、`ra0` 读出合成值（`RACNT‖MRPTR`，`sdd/spec/SimRISC-00 §2.4`）。
  4. **冒险**：查 `sb_busy[grp][idx]`（scoreboard）；命中且不可前推 ⇒ `id_stall`；WB 写口与 ID 读口同拍 ⇒ 走 **写回前推**（§5.1）。
  5. **ILLI 合法性**：`WuqingLaw.ill(ctrl, imm, fpInfo)` 一次算完全部 `dst_rd0`/`dst_rb0`/`dst_rf0`、块范围/重叠、移位/`rev`/`fence`/`swym`/cfx 保留/`escape`/块复制/FP 形式项——只吃控制包、FP 形式译码与立即数（寄存器**索引**，不吃操作数）⇒ 随 `id2ex` 寄存为 `law_ill`。
- **入口寄存器**：`ib_head_*`。
- **出口寄存器** `id2ex_*`：`ip`、`ctrl`、`srcA`、`srcB`、`srcC`（第三源，仅 `cs.*`/FMA，经第二拍读）、`imm`、`dst[2]`（双目的）、`dst_grp`、`wb_cnt`、`exc_pre`（取指侧例外候选）、`law_ill`（ILLI 合法性）、`fp_info`（FP 形式译码）。
- **控制信号**：`id_stall`（scoreboard / 端口超预算 / 多写回冲突）、`flush_all`、`bp_sel`（初版恒 0，预测器接入后由此选 `npc`）。
- **DADAO 要点**：`rb0` 作为**当前指令**地址必须随流水线携带（`id_ip`），不得读现场 `ip`——否则 `rb0` 基址指令（`aip.si`、`st.o [rb0, …]`）会取到下一条指令地址（wuming 已踩此坑）。

### 2.5 EX（执行）

- **职责**：
  1. **整数运算**：64 位加/减（`bbd`/`dbb`/`rrrr` 双结果）、逻辑、比较、移位/轮转/位操作、扩展。
  2. **地址生成**：`rb[47:0] + imms12`（访存基址取低 48 位，`ADR-0012` D8.7）。
  3. **控制转移目标**：`ip + (imms18<<2)`（`iiii`/`riii`）、`rbHA + rdHB + (imms12<<2)`（`rrii`），结果**整 64 位写 `rb0`**、取 `rb0[47:0]` 作下一条地址（`sdd/spec/SimRISC-06`、`ADR-0012` D8.3）。
  4. **条件判定**：8 种条件按数据值判（无标志寄存器，`sdd/spec/SimRISC-00 §3.2`）。
  5. **RAS 压/弹判定**：`call`/`ret` 的 C1–C3b / D1–D4b（`sdd/spec/SimRISC-00 §2.4.1–2.4.2`），判定通过后才允许写；`MRPTR≠0` 的 MemRAS 条目读取走 MEM。
  6. **发射到多周期单元**：`mul`/`div`/`fp`/`fpSlow`（§5.3）；`cs.*`（3 个 rd 源）与 FMA（3 个 rf 源）超 2R 预算 ⇒ 第三源在 ID 第二拍读（§5.1）。
  7. **例外**：ILLI 已在 ID 判定（`in.lawIll`）；EX 只做 **MALIGN**（唯一需要操作数地址的例外检查）与优先级 mux（`UNDI > ILLI > RASOF/RASUF > MALIGN > CFXREG/CFXPERM`）；FP 形式译码同样随 `id2ex.fpInfo` 传入。
- **入口寄存器**：`id2ex_*`（含 `law_ill`、`fp_info`）。
- **出口寄存器** `ex2mem_*`：`ip`、`res`、`dst[]`、`dst_grp`、`wb_cnt`、`mem_req{en,we,size,addr[47:0],st_data}`、`exc`、`cfx_cmd`、`ras_op`。
- **控制信号**：`ex_stall`（FU busy / `rrii` 的 `rbHA` 读口冲突）、`flush_all`、`redirect{npc, flush}`（`ADR-0053` D4：wuqing 自持 PC/flush）。
- **DADAO 要点**：源头读值必须已在 ID 捕获（`sdd/spec/SimRISC-04`「硬件先读全部源操作数再写结果」）——`rrrr` 双目的与源同寄存器时行为确定。

### 2.6 MEM（访存与帧写）

- **职责**：
  1. **单次访存**：`ld.*`/`st.*` 各宽度一次 SRAM 往返（`sramLatency=4`）；按**大端**做字节车道选择与拼接；非对齐 ⇒ MALIGN（各册对齐要求见 `sdd/spec/SimRISC-01`）。
  2. **多元素**：`ldm`/`stm` 按 `element_ptr`/`beat_cnt` 迭代，每拍 1 个元素 / 1 个 beat；**部分生效**不造回滚（`DADAO-12`）。
  3. **原子**：`lr`/`sc` 的「重读—比较—写」在同一条指令内完成；保留项 `resv{addr, width}` 1 条（单 hart，`ADR-0054` D1/D2）。
  4. **cfx 面**：`trap` 的帧写、`cfx2rc` 的 cfx 写、`escape` 的出口意图读（经 Gewu 端口，`ADR-0053` D3）。
  5. **fence**：Tiny 无 cache/MMU ⇒ `fence` 只作**访存排空屏障**（等 `wbq` 与在飞访存清空）。
- **入口寄存器**：`ex2mem_*`。
- **出口寄存器** `mem2wb_*`：`ip`、`wdata`、`dst`、`dst_grp`、`wb_en`、`exc`、`cfx_commit`、`next_ip`（控制转移时）。
- **控制信号**：`mem_stall`（SRAM 未响应 / 多元素迭代 / 帧写往返）、`flush_all`、`mem_exc`（MALIGN / CFXMEM / CFXPERM）。
- **DADAO 要点**：初版**无 cache / 无 PTW / 无 TLB**（`sdd/data/machine.yaml`：`tiny.capabilities.ptw=false`、`cache=false`），MEM 直连 SRAM：8 KiB BootROM + 256 KiB 主存 + 8 KiB hmon（`machine.yaml`）。

### 2.7 WB（写回与提交）

- **职责**：
  1. **写口仲裁**：`rd`/`rb`/`rf`/`ra` **每 bank 1 写/拍**（端口结论）；`rrrr` 双目的占 2 拍、`ldm` N 元素占 N 拍、`rd2ra`/`ra2rd` 的 RA 块写占 N 拍。
  2. **特殊写**：`rd0` 丢弃；`rb0` 不可作显式目的（`rb0` 由 `ip` 更新另路驱动）；`rf0` **掩码写**（只更 `[33:32]`/`[4:0]`，异常位 sticky，`sdd/spec/SimRISC-00 §2.3.1`）；`set.w`/`or.w`/`andn.w` 的 **16 位 lane 写**（读改写，`sdd/spec/SimRISC-03`）。
  3. **RAS 更新**：`call`/`ret` 按判定结果写 `ra63`/`RACNT`（环形缓冲 + 隐藏基准，`sdd/spec/SimRISC-00 §2.4.3`、`ADR-0012` D7 第 5 条）；MemRAS 的压/弹在 MEM 完成数据部分。
  4. **提交**：更新 `ip`（顺序 `ip+4` 或控制转移写回的 64 位值）、向 Gewu 发提交事件（cfx 写 / 帧 / escape / 中断 ack）、投递中断（指令边界）、发 `redirect`。
- **入口寄存器**：`mem2wb_*` + 写回队列 `wbq`（长延迟单元完成与多写回条目在此汇合）。
- **出口寄存器**：写口 `{grp, idx, en, data, lane_mask}`、`ip`（架构）、提交事件。
- **控制信号**：`wb_stall`（写口冲突 / `wbq` 满，反压全流水）、`wb_commit`、`redirect`、`flush_all`。
- **DADAO 要点**：**写回队列是必需的**——一条指令可能产生多个目的（`rrrr` 2 个、`ldm` N 个、`ra2rd` N 个），而写口只有 1 个/bank；队列把「一次退休多目的」摊成 N 拍，与 wuming 的 `sDual`/`sMreq` 形态等价但由队列而非 FSM 状态承担。

## 3. DADAO 差异清单（相对 Rocket，逐条溯源）

> 每条给出「语义来源」（`sdd/spec/` / `sdd/data/` / ADR）与「wuqing 结构影响」。**结构差异 ≠ 语义变更**：wuqing 不新增语义（`ADR-0069` 不变项）。

| ID | 差异 | 语义来源 | wuqing 结构影响 |
|---|---|---|---|
| W1 | 四组寄存器各 64×64 位，`rd`/`rb`/`rf` 为 **2R1W**、`ra` 为 **1R1W** | `sdd/spec/SimRISC-00 §2`；端口结论 | ID 读口按组独立（4:1 输出选择）；超预算按 +1 拍串行：`cs.*`（3 rd 读）、`rrrr` 双写、`ftfma/fofma`（3 rf 读） |
| W2 | `rd0` 恒 0 且写丢弃；`rb0` 只读 = IP；`rf0` = FCSR（掩码写 / sticky / ft 结果只写低 32 位）；`ra0` = `RACNT‖MRPTR` 合成 | `sdd/spec/SimRISC-00 §2.1–2.4`、`§2.3.1` | 四组各一个特殊 0 号旁路；`rf0` 与 `set.w` 走「读改写」写口；`ft` 窄写只改低 32 位（`SimRISC-07`） |
| W3 | `rrrr` 双目的：`rdHA` 高 64 / `rdHB` 低 64，二者不得同为 `rd0` 或同一寄存器 | `sdd/spec/SimRISC-04 §1.1/§1.4/§1.5` | EX 出双结果，WB 占 2 个写口拍；ID 判定 `rdHA==rdHB` ⇒ ILLI |
| W4 | `ldm`/`stm` 多元素：`{rdHA:rdHA+immu6-1}`，`immu6 ∈ 1..63`，`immu6=0` ⇒ ILLI | `sdd/spec/SimRISC-01 §1` | 最坏 63 个目的 ⇒ **写回队列**必需（W1 的 1W/bank + §5.2）；MEM 按元素/beat 迭代（`block_model`：1×N + 5×beats + 2） |
| W5 | **IP = 当前指令**：`rb0` 读出「正在执行的指令地址」，控制转移把 64 位结果**写回 `rb0`** 并取低 48 位作下一条地址；顺序 = `ip + 4`，无 ±4 偏置 | `sdd/spec/SimRISC-00 §2.2`；`sdd/spec/SimRISC-06` 首段；`ADR-0012` D8.3/D8.7 | `rb0` 由流水线携带的 `ip` 字段提供（非现场 PC 寄存器）；`npc` = 顺序 `+4` 或 EX 算出的 64 位目标；`advancePC` 语义 = 提交时 `ip+4` |
| W6 | 取指/访存**大端**；指令恒 32 位、4 字节对齐（`ip[1:0]≠0` ⇒ IALIGN） | `sdd/spec/SimRISC-00 §3`；`sdd/spec/DADAO-21`（ABI 端序） | F2 做字节重排；MEM 访存车道按大端拼接 |
| W7 | 立即数**分片**：`imms12`/`imms18`/`immu18`/`imms24`/`immu6`/`immu16`（4+6+6）散在 `ha/hb/hc/hd` | `sdd/spec/SimRISC-00 §3.1`；`sdd/spec/SimRISC-03`（`rwii`） | ID 的立即数拼装 + 左移 2 是独立组合锥（§6 切段点）；`set.w`/`or.w`/`andn.w` 目的兼源 ⇒ 读改写 |
| W8 | **RAS 是架构状态**：RegRAS 63 槽（`ra1`–`ra63`，`ra63` 为栈顶）+ MemRAS（`ra0.MRPTR`）；实现用**环形缓冲 + 隐藏基准** | `sdd/spec/SimRISC-00 §2.4`、`§2.4.1–2.4.3`；`ADR-0012` D7 第 5 条 | `ra` 组 1R1W + 隐藏 base；`call`/`ret` 在 EX 判定、WB 更新 `RACNT`/条目；MemRAS 走 MEM；**不使用** BP 的推测 RAS |
| W9 | Tiny **无 cache / 无 MMU / 无 PTW**，主存 = SRAM（8 KiB BootROM + 256 KiB + 8 KiB hmon） | `sdd/data/machine.yaml`（`tiny.capabilities`、`bootrom`/`ram`/`cfx_sram`）；`ADR-0069` D5 | F1/MEM 直连 SRAM；无 I/D cache、无 TLB ⇒ 无 `fence.i`/`sfence` 语义，`fence` 只作排空屏障；访存代价 = `sramLatency` + beat |
| W10 | 多周期单元集合：整数乘（5 级 DSP48）、除/取余（迭代移位减）、FP 除/开方（`fpSlow`，rounder `split=2`）、FP 加减乘/FMA/转换 | `docs/core-wuming-cycle-model.md §5`（`005`/`008`/`010`/`012`/`014`/`018`） | EX 外的**多周期单元**+ scoreboard（§5.3）；指令级延迟取 wuming 实测值（S13–S16），**不重测** |
| W11 | 首期**含 FPU**：`rf` 组 + FP 运算单元（含 FMA 三源） | `ADR-0069` D5；`sdd/spec/SimRISC-07`；`docs/core-wuming-cycle-model.md §3`（07 册） | `rf` 2R1W ⇒ FMA 第三源在 ID 第二拍读（§5.1）；`rf0` 作为源（qNaN）与状态寄存器双身份 |
| W12 | `cfx2rd`/`cfx2rc`：数据通路**只连 `rd` 组**；读写不存在/无权限的 cfx 寄存器 ⇒ CFXREG | `sdd/spec/SimRISC-11 §4`；`ADR-0053` D1–D3、D7 | 首期 **Gewu 组合读 + wuqing 写回**（`cfx2rd` 在 EX 读、WB 写 `rd`；`cfx2rc` 在 MEM 提交写 Gewu）；M22 request/done 握手后置 |
| W13 | 原子 `lr`/`sc`：保留粒度 = 精确地址 + 访问宽度；单 hart 不实现「另一 hart 同址 store 清保留」；`lr` 的 `.t`/`.w`/`.b` 只写目的低 32/16/8 位（高位保持） | `sdd/spec/SimRISC-12 §1`；`ADR-0054` D1/D2 | 1 项保留寄存器；`sc` 在 MEM 内「重读—比较—写」（wuming 命中 13 拍 = 重读 5 + 写 5 + 3）；`lr` 走 lane 写 |

## 4. 与 Rocket 的对应关系

### 4.1 级映射

| wuqing | Rocket（结构参考） | 对应说明 |
|---|---|---|
| F1 | `Frontend` 的 `s1`（`s1_pc`/`s1_valid`） | 只保留「PC → 取指请求」；Rocket 的 TLB/ICache 请求在此，wuqing 换成 SRAM |
| F2 | `Frontend` 的 `s2`（`s2_pc`、取指响应） | Rocket 在 F2 查 BTB/预测器；wuqing 初版无预测器 |
| IBuf | `IBuf.scala` | 同为 1 条/拍向 decode 供指令（Rocket `require(decodeWidth == 1)`） |
| ID | decode 级（`Decode.scala`、`id_*`） | 译码 + 立即数拼装 + 读口 + 冒险检查（Rocket 的 `bypass_sources`/`id_ex_hazard` 在此） |
| EX | execute（`ex_reg_*`） | ALU/AGU/条件判定；Rocket 的 `MulDiv` 在 EX 侧并行，wuqing 同构但单元实现取 wuming |
| MEM | memory（`mem_reg_*`） | Rocket 在此访问 DCache/AMO；wuqing 直连 SRAM + `lr`/`sc` 保留项 |
| WB | writeback（`wb_reg_*`） | 写口 + 提交；Rocket 在此写回并处理 `take_pc`，wuqing 在此提交 `ip`/RAS/Gewu 事件 |

### 4.2 保留 / 替换 / 删除

- **保留结构**：五级划分与级间寄存器、`fetch → IBuf → decode` 的解耦、EX 输入的操作数选择位（Rocket `ex_reg_rs_bypass` 同构，本设计只用 WB→ID 一档）、load-use 互锁、单写口提交。
- **替换**：`CSRFile` → **Gewu**（cfx 寄存器堆 + 判权/帧，`ADR-0053` D1/D6）；`FPU`（hardfloat）→ 保留算法结构，端口/延迟按 DADAO 口径（W11）；`MulDiv` → `WumingMul`（5 级 DSP48）/`WumingDiv`（迭代移位减）/`fpSlow`（W10）。
- **删除**：ICache/DCache/PTW/TLB（Tiny 无 cache/MMU，W9）；BTB/预测器与推测 RAS（`bpEnable=false`，W8）；AMO 全套（`AMOALU`）→ 只留 `lr`/`sc` + 1 项保留（W13）；`fence.i`/`sfence` 的 cache/TLB 维护语义 → 只留排空屏障。
- **DADAO 特有**：写回队列（多目的摊拍）、`ra` 组与环形 RAS 基准、`rb0` 常携 IP、大端重排、立即数分片拼装、四组寄存器的 0 号寄存器旁路（W1–W12）。

## 5. 冒险、scoreboard 与冲刷

### 5.1 寄存器端口与前推

- **读口预算**（端口结论见 W1，前推见同源项 S6/S7）：`rd`/`rb`/`rf` 各 2 读、`ra` 1 读；超预算指令（`cs.*` 3 rd 读、FMA 3 rf 读）第三源**在 ID 第二拍**读，`id_stall` 1 拍。
- **前推**：只做 **WB→ID 前推**（写口值在 ID 读口同拍可见，1 拍）；**不做** EX→EX / MEM→EX 前推——DADAO 的结果集中在 WB 写口（写回队列），做深度前推需为每组寄存器加 N:1 选择锥，与 §6 的时序目标冲突。
- **load-use**：`ld` 数据在 SRAM 往返后回 WB，依赖指令停 `sramLatency − 1 = 3` 拍（`sramLatency` 变化时按同一公式派生）。

### 5.2 写回队列

- `wbq` 深度 `wbqDepth=4`，条目 = `{grp, idx, data, lane_mask}`；**每 bank 每拍出 1 条**。
- 一条指令的目的数：`rrrr` 2、`ldm`/`ra2rd`/`rd2ra`/块复制 N、`sc` 1（状态；`rdHB=rd0` ⇒ ILLI）、其余 1 或 0。
- 队列满 ⇒ `wb_stall` 反压全流水（单发射、严格按序提交）。

### 5.3 scoreboard（长延迟单元）

- **形式**：`sb_busy[grp][idx]` 位表（`sbEntries = wbqDepth`）；ID 读口查询，命中且不可前推 ⇒ `id_stall`（查询口按 4 组做 4:1 读出）。
- **写口分层**：忙位与属主 tag 按 **bank 拆 4 个独立寄存器组**，每组一个写口；`grp` 2→4 一位热码，目的索引在 **ID2 预译码**成 64 位一位热码（随 `d1Ctrl` 寄存；`lr` 预译码 `srcAIdx`），写口只做 `bank_en & idx_onehot`；`ntag` 的 32 位属主数据只进被选中的 bank（不进组/索引译码）。清位三条路（WB drain、`cs.*` 条件为假的 EX 出口、重定向整清）同样按 bank 拆，属主 tag 比较每 bank 一次、清位仍用索引一位热码。块目的（`ldm`/`stm`/块复制/分类）是**区间**写，仍在写口按 bank 做区间比较。
- **单元**：`mul`（5 级流水的 DSP48 链，`mulLatency=9`）、`div`/`rem`（迭代移位减，`divLatency=67`/35/19/11 按位宽）、`fp`（加减乘、转换、缩放、FMA，`fmaLatency=13`）、`fpSlow`（FP 除/开方 32/61）。
- **语义**：单元按发射顺序占用，完成后经 `wbq` 释放目的；**后续独立指令继续流过 EX**（这是相对 wuming 多周期 FSM 的主要吞吐差）。依赖指令在 ID 停等（不重放、不投机）。
- **成形参考**：wuming `WumingMul`/`WumingDiv`/`fpSlow` 的完成握手（`docs/core-wuming-cycle-model.md §5`），wuqing 只把「完成即写回」改为「完成入队 + 写口仲裁」。

### 5.4 控制转移与冲刷（BP off）

- 每条控制转移在 **EX** 解析（`ret` 走 MemRAS 时目标在 MEM 得出，+1 拍），重定向冲刷 F1/F2/IBuf/ID 中在飞指令：**惩罚 4 拍**（重定向后第 5 拍首条目标指令进 EX）；置 `idSecondCycle` 后 ID 多一级寄存，**据 gap 直方图推得惩罚 5 拍**（§6.3）；跨 beat 目标另付取指缺失（`fetchBeats` 填充 + `sramLatency`）。
- `br.*` 不成立 = 顺序路径，无惩罚；`jump`/`call` 无条件重定向。
- 与 Minor 的关系：Minor 关预测器后同样是「顺序取指 + Execute 解析 + 冲刷」，两侧都无「预测正确」快路径（S3）。

### 5.5 例外与中断（精确）

- **判定/写帧/提交三段切**：EX 判定 (`ILLI`/`MALIGN`/`RASOF`/`RASUF`/`CFXPERM`) → MEM 写帧（`trap` 的 cfx 帧、`escape` 的出口意图）→ WB 提交并 `redirect`；例外指令之前的指令已完成、之后的全冲刷。
- **中断**：在**指令边界**（WB 提交点）投递，`swym` 执行期间不取（`sdd/spec/SimRISC-12 §2`）；Tiny 无 async（`ADR-0068` D3）。
- **Gewu 不驱 PC/flush**：Gewu 只出 `redirectReq`/`redirectTarget`，PC 与 flush 一律由 wuqing 驱动（`ADR-0053` D4）。

## 6. 频率预算（50 / 100 MHz）

### 6.1 引用（不重测）

- **M19/M21 实测基线**（合并树，同一组数字即 `ADR-0069` D4）：**100 MHz WNS −1.569 / TNS −1277.536**，**50 MHz WNS +3.165 / TNS 0**；资源 **LUT 68551 / FF 37858 / BRAM36 64 / DSP 38**。
- **100 MHz 最差路径**：`qHead_reg[0]/C → memData_reg[42]/D` **11.233 ns**（logic 2.752 / route 8.481 ≈ 75.5%，27 级 / CARRY4=3）——**队列头 → 操作数读 → memData** 族（对应口径）。
- **其后限制族**：`div/aAbs → wbRaData/D`（40 级 / 26 CARRY4，≈ −1.010）与 `state → wbRbData/D`（≈ −0.974）——都是「多周期 FSM 状态 → 写回 mux」的长选择锥。
- **结论**：100 MHz 未达是**单时钟域组合路径**（wuming 非流水）问题；wuqing 每级之间有寄存器 ⇒ 同一锥被级间寄存切段（`ADR-0069` D4 的「译码/写回/入口切段」即此意）。

### 6.2 每级预算与切段点

| 级 | 50 MHz（20 ns/级） | 100 MHz（10 ns/级） | 切段点（沿用 M19 结论） |
|---|---|---|---|
| F1 | 余量充裕 | PC 选择 + 取指请求（短） | 重定向 `npc` 在 WB 级寄存（切段法同读口前移） |
| F2 | 余量充裕 | 字节重排 + 对齐检查 | 大端重排放在 F2 级内，不跨级 |
| IBuf | 余量充裕 | 队列写/读口 | 队头读出与反压在级内 |
| ID | 余量充裕 | **译码 + 立即数拼装 + 4 组读口 4:1 选择**（本设计最重的级） | 译码/操作数读切段（M19 `017`：`sDec→sExec` 边界寄存）；`idSecondCycle` 已实现并启用（§6.3） |
| EX | 余量充裕 | ALU / 地址 / 条件 / 目标 | 写回级寄存（M19 `016`）；`rrrr` 双结果在写口摊 2 拍 |
| MEM | 余量充裕 | SRAM 往返 4 拍（每拍短） | 多元素迭代为状态推进，不是组合锥 |
| WB | 余量充裕 | **写口仲裁 + 特殊 0 号 + RAS 更新 + Gewu 提交** | 写回 mux 重组（M19 `016`/`021` 的 `memData` 重组）；`wbq` 定长队列替代深选择锥 |
| 多周期单元 | — | mul 5 级 DSP48 / div 迭代 / fpSlow rounder `split=2` | M19 `014`/`005`/`018` 已收敛的实现直接复用 |

- **50 MHz**：单级 ≤20 ns；wuqing 的每级远短于 wuming 的全组合路径（后者 50 MHz 仍有 +3.165 ns 余量）。**实测（§6.3）**：50 MHz WNS **+0.645 ns**（0 failing）——达标但余量只有 3.2%，且瓶颈是 `RAS 条目/指针 ↔ scoreboard 忙位` 的互锁锥（route 占 91%），不是「每级都很短」那么简单；50 MHz 不需额外切段，但这条锥是 100 MHz 的首要切段对象。
- **100 MHz**：单级 ≤10 ns；风险集中在 **ID**（263 个 id 的译码 + 立即数分片 + 4 组读口）与 **WB**（写口仲裁 + 特殊 0 号 + RAS）；ID 第二拍已实现并启用（`idSecondCycle`），WB 第二拍（`wbSecondCycle`）仍是 `require(!…)` 守卫的占位。
- **不重测**：本册不新增综合/时序实验；wuqing RTL 建起后由 M22+ 的时序任务实测 WNS（口径同 M19：`synth=default / place=AltSpreadLogic_high / route=Default`）。

### 6.3 实测标定与时序结果（2026-12-11）

**测量面**：`WuqingTinyTraceConfig`（`traceField=true`）在 275 个 `tdd/inst` 镜像上跑 `+trace-field=1`；trace producer 记每条指令的 EX 入口拍（`trace-ex`，与 wuming 的 `exec … cycle=` 同义）、写回排空拍（`trace-wr` 的 `cycle=`）与退休拍。三个度量（全部来自仿真，无设计值）：

- **`first_write`** = 该指令第一次写回排空拍 − EX 入口拍 ⇒ *issue → 结果可见*（依赖指令在 ID 当拍经 WB→ID 旁路取到）；
- **`gap`** = 下一条顺序指令的 EX 拍 − 本条 EX 拍（只留 `next = ip+4` 且两侧都非控制转移的样本）⇒ *占用/吞吐*，即 wuming 表的口径；
- **`last_write`** = 最后一次排空拍 − EX 拍（多目的指令：写回队列每拍 1 写，故 ≈ `first_write` + 目的数 − 1）。

**S12–S18**（参数 = RTL elaboration 现场打印的 `WuqingCore: params`，已与 §1.3 逐项相等；实测 = 上述度量）：

| 同源项 | 参数（§1.3） | 实测 | 实测−参数 | 结论 |
|---|---|---|---|---|
| S12 `ldLatency` | 8 | 8（10 个 `ld.*` 的 per-id 中位，样本分布 7–10） | 0 | 一致 |
| S13 `mulLatency` | 9 | 11（8 个 `mul.*` 的 `first_write` 最小值） | +2 | 整数队列入队/出队偏置 |
| S14 `divLatency` | 67 | 69（`div.uo/so`、`rem.uo/so`；8/16/32 位分别 13/21/37） | +2 | 同上 |
| S15 `fpDivLatency` | 32 / 61 | 33 / 62（`ftdiv`+`ftroot` / `fodiv`+`foroot`） | +1 | FP 队列偏置 |
| S16 `fmaLatency` | 13 | 14（`ftfma`/`fofma`） | +1 | 同上 |
| S17 `cfxLatency` | 3 | `gap` 3（中位；`first_write` 2） | 0 / −1 | 参数对应「依赖间距」 |
| S18 `blockModel` | (1, 5, 2) | 每元素 1 + 每 beat 5、`n_base` 2；**beats = N**（每元素一拍） | 8 B 元素一致 | 窄元素 >2×，见下 |

- **队列偏置是结构性常数**：多周期单元结果先入写回队列再出队 ⇒ `first_write = 参数 + 偏置`（整数 +2、FP +1）。可复现口径 = **各族 `first_write` 的最小值在 id 间一致**（执行断言的 21 个 id：`mul.*` 8 个全为 11、`div`/`rem` 64 位 4 个全为 69、`div.ub/uw/ut` = 13/21/37、`ftdiv`/`ftroot` = 33、`fodiv`/`foroot` = 62、`ftfma`/`fofma` = 14）；per-id 的 `max` 可高 1–2 拍（`mul.uo` 13、`ftdiv` 中位 33.5、`fofma` 15），来自双目的排队与 fflags 的第二次写。它不是标定误差；跨版本对比应取同一（min）口径。
- **S17**：`cfx2rd` 在 EX 当拍读 cfx、WB 写回（`first_write` 2），而 §5.1 的依赖间距是 3 ⇒ 参数 3 对应 `gap`。
- **S18**：`stm.o`（8 B 元素）实测 `gap = 6N + 2`（N = 1/2/3/5/8 ⇒ 8/14/20/32/50）；`ldm.o` 实测点 **8/15/22/36/58**（同 N）⇒ 每元素 +7（1 元素 + 5 beat + 1 目的写回排空，§2.7 的写口语义），截距 1（N=8 处实测 +1 为队列背压），故 `7N+2` 只作上界口径。8 B 元素下 beats = N，与 (1,5,2) 一致（实测/模型 1.07–1.18）。
- **窄元素多元素传送 >2×（登记）**：`ldm.sb`/`ldm.sw`/`ldm.ub`/`ldm.uw`/`stm.b`/`stm.w` 在最大 N 处实测/模型 = 2.83–4.27×。原因：MEM 按**每元素一次 SRAM 往返**迭代（§2.6「每拍 1 个元素 / 1 个 beat」），beats 实际 = N 而非 ⌈N·w/8⌉ ⇒ 窄元素拿不到打包收益。这是 §2.6 的结构选择，不是本件引入的回归；若要让窄块传送按 wuming 模型收敛，需给 MEM 加「窄元素打包进 8 B beat」的迭代器（另立任务）。
- **与 Minor 的比值**（不设阈值，`ADR-0068` D7）：275 镜像逐镜像比「应用窗口内 CPI」（wuqing）对「Minor 全程 CPI」（`system.cpu.numCycles / commitStats0.numInsts`），按助记符聚成 223 族 ⇒ 比值中位 **0.558**（族中位范围 0.395–1.347；只有 `cfxreg` 1.02 与 `trap` 1.35 大于 1）。两侧窗口不同（wuqing 应用窗口 / Minor 全程含 boot）⇒ 这是**异窗口参考值**；Minor 全程 CPI 在 275 镜像上近似常数 **16.000–16.071**（与 wuqing 窗口 CPI 的相关系数 **−0.116**）⇒ 族间差异几乎全部来自 wuqing 侧。代表族：`ld.o` 0.55、`st.o` 0.45、`ldm.o` 0.51、`stm.o` 0.54、`mul.uo` 0.49、`div.uo` 0.92、`ftdiv` 0.52、`ftfma` 0.40、`cfx2rd` 0.60。逐族数值在运行期证据的比值报告里。
- **回归**：同一补丁集的 `WuqingTinyTraceConfig` 复跑基线 —— 签名槽 275/275 全等（golden = `WumingTinyTraceConfig`）、40 例逐字段 trace 40/40。

**50 / 100 MHz 时序与资源**（新配置 `WuqingTinyFPGAConfig`，Genesys2 `xc7k325tffg900-2`，flow 与 M19 同：`synth=default / place=AltSpreadLogic_high / route=Default`，100 MHz → server208、50 MHz → zzx202 并行；同一份 318 文件 netlist 载荷）：

| 档 | WNS / TNS | failing / total | LUT | FF | BRAM36（tile） | DSP | wall |
|---|---|---|---|---|---|---|---|
| 50 MHz | **+0.645** / 0 | 0 / 133766 | 95183 | 47346 | 64（68） | 38 | 2596 s |
| 100 MHz | **−5.303** / −82103.805 | 32495 / 133764 | 96654 | 47344 | 64（68） | 38 | 4968 s |

- **wuqing 首版自身基线 = 上表 50 MHz 行**（WNS +0.645 / LUT 95183 / FF 47346 / BRAM36 64 / DSP 38）：后续迭代与它比，不与 M19 的 wuming 基线比（后者 **仅参考**：LUT 68551 / FF 37858 / BRAM36 64 / DSP 38 ⇒ wuqing 多 39% LUT、25% FF，DSP/BRAM 相同；多出来的部分是四级流水寄存器 + scoreboard（4×64 忙位 + tag）+ 写回队列 + 263 id 的译码）。
- **50 MHz 达标但余量薄（+0.645 ns / 3.2%）**：最差 `ras/topPtr_reg[1]/C → ntag_3_24_reg[15]/CE` 18.532 ns（logic 1.68 / route 16.85 = 91%，28 级）；top-200 报告的 Setup 组 200 条**全部**是 `topPtr → 忙位 tag CE` 族，Recovery 组 200 条中 194 条的源是复位同步链的 `sync_0_reg_rep__1/C`（`rst_sync` 仅 6 条：CLR 5 + PRE 1），同属异步复位恢复路径。即 50 MHz 的瓶颈**不是** ID 译码或 WB 写口 mux，而是 **RAS 指针/条目 ↔ scoreboard 忙位互锁**的组合锥（route 主导）。
- **100 MHz 未达（−5.303 ns）**：最差 `ras/entries_1_reg[3]/C → ntag_3_41_reg[11]/CE` 14.756 ns（logic 1.92 / route 12.83 = 87%，30 级），其后同源族（按 pin，取自同一份 top-200 报告）：`entries_1 → ntag_*` **81**、`→ sigZ` **29**（R 22 + CE 7）、`→ remZ` **29**（CE 18 + R 11）、`→ xZ` **28**（CE 25 + D 3）、`→ rmagZ` **22**（D 19 + CE 3）、`→ rexpZ` **6**、`→ step` **4**、`→ signZ` **1**。路径形状：**RAS 条目读出（63:1）→ EX 的 call/fold 控制 → Gewu 权限判定（`cfxPermDenied`）→ MEM 例外脉冲（`excpValid`）→ `srcC` 组选择 → scoreboard 忙位 tag CE**——一条跨 ID/EX/Gewu/MEM 的「例外-杀停互锁」锥。
- **切段点（按实测，不按猜测）**：① **`ra` 组读（RAS 63:1 读出）在 ID→EX 边界寄存**，`id2ex` 后的 EX/MEM 不再直接吃 `ras.io.top`（对应 §6.2 的「ID 译码/操作数读」切段）；② **MEM 例外→scoreboard 忙位的杀停改在 WB 提交点**（`killFromWb`/`wbSeq` 已是现成信号，把 MEM 直连的 tag-CE 路径断开）；③ 若①②后仍不够，再置 `idSecondCycle`（032 时仍是 `require(!…)` 守卫的占位、未实现； 已实现并启用，见本节末）；032 实测主族不在纯译码锥里，故当时**不开**。

**ID 第二拍（2026-12-12）**：`WuqingTinyTraceConfig`/`WuqingTinyFPGAConfig` 置 `idSecondCycle=true`；ID1 = `ibuf/head → 译码 + 立即数`，ID2 = 读口/前推/scoreboard（第三源仍在 ID2 的 `second` 拍）。同镜像 A/B（关/开/`cp`+md5 还原三份独立重建，275 镜像）：

- **拍数与语义**：每条指令（含第三源族，两种模式下第三源都另多一拍）都必须经 ID1→ID2，故**全族 ID 延迟一致 +1**；`seq 0` 的 EX/retire 拍 **275/275 +1**；应用窗口退休流（pc/insn 与条数 103262）逐镜像相同；相对 S12–S18 **20/20 不变**（`ld` 8 / `mul` 11 / `div` 69 / `cfx2rd` gap 3 / `stm.o` 6N / `ldm.o` 7N；S18 的 report-only N=8 点列有 ±1.5 中位噪声，斜率不变）。即流水级只加**延迟 1 拍**，不改变各级相对距离。
- **重定向**：取指重定向后 issue gap **6520 个 +1**（新 ID 级也要冲；据 gap 直方图推得惩罚 4→5），未重定向的 88819 个 gap 为 0（`other_prev` 共 92582）；boot/轮询环按时序的迭代差另带少量 ±1/±n（直方图在运行期证据）。
- **100 MHz**：WNS **−3.729** / TNS −35165.941（035 −3.656 / 034 −4.189 / 032 −5.303），LUT 99688 / FF 47602；worst `id2ex_imm → mdu/fpSlow/remFt/rmagZ` 13.096 ns（属 035 已有的多周期单元锥，不是 ID）。
- **边界 probe**：`ibuf/head_inst → id2ex_srcA` **无路径**（单拍注入版 13.404 ns / slack −3.59）；切开后 g7 `d1Ctrl→id2ex_srcA` **11.342 ns**、g8 `ibuf→d1Ctrl` **11.398 ns**（两者仍 >10 ns，如实记录）；g1 10.346 / g2 10.688 / g3 4.777 / g4 8.922 / g5 12.155。
- **族换源**：top-100 起始 `head_inst` **36→0**（032/035 的 ID 译码族消失）；本件 top-100 起始 `id2ex_imm`=100、终点 `rmagZ`/`rem`/`sigZ`…（多周期单元锥）。ID 锥本身**换源**为 `ibuf→d1Ctrl` 与 `d1Ctrl→srcA` 两段各 ~11.4 ns，不再是单条 14.4 ns。

**MDU 启动门与 `fpSlow` CE 锥（2026-12-12）**：035/036 后 100 MHz top-100 100/100 是 `id2ex_imm_reg[1] → mdu/fpSlow/remFt/rmagZ_reg[20]/CE`（13.096 ns / 27 级，route 84.9%）。逐级分解（base 报告）分四段：**S1 `id2ex_imm → EX(gewu) `res_exc`/`blkCopyOverlap` 合法性与块重叠** 3.498 ns / 8 级；**S2 EX→MEM 例外传播（`ras/entryCause`、`cfxPermDenied`、`entryPulse`、`excpValid`、`flushYoung`）** 5.344 ns / 15 级；**S3 `flushYoung → mem/v1_i_4 (mc.valid)`** 1.003 ns / 1 级；**S4 `mc.valid → fpSlow/remFt start → state CE`** 2.315 ns（含 1.789 ns 的 `mc.valid` 扇出）。⇒ 与舍入模式/`imm` 译码寄存无关，是**发射门 `mc.valid` 吃 `mem.flushYoung` + 跨 EX/MEM/MDU 布线**。

- **改动**：`WuqingExecute.io.mc.valid` 去掉 `!io.mcFlush`（只留 `!io.flush`，即 WB 重定向）；`WuqingMdu` 的 kill 块补**同拍发射 kill**（`killValid && issueFire && isYounger(ib.seq, killSeq)` ⇒ 置 `*Killed`、释放刚记的目的忙位，单元照常启动后排空丢弃）。接受路径的 `flushYoung` 与 MC 发射同拍不可能（同一指令不能既进 MEM 又发射）；多周期 MEM 例外（`CFXMEM`/`MALIGN`/`RASUF`）与更年轻发射同拍由同拍 kill 兜住。**不改延迟/拍数**。
- **100 MHz**：WNS **−2.705** / TNS −14010.586（036 −3.729 / −35165.941），LUT 99919 / FF 47615；原 `id2ex_imm → fpSlow/remFt/rmagZ` **13.096 ns 消失**，`g6` 同端点 **7.364 ns / 14 级（+2.049）**；新 worst 换源 `id2ex_ctrl_dst0 → mdu/busy_2_7/D` 12.374 ns（28 级，另族）。top-100：起始 `id2ex_ctrl_dst0`=98 / `srcAIdx`=2，终点 `res_redirectTarget`=26 / `busy_*`…；`id2ex_imm → fpSlow/remFt rmagZ` **47→0**。边界 probe：g1 10.711 / g2 9.546 / g3 5.542 / g4 7.470 / g5 10.814 / g6 7.364 / g8 8.442。
- **注入**（把 `!io.mcFlush` 加回，server207）：WNS −4.539、`g6` **13.681 ns** 重现、top-100 `id2ex_ip`=98（`→ fpSlow rem*/sigZ/rmagZ` 族回来）；`cp`+md5 还原后生成 `WuqingExecute.sv` 与主 P&R 载荷逐字节相同。周期：同镜像 A/B（改前/改后/还原）**275/275 逐镜像拍数相等**（合计 2804278），S12–S18 与 036 逐项相同。

**ILLI 合法性锥（`id2ex_ctrl_dst0 → mdu/busy_*` / `mem/res_redirectTarget`，2026-12-12）**：038 后的 worst 是 `id2ex_ctrl_dst0_reg[1] → mdu/busy_2_7_reg/D` **12.374 ns / 28 级**；top-100 起始 `dst0`=98、终点 `res_redirectTarget`=26 / `busy_*`≈58 / `nbusy`·`curCfx`·`id2ex CE`。逐级分解（base 报告）：**L1 `dst0 → res_exc`** 3.312 ns / 9 级（`d0+&blkCount`、`srcAIdx+&blkCount` 的 CARRY4 块范围与重叠比较）；**L2 `entryCause → cfxPermDenied`** 5.440 ns / 12 级（例外原因/优先级 → `excpValid`）；**L3 `entryPulse → fpKilled`** 1.728 ns / 5 级；**L4 `mdu/busy D`** 1.354 ns / 2 级（9+12+5+2=28，与报告 `Logic Levels: 28` 相符）。`res_redirectTarget` 端点 = 同一前缀 + 6.55 ns / 15 级的例外目标选择。⇒ **不是「目的索引译码 / busy 位写使能」锥**：L4 的 1.354 ns 里 MDU 单元内 Prop+net 只有 0.32 ns（2.6%），其余是段外布线；是 **EX 合法性 → MEM 例外 → {WB 结果, MDU kill} 同拍锥**。

- **改动**：ILLI 合法性整棵树搬到 ID（`WuqingLaw.ill(ctrl, imm, fpInfo)`——全部项只吃控制包、FP 形式译码与立即数，寄存器**索引**而非操作数），随 `id2ex` 寄存为 `law_ill`；FP 形式译码（`WuqingFpDecode`）同批移入 ID 寄存为 `id2ex.fpInfo`（EX 不再二次译码 `inst`）；`useMdu` 收敛为 `isMc && !law_ill && !isClassify`（`law_ill` 已含全部目的/FP 形式项）。EX 只剩 MALIGN（唯一吃地址值的例外检查）与原因优先级 mux。**不改延迟/拍数**。
- **候选否证**：A「目的索引/一位热码在 EX 入口寄存」= 现状（`id2ex_ctrl_dst0` 本身就是入口寄存器，锥从其 Q 起）；B「busy 位按 bank 拆写使能」只覆盖 L4 的 1.3 ns；C「`res_redirectTarget` 单独寄存」会改 WB 结果延迟（拍数变）。
- **100 MHz**（同 flow，server208）：WNS **−1.734** / TNS −5222.694（038 −2.705 / −14010.586），LUT 100083 / FF 47710，failing 16888→9137；worst 换源 `id2ex_ip → mdu/busy_3_5/D` 11.595 ns / 33 级（`ip → callFold` 的 RAS 合法性 → 原因 → MEM 例外 → kill 同族）。probe：`n1 dst0→busy` 12.374→**8.232**、`n2 dst0→res_redirectTarget` 12.634→**无路径**、`n3 dst0→nbusy` 12.374→9.776、`n4 srcAIdx→pushEntry` 12.656→**无路径**；`i1 d1Ctrl→id2ex` 11.151→**10.503**、`i2 ibuf→d1Ctrl` 10.319→**8.846**；`g1` 10.711→11.002、`g2` 9.546→9.750、`g5` 10.814→11.382、`g6`–`g8`（038 的 fpSlow 族）**无路径**。族换源：top-100 起始 `dst0` **98→0**、`srcAIdx` 2→0，改为 `ip`=97 / `ctrl_alu`=3（终点 `id2ex_srcA/srcC` 的 CE 为主）；`res_redirectTarget` 26→4。
- **注入**（把合法性树与 FP 译码放回 EX，server207）：WNS **−2.705**、worst `dst0→busy_2_7` 12.374 ns、`n1` 12.374 / `n2` 12.634 重现、top-100 `dst0`=98；`cp`+md5 还原回绿。
- **周期**：同镜像 A/B（改前/改后/还原三份独立重建）**275/275 逐镜像拍数相等**（合计 2804278，与 036/038 同），S12–S18 **20/20** 不变。
- **前提修正（同批）**：`idSecondCycle = true` 曾被配置改写在合并中丢掉（`WuqingTinyBaseConfig` 回到单拍 ID，与本节「已启用」矛盾）；本条把该行按原文恢复——不恢复则本条的改前/改后都落在**另一个流水结构**上，与 038 的基线不可比。

**RAS 例外杀停锥（`id2ex_ip → callFold → rasExc → kill`）**：039 后的 worst 是 `id2ex_ip_reg[5] → mdu/busy_3_5_reg/D` **11.595 ns / 33 级**（logic 2.290 / route 9.305 = 80.3%），top-10 里有 8 条同族换成 `id2ex_ip → id2ex_*_reg/CE`（11.463 ns / 32 级），另有 `id2ex_ip → mem/res_*`（11.464 ns / 35 级）。逐级分解（base `worst_paths.rpt`）：**S1 `ip → callRetAddr`（`ip + 4`）11 级 / 1.352 ns**（11 个 CARRY4；源寄存器 C→Q 另 0.223 ns 不在任一段内）；**S2 `callRetAddr → callFold/rasExc` 4 级 / 1.620 ns**；**S3 `rasExc → MEM 例外派发（含 cfx 地址选择）` 7 级 / 2.682 ns**；**S4 `MEM → Gewu permDenied/entryPulse → MEM` 8 级 / 3.677 ns**；**S5 `excpValid → mdu.killValid → busy D` 3 级 / 2.040 ns**（11+4+7+8+3 = 33 级、0.223+11.371 = 11.595 ns，与报告 `Logic Levels: 33` 相符）。⇒ 锥的形状是「EX 的 RAS 合法性 → MEM 例外脉冲 → Gewu 权限/入口 → 返回 MEM 的 `excpValid` → 杀停」，**不是** RAS 读口或忙位译码；S1 是纯 `ip` 函数（`ip` 早已寄存）、S4 是 MEM 与 Gewu 之间的往返、S5 是 032 切段点② 的「MEM 例外 → 忙位」残留。

- **改动**：①`ip + 4` 在 ID 计算并随 `id2ex.ipPlus4` 寄存，EX 的 `callFold` 比较、被压栈的返回地址与所有顺序 `nextIp` 共用（S1 移出该锥）；②MDU 杀停边界由 MEM 例外脉冲改为 **WB 提交重定向**（`killValid := wbRedirect`、`killSeq := wbSeq`）：MEM 例外仍在当拍冲掉 EX/ID 与 `id2exValid`，而被冲杀的指令必在下一拍带重定向提交（它不带 RAS 操作，写回队列的 RAS 写口不会拖住该提交），同拍仍在 `*Done` 的多周期单元由新增的入队门 `pushKilled` 丢弃；038 的同拍发射 kill 随之删除（边界晚一拍后由 `*Pend` 判定接住，单元延迟 ≥5 拍）；③`id2ex` 载荷寄存器只由 `idFire` 使能（年轻指令由 `id2exValid` 丢弃），把 `mem.flushYoung` 移出该 CE。**不改延迟/拍数**。
- **候选否证**：A'「`rasExc` 整体在 ID 寄存」会读到**早一拍**的 RAS 状态——call/ret 与上一个 RAS 提交（WB）可同拍出现在 ID，折叠判定会错（`raBusy` 只挡 RA 写、不挡 RAS 操作提交），故只上移纯 `ip+4`；C「ID 侧 `d1Ctrl→srcA` 单独寄存」会改流水（+1 拍）且它已不是本锥，留作后续。
- **100 MHz**（同 flow，server208）：WNS **−2.960** / TNS −14939.604（base −1.734 / −5222.694），LUT 100228 / FF 47642，failing 9137→22056。**锥本身被切掉**：probe `p1 ip→mdu/busy_*` **无路径**（base 11.595 ns / 33 级）、`p2 ip→id2ex CE` 11.463→**9.674**（32→**15 级**）、`p3 ip→mem/res_*` 11.464→11.817（35→**29 级**）、`p5 ip→gewu entryPulse` 9.881→9.756（30→23 级）、`g1 ras→id2ex CE` 11.002→9.737（22→14 级）；族换源：top-100 起始 `id2ex_ip` **97→0**（IP→CE 75→0、IP→busy 1→0）。但**整体 WNS 反而差 1.23 ns**：本 sample 里未触及的锥一起变慢（`g5 res_*→pushEntry_data` 11.382→12.842、`i1 d1Ctrl→id2ex` 10.503→11.969 且只剩 4 级而 route 11.35 ns），新 worst 为 `wbq/entries_2_grp → mem/pushEntry_data` **13.149 ns / 30 级**。同 flow 对同一载荷是**确定性**的（把三处改动整体回退后 server207 重 P&R 与 base 报告逐项相同：WNS −1.734 / TNS −5222.694 / LUT 100083 / FF 47710），故这不是测量噪声而是**布局对网表扰动的响应**：本锥的逻辑级数全线下降（−6…−17 级），本 sample 的布线全面变长。按 `Process-07 §5c` 本数字只作 `candidate`，合并后由主会话重测。
- **注入**（三处改动整体回退，server207）：生成载荷回到 base 的 `4e18bbe5e954`（与改前 P&R **同一网表**），该载荷重 P&R 与 base 报告逐项相同（WNS −1.734 / TNS −5222.694 / LUT 100083 / FF 47710）、`p1` 11.595 ns / 33 级与 `p2` 11.463 ns 重现；`cp`+md5 还原后载荷回 `1c799c0eb36b`、`run.sh` 两段回绿。
- **周期**：同镜像 A/B（改前/改后/`cp`+md5 还原三份独立重建）**275/275 逐镜像拍数相等**（合计 2804278，与 036/038/039 同），S12–S18 **20/20** 不变；改后与还原两次独立构建的载荷相同。




- **canonical（master `8fa93d6f3`，041 合入后，2026-12-14）**：同 flow 100 MHz ⇒ **WNS −0.220 / TNS −3.078 / failing 99 / LUT 88050 / FF 48171**（`Design State: Routed`）——041 写口拆分 0 拍但本放置使 canonical 由 +0.054 退到 −0.220（−0.274，`Process-07 §5c` candidate 对齐）；100 MHz 需继续收敛。
- **canonical（master `54b93f7f2`，048 合入后，2026-12-14）**：同 flow 100 MHz ⇒ **WNS +0.054 / TNS 0 / failing 0 / `Design State: Routed`**，**100 MHz 达标**；但余量仅 0.054 ns，未到 M19 上板判据 ≥ +0.5 ns。后续余量任务（041/045）与 FPGA 收口任务以此为基线。
- **canonical（master `e6950f247`，047 合入后，2026-12-13）**：同 flow 100 MHz ⇒ **WNS −1.120 / TNS −1922.713 / failing 6323**；worst `id2ex_ipPlus4_reg[26] → nbusy_3_10_reg/D` **10.949 ns**（logic 1.395 / route 9.554，87%），即 **core scoreboard 写口**，不是 047 的 MEM 族（该族 40→0 已在 047 验证）。047 的 candidate +0.011 未在 canonical 复现，属放置/锥换源；当前 100 MHz 收口落在 040/041/042 的写口结构整改上。
- **canonical（master `e2aeb4d7e`，046 合入后，2026-12-13）**：同 flow 重建 `WuqingTinyFPGAConfig`、server208 100 MHz ⇒ **WNS −0.405 / TNS −26.766 / failing 202**、`Design State: Routed`；距 100 MHz 仅 0.405 ns。后续以本条为比较基线。
- **canonical（master `b2dea79d4`，044 合入后，2026-12-13）**：从 master 补丁集重建 `WuqingTinyFPGAConfig`，server208 同 flow 100 MHz ⇒ **WNS −1.614 / TNS −4843.060 / failing 10944**、`Design State: Routed`。044 的 candidate −2.960 属单次放置响应（039 candidate 为 −1.734），官方口径取本条；后续任务以 `canonical` 为比较基线。

**WB 入队锥与放置 A/B（`wbq/entries_* → mem/pushEntry_data`）**：044 之后 100 MHz 的 **AltSpread candidate 臂** worst 是 `wbq/entries_2_grp_reg[1]/C → mem/pushEntry_data_reg[4]/D` **13.149 ns / 30 级**（logic 2.711 / route 10.438 = 79.4%；canonical 同族 worst 11.638 ns）。路径形状：`wbq` 条目 → MEM `pushEntry.data` 选择（160/103 脚的 `_wb_io_rfGrp` / `res_redirectAtWb` 选择网）→ MEM `auxIdx` → **RAS 63:1 条目读出**（MUXF7/F8 + CARRY4 链）→ ID `auxData` 转发 mux → 回 MEM `pushEntry.data`，物理跨度 41×152 个 slice（X58–99、Y46–198，纵跨约 3 个时钟区）。同载荷（318 文件逐字节相同）两臂：A `AltSpreadLogic_high` / `Default` ⇒ 13.149 ns / 30 级、post-place 12.458 ns / 29 级、WNS −2.960 / TNS −14939.604；B `Explore` / `Default` ⇒ **12.112 ns / 28 级**、post-place 11.630 ns、WNS **−2.152 / −5028.091**。B 把该锥压到 35×80 个 slice（Y198–278），`res_redirectAtWb` 网 0.649→0.124 ns ⇒ **放置解释约 1 ns**；但紧凑放置后仍有 28 级、route 9.53 ns、160+ 脚级（`_wb_io_rfGrp` 161→163）/ 129 脚的 mux 选择网不变 ⇒ 剩余 2.1 ns 来自**结构**（mux 链深度 + 选择网扇出），须在 RTL 侧切（ID `auxData` / RAS 读口寄存、`pushEntry.data` 选择按源拆分，或 `wbSecondCycle` 改拍数）。

**MEM 辅助读口寄存（`wbq → pushEntry.data` 锥切段，2026-12-13）**：037 的 A/B 判「放置约 1 ns、剩余 ~2.1 ns 属结构」后，本件在 **MEM 辅助读口的读出值**上加一级寄存：`auxCaptured` 在**块复制 `rd2rd`/`rb2rb`/`rf2rf` 与分类 `ftcls`/`focls`** 读元素的**那一拍**捕获 `auxVal`（已含 `sdd/spec/SimRISC-00 §2.1-§2.4` 的 0 号寄存器合成，且只在该拍使能；`stm` 只在请求拍用 `auxVal` 作写数、`crr` 不写 `auxCaptured`），写回 push 在**下一拍**从它取数（`pushAuxKind` 选 `auxCaptured` 或分类器输出）。读地址、`wbq` push 握手与 fire 拍均未变 ⇒ 拍数与语义不变。逐段（037 B 臂 28 级，源 C→Q 0.224 ns 另计）：`wbq→mem` **1.398**、`mem→ras` **2.266**、RAS 63:1 条目读出 **3.570**、`mem` 尾段（`auxVal`→分类器→`pushEntry.data`）**4.654**，合计 12.112 ns；切点在 RAS 读出（累加 12.487 ns）⇒ 两段 **7.458 / 4.654 ns**。

- **100 MHz（canonical flow：synth=default / place=AltSpreadLogic_high / route=Default）**：改前臂 WNS **-2.960** / TNS -14939.604 / failing 22056 / LUT 100228 / FF 47642；改后臂 WNS **-1.188** / TNS -1512.826 / failing 5284 / LUT 100307 / FF 47680（canonical `b2dea79d4` 基线 −1.614 / −4843.060 / 10944）。载荷：改前 `dd1a72aa2995`、改后 `7ad25505de48`，两臂只差 `WuqingMemory.sv`；改前与 037 B 臂 `2b4fd590eeea` 的 318 个网表文件中 317 个逐字节相同（唯一差异 `GewuFile.sv`）。
- **probe（同一 `report_timing` 组）**：改前 `wbq→pushEntry` **13.149 ns / 30 级**、`auxCaptured` 单元 0；改后 `auxCaptured→pushEntry` **无路径**（该数据改为进 `wbq` 条目寄存器）、`wbq→auxCaptured` **10.138 ns / 17 级**、`auxCaptured→wbq 条目 data` **8.637 ns / 15 级**；残留 `wbq→pushEntry` **11.054 ns / 21 级** 与 `cur_*→pushEntry` **11.131 ns** 属**窄 load 旧值合并**（`io.auxData` 在响应拍组合使用），本件未切。g1–g8 两臂逐项见运行期证据的 `probe-<arm>/`。
- **跨度**：改后 `wbq→auxCaptured` 的单元跨 **Y 174 行**、`auxCaptured→wbq data` 跨 **Y 95 行**，两段都是布线主导（逻辑各 1.4–1.6 ns）⇒ 切完后剩余差距属放置/floorplan（`wb` 与 `ras`/`mem` 纵跨上百行），不是门级深度。
- **族换源**：改后 top-100 起始 `wbq/entries_* → mem/pushEntry*` **8 → 0**；改后 top-100 前四族 `cur_blkAddr→dData` 40（worst −1.188）、`id2ex_ctrl_opWidth→pushEntry_data` 33（−1.147）、`id2ex_ctrl_mem→mask_*` 25（−0.856）、`cur_blkAddr→pushEntry_data` 2（−1.094）。
- **周期/功能**：同镜像 A/B（改前 / 改后 / `cp`+md5 还原三份独立重建）**275/275 逐镜像零拍差**（exec delta 直方图 `{0: 103262}`、issue gap `{0: 102987}`、合计 2804278 拍），S12–S18 **20/20** 且三份 asserted families 全等 ⇒ 本切法**不需要重标周期表**；275/275 签名 + 40/40 trace + 44 例 `cs.*`/`sc.*`/control-flow + 96 例 RAS/块复制/分类/ldm-stm/call-ret 专项（1713 检查点、321 故障槽）三态全绿。三份 trace 模拟器 md5：改前与还原同为 `8797fbe8…`（还原后逐字节复现改前）、改后 `4f116452…`。
- **负结论**：`pushEntry.data` 按源拆分（0 拍）只压尾段、单独不足（切点后尾段仅 8.637 ns）；`wbSecondCycle` 仍不需要。**未决**：窄 load 旧值合并锥（11.131 ns）与 `wb↔ras` 上百行的跨度要分开处置（前者改采样点或 +1 拍，后者是 floorplan/放置）。

**MEM 块传送辅助读口（`auxIdx` 去对齐比较器，2026-12-13）**：046 后 100 MHz（032/044 flow）的 `cur_blkAddr→dData` 族（AltSpread candidate 40 条；canonical 放置换成 `blkIdx→dData` 24 条）不是地址/移位锥，而是**块传送请求的辅助读口地址**：BLK 把 `auxGrp/auxIdx` 写在 `when(!aligned)` 的 `otherwise` 里，Chisel 末尾连接把 `aligned`（`blkAddr + (blkIdx << memSize)` 的 48 位 AND-reduce）并进 `auxIdx` 的优先级选择器；读地址 → RF/RAS 63:1 读出 → `auxVal` → `memReq.wdata` → 核心 lane-swap/shift → `dData` 的锥因此从**地址加法器**起。canonical 放置的 worst（`blkIdx→dData` 10.385 ns / 21 级，logic 1.856 / route 8.529）三段：MEM 前段（地址加法器 + 读地址选择）**4.040**、RF/RAS 63:1 读出 **3.552**、`auxVal→dData` 尾段 **2.570**。

- **改动**：① BLK 请求的 `when(store){auxGrp,auxIdx}` 移出 `!aligned` 分支（读地址不再依赖对齐比较器；MALIGN 拍读出的值不使用）；② 请求的 `wdata` 对非 store 置 0（`WuqingCore` 在 `we` 低时取 `getBits`，写数不进请求）。读地址取值、请求 fire 拍、`auxCaptured` 与 `stm` 的请求拍读均未变 ⇒ **0 拍**。
- **100 MHz**（032/044 flow；pre = zzx202 / post = server207，同载荷族）：pre **WNS −1.188 / TNS −1512.826 / failing 5284**（与 046 post 臂逐位相同 ⇒ 跨节点复现）、post **WNS −0.424 / TNS −185.507 / failing 1610**，LUT 100307→100280、FF 47680→47699。ΔWNS **+0.764**、failing **−69%**、TNS **−88%**。canonical −0.405 是 **M19 flow**（`synth=runtimeoptimized` / `route=Explore`）；同 flow 复测 postc（与 post 同载荷）⇒ **WNS +0.011 / TNS 0 / failing 0**（100 MHz 达标）、LUT 102650 / FF 48125（canonical 102697 / 48122）。
- **probe**：`b1 cur_blkAddr→dData` **11.240 ns / 19 级 → 7.337 ns / 6 级**、`b2 cur_blkAddr→pushEntry_data` **11.131 / 19 → 无路径**、`b4 blkIdx→dData` **11.216 / 19 → 9.798 / 18**（残段 = `stm` 元素读索引加法 + 63:1 读出，slack +0.085，已离开 top-100）；`a1 wbq→pushEntry` 11.054→8.634、`a2 mem/cur→pushEntry` 11.131→9.118。g1–g8 两臂见运行期证据。
- **族换源**：top-100 `cur_blkAddr→dData` **40→0**；新 worst 族 `mrptrReg→sourceMask` 47 条（−0.406）与 `mrptrReg→nbusy` 31（−0.394），再次 `id2ex_ctrl_opWidth→pushEntry_data` 10（−0.424，即 WNS）——都属 RAS 状态/EX 控制扇出，不在 MEM。
- **周期/功能**：同镜像 A/B（pre / post / `cp`+md5 还原三份独立重建，还原态模拟器 md5 与 pre 逐字节相同）**275/275 逐镜像零拍差**（exec `{0: 103262}`、gap `{0: 102987}`、合计 2804278 拍），S12–S18 **20/20** 且三态 asserted families 全等；275/275 签名 + 40/40 trace + 44 例 `cs.*`/`sc.*`/control-flow + 96 例 ldm/stm/块复制/分类/RAS（1713 检查点、321 故障槽）三态全绿。
- **注入**：源回退到 pre ⇒ 重导出的 `WuqingMemory.sv` md5 回到 `c37c46f6…`（pre 网表），pre 臂 `cur_blkAddr→dData` 40 条与 `b1` 11.240 ns 重现；`cp`+md5 还原回 post 网表 `3180a69a…`，与 P&R 载荷逐字节相同。
- **未选组（窄 load 旧值合并）**：`io.auxData` 在响应拍与 `loadValue` 合成 `pushEntry.data`；canonical 下 9.611 / 9.565 ns（slack +0.42/+0.30）**不违反**，032/044 flow 下的 11.054/11.131 属本件的同一条读口锥（改后 8.634/9.118）。把采样点提前一拍会与 WB 写同拍读到旧值（`rf` 辅助读口无 WB 旁路），需 +1 拍或接受语义窗口 ⇒ 顺延另立。

**scoreboard 写口按 bank 分层（2026-12-13）**：`nbusy`/`ntag` 原来是 5 条动态 `(grp, idx)` 写（置位 dst0/dst1/块区间、WB drain 清位、`cs.*` 条件为假的 EX 出口清位、重定向整清），每条在 4x64 位前共用一棵组/索引译码树。改成 **4 个独立 bank 寄存器组、每组一个写口**：`grp` 2→4 一位热码，目的索引在 **ID2 预译码**成 64 位一位热码（随 `d1Ctrl` 寄存；`lr` 预译码 `srcAIdx`），写口只做 `bank_en & idx_onehot`；`ntag` 的 32 位属主 tag 只写被选中 bank（不进组/索引译码）；三条清位与重定向整清同拆；块目的仍是按 bank 的区间比较。

- **实测**（032/044 flow，pre/post 同载荷对比，server207）：LUT **100280→94277（−6003）**、FF **47699→47878（+179：ID2 预译码 128 位 + 原先被常量/重复优化掉的 2 个 `nbusy` 与 64 个 `ntag` 端点）**、WNS **−0.424→−0.653**、TNS −185.5→−628.6、failing 1610→3725。
- **M19 flow**（canonical 的 flow）：postc 臂 WNS **−0.847** / TNS −1723.371 / failing 6861 / LUT 97400 / FF 48248（canonical 是 Gewu 搬迁前网表的 **+0.011 / 0**；同 flow 对比 ⇒ 本放置下 **−0.858**），worst `id2ex_ipPlus4→res_redirectTarget/D` 10.732 ns / 28 级。
- **限制族没变**：仍是 **RAS 状态 → EX 合法性 → MEM 例外 → 重定向整清** 的杀停锥（pre 由 `mrptrReg` 发射：`→nbusy` 72 条、`→sourceMask` 76 条；post 换由 `topReg` 发射：`→escapeIp` 82、`→nbusy` 33、`→res_redirectTarget` 20）——**写口译码从不在锥上**，WNS 差 0.229 ns 是布局对网表扰动的响应（`Process-07 §5c` candidate），本放置下未见时序收益。
- **probe**：`nbusy` D 端点 254→**256**、`ntag` CE 8128→**8192**；`p1 ras→nbusy` 10.484/21 级 → 10.658/22、`p3 id2ex→nbusy` 10.445/24 → 10.571/25、`p4 wb→nbusy` 9.981/16 → **9.819/11**、`p5 mem→nbusy` 9.566/18 → **9.398/18**、`p9 id2ex→ntag CE` 9.422/13 → 10.065/14、`g2 ras→ntag CE` 8.315/12 → 8.976/16；`ntag` 的 D 从 `ras`/`id`/`wb` 三组**始终无路径**（tag 数据只从 `seqReg` 写入）；top-100 里终点在 `nbusy/ntag` 的条数 **31→19**；g1–g8：6.761/8.976/6.111/6.886/**9.951**/无路径/9.915/9.380（pre 7.356/8.315/7.411/8.188/8.477/无路径/9.588/8.562）。
- **结论**：结构整改的收益是 **LUT −6%** 与「4 个 bank 各一写口、索引不进译码」，**0 拍**、S12–S18 不变；要动这条 WNS 需另立任务处理杀停锥本身（032 切段点②的残留）。

**RAS 写口按物理槽分层（2026-12-14）**：`WuqingRas.entries`（63×64）原来由 3 条动态 6 位索引写（PUSH/SPILL/SETTOP/FOLD 写 `topPtr`/`pushPtr`，软件 `raN` 写 `phys(wIdx)`）共用一棵 6→63 译码，译码网直接扇到 **4032 个 CE**（probe：`topPtr` 最大 `FLAT_PIN_COUNT` **34315**，CE 由 63 条译码网驱动，D 是 4032 条逐位 mux 网）。改成**每个物理槽一个独立写使能** `wrEn & wrOh(i)` + 一条共享 64 位写数据总线：`selTopOh` 是 `topPtr` 的一位热码寄存器（`topPtr` 的下一拍值在本拍已知，`pushPtr` 是它的循环左移 1 位），软写 `selWrOh` 由 WB 队列的**下一拍队首**（`WuqingWbQueue.popNext/countNext` → `WuqingWriteback.rasWEnNext/rasWIdxNext`）与 `topPtrNext` 预译码后寄存；FOLD 写数据取影子 `topReg ± (1<<48)`，不再 63:1 回读。

- **probe**（同组同 flow；pre = 040 合入后的网表）：`topPtr→entries CE` **7.723 ns / 4 级 → 无路径**，`selTopOh→entries CE` **3.857 / 1 级**、`selWrOh→entries CE` 3.667 / 1 级（pre 无此寄存器）；`ras→entries D` **8.564 / 2 → 5.373 / 3**、`wb→entries D` 9.629 / 2 → 9.230 / 2、`topReg→entries D`（FOLD 写数）**无路径 → 5.373 / 3**；entries D 网 **4032 → 64**、CE 网 63 不变；`topPtr` 最大 `FLAT_PIN_COUNT` **34315 → 129**。g1–g8：`g1` 6.761→7.194、`g2` 8.976→7.989（16→13 级）、`g3` 6.111→4.984、`g4` 6.886→7.925、`g5` 9.951→8.886（19→15 级）、`g6` 两臂无路径、`g7` 9.915→9.557、`g8` 9.380→8.570。
- **100 MHz**（032/044 flow，zzx202 12 线程；pre = 040 post 网表同 flow）：pre **WNS −0.653 / TNS −628.626 / failing 3725 / LUT 94277 / FF 47878** → post **WNS −0.586 / TNS −682.332 / failing 3495 / LUT 84063 / FF 47976** ⇒ **LUT −10214（−10.8%）、FF +98、WNS +0.067**。canonical 最新（M19 flow，master 047 合入后）WNS −1.120 / failing 6323 / LUT 102694 / FF 48126；post 网表换到 **M19 flow（runtimeoptimized / AltSpreadLogic_high / Explore，与 canonical 同 flow）复测：WNS −0.245 / TNS −18.199 / failing 312 / LUT 87729 / FF 48314** ⇒ **同 flow 比 canonical +0.875、failing −95%、LUT −15k**（100 MHz 仍差 0.245 ns，属 candidate）。
- **族换源**：pre top-100 起点 95 条 `ras`（终点 Gewu/MEM/scoreboard，worst `topReg→nbusy_3_11/D` 10.658 ns / 22 级）；post top-100 起点 **`mdu` 97 条 → `ntag_*` CE**（worst `fpDone→ntag_2_17[23] CE` 10.574 ns / 23 级）；postc（M19 flow）top-100 起点 96 条 **`id2ex_ipPlus4 → nbusy`**（worst 9.960 ns / 26 级）⇒ **写口译码族在两种 flow 的 top-100 都消失**，限制族换源到 039/040/048 已记录的 scoreboard 写口/杀停锥。
- **功能/周期**：275/275 签名（golden = wuming RTL）+ 40/40 trace + RAS 专项 16 槽（三层 call/ret、软建 4 连弹、RACNT=0 写 ra62、两连 spill、FOLD@1+62 push+spill、D4b fill+62 push+spill、RASOF/RASUF、软写 ra63/62/0）在 post / 源回退 / `cp`+md5 还原三态全绿；同镜像 A/B 三态 **275/275 逐镜像零拍差**（exec `{0: 103262}`、gap `{0: 102987}`、合计 2804278，与 040 相同），S12–S18 20/20 且三份 `calib` 逐字节相同。注入：源回退 ⇒ `WuqingRas.sv` 回到 pre md5 `7980c573…`、载荷回 `958fc596834c`、「一位热码寄存器存在」断言红；`cp`+md5 还原 ⇒ 网表回到 `bb3e6cc7…`、载荷 `6cfe9cb278f0`、断言回绿。

**寄存器堆写口按 bank 拆分（2026-12-14）**：`WuqingRegFile.mem`（4 bank × 64 × 64 位，bank2 = RA 不可达）原由一条动态 `when(wEn && wGrp =/= 2) mem(wGrp)(wIdx) := wData` 写：2 位 `grp` + 6 位 `idx` 直接译码到 3×64 个槽的 CE（5 级 LUT，`entries_*_idx` 最大 `FLAT_PIN_COUNT` 109）。改成 **三个独立数组** `rdMem/rbMem/rfMem` + 写口 `wBankOh(4)`（`grp` 2→4 一位热码）/`wIdxOh(64)`（槽一位热码）/共享 `wData`；每 bank 的 CE 只做 `bankOh & idxOh`（1 级 LUT）。一位热码在 **WB 入口**（`WuqingWbQueue.popNext/countNext`，即下一拍队首）预译码后寄存一拍（`rfBankOhReg/rfIdxOhReg`，68 FF），预译码谓词与 `rfWe` 同口径（`ra`、`rd0`/`rb0` 丢弃，`rf0` 接受）；`WuqingCore`/`WuqingBench`/`WuqingIdHarness` 接线同步，bench/IdHarness 预置写口保留组合译码（`wbBankOh` 与 `wbEn` 同谓词 `wrEn && wrGrp=/=RA`）。**0 拍**。

- **probe**（032/044 flow，pre = 048 post 网表）：`entries idx → 槽 CE` 8.378 ns / 5 级 / 源网 fanout 109 → `rfIdxOhReg → 槽 CE` **8.629 / 1 级** / fanout 2、`rfBankOhReg → 槽 CE` 9.535 / 1 级（route 主导：logic 0.31/0.30，route 8.32/9.23）；写数据 D 6.232/2 → 5.824/2；CE 引脚 12288、CE 网 192、D 网 192 两臂不变。结构判据：pre 的 6 位 idx 寄存器到 CE 有路径；post 的 `w1/w2` 目的端 12288 且均为 `NO_PATH`（非空集合），`rfIdxOhReg`/`rfBankOhReg` 到 CE 有路径。
- **100 MHz**（032/044 flow，zzx202 12 线程；pre 与 048 post 逐位相同）：pre **WNS −0.212 / TNS −0.983 / failing 7 / LUT 83854 / FF 47870** → post **−0.431 / −42.965 / 323 / 84873 / 47839**（ΔWNS −0.219、LUT +1019、FF −31）；postc（M19 flow）**−0.220 / −3.078 / 99 / 88050 / 48171**（canonical +0.054 / 0 / 88012 / 48104 ⇒ 同 flow **−0.274**、LUT +38、FF +67）。
- **族换源**：pre top-100 起点 `id2ex_ipPlus4 → escapeIp` 35 条（worst +0.019）、`→id2ex_srcA` 13 条（−0.212）；post 换成 **`topReg/mrptrReg → escapeIp/escapeIntrMask/trapNum`**（RAS 状态→例外锥，worst −0.431）；postc 的 M19 flow worst 是 **`wbq/entries_2_grp → dData` −0.220**，另有 `id2ex_ipPlus4→escape*`；写口译码族两 flow 都不在 top-100。
- **功能/周期/注入**：275/275 签名 + 40/40 trace + 21 检查点写回专项（rd/rb/rf 三 bank、`rf0` 掩码、`set.w`/`or.w` wyde lane、`rrrr` 双目的与 `rd0` 半丢弃、`ldm` 块写）在 post / 源回退 / `cp`+md5 还原三态全绿；同镜像 A/B **275/275 零拍差**（exec `{0:103262}`、gap `{0:102987}`），S12–S18 20/20；还原态模拟器与 post 逐字节相同（`bc50f5b9…`），注入态与 pre 相同（`121db2d7…`）。注入：源回退 ⇒ `rfIdxOhReg` 标记 0、载荷回 `6bc0975b29d4`；`cp`+md5 还原 ⇒ 载荷 `b18ae5f1100a`、标记回 1。

**MEM 例外杀停改 WB 提交 + wbq 按 tag 丢弃**：上一版切段后两 flow 的 100 MHz top-100 都落在杀停链：M19 flow `id2ex_ipPlus4 → nbusy` 96 条（9.960 ns / 26 级），032/044 flow `mdu/fpDone → ntag_* CE` 97 条（10.574 ns / 23 级）。逐段（base routed 报告，源 Q→D 另计）：

- `id2ex_ipPlus4 → nbusy`：**S1** `ipPlus4 → callFold/rasExc`（RAS 折叠比较）0.94 ns / 4 CARRY4；**S2** `rasExc/res_exc → entryCauseR`（MEM 例外原因优先级）1.62 ns；**S3** `entryCauseR → gewu/cfxPermDenied` 4.38 ns；**S4** `permDenied → mem.excpValid → flushYoung` 0.92 ns；**S5** `flushYoung → id2exKill → nbusy D`（重定向整清对 256 个忙位的选择网）1.63 ns。`escapeIp`/`res_redirectTarget` 已不在本 sample 的 top-200（前序切段已移出），残段是 **MEM 例外脉冲 → 同拍重定向整清**。
- `fpDone → ntag CE`：**T1** `fpDone → fpReady/entries tag mux` 1.16 ns；**T2** `tag` 减法比较 `pushKilled`（7 CARRY4）2.39 ns；**T3** `pushKilled → mdu.wbqPush.valid → wb.rf0Push/rf0InFlight` 1.00 ns；**T4** `rf0InFlight → ID sbBusy/outValid` 3.54 ns；**T5** `ID → ntag CE` 1.90 ns。

- **改动**：①MEM 例外只登记该指令的写回结果（`exc`/`redirectAtWb`/`curSeq`），删除 `WuqingMemory.flushYoung` 与 Core 的同拍杀停（`redirectPending`、`id2exKill` 的 MEM 项、`nbusy` 整清的 MEM 项、`ex.mcFlush`）；`id2exValid`/EX 接受只由 WB 提交重定向清。②`WuqingWriteback` 在 wbq 入队口按程序序 tag 丢弃：`wbq.push.valid = push.valid && !(redirectNow && isYounger(push.tag, commit.seq))`，重定向指令自身（含块传送的部分效果）保留。`WuqingMdu.pushKilled` 的比较不再挂在入队有效位（入队由 wbq 丢弃），只保留在 `fcsrWe`/`retired` 的副作用抑制上（`pushYoung`，队列接受被丢弃的 push，单元须自行压掉该结果的架构副作用）；`*Killed` 只做占位释放。③忙位释放在 WB drain（`ntag` 属主比较）与入队丢弃点，重定向 `nbusy` 整清留作兜底。`WuqingBench` 同步。**0 拍**。
- **实测（100 MHz，12 线程；pre = server207，post/postc = zzx202）**：032/044 flow（`synth=default`/`AltSpreadLogic_high`/`Default`）pre WNS **-0.704** / TNS -351.919 / failing **1814** / LUT **83967** / FF **47775** → post WNS **-0.212** / TNS -0.983 / failing **7** / LUT **83854** / FF **47870**（ΔWNS **+0.492**、failing **−99.6%**）；M19 flow（`runtimeoptimized`/`AltSpreadLogic_high`/`Explore`）postc WNS **+0.054** / TNS **0** / failing **0** / LUT **88012** / FF **48104**（canonical 最新 −0.245 / TNS −18.199 / failing 312 ⇒ 同 flow **+0.299**，100 MHz 达标）。probe：`k1 ipPlus4→nbusy` 10.210（−0.350）→ **6.977（+2.959）**、`k2 fpDone→ntag CE` 9.634（+0.071，pre 放置为 met）→ **9.771（+0.222）**、`k3 ras→nbusy` 10.396→6.860、`k6 mem→nbusy` 9.334→7.673。
- **族换源**：pre 违例 top-100 起始是 RAS 状态/杀停族——文档上一版基线（zzx202）`fpDone → ntag` **97**；本件 pre（server207）`racntReg → {escapeIntrMask 56, syncNum 12, escapeIp 10, nbusy 7, res_redirectTarget 5}` **96**。post 的违例 top-100 里 `fpDone → ntag`、`nbusy`、`ntag` 终点**全为 0**（`fpDone→ntag` 只剩 +0.222 的非违例路径），换源到 `id2ex_ipPlus4_reg[3] → id2ex_srcA_reg[5]_rep/D` 9.834 ns / 19 级（−0.212）；M19 postc 全设计 0 违例（pre 起始 `id2ex_ipPlus4 → nbusy` **96 → 0**），新 worst `fbus/tsi2tl/addr → buffer RAMA_D1`（+0.054）。
- **功能/周期**：275/275 签名（golden = wuming RTL）+ 40/40 逐字段 trace + 44 例 `cs.*`/`sc.*`/control-flow + 96 例 ldm/stm/块复制/分类/RAS（1713 检查点、321 故障槽）+ `trap`/`escape`/`cfx2rd`/`cfx2rc` 5 例在 post / 源回退 / `cp`+md5 还原三态全绿；同镜像 A/B **275/275 逐镜像零拍差**（exec `{0: 103262}`、gap `{0: 102987}`、末条退休拍合计 13061617），S12–S18 **20/20** 且三态 asserted families 全等，还原态模拟器与 post 逐字节相同。

## 7. 与 Minor 参数同源表（`ADR-0068` D7 落地）

> **读法**：`共享值` = 两侧都必须取的值（唯一约束）；`校验源` = 该值的现场来源。标「门控」的行由 §7.1 的脚本逐行比对；标「设计」的行无独立数据源，由本册 §5 定义、不机械校验（脚本显式 SKIP 并打印原因）。
> **对齐状态**：S2 已对齐（`DadaoMinorCPU` 把四个宽度参数显式设 1，现场以 `config.ini` 为准）；其余未对齐项见 §7.2。

| ID | 参数 | 共享值 | Minor（gem5）侧 | wuqing（RTL）侧 | 校验源 |
|---|---|---|---|---|---|
| S1 | 流水阶段数 | 7 | 内建 5 段：fetch1/fetch2/decode/execute/lsq+commit | `Stages` = 7 级 | 门控：`ADR-0069` D2 的阶段名单 |
| S2 | 发射/提交宽度 | 1 | `decodeInputWidth`/`executeInputWidth`/`executeIssueLimit`/`executeCommitLimit` = 1 | `issueWidth = 1` | 门控：`ADR-0069` D2 + Minor 类补丁 + 现场 `config.ini` |
| S3 | 分支预测器 | off | `predictBranches = False` | `bpEnable = false` | 门控：`ADR-0069` D2 + Minor 类补丁 |
| S4 | 早发访存（issue before head） | off | `executeAllowEarlyMemoryIssue = False` | `earlyMemIssue = false` | 门控：Minor 类补丁 |
| S5 | 重定向惩罚（拍） | 4 | 结构决定（`executeBranchDelay = 1` + 前端 4 级） | `redirectPenalty = 4` | 设计（§5.4） |
| S6 | 写回→ID 前推（拍） | 1 | `decodeToExecuteForwardDelay = 1` | `wbToIdBypass = 1` | 设计（§5.1） |
| S7 | EX/MEM→EX 前推 | off | 无（依赖不发布 + 早发关闭） | `memToExBypass = false` | 设计（§5.1） |
| S8 | SRAM 往返延迟（拍） | 4 | `SimpleMemory.latency` ← 表 `mem_latency` | `sramLatency = 4` | 门控：契约 `memory_system.sram_round_trip` + 周期模型 §5 |
| S9 | 互连三档延迟（拍） | 4 | `NoncoherentXBar` frontend/forward/response ← 表 `xbar_latency` | `xbarLatency = 4` | 门控：契约 `memory_system.xbar_latency` |
| S10 | 总线 beat 宽度（B） | 8 | `NoncoherentXBar.width` ← 表 `beat_bytes` | `beatBytes = 8` | 门控：契约 `memory_system.beat_bytes` |
| S11 | 取指缓冲（beat） | 8 | `fetch1LineWidth` = 64 B 行 = 8×8 B | `fetchBeats = 8` | 门控：契约 `memory_system.fetch_beats` + 周期模型 §1 R5 |
| S12 | 单次访存 `ld`（拍，标定上界） | 8 | 表值 **0**（C/D/E 交 LSQ + 内存系统） | `ldLatency = 8` | 门控（仅 wuqing）：契约 `ld.o` |
| S13 | 整数乘（64 位，双目的） | 9 | 非访存表值 9 | `mulLatency = 9` | 门控：契约 `mul.uo` |
| S14 | 整数除/取余（64 位） | 67 | 非访存表值 67 | `divLatency = 67` | 门控：契约 `div.uo` |
| S15 | FP 除/开方（ft/fo，拍） | 32/61 | 非访存表值 32/61 | `fpDivLatency = 32/61` | 门控：契约 `ftdiv` / `fodiv` |
| S16 | FP FMA（ft/fo） | 13 | 非访存表值 13 | `fmaLatency = 13` | 门控：契约 `ftfma` / `fofma` |
| S17 | `cfx2rd`/`cfx2rc`（拍） | 3 | 非访存表值 3 | `cfxLatency = 3` | 门控：契约 `cfx2rd` |
| S18 | 多元素块传送模型 | 1×N + 5×beats + 2 | 宏操作展开 N 次往返（表值 0） | `(per_element, per_beat, n_base)` = (1, 5, 2) | 门控：契约 `block_model` |

### 7.1 门控与一致性口径

- **门控行**：S1–S4、S8–S18。脚本逐行取 `共享值` 与本行 `校验源` 的**现场解析值**比对，双侧打印（期望 / 实际 / 退出码）。
- **同源链闭合**：Minor 侧的访存参数**不手抄**——`configs/dadao/se.py` 从 `sdd/data/wuming-cycles.yaml` 的 `memory_system` 块读 `mem_latency`/`xbar_latency`/`beat_bytes`（`sim/gem5/patches/configs/dadao/se.py.patch`），wuqing 侧取同块的值 ⇒ S8–S11 的两侧由同一份数据驱动，不存在第二份常量。
- **`load` 口径差**：Minor 的 C/D/E 表值必须为 **0**（`ADR-0068` D5①），wuqing 的 `ldLatency` 是流水线标定上界 ⇒ S12 只约束 wuqing 一侧；Minor 侧的「表值 0」由 `docs/gem5-minor-cycle-layering.md` 单独断言（脚本检查该册的 `minor` 行确为 0）。
- **不设阈值**：同源只保证「参数同值」，不承诺逐拍相等（`ADR-0068` D7）；比值报告不设阈值。

### 7.2 未对齐项（登记，不在本件修）

> **S2 已对齐**：`DadaoMinorCPU` 把 `decodeInputWidth`/`executeInputWidth`/`executeIssueLimit`/`executeCommitLimit` 显式设 1（`sim/gem5/patches/src/arch/dadao/DadaoCPU.py.patch`）；同源断言 = 该任务证据脚本比对补丁文本 + Minor 现场 `m5out/config.ini` 四值（回改上游默认 2 ⇒ FAIL）。取指宽度不动：`fetch1LineWidth` 计字节（S11），不是每拍指令数。
- **S5/S6/S7（旁路与分支惩罚）**：Minor 无独立参数可逐项对应（其前推/惩罚由 Minor 结构决定，`decodeToExecuteForwardDelay`/`executeBranchDelay` 亦为上游默认）⇒ 本册只作设计口径，**不设门控**；Minor 侧若要强制同口径，需在后续任务里显式设定并补断言。
- **S1（计数基准不同，非同值项）**：Minor 侧「5 段」= fetch1/fetch2/decode/execute/lsq+commit（功能段）；wuqing 侧「7 级」= F1/F2/IBuf/ID/EX/MEM/WB（级寄存器点）——两者**不是同一个计数**（§3.1 已注明「五级指功能段、7 指级寄存器点」），S1 只作结构对应、**不门控等价**。
- **S13–S17（Minor 侧是分层册 T1 口径）**：Minor 侧的「非访存表值」来自 `docs/gem5-minor-cycle-layering.md` 的**分层册 T1 口径**——`extraExecLatency` 唯一调用点是 `src/cpu/simple/timing.cc`，`src/cpu/minor/**` 无调用点；`ADR-0068` **D5②（非访存表值在 Minor 流水线的映射）未定** ⇒ S13–S17 的 Minor 侧值是「待 D5② 拍板的标定目标」，不构成逐拍等价断言。

## 8. Gewu 边界与 cfx 指令

- **归属**：cfx 寄存器堆 + 判权/帧/escape/power/hmon + `redirectReq` 在 **Gewu**；PC/取指/译码/执行/访存/写回/退休/四组寄存器/RAS/冒险/冲刷在 **wuqing**（`ADR-0053` D1–D7、`ADR-0069` D3）。
- **首期通路**：`cfx2rd` = EX 组合读 cfx（Gewu 端口）→ WB 写 `rd`；`cfx2rc` = EX 取 `rd` 值 → MEM 提交写 Gewu；`trap` 帧写与 `escape` 出口意图读同在 MEM。**M22 的 request/done 握手后置**（延迟按 S17 的 3 拍标定）。
- **不驱 PC/flush**：Gewu 只出请求，`redirect` 与 flush 由 wuqing 的 WB 发（`ADR-0053` D4）。
- **译码不搬**：cfx 指令类解码留在 wuqing 的 ID（`ADR-0053` D7）。

## 9. 未决项与后续任务

1. **S2 对齐（已完成）**：Minor 侧宽度参数设 1（`sim/gem5/patches/**`），同源断言见 §7.2。
2. **wuqing RTL 落地（已完成）**：`dadao-wuqing` generator（F1/F2/IBuf/ID/EX/MEM/WB + `wbq` + scoreboard + 多周期单元接入），按本册 §1.3 参数化。
3. **逐指令周期标定（已完成）**：275 镜像 × trace producer 实测 S12–S18；结果与 >2× 登记见 §6.3。**S13–S17 参数不回改**：实测与参数的差是写回队列的结构偏置（+2 / +1）与 `beats = N`（窄元素不打包），不是 wuming 值错 ⇒ 同源表与本册 §1.3 不变（T2 结论），无 S13–S17 连带。
4. **ID 第二拍（已完成）**：`idSecondCycle` 实现为 ID1（译码）/ID2（读口+前推+scoreboard）两级，默认在 Tiny 配置启用；100 MHz WNS −3.729、ID 原 `ibuf→srcA` 锥消失（切开后两段各 ~11.4 ns）；WB 第二拍（`wbSecondCycle`）仍是占位，待 WB 侧实测再定。
5. **多发射扩容**：`issueWidth > 1` 需扩 ID 读口组数、IBuf 出队宽度与本表 S2 同步（`ADR-0069` D2 的「参数化可扩」）。
