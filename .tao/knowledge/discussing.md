# 讨论项

> **维护规则（2026-11-13 立；用户 2026-11-19、2026-11-29 重申）**：本文件**只记未裁决项**。裁定一旦落成 `sdd/spec/`、ADR、任务书、`AGENTS.md` 或 `docs/DDLN/`，**从本文件删除**（git 历史可回溯）——该迁的迁、无保留价值的直接删；过程快照、已完成任务的方案叙述、过期队列状态一律不留。issue 一律进 `issues-*.yaml`，本文件不复述。
>
> **组织**：顶部的 `##` 节（跨里程碑待裁事项等）只放**跨里程碑待裁事项与技术口径**（任务状态见台账）；`# 待立册` 只放**尚未立册的方向**——已批准但没立任务书的，当天必须转任务或删；裁定/约束分别进 AGENTS、任务书、台账，不在此重复。
>
> 标记：**待裁** = 需用户拍板；**待办** = 方向已定、只差执行；**暂缓** = 用户明确要求以后再说。

## 跨里程碑待裁事项

### M26 vector cfx（待裁）

- **来源 / 裁定**：用户 2026-12-22 指定 M26 里程碑主题 **vector cfx**（向量扩展以核芯功能扩展 `cfx` 承载），并决定先立项、列待裁清单、不拆任务；台账 `.tao/knowledge/milestones-m26.md`（`m26-integ-001` 待开始）。
- **现状**：`sdd/spec/` 未定义向量扩展（无向量寄存器组、掩码、指令编码、ABI、异常语义）；`sdd/data/opcodes.yaml` 无向量指令；cfxha 6–14、16–31、34–60 为 reserved；原「向量支持」「矩阵支持」方向并入本节。
- **用户目标（2026-11-19）**：支持各类密码算法（国密 SM 系、ZUC、FIPS 系等）分组密码、杂凑、流密码、大数模运算的数据并行部分；其它候选用途未裁定（内存搬移、窄整数点积、字符串/位操作、端序转换、数据库过滤与 compress、浮点向量二期）。
- **待裁（逐条）**：
  1. **cfxha 与承载范围**：是否新增 cfxha（从 reserved 34–60 选，如 34 `cfx_vec`）及 cfxname；单 cfx 还是数据/状态分离多 cfx；per-hart 还是共享；tiny/vast 实现范围；若不新增 cfxha、仅以 ISA 扩展承载，则「cfx」承担什么角色需写明。
  2. **向量寄存器组与寄存器面**：向量寄存器数量 × 位宽（如 64/128/256 位）、分组/LMUL、掩码寄存器、配置寄存器（vtype/vl 等）、元素宽度与 lane 顺序（本核大端）；是否映射到 cfx 寄存器面（`cfx2rd`/`cfx2rc` 仅 16 cg × 64 rc × 64 bit）或独立寄存器堆/内部 SRAM；哪些状态作为 cfx 寄存器暴露及其读写权限。
  3. **指令集与编码**：新增指令编码空间/格式（新格式类还是扩展现有格式）、指令所带寄存器组/收集编号与立即数 wyde-position 规则、助记符与 opcode id 分配、首期能力集合、是否与矩阵复用编码/寄存器组、汇编别名与 legality 规则。
  4. **ABI 与状态保存**：向量寄存器是否进 `switch_to`/信号帧、是否惰性保存/脏位、caller/callee-saved 划分（需立 ADR）、与 `f0`/浮点状态及 `long double = binary128` 的交互、`contract-abi` 落点与版本升级。
  5. **异常语义**：部分生效/原子性（单 lane vs 整指令）、越界 lane 与非法 vtype/vl/group、非对齐访存（本核 8 字节对齐约束）、页故障的精确报告与恢复（`excp_cause_id`/`cause_info`）、未实现/保留编码与 cfxha 的 `ILLI`/`CFXREG`/`CFXPERM` 判定、异常现场是否自动保存向量状态。
  6. **实现与验证载体**：QEMU/gem5/RTL（Vast/Tiny）实现顺序与能力矩阵；IDL operation/参考模型；测试向量来源边界（CAVP/GmSSL/Tongsuo 只覆盖算法结果，Wycheproof 覆盖拒绝路径；编码/掩码/越界/异常须自建）；LLVM MC/CodeGen 支持范围；cfx 侧与核心 decode 的同步路径。
  7. **规范与门控落点**：新增 SimRISC 分册或扩展现有分册；`DADAO-12` cfxha 表与 `contract-see`/`contract-cfx-aliases`/`contract-isa`/`contract-abi`、`opcodes.yaml`/`legality_rules.yaml`/`machine.yaml`/`tests-matrix.yaml` 的同步；是否立 ADR（寄存器组/ABI/异常语义/矩阵边界）；版本号升级须用户明确认可；需同步的门控清单（encoding/ISA coverage/cfx aliases/qemu forms/decode tree 等）。
  8. **矩阵支持边界**：是否与向量同批；矩阵形态（独立 cfx/寄存器组 vs 复用向量寄存器）；无论选型，向量设计不得堵死矩阵（状态保存、ABI、异常语义同口径考虑）。
- **待定**：上述每条由用户逐条裁定；裁定后由 `m26-integ-001` 收敛为 ADR/spec/契约任务与实现链，再 `/plan` 拆解；当前不预设实现任务与里程碑内顺序。
- **前置约束**：spec-first（语义先写 `sdd/spec/` 与契约，再改实现）；遵守本仓库反套用清单（大端、8 字节对齐、四组寄存器 `rd/rb/rf/ra`）；「向量支持」原测试向量候选仅作参考，不作 ISA 自身正确性判据。

### cfx_uart 寄存器面与 UART 契约（待裁）

- **来源**：M24 `m24-spec-002`（只读盘点，M24 README/任务书标「待裁」；盘点报告在运行期证据目录，未入库）。
- **现状**：`DADAO-12 §4.10` 仅 exist + UART32/33 各 64 个「参照硬件协议」RW 槽 + `cg16` mask/pending/ack，无字段/宽度/状态/波特率/复位定义，也无 UART 契约；Vast RTL 仅寄存器壳（exist=0x3，`GewuUart` 未实现）；Linux 仅有常量与未调用 helper，无 tty/serial 驱动（控制台走 semihosting）；QEMU/gem5 仅寄存器壳、pending 无置位路径；**gem5 `exist=1` 与 Vast/QEMU `0x3` 漂移**。
- **待裁（逐条）**：① 是否新立 `contract-uart.md` 与版本升级；② `cfx_uart_exist` 位语义（建议 bit0=UART32/bit1=UART33，修 gem5）；③ UART32/33 字段/宽度/状态/波特率/复位；④ 是否实现数据面与事件源（及板级通道）或明确「无设备、pending 恒 0」；⑤ `cg16 rc16` 复位值与 `contract-see` 子事件列表补 UART；⑥ Linux 保留 semihosting 还是补 tty 驱动；⑦ 是否补 `arch-uart-*`/板级/事件注入测试。

### Wuqing 候选 bit 交付 pin 与裕量（待裁）

- **来源**：M22 遗留「全设计/200 MHz MIG/AXI 组 WNS −0.182 / 11 failing 时序闭合」（M22 README/回顾）+ M24 `m24-fpga-001/002`。
- **现状**：`m24-fpga-001` 重跑后全设计/200 MHz 组 WNS +0.028 / 0 failing、50 MHz +0.294；候选 bit md5 `25f259b0…`（含 stacked RTL，payload `1a60716d5837`）；`m24-fpga-002` 已上板验证（Linux 固定套件 20/20、CFX power/hmon PASS、md5 一致），未做可选 `arch-time-001`；`board_linux_run.py` 的 Wuqing `bit_md5` pin 仍为 `de5bffeafe…`，候选 bit 未替换交付；两档裕量均 <0.5 ns。
- **待裁**：是否把 Wuqing 交付 pin 切到候选 bit；是否另立 RTL/约束任务提升裕量（最小方案 `top_genesys2_vast.v` 的 `u_axi_dw↔u_mig` 加 1 级 `axi_register_slice`，50 MHz 裕量属 003/004 RTL 口径）；是否补 `arch-time-001` 抽验。

### 门控审计 C 类 8 项与文档同步（待裁）

- **来源**：M24 `m24-infra-006`（M24 README 标「C 类 8 项待裁」/「待用户裁定」）。
- **现状**：审计未删、交用户裁定的 C 类：`check_issues` 计数锁（`issues-counts.lock.toml`）、`check_hmon_cfx_perm`（hmon 权限宏与顺序）、`check_se_path_resolution` 的 `len(shared)>=20`、`check-pte-writeback`、`check-wuming-cycles`、`check_arch_self_test` 的 `expected.yaml`、`check_manifests_guard` 文件清单、附带候选（`check_converge.py` 硬编码 263 id、`check_k2.py` G12 `len(asserts)>=4`、`check_k0.py` PT_LOAD ≥1、`cpio` 条目 ≥2、K6 R 组 Process-07 目标-层表行锚）。部分可能已随 M24 后续任务（如 wuming 周期表退役/门控迁移）变更，需按当前树重新点算。另有 `Process-07 §4a` 静态注入描述待文档批次同步。
- **待裁**：每项删除 / 保留 / 改写为不依赖过拟合常数的判据。

### 归档遗留与后续待立任务

- **`tdd/arch/cfx-coverage` missing 2 格**：M25 已补 Vast cfx5 cache board，现为 68 implemented / 2 missing / 2 n-a；仅余 Vast cfx61 uart 的 tests-arch / board 两格，与 `cfx_uart` 契约待裁项 ⑦ 绑定（需先裁 UART 契约）。
- **旧路径与内嵌 provenance 清理**：M25 只读盘点完成——全仓命中 1242 行 / 221 文件；指定 `idl/SimRISC-04.idl` 2 处（`contracts/opcodes.yaml` 应为 `sdd/data/opcodes.yaml`，改后须 `idl_render` + `idl_check_anchor --update`）；组件补丁命中 181 文件 / 925 行（gem5 47 / qemu 14 / chipyard 29 / linux 65 / llvm 17 / musl 3 / picolibc 4 / busybox 2；A 类注释 904、B 类诊断 14、D 类 Kconfig 7），非补丁 40 文件 / 317 行（含不拟改的 changelog / ADR / 外部 UDB 路径）。待按组件拆清理任务，改补丁走私有树重导出。
- **`strict-comments` 盲区残留**：M25 已清零 `check_contract_spec_facts --strict-comments`，但交叉复核发现 checker 仍有未检出的旧区间注记——`tdd/tools/arch/min_rom_probe_045t.py:17`、`min_rom_probe_integ042t.py:7` 的 `35-61`（跨行漏检）与 `sim/qemu/patches/target/dadao/cpu.h.patch:139/394` 的 `35-60`（漏 34）；待立任务清理并补 checker 跨行 / 漏 reserved 检查。
- **既有历史残留清理**：已复核 `check_milestone_residue --check` rc=0、非白名单无有效残留，销项。

## 方向（等里程碑）

### cfx_blk + SD 卡

- **现状**：`cfx_blk`（cfxha 33）规范已定（`DADAO-12` 0.8.5-rc：INFO/READ/WRITE/FLUSH、自带 DMA、`cg16` 中断面、可移除介质语义）；QEMU/gem5 有设备后端与最小用例；RTL 侧 `GewuBlk` 本期只定端口；**SD 卡物理通道尚未实现**——M23 首期 rootfs 只要求在 QEMU/gem5（user 模式 + Vast）验证，FPGA SD 物理通道后置。
- **待立册范围（候选）**：SD 协议/控制器实现落点（设备侧命令/响应/CRC/重试，host 控制器与 DMA 通道）；板级载体（Genesys2 SD 引脚/时钟/电压、bitstream 与固件装载）；镜像制作与写入（rootfs/erofs 放 SD、LBA/分区/扇区大小）；与 Vast Linux `cfx_blk` 驱动的端到端验证（挂载、只读/写保护、可移除介质）。
- **待定**：协议栈放哪一层（`GewuBlk` 端口后是硬件 SD 控制器还是 FPGA 逻辑/软核）；与 TSI 及其它加载通道的关系；`ERR_CODE` 请求/介质错误映射；板上验证载体与运行期证据；是否先用 QEMU/gem5 的 SD 后端做等价校验。
- **前置**：M22 GewuBlk/外设重构落地；M23 rootfs 形态（erofs + tmpfs overlay）与 `cfx_blk` 驱动口径冻结。

### 完整外设（方向占位）

- **现状**：目前外设方向仅 `cfx_blk + SD 卡`；其它外设（网络、GPIO、中断控制器扩展、更多 UART 等）尚未登记方向。
- **待定**：是否列入后续里程碑、范围清单与优先级；与 `cfx_uart` 寄存器口径/UART 契约（跨里程碑待裁）和板级载体（Genesys2 引脚/时钟/TSI）的关系；是否等现有方向收口后再排。

### 缓存层次（L1 I/D、L2、LLC）定义

- **来源/定位**：`cfx_llc + coherence manager` 与 `PTE cache（合并 L2 TLB 与 MMU cache）` 的共同前置——两者都依赖 **L2 cache 的位置与形态**；先定层次，再分头推进，避免各自假设 L2 的样子。
- **待立册范围（候选）**：L1 I/D、L2、LLC 三层归属与层级关系（每核/每簇/全系统；与现状 Vast 64 KiB L1 I/D、`cfx_cache` 维护命令、`cfx_llc` 方向协调）；L2 容量预算、组相联/切片；维护命令（clean/invalid/flush）如何统一覆盖 TLB、PTE cache、L2、LLC；跨层一致性与软件可见接口。
- **待定**：是否单独立册并先于两个方向；L2 归属（per-core vs shared）与容量/存储预算（BRAM/DDR）；是否调整 `contract-cache`/`DADAO-12` 与新增寄存器面；与多核（暂不排期）的边界。
- **前置**：用户确认缓存层次定义口径；`cfx_llc` 与 PTE cache 两个方向引用本项结果。

### cfx_llc + coherence manager

- **现状**：`cfx_llc` 已从规范删除（`DADAO-12` 0.8.1：删除 LLC 管理章，原 33/34 归 reserved；33 后分给 `cfx_blk`）；当前每核缓存 `cfx_cache`（cfxha 5）按 PA 维护、per-hart，跨核一致性留待多核阶段。M22 记录 Gewu 拥有 cache/LLC 内容与维护（clean/invalid/flush），`GewuLlc` 本期只定端口；Vast 还规划 ICache（256/512 KiB）。
- **待立册范围（候选）**：重新定义 LLC 资源（编号/作用域/寄存器面/维护命令与失效范围）；coherence manager（snoop/directory 或软件维护模型、与每核缓存交互、DMA/设备一致性、迁移与失效）；多核/SMP 边界（Vast 多核、TLB shootdown 与 LLC 失效）；`DADAO-12` / `DADAO-22` SBI 规范与 ADR 修订（旧 `cfx_llc` 小节已删，需重新落点）。
- **待定**：编号分配（33/34 已被占用或归 reserved，是否启用 34–60 保留区）；一致性策略（硬件自动 vs 软件显式维护，及其对现有 `fence`/缓存维护语义的影响）；LLC 容量/组相联/切片与存储预算；验证载体（RTL/FPGA/gem5 Minor 的多核支持）；是否与多核启动/虚拟化任务合链。
- **分期（单核可做 / 等多核）**：单核可做 LLC 资源重新定义（编号/寄存器面/维护命令）与软件可见接口；coherence manager、DMA/设备一致性、多核 LLC 失效与 TLB shootdown 等多核项等多核需求排期（本节「多核/SMP 需求冻结」前置只约束这些多核项，不阻塞单核 LLC 定义）；缓存层次先按「缓存层次（L1 I/D、L2、LLC）定义」定稿。
- **前置**：缓存层次定义先定稿；M22 Gewu 结构重整与外设端口落地；多核/SMP 需求冻结（仅约束多核项，不阻塞单核 LLC 资源定义）。

### PTE cache（合并 L2 TLB 与 MMU cache）+ 接 L2 cache + A 位直接置 1

- **方向（用户 2026-12-19）**：除 I-cache / D-cache 之外，增加一个专门的 **PTE cache**，把 **L2 TLB 与 MMU cache 合并**为同一结构；PTE cache 下面接 **L2 cache**；支持 **A 位直接改 1**。
- **现状**：Vast 每 hart 有 64 KiB L1 I/D cache（VPO 索引、PA tag）；TLB 为每 hart I/D 两张一级 TLB；`GewuPtw` 的 PTE 缓存是独立小缓存（Vast 默认 2 组 × 8 路 = 16 项、PLRU、只叶子 PTE），规范明确**没有 Rocket 式 L2TLB/多级结构**。A/D 目前在 TLB 条目内本地维护并延迟回写 PTE（`clean`/`flush`/替换时原子 OR），不是直接置 PTE 内存的 A 位。**L2 cache 本身尚未定义**（位置/容量/与 LLC 的边界未定）。
- **待立册范围（候选）**：统一 L2 TLB + MMU/页表缓存的结构（覆盖 leaf/non-leaf PTE、TLB 条目与 PTE cache 的分工/共享、查找与命中路径）；PTE cache 以 L2 cache 为下一级（填充、替换、回写、与 L1 I/D 及页表内存的一致性）；A 位直接置 1 的语义（walk 填充时置位 vs 现行延迟回写、D 位如何处理、页表页只读/写保护与回写失败口径、原子性/并发）；规范与契约落点（`DADAO-12`、`contract-tlb`、`cfx_ptw` 寄存器面）及 QEMU/gem5/RTL 验证载体。
- **与现行契约/已定设计的冲突（立册前须知）**：`docs/core-gewu-machine-state.md` 把「PTE 缓存只缓存叶子 PTE（2 组 × 8 路、PLRU），本项目没有 Rocket 的 L2TLB，也没有 non-leaf `pte_cache`/多级结构」列为**已定**；`contract-tlb §4（TLB-15）` 规定挂起 A/D 位以原子 OR 延迟回写 PTE。本方向（合并 L2 TLB+MMU cache、A 位直接置 1）属**契约语义变更**，须走用户确认流程，先改规范与契约（并同步上述微架构文档），再改实现。
- **待定**：① PTE cache 的归属与寄存器面（仍属 `cfx_ptw`/`cfx_cache`，还是新增 cfx/编号）；② 维护命令（clean/invalid/flush）如何同时覆盖 TLB、PTE cache 与 L2 cache；③ A 位直接置 1 是改 PTE 内存还是改 PTE cache 条目，及与 D 位、回写规则的交互；④ 容量/组相联/切片与 BRAM 预算；⑤ L2 cache 与 `cfx_llc + coherence manager` 方向的边界（先定 L2 位置与形态，再定 PTE cache 下层连接）；⑥ 多核下的 TLB shootdown 范围。
- **分期（单核可做 / 等多核）**：单核可做结构、填充/替换、A 位语义、与 L2 连接及 QEMU/gem5/RTL 载体；待定⑥ TLB shootdown 等多核项等多核排期。
- **前置**：当前 GewuPtw/GewuCache 重构落地；先按「缓存层次（L1 I/D、L2、LLC）定义」定 L2 的位置与形态，再定 PTE cache 下层连接；`contract-tlb` 现行 A/D 延迟回写条款需随本方向经用户确认后修订（规范/契约先于实现）。

### 代码瘦身（类似 Ponytail 的最小化工具）

- **方向（用户 2026-12-20）**：用类似 **Ponytail** 的工具进行**代码瘦身**。Ponytail（参考 `DietrichGebert/ponytail`，MIT）本质是给编码 agent 的最小化规则/skill——先查仓库已有实现、标准库、平台原生能力和已装依赖，最后才写最小代码，并提供 review/audit 等入口；**不是自动删代码工具**，效果依赖 agent 遵守与后续门控。
- **待立册范围（候选）**：① **存量瘦身**：按模块对现有工具/测试/构建脚本做 audit，识别重复实现、多余抽象、死代码、冗余注释与可合并脚本；② **增量约束**：把"先复用、后新建、能删不增"的最小化规则接入 `AGENTS.md` / `.opencode` skill，避免后续任务继续堆代码；③ **等价证据**：瘦身后全套门控通过、行为与瘦身前一致，并给出 diff/行数/门控/回归证据；各门控自测的反例注入仍能报 FAIL（"验证脚本必须能失败"同样适用于瘦身后）；④ **工具选型与接入**：Ponytail 本体规则（或自写精简版 skill）在 opencode 的兼容性、成本与可控性。
- **待定**：① 只做存量清理，还是存量 + 增量规则同时上；② 瘦身范围、分片与优先级（哪些目录/模块先做、是否单独立里程碑）；③ 等价判据（门控、行为回归、是否允许删测试/注释/依赖）；④ 工具选型（直接引入 Ponytail / 自写规则 / 配合现有 lint、重复代码或静态分析）；⑤ **红线**：门控与断言、异常/安全校验、契约与规范校验、审计链（`.tao/**`、组件 `changelog.md`）不纳入"精简"范围，不得为缩短 diff 删必要检查；**流程脚本**（门控锁、取消构建、清理、写者互斥）最容易被误当"冗余"精简，不得删掉其必要检查。
- **前置**：用户确认存量/增量范围与工具选型。

### 架构符合性测试套件（参考 `riscv-arch-test` / ACT）

- **参考对象**：`riscv-arch-test`（ACT）——每条指令一组自检用例，结果写进固定**签名区**，与参考签名比对；用例用统一宏表达，天然适配「换一个核就重跑」。
- **为什么单列**：IDL reference model + `tdd/inst` 能测语义，但**缺一个「规范符合性」的对外可交付物**；ACT 的形态是现成模板。
- **不能照搬**：ACT 的用例是 RISC-V 指令与 RISC-V 陷阱/CSR 模型，与 DADAO（四组寄存器、16 位立即数分片、`rd0/rb0`、cg/cfx 模型）全不同 ⇒ **只借方法论与框架形态**，用例须从 `sdd/data/opcodes.yaml` + `sdd/spec/SimRISC-*` 重新派生。
- **建议前移**：以后做超标量、乱序或换核时，ACT 式签名回归最省事（换核即重跑、比对签名）；建议在超标量/乱序立项之前就绪。
- **待定**：① 覆盖口径（全 263 id 还是按册分层）；② 签名格式与存放位置；③ 比对组合（IDL/QEMU/RTL 谁做 golden）；④ 与 `tdd/inst/**` 的分工（避免两套向量重复维护）。

### 超标量 / 乱序处理器核（gem5-o3 / chipyard wuxing）

- **当前状态**：O3 与 `wuxing` 均未开始；gem5 O3 的访存两阶段与 `ADR-0057` 的 bundle 续跑模型需重新评估；若打算先做**顺序多发射**，建议单列方向或在本节先立顺序多发射。
- **开启条件**：`wuxing` RTL 可用。
- **待定**：乱序/多发射下每指令延迟钩子是否还成立（钩子假设顺序退休），或改为对拍式建模。

### SBI 的设计与开发（里程碑号待用户定）

- **裁定（用户 2026-11-24）**：新增里程碑「SBI（主管系统二进制接口）的设计与开发」，**参考 OpenSBI**；**号位由用户安排**。
- **现状**：`sdd/spec/DADAO-22-SBI`（0.8.5-rc）已给出调用约定与 umon/jmon、smon、`cfx_ptw`、`cfx_cache`、`cfx_hart`、`cfx_pmem`、`cfx_time`、`cfx_uart` 各节；`cfx_llc` 不在现行 SBI 中（DADAO-12 0.8.1 已删除，待 LLC 方向重新定义后再定）；但**只有规范 + 最小探针**；仓库无独立固件层实现，OpenSBI 仅出现在 chipyard 子模块锁与只读参考 `.cache/refs/vivado-risc-v`，**未作为 `components/` 组件接入**。
- **首期范围（用户 2026-11-24 二次裁定）**：**先做扩展层，不做独立固件**——按 `DADAO-22-SBI` 把各核芯功能扩展的调用语义逐条做实，挂在现有 monitor/探针路径上验证；不做 M-mode 固件、不改引导链、不 fork OpenSBI（只作设计参考）。
- **缩小后仍需裁定**：① 扩展优先级顺序（建议先 `cfx_time`/`cfx_uart`/`cfx_pmem`，再 `cfx_ptw`/`cfx_cache`，随后 `cfx_hart` 单核部分；`cfx_llc` 待 LLC 方向重新定义后再定）；② 每扩展的验收平台（QEMU 单平台先行，还是三方一致）；③ 与 RISC-V SBI 扩展清单的取舍。
- **立册前仍要定**（缩小后仍悬置）：① 参考方式（fork OpenSBI / 只借分层 / 混合）；② 与 RISC-V SBI 扩展清单的关系；③ 目标平台与形态（QEMU / gem5 FS / chipyard RTL / Genesys2；tiny 与 vast 是否同源）；④ 与现有 hmon/smon 的关系（替换/并存/分阶段）；⑤ 交付与验收判据；⑥ 是否新增 `components/opensbi`（锁 + 补丁集 + `.cache` 镜像 + 节点 synced）与许可记录。
- **分期（单核可做 / 等多核）**：单核可做 `cfx_time`、`cfx_uart`、`cfx_pmem`、`cfx_ptw`、`cfx_cache`（以及 `cfx_hart` 单核部分）；`cfx_hart` 的多核部分等多核排期（多核/虚拟化尚未排期，已知不遗漏）。
- **维护提示**：本节已有两次用户裁定（参考 OpenSBI、首期只做扩展层），因里程碑号未定暂留；号位一定，按维护规则迁入任务书并删除本节。
- **另挂**：只有测试专用 provider，生产 provider、`DONE/ERROR` W1C、`WAIT` 属 Linux 集成阶段（原 N9，挂本方向，不再按旧里程碑表述）。

