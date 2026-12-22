# MEMORY — DADAO-v5 入口页（指针 + 反套用清单 + 权威文档地图）

> **维护规则**：本页只承载三样——① **入口指针**（导航）；② **DADAO 反套用清单**（与主流 ISA 的硬差异，防止 AI 用其他 ISA 经验补全）；③ **权威文档地图**（职责、读取顺序、冲突处置）。**不复述规范正文**；正文以 `sdd/spec/`、`sdd/data/`/`sdd/contracts/`、`.tao/adr/` 为准，复制必漂移。
>
> **`discussing.md` 只记未裁决项（用户 2026-11-19）**：已裁决的内容该迁到其它文档或 `docs/DDLN/` 的立即转移，没有保留价值的直接删除；裁决落定后不得留在 `discussing.md` 里堆积。

## 当前交接（滚动；每次会话切换时更新，≤12 行）

- **进度入口**：M1–M24 已归档（回顾与关闭 issue 快照见 `.tao/archive/`，M24 为 2026-12-21 归档）；M25「继续完善测试」已完成（活台账 `.tao/knowledge/milestones-m25.md`，待归档）；当前里程碑 M26「vector cfx」立项（待裁清单见 `discussing.md`，活台账 `.tao/knowledge/milestones-m26.md`）；后续方向 / 待裁项见 `.tao/knowledge/discussing.md`。
- **组件补丁后重建**：补丁合入后必须「`replay_source.sh <c>` → 重建 → `install-host`」，否则 L2/L3 的绿红都不算证据；补丁集含 `defconfig.patch` / `Kconfig*` 时，重放后须先 `make linux-defconfig` 再重建（否则 `.config` 旧值 ⇒ 假重建）。
- **LLVM 构建**：构建目标只有 `build-mc`（无 `build-llvm`）；`install-host` 会拉 `build-mc`，「install rc=0」不能单独证明构建成功，须看 ninja 输出 / 产物 mtime。
- **补丁导出**：组件补丁只能由私有树 `make_patch` 重导出，禁手改 `.patch`（行数 / 注释错会使 replay 失败）。
- **gem5 CPU 模型**：功能参考 = `AtomicSimpleCPU`，时序参考 = `MinorCPU`（tiny/vast FS、user SE）；`TimingSimpleCPU` 与 wuming-cycle 已退役，gem5 不再消费周期表；`sdd/data/wuming-cycles.yaml` 与 `docs/core-wuming-cycle-model.md` 保留为 RTL / 契约 / 历史口径。
- **目录现状**：工具链层（LLVM/musl/picolibc 补丁树 + 测试 + 脚本）在 `toolchain/`；仿真器层（QEMU/gem5）在 `sim/`；`hdl/` 只留 chipyard 与板级；最小根文件系统在 `userland/images/minifs`，rootfs 用 Buildroot + 只读 erofs + tmpfs overlay。
- **Vast 用户态**：user 模式宿主目录直挂；Vast 走 SD + `cfx_blk`（cfxha 33），FPGA 物理通道后置。
- **文档陈旧项**：`docs/core-*` 中 gem5 CPU 型号 / Wuqing RTL 状态等旧描述已另立任务修正（不属本页职责）。

## 入口指针

| 主题 | 真源 |
| --- | --- |
| 项目总览 / 里程碑 / 版本号 | 根 `README.md` |
| 当前进度 / 里程碑归档 / 裁定 | M1–M24 已归档：`.tao/archive/`（M24 见 `.tao/archive/M24/`）；活台账 `.tao/knowledge/milestones-m25.md`、`.tao/knowledge/milestones-m26.md`；未裁 / 后续方向见 `.tao/knowledge/discussing.md` |
| 决策（ADR：架构 / 契约 / 流程） | `.tao/adr/`（现役）；`archive/adr/`（已失效、spec 已覆盖语义或清单/组件文档已承载的归档，仅历史索引） |
| 组件基线与上游身份（唯一真源） | 根与分目录 `.manifests.toml` 的 `[[component]]`（含 `[submodules]` 等）；基线变更只改清单 + 组件 `changelog.md` |
| 交互目录（`$TAO_ROOT` / 结构 / 模块表） | `.tao/README.md` |
| 角色 / 流程 / 命令 | `AGENTS.md`「角色与流程」+ `.opencode/agents/`、`.opencode/commands/` |
| 任务文件 | `.tao/tasks/`（按里程碑分目录） |
| 技术规范（上游 + v5 自定；索引 / 分册清单） | `sdd/spec/` + `sdd/spec/README.md` |
| 工具链层（LLVM/musl/picolibc 的补丁树、测试与脚本） | `toolchain/README.md` |
| 仿真器层（QEMU/gem5 的补丁树、测试与脚本） | `sim/README.md`（`hdl/` 只留 chipyard 与板级） |
| 工程流程规范 + 仓库级索引 | `sdd/process/Process-0x` + `docs/README.md` |
| DDLN 讲义（篇目索引） | `docs/DDLN/README.md`（**讲义，不是实现判据**；`DD-*` 是唯一真源，直接编辑） |
| 合约（归一化叙述 / 机器可读数据） | `sdd/contracts/contract-*.md` / `sdd/data/` |
| 代码模型 / 打包规范（REL26 边 ≤ 32 MiB；单 DSO 可执行区跨度 < 30 MiB） | `.tao/adr/adr-0036-code-model.md` §D4/D7 + `make check-code-range` |
| 构建 / 测试节点（机型 / 组网 / 软件包 / 就绪判据） | `.tao/knowledge/nodes.md` |
| 参考仓库（只读工作树 / 锁文件） | `.cache/refs/` + 根 `.manifests.toml` 的 `[[reference]]` |
| 已关闭 issue 的教训 | 可执行规则 → `AGENTS.md`；状态/口径 → 本页与台账；方法论 → `docs/DDLN/`（`lessons.md` 已退役，不得重建，见 `AGENTS.md` §5） |
| issue / 待裁定口径 | `.tao/knowledge/issues-*.yaml`（按里程碑分册，各自会话独占写；当前无活 issue 分册，未决项记 `discussing.md`）/ `discussing.md` |
| 内核与主流 ISA 差异盘点（八份 / 195 条 / 七根因） | `kernel/linux/kernel-diff-vs-mainstream-isa.md`（索引） |
| 临时 / 一次性产物 | `/tmp/opencode/<任务ID>/` |

### 机型 × 平台承载方式（tiny / vast / user）

真源：`sdd/data/machine.yaml`（几何与能力）；本表只记「各平台用哪个入口选机型」。

| 平台 / 入口 | tiny | vast | user |
| --- | --- | --- | --- |
| QEMU system `qemu-system-dadao` | `-M kaiwu-tiny` | `-M kaiwu-vast` | 不支持（system 无此机型） |
| QEMU user `qemu-dadao` | — | — | 二进制本身即 user 机型，无 `-machine` |
| gem5 FS `configs/dadao/fs.py`（`--cpu-type atomic`，`AtomicSimpleCPU`） | `--profile tiny` | `--profile vast` | — |
| gem5 FS `configs/dadao/fs.py`（`--cpu-type minor`，`MinorCPU`） | `--profile tiny` | `--profile vast` | — |
| gem5 SE `configs/dadao/se.py`（`--cpu-type atomic`，`AtomicSimpleCPU`） | — | — | `--profile user`（默认） |
| gem5 SE `configs/dadao/se.py`（`--cpu-type minor`，`MinorCPU`） | — | — | `--profile user`（默认） |
| chipyard RTL `WumingConfigs` | `WumingTinyConfig` | `WumingVastConfig` | —（RTL 不跑 SE） |
| chipyard RTL `WuqingConfigs` | `WuqingTinyConfig` | `WuqingVastConfig` | —（RTL 不跑 SE） |
| FPGA 板 `Genesys2`（`hdl/board-genesys2/`，Vivado 50 MHz） | `WumingTinyFPGAConfig` / `WuqingTinyFPGAConfig` | `WumingVastFPGAConfig` / `WuqingVastFPGAConfig` | 不支持 |

- **QEMU**：**编译期注册 QOM 机器类型**，每个类型固定一份 `DadaoMachineDesc`（走 `class_data`）。`kaiwu-tiny`/`kaiwu-vast` 不接受运行期 `profile=`；`-M dadao-m1` 报 machine not found（旧别名已删，`-M help` 只有两台）。
- **gem5**：`PROFILES` 字典给地址与容量，两个分支给内存对象与 **MMU/TLB 类**（tiny → `DadaoFsMMU`/`DadaoFs*CPU`，vast → `DadaoNodeMMU`/`DadaoNode*CPU`）；FS 与 SE 的 CPU 类型都由 `--cpu-type {atomic,minor}` 正交选择：`atomic` = `AtomicSimpleCPU`（功能参考），`minor` = `MinorCPU`（时序参考），tiny/vast 两 profile 均支持；`TimingSimpleCPU` 已退役、`o3` 未实现；SE 只有 `user` 机型。
- **chipyard**：Scala config 类（`DadaoConfigs.scala` / `WumingConfigs.scala` / `WuqingConfigs.scala`），**编译期**生成 RTL；无 `user` 形态（RTL 不跑 SE）；Vast 为 PA `[0, 1 GiB)` + 核内 SRAM（细节见 `hdl/chipyard/README.md`）。
- **FPGA 板**：板级壳与 Vivado 流程在 `hdl/board-genesys2/`（Genesys2 `XC7K325T`，主干 50 MHz；Vast 经 DDR3/MIG）；bitstream 配置 = 各核的 Tiny/Vast `FPGAConfig`；不支持 `user` 机型；烧录 / 复位须用户在场。


## 设计取向（用户 2026-11-14 裁定）

- **设计选择的首要判据是「该设计是否更优秀、更符合 DADAO 理念」，不是改动代价。** 代价必须列出（供用户权衡），但**不得作为推荐或取舍的理由**；也不得因「改动少 / 三实现已一致」就把既有实现当成规范口径（既有实现与规范冲突时，以规范为准，改实现）。
- **musl 与 picolibc 并存**：picolibc 服务 freestanding / 小 libc 场景（裸机、测试机），musl 承载 Linux 用户态栈；二者并存、互不取代。

## DADAO 反套用清单

> 以下为**硬约束**；涉及这些内容时先查 `sdd/spec/` 对应篇目与相关 ADR，不得套用 RISC-V / x86 / ARM 经验补全。

- **页大小 64 KiB**，不是 4 KiB；VA 42 位 / PA 56 位，单 PTBR；不要套多级页表/4K 页。
- **IP = 当前指令地址**，不是 PC+4；分支/相对寻址按当前 IP 计算。
- **大端**，不是小端。
- **8 字节访问要求 8 字节对齐**；不要假设非对齐自动可用。
- **四组寄存器 `rd/rb/rf/ra` 分离**；指针在 RB，返回在 `rd8/rb8/rf8`；不要套统一 GPR/常规栈帧。
- **没有 CZSO/flags 条件码**；用 `cmp` 三值与 `br.*`/`cs.*`。
- **立即数是 16 位 wyde-position/分片拼接**，不是 RISC-V `lui/addi` 那套。
- **cfx 不是 CSR**：用 `trap`/`escape`/`cfx2rd`/`cfx2rc`；`escape cfxHA` 只有一个操作数（`cfxha` 必须是当前 cfx），编码字段 `imms18` 必须为 0（非 0 ⇒ ILLI），无旧偏移/帧选择位；返回运行模式/cfx/IP 取自当前 cfx 的 `cg5` 出口意图 `rc0`–`rc3`（目标不得升权、目标 cfx 未实现或目标模式无 monitor ⇒ `CFXESC`）；`excp_cause_ip` 可写不等于安全边界。
- **两轴权限 + 保留 cfxha**：不要套 RISC-V 中断/CSR 模型；cfx 异常/中断按 `sdd/spec/DADAO-12` 的流程。
- **指令「条数/功能」的判据是 id，不是助记符**（用户 2026-11-19）：id = **助记符 + 格式 + 寄存器组**（如 `ld.o` 有 `_ra`/`_rb`/`_rd`/`_rf` 四个 id，分属四节）。数指令、判覆盖、分任务、写 operation 一律以 `sdd/data/opcodes.yaml` 的 `id` 为准；**同一助记符在不同节/不同寄存器组出现时不得重复计数或跨节合并**（实例：按助记符统计曾把 01 册 38 条算成 90 条）。
- **窄读不改高位**（用户 2026-11-19）：`lr.b`/`lr.w`/`lr.t` 只写 `rd` 的低 8/16/32 位，**高位保持原值**——既不是 `ld.ub/uw/ut` 的零扩展，也不是 RISC-V `lr.w` 的符号扩展（`X[xd] = sext(load_value[31:0], 32)`）。见 `sdd/spec/SimRISC-12`。
- **`rb0`/`ra0` 特殊**：`rb0` 是当前 IP，`ra0` 是 DADAO MemRAS；`ret rd0, 0` 等边界不能按其他 ISA 猜。
- **浮点/ABI**：`rf0` 状态位、`long double = binary128`、聚合/多返回值规则按 `contract-abi`/`sdd/spec/DADAO-21` 为准。
- **浮点行为以 IEEE-754 2019 为准（用户 2026-11-12）**：浮点设计与实现过程中出现的**任何差分**（本核 / QEMU / gem5 / hardfloat / `sdd/spec/SimRISC-07` 之间），一律以 **IEEE-754 2019** 规定的行为裁决；`SimRISC` 指令系统与各模拟器须据此**更新和修订**。**「与既有实现一致」不构成保留依据**；若确有偏离，必须在 spec 里显式写明为有意偏离并给理由。
- **测试机不是通用平台**：BootROM/RAM/复位/地址映射按 `sdd/spec/Kaiwu`。
- **四层命名不互换**（`sdd/spec/Toolchain-02-工具链约定.md`）：项目/ISA = `DADAO`（三元组 `dadao-unknown-elf`）、核 = `Wuming`（generator `dadao-wuming`）、cfx 寄存器堆 = `Gewu`（generator `dadao-gewu`）、**整机 = `Kaiwu`**（机型 `tiny`/`vast`；QEMU 机器串 `kaiwu-tiny`/`kaiwu-vast`，**无旧名别名**）。改名只换名字，编码/几何/契约值不变。
- **不确定时**：先查 `sdd/spec/` 对应篇目；不猜；spec 冲突或语义不明，直接问用户。

## 权威文档地图

### sdd/spec/ — 技术规范正文

- 承载 DADAO 的行为、编码、ABI、异常、测试机等**技术真源**。
- 入口：`sdd/spec/README.md`（分册清单、册维护约定、规范修订流程）。
- 实现前先查对应分册；DDLN 只作讲义，不作实现判据。
- 与其它文档冲突时，以 spec + 已 Accepted ADR 为准；冲突未消解时停下问用户。
- **易混口径（已落真源，非未决项）**：TLB 失效=同步语义、内存异常判定顺序（先看 `VA[47:42]`）与「规范不引入缺页/COW」见 `DADAO-12 §2.2.6`；semihosting 指针=PA 见 `contract-semihosting §2`；中断 mask 查当前运行模式 monitor 行见 `DADAO-12 §5.2（三）`；`cause_info` 编码见 `ADR-0056`；异常帧内禁 semihosting 见 `DADAO-12 §5.2/§5.3`。

### sdd/data/ 与 sdd/contracts/ — 合约与投影

- `sdd/data/`：机器可读数据（`opcodes.yaml`、合法性规则、cfx 别名等）。
- `sdd/contracts/`：人读归一化合约（`contract-isa`/`contract-abi`/`contract-see` 等）。
- 作用：投影 spec、门控与验收的输入；**不是第二套自由文本**。
- spec ↔ 合约不一致时，按门控修正源/投影，不静默选择一边。

### sdd/process/Process-0x — 工程流程

- 承载角色、任务状态机、门控分层、测试组织、归档、文档规范。
- 入口：`docs/README.md`、`sdd/process/Process-07-门控分层规范.md`。
- 只回答“怎么做工程”，不回答“DADAO 语义是什么”。

### .tao/adr/ 与 .tao/archive/adr/ — 决策与理由

- 现役 ADR 在 `.tao/adr/`，承载 spec 未覆盖的架构/契约/流程决策；`Accepted` 决策有约束力。
- **组件基线与上游以 `.manifests.toml` 为唯一真源，不再按模块单立 baseline/upstream ADR**：选版须独立验证、锁定完整 commit、优先 release 稳定版；基线变更只改清单 + 组件 `changelog.md`（浅镜像限制见 `.tao/knowledge/mirrors.md`）。
- 已失效、规范性语义已由 `sdd/spec/`（含派生契约）完整覆盖、或基线/上游信息已由清单/组件文档承载的 ADR 归档在 `.tao/archive/adr/`（索引 `.tao/archive/adr/README.md`）；spec 覆盖的语义不另立 ADR。
- 决策变更按 `sdd/process/Process-03`：新增 ADR、标 `Superseded`，或经用户授权的就地修订。
- ADR 与 sdd/spec/contract 冲突、或 ADR 本身不明时：**停下问用户**，不自行裁决。

## 历史与归档

- 归档根：`.tao/archive/`（任务流水 / 回顾 / 关闭 issue 快照，按里程碑分目录；结构见 `sdd/process/Process-04-里程碑归档规范.md`）；历史台账已冻结在该处并从 `.tao/knowledge/` 删除。
- 已归档 issue：各归档目录内的 `issues-closed.md`（按 `closed_in` 取集）；**收尾后活台账不再保留已归档的 `closed` 项**（用户 2026-11-25）：`--check` 在删除前一次性核对、`--verify` 在删除后自检快照；`issues-left` 只放未解决项。
- 一次性过程与长日志：运行期日志目录（可删、未归档）；临时产物：`/tmp/opencode/<任务ID>/`。
