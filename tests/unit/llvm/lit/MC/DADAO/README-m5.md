# M5 L1/L3 向量对照表（`tests/unit/llvm/lit/MC/DADAO/` + `tests/arch/umon/`）

> `TESTCASES-073t`（2026-10-27）：L3 执行向量已由 `tests/unit/llvm/codegen/m5/`（旧路径，现为符号链接）
> 迁至 `tests/arch/umon/`；驱动迁至 `tools/testcases/arch/run_m5_e2e.py`
> （迁移期旧路径薄 wrapper 已于 `TESTCASES-076t` 删除），门控 `make check-arch-smoke`（L2）/
> `make check-arch`（L3）；旧名 `test-semihost` 已于 P6 删除。

> 任务：`TESTCASES-033t`（SEE/HEE + semihosting 向量：L1 MC 编码/往返 + L3 执行；独立 oracle）。
> 规范：`docs/Process-05-里程碑TDD规范.md §2`（L1/L2/L3）、`§3`（一能力一向量）、
> `§4`（期望值**独立派生**）、`§5`（反例门控）、`§6`（落点）。
> 契约：`contracts/opcodes.yaml`（L1 期望编码）、`.tao/contracts/contract-see.md`（cfx 权限）、
> `.tao/contracts/contract-semihosting.md`（服务表/调用约定/停机）、
> `spec/Kaiwu-测试机运行环境.md`。决策：`.tao/adr/adr-0020-see-semihosting.md`、
> `adr-0004`（`R1`/`R3`）。

## 1. L1 MC 向量（编码/往返）— 复用 `LLVM-060t` 产物

M5 的 L1 向量由**前置的 `LLVM-060t` 自带并已接入 `make check-lit`**（`docs/Process-05` 分阶段），
本任务**复用**，不再引入重复文件（DRY）：

| 向量文件 | 能力 | 期望值来源（独立派生） |
|---|---|---|
| `cfx2-trap-escape.s` | `trap` / `escape`（ciii）+ `cfx2rd` / `cfx2rc`（crrr）的编码与**往返**；`cfx_<name>`/`cfxHA` 等价；`cfx_<cfxname>_<regname>` 简写展开；数组寄存器单下标；`escape` 的 imms18≠0 手工字解码为 `<unknown>`（ILLI） | `contracts/opcodes.yaml`（`value`/`mask`/`fields`，行内 `; @enc` + `; OBJ:` 双写）+ `.tao/contracts/contract-cfx-aliases.md`（别名） |
| `cfx2-trap-escape-err.s` | 反例：`escape` 旧第二操作数、`trap` 立即数越界、`cfx2rd` 裸数字/无下标/越界下标 → **硬报错（非零退出）** | `SimRISC-11 §3` + `contracts/opcodes.yaml` |
| `cfx2-escape-frame.s` | `escape cfxHA`（m18-spec-007：只提供 cfxha，imms18=0 SBZ）在各已分配 cfx 上的编码/回显/往返；`cfx_<name>`/`cfxHA` 等价 | `contracts/opcodes.yaml`（`escape_ciii_cfx` legality `imms18 == 0`）+ `SimRISC-11 §3` |
| `cfx2-escape-frame-err.s` | 反例：旧的第二操作数（`0/4/8`、`[excp_cause_ip, …]`、非常量）与尾随记号 → **硬报错（非零退出）**，提示改用 `escape cfxHA` + `cg5 rc10` | `SimRISC-11 §3` / `DADAO-12 §5.1` |
| `cfx-alias-runtime.s` | cfx 别名**运行时表**（`contracts/cfx-aliases.txt`）：默认表名字汇编/反汇编；`DADAO_CFX_ALIAS_FILE` 改名表即时生效（不重建）；`--dadao-cfx-alias=` 优先；缺表 ⇒ 汇编名字硬报错 / 反汇编裸回退 | `contracts/cfx-aliases.txt` + `ADR-0017 D3/D4/D8`（表由 spec 投影）；`LLVM-135t` |
| `cfx2-space-stride.s` | `format=2` **stride 数组**：cg7 `space_{desc,start,size,attr}[N]` 汇编/反汇编（`[5]`⇒rc20、`[15]`⇒rc60/…/63）；连续数组不回归；旧 `format=1` 表兼容；`format=2` 改名 `array` 表数据驱动生效 | `contracts/opcodes.yaml` + `.tao/contracts/contract-cfx-aliases.md`（`4i+K`，`rc = rc-base + N*stride`）+ `contracts/cfx-aliases.txt`；`LLVM-141t` |
| `cfx2-space-stride-err.s` | 反例：cg7 stride 数组下标越界（`space_desc[16]` / `space_size[16]`）⇒ 非零 + `out of range`；无下标 ⇒ 非零 + `single subscript is required` | 同上（count=16、`i=0..15`）；`LLVM-141t` |

- 别名名字是**运行时数据**（`LLVM-135t`）：`share/dadao/cfx-aliases.txt` 由
  `tools/llvm/gen_cfx_alias_table.py` 从 spec 投影生成到 `contracts/cfx-aliases.txt`
  （`make check-cfx-alias-table` 漂移门控；`make install-cfx-aliases` 只拷贝、不重建 LLVM）。
- 独立 oracle：`tests/unit/llvm/lit/MC/DADAO/validate_cfx_vectors.py`（从 `opcodes.yaml` + 别名表
  **独立派生** `@enc`，与行内期望比对；**不调用** `llvm-mc`；`LLVM-135t` 接入 L1
  `make check-cfx-vectors`）。
- 门控：`make check-lit`（含上述三条；`main` 目标在 `Makefile` 中由 `INTEG-016t` 接入）。
- 编码（`contracts/opcodes.yaml`）：`trap` op `0x7F`、`escape` op `0x7E`、`cfx2rd` op `0x7A`、
  `cfx2rc` op `0x7B`，均 `mask=0xFF000000`；`crrr` 字段 `cfxha[23:18] cghb[17:12] rchc[11:6] rdhd[5:0]`，
  `ciii` 字段 `cfxha[23:18] imm18[17:0]`。

## 2. L3 执行向量（`tests/arch/umon/`）— 向量 ↔ 能力 ↔ 期望值来源

承载形态 = **bin**（用户 2026-10-08 M5 范围简化裁定）：`llvm-mc` → `llvm-objcopy -O binary` →
`-kernel` 载入RAM 基址 `the profile ENTRY`（`ADR-0004 D2.3` path B）→ **SEE bootrom**（`-bios`）
在**复位 PC `0xffff_ffff_0000`** 启动、配置 cfx 向量/掩码后 **hypv→user** 跳应用
（`QEMU-047t` / `Machine-01 §2`）。**不经** `ld.lld` 多 TU ELF（ELF 加载归 M6，`ISS-168`）。

| 向量文件 | 类别 | 能力 | 期望值来源（独立派生） |
|---|---|---|---|
| `m5_semi_writec.s` | semihosting | `SYS_WRITEC`(0x03)：写 rb16 处单字符到 semihosting 控制台 | `contract-semihosting §3`（服务表）+ 向量数据字节 `0x41` → 控制台 `"A"` |
| `m5_semi_write0.s` | semihosting | `SYS_WRITE0`(0x04)：写 rb16 处 NUL 结尾串 | `contract-semihosting §3` + 数据字节 `4f 4b 0a 00` → 控制台 `"OK\n"` |
| `m5_semi_write.s` | semihosting | `SYS_OPEN`(0x01, mode 4) + `SYS_WRITE`(0x05)：写宿主文件 | `contract-semihosting §3` + 缓冲字节 `57 58 59 5a` → 文件 `m5_write.txt="WXYZ"` |
| `m5_semi_exit.s` | semihosting | `SYS_EXIT`(0x18)：`{0x20026, code}` 停机、码传 host `$?` | `contract-semihosting §5`（`ADR-0020 D8`）→ `$?=0x43` |
| `m5_semi_exit_extended.s` | semihosting | `SYS_EXIT_EXTENDED`(0x20)：带显式退出码停机 | `contract-semihosting §3/§5` → `$?=0x44` |
| `m5_perm_reserved_illi.s` | permission | 一般 `trap cfx7`（reserved cfxha）⇒ `ILLI` | `contract-see §3`（reserved 6–14/16–31/33–34/35–60 ⇒ ILLI；`DADAO-12 §5`）→ cause `ILLI`(1<<8)，pass token `0x50` |
| `m5_perm_mask_cfxperm.s` | permission | 一般 `trap cfx_jmon`（目标 cfxtrap 源 mask 拒绝）⇒ `CFXPERM` | `contract-see §3` / `DADAO-12 §3/§5`；cfxtrap 权限拒绝 = `CFXPERM`，pass token `0x51` |
| `m5_perm_unimpl_cfxreg.s` | permission | `trap` 到**已分配但本 profile 未实现**的 cfx ⇒ `CFXREG`（载体的编号/写法随 `m20-testcases-006` 迁移） | `contract-see §3`（未实现 cfx ⇒ CFXREG；`DADAO-22 §3`）→ `CFXREG`(1<<2)，pass token `0x52` |
| `m5_perm_badcombo_cfxreg.s` | permission | `cfx2rd cfx_umon, cg6, rc63`（超数量寄存器组合）⇒ `CFXREG` | `contract-see §3`（不存在组合 ⇒ CFXREG；`DADAO-12 §3` `rc≥scratch_regs_num`）→ `CFXREG`，pass token `0x53` |
| `m5_trap_escape.s` | trap | 一般 `trap cfx_umon, 0x0123` 进向量 + bootrom handler `escape` 返回 | `contract-see §4`（cause `CFXTRAP`；`DADAO-12 §5`）→ cause `CFXTRAP`(1)、`escape_num==1`，pass token `0x60` |

**权限反例口径（`ADR-0020 D9`）**：M5 **无 PTBR 权限层** ⇒ `NUPERM/NJPERM/NSPERM/NHPERM`
（`DADAO-12 §2.2`）**不在 M5**；本任务权限反例一律为 **cfx 级**（`ILLI`/`CFXREG`）。
`ILLI`/`CFXREG`/`CFXTRAP` 为 `DADAO-12 §4` monitor 异常原因表的一位（`CID`）。

### 2.1 L3 实际 qemu 命令行

> **历史记录**：M5 当时用 `-M kaiwu-tiny -bios bootrom.bin`；该 Tiny `-bios` 路径已随
> `bootrom_tiny` 资产退役，现行 `check-arch` 走 Vast + step5 BootROM（见下一段）。

逐例一致（`run_m5_e2e.py` 逐例打印真实命令）：

```
.dadao/cross-toolchain/bin/qemu-system-dadao \
    -M kaiwu-tiny \
    -bios .dadao/tests/bootrom/bootrom.bin \
    -kernel <work-dir>/<vector>.bin \
    -semihosting-config enable=on,target=native,chardev=semi \
    -chardev file,id=semi,path=<work-dir>/<vector>.console \
    -display none -nographic \
    -d cpu -D <work-dir>/<vector>.cpu.log
```

- `<bootrom.bin>` = `QEMU-047t` 产物 `.dadao/tests/bootrom/bootrom.bin`，经
  `tools/infra/paths.py::test_artifacts_dir()` 解析（**禁硬编码**）。
- `<vector>.bin` 由**自有工具链** `llvm-mc` + `llvm-objcopy -O binary --only-section=.text` 产生。
- `-chardev file,...` + `chardev=semi`：把 semihosting 控制台（`WRITEC`/`WRITE0`）落到文件供
  比对（`target=native` 无 chardev 时输出到 stderr，不可直接判定）。
- `-d cpu -D <log>`：`run_m5_e2e.py` 用它核 **复位 PC**（首块 `PC: 0000ffffffff0000`）+
  **bootrom 生效**（`CFX00 M0 ... VEC:0000ffffffff0200`）+ **应用在 user 模式**（`MODE: 0`）。
- **`-bios` 必需**：flat bin 无独立入口，复位 PC = ROM 基址；bootrom 完成模式/向量/栈初始化后
  hypv→user 跳应用（`Machine-01 §2`）⇒ 无 `-bios` 则应用不执行。

### 2.2 独立 oracle 与驱动

- 独立 oracle：`tools/testcases/validate_m5_vectors.py` —— 从 `.tao/contracts/contract-semihosting.md §3`
  （服务表）与 `contract-see.md §3`（cfx 权限规则）**独立派生**每个向量的期望（服务号/名称、
  控制台字节、cause id、pass/fail token），并与 `expected.yaml`、向量 `; @m5` 头部、向量源文本
  **三方交叉核对**；**不调用** `llvm-mc`/`llvm-objcopy`/QEMU（无子进程导入）。
- 驱动：`tools/testcases/arch/run_m5_e2e.py`（`make check-arch-smoke` / `check-arch` 调用；
  旧名 `make test-semihost` = 别名；`TESTCASES-073t` 迁入）。逐例输出「名字/期望/实际/退出码」；`--inject` 提供反例自检。

### 2.3 反例门控（可失败性）

`tools/testcases/validate_m5_vectors.py` 可对以下注入**失败**（见
`.work/evidence/TESTCASES-033t/run.sh`）：

1. 改一条期望退出码（`expected.yaml` 或向量 `exit=` 头）⇒ `FAIL`；
2. 改一条**服务号**（向量 `set.zw rd16, wp0, 0x00NN` 与 `@m5 service=` 不一致）⇒ `FAIL`；
3. 改一条**权限期望码**（向量 `set.zw rd12, wp0, 0x00NN` 与 `rule=` 派生的 cause 不一致）⇒ `FAIL`；
4. 改一条服务名 / 控制台数据字节 / cause 名 ⇒ `FAIL`。

`run_m5_e2e.py --inject` 另在内存中翻转一条期望退出码并跑通「FAIL ⇒ 还原 ⇒ 回绿」。
