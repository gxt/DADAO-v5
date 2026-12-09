# ADR-0043: 启动、power/hmon 分层与 SEE 交接

**状态**：Accepted（rev. 2026-11-02: `D1`/`D2`/`D3`/`D10`/`D12` 按 Tiny/Node 两 profile 就地修订；rev. 2026-11-05: `D10`/`D11`/`D12` 首张页表改低地址线性映射、cfxha 重编号同步；rev. 2026-11-10: `D2`/`D3`/`D14` 按「hmon 编入 BootROM、power 搬运」契约就地修订；rev. 2026-11-10: `D3` 就地修订——Tiny 增加 `power → hmon` 移交链，见 `## 修订`；rev. 2026-11-29: `D3` 的 Vast 几何随 M20 更新，决策本身不变；rev. 2026-12-09: `D1`/`D2`/`D3` 删除镜像段表、改构建期段常量，见 `## 修订`）
**日期**：2026-10-30
**接受日期**：2026-10-31
**关联**：ADR-0039（PTBR/PTW）、ADR-0040（PTE）、ADR-0042（cfx_pmem）、ADR-0045（权限）；`spec/DADAO-12` §1/§2

## Context（背景）

复位后 PTW 关闭，pmem 还没有页表；启动路径不能直通 pmem。系统只有一份非易失 BootROM（cfx_power），hmon/smon 只有 SRAM；需要明确 power/hmon/smon 的分层、唯一 BootROM、启动 hart、镜像格式、第一张页表和交接方式。

## Decision（决策）

- **D1 唯一 BootROM（大小由平台 profile 规定；2026-12-09 几何更新）**：非易失启动源只有 `cfx_power`（cfx63）的 BootROM；hmon 没有独立 ROM。BootROM 自 `2^48` 向下，大小由平台规范规定：`Kaiwu-Tiny` 为 **8 KiB**（`0xffff_ffff_0000`–`0xffff_ffff_1fff`）、`Kaiwu-Vast` 为 **64 KiB**（`0xffff_ffff_0000`–`0xffff_ffff_ffff`）；复位向量两 profile 均为各自 BootROM 起始 `0xffff_ffff_0000`。`power` 不设 SRAM 属**本机约定**（非架构禁令）。
- **D2 BootROM 布局（2026-12-09 修订：无段表、构建期段常量）**：两个 profile 的 BootROM 镜像均为 **flat 段的顺序拼接**，按 **8 字节对齐**，不含段表、不冻结镜像内偏移与段大小。`Kaiwu-Tiny` = `power` 启动 stub + `hmon` 源段；`Kaiwu-Vast` = `power` + `hmon` + `smon`。各段由 `objcopy` 等工具从链接产物导出为无 ELF 头的 flat binary；段偏移与段大小由构建器计算并以 `--defsym` / 生成的常量头写入加载代码（power 取 hmon 段常量，hmon 取 smon 段常量），运行期不解析任何表或镜像头。镜像总量受 BootROM 容量约束，超限即构建失败（不截断）。`trap cfx_hmon, 0x30001` 的移交 magic 同为构建期常量。`Kaiwu-Tiny` 的 hmon 源段链接在 `0x0fff_0000_0000`、段首即 hmon 入口。
- **D3 镜像加载**：`Kaiwu-Vast` 下 power 按构建期段常量把 `hmon` flat 段复制到 hmon SRAM；hmon 配好权限后按构建期段常量把 `smon` flat 段复制到 smon SRAM；smon 再按需加载设备服务。Power 的 SRAM 由平台规范规定（`Kaiwu-Tiny` 不设；`Kaiwu-Vast` 设 8 KiB，见下），复制循环只用寄存器/无栈。`Kaiwu-Tiny`（**2026-11-10 第二次修订**）：hmon 的代码/数据**编入 BootROM 固定固件**，power 按构建期段常量**复制**到 hmon SRAM（`0x0fff_0000_0000`），再 `trap cfx3` 移交；hmon 配置后 `escape` 回 power stub，power 跳固定应用入口 `0xffff_ff00_2000`。**宿主 loader 只装应用**（`PT_LOAD` 只允许落 SRAM；不得向 BootROM 下发段），应用的 `crt`/启动 stub 随之位于 SRAM。`Kaiwu-Vast` 现行几何（2026-11-29 随 M20 更新）：BootROM 64 KiB（`0xffff_ffff_0000`–`0xffff_ffff_ffff`，复位向量 = 起始）、PA RAM 1 GiB（`[0, 0x4000_0000)`）、umon/smon/hmon 各 64 KiB SRAM（`0x03ff_0000_0000`/`0x0bff_0000_0000`/`0x0fff_0000_0000`）、ptw/cache/hart/pmem/uart/time/power 各 8 KiB SRAM（`0x13ff_...`/`0x17ff_...`/`0x3fff_...`/`0x83ff_...`/`0xf7ff_...`/`0xfbff_...`/`0xffff_...`）、power SRAM `0xffff_0000_0000`；首张页表按 `spec/Kaiwu §6`（内核窗口基址起 1 个 512 MiB 超页）。
- **D4 hmon SRAM**：hmon SRAM 固定 64 KiB，起始 `0x0fff_0000_0000`；H-mode 异常向量默认等于该起始地址；hmon 入口自己设置 `rbsp`。
- **D5 smon SRAM**：smon SRAM 64 KiB，起始 `0x0bff_0000_0000`；S-mode 异常向量默认等于该起始地址；smon 入口自己设置 `rbsp`。
- **D6 umon/jmon**：umon 无 SRAM，异常向量 `0x03ff_0000_0000`；jmon 当前不配 SRAM/代码，向量 `0x07ff_0000_0000`；当前不启用 U/J 异常处理代码。
- **D7 启动 hart**：当前单 hart，固定 hart0；多 hart 以后用 `boot_hart_id` 硬件选择，非 boot hart 保持 reset。
- **D8 power→hmon**：power 设置 hmon 的 H-mode 向量、权限和 `BOOT_HMON_MAGIC`，执行 `trap cfx_hmon, BOOT_HMON_MAGIC`；hmon 入口检查 `CFXTRAP` + magic，否则按普通异常处理。hmon 不依赖 pmem/PTW。
- **D9 hmon→smon**：hmon 设置 smon 的 S-mode 向量、栈由 smon 自己设置、开放所有运行期 cfx 权限（pmem/ptw/cache/uart/time/hart/llc/设备），不开放 hmon/power；执行 `trap cfx_smon, BOOT_SMON_MAGIC`。smon 入口检查 magic。
- **D10 第一张页表**：smon 用 cfx_pmem SRAM + DMA 把 64 KiB 全零页表页写到 PA 0（PTBR=0），在 L1 index `0`–`3` 写 4 个 512 MiB 超页 PTE：`VA [0, 2 GiB) → PA [0, 2 GiB)`；每项 `H=1,S=1,U=J=0,R=W=X=1,P=1,SP=1,A=D=1`（A/D 硬件维护）、`SPF=0xFF`。
- **D11 PTW 开启**：smon 写 `cfx_ptw_ptbr=0`，再置 `cfx_ptw_enable=1`；写不隐含 TLB invalidate，TLB 复位为空；随后用 `VA 0` 验证读写 PA 0。
- **D12 内核空间**：第一张页表为**低地址线性映射**（`VA [0, 2 GiB)` → PA `[0, 2 GiB)`，4 个 512 MiB 超页），使启动期可直接以低 VA 取指/访存；内核高半区与用户空间划分**后置**（不属第一版页表）。`Kaiwu-Tiny` 不设内核空间与页表。
- **D13 分层/交接**：hmon 保留所有权、H-mode 异常、cg3、reset/撤销；smon 获得运行期资源管理；启动后 cfx_pmem 交 smon；hmon 不保留 DMA 启动权；poweroff/reset 由 smon 通过 hmon 的 trap 服务完成。
- **D14 park**：**`Kaiwu-Vast`**：power 在 trap smon 后进入 BootROM park/复位等待；hmon 在 trap smon 后进入 H-mode park/异常等待。**`Kaiwu-Tiny`（2026-11-10 修订）**：power 在 `trap hmon` 后**不 park**——hmon 处理完装载移交的 `CFXTRAP` 后用 `escape` 返回 power stub，power 随即跳应用入口（`§6.2` 步骤 7–8）。
- **D15 权限模型**：按 ADR-0045 两轴模型；trap 进入目标 cfx 时自动保存并屏蔽 `global_cfx_intr_mask`，escape 恢复；本 ADR 不重复寄存器细节。

## Rationale（理由）

唯一 BootROM 保持启动源单一；power 只负责最小加载/授权；hmon 最小化，smon 负责页表、PTW 和设备。flat 段由工具链导出，段定位由构建期常量给出，运行期不做表解析；首张页表覆盖启动窗口所需的最小映射（现行几何见 `D3`）。

## Consequences（影响）

- BootROM 大小与各 cfx 的 SRAM 几何由平台 profile 规定（现行 `Kaiwu-Vast` 几何见 `D3` 与 `spec/Kaiwu §1.1`）；各 monitor 的 SRAM 与异常向量初值需同步地址表。
- flat 段导出/8 字节对齐/构建期段常量需要工具链与 BootROM 构建器支持；Tiny 的应用由宿主 loader 直接按 `PT_LOAD` 装入 SRAM。
- smon 需要 cfx_pmem DMA、cfx_ptw 寄存器、PTBR/PTW 初始化；hmon 需 trap magic/权限设置。
- `frame_active`、异步重入同 cfx、jmon 代码、用户态测试仍后置。

## 状态说明

已确认：唯一 BootROM（大小由平台 profile 规定）、power 不设 SRAM（本机约定）、hmon/smon 64 KiB、镜像复制链、trap magic、页表/PTW、首张页表（低地址线性映射）、park。帧管理、异步重入、jmon、用户态测试未定。

**接受记录**：用户 2026-10-31 确认 D1–D15 已讨论，ADR 转 `Accepted`；帧管理、异步重入、jmon、用户态测试仍不在本 ADR 范围。

## 修订

**rev. 2026-11-02（用户 2026-11-02 逐条确认，`SPEC-183t`）**：按 `Kaiwu-Tiny` / `Kaiwu-Node` 两 profile 就地修订启动与装载口径。

- `D1`：BootROM 大小由平台 profile 规定（Tiny 64 KiB / Node 4 MiB），复位向量均为 `0xffff_ffff_0000`（末 64 KiB 起点）；「power 不设 SRAM」改为**本机约定**（非架构禁令）。
- `D2`：Vast 为「表 + ELF + 末 64 KiB 复位代码」；Tiny 为「power + hmon + 保留区 + 表」的固定固件布局（2026-11-10 修订）。
- `D3`：`Kaiwu-Tiny` 有 power→hmon 复制链；宿主只装应用段（SRAM），BootROM 为固定固件（2026-11-10 修订）。
- `D10`/`D12`：Node 第一张页表改为 L1 4 个 512 MiB 超页覆盖 PA `[0, 2 GiB)`，`SPF=0xFF`；`D11` 的 PTBR/PTW 开启与验证不变。
- **用户原话（经主会话转达）**：「Node：BootROM 4 MiB `0xffff_ffc0_0000`..、复位 `0xffff_ffff_0000`；PA RAM 2 GiB；hmon 建 L1 4×512 MiB 超页、`SPF=0xFF`、PTW/hypv；smon 路径保留」「不做双映射；不保留旧 Machine-01 几何」「用户已逐条确认 ADR-0004/0039/0040/0043 四项修订」；逐条口径见 `.tao/tasks/spec/`.tao/archive/M11/spec/SPEC-183t-Machine-v5-Tiny-Node规范收口.md`（归档不改名）`。
- **流程说明**：本次为经用户逐条确认的**就地修订**（`Process-03` 一般规则为「决策变更时新增 ADR 或标注 `Superseded`」，此处为经授权的例外；`**状态**` 行已标 `rev. 2026-11-02`）。

**rev. 2026-11-05（`INTEG-053t`）**：cfxha 重编号与作用域统一，`D10` 的 cfx_pmem 引用按现行 `spec/DADAO-12 §1` 解析（`cfx_pmem` = cfxha 32、SRAM 核内基址 `0x83ff_0000_0000`）；该次修订不改页表/PTW/交接语义与地址几何。

**rev. 2026-11-05（`SPEC-184t`，用户 2026-11-05 裁定 A「就地修订」）**：首张页表口径订正为**低地址线性映射**。

- `D10`：L1 index `0`–`3` 四个 512 MiB 超页、`VA [0, 2 GiB) → PA [0, 2 GiB)`、`PTBR=0`、`H=1`/`S=1`/`U=J=0`/`A=D=1`/`SPF=0xFF`（旧高地址窗口作废）。
- `D11`：PTW 开启流程不变，验证改为用 `VA 0` 读写 PA 0。
- `D12`：第一张表为低地址线性映射；内核高半区/用户空间划分后置。
- **用户原话（经主会话转达）**：「ADR **A 就地修订**：ADR-0043 D10/D11/D12 + ADR-0039/0040 平台口径；每册 rev. 2026-11-05；不新立 ADR。」
- **流程说明**：经用户授权的**就地修订**（`Process-03` 一般规则为新增 ADR 或标 `Superseded`），不保留与现行 spec 冲突的旧数字；不新立 ADR。

- **2026-11-10（用户裁定「ADR0043原地修订」）**：`D3` 的 `Kaiwu-Tiny` 由「无 power→hmon 复制链、stub 直接跳应用」改为「有 `power → hmon` 移交链（cfx63 → cfx3），hmon 显式写 `excp_vector` 后 `escape` 回 stub」；其余 decision（D1/D2/D4–D12）不变。依据：`spec/Kaiwu §1.1/§1.2/§2/§5` 的 Tiny hmon 修订（`m12-spec-002`）。

- **2026-11-10（用户裁定「ADR-0043就地修订」，第二次）**：`D2`/`D3`/`D14` 三条按 `Kaiwu §6.1/§6.2` 的 Tiny hmon 装载契约就地修订——
  Tiny 的 64 KiB BootROM 为固定固件（power 8 KiB + hmon 8 KiB + 保留 40 KiB + 表 8 KiB，表与 Vast 同格式）；
  hmon 由 power 从 BootROM 复制到 hmon SRAM，宿主只装应用（`crt` 随之落 SRAM，入口固定 `0xffff_ff01_0100`）；
  power 在 `trap hmon` 后不 park，hmon `escape` 回 stub 后 power 跳应用入口。其余 decision 不变。

- **2026-11-29（几何随 M20 `m20-spec-003` 更新；决策本身不变）**：`D3` 的 Tiny 应用入口 `0xffff_ff01_0100` → `0xffff_ff00_2000`；补入 `Kaiwu-Vast` 现行几何（BootROM 64 KiB、PA RAM 1 GiB、umon/smon/hmon 64 KiB SRAM + 7 个 8 KiB SRAM、首张页表按 `spec/Kaiwu §6`）。`D1`/`D4`/`D5`/`D6`/`D10` 的旧几何数字保留为历史决策原文，以本条覆盖；不标作废、不重排既有 `D1`–`D15`。

- **2026-12-09（用户裁定：删除镜像段表、改构建期段常量）**：`D1`/`D2`/`D3` 就地修订，其余 decision 不变。
  - `D1`：几何改为现行值——`Kaiwu-Tiny` 8 KiB（`0xffff_ffff_0000`–`0xffff_ffff_1fff`）、`Kaiwu-Vast` 64 KiB（`0xffff_ffff_0000`–`0xffff_ffff_ffff`），复位向量均为各自起始；「power 不设 SRAM」的本机约定不变。
  - `D2`：删除镜像段表与固定段偏移/段大小；镜像改为 `power` + `hmon`（+Vast `smon`）flat 段按 8 字节对齐顺序拼接；段偏移/大小由构建器计算并以 `--defsym`/常量头写入加载代码，运行期不解析表；`trap cfx_hmon, 0x30001` 的移交 magic 改记构建期常量。
  - `D3`：power/hmon 的复制对象由 ELF 改为 flat 段，复制长度取构建期段常量；Tiny 的 hmon 段同样按构建期常量复制。
  - 理由：段表只为定位，与镜像同源且增加运行期解析与一致性校验；构建期常量把定位前移到构建器，运行期只读常量。
  - 被否方案：保留段表（需表校验与双份真值）、冻结固定偏移（改布局即改规范常量，脆弱）。
