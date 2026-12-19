# DADAO 工具链约定规范

> **版本：0.1.0**（2026-12-19）
>
> **定位**：本册规定 DADAO 目标下 LLVM 工具链各工具（`clang` 驱动、`ld.lld`、`llvm-mc` 与集成汇编器 `cc1as`）的默认选项、退出开关与命名约定。汇编语言语法归 `Toolchain-01`；测试机与机型几何归 `Kaiwu`。
>
> **关键词**：MUST / SHOULD / MAY 按 RFC 2119 解释

---

## 1. 范围与约定

- 本册所列默认选项适用于 `dadao` 目标（三元组 `dadao-unknown-elf` 或等价的 `dadao` 架构目标）。
- 用户显式给出的命令行选项优先于本册默认值；本册另有规定的退出开关除外。
- 本册只规定工具默认行为与命名边界；指令编码、ABI 与汇编语法以对应规范册为准。

## 2. `clang` 驱动默认选项

### 2.1 变参诊断

- `clang` 驱动 MUST 默认将 `-Wvarargs`（变参实参或 `va_arg` 类型与默认实参提升不符）视为错误，等价于默认追加 `-Werror=varargs`。
- `-Wno-error=varargs` MUST 作为显式退出开关：用户给出时，`-Wvarargs` 降级为警告。
- 门控与自有源码 MUST NOT 使用 `-Wno-error=varargs` 规避 `-Wvarargs` 告警（零容忍）。

### 2.2 运行时库

- 默认运行时库为 `compiler-rt` builtins：链接时未指定 `-rtlib` 时，驱动 MUST 自动追加独立 builtins archive，其路径与 `-print-libgcc-file-name` 报告的默认路径一致。
- 显式 `-rtlib=libgcc` MUST 作为退出开关：选择后不追加 builtins archive，`-print-libgcc-file-name` 报告 `libgcc.a`。
- 抑制矩阵：`-nostdlib`、`-nodefaultlibs` 与 `-r` MUST 抑制默认 builtins archive 的追加；`-shared` 与 `-nostdlib++` MUST NOT 抑制。

### 2.3 位置无关代码与 TLS

- 默认重定位模型为 `Static`（非 PIC）；`-fPIC` 与 `-fPIE` MUST 被接受并选择 `PIC_` 模型；`-fno-pic` 与 `-fno-PIE` 选择 `Static`。
- `ROPI`、`RWPI`、`ROPI_RWPI` 与 `DynamicNoPIC` MUST 被显式报错拒绝，不得静默降级为 `Static`。
- 非 PIC 编译且未显式给出 `-ftls-model=` 时，驱动 MUST 默认追加 `-ftls-model=local-exec`；显式 `-ftls-model=` MUST 优先。
- `local-exec` 仅允许非 PIC；PIC 编译显式请求 `local-exec` MUST 显式报错；`local-dynamic` 未实现 MUST 显式报错；`initial-exec` 与 `global-dynamic` 有效。

### 2.4 调试信息与 DWARF 格式

- C/C++ 编译在启用调试信息且未显式指定格式时，驱动 MUST 默认追加 `-gdwarf64`。
- 集成汇编器（`cc1as`）路径在启用调试信息且未显式指定格式时 MUST 默认 `-gdwarf64`。
- 显式 `-gdwarf32` MUST 被驱动以目标不支持错误拒绝（无 32 位地址重定位通道）；显式 `-gdwarf64` 保持有效；同时给出 `-gdwarf32` 与 `-gdwarf64` 时按命令行最后一个格式选项生效。

## 3. `ld.lld` 默认选项

### 3.1 重定位记录格式

- DADAO 目标默认使用 `SHT_RELA`（显式 addend）；显式 `-z rel` MUST 报错拒绝。

### 3.2 哈希、绑定与页对齐

- 未给出 `--hash-style` 时默认等价于 `--hash-style=gnu`（只发射 `DT_GNU_HASH`，不发射 SysV `DT_HASH`）。
- 默认绑定时机为 eager（`-z now` 默认开启；PLT 无 lazy resolver）。
- 目标默认页对齐为 64 KiB（`0x10000`），可用 `-z max-page-size` 覆盖；该默认值为目标默认值，不是硬编码不变式。

## 4. 汇编器默认选项

### 4.1 调试信息格式

- `llvm-mc` 对 DADAO 目标在生成汇编级调试信息（`-g`）时 MUST 默认使用 DWARF64。

### 4.2 多寄存器展开

- `llvm-mc` 的 `-multiple-to-single` 选项默认关闭（保持多寄存器指令为单条指令）；启用时 MUST 将多寄存器指令展开为同助记符的单寄存器指令序列。
- 启用 `-multiple-to-single` 时，`rb0` 作基址、偏移寄存器为 `rd0`、偏移寄存器落在被访问寄存器区间内、或 `ldm.*` 基址落在被写入的目的寄存器区间内，MUST 报错拒绝而不得展开。

## 5. 命名约定

### 5.1 四层命名边界

四层命名各司其位，不得互换：

- **项目 / ISA**：`DADAO`（大道）；目标三元组 `dadao-unknown-elf`；上游规范册 `DADAO-11`…`DADAO-23` 与 target/pass 名沿用 `DADAO`。
- **核**：`Wuming`（无名）；生成器 `dadao-wuming`。
- **cfx 寄存器堆**：`Gewu`（格物）；生成器 `dadao-gewu`。
- **整机**：`Kaiwu`（开物）；机型 `tiny` / `vast`；QEMU 机器串 `kaiwu-tiny` / `kaiwu-vast`；机型约定见 `Kaiwu`。

### 5.2 标识与名称约束

- 标识一律小写（如 `kaiwu`、`dadao-wuming`、`dadao-gewu`）。
- 机型名 `tiny` / `vast` 保持原有名称与后缀，不另造机型名。
- 版本号 MUST NOT 进入机器名或机型名；版本由 manifest 与 git 承担。
- 整机、核、cfx 寄存器堆、项目/ISA 四者名称不得互换或互相顶替。
- QEMU 机器串不保留旧名别名；旧名一律失效。

## 附录：版本与变更记录

> **发布动作**：把顶部 `-rc` 段去 `-rc` 并补发布日期，再于其上方新开空 `-rc` 段。

### 0.1.0（2026-12-19）

- 初版：规定 `clang` 驱动默认选项（变参诊断、运行时库、位置无关代码与 TLS、调试信息与 DWARF 格式）、`ld.lld` 默认选项（重定位记录格式、哈希、绑定时机与页对齐）、`llvm-mc` 与集成汇编器默认选项（DWARF64、多寄存器展开默认关闭）与四层命名约定。
