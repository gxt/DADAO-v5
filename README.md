# DADAO for SimRISC 0.5.7

基于 `sdd/spec/` 目录下的 19 份上游规范文档（SimRISC-00~12 + DADAO-11~23）与 v5 自定技术规范（`Toolchain-01`、`Toolchain-02`、`Kaiwu`，索引见 `sdd/spec/README.md`；工程流程规范 `Process-0x` 见 `sdd/process/`），目标是覆盖 LLVM 编译器、QEMU 模拟器、Chipyard 仿真器和 Linux 内核的全栈支持（**已完成里程碑（M1–M24）见 `.tao/archive/`**；**后续方向与未裁项见 `.tao/knowledge/discussing.md`**；**上游↔v5 偏离台账见 `.tao/knowledge/MEMORY.md`**）。

## 当前版本号

| 组件 | 已发布版本 | 在研版本（`-rc`） |
|------|-----------|------------------|
| SimRISC | 0.5.7 | 0.5.8-rc |
| AEE / ABI | 0.9.5 | — |
| SEE / SBI | 0.8.4 | 0.8.5-rc |
| HEE / HBI | 0.1.2 | 0.1.4-rc |
| Toolchain | 0.5.3 | 0.5.3 |
| Toolchain-02 | 0.1.0 | 0.1.0 |
| Machine | 0.4.0 | 0.4.11 |

「**已发布版本**」＝ `sdd/spec/` 各册**最近一次正式发布版本**（见各册文末「附录：版本与变更记录」，注意**非**册头在研版本），也是合约（`sdd/contracts/contract-*.md`）投影的版本（`check-spec-drift` 以此列比对）；「**在研版本**」＝ 各册文末「附录：版本与变更记录」顶部累积段（自上次发布后**确有内容改动**者为 `<z+1>-rc`，否则与已发布版本相同；口径见 `sdd/spec/README.md`「册维护约定」）。同步要求：AEE ↔ ABI、SEE ↔ SBI、HEE ↔ HBI 组内版本必须一致，全部基于同一 SimRISC 版本号。无在研版本时「在研版本」列写 `—`。

## 项目里程碑

> 已完成里程碑（M1–M24 已归档）；**进行中**：无（下一里程碑待安排，方向见 `.tao/knowledge/discussing.md`）。成就事实取自 `.tao/archive/M*/m*-retrospective.md`。

| 里程碑 | 达成日 | 主题 |
| --- | --- | --- |
| M1 | 2026-09-22 | MC + QEMU 标量核心 + MC↔QEMU 集成 |
| M2 | 2026-10-04 | 规范与接口冻结（Normative Freeze） |
| M3 | 2026-10-05 | Basic CodeGen（纯整数） |
| M4 | 2026-10-07 | ELF 文件支持 + LLD 链接 + 汇编器遗留收口 |
| M5 | 2026-10-08 | SEE/HEE 运行环境 + semihosting |
| M6 | 2026-10-11 | 整数完整调用约定 + LLVM 欠账收口 + ELF 直载 + clang target + Embench |
| M7 | 2026-10-13 | picolibc 移植（自带 test）+ FP 后端完备（P0/P1）+ ISA↔后端覆盖矩阵 + 过渡 oracle |
| M8 | 2026-10-19 | 无内核 Linux 用户态栈：musl 静态→动态 + QEMU user-mode（`ADR-0025`） |
| M9 | 2026-10-24 | FP 完备性 + 线程支持 + ISA 收口（发布 SimRISC 0.5.5） |
| M10 | 2026-11-01 | CFX 五步（地址空间/PTE/TLB/DMA/启动链）+ 权限/时间/中断 + 工具链与测试收口 |
| M11 | 2026-11-09 | gem5 SE/FS 收口：完整 tset 双向一致 + SimRISC 0.5.6 发布 |
| M12 | 2026-11-15 | Chipyard 上跑通 `Kaiwu-Tiny`：非 cfx 指令全实现 + 启动链/semihosting 闭环 + embench/picolibc engine parity |
| M13 | 2026-11-15 | 三平台差分对齐（QEMU/gem5/chipyard，含浮点）：864 镜像逐例一致、差异 0 + `rf2rf` 批 + 伪指令体系迁章 |
| M14 | 2026-11-22 | Linux bring-up（K0–K5）：`arch/dadao` 用户态闭环 + 启动 ABI/时钟/信号面 + K3 退役 |
| M15 | 2026-11-22 | ISA 语义结构化：IDL v0 + 12 册 operation（263 条）+ 渲染/门控 + SimRISC 0.5.7 |
| M16 | 2026-11-27 | gem5 Timing / chipyard wuming 与 `tdd/arch` 三方载体对齐（Tiny + Vast；cfx 0/2/3/4/5/15/32/34/63） |
| M17 | 2026-11-27 | IDL 可执行参考模型 + 四方差分（IDL/QEMU/gem5/RTL，golden = IDL）：274 镜像零红 |
| M18 | 2026-11-28 | Linux 测试集（选择与修复）+ K6：busybox/K6 82/82、kselftest 两轮一致、LTP 两轮 14/14 |
| M19 | 2026-12-07 | 测试搬上 FPGA 板：`tdd/inst` 275/275、`tdd/ee-tiny` 191 例判定全 PASS，签名流与 QEMU 逐字节一致；50 MHz +3.165、100 MHz −1.569（转 M21） |
| M20 | 2026-12-11 | 引擎缺陷收口 + 7 节点全平台 longrace：gem5 SE stat/timing/semihosting/fork/setuid 等修复、同源寄存器用例补齐、L1/L2/L3 全绿 |
| M21 | 2026-12-16 | 流水线（gem5 Minor + rtl-wuqing）：Rocket 化五级流水线、Gewu 复用、50 MHz 上板 275/275 + fuzz 30/30、周期模型独立成册 |
| M22 | 2026-12-17 | Gewu cfx 完善 + RTL/FPGA 验证 → Linux：Vast 去 LLC + 64 KiB L1、DDR/MIG、Vast semihosting；Wuming/Wuqing Vast FPGA 启动 Linux 到 busybox shell 与显式交互入口 |
| M23 | 2026-12-17 | userland：`sdd/`/`tdd/` 与各层目录归位、顶层 `tools/` 消除；Buildroot rootfs（erofs+tmpfs overlay）+ minifs；busybox 交互式 shell（行编辑/补全/作业控制）；`cfx_blk` 规范/QEMU/gem5/内核驱动 |
| M24 | 2026-12-21 | 仓库整理：任务号/注释瘦身与门控重整、gem5 Minor 切换、多组件审查修复（LLVM/QEMU/gem5/内核/RTL/musl）、FPGA wuming/wuqing 验证与 Wuming 50MHz 时序、L3/longrace 与 check-lit 收尾 |

### M1（2026-09-22）MC + QEMU 标量核心 + MC↔QEMU 集成

- `llvm-mc` 可汇编/反汇编全部 M1 指令（L1 编码 oracle 68/68）。
- `qemu-system-dadao` 在 MMU-off 裸机模式执行标量程序（`check_qemu_trans` 256/256）。
- MC→QEMU→结果比对闭环：747 向量，739 passed / 0 failed；覆盖 178/178 + 跨模块接口 80/80。

### M2（2026-10-04）规范与接口冻结（Normative Freeze）

- `sdd/spec/`（0.5.4；版本以规范版本表为准）→ 投影（`sdd/data/*`、`contract-*.md`）→ checker 三层机械一致；投影表缺口清零 / 显式 deferred（4 项）。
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
- semihosting：`trap`（tag `immu18[17:16]==2'b11`）走共享层 `do_common_semihosting`（ARM 号值）；**`SYS_EXIT` 取代 `exit port`**；console 逐字节（LLVM 侧 `trap`/`escape`/`cfx2rc`/`cfx2rd`）。（历史口径；M10 已迁 `0x3FF00–0x3FFFF`，见 `ADR-0038`）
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
- **门控分层 L1/L2/L3**（`sdd/process/Process-07`）+ **过渡 oracle**（宿主机参照，登记「非判据真源」）。
- 归档与回顾见 `.tao/archive/M7/`（`README.md` / `m7-retrospective.md`）。

### M8（2026-10-19）无内核 Linux 用户态栈：musl 静态→动态 + QEMU user-mode

- musl 1.2.6 **静态 + 动态**两档可编可跑：`libc.so` / `ld-musl-dadao.so.1` / `PT_INTERP` / GOT·PLT / PIC（`QEMU-062t` 两档 E2E）。
- `qemu-dadao`（user-mode）承接 syscall 直通与动态装载；`P4`（RISC-V 交叉对照）由用户 2026-10-18 裁定**不作**。
- ABI/后端收口：`long double` = **binary128**（`ADR-0030`）、变参三游标（`ADR-0031`）、**SP 16 B 对齐**、`rb2` 帧指针、`@@` 注释符、`brind`/f128 libcall/i32 窄返回。
- 三套大型测试两档如实分类（权威跑）：`embench-iot` 38/38 + 38/38；`libc-test` 静态 `309/0/4/24`、动态 `312/0/4/21`；`llvm-test-suite` 两档同 `201/3/0/16/2`；失败逐条归因（`ISS-265` 等）。
- 门控 L1/L2/L3 全绿；归档与回顾见 `.tao/archive/M8/`（`README.md` / `m8-retrospective.md` / `issues-closed.md`）。

### M9（2026-10-24）FP 完备性 + 线程支持 + ISA 收口（发布 SimRISC 0.5.5）

- **浮点能力补齐（前端可直接用）**：融合乘加 `fma`（单次舍入）、最小/最大值、取整六档、分类（`is.fpclass`）、`remainder`、`ldexp`、舍入模式读写、饱和转换；`fma`/`fmin`/`fmax`/`fabs`/`copysign`/`rint` 等 C 库函数调用**各 1 条指令、无 libcall**。
- **线程与 TLS 可用**：musl 端口补齐 `clone`，`pthread_create`/`pthread_join`/`posix_spawn` 可用；`__thread` 静态 TLS 与动态 TLS（含 `dlopen`）打通；`libc-test` 中原被阻塞的 20 例线程用例全部通过（仅 `pthread_create-oom` 这类 OOM 边界用例仍受限）。
- **整数与位操作**：8/16/32 位窄指令启用（`add.st/sw/sb` 等各 1 条，不再一律按 64 位算）；`clz`/`ctz`/`popcount`/`bswap` 各 1 条（原来分别要 10 条、7 条）；结构体/小数组拷贝用多寄存器 `ldm`/`stm` 合并。
- **原子与内存序**：`fence` 与 `lr`/`sc` 全部实现（核芯功能扩展 `cfxld`/`cfxst` 已删除）。
- **发布与验收**：SimRISC **0.5.5**；三套大型测试两档复跑 **0 fail**（`embench-iot` 38/38；`libc-test` 静态 331 / 动态 338 pass；`llvm-test-suite` 静态 204 / 动态 203 pass）。
- 归档与回顾见 `.tao/archive/M9/`（`README.md` / `m9-retrospective.md` / `issues-closed.md`）。

### M10（2026-11-01）CFX 五步 + 权限/时间/中断 + 工具链与测试收口

- **CFX 地址空间与页表**：`addr[47:42]` 选 cfxha；`cfx_ptw` 的 PTBR/PTW、PTE 页表步进、页权限；TLB 命中/失效、16 位 ASID、G/A-D 回写、`PTWERR`；48 位地址与 reserved cfx 规则。
- **`cfx_pmem` 与 DMA**：64 KiB SRAM、SRAM↔PA DMA、`PMEM_DMA` 异步完成/错误、SBI FID 6/7/8、`BUSY/DONE/ERROR/ERR_CODE`、W1C 与 pending。
- **启动链**：256 KiB BootROM 镜像表与 ELF 校验；`power → hmon → smon`；smon 首张页表与 PTW；`escape` 返回；HBI/SBI 启动移交口径。
- **CFX 权限与空间**：两轴权限（cfxmem/cfxreg/cfxexe/cfxtrap）、`cg_reg_deleg` 强制检查、自身不豁免；cg7 16×4 只读空间描述（写任意 rc ⇒ `CFXREG`）；reserved cfx 清理与普通 `ld/st` 的 `CFXMEM` 覆盖。
- **时间与异步中断**：`cfx_time`（1 GHz、64 位）+ 单 hart `cfx_hart`（64 位 cycle/insn、`timer_cmp`/`timer_ctrl`、`IMASK`/`ISTATUS`）；`PMEM_DMA` 与 `TIMER` 统一仲裁——pending 只记在目标 cfx，按目标 cfxha 升序、单层投递，mask 保留并在解除后补投，不引入 `async_enable`/跨 cfx 聚合位图。
- **CFX 汇编与接口**：cfx 别名运行时表；`format=2` 的 `array`/`stride`；cg7 `space_*[i]` 48 条数组；LLVM 汇编器/反汇编器按 stride 往返；`escape` 偏移收窄为 0/+4（`imms18[17:1]` SBZ）。
- **LLVM 后端**：64 位缺省与 DWARF64；default/large 代码模型与代码跨度门控；窄整数 canonical extension/neg；i64 移位立即数；循环 PHI 的 GPRB；`cmp.u*` 语义；大端 fixup 元数据。
- **测试与门控**：tests 四 scope 迁移（inst/arch/unit/tset）；生成器 `--check` 与落点守卫；L2/L3 严格分层、L3 报告机检、回归运行观测（含 gem5 SE/FS 成员，独立锁）；runner 孤儿清理；llvm-ts 零 known-fail；libc-test/embench 两档；reserved cfx 向量补齐。
- **规范收口**：六册 C1–C11 落实（AEE/ABI 0.9.3、SEE/SBI 0.7.2、HEE/HBI 0.1.3）；semihosting 迁 `0x3FF00–0x3FFFF`；删除 SBI 保留值 `0x3FFFF`；`cfx_timer→cfx_time`；`ADR-0017 D10` 数组 stride 修订；open issue 归零。
- **终局验收**：`longrace` **4/4 PASS**（libc-test / llvm-ts / embench / arch:cfx）；L1/L2/L3 与 `check-milestone` 全绿；`INTEG-052m` 为 M10 里程碑核验册；`INFRA-113t` 为 M10 后清理（不纳入本里程碑）。
### M11（2026-11-09）gem5 SE/FS 收口 + SimRISC 0.5.6 发布

- **SE 基线**：`libc-test` / `llvm-ts` / `embench` static 全量（589 例）在 gem5 SE 与 QEMU user 上逐例对照；预算按套件（300/600/300 s），`timeout` 单列不记能力缺口；1200 s 复测把 23 例转 PASS、72 例仍超时（纯计算量）。
- **SE 动态**：`ET_EXEC + PT_INTERP` + ldso 装载；三套件 dynamic 全量（590 / 451 / 451），`gem5_only_fail=4` 全属输出捕获顺序问题（`ISS-357`），`qemu_only_fail=0`。
- **FS 与 semihosting**：Tiny/Vast 双 profile；semihosting 25 服务与 `SYS_EXIT` 闭环；`math_test` 的 B7 浮点缺陷经 `INTEG-058t` 修复（f2i 舍入方向），本里程碑定位并注销登记。
- **一致性矩阵**：`docs/TestReports/M11-三平台一致矩阵.md`（`vast/arch` 269/269、`tiny|vast inst` 各 1029）；SE 段 static/dynamic 双档，逐条归因、无未归因项。
- **回归运行**：QEMU 4 成员 + gem5 SE 3 成员 + gem5 FS 1 成员（8 成员），各成员独立超时与结果 guard。
- **规范发布**：SimRISC **0.5.6** 发布（13 册去 `-rc`，变更记录按主题归并，含编码不兼容变更）；`Kaiwu` 机器命名定为 `kaiwu-tiny` / `kaiwu-vast`（profile `Tiny`/`Vast`）。
- **归档**：`.tao/archive/M11/`（**114 册**，含 6 个「M10 后」维护任务；回顾 `m11-retrospective.md`；关闭 issue 14 条）。

### M12（2026-11-15）Chipyard 上跑通 `Kaiwu-Tiny`

- **指令**：全部非 cfx 指令在 `WumingTinyConfig` 上实现（解码 + 整数 ALU + 访存/块传送 + 控制流/RAS + 位操作/原子 + FP 全套 + `cfx` 寄存器组），逐组留 RTL 与三方一致的向量证据；三平台差分复核归 M13。
- **启动链**：Tiny BootROM 固定固件 → `power` 搬运 → 最小 hmon handler；`cfx_power`/`cfx3` 寄存器组与同步异常按 `escape` 0/+4 进 hmon。
- **semihosting**：harness 侧应答者（`SYS_EXIT`/`SYS_WRITE` 闭环、参数块回写、命令行选参），ELF 直载 SRAM。
- **engine parity**：`embench` 与 `picolibc-full` 在 chipyard Tiny 上与 qemu **逐例状态一致**（chipyard 独有失败 0；qemu 自身缺口登记在册、不计入）。embench 38 例中 36 PASS + 2 例预算耗尽（`timeout(12h)`，无判决）。
- **基线**：`bootrom.tiny.hex` 与 RTL 组件基线 `base+1`，补丁可重放（`check-patch-tree` chipyard 段 0 问题）。
- **遗留（要点）**：① embench `2 × timeout(12h)`（`depthconv-O0`/`matmult-int-O0` 打满 12 h、无判决，不计入独有失败）；② qemu 自身 5 例缺口（long-double libcall ×4 + CFX6 ×1；long-double 原记 `ISS-193`，该号已于 M9 关闭，现状另见 `ISS-446`）；③ `picolibc` 5 例多线程/TEE 类 `EXCLUDED` + `test-memmem` 未跑；④ 平台分歧归 M13（`ISS-432`/`ISS-433`/`ISS-435`/`ISS-425`/`ISS-426`）；⑤ 多 hart 清除类归后续（`ISS-440`/`ISS-443`，建议 ADR）；`ISS-444` 归 M14。
- **归档**：`.tao/archive/M12/`（`README.md` 任务清单/流水/终局证据/MEMORY 摘录 + `m12-retrospective.md` + `issues-closed.md`；**42 册已迁入**，`check-archive` rc=0）。

### M13（2026-11-15）三平台差分对齐（QEMU / gem5 / chipyard，含浮点）

- **判据**：三平台**逐例**比较（不是"两实现一致即正确"）：链例比 `semi.out` **字节流**、故障例比 monitor 段退出码；期望值一律取自 `sdd/spec/`/契约，不从实现反推。
- **矩阵冻结**：`docs/TestReports/M13-三平台差分-矩阵.md` —— 整数 637 + FP 227 = **864 镜像三平台逐例一致、差异 0、未归因 0**；报告记 `input commit`，补 `chain_byte_errors` 字节级断言。
- **`rf2rf` 批**：`spec-010` 删 `ft2ft`/`fo2fo`、加 `rf2rf`（263 id）+ llvm/qemu/gem5/chipyard 四实现 + 载体 `02-reg-copy/rf2rf_orri_rf.S`；配套把伪指令体系迁入 `SimRISC-00 §5`、`SimRISC-03` 按 rd/rb/rf 拆三章、7 个伪指令专用载体（113 点）。
- **atomics**：指令层 `atomic_rmw.S`（13 点，三平台 104 B 一致）、编译器层执行型 `atomics_e2e`（20 点）、5 个 C 探针退役；多 hart 清除类记 GAP（`ISS-440`/`ISS-443`）。
- **门控与判据演进**：engine parity 口径、单二进制纪律、`timeout` 退出码口径、脚本入仓判据（会不会再跑）、复核分档（小改/中改/大改）；新增/加严 `check-inst-asm`、`check-archive`、`check-milestones-fresh`（R1/R2）。
- **遗留（要点）**：① `ISS-433`（`trap cfx_power` 三平台不一致）；② `ISS-440`/`ISS-443`（多 hart 的保留清除，已由 `ADR-0054` 定为"单 hart 不可观测、暂不实现"）；③ `ISS-446`/`ISS-447`/`ISS-448`；④ `07-floating-point` 的 10 个空白格。
- **归档**：`.tao/archive/M13/`（`README.md` 五节 / `m13-retrospective.md` / `issues-closed.md` 17 条；**107 册已迁入**，`check-archive` PASS）；`milestones-m13.md` 已合并进归档并删除。

### M14（2026-11-22）Linux bring-up（K0–K5）

- **定位**：基线 Linux `7.2.10`，平台 = QEMU system **单核 Vast**，控制台 = **semihosting**，启动传参 = 固定 **boot info 15 字段**（不引入设备树、UART、cache/LLC）；`arch/dadao` 按冻结契约重写，补丁系列 103 条。
- **阶段**：K0 工具链与启动契约（缺口矩阵 + 补丁组件化）→ K1 骨架出 vmlinux + 自建页表写 PTBR → K2 异常入口/cause 分派/时钟中断 → K3 页表与缺页（COW、栈增长按裁定移交 K4，K3 阶段**整体退役**）→ K4 进程/线程/上下文切换/futex → K5 用户态闭环（syscall、四组异常帧、`clocksource`/`clockevent`、信号面、**64 KiB ABI**）。
- **契约**：内核 VA 窗口 `[2TiB,3TiB)`（`ADR-0051`）；`cause_id` 18 位子原因；`escape` 恢复 `inner_cfx_code`；`contract-syscall` 内核侧扩展 §8–§11。
- **收口**：`make check-linux-k5` **280/280**（S/C/F/T/G/P/R 七组）；K0–K2、K4 探针全 rc=0；**K3 阶段整体退役**（`Process-07 §4a.2`）；**K6 移 M18**，pthread create/join 归 K6。
- **遗留（要点）**：`ISS-444`/`457`/`486`/`487`/`488`/`493`/`494` 转 M18（探针断言与既有偶发红）；`ISS-470`（门控 `CONFIG` 钉子）、`ISS-482`（同节 weak 重定位）已关闭；内核 vs 主流 ISA 差异盘点 195 条见 `kernel/linux/kernel-diff-vs-mainstream-isa.md`。
- **归档**：`.tao/archive/M14/`（`README.md` 五节 / `m14-retrospective.md` / `issues-closed.md` 10 条；**76 册已迁入**（1 册带 `> **已退役**` 注记），`check-archive` PASS）；`milestones-m14.md` 已合并进归档并删除。

### M15（2026-11-22）ISA 语义结构化（IDL v0 + 12 册 operation + 渲染/门控）

- **定位**：把 `sdd/spec/` 升级为「每条指令一段**可解析的 operation**」，**不执行**（执行归 M17）；以 `riscv-unified-db` 的 IDL 为准、只在不合适处扩展，不自造新语言。
- **语义源**：`idl/` 为源——`SimRISC-01`–`12.idl` 全量 **263** 条 operation + 语义库 v1 + 浮点库 `idl/lib/fp.idl`；`idl/tools/idl_render.py` 生成 `sdd/spec/` 内 IDL 块，`check-idl-sync` 逐字节守护；`.idl` 12 份 + `fp.idl` 全部 sha256 锁。
- **语言与布局**：语言规范迁 `sdd/spec/IDL-ISA语义描述语言与语义库.md`；IDL 块布局改造（节末集中 + 三级标题）；与 UDB 差异 263 条逐条判定（一致 100 / 偏离 68 / 特有 95，`idl/docs/diff-vs-udb.md`）。
- **发布**：SimRISC **0.5.7**（13 册去 `-rc`、变更记录按主题重排 21→5 组、清单 sha256）+ 发布投影。
- **测试资产与基础设施**：每 `.S` 一镜像（904→**272**）、`tdd/ee-tiny`/`ee-user`/`ee-vast` 资产集中、装载统一 `set.rd`/`set.rb`/`set.fo`→`set.rf`、picolibc Tiny 地址图与 `times()` 缩放、`refs/` 清空（数据源迁 `tdd/data/`）、`CONFIG_DADAO_*` 钉子门控。
- **遗留（要点）**：`ISS-502`（picolibc `clock()` 单位错 1000×）已关闭；`ISS-504/505/506`（picolibc harness 缓存假绿、`_SC_CLK_TCK` 口径）转 M16；`ISS-507` 属非里程碑项。
- **归档**：`.tao/archive/M15/`（`README.md` 五节 / `m15-retrospective.md` / `issues-closed.md` 1 条；**66 册已迁入**，`check-archive` PASS）；`milestones-m15.md` 已合并进归档并删除。

### M16（2026-11-27）gem5 Timing / chipyard wuming 与 `tdd/arch` 三方载体对齐

- **定位（历史；M24 已退役旧 timing CPU 与 wuming-cycle）**：对齐 gem5 旧时序 CPU 与 `chipyard-wuming`（RTL），覆盖 `tiny`/`vast` 两机型；只做 Timing（`Minor`/`O3` 待 `wuqing`/`wuxing` RTL）；另含 ISA 语义对齐（`ADR-0056` 子原因编码、`DADAO-12 §5.2` 同步异常路由）。现行 gem5：功能参考 `AtomicSimpleCPU`，时序参考 `MinorCPU`。
- **gem5 / chipyard**：Timing 钩子（默认 0 延迟）、Tiny/Vast 机型面、cfx 寄存器面与异常、PTW/TLB、D/I cache、pmem、power、time、异步 escape 出口帧与源接口；RTL 侧 `dadao-gewu` 独立 generator、`cfx_power_ctrl` 写侧、`WumingRegFile` RegRAS 改环形缓冲（`phys(i)=1+((base+i)%63)`，C1 空栈 PUSH 不推进 base）。
- **`tdd/arch`**：23 条用例（umon/ptw/cache/hart/pmem/time/power）+ QEMU/gem5/RTL 三承载、`expected-divergences.yaml`、`rtl-coverage.yaml`、`run_arch.py`（`--self-test`/单平台/多平台）；`make check-arch-smoke` 进 L2。
- **闭环要点**：`m16-chipyard-030` 把 `cfx15.S`「偶发挂死」定位为 `+max-cycles=200000` 截断（harness 时钟 = 2× core + 786）的测量伪影；`m16-chipyard-033` 去掉 RegRAS 每周期 62 槽搬移。
- **遗留（要点）**：`ISS-535`（`cfx_pmem` PA→SRAM DMA 直读未实现，P4 backlog → `issues-left.yaml`）；**三方差分收口按用户 2026-11-27 裁定移交 M20**（`m20-integ-001/002`；现场红项与工具链缺口见 `discussing.md` N40）。
- **归档**：`.tao/archive/M16/`（`README.md` 五节 / `m16-retrospective.md` / `issues-closed.md` 56 条；**95 册已迁入**，`check-archive` PASS）；`milestones-m16.md` 已合并进归档并删除。

### M17（2026-11-27）IDL 可执行参考模型 + 四方差分

- **定位**：把 M15 结构化的 `.idl` 跑起来，作为 IDL/QEMU/gem5/RTL 四方差分的**参考模型（golden = IDL）**；执行器用 Python，不依赖 Ruby/`idlc`；底座 `tdd/inst` **274** 镜像（Kaiwu-Tiny），判据 = 签名槽 + 退出码四方一致。
- **阶段交付**：语法子集/宽度规则 + Python 解析器 + 执行器核心 + 逐指令 trace（`001`–`004`）；非 FP 222 镜像四方零红 + `pending` 清零（`005`–`012`）；FP 50 镜像纳入、全四方进 `longrace`（`013`–`014`）；cfx 权限轴、RAS 环形缓冲、trace 全 64 槽/入口态计数、`DIV-18` 逐槽例外（`020`–`026`）。
- **关键裁定**：权限异常编码扁平位图（`ADR-0062`，删 `[39]`/`[57]`）；`opcodes.yaml` 单一写者（`ADR-0063`）；四平台统一 RegRAS 环形缓冲 `phys(i)=1+((base+i)%63)`；trace 计数严格相等；Tiny `DIV-18` 不造假常量、不跳过，按槽声明；多 hart 不在范围（2026-11-27）。
- **终局证据**：`make check-idl-full` **274/274 rc=0**（全四方）；trace **274/274**（249995 条）；`check-idl` 进 L2、`check-idl-full` 为 longrace 成员；`check-idl-parse`/`check-idl-exec-anchor`/`check-opcodes-repro` 进 L1，`check-inst-sig` 退役。
- **基线红（非 M17 面）**：L1 `check-patch-tree` 52 problem（linux 51/musl 1，`ISS-left-004`）；L3 `unit:full`/`tset:m6` 的 `stack-protector*.ll` 未归类（`ISS-left-005`）。
- **归档**：`.tao/archive/M17/`（`README.md` 五节 / `m17-retrospective.md` / `issues-closed.md` 21 条；**46 册已迁入**，`check-archive` PASS）；`milestones-m17.md` 已合并进归档并删除。

### M18（2026-11-28）Linux 测试集（选择与修复）+ K6

- **定位**：Linux 测试集（选择与修复）；K6 从 M14 移入作为入口批次（busybox shell + 基础命令回归 → K6 收口门控）。运行环境 = QEMU system `kaiwu-vast`；两套件都跑（`kselftest` 先、`LTP` 子集后，共用运行骨架）；分诊四分类 `KERNEL_BUG`/`TEST_ADAPT`/`UNSUPPORTED`/`SUITE_ENV`，每条非 PASS 必须有在库记录，禁静默跳过。
- **关键修复链（异步路径）**：`m18-linux-025` 用户态异步投递负载自旋（`ISS-m18-001`）→ `028` 异步返回主因 `CFXESC`（`ISS-m18-009`）→ `029` 异步精确点残余（umon 四字出口意图，`ISS-m18-011`）→ `030` `trap_busy` 跨睡眠误报（`ISS-m18-012`）→ `031` supv 返回路径出口意图对称补（`ISS-m18-014`）。
- **交付**：busybox/K6 **82/82**；kselftest 两轮逐例一致（7 PASS + `mm-pfnmap` SKIP）；LTP 两轮 **14/14**；`check-syscall-abi` 86/86；musl `mallocng` 根因（`a_cas` 改 8 字节字 CAS）与 `ldso` 动态链接闭环（`m18-infra-001/002`）。
- **终局证据**：`check-linux-k6` 82/82；`check-patch-tree` 12 patch set / 464 patches 0 problem；`issues-m18` open=0（关闭 3、迁 18 到 `issues-left`、新增 6）。
- **基线红（非 M18 面）**：L1 `check-patch-tree` 52 problem（linux 51/musl 1，`ISS-left-004`）；L3 `unit:full`/`tset:m6` 的 `stack-protector*.ll` 未归类（`ISS-left-005`）。
- **归档**：`.tao/archive/M18/`（`README.md` 五节 / `m18-retrospective.md` / `issues-closed.md` 21 条；**73 册已迁入**，`check-archive` PASS）；`milestones-m18.md` 已合并进归档并删除。

### M19（2026-12-07）FPGA-Tiny：把测试搬上板

- **定位**：把 Kaiwu-Tiny 从仿真搬到 Genesys2 板（无 DDR、裸机，只上 wuming）。用户 2026-12-04 定：除 `tdd/inst` 指令向量外，`tdd/ee-tiny` 上**能跑的程序都要上板**。
- **上板结果（本里程碑的核心）**：`tdd/inst` **275/275 PASS**（one-bitstream + `--rearm`，签名流与 QEMU 逐字节一致）；`tdd/ee-tiny`（picolibc）清单 235 例，板上 **191 例判定全 PASS**（178 直接过 + 13 例慢例扩展预算后过），44 例不适用（QEMU oracle 不可得/排除）。
- **关键修复链（13 例超时）**：单例大多能过、连成一批必挂 → 返回地址栈跨复位累积（`chipyard-035`）→ re-arm 补齐 RF/cfx 复位态（`036`）→ semihosting 单形态后收尾 `trap` 需回写 hmon mask（`042`）；`fread` 预算递进到 3600 s、实测 3469.5 s PASS（`037`）。
- **流程与吞吐**：Vivado 流程、TSI 回传、`+loadmem` 握手打通；多放核 + settle 把单例 27.9 s 压到 **5.15 s**，全量 275 例约 22 min 跑完。
- **频率（未达成，已转 M21）**：50 MHz **+3.165**；100 MHz **−1.569**（post-place −1.067，主族 `qHead→memData`）；资源 LUT 68551 / FF 37858 / BRAM36 64 / DSP 38。
- **终局证据**：功能 57 PASS + 1 KNOWN-RED；周期 21/21；`check-tiny-hmon` 306；`check-idl` 275/275；`issues-m19` open=0。
- **归档**：`.tao/archive/M19/`（三件套 + 95 册，`check-archive` PASS）；判据与教训并入 `docs/DDLN/E-核芯设计/DD-E006` §7。

### M20（2026-12-11）引擎缺陷收口 + 7 节点全平台 longrace

- **定位**：「把当前能修的缺陷一次收口」——gem5 功能/时序模型、qemu/RTL 语义对齐、测试基础设施与 7 节点长跑回归。
- **引擎修复（代表）**：gem5 SE `struct stat` 144 B/64-bit nlink + `dup3`；timing 数据读改 `translateAtomic`（惰性 fixup，删 panic）；FS/SE semihosting 一致性；`fsync` 族；`setuid/setuid/setres*/setgroups`；fork 后 `curMacroStaticInst` 跨线程（子进程 MALIGN）。
- **RTL/固件**：WumingSemi 转发器按 ABI 传 `rb16` 地址（`DADAO_SEMIHOST_OUTPUT_BLOCK`）+ 三份 BootROM hex 重出；Tiny/Vast sim 与 canonical 固件窗口一致。
- **测试资产**：inst 向量补单源 rd0 与同源寄存器（24 组）并接入 L1（`--check-inst-same-source`）；longrace 逐 case 分发、按平台超时、长尾剔除、marathon 隔离、节点语料源树门控。
- **终局证据**：271 任务全部「已验证」、`issues-m20` 209 条全 closed；L1 PASS、L2 PASS、L3 PASS（`2026-12-10T202319Z` rc=0）；longrace 第十轮 3388 items（PASS 3233 / TIMEOUT 0，22 条 FAIL 由节点缺 `cfx-aliases.txt` 引起，修复后定向复验 PASS）。
- **归档**：`.tao/archive/M20/`（三件套 + 271 册，`check-archive` PASS）。

### M21（2026-12-16）流水线：gem5 Minor + rtl-wuqing

- **定位**：用户 2026-12-14 重定：以清晰的流水线划分为目标（gem5 Minor 与 rtl-wuqing 并行）；100 MHz 不作目标，时序数据只作记录；50 MHz 作为最终上板目标。
- **rtl-wuqing**：按 Rocket 结构重整五级流水线（s0/s1/s2+fq+IBuf、ID/EX 主干与冒险、MEM 拆分、WB 唯一提交点+wbq、Gewu 复用 MCP、异步中断边界）；275/275 签名与 wuming golden 一致、40/40 trace 零差；最终 50 MHz WNS +2.215 / TNS 0 / failing 0，LUT 94064 / FF 62726 / BRAM36 64 / DSP 38；板上 275/275 + fuzz 30/30。
- **周期模型**：`docs/core-wuqing-cycle-model.md` 独立成册（S5–S18 新结构重标、275 镜像/263 id 逐 id 实测、537679 指令/总 span 3507716/CPI≈6.524、复测与 Minor 分层规则）。
- **gem5 Minor**：单发射宽度对齐 1；功能对拍与完整度收口（FS/SE semihosting pending-store 读写可见性、LR/SC LSQ、MALIGN/IALIGN、信号投递与 SE 信号帧 2376/2248/2080、clone holdFetch、激活线程集吞吐）；SE libc 330/0、FS 275×3 各 275/275。
- **testcases**：随机差分 fuzz 五腿（IDL/QEMU/gem5/RTL/board）；退出分类共享收口；musl ucontext/mcontext ABI 与 sigframe 几何更新。
- **终局证据**：107 任务全部「已验证」；`issues-m21` 26 条全 closed；L1 PASS、`check-archive` PASS（L3 报告为 M20 期，见归档 README §3）；`issues-m21` 已随归档冻结。
- **遗留/待裁**：`WuqingMdu` FP 加减乘等待参数与 `gem5-minor-cycle-layering.md` 生成块 wuqing 文案待收尾，已记入 `.tao/knowledge/discussing.md`；50/100 MHz 长锥只记录。
- **归档**：`.tao/archive/M21/`（三件套 + 107 册，`check-archive` PASS）。

### M22（2026-12-17）Gewu cfx 完善 + RTL/FPGA 验证 → Linux

- **定位**：用户 2026-12-09 重定：先完善 Gewu cfx，再在 RTL 与 FPGA 上分别验证各 cfx，最后启动 Linux；保留 TSI，不做 TSI→UART；DDR/MIG 独立阶段；Linux 到用户态 shell 为终态。
- **Gewu/平台**：Vast cfx `0/2/3/4/5/15/32/61/62/63` 与 Tiny cfx `3/63`；Gewu 结构重整（PTW/Cache/File/Pmem/Time）；Vast 去系统 LLC、L1 RocketChip 形 64 KiB/侧、DDR3/MIG 与 TSI→DDR 装载、Vast FPGA semihosting（guest ABI 不变）。
- **Linux 与显式入口**：Wuming 外部 initramfs 内核（`vmlinux` `61f85ccc…`，minifs 425 applets）+ 最终 50 MHz bit `d05fb2a5…` 启动到 busybox shell（固定命令 20/20、真 tty 交互 rc=7）；Wuqing Vast 核心接入与唯一 `WuqingVastFPGAConfig` 50 MHz bit `de5bffeafe…`（修 semihost `rd8` 冒险）同样启动到 shell（固定命令 20/20、真 tty 交互 rc=7）；`make fpga-linux-shell CORE=wuming|wuqing` 显式交互入口。
- **终局证据**：48 任务全部「已验证」；`issues-m22` 1 条 closed（`ISS-m22-001`）；L1/`check-archive` PASS；Wuqing 50 MHz 核组 WNS +1.693、全设计/200 MHz MIG/AXI 组 −0.182/11 failing 如实记录。
- **遗留/待裁**：`ISS-m22-002`（semihost 邮箱占 hmon SRAM 保留区）转 M24；200 MHz 时序闭合另立；跨里程碑待裁见 `.tao/knowledge/discussing.md`。
- **归档**：`.tao/archive/M22/`（三件套 + 48 册，`check-archive` PASS）。

### M23（2026-12-17）userland：目录归位 + 镜像组装 + 交互式 shell

- **定位**：用户 2026-12-08 裁定：**userland（用户态软件包与镜像）**；`userland/` 管组装层与两产物——**minifs**（ramfs/initramfs，常驻内存，验「核与 ISA 对不对」）与 **rootfs**（Buildroot 外部工具链 + 只读 erofs + tmpfs overlay，验「真实程序能不能跑」，仅 Vast）；载体 QEMU/gem5 user 模式直挂宿主目录、Vast 走 SD + `cfx_blk`（FPGA SD 物理通道后置）。
- **目录与基础设施归位**：`spec`/`contracts`/`process` → `sdd/`（`spec`/`data`/`contracts`/`tools`/`process`/`flow`）；`tests` → `tdd/`（testcases 并入 `tdd/tools`）；`components` → `hdl/`（chipyard 工具、fpga→board-genesys2/fesvr）；`sim/`、`kernel/`、`toolchain/`、`firmware/`、`userland/` 各自收拢；`.tao/tasks/` 按里程碑分目录；`tools/infra` 按域三分入 `tdd/tools`/`sdd/tools`/`sdd/flow`，顶层 `tools/` 消除。
- **userland 产物**：minifs 迁移并保持 4 MiB 上限；Buildroot rootfs 从最小镜像到工具集+基准（71→30 MB 瘦身）；erofs 只读根 + 纯净 `/init`（纯脚本挂载校验后 `exec /bin/sh`）+ tmpfs overlay + SD 原始布局；user 模式（qemu-user/gem5-SE）与 QEMU/gem5 Vast 端到端同一产物。
- **交互式 shell 全链路**：semihost 控制台 `/dev/console` 重建真 termios（非规范逐字节读、ECHO/ISIG、TIOCSPGRP/GPGRP、SIGINT/SIGTSTP/SIGTTIN/SIGTTOU）并修内核孤儿 pgrp 判定；busybox 开 `FEATURE_EDITING`/`FEATURE_TAB_COMPLETION`/`ASH_JOB_CONTROL`/`HUSH_JOB`；pty 门控 `check-linux-k6-interactive` 28/28（历史/补全/编辑/`^C`/`^Z`+`jobs`/`fg`/`bg`/`kill %1`/`&`+`wait`）。
- **其它交付**：`cfx_blk`（cfxha 33）契约/寄存器表（`DADAO-12`/`DADAO-22` 0.8.5-rc）、QEMU/gem5 设备模型、内核驱动；LLVM lld 并发堆损坏/BlockAddress PIC/libcall/readelf 修复；`tdd/arch/cfx-coverage` 刷新为 `implemented 67 / missing 3 / n-a 2`。
- **终局证据**：63 任务全部「已验证」；无 M23 issue 册（0 条 closed_in: M23）；`make check` L1 PASS、`check-archive` PASS、`check-patch-tree` 14 sets/550 patches OK、`check-linux-k5` 133/133、`check-linux-k6` 90/90、`check-linux-k6-interactive` 28/28。
- **遗留/待裁**：cfx-coverage 仍 missing 3 格（Vast cfx5 board、cfx61 tests-arch/board）；`check_contract_spec_facts --strict-comments` 13 处注记性旧区间（非门控）；跨里程碑待裁见 `.tao/knowledge/discussing.md`。
- **归档**：`.tao/archive/M23/`（三件套 + 16 模块子目录 63 册，`check-archive` PASS）。

### M24（2026-12-21）仓库整理

- **定位与收口**：用户 2026-12-11 指定「仓库整理」——按用户逐件安排的清单，补齐/收敛仓库中已发现的用例与口径缺口，不预留任务号、不预先拆全链。最终 136 件任务（12 个模块：chipyard 15 / fpga 2 / gem5 13 / hdl 1 / infra 38 / linux 9 / llvm 10 / qemu 6 / spec 18 / testcases 18 / toolchain 5 / userland 1）全部「已验证」；无 M24 关闭 issue（`closed_in: M24` 0 条）。
- **瘦身、规则与仓库结构**：清理全仓代码/文档/补丁里的历史任务号并做注释瘦身（`tools/`、docs/fpga/sdd/data/idl/spec、`toolchain/`、`kernel/`、`llvm-project`、`tdd/`、`hdl/chipyard`、`sim/qemu`、`sim/gem5`、`userland`/`firmware` 的补丁集均重导出）；`check-task-number-refs` 并入 L1，补上里程碑残留清理与门控；删掉 5 组过拟合门控及 `containers/`/Docker 目标；`.manifests.toml` 统一为 schema v2（根 + 各层 `[[component]]`/`[[reference]]`/`[gate]`/`[subtree]` 与统一 loader），并补全/审计任务台账的用时记录。`MEMORY.md` 入口页、`.tao/README.md` 与平台表同步重整。
- **测试向量与测试工具**：补齐 `or.o`/`rem.so`、04/08/09/10 册、FP 转换与 `cs.*` 等一批 `rd0` 孤立源操作数用例；补移位/分支边界、`aip.si` 注释修正、Vast semihost 邮箱避开、普通页 GPF 预热后缺失的跨平台 `arch-ptw` 用例；修 `tdd` 工具假绿、签名宏与驱动问题（含后续 `longrace` 成员状态规则/预构建软链修复）。
- **gem5 迁到 Minor 与周期模型退役**：把时序参考统一切到 gem5 `MinorCPU`（非 longrace 工具调用点与 longrace 成员/预检组同步），删除 `TimingSimpleCPU` 与 `wuming-cycle`（gem5 补丁 124→118、调用点去周期表、重建冒烟、工具/文档/ADR 退场），并修 `ftrem`/`forem` 区间、普通 store 清 LR、线程 `clone` 的 `ra0`/MemRAS、FP 下溢/LR、prctl `DUMPABLE` 与 fork/execve 语义等审查项。
- **LLVM 与工具链 ABI**：修 >64B `byval` 副本/栈对齐/`va_arg` 整型 complex、带帧指针函数在 SP 之下保存 `rb2`、128 位返回值偶/奇配对与栈上 float 位置、`HFA`/`i128`/`sret` 一致性、通用聚合返回按每 bank K=8 寄存器承载、复审回归（栈重对齐/帧指针尾调用/sret 尾调用）、聚合返回的 padding/位域/union ABI 分类等；数据指导符唯一集诊断路径从旧 `spec/Toolchain-01` 改为 `sdd/spec/Toolchain-01`，使长期基线红 `data-directive-unique-set.s` 消除、`check-lit` 226/226 全绿。
- **QEMU / 内核 / musl**：QEMU 修 `helper.c` 缺 `CONFIG_DEVICES`、64 KiB 地址缓存掩盖 8 KiB 小页缺失、PI-futex 丢唤醒与 SRAM 越界等；内核修 futex 内联 `lr/sc` 缺异常表、`fault.c` 缺页计数/COW 隔离/信号类型/原子区缺页/`VM_FAULT_NOPAGE`、`clone` 子线程 `ra0`/MemRAS、块设备非整扇区分段与 `dma_alignment` 及剩余审查项；musl 修 `prctl` 参数寄存器组、线程栈保留 64 KiB MemRAS、`a_cas` 失败路径屏障、`pthread_create` TLS 竞态与 `PTHREAD_STACK_MIN`；规范同步线程栈 MemRAS、IEEE 754-2019 浮点下溢 tininess、栈上 float 8 字节 slot、`cg6` 对齐、PTWFAULT/PTWACCERR 描述等。
- **RTL 与 FPGA**：chipyard 修 `WuqingMdu` FP 等待参数、wuming 回正轨「窄档」整数 ALU+乘执行 1 拍（`mul.uo` 7→2、窄位 6→1，div/FP/访存不变）、`cfx_time` 时基定为核 cycle、`escape` 后中断补投脉冲、Wuming 异步中断 FP 长延迟取消、Wuming/Wuqing 剩余审查项、Gewu 缓存/TLB 双写口等审查项、页表物理访问失败改 `PTWFAULT`/`PTWACCERR`、论证型注释清理；完成第三轮 RTL 实质改动的仿真与模块级综合、Wuqing 200 MHz MIG/AXI 时序诊断与候选 bit 上板验证。用户 2026-12-20 追加 4 小时限时 FPGA 验证：Wuqing 当前 RTL（Tiny/Vast bit `2c7092ac…`/`cf9d0d9f…`，WNS +0.593/+0.042）完成 `tdd/inst`、`tdd/fuzz`、Linux 到 shell 脚本全 PASS；Wuming 当前 RTL 当时 50 MHz 失败，`m24-chipyard-015` 定位为 `WumingRas` 在 `ra0` 软件写同拍组合刷新读的长路径（加 `readPortFree`/`swRefreshPending` 延后到 RA 读口空闲拍），重建当前 RTL Tiny/Vast bit（`6af1259a…`/`b7f3d3ea…`，WNS +0.373/+0.054，0 failing）后用新 bit 重跑三测试全 PASS，并同步 `board_linux_run.py` Wuming pin；全程远程 JTAG、板锁串行、无上下电/物理拔插/物理复位。
- **规范/ADR/契约与文档**：Vast semihost 内部邮箱登记入 `Kaiwu`；48 份归档 ADR 逐份审计，边界 ADR（0004/0025/0030/0031/0055）内容迁入 `Kaiwu`/`DADAO-21`/contracts/`Toolchain-02-工具链约定.md` 后归档，baseline/upstream 重复记录 ADR 归档（48 归档/23 保留）；新增 `Toolchain-02`（LLVM 默认选项与四层命名 DADAO/Wuming/Gewu/Kaiwu）；同步陈旧 `escape`/`cg9`/semihosting 契约与 DDLN/arch 清单；用户 2026-12-20 授权改 `Toolchain-01 §3.1/§8`（`escape` 地址基址收窄、`-multiple-to-single` 已实现/默认关/四条拒绝、附录 0.5.4-rc 订正）并同步 `contract-asm §3.1`；同步 `DD-F003` 旧「尚未实现」状态（版本号均未升）。
- **构建链、节点与门控收尾**：多次共享重建（LLVM、musl、picolibc、BusyBox、内核、chipyard 仿真器）与 7 节点仓库/产物同步；修 gate lock/writer guard 信号下提前释锁、`sync_node_artifacts` 断线假 PASS、测试运行器旧 JSON/汇总假绿、Makefile 路径戳记、流程脚本清理/安装、`llvm-lit` 启动器缺 `main()`、门控命名归一、ISA 覆盖矩阵/cfx 别名重生成；L3 `check-full` 修 `CODE_PATHS` 已删根 `tools/`、ir-lli manifest 13 个未归类 `.ll`、`install-host` 副作用与内核恢复；修 L3 balance 实测 16.56 失衡（四类主机串行重测与投影公式，阈值 1.2/2.0 未放宽）及 `l3_run.py --self-test` 主工作树路径误判；`m24-infra-036` 完成 L3 复跑、longrace 代表子集与节点同步（用户裁定不重跑完整 longrace）。
- **终局证据**：136 任务全部「已验证」；无 M24 issue 台账（`closed_in: M24` 0 条）；`make check` L1 rc=0、`make check-modules` L2 rc=0（报告 `20261220T171120Z`，47.1s）、`make check-full` L3 rc=0（报告 `20261220T172326Z`，21/21 成员全绿、8 主机 415 用例全 PASS、wall 665.9s、`balance_ratio=1.1973` ok、覆盖率 complete）、`check-patch-tree` 14 sets / 555 patches OK、`check-lit` 226/226；7 节点同步到最终 master 且产物/运行库 md5 PASS。
- **遗留/待裁**：跨里程碑方向见 `.tao/knowledge/discussing.md`（cfx_blk SD 物理通道、cfx_llc/coherence manager、PTE cache + 接 L2 + A 位直接置 1、代码瘦身、架构符合性测试套件、乱序核、向量支持、SBI 设计与开发）；文档级非阻断注记（`contract-asm` 第 5 行 spec 版本写法、`Toolchain-01` 第 3 行实现状态表述、LLVM 补丁 3 处内部注释旧路径、DD-Z003 发展历程旧清单）留后续统一。
- **归档**：`.tao/archive/M24/`（三件套 + 12 模块子目录 136 册，`check-archive` PASS）。
