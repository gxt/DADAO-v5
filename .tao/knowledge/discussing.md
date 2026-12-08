# 讨论项

> **维护规则（2026-11-13 立；用户 2026-11-19、2026-11-29 重申）**：本文件**只记未裁决项**。裁定一旦落成 `spec/`、ADR、任务书、`AGENTS.md` 或 `docs/DDLN/`，**从本文件删除**（git 历史可回溯）——该迁的迁、无保留价值的直接删；过程快照、已完成任务的方案叙述、过期队列状态一律不留。issue 一律进 `issues-*.yaml`，本文件不复述。
>
> **组织**：顶部的 `##` 节（M21 / M22 / 任务号清理）只放**已立册里程碑的未裁项、跨里程碑待裁事项与技术口径**（任务状态见台账）；`# 待立册` 只放**尚未立册的方向**——已批准但没立任务书的，当天必须转任务或删；裁定/约束分别进 AGENTS、任务书、台账，不在此重复。
>
> 标记：**待裁** = 需用户拍板；**待办** = 方向已定、只差执行；**暂缓** = 用户明确要求以后再说。

## M21（流水线：gem5 Minor + rtl-wuqing）

> 已立册 `milestones-m21.md`；本节只留未裁项与实施口径（任务状态见台账）。`golden = wuming RTL`，Minor 与 wuqing 各自先对齐再对比。

**M21（流水线）**：gem5 Minor + rtl-wuqing。M19 期间**因频率/时序而做的任务全部迁入**，编号保持 `m19-*`（历史编号不迁移，台账按任务书 `**项目里程碑**` 路由）。迁入 23 件：
- 加拍/切段：`016` 写回级、`017` 译码/操作数读切段、`018` fpSlow 舍入切段、`023` 收敛两刀、`026` 第三刀、`041` 入口加一拍、`029` 控制转移拍重排
- 运算单元流水化：`005` 迭代除法、`007` FMA 流水、`008` FP 加减乘切段、`010` FP 比较/转换时序、`012` 转换缩放切段、`014` 整数乘 DSP48
- 结构探索：`020` 写回 mux 重组（负结论）
- 族收敛与实测：`038` 前端控制族、`039` 数据通路族、`040` 10 ns 分析、`044` 族复查、`045`/`049` 合并实测、`046` `curCfx` 族、`047` `qHead→memData` 族、`048` 入口帧写族

- **本批授权（2026-12-08 用户裁定）——先派 gem5 Minor 线**：
  - **范围**：`m21-gem5-001`（两阶段访存 + `ldm/stm` 宏操作）、`m21-gem5-002`（`DadaoMinorCPU` 类 + SE/FS 接入）、`m21-gem5-003`（Minor 功能对拍，golden=wuming RTL trace）、`m21-gem5-004`（Minor 周期表分层与重标）、`m21-chipyard-025`（RTL golden trace producer）、`m21-testcases-001`（随机差分调研，只调研）；`m21-chipyard-024`（wuqing 规格）**注册不派单**。
  - **口径（6 条裁定）**：① wuqing 首期只面向 Tiny，无 cache/MMU；② 频率保 50 MHz、冲 100 MHz；③ 随机差分先调研分析再决定规模/形态/语言；④ gem5 Minor 的 timing 若 SE/FS 可复用则两者都支持；⑤ wuqing 与 Minor 的周期表都要重新标定；⑥ 先派 gem5 Minor。
  - **4 条设计口径（2026-12-08 追加）**：
    1. **Kaiwu-Tiny 没有 memory，只有 SRAM**：8 KiB BootROM + 256 KiB 主 SRAM + 8 KiB hmon（`spec/Kaiwu` + `contracts/machine.yaml`），无 DDR/cache/PTW/MMU；gem5 Tiny 用 `NoncoherentXBar + SimpleMemory` 模拟 SRAM（`sram_round_trip=4`/`xbar_latency=4`/`beat_bytes=8`/`fetch_beats=8`）。任务书/ADR 的「内存系统」=「Tiny 的 SRAM（`SimpleMemory`）」，`system.mem` 包数=「SRAM 端口包数」。
    2. **Minor 与 wuqing 关系（已拍板）**：一份共享微架构规格 + 两套实现 + 最后比值对时序；功能 golden = wuming RTL；Minor 结构时序参考、不承诺逐拍一致；比值不设逐拍相等阈值（`ADR-0068` D7 / `ADR-0069` D1）。
    3. **rtl-wuqing 参考 Rocket 流水线**（只结构参考，不复制代码）：`m21-chipyard-024`（wuqing 规格）+ `ADR-0069`（Proposed）承载；F1/F2/IBuf/ID/EX/MEM/WB 五级 + DADAO 差异（四组寄存器、`rd/rb/rf` 2R1W + `ra` 1R1W、`rrrr` 双目的/`ldm`/`stm` 多写回写回队列、IP=当前指令、大端、16 位立即数、RAS 架构状态、Tiny 无 cache/MMU、多周期单元 scoreboard）。
    4. **wuqing 与 gewu 功能边界**：按 `ADR-0053` D1–D7——Gewu = cfx 寄存器堆 + 判权/帧/escape/power/hmon + redirect 请求（非流水级）；wuqing = PC/取指/译码/执行/访存/写回/退休 + 四组寄存器 + RAS + 冒险/冲刷，译码留核内；Gewu 不驱 PC/flush；`cfx2rd/cfx2rc` 归 Gewu 时需扩 request/done 握手但写回仍由 wuqing 寄存器堆完成；PTW/cache 数组是核状态、Gewu 只有寄存器面（`ADR-0069` D3）。
  - **拍板（已确认，2026-12-08）**：**D5① 开关式默认 off**——两阶段由配置开关控制，`TimingSimpleCPU` 默认 off（functionalMem + 周期表值，`m16-gem5-006/012/018` 基线保留）、`Minor` on；开关 on 时 C/D 类访存表值同一开关清零（`001` 实现开关+清零钩子、`004` 负责重标，无 001-b、`m16` 基线不作废）。
  - **验收**：`golden = wuming RTL`（逐指令 trace 逐字段比对）；周期按 RTL 实测（不作 gem5 反推）；比值报告不设阈值。
  - **停止点**：不 push；不改 `spec/`/契约版本号；wuqing 首期不扩 cache/MMU；`ADR-0068`（Proposed）D5①/D7 已确认、D1/D2/D3/D4/D5② 待确认；`ADR-0069`（Proposed）D1 已确认、D2–D5 待确认。
- **wuqing 微架构规格**（`m21-chipyard-024`，注册不派单）：参考 Rocket 五级 + DADAO 差异 + 与 Minor 参数同源表 + 50/100 MHz 频率预算。规格细节与 generator 骨架（原 `m20-chipyard-001`，估 5–7 天）待 wuqing 线启动后另立；前置 `m16-chipyard-010`、M19 的 FPGA 资源实测。
- **周期表重标**：已由本批授权（`m21-gem5-004`，Minor 侧；`m21-gem5-001` 实现开关+清零钩子）；wuqing 侧周期表待 wuqing 规格定稿后另标。现有 **263 id**（206 静态 + 57 动态）按 `TimingSimpleCPU` + Wuming SRAM 标定、不能直接搬到 Minor/wuqing（仍成立）。
- **随机指令流差分（待派，`m21-testcases-001`）**：用户裁定「先调研分析，再决定规模/形态/语言」；只出结论（落 `.tao/knowledge/m21-random-diff-research.md`），不写生成器/执行器代码。
  - **TestRIG**（RISC-V International 官方项目，比 `riscv-dv` 更接近我们要的形态）：QuickCheck 生成随机指令流，经 **DII 接口**喂两个实现，比对 **RVFI** 式逐指令 trace，不一致时**自动收缩**出最小反例。可借两点：① RVFI 式逐指令 trace 作比对载体（能定位到哪条指令、哪个字段）；② 属性测试 + 自动收缩。
  - 调研须给结论：合法性约束来源（从 `contracts/opcodes.yaml` + `legality_rules.yaml` 派生，**不照抄 RISC-V 约束**）；比对模型组合；谁是 golden；**是否先立 infra 任务定义「DII 等价接口 + 逐指令 trace 格式」**；语言选择（规模上到 >10⁷ 步/例或需并行 fuzz 再换 Rust，否则不引入）。

## M22（FPGA-Vast + wuming 回正轨）

> 已立册 `milestones-m22.md`；完成边界已落册（Linux 启动级、SD 引导 + 物理 UART、不保留 TSI、频率不设下限、C 终态合并、1 拍范围测试后裁、板级只验 Linux + 通道自检）；本节只留未裁的技术项。

**M22（FPGA-Vast + wuming 回正轨）**：① 增加外设与 DDR，做 FPGA-Vast；② 把 wuming 调回设计初衷——**常见运算 1 拍**、`ld/st` 按存储返回状态判就绪、`cfx2rd/cfx2rc` 归 Gewu 并按完成状态判就绪；**频率由实测决定，不预设 100 MHz**。这三项此前从未立过任务，M22 立册时再建（边界见本文件「M22 边界与技术待议」节）。

**已知口径**：1 拍与 100 MHz 不能同时成立（切段前单拍关键路径 25.6 ns ≈ 39 MHz）；M22 以实测频率为准。


- **SD 控制器与两级引导**：是否借鉴参考 `vivado-risc-v` 的 SDIO 控制器（MIT，25 MB/s，4 线）；64 KiB BootROM 放不下完整 FatFs ⇒ 「最小 SD 读 + 二级 loader」的分层与镜像格式待定。
- **SD 镜像格式与内核搬运**：SD 卡分区/固定偏移、内核+initramfs 的容器格式、loader 在 smon/DDR 的驻留方式。
- **cache 容量与资源预算**：256 vs 512 KiB；与 BootROM（16 块）、cfx SRAM、MIG/SD/UART 的 BRAM/LUT 总账（见下 BRAM 记账）。
- **回正轨验收载体**：周期表、四方差分（IDL/QEMU/gem5/RTL）、`ld/st` 与 `cfx2rd/cfx2rc` 握手向量；「1 拍范围」已测（`m22-chipyard-001`：窄档 50M +1.917 可行；中/宽约 20–21 MHz），仍待用户裁定。
- **M22 终局证据清单**：板上 Linux + 通道自检、回正轨周期/握手验收、合并终态复测。
- **N36 DDR 接法**（见下）。

- **前端/IBuf（用户 2026-12-06 记录）**：Vast 将带 **ICache（256/512 KiB）**；届时可借鉴 Rocket `IBuf` 的形态——**浅 fetch-word 缓冲 + 计数/valid + 单写口**，替代 Tiny 当前的「8 项宽寄存器队列 + 全局 CE」。Tiny 无 cache，仍保留深队列；当前 100 MHz 的 CE 锥（`d_cfxHa → qData/qBeat/CE`，900+ 扇出）先用 **per-entry CE**（方案 A）收敛，不改微架构。
- **存储划分（用户 2026-11-19 纠正）**：Vast **不设主 SRAM**——主存就是 DDR3（PA RAM 从 2 GiB 缩到 **1 GiB**），BootROM 从 4 MiB 缩到 **64 KiB**；片上 SRAM 只给各 cfx 使用（合计约 **512 KiB**）；此外要加 **TLB + cache**（256 或 512 KiB）。
- **BRAM 记账**：BootROM 64 KiB = 16 块；cfx SRAM 512 KiB = 128 块；cache 256 KiB = 64 块 ⇒ 208/445（47%）；cache 512 KiB = 128 块 ⇒ 272/445（61%）。余量还要容纳核（~2 万 LUT）、**MIG**（DDR3 控制器 + FIFO）、UART、调试。
- **地址图改造（原条目不编号；是否立 ADR 待详细讨论）**：`m16-chipyard-007` 已把 Vast 的 PA RAM `[0,2 GiB)` 从 AXI4 + `SimDRAM` 改为 **TileLink 从端口**（理由：`+loadmem` 同时喂 fesvr；TL→AXI 单拍写会触发 ToAXI4 计数断言），RISC-V 外设移出/去掉（Vast 侧已无 debug/UART），`+loadmem` 改为双窗口装载（实测 9 段、7925/7925 字回读一致）。改动本身照现状保留；是否立 ADR 及 D1–D3（PA RAM 接入方式 / 外设取舍 / `+loadmem` 双窗口契约）等你得空讨论后再定。
- **N36 待裁：Vast 的 DDR 怎么接**（用户 2026-11-20「今天不讨论」）：
  - 现状：仿真侧核心看到的是 **TileLink 从端口**（`m16-chipyard-007`），PA RAM 已从 AXI4+`SimDRAM` 改 TL（理由：`+loadmem` 同时喂 fesvr、TL→AXI 单拍写触发 ToAXI4 断言）；
  - 上板约束：Genesys2 的 DDR3 只能经 **MIG**（AXI4 slave）⇒ 必然要有一段 TL→AXI4；
  - 两条候选（未裁）：A = 核心保持 TL、桥放 FPGA harness（`TLToAXI4` + 位宽/burst 适配 → MIG），核与仿真同构；B = 核心改回 AXI4（与 `m16-chipyard-007` 结论冲突）；
  - 若选 A 还需定：DDR 映射 PA `[0,1 GiB)`、MIG UI 位宽（32/64）与时钟比、outstanding 深度、DMA 是否共用端口、板上加载通道（UART/JTAG/Flash）。

- **`cfx_uart` 寄存器表（Vast；原条目不编号）**：开启已定（Vast 实现 `cfx61`，Tiny 不实现）。
  2026-12-04 审计：开启决定已落地——Vast 实现 `cfx61`（UART32/33 + `cg16` 中断面）、Tiny 不实现；`exist=1` 与矩阵一致；物理 USB-UART 归 TSI，Tiny 不实例化 `cfx_uart`，无复用冲突。

  - **仍成立**：`DADAO-12 §4.10` 对 UART32/33 只写「参照硬件协议」，**无寄存器字段/波特率/status 定义**，也没有对应的 UART 契约。Linux 驱动已迁（`m20-linux-001`），但 spec 正文仍空。需补寄存器表并考虑是否新立 UART 契约。

## 代码/工具里的任务号是否清理（**待裁**；用户 2026-12-07 提出）

**现象**：全仓约 5046 处任务号（`m19-/m20-/m21-<module>-NNN`）。分布：`.tao/tasks` 2776、`.tao/knowledge` 795（含台账/issue，属审计链）；`components/**/*.patch` **391**、`tools/**` **352**（105 文件）、`tests/**` **440**、`components/*/changelog.md` **155**、`docs` 49、`fpga` 22、`adr` 16。

**由来**：上一轮 `m20-infra-022` 只清了数字章节引用（`§5.x`），规则里明确排除 `.patch` 源注释；任务号从未清理，且 M19 每个任务都按惯例在代码/脚本里加 `m19-chipyard-0NN: 为什么`。`2026-12-07` 的 M21 重编号把 23 个号在 86 个文件里全部改写，正是这种耦��的代价。

**两种价值**：`.tao`（任务书/台账/issue/changelog）里的号是**审计链**，可追责回溯；代码/工具注释里的号只是**出处装饰**，读者打不开任务书，删掉只留"为什么/坑"更好。

**候选方案**：
- A（建议）：清掉装饰性任务号（patch 391 + tools 352 + docs 49 + fpga 22 ≈ 814 处），保留 `.tao/**`、changelog、tests 的审计数据；并加一条门控（`check-comment-refs` 扩展或 L1 断言）禁止代码/工具注释再写任务号。
- B：只加门控，存量不动。
- C：连 changelog/tests 也清（不建议，切断审计链）。

**注意**：`tests/**` 的多数是审计数据（如 `tests/unit/linux/suite/ltp/suite.yaml` 81 处记录"用例为何排除/已知失败"），不能盲删；裸三位数字（全仓 7257 处）混有字节数/地址/寄存器号，禁止脚本盲替。

# 待立册

> 两类：**方向**（还缺里程碑或前置条件）与**待立任务**（已定方向/已批准，只差任务书）。
> **2026-12-04 起**：「待立任务」不再常驻——已定事项当场立册；确有短暂中间态时写在本节，**当天必须转任务或删**。

## 方向（等里程碑）

### 架构符合性测试套件（参考 `riscv-arch-test` / ACT）

- **参考对象**：`riscv-arch-test`（ACT）——每条指令一组自检用例，结果写进固定**签名区**，与参考签名比对；用例用统一宏表达，天然适配「换一个核就重跑」。
- **为什么单列**：IDL reference model + `tests/inst` 能测语义，但**缺一个「规范符合性」的对外可交付物**；ACT 的形态是现成模板。
- **不能照搬**：ACT 的用例是 RISC-V 指令与 RISC-V 陷阱/CSR 模型，与 DADAO（四组寄存器、16 位立即数分片、`rd0/rb0`、cg/cfx 模型）全不同 ⇒ **只借方法论与框架形态**，用例须从 `contracts/opcodes.yaml` + `spec/SimRISC-*` 重新派生。
- **待定**：① 覆盖口径（全 263 id 还是按册分层）；② 签名格式与存放位置；③ 比对组合（IDL/QEMU/RTL 谁做 golden）；④ 与 `tests/inst/**` 的分工（避免两套向量重复维护）。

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

### userland（用户态软件包与镜像）

> 2026-12-06 用户提出：仓库根新起 `userland/`，放这一类软件包的构建脚本与必要 patch；minifs 与 rootfs 是它的两种产物。

- **定位**：`userland/` 管「**怎么把一堆组件组装成一个能启动的镜像**」——包选择、FHS 布局、init 形态、符号链接、打包脚本、镜像配方。
  与 `components/<c>/` 的分界：组件管「上游是谁（commit）+ 改了什么（补丁集）+ 怎么编（`config.min`）」；`userland/` 只**引用**组件产物，**不复制**补丁（busybox/musl 仍在 `components/`）。
- **两个产物（不是阶段，用途与载体都不同）**：
  - **minifs** = **busybox 放在 ramfs/initramfs 里**（cpio，常驻内存）+ 少量**测试向量**：静态 musl 的 busybox + 最小 FHS（`bin/ dev/ proc/ sys/ tmp/`），不挂载、不 dd，随内核镜像一起加载。定位 = **验证内核与 ISA**（启动、K6、向量自检、快速回归）；**Tiny 与 Vast 都能用**（Tiny 需裁剪到 256 KiB 预算内）。构建沿用 `tools/linux/make_initramfs.py` 的确定性 + manifest 口径（`SOURCE_DATE_EPOCH=0`、`-ffile-prefix-map`、`--build-id=none`、cpio mtime/uid/gid 0、字典序、4 字节对齐、`--inject` 反例）。
  - **rootfs** = **较完整的文件系统**，目标是能跑 **SPEC 这类真实负载**（动态链接器 + 额外库/工具 + 可写的 `/tmp` `/var`，百 MB 级）；**必须以块设备镜像存在**（ext4，或只读 erofs + tmpfs overlay），**挂载或 dd 到 SD 卡才能用**。**仅 Vast**（Tiny 256 KiB 放不下）。构建方式才需要 Buildroot（external toolchain = 我们的 clang + musl sysroot）或自建配方；产物同样用 manifest 逐文件 sha256 锁定，**不做在线包管理**。
  - 一句话区别：**minifs 验"核与 ISA 对不对"，rootfs 验"真实程序能不能跑"**；前者在内存里、按 KB 计，后者在块设备上、按百 MB 计，两者共用 `userland/` 与同一套 manifest/可复现口径。
- **载体通道**：QEMU/gem5 用 **virtio-blk**，FPGA 用 **SD**；分区布局可参考 `vivado-risc-v`（1 MiB 偏移 + 64 MiB FAT16 引导区 + ext4 根区），但**不照抄它的启动链**（它靠 U-Boot/OpenSBI 从 SD 起，我们仍是 TSI/semihosting + 内核自带的块设备）。
- **可复用资产**：`tools/linux/make_initramfs.py`（确定性 + manifest + syscall 表现场派生）、`components/busybox/config.min`（K6 已跑通 82/82）、musl 动态链接器 `/lib/ld-musl-dadao.so.1`（`make_ldso_image.py` 已跑通）、`tests/unit/linux/suite/`（LTP/kselftest 骨架作镜像判据）。
- **参考体系对比**（用户已做过 LFS）：**LFS = 教程**（讲清最小 rootfs 由什么组成，但手工、无门控，默认 glibc/小端，命令不能照抄）；**Buildroot = 一次性出镜像的构建系统**（贴合我们当前规模，支持外部工具链，需加 DADAO 大端 arch）；**Yocto = 长期发行版框架**（多板型 / SDK / 在线升级，过重，暂不上）。一句话：**LFS 用来学、Buildroot 用来做、Yocto 用来养**。
- **`userland/` 建议结构**：`packages/<pkg>/{version.lock,build.sh,patches/}`（仅「无上游组件仓库」的包才带 patches）、`images/{minifs,rootfs}/`、`configs/`、`README.md`（含「components 索引表 + 引用不复制」规则）。
- **现在要定的口径**（不定会返工）：① 大端 + musl 动态链接器路径 `/lib/ld-musl-dadao.so.1`；② **minifs 随带哪些测试向量**、大小上限（现由 `check-linux-k6` 卡）；③ **rootfs 的包集合与 libc**（musl 动态；SPEC 需要的库/工具）；④ rootfs 可写性（可写 ext4 vs 只读 + tmpfs overlay）与掉电安全；⑤ console 设备号（现 `c 240 0` semihosting，将来 UART 变了要同步 `dev/`）；⑥ 可复现口径（禁构建时间戳）。
- **状态**：**未立册**（方向）；立册/立任务前先定上面口径中的 ②③④（minifs 向量与大小上限、rootfs 包集合、rootfs 可写性）。

### SBI 的设计与开发（里程碑号待用户定）

- **裁定（用户 2026-11-24）**：新增里程碑「SBI（主管系统二进制接口）的设计与开发」，**参考 OpenSBI**；**号位由用户定**（当前活册已用到 M22，M23 不自动占用）。
- **现状**：`spec/DADAO-22-SBI`（0.8.0-rc）已给出调用约定与 umon/jmon、smon、`cfx_ptw`、`cfx_cache`、`cfx_hart`、`cfx_llc`、`cfx_pmem`、`cfx_time`、`cfx_uart` 各节，但**只有规范 + 最小探针**；仓库无独立固件层实现，OpenSBI 仅出现在 chipyard 子模块锁与只读参考 `.cache/refs/vivado-risc-v`，**未作为 `components/` 组件接入**。
- **首期范围（用户 2026-11-24 二次裁定）**：**先做扩展层，不做独立固件**——按 `DADAO-22-SBI` 把各核芯功能扩展的调用语义逐条做实，挂在现有 monitor/探针路径上验证；不做 M-mode 固件、不改引导链、不 fork OpenSBI（只作设计参考）。
- **缩小后仍需裁定**：① 扩展优先级顺序（建议先 `cfx_time`/`cfx_uart`/`cfx_pmem`，再 `cfx_hart`/`cfx_ptw`/`cfx_cache`/`cfx_llc`）；② 每扩展的验收平台（QEMU 单平台先行，还是三方一致）；③ 与 RISC-V SBI 扩展清单的取舍。
- **立册前仍要定**（缩小后仍悬置）：① 参考方式（fork OpenSBI / 只借分层 / 混合）；② 与 RISC-V SBI 扩展清单的关系；③ 目标平台与形态（QEMU / gem5 FS / chipyard RTL / Genesys2；tiny 与 vast 是否同源）；④ 与现有 hmon/smon 的关系（替换/并存/分阶段）；⑤ 交付与验收判据；⑥ 是否新增 `components/opensbi`（锁 + 补丁集 + `.cache` 镜像 + 节点 synced）与许可记录。
- **另挂**：只有测试专用 provider，生产 provider、`DONE/ERROR` W1C、`WAIT` 属 Linux 集成阶段（原 N9，挂本方向，不再按旧里程碑表述）。
