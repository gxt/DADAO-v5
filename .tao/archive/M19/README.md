# M19 归档（Archive）

> **归档日期**：2026-12-07 ｜ **范围**：M19 里程碑（**2026-12-07 达成**）的全部任务书与相关记录
> **达成日口径**：该里程碑最后一个任务完成日 = 2026-12-07（时序类任务已于同日迁 M21，不影响达成日）。
> **归档判据**：任务书字段 `**项目里程碑**：M19` 且状态 ∈ {`已验证`,`里程碑`}（**95** 册 = chipyard 20 / testcases 20 / fpga 19 / spec 9 / gem5 9 / integ 7 / qemu 4 / infra 4 / idl 3）；任务流水冻结 **95** 条；`issues-*.yaml` 中 `closed_in: M19` 共 **18** 条。
> **自归档说明**：本归档由主会话直接执行，**未立归档任务**（用户 2026-12-07 裁定 M19 不再新增任务）；因此流水表不含 `integ` 归档册。
> **说明**：本目录是**历史归档**，不再活跃；权威摘要见 `m19-retrospective.md`，后续路线见 `.tao/knowledge/milestones-m20.md` 与 `milestones-m21.md`。

## 1 任务清单（95 个，按模块）

| 模块 | 数量 |
|---|---|
| chipyard | 20 |
| testcases | 20 |
| fpga | 19 |
| spec | 9 |
| gem5 | 9 |
| integ | 7 |
| qemu | 4 |
| infra | 4 |
| idl | 3 |

> 任务书位于同目录下模块子目录（`git mv` 保留 `R` rename 历史）。`fpga` 模块为 M19 新增（板级流程与上板任务，`docs/Process-04` 与 `check_archive.py` 白名单已同步）。

## 2 任务流水（冻结）

> **冻结日期**：2026-12-07。95 条「已验证」行按活台账 `.tao/knowledge/milestones-m19.md`「已验证」表**原值**搬入（倒序同活册）。

| 编号 | 状态 | 完成时间 | 开始时间 | 实际运行时间 | 一句改动 |
| --- | --- | --- | --- | --- | --- |
| m19-chipyard-050 | 已验证 | 2026-12-07 11:53 | 2026-12-07 08:51 | 3 h 2 min | cfx 窄字段自然位宽（FF −906/LUT −2540）；`entryPrevCfxR` 族 54→0；100M −1.289、50M +2.072 |
| m19-chipyard-043 | 已验证 | 2026-12-07 01:02 | 2026-12-06 22:37 | 2 h 25 min | 窗口注入 testbench 55/55；异步 +1 不实施（Tiny 无异步端口）；func58/arch/hmon 全绿 |
| m19-chipyard-042 | 已验证 | 2026-12-06 19:45 | 2026-12-06 16:33 | 3 h 12 min | cfxtrap 挂起引入=030（删 semihosting 短路）；用例回写 hmon mask（4→5 检查点）；板级单例+rearm 275/275；ISS-m19-008 关闭 |
| m19-fpga-037 | 已验证 | 2026-12-06 02:51 | 2026-12-06 01:08 | 1 h 43 min | fread 3600 s 预算 PASS（3469.5 s）；1800 s 未完成但持续推进；repeat 可降到 1000–1500 |
| m19-fpga-015 | 已验证 | 2026-12-06 01:07 | 2026-12-04 10:51 | 1 天 14 h 16 min | 全量 275：rearm 275/275（036 新 bit）；12 例 ENV 全转 PASS，22.2 min |
| m19-chipyard-036 | 已验证 | 2026-12-05 23:58 | 2026-12-05 21:27 | 2 h 31 min | rearm 恢复 RF/cfx 复位态；rearm 全量 275/275，新 bit bdbf4941、BootROM b7bbee6e |
| m19-chipyard-035 | 已验证 | 2026-12-05 19:42 | 2026-12-05 17:31 | 2 h 11 min | rearm 链挂死根因=RegRAS 泄漏（每例 3 帧）；re-arm 加 `rd2ra` 清 RACNT；40 例链 40/40 |
| m19-fpga-033 | 已验证 | 2026-12-05 17:42 | 2026-12-05 14:58 | 2 h 44 min | 板级 13 例定位：6 例专属 5 PASS+raise SLOW；rearm 链 19 例必挂（交 035）；慢例 6/7 预算过 |
| m19-fpga-034 | 已验证 | 2026-12-05 15:52 | 2026-12-05 15:07 | 45 min | 50 MHz bitstream 重建：WNS +2.075、md5 `cd7cc68f…`（含 030/026） |
| m19-gem5-032 | 已验证 | 2026-12-05 15:50 | 2026-12-05 15:12 | 38 min | gem5 5 例均 slow（0.93–2.05B 指令），无 gem5 缺陷；按指令数给预算 |
| m19-testcases-031 | 已验证 | 2026-12-05 15:44 | 2026-12-05 14:47 | 57 min | gem5 补跑 3 例：long-long-int/memcpy-1 慢而完成，atexit gem5 pass 但板级挂 |
| m19-fpga-014 | 已验证 | 2026-12-05 15:02 | 2026-12-04 18:58 | 20 h 4 min | picolibc 上板：197/197 判定（PASS 178/FAIL 0/TIMEOUT 13/NA 44）；EXIT_BLOCK 零值修复 |
| m19-chipyard-030 | 已验证 | 2026-12-05 13:59 | 2026-12-05 09:31 | 4 h 28 min | semihosting 单形态收敛：仿真也走 hmon→tohost；Vast direct 唯一例外 |
| m19-integ-008 | 已验证 | 2026-12-05 13:22 | 2026-12-05 11:02 | 2 h 20 min | `image_window` 200 KiB 贯通（profile/qemu/gem5/chipyard/板级 + 超窗真反例） |
| m19-infra-004 | 已验证 | 2026-12-05 11:12 | 2026-12-05 09:30 | 1 h 42 min | 共享 Tiny/Vast sim 重建 + 固件 md5 同步（Vast hex 回灌）；四方槽 5、306 checks |
| m19-idl-003 | 已验证 | 2026-12-05 11:00 | 2026-12-05 09:41 | 1 h 19 min | IDL 补 `SYS_GET_CMDLINE(0x15)`（串+长度，按合同 §3）；7 例越过启动 |
| m19-spec-010 | 已验证 | 2026-12-05 10:58 | 2026-12-05 09:40 | 1 h 18 min | `image_window` → 0x3_2000（200 KiB，窗口 +0x2000..+0x33FFF），版本不升 |
| m19-integ-005 | 已验证 | 2026-12-05 09:14 | 2026-12-05 06:20 | 2 h 54 min | QEMU/gem5 收紧 `cfxha==3` + IDL 同步；反向槽四方一致（chipyard 024 已收紧） |
| m19-qemu-004 | 已验证 | 2026-12-05 08:54 | 2026-12-05 08:00 | 54 min | 删 QEMU `ram_guard` 人工洞：主 SRAM 连续；写 0x38FF8/0x39000 正常 |
| m19-chipyard-022 | 已验证 | 2026-12-05 08:24 | 2026-12-04 22:26 | 9 h 58 min | TSI 环境符合：整帧写+tcdrain/清残留/余量校验/DESYNC rc=4；50 例 0 DESYNC、51 帧 0 丢字节 |
| m19-spec-009 | 已验证 | 2026-12-05 08:08 | 2026-12-05 08:00 | 8 min | `guard_lo` 改保留区（不做地址解码、访问按普通 SRAM；删除 CFXMEM 表述），版本不升 |
| m19-testcases-019 | 已验证 | 2026-12-05 07:23 | 2026-12-05 07:01 | 22 min | ee-vast 3 处 semihosting 改 `cfx_hmon`；tests/ 窗口内 trap 全为 hmon（0 残留） |
| m19-integ-004 | 已验证 | 2026-12-05 06:56 | 2026-12-05 06:19 | 37 min | linux/picolibc 的 semihosting 收口为 `cfx_hmon`（6 文件）；一般 trap 146 行保留 |
| m19-chipyard-025 | 已验证 | 2026-12-05 03:44 | 2026-12-04 23:44 | 4 h | 多放核 + settle + block dump：**5.15 s/例**（原 27.9）；50 +0.270 / 100 −3.634；45 例三方 45/45 |
| m19-fpga-016 | 已验证 | 2026-12-04 22:43 | 2026-12-04 22:31 | 12 min | `Board.make_dir` 去 `cd` 前缀（`mkdir -p`）；目录不存在不再 SetupError |
| m19-testcases-018 | 已验证 | 2026-12-04 22:42 | 2026-12-04 21:56 | 46 min | Tiny 动态堆方案 B：`__heap_end=0x38000`（spec guard_lo 边界）、sbrk 封顶、单 canary@0x39000 |
| m19-testcases-017 | 已验证 | 2026-12-04 22:29 | 2026-12-04 21:49 | 40 min | `trap_semihosting` 按形态收口（`DADAO_SEMIHOST_VIA_HMON`）；master 用例原样上板 5 槽 |
| m19-chipyard-027 | 已验证 | 2026-12-04 22:20 | 2026-12-04 17:49 | 4 h 31 min | RAS 读口收敛：`ra` 1 读 1 写，1025 网→0，LUT −1606；50 MHz +0.924（放置主导，交 026） |
| m19-chipyard-028 | 已验证 | 2026-12-04 21:55 | 2026-12-04 21:37 | 18 min | `uartpty*` 落 `DADAO_UARTPTY_DIR`（缺省 /tmp），根目录残留由 `check-dirs` 判 FAIL |
| m19-fpga-010 | 已验证 | 2026-12-04 21:42 | 2026-12-04 19:38 | 2 h 4 min | 新 semihosting bitstream（WNS **+0.819**，`b30943d3…`）+ 板级 5 槽 + inst 12/12 |
| m19-testcases-012 | 已验证 | 2026-12-04 21:21 | 2026-12-04 21:01 | 20 min | 签名数据收口核对：`--write` 幂等（无 diff），275 镜像/4700 槽；净变化逐条归因 |
| m19-integ-006 | 已验证 | 2026-12-04 21:17 | 2026-12-04 20:52 | 25 min | `tools/` 45 处 semihosting 收口为 cfx_hmon（35 文件）；fma/div 探针恢复退出 |
| m19-fpga-012 | 已验证 | 2026-12-04 18:34 | 2026-12-04 13:03 | 5 h 31 min | Embench 19 例上板 19/19；判据改为逐例 obs（result/correct/bss FNV），golden 变异可达 FAIL |
| m19-chipyard-024 | 已验证 | 2026-12-04 17:33 | 2026-12-04 07:31 | 10 h 2 min | FPGA semihosting 经 hmon 转发（`cfxha==3 && 0x3FF`，开关默认仿真短路）；50 MHz +0.309 / 100 MHz −6.922 |
| m19-fpga-013 | 已验证 | 2026-12-04 15:44 | 2026-12-04 13:19 | 2 h 25 min | ansibench 4 件 + 探针上板 6/6（5 PASS + clock probe KNOWN-DIFF）；修 SYS_CLOSE/ELAPSED/HEAPINFO 与输出块指针 |
| m19-fpga-011 | 已验证 | 2026-12-04 13:16 | 2026-12-04 11:21 | 1 h 55 min | 通用板级 app runner + 共享层；板上 3/3 + inst 4/4；PASS/FAIL/DESYNC/TIMEOUT 可证 |
| m19-testcases-015 | 已验证 | 2026-12-04 12:02 | 2026-12-04 11:24 | 38 min | 新增 `trap_semihosting`（5 槽，含两端边界）；四方一致；非 hmon 反向槽待 integ-005 |
| m19-fpga-009 | 已验证 | 2026-12-04 11:27 | 2026-12-04 06:59 | 4 h 28 min | 未过/未覆盖 14 例复跑 14/14 PASS（`st.o` 回 008 基线）；首轮 262 例已归档；全量推迟到里程碑前 |
| m19-testcases-016 | 已验证 | 2026-12-04 11:16 | 2026-12-04 08:18 | 2 h 58 min | tohost 客户端保存/恢复（1 条 4 B `jump` 保布局，64 B 私有暂存区，不碰 SP）；板上 5/5 |
| m19-testcases-014 | 已验证 | 2026-12-04 11:15 | 2026-12-04 07:32 | 3 h 43 min | semihosting 调用点收口为 `cfx_hmon`（`tests/` 49 文件；含 API 形态 `signature.py`），签名与基线一致 |
| m19-spec-008 | 已验证 | 2026-12-04 08:51 | 2026-12-04 08:26 | 25 min | FPGA 形态 `SYS_EXIT` 结果落定后可返回放核轮询；`MAILBOX` 撤销边沿；仿真形态不变 |
| m19-spec-007 | 已验证 | 2026-12-04 07:50 | 2026-12-04 07:34 | 16 min | semihosting 限定 `cfxha==3`；交付机制两形态（仿真短路/FPGA 经 hmon 四步） |
| m19-testcases-013 | 已验证 | 2026-12-04 07:31 | 2026-12-04 07:21 | 10 min | `trap_ciii_cfx` 删 semihosting 段（只测正常 trap）；四方 8 槽 PASS |
| m19-testcases-010 | 已验证 | 2026-12-04 03:49 | 2026-12-04 02:01 | 1 h 48 min | tohost 客户端改非 `call` 入口：`call_iiii/rrii_ra` 板上 exit 0、签名一致；ISS-549 关闭 |
| m19-integ-003 | 已验证 | 2026-12-04 02:09 | 2026-12-03 20:20 | 5 h 49 min | 四臂扫掠：**ExtraTimingOpt −6.385 最佳**（AltSpread −6.938；Explore/Default 2 h 超时） |
| m19-fpga-008 | 已验证 | 2026-12-03 23:58 | 2026-12-03 20:05 | 3 h 53 min | 全量 274 上板：271 通过 / 1 真差异（`ISS-551`）/ 2 已知红；2.90 h、DESYNC 0 |
| m19-testcases-011 | 已验证 | 2026-12-03 21:10 | 2026-12-03 20:31 | 39 min | 重生成 inst 签名数据：274 镜像/4688 槽；lds 段无关性已证 |
| m19-testcases-009 | 已验证 | 2026-12-03 20:50 | 2026-12-03 20:23 | 27 min | swym 高位 ILLI 路径复验（修复早在 testcases-001）；ISS-542 关闭 |
| m19-idl-002 | 已验证 | 2026-12-03 20:23 | 2026-12-03 20:07 | 16 min | 复验 trace 表偏移 `0x1F00`（代码已随 m20-integ-008 在位）；ISS-543 关闭 |
| m19-fpga-007 | 已验证 | 2026-12-03 20:06 | 2026-12-03 17:05 | 3 h 1 min | 板级批量 runner：16 例子集 16/16、37.6 s/例；FAIL 与 DESYNC 分流；全量估 2.86 h |
| m19-gem5-008 | 已验证 | 2026-12-03 20:03 | 2026-12-03 12:59 | 7 h 4 min | gem5 Tiny FS 装载写 VERSION/MAILBOX（payload→VERSION→低半→高半）；Vast/K0 不变 |
| m19-fpga-005 | 已验证 | 2026-12-03 18:05 | 2026-12-03 08:23 | 9 h 42 min | power 轮询 VERSION/MAILBOX 放核 + guest 侧 tohost semihosting（A）；BootROM 400 B |
| m19-fpga-006 | 已验证 | 2026-12-03 18:05 | 2026-12-03 15:59 | 2 h 6 min | 上板端到端：链路 10/10；A `SYS_WRITE0`/B `SYS_EXIT(3)`/C `ld.o`+签名 224 B 逐字节一致 |
| m19-chipyard-021 | 已验证 | 2026-12-03 14:07 | 2026-12-03 11:18 | 2 h 49 min | `+loadmem` 写 VERSION/MAILBOX（payload→VERSION→MAILBOX）；Vast 317 文件不变 |
| m19-fpga-004 | 已验证 | 2026-12-03 12:19 | 2026-12-03 08:22 | 3 h 57 min | UART 接线（Y23/Y20）+ bitstream WNS **+0.674**；真机脚本备好（板上待用户在場） |
| m19-qemu-003 | 已验证 | 2026-12-03 11:58 | 2026-12-03 11:16 | 42 min | QEMU Tiny 装载写 VERSION/MAILBOX（写序按 spec）；Vast/K0 不变 |
| m19-fpga-003 | 已验证 | 2026-12-03 11:30 | 2026-12-03 01:20 | 10 h 10 min | 50 MHz **+0.550**（AltSpread+Explore，0 failing）；确定性闭环；019 增量 +873 LUT；place 策略固化 |
| m19-gem5-007 | 已验证 | 2026-12-03 08:14 | 2026-12-03 07:48 | 26 min | swym 2+N 收口：compare_chipyard 代码、b6 注释、README 全部对齐 |
| m19-chipyard-019 | 已验证 | 2026-12-03 07:59 | 2026-12-03 06:33 | 1 h 26 min | Tiny FPGA 配置带出 `uart_tsi`（div=434）；仿真配置逐字节不变；综合增量转 fpga-003 |
| m19-gem5-006 | 已验证 | 2026-12-03 07:47 | 2026-12-03 07:29 | 18 min | swym 2+N 域外引用同步（isa.cc 注释 + 三个工具 45/45） |
| m19-gem5-005 | 已验证 | 2026-12-03 07:29 | 2026-12-03 07:05 | 24 min | gem5 行为层 `swymCycles` 2+N（探针 2/3/2049/4097）；契约与行为层对齐 |
| m19-spec-006 | 已验证 | 2026-12-03 07:04 | 2026-12-03 06:50 | 14 min | 周期契约定稿：写回 +2/非写回 +1/fpSlow +4；契约与 gem5 表重生成；ISS-546 关闭 |
| m19-testcases-008 | 已验证 | 2026-12-03 04:53 | 2026-12-03 03:29 | 1 h 24 min | 异常类 4 例进代表集（45→49 图）、双平台逐字节；ISS-547 关闭 |
| m19-fpga-002 | 已验证 | 2026-12-03 03:27 | 2026-12-02 20:15 | 7 h 12 min | Genesys2 板级构建：`fpga/` 落地、50 MHz Explore +0.024/0 failing、bitstream 5.23 MB、DRC 0 error |
| m19-infra-003 | 已验证 | 2026-12-02 00:38 | 2026-12-01 23:49 | 49 min | 宿主工具：大端 + semihosting 25 服务 + SRAM 白名单 + mock/UART 传输（零 fesvr 补丁） |
| m19-chipyard-015 | 已验证 | 2026-12-02 00:23 | 2026-12-01 14:55 | 9 h 28 min | Tiny 去 atomics/CLINT/PLIC：LUT −1201/−1363、FF −786；Vast 不动 |
| m19-spec-005 | 已验证 | 2026-12-02 00:04 | 2026-12-01 23:35 | 29 min | 冻结 tohost/fromhost（0x110/0x118）+ 参数块 0x140、device 0xFF 大端协议；MAILBOX 迁 0x100 |
| m19-spec-004 | 已验证 | 2026-12-01 22:50 | 2026-12-01 22:36 | 14 min | 冻结握手：magic `0xDADA00000000ADAD`、VERSION 8B、无限等待、TSI 只读写 SRAM |
| m19-chipyard-006 | 已验证 | 2026-12-01 19:25 | 2026-12-01 14:32 | 4 h 53 min | 移除 Tiny L2：BRAM 200→68、LUT −7K；ldm/stm 各 −9 拍；WNS 不变 |
| m19-integ-002 | 已验证 | 2026-12-01 18:00 | 2026-12-01 12:07 | 5 h 53 min | canonical：50 MHz −5.293 / 100 MHz −14.852；三节点就绪、载荷 453 项校验 |
| m19-chipyard-013 | 已验证 | 2026-12-01 12:10 | 2026-11-30 09:49 | 1 天 2 h 21 min | bank 专用端口 + 特殊 0 号外移：LUT −19%，WNS 基本不变；锥转向 nextBeat |
| m19-chipyard-011 | 已验证 | 2026-11-30 06:53 | 2026-11-30 00:56 | 5 h 57 min | 端口只换 1.2–1.7 ns（B 最优：+1.745/−5247 LUT）；真锥 FCSR+fp_scale |
| m19-chipyard-009 | 已验证 | 2026-11-30 01:28 | 2026-11-29 16:35 | 8 h 53 min | 三读 18/双写 7/rd0 可丢 7；A→D 省 13261 LUT；推荐 B(3R1W) |
| m19-fpga-001 | 已验证 | 2026-11-29 07:39 | 2026-11-28 21:46 | 9 h 53 min | 资源 LUT 118.9K/BRAM 200/DSP 74；关键路径为组合 div/rem，Fmax≈6.1 MHz |
| m19-integ-001 | 已验证 | 2026-11-28 19:58 | 2026-11-28 19:14 | 44 min | 三平台一致性：inst 20 例/DUMP/MemRAS/entry 同；发现 CFXMEM `cause_ip` 差异（ISS-544）；BootROM hex 换新固件 |
| m19-qemu-002 | 已验证 | 2026-11-28 11:53 | 2026-11-28 10:16 | 1 h 37 min | QEMU `swym` 高位 SBZ/ILLI（译码期 ILLI、合法 N 仍 NOP）；QEMU 载体 88 B 与 gem5/chipyard 一致 |
| m19-gem5-004 | 已验证 | 2026-11-28 11:22 | 2026-11-28 10:37 | 45 min | 重派生 `wuming_cycles.cc`（swym 1+N/dynamic N）；ISS-541 闭合 |
| m19-idl-001 | 已验证 | 2026-11-28 11:20 | 2026-11-28 10:53 | 27 min | IDL `swym` 高位 SBZ/ILLI（`immu18[17:12] != 0 ⇒ Illegal`）+ BootROM 表偏移 0x1F00 |
| m19-testcases-007 | 已验证 | 2026-11-28 11:20 | 2026-11-28 11:07 | 13 min | 重生成 swym 签名数据（13→11 槽 + inputs.sha256 哈希） |
| m19-testcases-006 | 已验证 | 2026-11-28 10:13 | 2026-11-28 09:30 | 43 min | hmon 槽消费者迁 0xC00（226 处/27 文件→0）；integ007t 由红转绿 |
| m19-testcases-001 | 已验证 | 2026-11-28 10:04 | 2026-11-28 09:43 | 21 min | `swym N` 载体：N=0/1/42/7/4095、4 条高位 ILLI；三平台功能/周期；QEMU ILLI 归 qemu-002 |
| m19-gem5-003 | 已验证 | 2026-11-28 09:46 | 2026-11-28 09:03 | 43 min | `check_tiny_hmon` 新几何/`0xC00` 槽 + 门控锁；reviewer Accepted |
| m19-testcases-005 | 已验证 | 2026-11-28 09:46 | 2026-11-28 08:46 | 1 h | 启动固件 power/hmon 迁移：表 0x1F00、hmon 源 0x800、跳 0x2000、数据页 0xC00 |
| m19-chipyard-003 | 已验证 | 2026-11-28 09:21 | 2026-11-27 23:13 | 10 h 8 min | chipyard `swym N` RTL：sSwym 数 N 拍、高位 ILLI、不取中断；周期模型同步 1+N |
| m19-chipyard-004 | 已验证 | 2026-11-28 09:14 | 2026-11-27 22:46 | 10 h 28 min | chipyard Tiny 几何/BootROM 8 KiB、解码尺寸 8 KiB、Vast 冻结；reviewer Accepted |
| m19-gem5-001 | 已验证 | 2026-11-28 08:52 | 2026-11-27 23:19 | 9 h 33 min | gem5 `swym N`：12 位、1+N、高位 ILLI、原子；reviewer Accepted |
| m19-gem5-002 | 已验证 | 2026-11-28 08:52 | 2026-11-27 23:01 | 9 h 51 min | gem5 Tiny profile 新 ROM/RAM/hmon/entry/DUMP/guard；reviewer Accepted |
| m19-infra-002 | 已验证 | 2026-11-28 08:52 | 2026-11-27 23:21 | 9 h 31 min | picolibc Tiny 地址图（entry 0x2000、SP 0x3F000、EXIT 0x30）；版本号未升 |
| m19-qemu-001 | 已验证 | 2026-11-28 08:52 | 2026-11-27 23:15 | 9 h 37 min | QEMU Tiny 新 ROM/RAM/hmon/entry/DUMP 与装载校验；reviewer Accepted |
| m19-spec-002 | 已验证 | 2026-11-28 08:52 | 2026-11-27 23:13 | 9 h 39 min | Tiny 新几何/启动 ABI：8K ROM、8K hmon、256K SRAM、entry 0x2000；reviewer Accepted |
| m19-testcases-002 | 已验证 | 2026-11-28 08:52 | 2026-11-28 08:39 | 13 min | ee-tiny/inst 新布局（entry 0x2000、signature 0x1000、DUMP 0x800、SP/MemRAS）；reviewer Accepted |
| m19-testcases-003 | 已验证 | 2026-11-28 08:52 | 2026-11-27 23:23 | 9 h 29 min | 宿主工具 DUMP 0x800/EXIT 0x30/BootROM 8 KiB 构建器；reviewer Accepted |
| m19-testcases-004 | 已验证 | 2026-11-28 08:52 | 2026-11-27 23:40 | 9 h 12 min | tests/arch 15 份探针迁 entry 0x2000/SP/EXIT/DUMP；运行期 BLOCKED 待合入后判 |
| m19-spec-001 | 已验证 | 2026-11-27 23:15 | 2026-11-27 21:56 | 1 h 19 min | swym N 语义：12 位、高位 SBZ/ILLI、1+N、原子；reviewer Accepted |
| m19-infra-001 | 已验证 | 2026-11-23 08:54 | 2026-11-23 08:13 | 41 min | 207/208 装 Vivado 2025.1（逐字节对账一致）+ `XILINXD_LICENSE_FILE` 三路口径 + 两节点综合 rc=0；208 写 35 MB/s = 写通 RAID5 的 IOPS 上限（非坏盘） |

## 3 终局证据

| 项 | 结果 |
| --- | --- |
| 板上全量（rearm 协议） | **275/275 PASS**（`m19-fpga-015`，036 bitstream `bdbf4941…` / BootROM `b7bbee6e…`） |
| 板上签名流与 QEMU | 275/275 流 md5 == 入库 oracle == 板级 console/SRAM 签名（`m19-fpga-015`） |
| 100 MHz 实测 | **WNS −1.569 / TNS −1277.5**（post-place −1.067），worst `qHead→memData/D` 27 级；**未达成** |
| 50 MHz 实测 | **WNS +3.165 / TNS 0**（post-place +3.326）——历次最好 |
| 资源 | LUT 68551 / FF 37858 / BRAM36 64 / DSP 38 |
| 功能/周期门控 | 功能 57 PASS + 1 KNOWN-RED（`cfxtrap_deny_cfxperm`）、周期 21/21 delta 0、semihost 5/8、arch 4/4、`check-tiny-hmon` 306、`check-idl` 275/275 |
| 收尾门控（本归档） | `check-archive` / `check-milestones-fresh` / `check-knowledge-refs` / `check-manifests-guard` / `check-dirs` / `check_issues` 全绿 |

> **100 MHz 未达成的处置**：M19 目标已于 2026-12-07 重定义为「Vivado 流程 + 板上签名回传 + 周期/资源实测（只 wuming + tiny）」；时序收敛与流水线改造迁 **M21**，wuming 回正轨（1 拍运算等）归 **M22**。判据与教训见 `docs/DDLN/E-核芯设计/DD-E006` §7。

## 4 MEMORY 摘录（M19 时期）

| 项目 | 状态 |
|---|---|
| 定位 | **FPGA-Tiny**（Genesys2 `XC7K325T`，无 DDR、裸机）；Vivado 流程 + 板上签名流回传 + 真实周期/资源实测；只上 wuming |
| 上板事实 | one-bitstream + rearm 协议 **275/275**；6.5 s/例（settle 优化后） |
| 时序事实 | 50 MHz **+3.165**（达标）；100 MHz **−1.569**（未达标，主族 `qHead→memData`） |
| 关键教训 | 族条数归零 ≠ 锥被消除（047 换报出源未消锥）；`route` 占比 75–89% 时改逻辑无效，应削扇出/就近寄存/换布局策略；不同 directive 的 WNS 不可互加 |
| 关键裁定 | semihosting 单形态（030）；rearm 恢复复位态（036）；cfx 窄字段自然位宽（050）；100 MHz 期间 23 件时序任务迁 M21（2026-12-07） |
| 遗留 | 无 open issue；`fread` 需 3600 s 预算（3469.5 s，余 3.6%），属慢例预算口径 |

## 5 指针

- 里程碑定义/达成：`.tao/knowledge/milestones-m20.md`、`milestones-m21.md`（M19 台账已随本归档删除）
- 里程碑回顾：本目录 `m19-retrospective.md`
- 关闭 issue 快照：本目录 `issues-closed.md`（18 条；`tools/infra/archive_issues.py --milestone M19 --verify` 可离线自检）
- 时序判据与教训：`docs/DDLN/E-核芯设计/DD-E006-核芯设计--面积频率与延迟.md` §7
- 归档规范：`docs/Process-04-里程碑归档规范.md`；门控：`tools/infra/check_archive.py`
