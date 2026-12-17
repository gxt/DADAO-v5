# MEMORY — DADAO-v5 入口页（指针 + 反套用清单 + 权威文档地图）

> **维护规则**：本页只承载三样——① **入口指针**（导航）；② **DADAO 反套用清单**（与主流 ISA 的硬差异，防止 AI 用其他 ISA 经验补全）；③ **权威文档地图**（职责、读取顺序、冲突处置）。**不复述规范正文**；正文以 `sdd/spec/`、`sdd/data/`/`sdd/contracts/`、`.tao/adr/` 为准，复制必漂移。
>
> **`discussing.md` 只记未裁决项（用户 2026-11-19）**：已裁决的内容该迁到其它文档或 `docs/DDLN/` 的立即转移，没有保留价值的直接删除；裁决落定后不得留在 `discussing.md` 里堆积。

## 当前交接（滚动；每次会话切换时更新，≤12 行）

- **里程碑重切（用户 2026-12-07 / 12-08）**：M19 = Vivado 流程 + 板上签名回传 + 周期/资源实测（只 wuming+tiny，不再新增任务）；M19 期间 23 件时序任务迁入 M21（已归档 `.tao/archive/M21/`，流水线：gem5 Minor + rtl-wuqing）；**M22**（Gewu cfx 完善 + RTL/FPGA 验证 → Linux，2026-12-17 达成）已归档 `.tao/archive/M22/`；**M23** = userland（2026-12-17 达成）已归档 `.tao/archive/M23/`（minifs 已迁入 `userland/images/minifs`；rootfs 用 Buildroot + 只读 erofs + tmpfs overlay；user 模式宿主目录直挂、Vast 走 SD + `cfx_blk`（cfxha 33），FPGA 通道后置）；工具链层（LLVM/musl/picolibc 的补丁树 + 测试 + 脚本）已收拢到 `toolchain/`。
- **2026-11-27 基线**：
  - **已归档**：M14（76 册）、M15（66 册）、**M16（95 册，2026-11-27）**、**M17（46 册，2026-11-27）**、**M18（73 册，2026-11-28；Linux 测试集 + K6）**、**M19（95 册，2026-12-07；FPGA-Tiny 流程/上板/实测）**、**M20（271 册，2026-12-11；引擎缺陷收口 + 7 节点 longrace）**、**M21（107 册，2026-12-16；wuqing 流水线 + gem5 Minor + 50 MHz 上板）**、**M22（48 册，2026-12-17；Gewu cfx + RTL/FPGA 验证 → Linux，Wuming/Wuqing 到 shell）** → `.tao/archive/M14/`…`M22/`。
  - **三方差分收口归 M20**（用户 2026-11-27）：矩阵与三方实测见 `tdd/data/cfx/three-way-report.md` 与 `m20-integ-001/002`；`run_arch` 的 4 处工具链缺口已随 `m20-integ-002` 修完（`ISS-left-003` 仍记 `check_power_rtl` 参数面）。
  - **环境（2026-12-09 重放对齐；`m23-spec-001` 后）**：qemu `2893385f…`、gem5.opt `7de81a02…`、chipyard Vast `5aa70546…` / Tiny `aaab3369…`、linux 源树 `986a9015…`（`m23-linux-001` 重放后）、LLVM 12-01 00:45（clang `71143f9c…`、llc `58999e06…`；`m20-testcases-035` 重放+重建后）。组件补丁合入后必须「`replay_source.sh <c>`→重建→`install-host`」，否则 L2/L3 的绿红都不算证据（**这条 M20 期间被违反两次，均被 `check-patch-tree` 抓到**）。补丁集含 `defconfig.patch`/`Kconfig*` 时，重放后还须 `make linux-defconfig` 再重建（否则 `.config` 旧值 ⇒ 假重建；`m20-infra-010` 实测）。llvm 的构建目标是 **`build-mc`**（无 `build-llvm`）；`install-host` 会拉 `build-mc`，故「install rc=0」不能单独证明构建成功，须看 ninja 输出/产物 mtime。
  - **已知基线红（2026-11-30）**：L1 当前仅 `check-arch-self-test` 一项（`arch-power-001` 的 `expected.yaml` 随 Vast 几何漂移），由 `m20-testcases-029` 收口；其余（`check-patch-tree`/`check-idl` 274/274/`check-tests-index` 509/`check-interface` 89/`check-cfx-aliases`）已绿。
  - **issue 记账口径（用户 2026-11-29；2026-12-05 修订）**：`issues-left.yaml` 已并入 `issues-m20.yaml`（该册随 M20 归档迁入 `.tao/archive/M20/issues-closed.md`；33 条 `closed_in: M20`，ID 前缀 `ISS-left-` 保留不重编号）；关闭项记到关闭它的里程碑册（M20 期间的 → `issues-m20.yaml`），归档时再冻结到 `archive/M*/issues-closed.md`。
  - **队列（2026-12-02 15:36，顺序由主会话定）**：迁移期。已合入 `spec-008/009`、`llvm-009`、`qemu-007`、`gem5-013`、`chipyard-009/010`、`spec-010 阶段 A`、`infra-022 阶段 A`、`linux-012`、`testcases-027 阶段 A`；在跑 `m20-linux-013`（rd2/rd3 退出内核、`switch_to` 汇编化、`ra0`/MemRAS/RASOF、补 `last` 门控）。**顺序**：`linux-013` → `spec-010 阶段 B` → `testcases-027 B` → `infra-022 B` → `spec-011`（第五章换序）→ L2/L3 + 节点同步 + 真 L3。`gem5-012` 的 4 个 48 h 长尾在跑（11:53 以正确 `--suites llvm-ts` 重启）；raise-race 在 ics180。**教训**：组件补丁只能由私有树 `make_patch` 重导出，禁手改 `.patch`（linux-012 收尾时手改注释导致 trap.S 补丁头行数错、replay 失败，已修）。
  - **Vast 新几何（`m20-spec-003`）要点**：PA RAM 1 GiB；BootROM 64 KiB；umon/smon/hmon 各 64 KiB SRAM、ptw/cache/hart/pmem/uart/time/power 各 8 KiB；测试载体按运行模式落 U→umon / S→smon / H→hmon；系统态栈 16 KiB 无 guard 无 MemRAS，U 态栈 16 MiB + MemRAS 64 KiB。
- **M24 立册（2026-12-11）**：**仓库整理**（`milestones-m24.md`，用户逐件安排范围）；`m24-testcases-001`–`006` 已验证（rd0 源补齐全套）；**2026-12-12 立瘦身批 18 件**（规则/门控 + 按模块清任务号与辩解型注释：tools/tests/llvm/toolchain/qemu/gem5/linux/chipyard/userland/docs/sdd 迁移；任务号门控已并入 L1）——**全部已验证**（2026-12-13）。
- **gem5 TimingSimpleCPU/wuming-cycle 清退（用户 2026-12-16 裁定；链 m24-gem5-002–007）**：功能参考 = `AtomicSimpleCPU`，时序参考 = `MinorCPU`（Tiny/Vast FS、Vast SE）；gem5 不再消费 wuming-cycle（旧时序 CPU、周期表选项/钩子/生成 C++ 表已删；`sim/tools/gem5/` 旧对标/探针退役，`gen_wuming_cycles.py` 仅生成 YAML/分层文档块）；`sdd/data/wuming-cycles.yaml` 与 `docs/core-wuming-cycle-model.md` 保留为 RTL/契约/历史口径。

## 入口指针

| 主题 | 真源 |
| --- | --- |
| 项目总览 / 里程碑 / 版本号 | 根 `README.md` |
| 当前进度 / 任务台账（待开始·进行中·已验证） / 裁定 | `.tao/knowledge/milestones-m24.md`（活册）；M23 及以前已归档（`.tao/archive/M23/`…`M11/`） |
| M18 归档 / 回顾 / 关闭 issue（Linux 测试集 + K6） | `.tao/archive/M18/`（`README.md` / `m18-retrospective.md` / `issues-closed.md`） |
| M19 归档 / 回顾 / 关闭 issue（FPGA-Tiny 上板 + 周期/资源实测） | `.tao/archive/M19/`（`README.md` / `m19-retrospective.md` / `issues-closed.md`） |
| M20 归档 / 回顾 / 关闭 issue（引擎缺陷收口 + 7 节点 longrace + 同源寄存器用例） | `.tao/archive/M20/`（`README.md` / `m20-retrospective.md` / `issues-closed.md`） |
| M21 归档 / 回顾 / 关闭 issue（wuqing 流水线 + gem5 Minor + 50 MHz 上板 + 周期模型册） | `.tao/archive/M21/`（`README.md` / `m21-retrospective.md` / `issues-closed.md`） |
| M22 归档 / 回顾 / 关闭 issue（Gewu cfx 完善 + RTL/FPGA 验证 → Linux + Wuqing Vast） | `.tao/archive/M22/`（`README.md` / `m22-retrospective.md` / `issues-closed.md`） |
| M23 归档 / 回顾 / 关闭 issue（userland：目录归位 + Buildroot rootfs/minifs + busybox 交互式 shell + cfx_blk） | `.tao/archive/M23/`（`README.md` / `m23-retrospective.md` / `issues-closed.md`） |
| M17 归档 / 回顾 / 关闭 issue（IDL 可执行参考模型 + 四方差分，golden = IDL） | `.tao/archive/M17/`（`README.md` / `m17-retrospective.md` / `issues-closed.md`） |
| M16 归档 / 回顾 / 关闭 issue（gem5 Timing + chipyard wuming + `tdd/arch` 三方载体） | `.tao/archive/M16/`（`README.md` / `m16-retrospective.md` / `issues-closed.md`） |
| M15 归档 / 回顾 / 关闭 issue（ISA 语义结构化：IDL v0 + 12 册 operation + 渲染/门控） | `.tao/archive/M15/`（`README.md` / `m15-retrospective.md` / `issues-closed.md`） |
| M14 归档 / 回顾 / 关闭 issue（Linux bring-up K0–K5） | `.tao/archive/M14/`（`README.md` / `m14-retrospective.md` / `issues-closed.md`） |
| M11 归档 / 回顾 / 关闭 issue | `.tao/archive/M11/`（`README.md` / `m11-retrospective.md` / `issues-closed.md`） |
| M10 及以前归档 | `.tao/archive/M10/` … `.tao/archive/M1/` |
| M1–M9 历史 | `.tao/archive/M1/` … `.tao/archive/M9/` |
| 决策（ADR：架构 / 契约 / 流程） | `.tao/adr/` |
| 交互目录（`$TAO_ROOT` / 结构 / 模块表） | `.tao/README.md` |
| 角色 / 流程 / 命令 | `AGENTS.md`「角色与流程」+ `.opencode/agents/`、`.opencode/commands/` |
| 任务文件 | `.tao/tasks/M<nn>/` |
| 技术规范（上游 + v5 自定；索引 / 分册清单） | `sdd/spec/` + `sdd/spec/README.md` |
| 工具链层（LLVM/musl/picolibc 的补丁树、测试与脚本） | `toolchain/README.md`（`m23-toolchain-001` 起） |
| 仿真器层（QEMU/gem5 的补丁树、测试与脚本） | `sim/README.md`（`m23-sim-001` 起；`hdl/` 只留 chipyard） |
| 工程流程规范 + 仓库级索引 | `sdd/process/Process-0x` + `docs/README.md` |
| DDLN 讲义（篇目索引） | `docs/DDLN/README.md`（**讲义，不是实现判据**；`DD-*` 是唯一真源，直接编辑） |
| 合约（归一化叙述 / 机器可读数据） | `sdd/contracts/contract-*.md` / `sdd/data/` |
| 代码模型 / 打包规范（REL26 边 ≤ 32 MiB；单 DSO 可执行区跨度 < 30 MiB） | `.tao/adr/adr-0036-code-model.md` §D4/D7 + `make check-code-range` |
| 构建 / 测试节点（机型 / 组网 / 软件包 / 就绪判据） | `.tao/knowledge/nodes.md` |
| 参考仓库（只读工作树 / 锁文件） | `.cache/refs/` + 根 `.manifests.toml` 的 `[[reference]]` |
| 已关闭 issue 的教训 | 可执行规则 → `AGENTS.md`；状态/口径 → 本页与台账；方法论 → `docs/DDLN/`（`lessons.md` 已退役，不得重建，见 `AGENTS.md` §5） |
| issue / 待裁定口径 | `.tao/knowledge/issues-*.yaml`（按里程碑分册，各自会话独占写；当前无活 issue 分册，M24 未决项记 `discussing.md`；已归档快照见 `.tao/archive/M*/issues-closed.md`）/ `discussing.md` |
| M14 内核与主流 ISA 差异盘点（八份 / 195 条 / 七根因） | `kernel/linux/kernel-diff-vs-mainstream-isa.md`（索引）→ 各任务书「盘点结论」段 |
| 历史归档 | `.tao/archive/M*/`（M1–M22） |
| 临时 / 一次性产物 | `/tmp/opencode/<任务ID>/` |

### 机型 × 平台承载方式（tiny / vast / user）

真源：`sdd/data/machine.yaml`（几何与能力）；本表只记「各平台用哪个入口选机型」。

| 平台 / 入口 | tiny | vast | user |
| --- | --- | --- | --- |
| QEMU system `qemu-system-dadao` | `-M kaiwu-tiny` | `-M kaiwu-vast` | 不支持（system 无此机型） |
| QEMU user `qemu-dadao` | — | — | 二进制本身即 user 机型，无 `-machine` |
| gem5 FS `configs/dadao/fs.py` | `--profile tiny` | `--profile vast` | — |
| gem5 SE `configs/dadao/se.py` | — | — | `--profile user`（默认） |
| chipyard RTL | `WumingTinyConfig` | `WumingVastConfig`（`m16-chipyard-006`） | —（RTL 不跑 SE） |

- **QEMU**：**编译期注册 QOM 机器类型**，每个类型固定一份 `DadaoMachineDesc`（走 `class_data`）。`kaiwu-tiny`/`kaiwu-vast` 不接受运行期 `profile=`；`-M dadao-m1` 报 machine not found（别名 M12 后已删，`-M help` 只有两台）。
- **gem5**：`PROFILES` 字典给地址与容量，两个分支给内存对象与 **MMU/TLB 类**（tiny → `DadaoFsMMU`/`DadaoFs*CPU`，vast → `DadaoNodeMMU`/`DadaoNode*CPU`）；CPU 类型由 `--cpu-type {atomic,timing}` 正交选择（`se.py`/`fs.py` 的 `choices` 实为这两个；`minor`/`o3` 待 wuqing/wuxing RTL 到位后再扩，2026-11-20 按 `m16-gem5-019` 盘点订正）。
- **chipyard**：Scala config 类（`DadaoConfigs.scala`），**编译期**生成 RTL；`user` 机型无 RTL 形态。


## 设计取向（用户 2026-11-14 裁定）

- **设计选择的首要判据是「该设计是否更优秀、更符合 DADAO 理念」，不是改动代价。** 代价必须列出（供用户权衡），但**不得作为推荐或取舍的理由**；也不得因「改动少 / 三实现已一致」就把既有实现当成规范口径（既有实现与规范冲突时，以规范为准，改实现）。

## DADAO 反套用清单

> 以下为**硬约束**；涉及这些内容时先查 `sdd/spec/` 对应篇目与相关 ADR，不得套用 RISC-V / x86 / ARM 经验补全。

- **页大小 64 KiB**，不是 4 KiB；VA 42 位 / PA 56 位，单 PTBR；不要套多级页表/4K 页。
- **IP = 当前指令地址**，不是 PC+4；分支/相对寻址按当前 IP 计算。
- **大端**，不是小端。
- **8 字节访问要求 8 字节对齐**；不要假设非对齐自动可用。
- **四组寄存器 `rd/rb/rf/ra` 分离**；指针在 RB，返回在 `rd8/rb8/rf8`；不要套统一 GPR/常规栈帧。
- **没有 CZSO/flags 条件码**；用 `cmp` 三值与 `br.*`/`cs.*`。
- **立即数是 16 位 wyde-position/分片拼接**，不是 RISC-V `lui/addi` 那套。
- **cfx 不是 CSR**：用 `trap`/`escape`/`cfx2rd`/`cfx2rc`；`escape` 的 `imms18` bit1 选帧（0=cg5、1=cg9），cg5 偏移 0/+4、cg9 只允许 0（汇编 `imms20 ∈ {0,4,8}`，其它 ILLI）；`excp_cause_ip` 可写不等于安全边界。
- **两轴权限 + 保留 cfxha**：不要套 RISC-V 中断/CSR 模型；cfx 异常/中断按 `sdd/spec/DADAO-12` 的流程。
- **指令「条数/功能」的判据是 id，不是助记符**（用户 2026-11-19）：id = **助记符 + 格式 + 寄存器组**（如 `ld.o` 有 `_ra`/`_rb`/`_rd`/`_rf` 四个 id，分属四节）。数指令、判覆盖、分任务、写 operation 一律以 `sdd/data/opcodes.yaml` 的 `id` 为准；**同一助记符在不同节/不同寄存器组出现时不得重复计数或跨节合并**（实例：按助记符统计曾把 01 册 38 条算成 90 条）。
- **窄读不改高位**（用户 2026-11-19，`m15-idl-012` R2）：`lr.b`/`lr.w`/`lr.t` 只写 `rd` 的低 8/16/32 位，**高位保持原值**——既不是 `ld.ub/uw/ut` 的零扩展，也不是 RISC-V `lr.w` 的符号扩展（`X[xd] = sext(load_value[31:0], 32)`）。见 `discussing.md` N24。
- **`rb0`/`ra0` 特殊**：`rb0` 是当前 IP，`ra0` 是 DADAO MemRAS；`ret rd0, 0` 等边界不能按其他 ISA 猜。
- **浮点/ABI**：`rf0` 状态位、`long double = binary128`、聚合/多返回值规则按 `contract-abi`/`sdd/spec/DADAO-21` 为准。
- **浮点行为以 IEEE-754 2019 为准（用户 2026-11-12）**：浮点设计与实现过程中出现的**任何差分**（本核 / QEMU / gem5 / hardfloat / `sdd/spec/SimRISC-07` 之间），一律以 **IEEE-754 2019** 规定的行为裁决；`SimRISC` 指令系统与各模拟器须据此**更新和修订**。**「与既有实现一致」不构成保留依据**；若确有偏离，必须在 spec 里显式写明为有意偏离并给理由。
- **测试机不是通用平台**：BootROM/RAM/复位/地址映射按 `sdd/spec/Kaiwu` + `ADR-0004`。
- **三层命名不互换**（`ADR-0055`）：项目/ISA = `DADAO`（三元组 `dadao-unknown-elf`）、核 = `Wuming`（generator `dadao-wuming`）、cfx 寄存器堆 = `Gewu`（generator `dadao-gewu`）、**整机 = `Kaiwu`**（机型 `tiny`/`vast`；QEMU 机器串 `kaiwu-tiny`/`kaiwu-vast`，**无旧名别名**）。改名只换名字，编码/几何/契约值不变。
- **不确定时**：先查 `sdd/spec/` 对应篇目；不猜；spec 冲突或语义不明，直接问用户。

## 权威文档地图

### sdd/spec/ — 技术规范正文

- 承载 DADAO 的行为、编码、ABI、异常、测试机等**技术真源**。
- 入口：`sdd/spec/README.md`（分册清单、册维护约定、规范修订流程）。
- 实现前先查对应分册；DDLN 只作讲义，不作实现判据。
- 与其它文档冲突时，以 spec + 已 Accepted ADR 为准；冲突未消解时停下问用户。
- **M14 已定口径（曾记于 `discussing.md`，已按「只记未决项」规则移出）**：TLB 失效=同步语义见 `m14-spec-006`；内存异常判定顺序（先看 `VA[47:42]`）与「规范不引入缺页/COW」见 `DADAO-12 §2.2.6`；semihosting 指针=PA 见 `contract-semihosting §2`；中断 mask 查当前运行模式 monitor 行见 `DADAO-12 §5.2（三）`；`cause_info` 编码见 `ADR-0056`；异常帧内禁 semihosting 见 `DADAO-12 §5.2/§5.3` + `m14-linux-017`。

### sdd/data/ 与 sdd/contracts/ — 合约与投影

- `sdd/data/`：机器可读数据（`opcodes.yaml`、合法性规则、cfx 别名等）。
- `sdd/contracts/`：人读归一化合约（`contract-isa`/`contract-abi`/`contract-see` 等）。
- 作用：投影 spec、门控与验收的输入；**不是第二套自由文本**。
- spec ↔ 合约不一致时，按门控修正源/投影，不静默选择一边。

### sdd/process/Process-0x — 工程流程

- 承载角色、任务状态机、门控分层、测试组织、归档、文档规范。
- 入口：`docs/README.md`、`sdd/process/Process-07-门控分层规范.md`。
- 只回答“怎么做工程”，不回答“DADAO 语义是什么”。

### .tao/adr/ — 决策与理由

- 承载架构/契约/流程决策；`Accepted` 决策有约束力。
- 决策变更按 `sdd/process/Process-03`：新增 ADR、标 `Superseded`，或经用户授权的就地修订。
- ADR 与 sdd/spec/contract 冲突、或 ADR 本身不明时：**停下问用户**，不自行裁决。

## 历史与归档

- 任务台账：`.tao/knowledge/milestones-m24.md`（活册；三分表：待开始 / 进行中 / 已验证；按任务书 `**项目里程碑**` 分派）；**M12–M18 台账已合并进 `.tao/archive/M12/`、`M13/`、`M14/`、`M15/`（2026-11-22，`m15-integ-001`）、`M16/`（2026-11-27，`m16-integ-001`）、`M17/`（2026-11-27，`m17-integ-001`）、`M18/`（2026-11-28，`m18-integ-002`）并删除**，M11 及以前同；M19–M23 亦已归档（`.tao/archive/M19/`、`M20/`、`M21/`、`M22/`、`M23/`）。
- M10 完成任务书与 issue 快照：`.tao/archive/M10/`。
- 已归档 issue：`.tao/archive/M*/issues-closed.md`（按 `closed_in` 取集）；**收尾后活台账不再保留已归档的 `closed` 项**（用户 2026-11-25）：`--check` 在删除前一次性核对、`--verify` 在删除后自检快照；`issues-left` 只放未解决项。
- 一次性过程与长日志：运行期日志目录（可删、未归档）；临时产物：`/tmp/opencode/<任务ID>/`。
