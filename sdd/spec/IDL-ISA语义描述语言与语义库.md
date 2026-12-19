# SimRISC ISA 语义描述语言与语义库

> **版本：0.1.1-rc**

本册规定 SimRISC 指令系统的**语义描述语言**（IDL）与**语义库**。语言以 `riscv-unified-db`（UDB）的 ISA Description Language 为基线——`doc/idl.adoc` 是语言说明书，`tools/ruby-gems/idlc/lib/idlc/idl.treetop` 是语法真源；只在 UDB 不合适处用**现有语法 + 新函数**扩展，不改语言。`idl/` 目录的 `.idl` 是**机器可读语义源**；`spec/SimRISC-*` 里围栏语言标记为 `idl` 的代码块是它的**渲染结果**（`idl/tools/idl_render.py` 生成，禁手改）。本版只要求**可解析**；语义的**执行**不在本版范围。

## 1. 语法基线（UDB IDL 子集）

按 `doc/idl.adoc` 的章节引用规则（不复制其全文），下表只列本版**实际用到**的构造：

- **注释**：`#` 到行尾（无多行注释）。
- **类型**：`Bits<N>`（无符号，`N` 编译期可知）、`Boolean`、`U32`（= `Bits<32>` 别名）；枚举 `enum`（成员写作 `Enum::Member`）。
- **字面量**：C 风格（`13`、`0xd`）与 Verilog 风格（`6'd0`、`2'b00`、`4'b1101`，允许下划线分组）。
- **运算符**（优先级同 Verilog）：`+ - * / %`、`<< >> >>>`、`& | ^ ~ !`、比较 `== != < <= > >=`、`&& ||`、`? :`、位切片 `i[msb:lsb]`、拼接 `{a, b}`、复制 `{N{a}}`。
- **加宽运算**：`` i `+ j ``（加宽加，结果宽 = 两操作数最大宽 + 1，精确保留进位）、`` i `<< j ``（加宽左移，`j` 为编译期常量）。**写法是「反引号 + 运算符」**——运算符前跟一个反引号（加宽加写作 `` `+ ``）；UDB 说明书正文经 AsciiDoc 转义后看着像 `+` 加反引号，**以语法文件为准**。
- **语句**：带类型声明 + 可选初始化、赋值、`if`/`else if`/`else`、`for`、`return`；条件必须是 `Boolean`（整数不隐式转布尔）。
- **类型转换**：`$signed(x)`（无符号 → 有符号视图）；赋值/二元运算的宽度扩展 = 有符号符号扩展、无符号零扩展。
- **函数**：`function NAME { returns T arguments ... description { … } body { … } }`；`builtin function` 无 `body`（由实现提供）；不支持递归。
- **不使用**（本版不需要，用到再引）：`tuple` 多返回值、`struct`、`bitfield`、`include`、`fetch` 块、CSR 作用域、`$encoding`、`implemented?`、RISC-V 的 `X[]`/`CSR[]`/`$pc`。

### 1.1 位宽与符号的派生规则（U04–U10）

本节给「一个表达式有多宽、赋值时留几位」的语言层规则；编号 `U04`–`U10` 沿用语言缺口盘点时的编号，
便于对照。各条是对 UDB 语言说明书 `doc/idl.adoc` 的**重述**（不复制原文）；`§N` 指该文件**第 N 行**
（UDB 只读快照，版本由 `manifests/references.lock.toml` 锁定）。`MXLEN` 即机器字长 = 64 位（`SimRISC-00 §1`）。

- **`U04` 字面量的位宽与符号**：Verilog 风格写了位宽（`6'd0`、`4'sb1101`）⇒ 位宽就是所写的值；省略位宽
  （`'13`、`'s13`）⇒ 位宽 = `MXLEN`；C 风格（`13`、`0xd`、`0s`）⇒ 位宽 = 表示该值所需的**最小**位数
  （`0` 特例为 1 位）——C 风格**不是** MXLEN 宽。带 `s` 的是**有符号**字面量（`N'sd…`/`N'sh…`/`'s…`/
  `13s`/`0s`）：字面量本身的值恒为正，另分配 1 位符号位以支持立即取负（`-8'sd13` = −13）；负值装不进
  所写位宽即编译错误（`doc/idl.adoc` §306–§308、§321、§330–§333）。
- **`U05` 拼接与复制的结果宽度**：拼接 `{i, j, …}` 的结果宽 = 各操作数位宽之**和**
  （`Bits<L(i) + L(j) + …>`），操作数须为 `Bits<N>` 类型，结果**恒无符号**；复制 `{N{i}}` 的结果宽 =
  `N * L(i)`，`N` 须为字面量或编译期常量（`doc/idl.adoc` §441–§447）。
- **`U06` 加宽乘 `` `* `` 的结果宽度**：`` i `* j `` 的结果宽 = `L(i) + L(j)`（两操作数位宽之和）；
  普通乘 `i * j` 不同——结果宽 = `max(L(i), L(j))`、乘积的高位半区丢弃（`doc/idl.adoc` §449–§453）。
- **`U07` 无位宽字面量的位宽**：即 `U04` 的后半——省略位宽的 Verilog 字面量按 `MXLEN`，C 风格按最小位宽。
  `read_memory(64, ea)` 这类实参因此按 C 风格取最小位宽，而不是按上下文变成 64 位（`doc/idl.adoc` §306）。
- **`U08` 语言层 `/`、`%` 的除零与溢出**：`i / j` 丢弃余数、`i % j` 丢弃商，两者结果宽 = `max(L(i), L(j))`；
  **除零未定义、必须避免**；有符号除法/取余的**有符号溢出**同样未定义、必须避免（`doc/idl.adoc` §455–§465）。
- **`U09` `for` 的迭代与作用域**：`for (初始化; 条件; 步进)`：先求值初始化，条件须为 `Boolean`（整数不隐式
  转布尔）；条件为真则执行循环体、再执行步进，如此往复直到条件为假；步进可写 `i++`。循环内对迭代变量的
  赋值若都是编译期常量，迭代变量可声明为**常量**（大写开头），从而静态展开。`if` 与 `for` 都在所在作用域里
  **新建嵌套作用域**：其中声明的变量/常量只在该层及更深层可见、出层即失效，且可遮蔽外层同名者
  （`doc/idl.adoc` §774、§785、§791–§812、§894）。
- **`U10` 普通二元运算的结果宽度与赋值截断**（**本项目口径**，本版固化）：二元运算（`+ - * / %`、`& | ^`）
  的结果宽 = 两操作数中**较宽者**，较窄者先扩展到位（有符号符号扩展、无符号零扩展；结果仅在两操作数都带
  符号时才有符号）；**赋值到更窄的 `Bits<N>` 时取低 N 位**（高位丢弃，不饱和、不报错）。前半与 UDB 明文一致
  （`doc/idl.adoc` §413–§415、§467–§469、§500–§505）；后半 UDB 只在 `== Type conversions` 的
  `Bits<N> = Bits<M>` 行给出同一结果（§615–§629：N < M 时丢弃高 `M-N` 位），本版**不复述其表**、以本节为
  唯一规则。`.idl` 大量依赖该口径（如 `Bits<16> sum = $signed(src1) + $signed(src2);` 取低 16 位）。

## 2. 命名约定（编码字段 ↔ 解码变量）

- operation 内直接用**编码字段名**作解码变量（大小写不敏感于 `contracts/opcodes.yaml` 的 `fields[].name`）：`rdHA`/`rdHB`/`rdHC`/`rdHD`、`rbHA`/`rbHB`/`rbHD`、`cfxHA`、`imms12`（12 位有符号）、`immu18`（18 位无符号）、`immu6`（6 位无符号）。
- **散文的 `rdHC` 指内容、`.idl` 的 `rdHC` 是寄存器号**：散文（`SimRISC-04 §2.2`、`SimRISC-10 §2`）里 `rdHC`/`rdHD` 表示**该寄存器的内容**；`.idl` 里同名标识符是 **6 位解码变量（寄存器号）**，取内容须写 `rd[rdHC]`。`rdHC[i]` 取到的是**寄存器号的位**（`idlc` 不校验位宽、静默通过），故 `render.py --check` 断言「解码变量不得紧跟 `[`」（docstring 的 F 类）。
- **汇编层的立即数名比编码层宽 2 位**（字节偏移带 `<< 2`，是命名约定、不是语言扩展）：

  | 指令族 | 汇编层写法 | 编码层字段 | 换算 |
  |--------|-----------|-----------|------|
  | `br.eq`/`br.ne` 等 `rrii` | `imms14` | `imms12` | `imms14 = imms12 << 2` |
  | `br.*` 的 `riii` | `imms20` | `imms18` | `imms20 = imms18 << 2` |
  | `jump [rb0, imms26]` | `imms26` | `imms24` | `imms26 = imms24 << 2` |
  | `aip.si` | `imms30` | `imms18` | `imms30 = imms18 << 12`（4 KiB 页粒度） |

- **`IP`** = **当前正在执行的指令的地址**（不是「下一条」，无 `±4` 偏移）；写成 `ip()`，不写 `PC`。
- operation 只描述**单条指令**对架构状态的作用；未写到的状态保持不变。不描述取指、流水、实现时序。

## 3. 寄存器模型

四组寄存器各 64 个 64 位，按**数组**访问（`rd[rdHA]` 这类写法）；`fo`/`ft` 是 `rf` 的**数据视图**（同一存储的三种读法），声明见 §4.2。

| 组 | 声明 | 用途 | 0 号语义 |
|----|------|------|----------|
| `rd[]` | `Bits<64> rd[64]` | 数据寄存器 | 读出恒 0；写入丢弃（**该指令是否把目的 `rd0` 判为非法，由各指令自己写**，如 `ld.o` 判 ILLI） |
| `rb[]` | `Bits<64> rb[64]` | 基址寄存器 | 读出 = `IP`（整 64 位，低 48 位为有效地址）；**指令正文不得把 `rb0` 当普通目的写**——控制转移一律经 `jump()`（其函数体是唯一允许写 `rb0` 的地方） |
| `rf[]` | `Bits<64> rf[64]` | 浮点/状态寄存器（整 64 位视图） | `rf[0]` = FCSR（舍入模式 + 异常状态位） |
| `fo[]` | `Bits<64> fo[64]` | `rf` 的 64 位数据视图 | 同 `rf[0]` |
| `ft[]` | `Bits<32> ft[64]` | `rf` 的低 32 位数据视图 | `ft[0]` 只覆盖 FCSR **可写位 `[4:0]`** |
| `ra[]` | `Bits<64> ra[64]` | 返回地址栈（**逻辑栈序**，`ra63` = 栈顶） | `ra[0]` = `{RACNT, MRPTR}` 元数据（栈深 + 物理环指针）；物理环状缓冲**不暴露**，由 `ras_*` 函数承担 |

**写宽度**：`rd`/`rb`/`ra`/`rf` 整 64 位；`ft` 只写低 32 位（`ld.t`/`ldm.t` 走 `ft[]`）；`fo` 整 64 位。`rf` 只用于**整 64 位搬移**（`rf2rf`/`rf2rd`/`rd2rf`）与 FCSR 访问。

**按 wyde 写 = 切片赋值**：`set.w`/`or.w`/`andn.w`/`set.ow`/`set.zw` 只改 `wpN` 选中的那**一个** wyde ⇒ 写成切片赋值 `rf[d][wpN*16+15 : wpN*16] = …`（`rd`/`rb` 同理，换组名即可），其余位保持；`set.ow`/`set.zw` 的「其余 48 位全 1 / 全 0」按整寄存器赋值表达。**不为此新增库函数**。

**零号语义是模型不变量**（与 UDB 把 `X[0]` 硬编 0 同构）：存储视图是数组，0 号的特殊行为由模型保证；operation 只额外写「本条指令对 0 号的非法判定」。

## 4. 语义库

四个寄存器组、当前指令地址、访存、异常（进入与退出）、保留标记、返回地址栈、核芯功能扩展的分发/寄存器访问/屏障，全部用「现有语法 + 本库函数」表达：带 `body` 的给参考定义，`builtin function` 由实现（golden model / ISS / RTL）提供。**本节代码块按 §4.1→§4.6 顺序拼接、再接 `idl/lib/*.idl`（§4.7）即一份可编译的 `.idl` 库**（与各册 operation 拼接后交 `idlc` 类型检查）。

### 4.1 类型与常量

```idl
%version: 0.1

enum ExceptionCode {
  CfxTrap     0x0001
  CfxMem      0x0002
  CfxReg      0x0004
  CfxEsc      0x0008
  CfxPerm     0x0080
  Illegal     0x0100
  Undefined   0x0200
  RasOverflow 0x0400
  RasUnderflow 0x0800
  Malign      0x1000
  Ialign      0x2000
}

enum RunMode {
  User 0
  Jail 1
  Supv 2
  Hypv 3
}
```

- `ExceptionCode` 成员值 = SEE 的异常位索引对应的 one-hot 值（`excp_cause_id` 口径）。
- `RunMode` 的四个成员与四个 monitor 一一对应（`user`/`jail`/`supv`/`hypv`）。

### 4.2 寄存器模型

```idl
# 四组寄存器各 64×64；0 号语义见 §3（模型不变量）
Bits<64> rd[64];
Bits<64> rb[64];
Bits<64> rf[64];
Bits<64> ra[64];

# rf 的两个数据视图（同一存储的 64 位 / 低 32 位读法）
Bits<64> fo[64];
Bits<32> ft[64];
```

### 4.3 控制与异常

```idl
builtin function ip {
  returns Bits<64>
  description {
    当前正在执行的指令的地址（= `rb0` 读出）。64 位宽；**不假定高 16 位为 0**——控制转移把完整
    64 位写回 `rb0`（见 `jump`），跨出 48 位地址空间时 `rb0[63:48]` 保留进位；凡把该值用作地址
    （取指 / 访存有效地址 / 跳转目标）一律取低 48 位。
    `IP` 不是「下一条」，也没有 `±4` 偏移。
  }
}

builtin function mode {
  returns RunMode
  description {
    当前运行模式。
  }
}

function jump {
  arguments Bits<64> target
  description {
    置下一个待执行指令的地址：`target` 的**完整 64 位**写回 `rb0`（`[63:48]` 保留进位、不强制清 0）；
    取指时取其低 48 位（`rb0[47:0]`）。这是唯一允许写 `rb0` 的通道（指令正文不得把 `rb0` 当普通目的）。
  }
  body {
    rb[6'd0] = target;
  }
}

builtin function raise {
  arguments ExceptionCode code, RunMode from_mode, Bits<64> addr
  description {
    进入**同步异常**流程：`code` 为异常码，`from_mode` 为发生时的运行模式，`addr` 写入异常帧的
    `excp_cause_ip`（非法类填该指令地址、地址类填故障地址）。
    **进入目标由 `code` 按 spec 路由**：一般同步异常进**当前运行模式 monitor**（`DADAO-12 §5.2`）；
    `CFXESC` 进**当前 cfx**（`§5.3` 步骤 0）。`CFXTRAP` 不走本函数，走 `cfx_trap_enter`。
  }
}
```

### 4.4 访存与对齐

```idl
builtin function fetch_memory {
  returns Bits<64>
  arguments U32 width_bits, Bits<48> ea
  description {
    从有效地址 `ea` **取指**，返回指令字（低 `width_bits` 位有效）。取指故障由存储系统决定。
  }
}

builtin function read_memory {
  returns Bits<64>
  arguments U32 width_bits, Bits<48> ea
  description {
    按**大端**从有效地址 `ea` 读 `width_bits` 位（`8`/`16`/`32`/`64`），结果零扩展至 64 位：
    最低地址的字节是最高有效字节。符号扩展由各指令自己做。访存故障（`CFXMEM`/`CFXPERM`）
    与核内/虚拟路由由存储系统决定。
  }
}

builtin function write_memory {
  arguments U32 width_bits, Bits<48> ea, Bits<64> value
  description {
    按**大端**把 `value` 的低 `width_bits` 位写到有效地址 `ea`；故障语义同 `read_memory`。
  }
}

function is_naturally_aligned {
  returns Boolean
  arguments U32 width_bits, Bits<48> value
  description {
    `value` 是否按 `width_bits` 位自然对齐（对齐判定与 UDB 同名同义；异常由 operation 显式 `raise`）。
  }
  body {
    return true if width_bits == 8;        # 一切地址都按字节对齐

    Bits<48> mask = (width_bits / 8) - 1;
    return (value & ~mask) == value;
  }
}
```

### 4.5 保留标记与返回地址栈

```idl
builtin function reservation_set {
  arguments Bits<48> ea, U32 width_bits
  description {
    为本 hart 设置保留标记；**键 = 精确地址 + 访问宽度**（不按 cache line 扩大）。
  }
}

builtin function reservation_clear_all {
  description {
    清除本 hart 的全部保留标记。
  }
}

builtin function store_conditional {
  returns Bits<64>
  arguments Bits<48> ea, U32 width_bits, Bits<64> value
  description {
    原子地完成「检查本 hart 保留标记 → 条件写入 → 清标记」，返回 **0 = 成功、1 = 失败**。
    保留标记键 = 精确地址 + 访问宽度（同 `reservation_set`）；失败时不写内存，但**同样清除标记**。
    跨 hart 原子性与「他 hart 对同址的写使标记失效」作为模型不变量，不在此展开。
    （照 UDB `store_conditional` 先例：判定与写入合成一个原子动作，避免「先查再写」的中间态。）
  }
}

builtin function ras_push {
  arguments Bits<48> ret_addr
  description {
    压入返回地址（逻辑栈顶 = `ra63`）；溢出触发 `RASOF`。
  }
}

builtin function ras_pop {
  returns Bits<48>
  description {
    弹出返回地址（逻辑栈顶 = `ra63`）；下溢触发 `RASUF`。
  }
}

builtin function ras_cnt {
  returns Bits<6>
  description {
    当前逻辑栈深（= `ra[0]` 的 `RACNT`）。
  }
}
```

### 4.6 核芯功能扩展

```idl
builtin function cfx_is_reserved {
  returns Boolean
  arguments Bits<6> cfxha
  description {
    该编号是否为保留核芯功能扩展（保留编号的分配见 SEE）。
  }
}

builtin function cfx_trap_denied {
  returns Boolean
  arguments Bits<6> cfxha
  description {
    目标核芯功能扩展当前运行模式的 `cfxtrap` 掩码是否拒绝源核芯功能扩展。
  }
}

builtin function cfx_trap_enter {
  arguments Bits<6> cfxha, Bits<18> immu18
  description {
    合法且被允许的 `trap`：计数、保存现场、切换运行模式与当前核芯功能扩展、跳转到目标核芯
    功能扩展的异常向量；`immu18` 为服务号，写入异常帧的 cause 信息。细节以 SEE 的异常进入
    流程为准（本版按「服务号写入 `excp_cause_info`」落，见 §5 的搁置项）。
  }
}

builtin function inner_cfx_code {
  returns Bits<6>
  description {
    当前正在执行的核芯功能扩展编号（与 SEE 的 `inner_cfx_code` 同名同义）。
  }
}

builtin function cfx_escape_enter {
  arguments Bits<6> cfxha
  description {
    异常退出（`escape`，同步与异步**共用**）：按 SEE 的异常退出流程，从**当前 cfx**
    的出口意图 `cg5 rc0`–`rc3` 恢复运行模式（`rc0`）与当前核芯功能扩展（`rc1`），
    `escape_num` 递增，控制转到 `rc3`；并把 `rc2` **整字**写入目标运行模式 monitor
    的 `cg15 rc2`（user→umon、supv→smon、hypv→hmon），该写入与切模式/切 cfx/跳转
    **原子完成**，在 `rc3` 的第一条指令前生效。不设帧有效位：`cg5 rc4` 为保留位，
    重复 `escape` 由软件负责。目标运行模式**不得高于**当前模式、目标 cfx 必须
    已实现、目标模式必须有对应 monitor（如 jail 的 jmon 不存在）⇒ 在切换任何状态前
    报当前 cfx 的 `CFXESC`。`escape` 不保存/恢复任何其它来源掩码（`rc2` 是进入时
    由硬件复制、软件可改的策略快照）。`imms18 != 0`、保留编号、`cfxha` 非当前 cfx
    由 operation 先行判定（ILLI / `CFXESC`）再调用本函数。
  }
}

builtin function cfx_read {
  returns Bits<64>
  arguments Bits<6> cfxha, Bits<6> cg, Bits<6> rc
  description {
    读核芯功能扩展寄存器 `cfx_⟨cfxname⟩_cg⟨cg⟩_rc⟨rc⟩`，返回其 64 位值。
    **本函数只做访问**：寄存器是否存在、读写权限（RW/HW/RO/保留）由 SEE 的寄存器表描述
    （`DADAO-12 §3`–`§4`），IDL 不在 operation 里判定权限；`CFXREG` 由实现按该表给出。
  }
}

builtin function cfx_write {
  arguments Bits<6> cfxha, Bits<6> cg, Bits<6> rc, Bits<64> value
  description {
    写核芯功能扩展寄存器（`value` 整 64 位）。存在性与权限语义同 `cfx_read`（见 SEE 寄存器表）。
  }
}

builtin function cfx_fence {
  arguments Bits<6> cfxha, Bits<6> pred, Bits<6> succ
  description {
    核芯功能扩展屏障：约束本 hart 对资源域 `cfxha`（`cfx0` = all cfx）上 `pred` → `succ`
    所列访问类型的顺序与可见性；`pred`/`succ` 为 6 位访问类型掩码（位含义见 SimRISC-11 §5），
    零掩码是合法 no-op。
    照 UDB `fence` 的做法**只给声明、无 body**：顺序语义由实现提供，IDL v0 不建模。
  }
}
```

**异步捕获（`cfx_hart cg15` 与源 `cg16`，见 `spec/DADAO-12 §4.7`/`§5.4`）**——硬件行为，不新增库函数：

- **源身份 = 源 cfxha**：`TIMER` = 15、`PMEM_DMA` = 32、`UART` = 61；异步源**不占** `excp_cause_id`，不存在按旧宏 cause 编号（17/18）编址的来源位。
- **源侧三寄存器（`cg16`）**：每个源在自身 cfx 提供 `rc16` mask（`1=屏蔽`、`0=允许`、复位全 1）、`rc17` pending（事件置位、**ack 才清**、异步进入不清、复位 0、RO）、`rc18` ack（W1C：写 1 清对应位、读 0、已清位/保留位写 1 为 no-op）。`TIMER` 当前只有 bit0（cmp 到期）、`PMEM_DMA` 只有 bit0（传输结束 = `DONE|ERROR`，ack 前多次完成合并为一位）、`UART` 使用 bit32/bit33（UART32/UART33）。`cfx_hart` 另有 `rc0` timer_ctrl（只留 bit0 `ENABLE`）与 `rc1` timer_cmp（写只重新 arm、不清 pending；`ENABLE` 0→1 且已到期立即置位一次）。
- **`cg15` 布局**：`rc0` `async_prev_run_mode`、`rc1` `async_prev_cfx_code`、`rc2` `async_prev_intr_mask`（HW/RO，进入前当前模式 monitor 的 `cg15 rc2` 快照）、`rc3` `async_cause_ip`（已提交指令之后的 `rb0`）、`rc4` `async_src_frame`（本次源集合）、`rc5` `async_src_pending`（原始 pending 汇总）、`rc14` `async_switch_run_mode`（RW，复位 2 = supv，同时是**运行模式上限**）、`rc15` `async_excp_vector`（RW，48 位、忽略低 2 位）；`rc6`–`rc13` reserved（访问 ⇒ `CFXREG`）。`rc4`/`rc5` 的位索引 = 源 cfxha，软件写忽略。
- **来源掩码在 monitor**：当前运行模式 monitor（`cfx0`–`cfx3`）的 `cg15 rc2`（`cfx_<monitor>_async_intr_mask`），位 = 源 cfxha、`0` = 允许、`1` = 屏蔽、复位全 1；求值时**按当前运行模式**取该行。源 mask 与 monitor 掩码**互不替代**，异步进入同时受两者约束。
- **逐源判定、一帧多源**：同一指令边界上逐源判定 `(源 pending & ~源 mask) != 0`，且当前运行模式 monitor 的 `cg15 rc2[源 cfxha] == 0`，`TIMER` 还要求 `ENABLE=1`，且**当前运行模式 ≤ `cg15 rc14`**（模式上限，默认 2 ⇒ 不打断 `hypv`）。所有放行源**一次性**进入同一捕获——`rc4` = 这些位的并集、`excp_async_num` 每次进入 +1（与源个数无关）；进入**不清**源 pending、**不改** `rc5`。
- **捕获缓冲**：每次进入**整体覆盖** `rc0`–`rc4`；不因 `rc4 != 0` 拒绝进入或只置 pending，没有"帧活动期"、没有 `frame_valid`、没有软件清 `rc4`。上限或掩码不满足 ⇒ 不进入，源 pending 与 `rc5` 保留、不报错。
- **进入的写入集合**：异步只写 `cg15 rc0`–`rc4` 与 **`cfx_hart` 自己的 `cg5 rc0`–`rc3`**（出口意图），**不写** hart `cg4`；同步进入（含 `trap`）写目标 cfx 的 `cg4 rc0`–`rc5` 与 `cg5 rc0`–`rc3`。返回用 `escape cfxHA`（同步/异步共用，见 `cfx_escape_enter`）；handler 必须在 `escape` 前 ack 已进入的源（`cg16 rc18`），想延后则保持该源 mask 为 1。

### 4.7 浮点原语（`idl/lib/fp.idl`）

浮点原语见 `idl/lib/fp.idl`，语义按 IEEE 754-2019（标志/舍入口径见 `SimRISC-00 §2.3.1`、
`SimRISC-07 §1.3`）。库内两族：**ft（binary32）** 移植自 UDB `spec/std/isa/isa/fp.idl`；
**fo（binary64）** 因 UDB 只有 f32（实测 0 个 f64 函数）而按 IEEE 754-2019 自写，命名与
ft 族同构（`fo_*` 指令级、`is_dp_*` 谓词、`softfloat_*` 原语）。**三处适配**：
① 异常标志写 `rf0[4:0]`（sticky）、舍入模式读 `rf0[33:32]`（不是 `CSR[fcsr]`/`CSR[frm]`）；
② **删掉 NaN-boxing**——SimRISC 的 ft 结果「只写目的低 32 位、高 32 位保持」
（`SimRISC-00 §2.3`），`nan_box`/`check_f_ok` 及其高半检查一并删除；③ 函数名指令级统一
`ft_*`/`fo_*`，`softfloat_*` 原语保留原名。`render.py` 的「已声明函数」扫描面 = 本节代码块
**+ `idl/lib/*.idl`**。

覆盖范围：

- **ft 族**：分类（`is_sp_*`）、转换（`ft_to_i32`/`ft_to_ui32`/`i32_to_ft`/`ui32_to_ft`）、
  算术（`ft_add`/`ft_sub`/`ft_mul`/`ft_div`/`ft_muladd`/`ft_sqrt`）、缩放（`ft_scale`，scaleB）、
  取整（`round_ft_to_integral`）与 softfloat 位操作原语。
- **fo 族**：位操作底座（`packToF64UI`、`softfloat_roundPackToF64`、
  `softfloat_normRoundPackToF64` 及其 `_no_flag` 变体、128/192 位右移粘位、128 位整数开方、
  64 位整型的 `roundToI64`/`roundToUI64` 不置标志版）、分类谓词（`is_dp_*`，与 `is_sp_*`
  同构）、转换（`fo_to_i64`/`fo_to_ui64`/`i64_to_fo`/`ui64_to_fo` 及 `_no_flag`、
  `fo_to_ft`/`ft_to_fo`）、算术（`fo_add`/`fo_sub`/`fo_mul`/`fo_div`/`fo_muladd`/`fo_sqrt`）、
  取整（`round_fo_to_integral`）、缩放（`fo_scale`，scaleB）。64 位前导零复用 ft 族的
  `ft_clz64`（与格式无关，不另立 `fo_clz64`）。
- **取余**：`ft_rem`/`fo_rem`（IEEE 754-2019 remainder：`x − n·y`，n = 最近整数商、平局取偶；
  结果恒精确 ⇒ 不置 NX/OF/UF，`y = ±0`/`x = ±Inf` ⇒ NV 而非 DZ）。

**实现口径差异**（语义仍按 IEEE 754-2019）：① `ft_sqrt` 用精确整数平方根（`ft_isqrt64`）
而非 softfloat 的 32 位倒数平方根近似宏（该近似在 C 里依赖 `uint_fast32_t` 的平台宽度）；
② `ft_muladd` 的 `op` 取反口径也贯穿「加数为 ±Inf / 乘积为 ±0」两条早退路径（UDB 只服务
RISC-V 的 addC）；③ 标志的 tininess 口径统一为「**舍入后**检测」（IEEE 754-2019 §7.5 允许 binary 格式
在舍入前或舍入后二者择一、同一实现须一致；本 ISA 选择舍入后，`SimRISC-07 §1.3`）：非零精确结果按目标精度、以无界指数范围舍入后
严格小于最小正正规数即 tiny；`softfloat_roundPackToF32`/`…F64` 在 `exp < 0` 路径按输入 `exp`/`sig` 与该无界指数舍入是否进位到最小正正规数判 tiny，再以 `roundBits != 0` 置 UF（不按最终打包结果指数域判 tiny，最终结果可为最小正正规数而仍 tiny）；`fo_to_ft` 仍用 `softfloat_roundPackToF32_no_flag`
再**在 fo 侧自判标志**（OF 用同一溢出不等式、UF 取同一无界指数舍入 tiny 且 inexact），因为它的
NX 口径是「转回 fo 后逐位比较无损」而不是 f32 的 `roundBits` 判据；④ 精确转换 `ft_to_fo`/
`i32_to_fo`/`ui32_to_fo` 不带 `RoundingMode` 形参、不经置标志原语（值恒精确 ⇒ 不置任何标志，
`SimRISC-07 §1.2`）；⑤ `fo_mul` 用
`Bits<128>` 加宽乘（`` `* ``）求 106 位精确积、`fo_div` 用 128 位整数除求精确商、`fo_sqrt`
用 128 位整数平方根、`fo_muladd` 在 `Bits<192>` 累加器里精确对齐——都不依赖倒数近似，
避免平台相关近似与二次舍入。

UDB 本身若干转写错误（溢出判据、无符号比较、qNaN 置 NV、负次正规相加丢符号等）未照抄，
逐条记在 `idl/lib/fp.idl` 文件头；fo 族自写时同类位置逐条避开。

## 5. 语法扩展提案

三态：**采纳** / **搁置** / **否决**。判定口径：能用「现有语法 + §4 的新函数」表达 ⇒ 不进本表。

- **采纳：0 条**——本版没有任何语言层扩展（不改 `idlc` 语法/类型系统）。
- **搁置：1 条**——`trap` 的服务号 `immu18` 落到哪个 cfx 寄存器（`excp_cause_info` vs handler 回读指令字）。SEE 只规定 `excp_cause_info` 是「辅助信息」；本版按「写入 `excp_cause_info`（cg4 rc5）」落 `cfx_trap_enter` 的描述，**以 SEE 为准**。这是语义口径、不是语法扩展，故不阻断本版。
- **否决：4 条**（记下以免重复讨论）：
  1. **把 `X[]` 赋成四组寄存器**——`X` 是 RISC-V 的 32 个 `x` 寄存器模型（`x0` 硬编 0）；SimRISC 需要 4×64 且 0 号语义各异 ⇒ 改内建等于改语言。
  2. **加 `@endian(big)` 之类属性**——字节序是**访存函数**的语义，写进 `read_memory`/`write_memory` 即可。
  3. **把 `raise`/`jump` 做成关键字**——UDB 已把它们定义为（内建）函数，SimRISC 只需提供自己的库，无需新语法。
  4. **为 48 位地址新增 `Addr48` 类型**——`Bits<48>` + 位切片已够；新增类型要同步 `idlc` 类型系统。

## 6. `idlc` 复用评估

**结论：只借语法，并在编写期用 `idlc` 做类型检查的 oracle；`idlc` 不进任何门控**（门控是纯 Python，不引入 Ruby 运行期依赖）。

| 评估项 | 结论 | 证据 |
| --- | --- | --- |
| 许可证 | `BSD-3-Clause-Clear`（UDB 根 `LICENSE-BSD-3-Clause-Clear.txt` + idlc gem 自带 `LICENSE`）：可复用/修改/再分发（保留版权与免责声明） | 文件头 `SPDX-License-Identifier: BSD-3-Clause-Clear` |
| 版本 | `idlc` 0.1.8（`Idl::Compiler.version`），来自 UDB 只读参考检出 | `idlc -v` |
| 能否离线 | **能**：运行期无网络系统调用，退出码正常 | `strace -f -e trace=%network` 下 `socket`/`connect` 计数 = 0 |
| 是否绑定 RISC-V CSR / `X[]` | **不绑定**：`X[]` 只是 CLI 在无架构配置时塞的 mock 寄存器组（32 个）；`CSR[]` 仅在 arch 传表时存在；本仓用自己声明的 `rd[]`/`rb[]`/`rf[]`/`ra[]` 数组（§4.2） | 空符号表下 `X[40]` 报 `out of range (< 32)`；本仓库 + operation 拼接后类型检查通过 |
| 语义库是否内含 | **不含**：`raise`/`jump`/`read_memory`/`is_naturally_aligned` 都不在 `idlc` 里，须由本仓 §4 提供 | 空符号表下 `raise(...)` 报 `No symbol raise`；补 §4 后通过 |
| 只借语法/解析器 | 可行：`idl.treetop` + `IdlParser` 只依赖 `treetop`，与 `udb` gem 无耦合。但门控保持纯 Python ⇒ 渲染器只做逐字节搬运，`idlc` 只作编写期 oracle | `render.py`；`idlc compile --root isa` |
| 直接复用 `idlc` 作门控 | **不采纳**：需 Ruby 运行时 + gem 集合，L1 门控成本高；若后续要生成可执行参考模型，再把它作为独立工具（非门控）评估 | 本表 |

### 6.1 实测命令与退出码（编写期 oracle，不进 `Makefile`）

> 「§4 库」= 把 §4.1–§4.6 的 idl 代码块按序拼成一个文件。

| # | 命令 | 实测 rc | 说明 |
| --- | --- | --- | --- |
| 1 | `idlc -v` | 0 | 打印 `IDL Compiler 0.1.8` |
| 2 | `printf 'X[2] = 15;\n' \| idlc tc inst /dev/stdin` | 0 | 类型检查基线 |
| 3 | `printf 'X[2] = 15\n' \| idlc tc inst /dev/stdin` | 1 | 缺分号 ⇒ `SyntaxError` |
| 4 | `printf 'X[40] = 1;\n' \| idlc tc inst /dev/stdin` | 1 | `Array index out of range (< 32)` ⇒ 内建 `X` 只有 32 个 |
| 5 | `printf 'raise(ExceptionCode::Illegal);\n' \| idlc tc inst /dev/stdin` | 1 | `No symbol raise` ⇒ 语义库不在 `idlc` 内 |
| 6 | §4 库 → `idlc compile --root isa` | 0 | 枚举 / 数组声明 / `function` / `builtin function` |
| 7 | §4 库 **+ 各册 `.idl`** 直接拼接 → `idlc compile --root isa` | **1** | `isa` 根**只接受声明**：首个 operation 处 `SyntaxError`（`all.idl:166`）。⇒ 「库进 `isa`、operation 逐条进 `instruction_operation`」才是这套语法的正确拼法（第 8 条），**不是**本仓写法问题 |
| 8 | 逐条 operation → `idlc compile --root instruction_operation` | 0（5/5） | 单条 operation 可独立解析 |
| 9 | Ruby 驱动：§4 库 `compile_file` + `add_global_symbols` → 逐条 operation 注入解码变量 → `type_check` | 0 | 库函数 **16/16**、operation **5/5** 通过（含 `rd[rdHA]` 数组访问、`Bits<128>` 拼接、`raise` 三参） |
| 10 | 负向：把 `read_memory(64, ea)` 改成单参后重跑第 9 条 | 1 | `Wrong number of arguments to 'read_memory'`（期望 2、实得 1）⇒ oracle 可达 FAIL |
| 11 | `strace -f -e trace=%network idlc tc inst …` | 0 | `socket`/`connect` 计数 = **0** ⇒ 离线可跑 |

> 具体命令输出与临时文件属编写期证据，不入库。

## 附录：版本与变更记录

> **发布动作**：把顶部 `-rc` 段去 `-rc` 并补发布日期；`-rc` 段只在确有未发布改动时新开。

### 0.1.1-rc（未发布）

- **浮点下溢 tininess 口径（内容改，版本仍 0.1.1-rc）**：明确 IEEE 754-2019 对 binary 格式允许 tininess 在舍入前或舍入后二者择一、同一实现须一致；本 ISA 与语义库均选择舍入后检测：非零精确结果按目标精度、以无界指数范围舍入后严格小于最小正正规数即 tiny（与最终按目标格式含次正规间距的舍入分离）；语义库按该口径修正 `softfloat_roundPackToF32`/`softfloat_roundPackToF64`/`fo_to_ft` 的 UF 判定。

- **随 SEE 现场寄存器重排同步引用**：`cfx_escape_enter` 的出口意图改为 `cg5 rc0`–`rc3`（`rc0`/`rc1`/`rc2`/`rc3`），同步入口记录/原因字段为 `cg4 rc0`–`rc5`；异步源增加 `UART`（cfxha 61，`cg16` bit32/33）。语义不变，仅寄存器编号与源集合对齐 SEE 0.8.1。

- **语言层位宽与符号派生**：增补字面量（含 `N'sd…`/`'s…`/`0s` 有符号字面量）、拼接与复制、加宽乘 `` `* ``、
  无位宽字面量、语言层 `/`、`%` 的除零与有符号溢出、`for` 迭代与嵌套作用域的规则；二元运算结果宽度与
  「赋值到更窄 `Bits<N>` 取低 N 位」按本项目口径固化（`U04`–`U10` 从「未定义」转「已定义」）。

- **控制流写回**：`jump` 把 `target` 的**完整 64 位**写回 `rb0`（`[63:48]` 保留进位、不强制清 0），取指取低 48 位；`ip()` 不再假定高 16 位为 0（与 `SimRISC-06` 及三执行机一致）。
- **浮点库**：新增 `idl/lib/fp.idl`（ft/binary32 族）；`render.py` 的「已声明函数」扫描面加 `idl/lib/*.idl`（含 `?` 后缀的函数名）。fo/binary64 族同库追加：位操作底座 + 64 位整型转换 + `fo_to_ft`/`ft_to_fo` + `is_dp_*` 谓词；算术 `fo_add`/`fo_sub`/`fo_mul`/`fo_div`/`fo_muladd`/`fo_sqrt`、取整/缩放、以及 `ft_rem`/`fo_rem` 取余；语义库指针同步扩到两族 + 取余。
- **ft 族补正**：f32 舍入原语的 tininess 改「舍入后」检测（IEEE 754-2019，按目标精度、以无界指数范围舍入后判 tiny）；`ft_sqrt`/`round_ft_to_integral` 的类型层缺陷修掉（函数体 type_check 0 例外）；补 `i32_to_fo`/`ui32_to_fo`（精确转换）与 `ft_scale`（scaleB）。
- **异常退出改用出口意图**：`cfx_escape_enter` 改为 `escape cfxHA`（`imms18` 必须 0，SBZ 非零 ⇒ ILLI），从当前 cfx 的 `cg5 rc8`–`rc11` 出口意图返回（`rc8`/`rc9` 恢复模式与 cfx、`rc10` 返回地址、`rc11` 整字恢复目标模式 monitor 的 `cg15 rc3`）；不设帧有效位。目标模式不得升权、目标 cfx 未实现或无 monitor ⇒ 当前 cfx 的 `CFXESC`。同步与异步共用该出口。语义库增「异步捕获」口径：源身份 = 源 cfxha（15/32）、源侧 `cg16 rc16/17/18`（mask/pending/ack，`TIMER` 另有 `rc0 ENABLE`/`rc1 cmp`）、`cfx_hart cg15 rc0`–`rc5` 入口记录 + `rc14/rc15` 配置（`rc14` 兼运行模式上限）、来源掩码在当前运行模式 monitor 的 `cg15 rc3`、逐源判定多源合并、pending 只有 ack 才清、每次进入整体覆盖；异步只写 `cg15 rc0`–`rc4` 与 hart `cg5 rc8`–`rc11`。

### 0.1.0（初版后修订）

- **语义库 v1**：`ip()` 改 `Bits<64>`（高 16 位恒 0），`jump` 只写回 `target[47:0]`；寄存器模型补「按 wyde 写 = 切片赋值」；语义库补 `inner_cfx_code`/`cfx_frame_valid`/`cfx_escape_enter`（异常退出）、`cfx_read`/`cfx_write`（cfx 寄存器访问，权限由 SEE 寄存器表描述）与 `cfx_fence`（无 body）。

### 0.0.1（初版）

- **初版**：确立「`.idl` 为源、spec 块为渲染结果」的方向；语法基线、命名约定、寄存器模型（数组式 + `fo`/`ft` 视图）、语义库（UDB 同名 `read_memory`/`write_memory`/`fetch_memory`/`is_naturally_aligned`、三参 `raise`、`ras_*`、`reservation_*`）、扩展提案（采纳 0 条）与 `idlc` 评估。
