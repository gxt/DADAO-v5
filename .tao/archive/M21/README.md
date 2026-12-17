# M21 归档（Archive）

> **归档日期**：2026-12-16 ｜ **范围**：M21 里程碑（**2026-12-16 达成**）的全部任务书与相关记录
> **达成日口径**：该里程碑最后一个任务完成日 = 2026-12-16（`m21-chipyard-062`，14:25）
> **归档判据**：任务书字段 `**项目里程碑**：M21` 且状态 ∈ {`已验证`,`里程碑`}（**107** 册 = chipyard 59 / gem5 25 / testcases 21 / fpga 2）；任务流水冻结 **107** 条；`MEMORY.md` 纯 M21 行 1 行；`issues-*.yaml` 中 `closed_in: M21` 共 **26** 条。
> **自归档说明**：本归档由主会话直接执行，未立归档任务；因此流水表不含 `integ` 归档册。
> **说明**：本目录是**历史归档**，不再活跃；权威摘要见 `m21-retrospective.md`，后续路线见 `.tao/knowledge/milestones-m22.md`、`.tao/knowledge/milestones-m23.md`、`.tao/knowledge/milestones-m24.md`。

## 1 任务清单（107 个，按模块）

| 模块 | 数量 |
| --- | --- |
| chipyard | 59 |
| gem5 | 25 |
| testcases | 21 |
| fpga | 2 |

> 任务书位于同目录下模块子目录（`git mv` 保留 `R` rename 历史）。

## 2 任务流水（冻结）

> **冻结日期**：2026-12-16。107 条「已验证」行按活台账 `.tao/knowledge/milestones-m21.md`「已验证」表**原值**搬入（倒序同活册）。

| 编号 | 状态 | 完成时间 | 开始时间 | 实际运行时间 | 一句改动 |
| --- | --- | --- | --- | --- | --- |
| m21-chipyard-062 | 已验证 | 2026-12-16 14:25 | 2026-12-16 13:40 | 45 min | wuqing 周期模型独立成册（docs/core-wuqing-cycle-model.md）+ microarch 修订 |
| m21-fpga-002 | 已验证 | 2026-12-16 12:33 | 2026-12-16 10:39 | 1 h 54 min | 50 MHz bit + 板上 275/275 + fuzz 30/30（50M WNS +2.215；bit md5 315904f0…） |
| m21-chipyard-060 | 已验证 | 2026-12-16 10:38 | 2026-12-16 00:07 | 10 h 31 min | 收尾断言/定向覆盖（fault52/arm6）、PipeHarness 退役与文档清理（022–025 关闭） |
| m21-chipyard-061 | 已验证 | 2026-12-16 07:36 | 2026-12-16 00:02 | 7 h 34 min | MDU 发射判定与 fpSlow 启动分拍（50M +2.401；目标族 0/100；0 拍） |
| m21-gem5-025 | 已验证 | 2026-12-16 07:17 | 2026-12-16 06:59 | 18 min | gem5 README 信号帧口径对齐（2376/2248/2080）与 CANCEL_GOT 记录 |
| m21-gem5-024 | 已验证 | 2026-12-16 06:57 | 2026-12-16 05:41 | 1 h 16 min | clone 激活前 holdFetch 修 SE Minor forkprobe/execmem ILLI（ISS-m21-026 关闭） |
| m21-gem5-023 | 已验证 | 2026-12-16 05:40 | 2026-12-16 04:08 | 1 h 32 min | pending-store 辅助收敛 + fieldTraceRetry（1319→1345 seq 连续；ISS-m21-016 关闭） |
| m21-gem5-022 | 已验证 | 2026-12-16 04:07 | 2026-12-16 02:54 | 1 h 13 min | IALIGN 覆盖与 SE/Vast 取指对齐检查（QEMU/RTL/gem5 对拍；ISS-m21-015 关闭） |
| m21-gem5-021 | 已验证 | 2026-12-16 02:52 | 2026-12-16 00:53 | 1 h 59 min | Minor 信号投递/SE 信号帧修复（三例 QEMU/gem5 三 CPU 一致；ISS-m21-014 关闭） |
| m21-testcases-021 | 已验证 | 2026-12-16 01:00 | 2026-12-16 00:19 | 41 min | musl sigframe 探针与 2048 几何断言更新（2248/168/2080/2048/680；K5 41/41） |
| m21-gem5-020 | 已验证 | 2026-12-16 00:52 | 2026-12-15 23:18 | 1 h 34 min | Minor 激活线程集：string_memcpy n1/n64 1.00×、probe-spin 1.01×、IntMM 1.02×（ISS-m21-009 关闭） |
| m21-testcases-020 | 已验证 | 2026-12-16 00:40 | 2026-12-16 00:20 | 20 min | 剩余 4 处退出分类内嵌收口（共享 classify_guest_exit；A/B 54,540 格零差异） |
| m21-testcases-019 | 已验证 | 2026-12-16 00:19 | 2026-12-15 23:43 | 36 min | musl ucontext/mcontext ABI 类型修复（api/main PASS；337 pass 334→335 blocked 1→0） |
| m21-chipyard-058 | 已验证 | 2026-12-15 23:59 | 2026-12-15 20:45 | 3 h 14 min | MEM 辅助读口寄存边界（50M 旧族 100→0；100M 5→0；S18=(1,6,3)） |
| m21-testcases-018 | 已验证 | 2026-12-15 23:37 | 2026-12-15 23:20 | 17 min | guest_signal_death/classify_exit 与 4 driver 合并（DRY；A/B 18,187 格零差异） |
| m21-gem5-019 | 已验证 | 2026-12-15 23:17 | 2026-12-15 22:01 | 1 h 16 min | Minor-SE 半主机 pending-store 读/写 overlay（ISS-m21-021 关闭；FS275×3 零回归） |
| m21-testcases-017 | 已验证 | 2026-12-15 23:17 | 2026-12-15 22:18 | 59 min | gem5 SE signal 日志接入 judge（ISS-m21-018 关闭；0x8F→signal 15） |
| m21-chipyard-056 | 已验证 | 2026-12-15 20:41 | 2026-12-15 18:29 | 2 h 12 min | 新结构综合记录与结构判据：50M +1.832；50/100M 长锥已登记（非通过） |
| m21-chipyard-055 | 已验证 | 2026-12-15 18:29 | 2026-12-15 12:06 | 6 h 23 min | 新结构周期重标与参数回写（S5–S18/275 新实测；sdd 不改） |
| m21-chipyard-054 | 已验证 | 2026-12-15 17:43 | 2026-12-15 12:06 | 5 h 37 min | Gewu 复用接入+架构写/异常迁 WB+异步中断边界（Gewu/wuming/sdd 零改） |
| m21-chipyard-053 | 已验证 | 2026-12-15 15:08 | 2026-12-15 12:06 | 3 h 2 min | WB 唯一提交点/wbq 写口缓冲/MDU 统一写回（seq kill/drop、FCSR WB 提交；周期记录） |
| m21-chipyard-052 | 已验证 | 2026-12-15 13:18 | 2026-12-15 11:57 | 1 h 21 min | MEM 拆分为单次访存/迭代器/异常汇总（退 046；窄元素打包 1.08–1.19×） |
| m21-chipyard-051 | 已验证 | 2026-12-15 11:55 | 2026-12-15 08:43 | 3 h 12 min | ID/EX 主干与冒险 Rocket 化：ID 单拍/第三源读拍/三档前推/scoreboard WB/MEM 重定向 |
| m21-chipyard-057 | 已验证 | 2026-12-15 08:36 | 2026-12-15 08:26 | 10 min | wuqing 规格按 Gewu 复用接口对齐（组合读/寄存提交/单口/intr；T1 修订） |
| m21-chipyard-050 | 已验证 | 2026-12-15 08:25 | 2026-12-15 07:33 | 52 min | 前端按 Rocket 重整：s0/s1/s2 + fq + IBuf（275/40 零差；span 记录） |
| m21-chipyard-049 | 已验证 | 2026-12-14 23:07 | 2026-12-14 22:33 | 34 min | Rocket 流水线规格重整：五段/前推/冒险/wbq/MDU/Gewu MCP/异步中断（T1） |
| m21-chipyard-041 | 已验证 | 2026-12-14 19:35 | 2026-12-12 22:54 | 1 天 20 h 41 min | RegFile 写口按 bank 拆分（0 拍；结构整改；candidate −0.220） |
| m21-chipyard-048 | 已验证 | 2026-12-14 10:28 | 2026-12-14 01:07 | 9 h 21 min | 杀停改 wbq tag：M19 flow +0.054；杀停族 96→0 |
| m21-chipyard-042 | 已验证 | 2026-12-14 04:50 | 2026-12-12 22:54 | 1 天 5 h 56 min | RAS entries 写口按槽拆分：0 拍、LUT −10214；M19 flow −0.245 |
| m21-chipyard-040 | 已验证 | 2026-12-14 01:02 | 2026-12-12 22:54 | 1 天 2 h 8 min | scoreboard 写口按 bank 拆分：0 拍、LUT −6003；candidate |
| m21-chipyard-047 | 已验证 | 2026-12-13 20:36 | 2026-12-13 09:07 | 11 h 29 min | MEM 辅助读口去对齐门：canonical 同 flow +0.011；0 拍 |
| m21-testcases-016 | 已验证 | 2026-12-13 20:00 | 2026-12-13 18:59 | 1 h 1 min | fuzz 上板：30/30、60 次板跑、1 次编程 |
| m21-chipyard-046 | 已验证 | 2026-12-13 09:12 | 2026-12-13 02:49 | 6 h 23 min | auxCaptured 切段：100M −2.960→−1.188；0 拍 |
| m21-chipyard-037 | 已验证 | 2026-12-13 02:42 | 2026-12-12 22:53 | 3 h 49 min | WB 入队 A/B：Explore +0.808 ns；剩余 2.1 ns 属结构 |
| m21-chipyard-044 | 已验证 | 2026-12-12 22:48 | 2026-12-12 18:47 | 4 h 1 min | kill 改 WB 边界 + ipPlus4：p1 锥切除；candidate WNS −2.960 |
| m21-chipyard-043 | 已验证 | 2026-12-12 18:28 | 2026-12-12 17:57 | 31 min | wuqing config 拆到 WuqingConfigs；DadaoConfigs 去 79 行 |
| m21-chipyard-039 | 已验证 | 2026-12-12 17:55 | 2026-12-12 10:22 | 7 h 33 min | 合法性/FP 译码上移：100M −2.705→−1.734；dst0 族 98→0 |
| m21-chipyard-038 | 已验证 | 2026-12-12 10:15 | 2026-12-12 05:48 | 4 h 27 min | mdu/fpSlow CE 锥：100M −3.729→−2.705；47→0 |
| m21-chipyard-036 | 已验证 | 2026-12-12 05:46 | 2026-12-12 02:27 | 3 h 19 min | ID 第二拍：275 全 +1；WNS −3.729；g6 消失、新 worst mdu/fpSlow |
| m21-chipyard-035 | 已验证 | 2026-12-12 02:22 | 2026-12-11 23:10 | 3 h 12 min | mcFlush 误挂接受门修复：100M −4.189→−3.656；ras→ntag 9.841 |
| m21-testcases-015 | 已验证 | 2026-12-12 02:18 | 2026-12-12 01:36 | 42 min | fuzz RTL 腿：30/30；两条 known-diff 窄口径 |
| m21-testcases-014 | 已验证 | 2026-12-12 01:35 | 2026-12-12 00:51 | 44 min | fuzz gem5 腿：50/50；known-diff 复用；timing CPU |
| m21-testcases-013 | 已验证 | 2026-12-12 00:41 | 2026-12-12 00:18 | 23 min | fuzz 覆盖报表：263 op/18 规则；先报表后门控 |
| m21-testcases-012 | 已验证 | 2026-12-12 00:15 | 2026-12-11 23:41 | 34 min | fuzz trap-mode：六类各 12；IDL↔QEMU 72/72；E2 折叠 |
| m21-testcases-011 | 已验证 | 2026-12-11 23:36 | 2026-12-11 22:49 | 47 min | fuzz QEMU 腿：100/100；known-diff 窄口径；workdir 成功即删 |
| m21-chipyard-034 | 已验证 | 2026-12-11 23:04 | 2026-12-11 18:57 | 4 h 7 min | RAS 读口收敛：100M −5.303→−4.189；ras→ntag 14.756→13.297 |
| m21-testcases-010 | 已验证 | 2026-12-11 22:38 | 2026-12-11 22:24 | 14 min | fuzz IDL 腿 + 逐指令差分：100 例/316 条；确定性 100/100 |
| m21-testcases-009 | 已验证 | 2026-12-11 22:16 | 2026-12-11 21:57 | 19 min | fuzz 布局 + `swym 0` 收缩：10/10；256 槽→1 |
| m21-testcases-008 | 已验证 | 2026-12-11 21:52 | 2026-12-11 21:27 | 25 min | fuzz 规则派生 + 骨架：263 op/18 规则；1000 反查 0 失败 |
| m21-gem5-018 | 已验证 | 2026-12-11 18:45 | 2026-12-11 18:34 | 11 min | gem5 changelog 回填 m21-gem5-001..015：M21 节 17 条 |
| m21-fpga-001 | 已验证 | 2026-12-11 16:05 | 2026-12-11 08:22 | 7 h 43 min | wuqing 上板 + tdd/inst：板上 275/275、01 册 38/38；板锁下沉 |
| m21-gem5-017 | 已验证 | 2026-12-11 13:40 | 2026-12-11 11:11 | 2 h 29 min | SE fork/exec 内存模型：vfork 85s OOM → 2s；execmem 8 轮；331/0 |
| m21-gem5-016 | 已验证 | 2026-12-11 11:05 | 2026-12-11 08:22 | 2 h 43 min | SE ppoll/pselect6 + linkat：libc 330/0；三引擎探针 31 行一致 |
| m21-chipyard-032 | 已验证 | 2026-12-11 08:23 | 2026-12-11 04:50 | 3 h 33 min | wuqing 周期标定 + 50/100 MHz：S12–S18；50 MHz WNS +0.645；比值中位 0.558 |
| m21-chipyard-031 | 已验证 | 2026-12-11 04:50 | 2026-12-10 22:55 | 5 h 55 min | wuqing 功能对拍：275/275、01 册 38/38、trace 40/40；修 ⑱–㉚ |
| m21-chipyard-030 | 已验证 | 2026-12-10 22:54 | 2026-12-10 18:10 | 4 h 44 min | wuqing FPU + 多周期 scoreboard：189/0、176 定向；seq 32 位回绕 |
| m21-chipyard-029 | 已验证 | 2026-12-10 17:30 | 2026-12-10 14:41 | 2 h 49 min | wuqing EX/MEM/WB + 访存 + 写回队列 + RAS + 精确异常：113/0；028 回归 6607/0 |
| m21-chipyard-028 | 已验证 | 2026-12-10 14:28 | 2026-12-10 12:12 | 2 h 16 min | wuqing 前端 F1/F2/IBuf + ID：263 译码、17613 checks；注入/还原 |
| m21-chipyard-027 | 已验证 | 2026-12-10 12:04 | 2026-12-10 11:06 | 58 min | wuqing generator 骨架 + 参数面 + 空流水线 + harness：111/111；harness 504/0 |
| m21-gem5-015 | 已验证 | 2026-12-10 09:59 | 2026-12-10 07:26 | 2 h 33 min | Minor 4 宽度/limit=1：S2 PASS；275×3；SE 308/328；注入 width2 FAIL |
| m21-chipyard-024 | 已验证 | 2026-12-10 07:24 | 2026-12-10 07:07 | 17 min | wuqing 微架构规格（282 行；F1–WB、W1–W13、Rocket 对应、S1–S18 同源表；S2 Minor 宽度待 015） |
| m21-testcases-007 | 已验证 | 2026-12-09 23:37 | 2026-12-09 23:11 | 26 min | `signature.py fault_name` 收缩：探针 15/15；2 调用方走 classify_exit |
| m21-testcases-005 | 已验证 | 2026-12-09 23:10 | 2026-12-09 22:51 | 19 min | 剩余 4 站 FAULT_CODES/FAULT_NAMES：探针 111/111；picolibc 代表集 17+3 |
| m21-gem5-014 | 已验证 | 2026-12-09 22:46 | 2026-12-09 21:41 | 1 h 5 min | FS semihosting 写方向：writesGuestMemory + SyscallRetry；275×3 全绿；注入 226/228 |
| m21-testcases-006 | 已验证 | 2026-12-09 22:44 | 2026-12-09 21:41 | 1 h 3 min | ISS255 容纳 gem5 guest SIGBUS 7：flockfile-list known-fail；337 known-fail 5=5 |
| m21-gem5-013 | 已验证 | 2026-12-09 21:38 | 2026-12-09 20:37 | 1 h 1 min | SE 未对齐 MALIGN 投 SIGBUS/BUS_ADRALN；4 例 135/1、无 host panic；105/105 |
| m21-testcases-004 | 已验证 | 2026-12-09 20:58 | 2026-12-09 20:35 | 23 min | 其它 3 driver `FAULT_NAMES`：探针 69/69；embench/llvm-ts A/B 零差异 |
| m21-gem5-012 | 已验证 | 2026-12-09 20:34 | 2026-12-09 19:26 | 1 h 8 min | Minor SE `statvfs`：syscallRetry 等 pending store；337 308/8/5/16（仅 statvfs fail→pass） |
| m21-testcases-003 | 已验证 | 2026-12-09 19:57 | 2026-12-09 19:20 | 37 min | libc driver `FAULT_NAMES`/`rc>128`：`popen` 141→signal 13；CFX 例保持；337 分类对照 |
| m21-gem5-011 | 已验证 | 2026-12-09 19:16 | 2026-12-09 17:45 | 1 h 31 min | Minor LR/SC 走 LSQ：`atomic_rmw` 120 B；275 镜像三 CPU 各 275/275（196 sig0=0） |
| m21-gem5-008 | 已验证 | 2026-12-09 17:58 | 2026-12-09 15:16 | 2 h 42 min | Minor SE：libc 307/9/1/20、llvm 20/10、embench 24/14、ansibench 0/6；7 条 issue 已落账 |
| m21-gem5-010 | 已验证 | 2026-12-09 17:42 | 2026-12-09 15:56 | 1 h 46 min | Minor FS semihosting pending-store overlay：196 sig0→0、274/275；atomic/timing 275/275 |
| m21-gem5-009 | 已验证 | 2026-12-09 15:48 | 2026-12-09 15:15 | 33 min | Minor FS 275 镜像：78 pass/197 fail（196 sig0 根因 semihosting store 可见性；1 atomic_rmw） |
| m21-gem5-004 | 已验证 | 2026-12-09 15:11 | 2026-12-09 14:43 | 28 min | Minor 周期表分层：访存 C/D/E 表值=0、非访存 1.00；minor-memory-zero 机械断言；比值无阈值 |
| m21-gem5-007 | 已验证 | 2026-12-09 14:42 | 2026-12-09 13:44 | 58 min | `escape` CFXESC trace 投影：快照全部 Tiny cfx；pos370/478 与 IDL 全同 |
| m21-testcases-002 | 已验证 | 2026-12-09 14:14 | 2026-12-09 13:15 | 59 min | MemRAS 故障基址初始化：四侧 `dst/val/info` 全等、`ldm` 值可比（case-ledger 重生成） |
| m21-gem5-006 | 已验证 | 2026-12-09 13:41 | 2026-12-09 12:17 | 1 h 24 min | `ret` D4b/MemRAS：Minor 走 LSQ；app 410=410、完整 PC 序列一致（RTL/Atomic 对、Minor 错） |
| m21-chipyard-026 | 已验证 | 2026-12-09 13:15 | 2026-12-09 12:45 | 30 min | RTL `ldm/stm` CFXMEM：逐元素预检 + `info`=首个失败元素地址；RTL aligned（ldm 值比较交 testcases-002） |
| m21-gem5-005 | 已验证 | 2026-12-09 12:17 | 2026-12-09 10:52 | 1 h 25 min | `ldm/stm` CFXMEM 判定：gem5 对、RTL 错（info=首个失败元素地址）；gem5 0 改，RTL 交 026 |
| m21-gem5-003 | 已验证 | 2026-12-09 10:46 | 2026-12-09 08:04 | 2 h 42 min | Minor 逐指令 trace + 22/26 FS PASS（4 KNOWN-DIFF/3 根因）+ SE 26/26；137 checks |
| m21-gem5-002 | 已验证 | 2026-12-09 08:07 | 2026-12-09 07:20 | 47 min | DadaoMinorCPU/DadaoFsMinorCPU + `mem_mode` 接线 + BP off（3 个通用 minor 预测开关补丁；series 113） |
| m21-chipyard-025 | 已验证 | 2026-12-09 07:20 | 2026-12-08 21:54 | 9 h 26 min | wuming RTL 逐指令 trace producer（影子 RF；exc/val 三侧交叉验证；+16384 FF/+0 BRAM） |
| m21-gem5-001 | 已验证 | 2026-12-09 07:17 | 2026-12-08 21:54 | 9 h 23 min | 两阶段访存 + `ldm/stm` 宏操作 + 开关/清零钩子（默认 off；F1–F3 已收） |
| m21-testcases-001 | 已验证 | 2026-12-08 22:27 | 2026-12-08 21:54 | 33 min | 随机差分调研：IDL=语义 golden、wuming RTL=参考；结构化随机 + `swym 0` 收缩；18 条规则逐条溯源 |
| m21-chipyard-023 | 已验证 | 2026-12-07 18:51 | 2026-12-07 06:36 | 12 h 15 min | 合并实测：100M **−1.569**（未达标，较 046 退 0.483；post-place −1.067）、50M **+3.165**；`qHead→memData` 63 |
| m21-chipyard-022 | 已验证 | 2026-12-07 16:00 | 2026-12-07 05:53 | 10 h 7 min | 入口帧影子自由运行 + `escape` 用 `sDec` 寄存合法性：100M −0.868、50M +2.998；本族 54→0 |
| m21-chipyard-021 | 已验证 | 2026-12-07 13:20 | 2026-12-07 01:30 | 11 h 50 min | semihost 第三操作数 `sDec`→`sExec`（删 `readCLat`）：100M −0.712、50M +2.981；`qHead→memData` 19→0 |
| m21-chipyard-020 | 已验证 | 2026-12-07 06:35 | 2026-12-07 01:19 | 5 h 16 min | `curCfx→pfBeatV/CE` 78→0；post-place +0.251；50M +2.908；总账 −1.086（qHead/entryPrev 顶上） |
| m21-chipyard-018 | 已验证 | 2026-12-07 01:29 | 2026-12-06 19:34 | 5 h 55 min | 合入后族表：curCfx→pfBeatV/CE 52、qHead→memData 22、nextBeatHigh/CE 17；只读 |
| m21-chipyard-019 | 已验证 | 2026-12-07 01:26 | 2026-12-06 20:57 | 4 h 29 min | 合并实测：100M −0.960（worst qHead→memData）、50M +2.498；主族 curCfx→pfBeatV/CE |
| m21-chipyard-014 | 已验证 | 2026-12-06 23:46 | 2026-12-06 11:28 | 12 h 18 min | 前端控制族：CE 0/100；B Default place −1.831、50M +2.420；合并补丁功能 57/58 |
| m21-chipyard-015 | 已验证 | 2026-12-06 20:49 | 2026-12-06 11:28 | 9 h 21 min | 数据通路族：nextBeat 3→0/100、100M −1.877→−0.838、50M +2.357 |
| m21-chipyard-017 | 已验证 | 2026-12-06 18:22 | 2026-12-06 11:48 | 6 h 34 min | 入口 +1 拍/先 mask：入口族 51/22/10/4→0；50M +2.535；主族交 038/039 |
| m21-chipyard-013 | 已验证 | 2026-12-06 16:31 | 2026-12-05 09:05 | 1 天 7 h 26 min | v9 控制转移拍重排（功能/周期；pre-030 100M −0.702 参考，最终 timing 交 038/039/041） |
| m21-chipyard-016 | 已验证 | 2026-12-06 12:04 | 2026-12-06 11:38 | 26 min | 异常/中断入口 10ns 分析：A 后主族 asyncIntrMask/trapNum（21 级、route 87.6%）；C1–C5 交接 |
| m21-chipyard-012 | 已验证 | 2026-12-05 06:18 | 2026-12-04 13:08 | 17 h 10 min | 100 MHz 第三刀：50 **+2.280**、100 **−3.142**（差 3.142，锥到 `qBeat→nextBeatReg`）；扇出是 runtimeoptimized 造成 |
| m21-chipyard-011 | 已验证 | 2026-12-04 13:00 | 2026-12-03 20:31 | 16 h 29 min | 100 MHz 两刀：50 MHz **+1.627**；100 MHz **−3.455**（未达标，缺口 3.455，锥在 stm 打包读口） |
| m21-chipyard-010 | 已验证 | 2026-12-03 12:05 | 2026-12-02 23:56 | 12 h 9 min | **负结论·不合并**：写回 mux 压平无时序收益（50 MHz −0.058、100 MHz −0.372、LUT +374），瓶颈在扇出/布局 |
| m21-chipyard-009 | 已验证 | 2026-12-03 01:05 | 2026-12-02 08:29 | 16 h 36 min | fpSlow rounder split=2：50 MHz +0.147（TNS 0）、100 MHz −7.702；fpSlow 锥离开 top-100 |
| m21-chipyard-008 | 已验证 | 2026-12-02 09:04 | 2026-12-02 05:39 | 3 h 25 min | 译码/操作数读切段：100 MHz −13.991→−10.590、50 MHz −0.636；取指/异常锥离开 top-100 |
| m21-chipyard-007 | 已验证 | 2026-12-02 05:40 | 2026-12-01 21:43 | 7 h 57 min | 写回级寄存：100 MHz −15.631→−13.991、50 MHz −4.920；写回锥离开 top-100 |
| m21-chipyard-006 | 已验证 | 2026-11-30 19:46 | 2026-11-30 11:59 | 7 h 47 min | 整数乘 5 级 DSP48（mul 6 拍）；100 MHz −14.682（+6.28），DSP 74→38 |
| m21-chipyard-005 | 已验证 | 2026-11-30 12:36 | 2026-11-30 06:31 | 6 h 5 min | 转换/缩放 4 级（2→5 拍）；100 MHz −20.965（改善 4.1 ns），余整数乘写回锥 |
| m21-chipyard-004 | 已验证 | 2026-11-30 07:55 | 2026-11-29 23:02 | 8 h 53 min | 比较/最小最大保单拍；转换/缩放 2 拍 MCP（后被 012 改切段）；100 MHz −25.059 |
| m21-chipyard-003 | 已验证 | 2026-11-29 21:36 | 2026-11-29 15:56 | 5 h 40 min | FP 加减/乘 6 级（7 拍）、FMA 9 级（10 拍）；100 MHz −26.9 ns，余 rf 读地址锥 |
| m21-chipyard-002 | 已验证 | 2026-11-29 15:56 | 2026-11-29 10:10 | 5 h 46 min | FP FMA 切 7 段（ftfma 8 拍）；100/50 MHz 仍未达，余 FP 加减 56–58 ns |
| m21-chipyard-001 | 已验证 | 2026-11-29 10:45 | 2026-11-29 07:22 | 3 h 23 min | `div/rem` 迭代移位减：9/17/33/65 拍；WNS −142.8→−43.1 ns，LUT −13% |

## 3 终局证据

| 套件 | 结果 |
| --- | --- |
| wuqing 50 MHz 上板（`m21-fpga-002`） | `tdd/inst` **275/275** + fuzz **30/30**（repeat 2 共 60 次 DONE）；签名 == QEMU/golden；bit 8,772,979 B md5 `315904f0144420750c728e210790656e`、payload `25614c33703a`（11 次编程，attempts 全 1，`01-load-store` 38 为子集不重复计数） |
| wuqing 50 MHz 综合（`m21-fpga-002`） | WNS `+2.215` / TNS `0.000` / failing `0/172775` / LUT `94064` / FF `62726` / BRAM36 `64`（tile `68`）/ DSP `38`（只记录，不作目标；100 MHz 不作目标） |
| wuqing 最终结构周期（`m21-chipyard-060`/`062`） | 275 镜像、537679 解码指令、总 span 3507716、平均 CPI≈6.524（记录值非阈值）；S5–S18 与 `docs/core-wuqing-cycle-model.md` 一致；`WuqingTinyTraceConfig` 逐字段 trace 40/40、275/275 签名 vs wuming golden |
| gem5 Minor 功能/完整度 | FS 275 镜像 Minor/Atomic/Timing 各 **275/275**（`m21-gem5-019` 等回归）；SE libc **330/0**（`m21-gem5-016`）；`forkprobe` **59/59** + `execmem ok`（`m21-gem5-024`）；三 CPU 信号帧 2376/2248/2080 对齐（`m21-gem5-021`/`025`） |
| testcases 收口 | fuzz：IDL 100/100、QEMU 100/100、gem5 50/50、RTL 30/30、板上 30/30（60 次 DONE）；libc 337 例 `pass=335 / known-fail=2 / blocked=0`（`m21-testcases-019`）；musl 几何 `ucontext=2248 / mcontext_t=2080 / sigframe=2248`（`m21-testcases-021`） |
| L1 `make check` | **PASS**（2026-12-16 14:39，`repository checks (L1): PASS`，EXIT 0）；`check-archive` rc=0、`check-archive --self-test` 14/14、`check-milestones-fresh` / `check-issues` / `check-knowledge-refs` / `check-manifests-guard` / `check-task-number-refs` 全部 rc=0 |
| L3 `make check-full` / `check-milestone` | 未重跑；最近报告 2026-12-10T202319Z 属 M20 收口，缺新增成员 `inst:gem5-fs-minor` / `arch:gem5-fs-minor` / `linux:k6-interactive`，`check-l3-report` FAIL |

## 4 MEMORY 摘录（M21 时期）

| 项目 | 状态 |
| --- | --- |
| M21 定位 | **流水线**：gem5 Minor + rtl-wuqing；以清晰流水线划分为目标，100 MHz 不作目标（50 MHz 为最终上板目标） |
| M21 收口 | 107 任务全部「已验证」；`issues-m21.yaml` 26 条全部 closed（`closed_in: M21`）；open issue 0 |
| wuqing 流水线 | Rocket 化五级流水线（s0/s1/s2+fq+IBuf、ID/EX 主干、MEM 拆分、WB 唯一提交点+wbq、Gewu MCP、异步中断边界）；50 MHz WNS +2.215、LUT 94064/FF 62726/BRAM36 64/DSP 38；板上 275/275 + fuzz 30/30 |
| 周期模型 | 新册 `docs/core-wuqing-cycle-model.md`（S5–S18、结构偏置、275 镜像 537679 指令、263 id 逐 id 实测、CPI≈6.524）；`docs/core-wuqing-microarch.md` 保留结构/频率/同源表 |
| gem5 Minor | 单发射 width=1；`m21-gem5-015` 注：Minor width=1 使 `regression/raise-race` 落 180 s 超时（blocked，非 pass）；SE libc Minor 308 pass vs Atomic 328 pass 的 20 例差为既有 SE syscall/线程/内存池限制 |
| testcases | 随机指令流 fuzz 五腿（IDL/QEMU/gem5/RTL/board）；musl `signal.h` ucontext/mcontext ABI 修复；退出分类共享 `guest_signal_death`/`classify_exit` 收口 |
| 已知偏差/待裁定 | `WuqingMdu` FP 加减乘等待走 `fpDivLatency`（`fpAddMulLatency=9` 未使用），实测 ft 34/63；`gem5-minor-cycle-layering.md` 生成块 wuqing 文案待同步（见 `discussing.md`） |

## 5 指针

- 里程碑定义/达成：`.tao/knowledge/milestones-m21.md`（已随归档删除；历史见本目录）
- 里程碑回顾：本目录 `m21-retrospective.md`
- 关闭 issue 快照：本目录 `issues-closed.md`（26 条；`tools/infra/archive_issues.py --milestone M21 --verify` 可离线自检）
- 遗留台账：`.tao/knowledge/issues-m22.yaml`、`.tao/knowledge/discussing.md`
- 周期模型 / 微架构：`docs/core-wuqing-cycle-model.md`、`docs/core-wuqing-microarch.md`
- 归档规范与门控：`sdd/process/Process-04-里程碑归档规范.md`、`tools/infra/check_archive.py`
