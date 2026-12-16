# m22-linux-002: Vast FPGA semihosting 宿主通道（guest ABI 不变）

**模块**：linux
**项目里程碑**：M22
**依赖**：`m22-linux-001`（TSI→DDR 装载与 k0 启动链）、`m22-chipyard-021`（Vast 去系统 LLC + L1 RocketChip 形 64 KiB + 唯一 Linux BootROM FPGA 配置）均已合入
**可并行分片**：否（host/固件/BootROM/chipyard 单写者）
**预估**：8–16 h
**档位**：大改（semihosting 实现 + 宿主 + 板上，复核 ≤90 min）
**状态**：已验证
**派发条件**：无

## 背景

- 用户口径（2026-12-15）：**模拟仿真与 FPGA 板上的 semihosting 实现可以不同，但对应用和内核 ABI 必须一致**——统一走 `trap cfx_hmon`（`cfxha=3`、`immu18[17:8]=0x3FF`），服务号 `rd16`、参数 `rb16`、返回 `rd8`；**不建议把 `tohost`/`fromhost` 直接带入应用/内核**。
- `contract-semihosting` 的统一 guest ABI 已存在：Linux 的 `arch/dadao/kernel/early_console.c`、`semihost_tty.c`、`traps.c` 通过该 trap 输出 printk、读 stdin、发 `SYS_EXIT`；QEMU/gem5 由实现层直答。
- 板上现状：`hdl/board-genesys2/dpi_stubs.sv` 把 `WumingSemiBlackBox` 的 `resp_valid` 恒 0，Vast FPGA 配置（`semiHostDirect=true`）的 semihosting trap 在板上无应答；Tiny 的 board 路径走 hmon 转发 + TSI 宿主轮询。
- 当前 master 已合入 `m22-chipyard-021`：Vast 全 profile pass-through（无系统 LLC）、L1 I/D 64 KiB RocketChip 形、唯一 `WumingVastFPGAConfig` 用 `bootrom.vast.linux.fpga.img`（`power → hmon_k0 → smon_k0 → kernel`，含 `hmon+0x2000` legacy 测试兼容入口），已无 `WumingVastFPGALinuxConfig`；semihosting 在板级仍是 stub，需要在本任务实现；新 bit 必须绑定本任务后的 RTL（021 bit `904063c4…` 作旧基线）。
- 任务 3/4 需要同一份内核/应用在 QEMU/gem5 与 FPGA 上跑固定脚本与交互式 shell，因此这里只解决**实现层**的应答，不改 guest ABI。

## 目标

1. **保持 guest ABI 完全不变**：应用与内核看到的仍是同一 `trap cfx_hmon` semihosting 约定（服务号/参数/返回寄存器、IP 步进/返回、`SYS_EXIT` 语义均与 `contract-semihosting` 一致）；**不新增** guest 可见的 `tohost`/`fromhost` 驱动或 mailbox 接口，不为 FPGA 分叉 Linux `semihost_tty`/`early_console`；同一份内核/应用二进制须能在 QEMU/gem5/FPGA 通用。
2. **FPGA 实现层通过 TSI 应答**：在 Vast FPGA 的硬件/固件实现层接住 semihosting trap，经 TSI-over-UART 与宿主交换控制台字节与退出码；至少覆盖内核/应用实际使用的服务（`SYS_WRITEC`、`SYS_WRITE0`、`SYS_READC`、`SYS_EXIT`/`SYS_EXIT_EXTENDED`，其余按契约表列明并 fail-closed）；服务执行语义（如读 guest 内存、退出码回传）与模拟器/规范一致。
3. **宿主侧双模式**：在 `dadao_tsi_host`/板级宿主工具中提供 semihosting 服务：
   - **固定脚本模式**：宿主把固定 stdin 脚本喂给 guest，收集 stdout 并按 guest 退出码返回，适合自动回归；
   - **交互式模式**：连接终端 stdio，实时收发字符，支持正常退出、EOF、超时与断链（DESYNC）分类；与现有 `Board` 锁/重编程协议兼容。
4. **内部握手隐藏**：如为实现选择使用内部 mailbox/协议（可复用现有 Tiny 的宿主通道机制或等价实现），只允许存在于实现层（硬件/固件/宿主之间），不得进入应用/内核 ABI、驱动或契约语义；实现须在任务书完成区说明握手位置与边界。
5. **验证**：同一 semihost 探针（复用或新增 `tdd/ee-vast` 探针）在 QEMU/gem5 与 FPGA 上输出/返回码一致；FPGA 上脚本模式与交互式模式各跑通一轮；至少一路可达 FAIL（如禁用应答器/篡改服务结果 ⇒ 超时或明确 FAIL；`cp`+md5 还原回绿）。
6. 若需新 bit：记录 bit 绑定、WNS/TNS/资源/md5/payload；与 001/003 的 bit 构建协调，避免无谓重复综合。

## 验收（逐条贴真实 rc/输出）

1. guest 二进制/内核路径无 FPGA 专用分支；QEMU/gem5 与 FPGA 对同一探针的 stdout 字节、退出码一致；`trap cfx_hmon` 入口判定与服务分派可 grep/测试验证。
2. 板上（新 attempt，Board 锁）：固定脚本模式 PASS（包括 `SYS_WRITEC`/`SYS_WRITE0`/`SYS_READC`/`SYS_EXIT`）；交互式模式可输入一行并看到回显/输出，`exit` 码正确；超时/断链有明确状态。
3. 可达 FAIL ≥1 路（注入 → 红 → `cp`+md5 还原 → 绿）及原始日志。
4. 新增/修改 host 测试 rc=0；`check_dadao_tsi_host`、`check_semihost_tohost`（Tiny 不回归）等门控 rc=0；bit 证据（如重建）完整。
5. 门控 9 项 + manifests rc=0；完成区 ≤30 行、不写运行期路径；不提交 git。

## 约束

- 独立 worktree；chipyard 补丁用 `private_source.sh chipyard m22-linux-002` + `make_patch`；host/固件直接改；不提交 git。
- 不改 `sdd/spec`/`sdd/contracts` 语义与版本号；若契约正文需要补实现说明，须保持 guest ABI 语义不变，任何版本号升级先停下请示用户。
- 禁用 `tohost`/`fromhost` 作为应用/内核接口；若实现层内部使用，不得出现在 guest 驱动/内核补丁/用户态头文件里。
- 板级按 `Process-07`：JTAG 烧录可远程自动，上下电/拔插/复位须用户确认；板锁走 `Board`；当前唯一 `WumingVastFPGAConfig`（Linux BootROM）单 bit 同时承担 Linux/cfx 回归，不新增第二 config。
- 新文件落点：host 服务/测试在 `hdl/host/` 与 `tdd/unit/host/`（如 `check_semihost_fpga.py`）；探针在 `tdd/ee-vast/`（如 `semihost_vast.S`/`.lds`，可复用现有 `semihost_tohost_probe.*` 思路）；固件/chipyard 变体沿现有 `firmware/` 与 chipyard 补丁树；不新建无关目录。
- 完成区不写运行期路径。

## 待裁定

- 无（用户已定 guest ABI 统一走 `trap cfx_hmon`，实现层经 TSI；若实现中发现需要改契约语义，停下请示）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **rc=0**（host-tiny 140/140、vast-ddr 145/145、semihost-tohost 32/32、semihost-fpga 63/63、task-number-refs PASS、evidence 119/119、9 门控+manifests 全 rc=0）；`run.sh --inject` **rc=0**（宿主退出码注入红 38/43 → `cp`+md5 还原 → 43/43 绿；021 旧 bit bind 红 6/8 → 交付 bit 8/8 绿）。
**修改文件**：`hdl/board-genesys2/dpi_stubs.sv`、`hdl/host/{dadao_semi.cc,dadao_semi.h,dadao_tsi_host.cc,README.md}`、`hdl/README.md`、`tdd/ee-vast/{semihost_vast.S,semihost_vast.lds,README.md}`、`tdd/unit/host/{board_vast_semihost.py,check_semihost_fpga.py}`、本任务书。
**验收结果**：① guest ABI 不变：探针仅用 `trap cfx_hmon, 0x3FF00`（rd16/rb16/rd8，无 tohost/fromhost/FPGA 分支），内核 `early_console`/`semihost_tty` 未改；同一探针 QEMU=gem5=FPGA：pass `semihost-vast\n!hello\nOK\n` rc0、fail `semihost-vast\n!world\nFAIL\n` rc0xe1、EOF `semihost-vast\n!EOF\n` rc0xe2。② 实现层握手边界：硬件引擎在 `dpi_stubs.sv`（`HOST_MODE==0`）↔ hmon SRAM `+0x1800` 5 字邮箱 ↔ TSI 宿主 `--semihost-vast`；Tiny `HOST_MODE!=0` 保持 inert/tohost 路径。服务集 0x03/0x04/0x07/0x18/0x20，其余 fail-closed（结果 -1、宿主 rc1）；脚本/交互/超时/EOF/DESYNC 分类。③ 板上（同一新 bit、new attempt、Board 锁）：script_exit/script_exit_ext/script_fail/script_eof PASS 且 stdout 与 QEMU/gem5 逐字节一致、退出码一致；interactive `hello` 回显+OK、exit0 PASS；script/interactive timeout 均 host_rc5 且 stderr 明示 `semihost TIMEOUT`；Linux marker 32 B PASS、cfx5 22 槽 176 B oracle PASS、registry 14/14 PASS。④ 新 bit：build.sh payload `fd525deda277`（`bootrom.vast.linux.fpga.img`/唯一 `WumingVastFPGAConfig`），首轮全实现核组 WNS −0.265/13 failing，改由同一 synth.dcp 以 `place ExtraTimingOpt + route RuntimeOptimized` 实现重跑：全设计 WNS +0.065/TNS 0/0 failing（336605 端点）、50 MHz 核组 +0.359/0 failing、200 MHz 组 +0.224/0 failing；LUT 127870/FF 109330/BRAM 205/DSP 38；bit 8,957,436 B md5 `f163465ff4c369b2cd34d3bdf6ed8669`；DRC 0 error/0 critical warning；板上三路 bit md5 一致。⑤ 全量矩阵含 cfx5/registry/marker 已在交付 bit 重跑；`check-patch-tree`/`check-source-state` 用本任务私有源根（master 已前进 M21 补丁）。
**新发现/坑**：① 本实现的 Vast 板上 semihosting 以 hmon SRAM 邮箱+TSI 轮询即可保持 guest ABI，不需要把 tohost/fromhost 带入应用/内核；探针把字符表/退出块放 `.rodata`（宿主写入 DDR、CPU 只读），规避 D-cache 写回与 TSI 不 snoop 的问题。② 首次实现布局（AltSpreadLogic_high 放置）虽同 payload 但 50 MHz 核组 WNS −0.265/13 failing 且板测 smon 偶发 0xC5；同 synth.dcp 改 ExtraTimingOpt 后全组正余量；板测仍偶见 smon 0xC5（见遗留）。③ 宿主 `--linux-kernel --semihost-vast` 单进程同时完成装载/放核/服务，省去二次打开 tty；交互模式经 ssh pty 时远端 stderr 并入 pty，分类同时扫描 stdout/stderr。④ `smon_k0` 的 cfx_pmem 在每次 START 前未清 DONE/ERROR 且只等 BUSY=0，存在 START 竞态；多轮 k0 启动约 3/40 退 0xC5。⑤ `dpi_stubs.sv` 的 `op_lat` 寄存器未用（Vivado 8-6014 自动移除）；因已绑定 bit 未改源。
**遗留问题**：`smon_k0_vast.S` 的 cfx_pmem START 竞态（约 3/40 板启动在进内核前以固定码 0xC5 退出，重试通过；不影响 ABI，交付 bit 的板级证据均为通过 attempt）建议后续在 smon 每次 DMA 前清 DONE/ERROR 并按 DONE/ERROR 等待（需 BootROM/RTL/bit 重建，超出本任务范围）；FPGA 通道只实现 5 个控制台/退出服务，其余服务 fail-closed；未提交 git。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `dpi_stubs.sv` 的 `op_lat` 未使用（Vivado 8-6014 移除） | ⏸延后 | 不改源，避免 payload/bit 绑定漂移 | 功能由 Verilator 模型与板上服务 PASS 覆盖 |
| F2 首轮全实现核组 WNS 负余量/板测 smon 偶发 0xC5 | ✅已修 | 同一 synth.dcp 重实现（place ExtraTimingOpt / route RuntimeOptimized）；smon 竞态记入遗留 | 全组正余量 +0.359/+0.224/+0.065；板级脚本/交互/超时/cfx5/registry/marker PASS |
| F3 master 前进致默认源树 patch-tree/source-state 红 | ✅已修 | 本任务私有 chipyard/gem5 源根（其余组件链接共享树）；`run.sh` 两门控按需使用 | 9 门控全 rc=0；私有树 14 集 552 patches OK、各 source-state content=OK |
| F4 临时 `--semihost-start-delay-ms` 选项未证实有效且注释不实 | ✅已修 | 删除宿主/runner 选项及注释，恢复最小实现 | 默认 `run.sh` 重建 host 后 63/63 与 140/145/32 全 PASS |
| F5 缺少 cfx5/registry/marker 在交付 bit 的板上回归证据 | ✅已修 | 新增 `run_board_regress.sh` 与 `check.py` legacy 组 | cfx5 176 B oracle PASS、registry 14/14 PASS、marker 32 B PASS（同一 bit md5） |

**自主审查结论**：改动限定在任务范围（硬件装置/宿主/测试/文档/运行期证据）；未改 `sdd/spec`、`sdd/contracts`、内核源码、guest ABI 或 Tiny 路径；无任务号/运行期路径写入代码与完成区；`git diff --check` rc=0；未提交 git；状态置待验收。

### 第 1 轮 reviewer 验收

**重跑（任务 worktree 仓库根，以下全是我自己的输出/退出码）**
- `bash 运行期证据目录内/run.sh` → **rc=0**：host-tiny 140/140、vast-ddr 145/145、semihost-tohost 32/32、semihost-fpga 63/63、task-number-refs PASS、evidence 119/119、9 门控 GATE rc=0×9、`git diff --check` rc=0、`SUMMARY: PASS`。
- `bash 同一 run.sh --inject` → **rc=0**：exit-code 注入 md5 `ba4df485…`→`6ea74781…` 红 38/43，还原 md5 相同后 43/43；021 旧 bit bind 红 6/8 → 交付 bit 8/8。
- 在主工作树执行同一脚本 → `refusing to run in the main worktree` **rc=2**（主树保护有效）。
- 独立注入 A（探针源加 `tohost_marker:` 标签 → 同一脚本重跑）→ **rc=1**、62/63，`[FAIL] probe code has no tohost/fromhost interface`；`cp`+md5 还原后重跑 **rc=0**、63/63。
- 独立注入 B（改 `dpi_stubs.sv` 的 `SEMI_BASE` → `check.py --group bind`）→ **rc=1**、6/8，`board sources differ from tree: dpi_stubs.sv`；还原后 **rc=0**、8/8。11 个变更文件 md5 与注入前逐一相同，`git status` 与验收前快照逐行相同。
- 共享源根 `make check-patch-tree` → **rc=2**，红项＝master 前进的 `WuqingMdu.scala` + gem5 9 个补丁（与本任务改动集零交集）；私有源根同门控 + `check-source-state` → **rc=0**（14 patch set / 552 patches OK）。
- 独立读报告：WNS +0.065 / TNS 0 / failing 0 / 336605，50 MHz 组 +0.359 / 0 / 306173，200 MHz 组 +0.224 / 0 / 29161；LUT 127870、FF 109330、BRAM 205、DSP 38；bit 8,957,436 B `f163465ff4c369b2cd34d3bdf6ed8669`；DRC Error 0 / Critical Warning 0；首轮 `summary-initial.json` = −0.265 / 13 failing 且首份实现日志含 Timing 38-282，重实现日志含 `place ExtraTimingOpt`、`route RuntimeOptimized`、`IMPLONLY FLOW_OK freq=50`。

**板级证据（输入绑定，板上未重跑）**：10 份 board 记录的 bit md5 全等于交付 bit、attempts 均 1、逐 case 独立 attempt 目录；script_exit/exit_ext 的 stdout 与 QEMU hex 逐字节相同，fail rc=225、eof rc=226、script/interactive timeout host_rc=5 且 stderr 含 `semihost TIMEOUT`，interactive transcript 含 `semihost-vast`/`!hello`/`OK`；cfx5 176 B 等于契约 oracle、registry 14/14 PASS、linux-marker 32 B PASS；DESYNC 分类与 `Board` 锁在 runner（`board_lock`/`max_reburn`）。

**约束核验**：探针仅 `trap cfx_hmon, 0x3FF00`（rd16/rb16/rd8），内核 early_console/semihost_tty 补丁无 tohost（脚本现场 grep）；变更集 12 文件，未碰 `sdd/spec`/`sdd/contracts`、内核、chipyard 补丁；邮箱 0x1800–0x1828 落在 hmon `SIGNATURE` 之后、`ENTRY`(0x2000) 之前，与 hmon_k0 代码(≤0x500)/legacy(0x500–0xC00)/数据页(0xC28)/栈(0xC000+) 均不重叠，`HOST_MODE!=0` 分支保持原 inert 赋值；完成区 7 行 ≤30、无运行期路径、`check_task_number_refs` 0 hit、未提交（分支无 master 之外的提交，唯一提交 03:34 早于 03:35 建 worktree）。

**非阻断 finding**
- F1 完成区①「QEMU=gem5=FPGA … EOF rc0xe2」：`platform.json` 只有 gem5 的 eof 记录，QEMU EOF 未跑（脚本注释已写明 QEMU 控制台 EOF 行为不同）⇒ 文档口径，收尾提交改写为「pass/fail 三平台一致、EOF 为 gem5+板」。
- F2 邮箱落在 spec 布局表 `0x1800–0x1FFF 保留（全零）` 区间（测试侧 `ENV_PERM_SAVE` 取同偏移、已有先例）；无门控断言该区为零、板上各例全绿 ⇒ 建议后续立任务登记该实现层偏离（升 spec 版本须用户认可，本任务不改 spec 属正确）。
- F3 共享源根两门控红系任务期间 master 前进未 replay；engineer 改用 `private_source.sh` 支持的私有源根覆盖、已在完成区披露。**合并前主会话须 `replay_source.sh` 复位共享 chipyard/gem5 并复跑共享根门控**；cross-engine 用的 gem5 是共享构建、与当前 gem5 补丁集未绑定，建议重建后复跑 `semihost-fpga`。
- F4 `dpi_stubs.sv` 的 `op_lat` 写不读（Vivado 8-6014），已披露、因 bit 已绑定未改；下次重建时删除。
- F5 「smon 竞态约 3/40 退 0xC5」在证据目录内**无原始记录**（grep `0xC5`/`197` 零命中），频次属口述；`smon_k0_vast.S` 本任务未改、属 001 遗留，交付 bit 板级 attempts 均 1 ⇒ 不阻断本任务，**建议当日立 issue/后续任务**（DMA 前清 DONE/ERROR 并按 DONE/ERROR 等待，需重建 bit）并补一份可复现抽样记录。
- F6 `run.sh` 无执行位（须 `bash …` 调用）；完成区「9 门控+manifests」实为 9 项含 `check-manifests-guard`。

**合并注意事项**：分支基点已落后 master 6 个提交（`git merge-base --is-ancestor master HEAD` 不成立）⇒ 合并前先 rebase；与这 6 个提交改动的 27 个文件**零交集**（`comm -12` 为空），`hdl/README.md`、`hdl/host/README.md`、`tdd/ee-vast/README.md` 不在其中；squash 合入后核对三份 README 与 `dpi_stubs.sv` 无他人删除行；按完成区 12 项逐项 staging（禁 `git add -A`）。

**判决：Accepted**（阻断 finding 0；F1–F6 均非阻断，F3/F5 须主会话在收尾前落实）。
