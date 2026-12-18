# 讨论项

> **维护规则（2026-11-13 立；用户 2026-11-19、2026-11-29 重申）**：本文件**只记未裁决项**。裁定一旦落成 `sdd/spec/`、ADR、任务书、`AGENTS.md` 或 `docs/DDLN/`，**从本文件删除**（git 历史可回溯）——该迁的迁、无保留价值的直接删；过程快照、已完成任务的方案叙述、过期队列状态一律不留。issue 一律进 `issues-*.yaml`，本文件不复述。
>
> **组织**：顶部的 `##` 节（M24 / 跨里程碑待裁事项等）只放**已立册里程碑的未裁项、跨里程碑待裁事项与技术口径**（任务状态见台账）；`# 待立册` 只放**尚未立册的方向**——已批准但没立任务书的，当天必须转任务或删；裁定/约束分别进 AGENTS、任务书、台账，不在此重复。
>
> 标记：**待裁** = 需用户拍板；**待办** = 方向已定、只差执行；**暂缓** = 用户明确要求以后再说。

## 代码审查清单剩余事项（2026-12-18，基线 `ea800173b`）

> 第一批（#1–#5、#7、#8、#16、#28、#31、#67）与第二批（#12–#15、#42–#44）已立任务并派单；以下为清单第 4/5/6/7 节尚未转任务条目。原始清单与复现程序由主会话暂存运行期审查目录，清理前必须全部转任务或完成裁定。

- **第 4 节（高/中高，先写能失败的测试再修；证据多为核对/局部复现）**：#6 QEMU 64 KiB 地址缓存掩盖 8 KiB 小页缺失；#9 缺页路径不检查 `pagefault_disabled()`；#10 块设备非整扇区分段向下取整；#11 `escape` 后中断补投脉冲未锁存；#17 `VM_FAULT_NOPAGE` 被当致命错误；#18 带帧指针函数在 SP 之下保存 `rb2`；#19 Wuming 异步中断时仍启动 FP 除法/开方/求余。
- **第 5 节（待裁定，用户 2026-12-18 明确先不要改）**：#21 浮点下溢标志 UF 口径（spec 括注与 IEEE 754-2019 §7.5 冲突，IDL/gem5/RTL 按前者、QEMU 按后者，审查建议按 IEEE）；#20 线程共用返回地址栈 MemRAS（规范未规定谁分配，审查建议 libc 随线程栈分配、内核设置 `ra0`）。
- **第 6 节（中）**：#22 QEMU 8 KiB SRAM/ROM 同页越界不报 CFXMEM；#23 gem5 `cfx2rd` 出错仍写目标寄存器 0；#24 页表页物理越界模拟器直接退出应 PTWFAULT+PTWACCERR；#25 信号帧按物理下标保存 RA 组；#26 gem5 TLB A/D 回写绕过 D-cache；#27 local-exec/initial-exec TLS 偏移不一致；#29 非平凡 C++ 类按值传参未查 C++ ABI；#30 musl `a_cas` 比较失败无屏障；#32 boot.py 与 gem5 fs.py 退出码 125 口径冲突；#33 PID 1 被信号杀死退出码 0；#34 内核测试套件跳过重建不看源码/配置变化；#35 Wuming 访存未截低 48 位；#36 清理脚本删活跃私有树；#37 补丁生成遇改名漏删除；#38 QEMU 私有源码树路径拼接错误；#39 配置戳记不含源码路径；#40 安装根祖先目录整树删除；#41 单节点 scp 失败放弃其余节点。
- **第 7 节（低）**：#45 QEMU `ret` 弹栈前写寄存器；#46 QEMU futex PI 锁争用字节序暂颠倒；#47 LLVM 返回大结构体后地址未放回 `rb16`；#48 128 位返回值配对/栈上 float 位置与 ABI 不符（改规范须先裁定）；#49 汇编器误拒负 `.long` 差值；#50 终端 ^D 持续 EOF；#51 PTE 权限检查前进缓存；#52 Wuqing 联合刷新留旧指令行；#53 `--settle-probe` 吞 `--wait-exit` 并返回 0；#54 cache 填充中途出错破坏干净行；#55 TLB 范围命令地址回绕；#56 `SYS_ELAPSED` 宿主时钟 ~5.1 h 回绕；#57 `guest_sh` fork 前不刷新输出、`\$` 仍展开；#58 签名宏 `br.nn` 应为 `br.n`；#59 报告写 cache-model 开启实际关闭；#60 平台名拼错静默少跑；#61 空成员集报 PASS；#62 prune 删 `refs/dadao/patched/*` 后不重建；#63 冷树首次 `install-host` 失败；#64 写者告警恒出现；#65 `validate_encoding` 未实现字段覆盖检查；#66 缺 Linux 源码抛 Traceback。

## 跨里程碑待裁事项

- **Vast 地址图改造是否立 ADR（来源 `m16-chipyard-007`）**：PA RAM 已改 TileLink 从端口、`+loadmem` 双窗口已实现并沿用；是否立 ADR 及 D1–D3（PA RAM 接入方式 / 外设取舍 / `+loadmem` 双窗口契约）未定。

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

