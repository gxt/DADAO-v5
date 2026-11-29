# m20-spec-003: Kaiwu-Vast 地址空间重定

**模块**：spec
**项目里程碑**：M20
**依赖**：`m20-spec-002`（已验证）；用户 2026-11-29 裁定（Vast 地址空间重定）+ 三条反馈（SRAM 布局定稿、DMA 尺寸口径、ADR-0043 二选一）+ 一条「可以升版本号」（未指定升哪本/到多少）
**可并行分片**：否（spec/contracts 单写者；同改 `spec/Kaiwu`/`spec/DADAO-12`/`spec/SimRISC-00`/`adr-0043`/`.tao/contracts`/`contracts`）
**预估**：4–8 h
**档位**：大改（规格/几何，复核 ≤60 min）
**状态**：待开始

## 背景

用户 2026-11-29 对 `Kaiwu-Vast` 地址空间作出**几何级重定**（6 条裁定 + 5 条反馈/追加裁定，见下各节）。核心：PA RAM 减半、BootROM 收窄、为 mode monitor 与全部已实现 cfx 配置核内 SRAM、清除模型遗留的旧 Tiny 常量。本任务落 **spec 正文 + `contracts/machine.yaml` 几何 + ADR-0043 就地修订**，不改代码/测试/RTL。

- **版本号**：用户 2026-11-29 原话「可以升版本号」——**只表示同意升**，未指定**升哪本、升到多少**。「`Kaiwu` 0.4.7-rc → 0.5.0、`DADAO-12` 不动」是**主会话的提案，待用户确认**；确认前不得改版本号。

## 范围

- `spec/Kaiwu-测试机运行环境.md`：§1.1 的 `Kaiwu-Vast` 表 + SRAM 内部布局表（见下节）+ 「`power` 不设 SRAM」那句+ §3 的实现范围/cg6 块值口径 + §6 装载语义（首张页表、boot info `ram_size`）+ 册头版本 `0.4.7-rc → 0.5.0` + 文末「版本与变更记录」追加一条（日期 2026-11-29，摘要见「验收标准」）。
- `spec/DADAO-12-SEE-主管系统运行环境.md` §2.1 核内地址空间表与说明（`cfx0 umon` 由「无内部地址空间」改为 64 KiB SRAM；新增各 cfx SRAM 行；pmem 64 KiB → 8 KiB），连带 §3.4 `excp_vector` 初值「无内部 SRAM 者」示例清单，以及 §4.8/§4.9 的 DMA 尺寸口径（见下「DMA 尺寸口径」）。
- `contracts/machine.yaml` 的 `vast` 段（bootrom/ram 几何；新增 sram 条目若 machine.yaml 承载）。
- **契约连带面（纳入本件范围，用户 2026-11-29 定）**：`.tao/contracts/contract-see.md`（§1 的 Vast 几何/cg6 块值、§2 的 DMA `dma_size` 口径）、`contract-elf.md`（§5/§6 Vast BootROM 4 MiB / PA RAM 2 GiB / 入口）、`contract-linux-boot.md`（§2 内存分区 / §4 `ram_size` / §5 首张页表）、`contracts/linux-boot.yaml` 里**凡写 Vast 几何**（PA RAM 2 GiB / BootROM 4 MiB / SRAM 尺寸 / 入口）的，与本件**同一笔改到新几何**。理由：分开改正是一贯在追的漂移。非几何语义问题（启动协议、设备树字段等）**不顺手改**，登记到「待裁定」。
- `.tao/adr/adr-0043-boot-handoff.md`：就地修订（见「与 ADR-0043 的关系」）。
- **不改**：代码、测试（`tests/`）、RTL（`components/chipyard`）、`components/qemu`、`components/gem5` 实现。

**DMA 尺寸口径（用户 2026-11-29 反馈）**：DADAO-12 的 DMA 尺寸**不做额外限制**——删掉「受 64 KiB SRAM 范围约束」这类上限表述，改成「DMA 范围受目标 cfx 的实际 SRAM 几何约束（由 `Kaiwu §1.1` 规定）」；不写死 64 KiB、也不另设独立上限；`CFX_RANGE`（原「CFX 侧地址 + size 超出 64 KiB SRAM 范围」）相应改为「超出目标 cfx 实际 SRAM 范围」。

## 新旧对照表

基址公式（用户已核）：`(cfxha << 42) | 0x3FF_0000_0000`；与现行 hmon/smon/pmem 三处实际基址吻合。

| 项 | 旧（当前 spec §1.1 / DADAO-12 §2.1 / machine.yaml） | 新（2026-11-29 裁定） |
|---|---|---|
| PA RAM | `[0, 2 GiB)`（`0x8000_0000`） | `[0, 1 GiB)`（`0x4000_0000`）；仍只经 PTW 从 partition-0 VA 访问 |
| BootROM | 4 MiB，`0xffff_ffc0_0000`–`0xffff_ffff_ffff`，复位向量 = 末 64 KiB 起点 | **64 KiB**，基址 `0xffff_ffff_0000`（cfxha 63），复位向量 = 起始 |
| umon SRAM（cfx0） | 无内部地址空间 | **64 KiB**，`0x03ff_0000_0000` |
| smon SRAM（cfx2） | 64 KiB，`0x0bff_0000_0000`（不变） | 64 KiB，`0x0bff_0000_0000`（不变） |
| hmon SRAM（cfx3） | 64 KiB，`0x0fff_0000_0000`（不变） | 64 KiB，`0x0fff_0000_0000`（不变） |
| ptw SRAM（cfx4） | 无 SRAM | **8 KiB**，`0x13ff_0000_0000` |
| cache SRAM（cfx5） | 无 SRAM | **8 KiB**，`0x17ff_0000_0000` |
| hart SRAM（cfx15） | 无 SRAM | **8 KiB**，`0x3fff_0000_0000` |
| pmem SRAM（cfx32） | 64 KiB，`0x83ff_0000_0000` | **8 KiB**，`0x83ff_0000_0000`（基址不变、容量减半） |
| uart SRAM（cfx61） | 无 SRAM | **8 KiB**，`0xf7ff_0000_0000` |
| time SRAM（cfx62） | 无 SRAM | **8 KiB**，`0xfbff_0000_0000` |
| power SRAM（cfx63） | 「不设 SRAM」（本机约定） | **8 KiB**，`0xffff_0000_0000` |
| jmon（cfx1） | 无 SRAM | 仍无 SRAM（裁定未列） |
| MemRAS | — | **本件不分配**（Vast 是否设 MemRAS **未定**，见「待裁定」） |

- **测试载体落点按运行模式**：U 态测试 → umon SRAM；S 态 → smon SRAM；H 态 → hmon SRAM。
- **8 KiB cfx SRAM 用途**：主要存放该 cfx 的异常向量处理，向量入口 = 该 SRAM 起始（`DADAO-12 §3.4`）。
- **删除 Vast 的「core-internal 8 MiB 回归窗口」**：该窗口是**模型遗留、非 spec 口径**——`components/chipyard` 的 `WumingVastAddressMap` 继承自 Tiny 的 `sramSize`（8 MiB）与 `appEntry = 0xffff_ff01_0100`，RTL 用 `+loadmem` 把测试体装到 `0xffff_ff01_0100`（见 `components/chipyard/README.md:46/52`、`changelog.md:245`、`tests/ee-vast/power_vast.S:101`）。当前 `spec/Kaiwu §1.1` Vast 表**本就不定义**任何 8 MiB 窗口——本任务只确保 spec 正文**不引入/不引用**该窗口；模型侧清理（`WumingVastAddressMap.sramSize/appEntry`、`+loadmem` 落点）属 chipyard 后续任务，本任务不改 RTL。
- **`0xffff_ff01_0100`（=`0xffffff010100`）清除**：老黄历（M19 前 Tiny 旧应用入口），在 Vast 落在 cfxha 63 段（power），系旧 Tiny 常量误搬进 `WumingVastAddressMap.appEntry`。本任务侧 = spec 正文残留归零（含变更记录历史段注明）+ ADR-0043 `D3` 就地修订；模型侧清除归 chipyard 后续任务。

## SRAM 内部布局（用户 2026-11-29 反馈定稿）

**64 KiB mode SRAM（`0x0000..0x10000`；umon/smon/hmon）**

- `+0x0000` VERSION 8 B；保留至 `+0x0020`；`+0x0020` MAILBOX 8 B；`+0x0030` EXIT_BLOCK 16 B；`+0x0040..+0x07FF` 保留
- `+0x0800` DUMP（2 KiB，`..+0x0FFF`）
- `+0x1000` SIGNATURE（2 KiB，`..+0x17FF`）
- `+0x1800..+0x1FFF` 保留
- `+0x2000` ENTRY / 代码窗口（`..+0xBFFF`，40 KiB）
- `+0xC000` guard_lo（4 KiB，不映射 ⇒ `CFXMEM`）
- `+0xD000` STACK（12 KiB，`..+0xFFFF`，`SP = SRAM_BASE + 0x10000`）

> 布局末尾是 STACK（`..+0xFFFF`）；本件**不分配** MemRAS 区（Vast 是否设 MemRAS 未定，见「待裁定」）。

**8 KiB cfx SRAM（`0x0000..0x2000`；ptw/cache/hart/pmem/uart/time/power）**

- `+0x0000` 异常向量入口（该 cfx 的向量代码）
- `+0x0800` 处理数据
- `+0x1000` 栈（`SP = SRAM_BASE + 0x2000`）
- 各段是否再细分交给该 cfx 的实现/用例，spec 只定这三段。

## 待裁定：Vast 是否设置 MemRAS（**未定，用户 2026-11-29 明确「我还没定」**）

- **状态：未定**。用户 2026-11-29 澄清：**只有 `tests/arch` 的测试不设 MemRAS**；正常运行的程序按各自情况处理。**Vast profile 是否设置 MemRAS 尚未裁定**。
  - **禁止**：在 `DADAO-12`/`SimRISC-00`/`Kaiwu` 或任何 spec 正文写「Vast 不设 MemRAS」，直到用户另行裁定。
- **本件动作**：不写任何 MemRAS 正文；`Kaiwu` 的 Vast 表下只写「本件不分配 MemRAS 区，Vast 是否设 MemRAS 未定」。
- **另挂（不在本件）**：`tests/arch` 的测试约定「测试不设 MemRAS」由 `tests/arch` 侧任务落地；MemRAS 通用文本在 `SimRISC-00 §2.4`（返回地址栈），本件不动。

## 与 ADR-0043 的关系（**用户给了二选一，具体选哪项待确认**）

- **用户原话（2026-11-29）**：「ADR-043 要么就地修订，要么标注作废」——两个选项都开着。**主会话倾向「就地修订」**（理由：决策本身未变、只数字过期），但**未获用户确认**，派单前必须确认。
- **做法**：保留 `D1`–`D12` 结构与决策本身，**只改 `D3` 里过期的入口/几何数字**——
  - `0xffff_ff01_0100` → 现行 Tiny 入口 `0xffff_ff00_2000`（`m19-spec-002` 已定）；
  - 补入 Vast 新几何摘要（BootROM 64 KiB / PA RAM 1 GiB / umon-smon-hmon 64 KiB SRAM + 7 个 8 KiB SRAM / 首张页表按 `spec/Kaiwu §6`）；
  - 在 `## 修订` 小节**追加一条带日期**的修订记录，说明「几何随 M20 `m20-spec-003` 更新；决策本身不变」。
- **不标作废、不重排 D1–D12**；`D1`/`D4`/`D5`/`D6`/`D10` 的旧几何数字保持历史决策原文，由修订记录注明「几何随 M20 更新」即可覆盖。
- **判断依据**：`0xffff_ff01_0100` 是历史残留、非活口径——已被 `m19-spec-002` 的 `0xffff_ff00_2000` 取代，与本任务 Vast 变更无关（本任务不动 Tiny 入口）；本任务对 ADR-0043 的改动**只**是追平过期的几何数字，不改决策语义。

## 验收标准

1. 新旧对照逐条落地：`spec/Kaiwu §1.1`（Vast 表 + SRAM 内部布局表）与 `DADAO-12 §2.1` 表按新几何重写；「`power` 不设 SRAM」删除/改写；boot info `ram_size` 由 `0x8000_0000` → `0x4000_0000`；§6 首张页表/装载语义与 1 GiB PA RAM 一致；§4.8/§4.9 DMA 尺寸改「受目标 cfx 实际 SRAM 几何约束」、不写死 64 KiB、不另设独立上限。
2. MemRAS：**不写任何「Vast 不设 MemRAS」正文**（未定）；`Kaiwu` 的 Vast 表下只写「本件不分配 MemRAS 区，Vast 是否设 MemRAS 未定」；`SimRISC-00 §2.4` 不动。
3. ADR-0043（**待确认方式**）：`D3` 的 `0xffff_ff01_0100` → `0xffff_ff00_2000` + Vast 新几何摘要；`## 修订` 追加带日期记录（「几何随 M20 `m20-spec-003` 更新；决策本身不变」）；不标 Superseded/作废、不重排 D1–D12。
4. 残留归零：`spec/`、`contracts/machine.yaml`、`.tao/contracts/contract-see|contract-elf|contract-linux-boot`、`contracts/linux-boot.yaml`、`adr-0043` 内旧几何（`0xffff_ffc0_0000`/4 MiB Vast BootROM、`0x8000_0000` Vast RAM、pmem 64 KiB Vast、`0xffff_ff01_0100` 作当前入口）命中项**只**落变更记录历史段 / 修订历史。
5. 契约几何一致：`contracts/machine.yaml` 的 `vast` 段 + `contract-see`/`contract-elf`/`contract-linux-boot`/`linux-boot.yaml` 的 Vast 几何与 spec §1.1 Vast 表一致；DMA `dma_size` 口径随「受目标 cfx 实际 SRAM 几何约束」同步。
6. **版本与变更记录**（**待确认目标版本**；用户已同意「可以升」）：`Kaiwu` 册头升号 + 变更记录追加一条（日期 2026-11-29，摘要：Vast 几何重定——PA RAM 1 GiB、BootROM 64 KiB、umon/smon 64 KiB + 7 个 8 KiB SRAM、测试载体按运行模式落位）。
7. 门控真实 rc=0：`check-spec-refs`、`check-spec-changelog`、`check-spec-drift`、`check-manifests-guard`（spec sha256 锁），及改动面相关门控（`check-spec-numbering`/`check-spec-purity`/`check-spec-cite-targets`/`check-spec-codeblocks`）。
8. 证据落运行期证据目录内 `run.sh`（不写运行期路径）；注入→FAIL→`cp`+md5 还原→回绿。

## 约束

独立 worktree（分支 = `m20-spec-003`）；不提交 git；不改 `components/**`/引擎/内核/`tests/**`；术语 bank = 寄存器组；版本：用户已同意「可以升版本号」，**具体目标待确认**；确认前不动版本号。

## 待裁定

1. **非几何语义问题（条件性；若发现则不顺手改）**：本件对 `contract-see`/`contract-elf`/`contract-linux-boot`/`linux-boot.yaml` 只改 Vast 几何。若改到过程中发现**非几何**语义问题（如启动协议、设备树字段），**不顺手改**，逐条登记到本节由用户裁决。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
