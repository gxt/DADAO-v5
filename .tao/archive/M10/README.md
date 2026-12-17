# M10 归档（Archive）

> **归档日期**：2026-11-01 ｜ **范围**：M10 里程碑（**cfx 空间/权限/启动链 + 工具链与测试收口**；2026-10-25 起 ~ **2026-11-01 达成**）的**全部任务书与相关记录**
> **状态（如实）**：**项目里程碑 M10 = 达成（2026-11-01）**——核验册 `INTEG-052m`（结论「M10 达成」）随本归档移入本目录 `integ/`；归档前 `make check-milestone` **rc=0**（现跑）。
> **归档判据**：任务书字段 `**项目里程碑**：M10` 且状态 `已验证`/`里程碑`（**71** 个 = infra 7 / integ 15（14 `t` + 1 `m`）/ llvm 12 / qemu 3 / spec 8 / testcases 26）；`issues.yaml` M10 期关闭项（**17** 条，见 `issues-closed.md`）。
> **留活（不归档）**：`INFRA-113t`（字段 `**项目里程碑**：M10 后`，状态 `待开始`，M10 后清理项）；`INTEG-051t` 字段带「M11 未定义，暂挂 M10，待用户确认」括注，`INTEG-052m` 已将其列入「本期任务」⇒ **按 M10 期任务归档**（字段原文随任务书保留）。
> **说明**：本目录是**历史归档**，不再活跃；权威摘要见 `m10-retrospective.md`，后续路线见 `.tao/knowledge/milestones.md`。
> **门控提示**：归档后 `.tao/tasks/**` 已无 `INTEG-*m` 档 ⇒ `make check-milestone` 的 ① 「当前里程碑无 `m` 册」为**预期红**（M11 规划立 `k`/`m` 后回绿），非本归档引入的缺陷；L1 `make check` 不含该目标（`Process-04 §8`）。

## 1. M10 任务清单（71 个，按模块）

| 模块 | 数量 | 任务号 |
|---|---|---|
| infra | 7 | INFRA-106t/107t/108t/109t/110t/112t/114t |
| integ | 15 | INTEG-038t–050t（连续 13 个）+ INTEG-051t + INTEG-052m（`integ/` 核验册） |
| llvm | 12 | LLVM-130t–141t |
| qemu | 3 | QEMU-074t/075t/076t |
| spec | 8 | SPEC-173t–180t |
| testcases | 26 | TESTCASES-063t/064t/065t/067t–089t（缺 066） |

> 任务书位于同目录下 `infra/` `integ/` `llvm/` `qemu/` `spec/` `testcases/` 子目录（`git mv` 保留 `R` rename 历史）。

## 2 任务流水（冻结）

> **冻结日期**：2026-11-01（`INFRA-117t`）。原样搬入 M10 期 **70** 个模块任务书流水（`INTEG-052m` 为 `里程碑` 册，沿用其自身口径不入流水）；行状态/时间/一句改动原样，全表不含登记注记。活台账仅保留 M10 后维护行。

| 编号 | 状态 | 完成时间 | 开始时间 | 实际运行时间 | 一句改动 |
| --- | --- | --- | --- | --- | --- |
| INFRA-114t | 已验证 | 2026-11-01 10:15 | 2026-11-01 09:53 | 22 min | check-sync-nonmaskable 白名单补 PMEM_DMA（异步源）；self-test 加可达断言；不改 spec 语义 |
| TESTCASES-089t | 已验证 | 2026-11-01 08:19 | 2026-11-01 07:42 | 37 min | reserved cfx（6–14、19–61）普通 ld/st 补 4 条 active CFXMEM 例；ledger/inventory 同步 |
| TESTCASES-088t | 已验证 | 2026-11-01 07:32 | 2026-11-01 06:34 | 58 min | mem 生成器 OUT 归位 tests/inst/base + 守卫；mem/isa/misc 补 `--check`（同渲染函数），10 册 0 diff |
| SPEC-180t | 已验证 | 2026-11-01 06:17 | 2026-11-01 02:30 | 3 h 47 min | escape 偏移收窄 0/+4：imms18[0]∈{0,1}、[17:1] SBZ、汇编器拒绝、执行期 ILLI |
| LLVM-141t | 已验证 | 2026-11-01 02:17 | 2026-11-01 01:28 | 49 min | cfx 别名表 format=2 + stride 数组：48 array（660 reg / 1428 展开）、解析器 stride、`space_*[i]` 可汇编/往返；lit 161/161、L1/L2 绿 |
| INTEG-051t | 已验证 | 2026-11-01 01:18 | 2026-10-31 23:25 | 1 h 53 min | 统一异步中断仲裁：pending 归目标 cfx（TIMER→cfx_hart、PMEM_DMA→cfx_pmem），低 cfxha 优先、单层投递、mask 保留/补投；14 例探针 |
| INFRA-112t | 已验证 | 2026-10-31 23:13 | 2026-10-31 22:43 | 30 min | `check-knowledge-dir` 回 L1：进 `_locked-check`、退出 `check-milestone`、Process-07 登记同步 |
| INTEG-050t | 已验证 | 2026-10-31 22:29 | 2026-10-31 22:29 | 0 min | cfx_time + 单 hart cfx_hart（64 位 cycle/insn、定时器、探针、m5 换 cfx_llc） |
| TESTCASES-087t | 已验证 | 2026-10-31 18:20 | 2026-10-31 18:20 | 0 min | ctrl 生成器 OUT_DIR 迁回 tests/inst/base；`--check` 逐字节校验 + 落点守卫 |
| TESTCASES-086t | 已验证 | 2026-10-31 16:10 | 2026-10-31 16:10 | 0 min | reserved cfx 异常期望修正：ctrl-ret[9] 取指 ⇒ CFXMEM；审计 tests/inst 全部 fault 期望 |
| INTEG-049t | 已验证 | 2026-10-31 12:30 | 2026-10-31 11:13 | 1 h 17 min | cg7 空间描述落地：16×4 只读表、写任意 rc ⇒ CFXREG、四类空间探针 |
| TESTCASES-085t | 已验证 | 2026-10-31 12:10 | 2026-10-31 12:10 | 0 min | runner 外杀后清理 qemu 孤儿：PID/PGID 登记 + SIGTERM/INT/HUP 钩子 + 公共助手 + 自检 |
| INTEG-048t | 已验证 | 2026-10-31 10:30 | 2026-10-31 09:23 | 1 h 7 min | `cfx_*_cg_reg_deleg` 强制检查：`CFXPERM`/bit3 恒 1/全 cg/不豁免 self；hmon 写 `0x8` 开 ptw/pmem/smon；power 仅 cfxmem bit2 开 BootROM |
| SPEC-179t | 已验证 | 2026-10-31 09:10 | 2026-10-31 09:10 | 0 min | 启动链/BootROM/权限口径清理：DADAO-12 BootROM 256 KiB；cg7 空间描述改 4 行数组（stride 4，768 别名）；Machine-01 启动链/PA0 |
| INTEG-047t | 已验证 | 2026-10-31 01:30 | 2026-10-31 01:30 | 0 min | cfx_pmem DMA 的 SBI 契约：§9 补 FID 6/7/8（WAIT 预留）、错误码 `-5` 忙、测试专用 provider 探针 |
| INTEG-046t | 已验证 | 2026-10-31 00:50 | 2026-10-31 00:40 | 10 min | Step5 启动链：256 KiB BootROM 表/ELF 校验、power→hmon→smon、smon 首张页表+PTW（ADR-0043） |
| INTEG-045t | 已验证 | 2026-10-30 20:41 | 2026-10-30 20:41 | 0 min | cfx 指令清理：reserved 规则/删 cfxld-cfxst/fence 宏表 |
| INTEG-044t | 已验证 | 2026-10-30 18:39 | 2026-10-30 18:39 | 0 min | CFX 两轴权限模型落地（ADR-0045） |
| INTEG-043t | 已验证 | 2026-10-30 11:06 | 2026-10-30 11:06 | 0 min | cfx_pmem SRAM 内偏移迁 0x3ff_0000_0000（核内 0x47ff_0000_0000；QEMU/探针 25 例/锁） |
| INTEG-042t | 已验证 | 2026-10-30 08:01 | 2026-10-30 08:01 | 0 min | Step 4：cfx_pmem 64 KiB SRAM + SRAM↔PA DMA/PMEM_DMA（ADR-0042；探针 23 例） |
| INTEG-041t | 已验证 | 2026-10-30 00:25 | 2026-10-29 23:32 | 53 min | fence ciii 落地（ADR-0044：0x79/cfxha/pred-succ/移册） |
| SPEC-178t | 已验证 | 2026-10-29 21:37 | 2026-10-29 21:37 | 0 min | 术语清理：移除地址高 6 位讨论期简写，统一 addr[47:42]/cfxha 表述 |
| INTEG-040t | 已验证 | 2026-10-29 15:23 | 2026-10-29 15:23 | 0 min | Step 3：TLB 并入 cfx_ptw/16 位 ASID/G/A-D 回写/PTWERR（ADR-0041；探针 34 例） |
| LLVM-140t | 已验证 | 2026-10-29 15:05 | 2026-10-29 15:05 | 0 min | 窄 neg extend 按节点自身类型（i32/i16）选 ext；lit 159、e2e 19/19、McCat 18-imp 两档 PASS |
| INTEG-039t | 已验证 | 2026-10-29 10:55 | 2026-10-29 10:55 | 0 min | Step 2：PTE/页表步进/页权限（ADR-0040；A/D 留 Step 3） |
| INTEG-038t | 已验证 | 2026-10-29 07:10 | 2026-10-12 12:01 | 16 天 19 h 9 min | Step 1：地址空间/PTBR/PTW 落地（ADR-0039；不含 PTE/TLB/DMA/启动） |
| TESTCASES-084t | 已验证 | 2026-10-28 20:22 | 2026-10-28 19:13 | 1 h 9 min | 测试残留清理：e2e→unit/llvm、删旧链接/32 wrapper/spec 路径/补丁注释 |
| LLVM-139t | 已验证 | 2026-10-28 18:35 | 2026-10-28 17:38 | 57 min | 循环指针 PHI GPRB machine pass（支配/verify/负例；lit 158、e2e 18/18） |
| LLVM-138t | 已验证 | 2026-10-28 17:15 | 2026-10-28 16:53 | 22 min | 窄整数 canonical extension 折叠（39 组；lit 156、oracle 84/84） |
| LLVM-137t | 已验证 | 2026-10-28 16:49 | 2026-10-28 16:17 | 32 min | i64 常量移位立即数选择（shl.o/shr.uo/shr.so；lit 155、oracle 18/18） |
| LLVM-136t | 已验证 | 2026-10-28 16:13 | 2026-10-28 15:45 | 28 min | PR 审计：不整体 merge（三回退保留）；137–139 重放点入 audits；lit 工具链 opt-in+identity |
| TESTCASES-076t | 已验证 | 2026-10-28 15:40 | 2026-10-27 06:49 | 1 天 8 h 51 min | 测试迁移收口（删旧+门控重写+clean/repro/night；L3/夜跑报告绿） |
| TESTCASES-083t | 已验证 | 2026-10-28 09:58 | 2026-10-27 23:27 | 10 h 31 min | L3 结果报告 + check-milestone 机检（check-l3-report） |
| TESTCASES-082t | 已验证 | 2026-10-28 09:55 | 2026-10-27 23:12 | 10 h 43 min | L3 去 tset smoke（严格一层；tset full 归夜跑） |
| TESTCASES-077t | 已验证 | 2026-10-28 07:47 | 2026-10-27 15:13 | 16 h 34 min | llvm-ts：aarch64/archie/plot2fig 等排除、Burg/cdecl/OptimizerEval 方言、mafft 1800s；两档 214/214、零 known-fail |
| TESTCASES-081t | 已验证 | 2026-10-28 02:35 | 2026-10-27 20:12 | 6 h 23 min | gawk/make/p2c 按 CMake 排除；archie/plot2fig excluded；ClamAV；SIG 判据（077 余项清） |
| TESTCASES-078t | 已验证 | 2026-10-28 01:59 | 2026-10-27 18:36 | 7 h 23 min | SPASS/lemon 胶水补丁；SPASS 参考不须重定（069t 74365d61 = 多传 -DocProof）；两档 md5-exact（ISS-338 关闭） |
| TESTCASES-080t | 已验证 | 2026-10-28 01:23 | 2026-10-27 17:53 | 7 h 30 min | llvm-ts 零 known-fail：obsequi/ft glibc PRNG、8b10b LE→BE；三条两档 pass、known-fail=0 |
| TESTCASES-079t | 已验证 | 2026-10-28 00:07 | 2026-10-27 17:07 | 7 h | consumer-typeset：musl catclose 无效句柄守卫（-1/EBADF），两档由 SIGBUS 转 pass（ISS-339） |
| TESTCASES-075t | 已验证 | 2026-10-27 06:35 | 2026-10-27 05:55 | 40 min | tset 迁移（libc-test/llvm-ts/embench；check-tset） |
| TESTCASES-074t | 已验证 | 2026-10-27 05:11 | 2026-10-27 03:54 | 1 h 17 min | unit 迁移（lit/codegen/ir-lli/picolibc；check-unit） |
| TESTCASES-073t | 已验证 | 2026-10-27 03:49 | 2026-10-27 02:31 | 1 h 18 min | arch 迁移：m5→tests/arch/umon、min-ROM→tools/testcases/arch、bootrom→shared、check-arch(-smoke)+旧名别名 |
| TESTCASES-072t | 已验证 | 2026-10-27 02:26 | 2026-10-27 01:55 | 31 min | inst 迁移：向量/探针→tests/inst、harness→tools/testcases/{lib,inst}、check-inst(-smoke)+旧名别名 |
| TESTCASES-071t | 已验证 | 2026-10-27 01:51 | 2026-10-27 01:38 | 13 min | 测试骨架与根级索引（P1；四 scope 目录 + 索引 + check-tests-index） |
| TESTCASES-069t | 已验证 | 2026-10-27 01:35 | 2026-10-27 00:37 | 58 min | ISS-266 四例判定：8b10b known-fail、dbms pass、SPASS 语料 UB、typeset 语料+musl；0 blocked |
| TESTCASES-068t | 已验证 | 2026-10-27 00:32 | 2026-10-27 00:08 | 24 min | qemu-user OOM 修复：-R 4G + flockfile known-fail（ISS-255/257） |
| TESTCASES-070t | 已验证 | 2026-10-27 00:01 | 2026-10-26 23:45 | 16 min | rev 向量重生成+门控、diff_ir_lli 2 个 .ll 归类（ISS-335/336） |
| INFRA-110t | 已验证 | 2026-10-26 23:44 | 2026-10-26 23:29 | 15 min | semihosting 旧口径文档清理（README 历史注记、DDLN、Machine-00、audit 头注） |
| SPEC-177t | 已验证 | 2026-10-26 23:27 | 2026-10-26 23:19 | 8 min | 删除 SBI 保留值 0x3FFFF（ISS-334 B）；SBI/SEE 0.7.3-rc |
| LLVM-135t | 已验证 | 2026-10-26 17:27 | 2026-10-26 17:27 | 0 min | cfx 别名运行时表：源码/反汇编共用名字，数据更新不重建 LLVM |
| TESTCASES-067t | 已验证 | 2026-10-26 14:05 | 2026-10-26 13:54 | 11 min | 测试框架调研与 tests 组织方案（主流 ISA 对照 + 生成物 A/B + 确定性） |
| QEMU-076t | 已验证 | 2026-10-26 13:18 | 2026-10-26 13:18 | 0 min | semihosting 调用点迁至 0x3FFxx（QEMU 译码 + bootrom/测试/探针 + picolibc/embench/musl 组件） |
| SPEC-176t | 已验证 | 2026-10-26 11:20 | 2026-10-26 11:20 | 0 min | semihosting 判定迁至 0x3FF00–0x3FFFF（ADR-0038）；HBI INIT 0x30001 解冲突 |
| SPEC-175t | 已验证 | 2026-10-26 09:47 | 2026-10-26 09:47 | 0 min | C1–C11 落实 + 六册发布 0.9.3/0.7.2/0.1.3（去 -rc）+ cfx_timer→cfx_time + HBI 启动移交重写 + 同步不可屏蔽门控 |
| TESTCASES-063t | 已验证 | 2026-10-26 06:45 | 2026-10-26 00:25 | 6 h 20 min | harness ret 路由/宽度修正；`ctrl-ret[0..3,8]`、`ctrl-call[5]` 转绿 |
| SPEC-174t | 已验证 | 2026-10-26 05:10 | 2026-10-26 04:46 | 24 min | DADAO 六册自洽性：机械修正 39 行；语义冲突 C1–C11 待裁定 |
| QEMU-075t | 已验证 | 2026-10-26 04:43 | 2026-10-26 04:27 | 16 min | 宿主信号族诊断：三组不同源（VA 耗尽 / 语料 / 未定）；`-R 4G` 可解 OOM 组 |
| INFRA-108t | 已验证 | 2026-10-26 04:23 | 2026-10-26 03:47 | 36 min | PIC libc 归档（`libc_pic.a`）+ 驱动 `-static-pie` 自动选 |
| LLVM-134t | 已验证 | 2026-10-26 03:41 | 2026-10-26 02:36 | 1 h 5 min | 去冗余 `ext.so`（6→0）+ ABS48 显示偏移 + cc1as/llvm-mc DWARF64 默认 |
| TESTCASES-064t | 已验证 | 2026-10-26 02:27 | 2026-10-26 00:52 | 1 h 35 min | picolibc `%p` 改 `va_arg(void*)`（bank 不匹配）；8 个 printf 变体转绿 |
| LLVM-132t | 已验证 | 2026-10-25 23:08 | 2026-10-25 20:46 | 2 h 22 min | fixup 元数据大端修正（`PCREL_HI 14` / `PCREL_LO 20`），`--show-encoding` 不再断言 |
| INFRA-109t | 已验证 | 2026-10-25 20:09 | 2026-10-25 19:49 | 20 min | 归档门控（结构 + `--verify`）移到 `check-milestone`，退出 L1 |
| LLVM-133t | 已验证 | 2026-10-25 19:45 | 2026-10-25 19:33 | 12 min | `cmp.u*` 语义核对（零代码改动）+ `cmp.ut→br.n` lit 断言 |
| TESTCASES-065t | 已验证 | 2026-10-25 19:28 | 2026-10-25 18:39 | 49 min | `cmp.{ut,uw,ub}` 向量期望改为 64 位全 1；生成器同步 + `cmp.ut→br.n` 序列 |
| QEMU-074t | 已验证 | 2026-10-25 18:33 | 2026-10-25 17:23 | 1 h 10 min | `cmp.{ut,uw,ub}` 去掉结果零扩展（-1 = 64 位全 1） |
| SPEC-173t | 已验证 | 2026-10-25 17:20 | 2026-10-25 16:51 | 29 min | `cmp.u*` 的 -1 改 64 位全 1；13 册 0.5.6-rc；00 第 255 行去版本号 |
| INFRA-107t | 已验证 | 2026-10-25 16:46 | 2026-10-25 16:00 | 46 min | 补 0.5.3 PROVENANCE 组合 sha + 逐文件表；`--verify` 跳过 `-rc`（ISS-333） |
| LLVM-131t | 已验证 | 2026-10-25 15:56 | 2026-10-25 14:05 | 1 h 51 min | 代码模型 default/large：驱动 `-mcmodel` 口径 + large 间接调用序列 + 远距布局用例 |
| INFRA-106t | 已验证 | 2026-10-25 13:48 | 2026-10-25 12:20 | 1 h 28 min | 代码跨度门控：REL26/20/14 余量报告 + 单 DSO 可执行区 <30 MiB（L2） |
| LLVM-130t | 已验证 | 2026-10-25 12:15 | 2026-10-25 11:23 | 52 min | 64 位缺省：CodePointerSize/CalleeSaveStackSlotSize=8 + 默认 DWARF64 + 位宽探针 |

## 3 终局证据（M10 达成时）

| 套件 | 结果 |
|---|---|
| 夜跑 `make check-night` | **4/4 PASS**：`tset libc-test` / `tset llvm-ts` / `tset embench` / `arch cfx` 四行 `rc=0`；报告 `.dadao/tests/night/2026-11-01-08/`（`manifest.tsv` + `run.log` + `meta.json`） |
| L3 全量戳 `20261031T170934Z` | 8 行 `rc=0`，`check-l3-report` PASS（报告 `.dadao/tests/l3/20261031T170934Z/`） |
| L1 `make check` / L2 `make check-modules` | 均 `rc=0`（2026-11-01 现跑） |
| 收尾门控 `make check-milestone` | `rc=0`（归档前现跑；`INFRA-114t` 修复 `check-sync-nonmaskable` 的 `PMEM_DMA` 白名单缺口后回绿） |
| open issue | **0**（归档前 `check_issues.py` 报 `0 open, 17 closed`；17 条见 `issues-closed.md`） |

## 4 MEMORY 摘录（M10 时期）

> **0 行**——`MEMORY.md` 纯 M10 行在 M10 归档时已移出；当前归档指针见 `.tao/knowledge/MEMORY.md`，权威摘要见本目录 `m10-retrospective.md`。

## 5 指针

- 里程碑定义/达成：`.tao/knowledge/milestones.md`（M10 归档指针行；任务流水 **70** 行已冻结在本 README §2，活台账仅留 M10 后维护行）
- 里程碑核验：本目录 `integ/INTEG-052m-M10里程碑核验.md`
- 里程碑回顾：本目录 `m10-retrospective.md`
- 关闭 issue 快照：本目录 `issues-closed.md`（17 条）
- 遗留台账：`.tao/knowledge/issues.yaml`（当前 `0 open`）、`.tao/knowledge/lessons.md`（教训/方法论）
- **跨文件引用说明**：本归档**未更新**历史引用；凡引用 `.tao/tasks/**` 中 M10 任务书路径者，其内容现位于本目录（历史指针）。
