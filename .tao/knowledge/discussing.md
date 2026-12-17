# 讨论项

> **维护规则（2026-11-13 立；用户 2026-11-19、2026-11-29 重申）**：本文件**只记未裁决项**。裁定一旦落成 `sdd/spec/`、ADR、任务书、`AGENTS.md` 或 `docs/DDLN/`，**从本文件删除**（git 历史可回溯）——该迁的迁、无保留价值的直接删；过程快照、已完成任务的方案叙述、过期队列状态一律不留。issue 一律进 `issues-*.yaml`，本文件不复述。
>
> **组织**：顶部的 `##` 节（M24 / 跨里程碑待裁事项等）只放**已立册里程碑的未裁项、跨里程碑待裁事项与技术口径**（任务状态见台账）；`# 待立册` 只放**尚未立册的方向**——已批准但没立任务书的，当天必须转任务或删；裁定/约束分别进 AGENTS、任务书、台账，不在此重复。
>
> 标记：**待裁** = 需用户拍板；**待办** = 方向已定、只差执行；**暂缓** = 用户明确要求以后再说。

## M24（仓库整理）


- **M23 归档残留扫描登记的遗留清理（M23 归档发现，2026-12-18；待裁/待立任务）**：
  背景：`Process-04 §8`「里程碑号/任务名残留扫描」落地后，M23 归档时发现非白名单文件仍有大量既有命中（已在 `.tao/archive/M23/m23-retrospective.md` 附录 A 登记）。根因：`check_task_number_refs.py` 的 `SCAN_ROOTS` 不含 `Makefile` 与 `sdd/contracts`，自检夹具/样例带豁免标记；M24 任务号清理只覆盖了它的扫描根，历史合约引用、Makefile 帮助/注释、测试夹具样例与测试向量命名未纳入。
  - 旧式大写任务号（`INFRA-*t`/`LLVM-*t` 等）：非白名单 25 文件 / 372 行（`Makefile` 177 行、`sdd/contracts` 8 文件、`sdd/flow` 7 文件、`sdd/tools` 7 文件、`tdd/tools` 2 文件；后三类多为自检夹具/样例）。
  - `sdd/contracts/contract-see.md:192`：`[m23-spec-003]` 1 处（已发布合约变更记录引用）。
  - `M<nn>` 字样历史提及：非白名单 281 文件（多为 M1–M6 指令/用例标签、历史说明，非均失效引用）。
  - 文件名含 `m10-*`/`m20-*`：`toolchain/tests/**/m10-*.{ll,mir}` 与 `m20-i128-pair.ll` 共 10 个（LLVM 测试向量命名）。
  待裁：① 是否立任务清理 `Makefile`/`sdd/contracts`/自检夹具中的旧任务号与合约 `[m23-spec-003]` 引用（改合约/夹具是否需权限）；② 是否扩大 `check_task_number_refs` 扫描根或增设残留扫描门控以防回归；③ `m10-*`/`m20-*` 测试向量是否改名或登记豁免。

- **semihost 内部邮箱占 hmon SRAM `0x1800–0x1828`（P3；原 `ISS-m22-002`，用户 2026-12-17 转 M24 收尾）**：
  `bio`/spec 布局表把 `0x1800–0x1FFF` 列为保留全零，Vast FPGA semihosting 实现层内部邮箱占用 `0x1800–0x1828`（`m22-linux-002`；测试侧 `ENV_PERM_SAVE` 同偏移有先例，无零区门控断言）。属实现层偏离、未入规范；Linux（Wuming/Wuqing）板上功能已通过。
  **M24 收尾裁定**：接受现状并登记/更新对应契约与 spec（版本号升级须用户认可），或迁址内部邮箱并重建 BootROM/bit。

## 跨里程碑待裁事项

- **wuming 回正轨「1 拍运算」范围（暂挂；来源 `m22-chipyard-001` 测量）**：窄档（整数 ALU+乘 1 拍）50 MHz WNS +1.917 可行；中档（含 FP 加减乘/FMA 1 拍）约 20–21 MHz（50 MHz WNS −29.956）；宽档约 21 MHz（50 MHz −29.113）；1 拍与 100 MHz 不能同时成立。范围仍待裁。
- **`cfx_uart` 寄存器表与 UART 契约（来源 M22 审计）**：`DADAO-12 §4.10` 对 UART32/33 只写「参照硬件协议」，无寄存器字段/波特率/status 定义，也无对应 UART 契约；Linux 驱动已迁（`m20-linux-001`），Vast 实现 `cfx61`（UART32/33 + `cg16`），spec 正文仍空。需补寄存器表并考虑是否新立 UART 契约。
- **`cfx_time` 时间源（来源 M22 `GewuTime`）**：核 cycle vs 专用计数器未裁；现实现默认核 cycle（`GewuTimeCoreCycle`），`GewuTimeDivider(n)` 备选，最终上源待裁。
- **Vast 地址图改造是否立 ADR（来源 `m16-chipyard-007`）**：PA RAM 已改 TileLink 从端口、`+loadmem` 双窗口已实现并沿用；是否立 ADR 及 D1–D3（PA RAM 接入方式 / 外设取舍 / `+loadmem` 双窗口契约）未定。
- **Wuqing Vast 50 MHz bit 的 200 MHz MIG/AXI 时序闭合（来源 `m22-linux-005` 新 bit；待裁是否立任务）**：50 MHz 核组 WNS +1.693 / TNS 0 / 0 failing，全设计 200 MHz `clk_pll_i` 组 WNS −0.182 / TNS −1.186 / 11 failing（最差 `u_axi_dw` → MIG `ar_cmd_fsm_0/axready_reg`，5.112 ns/10 级）；前版 `m22-chipyard-024` bit 全设计 +0.126/0 failing，本次 RTL 只改 Wuqing 核内逻辑，200 MHz 路径逻辑未变（疑似 P&R/布线变化）。板上功能已通过；是否另立任务重跑实现/检查约束/加流水以闭合待裁。

## 方向（等里程碑）

### cfx_blk + SD 卡

- **现状**：`cfx_blk`（cfxha 33）规范已定（`DADAO-12` 0.8.5-rc：INFO/READ/WRITE/FLUSH、自带 DMA、`cg16` 中断面、可移除介质语义）；QEMU/gem5 有设备后端与最小用例；RTL 侧 `GewuBlk` 本期只定端口；**SD 卡物理通道尚未实现**——M23 首期 rootfs 只要求在 QEMU/gem5（user 模式 + Vast）验证，FPGA SD 物理通道后置。
- **待立册范围（候选）**：SD 协议/控制器实现落点（设备侧命令/响应/CRC/重试，host 控制器与 DMA 通道）；板级载体（Genesys2 SD 引脚/时钟/电压、bitstream 与固件装载）；镜像制作与写入（rootfs/erofs 放 SD、LBA/分区/扇区大小）；与 Vast Linux `cfx_blk` 驱动的端到端验证（挂载、只读/写保护、可移除介质）。
- **待定**：协议栈放哪一层（`GewuBlk` 端口后是硬件 SD 控制器还是 FPGA 逻辑/软核）；与 TSI 及其它加载通道的关系；`ERR_CODE` 请求/介质错误映射；板上验证载体与运行期证据；是否先用 QEMU/gem5 的 SD 后端做等价校验。
- **前置**：M22 GewuBlk/外设重构落地；M23 rootfs 形态（erofs + tmpfs overlay）与 `cfx_blk` 驱动口径冻结。

### cfx_llc + coherence manager

- **现状**：`cfx_llc` 已从规范删除（`DADAO-12` 0.8.1：删除 LLC 管理章，原 33/34 归 reserved；33 后分给 `cfx_blk`）；当前每核缓存 `cfx_cache`（cfxha 5）按 PA 维护、per-hart，跨核一致性留待多核阶段。M22 记录 Gewu 拥有 cache/LLC 内容与维护（clean/invalid/flush），`GewuLlc` 本期只定端口；Vast 还规划 ICache（256/512 KiB）。
- **待立册范围（候选）**：重新定义 LLC 资源（编号/作用域/寄存器面/维护命令与失效范围）；coherence manager（snoop/directory 或软件维护模型、与每核缓存交互、DMA/设备一致性、迁移与失效）；多核/SMP 边界（Vast 多核、TLB shootdown 与 LLC 失效）；`DADAO-12` / `DADAO-22` SBI 规范与 ADR 修订（旧 `cfx_llc` 小节已删，需重新落点）。
- **待定**：编号分配（33/34 已被占用或归 reserved，是否启用 34–60 保留区）；一致性策略（硬件自动 vs 软件显式维护，及其对现有 `fence`/缓存维护语义的影响）；LLC 容量/组相联/切片与存储预算；验证载体（RTL/FPGA/gem5 Minor 的多核支持）；是否与多核启动/虚拟化任务合链。
- **前置**：多核/SMP 需求冻结；M22 Gewu 结构重整与外设端口落地。

### 架构符合性测试套件（参考 `riscv-arch-test` / ACT）

- **参考对象**：`riscv-arch-test`（ACT）——每条指令一组自检用例，结果写进固定**签名区**，与参考签名比对；用例用统一宏表达，天然适配「换一个核就重跑」。
- **为什么单列**：IDL reference model + `tdd/inst` 能测语义，但**缺一个「规范符合性」的对外可交付物**；ACT 的形态是现成模板。
- **不能照搬**：ACT 的用例是 RISC-V 指令与 RISC-V 陷阱/CSR 模型，与 DADAO（四组寄存器、16 位立即数分片、`rd0/rb0`、cg/cfx 模型）全不同 ⇒ **只借方法论与框架形态**，用例须从 `sdd/data/opcodes.yaml` + `sdd/spec/SimRISC-*` 重新派生。
- **待定**：① 覆盖口径（全 263 id 还是按册分层）；② 签名格式与存放位置；③ 比对组合（IDL/QEMU/RTL 谁做 golden）；④ 与 `tdd/inst/**` 的分工（避免两套向量重复维护）。

### 乱序处理器核（gem5-o3 / chipyard wuxing）

- **当前状态**：O3 与 `wuxing` 均未开始；gem5 O3 的访存两阶段与 `ADR-0057` 的 bundle 续跑模型需重新评估。
- **开启条件**：`wuxing` RTL 可用。
- **待定**：乱序下每指令延迟钩子是否还成立（钩子假设顺序退休），或改为对拍式建模。

### 向量支持

- **当前状态**： spec 与 encode 层尚未定义向量扩展。
- **主要目标（用户 2026-11-19）**：支持各类密码算法（国密 SM 系、ZUC、FIPS 系等）——分组密码、杂凑、流密码、大数模运算的数据并行部分。
- **立项时需补**：先由 spec 定义（长度/掩码/寄存器组语义），再谈编码、`.idl` operation、测试向量与差分（三方能力矩阵）。
- **测试向量候选（待评估）**：CAVP（NIST 的已知答案 KAT，覆盖标准算法）；开源实现交叉 oracle（GmSSL、Tongsuo 自带向量）；Wycheproof（Google，重点是**畸形输入/拒绝路径**，补 CAVP 只有「正确答案」的缺口）。
- **候选用途（未裁定）**：① 密码/PQC（含 NTT 蝶形）；② 内存搬移（`memcpy`/`memset`/页清零/`uaccess`）；③ 窄整数点积；④ 字符串与位操作；⑤ 端序转换（本核大端）；⑥ 数据库类过滤与 compress；⑦ 浮点向量（二期）。
- **立项时必须同时定的三件**：① **状态保存**——向量寄存器组是否进 `switch_to` 与信号帧、是否惰性保存；② **ABI**——caller/callee-saved 划分（需立 ADR）；③ **异常语义**——部分生效、越界 lane、非对齐访问的 fault 口径逐条进 spec。
- **评价要点**：两类向量来源都只覆盖**算法结果**，不覆盖**向量 ISA 自身**（编码/掩码/越界/原子性）——后者仍须自建（一能力一向量）。Wycheproof 多落在算法 API 的输入校验层，用处是等密码库跑起来后验「拒绝路径」。

### SBI 的设计与开发（里程碑号待用户定）

- **裁定（用户 2026-11-24）**：新增里程碑「SBI（主管系统二进制接口）的设计与开发」，**参考 OpenSBI**；**号位由用户安排**。
- **现状**：`sdd/spec/DADAO-22-SBI`（0.8.0-rc）已给出调用约定与 umon/jmon、smon、`cfx_ptw`、`cfx_cache`、`cfx_hart`、`cfx_llc`、`cfx_pmem`、`cfx_time`、`cfx_uart` 各节，但**只有规范 + 最小探针**；仓库无独立固件层实现，OpenSBI 仅出现在 chipyard 子模块锁与只读参考 `.cache/refs/vivado-risc-v`，**未作为 `components/` 组件接入**。
- **首期范围（用户 2026-11-24 二次裁定）**：**先做扩展层，不做独立固件**——按 `DADAO-22-SBI` 把各核芯功能扩展的调用语义逐条做实，挂在现有 monitor/探针路径上验证；不做 M-mode 固件、不改引导链、不 fork OpenSBI（只作设计参考）。
- **缩小后仍需裁定**：① 扩展优先级顺序（建议先 `cfx_time`/`cfx_uart`/`cfx_pmem`，再 `cfx_hart`/`cfx_ptw`/`cfx_cache`/`cfx_llc`）；② 每扩展的验收平台（QEMU 单平台先行，还是三方一致）；③ 与 RISC-V SBI 扩展清单的取舍。
- **立册前仍要定**（缩小后仍悬置）：① 参考方式（fork OpenSBI / 只借分层 / 混合）；② 与 RISC-V SBI 扩展清单的关系；③ 目标平台与形态（QEMU / gem5 FS / chipyard RTL / Genesys2；tiny 与 vast 是否同源）；④ 与现有 hmon/smon 的关系（替换/并存/分阶段）；⑤ 交付与验收判据；⑥ 是否新增 `components/opensbi`（锁 + 补丁集 + `.cache` 镜像 + 节点 synced）与许可记录。
- **另挂**：只有测试专用 provider，生产 provider、`DONE/ERROR` W1C、`WAIT` 属 Linux 集成阶段（原 N9，挂本方向，不再按旧里程碑表述）。

