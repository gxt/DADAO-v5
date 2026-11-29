# m20-spec-003: Kaiwu-Vast 地址空间重定

**模块**：spec
**项目里程碑**：M20
**依赖**：`m20-spec-002`（已验证）；用户 2026-11-29 裁定（Vast 地址空间重定）+ 三条反馈（SRAM 布局定稿、DMA 尺寸口径、ADR-0043 选定就地修订）+ 一条版本号裁定（`Kaiwu` → `0.4.7`）
**可并行分片**：否（spec/contracts 单写者；同改 `spec/Kaiwu`/`spec/DADAO-12`/`spec/SimRISC-00`/`adr-0043`/`.tao/contracts`/`contracts`）
**预估**：4–8 h
**档位**：大改（规格/几何，复核 ≤60 min）
**状态**：已验证

## 背景

用户 2026-11-29 对 `Kaiwu-Vast` 地址空间作出**几何级重定**（6 条裁定 + 5 条反馈/追加裁定，见下各节）。核心：PA RAM 减半、BootROM 收窄、为 mode monitor 与全部已实现 cfx 配置核内 SRAM、清除模型遗留的旧 Tiny 常量。本任务落 **spec 正文 + 契约几何 + ADR-0043 就地修订**，不改代码/测试/RTL；**不含任何 MemRAS 内容**（属 `tests/arch` 测试约定，不进 profile）。

- **版本号（用户 2026-11-29 明确）**：`Kaiwu` `0.4.7-rc` → **`0.4.7`**（去 `-rc`，不跳到 0.5.0）；`DADAO-12` 版本不动。

## 范围

- `spec/Kaiwu-测试机运行环境.md`：§1.1 的 `Kaiwu-Vast` 表 + SRAM 内部布局表（见下节）+ 「`power` 不设 SRAM」那句+ §3 的实现范围/cg6 块值口径 + §6 装载语义（首张页表、boot info `ram_size`）+ 册头版本 `0.4.7-rc → 0.4.7` + 文末「版本与变更记录」追加一条（日期 2026-11-29，摘要见「验收标准」）。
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
- `+0xC000` **STACK（16 KiB，`..+0xFFFF`，`SP = SRAM_BASE + 0x10000`）**
- **不设 guard**（用户 2026-11-29：系统态没有 page fault，guard 无用）

**8 KiB cfx SRAM（`0x0000..0x2000`；ptw/cache/hart/pmem/uart/time/power）**

- `+0x0000` 异常向量入口（该 cfx 的向量代码）
- `+0x0800` 处理数据
- `+0x1000` 栈（`SP = SRAM_BASE + 0x2000`）
- 各段是否再细分交给该 cfx 的实现/用例，spec 只定这三段。

## 测试用 stack 与 MemRAS（用户 2026-11-29 明确，写进 `Kaiwu-Vast` 的测试约定）

- **系统态测试（S/H）**：stack **16 KiB**，放各自 64 KiB mode SRAM 内（见上布局）；**不设 guard**（系统态无 page fault，guard 无用）；**不设 MemRAS**（`ra0.MRPTR` = 0）。
- **用户态测试（U）**：stack **16 MiB**，放用户空间（PA RAM，经页表映射，向下增长）；**MemRAS 紧贴用户 stack 之上，缺省一页 = 64 KiB**，`ra0.MRPTR` 指向该区起点（8 B 对齐）、`ra0.RACNT` 由测试在启用时维护。
- **边界**：以上是 **`tests/arch` 的测试约定**，写在 `Kaiwu-Vast` 的测试机约定小节；**不得写成「Vast profile 不设 MemRAS」这类 profile 级规定**，也不改 `DADAO-12`/`SimRISC-00` 的通用语义。

## 与 ADR-0043 的关系（**用户 2026-11-29 选定：就地修订**）

- **用户裁定（2026-11-29）**：「ADR-0043：就地修订」。保留 `D1`–`D12` 与决策本身，只把过期的入口/几何数字改到现行口径，不标 Superseded/作废。
- **做法**：保留 `D1`–`D12` 结构与决策本身，**只改 `D3` 里过期的入口/几何数字**——
  - `0xffff_ff01_0100` → 现行 Tiny 入口 `0xffff_ff00_2000`（`m19-spec-002` 已定）；
  - 补入 Vast 新几何摘要（BootROM 64 KiB / PA RAM 1 GiB / umon-smon-hmon 64 KiB SRAM + 7 个 8 KiB SRAM / 首张页表按 `spec/Kaiwu §6`）；
  - 在 `## 修订` 小节**追加一条带日期**的修订记录，说明「几何随 M20 `m20-spec-003` 更新；决策本身不变」。
- **不标作废、不重排 D1–D12**；`D1`/`D4`/`D5`/`D6`/`D10` 的旧几何数字保持历史决策原文，由修订记录注明「几何随 M20 更新」即可覆盖。
- **判断依据**：`0xffff_ff01_0100` 是历史残留、非活口径——已被 `m19-spec-002` 的 `0xffff_ff00_2000` 取代，与本任务 Vast 变更无关（本任务不动 Tiny 入口）；本任务对 ADR-0043 的改动**只**是追平过期的几何数字，不改决策语义。

## 验收标准

1. 新旧对照逐条落地：`spec/Kaiwu §1.1`（Vast 表 + SRAM 内部布局表）与 `DADAO-12 §2.1` 表按新几何重写；「`power` 不设 SRAM」删除/改写；boot info `ram_size` 由 `0x8000_0000` → `0x4000_0000`；§6 首张页表/装载语义与 1 GiB PA RAM 一致；§4.8/§4.9 DMA 尺寸改「受目标 cfx 实际 SRAM 几何约束」、不写死 64 KiB、不另设独立上限。
2. 测试约定落 `Kaiwu-Vast`：系统态 stack 16 KiB 且无 guard、无 MemRAS；用户态 stack 16 MiB + MemRAS 64 KiB（用户 stack 之上）；**不得写成 profile 级「Vast 不设 MemRAS」**，`DADAO-12`/`SimRISC-00` 不动。
3. ADR-0043（就地修订，用户已裁）：`D3` 的 `0xffff_ff01_0100` → `0xffff_ff00_2000` + Vast 新几何摘要；`## 修订` 追加带日期记录（「几何随 M20 `m20-spec-003` 更新；决策本身不变」）；不标 Superseded/作废、不重排 D1–D12。
4. 残留归零：`spec/`、`contracts/machine.yaml`、`.tao/contracts/contract-see|contract-elf|contract-linux-boot`、`contracts/linux-boot.yaml` 内旧几何（`0xffff_ffc0_0000`/4 MiB Vast BootROM、`0x8000_0000` Vast RAM、pmem 64 KiB Vast、`0xffff_ff01_0100` 作当前入口）命中项**只**落变更记录历史段 / 修订历史；`adr-0043` 的残留只允许出现在 `## 修订` 与未涉及 Vast 的历史决策条目（`D1/D10/D12`），正文 `D3` 必须已更新。
5. 契约几何一致：`contracts/machine.yaml` 的 `vast` 段 + `contract-see`/`contract-elf`/`contract-linux-boot`/`linux-boot.yaml` 的 Vast 几何与 spec §1.1 Vast 表一致；DMA `dma_size` 口径随「受目标 cfx 实际 SRAM 几何约束」同步。
6. **版本与变更记录**：`Kaiwu` 册头 `0.4.7-rc → 0.4.7` + 变更记录追加一条（日期 2026-11-29，摘要：Vast 几何重定——PA RAM 1 GiB、BootROM 64 KiB、umon/smon 64 KiB + 7 个 8 KiB SRAM、测试载体按运行模式落位）。
7. 门控真实 rc=0：`check-spec-refs`、`check-spec-changelog`、`check-spec-drift`、`check-manifests-guard`（spec sha256 锁），及改动面相关门控（`check-spec-numbering`/`check-spec-purity`/`check-spec-cite-targets`/`check-spec-codeblocks`）。
8. 证据落运行期证据目录内 `run.sh`（不写运行期路径）；注入→FAIL→`cp`+md5 还原→回绿。

## 约束

独立 worktree（分支 = `m20-spec-003`）；不提交 git；不改 `components/**`/引擎/内核/`tests/**`；术语 bank = 寄存器组；版本：`Kaiwu` `0.4.7-rc → 0.4.7`（用户 2026-11-29 明确）；`DADAO-12` 不动。

## 待裁定

1. **非几何语义问题（条件性；若发现则不顺手改）**：本件对 `contract-see`/`contract-elf`/`contract-linux-boot`/`linux-boot.yaml` 只改 Vast 几何。若改到过程中发现**非几何**语义问题（如启动协议、设备树字段），**不顺手改**，逐条登记到本节由用户裁决。
2. **`Kaiwu-Vast` 64 KiB BootROM 的镜像内部布局未定**：任务书只给 BootROM 几何（64 KiB、复位 = 起始），未给 image index table / power / ELF 载荷的偏移与 power 窗口容量；原 `§6`/`§6.1` 的「table@偏移 0、复位代码在末 64 KiB」在 64 KiB 下自相矛盾。本件按「布局由该 profile 的 BootROM 构建约定规定」落地，未冻结新偏移；需后续 BootROM 构建/装载任务定。
3. **`cfx0`（umon）SRAM 的转换口径**：按任务书取 `0x03ff_0000_0000`，落在 `addr[47:42] = 0` 的内存窗口顶部；`DADAO-12 §2.1` 已把该行列为 umon SRAM 并标「测试机约定；位于内存窗口顶部」，`DADAO-12 §2`/`Kaiwu §1` 仍保留「cfx0 无内部空间」。本件按「经 PTW 映射的 VA」写；请确认是否需要为 umon 定义核内旁路。
4. **`contracts/machine.yaml` vast 的能力/模式与正文不一致（非几何）**：正文 `Kaiwu §3`/`§3.2` 说 Vast 实现 `cfx5`（cache）、`§2` 说 Vast 不启用 `jail`；machine.yaml 仍 `cache: false`、`run_modes` 含 `jail`。按「非几何不顺手改」未动。
5. **`DADAO-12 §3` 两处 `cfx_pmem` 章节引用写作 `§4.9`**（实际为 `§4.8`；`§4.9` 是 `cfx_time`）：基线笔误，未在本件范围修正。

## 完成区

**测试结果**：`check-spec-refs`/`check-spec-changelog`/`check-spec-drift`/`check-spec-numbering`/`check-spec-purity`/`check-manifests-guard`/`check-contracts-dir`/`check-knowledge-refs` 逐项 rc=0；另 `check-spec-cite-targets`/`check-spec-codeblocks`/`check-linux-boot-contract` rc=0。证据脚本（运行期证据目录内 `run.sh`）`EVIDENCE: PASS`（PASS=103 / FAIL=0，含 2 路注入→FAIL→`cp`+md5 还原→回绿）。
**修改文件**（10 项 = 9 文件 + 任务书）：`spec/Kaiwu-测试机运行环境.md`、`spec/DADAO-12-SEE-主管系统运行环境.md`、`spec/.manifests.toml`、`.tao/contracts/contract-see.md`、`.tao/contracts/contract-elf.md`、`.tao/contracts/contract-linux-boot.md`、`contracts/linux-boot.yaml`、`contracts/machine.yaml`、`.tao/adr/adr-0043-boot-handoff.md`、`.tao/tasks/spec/m20-spec-003-Vast地址空间重定.md`（任务书）。
**验收结果**：Vast 几何 = BootROM 64 KiB @`0xffff_ffff_0000`（复位=起始）、PA RAM 1 GiB、umon/smon/hmon 64 KiB、ptw/cache/hart/pmem/uart/time/power 各 8 KiB；Kaiwu §1.1 表与 `machine.yaml` 逐项一致；boot info `ram_size` 三处 `0x4000_0000`；DMA 改「受目标 cfx 实际 SRAM 几何」；测试约定（系统态 16 KiB、无 guard、无 MemRAS；用户态 16 MiB + 64 KiB MemRAS；载体 U→umon/S→smon/H→hmon）落 §1.1；Kaiwu 册头与附录 `0.4.7`；ADR D3 入口 `0xffff_ff00_2000` + 2026-11-29 修订条；旧几何 live 残留 0（历史段保留）。
**新发现/坑**：① 任务书写「§4.8/§4.9 DMA」，DADAO-12 的 DMA 正文实际在 §4.8（§4.9 = `cfx_time`），按内容落地；② 64 KiB BootROM 下原 §6/§6.1「table@0、复位代码在末 64 KiB」自相矛盾；现有 BootROM 构建器按 `POWER_OFF = size − 0x10000` 会在 64 KiB 时令 table 与 power 重叠，本件只改几何、布局另行规定（待裁定 2），构建器属后续任务；③ `cfx0` umon SRAM 落在内存窗口顶部，已标「测试机约定」并登记待裁定 3；④ machine.yaml vast 的 `cache:false`/`run_modes` 含 `jail` 与正文不一致，登记待裁定 4；⑤ `contract-elf` 的 Tiny raw/入口旧值 `0xffff_ff01_0000/0100` 按 m19-spec-002 一并订正为 `0xffff_ff00_2000`。
**遗留问题**：待裁定 2–5；模型/chipyard 侧 `WumingVastAddressMap.sramSize/appEntry` 与 `+loadmem` 落点清理属后续任务。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 spec/contracts/ADR 与证据脚本；finding 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| S1 `contract-elf` 的 Tiny raw/入口仍写旧值 `0xffff_ff01_0000/0100` | ✅已修 | 改为 raw/入口统一 `0xffff_ff00_2000`、无前置保留字节 | 残留扫描 0；check-contracts-dir rc=0 |
| S2 证据脚本用 `.work` 软链定位仓库根，首轮读到主仓 `master`（全红） | ✅已修 | 改用 `$PWD`/`DADAO_REPO_ROOT` 并校验 `spec/Kaiwu` 存在 | 重跑 `EVIDENCE: PASS`（PASS=103/FAIL=0） |
| S3 `4 MiB` 残留检查误匹配 `64 MiB` | ✅已修 | 断言收窄为 `4 MiB BootROM`/`Vast 4 MiB` | 证据脚本回绿 |

判决：无本件可实现未修 finding；待裁定 2–5 为任务未覆盖的语义/非几何项，已按规则登记。状态 `待验收`。

#### 第 1 轮 reviewer 验收

**判决：Accepted**（下列均为我在 worktree 根、相对路径亲自执行的真实输出）

**重跑记录**
- 12 个门控逐个 `make -s <t>` 后取 `$?`：`check-spec-refs/-changelog/-drift/-numbering/-purity/-cite-targets/-codeblocks`、`check-contracts-dir`、`check-linux-boot-contract`、`check-manifests-guard`、`check-knowledge-refs`、`check-idl-sync` → **rc=0 全绿**。
- 证据脚本：仓库根执行**运行期证据目录内的 `run.sh`**（无参数）→ `rc=0`、`PASS=103 FAIL=0`、`EVIDENCE: PASS`（含其自带 2 路注入→门控 rc=2→`cp -p`+md5 还原→rc=0）。
- **独立注入**：`cp -p spec/Kaiwu…md{,.preinject}`（md5 `afab1fcf…`）→ 把 §1.1 `umon SRAM` 基址改为 `0x04ff_0000_0000` → 重跑**同一**脚本 `rc=1`、`EVIDENCE: FAIL`、FAIL=2（`check-manifests-guard rc=2` + `Kaiwu umon 行 expected=1 actual=0`）→ `cp -p` 还原、md5 复核 `afab1fcf…` 相等、删 `.preinject` → 重跑 `rc=0 / PASS=103` 回绿。全程未用 git checkout/restore。
- sha256 实测 Kaiwu `a8fef971…`、DADAO-12 `fce8615d…` 与 `spec/.manifests.toml` 记载逐字节相等。

**数值逐条（全对）**：PA RAM 1 GiB；BootROM 64 KiB @`0xffff_ffff_0000` 复位=起始；10 个 SRAM（umon/smon/hmon 64 KiB、ptw/cache/hart/pmem/uart/time/power 8 KiB）基址与容量逐项 = 裁定表；64 KiB 布局 `+0x2000–+0xBFFF` 代码、`+0xC000–+0xFFFF` 16 KiB 栈、`SP=base+0x10000`、**无 guard**；8 KiB 布局 `+0` 向量 / `+0x800` 数据 / `+0x1000` 栈、`SP=base+0x2000`；测试约定系统态 16 KiB/无 guard/无 MemRAS、用户态 16 MiB + MemRAS 64 KiB（stack 之上）、载体 U→umon/S→smon/H→hmon；Kaiwu 册头 `0.4.7` + 附录 `### 0.4.7（2026-11-29）`，DADAO-12 仍 `0.8.1`；`machine.yaml` vast `0xFFFF_FFFF_0000`/`0x1_0000`/ram `0x4000_0000`，`reset_pc` 一致。

**残留与范围**：`0xffff_ff01_0100` 在 spec 命中 4 处全在 `## 附录`（行 ≥595）、ADR 1 处在 `## 修订`，契约/`machine.yaml` 0；`2 GiB`/`4 MiB` Vast live=0（`0x8000_0000` 仅 `user` 机型）；全仓无「Vast 不设 MemRAS」类 profile 级表述（grep=0），文末明写「仅为 `tests/arch` 测试约定、不构成 profile 级规定」；`contract-elf` Tiny raw/入口 = `0xffff_ff00_2000`、无前置保留字节，与 `m19-spec-002`（`kernel_base=MAIN_SRAM_BASE+0x2000`、`kernel_reserved=0`）一致。`git status -uall` 10 行 = 完成区声明 9 文件 + 任务书自身，无 `components/**`/`tests/**`/`SimRISC-00`；未提交（`git log -1` = 派单 commit）；任务书无运行期路径（构建树/临时目录/家目录），grep rc=1。

**待裁定 4 条判定**：②64 KiB BootROM 镜像布局 = **真缺口**（原「table@0 + 复位在末 64 KiB」在 64 KiB 下自相矛盾，用户只裁了几何）→ 需裁定；③`cfx0` umon = **真冲突、非已有明文**——实测 `0x03ff_0000_0000` 的 `addr[47:42]=0`，`DADAO-12 §2.1` 同段并存「不属于任何 cfx 的内部空间」与新表行，`Kaiwu §1:15`「cfx0 没有内部空间」vs 同节 §1:22「核内空间含 umon 64 KiB」，全 spec 无旁路/窗口顶部规定（`grep 内存窗口顶部|旁路` 仅命中本件新增句）⇒ 需用户裁访问口径，engineer 未自造旁路是对的；④machine.yaml `cache:false`/`run_modes` 含 `jail` **不需新裁定**（正文已有用户 2026-11-20「cfx5 由 Vast 实现」与 `§2`「jail 不启用」），属任务书明令的「非几何不顺手改」、登记合规，建议 architect 按既有裁定收尾；⑤节号笔误 **不需裁定**，且登记位置写错——两处实为 **`spec/Kaiwu §3` 第 155/171 行** 的 `[DADAO-12 §4.9 cfx_pmem …]`（`grep '§4.9'` 在 DADAO-12 只命中附录，`§3` 无该引用）。

**Finding（文档级，不阻断，交 architect 收尾）**：F1 `Kaiwu §3:155/171` 引用节号应 `§4.9→§4.8`（基线既有，本件只改了 169 行同源引用）；F2 `Kaiwu §1:15` 与 §1.1 umon 行自相矛盾（已由待裁定③披露，随该裁定一并处置）；F3 ADR-0043 `D1/D10/D12` 仍留 4 MiB/2 GiB——按任务书「与 ADR-0043 的关系」明令保留、`## 修订` 2026-11-29 条已覆盖，但与验收标准 4「`adr-0043` 残留只落历史段」字面冲突（任务书内部口径不一），按专门条款判合规；F4 `contract-see §2`/`contract-elf` 仍写 `Kaiwu-Tiny` BootROM 64 KiB（spec 已定 8 KiB），基线漂移、非本件 Vast 范围；F5 完成区「修改文件」9 vs 实测 10（差 = 任务书自身）。

**约束核验**：独立 worktree/分支 `m20-spec-003`、未提交 ✅；未改 `components/**`/`tests/**`/引擎 ✅；术语无「银行」（`check-spec-purity` rc=0）✅；`DADAO-12` 版本未动 ✅；写入本记录后已重跑 `check-knowledge-refs` rc=0。
