# 合约编写规范

Agent 不能直接读 sdd/spec/——它面向人类、存在歧义，需要归一化投影成精确的合约文档。

## 合约文件组织

| 文件 | 内容 | 状态 |
|------|------|------|
| `contract-isa.md` | 每条指令的编码、语义、异常，用 § 编号引用 sdd/spec/ | 现行 |
| `contract-fp.md` | 浮点（`scope: fp`，60 条）语义、FCSR 环境、合法性，引用 SimRISC-00/01/02/03/07 | 现行 |
| `contract-abi.md` | 调用约定：参数寄存器、返回值、栈对齐 | 现行 |
| `contract-elf.md` | ELF 格式：machine ID、重定位类型、endian | 现行 |
| `contract-asm-list.md` | 指令全表（由 `toolchain/tools/llvm/gen_asm_list.py` 机械生成，无来源头） | 现行（生成投影） |
| `contract-cfx-aliases.md` | cfx 别名表（由 `sdd/tools/gen_cfx_aliases.py` 机械生成，无来源头） | 现行（生成投影） |
| `contract-asm.md` | 汇编语言（`sdd/spec/Toolchain-01`）的叙述合约 | 现行 |
| `contract-sbi.md` | 系统二进制接口功能表（`sdd/spec/DADAO-22`） | **deferred**（无 M2/M3 消费方：M3 codegen 为 freestanding 单 TU，无 syscall/异常/MMU，未冻结后果可控；上游 `sdd/spec/DADAO-12/22` 已存在，补齐不需新造正文；归属 M3+，触发：SBI/SEE 消费方落地（如 OS→LFS 引入 syscall）时须先补齐再实现） |
| `contract-exception.md` | 系统态异常模型（`sdd/spec/DADAO-13/23`） | **deferred**（无 M2/M3 消费方：M3 codegen 为 freestanding 单 TU，无 syscall/异常/MMU，未冻结后果可控；上游 `sdd/spec/DADAO-13/23` 已存在，补齐不需新造正文；归属 M3+，触发：系统态异常/HBI 消费方落地时须先补齐再实现） |
| `contract-mmu.md` | 地址转换模型（`sdd/spec/DADAO-12`） | **deferred**（无 M2/M3 消费方：M3 codegen 为 freestanding 单 TU，无 syscall/异常/MMU，未冻结后果可控；上游 `sdd/spec/DADAO-12`（「虚实地址转换」）已存在，补齐不需新造正文；归属 M3+，触发：MMU/地址转换消费方落地时须先补齐再实现） |

> **deferred** 项为**已登记、暂不落盘**的叙述合约（决策 8：缺失即登记，不臆造；理由与触发的完整口径见上表 `deferred` 各行）。

## 合约写法要点

- 每条指令独立一个 § 编号
- 编码字段用精确 bit 范围描述：`op[7:0]`、`ha[5:0]`
- 语义用伪代码或自然语言描述，不引用实现代码
- 异常条件用 if-then 明确列出（ILLI/MALIGN/UNDI 等）
- 每个规范性断言标注来源 sdd/spec/ 章节（如 `[SimRISC-01 §存取RD寄存器]`）
- 附录放完整 opcode 表

## 版本管理

- 合约版本号与对应 sdd/spec/ 文档一致（如 SimRISC 0.5.4）；机械生成的 `contract-asm-list.md`/`contract-cfx-aliases.md` 无来源头，不参与版本表
- sdd/spec/ 更新后重算投影并过漂移门控（轻量修订流程，**不强制记 ADR**；仅「多方案取舍 / 外部契约 / 取向改变」才记，见 `sdd/spec/README.md`「规范修订流程」）
- 合约与 sdd/spec/ 冲突时阻断实现，按上述轻量修订流程对齐，不得由实现自行选择
