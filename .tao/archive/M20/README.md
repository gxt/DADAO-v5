# M20 归档（Archive）

> **归档日期**：2026-12-11 ｜ **范围**：M20 里程碑（**2026-12-11 达成**）的全部任务书与相关记录
> **达成日口径**：该里程碑最后一个任务完成日 = 2026-12-11（`m20-gem5-030`）
> **归档判据**：任务书字段 `**项目里程碑**：M20` 且状态 ∈ {`已验证`,`里程碑`}（**271** 册）
> **说明**：本目录是**历史归档**，不再活跃；权威摘要见 `m20-retrospective.md`，后续路线见 `.tao/knowledge/milestones-m21.md`。

## 1 任务清单（271 个，按模块）

| 模块 | 数量 |
|---|---|
| infra | 66 |
| testcases | 74 |
| gem5 | 30 |
| chipyard | 18 |
| linux | 22 |
| spec | 17 |
| integ | 16 |
| llvm | 12 |
| qemu | 11 |
| idl | 5 |

## 2 任务流水（冻结）

| 编号 | 状态 | 完成时间 | 开始时间 | 实际运行时间 | 一句改动 |
| --- | --- | --- | --- | --- | --- |
| m20-gem5-030 | 已验证 | 2026-12-11 01:42 | 2026-12-11 00:45 | 57 min | SE 补 `setreuid/setregid/getres*/setfs*` + `getgroups` 整缓冲锁（busybox 与三方差分保持） |
| m20-gem5-029 | 已验证 | 2026-12-10 19:18 | 2026-12-10 18:14 | 1 h 4 min | SE 补 `setuid/setgid/setres*/setgroups`（qemu oracle；busybox sh/echo 与 qemu 逐字节一致） |
| m20-chipyard-021 | 已验证 | 2026-12-10 11:40 | 2026-12-10 09:53 | 1 h 47 min | hmon 共享客户端补 `DADAO_SEMIHOST_OUTPUT_BLOCK`（0x16/0x30 按 ABI 传 rb16 地址）+ 三份 BootROM hex 重出 |
| m20-llvm-012 | 已验证 | 2026-12-10 11:33 | 2026-12-10 09:31 | 2 h 2 min | 注册 5 条 f128 libcall（ceill/nearbyintl/fminl/fmaxl/modfl）+ lit/E2E；Tiny RAM 上限的 3 例结构性 EXCLUDED |
| m20-gem5-028 | 已验证 | 2026-12-10 04:15 | 2026-12-10 03:34 | 41 min | 线程切换清空 `curMacroStaticInst`（修 m21-gem5-001 引入的 SE fork 宏操作跨线程；popen/spawn/fcntl 回绿） |
| m20-testcases-077 | 已验证 | 2026-12-09 21:22 | 2026-12-09 21:02 | 20 min | 同源寄存器检测接 L1：`--check-reg` 只卡 reg 缺口（现状 reg 0 / imm 2 / note 4） |
| m20-testcases-074 | 已验证 | 2026-12-09 21:00 | 2026-12-09 20:13 | 47 min | 02/04 10 个同源寄存器用例（cs 系 8 + clmul/rol） |
| m20-testcases-076 | 已验证 | 2026-12-09 20:44 | 2026-12-09 20:14 | 30 min | 10-byte 4 个同源寄存器用例（div/rem sb/ub） |
| m20-testcases-075 | 已验证 | 2026-12-09 20:42 | 2026-12-09 20:14 | 28 min | 07 浮点 10 个同源寄存器用例（fofma/ftfma/max/min/rem/sub） |
| m20-testcases-073 | 已验证 | 2026-12-09 20:14 | 2026-12-09 19:22 | 52 min | inst 同源寄存器覆盖检测器（113 组 / 24 reg 缺口 / 2 imm / 4 note） |
| m20-testcases-072 | 已验证 | 2026-12-09 17:55 | 2026-12-09 16:48 | 1 h 7 min | 七轮 FAIL/BLOCKED triage：test-stat/死 claim/should_fail 修复，11 条声明 + gem5 libc 4 known-fail |
| m20-testcases-071 | 已验证 | 2026-12-08 22:50 | 2026-12-08 20:29 | 2 h 21 min | ClamAV 参考分通道修正（`cli_warnmsg/cli_errmsg` 派生；仅 ClamAV 两份变化，两引擎 PASS） |
| m20-gem5-027 | 已验证 | 2026-12-08 20:43 | 2026-12-08 20:30 | 13 min | 重导出 `cfx_alloc.inc`（仅来源注释），`check-gem5-decode` 恢复 rc=0 |
| m20-gem5-026 | 已验证 | 2026-12-08 20:30 | 2026-12-08 18:55 | 1 h 35 min | SE 补 `fsync/fdatasync/sync/syncfs`（81/82/83/267，三侧探针一致；ClamAV 转 exit=0） |
| m20-testcases-070 | 已验证 | 2026-12-08 19:36 | 2026-12-08 19:20 | 16 min | add.si 等 9 个单目的文件头注释订正 + add/sub/mul 双目的单源 rd0 各 2 条（12 条） |
| m20-gem5-025 | 已验证 | 2026-12-08 18:55 | 2026-12-08 11:39 | 7 h 16 min | SE timing 数据读改 `translateAtomic`（惰性 fixup）+ 删 panic；13 例 0 panic（obsequi 6 h 超时） |
| m20-testcases-069 | 已验证 | 2026-12-08 14:15 | 2026-12-08 11:58 | 2 h 17 min | gem5 SE guest root 提供 DADAO `/bin`（最小静态 sh/echo），修 5 例 environment 失败 |
| m20-infra-067 | 已验证 | 2026-12-08 12:46 | 2026-12-08 12:34 | 12 min | `check-run-artifacts` A1 接受 `required=True` 或 `required=False`+AST 守卫（修 049 引入的 L1 红） |
| m20-infra-066 | 已验证 | 2026-12-08 12:36 | 2026-12-08 11:57 | 39 min | longrace 按引擎逐 case 剔除（gem5 17 条，excluded.tsv；items 3655→3638） |
| m20-testcases-068 | 已验证 | 2026-12-08 11:50 | 2026-12-08 05:15 | 6 h 35 min | 6 h 复测：84 条，54 完成、17 仍超 6 h、13 例 timing panic（`inst.cc:494`，另立 025） |
| m20-testcases-067 | 已验证 | 2026-12-08 05:15 | 2026-12-07 20:30 | 8 h 45 min | gem5 实测墙钟：422 条，4h 内 393、超时 29、≥4h 23 例、3–4h 16 条、timing SIGABRT 12 例 |
| m20-gem5-022 | 已验证 | 2026-12-07 23:40 | 2026-12-07 20:54 | 2 h 46 min | gem5 SE stat 144 B/64-bit nlink + doDup3 原地替换（7 例 + pcompress2 随修） |
| m20-infra-065 | 已验证 | 2026-12-07 22:40 | 2026-12-07 21:42 | 58 min | worker 启动 ControlMaster 复用 + 每节点分批 6 + 拒绝分类计数（116 注册 6.1 s、0 拒绝） |
| m20-gem5-024 | 已验证 | 2026-12-07 22:27 | 2026-12-07 21:00 | 1 h 27 min | gem5 FS semihosting 改走 CPU data port（caches 下读到脏行）；pcompress2 归 022 的 stat 修复 |
| m20-spec-018 | 已验证 | 2026-12-07 22:12 | 2026-12-07 22:09 | 3 min | `contract-semihosting` 与 `Kaiwu` spec 正文由「两形态」改为「Tiny 单形态 + Vast/模拟器直答」（版本号不动，用户裁定） |
| m20-infra-061 | 已验证 | 2026-12-07 21:47 | 2026-12-07 20:53 | 54 min | Linux lane 单写者：同节点 lane 排他、被挡项留队按序等待（104/3655 项，跨节点并行） |
| m20-gem5-023 | 已验证 | 2026-12-07 21:45 | 2026-12-07 20:53 | 52 min | gem5 timing fork 修复（fetchEvent 仅 Idle 排程，断言保留）+ timing num-threads 默认 64 |
| m20-infra-064 | 已验证 | 2026-12-07 21:37 | 2026-12-07 21:18 | 19 min | `inst`/`arch`/`idl` 逐 case 命令补平台超时（10800/21600/32400） |
| m20-infra-062 | 已验证 | 2026-12-07 21:20 | 2026-12-07 20:56 | 24 min | 夹具：arch gem5 单例预算 10→60 s；cond-smasher per-case `--num-threads 64` |
| m20-infra-063 | 已验证 | 2026-12-07 21:15 | 2026-12-07 20:56 | 19 min | 平台 case 超时再放大：qemu 3h / gem5 6h / RTL 9h（picolibc scale 180/540） |
| m20-infra-057 | 已验证 | 2026-12-07 20:48 | 2026-12-07 19:40 | 1 h 8 min | Linux 套件引导镜像统到 `.dadao/tests/linux-suite`（external 不再强制 K6 路径；节点腿 reuse kernel） |
| m20-infra-060 | 已验证 | 2026-12-07 20:47 | 2026-12-07 20:16 | 31 min | 报告一致性：qemu-user libc 墙钟回传 + embench canonical id（`embench/<bench>-<opt>`）+ 跨引擎 id 集合断言 |
| m20-infra-058 | 已验证 | 2026-12-07 20:45 | 2026-12-07 19:44 | 1 h 1 min | chipyard 引擎路径绝对化（修 +loadmem 相对路径打不开 → 140 例 blocked） |
| m20-infra-059 | 已验证 | 2026-12-07 20:45 | 2026-12-07 20:09 | 36 min | 平台 case 超时扩为 qemu 2h / gem5 4h / RTL 8h（picolibc scale 120/480） |
| m20-testcases-065 | 已验证 | 2026-12-07 20:30 | 2026-12-07 19:32 | 58 min | gem5 失败 triage：34 例 = D19/E6/G9、归并 9 根因（stat 布局、timing fork、dup3、pmem caches、pcompress2 等） |
| m20-testcases-066 | 已验证 | 2026-12-07 20:12 | 2026-12-07 19:54 | 18 min | wyde 家族补「wp0 + 0x0001」语义例 3 条（set.ow / set.w / andn.w） |
| m20-testcases-064 | 已验证 | 2026-12-07 17:18 | 2026-12-07 15:13 | 2 h 5 min | 关 ISS-m20-702/703：0x15 已实现并 7 例 IDL PASSED、200 KiB 六处口径核齐（M20 open 归零） |
| m20-infra-055 | 已验证 | 2026-12-07 16:13 | 2026-12-07 15:10 | 1 h 3 min | 节点语料源树就绪门控（前置 nodes-source-state 逐节点×语料；同步默认 replay 语料） |
| m20-infra-050 | 已验证 | 2026-12-07 15:35 | 2026-12-07 12:19 | 3 h 16 min | 套件构建缓存（内容指纹键、flock + 原子 rename，20 并发 1 建 19 命中） |
| m20-infra-056 | 已验证 | 2026-12-07 13:50 | 2026-12-07 12:59 | 51 min | writer_guard 工具链摘要缓存（单 item 21.6 s→0.0003 s、20 并发 CPU 4× 降，批次真大头） |
| m20-infra-054 | 已验证 | 2026-12-07 09:35 | 2026-12-07 08:29 | 1 h 6 min | 长跑运行时正确性：超时杀整棵进程树（孤儿模拟器）、arch 逐 case mode、--jobs 1、LTP 缺源树 NA |
| m20-testcases-063 | 已验证 | 2026-12-07 09:25 | 2026-12-07 08:27 | 58 min | embench「慢 31×」根因=节点 embench-iot 输入陈旧（cfx_umon 应为 cfx_hmon）；重放后 ELF 一致、1.31× |
| m20-infra-053 | 已验证 | 2026-12-07 03:55 | 2026-12-07 02:56 | 59 min | 逐 case 命令按平台补驱动单例超时（--timeout 1800/3600/7200、picolibc scale 30/120、gem5 专属预算） |
| m20-infra-052 | 已验证 | 2026-12-07 02:52 | 2026-12-07 00:30 | 2 h 22 min | 逐 case 派单三处缺陷：inst 载体根、逐 item work-dir（picolibc 加 meson 锁）、verdict 归一（pass/blocked 不再误红） |
| m20-infra-051 | 已验证 | 2026-12-06 22:48 | 2026-12-06 22:47 | 1 min | `ansibench:hint` 移出 longrace（qemu 实测 30 min 未完成，超 case 超时，不设例外） |
| m20-infra-049 | 已验证 | 2026-12-06 22:40 | 2026-12-06 20:53 | 1 h 47 min | longrace 逐 case 分发（3656 items，无整成员项）+ 前置 8 lanes 并行（456→224 s）+ 测试产物落 .dadao/tests |
| m20-infra-048 | 已验证 | 2026-12-06 20:20 | 2026-12-06 20:20 | 0 min | sync_node_repo 在脏节点静默失败（pipefail+SIGPIPE），补容错；7 节点同步 PASS |
| m20-infra-046 | 已验证 | 2026-12-06 19:49 | 2026-12-06 15:56 | 3 h 53 min | longrace worker 池调度：116 worker 中心队列 + 心跳 5×180 s 失联自退 + 平台超时 + 前置 11 组 smoke + timing cycle-table |
| m20-infra-047 | 已验证 | 2026-12-06 16:08 | 2026-12-06 16:08 | 0 min | nodetop 红状态不恢复（按格配色 + CJK 宽感知 + 满帧重绘 + 失联不判红） |
| m20-infra-044 | 已验证 | 2026-12-06 11:35 | 2026-12-06 07:47 | 3 h 48 min | longrace 首轮修复（每节点 slots 并发 + 节点同步 + per-case 全覆盖） |
| m20-chipyard-020 | 已验证 | 2026-12-06 11:32 | 2026-12-06 10:13 | 1 h 19 min | 签名 dump 批量化（SIG_DUMP 块写，四例 ≤1.3×） |
| m20-infra-045 | 已验证 | 2026-12-06 09:37 | 2026-12-06 09:09 | 28 min | sysroot 改名：musl→dadao-linux-musl、picolibc→dadao-unknown-elf（修覆盖） |
| m20-infra-043 | 已验证 | 2026-12-06 03:24 | 2026-12-06 01:42 | 1 h 42 min | longrace 节点调度（case 级队列 ≤15 min 组 + Vivado 感知 slot） |
| m20-infra-042 | 已验证 | 2026-12-06 01:32 | 2026-12-05 17:30 | 8 h 2 min | longrace/marathon 重建（.longrace 私有树 + 全平台矩阵 + 单例筛选 + timeout×3） |
| m20-gem5-021 | 已验证 | 2026-12-05 19:47 | 2026-12-05 17:27 | 2 h 20 min | gem5 FS 启动 Linux（K0 BootROM，零组件改动）+ 3 LTP 双引擎一致 |
| m20-qemu-011 | 已验证 | 2026-12-05 18:52 | 2026-12-05 14:48 | 4 h 4 min | QEMU 建模 swym（虚拟时钟 N+1 ns）+ 轮询 swym 4095/65536 |
| m20-infra-041 | 已验证 | 2026-12-05 16:18 | 2026-12-05 16:16 | 2 min | DDLN `X005 §9`：收尾成本被低估的三类来源 + 四条规矩（收尾单列、先跑门控、issue 二选一、标定时长） |
| m20-qemu-010 | 已验证 | 2026-12-05 15:56 | 2026-12-05 14:23 | 1 h 33 min | 修 semihosting 阻塞读 GSList 泄漏（has_work/cpu_exec_halt 对齐），RSS 平稳 |
| m20-infra-040 | 已验证 | 2026-12-05 15:05 | 2026-12-05 15:01 | 4 min | Process-07 §5e：gem5 必须 `--outdir`，禁在仓库根跑（根上出现 `m5out/` 由 `check-root-entries` 判红） |
| m20-testcases-062 | 已验证 | 2026-12-05 14:47 | 2026-12-05 11:21 | 3 h 26 min | 轮询上界三平台实测（数据并入 qemu-011；代码方案被 swym 取代，不提交） |
| m20-infra-039 | 已验证 | 2026-12-05 14:10 | 2026-12-05 13:33 | 37 min | qemu 内存护栏：VmRSS 超限（默认 16 GiB）留 smaps + kill |
| m20-linux-023 | 已验证 | 2026-12-05 12:53 | 2026-12-05 12:45 | 8 min | /init 自动展开 applet；arch 选 GENERIC_CPU_DEVICES（修 sysfs topology WARN） |
| m20-testcases-061 | 已验证 | 2026-12-05 11:18 | 2026-12-05 09:14 | 2 h 4 min | picolibc 7 例 FP 根因=镜像超窗（非 FP 差异）；登记 ISS-m20-702/703 |
| m20-gem5-020 | 已验证 | 2026-12-05 11:17 | 2026-12-05 09:10 | 2 h 7 min | 修 ISS-m20-701：异步进入重试窗口统一 4096（cfx15/cfx15_xcut），hart-003 回 gem5 |
| m20-infra-038 | 已验证 | 2026-12-05 08:19 | 2026-12-05 07:46 | 33 min | L1 `check-root-entries`：仓库根条目白名单，名字含 `:` 一律红 |
| m20-linux-018 | 已验证 | 2026-12-05 01:47 | 2026-12-04 18:03 | 7 h 44 min | LTP 阶段 1（218 候选 / 154 例两轮 / 80 条稳定 PASS 入 suite 94） |
| m20-linux-021 | 已验证 | 2026-12-04 23:59 | 2026-12-04 21:27 | 2 h 32 min | LTP 镜像环境补全（loop/config/argv/OOM 分类） |
| m20-testcases-060 | 已验证 | 2026-12-04 23:45 | 2026-12-04 21:40 | 2 h 5 min | smoke gem5/RTL 换入异步中断例（hart-004，保留 PTW；cache 留 QEMU） |
| m20-integ-016 | 已验证 | 2026-12-04 23:18 | 2026-12-04 20:25 | 2 h 53 min | 外部 initramfs：QEMU `-initrd` + gem5 initrd + 内核注册（换 cpio 不重链） |
| m20-linux-019 | 已验证 | 2026-12-04 21:03 | 2026-12-04 19:26 | 1 h 37 min | LTP 阶段 2（syscalls 1173 实跑 / 692 PASS / 481 行分诊） |
| m20-spec-017 | 已验证 | 2026-12-04 20:55 | 2026-12-04 20:35 | 20 min | initramfs 规格：PA 0x400_0000、上限 64 MiB、保留语义（不升号） |
| m20-linux-020 | 已验证 | 2026-12-04 20:51 | 2026-12-04 19:14 | 1 h 37 min | LTP 阶段 3（60 子集盘点 + 128 例） |
| m20-testcases-056 | 已验证 | 2026-12-04 20:09 | 2026-12-04 16:52 | 3 h 17 min | smoke 代表集按三平台重选（QEMU 11/gem5 2/RTL 2） |
| m20-chipyard-019 | 已验证 | 2026-12-04 19:47 | 2026-12-04 18:02 | 1 h 45 min | canonical hex 回灌 + 共享 sim 重建（关 699） |
| m20-testcases-059 | 已验证 | 2026-12-04 19:43 | 2026-12-04 19:11 | 32 min | rwii 注释审计 + or.w wp1 掩码 + set.zw 对称补齐 |
| m20-linux-017 | 已验证 | 2026-12-04 19:08 | 2026-12-04 17:26 | 1 h 42 min | 内核启动信息清理 + 一键 busybox shell（make linux-shell） |
| m20-testcases-058 | 已验证 | 2026-12-04 18:13 | 2026-12-04 17:55 | 18 min | inst 头注释最小字段集（275 文件，-70%） |
| m20-testcases-057 | 已验证 | 2026-12-04 17:56 | 2026-12-04 16:54 | 1 h 2 min | platforms 迁 profiles（tiny/vast/user） |
| m20-integ-015 | 已验证 | 2026-12-04 16:53 | 2026-12-04 11:41 | 5 h 12 min | pmem 条件寄存器 cg12/13/14 ⇒ CFXREG（三引擎） |
| m20-infra-027 | 已验证 | 2026-12-04 15:53 | 2026-12-04 10:16 | 5 h 37 min | qemu/gem5 ABI D16–D20 |
| m20-infra-028 | 已验证 | 2026-12-04 12:44 | 2026-12-04 11:29 | 1 h 15 min | kernel/musl/picolibc ABI 收尾（MINSIGSTKSZ/ucontext/rusage） |
| m20-infra-037 | 已验证 | 2026-12-04 12:40 | 2026-12-04 10:54 | 1 h 46 min | 长仿真心跳 A+C（marginal 成本判据） |
| m20-spec-016 | 已验证 | 2026-12-04 12:08 | 2026-12-04 11:44 | 24 min | DADAO-12 第 5 章重排 + 变更记录去章节号 |
| m20-spec-015 | 已验证 | 2026-12-04 11:34 | 2026-12-04 11:08 | 26 min | pmem_exist 位图 + 条件 CFXREG（删 64 不连续） |
| m20-infra-026 | 已验证 | 2026-12-04 11:22 | 2026-12-04 10:18 | 1 h 4 min | stat64 落地（kernel/musl/picolibc + qemu target_stat） |
| m20-infra-036 | 已验证 | 2026-12-04 09:40 | 2026-12-04 09:15 | 25 min | --source-state 内容校验 + node bundle 并发（关 762/763） |
| m20-integ-014 | 已验证 | 2026-12-04 09:20 | 2026-12-04 07:52 | 1 h 28 min | handle2→宿主 stderr（裁定 B，关 554） |
| m20-infra-035 | 已验证 | 2026-12-04 09:18 | 2026-12-04 07:54 | 1 h 24 min | 节点验证 left-017/018（ics160 重建后 k0 99/0） |
| m20-linux-016 | 已验证 | 2026-12-04 09:12 | 2026-12-04 02:35 | 6 h 37 min | 114/380/760/761 收口（mode-switch 再建立、gem5 信号排队） |
| m20-infra-034 | 已验证 | 2026-12-04 08:38 | 2026-12-04 07:43 | 55 min | writer_guard run 按 build root 派生 + S1/S6（关 552） |
| m20-qemu-009 | 已验证 | 2026-12-04 08:22 | 2026-12-04 07:36 | 46 min | 共享 qemu 重建核验 + 450 bit32 复测（关 720） |
| m20-idl-005 | 已验证 | 2026-12-04 07:32 | 2026-12-04 07:03 | 29 min | signature 去 uuid 依赖，修 platform 遮蔽回归 |
| m20-chipyard-015 | 已验证 | 2026-12-04 06:52 | 2026-12-04 06:10 | 42 min | hex 同步 + 共享 Tiny/Vast 重建 + TLROM guard（ISS-m20-200） |
| m20-chipyard-018 | 已验证 | 2026-12-04 06:09 | 2026-12-04 00:59 | 5 h 10 min | 剩余 RTL/工具批：433/448/420/450/060/201/270/271 等（450 部分→720） |
| m20-idl-004 | 已验证 | 2026-12-04 05:31 | 2026-12-04 04:05 | 1 h 26 min | idl_four_way 工作目录隔离 + signature 原子落盘（ISS-m20-005） |
| m20-chipyard-014 | 已验证 | 2026-12-04 04:30 | 2026-12-04 02:59 | 1 h 31 min | 签名 flush 竞争定位：RTL 无缺口，真因 runner 共享 work-dir（ISS-005 转 idl-004） |
| m20-infra-033 | 已验证 | 2026-12-04 03:31 | 2026-12-03 23:38 | 3 h 53 min | 跑批与构建基础设施批（10 条关闭，left-017/018 无节点窗口保留） |
| m20-integ-012 | 已验证 | 2026-12-04 03:31 | 2026-12-04 02:32 | 59 min | SYS_CLOSE no-op / SYS_ELAPSED 宿主时钟；SEE/SBI 0.8.4、Kaiwu 0.4.11 |
| m20-llvm-011 | 已验证 | 2026-12-04 03:22 | 2026-12-04 02:58 | 24 min | symdiff lit 期望按现场 mc 输出修正（ISS-m20-553） |
| m20-integ-013 | 已验证 | 2026-12-04 03:00 | 2026-12-04 00:26 | 2 h 34 min | 引擎与测试一致性批（506/800/left-002/left-014/545/425） |
| m20-chipyard-013 | 已验证 | 2026-12-04 02:09 | 2026-12-03 21:47 | 4 h 22 min | cfx0 无 SRAM（N28=C）+ Kaiwu 0.4.10（ISS-m20-540） |
| m20-gem5-018 | 已验证 | 2026-12-04 01:54 | 2026-12-04 00:22 | 1 h 32 min | semihosting SYS_WRITE(handle 1) 落 console（ISS-m20-190） |
| m20-testcases-055 | 已验证 | 2026-12-04 01:42 | 2026-12-03 23:23 | 2 h 19 min | testcases 剩余工具批（407/left-003/058/155/461/156） |
| m20-llvm-010 | 已验证 | 2026-12-04 01:12 | 2026-12-03 23:55 | 1 h 17 min | va_arg 128 位（fp128/int128）+ SigAtomicType=int（ABI 0.9.5） |
| m20-testcases-054 | 已验证 | 2026-12-04 00:41 | 2026-12-03 22:57 | 1 h 44 min | chipyard TLROM 一致性校验（ISS-429） |
| m20-infra-032 | 已验证 | 2026-12-04 00:35 | 2026-12-03 23:17 | 1 h 18 min | linux 构建树写者登记（入口自登记 + 构建树粒度，ISS-462） |
| m20-gem5-019 | 已验证 | 2026-12-04 00:18 | 2026-12-03 21:55 | 2 h 23 min | futex WAKE/REQUEUE 未映射返 EFAULT（ISS-m20-004） |
| m20-infra-030 | 已验证 | 2026-12-04 00:03 | 2026-12-03 22:41 | 1 h 22 min | semid_ds 公共 ABI 回 u16 + semctl 内部转换（ISS-m20-541） |
| m20-infra-031 | 已验证 | 2026-12-03 23:33 | 2026-12-03 22:52 | 41 min | patch-tree 源结构自检（括号/文件尾，关 ISS-left-008） |
| m20-testcases-053 | 已验证 | 2026-12-03 23:28 | 2026-12-03 22:53 | 35 min | linux soak 复测：020/021/022 未复现并关闭 |
| m20-testcases-052 | 已验证 | 2026-12-03 22:59 | 2026-12-03 22:00 | 59 min | dynamic malloc-brk-fail 根因修复（ISS-m20-038） |
| m20-infra-029 | 已验证 | 2026-12-03 22:52 | 2026-12-03 22:32 | 20 min | 运行期证据保留 M19/M20，更早到期清理 |
| m20-idl-003 | 已验证 | 2026-12-03 22:46 | 2026-12-03 21:58 | 48 min | 空/短签名流 3 次重试 |
| m20-idl-002 | 已验证 | 2026-12-03 22:03 | 2026-12-03 21:43 | 20 min | idl trace cg4 引用修复（ISS-550） |
| m20-infra-025 | 已验证 | 2026-12-03 21:46 | 2026-12-03 16:48 | 4 h 58 min | ABI 类型宽度审计（三组盘点 + D01–D20 裁定） |
| m20-testcases-050 | 已验证 | 2026-12-03 21:33 | 2026-12-03 19:42 | 1 h 51 min | check_cfx02_regs 按 ADR-0065 重派生（ISS-m20-301） |
| m20-gem5-017 | 已验证 | 2026-12-03 21:25 | 2026-12-03 20:01 | 1 h 24 min | gem5 FS boot info 交接（ISS-m20-121） |
| m20-integ-011 | 已验证 | 2026-12-03 21:11 | 2026-12-03 20:11 | 1 h | SYS_ISTTY 底层 isatty（方案 B；SEE/SBI 0.8.3） |
| m20-testcases-051 | 已验证 | 2026-12-03 20:42 | 2026-12-03 20:10 | 32 min | 寄存器复制 32 元素边界（rd2rd/rb2rb/rf2rf） |
| m20-spec-014 | 已验证 | 2026-12-03 19:58 | 2026-12-03 19:43 | 15 min | SYS_ISTTY 口径判定（缺口；用户选 B） |
| m20-infra-024 | 已验证 | 2026-12-03 19:53 | 2026-12-03 16:48 | 3 h 5 min | SysV IPC ABI（musl/QEMU/gem5-SE；ipc64_perm 48B） |
| m20-testcases-049 | 已验证 | 2026-12-03 19:45 | 2026-12-03 19:40 | 5 min | 注入独立 phase 目录（ISS-m20-161） |
| m20-spec-013 | 已验证 | 2026-12-03 18:27 | 2026-12-03 18:08 | 19 min | ABI 0.9.5：stat64/类型口径/__int128（ADR-0067 Accepted） |
| m20-gem5-016 | 已验证 | 2026-12-03 18:07 | 2026-12-03 16:45 | 1 h 22 min | semihosting 服务指针按 PA（ISS-120） |
| m20-linux-009 | 已验证 | 2026-12-03 17:53 | 2026-12-03 16:47 | 1 h 6 min | umon enter 前重建 cfx（ISS-086；110 用户返回实例消解） |
| m20-linux-010 | 已验证 | 2026-12-03 17:05 | 2026-12-03 16:24 | 41 min | defconfig 补 SYSVIPC/NET（ISS-100） |
| m20-testcases-048 | 已验证 | 2026-12-03 17:03 | 2026-12-03 16:41 | 22 min | libc smoke 代表集断言 + 关 ISS-034 |
| m20-infra-023 | 已验证 | 2026-12-03 14:43 | 2026-12-03 14:05 | 38 min | musl crt1 新鲜度根因修复（ISS-511 关闭） |
| m20-infra-022 | 已验证 | 2026-12-03 13:33 | 2026-12-02 11:02 | 1 天 2 h 31 min | 阶段 B：docs/components/tools/linux 去数字引用（487 文件） |
| m20-gem5-012 | 已验证 | 2026-12-03 12:58 | 2026-12-01 22:08 | 1 天 14 h 50 min | 71 例三态 + nbench/XSBench 220×；raise-race livelock；lua/mafft aborted |
| m20-linux-011 | 已验证 | 2026-12-03 12:28 | 2026-12-03 09:34 | 2 h 54 min | idle 轮询 pending timer + ash SIGCHLD（111/512 收口） |
| m20-testcases-047 | 已验证 | 2026-12-03 11:23 | 2026-12-03 07:08 | 4 h 15 min | 测试程序注释审查（4 批，559+96 文件） |
| m20-testcases-027 | 已验证 | 2026-12-03 09:29 | 2026-12-02 07:27 | 1 天 2 h 2 min | ADR-0065 arch/inst 迁移；045/043/044/481/482 收口 |
| m20-linux-015 | 已验证 | 2026-12-03 08:54 | 2026-12-03 08:12 | 42 min | Vast 用户栈 64 KiB MemRAS + ra0 + ASLR |
| m20-testcases-046 | 已验证 | 2026-12-03 07:49 | 2026-12-02 22:52 | 8 h 57 min | K0–K6 裁剪与 kselftest 复用（3 known-red 转 linux-011） |
| m20-chipyard-012 | 已验证 | 2026-12-03 06:10 | 2026-12-03 05:44 | 26 min | canonical build-bootrom strip/window（ISS-480） |
| m20-chipyard-011 | 已验证 | 2026-12-03 05:40 | 2026-12-03 04:03 | 1 h 37 min | RTL CFXMEM cause_ip 取指地址（ISS-544） |
| m20-spec-010 | 已验证 | 2026-12-03 03:59 | 2026-12-02 10:59 | 17 h | 保留口径统一；三引擎 cg8 rc2/cg15 rc3 ⇒ CFXREG |
| m20-gem5-015 | 已验证 | 2026-12-03 03:58 | 2026-12-03 02:56 | 1 h 2 min | timing arch 修探针/BootROM 与 ADR-0065 D1 同步 |
| m20-gem5-014 | 已验证 | 2026-12-03 01:25 | 2026-12-02 23:15 | 2 h 10 min | SE 顶端 64K MemRAS + ASLR（sp_top） |
| m20-spec-012 | 已验证 | 2026-12-03 00:57 | 2026-12-02 23:11 | 1 h 46 min | ABI 0.9.4：Vast 初始 SP/MemRAS/ra0（§3.5/§2.4） |
| m20-qemu-008 | 已验证 | 2026-12-03 00:08 | 2026-12-02 23:14 | 54 min | linux-user 顶端 64K MemRAS + ASLR（sp_top） |
| m20-chipyard-008 | 已验证 | 2026-12-02 22:55 | 2026-12-02 21:38 | 1 h 17 min | Vast power 超时与 verilator 孤儿（窗口/rc3/组杀） |
| m20-linux-014 | 已验证 | 2026-12-02 20:27 | 2026-12-02 19:18 | 1 h 9 min | ra0/MemRAS 运行时回归 + 用户 rd2/rd3 往返（K4 镜像） |
| m20-linux-013 | 已验证 | 2026-12-02 18:40 | 2026-12-02 17:27 | 1 h 13 min | rd2/rd3 退出内核、switch_to 汇编化、ra0 初始化（S2 门控） |
| m20-linux-012 | 已验证 | 2026-12-02 15:33 | 2026-12-02 10:52 | 4 h 41 min | ADR-0066 内核模型迁移 + switch_to last 修复（K5 harness 改 kernel_wait） |
| m20-chipyard-010 | 已验证 | 2026-12-02 13:10 | 2026-12-02 10:23 | 2 h 47 min | RTL cfx 现场重排与进入屏蔽（ADR-0065） |
| m20-chipyard-009 | 已验证 | 2026-12-02 11:18 | 2026-12-02 10:21 | 57 min | Vast power cg6 块 1（SRAM；探针取证） |
| m20-linux-008 | 已验证 | 2026-12-02 10:40 | 2026-12-01 17:41 | 16 h 59 min | 分析移交 012（ADR-0066 模型；旧布局补丁不合入） |
| m20-gem5-013 | 已验证 | 2026-12-02 10:00 | 2026-12-02 07:23 | 2 h 37 min | gem5 cfx 现场重排 + 进入屏蔽（ADR-0065，Vast+Tiny） |
| m20-qemu-007 | 已验证 | 2026-12-02 07:45 | 2026-12-02 07:26 | 19 min | QEMU cfx 现场重排 + 进入屏蔽（ADR-0065） |
| m20-llvm-009 | 已验证 | 2026-12-02 07:18 | 2026-12-02 07:11 | 7 min | LLVM lit 对齐 cfx 寄存器 rc2/rc3 重排 |
| m20-spec-009 | 已验证 | 2026-12-02 07:17 | 2026-12-02 07:10 | 7 min | 跨册引用同步（IDL-ISA/SimRISC-11/DADAO-23，不升版） |
| m20-spec-008 | 已验证 | 2026-12-02 07:08 | 2026-12-02 06:47 | 21 min | 进入自动屏蔽 + cfx 现场重排（D12/D22 0.8.2；Kaiwu 0.4.8-rc） |
| m20-spec-006 | 已验证 | 2026-12-02 02:23 | 2026-12-01 21:12 | 5 h 11 min | 架构册机型几何收敛 + power SRAM（qemu/gem5/测试；RTL 转 009） |
| m20-qemu-006 | 已验证 | 2026-12-02 01:23 | 2026-12-01 20:39 | 4 h 44 min | qemu-user guest LR/SC 原子性（sc CAS）+ 探针握手 |
| m20-testcases-026 | 已验证 | 2026-12-02 00:21 | 2026-12-01 23:48 | 33 min | S3 lr 后异步中断 sc 必败（arch-hart-004） |
| m20-testcases-025 | 已验证 | 2026-12-01 23:42 | 2026-12-01 22:46 | 56 min | S2 异步跨切面（hart-003/pmem-003） |
| m20-gem5-011 | 已验证 | 2026-12-01 23:09 | 2026-12-01 21:17 | 1 h 52 min | gem5 timing 系统性失败 + umon-011 承载 |
| m20-testcases-024 | 已验证 | 2026-12-01 22:31 | 2026-12-01 21:36 | 55 min | S1 异常连续/嵌套进入（ptw 022/023） |
| m20-infra-021 | 已验证 | 2026-12-01 22:13 | 2026-12-01 21:43 | 30 min | 安装根与 L3 互斥 + 跨机工具链 md5 入 meta（340） |
| m20-spec-007 | 已验证 | 2026-12-01 21:49 | 2026-12-01 21:32 | 17 min | N1 逐条复核（8 moot / 1 文本随 spec-006 修正） |
| m20-spec-005 | 已验证 | 2026-12-01 21:20 | 2026-12-01 12:05 | 9 h 15 min | BootROM store 归 CFXMEM（ADR/契约/qemu/gem5/ptw） |
| m20-infra-019 | 已验证 | 2026-12-01 21:04 | 2026-12-01 18:35 | 2 h 29 min | LPT 蛇形再平衡（根因由 020 消除；实现不采用） |
| m20-infra-020 | 已验证 | 2026-12-01 21:02 | 2026-12-01 17:50 | 3 h 12 min | 节点 chipyard 零槽（LD_LIBRARY_PATH）+ 节点侧成本标定 |
| m20-testcases-044 | 已验证 | 2026-12-01 20:38 | 2026-12-01 19:05 | 1 h 33 min | S/U 故障处理程序取指（env 统一清源 cfx 位） |
| m20-testcases-043 | 已验证 | 2026-12-01 18:54 | 2026-12-01 16:53 | 2 h 1 min | run_arch 按例隔离 + 白名单仅登记槽（含新鲜度门） |
| m20-qemu-005 | 已验证 | 2026-12-01 18:25 | 2026-12-01 15:25 | 3 h | semihosting handle 1/2 回退到 console（不占号位） |
| m20-testcases-042 | 已验证 | 2026-12-01 16:36 | 2026-12-01 15:48 | 48 min | arch dump 超限（载体寄存器图重排；阈值未动） |
| m20-infra-018 | 已验证 | 2026-12-01 16:13 | 2026-12-01 12:18 | 3 h 55 min | L3 工具修复（balance 2.0 / 长尾 120s / 日志 / entrypoint / self-test 清理 / k2） |
| m20-chipyard-007 | 已验证 | 2026-12-01 15:45 | 2026-12-01 15:07 | 38 min | 节点缓存补丁集 gitlink 校验（ISS-m20-201）；200 待 chipyard 释放 |
| m20-testcases-041 | 已验证 | 2026-12-01 15:42 | 2026-12-01 15:06 | 36 min | arch-cache 签名错位（载体读 rc4/rc5；期望未改） |
| m20-testcases-045 | 已验证 | 2026-12-01 15:22 | 2026-12-01 15:06 | 16 min | 语料判读结论落档（coremark/hint 关闭；malloc-brk-fail KNOWN-RED） |
| m20-spec-004 | 已验证 | 2026-12-01 14:18 | 2026-12-01 09:45 | 4 h 33 min | semihosting `SYS_ELAPSED`/`TICKFREQ` 时基口径（ISS-545 A；版本不升） |
| m20-testcases-040 | 已验证 | 2026-12-01 14:05 | 2026-12-01 07:44 | 6 h 21 min | llvm-test-suite 在 qemu-system 上分层跑通（214 例；static 201 PASS / dynamic 100 PASS） |
| m20-infra-017 | 已验证 | 2026-12-01 12:12 | 2026-12-01 09:52 | 2 h 20 min | 首轮真 L3（5 台）+ 三轮一致性；并发扇出 |
| m20-infra-016 | 已验证 | 2026-12-01 11:33 | 2026-12-01 09:40 | 1 h 53 min | 节点 chipyard 自建（JDK）+ TLROM 窗口守卫（ISS-m20-200/201） |
| m20-integ-010 | 已验证 | 2026-12-01 10:44 | 2026-12-01 09:34 | 1 h 10 min | cfx3 按 cfx 分组 + 2 KiB 分箱 + reserved 不占槽 + 三腿签名统一；路径迁出 tools/integ |
| m20-infra-015 | 已验证 | 2026-12-01 10:13 | 2026-12-01 08:21 | 1 h 52 min | 节点 gem5 源重同步与重建（7/7 就绪；ISS-m20-133） |
| m20-testcases-039 | 已验证 | 2026-12-01 07:23 | 2026-12-01 01:36 | 5 h 47 min | libc-test + ansibench + embench 在 qemu-system 上对齐（29 内核差异；镜像补 kill//dev/shm） |
| m20-infra-012 | 已验证 | 2026-12-01 06:55 | 2026-12-01 02:23 | 4 h 32 min | L2/L3 纳入 gem5+chipyard（四引擎抽样 / L3 扇出与覆盖三态 / check-arch 去壳） |
| m20-linux-007 | 已验证 | 2026-12-01 04:15 | 2026-12-01 01:15 | 3 h | `/dev/mem` 落地 + 后端窄原子零扩展 + supv 入口帧（mm-pfnmap PASS） |
| m20-infra-013 | 已验证 | 2026-12-01 01:19 | 2026-11-30 22:18 | 3 h 1 min | 节点就绪与二进制等价性（7 节点 77/77 md5 + 4 例冒烟；ISS-m20-140） |
| m20-infra-014 | 已验证 | 2026-12-01 01:08 | 2026-11-30 22:42 | 2 h 26 min | 全型号 inst/arch 扫描（时间账 + 8 条缺口 issue） |
| m20-testcases-035 | 已验证 | 2026-11-30 23:10 | 2026-11-30 17:49 | 5 h 21 min | issue 收口尾批（RA 统一 ra63 / swym 注释订正 / gem5 futex EFAULT / k0 probe stderr） |
| m20-linux-006 | 已验证 | 2026-11-30 21:52 | 2026-11-30 19:31 | 2 h 21 min | `/dev/mem` mmap 卡死定位：R1 窄原子零扩展 + R2 trap 入口帧（只定位） |
| m20-gem5-010 | 已验证 | 2026-11-30 21:18 | 2026-11-30 20:24 | 54 min | gem5 FS 启动 Linux 探针（GO 有条件：3 处 host 侧缺口 + semihosting PA 偏离契约） |
| m20-infra-011 | 已验证 | 2026-11-30 21:10 | 2026-11-30 20:30 | 40 min | 完整 initramfs（/proc /sys /dev /tmp + 交互集）+ K6 门控；ISS-left-028 关闭 |
| m20-infra-010 | 已验证 | 2026-11-30 20:16 | 2026-11-30 19:44 | 32 min | busybox 全 applet（12→425）+ 内核 devtmpfs；ISS-left-028 选 A 组件侧 |
| m20-testcases-034 | 已验证 | 2026-11-30 19:35 | 2026-11-30 18:37 | 58 min | 测试侧 C 批：ptw umon/hart/pmem 修复 + cg6 期望重派生 + 5 条 RTL 面定位 |
| m20-testcases-033 | 已验证 | 2026-11-30 17:40 | 2026-11-30 16:06 | 1 h 34 min | 清除残留旧入口 `0xffffff010100`（Tiny→`0xffff_ff00_2000` / Vast→hmon SRAM + 生成器与文档） |
| m20-testcases-036 | 已验证 | 2026-11-30 17:32 | 2026-11-30 17:04 | 28 min | picolibc `sysconf(_SC_CLK_TCK)` 跟随 `CLOCKS_PER_SEC`（ISS-506） |
| m20-integ-009 | 已验证 | 2026-11-30 17:05 | 2026-11-30 16:13 | 52 min | issue 构建/运维/跑批 B 批（12 条：组杀/写者锁/磁盘/补丁自检） |
| m20-integ-008 | 已验证 | 2026-11-30 16:46 | 2026-11-30 16:08 | 38 min | issue 工具/门控小修 A 批（10 条）+ ISS-m20-037 文档口径收口 |
| m20-integ-007 | 已验证 | 2026-11-30 16:31 | 2026-11-30 16:19 | 12 min | 全量 issue 二次复核（closed 3 / 可自动处理 45 / 待裁 7 / 留 M19 3） |
| m20-integ-005 | 已验证 | 2026-11-30 15:54 | 2026-11-30 13:49 | 2 h 5 min | 三方探针新几何复核（vast-qemu→PA 0x3FF8_0000 / vast-rtl→hmon SRAM；ACCEPTED_DIFFS 清零） |
| m20-integ-006 | 已验证 | 2026-11-30 13:57 | 2026-11-30 13:13 | 44 min | 空签名与槽数守卫（platform/run_arch/idl_four_way 的 0 槽路径 fail-closed） |
| m20-gem5-009 | 已验证 | 2026-11-30 12:43 | 2026-11-30 10:02 | 2 h 41 min | cfx 保留集从契约派生（!cfxAllocated），修 fence cfx61 误判 ILLI |
| m20-infra-009 | 已验证 | 2026-11-30 12:32 | 2026-11-30 10:54 | 1 h 38 min | contract↔spec 内容级一致性门控（A1–A9 现场派生 + 代码手抄区间扫描） |
| m20-testcases-032 | 已验证 | 2026-11-30 11:53 | 2026-11-30 11:25 | 28 min | env-smon/umon 向量寄存器迁 0.8.1 + harness 二级阻塞（cfx2 声明 / TLB 失效） |
| m20-chipyard-006 | 已验证 | 2026-11-30 11:34 | 2026-11-30 09:38 | 1 h 56 min | Tiny cg3 rc14 写忽略 + 入口 mask 快照按运行模式（修 escape/cfx2rc 四方差分） |
| m20-linux-005 | 已验证 | 2026-11-30 08:44 | 2026-11-30 08:02 | 42 min | BootROM 索引表解析迁 0xE000（check_k1/k2，Table_OFF 派生） |
| m20-testcases-031 | 已验证 | 2026-11-30 07:39 | 2026-11-30 07:14 | 25 min | PTW/TLB smoke 载体迁 hmon mode-SRAM（修 R_DADAO_ABS48 越界） |
| m20-testcases-029 | 已验证 | 2026-11-30 06:44 | 2026-11-30 04:03 | 2 h 41 min | arch 载体按运行模式落位（H→hmon / S→smon / U→umon 页）+ PA>1 GiB 迁移 |
| m20-chipyard-005 | 已验证 | 2026-11-30 03:19 | 2026-11-30 01:27 | 1 h 52 min | Vast BootROM hex 与 028 规范固件同步（RTL 变体 power+hmon） |
| m20-testcases-030 | 已验证 | 2026-11-30 01:56 | 2026-11-30 01:34 | 22 min | Vast K0/Linux 载体迁 1 GiB/64 KiB（表@0xE000 / pmem 8 KiB 分块） |
| m20-gem5-008 | 已验证 | 2026-11-30 01:52 | 2026-11-29 23:39 | 2 h 13 min | gem5 Vast 几何重定（PA 1 GiB / ROM 64 KiB / 10 SRAM 表 / cg6 块值） |
| m20-linux-004 | 已验证 | 2026-11-30 01:45 | 2026-11-30 00:27 | 1 h 18 min | Vast RAM 1 GiB（vmalloc 上界 + K5P 预留修复 + 单源 ram_size） |
| m20-testcases-028 | 已验证 | 2026-11-30 01:26 | 2026-11-30 00:59 | 27 min | Vast BootROM 64 KiB（power@0 / hmon@0x2800 / smon@0x4420 / 表@0xE000）+ runtime.yaml 1 GiB |
| m20-chipyard-004 | 已验证 | 2026-11-30 01:02 | 2026-11-29 23:18 | 1 h 44 min | Vast 地址图重定（PA 1 GiB / ROM 64 KiB / 10 SRAM / loader 多窗口） |
| m20-qemu-004 | 已验证 | 2026-11-30 00:55 | 2026-11-29 23:19 | 1 h 36 min | QEMU Vast 几何重定（PA 1 GiB / ROM 64 KiB / 10 SRAM / 装载窗口表） |
| m20-spec-003 | 已验证 | 2026-11-29 23:32 | 2026-11-29 23:04 | 28 min | Vast 地址空间重定（PA 1 GiB / ROM 64 KiB / 10 SRAM / 测试 stack 与 MemRAS 约定），Kaiwu 0.4.7 |
| m20-testcases-023 | 已验证 | 2026-11-29 21:21 | 2026-11-29 20:08 | 1 h 13 min | PTW-015 gap 关闭（reserved cfxha trap ⇒ ILLI）+ 16 位位图盘点 |
| m20-qemu-003 | 已验证 | 2026-11-29 19:28 | 2026-11-29 18:02 | 1 h 26 min | user 信号帧对齐四组 uapi（rb[0] 载 pc）；cancellation 回归修复 |
| m20-testcases-022 | 已验证 | 2026-11-29 18:38 | 2026-11-29 17:47 | 51 min | PTW 缺失路径 6 位补齐（016–021，超页/小页×I/D） |
| m20-linux-003 | 已验证 | 2026-11-29 18:19 | 2026-11-29 17:05 | 1 h 14 min | cancellation 根因：QEMU sigcontext 未对齐（musl 改帧后未同步）；修复另立 m20-qemu-003 |
| m20-integ-004 | 已验证 | 2026-11-29 17:39 | 2026-11-29 17:20 | 19 min | issues-left 逐条复核：关闭 11（含 moot 4）、保留 33（待裁 2） |
| m20-testcases-021 | 已验证 | 2026-11-29 17:22 | 2026-11-29 17:00 | 22 min | pmem RTL selfcheck 槽数 55→48（三源派生）+ arch.yaml 注释同步 |
| m20-chipyard-003 | 已验证 | 2026-11-29 16:56 | 2026-11-29 14:36 | 2 h 20 min | RTL mode/共享面缺口（hmon/ptw/power commonRows）+ chipyard index 收口 |
| m20-gem5-007 | 已验证 | 2026-11-29 15:44 | 2026-11-29 15:08 | 36 min | Vast 不实现 cfx1（jmon）⇒ CFXREG |
| m20-integ-003 | 已验证 | 2026-11-29 15:41 | 2026-11-29 15:03 | 38 min | cfx 白名单死条目收口（gem5 reset + vast jmon，4 条） |
| m20-testcases-019 | 已验证 | 2026-11-29 14:54 | 2026-11-29 13:29 | 1 h 25 min | scan_source 故障宏 + picolibc EXCLUDED basis + check_converge 基线 |
| m20-infra-008 | 已验证 | 2026-11-29 14:32 | 2026-11-29 14:15 | 17 min | 临时目录治理（arch 清理 + check-temp-dirs 现行任务号） |
| m20-linux-002 | 已验证 | 2026-11-29 14:07 | 2026-11-29 13:15 | 52 min | async_trap 读序先刷新后读（K6 50/68→82/82） |
| m20-gem5-006 | 已验证 | 2026-11-29 13:56 | 2026-11-29 13:16 | 40 min | gem5 Tiny cfx3/cfx63 复位值对齐（58/58；ISS-m20-019） |
| m20-llvm-008 | 已验证 | 2026-11-29 13:51 | 2026-11-29 13:10 | 41 min | fence 反汇编 SBZ + swym/fence 符号操作数诊断（lit 190/190） |
| m20-infra-007 | 已验证 | 2026-11-29 13:31 | 2026-11-29 13:09 | 22 min | infra 小修批（写守卫/tset 守卫/ld.lld/日志归档/lit 计数） |
| m20-testcases-020 | 已验证 | 2026-11-29 13:15 | 2026-11-29 13:09 | 6 min | cfx1 jmon Vast 改 not-applicable（用户裁定） |
| m20-testcases-018 | 已验证 | 2026-11-29 12:54 | 2026-11-29 12:10 | 44 min | ir-lli `.globl`→`.local`（值级 20/20） |
| m20-llvm-007 | 已验证 | 2026-11-29 12:35 | 2026-11-29 11:40 | 55 min | ir-lli 分类 stack-protector 两例（no-value-entry；清 ISS-left-005） |
| m20-llvm-006 | 已验证 | 2026-11-29 11:27 | 2026-11-29 11:05 | 22 min | E2E smoke 四例新几何迁移（check-lit 188/188） |
| m20-testcases-006 | 已验证 | 2026-11-29 10:52 | 2026-11-29 09:44 | 1 h 8 min | cfx 向量/签名/四方迁移（274/274；arch smoke 27/27） |
| m20-testcases-016 | 已验证 | 2026-11-29 10:45 | 2026-11-29 10:25 | 20 min | integ042t 探针 0.8.1 迁移（26/26；cg5→cg4、删 NONPTW） |
| m20-integ-002 | 已验证 | 2026-11-29 09:11 | 2026-11-29 06:05 | 3 h 6 min | 三方 cfx/cg/rc 一致性实测（758 行×三引擎；477 条差异全归 owner） |
| m20-chipyard-002 | 已验证 | 2026-11-29 05:49 | 2026-11-29 02:55 | 2 h 54 min | RTL cfx 寄存器/decoder/异常/UART 迁移（0.8.1；探针 27/27） |
| m20-testcases-015 | 已验证 | 2026-11-29 05:05 | 2026-11-29 04:29 | 36 min | stm/ldm 边界地址迁 256 KiB（19 文件 45 处；红集 12→4） |
| m20-testcases-014 | 已验证 | 2026-11-29 04:10 | 2026-11-29 03:45 | 25 min | Vast 固件 cfx 槽迁移（hmon/smon/perm_hypv；cg5 rc2 双语义） |
| m20-qemu-002 | 已验证 | 2026-11-29 04:03 | 2026-11-29 03:24 | 39 min | `cfx_uart` 通用寄存器面回落（ISS-m20-014，Vast 探针 44 项） |
| m20-linux-001 | 已验证 | 2026-11-29 03:20 | 2026-11-29 02:27 | 53 min | Linux/SEE cfx 访问/PTW/UART/time 迁移（0.8.1） |
| m20-infra-006 | 已验证 | 2026-11-29 02:40 | 2026-11-29 02:05 | 35 min | `check-module` 支持 gem5（内容级判据），chipyard 显式拒绝 |
| m20-gem5-005 | 已验证 | 2026-11-29 01:50 | 2026-11-28 23:52 | 1 h 58 min | gem5 cfx 寄存器/异常/PTW/UART 迁移（0.8.1） |
| m20-qemu-001 | 已验证 | 2026-11-29 01:17 | 2026-11-29 00:00 | 1 h 17 min | QEMU cfx 寄存器/异常/PTW/UART 迁移（0.8.1） |
| m20-testcases-013 | 已验证 | 2026-11-29 00:52 | 2026-11-29 00:00 | 52 min | Tiny 固件 cfx 槽迁移（hmon cg4 rc4/rc2/rc5 + cg5 rc2） |
| m20-infra-002 | 已验证 | 2026-11-29 00:35 | 2026-11-28 23:26 | 1 h 9 min | cfx 生成器单一真源（合约派生 + R1 源码级守卫） |
| m20-idl-001 | 已验证 | 2026-11-29 00:05 | 2026-11-28 21:51 | 2 h 14 min | IDL cfx 语义/cause 迁移（cg4/5/6/7、scratch N、61/62/63） |
| m20-llvm-004 | 已验证 | 2026-11-28 23:28 | 2026-11-28 22:05 | 1 h 23 min | LLVM cfx 别名/汇编反汇编迁移（数据表驱动；lit + ledger +5） |
| m20-integ-001 | 已验证 | 2026-11-28 21:52 | 2026-11-28 21:24 | 28 min | 三方 cfx/cg/rc 覆盖矩阵（753 行/45056 格）+ 静态检查器（10 项） |
| m20-spec-002 | 已验证 | 2026-11-28 21:05 | 2026-11-28 20:49 | 16 min | cfx 规格正文 + 契约 + 别名/合法性 + 0.8.1 版本锁（W1） |
| m20-spec-001 | 已验证 | 2026-11-28 20:36 | 2026-11-26 16:31 | 2 天 4 h 5 min | cfx 寄存器布局与异常原因总纲修订（已决口径；W1 起按此执行） |
| m20-infra-005 | 已验证 | 2026-11-28 16:52 | 2026-11-28 16:17 | 35 min | 私有目录清理门控（L1，只报警；已验证/未知/非任务号/超 2 h 判红） |
| m20-infra-004 | 已验证 | 2026-11-28 15:36 | 2026-11-28 15:11 | 25 min | 私有安装根 + `check-module`（按组件；私有/继承二分，共享根只读） |
| m20-infra-003 | 已验证 | 2026-11-28 12:20 | 2026-11-28 12:08 | 12 min | 共享源树写权收归合并（强规则）：任务用 `private_source.sh` 私有树、合并用 `replay_source.sh`、写守卫（token=单写者自证）；节点引导自动带 token |
| m20-llvm-005 | 已验证 | 2026-11-28 10:47 | 2026-11-28 10:03 | 44 min | swym 的 immu18[17:12] SBZ：汇编拒绝 4096..262143、反汇编判 ILLI 字 + lit |
| m20-testcases-012 | 已验证 | 2026-11-27 21:36 | 2026-11-27 20:49 | 47 min | A1–A3 + A10 边界补齐（进位/极值、移位量、分支极距、立即数拼装） |
| m20-testcases-011 | 已验证 | 2026-11-27 20:41 | 2026-11-27 19:35 | 1 h 6 min | A4 乘除余 + A5 存取边界补齐（逐宽度除零/溢出定值、宽度扩展、MALIGN 无副作用、大端） |
| m20-testcases-010 | 已验证 | 2026-11-27 19:25 | 2026-11-27 18:34 | 51 min | A9 双精浮点边界补齐（FMA 单次舍入、min/max ±0/NaN、溢出四象限） |
| m20-testcases-009 | 已验证 | 2026-11-27 18:26 | 2026-11-27 17:40 | 46 min | A8 单精浮点边界补齐（NaN/次正规/UF/转换饱和/FMA 单次舍入） |
| m20-testcases-008 | 已验证 | 2026-11-27 17:34 | 2026-11-27 16:46 | 48 min | A6 位操作边界补齐（clmul 高半/clmulr、ctlz/cttz/ctpop、rev/rol） |
| m20-testcases-007 | 已验证 | 2026-11-27 15:23 | 2026-11-27 14:56 | 27 min | riscv-arch-test 可移植清单与现有覆盖对照（评估，不写向量） |
| m20-gem5-002 | 已验证 | 2026-11-26 02:14 | 2026-11-25 23:59 | 2 h 15 min | SE futex UNLOCK_PI/REQUEUE/超时泄漏（ISS-345） |
| m20-llvm-003 | 已验证 | 2026-11-26 01:40 | 2026-11-25 23:14 | 2 h 26 min | `.set` equate 作 PC 相对值（ISS-430） |
| m20-gem5-004 | 已验证 | 2026-11-25 23:55 | 2026-11-25 23:20 | 35 min | `neural`/`pcompress2` 输出差异归因旧驱动通道顺序（ISS-362/367） |
| m20-gem5-003 | 已验证 | 2026-11-25 23:19 | 2026-11-25 17:06 | 6 h 13 min | SE 长尾根因/吞吐修复（ISS-361 重分诊；72/72 另立） |
| m20-testcases-005 | 已验证 | 2026-11-25 23:10 | 2026-11-25 22:20 | 50 min | picolibc harness `.done` 复用键纳入输入指纹（ISS-504） |
| m20-testcases-004 | 已验证 | 2026-11-25 21:30 | 2026-11-25 21:13 | 17 min | `stm` 63 例注释编号订正 |
| m20-testcases-003 | 已验证 | 2026-11-25 20:27 | 2026-11-25 19:55 | 32 min | `stm.t`/`stm.w` 补 `immu6=63` + rf0 源注释（ISS-m20-002） |
| m20-gem5-001 | 已验证 | 2026-11-25 17:03 | 2026-11-25 15:59 | 1 h 4 min | Node `escape` 掩码回归探针（ISS-472 已由 m16-gem5-026 消解） |
| m20-llvm-002 | 已验证 | 2026-11-25 16:50 | 2026-11-25 15:57 | 53 min | 汇编器拒绝跨 bank 文本寄存器组（ISS-m20-001） |
| m20-llvm-001 | 已验证 | 2026-11-25 15:53 | 2026-11-25 15:28 | 25 min | MC 解码器拒绝越界寄存器组（ISS-468） |
| m20-testcases-001 | 已验证 | 2026-11-25 15:45 | 2026-11-25 15:23 | 22 min | raw 单 TU 局部化 TU 内 global（ISS-509） |
| m20-testcases-002 | 已验证 | 2026-11-25 15:34 | 2026-11-25 15:21 | 13 min | 宏作用域扫描接受列 0 断言行（ISS-461） |

## 3 终局证据

| 套件 | 结果 |
| --- | --- |
| L1 `make check` | PASS（2026-12-11，`repository checks (L1): PASS`） |
| L2 `make check-modules` | PASS（`.dadao/tests/l2/20261210T204924Z`，rc=0） |
| L3 `make check-full` | PASS（`.dadao/tests/l3/20261210T202319Z`，rc=0；最长单例 arch-ptw-020 48 s） |
| longrace 第十轮 | `2026-12-10-20`：3388 items，PASS 3233 / FAIL 22 / TIMEOUT 0 / BLOCKED 12 / KNOWN-FAIL 13 / EXCLUDED 36 / NA 72 |
| longrace 定向复验 | `2026-12-10-23`：`vast-qemu-system:ltp` + `:kselftest` 104 items，PASS（22 条 FAIL 的根因修复后复验） |
| issue 台账 | `issues-m20.yaml` 209 条全部 closed（208 条 closed_in=M20；`ISS-m20-010` 属 M19 快照） |

## 4 MEMORY 摘录（M20 时期）

| 项目 | 状态 |
|---|---|
| M20 定位 | 把当前能修的缺陷一次收口：gem5 功能/时序模型、qemu/RTL 语义对齐、测试基础设施与长跑回归 |
| M20 收口 | 271 任务全部「已验证」；open issue 0；L1/L2/L3 全绿 |
| 长跑 | 7 节点全平台 longrace（qemu / gem5 / chipyard RTL），逐 case 分发 + 超时分档 + 长尾剔除 + marathon 隔离 |

## 5 指针

- 里程碑定义/达成：`.tao/knowledge/milestones-m20.md`（已随归档删除；历史见本目录）
- 里程碑回顾：本目录 `m20-retrospective.md`
- 关闭 issue 快照：本目录 `issues-closed.md`
- 遗留台账：`.tao/knowledge/issues-m21.yaml`、`.tao/knowledge/discussing.md`
