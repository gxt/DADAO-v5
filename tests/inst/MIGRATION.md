# `tests/inst/` 载体模型（汇编 + 宏）

> 迁移期的逐任务台账已按「审计链只留 `.tao/archive/`」移出本文件；这里只记现行模型与
> 仍然生效的判据。

## 目标

每条操作码的测试可读、可审、可三方差分：YAML 退出，载体为 `.S` + 宏，期望值内联。

- 一个 id 一个文件；一个文件一个 ELF；失败点号 = 用例序号（退出码 `0x01`–`0x7F`，
  异常例见 `sdd/spec/Kaiwu`）。
- 索引唯一真源是 `tests/inst.yaml`；覆盖矩阵见 `tests/inst/inventory.md`。

## 大类（= SimRISC 册）

| 目录 | SimRISC 册 | id 数 |
|---|---|---|
| `01-load-store/` | 01 取数存数 | 38（单元素 19 + `ldm`/`stm` 19） |
| `02-reg-copy/` | 02 寄存器复制 | 16 |
| `03-wyde-imm/` | 03 16 位立即数操作 | 8 |
| `04-arith-logic-octa/` | 04 64 位数据运算 | 60 |
| `05-arith-addr/` | 05 64 位地址运算 | 5 |
| `06-control-flow/` | 06 控制流 | 15 |
| `07-floating-point/` | 07 浮点运算 | 44 |
| `08-arith-logic-tetra/` | 08 32 位数据运算 | 16 |
| `09-arith-logic-wyde/` | 09 16 位数据运算 | 16 |
| `10-arith-logic-byte/` | 10 8 位数据运算 | 16 |
| `11-cfx/` | 11 核芯功能扩展 | 29 |
| `12-misc/` | 12 其它指令 | 28（`lr`/`sc` 24 + `swym`/`ct*` 4） |

id 总数以 `sdd/data/opcodes.yaml` 为唯一真源；非 id 载体登记在 `00-isa-design`，
不计入册计数。

## 文件与用例

- 文件名 = `<id>.S`（id 已含 format 与 bank，不重复写，如 `ld.o_rrii_rd.S`）。
- 目录不按 bank 再分层。
- 一行一个用例，期望值内联；用例分类为 encoding / legality / semantic / boundary /
  overlap。
- 故障例按链式合并：异常码由落点按期望 one-hot 核对，成败由「匹配则跳下一例 /
  不匹配则 `SYS_EXIT(点号)`」表达。

## 宏作用域

- 跨册宏（≥2 个册使用）放 `tests/inst/macros/inst_test.inc`；
- 册专用宏放 `tests/inst/<册>/<册>.inc`；
- 单文件专用宏直接写在该 `.S` 内。
- 死宏必须为 0（`check-inst-macro-scope`）。

## 链接与运行

- 全部册共用 `tests/ee-tiny/tests_inst_tiny.lds`；段上限由 `ASSERT` 钉住。
- 结果缓冲与 `SYS_EXIT` 参数块在运行期写、不进镜像。
- 三方（chipyard / QEMU / gem5）比较逐字节签名流，而不只比退出码。

## 期望值

- 期望值独立派生自 `sdd/spec/` 与 `sdd/contracts/`，不从 LLVM 汇编输出或任一引擎的运行结果
  反推。
- 绝对常量可由汇编器折进指令立即数；标签差在立即数里会被折成 0，因此链接期常量一律
  写 `ENTRY + <字面偏移>`，不得用标签算术造立即数。

## YAML 退役

`tests/inst/` 下的 `*.yaml` 载体已全部退役；索引只认 `tests/inst.yaml` 与
`tests/inst/**/*.S`。迁移期的分片合并协议（`.fragments/*.inst.fragment`）只用于历史上
并行任务，不再作为现行入口。

## 指针

- 字段规范与类别/故障词表：`tests/inst/schema.md`
- 覆盖矩阵：`tests/inst/inventory.md`
- 索引与门控：`tests/inst.yaml`、`check-tests-index`、`check-inst-asm`
- 迁移历史：`.tao/archive/`
