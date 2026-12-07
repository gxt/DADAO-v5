# 项目里程碑

> **项目里程碑 = M19**（M19 台账的唯一断言；`check-milestones-fresh` 按本断言把任务号路由到本页；M12–M18、M20 各另有分册）

> **本页只维护 M19 任务台账**：历史任务见 `.tao/archive/`；当前讨论/规划见 `.tao/knowledge/discussing.md`。

> **M19 定位（用户 2026-11-20）**：**FPGA-Tiny**（Genesys2 `XC7K325T`，无 DDR、裸机）——先把 **Vivado 流程 + 板上签名流回传 + 真实周期/资源实测** 打通；**第一次只上 wuming**（wuqing 归 M20 之后的机型）。**FPGA-Vast 归「未立册方向」，不预留里程碑号**。
> **前置**：`m16-chipyard-010`（I-Cache）完成；Vivado 装在部分节点（用户 2026-11-20，`nodes.md` 更新后按 `remote.py status` 选机；版本须锁进 `manifests/`）。
> **收口判据（草案）**：板上跑通 `tests/inst` 代表例 ≥10 且签名流与 QEMU 逐字节相等；资源（LUT/FF/BRAM/DSP）与周期实测报告落盘并回喂 gem5 周期表。
> **后续（未拆，见 `discussing.md`）**：板上周期/资源实测与 gem5 对照；wuqing 上 Tiny 的排期；FPGA-Vast 的前置清单（未立册方向）。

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


## 已验证

| 编号 | 完成时间 | 一句改动 |
| --- | --- | --- |
| m19-chipyard-049 | 2026-12-07 18:51 | 合并实测：100M **−1.569**（未达标，较 046 退 0.483；post-place −1.067）、50M **+3.165**；`qHead→memData` 63 |
| m19-chipyard-048 | 2026-12-07 16:00 | 入口帧影子自由运行 + `escape` 用 `sDec` 寄存合法性：100M −0.868、50M +2.998；本族 54→0 |
| m19-chipyard-047 | 2026-12-07 13:20 | semihost 第三操作数 `sDec`→`sExec`（删 `readCLat`）：100M −0.712、50M +2.981；`qHead→memData` 19→0 |
| m19-chipyard-050 | 2026-12-07 11:53 | cfx 窄字段自然位宽（FF −906/LUT −2540）；`entryPrevCfxR` 族 54→0；100M −1.289、50M +2.072 |
| m19-chipyard-046 | 2026-12-07 06:35 | `curCfx→pfBeatV/CE` 78→0；post-place +0.251；50M +2.908；总账 −1.086（qHead/entryPrev 顶上） |
| m19-chipyard-044 | 2026-12-07 01:29 | 合入后族表：curCfx→pfBeatV/CE 52、qHead→memData 22、nextBeatHigh/CE 17；只读 |
| m19-chipyard-045 | 2026-12-07 01:26 | 合并实测：100M −0.960（worst qHead→memData）、50M +2.498；主族 curCfx→pfBeatV/CE |
| m19-chipyard-043 | 2026-12-07 01:02 | 窗口注入 testbench 55/55；异步 +1 不实施（Tiny 无异步端口）；func58/arch/hmon 全绿 |
| m19-chipyard-038 | 2026-12-06 23:46 | 前端控制族：CE 0/100；B Default place −1.831、50M +2.420；合并补丁功能 57/58 |
| m19-chipyard-039 | 2026-12-06 20:49 | 数据通路族：nextBeat 3→0/100、100M −1.877→−0.838、50M +2.357 |
| m19-chipyard-042 | 2026-12-06 19:45 | cfxtrap 挂起引入=030（删 semihosting 短路）；用例回写 hmon mask（4→5 检查点）；板级单例+rearm 275/275；ISS-m19-008 关闭 |
| m19-chipyard-041 | 2026-12-06 18:22 | 入口 +1 拍/先 mask：入口族 51/22/10/4→0；50M +2.535；主族交 038/039 |
| m19-chipyard-029 | 2026-12-06 16:31 | v9 控制转移拍重排（功能/周期；pre-030 100M −0.702 参考，最终 timing 交 038/039/041） |
| m19-chipyard-040 | 2026-12-06 12:04 | 异常/中断入口 10ns 分析：A 后主族 asyncIntrMask/trapNum（21 级、route 87.6%）；C1–C5 交接 |
| m19-fpga-037 | 2026-12-06 02:51 | fread 3600 s 预算 PASS（3469.5 s）；1800 s 未完成但持续推进；repeat 可降到 1000–1500 |
| m19-fpga-015 | 2026-12-06 01:07 | 全量 275：rearm 275/275（036 新 bit）；12 例 ENV 全转 PASS，22.2 min |
| m19-chipyard-036 | 2026-12-05 23:58 | rearm 恢复 RF/cfx 复位态；rearm 全量 275/275，新 bit bdbf4941、BootROM b7bbee6e |
| m19-chipyard-035 | 2026-12-05 19:42 | rearm 链挂死根因=RegRAS 泄漏（每例 3 帧）；re-arm 加 `rd2ra` 清 RACNT；40 例链 40/40 |
| m19-fpga-033 | 2026-12-05 17:42 | 板级 13 例定位：6 例专属 5 PASS+raise SLOW；rearm 链 19 例必挂（交 035）；慢例 6/7 预算过 |
| m19-fpga-034 | 2026-12-05 15:52 | 50 MHz bitstream 重建：WNS +2.075、md5 `cd7cc68f…`（含 030/026） |
| m19-gem5-032 | 2026-12-05 15:50 | gem5 5 例均 slow（0.93–2.05B 指令），无 gem5 缺陷；按指令数给预算 |
| m19-testcases-031 | 2026-12-05 15:44 | gem5 补跑 3 例：long-long-int/memcpy-1 慢而完成，atexit gem5 pass 但板级挂 |
| m19-fpga-014 | 2026-12-05 15:02 | picolibc 上板：197/197 判定（PASS 178/FAIL 0/TIMEOUT 13/NA 44）；EXIT_BLOCK 零值修复 |
| m19-chipyard-030 | 2026-12-05 13:59 | semihosting 单形态收敛：仿真也走 hmon→tohost；Vast direct 唯一例外 |
| m19-integ-008 | 2026-12-05 13:22 | `image_window` 200 KiB 贯通（profile/qemu/gem5/chipyard/板级 + 超窗真反例） |
| m19-infra-004 | 2026-12-05 11:12 | 共享 Tiny/Vast sim 重建 + 固件 md5 同步（Vast hex 回灌）；四方槽 5、306 checks |
| m19-idl-003 | 2026-12-05 11:00 | IDL 补 `SYS_GET_CMDLINE(0x15)`（串+长度，按合同 §3）；7 例越过启动 |
| m19-spec-010 | 2026-12-05 10:58 | `image_window` → 0x3_2000（200 KiB，窗口 +0x2000..+0x33FFF），版本不升 |
| m19-integ-005 | 2026-12-05 09:14 | QEMU/gem5 收紧 `cfxha==3` + IDL 同步；反向槽四方一致（chipyard 024 已收紧） |
| m19-qemu-004 | 2026-12-05 08:54 | 删 QEMU `ram_guard` 人工洞：主 SRAM 连续；写 0x38FF8/0x39000 正常 |
| m19-chipyard-022 | 2026-12-05 08:24 | TSI 环境符合：整帧写+tcdrain/清残留/余量校验/DESYNC rc=4；50 例 0 DESYNC、51 帧 0 丢字节 |
| m19-spec-009 | 2026-12-05 08:08 | `guard_lo` 改保留区（不做地址解码、访问按普通 SRAM；删除 CFXMEM 表述），版本不升 |
| m19-testcases-019 | 2026-12-05 07:23 | ee-vast 3 处 semihosting 改 `cfx_hmon`；tests/ 窗口内 trap 全为 hmon（0 残留） |
| m19-integ-004 | 2026-12-05 06:56 | linux/picolibc 的 semihosting 收口为 `cfx_hmon`（6 文件）；一般 trap 146 行保留 |
| m19-chipyard-026 | 2026-12-05 06:18 | 100 MHz 第三刀：50 **+2.280**、100 **−3.142**（差 3.142，锥到 `qBeat→nextBeatReg`）；扇出是 runtimeoptimized 造成 |
| m19-chipyard-025 | 2026-12-05 03:44 | 多放核 + settle + block dump：**5.15 s/例**（原 27.9）；50 +0.270 / 100 −3.634；45 例三方 45/45 |
| m19-fpga-016 | 2026-12-04 22:43 | `Board.make_dir` 去 `cd` 前缀（`mkdir -p`）；目录不存在不再 SetupError |
| m19-testcases-018 | 2026-12-04 22:42 | Tiny 动态堆方案 B：`__heap_end=0x38000`（spec guard_lo 边界）、sbrk 封顶、单 canary@0x39000 |
| m19-testcases-017 | 2026-12-04 22:29 | `trap_semihosting` 按形态收口（`DADAO_SEMIHOST_VIA_HMON`）；master 用例原样上板 5 槽 |
| m19-chipyard-027 | 2026-12-04 22:20 | RAS 读口收敛：`ra` 1 读 1 写，1025 网→0，LUT −1606；50 MHz +0.924（放置主导，交 026） |
| m19-chipyard-028 | 2026-12-04 21:55 | `uartpty*` 落 `DADAO_UARTPTY_DIR`（缺省 /tmp），根目录残留由 `check-dirs` 判 FAIL |
| m19-fpga-010 | 2026-12-04 21:42 | 新 semihosting bitstream（WNS **+0.819**，`b30943d3…`）+ 板级 5 槽 + inst 12/12 |
| m19-testcases-012 | 2026-12-04 21:21 | 签名数据收口核对：`--write` 幂等（无 diff），275 镜像/4700 槽；净变化逐条归因 |
| m19-integ-006 | 2026-12-04 21:17 | `tools/` 45 处 semihosting 收口为 cfx_hmon（35 文件）；fma/div 探针恢复退出 |
| m19-fpga-012 | 2026-12-04 18:34 | Embench 19 例上板 19/19；判据改为逐例 obs（result/correct/bss FNV），golden 变异可达 FAIL |
| m19-chipyard-024 | 2026-12-04 17:33 | FPGA semihosting 经 hmon 转发（`cfxha==3 && 0x3FF`，开关默认仿真短路）；50 MHz +0.309 / 100 MHz −6.922 |
| m19-fpga-013 | 2026-12-04 15:44 | ansibench 4 件 + 探针上板 6/6（5 PASS + clock probe KNOWN-DIFF）；修 SYS_CLOSE/ELAPSED/HEAPINFO 与输出块指针 |
| m19-fpga-011 | 2026-12-04 13:16 | 通用板级 app runner + 共享层；板上 3/3 + inst 4/4；PASS/FAIL/DESYNC/TIMEOUT 可证 |
| m19-chipyard-023 | 2026-12-04 13:00 | 100 MHz 两刀：50 MHz **+1.627**；100 MHz **−3.455**（未达标，缺口 3.455，锥在 stm 打包读口） |
| m19-testcases-015 | 2026-12-04 12:02 | 新增 `trap_semihosting`（5 槽，含两端边界）；四方一致；非 hmon 反向槽待 integ-005 |
| m19-fpga-009 | 2026-12-04 11:27 | 未过/未覆盖 14 例复跑 14/14 PASS（`st.o` 回 008 基线）；首轮 262 例已归档；全量推迟到里程碑前 |
| m19-testcases-016 | 2026-12-04 11:16 | tohost 客户端保存/恢复（1 条 4 B `jump` 保布局，64 B 私有暂存区，不碰 SP）；板上 5/5 |
| m19-testcases-014 | 2026-12-04 11:15 | semihosting 调用点收口为 `cfx_hmon`（`tests/` 49 文件；含 API 形态 `signature.py`），签名与基线一致 |
| m19-spec-008 | 2026-12-04 08:51 | FPGA 形态 `SYS_EXIT` 结果落定后可返回放核轮询；`MAILBOX` 撤销边沿；仿真形态不变 |
| m19-spec-007 | 2026-12-04 07:50 | semihosting 限定 `cfxha==3`；交付机制两形态（仿真短路/FPGA 经 hmon 四步） |
| m19-testcases-013 | 2026-12-04 07:31 | `trap_ciii_cfx` 删 semihosting 段（只测正常 trap）；四方 8 槽 PASS |
| m19-testcases-010 | 2026-12-04 03:49 | tohost 客户端改非 `call` 入口：`call_iiii/rrii_ra` 板上 exit 0、签名一致；ISS-549 关闭 |
| m19-integ-003 | 2026-12-04 02:09 | 四臂扫掠：**ExtraTimingOpt −6.385 最佳**（AltSpread −6.938；Explore/Default 2 h 超时） |
| m19-fpga-008 | 2026-12-03 23:58 | 全量 274 上板：271 通过 / 1 真差异（`ISS-551`）/ 2 已知红；2.90 h、DESYNC 0 |
| m19-testcases-011 | 2026-12-03 21:10 | 重生成 inst 签名数据：274 镜像/4688 槽；lds 段无关性已证 |
| m19-testcases-009 | 2026-12-03 20:50 | swym 高位 ILLI 路径复验（修复早在 testcases-001）；ISS-542 关闭 |
| m19-idl-002 | 2026-12-03 20:23 | 复验 trace 表偏移 `0x1F00`（代码已随 m20-integ-008 在位）；ISS-543 关闭 |
| m19-fpga-007 | 2026-12-03 20:06 | 板级批量 runner：16 例子集 16/16、37.6 s/例；FAIL 与 DESYNC 分流；全量估 2.86 h |
| m19-gem5-008 | 2026-12-03 20:03 | gem5 Tiny FS 装载写 VERSION/MAILBOX（payload→VERSION→低半→高半）；Vast/K0 不变 |
| m19-fpga-005 | 2026-12-03 18:05 | power 轮询 VERSION/MAILBOX 放核 + guest 侧 tohost semihosting（A）；BootROM 400 B |
| m19-fpga-006 | 2026-12-03 18:05 | 上板端到端：链路 10/10；A `SYS_WRITE0`/B `SYS_EXIT(3)`/C `ld.o`+签名 224 B 逐字节一致 |
| m19-chipyard-021 | 2026-12-03 14:07 | `+loadmem` 写 VERSION/MAILBOX（payload→VERSION→MAILBOX）；Vast 317 文件不变 |
| m19-fpga-004 | 2026-12-03 12:19 | UART 接线（Y23/Y20）+ bitstream WNS **+0.674**；真机脚本备好（板上待用户在場） |
| m19-chipyard-020 | 2026-12-03 12:05 | **负结论·不合并**：写回 mux 压平无时序收益（50 MHz −0.058、100 MHz −0.372、LUT +374），瓶颈在扇出/布局 |
| m19-qemu-003 | 2026-12-03 11:58 | QEMU Tiny 装载写 VERSION/MAILBOX（写序按 spec）；Vast/K0 不变 |
| m19-fpga-003 | 2026-12-03 11:30 | 50 MHz **+0.550**（AltSpread+Explore，0 failing）；确定性闭环；019 增量 +873 LUT；place 策略固化 |
| m19-gem5-007 | 2026-12-03 08:14 | swym 2+N 收口：compare_chipyard 代码、b6 注释、README 全部对齐 |
| m19-chipyard-019 | 2026-12-03 07:59 | Tiny FPGA 配置带出 `uart_tsi`（div=434）；仿真配置逐字节不变；综合增量转 fpga-003 |
| m19-gem5-006 | 2026-12-03 07:47 | swym 2+N 域外引用同步（isa.cc 注释 + 三个工具 45/45） |
| m19-gem5-005 | 2026-12-03 07:29 | gem5 行为层 `swymCycles` 2+N（探针 2/3/2049/4097）；契约与行为层对齐 |
| m19-spec-006 | 2026-12-03 07:04 | 周期契约定稿：写回 +2/非写回 +1/fpSlow +4；契约与 gem5 表重生成；ISS-546 关闭 |
| m19-testcases-008 | 2026-12-03 04:53 | 异常类 4 例进代表集（45→49 图）、双平台逐字节；ISS-547 关闭 |
| m19-fpga-002 | 2026-12-03 03:27 | Genesys2 板级构建：`fpga/` 落地、50 MHz Explore +0.024/0 failing、bitstream 5.23 MB、DRC 0 error |
| m19-chipyard-018 | 2026-12-03 01:05 | fpSlow rounder split=2：50 MHz +0.147（TNS 0）、100 MHz −7.702；fpSlow 锥离开 top-100 |
| m19-chipyard-017 | 2026-12-02 09:04 | 译码/操作数读切段：100 MHz −13.991→−10.590、50 MHz −0.636；取指/异常锥离开 top-100 |
| m19-chipyard-016 | 2026-12-02 05:40 | 写回级寄存：100 MHz −15.631→−13.991、50 MHz −4.920；写回锥离开 top-100 |
| m19-infra-003 | 2026-12-02 00:38 | 宿主工具：大端 + semihosting 25 服务 + SRAM 白名单 + mock/UART 传输（零 fesvr 补丁） |
| m19-chipyard-015 | 2026-12-02 00:23 | Tiny 去 atomics/CLINT/PLIC：LUT −1201/−1363、FF −786；Vast 不动 |
| m19-spec-005 | 2026-12-02 00:04 | 冻结 tohost/fromhost（0x110/0x118）+ 参数块 0x140、device 0xFF 大端协议；MAILBOX 迁 0x100 |
| m19-spec-004 | 2026-12-01 22:50 | 冻结握手：magic `0xDADA00000000ADAD`、VERSION 8B、无限等待、TSI 只读写 SRAM |
| m19-chipyard-006 | 2026-12-01 19:25 | 移除 Tiny L2：BRAM 200→68、LUT −7K；ldm/stm 各 −9 拍；WNS 不变 |
| m19-integ-002 | 2026-12-01 18:00 | canonical：50 MHz −5.293 / 100 MHz −14.852；三节点就绪、载荷 453 项校验 |
| m19-chipyard-013 | 2026-12-01 12:10 | bank 专用端口 + 特殊 0 号外移：LUT −19%，WNS 基本不变；锥转向 nextBeat |
| m19-chipyard-014 | 2026-11-30 19:46 | 整数乘 5 级 DSP48（mul 6 拍）；100 MHz −14.682（+6.28），DSP 74→38 |
| m19-chipyard-012 | 2026-11-30 12:36 | 转换/缩放 4 级（2→5 拍）；100 MHz −20.965（改善 4.1 ns），余整数乘写回锥 |
| m19-chipyard-010 | 2026-11-30 07:55 | 比较/最小最大保单拍；转换/缩放 2 拍 MCP（后被 012 改切段）；100 MHz −25.059 |
| m19-chipyard-011 | 2026-11-30 06:53 | 端口只换 1.2–1.7 ns（B 最优：+1.745/−5247 LUT）；真锥 FCSR+fp_scale |
| m19-chipyard-009 | 2026-11-30 01:28 | 三读 18/双写 7/rd0 可丢 7；A→D 省 13261 LUT；推荐 B(3R1W) |
| m19-chipyard-008 | 2026-11-29 21:36 | FP 加减/乘 6 级（7 拍）、FMA 9 级（10 拍）；100 MHz −26.9 ns，余 rf 读地址锥 |
| m19-chipyard-007 | 2026-11-29 15:56 | FP FMA 切 7 段（ftfma 8 拍）；100/50 MHz 仍未达，余 FP 加减 56–58 ns |
| m19-chipyard-005 | 2026-11-29 10:45 | `div/rem` 迭代移位减：9/17/33/65 拍；WNS −142.8→−43.1 ns，LUT −13% |
| m19-fpga-001 | 2026-11-29 07:39 | 资源 LUT 118.9K/BRAM 200/DSP 74；关键路径为组合 div/rem，Fmax≈6.1 MHz |
| m19-integ-001 | 2026-11-28 19:58 | 三平台一致性：inst 20 例/DUMP/MemRAS/entry 同；发现 CFXMEM `cause_ip` 差异（ISS-544）；BootROM hex 换新固件 |
| m19-qemu-002 | 2026-11-28 11:53 | QEMU `swym` 高位 SBZ/ILLI（译码期 ILLI、合法 N 仍 NOP）；QEMU 载体 88 B 与 gem5/chipyard 一致 |
| m19-gem5-004 | 2026-11-28 11:22 | 重派生 `wuming_cycles.cc`（swym 1+N/dynamic N）；ISS-541 闭合 |
| m19-idl-001 | 2026-11-28 11:20 | IDL `swym` 高位 SBZ/ILLI（`immu18[17:12] != 0 ⇒ Illegal`）+ BootROM 表偏移 0x1F00 |
| m19-testcases-007 | 2026-11-28 11:20 | 重生成 swym 签名数据（13→11 槽 + inputs.sha256 哈希）|
| m19-testcases-006 | 2026-11-28 10:13 | hmon 槽消费者迁 0xC00（226 处/27 文件→0）；integ007t 由红转绿 |
| m19-testcases-001 | 2026-11-28 10:04 | `swym N` 载体：N=0/1/42/7/4095、4 条高位 ILLI；三平台功能/周期；QEMU ILLI 归 qemu-002 |
| m19-gem5-003 | 2026-11-28 09:46 | `check_tiny_hmon` 新几何/`0xC00` 槽 + 门控锁；reviewer Accepted |
| m19-testcases-005 | 2026-11-28 09:46 | 启动固件 power/hmon 迁移：表 0x1F00、hmon 源 0x800、跳 0x2000、数据页 0xC00 |
| m19-chipyard-003 | 2026-11-28 09:21 | chipyard `swym N` RTL：sSwym 数 N 拍、高位 ILLI、不取中断；周期模型同步 1+N |
| m19-chipyard-004 | 2026-11-28 09:14 | chipyard Tiny 几何/BootROM 8 KiB、解码尺寸 8 KiB、Vast 冻结；reviewer Accepted |
| m19-gem5-001 | 2026-11-28 08:52 | gem5 `swym N`：12 位、1+N、高位 ILLI、原子；reviewer Accepted |
| m19-gem5-002 | 2026-11-28 08:52 | gem5 Tiny profile 新 ROM/RAM/hmon/entry/DUMP/guard；reviewer Accepted |
| m19-infra-002 | 2026-11-28 08:52 | picolibc Tiny 地址图（entry 0x2000、SP 0x3F000、EXIT 0x30）；版本号未升 |
| m19-qemu-001 | 2026-11-28 08:52 | QEMU Tiny 新 ROM/RAM/hmon/entry/DUMP 与装载校验；reviewer Accepted |
| m19-spec-002 | 2026-11-28 08:52 | Tiny 新几何/启动 ABI：8K ROM、8K hmon、256K SRAM、entry 0x2000；reviewer Accepted |
| m19-testcases-002 | 2026-11-28 08:52 | ee-tiny/inst 新布局（entry 0x2000、signature 0x1000、DUMP 0x800、SP/MemRAS）；reviewer Accepted |
| m19-testcases-003 | 2026-11-28 08:52 | 宿主工具 DUMP 0x800/EXIT 0x30/BootROM 8 KiB 构建器；reviewer Accepted |
| m19-testcases-004 | 2026-11-28 08:52 | tests/arch 15 份探针迁 entry 0x2000/SP/EXIT/DUMP；运行期 BLOCKED 待合入后判 |
| m19-spec-001 | 2026-11-27 23:15 | swym N 语义：12 位、高位 SBZ/ILLI、1+N、原子；reviewer Accepted |
| m19-infra-001 | 2026-11-23 08:54 | 207/208 装 Vivado 2025.1（逐字节对账一致）+ `XILINXD_LICENSE_FILE` 三路口径 + 两节点综合 rc=0；208 写 35 MB/s = 写通 RAID5 的 IOPS 上限（非坏盘） |
