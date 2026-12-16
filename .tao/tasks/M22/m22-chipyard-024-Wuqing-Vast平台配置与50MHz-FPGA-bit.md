# m22-chipyard-024: Wuqing Vast 平台配置与 50 MHz FPGA bit

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-023`（Wuqing Vast 核心接入）已合入；`m22-chipyard-021/022`、`m22-linux-001/002/003/004` 的 Vast 平台/bit/BootROM/semihost 基线可用
**可并行分片**：否（FPGA 配置/综合/板上单写者；与 010 可部分并行但共享 config 改动须协调）
**预估**：8–16 h
**档位**：大改（综合 + 板上，复核 ≤90 min）
**状态**：已验证
**派发条件**：无

## 背景

- 023 负责 Wuqing Vast core 的 VM/TLB/PTW/cache/Gewu Vast 面接入；本任务把 Wuqing Vast 接入实际 FPGA 平台：唯一 Vast FPGA config、50 MHz TSI/DDR/MIG bit、BootROM、semihosting 宿主通道，并做板上最小冒烟。
- 继承 M22 已定口径：Vast 全 profile 用 `WithDadaoIncoherentCoherence`（无系统 LLC）；唯一 `WumingVastFPGAConfig` 使用 `bootrom.vast.linux.fpga.img` + `hmon+0x2000` legacy 兼容入口；Wuqing Vast 不自造第二套 BootROM/Linux 链，直接复用 `bootrom.vast.linux.fpga.img`、TSI→DDR host loader、`dpi_stubs.sv` 的 Vast semihost 邮箱实现与 003 的 Linux 镜像/内核维护口径。
- 当前 `WuqingConfigs.scala` 已由 023 加入 `WuqingVastConfig`（sim 基线；reviewer finding③指出当前缺 `WithDadaoNoAtomicNoInterrupts`，本任务在共享 Wuqing Vast 配置补齐）；本任务新增 **唯一的 `WuqingVastFPGAConfig`**（不保留 `WuqingVastFPGALinuxConfig` 一类冗余 config），并复用/整理 `WuqingVastConfig`。
- 当前 master 的 Vast 平台基线：bit 生产/板级用唯一 `WumingVastFPGAConfig` + `bootrom.vast.linux.fpga.img`（legacy cfx 入口）、无系统 LLC、64 KiB L1、semihost hmon 邮箱、003/004 的镜像/显式 shell 入口；Wuqing 应复用这些平台组件与 003 镜像（内核/ABI 与核无关）做最小板级冒烟，不改 Linux 镜像/BootROM。

## 目标

1. **WuqingVastConfig（sim）**：基于 023 的核心/config 接入 `WithDadaoVastAddressMap`、`WithDadaoIncoherentCoherence`、`WithNoUART/WithNoDebug/WithNoBusErrorDevices/WithSerialTLTiedOff` 等 Vast SoC 公共配置；`WithNWuqingTiles(1, WuqingParams(useVM=true, useCache=true, ...))` 与 Vast BootROM/PA RAM/load Windows/semihost 配置（复用 021/022 语义）；确认 elaborate/生成物包含 PTW/cache/pmem/time 等 Gewu 模块。
2. **WuqingVastFPGAConfig（唯一 FPGA config）**：50 MHz uniform bus（`WithDadaoFPGA50MHz`）+ TSI-over-UART（`WithUARTTSIClient(115200)`）+ Vast FPGA BootROM `bootrom.vast.linux.fpga.img`（复用 Linux BootROM 与 legacy cfx 入口，不新增镜像/第二 config）+ DDR/MIG PA RAM 端口 + pass-through coherence + Vast semihost 宿主通道；复用 `board_vast_linux`/`board_cfx_run`/`board_vast_semihost` 现有板级工具，必要时增加 core/config 选择参数（最小改动、不破坏 wuming 路径）。
3. **50 MHz bit**：用 `WuqingVastFPGAConfig` 在 server208（或空闲节点）做全实现（`--route-dir RuntimeOptimized`；place/synth 按当前最优流程），记录 50 MHz 核组/全设计 WNS/TNS/资源/关键路径、bit 大小/md5/payload；绑定当前 Wuqing Vast RTL；若复用 021/022/003 基础只改 config 不改变已有 Gewu RTL，须在完成区说明差异与 bit 绑定。
4. **板上最小冒烟**：新 bit 在 `fire` 新 attempt（Board 锁）上跑最小 Wuqing Vast payload：优先复用现有 Linux marker（`board_vast_linux` 的 marker/`marker_kernel_k0_vast.S` 或 003 的 boot image 最小脚本）验证 `power → hmon_k0 → smon_k0 → Wuqing kernel` 能进入;并跑 Wuqing Vast 基础 cfx/权限/semihost 冒烟（与 `010` 的 RTL 测试口径对应）；失败留现场；完整 Linux shell 由 `m22-linux-005` 负责。
5. **测试入口**：让 `run_arch`/chipyard driver 或 Wuqing 专用脚本能选择 `WuqingVastConfig`（或 sim config 名称/参数），供 010 和后续任务复用；不破坏默认 wuming 平台选择。
6. **可达 FAIL ≥1 路**：如旧/未绑定 Wuqing bit、错误 config/缺 PTW 配置或篡改期望 ⇒ 检查/板上红；`cp`+md5 还原后绿。证据脚本（运行期证据目录内 `run.sh`）：config/elab、综合/bit 绑定、板上冒烟、门控、注入。
7. **文档/门控**：更新 `hdl/chipyard/README.md`/`changelog.md`、相关 Wuqing 文档最小事实；不改 `sdd/spec`/`sdd/contracts` 语义与版本；`check-patch-tree`（私有源树）/`--source-state`、9 门控+manifests rc=0；完成区 ≤30 行、不写运行期路径；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. `WuqingVastConfig`/`WuqingVastFPGAConfig` elaborate/`make verilog` rc=0；Tiny 配置不回归；生成物核对 Vast 地址图/无 LLC/PTW/cache/Gewu 面齐全；无多余 Wuqing linux 专用 config。
2. 50 MHz 综合/实现：EXIT/FLOW_OK、50 MHz 核组/全设计 WNS/TNS/资源/关键路径、bit 大小/md5/payload；bit 绑定当前 RTL；与 021/022/003 基线比较说明差异。
3. 板上新 attempt：bit 本地=板端 md5；Wuqing Vast marker/最小启动与基础 cfx/semihost 冒烟结果（逐项 PASS/失败现场）；Board 锁/重烧记录完整。
4. 测试入口可跑 Wuqing Vast sim config（贴命令/rc）；可达 FAIL ≥1 路（注入→红→还原→绿）。
5. 门控 9+manifests+patch-tree/source-state rc=0；完成区≤30 行、无运行期路径、不提交 git；变更集对账与给 010/005 的交接说明。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-024` + `make_patch`；板级按 `Process-07`：JTAG 烧录可远程自动，上下电/拔插/复位须用户确认；Board 锁；server208/fire 与其它任务串行。
- 不改 `sdd/spec`/`sdd/contracts` 语义与版本号；不改共享 `Gewu*` 内部语义（需要时由 023 统一处理）；不改 Linux 镜像/镜像工具（除非 config 选择必需的最小适配并披露）。
- 不新增第二 Vast FPGA config/BootROM；复用 `bootrom.vast.linux.fpga.img` 与既有 semihost/TSI 实现；Tiny 保持可用。
- 新文件落点沿现有 `chipyard config` 补丁树、`hdl/tools/chipyard/`、`tdd/unit/host/`；临时目录 `/tmp/opencode/m22-chipyard-024/`；完成区不写运行期路径。

## 待裁定

- 若 Wuqing Vast 需要与 Wuming Vast 不同的 BootROM/TSI/semihost 行为（预期不需要），先停下说明，不自行建第二 config；50 MHz 失败按既有口径留现场并报告（不自行降频/改容量）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 rc=0：4 个配置 `make verilog` rc=0、`run_arch` 2 case rc=0、`board_cfx_run --sim-preflight` 2/2、check.py 109/109、9 门控+manifest-check/task-number-refs/scope/git-diff-check rc=0；`run.sh --inject` rc=0（旧 022 bit bind 红；`WuqingVastFPGAConfig` BootROM 换仿真镜像重建后 config 红→`cp`+md5 还原重建回绿且 `SparseTLROM.sv` 相同）；主工作树执行拒绝 rc=2；私有树 `check-patch-tree`（14 集 67 patches chipyard）与 `--source-state` rc=0。
**修改文件**：`docs/core-wuqing-microarch.md`；`hdl/board-genesys2/{dpi_stubs.sv,top_genesys2_vast.v}`；`hdl/chipyard/{README.md,changelog.md}`；`hdl/chipyard/patches/generators/chipyard/src/main/scala/Subsystem.scala.patch`；`hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WuqingConfigs.scala.patch`；`hdl/tools/chipyard/cfx/check_moderows.py`；`hdl/tools/lib/chipyard_engine.py`；`tdd/arch/run_arch.py`；本任务书。
**验收结果**：① `WuqingVastBaseConfig(withPaRam, bootROMImage)` 补齐 `WithDadaoNoAtomicNoInterrupts` 与 Vast 公共配置；`WuqingVastConfig` 仿真基线、唯一 `WuqingVastFPGAConfig`（50 MHz/TSI 115200/Linux FPGA BootROM/DDR-MIG/无 LLC），无第二 Linux config/BootROM；`Subsystem.scala` 在无源 PLIC-less 中断总线接 `NullIntSource`。生成物 `GewuFile/Ptw/Cache(I/D 64 KiB)/Pmem/Time` + `WuqingVastFetch/Mem` 齐全、无 LLC/CLINT/TLPLIC/TLAtomicAutomata，Tiny 配置不回归（Tiny 7/7 PASS）；Vast 仿真 16/16 carrier PASS；`chipyard_engine` 认 `WuqingVast*` 选 `+wuming_loadmem=`，`run_arch --chipyard-config` 可用。② 50 MHz 全实现（server208，payload `befe1d0d37d7`/manifest `befe1d0d37d74a45c0763fffd0800dba`，synth runtimeoptimized/place ExtraTimingOpt/route RuntimeOptimized，9323 s，EXIT 0/FLOW_OK）：核组 `mmcm_clkout0` WNS +1.925/TNS 0/0 failing（373857 端点，最差 `timeGen/count_reg[0]→core/ras/selWrOh_reg[45]` 17.775 ns/39 级）；全设计 WNS +0.126/TNS 0/0 failing（404291 端点，最差在 200 MHz `clk_pll_i` MIG/AXI 组）；LUT 154349/FF 136430/BRAM 205/DSP 38；DRC 0 error/0 critical；bit 8,977,892 B md5 `a0d2203e7f7ed5f6fcdc307007f36eed`；较 003 payload gen +28/−35/改 135，共享 `GewuPtw/Pmem/Time` 生成物不变。③ 板上同一 bit（板端 md5=本地，PROGRAM OK；marker attempt 2、semihost/cfx attempt 1）：Linux k0 marker PASS（32 B 合约前缀）、Vast semihost script PASS（`semihost-vast\n!hello\nOK\n` rc0）、cfx `arch-power-001`/`arch-hmon-001` PASS（各 attempts=1）。④ 交接：010 用 `--chipyard-config WuqingVastConfig`（共享树未建时用 `--chipyard-sim` 指私有仿真器）与 `chipyard_engine`；005 用同一 Linux FPGA 镜像链与 bit md5 `a0d2203e7f7ed5f6fcdc307007f36eed`，`board_linux_run.py --core wuqing --bit <bit> --expect-bit-md5 <md5>` 可跑完整 Linux。
**新发现/坑**：① Vast 无 UART/外部中断源时 `WithDadaoNoAtomicNoInterrupts` 会让 `Subsystem` 的 PLIC-less `intSink` 无向内绑定，需补常量 0 `NullIntSource`；② 本地共享固件产物可能滞后于交付 hex 补丁，BootROM 绑定判据应解交付 hex 补丁按 ROM 有效窗口比对；③ 板级运行前须查 `fire` Board 锁占用（本任务首次 marker 等待期间被交互 shell 占用，未烧录即终止并改用新 attempt）；④ `run_arch --chipyard-config` 默认解析共享源树，任务私有仿真器用 `--chipyard-sim`。
**遗留问题**：未提交 git（由主会话提交/合并）；完整 Linux 到 shell/基本命令归 `m22-linux-005`；完整 Vast 代表集与新增向量归 `m22-testcases-010`；`board_linux_run.py` 的 `wuqing` bit md5 pin 仍为空（005 可填 `a0d2203e7f7ed5f6fcdc307007f36eed`）；无未修自审 finding。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 合并 `WithDadaoNoAtomicNoInterrupts` 后 Vast 无 UART/外部中断源，`Subsystem` 的 PLIC-less `intSink` diplomacy 报 0 向内绑定 | ✅已修 | `Subsystem.scala` 在无 UART 且无外部中断时向 `ibus` 接 `NullIntSource` | `WuqingVastConfig`/`WuqingVastFPGAConfig` elab rc=0，Vast 16/16、Tiny 7/7 |
| F2 BootROM 绑定判据初版用本地共享 canonical 产物（滞后于交付 hex 补丁）导致假红 | ✅已修 | 改为解交付 hex 补丁并按 ROM 有效窗口比对内嵌 `SparseTLROM.sv` | config 54/54 PASS；注入换仿真 BootROM 重建后红、还原回绿 |
| F3 `run.sh` 对 `changelog.md` 误加无任务号断言（changelog 应留任务号） | ✅已修 | 只对 README/microarch 断言无任务号 | docs 5/5 PASS；`run.sh` 默认段 rc=0 |
| F4 板级 remote 抓取 `PROGRAM ERROR` 匹配到 Tcl 源行注释 | ✅已修 | 改为仅匹配行首 `PROGRAM OK/ERROR`，重新抓取 remote 记录 | board 14/14 PASS |
| F5 首次板上 marker 等待 Board 锁时被用户交互 shell 占用，残留 attempt-1 目录 | ✅已修 | 未烧录即终止自身进程，锁释放后以新 attempt-2 完成 | marker attempt 2 PASS（板端与本地 bit md5 一致、PROGRAM OK） |

**自主审查结论**：改动限定在 chipyard 配置/Subsystem 补丁、测试入口两处 Vast 判定与 `run_arch` 选项、板壳/DPI stub 注释、文档/changelog 与本任务书；未改 `sdd/spec`/`sdd/contracts`、共享 Gewu 语义/接口、Linux 镜像/BootROM/guest ABI；无第二 Vast FPGA config；代码注释无任务号与运行期路径；配置/仿真/综合/板上/注入均经真实执行与还原复验；未提交 git；状态置待验收。

### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 内执行，rc 为命令自身退出码）：
- `check.py --group config` → rc=0，54 checks 0 failed（含 4 config 生成物、无 LLC/CLINT/PLIC/atomics、UART 分频 434、BootROM 窗口=交付 hex、Tiny 无 Vast 模块）。
- `check.py --group bind` → rc=0，6 checks 0 failed（payload manifest=暂存文件/私有 gen/板壳 RTL；bit md5 `a0d2203e7f7ed5f6fcdc307007f36eed` 与记录一致；较 003 gen +28/−35/改 135，共享 GewuPtw/Pmem/Time 不变）。
- `check.py --group board` → rc=0，14 checks 0 failed（marker/semihost/cfx 板端 md5=本地、PROGRAM OK 无 ERROR、attempt 目录齐全）。
- `check.py --group synth` → rc=0，24 checks 0 failed（EXIT=0/FLOW_OK、50MHz 核组 WNS +1.925/TNS 0/0 failing 373857 端点、全设计 WNS +0.126/TNS 0/0 failing 404291 端点、LUT 154349/FF 136430/BRAM 205/DSP 38、DRC 0 error/0 critical、bit 8,977,892 B）。
- `check.py --group docs` → rc=0，5 checks 0 failed；`check.py --group entry` → rc=0，6 checks 0 failed。
- `make -s check-patch-tree`（私有源树）→ rc=0，14 patch set(s) 550 patches OK；`make -s check-source-state` → rc=0。
- 抽样 `make verilog CONFIG=WuqingVastFPGAConfig` → rc=0（增量无待做）；抽样 `run_arch --case arch-hmon-001 --chipyard-sim <WuqingVastConfig>` → rc=0，PASS（27 槽）。
- 9 门控+manifest-check/task-number-refs/scope/git-diff-check 全 rc=0（run.sh gates.log 实录）；`run.sh --inject` rc=0（旧 022 bit bind 红→绿；FPGA BootROM 换仿真镜像重建 config 红→`cp`+md5 还原重建回绿且 `SparseTLROM.sv` 相同）；主工作树执行 rc=2 拒绝。

**约束核验**：① 唯一 `WuqingVastFPGAConfig`（无第二 Linux config/BootROM）✅；② 无 LLC/CLINT/TLPLIC/TLAtomicAutomata ✅；③ BootROM 唯一且为 `bootrom.vast.linux.fpga.img` ✅；④ 50 MHz/TSI 115200/MIG PA RAM/semihost 与 Wuming Vast 平台一致 ✅；⑤ Tiny/Wuming 默认不回归 ✅；⑥ `chipyard_engine`/`run_arch` 改动最小无误 ✅；⑦ 无越界改共享 Gewu/BootROM/ABI/sdd ✅；⑧ 11 变更文件与「修改文件」对账一致 ✅；⑨ 完成区 ≤30 行、无运行期路径 ✅；⑩ 未提交 git ✅。

**判决**：**Accepted**。所有快检查全量重跑通过，长跑证据（综合/板上）输入绑定+抽样+注入全过，约束无违反。非阻断 finding：首次 marker attempt 1 未烧录即终止换 attempt 2 的说明仅见叙述、无 attempt-1 独立日志（boarddir 仅 marker-2），与「未烧录」自洽但不可独立复核；boarddir 引用的 `~/fpga/...` 目录已清理，证据以 worktree 内文件为准。
