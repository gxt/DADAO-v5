# gem5 组件（gem5）

DADAO 的 gem5 功能参考。上游基线与补丁序列由
`一级 .manifests.toml 的 [[component]] 段` 锁定；工作树由 `make fetch` +
`make apply-series` 在 `.work/source/gem5` 建立。

## 定位与基线

- 上游身份、版本与角色以 `一级 .manifests.toml 的 [[component]] 段` 为唯一真源（`role`：功能第二参考，FS + SE，功能参考 CPU = `AtomicSimpleCPU`）；基线变更只改清单 + 本组件 `changelog.md` 并重跑对应门控。
- FS + SE 是同一 ISA 核心的两种系统模式，按任务书分开验收、不互相冒充；性能/时序另属时序参考（`MinorCPU`，见 `MEMORY.md` 机型表与下文），不作功能验收判据。

## 与其它 ISA 的差异盘点（参考）

`gem5-diff-vs-other-isas.md`：只读盘点（历史快照，四组 `atomic/旧时序 CPU` × `{tiny,vast}`）的结论索引——按 `src/arch/riscv`（主）/`arm`（强）/`x86` 等逐机制对比。**只读分析的结论汇总，不是实现判据**（判据在 `sdd/spec/` 与 `sdd/contracts/`）。现行 CPU 模型只有 `atomic`（功能）与 `minor`（Vast FS/SE 时序参考）；原时序 CPU 与 wuming-cycle 已退役（历史见 `changelog.md` 与 `gem5-diff-vs-other-isas.md` 头部说明）。

## 当前状态（B0–B7 全部落地）

- **解码核心**：`src/arch/dadao/**` 骨架 + 契约驱动的解码表
  （格式/字段/opcode/6 位子表分派/助记符/非法与保留编码；
  `rule_refs` + `legality` 表达式作为执行批次的合法性数据）。
- **B1 执行语义**（`exec/b1.{hh,cc}`，38 条取数存数）：RD/RB/RA/RF 的
  单/多 load/store，纯 C++（不依赖 gem5 头），由 `inst.cc` 的
  `Gem5B1Context` 适配寄存器组/内存；ILLI → `IllegalInstruction`、
  MALIGN → `MalignInstruction`（先 panic 报地址/宽度，B6 接 trap 向量）、
  内存 fault 原样返回。大端字节序与 48 位地址回绕在核内完成。
- **B2 执行语义**（`exec/b2.{hh,cc}`，8 条 rwii 立即数）：`or.w`/`andn.w`/
  `set.zw`/`set.ow` 的 RD/RB 变体与 `set.w` RF 变体，按 `entry->id` 分派
  （同名助记符 RD/RB 不混淆）；`wpN` 选择 wyde、`immu16` 无符号分片拼接、
  其余 48 位按各指令清 0/置 1/保持；RD/RB 目的 0 ⇒ ILLI（先于寄存器访问），
  `set.w rf0` 合法且按 FCSR 写掩码（`wp2`→`[33:32]`、`wp0`→`[4:0]`、
  `wp1`/`wp3` 写无效）。共享接口（`Fault`/`Bank`/`Target`/`RegAccess`/
  `fieldValue`）上移到 `exec/common.hh`，B1 语义不变。
- **B3 执行语义**（`exec/b3.{hh,cc}`，42 条 64 位运算/地址运算）：128 位
  加减乘与无进位乘（`rrrr` 双目的高低半 + 进位/借位）、18/12 位立即数算术与
  比较、位扫描/位计数（有效位上界 `hd`）、64 位逻辑与移位/循环移位、符号/零
  扩展、逐块反转、除余定值语义（除零/`INT_MIN÷−1`）与 RB 加减/比较、`aip.si`
  IP 相对寻址；按 `entry->id` 分派，静态 ILLI 先于任何寄存器读。
- **B4 执行语义**（`exec/b4.{hh,cc}`，63 条 32/16/8 位运算 +
  `rev.t/w/b`）：源先按宽度截断再运算，结果写满 64 位（`u` 零扩展、
  `s` 符号扩展），`cmp` 的 −1 为 64 位全 1；除零/`INT_MIN÷−1` 定值；
  `orrr` 移位量取 `rdhd` 低位（天然 mod W），`orri` 的 `immu6 ≥ W`
  ⇒ ILLI；`rev.t/w/b` 每块内按 one-hot `k` 反转单元顺序（`k ≥ S` ⇒ ILLI）。
  按 `entry->id` 分派，静态 ILLI 先于任何寄存器读；无访存路径。
- **B5 执行语义**（`exec/b5.{hh,cc}`，29 条块搬移/条件赋值/控制流/RAS）：
  9 条寄存器块搬移（RD/RB/RA/RF 组间与组内，64 位二进制不变；`immu6=0`/
  越界/目的 0/同组重叠 ⇒ ILLI，`rf0` 目的按 FCSR 写掩码、`ra0` 按不透明
  64 位传输；`rf2rf` 目的区间含 `rf0` ⇒ ILLI、源 `rf0` 合法，整 64 位逐位复制）；5 条条件赋值（`cs.n/z/p` 写 `rdhb`、`cs.eq/ne` 写 `rdhc`，
  先读全部源再写、条件不成立写回原值）；10 条条件跳转 + 2 条 `jump` +
  2 条 `call` + `ret`，地址按 64 位全宽计算（`rb0 + (sext(imm)<<2)`，
  `rrii` 为 `rbha + rdhb + (sext(imms12)<<2)`），48 位截断交地址空间；
  RegRAS/MemRAS 状态机 C1/C2/C3a/C3b 与 D1/D2/D3/D4a/D4b（`RACNT`/
  `MRPTR`、递归折叠、MemRAS 大端换出/读回、RASOF/RASUF 与访存异常精确）。
- **B6 执行语义**（`exec/b6.{hh,cc}`，30 条系统/原子/屏障）：
  `swym`（架构 no-op；`N = immu18[11:0]` 为时延参数，总时延 2 + N 拍、执行期间不取中断，
  `immu18[17:12]` SBZ 非零 ⇒ ILLI，`swymHint` 只带 N）；`trap`/
  `escape`/`cfx2rd`/`cfx2rc`（cfxha 保留 6–14/16–31/33–60 ⇒ ILLI；`escape cfxHA`
  单操作数，`imms18` 必须为 0（非 0 ⇒ ILLI），无旧偏移/帧选择位；返回模式/cfx/IP
  取自当前 cfx 的 `cg5` 出口意图 `rc0`–`rc3`，`rc2` 整字写目标 monitor 的 `cg15 rc2`；
  目标不得升权/未实现/无 monitor ⇒ `CFXESC`；`cfx2rd/cfx2rc` 未建模组合 ⇒
  CFXREG、`trap` 控制转移 `trapTo`、帧错误 ⇒ CFXESC；`cfx2rd` 目的 `rd0`
  丢弃写不 ILLI）；`fence`（`immu18[17:12]` SBZ、`pred/succ` 六位掩码、
  `cfxha=0` = all cfx、`pred=succ=0` 合法 no-op，`ordering()` 为平台接入点）；
  `lr.*`/`sc.*` 各 12 条（宽度 8/4/2/1 × 存储序 nn/an|nr/ar，按 `entry->id`
  分派；`lr` 大端读并置保留——`.o` 写满 64 位，`.t/.w/.b` **只写低 32/16/8 位、
  高位保持原值**（`SimRISC-12`，既不零扩展也不符号扩展）；`sc` 精确地址+
  宽度匹配后条件写并置
  `rdHB=0/1`，无论成败清本 hart 保留；`lr` 的 `hb != rd0` ⇒ ILLI、`sc` 的
  `rdHB = rd0` ⇒ ILLI；非 `.b` 未对齐 ⇒ MALIGN；MALIGN/访存 fault 精确、
  不消费保留）。保留标记由每线程 `ISA` 单槽持有（精确地址 + 宽度，F8.1），
  `clear()` 复位、不做检查点序列化。
- **B7 执行语义**（`exec/b7.{hh,cc}` + `exec/fp_soft.{hh,cc}`，53 条浮点）：
  12 族 = fma 2 / cs_rf 3 / classify 2 / convert_ff 2 / root 2 / convert_f2i 8 /
  convert_i2f 8 / roundint 2 / arith 12（add/sub/mul/div/rem/sclb）/ sign 4 /
  compare 4 / minmax 4，按 `entry->id` 分派（`ft*`/`fo*`、`2it`/`2ut`、
  `qcmp`/`scmp`、`sgnn`/`sgnj` 只差表项）。值语义在 `exec/fp_soft.cc`：
  **纯整数、位精确**的 IEEE 754-2019（`unsigned __int128` 精确积/127 位窗口
  对齐/长除法/整数开方），**不使用**宿主 `float`/`double`、`<cmath>` 结果、
  `fesetround`/`fetestexcept` 或外部 softfloat 库；四种舍入（RNE/RTZ/RDN/RUP）
  共用单一 round-and-pack，UF 按 **舍入后** tininess 且仅 tiny+inexact 置位，
  fma 精确积只舍入一次，rem 用整数长除法（商最近、平局取偶、结果精确无标志）、
  scaleB 指数 `rdHD`（rd 组有符号 64 位，大 `n` 直接判 OF/UF，不迭代）、
  f2i 饱和 + NX/ NV、root 仅 n=2（整数 `isqrt` + 精确中点比较）、
  minmax 为 `minimumNumber`/`maximumNumber` 严格版（−0<+0、单 NaN 返回数、
  双 NaN canonical、sNaN⇒NV）、compare 无序一律 canonical qNaN（quiet 与
  signaling 只差 `NV`）。
  静态合法性（`dst_rf0`/`dst_rd0`/`mreg_zero`/`mreg_range_overflow`/
  `mreg_range_overlap`/`encode_onehot`/`encode_fp_root_n`）先于任何寄存器读；
  块形式按序号递增逐对先读后写；标志 sticky-OR 进 `rf0[4:0]`，无标志不写 `rf0`。
- **B7 模型选择**（spec 未规定处，**非 spec 断言**）：① `ft` 结果只写低 32 位、
  保留 `[63:32]`（与 B1 `ld.t` 一致）；
  ② `ft2it`/`ft2ut` 等 32 位 f2i 结果按 SimRISC 约定**符号/零扩展**到 64 位 rd
  （与 SimRISC-08 的 `.st`/`.ut` 一致）；③ signaling compare 的 unordered 置
  NV（用户 2026-11-02 裁定 3）。
  （`rootn(±0,2) = +0` 原为此列第 2 项，已由 spec 明文规定；
  compare 的 unordered 结果同理由 spec 规定为 canonical
  qNaN —— 二者都已不再是模型选择。）
- **B0–B7 全覆盖**：263 条全部有执行核；`inst.cc` 的 `batch<1 || batch>7`
  仅作防御分支（返回 `UnimplementedInstruction`），未匹配/保留编码仍返回
  `IllegalInstruction`（ILLI）。不做跨批混写。
- **断言**：263 行逐条解码断言（`decode-assertions.tsv`）+ 391 条非法/保留/
  身份回归用例（`decode-negative.tsv`），由 `make check-gem5-decode` 运行；
  B1 执行断言 `exec/b1_test.cc`（38/38）由 `sim/tools/gem5/check_b1.py`、
  B2 执行断言 `exec/b2_test.cc`（8/8、逐 wyde/立即数分片/FCSR 掩码/ILLI）
  由 `sim/tools/gem5/check_b2.py`、B3 执行断言 `exec/b3_test.cc`（42/42、128 位
  高低半/立即数边界/one-hot/循环移位/有符号无符号比较/除余定值/64 位写满）
  由 `sim/tools/gem5/check_b3.py`、B4 执行断言 `exec/b4_test.cc`（63/63、non-B4
  200/200、窄位宽截断/扩展/舍入/比较/移位/rev/ILLI）由 `sim/tools/gem5/check_b4.py`、
  B5 执行断言 `exec/b5_test.cc`（29/29、non-B5 234/234、块搬移范围/重叠/
  `rf0`/`ra0`、条件边界、64 位地址、RAS C1–C3b/D1–D4b、精确异常）由
  `sim/tools/gem5/check_b5.py`、B6 执行断言 `exec/b6_test.cc`（30/30、non-B6
  233/233、`rule_refs` 5/15/12、swym/fence 掩码 4096×2/`lr` 窄写高位保持+MALIGN+
  hb、`sc` 成功失败+宽度截断+精确 fault、CFXREG/CFXESC、保留单槽覆盖与消费）
  由 `sim/tools/gem5/check_b6.py` 编译运行（`swym` 合法性/立即数由 `exec/b6_test.cc`，
  RTL 原子性由 `hdl/tools/chipyard/swym/check_swym.py`）；B7 执行断言 `exec/b7_test.cc`
  （53/53、non-B7 210/210、静态 ILLI 零读写、各族边界/标志/舍入/NaN/Inf/±0/rem/
  sclb/f2i/fma/minmax/compare、FCSR sticky、ft 高 32 位、`rdHD` 字段陷阱）由
  `sim/tools/gem5/check_b7.py` 编译运行，并由 `sim/tools/gem5/b7_ref.py`（独立
  `Fraction` 精确模型）做 **3946 条**位级差分（目标寄存器 + 新 FCSR 逐位相等，
  `oracle mismatch=0`；fma/minmax/roundint 另与 `tdd/inst` 的 oracle 三方交叉）
  （均不进 gem5 二进制，不改 `tdd/**`）。
- **静态合法性增量**：`ftsclb`/`fosclb` 第三操作数 `rfhd/rf` → `rdhd/rd`
  （同 `orrr` 编码；旧 rf 写法为负例守护）；12 条 `sc.*`
  的 `rdhb != rd0`（`dst_rd0`）合法性数据 + 28 条合法性断言（sc 目的 rd0
  ⇒ ILLI、`rdhc=rd0` 仍合法、scaleB 指数 `rdhd=0` 合法）。
- **B1–B7 边界**（重算）：38 / 8 / 42 / 63 /
  29 / 30 / 53。

## SE 平台

- **构成**：`DadaoAtomicSimpleCPU`（`BaseAtomicSimpleCPU` + `DadaoISA`/
  `DadaoDecoder`/`DadaoMMU`/`DadaoInterrupts`）、`DadaoMMU`/`DadaoTlb`
  （宿主页表直通翻译，无 PTW/PTBR）、`DadaoInterrupts`（无中断源）、
  `DadaoSEWorkload`（`Process::Loader` 钩子 + syscall 分发）、
  `DadaoISA::Process`（ET_EXEC 装载、初始栈/argv/auxv、MemRAS；`PT_INTERP`
  解释器由 gem5 既有 `ElfObject`/`updateBias`/`interpImage` 装载）。
- **边界**：`ET_EXEC`（`ET_DYN`/PIE 显式拒绝；`PT_INTERP` 见「动态链接装载器」）；
  syscall 面 = `set_tid_address`/`write`/`writev`/`exit`/`exit_group` +
  `ioctl` 的 `TIOCGWINSZ`/`TCGETS` 子集（musl `__stdout_write` 探测终端所需，
  返回 `-ENOTTY`）+ 下列 guest 内存管理、文件 I/O、时钟、信号、资源限制、
  进程信息；其余号与未建模的 ioctl request 一律 `fatal` **带号与 pc**
  （不静默）。
- **动态链接装载器**：`ET_EXEC` + `PT_INTERP` 放行——解释器由
  gem5 既有 `ElfObject`/`Process::updateBias`/`interpImage` 装到 mmap 窗口
  顶（`getStartPC()` = 解释器入口）；解释器须 DADAO/大端/**`ET_DYN`**（静态
  `ET_EXEC` 解释器明确 `fatal`，不静默进入 VA 0 fault），主程序 `ET_DYN`/PIE
  仍显式 `fatal`（不静默）。auxv 补齐 musl ldso 启动所需：`AT_BASE`（解释器装载基址，静态
  为 0）/`AT_FLAGS`/`AT_UID`/`AT_EUID`/`AT_GID`/`AT_EGID`/`AT_SECURE`/`AT_EXECFN`
  （执行文件名，独立于 `argv[0]`），保留 `AT_PHDR`/`AT_PHNUM`/`AT_PHENT`/
  `AT_ENTRY`/`AT_PAGESZ`/`AT_RANDOM`；身份字段 `AT_UID/EUID/GID/EGID` 取**宿主
  creds**（`::getuid()` 等，与 SE `getuid` 系统调用及 QEMU `create_elf_tables()`
  同源；用户 2026-11-08 裁定「A：改 auxv 为宿主 creds」），`AT_SECURE=0`。
  `configs/dadao/se.py` 增
  `--interp-dir`（`m5.core.setInterpDir`，须在 `Process()` 构造前——`PT_INTERP`
  在 `ElfObject` 构造时解析）与 `--redirect APP=HOST`（`System.redirect_paths`，
  等价 QEMU `-L` 的 guest 根）。`Process::init()` 在 SE 配置里按线程上下文重复
  调用，而基类 `updateBias()` 不幂等（会把解释器按 8 GiB × 次数上移），故
  DADAO 侧只应用一次。**边界**：本轮只保证 ldso 启动并越过 `_dlstart_c` 的
  `AT_BASE` 分支；其它 DSO 的文件映射 `mmap` 见下条，解释器页
  亦未进权限影子（同上）。
- **文件映射 `mmap` 与 ldso 装载**：非匿名 `mmap` 经
  `FileFDEntry` 取宿主 fd，交 `MemState::mapRegion(..., sim_fd, offset)`
  由 VMA 建宿主文件映射、首触页时拷贝；宿主映射在 `mapRegion` 时即建立，
  **guest `close(fd)` 后映射仍有效**。校验：`offset` 必须 64 KiB 页对齐
  （`EINVAL`）；fd 必须已打开且为常规文件（否则 `EBADF`/`ENODEV`；只写 fd
  上的 `PROT_READ` 与非只读 fd 上的可写 `MAP_SHARED` 为 `EACCES`）；
  `PROT` 只接受 R/W/X/SEM，`MAP_SHARED`/`MAP_PRIVATE` 恰取一个。`offset` 起点在 EOF 之后时按 QEMU `mmap_h_lt_g()` 转为匿名映射；
  跨 EOF 的尾页由 VMA 截断成零页（Linux 为 SIGBUS，SE 无该模型）。
  每个被映射的 DADAO ELF 在映射前逐 `PT_LOAD` 断言
  `(p_vaddr − p_offset) % 65536 == 0`，不满足则 `fatal` 带段号/值（lld
  `defaultMaxPageSize=0x10000` 的产物满足；不静默错位）。地址窗口：
  `brk` 上限与 `MAP_FIXED`/`mremap`/`munmap` 复用上界统一取
  `min(stackMin, 解释器基址)`（`mmapCeiling()`）；本棵 gem5 的
  `ElfObject::mapSize()` 恒为 0，故解释器基址实测 = `MmapWindowEnd`（8 GiB），
  窗口约束对现有产物是强校验（越过 8 GiB 的 `brk`/`MAP_FIXED` 被拒），
  解释器区间无需占位 VMA。`mprotect` 沿用真实按页权限
  （RELRO 的只读保护生效），未新增建模；**已知限制**：`MAP_SHARED` 只读语义
  保留，写回文件不建模（VMA 是宿主 `MAP_PRIVATE` 拷贝，与文件
  I/O 同口径）。
- **guest 内存管理**：`brk`(214，Linux 语义：`brk(0)` 查询、
  失败返回旧 brk；堆不吞映像、不越过 mmap 窗口)、`mmap`(222，**匿名与
  文件** `MAP_PRIVATE`/`MAP_SHARED` 与 `MAP_FIXED`/`MAP_FIXED_NOREPLACE`/
  `MAP_GROWSDOWN`；文件映射见下条)、`munmap`(215)、`mremap`(216，原地伸缩 / `MREMAP_MAYMOVE` /
  `MREMAP_FIXED`)、`mprotect`(226，**真实按页权限**，`PROT_GROWSDOWN` 按内核
  `mm/mprotect.c`：请求区间与 VMA 重叠时从 `vma->vm_start` 生效（起点在 VMA
  内部或之下但仍有重叠都返回 0），无重叠 `ENOMEM`，非 `MAP_GROWSDOWN`
  `EINVAL`；`PROT_SEM` 接受并忽略)。
  VMA 走 `MemState::mapRegion`/`unmapRegion`/`updateBrkRegion`/`remapRegion`，
  物理页仍由 `fixupFault` 惰性分配；mmap 窗口上界
  `DadaoISA::MmapWindowEnd` = 8 GiB（堆与 mmap 共用 `[映像末, 8 GiB)`
  相向增长）。权限影子 `Process::protMap`（页对齐、R/W/X 三位）由
  `arch/dadao/tlb.cc` 在每次 CPU 取指/读写前检查：映像按 ELF `PT_LOAD` 的
  `p_flags` 注册，栈/堆/MemRAS/sigtramp/每个 mmap 与 brk 页按各自属性注册，
  `munmap`/`mremap`/`fork`(`CLONE_VM` 共享、fork 复制) 同步维护。写只读页、
  访问 `PROT_NONE`、执行不可执行页都会成为 guest 可见的 `SIGSEGV`
  （`si_code=SEGV_ACCERR`，`si_addr` 是触址；handler `sigreturn` 后重试故障
  指令，与 Linux 相同），不再静默成功。`MAP_GROWSDOWN` 映射触到下方未映射页时
  按 Linux `expand_downwards()` 向下增长，受 `RLIMIT_STACK`/`RLIMIT_AS` 约束，
  越限投递 guest `SIGSEGV` 而不是模拟器 abort。系统调用的功能拷贝不做权限
  检查（缓冲区复制走 `SETranslatingPortProxy`，失败仍是 `EFAULT`）。**已知限制**：
  `mprotect` 对地址空洞按 QEMU user 口径返回 0 且不建映射（内核会 `ENOMEM`）。
- **参数 bank 与路径解析**：SE 侧的 `dadaoArgmask()` 与 musl
  `arch/dadao/syscall_arch.h:__dadao_argmask()`、QEMU
  `linux-user/dadao/cpu_loop.c:dadao_argmask()` 逐项相同（L1 门控
  `check-syscall-abi` 三方比对，含 mask `0x00` 行；另有两个 musl 无此名的
  gem5 专有号：`tgkill`(131) mask 0，legacy `time`(1062) mask `0x01`）。
  dispatch 的每个 arm 只经 `SyscallArgs` 按位置取参（第 i 个参数由 mask 决定
  在 RD 还是 RB，两 bank 各自从 16 计数），源码里不再逐处手写 `rd16`/`rb16`
  —— 门控同时断言 dispatch 无直接 bank 读取、且每个 `case` 都有表行。路径
  解析把 guest 路径先绝对化再做词法归一化（折叠 `//`、去掉 `.`、`..` 在 guest
  根处截断、保留结尾 `/` 与 `.`/`..` 的目录要求）才做 redirect 映射：root
  redirect 下 `/..` 仍是 guest 根，`chdir` 后的 cwd 也成为绝对名（此前相对
  cwd 在 redirect 下会落到宿主 cwd）。`newfstatat` 的 `pathname == NULL`
  与 Linux 一致返回 `EFAULT`（`AT_EMPTY_PATH` 也要求 `""` 才操作 fd）。
  **已知差异**：归一化是词法的，`link/../x`（`link` 指向更深的目录）会弹出
  链接本身而非其目标——未实现 guest 符号链接解析器，跟随符号链接仍由宿主内核
  完成。探针 `tdd/tools/se/check_se_path_resolution.py` 与宿主 Linux
  逐项对照（绝对+dirfd、相对+dirfd+redirect、`..`、空路径/`AT_EMPTY_PATH`、
  `/` 与非 `/` 结尾）。
- **文件 I/O**：`openat`/`close`/`read`/`readv`/`pread64`/
  `lseek`/`fstat`/`newfstatat`/`getdents64`/`dup`/`dup3`/`fcntl`
  （`F_GETFD`/`F_SETFD`/`F_GETFL`/`F_SETFL`/`F_DUPFD`/`F_DUPFD_CLOEXEC`/
  `F_GETLK`/`F_SETLK`/`F_SETLKW`）/`statfs`/`faccessat`（含 `faccessat2`）/`utimensat`（`pathname == NULL`
  即 `futimens`）/`readlinkat`/`unlinkat`/`mkdirat`。guest fd 表复用
  `FDArray`/`FileFDEntry`（guest fd → 宿主 fd 透传），路径按
  `Process::tgtCwd`/redirect 解析并支持 dirfd 相对路径组合；`stat`/
  `statfs`/`linux_dirent64`/`timespec` 按 `contract-abi` 大端打包。`stat`
  是 DADAO uapi 的 **144 B** 布局（`arch/dadao/include/uapi/asm/stat.h`，
  ABI 0.9.5：`nlink@24`/`uid@32`/`size@56`/`blksize@64`/`mtime@104`，
  `st_nlink`/`st_blksize` 均为 64 位；`fstat`/`newfstatat`/pipe 合成 stat
  共用同一 packer），`statfs`/`linux_dirent64` 仍为 asm-generic 64-bit；
  错误码取宿主 `errno`（`EBADF`/`ENOENT`/
  `EISDIR`/`ENOTDIR`/`EEXIST`/`EINVAL`/`EMFILE`…）。`dup3`/`dup2` 是 Linux
  的**原地替换**语义：目标槽已占用时用宿主 `dup2` 接管该 fd 号、不占新
  descriptor（fd 表满仍成功），不是「先 `dup` 再关目标」。**已知限制**：无权限
  模型，宿主权限透传；`fcntl` 只实现 tset 用到的命令，其余 `fatal`；
  `getdents64` 的本机转换假定宿主 `linux_dirent64` 与 guest 同宽（64 位
  宿主成立）；`faccessat`/`faccessat2` 支持 `AT_EMPTY_PATH`（空路径按 fd
  操作、`AT_FDCWD` 取工作目录、pipe fd 按 0600 inode 判定；无该标志的空
  路径 `ENOENT`，未知位 `EINVAL`，其余转发宿主 `faccessat2`）。**输出捕获口径
  **：guest fd1/fd2 分别落两个宿主文件
  （`--guest-stdout`/`--guest-stderr`），每次 `write`/`writev` 逐次透传、两路
  不合并；判据按 `sdd/process/Process-09` **分通道逐字节**比对（stdout 对
  stdout、stderr 对 stderr，各自独立），上游单流参考由拆分器按源码的 stderr
  格式串拆两路。`ISS-362`/`ISS-367`（`neural`/`pcompress2`）的「同长度不同
  内容」是旧驱动把两路按 stdout 在前拼接、而单流参考按 stderr 在前（上游
  `RunSafely.sh` 单流 + stderr 无缓冲/glibc stdout 全缓冲），属捕获模型差异，
  非 FP/格式化/截断：两例两路逐字节一致（311+40 B、82292+40 B）。
- **文件权限（ISS-346）**：`fchmod`(52)/`fchmodat`(53)/
  `fchmodat2`(452)。锁定号表里**没有** `chmod(2)` 号——musl 的 `chmod()` 就是
  `fchmodat(AT_FDCWD, path, mode)`，QEMU 的 dadao 号表同样只有这三个——故三个
  入口即 guest 全部 chmod 面。SE 无自有权限模型，改的是宿主文件（与 QEMU
  user mode 透传同口径）：`ENOENT`/`ENOTDIR`/`EACCES`/`EPERM`/`ELOOP`/
  `EBADF` 都是内核答案；`mode` 取 `S_IALLUGO` 位（高位静默丢弃，**不**
  `EINVAL`）；末级符号链接默认跟随（Linux 无 `lchmod`）。`fchmodat2` 的
  `AT_SYMLINK_NOFOLLOW` 走宿主 `fchmodat2`（宿主无此调用 ⇒ `ENOSYS`，与
  QEMU 一致；对符号链接 `EOPNOTSUPP`），`AT_EMPTY_PATH` 空路径按 fd 操作
  （`AT_FDCWD` 取工作目录），无该标志的空路径 `ENOENT`，未知标志位
  `EINVAL`（先于读路径）。目标路径经 `resolveGuestPath()`（dirfd 相对、
  `..`、redirect）解析，与其它路径 syscall 同一逻辑。**已知限制**：pipe fd
  的 inode 模式是 `doFstat` 的固定 `S_IFIFO|0600`，chmod 一个 pipe 返回成功
  但不改该固定值（宿主对自有 pipe 也返回成功），故 stat 回的 pipe 模式不随
  chmod 变化。探针 `tdd/tools/se/check_se_chmod.py`：同一 C 源在宿主
  Linux（oracle）、gem5 SE、qemu-user 三引擎各跑一棵**独立**树，54 条断言
  逐行一致、三侧 `SUMMARY fails=0`。**不入跨引擎断言的已知差异**：①
  `fchmodat(bad_dirfd, 绝对路径)` 宿主 glibc 判 `EBADF`、内核忽略 dirfd（gem5
  按内核）；② `fchmod(O_PATH fd)` 内核 `EBADF`，musl 的 `/proc/self/fd/<fd>`
  回退在 QEMU（guest fd == 宿主 fd）下成功、gem5 下仍失败。
- **时钟**：`clock_gettime`（`CLOCK_REALTIME` 宿主时钟；
  `CLOCK_MONOTONIC`/`CLOCK_PROCESS_CPUTIME_ID`/`CLOCK_THREAD_CPUTIME_ID`
  为 `floor(curTick × 1e9 / sim_clock::Frequency)` 的模拟纳秒，与
  1e9 ticks/s 口径同源）、`clock_getres`（1 ns）、
  `gettimeofday`/`time`（宿主，同 QEMU user 的透传口径，使宿主文件时间戳
  可比）、`nanosleep`（Linux 语义：请求按 `EINVAL` 规则校验、零请求立即
  返回、`rem == NULL` 合法；睡眠本身是**事件队列上的 guest 时间推进**——
  挂起调用线程、到点由事件写 `rd8 = 0` 并激活，被信号打断则由该信号的
  投递路径取消事件、回写剩余时间并返回 `EINTR`，不阻塞宿主线程）。
  未知 clock id 返回 `-EINVAL`。
- **信号与进程信息**：`rt_sigaction`(134)/
  `rt_sigprocmask`(135)/`rt_sigpending`(136)/`rt_sigreturn`(139)/
  `sigaltstack`(132)/`kill`(129)/`tkill`(130)/`tgkill`(131) 的单进程自投递面：
  屏蔽/挂起/解除后投递、`SIG_IGN`、默认动作（`SIGCHLD`/`SIGURG`/`SIGWINCH`/
  `SIGCONT` 忽略，其余终止并以 `128+N` 结束仿真）、`SA_ONSTACK`/
  `SA_NODEFER`/`SA_RESETHAND`/`SA_SIGINFO`。信号帧写在 guest 栈（或备用栈）
  上并按 guest ABI 布局：帧体 2376 B = 128 B `siginfo_t` + 2248 B `ucontext_t`
  （`uc_flags`/`uc_link`/`uc_stack`/128 B `uc_sigmask` 共 168 B，`uc_mcontext`
  在偏移 168）。`uc_mcontext` 为 `mcontext_t`（= 内核 uapi 的
  `struct sigcontext`）2080 B：2048 B 寄存器文件 `__dadao_user_regs`（四组
  各 64 槽 `rd/rb/ra/rf`，偏移 0/512/1024/1536；PC 槽为 `rb[0]`）+ 4 个保留
  字；musl `arch/dadao/bits/signal.h` 与 `arch/dadao/pthread_arch.h`
  （`#define MC_PC rb[0]`）、内核 uapi `asm/{sigcontext,ucontext}.h` 同此。
  全部大端；handler 入口 `rb1=frame`、`rd16=sig`、`rb16=&siginfo`、
  `rb17=&ucontext`，返回地址压入 RegRAS/MemRAS 指向 sigtramp 页
  （`set.zw rd15,wp0,139; trap cfx0,0`）。`sigreturn` 按投递时记录的帧栈
  （缺记录回退 `rb1`）恢复 PC（`rb[0]`）/`rd[1..63]`/`rb[1..63]`/ra/rf/掩码/备用栈（`rd[0]` status 不回读、由内核显式置 `DADAO_STATUS_USER`；`ra[0]`
  掩 `0x003F_FFFF_FFFF_FFFF`）——handler 可原地改写帧（musl 的取消处理依赖
  `uc_mcontext.regs.MC_PC` 与 `uc_sigmask` 可写）。`pthread_cancel.c` 的
  `#ifdef CANCEL_GOT` 分支只有 `arch/sh` 定义 `CANCEL_GOT`；DADAO 未定义、
  该分支未编译到，`mcontext_t` 也没有 `MC_GOT` 字段（若将来启用须给寄存器
  文件扩槽并改 `regs.MC_GOT`）。`sigaltstack`
  下限 `MINSIGSTKSZ = 2376`（与帧长一致）。进程信息：`uname`(160，
  宿主身份 + `machine="dadao"`，同 QEMU)、`sysinfo`(179，宿主值按
  asm-generic 64-bit 布局)、`getpid`/`gettid`（SE 进程 id）、`getppid`、
  `getuid`/`geteuid`/`getgid`/`getegid`（宿主身份，与 `stat` 报告的
  st_uid/gid 一致）、`getcwd`(17)。**已知限制**：`kill` 按 Linux 选目标
  （`pid>0` 查 alive 进程表、`0` 同进程组、`-1` 全部可发进程、`<-1` 进程组
  `-pid`、`sig==0` 只做存在性探测、无目标 `ESRCH`）；`tgkill` 校验 tgid
  （`tgid<=0||tid<=0` ⇒ `EINVAL`，tgid/tid 不在同一线程组 ⇒ `ESRCH`，
  可指向其它进程的线程）；`sigaltstack` 接受 `SS_AUTODISARM`（Linux
  `SS_FLAG_BITS` 口径，交付时置 `sas_ss_reset`、sigreturn 从帧恢复），
  其它未知位才 `EINVAL`；`SIGSTOP`/`SIGTSTP` 等 stop 系按终止处理（无作业控制）；
  `rt_sigsuspend` 未实现（显式 `fatal`）；访问权限违例已按 guest `SIGSEGV`
  投递（`si_code=SEGV_ACCERR`）；无映射的页错误仍是
  simulator/loader 的 panic（SE 平台既有行为，guest 空指针即此）；信号帧镜像
  四组寄存器（含 `ra` 组与 `ra0`），隐藏 `rasBase` 仍依赖 handler 的
  push/pop 平衡（同 QEMU linux-user 口径）。
- **资源限制**：`prlimit64`(261)（musl 的 `getrlimit`/
  `setrlimit` 也走它；旧号 163/164 同样实现）。16 个 `RLIMIT_*` 按进程保存，
  初值 `RLIM_INFINITY`；`RLIMIT_NOFILE` 初值 = guest fd 表大小 1024，并在 fd
  分配（`dup`/`dup3`/`openat`/`fcntl(F_DUPFD)`）处强制（超限 `EMFILE`，
  `dup3` 目标越界 `EBADF`）。三个内存限额按 guest 地址空间记账并强制：
  `RLIMIT_AS` 用量 = 权限影子里的全部已映射页（主栈按映射区间计入），
  `mmap`/`brk`/`mremap` 增长时超限分别 `ENOMEM`/返回旧 brk；`RLIMIT_DATA`
  用量 = 可写页（含主栈），私有可写 `mmap` 与 `brk` 增长都检查，`munmap`
  立即把页从记账中移除，`cur=0` 的 Valgrind workaround 与内核/QEMU 一致
  （软限 0 时按硬限）；`RLIMIT_STACK` 未设时读回主栈映射区间
  `MAX(--max-stack, 32 页)`（默认 8 MiB，与 QEMU 相同），设置后限制
  `MAP_GROWSDOWN` 映射的申请与向下增长。**与 QEMU user 的已知差异**（按 Linux
  口径实现，双引擎探针里标 `local:`）：升硬限 SE 返回 `EPERM`（QEMU
  不做特权检查）；`mprotect(PROT_GROWSDOWN)` SE 按内核 `mm/mprotect.c` 实施
  （内部/之下但重叠 ⇒ 从 `vma->vm_start`、0；无重叠 ⇒ `ENOMEM`；非
  `MAP_GROWSDOWN` ⇒ `EINVAL`），QEMU user 对该 target 恒返回 `EINVAL`；
  `MAP_GROWSDOWN` 的运行时向下增长 SE 按 Linux 实现（QEMU user 交给宿主
  `mmap`，不按 guest `RLIMIT_STACK` 记账）；`mremap` 增长处的 `RLIMIT_AS`
  **已对齐**：SE 按 Linux `may_expand_vm` 检查（4 MiB→100 MiB
  增长为 `ENOMEM`），QEMU 在 `target_mremap` 的增长（含
  `MREMAP_FIXED` 目标）上按 guest `RLIMIT_AS` 记账；双引擎探针 43 条断言
  逐行一致。对齐之前 QEMU 只覆盖 `target_mmap` 的 `mmap` 路径、
  `mremap` 增长漏检（该历史差异留此备查）。
  这些差异未触达当前静态语料（基线无新增 `gem5_only_fail`）。
- **IPC 与多进程**：`pipe2`(59)、`socket`(198)/`socketpair`(199)/
  `bind`(200)/`listen`(201)/`accept`(202)/`accept4`(242)/`connect`(203)/
  `getsockname`(204)/`getpeername`(205)/`sendto`(206)/`recvfrom`(207)/
  `setsockopt`(208)/`getsockopt`(209)/`shutdown`(210)、`chdir`(49)、
  `clone`(220)（musl 的 `fork`/`vfork`/`posix_spawn` 都走它）、`execve`(221)、
  `wait4`(260)。
  - **pipe 是 guest 对象**：两端都在 guest fd 表里（`DadaoPipeFDEntry`），
    64 KiB 缓冲与两端打开计数由模拟器持有；`dup`/`fork` 共享同一 open file
    description（`FDEntry::clone`）。短读、写端全关 ⇒ `EOF`、读端全关 ⇒
    `EPIPE` + 挂起 `SIGPIPE`。宿主 pipe 会阻塞**模拟器**（能喂数据的是另一
    guest 进程），故不使用。`pipe`(22) 未实现（musl 只发 `pipe2`）。
  - **阻塞统一表达为 `SyscallRetryFault`**：空 pipe 读、写满的 pipe 写、
    子进程未退出且非 `WNOHANG` 的 `wait4`、无连接可取的 `accept`/
    `recvfrom` 都让 CPU 重执行同一 trap（`inst.cc` 读
    `SEWorkload::syscallRetry`），绝不阻塞宿主线程；`O_NONBLOCK` fd 返回
    `EAGAIN`。
  - **socket 只做三个族**：`AF_UNIX`/`AF_INET`/`AF_INET6` 透传宿主
    （sockaddr 的 2 字节 `sa_family` 在 guest 大端与宿主序之间转换，其余
    字段要么是网络序、要么是 `sockaddr_un` 的不透明路径；`SO_RCVTIMEO`/
    `SO_SNDTIMEO` 的 `timeval` 逐字段转换）；其它族 `EAFNOSUPPORT`，未知
    `SOCK_*` 类型 `ESOCKTNOSUPPORT`。
  - **多进程**：一个 guest 进程 = 一个 gem5 `Process` + 一个
    `ThreadContext`（`se.py --num-threads`，默认 64；`system.multi_thread`
    随之打开）。`clone` 复制地址空间与 fd 表（表真共享时 `CLONE_FILES`）、
    子进程 `rb1 = newsp`、`rd8 = 0`；`CLONE_VFORK` 挂起父进程到子进程
    exec/exit。`execve` 重建映像（argv/envp/auxv 仍由 `initState` 那套栈
    构造），保留 pid/ppid/子进程表/`RLIMIT_*`/信号屏蔽与 `SIG_IGN`、按
    `FD_CLOEXEC` 关 fd。`wait4` 返回原始 wait status（`WIFEXITED`/
    `WEXITSTATUS`/`WIFSIGNALED`/`WTERMSIG`）、支持 `WNOHANG` 与 `ECHILD`。
    最后一个进程退出才结束仿真，退出码取主进程状态（同单进程口径）。
  - **已知限制**：① `CLONE_THREAD`（真线程）由接续实现，
    见下一节；② `execve` 只接受 DADAO
    `ET_EXEC`，宿主可执行/其它架构返回 `ENOEXEC`（不崩、不静默）——因此
    需要 guest 根里 DADAO `/bin/sh`、`echo` 的 `functional/popen`/
    `functional/spawn`/`regression/execle-env` 在当前语料下是真实失败
    （QEMU 之所以过，是它把宿主 x86-64 `/bin/sh` 交给宿主内核执行）；
    ③ 无 `poll`/`select`/`epoll`、无 `sendmsg`/`recvmsg`、无 `waitid`；
    pipe 上的 `fcntl` 文件锁返回 `EINVAL`；④ 被信号唤醒的阻塞 syscall 以
    「重新执行」处理（近似 ERESTARTSYS），不是精确的 `EINTR`；
    ⑤ `RLIMIT_NPROC`/`RLIMIT_SIGPENDING` 不强制。
  - **已知限制**：socket fd 上的 `read`/`write` 仍走宿主阻塞调用（语料只用
    `sendto`/`recvfrom`/`accept`，未触发）。**Linux 语义对齐**：
    `wait4` 在「目标不是子进程」时按 Linux 返回 `ECHILD`（存在其它存活子进程
    也不阻塞）；被 `wait4` 回收的 pid 从 `System::PIDs` 释放并按
    `alloc_pid` 规则复用（fork/wait 循环不再无界增长）；`execve` 先用
    `open(O_RDONLY)` 探测可读性（不可读 ELF ⇒ `EACCES`，其它打开失败按
    errno），不再经 loader 的 fatal 中止；`read`/`readv` 在消费数据前先验证
    guest 目的缓冲（映射页直接通过、VMA 页按 `copy_to_user` 惰性分配、
    其余 `EFAULT`），pipe/socket 的 `EFAULT` 不再丢数据。**环境缺口**：语料里的 `popen`/
    `spawn`/`vfork`/`execle-env`/`unix-smail` 需要 guest 根内有 DADAO
    `/bin/sh`、`echo`；SE 没有，`execve` 按语义返回 `ENOEXEC`。QEMU 侧
    之所以通过，是把宿主 x86-64 二进制交给宿主内核执行，属**非同架构
    baseline**，不能据此判 gem5 能力不足。

- **线程、futex 与 TLS**：`clone`(220) 的 `CLONE_THREAD` 面
  （`CLONE_VM|CLONE_SIGHAND` 必须置位、私有栈必须给、`CLONE_SETTLS`）、
  `futex`(98)、`set_robust_list`(99)/`get_robust_list`(100)，以及
  `set_tid_address`/`gettid`/`tkill`/`tgkill` 的每线程口径。
  - **一个线程 = 同一 `Process` 的第二个 `ThreadContext`**：地址空间、
    fd 表、信号 disposition 共享；栈、`rb3`（TP）与每线程 Linux 状态
    （`ThreadState`：阻塞掩码、pending 集合、备用栈、clear-tid、robust
    list、tid）私有。`CLONE_SETTLS` 把 `tls` 参数写进子线程 `rb3`
    （QEMU `cpu_set_tls` 等价，sdd/spec/DADAO-21 + contract-dynlink
    既有的 `rb3=rbtp` 定义）；不分配 TLS block、不另造 TLS 模型。
  - **futex 与 gem5 事件队列**：`FUTEX_WAIT`/`WAIT_BITSET` 把该线程
    `suspend()` 并挂到模拟器自己的等待队列（键 = (进程, 地址) + bitset），
    `FUTEX_WAKE`/`WAKE_BITSET`/`REQUEUE`/`CMP_REQUEUE` 直接把结果写回
    `rd8` 再 `activate()`；带超时的等待在 gem5 事件队列上挂一个
    `AutoDelete` 事件（到时写 `-ETIMEDOUT`）。**不忙等**、不重执行 trap。
    `FUTEX_LOCK_PI`/`UNLOCK_PI`/`TRYLOCK_PI` 按 futex 字里的 owner tid +
    `FUTEX_OWNER_DIED` 建模（SE 无优先级，PI 只做所有权移交；musl 的
    userspace trylock 由 `OWNER_DIED` 位得到 `EOWNERDEAD`）。
    三处 Linux 细节（ISS-345）：`UNLOCK_PI` 先校验调用者
    是否为 owner（`word & FUTEX_TID_MASK != tid` ⇒ `EPERM`，用户字不动）；
    `REQUEUE`/`CMP_REQUEUE` 的返回值是**唤醒数 + 改挂数**之和，负数
    `nr_wake`/`nr_requeue`（第 4 槽按 u32 截断后最高位为 1，与内核 `int`
    参数同口径）⇒ `EINVAL`，被拒调用不唤醒/不改挂任何 waiter；
    `WAIT`/`WAIT_BITSET` 的非法 timespec 与已过期绝对 deadline 在**分配
    `FutexWaiter` 之前**返回 `EINVAL`/`ETIMEDOUT`，不留宿主内存。跨引擎探针
    `tdd/tools/se/{futex_probe.c,check_se_futex.py}`：宿主 Linux
    （oracle）/ gem5 SE / qemu-user 三侧断言逐行一致，并用 gem5 进程
    `ru_maxrss` 的 `leak N` vs `wake N` 峰值差（<4 MiB）守住「早退分支无分配」。
  - **robust list**：`set_robust_list` 保存每线程链表头（长度必须
    `3*sizeof(long)`，否则 `EINVAL`）；`get_robust_list` 回读该头并总是
    报告内核长度（未注册时头为 NULL，同 Linux）。线程退出时按
    `exit_robust_list()` 走一遍链表，把仍被本线程持有的 robust mutex 标
    `FUTEX_OWNER_DIED` 并 wake 一个等待者。
  - **线程退出/join**：`SYS_exit` 只结束本线程（最后一个线程才结束进程）；
    退出时清 `CLONE_CHILD_CLEARTID`/`set_tid_address` 的字并 wake 一个
    等待者（musl 的 `__tl_lock` 靠它放锁），`exit_group` 与致命信号仍结束
    整个进程。`pthread_join` 走 `detach_state` futex，无需额外 wait 面。
  - **信号每线程化**：阻塞掩码/pending/备用栈移到 `ThreadState`，
    disposition 仍进程共享；信号可在**指令边界**投递（`ISA::pendingSignal`
    每指令一个 bool 检查），因此纯用户态自旋的线程也能被
    `pthread_cancel`（musl 异步取消）。`rt_sigreturn` 用投递时记录的帧栈
    （`ThreadState::signalFrames`）而不是只信 `rb1`：musl 的取消处理器
    返回 trampoline 时 SP 可以不等于帧基址。
  - **LR/SC 跨 hart 失效**：任何 hart 的 store 都会清掉**另一** hart 对
    「同一精确地址 + 同一访问宽度」的保留标记（contract-isa §LR-SC），
    这是 musl 的 `a_cas`/引用计数在多线程下不丢更新的前提。
  - **上下文数**：`se.py --num-threads` 默认 64（每个活动线程/进程各占一个
    `ThreadContext`；语料里 `pthread_cond-smasher` 需要 11 个、`raise-race`
    需要上百个短命 fork 子进程）。
  - **已知限制**：① `clone` 的 `CLONE_VM`（无 `CLONE_THREAD`）仍按 fork
    语义复制地址空间（同 025t），`pshared` 语义只在同一进程内成立；② 线程
    数受 `--num-threads` 限制，超出返回 `EAGAIN`（musl 把任何 clone 失败
    翻成 `EAGAIN`）；③ `FUTEX_WAKE_OP`/`FUTEX_FD` 未建模（显式 `ENOSYS`）；
    ④ `RLIMIT_NPROC` 按活动线程数计；⑤ `regression/raise-race`（100 次
    fork + 1000 次信号）在 120 s 预算内跑不完，归 time budget（能力已有，
    非能力缺口）。

- **页大小**：`PageShift = 16`（64 KiB），`AT_PAGESZ = 65536`（与架构页一致）。
- **初始状态**：PC = `e_entry`、SP = `rb1`、`rf0 = 0x7FF800007FC00000`、
  `ra0` 指向 1 MiB 预置 MemRAS（`MRPTR = 区顶 − 8`，invalid entry = 0）。
- **CLI**：`configs/dadao/se.py --profile user --cpu-type {atomic,minor}
  --binary <elf> [--args "a b"] [--env K=V] [--mem-size] [--max-stack]
  [--guest-stdout/-stderr/-stdin] [--cwd] [--max-insts] [--num-threads]`；
  `--profile user` 是唯一机型（默认，可省略），`--cpu-type` 默认 `atomic`
  （`minor` 见下「SE Minor 时序平台」）；退出码 = guest `status & 0xff`，非 guest
  退出为 125。
- **已知限制**：无 gdb/checkpoint/多核/cache 模型/`atomic|minor` 之外的
  CPU；SEE 异常帧仍 panic。
- **页大小对照**：`qemu-dadao` 的 4 KiB 页是 QEMU 侧缺陷，已由 QEMU 改为 `TARGET_PAGE_BITS=16`；本任务现场 `pagesz` 在 gem5 与 qemu 两侧均
  `$?==0`（65536）。

## SE Minor 平台（并入 `se.py`）

- **历史说明（2026-12-16 用户裁定）**：gem5 不再维护 `wuming-cycle` 与旧时序
  CPU；原 timing CPU 类、周期表/逐指令时延选项与逐指令时延钩子均已删除
  （历史见 `changelog.md`）。SE 仅保留 `--cpu-type atomic`（默认，功能基线）与
  `--cpu-type minor`（结构时序参考）。
- **入口**：`configs/dadao/se.py --cpu-type minor`；脚本按**模式**命名，CPU 类型是参数
  （与上游 `configs/deprecated/example/se.py --cpu-type` 同构）。
- **构成**：`DadaoMinorCPU`（`BaseMinorCPU` + `DadaoCPU`，`mmu = DadaoMMU()`）→
  `NoncoherentXBar` → 单个 `SimpleMemory`，1 GHz。访存延迟为脚本显式常量
  （`MEM_LATENCY=4`/`XBAR_LATENCY=2`/`BEAT_BYTES=8`，与
  `sdd/data/wuming-cycles.yaml` 的 `memory_system` 块同值），可用
  `--mem-latency`/`--xbar-latency`/`--beat-bytes` 覆盖；不读周期表。
- **两阶段数据路径**：Minor 的 LSQ 调 `initiateAcc`/`completeAcc`，普通访存与
  `ldm/stm` 宏操作各元素都走真实请求/响应；非访存指令按 Minor 流水线结构计时。
- **CLI（minor 专属，`atomic` 下传即报错）**：`--mem-latency`/`--xbar-latency`/
  `--beat-bytes`、`--mem-base`（Tiny SRAM 窗口；默认 0）、
  `--semihost {off,on}`（默认 off）+ `--semihost-argv`/`--console-out`、
  `--trace-field`、`--sim-chunk-ticks`。`--num-threads` 默认 64
  （atomic/minor 相同；fork(2)/clone(2) 的子进程需要空闲 ThreadContext）。
- **退出因**：guest 退出（`exiting with last active thread context`）与
  semihosting `SYS_EXIT`（`semi:<ADP code>`）按 guest 码退出，其余 125。

## FS 平台（Kaiwu-Tiny）

- **构成**：`DadaoFsAtomicSimpleCPU`（`DadaoAtomicSimpleCPU` 的 Python
  子类，`mmu = DadaoFsMMU()`）、`DadaoFsTlb`（identity 翻译 + ROM/SRAM 段
  检查）、`DadaoFsMMU`（独立 SimObject，`itb`/`dtb` 为 `DadaoFsTlb`）、
  `DadaoFsWorkload`（BootROM/SRAM 装载、复位、ELF 校验）、
  `DadaoSemihosting`（v5 25 服务、`rd16`/`rb16`/`rd8`、大端 64 位）、
  `configs/dadao/fs.py`。**无** cache/PTW/PTBR/cfx/user/hmon/smon/设备/GDB/
  checkpoint/多核。
- **`--cpu-type {atomic,minor}`**（默认 `atomic` 保持原状）：
  `minor` 用 `DadaoFsMinorCPU`（MMU 换成本 profile 的 `DadaoFsMMU`），
  挂 `NoncoherentXBar` + 每段一个 `SimpleMemory`，访存两阶段走真实内存系统；
  TLB miss 的 PTW 走查**按 0 延迟**（`fs_tlb.cc`/`node_tlb.cc` 的
  `translateTiming` 就地 `finish`，是后续接走查延迟的接入点）。
- **几何**（与 `tdd/shared/machine-profiles.yaml` `tiny` 逐项一致）：
  BootROM `0xffff_ffff_0000` 64 KiB（读/取指；写 ⇒ ILLI）；SRAM
  `0xffff_ff00_0000` 8 MiB；raw 基址 `0xffff_ff01_0000`、前 `0x100` 零、
  应用入口 `0xffff_ff01_0100`、`SP=0xffff_ff7e_ff00`；ELF `e_entry` 在
  BootROM（crt 设 SP 后跳应用入口）。`--dump-geometry` 打印实际生效值。
- **装载**：`--bootrom <flat>`（≤64 KiB）；raw `--kernel` 必须配
  `--bootrom`（否则 fatal）；ELF 自动识别并校验 `ELFCLASS64`/
  `ELFDATA2MSB`/`ET_EXEC`/`e_flags&0xff==1`/无 `PT_INTERP`/
  `p_vaddr==p_paddr`/`p_filesz<=p_memsz`/段与入口均在 ROM∪SRAM；ELF 与
  `--bootrom` 同给 ⇒ fatal。平台不写 SP。
- **fault → 退出码**（无异常向量，首个 fault 锁定；sdd/spec/Kaiwu）：
  monitor 段 `0xC0 | (运行模式 << 4) | 异常位索引`（`CFXMEM`=1、
  `CFXREG`=2、`CFXPERM`=7、`ILLI`=8、`UNDI`=9、`RASOF`=10、`RASUF`=11、
  `MALIGN`=12、`IALIGN`=13；未映射归 `CFXMEM`）；`CFXTRAP`/`CFXESC` 进
  目标/当前 cfx 时用其它 cfx 段 `0x80 | cfxHA`。Tiny 名义 hypv（`bit5:4=11`）。
  SE 仍保持 panic 语义（由 workload 类型判定，不用全局开关）。
- **semihosting**：`trap cfx_hmon, 0x3FFxx` 短路（不进入向量）；号
  `rd16`、参数块 `rb16`、返回 `rd8`、完成 `IP += 4`；服务集 = 完整 25 个
  （含 `SYS_SYNCCACHE 0x19`，`--dump-semihost-services` 输出 C++ 表实际
  键）；控制台默认 stdout（`--console-out <path>` 可重定向）；`SYS_EXIT`/
  `SYS_EXIT_EXTENDED` 低 8 位忠实传播；`SYS_SYSTEM` 默认 deny，
  `--semihost-system=native` 显式开启；未知服务号 `fatal` 带号与 pc。
  `SYS_WRITEC`/`SYS_WRITE0` 无返回，`rd8` 写无返回保留标记 `0xdeadbeef`
  （QEMU 同模式对照）；`SYS_TICKFREQ` 返回 `1e9` ticks/s，`SYS_ELAPSED`
  与之共用同一 `ticksPerSecond = 1e9` 基准（`floor(curTick() * 1e9 /
  sim_clock::Frequency)`，128 位中间量、64 位结果；用户裁定基线，
  spec 只写「ticks/秒」）。
- **CLI**：`--kernel`（必填）、`--bootrom`、`--semihost {on,off}`
  （**默认 `off`**，需显式开启，见下节）、`--semihost-argv`/`--semihost-arg`、
  `--semihost-system {deny,native}`、`--console-out`、`--max-ticks`
  （命中 ⇒ 非 guest 125）、`--dump-geometry`、`--dump-semihost-services`。
- **已知限制**：无 cfx/PTW/user/hmon/smon/中断/设备/时序；不支持
  checkpoint/GDB/多核；`SYS_GET_CMDLINE` 来自 `--semihost-argv`。

## FS 平台（Kaiwu-Vast）

- **构成**：`DadaoNodeAtomicSimpleCPU`（`DadaoAtomicSimpleCPU` 的 Python
  子类，`mmu = DadaoNodeMMU()`）；`--cpu-type minor` 选 `DadaoNodeMinorCPU`
  （`DadaoMinorCPU` 的 Python 子类，同样 `mmu = DadaoNodeMMU()`，走
  `NoncoherentXBar` + `SimpleMemory` 的 timed 内存系统）、
  `DadaoNodeTlb`（guest TLB + 两级页表步进 +
  地址路由 + A/D 回写 + `cfx_ptw` 异常投递；替换为树形 PLRU：普通页每组建
  一棵 8 路树、超页 4 项一棵 4 路树，无效项优先）、`DadaoNodeMMU`（`itb`/`dtb`）、
  `node_cfx.{hh,cc}`（cfx 寄存器文件、运行模式、`trap`/`escape` 帧、
  权限/委派、cfx_pmem DMA、cfx_time/cfx_hart 与异步仲裁）、
  `DadaoFsWorkload`（`profile` 参数仍取内部机器 id `node`，见下「profile
  命名」）。**无**设备/GDB/checkpoint/多核；atomic 为 `mem_mode=atomic`，
  minor 为 `mem_mode=timing`；cache 只有 `--caches` 的结构性 L1（不作周期
  判据）。cfx SRAM / BootROM / 其它设备窗不经过 L1 tag：两阶段访存在 PA RAM
  之外置 `UNCACHEABLE`，因此 `cfx_pmem` 的 functional DMA 与 SRAM 写互相可见；
  **PA RAM** 上的 classic-cache 与 DMA 仍按软件维护口径（DMA 不 snoop，
  guest 先 `cfx_cache` clean/invalidate）。Minor 的 `cfx_cache` 维护命令在
  有未排空 store 时重执行（`SyscallRetryFault`），且 `clean` 不把私有 L1 行降为
  Shared。
- **Minor 功能对拍**：`tdd/arch` 的 cfx 0/2/3/4/5/15/32/62/63 代表集（含
  `arch-hart-004` 的 `lr`→异步中断→`sc`）与 Vast `tdd/inst` 代表集在三平台
  （QEMU / Vast Atomic / Vast Minor）逐槽签名与退出码一致；原 `arch-hart-004`
  KNOWN-DIFF 已消解（Minor 25 槽 PASS）。Minor 的异步中断投递点仍按
  `ADR-0068` D3 首期口径；其它用例无登记 KNOWN-DIFF。
- **几何**（`--dump-geometry`，与 `sdd/data/machine.yaml` `vast` 逐项一致；
  用户 2026-11-29 裁定）：
  BootROM `0xffff_ffff_0000` **恰好 64 KiB**（读/取指；写 ⇒ ILLI），复位
  `0xffff_ffff_0000`（= 起始）；PA RAM `[0, 1 GiB)`；十个核内 SRAM
  （内部偏移均为 `0x3ff_0000_0000`）：umon `0x03ff_0000_0000` /
  smon `0x0bff_0000_0000`（保留，不启动）/ hmon `0x0fff_0000_0000`
  各 64 KiB，ptw `0x13ff_0000_0000` / cache `0x17ff_0000_0000` /
  hart `0x3fff_0000_0000` / cfx_pmem `0x83ff_0000_0000` /
  uart `0xf7ff_0000_0000` / time `0xfbff_0000_0000` /
  power `0xffff_0000_0000` 各 8 KiB。raw/ELF body 基址 `0x10_0000`，
  `entry=0x10_0000`、`SP=0x7fff_0000`（由 power 设置；测试侧布局）。
  ELF `PT_LOAD`/`e_entry` 允许落 PA RAM 或 umon/smon/hmon 三个 mode SRAM
  （Vast 测试载体按运行模式落位，`sdd/spec/Kaiwu` 测试约定）。
- **复位**：`PC=rb0=0xffff_ffff_0000`，`rb1..=0`、`rf0=0x7FF8_0000_7FC0_0000`、
  其余 GPR/RA=0；`inner_run_mode=hypv`、`inner_cfx_code=63`、`ptw_enable=0`、
  `PTBR=0`、TLB 空、ASID=0；cfx 复位行按 `sdd/spec/DADAO-12` / `DADAO-13`。
- **地址路由**：十个核内 SRAM 窗口先于其它规则命中（`paddr = 窗口基址 +
  内部偏移`；cfx0 的 umon 窗口从内存窗口 VA 区间中划出，**不需要页表**，与
  RTL 的 banked scratchpad 同读法）；BootROM 读/取指、写 ⇒ `ILLI`；
  `addr[47:42]==0` 且不在 umon 窗口、`ptw_enable=0` ⇒ `CFXMEM`；
  `ptw_enable=1` ⇒ guest TLB → 两级步进（512 MiB 超页 / 64 KiB 页、SPF/GPF、
  HSJU、R/W/X、A/D）。页表缺失/小页缺失/权限拒绝/PTE 访问失败统一为同步 cause
  `PTWFAULT`（`1<<15`，`CFXPERM`/`CFXMEM` = 0），细节是 `cfx_ptw cg8 rc4` 的
  16 位 one-hot（bit0–7 `MISS*`、bit8–14 `NU/NJ/NS/NH/NR/NW/NXPERM`、bit15
  `PTWACCERR`）；`cause_info` = 访问 VA（`PTWACCERR` = PTE 物理地址），
  `PTWFAULT` 与 `PTWACCERR` 不互换（`sdd/spec/DADAO-12`）。某 cfx 的
  SRAM 窗口外、且不属该 cfx 其它空间（如 cfx63 的 BootROM）⇒ `CFXMEM`；
  保留 cfxha 普通 ld/st ⇒ `CFXMEM`；其它未映射 ⇒ `CFXMEM`。cfx 来源掩码拒绝
  只置 `CFXPERM`，`cause_info` 按轴取地址。
- **cfx/monitor（0.8.1 编号）**：cfx0/2/3/4/5/15/32/33/61/62/63 寄存器面
  （Vast 不实现 cfx1/jmon：任意 cg/rc 的 `cfx2rd`/`cfx2rc` 与 `trap` 目标都取
  `CFXREG`，用户 2026-11-29 裁定、矩阵 `not-applicable`；固定 dump 随之只输出
  这 9 行 `CFX%02d`（`kTraceCfxha[9]` = {0,2,3,4,15,32,61,62,63}，循环 `i<9`，
  cfx5 与 cfx33 为 `kCfxhaMap` 末位追加、不入 trace）。`cfx_time` = 62、
  `cfx_uart` = 61、`cfx_power` = 63；
  6–14/16–31/34–60 为 reserved ⇒ `ILLI`；`cfx33`（cfx_blk）见下条）。共有
  寄存器按 0.8.1 重排：
  **cg4** = 同步异常现场（`rc0`–`rc5` 入口记录 + cause，HW/RO，写 ⇒ `CFXREG`）、
  **cg5** = 出口意图（`rc0`–`rc3` HW/RW，`rc2` 复位全 1；`rc4+` reserved）、
  **cg6** = 内部空间描述（16 块 × 4 rc，只读，写 ⇒ `CFXREG`；Vast 块值：
  smon/hmon 各 64 KiB、ptw/cache/hart/uart/time 与 power SRAM 各 8 KiB、
  pmem 8 KiB 无 X，均 `start=0x3ff_0000_0000`；power 块 0 = BootROM
  `start=0x3ff_ffff_0000 size=0x1_0000` R|X；umon 无内部空间（16 块全
  `exists=0`，其 64 KiB 属内存窗口顶部保留区）、
  **cg7** = `rc0`–`rc6` 配置/计数（HW/RO）+ scratch 窗口（`rc6` = N ∈ 2..16，
  窗口 `rc=64-N..63`，复位 N=2）；`trap`/`escape`/`cfx2rd`/`cfx2rc` 与
  `switch_run_mode`/`excp_vector`/mask/deleg（`cg0`–`cg3` `rc4`–`rc13` 为
  reserved，访问 ⇒ `CFXREG`）。
  **`cfx5`（cache）在 cfxha 表内**：通用 cg0–cg7 行加
  `cg8` 的五个 cache 寄存器（`contract-cache` CACHE-03/04）；复位 mask 按
  ADR-0045 D4 **只允许 hmon**，smon/umon 使用须由固件打开对应 mode 行 +
  `cg3 rc12` 委托。保留 cfxha ⇒ `ILLI`；CFXPERM/CFXREG 均进当前模式 monitor
  （DADAO-12）。smon（cfx2）SRAM/寄存器保留。`cfx_power cg8 rc1`
  （power ctrl，WO）
  按 power ctrl 落副作用：bit0/1/2 ⇒ `exitSimLoopNow` 结束仿真（cause
  `DADAO_POWER_{POWEROFF,HARD_RESET,SOFT_RESET}`、退出码 0），写 0 无动作，
  读 ⇒ `CFXREG`；gem5 FS 无重启设施，复位约定为「结束 +
  harness 重启」。
- **cfx_pmem（cfx32）寄存器面**：`cg8 rc0 pmem_exist`
  （RO，本测试机约定 64 个 PM 区域全存在 ⇒ 全 1）、`cg12/13/14 rc0–63`
  （start/size/attr，RW，复位 0）；其余 rc（含 `cg8` 其它 rc、`cg12/13/14` 的
  rc≥64）⇒ `CFXREG`。与 QEMU/RTL 同口径。
- **cfx_pmem DMA**：cg15 rc0–rc4（`src`/`dst`/`size`/`ctrl`/`status`），
  DIR 0=CFX→PA / 1=PA→CFX，BUSY 期间写被忽略、DONE/ERROR W1C；
  ERR_CODE 一组一热 `status[15:3]`（SIZE/CFX_RANGE/PA_RANGE/PA_FAULT）；
  `dma_ctrl` bit2（旧 `IRQ_EN`）为保留位（读 0/写忽略）。中断面在
  `cfx_pmem cg16 rc16/17/18`：mask（bit0=传输结束，1=屏蔽，复位全 1）、
  pending（事件置位、**ack 才清**）、ack（W1C，读 0）；完成（`DONE` 或
  `ERROR`，含 START 时的判定错误）置 pending bit0，ack 前多次完成合并为一位。
  `cg16 rc18` 只清中断 pending，`dma_status` 的 DONE/ERROR/ERR_CODE 仍由自身
  W1C 清（ADR-0064 D1/D3）。完成事件在 START 后 1 µs（`AtomicSimpleCPU`
  指令边界可观测 BUSY）。**hmon 的页表模板必须经 DMA 写到 PA 0**，平台不代写。
- **时间/中断**：`cfx_time` 1 GHz、
  64 位，`= (curTick-reset)/1000` ns；`cfx_hart` rc2 `cycle` 同源、rc3
  `insn` 每指令递增。TIMER 在 `cfx_hart cg16`：`rc0` ctrl（仅 bit0
  ENABLE）、`rc1` cmp（只 re-arm，不清 pending）、`rc16/17/18` mask /
  pending / ack；到期**边沿**置 pending bit0，`ENABLE` 0→1 且
  `cfx_time >= cmp` 时立即置位一次。异步源身份 = 源 cfxha（TIMER 15、
  PMEM_DMA 32），**不占 `excp_cause_id`**；源本地 mask 在各自
  `cg16 rc16`，运行模式 mask 在**当前运行模式 monitor** 的 `cg15 rc2`
  （复位全 1），进入上限 = `cfx_hart cg15 rc14`（默认 2 ⇒ `hypv` 不被
  异步打断）。`cfx_hart cg15` 是进入瞬间的捕获缓冲（`rc0`–`rc5`，每次
  进入整体覆盖），源 pending **进入不清**、只有源 `cg16 rc18` ack 才清；
  `cg15 rc5` 是源 pending 的实时汇总。每个可进入事件/放行写之后的指令
  边界把 `(pending & ~源mask)` 且 monitor `cg15 rc2` 放行的源合并成**一次**
  进入（`excp_async_num` 每次 +1），入口 = `cg15 rc15` 的 supv 单向量
  （`rc14` RW、复位 2），`cause_ip` = 已提交指令之后的 `rb0`；出口意图在
  hart 自己的 `cg5 rc0`–`rc3`，`escape cfxHA` 按它返回（`imms18` 必须 0）。
- **cfx_uart（cfx61）**：UART32/UART33 两组寄存器（`cg32`/`cg33` `rc0`–`rc63`
  RW）、`cg8 rc1 uart_exist`（RO，本机 1）、`cg16 rc16/17/18` mask/pending/
  ack（bit32 = UART32、bit33 = UART33，mask 复位全 1、pending RO、ack W1C）。
  UART 中断是异步源：源身份 = cfxha 61，`async_src_frame` 的 bit61；本平台
  不接 UART 设备（`sdd/spec/Kaiwu`：Vast 无 debug/UART），故没有硬件事件置
  pending——寄存器面与源接口按契约实现并在仲裁里参与判定（与 TIMER/DMA 同一
  代码路径），但本机 pending 恒为 0。
- **cfx_blk（cfx33）**：`cg8 rc0`–`rc5`（exist / 扇区大小 /
  总扇区 lo+hi / flags / max transfer，RO，`INFO` 刷新）、`cg15 rc0`–`rc7`
  （LBA lo+hi、count、DMA lo+hi（56 位 PA、8 字节对齐）、cmd（opcode[2:0] +
  START bit7 自清）、status（BUSY RO / DONE W1C / ERROR W1C）、err_code
  （请求 bit0–7、介质 bit8–15，各段 one-hot，`ERROR` W1C 一并清））、
  `cg16 rc16/17/18` mask/pending/ack（bit0 = 命令完成，mask 复位全 1、pending
  RO ack-only）。`INFO`/`READ`/`WRITE`/`FLUSH` 单请求；`BUSY=1` 期间 cg15 写
  （含 START、DONE/ERROR W1C）全忽略。`START` 先判请求段
  （`BAD_CMD`→`BAD_COUNT`→`LBA_RANGE`→`DMA_ALIGN`→`PA_RANGE`→`PA_FAULT`），
  再判介质段（`NO_MEDIA` 先于 `WRITE_PROTECT`），失败不置 BUSY。数据经
  `system->physProxy` 在 PA 与后端间搬 `count×512` B，异步完成（`NodeBlkEvent`，
  START 后 1 µs 可观测 BUSY），完成置 `cg16 rc17` bit0 并进异步仲裁（源
  cfxha 33）。后端 = `configs/dadao/fs.py --sd-image <raw>`（默认空 = 无介质：
  `exist=0`、`INFO` 完成 `total=0`、removable=1，命令按判序报错）；实现见
  `src/arch/dadao/node_cfx.cc` 的 `nodeBlkAttach`/`nodeBlkComplete`。
- **K0 boot info**：Node profile 装载了 `--kernel` 后（无内核的
  BootROM-only 运行不写，同 qemu），工作负载在
  PA `0x1_0000`（VA `0x0200_0001_0000`）写 `contract-linux-boot §4` 的固定
  0x60 B boot info（15 字段全大端，与 qemu `dadao_k0_write_boot_info`
  逐字节一致）；`kernel_size` = 装载镜像字节数（raw = 文件大小，ELF =
  `max(p_vaddr+p_memsz) - kernel_base`），`initramfs_size`/`cmdline_*`/
  `ptbr` 为 0。smon 校验 magic/version/size，失败以 0xC1（193）退出；
  Node 几何（`ram_base`/`ram_size`/`kernel_base`）与固定 ABI 不符时构造期
  fatal。
- **CLI**：`--profile {tiny,vast}`（默认 tiny）、`--kernel`（Vast 可选）、
  `--bootrom`（Vast 必需，恰好 64 KiB）、`--sd-image <raw>`（Vast cfx_blk
  原始镜像；默认空 = 无介质）、`--trace-cpu <path>`（QEMU `-d cpu`
  兼容：`PC:` / `RD[nn]` / `RB[nn]` / `RF[nn]` / `RA[nn]` / `MODE:` / `CFX..`
  块）、`--max-ticks`、
  `--dump-geometry`、semihosting 选项同 Tiny。
- **profile 命名**：profile 概念 `Node` → `Vast`（用户裁定 2026-11-08；
  `sdd/spec/Kaiwu` 同版改名）。过渡别名（`--profile node`）已在
  已移除：`--profile` 只接受 `tiny`/`vast`，旧名按 argparse
  invalid choice（rc=2）拒绝，不再映射。C++ 侧机器 id
  （`fs_workload.cc` 的 `profile` 取值、`NodeState`/`node_*` 源文件名）
  不在本次改名范围，Python profile 名由 `fs.py` 映射到该内部 id。
- **已知限制**：无 cache/时序/设备/GDB/checkpoint/多核；hmon/smon 由 BootROM
  固件在 guest 内运行，平台不单独建模；
  `sdd/spec/Kaiwu` 的 `0x0200_...` 窗口未实现（依用户口径用 identity，
  冲突见 `ISS-340`）；picolibc 不跑（Vast profile）。

## Vast FS Minor 时序/周期口径

- **周期来源**：`--cpu-type minor` 的 `system.cpu.numCycles` 是 MinorCPU 的
  结构时序（fetch/decode/execute/lsq/commit）+ `NoncoherentXBar`/`SimpleMemory`
  的真实往返；**不叠加**逐指令周期表，也不读 `sdd/data/wuming-cycles.yaml`
  （gem5 不再维护 wuming-cycle；原周期表/时延选项已删除并被 argparse 拒绝）。
  非访存指令不再有逐指令时延钩子。
- **数据路径**：`initiateAcc`/`completeAcc` 两阶段；普通访存与 `ldm/stm` 宏操作
  各元素都由 LSQ 发真实请求，内存系统记拍；TLB miss 走查仍按 0 延迟。
- **报告口径**：`sim/tools/gem5/minor_cycle_audit.py` 按 `--stats-dir`/`--trace`
  打印 `numCycles`、每指令拍数、`trace` 指令/id 计数与 Vast RTL 的比值（不读
  周期表）；`sim/tools/gem5/check_minor_cycles.py` 批量跑代表例并汇总比值；
  只报告不设逐拍阈值（`ADR-0068` D6）。
- **按需目标**：`make check-gem5-fs-minor`（不进 L1/L2/L3）。默认构建并运行
  `tdd/arch` 的 3 个代表用例（ptw 002/007/022）的 Vast Minor 时序（实测约
  6 s，含镜像构建）；`WITH_RTL=1` 追加同一 kernel 的 Vast RTL 采样（3 例合计
  约 1.5–2 min）。L2/L3 的 gem5-FS 采样跑 atomic/minor：把 RTL 腿放进
  300 s 的 L2 会挤掉其它三条引擎路径。

## semihosting 调用机制与安全边界

> 语义真源是 `contract-semihosting`；本节只说明 gem5 侧「guest 怎么调到宿主」。

- **触发**：guest 执行 `trap cfx_hmon, 0x3FFxx`（判据 = `cfxha == 3`（`cfx_hmon`）
  且 `immu18[17:8] == 0x3FF`）；非 `cfx_hmon` 或不在该区间按一般 trap 走目标 cfx 向量。
  gem5 在 **cfx/向量处理之前**短路（`IP += 4`、不进向量），QEMU 同口径。
  `--semihost off`（默认）或工作负载无 responder 时**该 trap 行为不变**：FS 仍按
  `cfxha == 3` 且 `immu18 >= 0x3FF00` ⇒ ILLI（tiny 走 `Kaiwu` 退出码、vast 进
  monitor），SE 仍落执行核 panic（无静默成功桩）。
- **传参**：服务号 `rd16`、参数块指针 `rb16`、标量返回 `rd8`
  （`contract-semihosting`）；参数块与标量恒 **64 位、大端**，指针为
  **物理地址**（不经页表翻译）。
- **服务表**：`BaseSemihosting` 的 **24 个 generic 服务** + v5 自定的
  `SYS_SYNCCACHE (0x19)` = 25，号值取 Arm Semihosting；适配器
  `src/arch/dadao/semihosting.{hh,cc}` 只提供 `State`（`rd16`/`rb16` 映射）与
  `Result`（`rd8` 写出）两件东西——寄存器映射、大端打包、取参数块，服务语义
  全在共享层。取参数块的 proxy 按工作负载选：FS
  （`DadaoISA::FsWorkload`）用 `System::physProxy` **PA 直通**（`contract-semihosting`
  §2：指针一律 PA、不经页表），SE 用 `TranslatingPortProxy`（其 guest 传 VA）；
  `--dump-semihost-services` 打印实际表。
- **标准输出句柄**：`SYS_WRITE` 对**未打开**的 handle 1/2（stdout/stderr）回退到
  `SYS_WRITEC`/`SYS_WRITE0` 同一个 `--console-out` sink（与
  QEMU 同口径）；这是**查找回退、不占号位**——guest 打开过的句柄
  （如 `SYS_OPEN(":tt")`）优先，`SYS_OPEN` 首个句柄仍从 1 分配，handle 0 与
  其它未打开句柄仍是 `EBADF`。
- **宿主边界**：console（`SYS_WRITEC`/`SYS_WRITE0`）→ **宿主 stdout**
  （`--console-out <path>` 改写到宿主文件）；文件服务经共享层
  `files_root_dir` 前缀解析（DADAO 两个配置**不设**该参数 ⇒ 默认空串，文件名
  按 **gem5 进程 cwd** 解析；需要隔离就显式设 `files_root_dir`）；时间
  （`SYS_CLOCK`/`SYS_TIME`）取**模拟时基**（`BaseSemihosting.time` 基准，默认
  2009-01-01，加模拟 tick；**不读宿主挂钟**），`SYS_ELAPSED`/`SYS_TICKFREQ` 同用
  模拟 tick（1e9 基准，裁定）；`SYS_SYSTEM` 默认 **deny**（`EPERM`、不执行
  宿主命令），只有 `--semihost-system native` 才 `std::system()` 执行。
- **默认关**：`configs/dadao/se.py`（仅 `--cpu-type minor` 提供该选项）与
  `configs/dadao/fs.py` 的 `--semihost` 默认都是 **`off`**（与 gem5 上游
  ARM `--semi-enable`、RISC-V `--semihosting` 一致），必须显式
  `--semihost on`；现有调用方（`tdd/tools/parity/qemu_gem5_shim.py`）
  显式传 `on`，改默认值不改变它们的行为。

## 补丁集

- 形态：**树形补丁集**（`patches/<上游相对路径>.patch`，一文件一补丁），
  清单见 `series`；规范 `sdd/process/Process-01-组件补丁组织与构建编排.md`。
- 规模（2026-11-25 现场统计，`series` 行数 = 磁盘补丁数）：**106 份**；
  相对 Tiny 后新增 8（Node 的 `node_{cfx,tlb,mmu}` + 3 个 Python
  子类/别名），修改 `configs/dadao/fs.py`、`DadaoFsWorkload.py`、`SConscript`、
  `fs_machine.{hh,cc}`、`fs_workload.{hh,cc}`、`inst.cc`、`isa.{hh,cc}`。
- 解码表由 `sim/tools/gem5/gen_decode_table.py` 从 `sdd/data/opcodes.yaml` +
  语义矩阵生成；`--check` 为漂移门控（不手工编辑 `.inc`）。
  生成器内置守护：scaleB 第三操作数必须是 `rdhd/rd`（旧 `rfhd/rf`
  直接拒绝），12 条 `sc.*` 必须保留 `dst_rd0` + `rdhb != rd0`。

## 构建 / 校验

```
make build-gem5          # SCons；SCons 缺失时 rc=2（BLOCKED，不假 PASS）
make check-gem5-decode   # 263 行解码断言 + 391 条非法/回归用例
python3 sim/tools/gem5/check_b1.py --source .work/source/gem5   # B1 执行断言（38/38）
python3 sim/tools/gem5/check_b2.py --source .work/source/gem5   # B2 执行断言（8/8）
python3 sim/tools/gem5/check_b3.py --source .work/source/gem5   # B3 执行断言（42/42）
python3 sim/tools/gem5/check_b4.py --source .work/source/gem5   # B4 执行断言（63/63）
python3 sim/tools/gem5/check_b5.py --source .work/source/gem5   # B5 执行断言（29/29）
python3 sim/tools/gem5/check_b6.py --source .work/source/gem5   # B6 执行断言（30/30）
python3 sim/tools/gem5/check_b7.py --source .work/source/gem5   # B7 执行断言 + 3946 条 oracle 差分
python3 sim/tools/gem5/check_node_escape_intr.py --platforms gem5,qemu --selfcheck
                                             # 同步异常帧 escape 不改写 monitor cg15 rc2
                                             # （待迁移；当前探针仍写 reserved 的 cg8 rc1，KNOWN-RED）
python3 sim/tools/gem5/check_node_tlb_plru.py --gem5 <gem5.opt> --gem5-config <fs.py> \
                                             --source <gem5 源树>
                                             # TLB 替换策略：同组 9 页/5 超页的淘汰页
                                             # 按 tree-PLRU 预测（走查次数差分）
python3 sim/tools/gem5/gen_wuming_cycles.py --check
                                             # 周期模型文档 → YAML/分层册生成块一致
python3 sim/tools/gem5/minor_cycle_audit.py --stats-dir <outdir> --trace <jsonl>
                                             # Minor 单例周期报告（不读周期表）
make check-gem5-fs-minor                    # 按需：Vast FS Minor 周期报告
                                            # （WITH_RTL=1 追加 Vast RTL 采样）
make check-patch-tree
```

gem5 自身只接受 `<src>/build/<variant>` 作为构建目录；
`make build-gem5` 成功后把 `.work/build/gem5` 链接到该目录，
二进制在 `.work/source/gem5/build/DADAO/gem5.opt`。
