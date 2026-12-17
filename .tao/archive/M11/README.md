# M11 归档（Archive）

> **归档日期**：2026-11-09 ｜ **范围**：M11 里程碑（2026-11-01 起，**2026-11-09 达成**）的全部任务书与相关记录
> **归档判据**：任务书字段 `**项目里程碑**：M11` 且状态 `已验证`（**114** 个 = gem5 33 / infra 30 / integ 9 / llvm 1 / qemu 9 / spec 16 / testcases 16）；任务流水冻结 **114** 条；`MEMORY.md` 纯 M11 行 **0** 行；`issues.yaml` ≤ 达成日关闭项 **14** 条（见 `issues-closed.md`）。
> **留活（不归档）**：无（`GEM5-033t` 已作为 M11 回溯项完成并归档）。（`INTEG-061t` 已作为归档任务自归档入 `integ/`）。原有的 6 个「M10 后（维护）」任务（`INFRA-113t`/`115t`/`116t`/`117t`/`118t`、`QEMU-077t`）经用户 2026-11-09 授权，字段改 `M11` 并补入本归档（它们完成于 M11 启动前的同一天，此前无里程碑认领）。
> **说明**：本目录是**历史归档**，不再活跃；权威摘要见 `m11-retrospective.md`，后续路线见 `.tao/knowledge/milestones.md`。

## 1 任务清单（114 个，按模块）

| 模块 | 数量 |
|---|---|
| gem5 | 33 |
| infra | 30 |
| integ | 9 |
| llvm | 1 |
| qemu | 9 |
| spec | 16 |
| testcases | 16 |

> 任务书位于同目录下模块子目录（`git mv` 保留 `R` rename 历史）。`gem5/` 为 M11 新增模块，归档白名单已同步（只加模块名，不改归档语义）。

## 2 任务流水（冻结）

> **冻结日期**：2026-11-09。M11 期 **114** 个任务书流水原样搬入（状态按任务书规范化为 `已验证`；`INTEG-061t` 为归档任务自身，最后自归档）；全表不含登记注记。活台账仅保留未开工项与 `M10 后（维护）` 行。

| 编号 | 状态 | 完成时间 | 开始时间 | 实际运行时间 | 一句改动 |
| --- | --- | --- | --- | --- | --- |
| TESTCASES-105t | 已验证 | 2026-11-09 16:12 | 2026-11-09 15:12 | 1 h | 回归运行（原夜跑）加 gem5 SE+FS 成员与报告接入 |
| GEM5-033t | 已验证 | 2026-11-09 21:23 | 2026-11-09 15:45 | 5 h 38 min | 注销 `PICOLIBC_KNOWN_BLOCKED`（B7 关闭式重登记） |
| INTEG-061t | 已验证 | 2026-11-09 17:38 | 2026-11-08 21:54 | 19 h 44 min | M11 里程碑核验与归档（无 m 册；查状态 + 归档） |
| GEM5-032t | 已验证 | 2026-11-09 15:44 | 2026-11-09 15:34 | 10 min | 定位 `math_test` 238→0 根因（`INTEG-058t` 的 f2i 舍入修正；B7 注销前置） |
| INTEG-059t | 已验证 | 2026-11-09 15:07 | 2026-11-09 12:08 | 2 h 59 min | G3 完整 tset 双向一致性（static+dynamic）+ 矩阵重生成 |
| TESTCASES-104t | 已验证 | 2026-11-09 12:07 | 2026-11-09 09:12 | 2 h 55 min | SE 动态档驱动 + QEMU dynamic 基线刷新 + 全量对照 |
| TESTCASES-103t | 已验证 | 2026-11-09 09:02 | 2026-11-09 04:50 | 4 h 12 min | SE 基线预算 120s→按套件 600s；timeout 单列并重跑 |
| SPEC-196t | 已验证 | 2026-11-09 04:17 | 2026-11-08 22:24 | 5 h 53 min | SimRISC 发布 0.5.6 + 版本与变更记录重整理 |
| GEM5-031t | 已验证 | 2026-11-08 22:06 | 2026-11-08 20:08 | 1 h 58 min | SE 补 `fchmod`/`fchmodat`/`fchmodat2`（ISS-346 closed） |
| INTEG-060t | 已验证 | 2026-11-08 19:03 | 2026-11-08 16:08 | 2 h 55 min | gem5 SE argmask 三方门控（musl/QEMU/gem5）+ 路径解析四引擎探针 |
| INFRA-146t | 已验证 | 2026-11-08 18:49 | 2026-11-08 17:32 | 1 h 17 min | 共享探针根迁出 /tmp（消除 L1 自触发）+ 大文件报告 |
| INFRA-145t | 已验证 | 2026-11-08 17:28 | 2026-11-08 16:50 | 38 min | 台账一致性 + 临时目录门控（靠规则不靠记忆） |
| INFRA-144t | 已验证 | 2026-11-08 16:23 | 2026-11-08 16:05 | 18 min | 引用门控死代码清理（ISS-353，判定零改动） |
| QEMU-085t | 已验证 | 2026-11-08 15:25 | 2026-11-08 11:17 | 4 h 8 min | mremap 增长的 guest RLIMIT_AS 检查（ISS-351）；双引擎 43 条一致 |
| GEM5-028t | 已验证 | 2026-11-08 14:44 | 2026-11-08 09:53 | 4 h 51 min | SE 文件映射 mmap（FileFDEntry→mapRegion）+ ldso 装 DSO 进 main；基线 337 例零回退 |
| INFRA-140t | 已验证 | 2026-11-08 14:20 | 2026-11-08 12:17 | 2 h 3 min | 子模块镜像 29→30（`riscv-isa-sim` 纳入并集，ISS-354） |
| INFRA-143t | 已验证 | 2026-11-08 14:18 | 2026-11-08 13:53 | 25 min | 「进行中」表增派单时间；派单即移入（不引入新状态） |
| INFRA-142t | 已验证 | 2026-11-08 13:03 | 2026-11-08 12:48 | 15 min | 台账文件头说明与删除历史归档指针（含 Process-04 口径澄清） |
| INFRA-141t | 已验证 | 2026-11-08 12:46 | 2026-11-08 12:19 | 27 min | 里程碑台账三分表（待开始·进行中·已验证，去状态列） |
| INFRA-139t | 已验证 | 2026-11-08 11:36 | 2026-11-08 11:20 | 16 min | 里程碑台账拆出「待开始」表（无时间列） |
| INFRA-138t | 已验证 | 2026-11-08 11:26 | 2026-11-08 10:32 | 54 min | chipyard 子模块离线镜像（29 个，266 MiB）+ fetch/sync_cache 集成 |
| INFRA-133t | 已验证 | 2026-11-08 10:26 | 2026-11-07 22:12 | 12 h 14 min | 节点 chipyard/Verilator/RISC-V 环境；两台 RocketConfig 构建通过、conda 包一致 |
| SPEC-195t | 已验证 | 2026-11-08 09:44 | 2026-11-08 08:58 | 46 min | Machine-v5 发布 0.4.0；版本与变更记录按重要性重排（8 组带标签） |
| GEM5-027t | 已验证 | 2026-11-08 09:43 | 2026-11-07 13:34 | 20 h 9 min | SE 动态装载器：ET_EXEC+PT_INTERP、auxv（宿主 creds）、--interp-dir/--redirect |
| INFRA-135t | 已验证 | 2026-11-08 08:59 | 2026-11-08 08:53 | 6 min | check-knowledge-refs 具体 `.work` 引用一律 FAIL（ISS-352，用户裁定 A） |
| INFRA-134t | 已验证 | 2026-11-08 04:01 | 2026-11-08 03:05 | 56 min | bootstrap 语义改名 + 隔离用例；remote.py 仓库根校验；L1 断言改 -k 封闭假绿（ISS-347/348） |
| GEM5-030t | 已验证 | 2026-11-08 04:00 | 2026-11-07 18:23 | 9 h 37 min | SE mprotect 真权限 + RLIMIT_AS/DATA/STACK；GROWSDOWN 四支与内核一致；434/148、6/0 |
| INFRA-132t | 已验证 | 2026-11-07 22:23 | 2026-11-07 21:49 | 34 min | 节点 `.cache` 增量同步（rsync，无 --delete）+ 逐 commit 校验；不做挂载 |
| INFRA-131t | 已验证 | 2026-11-07 21:35 | 2026-11-07 21:14 | 21 min | remote.py 假绿根除（cd 失败即非零）+ `~/` 展开 + git 失败不再报假状态 |
| INFRA-130t | 已验证 | 2026-11-07 21:11 | 2026-11-07 20:38 | 33 min | 节点引导 bootstrap_node.sh（8 步幂等）+ 远程派单 remote.py（status/preflight/run/collect） |
| INFRA-129t | 已验证 | 2026-11-07 20:28 | 2026-11-07 19:49 | 39 min | 清理运行期证据引用 23 处；空转判据按 found==0（用户裁定 A） |
| GEM5-029t | 已验证 | 2026-11-07 17:03 | 2026-11-07 13:14 | 3 h 49 min | SE syscall 语义对齐 7 项；436/146、6/0 不变；QEMU SS_AUTODISARM 补丁 |
| GEM5-026t | 已验证 | 2026-11-07 12:40 | 2026-11-07 09:40 | 3 h | gem5 SE 线程/futex/TLS；pass 435/blocked 147，threads 桶清零 |
| GEM5-025t | 已验证 | 2026-11-07 07:50 | 2026-11-07 03:27 | 4 h 23 min | gem5 SE IPC/多进程；pass 418/blocked 164，两桶清零；5 例环境缺口 |
| GEM5-024t | 已验证 | 2026-11-07 03:13 | 2026-11-06 23:58 | 3 h 15 min | gem5 SE 信号+资源限制+进程信息；pass 409/blocked 178，三桶清零 |
| GEM5-023t | 已验证 | 2026-11-06 23:47 | 2026-11-06 15:56 | 7 h 51 min | gem5 SE 文件 I/O + 时钟；pass 399/blocked 188，两桶清零 |
| INTEG-058t | 已验证 | 2026-11-06 20:00 | 2026-11-06 16:10 | 3 h 50 min | 转换舍入编码迁移：LLVM/QEMU/gem5/tests；9 math+pi 转绿、parity 269/0 |
| TESTCASES-102t | 已验证 | 2026-11-06 17:40 | 2026-11-06 10:36 | 7 h 4 min | timing 探针去 icount：20 例轮询/窗口断言；node/arch 269/269 blocked 0 |
| SPEC-194t | 已验证 | 2026-11-06 16:10 | 2026-11-06 15:27 | 43 min | 转换指令舍入编码三分（ADR-0050）：15 六档 / 3 SBZ / 4 计数 |
| GEM5-022t | 已验证 | 2026-11-06 15:55 | 2026-11-06 11:39 | 4 h 16 min | gem5 SE heap/VMA：brk+mmap+munmap+mremap；blocked 270→217 |
| GEM5-021t | 已验证 | 2026-11-06 13:28 | 2026-11-06 10:15 | 3 h 13 min | gem5 SE tset 基线调查：qemu 587/gem5 310/blocked 270/9 f2i |
| INFRA-127t | 已验证 | 2026-11-06 10:55 | 2026-11-06 10:15 | 40 min | 夜跑独立化：night-run（无别名）+ night.lock 独立锁 + meta 机器信息 |
| INFRA-126t | 已验证 | 2026-11-06 10:11 | 2026-11-06 09:47 | 24 min | 夜跑退出里程碑收口门控：check-milestone 去 night-report 依赖 |
| TESTCASES-101t | 已验证 | 2026-11-06 09:55 | 2026-11-06 09:34 | 21 min | malloc-brk-fail 改 cur=0/max=inf；宿主与目标两侧 PASS |
| QEMU-084t | 已验证 | 2026-11-06 09:02 | 2026-11-06 07:40 | 1 h 22 min | QEMU user-mode guest rlimit 记账：AS/DATA/STACK；39 条断言入库；ISS-343 关闭 |
| INTEG-057t | 已验证 | 2026-11-06 07:30 | 2026-11-06 07:07 | 23 min | 其余生成器 notes/折行对齐；check-generator-sync 6/6 绿 |
| INTEG-056t | 已验证 | 2026-11-06 03:40 | 2026-11-06 03:19 | 21 min | ctrl-jump/call/ret 生成器 notes 对齐，3 册 byte-identical |
| INTEG-055t | 已验证 | 2026-11-06 03:10 | 2026-11-05 23:50 | 3 h 20 min | 退出码三段式实现迁移 + 页表异常改投当前 monitor；parity 249/0 |
| INFRA-125t | 已验证 | 2026-11-05 23:45 | 2026-11-05 21:36 | 2 h 9 min | embench/libc-test 迁入 tests/tset；manifest/门控同步 |
| INFRA-124t | 已验证 | 2026-11-05 23:31 | 2026-11-05 21:32 | 1 h 59 min | ADR-0013/check_spec_refs/GEM5-017t/Node embench 小残留清理 |
| INTEG-054t | 已验证 | 2026-11-05 23:08 | 2026-11-05 21:28 | 1 h 40 min | 5 个屏蔽寄存器实现清理：QEMU/gem5/tests；parity 249/0 |
| INFRA-123t | 已验证 | 2026-11-05 21:15 | 2026-11-05 20:37 | 38 min | DDLN TT 退役：81→0、DD 81；lecnotes agent 删除 |
| SPEC-191t | 已验证 | 2026-11-05 21:08 | 2026-11-05 20:34 | 34 min | ADR-0004/0009/0041 + DDLN/Machine-00 旧码清理；D3/D5 三段式 |
| SPEC-193t | 已验证 | 2026-11-05 20:23 | 2026-11-05 20:06 | 17 min | spec/README 外部指针修复：5 处悬空清零；L1 绿 |
| SPEC-192t | 已验证 | 2026-11-05 20:22 | 2026-11-05 20:06 | 16 min | 退出码表迁 §7.1；同步 contract-see/ADR-0020/ADR-0004 指针 |
| SPEC-185t | 已验证 | 2026-11-05 19:40 | 2026-11-05 19:08 | 32 min | spec 非 spec 引用清理：223→0，保留 spec 互引；README 治理节恢复 |
| TESTCASES-098t | 已验证 | 2026-11-05 19:08 | 2026-11-05 17:20 | 1 h 48 min | M11 矩阵重生成：node/arch 249 AGREE、0 fail；14 条红转绿 |
| GEM5-020t | 已验证 | 2026-11-05 18:20 | 2026-11-05 16:18 | 2 h 2 min | gem5 CFXREG 目标对齐当前 monitor；node/arch 249 AGREE、14 红转绿 |
| SPEC-187t | 已验证 | 2026-11-05 15:29 | 2026-11-05 15:02 | 27 min | 退出码迁移 SPEC：Machine-v5 三段表、ADR 指针化、ISS-341 |
| SPEC-190t | 已验证 | 2026-11-05 14:55 | 2026-11-05 13:48 | 1 h 7 min | DADAO-23 §3 与 DDLN 旧 mask 引用清理；TT 已同步主树 |
| TESTCASES-100t | 已验证 | 2026-11-05 14:54 | 2026-11-05 13:05 | 1 h 49 min | libc-test malloc-brk-fail 64K 页修正；夜跑 4/4 绿、night-report 绿 |
| QEMU-083t | 已验证 | 2026-11-05 14:52 | 2026-11-05 13:40 | 1 h 12 min | CFXREG 目标改当前 monitor；10 处 helper、复现 exit=0x53 |
| SPEC-189t | 已验证 | 2026-11-05 13:45 | 2026-11-05 12:40 | 1 h 5 min | DADAO-12/22/Machine-v5/contract-see 页表异常原因表同步为当前 monitor 的 CFXMEM/CFXPERM |
| SPEC-188t | 已验证 | 2026-11-05 12:25 | 2026-11-05 12:18 | 7 min | 删除 5 个无效屏蔽寄存器定义（rc9/rc11/cg5 rc1/cg5 rc63/inner），reserved 不重排 |
| SPEC-186t | 已验证 | 2026-11-05 12:15 | 2026-11-05 01:48 | 10 h 27 min | DADAO-12 §5.2 重写：A/A1 monitor 入口、7 步、异步 pending、删除 cause mask |
| TESTCASES-099t | 已验证 | 2026-11-05 12:02 | 2026-11-05 11:38 | 24 min | libc-test dynamic malloc-brk-fail 诊断：musl 启动堆，非 QEMU 直接缺陷 |
| TESTCASES-097t | 已验证 | 2026-11-05 10:31 | 2026-11-05 08:46 | 1 h 45 min | smon/hmon 页表同步 D10：4 超页、HSJU=0xC、低地址 VA |
| INFRA-122t | 已验证 | 2026-11-05 10:30 | 2026-11-05 08:37 | 1 h 53 min | build_gem5.py ccache 单 argv 缺陷：包装脚本接入，原生 build-gem5 rc=0 |
| SPEC-184t | 已验证 | 2026-11-05 08:04 | 2026-11-04 15:26 | 16 h 38 min | spec §6 Node D10 收口（ISS-340）：VA/PA 0–2 GiB 4 超页、smon 建表、合约投影、锁 sha |
| INTEG-053t | 已验证 | 2026-11-05 07:44 | 2026-11-05 07:04 | 40 min | cfxha 重编号 pmem32/llc33/time34；作用域 per-task 16–31、per-system 32–63；保留集 6–14/16–31/35–61 |
| INFRA-121t | 已验证 | 2026-11-05 01:26 | 2026-11-05 01:15 | 11 min | 运行期日志命名清理：check-run-artifacts 7 条既有红 |
| GEM5-019t | 已验证 | 2026-11-05 01:00 | 2026-11-04 23:38 | 1 h 22 min | SYS_ELAPSED 与 SYS_TICKFREQ 统一 1e9 ticks/s；64 位无溢出换算、046t/parity 零退化 |
| INFRA-120t | 已验证 | 2026-11-04 23:00 | 2026-11-04 22:28 | 32 min | 任务书运行期路径清零：清 42 册具体运行期路径、AGENTS 固化规则 |
| INFRA-119t | 已验证 | 2026-11-04 22:18 | 2026-11-04 17:34 | 4 h 44 min | LLVM/QEMU 构建入口接 ccache：CMake launcher + configure CC/CXX，全局默认缓存 |
| TESTCASES-096t | 已验证 | 2026-11-04 20:15 | 2026-11-04 19:22 | 53 min | parity 清理 7 条 GEM5-018t 已修复的 KNOWN_GEM5_BLOCKED；node/arch rejudge 全绿、stale 0 |
| TESTCASES-090t | 已验证 | 2026-11-04 16:56 | 2026-11-02 07:39 | 2 天 9 h 17 min | scaleB/sc 测试；LLVM lit/isa matrix 已同步；QEMU/gem5 tiny+node 52/52 AGREE_PASS，F2 复跑通过 |
| GEM5-018t | 已验证 | 2026-11-04 16:49 | 2026-11-04 13:35 | 3 h 14 min | FS semihosting 修复：WRITEC/WRITE0 rd8=0xdeadbeef、SYS_TICKFREQ=1e9；046t 32/32、node/arch 7 条转 AGREE_PASS |
| GEM5-017t | 已验证 | 2026-11-04 13:05 | 2026-11-04 05:35 | 7 h 30 min | FS parity：2658 行、AGREE 2301、DIFF/GEM5_ONLY/QEMU_ONLY 0；7 条 semihosting 待 018 |
| GEM5-016t | 已验证 | 2026-11-04 05:35 | 2026-11-04 00:05 | 5 h 30 min | FS Machine-v5-Node：4 MiB ROM/2 GiB RAM、hmon/PTW/hypv、inst 968/963、embench 38/38 |
| GEM5-015t | 已验证 | 2026-11-04 00:05 | 2026-11-03 19:24 | 4 h 41 min | FS Machine-v5-Tiny：64 KiB ROM/8 MiB SRAM、inst 1003/1003、embench 38/38、semihosting；picolibc math_test 既有 B7 blocked |
| TESTCASES-095t | 已验证 | 2026-11-03 19:00 | 2026-11-03 18:00 | 1 h | lit mcmodel/12 透传 + codegen 19 + ir-lli 20 收口；QEMU 无缺陷 |
| QEMU-082t | 已验证 | 2026-11-03 18:30 | 2026-11-03 15:33 | 2 h 57 min | cfx_power 描述符按 profile：Node 4 MiB、Tiny 不可达、legacy 退役 |
| TESTCASES-094t | 已验证 | 2026-11-03 15:10 | 2026-11-03 14:01 | 1 h 9 min | L3 异步/boot-chain：050/051/046/046t 全绿、async 6/6；space_power 描述符另立 QEMU |
| TESTCASES-093t | 已验证 | 2026-11-03 14:30 | 2026-11-03 12:20 | 2 h 10 min | L3 探针 F4/prelude + 9 册 167 例；残余 049/050/051/046 拆 094 |
| TESTCASES-092t | 已验证 | 2026-11-03 11:20 | 2026-11-03 10:41 | 39 min | Tiny/Node 执行资产 P0–P5：inst 968+44、arch 10/10、token/profile/hmon；P6 13 探针拆 093 |
| QEMU-080t | 已验证 | 2026-11-03 08:55 | 2026-11-03 04:19 | 4 h 36 min | Machine-v5-Node 系统机：4 MiB BootROM + 2 GiB RAM、hmon/PTW/hypv、identity 4×512 MiB 超页 |
| GEM5-014t | 已验证 | 2026-11-03 06:55 | 2026-11-02 21:49 | 9 h 6 min | G1 SE 平台骨架：SEWorkload/Process/MMU、AtomicSimpleCPU、静态 ELF/栈/MemRAS、最小 libc syscall 面 |
| QEMU-079t | 已验证 | 2026-11-03 05:00 | 2026-11-03 04:19 | 41 min | Machine-v5-Tiny 系统机：64 KiB BootROM + 8 MiB SRAM、无 cfx/PTW/user、raw/ELF 与 semihosting |
| QEMU-081t | 已验证 | 2026-11-03 04:20 | 2026-11-02 23:30 | 4 h 50 min | QEMU user 页大小 12→16（64 KiB）：缺陷修正 + 4 KiB 假设审计 + 用户态/系统态回归 |
| SPEC-183t | 已验证 | 2026-11-03 00:04 | 2026-11-02 23:14 | 50 min | Machine-v5 Tiny/Node 规范收口：两 profile 几何 + DADAO-12 BootROM ≥64 KiB + ADR-0004/0039/0040/0043 修订 + 只读锁 |
| TESTCASES-091t | 已验证 | 2026-11-03 00:01 | 2026-11-02 21:41 | 2 h 20 min | Machine-v5 Tiny/Node 测试资产迁移、minimal_crt0 BSS、dadao-tiny/node、picolibc A、m5 CFXPERM；静态门控全绿，真实执行留 QEMU |
| GEM5-013t | 已验证 | 2026-11-02 21:03 | 2026-11-02 19:38 | 1 h 25 min | B7 后全 ISA 收敛门控：264 条统一 dispatcher 可达 + NotBx 边界矩阵 + 矩阵旧注刷新 |
| GEM5-012t | 已验证 | 2026-11-02 19:15 | 2026-11-02 17:36 | 1 h 39 min | B7 FP 执行核心 55 条：12 族 IEEE754（fma/rem/sclb/f2i/compare/minmax/roundint）+ 独立 oracle |
| GEM5-011t | 已验证 | 2026-11-02 16:55 | 2026-11-02 16:12 | 43 min | B6 系统/原子/屏障 30 条：swym/trap/escape/cfx2rd/cfx2rc/fence/lr/sc + 单槽保留标记与 CFXREG/CFXESC |
| SPEC-182t | 已验证 | 2026-11-02 15:58 | 2026-11-02 15:40 | 18 min | F1 收口：12 条 lr.* 的 hb(rdHB)≠rd0 ⇒ ILLI 写入契约/生成器；编码不变 |
| GEM5-010t | 已验证 | 2026-11-02 15:11 | 2026-11-02 14:20 | 51 min | B5 块搬移/条件赋值/控制流与 RAS：28 条（rd/ra/rb/rf 块复制、cs.*、br/jump/call/ret、RegRAS+MemRAS） |
| GEM5-009t | 已验证 | 2026-11-02 14:00 | 2026-11-02 13:32 | 28 min | B4 窄位宽执行：32/16/8 位算术/比较/移位 + rev.t/w/b 共 63 条 |
| GEM5-008t | 已验证 | 2026-11-02 13:13 | 2026-11-02 12:41 | 32 min | B3 64 位运算执行：42 条（128 位加减乘/clmul、逻辑移位、ext/rev、位扫描、除余定值、RB 运算） |
| GEM5-007t | 已验证 | 2026-11-02 12:26 | 2026-11-02 12:02 | 24 min | B2 16 位立即数执行：8 条 rwii（or.w/andn.w/set.zw/set.ow/set.w），含 wyde 选择与 rf0 FCSR 掩码 |
| GEM5-006t | 已验证 | 2026-11-02 11:52 | 2026-11-02 11:18 | 34 min | B1 取数存数执行核心：38 条 load/store + ldm/stm 语义与定向断言 |
| QEMU-078t | 已验证 | 2026-11-02 10:56 | 2026-11-02 08:05 | 2 h 51 min | scaleB C1 第三源 rdHD + sc rdHB=rd0 静态 ILLI；QEMU trans/helper |
| LLVM-142t | 已验证 | 2026-11-02 10:55 | 2026-11-02 07:08 | 3 h 47 min | scaleB C1（第三源 rf→rd）+ sc rd0 汇编期 ILLI；LLVM TD/MC/CodeGen |
| GEM5-005t | 已验证 | 2026-11-02 10:54 | 2026-11-02 08:40 | 2 h 14 min | scaleB C1 第三源 rf→rd + sc rd0 的 gem5 decode/断言更新 |
| SPEC-181t | 已验证 | 2026-11-02 10:53 | 2026-11-02 00:08 | 10 h 45 min | gem5 语义契约收口：ADR-0044 Accepted、FP remainder/scaleB/f2i、call IP+4、sc rd0、保留粒度 |
| GEM5-004t | 已验证 | 2026-11-01 23:40 | 2026-11-01 23:40 | 0 min | B0 解码核心 + 264 条解码断言（388 反例）；gem5 骨架可构建，B1–B7 留边界 |
| GEM5-002t | 已验证 | 2026-11-01 22:28 | 2026-11-01 22:27 | 1 min | M11 指令语义重导矩阵：逐条对照当前 spec 与 0628/PR，禁止同助记符默认复用 |
| GEM5-003t | 已验证 | 2026-11-01 22:02 | 2026-11-01 22:02 | 0 min | gem5 锁定 v25.1.0.1 / c8222cc6；组件暂 disabled，G1 建骨架后启用 |
| GEM5-001k | 已验证 | 2026-11-01 21:42 | 2026-11-01 21:42 | 0 min | M11 启动：gem5 FS/SE 差距矩阵、测试复用与任务拆分 |
| INFRA-113t | 已验证 | 2026-11-01 15:31 | 2026-11-01 15:12 | 19 min | M10 后清理：退役失效 M1 门控判据（check_issues/Process-04）+ 清 ADR-0030/M9 过时 known-fail 基准 |
| INFRA-118t | 已验证 | 2026-11-01 15:04 | 2026-11-01 15:04 | 0 min | M9/M10 根级 INTEG m 册迁入 integ，归档根仅三件套 + 模块任务书 |
| INFRA-117t | 已验证 | 2026-11-01 14:33 | 2026-11-01 14:13 | 20 min | M1–M10 归档归一：M9/M10 流水冻结、M6/M2 状态、M7 notes 并入回顾 |
| INFRA-116t | 已验证 | 2026-11-01 14:06 | 2026-11-01 13:51 | 15 min | Process-04 归档规则修订（m 可选/流水落 README/三文件）+ check-archive 门控 |
| INFRA-115t | 已验证 | 2026-11-01 13:02 | 2026-11-01 12:37 | 25 min | tests/inst 计数 152→156、生成器 `--check` 措辞列名化、anti_forgery 迁 tests/inst；新 check-generator-sync 挂 L2 |
| QEMU-077t | 已验证 | 2026-11-01 11:45 | 2026-11-01 11:31 | 14 min | helper.c/cpu.h 注释 reserved cfx 7-14→6-14 与宏一致；补丁重导出，行为不变不重建 |

## 3 终局证据

| 套件 | 结果 |
|---|---|
| L1 `make check` | rc=2：唯一红 = `check-patch-tree`（chipyard 在途任务，主工作树同红；非本归档引入）；排除该项后 L1 rc=0（2026-11-09 现跑） |
| L2 `make check-modules` | rc=0（2026-11-09 归档后现跑） |
| L3 `make check-full` | 8/8 成员 rc=0（`make` 首跑戳 `20261109T081545Z`）；同一成员清单在持久日志目录重跑 8/8 rc=0（戳 `20261109T082411Z`，供 `check-l3-report` 消费，rc=0） |
| 回归运行（原夜跑） | M11 期最后一次完整报告 2026-11-05-13：4/4 成员 rc=0；2026-11-06-09 启动后无产物（未完成）；`TESTCASES-105t` 新增 gem5 SE/FS 成员后未跑完整集。按用户 2026-11-08 裁定：回归运行不作为 M11 收口条件 |
| 收尾门控 | `check-tasks`（`--strict` 漏收尾仅本任务待验收项）/ `check-milestones-fresh` / `check-archive` rc=0（归档后现跑；实时值见核验报告） |
| 已知 BLOCKED | picolibc `math_test` B7 浮点（`GEM5-015t` 记录）——根因已由 `GEM5-032t` 定位为**可注销**，注销待 `GEM5-033t`（未派）；不计入通过数 |
| open issue | 6（`ISS-345`/`ISS-355`–`ISS-359`），留在活台账，不计入通过数 |

## 4 MEMORY 摘录（M11 时期）

> **0 行**——`MEMORY.md` 为指针页，无纯 M11 状态行；归档导航见 `.tao/knowledge/MEMORY.md`「入口指针」表。

## 5 指针

- 里程碑定义/达成：`.tao/knowledge/milestones.md`（活台账，只留当前/维护任务行）
- 里程碑回顾：本目录 `m11-retrospective.md`
- 关闭 issue 快照：本目录 `issues-closed.md`（14 条）
- 遗留台账：`.tao/knowledge/issues.yaml`（6 open）、`.tao/knowledge/lessons.md`
- 跨文件引用说明：本归档**未更新**历史引用；凡引用 `.tao/tasks/**` 中 M11 任务书路径者，其内容现位于本目录（历史指针）。
