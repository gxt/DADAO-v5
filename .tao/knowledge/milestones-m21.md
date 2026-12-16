# 项目里程碑

> **项目里程碑 = M21**（M21 台账的唯一断言；`check-milestones-fresh` 按本断言把任务号路由到本页）

> **本页只维护 M21 任务台账**：历史任务见 `.tao/archive/`；当前讨论/规划见 `.tao/knowledge/discussing.md`。

> **M21 定位（用户 2026-12-14 重定）**：**流水线**——gem5 Minor 与 rtl-wuqing 两条线；**本里程碑不再以 100 MHz 为目标**，以**清晰的流水线划分**为目标（借鉴 RocketChip 的流水线与结构设计重整 wuqing；拍数按实测重新判定；时序数据保留为记录）。M19 期间因频率/时序而做的任务迁入本册的历史记录保持。
> **迁入来源**：`.tao/archive/M19/README.md`（M19 已归档），任务编号保持 `m19-*` 不变（历史编号不迁移，台账按任务书 `**项目里程碑**` 字段路由）。
> **前置**：M19 的 FPGA-Tiny 流程/板上/资源实测结论。
> **重编号映射（用户 2026-12-07）**：原 `m19-chipyard-<旧号>` 改为 `m21-chipyard-<新号>`，按原号升序一一对应：005→001、007→002、008→003、010→004、012→005、014→006、016→007、017→008、018→009、020→010、023→011、026→012、029→013、038→014、039→015、040→016、041→017、044→018、045→019、046→020、047→021、048→022、049→023。交叉引用（任务书、台账、issue、组件 changelog、RTL 注释、工具注释）已同步。正文里若仍出现旧的三位号（如 `046`）是迁移前的任务号简写，按上表换算；新引用一律用 `m21-chipyard-0NN`。

本页分三张**任务表**，**表位置 = 任务状态**（不另设状态列）：

| 表 | 收录 | 列 |
| --- | --- | --- |
| 待开始（未开工） | 尚未派单的 `待开始` | `编号` / `预估时间` / `一句改动` |
| 进行中（已派单） | 已派单未合并：`待开始`（实现中）、`待验收`、`待返工` | `编号` / `派单时间` / `预估时间` / `一句改动` |
| 已验证 | `已验证` | `编号` / `完成时间` / `一句改动` |

## 待开始（未开工）

| 编号 | 预估时间 | 一句改动 |
| --- | --- | --- |

## 进行中（已派单：待开始 / 待验收 / 待返工）

| 编号 | 派单时间 | 预估时间 | 一句改动 |
| --- | --- | --- | --- |
| m21-chipyard-062 | 2026-12-16 13:33 | 4–8 h | wuqing 周期模型独立成册（docs/core-wuqing-cycle-model.md）与微架构规格修订 |

## 已验证

| 编号 | 完成时间 | 一句改动 |
| --- | --- | --- |
| m21-fpga-002 | 2026-12-16 12:33 | 50 MHz bit + 板上 275/275 + fuzz 30/30（50M WNS +2.215；bit md5 315904f0…） |
| m21-chipyard-060 | 2026-12-16 10:38 | 收尾断言/定向覆盖（fault52/arm6）、PipeHarness 退役与文档清理（022–025 关闭） |
| m21-chipyard-061 | 2026-12-16 07:36 | MDU 发射判定与 fpSlow 启动分拍（50M +2.401；目标族 0/100；0 拍） |
| m21-gem5-025 | 2026-12-16 07:17 | gem5 README 信号帧口径对齐（2376/2248/2080）与 CANCEL_GOT 记录 |
| m21-gem5-024 | 2026-12-16 06:57 | clone 激活前 holdFetch 修 SE Minor forkprobe/execmem ILLI（ISS-m21-026 关闭） |
| m21-gem5-023 | 2026-12-16 05:40 | pending-store 辅助收敛 + fieldTraceRetry（1319→1345 seq 连续；ISS-m21-016 关闭） |
| m21-gem5-022 | 2026-12-16 04:07 | IALIGN 覆盖与 SE/Vast 取指对齐检查（QEMU/RTL/gem5 对拍；ISS-m21-015 关闭） |
| m21-gem5-021 | 2026-12-16 02:52 | Minor 信号投递/SE 信号帧修复（三例 QEMU/gem5 三 CPU 一致；ISS-m21-014 关闭） |
| m21-testcases-021 | 2026-12-16 01:00 | musl sigframe 探针与 2048 几何断言更新（2248/168/2080/2048/680；K5 41/41） |
| m21-gem5-020 | 2026-12-16 00:52 | Minor 激活线程集：string_memcpy n1/n64 1.00×、probe-spin 1.01×、IntMM 1.02×（ISS-m21-009 关闭） |
| m21-testcases-020 | 2026-12-16 00:40 | 剩余 4 处退出分类内嵌收口（共享 classify_guest_exit；A/B 54,540 格零差异） |
| m21-testcases-019 | 2026-12-16 00:19 | musl ucontext/mcontext ABI 类型修复（api/main PASS；337 pass 334→335 blocked 1→0） |
| m21-chipyard-058 | 2026-12-15 23:59 | MEM 辅助读口寄存边界（50M 旧族 100→0；100M 5→0；S18=(1,6,3)） |
| m21-testcases-018 | 2026-12-15 23:37 | guest_signal_death/classify_exit 与 4 driver 合并（DRY；A/B 18,187 格零差异） |
| m21-gem5-019 | 2026-12-15 23:17 | Minor-SE 半主机 pending-store 读/写 overlay（ISS-m21-021 关闭；FS275×3 零回归） |
| m21-testcases-017 | 2026-12-15 23:17 | gem5 SE signal 日志接入 judge（ISS-m21-018 关闭；0x8F→signal 15） |
| m21-chipyard-056 | 2026-12-15 20:41 | 新结构综合记录与结构判据：50M +1.832；50/100M 长锥已登记（非通过） |
| m21-chipyard-055 | 2026-12-15 18:29 | 新结构周期重标与参数回写（S5–S18/275 新实测；sdd 不改） |
| m21-chipyard-054 | 2026-12-15 17:43 | Gewu 复用接入+架构写/异常迁 WB+异步中断边界（Gewu/wuming/sdd 零改） |
| m21-chipyard-053 | 2026-12-15 15:08 | WB 唯一提交点/wbq 写口缓冲/MDU 统一写回（seq kill/drop、FCSR WB 提交；周期记录） |
| m21-chipyard-052 | 2026-12-15 13:18 | MEM 拆分为单次访存/迭代器/异常汇总（退 046；窄元素打包 1.08–1.19×） |
| m21-chipyard-051 | 2026-12-15 11:55 | ID/EX 主干与冒险 Rocket 化：ID 单拍/第三源读拍/三档前推/scoreboard WB/MEM 重定向 |
| m21-chipyard-057 | 2026-12-15 08:36 | wuqing 规格按 Gewu 复用接口对齐（组合读/寄存提交/单口/intr；T1 修订） |
| m21-chipyard-050 | 2026-12-15 08:25 | 前端按 Rocket 重整：s0/s1/s2 + fq + IBuf（275/40 零差；span 记录） |
| m21-chipyard-049 | 2026-12-14 23:07 | Rocket 流水线规格重整：五段/前推/冒险/wbq/MDU/Gewu MCP/异步中断（T1） |
| m21-chipyard-041 | 2026-12-14 19:35 | RegFile 写口按 bank 拆分（0 拍；结构整改；candidate −0.220） |
| m21-chipyard-048 | 2026-12-14 10:28 | 杀停改 wbq tag：M19 flow +0.054；杀停族 96→0 |
| m21-chipyard-042 | 2026-12-14 04:50 | RAS entries 写口按槽拆分：0 拍、LUT −10214；M19 flow −0.245 |
| m21-chipyard-040 | 2026-12-14 01:02 | scoreboard 写口按 bank 拆分：0 拍、LUT −6003；candidate |
| m21-chipyard-047 | 2026-12-13 20:36 | MEM 辅助读口去对齐门：canonical 同 flow +0.011；0 拍 |
| m21-testcases-016 | 2026-12-13 20:00 | fuzz 上板：30/30、60 次板跑、1 次编程 |
| m21-chipyard-046 | 2026-12-13 09:12 | auxCaptured 切段：100M −2.960→−1.188；0 拍 |
| m21-chipyard-037 | 2026-12-13 02:42 | WB 入队 A/B：Explore +0.808 ns；剩余 2.1 ns 属结构 |
| m21-chipyard-044 | 2026-12-12 22:48 | kill 改 WB 边界 + ipPlus4：p1 锥切除；candidate WNS −2.960 |
| m21-chipyard-043 | 2026-12-12 18:28 | wuqing config 拆到 WuqingConfigs；DadaoConfigs 去 79 行 |
| m21-chipyard-039 | 2026-12-12 17:55 | 合法性/FP 译码上移：100M −2.705→−1.734；dst0 族 98→0 |
| m21-chipyard-038 | 2026-12-12 10:15 | mdu/fpSlow CE 锥：100M −3.729→−2.705；47→0 |
| m21-chipyard-036 | 2026-12-12 05:46 | ID 第二拍：275 全 +1；WNS −3.729；g6 消失、新 worst mdu/fpSlow |
| m21-chipyard-035 | 2026-12-12 02:22 | mcFlush 误挂接受门修复：100M −4.189→−3.656；ras→ntag 9.841 |
| m21-testcases-015 | 2026-12-12 02:18 | fuzz RTL 腿：30/30；两条 known-diff 窄口径 |
| m21-testcases-014 | 2026-12-12 01:35 | fuzz gem5 腿：50/50；known-diff 复用；timing CPU |
| m21-testcases-013 | 2026-12-12 00:41 | fuzz 覆盖报表：263 op/18 规则；先报表后门控 |
| m21-testcases-012 | 2026-12-12 00:15 | fuzz trap-mode：六类各 12；IDL↔QEMU 72/72；E2 折叠 |
| m21-testcases-011 | 2026-12-11 23:36 | fuzz QEMU 腿：100/100；known-diff 窄口径；workdir 成功即删 |
| m21-chipyard-034 | 2026-12-11 23:04 | RAS 读口收敛：100M −5.303→−4.189；ras→ntag 14.756→13.297 |
| m21-testcases-010 | 2026-12-11 22:38 | fuzz IDL 腿 + 逐指令差分：100 例/316 条；确定性 100/100 |
| m21-testcases-009 | 2026-12-11 22:16 | fuzz 布局 + `swym 0` 收缩：10/10；256 槽→1 |
| m21-testcases-008 | 2026-12-11 21:52 | fuzz 规则派生 + 骨架：263 op/18 规则；1000 反查 0 失败 |
| m21-gem5-018 | 2026-12-11 18:45 | gem5 changelog 回填 m21-gem5-001..015：M21 节 17 条 |
| m21-fpga-001 | 2026-12-11 16:05 | wuqing 上板 + tdd/inst：板上 275/275、01 册 38/38；板锁下沉 |
| m21-gem5-017 | 2026-12-11 13:40 | SE fork/exec 内存模型：vfork 85s OOM → 2s；execmem 8 轮；331/0 |
| m21-gem5-016 | 2026-12-11 11:05 | SE ppoll/pselect6 + linkat：libc 330/0；三引擎探针 31 行一致 |
| m21-chipyard-032 | 2026-12-11 08:23 | wuqing 周期标定 + 50/100 MHz：S12–S18；50 MHz WNS +0.645；比值中位 0.558 |
| m21-chipyard-031 | 2026-12-11 04:50 | wuqing 功能对拍：275/275、01 册 38/38、trace 40/40；修 ⑱–㉚ |
| m21-chipyard-030 | 2026-12-10 22:54 | wuqing FPU + 多周期 scoreboard：189/0、176 定向；seq 32 位回绕 |
| m21-chipyard-029 | 2026-12-10 17:30 | wuqing EX/MEM/WB + 访存 + 写回队列 + RAS + 精确异常：113/0；028 回归 6607/0 |
| m21-chipyard-028 | 2026-12-10 14:28 | wuqing 前端 F1/F2/IBuf + ID：263 译码、17613 checks；注入/还原 |
| m21-chipyard-027 | 2026-12-10 12:04 | wuqing generator 骨架 + 参数面 + 空流水线 + harness：111/111；harness 504/0 |
| m21-gem5-015 | 2026-12-10 09:59 | Minor 4 宽度/limit=1：S2 PASS；275×3；SE 308/328；注入 width2 FAIL |
| m21-chipyard-024 | 2026-12-10 07:24 | wuqing 微架构规格（282 行；F1–WB、W1–W13、Rocket 对应、S1–S18 同源表；S2 Minor 宽度待 015） |
| m21-testcases-007 | 2026-12-09 23:37 | `signature.py fault_name` 收缩：探针 15/15；2 调用方走 classify_exit |
| m21-testcases-005 | 2026-12-09 23:10 | 剩余 4 站 FAULT_CODES/FAULT_NAMES：探针 111/111；picolibc 代表集 17+3 |
| m21-gem5-014 | 2026-12-09 22:46 | FS semihosting 写方向：writesGuestMemory + SyscallRetry；275×3 全绿；注入 226/228 |
| m21-testcases-006 | 2026-12-09 22:44 | ISS255 容纳 gem5 guest SIGBUS 7：flockfile-list known-fail；337 known-fail 5=5 |
| m21-gem5-013 | 2026-12-09 21:38 | SE 未对齐 MALIGN 投 SIGBUS/BUS_ADRALN；4 例 135/1、无 host panic；105/105 |
| m21-testcases-004 | 2026-12-09 20:58 | 其它 3 driver `FAULT_NAMES`：探针 69/69；embench/llvm-ts A/B 零差异 |
| m21-gem5-012 | 2026-12-09 20:34 | Minor SE `statvfs`：syscallRetry 等 pending store；337 308/8/5/16（仅 statvfs fail→pass） |
| m21-testcases-003 | 2026-12-09 19:57 | libc driver `FAULT_NAMES`/`rc>128`：`popen` 141→signal 13；CFX 例保持；337 分类对照 |
| m21-gem5-011 | 2026-12-09 19:16 | Minor LR/SC 走 LSQ：`atomic_rmw` 120 B；275 镜像三 CPU 各 275/275（196 sig0=0） |
| m21-gem5-008 | 2026-12-09 17:58 | Minor SE：libc 307/9/1/20、llvm 20/10、embench 24/14、ansibench 0/6；7 条 issue 已落账 |
| m21-gem5-010 | 2026-12-09 17:42 | Minor FS semihosting pending-store overlay：196 sig0→0、274/275；atomic/timing 275/275 |
| m21-gem5-009 | 2026-12-09 15:48 | Minor FS 275 镜像：78 pass/197 fail（196 sig0 根因 semihosting store 可见性；1 atomic_rmw） |
| m21-gem5-004 | 2026-12-09 15:11 | Minor 周期表分层：访存 C/D/E 表值=0、非访存 1.00；minor-memory-zero 机械断言；比值无阈值 |
| m21-gem5-007 | 2026-12-09 14:42 | `escape` CFXESC trace 投影：快照全部 Tiny cfx；pos370/478 与 IDL 全同 |
| m21-testcases-002 | 2026-12-09 14:14 | MemRAS 故障基址初始化：四侧 `dst/val/info` 全等、`ldm` 值可比（case-ledger 重生成） |
| m21-gem5-006 | 2026-12-09 13:41 | `ret` D4b/MemRAS：Minor 走 LSQ；app 410=410、完整 PC 序列一致（RTL/Atomic 对、Minor 错） |
| m21-chipyard-026 | 2026-12-09 13:15 | RTL `ldm/stm` CFXMEM：逐元素预检 + `info`=首个失败元素地址；RTL aligned（ldm 值比较交 testcases-002） |
| m21-gem5-005 | 2026-12-09 12:17 | `ldm/stm` CFXMEM 判定：gem5 对、RTL 错（info=首个失败元素地址）；gem5 0 改，RTL 交 026 |
| m21-gem5-003 | 2026-12-09 10:46 | Minor 逐指令 trace + 22/26 FS PASS（4 KNOWN-DIFF/3 根因）+ SE 26/26；137 checks |
| m21-gem5-002 | 2026-12-09 08:07 | DadaoMinorCPU/DadaoFsMinorCPU + `mem_mode` 接线 + BP off（3 个通用 minor 预测开关补丁；series 113） |
| m21-chipyard-025 | 2026-12-09 07:20 | wuming RTL 逐指令 trace producer（影子 RF；exc/val 三侧交叉验证；+16384 FF/+0 BRAM） |
| m21-gem5-001 | 2026-12-09 07:17 | 两阶段访存 + `ldm/stm` 宏操作 + 开关/清零钩子（默认 off；F1–F3 已收） |
| m21-testcases-001 | 2026-12-08 22:27 | 随机差分调研：IDL=语义 golden、wuming RTL=参考；结构化随机 + `swym 0` 收缩；18 条规则逐条溯源 |
| m21-chipyard-023 | 2026-12-07 18:51 | 合并实测：100M **−1.569**（未达标，较 046 退 0.483；post-place −1.067）、50M **+3.165**；`qHead→memData` 63 |
| m21-chipyard-022 | 2026-12-07 16:00 | 入口帧影子自由运行 + `escape` 用 `sDec` 寄存合法性：100M −0.868、50M +2.998；本族 54→0 |
| m21-chipyard-021 | 2026-12-07 13:20 | semihost 第三操作数 `sDec`→`sExec`（删 `readCLat`）：100M −0.712、50M +2.981；`qHead→memData` 19→0 |
| m21-chipyard-020 | 2026-12-07 06:35 | `curCfx→pfBeatV/CE` 78→0；post-place +0.251；50M +2.908；总账 −1.086（qHead/entryPrev 顶上） |
| m21-chipyard-018 | 2026-12-07 01:29 | 合入后族表：curCfx→pfBeatV/CE 52、qHead→memData 22、nextBeatHigh/CE 17；只读 |
| m21-chipyard-019 | 2026-12-07 01:26 | 合并实测：100M −0.960（worst qHead→memData）、50M +2.498；主族 curCfx→pfBeatV/CE |
| m21-chipyard-014 | 2026-12-06 23:46 | 前端控制族：CE 0/100；B Default place −1.831、50M +2.420；合并补丁功能 57/58 |
| m21-chipyard-015 | 2026-12-06 20:49 | 数据通路族：nextBeat 3→0/100、100M −1.877→−0.838、50M +2.357 |
| m21-chipyard-017 | 2026-12-06 18:22 | 入口 +1 拍/先 mask：入口族 51/22/10/4→0；50M +2.535；主族交 038/039 |
| m21-chipyard-013 | 2026-12-06 16:31 | v9 控制转移拍重排（功能/周期；pre-030 100M −0.702 参考，最终 timing 交 038/039/041） |
| m21-chipyard-016 | 2026-12-06 12:04 | 异常/中断入口 10ns 分析：A 后主族 asyncIntrMask/trapNum（21 级、route 87.6%）；C1–C5 交接 |
| m21-chipyard-012 | 2026-12-05 06:18 | 100 MHz 第三刀：50 **+2.280**、100 **−3.142**（差 3.142，锥到 `qBeat→nextBeatReg`）；扇出是 runtimeoptimized 造成 |
| m21-chipyard-011 | 2026-12-04 13:00 | 100 MHz 两刀：50 MHz **+1.627**；100 MHz **−3.455**（未达标，缺口 3.455，锥在 stm 打包读口） |
| m21-chipyard-010 | 2026-12-03 12:05 | **负结论·不合并**：写回 mux 压平无时序收益（50 MHz −0.058、100 MHz −0.372、LUT +374），瓶颈在扇出/布局 |
| m21-chipyard-009 | 2026-12-03 01:05 | fpSlow rounder split=2：50 MHz +0.147（TNS 0）、100 MHz −7.702；fpSlow 锥离开 top-100 |
| m21-chipyard-008 | 2026-12-02 09:04 | 译码/操作数读切段：100 MHz −13.991→−10.590、50 MHz −0.636；取指/异常锥离开 top-100 |
| m21-chipyard-007 | 2026-12-02 05:40 | 写回级寄存：100 MHz −15.631→−13.991、50 MHz −4.920；写回锥离开 top-100 |
| m21-chipyard-006 | 2026-11-30 19:46 | 整数乘 5 级 DSP48（mul 6 拍）；100 MHz −14.682（+6.28），DSP 74→38 |
| m21-chipyard-005 | 2026-11-30 12:36 | 转换/缩放 4 级（2→5 拍）；100 MHz −20.965（改善 4.1 ns），余整数乘写回锥 |
| m21-chipyard-004 | 2026-11-30 07:55 | 比较/最小最大保单拍；转换/缩放 2 拍 MCP（后被 012 改切段）；100 MHz −25.059 |
| m21-chipyard-003 | 2026-11-29 21:36 | FP 加减/乘 6 级（7 拍）、FMA 9 级（10 拍）；100 MHz −26.9 ns，余 rf 读地址锥 |
| m21-chipyard-002 | 2026-11-29 15:56 | FP FMA 切 7 段（ftfma 8 拍）；100/50 MHz 仍未达，余 FP 加减 56–58 ns |
| m21-chipyard-001 | 2026-11-29 10:45 | `div/rem` 迭代移位减：9/17/33/65 拍；WNS −142.8→−43.1 ns，LUT −13% |
