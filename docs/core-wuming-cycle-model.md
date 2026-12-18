# wuming 核的指令周期模型（`Kaiwu-Tiny` / chipyard）

> **定位**：本册记录 **wuming 核（chipyard 侧）每条（族）指令的执行周期**，是**实现口径**，不是 ISA 规范。
> **真源关系**：指令的**语义**以 `sdd/spec/SimRISC-0x` 为准；本册只回答「这条指令在 wuming 上**几拍**」。
> **口径**：周期 = 从该指令进入 `EXEC` 到写回完成（**执行/写回**拍数；直接取指的取指往返单列在 §5），访存类含 `MemUnit` 的 MCP 往返（典型值，上界由总线决定）。
> **状态**：**§3 的「周期」列已按去时序切段（2026-12-13）与窄档整数乘的 RTL 实测执行/写回拍数回填**；每一行的「来源」均为 `实测`（无 `推断`/`未测`/`待实测`/`设计值`）。去切段口径与相邻 EXEC 实测见 §5「去时序切段后的口径」。
> **数值来源（唯一权威口径）**：本册的周期数取自 **chipyard wuming RTL 仿真实测**（`exec`→`wb-apply`/单元 `done` 的执行/写回拍数，以及相邻 `EXEC` 的 `cycle=` 差）；去时序切段后按 §5 的实测重标。gem5/QEMU 的数字不得反填本册（三平台一致只作旁证）。**gem5 消费状态（2026-12-16 用户裁定）**：gem5 不再维护/消费 `wuming-cycle`（旧时序 CPU、周期表消费钩子与生成 C++ 表均已删除）；本册与其生成的 `sdd/data/wuming-cycles.yaml` 保留为 **RTL/契约/历史口径**，仅由 `sim/tools/gem5/gen_wuming_cycles.py` 重生成 YAML 与分层文档块。

## 1. 决策依据（用户 2026-11-10）

| 项 | 裁定 | 对本册的影响 |
|---|---|---|
| R1 | **C**：移位/位操作 2 拍、简单算术 1 拍 | 类 A 拆两档；去时序切段后即 1/2 拍（见 §5） |
| R2 | 乘法**窄档单拍**（整数 ALU + 整数乘 1 拍） | 类 B1/B2 执行/写回 1 拍（`mul.uo`/`mul.so` 双目的 2 拍，见 §5） |
| R3 | **radix-4**（33/17/9/5 拍） | 类 B3 按宽度分档；**本 RTL 为迭代移位减，实测 9/17/33/65**（§5） |
| R4 | 按 **hardfloat** 设计移植 | 类 B4/B5 的估计值来源 |
| R5 | 取指缓冲 **1 beat**（0 项直接取指） | 每指令一次 8 B beat 请求；取指往返见 §5 |
| R7 | `ldm`/`stm` 整段预检 + **逐元素可重入**；中途总线拒绝 ⇒ `CFXMEM` | 类 D 的异常路径不改周期表 |
| R8 | 寄存器堆 **2 读 2 写**（若不可行则保守） | 类 A 的双目指令可 1 拍 |
| R10 | `swym N` **1 + N 拍**（`N = immu18[11:0]`） | 见 SimRISC-12（去切段后回到 1 + N） |
| R12 | 扩展 + 较大改动 `WumingCore` | 本册即该核的周期模型 |

## 2. 分类（按执行特性，不按指令册）

| 类 | 含义 | 周期 |
|---|---|---|
| A | 纯寄存器运算（含 R1=C 的两档） | 算术/逻辑/比较 1；移位/轮转/位操作 2 |
| A2 | 条件分支 / `jump` | 1（目标取指在 `sFreq` 重新发起，另计） |
| A3 | RAS 硬件栈压/弹 | 1 |
| A4 | MemRAS（需访存） | 4–7 |
| B1 | 整数乘（含 64 位双目的） | 1（单目的；双目的 2，见 §5） |
| B2 | 窄位整数乘（8/16/32 位） | 1 |
| B3 | 除法/取余 | 9/17/33/65（8/16/32/64 位；见 §5） |
| B4 | FP 加减乘/转换/分类/最小最大/缩放等 | 比较/最小最大 1；分类 2；转换/取整/缩放 5；加减乘 7；FMA 11 |
| B5 | FP 除法/开方/取余 | `ft` 30 / `fo` 59；`rem` 29 / 55+d+1（见 §3） |
| C | 单次访存 `ld`/`st` 各宽度 | 6–7 |
| D | 多元素 `ldm`/`stm` | 1×N + 5×beats |
| D′ | 块复制（`rd2rd` 等） | 1+N（含 `ra2rd`/`rd2ra`） |
| E | 原子 `lr`/`sc` | `lr` 6；`sc` 命中 11、失败 1 |
| F | semihosting `trap` | 2 + 变长（等宿主应答，无上界） |
| G1/G2 | `trap` 到 cfx（`CFXTRAP`）/ 保留 cfx（ILLI） | 3–4 |
| G3 | `escape` | 2–3 |
| G4 | `cfx2rd`/`cfx2rc` | 1 |

## 3. 逐册 / 逐族（非 cfx，按 `sdd/spec/SimRISC-0x`）

| 册 | 指令族 | 类 | 周期 | 来源 |
|---|---|---|---|---|
| 00 §2.1 | `rd0` 读 0 / 写丢弃；`rrrr` 双目的 | A | 1（单写）；2（`rrrr` 双写） | 实测 |
| 00 §2.2 | `rb0` = 当前 IP（只读） | A | 1 | 实测 |
| 00 §2.4 | RAS C1–C3b（硬件栈） | A3 | 1 | 实测 |
| 00 §2.4 | RAS D1–D4b（MemRAS，需访存） | A4 | 4–7 | 实测（`call` 溢出 / `ret` 下溢总拍 15，见 §5） |
| 01 | `ld.sb/ub/sw/uw/st/ut/o/t` | C | 6 | 实测 |
| 01 | `st.b/w/t/o` | C | 7 | 实测 |
| 01 | `ldm.*` | D | 模型本体 `ldm.ub` N=8: 13；`ldm.o` N=8: 48 | 实测 |
| 01 | `stm.*` | D | 1×N + 5×beats（N=1 ⇒ 6，N=3 ⇒ 18，N=8 ⇒ 48，见 §5） | 实测 |
| 02 | `rd2rd/rb2rb/rb2rd/rd2rb/rf2rd/rd2rf` | D′ | 1+N（N=8 ⇒ 9；N=31 ⇒ 32；N=63 ⇒ 64） | 实测 |
| 02 | `ra2rd` / `rd2ra` | D′ | 1+N（N=63 ⇒ 64） | 实测 |
| 02 | `cs.n/z/p`、`cs.eq/ne` | A | 2 | 实测 |
| 03 | `set.zw/ow`、`or.w`、`andn.w`、`set.w` | A | 1 | 实测 |
| 04 | 逻辑/算术/比较（`orrr`/`orri`） | A | 1 | 实测 |
| 04 | 移位/轮转/`rev.o`（`orrr`/`orri`） | A | 2 | 实测 |
| 04 | 扩展 `ext.uo`/`ext.so` | A | 2 | 实测 |
| 04 | `add.o`/`sub.o`（`bbd`/`dbb`） | A | 1 | 实测 |
| 04 | `add.uo/so`、`sub.uo/so`（`rrrr` 128 位双写） | A | 2（执行 1 + 第二写半 1） | 实测 |
| 04 | `mul.uo/so` | B1 | 1（单目的；双目的 2） | 实测 |
| 04 | `div.uo/so`、`rem.uo/so`（64 位） | B3 | 65 | 实测 |
| 05 | `add.si`（rd/rb）、`aip.si`、`cmp.ui/si` | A | 1 | 实测 |
| 06 | `br.eq/ne`、`br.n/nn/z/nz/p/np` | A2 | 1 | 实测 |
| 06 | `jump`（`iiii`/`rrii`） | A2 | 1（执行；目标取指 4–5 拍另计） | 实测 |
| 06 | `call`（`iiii`/`rrii`） | A3/A4 | RegRAS 1 / MemRAS 7 | 实测 |
| 06 | `ret rdHA, imms18` | A3/A4 | RegRAS 1 / MemRAS 7 | 实测 |
| 07 | FP 转换（`ft2fo`/`it2fo`/`fo2ft`/…） | B4 | 5 | 实测 |
| 07 | `rf2rf`（块复制） | D′ | 1+N（N=1 ⇒ 2；N=2 ⇒ 3；N=3 ⇒ 4） | 实测 |
| 07 | `foadd`/`ftadd`、`fosub`/`ftsub`、`fomul`/`ftmul` | B4 | 7 | 实测 |
| 07 | `fofma`/`ftfma` | B4 | 11 | 实测 |
| 07 | `foqcmp`/`ftqcmp`、`fomin`/`ftmin`、`fomax`/`ftmax`、`foscmp`/`ftscmp` | B4 | 1 | 实测 |
| 07 | `fosclb`/`ftsclb`、`fornd`/`ftrnd` | B4 | 5 | 实测 |
| 07 | `fosgnj`/`ftsgnj`、`fosgnn`/`ftsgnn` | B4 | 1 | 实测 |
| 07 | `ftdiv`/`fodiv`、`ftroot`/`foroot` | B5 | ft 30 / fo 59（定长路径；NaN/±∞/0 等特殊操作数 1 拍完成 ⇒ 4 拍，见 §5） | 实测 |
| 07 | `ftrem`/`forem` | B5 | `ftrem` 29；`forem` 55+d+1（d=1/10/100/1000 ⇒ 57/66/156/1056） | 实测 |
| 07 | `ftcls`/`focls` | B4 | 1+元素数（1 元素 2 拍、3 元素 4 拍） | 实测 |
| 07 | `ftsgn*`、`set.w rf` | B4 | 1 | 实测 |
| 07 | `cs.* rf` | B4 | 2 | 实测 |
| 08 | tetra 算术/乘除全套（`add.ut`…`rem.st`） | A/B2/B3 | 1 / 1 / 17 | 实测 |
| 08 | tetra 移位/轮转/位操作族（`shl.t`/`shr.ut`/`shr.st`/`rol.t`/`rev.t`） | A | 2 | 实测 |
| 09 | wyde 算术/乘除全套（`add.uw`…`rem.sw`） | A/B2/B3 | 1 / 1 / 33 | 实测 |
| 09 | wyde 移位/轮转/位操作族（`shl.w`/`shr.uw`/`shr.sw`/`rol.w`/`rev.w`） | A | 2 | 实测 |
| 10 | byte 算术/乘除全套（`add.ub`…`rem.sb`） | A/B2/B3 | 1 / 1 / 9 | 实测 |
| 10 | byte 移位/轮转/位操作族（`shl.b`/`shr.ub`/`shr.sb`/`rol.b`/`rev.b`） | A | 2 | 实测 |
| 11 | `trap`（semihosting，`immu18[17:8]==0x3FF`） | F | 2 + 变长 | 实测（本 harness 一次 `SYS_WRITEC` 11 拍，见 §5） |
| 11 | `trap cfx3`（其它 `immu18`） | G2 | 3–4 | 实测（exec 成本 3，目标取指另计） |
| 11 | `trap` 到保留/未实现 cfx ⇒ ILLI 进 hmon | G1 | 3–4 | 实测（exec 成本 3） |
| 11 | `escape cfx3`（旧编码形 `[cause_ip, 0\|4]` 实测） | G3 | 2–3 | 实测（重定向取指另计，见 §5） |
| 11 | `cfx2rd`/`cfx2rc` | G4 | 1 | 实测 |
| 11 | `fence`（`hb≠0` ⇒ ILLI） | A | 1 | 实测 |
| 12 | `lr.*`（含 `.an`/`.ar`） | E | 6 | 实测 |
| 12 | `sc.*`（含 `.nr`/`.ar`） | E | 命中 11（重读 5 + 写 5 + 1 拍提交）；未命中 1 | 实测 |
| 12 | `swym immu18` | A | 1+N（`N=immu18[11:0]`） | 实测 |
| 12 | `ctlz`/`cttz`/`ctpop` | A | 2 | 实测 |
| 12 | `clmul.o` | A | 3 | 实测（双目的：`013` 端口 +1） |

> 伪指令（`set.rd/set.rb/set.ft/set.fo`）由汇编器展开，**不是硬件指令**，无周期。

## 4. 快路径 CPI（估计）

按典型混合比（`m12-006` §3.9）：**≈2.2**（历史估计，假设 8-beat 预取与 `ld`/`st` 8 拍；早期阶段的值，只作设计参考）。

- 若去掉预取：≈4.0（这是当初选预取的依据）；的 0 项直接取指按 §5 的实测往返计。
- 若不拆双 TL 端口：取指与访存互相阻塞，实测会更差

> 该值**只作设计参考**，不承诺；实际以 `cycle=` 诊断与 `m12-testcases-00x` 跑批为准。

## 5. 实测（去时序切段，2026-12-13）

**方法**（本册唯一口径，代表值沿用 `tdd/inst` 载体）：

- **载体**：`tdd/inst/**/*.S` 的 **272 个镜像**（一个 opcode id 一个镜像），`llvm-mc` + `ld.lld`（`tdd/ee-tiny/tests_inst_tiny.lds`）汇编，`+loadmem=` 装进 chipyard `simulator-chipyard.harness-WumingTinyConfig` 全核准；的代表值由 `llvm-objdump -d` 定位被测指令地址后，从同一 `+verbose` trace 取该地址的相邻 `exec` 差（`analyze.py`）。
- **采样**：`+verbose` 打开 `WumingCore: exec ip=… inst=… cycle=…` 观测点，取**相邻两条 `exec` 的 `cycle=` 差**；用反汇编把地址映射到被测指令，只取「下一条 = 本指令 +4」的样本（控制转移与被截断的块另列）。相邻差含下一条的取指往返与执行，不能直接当本指令的执行拍数。
- **操作数**：每个 `.S` 自带 semantic / boundary / overlap 等 5–13 个**不同操作数**用例，同族由多个镜像共同给样本；的块探针每类 16 条同指令、取块内相邻 `exec` 差值的最小值（stall 只会让差值变大）。
- **取值**：执行/写回拍数取 `exec`→`wb-apply`（或单元 `done` 写回）的差；相邻 EXEC 差按族取主峰/最小值，并单列取指往返。控制转移的目标取指一律在 `sFreq` 重新发起。
- **取指不计入** §3 的执行/写回拍数（§0 口径）。直接取指没有队列命中，每条指令各自发一次 8 B beat 请求：`fetchresp latency` 实测 Tiny 2–3 拍、Vast 4–6 拍；相邻 EXEC 差里另含取指发射/管理器气泡。

### 去时序切段后的口径（2026-12-13）

 把的纯时序切段回退，只保留功能/端口/多周期单元必需的增量：

- **已回退**：写回级寄存（`sWb` 与 `wb*` 级）、译码/操作数读切段（`sDec`）、异常入口 +1 拍（`entryPulse` 寄存提交）、控制转移队列头 beat 重排（随直接取指删除）、整数乘 5 级流水（窄档改回组合单拍，`mul.uo`/`mul.so` 双目的仍走 `sDual` +1）。写回 mux 在执行拍直接驱动寄存器堆写口；`sFwait` 在取指响应拍完成译码与操作数读，`sExec` 执行并写回。
- **保留**：`005` 迭代除法 `W+1`；`007/008/010/012` FP 流水/转换；`013` bank 专用端口（`rrrr` 双写 +1、`cs.*` +1）；`018` fpSlow rounder `split=2`（+2）。这些是多周期单元/端口面的功能必需形态，不是纯时序切段。

⇒ §3 的「周期」列是**执行/写回拍数**（从进入 `EXEC` 到写回完成，不含取指）。直接取指（0 项）没有预取摊销，每条指令各自发一次 8 B beat 请求；相邻 `EXEC` 差 = 本指令执行/写回 + 下一条的取指往返 + 下一条执行，故 §5 单列实测差，不与 §3 混用。

| 族 / 指令 | 执行/写回拍数 | 相邻 EXEC 实测（Tiny / Vast） | 备注 |
|---|---|---|---|
| 算术 `add.si`/`add.o`/`add.uo`/`sub.*`/`aip.si` | **1**（`add.uo` 双写 **2**） | Tiny 5–6 / Vast 6 | 执行与写回同拍；双写第二半在 `sDual` |
| 逻辑/比较/`set.*`/`cs.*`/`or.w`/`andn.w`/`fence` | **1**（`cs.*` **2**；`fence` **1**） | Tiny 5–6 / Vast 6 | `cs.*` 第三源走 `sCs` 一拍；`fence` 不写回 |
| 移位/轮转/位操作/扩展 `shl`/`shr`/`rol`/`rev`/`ctlz`/`ctpop`/`cttz`/`clmul`/`ext` | **2**（`clmul` 双写 **3**） | Tiny 6–7 / Vast 7–8 | R1=C；`clmul` 双目的 +1 |
| 乘法 `mul.*`（B1/B2） | **1（单目的）/ 2（`mul.uo`/`mul.so` 双目的）** | Tiny 5–6（`mul.uw`）/ 6（`mul.uo`）；Vast hmon 5 / 6 | 组合乘法与 ALU 同在 `EXEC` 写回；双目的低半在 `sDual` |
| 除法/取余 `div.*`/`rem.*`（B3） | **9/17/33/65**（8/16/32/64 位） | Tiny 69（64 位）/ Vast 同 RTL | 迭代移位减；`W+1` |
| 单次访存 `ld.*` | **6** | Tiny 11 / Vast 同 RTL | `MemUnit` MCP；宽度无关 |
| 单次访存 `st.*` | **7** | Tiny 12 / Vast 同 RTL | 含写完成 1 拍 |
| 多元素 `ldm.*` | **1×N + 5×beats**（N=1 ⇒ 6，N=3 ⇒ 18，N=8 ⇒ 48） | Tiny N=1 11 / Vast 同 RTL | 每 beat 5 拍 |
| 多元素 `stm.*` | 同 `ldm` 模型 | Tiny N=1 12 / Vast 同 RTL | 写完成与 `ldm` 同值 |
| 块复制 `rd2rd/rb2rb/rb2rd/rd2rb/rf2rd/rd2rf/rf2rf` | **1+N** | Tiny 6–7（N=3）/ Vast 同 RTL | 每拍一个元素 |
| 分支 `br.*`（不跳） | **1** | Tiny 5 / Vast 6 | — |
| `jump` | **1** | Tiny 5 / Vast 6 | 目标在 `sFreq` 重新取指，另计 |
| `call` | **RegRAS 1 / MemRAS 4–7** | Tiny 5 / Vast 6 | MemRAS 走 `MemUnit` |
| `ret` | **RegRAS 1 / MemRAS 4–7** | Tiny 5 / Vast 6 | 返回目标重新取指，另计 |
| FP 转换 / 加减乘 / FMA / 比较 / min-max / 分类 / 符号 / 缩放 / 取整 | **5 / 7 / 11 / 1 / 1 / 2 / 1 / 5 / 5** | Tiny `ftadd` 11、`ftfma` 15 / Vast 同 RTL | 各自内部流水 |
| `ftcls`/`focls` | **1+元素数**（1 元素 2、3 元素 4） | — | — |
| FP 除/开方 `ftdiv`/`ftroot` | **30**（定长）/ **4**（特殊操作数早退） | Tiny 35 / Vast 同 RTL | `018` rounder `split=2` 保留 |
| FP 除/开方 `fodiv`/`foroot` | **59**（定长）/ **4**（特殊操作数早退） | — | 特殊操作数同 `ft` 侧 |
| FP 取余 `ftrem` | **29** | — | 本口径 |
| FP 取余 `forem` | **`55+d+1`**（d=1 ⇒ 57） | — | 公式 = `018` 后 +2 |
| 原子 `lr.*` | **6** | — | 地址来自 `rbHD` |
| 原子 `sc.*` | **命中 11 / 未命中 1** | — | 命中 = 重读 5 + 写 5 + 提交 1 |
| `trap`（semihosting） | **2 + 变长** | 本 harness 一次 `SYS_WRITEC` 11 拍 | 宿主往返，不是硬件定值 |
| `trap` 到 cfx（`CFXTRAP`/ILLI 进 hmon） | **3（exec）** | — | 目标取指另计 |
| `escape` | **2–3（exec）** | — | 重定向取指另计 |
| `cfx2rd`/`cfx2rc` | **1** | — | — |
| `swym N` | **1+N** | — | 执行期不取中断 |

> Tiny 的相邻 EXEC 含一次 SRAM 需求取指（`fetchresp latency` 实测 2–3 拍）与取指发射/管理器气泡；Vast 的 hmon 窗口含 I-cache/翻译路径（`fetchresp latency` 实测 4–6 拍），故同一执行/写回拍数在两平台的相邻 EXEC 差不同。`add.si` 的 Tiny 5–6 与 Vast 6 是直接取指（0 项）的**实测**结果；006 的 2/3 设计值假定取指 1/2 拍，与实测不符（010 记录 Tiny 同步 SRAM 往返 2 拍；本轮 latency 见上）。

**`swym` 的时延（2026-11-27）**：`swym N` 总时延 = 1 + N 拍（`N = immu18[11:0]`，12 位；`immu18[17:12]` 为 SBZ，非 0 ⇒ ILLI）。RTL trace 实测（`swym`→`swym-done` 的 `cycle=` 差 + 1）：N = 0 / 1 / 4095 ⇒ **1 / 2 / 4096 拍**。`swym` 执行期间不取中断，pending 中断在该指令完成后的下一个指令边界才投递（[SimRISC-12 §2]）。

**块传送（D）实测表**（`ldm.o`/`ldm.ub`/`stm.o`，元素数 N 取自 trace 的 `memop count=`）：

- `ldm.ub`：N=1 ⇒ 6，N=2 ⇒ 7，N=3 ⇒ 8，N=8 ⇒ 13，N=16 ⇒ 26（由 `1×N + 5×beats` 回代）；
- `ldm.o`：N=1 ⇒ 6，N=3 ⇒ 18，N=8 ⇒ 48（N=3 实测；N=8 由模型回代）；
- `stm.o`：N=1 ⇒ 6，N=3 ⇒ 18，N=8 ⇒ 48（N=3 实测；`n_base` 与 `ldm` 同为 0）。

⇒ 系数 `per_element = 1`、`per_beat = 5`（每 8 B 总线 beat 5 拍；其中 SRAM 往返 ≈4 拍，余 1 拍为通道），每指令固定偏置 `n_base = 0`（写回/译码两刀已回退）。`ldm.ub` 的 N=8 本体 13；`ldm.o` 的 N=8 本体 48。§3 的 D 行写**模型本体**，§5 的 ⇒ 样本写**终值**，生成器从两者解出 `n_base`。

**beats 含起始相位**（用户 2026-11-19 裁定）：每组的总线 beat 从**该组起址**起算，`beats = ⌈(addr % 8 + N·w) / 8⌉`（w = 元素宽度，`addr % 8` = 起址相位）。上面 N=… 实测点都在 **8 B 相位**（`addr % 8 == 0`）上取得：`ldm.ub` N=8 ⇒ 13 **是 8 B 相位值**；同一 N=8、起址相位 2 ⇒ **18**（`ldm.ub` 模型回代）。因此「元素不跨 8 B 拍」只保证元素本身不跨界，不保证整组落在一个拍内：非 8 B 对齐起址的组在跨拍时**多一个 beat（+5 拍）**，N 小到仍是 1 beat 时不变（如 `ldm.ub` N=1 各相位均 6）。`n_base` 与相位无关。

**直接取指的目标代价**：0 项直接取指没有队列/beat 命中，`jump`/`call`/`ret`/`trap`/`escape` 的目标一律在 `sFreq` 重新发一次 8 B beat 请求；目标取指按 Tiny 3–4 / Vast 4–5 拍另计，不并入 §3 的执行/写回拍数。

**已知偏差与口径**

- **C 类单次访存**：`ld` 执行/写回 **6**、`st` **7**（宽度无关）。相邻 EXEC 实测 Tiny `ld` 11 / `st` 12（含下一条取指与 `MemUnit` MCP）；旧的「`.o` 7–16 / 10–21、其余外推」作废。
- **`ld.o rf` 归 C 类**：`rf` 寄存器组只是目的寄存器不同，访存代价与其它 `ld.*` 相同（执行/写回 6 拍），因此由 01 册 C 行覆盖，不再单列 B4 行（否则会在 gem5 里既走 B4 静态拍数、又走访存模型，重复计拍）。
- **`st`/`stm` 的写完成拍**：`st` 的执行/写回 7 = `ld` 的 6 + 写完成 1（`st` 不写寄存器）；`stm` 与 `ldm` 的固定偏置均为 0。
- **B1/B2 与 B3**：`mul.*` 按窄档为**组合单拍**（`WumingMul` 在 `EXEC` 写回，`mul.uo`/`mul.so` 双目的 2 拍），执行/写回 1（B2）/ 1–2（B1）；`div`/`rem` 仍是**迭代移位减**（`WumingDiv`），执行/写回 9/17/33/65（B3，R3「radix-4 33/17/9/5」未实现）。本册按实测记录。
- **`clmul.o` 归 A（3 拍）**：`clmul` 不在整数乘单元上（仍在 `sSlow`），起点 2，`013` 双目的 +1 后 3；§3 12 册行给出 3，§3 04 册的 B1 行只覆盖 `mul.*`。
- **08/09/10 拆行（用户 2026-11-19 裁定 a）**：§3 按族拆成「算术/乘除 1/1/9|17|33」+「移位/轮转/位操作 2」两行，逐册点名 21 条 id，一条不丢；A 档拍数由 §2 A 行现场解析（生成器不再写死 1/2）。
- **FP 除/开方 +2 与特殊操作数早退**：`007` 的 28/57 是「`fpslow start` → `fpslow-done`」；`018` rounder `split=2` 再 +2 ⇒ 30/59。特殊操作数（`NaN`/`±∞`/`0`）早退 2 → 4（同样付 rounder 两级）。
- **MemRAS `call` 26 → 15**：`009` 的 26 是预取失效期的上界；直接取指后 MemRAS 溢出路径 15（含一次需求取指），执行/写回本体 4–7。
- **semihosting `trap`**是宿主应答往返（harness 侧），随宿主变化；§2 F 仍写「2 + 变长」，不把它当硬件定值。
- **9 个 `_rf` 镜像的 `llvm-objdump` 断言崩溃**（`DADAOInstPrinter::getRegisterName`：`rf` 寄存器组寄存器号越界），本轮用**固定布局探针**（`.dd.t32` + 已知编码字）补测 `ftcls`/`focls`/`rf2rf`；同族的 `ldm`/`stm` 由其它寄存器组镜像覆盖。该反汇编缺陷另记 issue，不在本册修。
- 所有数字为**仿真拍数**，不含时序收敛验证。

**回填规则**：每次全量复测后把该族实测写进 §3 与本节，注明**镜像数、样本数、取值口径**；与旧值不同的行必须在这里逐条写明原因。

**控制转移（直接取指后）**：`jump`/`call`/`ret`/`br`/`escape` 的执行与提交在同拍；目标 IP 在 `sFreq` 重新发起一次需求取指，没有队列头 beat/`headBeatLat`。`escape` 的 legality/target 在 `sFwait` 与 decode 同拍求值并在 `sExec` 使用；cfx 异常入口不需要寄存的队头 beat。

## 6. 维护

- **谁改**：实现该类指令的任务回填自己的族；**全量复测任务**在早期阶段收口点统一回填并注明测量批次；主会话收尾时复核。
- **怎么改**：只改「周期」「来源」与 §5 的实测/差异；**不得**在本册改写指令语义（语义归 `sdd/spec/`）。
- **冲突处理**：若实测与旧值差 >2×，必须在 §5「已知偏差与口径」与本任务书登记原因（口径/总线/状态机/时序），不得静默改数字。
- **生成器**：**本册是生成器输入**——`sim/tools/gem5/gen_wuming_cycles.py` 现场解析本册（§2 类表 + §3 逐族 + §5 的 `SRAM 往返 ≈N 拍` 与块传送样本）生成 `sdd/data/wuming-cycles.yaml` 与 `docs/gem5-minor-cycle-layering.md` 的生成块（不再生成 C++ 表）；`--check` 逐字校验，改本册必须同步重跑生成器。

## 7. 核型号分层（历史口径）

本册的 263 id 拍数是 **wuming 核（RTL）** 口径。gem5 不再消费本表（2026-12-16 用户裁定）；`docs/gem5-minor-cycle-layering.md` 保留为 RTL/契约侧的历史分层口径（原 Minor 访存类 C/D/E 清零分层），wuqing 自有 RTL 周期模型见 `docs/core-wuqing-cycle-model.md`（独立成册，不借用本册表值）。分层不新增/改动本册任何拍数。
