# 发展历程 -- 用AI编程-v5

> 本册是**发展历程记录**，不是规范或判据；事实以 `sdd/`、台账与归档为准。

> 本文记录 DADAO-v5 用 AI Agent 从零实现软件栈的里程碑（M1–M24）。

## 一句话

DADAO-v5 在上游规范（SimRISC 0.5.x + AEE/SEE/HEE + ABI/SBI/HBI）之上，由 AI Agent 逐步实现 LLVM 后端、QEMU、Chipyard 与 Linux（内核 bring-up 至 K5 + 用户态栈）；每个里程碑都以可执行门控和测试结果收口。

## 项目里程碑

> 里程碑一览（M1–M24；M11 起见文末）。状态以台账与归档为准：M19/M20 已归档，M21/M22 进行中，M23 收尾，M24 任务全部已验证。

| 里程碑 | 达成日 | 主题 |
| --- | --- | --- |
| M1 | 2026-09-22 | MC + QEMU 标量核心 + MC↔QEMU 集成 |
| M2 | 2026-10-04 | 规范与接口冻结（Normative Freeze） |
| M3 | 2026-10-05 | Basic CodeGen（纯整数） |
| M4 | 2026-10-07 | ELF 文件支持 + LLD 链接 + 汇编器遗留收口 |
| M5 | 2026-10-08 | SEE/HEE 运行环境 + semihosting |
| M6 | 2026-10-11 | 整数完整调用约定 + LLVM 欠账收口 + ELF 直载 + clang target + Embench |
| M7 | 2026-10-13 | picolibc 移植（自带 test）+ FP 后端完备（P0/P1）+ ISA↔后端覆盖矩阵 + 过渡 oracle |
| M8 | 2026-10-19 | 无内核 Linux 用户态栈：musl 静态→动态 + QEMU user-mode |
| M9 | 2026-10-24 | FP 完备性 + 线程支持 + ISA 收口（发布 SimRISC 0.5.5） |
| M10 | 2026-11-01 | CFX 五步（地址空间/PTE/TLB/DMA/启动链）+ 权限/时间/中断 + 工具链与测试收口 |
| M11 | 2026-11-09 | gem5 SE/FS 收口：完整 tset 双向一致 + SimRISC 0.5.6 发布 |
| M12 | 2026-11-15 | Chipyard 上跑通 `Kaiwu-Tiny`：非 cfx 指令全实现 + 启动链/semihosting 闭环 + engine parity |
| M13 | 2026-11-15 | 三平台差分对齐（QEMU/gem5/chipyard，含浮点）：864 镜像逐例一致、差异 0 + `rf2rf` 批 + 伪指令体系迁章 |
| M14 | 2026-11-22 | Linux bring-up（K0–K5） |
| M15 | 2026-11-22 | ISA 语义结构化（IDL v0 + 12 册 operation + 渲染/门控） |
| M16 | 2026-11-27 | gem5 Timing / chipyard wuming 与 `tdd/arch` 三方载体对齐 |
| M17 | 2026-11-27 | IDL 可执行参考模型 + 四方差分（golden = IDL） |
| M18 | 2026-11-28 | Linux 测试集（选择与修复）+ K6（busybox/K6 82/82、LTP 两轮 14/14） |

### M1（2026-09-22）MC + QEMU 标量核心 + MC↔QEMU 集成

- `llvm-mc` 可汇编/反汇编全部 M1 指令（L1 编码 oracle 68/68）。
- `qemu-system-dadao` 在 MMU-off 裸机模式执行标量程序（`check_qemu_trans` 256/256）。
- MC→QEMU→结果比对闭环：747 向量，739 passed / 0 failed；覆盖 178/178 + 跨模块接口 80/80。

### M2（2026-10-04）规范与接口冻结（Normative Freeze）

- 规范（0.5.4；版本以规范版本表为准）→ 机器可读投影 → 检查器三层机械一致；投影缺口清零 / 显式 deferred（4 项）。
- FP 实现侧冻结：执行层 60/60 + `dst_rd0@FP` + 最小 FP smoke。
- 上游 ↔ v5 偏离台账成型（6 项）。

### M3（2026-10-05）Basic CodeGen（纯整数）

- `llc` 将标量整数/指针函数（LLVM IR）编译为 DADAO 汇编（`test-codegen` 15/15：算术/访存/分支/调用 + 大端窄访存 + `ptr−ptr`）。
- 产出单 TU obj/raw binary（freestanding、无链接器）；bank 只用 `GPRD`（i64 数据）+ `GPRB`（ptr 地址）。
- `qemu-system-dadao` 端到端执行结果正确（MC→obj/raw→QEMU）。

### M4（2026-10-07）ELF 文件支持 + LLD 链接 + 汇编器遗留收口

- 工具链从「raw-bin 单 TU 捷径」升级为「规范 ELF 产出 + `ld.lld` 链接 + QEMU ELF 加载」——`llc→llvm-mc→ld.lld→ET_EXEC→qemu`（`test-elf` 5/5；新增 DADAO LLD target）。
- 汇编器遗留收口（伪指令 / `.dd.*` 指导符 / `-multiple-to-single` / 越界立即数报错 / ABI 寄存器别名）。

### M5（2026-10-08）SEE/HEE 运行环境 + semihosting

- QEMU 从「裸机、无 syscall、`exit port` 停机」升级为 **SEE/HEE 运行环境**：四运行模式 + cfx 权限/掩码/`switch_run_mode`/权限异常 + 新 bootrom。
- semihosting：`trap`（tag `immu18[17:16]==2'b11`）走共享层 `do_common_semihosting`（ARM 号值）；**`SYS_EXIT` 取代 `exit port`**；console 逐字节（LLVM 侧 `trap`/`escape`/`cfx2rc`/`cfx2rd`）。（历史口径；M10 已迁 `0x3FF00–0x3FFFF`）
- 端到端门控 `make test-semihost` 五组成全绿（含 25 服务全覆盖）。

### M6（2026-10-11）整数完整调用约定 + LLVM 欠账收口 + ELF 直载 + clang target + Embench

- 三根钉子：DADAO **clang target**（仅 freestanding）+ QEMU 改走 **`load_elf()`** 取代 raw-bin + 接入 **Embench**。
- 整数完整调用约定（返回 `rd8`/`rb8`/`rf8`、聚合 ≤ 64 B、`sret`/变参/间接调用）。
- FP/RF codegen 落地；reloc 体系（`REL12`/`ABS12`）+ ABI 寄存器布局重排。
- 测试资产与门控：opt-in `make test-m6`（`check-lit-full` 12/12 + `diff_ir_lli` 19/19 + Embench 38/38）。
- LLVM 欠账 / 缺口收口（大帧寻址、分支放宽、跳转表、对齐 NOP、clang 小聚合 ABI 等）。

### M7（2026-10-13）picolibc 移植（自带 test）+ FP 后端完备（P0/P1）+ ISA↔后端覆盖矩阵 + 过渡 oracle

- picolibc 全量移植并集成（`build-picolibc`）；自带 test 达成 **`total 235 / pass 213 / fail 0 / excluded 22 / blocked 0`**（用户 2026-10-12 裁定「记为达成（推荐）」）。
- FP 后端 P0/P1 补齐（`f32→f64` 载入 / `setcc` / `bitcast` / `select_cc` / `cttz`；取整六项 / `fmin-fmax` / `fabs-copysign`）+ 谓词 / `"r"` 内联汇编 / f32 libcall / 截断存储分批收口。
- 生成式 **ISA↔后端覆盖矩阵**（227 条：①受理 217 / ②ISel yes 86）。
- **门控分层 L1/L2/L3** + **过渡 oracle**（宿主机参照，登记「非判据真源」）。

### M8（2026-10-19）无内核 Linux 用户态栈：musl 静态→动态 + QEMU user-mode

- musl 1.2.6 **静态 + 动态**两档可编可跑：`libc.so` / `ld-musl-dadao.so.1` / `PT_INTERP` / GOT·PLT / PIC（两档 E2E）。
- `qemu-dadao`（user-mode）承接 syscall 直通与动态装载；`P4`（RISC-V 交叉对照）由用户 2026-10-18 裁定**不作**。
- ABI/后端收口：`long double` = **binary128**、变参三游标、**SP 16 B 对齐**、`rb2` 帧指针、`@@` 注释符、`brind`/f128 libcall/i32 窄返回。
- 三套大型测试两档如实分类（权威跑）：`embench-iot` 38/38 + 38/38；`libc-test` 静态 `309/0/4/24`、动态 `312/0/4/21`；`llvm-test-suite` 两档同 `201/3/0/16/2`；失败逐条归因。
- 门控 L1/L2/L3 全绿。

### M9（2026-10-24）FP 完备性 + 线程支持 + ISA 收口（发布 SimRISC 0.5.5）

- **浮点能力补齐（前端可直接用）**：融合乘加 `fma`（单次舍入）、最小/最大值、取整六档、分类（`is.fpclass`）、`remainder`、`ldexp`、舍入模式读写、饱和转换；`fma`/`fmin`/`fmax`/`fabs`/`copysign`/`rint` 等 C 库函数调用**各 1 条指令、无 libcall**。
- **线程与 TLS 可用**：musl 端口补齐 `clone`，`pthread_create`/`pthread_join`/`posix_spawn` 可用；`__thread` 静态 TLS 与动态 TLS（含 `dlopen`）打通；`libc-test` 中原被阻塞的 20 例线程用例全部通过（仅 `pthread_create-oom` 这类 OOM 边界用例仍受限）。
- **整数与位操作**：8/16/32 位窄指令启用（`add.st/sw/sb` 等各 1 条，不再一律按 64 位算）；`clz`/`ctz`/`popcount`/`bswap` 各 1 条（原来分别要 10 条、7 条）；结构体/小数组拷贝用多寄存器 `ldm`/`stm` 合并。
- **原子与内存序**：`fence` 与 `lr`/`sc` 全部实现（核芯功能扩展 `cfxld`/`cfxst` 在 M10 已删除，见下）。
- **发布与验收**：SimRISC **0.5.5**；三套大型测试两档复跑 **0 fail**（`embench-iot` 38/38；`libc-test` 静态 331 / 动态 338 pass；`llvm-test-suite` 静态 204 / 动态 203 pass）。

### M10（2026-11-01）CFX 五步 + 权限/时间/中断 + 工具链与测试收口

- **CFX 地址空间与页表**：地址高 6 位选核芯功能扩展；页表基址与页表步进、页权限；TLB 命中与失效、16 位地址空间标识、全局/访问/修改位回写与回写失败；48 位地址与保留编号规则。
- **物理内存与 DMA**：64 KiB 内部 SRAM、SRAM↔物理地址 DMA、异步完成与错误、忙/完成/错误/错误码状态位（写 1 清除）与待处理位。
- **启动链**：256 KiB 启动 ROM 镜像表与 ELF 校验；`power → hmon → smon`；smon 首张页表与页表步进；`escape` 返回；启动移交口径。
- **权限与空间**：两轴权限（访存、寄存器、取指、控制转移四类）、委派强制检查、自身不豁免；16×4 只读空间描述（写任意项即寄存器错误）；保留编号清理与普通访存的错误覆盖。
- **时间与异步中断**：全局时间（1 GHz、64 位）+ 单 hart（64 位周期与退休指令、定时比较与控制、屏蔽与状态）；DMA 与定时统一仲裁——待处理位只记在目标扩展，按编号升序单层投递，屏蔽解除后补投。
- **汇编与接口**：扩展别名改为运行时表；数组格式与步长；空间描述数组；汇编/反汇编按步长往返；`escape` 偏移收窄为 0/+4。
- **LLVM 后端**：64 位缺省与 DWARF64；default/large 代码模型与代码跨度门控；窄整数规格化与取负；64 位常量移位；循环指针寄存器类；无符号比较语义；大端修正元数据。
- **测试与门控**：测试资产四范围迁移；生成器自检与落点守卫；快速/全量严格分层；回归运行与全量报告机检；外部套件零已知失败。
- **规范收口**：六册自洽性修正落地；半主机地址迁移；删除保留值；定时器扩展更名；数组步长口径修订；未关闭问题归零。
- **终局验收**：回归运行四行全过（C 库测试 / 编译器测试套件 / 基准 / 资源场景）；静态、快速、全量三层与里程碑门控全绿；本期里程碑核验完成；一项"退役失效的早期门控判据、清过时基准"的清理登记在本期之后。
- **状态**：**M10 达成（2026-11-01）**；Linux 内核支持整体推到下一期。

## M11–M18（2026-11-09 – 2026-11-28；逐期日期见各条）

- **M11（2026-11-09）gem5 SE/FS 收口**：gem5 的 SE 与 FS 两条路径与 QEMU **双向一致**（完整 tset 套件）；发布 SimRISC 0.5.6；建立「组件 commit 锁 + 补丁集可重放」的纪律。
- **M12（2026-11-15）Chipyard 上跑通 `Kaiwu-Tiny`**：非 cfx 指令全实现（解码/ALU/访存/控制流/RAS/位操作/原子/FP/`cfx`），启动链（`power → hmon`）+ semihosting 闭环；`embench` 与 `picolibc-full` 与 QEMU **逐例状态一致**。
- **M13（2026-11-15）三平台差分对齐**：链例比 `semi.out` **字节流**、故障例比 monitor 退出码；整数 637 + FP 227 = **864 镜像三平台逐例一致、差异 0**；同批完成 `rf2rf`（删 `ft2ft`/`fo2fo`）、伪指令体系迁章、`set.fo` 最小指令数展开、原子三层（指令/执行型 e2e/争用 GAP）。判据演进：**「不允许把两个实现一致当正确」**成为差分铁律。
- **M14（2026-11-22）Linux bring-up（K0–K5）**：基线 Linux `7.2.10` 在 QEMU system **单核 Vast** 上跑到**用户态闭环（K5）**——固定 boot info 15 字段、semihosting 控制台、内核 VA 窗口 `[2TiB,3TiB)`、64 KiB 页 ABI、`clocksource`/`clockevent` 通用框架、四组异常帧与信号面；K5 收口门控 **280/280**。**K3 阶段整体退役**（「每推进一阶段即退役过时判据」成文为 `Process-07「阶段推进即退役过时判据」`）；K6（shell/命令回归）与 pthread 移 M18，本期不声称「能当 Linux 用」。
- **M15（2026-11-22）ISA 语义结构化**：把 `sdd/spec/` 升级为「每条指令一段可解析的 operation」——`idl/` 为源（`SimRISC-01`–`12.idl` 全量 **263** 条 + 语义库 v1 + 浮点库 `idl/lib/fp.idl`），`render.py` 生成 `sdd/spec/` 内 IDL 块且 `check-idl-sync` 逐字节守护，`.idl` 全部 sha256 锁；发布 SimRISC **0.5.7**；与 `riscv-unified-db` 263 条逐条差异判定（一致 100 / 偏离 68 / 特有 95）。同批收口测试资产（每 `.S` 一镜像 272、`ee-tiny`/`ee-user`/`ee-vast` 集中、装载统一伪指令）与基础设施（`refs/` 清空、清单锁、`CONFIG` 钉子门控）。**不执行**语义（执行归 M17）。

- **M16（2026-11-27）gem5 Timing / chipyard wuming 与 `tdd/arch` 三方载体对齐**：gem5 `TimingSimpleCPU` 只加「每指令延迟」钩子（默认 0，行为逐字节不变），Tiny/Vast 两机型面与 cfx 寄存器面/异常/PTW/TLB/cache/pmem/power/time 全量落地；RTL 侧 `dadao-gewu` 独立 generator、`cfx_power_ctrl` 写侧、`WumingRegFile` RegRAS 改环形缓冲（去掉每周期 62 槽搬移）；`tdd/arch` 23 条用例 + QEMU/gem5/RTL 三承载与 `expected-divergences.yaml`；`cfx15.S`「偶发挂死」定位为 `+max-cycles` 预算截断的测量伪影。三方差分收口移交 M20。

- **M17（2026-11-27）IDL 可执行参考模型 + 四方差分**：把 M15 结构化的 `.idl` 跑起来，作 IDL/QEMU/gem5/RTL 四方差分的**参考模型（golden = IDL）**——Python 解析器覆盖 263 条 operation，执行器分阶段补齐非 FP 222 镜像与 FP 50 镜像，`tdd/inst` **274** 镜像签名槽 + 退出码四方一致；逐指令 trace 274/274；`check-idl` 进 L2、全四方 `check-idl-full` 进 night-run；权限异常编码扁平化与 `opcodes.yaml` 单一写者落地。

- **M18（2026-11-28）Linux 测试集（选择与修复）+ K6**：K6 从 M14 移入作入口批次（busybox shell → 基础命令回归 → K6 收口门控）；QEMU system `kaiwu-vast` 上两套件都跑（`kselftest` 先、`LTP` 子集后），分诊四分类 `KERNEL_BUG`/`TEST_ADAPT`/`UNSUPPORTED`/`SUITE_ENV` 每条非 PASS 在库记录、禁静默跳过；交付 busybox/K6 **82/82**、kselftest 两轮一致、LTP 两轮 **14/14**、`check-syscall-abi` 86/86；异步路径关键修复链（025 自旋 → 028 `CFXESC` 主因 → 029 精确点 → 030 `trap_busy` → 031 smon 对称）；`issues-m18` open=0（关闭 3、迁 18 到 `issues-left`、新增 6）。

## M19–M24（2026-12-07 – 2026-12-14）

| 里程碑 | 日期 | 主题 | 关键结果 |
| --- | --- | --- | --- |
| M19 | 2026-12-07 | 测试搬上 FPGA 板 | `tdd/inst` 275/275、`tdd/ee-tiny` 191 例判定全 PASS；50 MHz bitstream WNS +2.075；上板 runner 与签名流闭环 |
| M20 | 2026-12-11 | 引擎缺陷收口 + 7 节点 longrace | gem5 SE 的 stat/timing/semihosting/fork/setuid 逐项补齐；Vast 新几何（PA RAM 1 GiB、BootROM 64 KiB、每模式 64 KiB SRAM） |
| M21 | 进行中 | 流水线（gem5 Minor + rtl-wuqing） | Minor 四处宽度按单发射 = 1 修正；杀停改用 wbq tag（杀停族 96→0）；RAS 写口按槽拆分（LUT −10214） |
| M22 | 进行中 | Gewu cfx 逐一完善 + Vast FPGA + DDR | VIPT 请求与 TLB 并行（−2 拍）、PTW 仲裁 22/22；定频 Tiny 简单 5 拍 / Vast hmon 8 拍、50 MHz WNS +1.515 |
| M23 | 收尾 | userland（包与镜像） | minifs 迁 `userland/images/minifs`（4 MiB 上限）；Buildroot 外部工具链 + 最小 rootfs；`cfx_blk` 契约（cfxha 33、自带 DMA、INFO/READ/WRITE/FLUSH） |
| M24 | 2026-12-11 起 | 仓库整理 | 任务号清理（chipyard 640→0）；`check-task-number-refs` 并入 L1；目录收敛（`sdd/spec`、`tdd/`、`hdl/host`） |

### 四个值得记的变化

- **上板暴露仿真看不见的问题**：M19 的 rearm 链挂死，根因是 RegRAS 逐例泄漏（每例 3 帧），仿真里的"重新加载"掩盖了它；修法是 re-arm 时清 `RACNT`。
- **模型与 RTL 的结构参数必须同值**：M21 发现 gem5 Minor 沿用上游默认宽度 2，与单发射裁定冲突；修正后 `raise-race` 落 180 s 超时——宽度不是性能旋钮，是契约。
- **时序收敛靠结构，不靠降频**：M21 的 RAS 写口按槽拆分拿到 LUT −10214，而"多等一拍"只换来频率下降。
- **用户态从"能跑"到"能装配"**：M23 把 minifs / rootfs、Buildroot、`cfx_blk` 分开定契约，才有"选包 → 装配 → 镜像 → 上板"的链路。

## 方法论的演进：从写代码到写约束

- **M1–M10（实现驱动）**：单会话按里程碑推进，规范与实现交替改；M7 起把门控分成 L1/L2/L3，M10 用"回归四行全过"收口。
- **M11–M18（判据驱动）**：IDL 从文档变成可执行参考模型（golden），三方/四方差分成为主判据；issue 台账按里程碑记账。
- **M19–M24（约束驱动）**：任务并行化（子代理 + worktree 隔离）、复核分档、长跑证据按"输入绑定 + 抽样 + 注入"复核；`lessons.md` 退役，教训改写成 `AGENTS.md` 的可执行规则；对外材料沉到 `docs/DDLN/`。

一句话：**前期是"让 AI 把代码写对"，后期是"把约束写对，让 AI 在约束里工作"**。这也解释了为什么仓库里 `sdd/`、`tdd/` 与门控脚本越来越多，而"某个人记得怎么做"越来越少。
