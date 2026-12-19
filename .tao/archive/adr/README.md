# ADR 归档索引（`.tao/archive/adr/`）

本目录归档**已失效（A）**或**规范性语义已由 `sdd/spec/`（含其派生契约）完整覆盖、只剩历史理由（B）**的 ADR；现役 ADR 仍在 `.tao/adr/`（活决策唯一入口）。归档文件仅做位置迁移，正文不改；ADR 编号与文件名保持不变，`ADR-NNNN` 引用由门控在 `.tao/adr/` 与 `.tao/archive/adr/` 两处解析。

判据：
- **A（失效）**：`Deprecated` / `Superseded` / 决策对象已删除或与现行 spec 冲突不再有效。
- **B（spec 已覆盖语义）**：决策正文的规范性语义已完整落入 `sdd/spec/` 及其派生契约/规范正文，ADR 只剩历史理由与背景。
- **C（清单/组件文档已承载）**：组件基线/上游身份由 `.manifests.toml` 唯一承载（基线变更只改清单 + 组件 `changelog.md`），原 ADR 是重复记录或已漂移；其中的独有选择理由/范围边界已迁入组件 `README.md`/`changelog.md` 或 `.tao/knowledge/`。
- **保留**：仍承载 spec 未覆盖的活跃决策（流程/工具/架构/实现取舍或 `Proposed` 未决项）；组件基线与上游锁定不在此列，不再按模块单立 baseline/upstream ADR。

## 1. 已归档（48 份）

| 文件 | 判据 | 一句理由 | 依据（spec / 契约 / 清单 / 组件文档） |
| --- | --- | --- | --- |
| `adr-0003-object-abi.md` | B | ELF 头字段、段对齐、VA=PA 与 artifact pipeline 已由契约完整投影 | `sdd/contracts/contract-elf.md` |
| `adr-0004-test-machine.md` | B | 上电复位状态已迁入测试机规范；其余旧几何/exit-port/测试模板为历史内容（现行语义已入测试机规范与契约） | `sdd/spec/Kaiwu-测试机运行环境.md`（上电复位状态）、`sdd/contracts/contract-elf.md` |
| `adr-0006-llvm-baseline.md` | C | 基线由 `toolchain/.manifests.toml` 锁定（唯一真源），原 ADR 为重复记录/已漂移，独有浅镜像边界见 `.tao/knowledge/mirrors.md` | `toolchain/.manifests.toml`、`toolchain/llvm-project/changelog.md`、`.tao/knowledge/mirrors.md` |
| `adr-0008-qemu-baseline.md` | C | 基线由 `sim/.manifests.toml` 锁定（唯一真源），原 ADR 为重复记录，独有浅镜像边界见 `.tao/knowledge/mirrors.md` | `sim/.manifests.toml`、`.tao/knowledge/mirrors.md` |
| `adr-0011-exit-port-halt.md` | A | exit-port 已由 `SYS_EXIT` 取代、设备已删除，决策对象失效 | `sdd/spec/Kaiwu-测试机运行环境.md`（停机/退出） |
| `adr-0012-simrisc-0.5.4-update.md` | B | 文档分类、编码字段与各项 ISA/寄存器语义已入 SimRISC 各册、数据与契约 | `sdd/spec/SimRISC-00`…`SimRISC-12`、`sdd/data/opcodes.yaml`、`sdd/process/Process-06-*` |
| `adr-0013-assembly-syntax.md` | B | 汇编语法、注释符、立即数单位、字段命名与伪指令集已入 Toolchain-01 | `sdd/spec/Toolchain-01-汇编语言.md` |
| `adr-0014-fence-excluded-m1.md` | A | M1 阶段性 `fence` excluded 口径已作废；现行 fence 规范已落地 | `sdd/spec/SimRISC-11-核芯功能扩展指令.md`、`sdd/data/opcodes.yaml` |
| `adr-0015-zero-register-as-source.md` | A | `Superseded by ADR-0012`，`rb0`/`rd0` 语义已并入现行规范 | `sdd/spec/SimRISC-00-指令系统设计.md` |
| `adr-0017-cfx-assembly-aliases.md` | B | cfx 别名归属、形态、映射、往返与单下标已入汇编规范与生成别名表 | `sdd/spec/Toolchain-01-汇编语言.md`、`sdd/contracts/contract-cfx-aliases.md` |
| `adr-0019-dadao-relocation-types.md` | B | 重定位类型集、公式、溢出/未定义弱与动态类型编号已入契约 | `sdd/contracts/contract-elf.md`、`sdd/contracts/contract-dynlink.md` |
| `adr-0020-see-semihosting.md` | B | SEE/HEE 运行环境与 semihosting 决策已入测试机/SEE 规范与契约（判定由 0038 修订并收紧为 `cfxha==3`） | `sdd/spec/Kaiwu-测试机运行环境.md`、`sdd/spec/DADAO-12-*`、`sdd/contracts/contract-see.md`、`sdd/contracts/contract-semihosting.md` |
| `adr-0021-ldst-symbol-reloc.md` | B | `ld/st` 符号偏移重定位体系与越界策略已入契约 | `sdd/contracts/contract-elf.md`、`sdd/contracts/contract-dynlink.md` |
| `adr-0022-embench-upstream.md` | C | 上游由 `tdd/.manifests.toml` 锁定；选版/锁定理由迁入组件 README | `tdd/.manifests.toml`、`tdd/tset/embench/README.md` |
| `adr-0023-picolibc-upstream.md` | C | 上游由 `toolchain/.manifests.toml` 锁定；1.8.12 选版理由迁入组件 README | `toolchain/.manifests.toml`、`toolchain/picolibc/README.md` |
| `adr-0024-chipyard-baseline.md` | C | 上游/子模块由 `hdl/.manifests.toml` 锁定；lite 子集与工具链隔离迁入组件 README | `hdl/.manifests.toml`、`hdl/chipyard/README.md` |
| `adr-0025-m8-scope-linux-compat.md` | B | syscall 映射/动态链接口径已入契约；musl 与 picolibc 并存约定迁入知识库；跨 ISA 对照判据已撤回；路线章程为历史记录 | `sdd/contracts/contract-syscall.md`、`sdd/contracts/contract-dynlink.md`、`.tao/knowledge/MEMORY.md`（musl 与 picolibc 并存） |
| `adr-0026-dynamic-linking-behavior.md` | B | 动态链接行为口径已由动态链接契约覆盖；改线由 0029 承接 | `sdd/contracts/contract-dynlink.md` |
| `adr-0028-got-plt-far-addressing.md` | A | `Superseded by ADR-0029`（`rela.si` 改线），REL32 方案已撤回 | `sdd/contracts/contract-dynlink.md` |
| `adr-0029-rela-si-auipc-pairing.md` | B | `aip.si` 语义与 PCREL 配对/PLT 形态已入规范与契约 | `sdd/spec/SimRISC-00-指令系统设计.md`、`sdd/contracts/contract-elf.md`、`sdd/contracts/contract-dynlink.md` |
| `adr-0030-long-double-binary128.md` | B | `long double` = binary128 的类型/尺寸/对齐/宏/常量与 16 字节传参口径已入 ABI 规范与契约；实现细节留工具链变更记录 | `sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`（基本类型、聚合类型参数）、`sdd/contracts/contract-abi.md`、`toolchain/llvm-project/changelog.md` |
| `adr-0031-varargs-abi.md` | B | 变参 ABI 与 `align > 8` 聚合偶号槽规则已入 ABI 规范/契约；工具链默认选项与退出开关已入工具链约定规范 | `sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/contracts/contract-abi.md`、`sdd/spec/Toolchain-02-工具链约定.md` |
| `adr-0032-isa-encoding-reallocation-ror.md` | B | `ext`/`shl` 编码再分配与 `rol` 新增已入规范、编码表与契约 | `sdd/spec/SimRISC-00-指令系统设计.md`、`sdd/spec/SimRISC-04-*`、`sdd/data/opcodes.yaml` |
| `adr-0033-ansibench-corpus.md` | C | 上游由 `tdd/.manifests.toml` 锁定；计时/冒烟边界与语料补丁归因迁入测试文档 | `tdd/.manifests.toml`、`tdd/README.md` |
| `adr-0034-atomics-encoding.md` | B | `lr`/`sc` 命名、编码、保留集与语义已入规范与编码表；原 `fence` 编码/位域由 ADR-0044 改为 `ciii` 0x79 | `sdd/spec/SimRISC-11-*`、`sdd/spec/SimRISC-12-*`、`sdd/data/opcodes.yaml` |
| `adr-0035-clmul.md` | B | `clmul.o` 的形态、语义与编码已入规范与编码表 | `sdd/spec/SimRISC-04-*`、`sdd/spec/SimRISC-00-*`、`sdd/data/opcodes.yaml` |
| `adr-0037-cmp-u-result-64bit.md` | B | `cmp.{ut,uw,ub}` 的 -1 结果 64 位扩展已入规范与契约 | `sdd/spec/SimRISC-08-*`、`SimRISC-09-*`、`SimRISC-10-*`、`sdd/contracts/contract-isa.md` |
| `adr-0038-semihosting-tag-range.md` | B | semihosting tag 范围 `0x3FF00–0x3FFFF` 与迁移结果已入测试机规范与契约；原「与 cfxha 无关」后续收紧为 `cfxha==3` | `sdd/spec/Kaiwu-测试机运行环境.md`、`sdd/spec/DADAO-23-*`、`sdd/contracts/contract-semihosting.md` |
| `adr-0040-pte-pagewalk-permissions.md` | B | PTE 格式、两级页表、权限、异常优先级与 A/D/G 已入 SEE 规范与 TLB 契约 | `sdd/spec/DADAO-12-*`、`sdd/contracts/contract-tlb.md` |
| `adr-0041-tlb-ad.md` | B | TLB 合并、ASID、维护接口、A/D 与失败归因已入 SEE 规范与 TLB 契约 | `sdd/spec/DADAO-12-*`、`sdd/contracts/contract-tlb.md` |
| `adr-0042-cfx-internal-dma.md` | B | 核内空间模型、`cfx_pmem` SRAM 与 DMA 语义已入 SEE/测试机规范与契约（D7.2/D7.4 由 0064/0065 更新为源侧 `cg16` 中断面、hart-first） | `sdd/spec/DADAO-12-*`、`sdd/spec/Kaiwu-测试机运行环境.md`、`sdd/contracts/contract-see.md` |
| `adr-0043-boot-handoff.md` | B | BootROM 布局、power→hmon→smon 移交、首张页表与权限分层已入规范与契约（首张页表/内核装载几何由 0051 与后续规范收口） | `sdd/spec/DADAO-12-*`、`sdd/spec/Kaiwu-测试机运行环境.md`、`sdd/contracts/contract-linux-boot.md` |
| `adr-0044-fence-ciii.md` | B | `fence ciii` 编码、位域、语义与汇编语法已入规范与契约 | `sdd/spec/SimRISC-11-*`、`sdd/spec/Toolchain-01-汇编语言.md`、`sdd/contracts/contract-isa.md` |
| `adr-0045-cfx-permissions.md` | B | 两轴权限、cfx mask、`CFXPERM`/`CFXESC` 与进入屏蔽语义已入 SEE 规范与契约（部分寄存器位置与进入屏蔽语义由 0061/0064/0065 更新） | `sdd/spec/DADAO-12-*`、`sdd/contracts/contract-see.md` |
| `adr-0046-cfx-register-profile.md` | A | 状态 `Deprecated`（用户裁定废弃） | — |
| `adr-0047-gem5-baseline.md` | C | 基线由 `sim/.manifests.toml` 锁定（`role` 已承载定位）；FS/SE 与 CPU 模型边界归入组件 README | `sim/.manifests.toml`、`sim/gem5/README.md` |
| `adr-0050-conversion-rounding-encoding.md` | B | 转换指令舍入方向编码与 NX/NV 已入浮点规范与契约；工具链方向口径（cast 发 0x04、i2f/fo2ft 发 0x20）留工具链变更记录 | `sdd/spec/SimRISC-07-*`、`sdd/contracts/contract-fp.md`、`toolchain/llvm-project/changelog.md` |
| `adr-0051-linux-boot-abi.md` | B | Vast 固定 boot info、内存分区、装载与进入状态/失败语义已入测试机规范与启动契约（内存几何/initramfs 上限由后续修订更新，现行以 Kaiwu §6.3/契约 为准） | `sdd/spec/Kaiwu-测试机运行环境.md`、`sdd/contracts/contract-linux-boot.md`、`sdd/data/linux-boot.yaml` |
| `adr-0055-machine-name-kaiwu.md` | B | 四层命名边界、标识小写、版本不进名与无旧名别名约定已入工具链约定规范；改名迁移历史随档 | `sdd/spec/Toolchain-02-工具链约定.md`（命名约定） |
| `adr-0056-cause-id-subcause-encoding.md` | B | 低 16 位 cause 与原语义已入 SEE 规范与契约；D2/D3/D4 经 0062 后现行由 SEE 0.8.1 改为 `PTWFAULT`（`1<<15`）+ `cfx_ptw cg8 rc4` 细节位 | `sdd/spec/DADAO-12-*`、`sdd/contracts/contract-see.md`、`sdd/contracts/contract-tlb.md` |
| `adr-0057-gem5-timing-data-two-phase.md` | A | 用户裁定后为历史决策记录：旧 `TimingSimpleCPU`/周期表钩子已退役；Minor 保留 `initiateAcc`/`completeAcc` 两阶段 LSQ 路径 | `sim/gem5/README.md`、`.tao/adr/adr-0068-gem5-minor-integration.md` |
| `adr-0059-user-async-delivery-preemption.md` | A | `Superseded by ADR-0060`：monitor-first 投递模型已作废，异步改 hart-first | `sdd/spec/DADAO-12-*` |
| `adr-0060-hart-first-async-delivery.md` | B | hart-first 异步投递模型（D0/D1）已入 SEE 规范与契约；D2/D3/D4/D6/D7 由 0061/0064/0065 取代/更新 | `sdd/spec/DADAO-12-*`、`sdd/contracts/contract-see.md` |
| `adr-0061-async-source-index-and-mask-ownership.md` | B | 源身份=cfxha、捕获缓冲、pending 与出口帧语义已入规范与契约（D5/D6 由 0064 取代；`cg9`→`cg15` 与 `cg5` 布局由 0064/0065 更新） | `sdd/spec/DADAO-12-*`、`sdd/contracts/contract-see.md` |
| `adr-0062-flat-cause-bitmap.md` | B | 原因单一含义（`CFXPERM`/`CFXMEM`）、`cause_info` 恒地址与 Vast 路由已入 SEE 规范与契约；原高位扁平 cause 位图由 SEE 0.8.1 改为 `PTWFAULT` + `cfx_ptw cg8 rc4` 细节位 | `sdd/spec/DADAO-12-*`、`sdd/contracts/contract-see.md`、`sdd/contracts/contract-tlb.md` |
| `adr-0064-interrupt-source-pending-mask-ack.md` | B | 源侧 `cg16` mask/pending/ack、异步进入判定与寄存器迁移已入规范与契约（`cg15` 字段序与 monitor mask `cg15 rc2` 由 0065 更新） | `sdd/spec/DADAO-12-*`、`sdd/contracts/contract-see.md` |
| `adr-0065-entry-mask-and-cfx-frame-layout.md` | B | 进入即屏蔽、`cg4`/`cg5`/`cg15` 帧布局与 `escape` 语义已入规范与契约 | `sdd/spec/DADAO-12-*`、`sdd/contracts/contract-see.md`、`sdd/contracts/contract-syscall.md` |
| `adr-0067-abi-0.9.5-stat64与int128.md` | B | ABI 0.9.5 的 `stat64`/类型宽度/对齐/枚举/`__int128` 与版本互锁已入 ABI 规范与契约 | `sdd/spec/DADAO-21-*`、`sdd/contracts/contract-abi.md`、`sdd/contracts/contract-syscall.md` |

## 2. 保留在 `.tao/adr/`（23 份）

保留项承载 `sdd/spec/` 未覆盖的活跃决策/流程/工具/架构/实现取舍，或仍为 `Proposed`。

| 文件 | 保留理由 |
| --- | --- |
| `adr-0001-greenfield-rebuild.md` | 项目方向与重建原则（工程方向，非规范语义） |
| `adr-0002-build-orchestration.md` | 构建编排/Make/持久镜像/补丁集形态（工具与流程） |
| `adr-0005-component-lock-multi-source.md` | 组件锁多源 schema 与获取策略（组件基线工具） |
| `adr-0007-dadao-target-registration.md` | LLVM target 的 CMake 注册通道（构建集成） |
| `adr-0009-qemu-harness-methodology.md` | QEMU harness 独立 oracle 与退出码判定方法论（测试方法） |
| `adr-0010-qemu-task-restructure.md` | QEMU 任务拆分与最小交付组织（任务/流程） |
| `adr-0016-dadao-install-layout.md` | `.dadao/` 安装根与产物布局（工具链落点） |
| `adr-0018-m3-codegen-choices.md` | LLVM CodeGen 内部取舍（寄存器类/指针类型/帧寻址等未入 spec 的实现决策） |
| `adr-0027-compiler-rt-builtins.md` | compiler-rt builtins 范围/形态/归属策略（工具链政策） |
| `adr-0036-code-model.md` | 代码模型与 REL26/DSO 跨度规范仅存于 ADR 并驱动门控 |
| `adr-0039-address-space-ptbr-ptw.md` | `Proposed`（地址空间/PTBR 未决项） |
| `adr-0048-qemu-gem5-consistency.md` | QEMU/gem5 一致性与测试覆盖方法论（测试方法） |
| `adr-0049-test-profiles.md` | Tiny/Node/SE 测试归属与运行环境分层（测试组织策略） |
| `adr-0052-linux-bringup-charter.md` | Linux bring-up 基线、平台、控制台与阶段边界（项目章程） |
| `adr-0053-dadao-gewu-cfx-module.md` | `dadao-gewu` generator 拆分与模块边界（RTL 组织） |
| `adr-0054-single-hart-reservation-clear.md` | 单 hart 机型不实现与重开条件（实现范围取舍） |
| `adr-0058-time-measurement-policy.md` | 测试计时与报告口径（测试政策，非规范语义） |
| `adr-0063-opcodes-single-writer.md` | `opcodes.yaml` 单一写者与生成一致性门控（工具/流程） |
| `adr-0066-kernel-monitor-model.md` | 内核 umon/smon 运行模型与软件分工（内核实现架构） |
| `adr-0068-gem5-minor-integration.md` | `Proposed`（Minor 集成待决项） |
| `adr-0069-wuqing-microarchitecture.md` | wuqing 微架构与 Gewu 边界（RTL/微架构规格） |
| `adr-0070-cfx-blk.md` | `Proposed`（cfx_blk 待用户逐条确认） |
| `adr-0071-userland-buildroot.md` | userland/Buildroot 镜像层架构（工具链/镜像组装） |
