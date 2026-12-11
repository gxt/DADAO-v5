@@ RUN: %llvm_mc --triple=dadao-unknown-elf -filetype=obj %s -o %t
@@ RUN: %llvm_objdump -d --triple=dadao-unknown-elf %t | %FileCheck %s --check-prefix=OBJ
@@ RUN: %llvm_mc --triple=dadao-unknown-elf -filetype=asm %s | %FileCheck %s --check-prefix=ASM
@@ RUN: echo 'trap cfx_uart, 0'  | %llvm_mc --triple=dadao-unknown-elf -filetype=asm > %t.uart
@@ RUN: echo 'trap cfx61, 0'     | %llvm_mc --triple=dadao-unknown-elf -filetype=asm > %t.uart61
@@ RUN: cmp %t.uart %t.uart61
@@ RUN: echo 'trap cfx_time, 0'  | %llvm_mc --triple=dadao-unknown-elf -filetype=asm > %t.time
@@ RUN: echo 'trap cfx62, 0'     | %llvm_mc --triple=dadao-unknown-elf -filetype=asm > %t.time62
@@ RUN: cmp %t.time %t.time62
@@ RUN: echo 'trap cfx_power, 0' | %llvm_mc --triple=dadao-unknown-elf -filetype=asm > %t.power
@@ RUN: echo 'trap cfx63, 0'     | %llvm_mc --triple=dadao-unknown-elf -filetype=asm > %t.power63
@@ RUN: cmp %t.power %t.power63

@@ M20 cfx 编号迁移（m20-spec-002 定版 0.8.1）后的标量别名钉位。
@@ 期望编码独立派生自 contracts/opcodes.yaml（trap op=0x7F、mask=0xFF000000、
@@ immu18[17:0] 此处为 0）与 .tao/contracts/contract-cfx-aliases.md（标量表）：
@@   cfx_uart = 61、cfx_time = 62、cfx_power = 63；33 = cfx_blk，34 归 reserved（无别名）。
@@ 运行期表 contracts/cfx-aliases.txt 由 toolchain/tools/llvm/gen_cfx_alias_table.py 从
@@ spec 投影生成（`make check-cfx-alias-table` 漂移门控）。
@@
@@ 本向量能失败：表里若把 uart/time 换回旧编号、或改动 33=cfx_blk 的绑定 / 给 34 挂上名字，
@@ OBJ/ASM 的期望字节或回显名即不符（见证据脚本的注入）。

@@ --- 61 = cfx_uart -> 0x7F | 61<<18 = 0x7f f4 00 00 ---
@@ OBJ: {{[0-9a-f]+:}} 7f f4 00 00{{.*}}trap cfx_uart, 0
@@ ASM: trap cfx_uart, 0
trap cfx_uart, 0                       @@ @enc 7ff40000
trap cfx61, 0                          @@ 数字形与别名等价（同一编码）

@@ --- 62 = cfx_time -> 0x7F | 62<<18 = 0x7f f8 00 00 ---
@@ OBJ: {{[0-9a-f]+:}} 7f f8 00 00{{.*}}trap cfx_time, 0
@@ ASM: trap cfx_time, 0
trap cfx_time, 0                       @@ @enc 7ff80000
trap cfx62, 0                          @@ 数字形与别名等价（同一编码）

@@ --- 63 = cfx_power -> 0x7F | 63<<18 = 0x7f fc 00 00 ---
@@ OBJ: {{[0-9a-f]+:}} 7f fc 00 00{{.*}}trap cfx_power, 0
@@ ASM: trap cfx_power, 0
trap cfx_power, 0                      @@ @enc 7ffc0000
trap cfx63, 0                          @@ 数字形与别名等价（同一编码）

@@ --- 33 = cfx_blk（cfxha 33 已定名）；34 归 reserved：反汇编回裸 `cfx34` ---
@@ OBJ: {{[0-9a-f]+:}} 7f 84 00 00{{.*}}trap cfx_blk, 0
@@ ASM: trap cfx_blk, 0
trap cfx33, 0                          @@ @enc 7f840000
@@ OBJ: {{[0-9a-f]+:}} 7f 88 00 00{{.*}}trap cfx34, 0
@@ ASM: trap cfx34, 0
trap cfx34, 0                          @@ @enc 7f880000
