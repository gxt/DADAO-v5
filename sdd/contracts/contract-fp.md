# DADAO SimRISC 0.5.7 — 浮点（FP）语义合约（scope: fp）

> **版本：0.5.7** [SimRISC-00 §浮点寄存器][SimRISC-07 §版本]

本合约归一化 `scope: fp` **65 条**指令的语义（IEEE754 浮点运算、FCSR 环境、合法性），供后续 golden oracle / LLVM / QEMU / testcases 消费。§18 的取整（`ftrnd`/`fornd`）在实现落地后已由 `excluded` 转入 `fp`，§19 的最小/最大值（`ftmin`/`ftmax`/`fomin`/`fomax`）同样在实现落地后转入 `fp`，§20 的融合乘加（`ftfma`/`fofma`）亦在实现落地后转入 `fp`，均计入 65 条。[SimRISC-07 §取整（roundToIntegral）][SimRISC-07 §最小最大值][SimRISC-07 §融合乘加（fusedMultiplyAdd）]

- **编码唯一真源**为 `sdd/data/opcodes.yaml`（本合约不复制编码）。
- **机器可读投影**为 `sdd/data/fp_semantics.yaml`（65 条 `id→family→spec_cite→semantics_ref→legality_refs`）。
- **合法性规则**见 `sdd/data/legality_rules.yaml`。
- 本合约**不含任何期望值**；oracle 方案见 `docs/fp-oracle-design.md`。
- 所有语义断言均标注 sdd/spec/ 依据（Spec-first，不从 LLVM/QEMU 反推）。

> **族锚点约定**：每族以 `<a id="<族名>">` 声明锚点，供 `sdd/data/fp_semantics.yaml` 的 `semantics_ref` 机械解析。

---

## §1 全局环境（FCSR 与寄存器模型）<a id="fp-env"></a>

- rf 寄存器字长 64 位；存放单精（ft，32 位）时只使用低 32 位。**写入宽度**：`ld.t`/`ldm.t` 只写低 32 位、高 32 位保持原值（不符号扩展、不零填）；凡以 ft 寄存器为目的的指令同理；**不适用（整 64 位逐位复制）**：跨组复制 `rd2rf`/`rf2rd`、rf 组块复制 `rf2rf`、浮点条件赋值的 rf 形式。[SimRISC-01 §4. 存取RF寄存器][SimRISC-00 §浮点寄存器][SimRISC-02 §寄存器组之间块赋值]
- `rf0` 为 FCSR，同时是 ft/fo 格式的 qNaN：**可作浮点运算的源**、**不可作浮点运算的目的**（作目的 → ILLI）。[SimRISC-00 §浮点寄存器]
- FCSR 位布局：`[63:51]` 只读 qNaN(fo)、`[50:34]` SBZ、`[33:32]` 舍入模式、`[31:22]` 只读 qNaN(ft)、`[21:5]` SBZ、`[4:0]` 异常状态。[SimRISC-00 §浮点状态寄存器]
- 写 `rf0` 只更新 `[33:32]` 与 `[4:0]`；其余位（只读 qNaN 位、SBZ）写无效、保持原值。[SimRISC-00 §浮点状态寄存器]
- 舍入模式 `rf0[33:32]`：`00` RNE（就近取偶）、`01` RTZ（向零）、`10` RDN（向下）、`11` RUP（向上）。[SimRISC-00 §浮点状态寄存器]
- 异常标志 `rf0[4:0]` 按 IEEE754 累积（accrued、**sticky**：置位后保持到软件清零）：bit0 NV、bit1 DZ、bit2 OF、bit3 UF、bit4 NX；`UF` 仅在结果 **tiny 且 inexact** 时置位（IEEE 754-2019 §7.5 对 binary 格式允许 tininess 在舍入前或舍入后二者择一、同一实现须一致；**本 ISA 选择舍入后检测**：非零精确结果按目标格式精度、以无界指数范围舍入后严格小于最小正正规数即 tiny，该暂定舍入与最终按目标格式含次正规间距的舍入分离、最终结果可为 `±0`/次正规数/最小正正规数，属 IEEE 允许的实现选择），`UF ⇒ NX`，反之不成立。[SimRISC-00 §浮点状态寄存器][SimRISC-07 §异常与标志]
- 浮点格式符合 IEEE754；浮点指令**不触发异常**，始终按 IEEE754 返回结果（NaN/Inf 等）。[SimRISC-00 §浮点状态寄存器]
- **结果 NaN 一律 canonical quiet NaN**：凡结果应为 quiet NaN 的情形（算术、缩放、开方、取余、融合乘加、取整、最小最大、格式转换、比较的无序结果，以及一切无效操作产生的 qNaN）一律取符号位 0、payload 全零（ft `0x7FC0_0000`、fo `0x7FF8_0000_0000_0000`）；IEEE 754-2019 §6.2.3 对 payload 传播只是 *should*、§6.3 不规定 NaN 结果的符号位 ⇒ 取 canonical 属 IEEE 允许的实现选择，**不是**有意偏离。**不适用**：rf 组块复制 `rf2rf` 等纯位搬移（不改位、不置标志）；`ftmin`/`ftmax`/`fomin`/`fomax` 的单 NaN 情形（返回那个数）。sNaN 作输入仍按各节规则置 `NV`，结果同样取 canonical quiet NaN。quiet 与 signaling 的差别只体现在 `NV` 标志（signaling 无序即置 `NV`，quiet 仅 sNaN 置 `NV`）。[SimRISC-07 §异常与标志][SimRISC-07 §浮点比较指令]
- `immu6` 多重语义：作**连续个数**（1–63）用于块复制（`rf2rf`/`rd2rf`/`rf2rd`）/ 分类 / RF 多寄存器；作**舍入方向六档**用于 15 条结果依赖舍入的格式转换；作 **SBZ**（必须为 0）用于 3 条精确格式转换；作 **n** 用于 `root`（仅 2）。[SimRISC-07 §格式转换指令][SimRISC-07 §取整（roundToIntegral）][SimRISC-07 §S1D1]
- 浮点寄存器只能用于浮点类指令（RF 组）。[SimRISC-00 §浮点寄存器]

---

## §2 `convert_ff`（同/异浮点格式转换）<a id="convert_ff"></a>

- 指令：`ft2fo`/`fo2ft`（orri：`rfHB` 目的、`rfHC` 源）。低 6 位按指令分两种语义：`fo2ft` 为**舍入方向六档**、`ft2fo` 为 **SBZ**（必须为 0）。[SimRISC-07 §格式转换指令]
- `fo2ft` 的 `immu6` = 舍入方向 one-hot 六档：`0x01` RNE / `0x02` RNA / `0x04` RTZ / `0x08` RUP / `0x10` RDN / `0x20` 动态（读 `rf0[33:32]`）；其他取值（含 `0x00`）⇒ ILLI，5 个静态档不受 `rf0[33:32]` 影响。[SimRISC-07 §格式转换指令][SimRISC-07 §取整（roundToIntegral）]
- `ft2fo`（f32→f64）结果恒可精确表示 ⇒ 不涉舍入、不置 NX；`immu6` 为 SBZ（必须为 0，非 0 ⇒ ILLI）。[SimRISC-07 §格式转换指令]
- rf 组内的连续寄存器复制不属本族：见 §12 `rf_move`（`rf2rf`）。[SimRISC-02 §寄存器组之间块赋值]
- `fo2ft` **溢出**按 IEEE 754-2019 §7.4 由**舍入方向**决定并置 **OF** + **NX**：RNE/RNA ⇒ `±Inf`；RTZ ⇒ `±最大有限值`；RUP ⇒ 正溢出 `+Inf`、负溢出 `−最大有限值`；RDN ⇒ 正溢出 `+最大有限值`、负溢出 `−Inf`（动态档 `0x20` 按 `rf0[33:32]` 取对应方向；`ft` 最大有限值 = `0x7F7F_FFFF`）。下溢（结果 tiny 且 inexact，tininess 检测点 = 舍入后：按目标精度、无界指数范围舍入后严格小于最小正正规数）按舍入方向处理并置 UF（并置 NX），最终结果可为 `±0`、次正规数或最小正正规数；NaN 结果取 canonical quiet NaN；sNaN 作为算术输入置 NV 并返回 canonical qNaN。[SimRISC-07 §格式转换指令][SimRISC-07 §异常与标志]
- 目的 `rfHB` 为 `rf0` → ILLI。[SimRISC-00 §浮点寄存器]

## §3 `convert_f2i`（浮点→整型）<a id="convert_f2i"></a>

- 指令：`ft2it`/`ft2io`/`ft2ut`/`ft2uo`/`fo2it`/`fo2io`/`fo2ut`/`fo2uo`（orri：`rdHB` 目的、`rfHC` 源、`immu6` = **舍入方向**）。[SimRISC-07 §格式转换指令]
- `immu6` 为 6 位 one-hot 六档：`0x01` RNE / `0x02` RNA / `0x04` RTZ / `0x08` RUP / `0x10` RDN / `0x20` 动态（读 `rf0[33:32]`）；其他取值（含 `0x00`）⇒ ILLI。5 个静态档不受 `rf0[33:32]` 影响。[SimRISC-07 §格式转换指令][SimRISC-07 §取整（roundToIntegral）]
- 浮点→整数转换按 IEEE 754-2019：有限值结果 inexact（不能精确表示）⇒ 置 NX；NaN/Inf/超出目标整型范围 ⇒ 置 NV、**不置 NX**，饱和取值：有符号目的 `NaN`/`+Inf`/正溢出 ⇒ 最大正值、`−Inf`/负溢出 ⇒ 最小负值；无符号目的 `NaN`/`+Inf`/正溢出 ⇒ 最大无符号值、`−Inf`/负溢出 ⇒ `0`；**`NaN` 一律按「正」处理、与符号位无关**。[SimRISC-07 §格式转换指令]
- `immu6` 不是寄存器个数、指令只访问单寄存器 ⇒ 无 `mreg_zero`/`mreg_range_overflow`/`mreg_range_overlap` 约束。[SimRISC-07 §格式转换指令]
- 目的为 rd 组（非 rf），不受 rf0 目的约束；但受 `dst_rd0` 约束（目的 `rdHB` 为 `rd0` → ILLI）。[SimRISC-00 §浮点寄存器][SimRISC-00 §数据寄存器]

## §4 `convert_i2f`（整型→浮点）<a id="convert_i2f"></a>

- 指令：`it2ft`/`io2ft`/`ut2ft`/`uo2ft`/`it2fo`/`io2fo`/`ut2fo`/`uo2fo`（orri：`rfHB` 目的、`rdHC` 源）。低 6 位分两类：6 条不精确转换（`it2ft`/`io2ft`/`ut2ft`/`uo2ft`/`io2fo`/`uo2fo`）为**舍入方向**，2 条精确转换（`it2fo`/`ut2fo`）为 **SBZ**。[SimRISC-07 §格式转换指令]
- 舍入方向为 6 位 one-hot 六档（`0x01` RNE / `0x02` RNA / `0x04` RTZ / `0x08` RUP / `0x10` RDN / `0x20` 动态读 `rf0[33:32]`）；其他取值（含 `0x00`）⇒ ILLI。[SimRISC-07 §格式转换指令][SimRISC-07 §取整（roundToIntegral）]
- 32 位整数可精确装入 fo ⇒ `it2fo`/`ut2fo` 不涉舍入，`immu6` 必须为 0（非 0 ⇒ ILLI），不置 NX。[SimRISC-07 §格式转换指令]
- 不精确转换：精度损失 ⇒ 置 NX；结果超出目标格式范围 ⇒ ±Inf 并置 OF；下溢（tiny 且 inexact，tininess 检测点 = 舍入后：按目标精度、无界指数范围舍入后严格小于最小正正规数）⇒ 置 UF（并置 NX）。[SimRISC-07 §格式转换指令]
- `immu6` 不是寄存器个数、指令只访问单寄存器 ⇒ 无 `mreg_zero`/`mreg_range_overflow`/`mreg_range_overlap` 约束。[SimRISC-07 §格式转换指令]
- 目的 `rfHB` 为 `rf0` → ILLI。[SimRISC-00 §浮点寄存器]

## §5 `arith`（S2D1 双源单目的运算）<a id="arith"></a>

- 指令：`ftadd`/`ftsub`/`ftmul`/`ftdiv`/`ftrem`/`ftsclb` 与 `foadd`/`fosub`/`fomul`/`fodiv`/`forem`/`fosclb`（orrr：`rfHB` 目的、`rfHC` 第一源；`ftrem`/`forem` 的第二源为 `rfHD`，`ftsclb`/`fosclb` 的第二源为 `rdHD`）。[SimRISC-07 §S2D1]
- 硬件先读全部源操作数再写结果；源被目的覆盖前其值已捕获，行为确定。[SimRISC-07 §S2D1]
- `ftrem`/`forem` 为 IEEE 754-2019 §5.3.1 remainder：结果 = `rfHC − n × rfHD` 的精确值，`n` 为最接近 `rfHC/rfHD` 的整数（平局取偶）；**非零余数符号由该精确值决定（可与 `rfHC` 相反），余数为零时取 `rfHC` 的符号**；舍入方向不参与，不置 NX/OF/UF；除数为 ±0 属 NV（非 DZ）。[SimRISC-07 §2.1]
- `ftsclb`/`fosclb` 为 IEEE754 scaleB：计算 `rfHC × 2^rdHD`；`rdHD` 为 `rd` 组的**有符号 64 位整数指数**（非浮点寄存器），`rdHD = rd0` 表示指数 0；沿用原 `orrr` 编码、不新增 opcode，旧 `rf` 第三操作数写法失效；舍入模式由 rf0 控制，NaN/Inf/溢出/下溢行为遵循 IEEE754。[SimRISC-07 §S2D1]
- 异常标志 NV/DZ/OF/UF/NX 按 IEEE754 设置。[SimRISC-07 §S2D1]
- 目的 `rfHB` 为 `rf0` → ILLI。[SimRISC-00 §浮点寄存器]

## §6 `root`（S1D1 开方）<a id="root"></a>

- 指令：`ftroot`/`foroot`（orri：`rfHB` 目的、`rfHC` 源、`immu6` = n）。[SimRISC-07 §S1D1]
- 实现 `rootn(x, n)`，n 存放在 `immu6`；**仅支持 n=2**，其他 n 值 → ILLI。[SimRISC-07 §S1D1]
- `rootn(±0, 2) = +0`（IEEE 754-2019 §9.2.1；该节 NOTE 明确 `rootn(−0, 2)` 与 `squareRoot(−0) = −0` 不同）：源为 `+0` 或 `−0` 时结果一律为 `+0`、不置任何标志；其余情形与平方根运算相同。[SimRISC-07 §S1D1]
- 硬件先读源操作数再写结果，行为确定。[SimRISC-07 §S1D1]
- 目的 `rfHB` 为 `rf0` → ILLI。[SimRISC-00 §浮点寄存器]

## §7 `sign`（符号位注入）<a id="sign"></a>

- 指令：`ftsgnj`/`ftsgnn`/`fosgnj`/`fosgnn`（orrr：`rfHB` 目的、`rfHC`/`rfHD` 源）。[SimRISC-07 §浮点符号位操作指令]
- `sgnj` 实现 `copySign(rfHC, rfHD)`：取 rfHC 除符号位外的位，与 rfHD 的符号位组合写入 rfHB；`fo` 形式按整 64 位写、符号位取 rfHD bit 63，`ft` 形式只写低 32 位、高 32 位保持原值、符号位取 rfHD bit 31。[SimRISC-07 §浮点符号位操作指令]
- `sgnn` 取 rfHC 除符号位外的全部位，与 rfHD 符号位**取反**后组合写入 rfHB。[SimRISC-07 §浮点符号位操作指令]
- 特例：`rfHD = rf0` ⇒ `sgnj` = `abs(rfHC)`、`sgnn` = `−abs(rfHC)`；`rfHC == rfHD` ⇒ `sgnj` = `copy(rfHC)`、`sgnn` = `negate(rfHC)`。[SimRISC-07 §浮点符号位操作指令]
- 硬件先读全部源操作数再写结果，行为确定。[SimRISC-07 §浮点符号位操作指令]
- 目的 `rfHB` 为 `rf0` → ILLI。[SimRISC-00 §浮点寄存器]

## §8 `compare`（浮点比较）<a id="compare"></a>

- 指令：`ftqcmp`/`ftscmp`/`foqcmp`/`foscmp`（orrr：`rdHB` 目的、`rfHC`/`rfHD` 源）。[SimRISC-07 §浮点比较指令]
- 结果写入 rdHB：`rfHC > rfHD` → 1、`=` → 0、`<` → −1。[SimRISC-07 §浮点比较指令]
- unordered（含 NaN）：**四种比较一律返回 canonical quiet NaN**（符号位 0、payload 全零，见 §异常与标志）；quiet 与 signaling 的差别只体现在 `NV` 标志（signaling 无序即置 `NV`，quiet 仅 sNaN 置 `NV`）。[SimRISC-07 §浮点比较指令][SimRISC-07 §异常与标志]
- **异常标志（signaling compare）**（IEEE 754-2019 §5.6.1 / §5.11）：`ftscmp`/`foscmp` 只要比较**无序**（任一操作数为 sNaN 或 qNaN）即置 **`NV`**；有序比较不置标志。[SimRISC-07 §浮点比较指令]
- **异常标志（quiet compare）**：`ftqcmp`/`foqcmp` **仅**在操作数含 **sNaN** 时置 **`NV`**，只含 qNaN 时为安静的无序结果、**不置任何标志**；有序比较不置标志。四条比较指令只可能置 `NV`，不置 `DZ`/`OF`/`UF`/`NX`，标志按累积（sticky）语义写入 `rf0[4:0]`。[SimRISC-07 §浮点比较指令][SimRISC-00 §浮点状态寄存器]
- qNaN/sNaN 按整型解读为**正数**；配合 `cs.*-rf`（SimRISC-02 §浮点条件赋值）的使用约定，可区分 Equal/NotEqual/Less/NotLess/LessEqual/GreaterUnordered 等关系。[SimRISC-07 §浮点比较指令]
- 目的为 rd 组（非 rf），不受 rf0 目的约束；但受 `dst_rd0` 约束（目的 `rdHB` 为 `rd0` → ILLI）。[SimRISC-00 §浮点寄存器][SimRISC-00 §数据寄存器]

## §9 `classify`（浮点分类）<a id="classify"></a>

- 指令：`ftcls`/`focls`（orri：`rdHB` 目的、`rfHC` 源、`immu6` 连续个数 1–63）。[SimRISC-07 §浮点分类指令]
- 对每个源寄存器浮点数据设置对应目的寄存器相应位，其余位清零：`[63:10]` 全部清零，结果仅用 `[9:0]`。[SimRISC-07 §浮点分类指令]
- 10 类位：0 signalingNaN、1 quietNaN、2 negativeInfinity、3 negativeNormal、4 negativeSubnormal、5 negativeZero、6 positiveZero、7 positiveSubnormal、8 positiveNormal、9 positiveInfinity。[SimRISC-07 §浮点分类指令]
- 来源 `rf`、目的 `rd` 分属不同寄存器组、结构性不可能重叠；分类按序号递增逐对进行，**先读后写**。[SimRISC-07 §浮点分类指令]
- `immu6 = 0` 或任一起始寄存器 + `immu6 > 64` → ILLI。[SimRISC-07 §浮点分类指令]
- 目的为 rd 组（非 rf），不受 rf0 目的约束；但受 `dst_rd0` 约束（目的 `rdHB` 为 `rd0` → ILLI）。[SimRISC-00 §浮点寄存器][SimRISC-00 §数据寄存器]

## §10 `cs_rf`（浮点条件赋值）<a id="cs_rf"></a>

- 指令：`cs.n`/`cs.z`/`cs.p` 的 rf 变体（rrrr）。[SimRISC-02 §浮点条件赋值]
- 第一类 `cs.n`/`cs.z`/`cs.p`：`rdHA` 为负/零/正 ⇒ `rfHB = rfHC`，否则 `rfHB = rfHD`。[SimRISC-02 §浮点条件赋值]
- 目的（`rfHB`）为 `rf0` → ILLI；源（`rfHC`/`rfHD`）为 `rf0` 合法（读出完整 64 位）。[SimRISC-02 §浮点条件赋值]

## §11 `rf_mem`（RF 存取）<a id="rf_mem"></a>

- 指令：`ld.t`/`st.t`/`ld.o`/`st.o`（rrii，4B/8B）与 `ldm.t`/`stm.t`/`ldm.o`/`stm.o`（rrri，`immu6` 连续个数 1–63）。[SimRISC-01 §存取RF寄存器]
- 对齐：`-t` 需 4 字节对齐、`-o` 需 8 字节对齐；未对齐触发 MALIGN。[SimRISC-01 §存取RF寄存器]
- `rf0` 作**目的**合法（`ld.t`/`ldm.t` 的 `[63:32]` 不变；`ld.o`/`ldm.o` 按 FCSR 写掩码）；作**源**读出完整 64 位。[SimRISC-01 §存取RF寄存器]
- 多寄存器形式 `immu6 = 0` 或任一起始寄存器 + `immu6 > 64` → ILLI。[SimRISC-01 §存取RF寄存器]

## §12 `rf_move`（RF↔RD 与 RF 组内块赋值）<a id="rf_move"></a>

- 指令：`rd2rf`（orri：`rfHB` 目的、`rdHC` 源、`immu6` 1–63）、`rf2rd`（orri：`rdHB` 目的、`rfHC` 源、`immu6` 1–63）与 `rf2rf`（orri：`rfHB` 目的、`rfHC` 源、`immu6` 1–63）。[SimRISC-02 §寄存器组之间块赋值]
- 块传输不进行数据类型转换，保持 64 位二进制不变；`rd2rf`/`rf2rd` 的源与目的分属 RD/RF 不同寄存器组、结构性不可能重叠；`rf2rf` 同组，源/目的范围**任何重叠**（含完全重合）→ ILLI（`mreg_range_overlap`）。三者均按序号递增逐对进行，**先读后写**。[SimRISC-02 §寄存器组之间块赋值]
- `rd2rf` 目的 `rf0` **合法**（含 `{rf0:rf0+immu6-1}`，immu6≥2 允许）；`rf2rd` 源 `rf0` 合法（读出完整 64 位）；`rf2rf` 源 `rf0` 合法（读出完整 64 位），目的范围含 `rf0` → ILLI（`dst_rf0`）。[SimRISC-02 §寄存器组之间块赋值][SimRISC-00 §浮点寄存器]
- `rf2rd` 目的 `rdHB` 为 `rd0` → ILLI（`dst_rd0`，目的不可为 `rd0`）；`rd2rf` 目的为 rf 组（`rf0` 合法）——「源 `rf0` 合法」与「目的 `rd0` 非法」是两条不同约束。[SimRISC-02 §寄存器组之间块赋值][SimRISC-00 §数据寄存器]
- 三者 `immu6 = 0` 或任一起始寄存器 + `immu6 > 64` → ILLI。[SimRISC-02 §寄存器组之间块赋值]
- 本族三条同属**复制类**，按**整 64 位逐位复制**（不涉舍入、不置标志、不做窄写）：保留 `immu6` = 连续个数（1–63）与块形式语义。[SimRISC-02 §寄存器组之间块赋值][SimRISC-00 §浮点寄存器]

## §13 `set_w_rf`（RF 立即数）<a id="set_w_rf"></a>

- 指令：`set.w`（rwii：`rfHA` 目的、`wpN`、`immu16`）。[SimRISC-03 §立即数常数赋值：RF 组]
- 只设置 `wpN` 指定的 16 位，其余 48 位不变。[SimRISC-03 §立即数常数赋值：RF 组]
- `set.w rf0` **合法**：`wp2` 命中舍入模式、`wp0` 命中异常状态、`wp1`/`wp3` 完全写无效（遵 FCSR 写掩码）。[SimRISC-03 §立即数常数赋值：RF 组]

## §14 伪指令（非 65 条 id，仅说明）<a id="pseudo"></a>

- `set.rf`/`set.ft`/`set.fo` 不是硬件指令，由汇编器展开：`set.ft rf, imm32` → 2×`set.w`（窄写）；`set.fo rf, imm64` → 全零 `rd2rf {rf}, {rd0}`，否则 `rd2rf rf, rd0` + 非零 wyde 的 `set.w`；寄存器传值 → `set.rf rf, rs` 展开为 `rd2rf`（rd 源）或 `rf2rf`（rf 源，整 64 位复制）。[Toolchain-01 §6.2.3 set.rf / set.ft / set.fo 伪指令]
- 伪指令属汇编器展开，**不进** `sdd/data/opcodes.yaml` 的 65 条。[Toolchain-01 §6.2.3 set.rf / set.ft / set.fo 伪指令]

## §15 合法性规则映射

- `dst_rf0`（FP 专属）：浮点运算与 rf 组块复制指令**目的**含 `rf0` → ILLI（40 条：convert_ff 2 + convert_i2f 8 + arith 12 + root 2 + sign 4 + cs_rf 3 + roundint 2 + minmax 4 + fma 2 + rf_move 的 `rf2rf` 1）；`rf0` 作源合法（含 `rf2rf` 的源窗口）。`rf2rd`/`st.*`/`stm.*`（rf 仅作源、无 rf 目的字段）不适用本规则；`rd2rf` 是 `rf0` 作目的**合法**的例外。[SimRISC-00 §浮点寄存器][SimRISC-01 §存取RF寄存器][SimRISC-02 §浮点条件赋值]
- `encode_fp_root_n`（FP 专属）：`ftroot`/`foroot` 仅 n=2，其他 n → ILLI（2 条）。[SimRISC-07 §S1D1]
- `encode_onehot`（与 `rev.*` 共享）：`roundint` 两条与 15 条结果依赖舍入的格式转换（`convert_f2i` 8 + `convert_i2f` 6 + `fo2ft`）的 `immu6` 非 one-hot（含 `0x00`）→ ILLI（17 条）；六档 one-hot 与 754-2019 六种 `roundToIntegral` 按位序一一对应，复用既有规则、不新增规则。[SimRISC-07 §格式转换指令][SimRISC-07 §取整（roundToIntegral）]
- `encode_sbz`（全局共享）：3 条精确格式转换（`ft2fo`/`it2fo`/`ut2fo`）的低 6 位为 SBZ，必须为 0，非 0 → ILLI（3 条）；这些转换结果恒精确，不置 NX。[SimRISC-07 §格式转换指令]
- `mreg_zero`（与共享，同时服务 RD/RB/RA 多寄存器）：FP `immu6` 连续个数形式 `immu6 = 0` → ILLI（9 条：`rf2rf`、`classify` 2、RF 多寄存器 4、`rd2rf`/`rf2rd`）；18 条格式转换的 `immu6` 不是个数，不适用本规则。[SimRISC-07 §格式转换指令][SimRISC-01 §存取RF寄存器][SimRISC-02 §寄存器组之间块赋值]
- `mreg_range_overflow`（与共享）：FP `immu6` 连续个数形式起始 + `immu6 > 64` → ILLI，不环绕、不截断（9 条，清单同 `mreg_zero`）；**源与目的起始寄存器均检查**；18 条格式转换不适用。[SimRISC-07 §格式转换指令][SimRISC-01 §存取RF寄存器][SimRISC-02 §寄存器组之间块赋值]
- `mreg_range_overlap`（与共享，侧为 rd2rd/rb2rb）：FP 仅 `rf2rf` 一条源范围与目的范围有任何交集（含完全重合）→ ILLI（1 条）；其余 18 条格式转换的低 6 位是舍入档或 SBZ、不是寄存器窗口，不存在范围重叠。[SimRISC-07 §格式转换指令][SimRISC-02 §寄存器组之间块赋值]
- `dst_rd0`（与共享）：FP 中目的为 rd 组的 15 条——orri 目的字段 `rdhb`（`convert_f2i` 8 + `classify` 2 + `rf2rd` 1）与 orrr 单目的 `rdhb`（`compare` 4）为 `rd0` → ILLI；目的为 rf 组的 FP 指令（`rd2rf` 等）不适用本规则。[SimRISC-00 §数据寄存器][SimRISC-02 §寄存器组之间块赋值]
- `rf0` 作目的**例外（合法）**：`rd2rf`、`rf2rd`（源）、`rf2rf`（源）、`ld.t`/`ldm.t`/`ld.o`/`ldm.o`、`st.*`/`stm.*`（源）、`set.w`。[SimRISC-02 §寄存器组之间块赋值][SimRISC-01 §存取RF寄存器][SimRISC-03 §立即数常数赋值：RF 组]
- `dst_rf0`/`encode_fp_root_n` 为 FP 专属，FP 已实现（030t`、–`037t`）后均为 `active`；`mreg_zero`/`mreg_range_overflow`/`mreg_range_overlap`/`dst_rd0` 为 `active` 且与共享。FP 记录的 `rule_refs` 由 `opcodes.yaml` 依 `legality` 回填，须与 `fp_semantics.yaml` 的 `legality_refs` **逐 id 一致**（`check-fp-contract` Check 8 机械门控）。[SimRISC-07 §版本]

## §16 开放点（spec 未明，如实记录、不臆造）<a id="open-points"></a>

- `ftsclb`/`fosclb` 的边界（NaN/Inf/溢出/下溢）按 IEEE754，spec 未给逐位细则。[SimRISC-07 §S2D1]

## §17 oracle 独立派生原则

- FP 测试期望值**必须独立派生自 sdd/spec/**，**不得**由 LLVM/QEMU 生成或校准。[SimRISC-07 §版本]
- oracle 只实现 spec 明文语义；spec 未明处（§16）标 `UNSPECIFIED`，不臆造。[SimRISC-07 §版本]
- 本合约（本文）与 `sdd/data/fp_semantics.yaml` 为 oracle 的稳定输入；oracle 方案见 `docs/fp-oracle-design.md`（本任务不含实现、不含期望值）。[SimRISC-07 §版本]

## §18 `roundint`（取整：roundToIntegral 六档）<a id="roundint"></a>

> **范围**：本节 2 条为 `scope: fp`（/ 落地后由解除 `excluded`、撤销 `decode: ILLI`），计入 `scope: fp` 65 条并投影为 `sdd/data/fp_semantics.yaml` 的 `family: roundint`；语义在此冻结，供 oracle / LLVM / QEMU / testcases 消费。编码唯一真源仍为 `sdd/data/opcodes.yaml`（本节不复制编码）。[SimRISC-07 §取整（roundToIntegral）]

- 指令：`ftrnd`/`fornd`（orri：`rfHB` 目的、`rfHC` 源、`immu6` = 取整模式）。`ftrnd` 作用于 ft（32 位，p = 24）、`fornd` 作用于 fo（64 位，p = 53）。[SimRISC-07 §取整（roundToIntegral）]
- `immu6` 为 **one-hot 六档**（恰一位为 1），与 IEEE 754-2019 §5.3.1 的 `roundToIntegral` 六种操作**按位序一一对应**。[SimRISC-07 §取整（roundToIntegral）]
- 档位：`0x01` = `roundToIntegralTiesToEven`（就近取偶，静态）、`0x02` = `roundToIntegralTiesToAway`（就近、平局远离 0，静态）、`0x04` = `roundToIntegralTowardZero`、`0x08` = `roundToIntegralTowardPositive`、`0x10` = `roundToIntegralTowardNegative`、`0x20` = `roundToIntegralExact`（方向读 `rf0[33:32]`）。[SimRISC-07 §取整（roundToIntegral）]
- 5 个静态方向**不受** `rf0[33:32]` 影响；只有 `0x20` 读 `rf0[33:32]`（`00` RNE / `01` RTZ / `10` RDN / `11` RUP）。[SimRISC-07 §取整（roundToIntegral）][SimRISC-00 §浮点状态寄存器]
- **只有 `0x20` 置 NX**（且仅当结果 ≠ 输入）；其余 5 档**不得**置 NX。[SimRISC-07 §取整（roundToIntegral）]
- sNaN 作输入 ⇒ 置 NV、返回 qNaN；qNaN 作输入 ⇒ 返回 qNaN（canonical 化）。[SimRISC-07 §取整（roundToIntegral）]
- `|x| ≥ 2^p` ⇒ **原样返回**（x 已为整数）；**禁止**用「转整数再转回」实现。[SimRISC-07 §取整（roundToIntegral）]
- `±0` 符号位保留（`trunc(-0.5) = -0`、`floor(-0.0) = -0`）；Inf 原样返回；取整**不置** OF/UF；结果格式与输入相同。[SimRISC-07 §取整（roundToIntegral）]
- 目的 `rfHB = rf0` ⇒ ILLI（`dst_rf0`）；源可为 `rf0`。`immu6` 非 one-hot（含 `0x00`）⇒ ILLI（`encode_onehot` 口径，复用既有规则、不新增规则）。[SimRISC-07 §取整（roundToIntegral）][SimRISC-00 §浮点寄存器]
- **已知偏差（`nearbyint`）**：本 ISA **不提供** `nearbyint`（取整但不置 inexact）的硬件变体 ⇒ 后端落 `0x20`（DYN）：**值正确**，但结果 ≠ 输入时 **NX 可能被置位**。可接受性：本 ISA 浮点指令不产生异常/陷阱，NX 仅 `rf0[4:0]` 状态位（软件可忽略）；`roundToIntegral` 族与 `nearbyint` 的**值**语义一致。[SimRISC-07 §取整（roundToIntegral）]
- **`rf0[33:32]` 不扩充**：仅 4 档、无 `roundTiesToAway` ⇒ C23 `fesetround(FE_TONEARESTFROMZERO)` **不支持**（可返回失败，符合 C 标准）；「平局远离 0」仅由静态档 `0x02` 提供。[SimRISC-07 §取整（roundToIntegral）][SimRISC-00 §浮点状态寄存器]

## §19 `minmax`（最小/最大值：`minimumNumber` / `maximumNumber`）<a id="minmax"></a>

> **范围**：本节 4 条为 `scope: fp`（/ 落地后由解除 `excluded`、撤销 `decode: ILLI`），计入 `scope: fp` 65 条并投影为 `sdd/data/fp_semantics.yaml` 的 `family: minmax`；语义在此冻结，供 oracle / LLVM / QEMU / testcases 消费。编码唯一真源仍为 `sdd/data/opcodes.yaml`（本节不复制编码）。[SimRISC-07 §最小最大值]

- 指令：`ftmin`/`ftmax`/`fomin`/`fomax`（orrr：`rfHB` 目的、`rfHC`/`rfHD` 源）；`ft*` 作用于 ft（32 位）、`fo*` 作用于 fo（64 位）。硬件先读全部源再写结果，源与目的允许重叠。[SimRISC-07 §最小最大值]
- 语义 = IEEE 754-2019 §9.6 `minimumNumber`/`maximumNumber`（**严格版**，与 RISC-V `FMIN.S`/`FMAX.S` 逐条一致）：`x < y` ⇒ `min` 取 x、`max` 取 y；`y < x` ⇒ 反之。[SimRISC-07 §最小最大值]
- `−0 < +0`：`min(+0, −0) = −0`、`max(+0, −0) = +0`；**不得**把 `±0` 视为"相等而任选"。[SimRISC-07 §最小最大值]
- `x == y` 且同号（含 `+0/+0`、`−0/−0`、相同位型）⇒ 返回任一操作数（位型相同，结果唯一）。[SimRISC-07 §最小最大值]
- 单 NaN（一个为 NaN、另一个为数；qNaN 与 **sNaN** 同论）⇒ 返回**那个数**（不传播 NaN）。[SimRISC-07 §最小最大值]
- 双 NaN（任意 qNaN/sNaN 组合）⇒ 返回 **canonical quiet NaN**（IEEE 754-2019 §6.2：符号位 0、payload 全零 ⇒ ft `0x7FC0_0000`、fo `0x7FF8_0000_0000_0000`）。[SimRISC-07 §最小最大值]
- 标志：**sNaN** 作输入 ⇒ 置 **NV**（即使结果为数字）；qNaN 作输入不置；**不涉舍入、不置 NX**；不置 OF/UF。Inf 按数值序参与比较（`min(+Inf, x) = x`、`max(−Inf, x) = x`）。[SimRISC-07 §最小最大值]
- 目的 `rfHB = rf0` ⇒ ILLI（`dst_rf0`）；源可为 `rf0`（读出 FCSR 中的 qNaN）。[SimRISC-07 §最小最大值][SimRISC-00 §浮点寄存器]
- **负向约束**：不得实现为「返回第二操作数」（x86 `minss`/`maxss` 遗留语义），也不得按 754-2008 `minNum`/`maxNum` 的宽松处实现；不提供 NaN 传播版 `minimum`/`maximum` 硬件形态（由 LLVM 从本条展开），不做 `*mag` 变体、不做整数 min/max。[SimRISC-07 §最小最大值]

## §20 `fma`（融合乘加：`fusedMultiplyAdd`）<a id="fma"></a>

> **范围**：本节 2 条（`ftfma`/`fofma`）为 `scope: fp`（/ 落地后由解除 `excluded`、撤销 `decode: ILLI`），计入 `scope: fp` 65 条并投影为 `sdd/data/fp_semantics.yaml` 的 `family: fma`。语义在此冻结，供 oracle / LLVM / QEMU / testcases 消费。编码唯一真源仍为 `sdd/data/opcodes.yaml`（本节不复制编码）。`spec_cite`：`SimRISC-07: ftfma`、`SimRISC-07: fofma`。[SimRISC-07 §融合乘加（fusedMultiplyAdd）]

- 指令：`ftfma`/`fofma`（`rrrr`：`rfHA` 目的、`rfHB`/`rfHC`/`rfHD` 源）；`ftfma` 作用于 ft（32 位，p = 24）、`fofma` 作用于 fo（64 位，p = 53）。语义 = IEEE 754-2019 `fusedMultiplyAdd(rfHB, rfHC, rfHD)`，即 `rfHA ← rfHB × rfHC + rfHD`。[SimRISC-07 §融合乘加（fusedMultiplyAdd）]
- **单次舍入**：精确积 `rfHB × rfHC`（不先舍入）与 `rfHD` 相加，精确和**只舍入一次**（舍入模式 `rf0[33:32]`）；**不等价于** `ftmul`/`fomul` + `ftadd`/`foadd`（后者在积处多舍入一次）。[SimRISC-07 §融合乘加（fusedMultiplyAdd）]
- 反例（ft）：`a = 1 + 2⁻²³`、`b = 1 − 2⁻²³`、`c = −1` ⇒ `fma(a,b,c) = −2⁻⁴⁶`（`0xA880_0000`），而 `mul` 后 `add` 得 `+0`。[SimRISC-07 §融合乘加（fusedMultiplyAdd）]
- 硬件**先读**三个源再写结果；目的 `rfHA` 允许与任一源重叠（行为确定）。乘法可交换（`rfHB`/`rfHC` 互换结果不变），`rfHD` 不可互换。[SimRISC-07 §融合乘加（fusedMultiplyAdd）]
- NaN：qNaN ⇒ 返回 qNaN（canonical 化）；**sNaN ⇒ 置 NV**、返回 qNaN。`0 × ±Inf` ⇒ **NV** + qNaN（即使 `rfHD` 为 qNaN 也置 NV）。[SimRISC-07 §融合乘加（fusedMultiplyAdd）]
- Inf：`±Inf × 有限非零数` ⇒ 同号 Inf；`Inf + (−Inf)`（积与加数异号）⇒ **NV** + qNaN；同号 ⇒ 该 Inf。[SimRISC-07 §融合乘加（fusedMultiplyAdd）]
- 精确和为零 ⇒ 依 IEEE 754-2019 §6.3 零符号规则（RDN ⇒ `−0`，其余 ⇒ `+0`）。[SimRISC-07 §融合乘加（fusedMultiplyAdd）]
- 标志（IEEE 754-2019 §7.4，与 §2 `fo2ft` 同口径）：**溢出判据** = 以**无限指数范围**按 `rf0[33:32]` 舍入后的精确和，其绝对值**大于**最大有限值（`ftfma` 为 `ft_max = 0x7F7F_FFFF`、`fofma` 为 `fo_max = 0x7FEF_FFFF_FFFF_FFFF`）⇒ 置 **OF** + **NX**，结果形态由「精确和符号 × 舍入方向」决定：RNE ⇒ 正 `+Inf` / 负 `−Inf`；RTZ ⇒ 正 `+max` / 负 `−max`；RUP（向 +∞）⇒ 正 `+Inf` / 负 `−max`；RDN（向 −∞）⇒ 正 `+max` / 负 `−Inf`（有限结果符号恒为精确和符号；本族方向仅 `rf0[33:32]` 四档、**无** RNA）。**轻微溢出**（精确和略超 `max`、但无限指数舍入结果仍为 `max`）⇒ `±max` + **仅 NX**、**不置 OF**：正向 RNE（未达下述分界时）/RTZ/RDN、负向 RNE（同）/RTZ/RUP 属此列；正向 RUP、负向 RDN 已舍到 `2^(emax+1)` ⇒ 溢出。RNE 分界 = `max` + 半个 ulp（ft `+2^103`、fo `+2^970`），达到或超过即溢出。溢出结果非 tiny ⇒ 不置 `UF`；下溢（tiny 且 inexact、tininess 检测点 = 舍入后：按目标精度、无界指数范围舍入后严格小于最小正正规数）⇒ 按目标格式舍入为 `±0`、次正规数或最小正正规数 + **UF**（并 NX）；**NX 最多置一次**；不触发陷阱，只累积 `rf0[4:0]`。[SimRISC-07 §融合乘加（fusedMultiplyAdd）]
- 目的 `rfHA = rf0` ⇒ ILLI（`dst_rf0`）；源可为 `rf0`（读出 FCSR 中的 qNaN）；**不采用**双目的形态（无 `dst_dual_same`）。[SimRISC-07 §融合乘加（fusedMultiplyAdd）][SimRISC-00 §浮点寄存器]
- **负向约束**：不提供 `fmsub`/`fnmadd`/`fnmsub` 独立编码；`a × b − c` 等形态用 `ftsgnn`/`fosgnn` 对 `rfHD` 取负后执行本族（符号位取反逐位精确、不涉舍入）。[SimRISC-07 §融合乘加（fusedMultiplyAdd）]
