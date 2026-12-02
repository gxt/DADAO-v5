# m19-chipyard-019: Tiny FPGA config 带出 `uart_tsi` 端口（chipyard 侧）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-fpga-002`（板级 wrapper 与 XDC）、`m19-infra-003`（宿主工具）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：已验证
**派发条件**：已解除（用户 2026-12-03「两件都解开」）

## 背景

TSI-over-UART 的物理层在 chipyard **纯 RTL**（testchipip `UARTToSerial`：`UARTRx`/`UARTTx` + `div = clockFreq / initBaudRate`；`SerialWidthAdapter`；`TSIToTileLink`），**不需要任何厂商 UART IP**。要让 FPGA 顶层能接到 USB-UART 引脚，需要：

1. Tiny 的 FPGA 配置混入 `WithUARTTSIClient(115200)`（`UARTTSIClientKey`），使 `DigitalTop` 暴露 `uart_tsi` 端口（`UARTTSIPort`，见 `iobinders/IOBinders.scala` 的 `CanHavePeripheryUARTTSI` 分支）
2. 端口频率参数与实际时钟一致（`UARTToSerial(tlbus.dtsFrequency, …)`，100 MHz ⇒ 分频 868）

本任务只做 chipyard 侧配置与端口导出，**不改 `fpga/` 板级文件**（接线在后续任务），**不接板**。

## 目标

1. 在 `components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch` 增加一个 FPGA 专用 Tiny 配置（如 `WumingTinyFPGAConfig`）：在现有 `WumingTinyConfig` 基础上混入 `WithUARTTSIClient(115200)`；**不改**仿真用的 `WumingTinyConfig`（避免影响 Verilator harness 与既有回归）。
2. `make verilog CONFIG=<新配置>` 产物中确认：
   - `DigitalTop` 顶层出现 `uart_tsi_0_uart_txd` / `uart_tsi_0_uart_rxd`（或等价命名）端口
   - `UARTToSerial` 实例存在，`div` 常数与时钟频率、115200 匹配（100 MHz ⇒ 868；50 MHz ⇒ 434）
3. 生成物与既有配置的差异仅限新增端口与 UART-TSI 逻辑；Tiny 其余结构（LUT/BRAM 量级、地址图、CLINT/PLIC 仍为 0）不变。
4. 不升版本号；不改 `spec/`、契约。

## 验收（逐条贴真实 rc/输出）

1. `make verilog CONFIG=<新配置>` 真实 rc=0；在生成物中 grep 到 `uart_tsi` 端口与 `UARTToSerial` 实例（贴命中行）。
2. `grep` 生成的 `div` 常数与期望值一致（给实际值与算式）。
3. 既有 `WumingTinyConfig` / `WumingVastConfig` 生成物**逐字节不变**（对比 md5）。
4. 资源影响：新配置相对 `WumingTinyConfig` 的 LUT/FF/BRAM 增量（综合或 `firrtl` 计数），说明 UART-TSI 逻辑（收发器 + 队列 + TL 主口）的量级。
5. **可达 FAIL ≥1 路**：把 `initBaudRate` 改成与宿主不一致的值（如 9600）⇒ 第 2 条的 `div` 断言红；`cp`+md5 还原后回绿。
6. 私有树 `check-patch-tree` chipyard 段 0 problem、`--source-state` base+1 clean、`check-component-changelog`、`check-index-blobs` 真实 rc=0。
7. 不改 `fpga/`、不接板、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-019` 的私有树，共享树只读；**不提交 git**。

## 后续（不在本任务内）

`m19-fpga-004`：`fpga/genesys2/top_genesys2.v` 接 `uart_tsi` → `Y23/Y20`、`m19-fpga-002` 的 XDC 补 UART 引脚、宿主 `uart:` 后端真机往返（读 `VERSION`、写 payload）。
`m19-fpga-005`：`power` 固件实现 `VERSION`/`MAILBOX` 轮询放核（spec §6.2.1 已冻结），端到端跑通「装载 → 放核 → semihosting 结果回传」。

## 完成区

**测试结果**：`run.sh` **24/24 PASS**（rc=0）；`run.sh --inject` PASS（9600 ⇒ `div=5208` 判据红，`cp`+md5 还原后 ⇒ 434 绿、manifest 回 `d95c428d…`）。三份 elaboration（FPGA/Tiny/Vast，私有树）与 pin 树的 Tiny/Vast 均 rc=0。

**修改文件**：`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`（+32/−2 行，`make_patch` 从私有树重导出，非手改；index `a8ba8f7`）、`components/chipyard/changelog.md`（M19 追加一条）。未改 `fpga/`、spec/契约、版本号；未提交 git。

**验收结果**：
① `make verilog CONFIG=WumingTinyFPGAConfig` rc=0；`DigitalTop.sv:17-18` `output uart_tsi_io_uart_txd` / `input uart_tsi_io_uart_rxd`；`FrontBus.sv:370 UARTToSerial uart_to_serial`、`:305 TSIToTileLink tsi2tl`、`:383 SerialWidthAdapter width_adapter`。
② `UARTToSerial.sv:126/147 .io_div (16'h1B2)` = 434；时钟 **50 MHz**（Genesys2 MMCM 默认，`fpga/genesys2/top_genesys2.v`），算式 `50_000_000 // 115200 = 434.027 → 434`（同式 100 MHz ⇒ 868）。新配置用 `WithDadaoFPGA50MHz`（六总线统一 50 MHz），不改 Tiny 的 500 MHz 名义值。
③ Tiny/Vast 生成物与 pin 树**逐字节相同**：358 文件 manifest `790896a5…`、318 文件 `be745b89…`，`diff -r` 空。
④ 资源（结构计数：payload 自 `DigitalTop` 可达的 reg 位宽）：Tiny 145,951 → FPGA 146,279（**+328 位**）；其中 UART-TSI 本体 **+260**（`TSIToTileLink` 231、`SerialWidthAggregator` 26、`SerialWidthSlicer` 2、`UARTToSerial` 1）、TLMonitor +66（`SYNTHESIS` 剔除）、fbus 多一端口 TLXbar +2；**BRAM Δ0**（`*top.mems.v` 逐字节同 `d7746e0e…`）。
⑤ 可达 FAIL：见测试结果（脚本 `--inject`；`cp`+md5 还原、`touch` 后真重建）。
⑥ 私有树门控真实 rc：`check-patch-tree` **0**（474 patches、chipyard 35 段 0 problem）、`--source-state` **0**（chipyard OK、base+1、clean=True）、`check-index-blobs` **0**（362 new-file OK）、`check-component-changelog` **0**（PASS）。

**新发现/坑**：① `UARTToSerial` 的分频取 **FBUS `dtsFrequency`**（`PeripheryUARTTSI.scala:39`），不是 tile 时钟；只加 `WithUARTTSIClient` 会得 4340（500 MHz 名义值）。② `make verilog` 在 `sims/verilator/`（chipyard 根无该 target）；改源后必须删 `.classpath_cache/chipyard.jar` + 该 CONFIG 的 `generated-src` 才真重建。③ `TSIToTileLink.sv` 在 Tiny payload 里也存在（harness 共享文件），"新增"判据要看**可达模块**差而非文件差。④ 207/208 反向隧道自 01:46 起不通（本轮合计 6 次（每机 3 次）`Connection refused`），主控机无 Vivado。

**遗留问题**：**LUT/FF/BRAM 的综合增量未取**——只有结构计数（FF +328 位上限、BRAM 0）；两配置同流程 Vivado synth 需等 207/208 隧道恢复（`m19-fpga-002` 的基线是 018 前 RTL，29 个文件不同，不可混用）。建议转 `m19-fpga-003` 或节点恢复后补一次 synth-only。其余：`m19-fpga-004` 把 `uart_tsi_io_uart_txd/rxd` 接到 Y23/Y20。

## 审阅记录

### 第 1 轮 engineer 自审 · 2026-12-03

**范围**：`DadaoConfigs.scala.patch`（私有树 `make_patch` 导出）+ changelog 一条；未动 `fpga/`、`WumingCore`、gewu。

1. 优先级：`WithDadaoFPGA50MHz`/`WithUARTTSIClient` 排在 `new WumingTinyConfig` 之前（CDE 前项覆盖后项）；实测 `div=434` 证明压过 AbstractConfig 的 500 MHz。
2. 不回归：Tiny/Vast 358/318 文件 manifest 与 pin 树相同，`WumingTinyConfig` 无 `uart_tsi` 端口。
3. 时钟图：`ChipTop.sv` 的 Tiny→FPGA diff 只有 4 个 `uart_tsi` 端口（无非-UART 行）；六总线统一 50 MHz 与原先统一 500 MHz 同构，不引入分频。
4. 补丁可复现：`make_patch` 只改 1 份补丁（34 份 unchanged）；`m19-chipyard-019-verify` 从新补丁重放后源码 md5 `fb67eaaf…` 与交付树一致；`check-index-blobs` rc=0。
5. 证据脚本：仓库根判据（主工作树实测 rc=2）、无 `tee` 吞码、`--inject` 可达 FAIL、还原用 `cp`+md5+`touch`（未用 git 还原）。
6. 诚实性：LUT Δ 未取即写「未量化」，未用 018 前基线冒充。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 初版 `run.sh` 的 `md5sum -c` 在错误 cwd 执行 | ✅已修 | 两处改 `( cd "$PRIV" && md5sum -c ... )` | `--inject` PASS |
| F2 `payload.delta` 误把 `TSIToTileLink.sv` 当新增文件（Tiny payload 亦有） | ✅已修 | 改为 4 个新增文件 + `resource.uart_tsi_modules` 断言可达模块 | `run.sh` 24/24 |
| F3 BRAM Δ 仅靠结构扫描（0 数组）不够硬 | ✅已修 | 新增 `resource.mems_identical`（`*top.mems.v` md5 相同） | 24/24 PASS |

**判决**：无未修 finding；证据 24/24 + 注入红/绿；状态置「待验收」。

### 第 1 轮 reviewer 验收 · 2026-12-03

**重跑（命令 = 仓库根任务 worktree 执行运行期证据目录内的 `run.sh` + 参数；门控 = 私有树源下 `make <目标>`）**：
1. `run.sh`（无参）⇒ **RC=0，`SUMMARY checks=24 passed=24 failed=0`**；逐条与完成区对齐：`div values=[434,434]`、Tiny 358 文件 `790896a5…`、Vast 318 文件 `be745b89…`、FPGA manifest `d95c428d…`、RESOURCE `+328/+260/+66/+2`、BRAM `+0`、`*top.mems.v` `d7746e0e…` 全同。
2. `run.sh`（主工作树执行）⇒ **RC=2** `refusing to run in the main worktree`（仓库根判据实测有效）。
3. `run.sh --inject` ⇒ **RC=0**：9600 ⇒ `values=[5208,5208] rc=1` 红 → `cp`+md5 `fb67eaaf…` 还原 → `[434,434] rc=0`、manifest 回 `d95c428d…`。
4. **独立注入（reviewer 自做，非脚本自带路径）**：私有树源删 `WithDadaoFPGA50MHz` 行（`cp`+md5 备份）→ 删 jar+generated-src 重建 `make verilog` **rc=0**、`io_div=16'h10F4`=**4340** ⇒ 同一 `run.sh` ⇒ **RC=1、4 项红**（`div_constant` 4340、`md5.fpga.restored` `1e431227…`、`gate.patch_tree` rc=2 dirty、`gate.source_state` rc=2 clean=False）⇒ `cp`+md5 相等+`touch` 重建 **rc=0**、`16'h1B2`=434 ⇒ `run.sh` **RC=0 24/24 回绿**。同时坐实「只加 `WithUARTTSIClient` ⇒ 4340」。
5. **门控独立重跑**：`check-patch-tree` **rc=0**（`12 patch set(s), 474 patches OK`、`chipyard: 35 patch(es)`、0 problem/FAIL）、`check-source-state` **rc=0**（`chipyard: OK … count=1 clean=True`）、`check-index-blobs` **rc=0**（`362 new-file patch(es) OK`）、`check-component-changelog` **rc=0 PASS**、`check-knowledge-refs` **rc=0**、`check-tasks` **rc=0**（①含本任务，报告型）。
6. **独立重建 6 次**（私有树 FPGA 注入/还原、Tiny、Vast + pin 树 Tiny、Vast，各现场 `make verilog` rc=0）：Tiny/Vast `diff -r` 空、manifest `790896a5…`/`be745b89…` 与 pin 树同；pin 树源 = master 旧补丁 body（468 行相等）⇒ 仿真配置生成物改前改后逐字节同。

**关键判据**：① 分频源 `PeripheryUARTTSI.scala:39` `UARTToSerial(tlbus.dtsFrequency.get,…)`、`tlbus=FBUS`；`AbstractConfig` 六总线 500 MHz ⇒ 只加 `WithUARTTSIClient` = `500e6//115200`=**4340**（注入实测 `16'h10F4`，说法成立）。② `WithDadaoFPGA50MHz`=`WithUniformBusFrequencies(50.0)` 覆盖 **6/6** 个 BusKey（全仓仅 System/Front/Periphery/Control/Memory/Offchip），FBUS 在内、无漏设 ⇒ `50e6//115200`=434=`16'h1B2`。③ 端口 `DigitalTop.sv:17-18`、实例 `FrontBus.sv:305/370/383` 在位。④ 补丁重导出：patch `index …a8ba8f7`==私有树源 `git hash-object`，patch body 与源逐字节等，verify 树重放 md5 `fb67eaaf…` 同交付树。⑤ 源码面：pin vs 私有树 `DadaoConfigs.scala` diff **仅 +30 行新增**，两仿真配置定义零改动；分支仅 3 文件（任务书/changelog/补丁），`fpga/`、`spec/`、契约、版本号 **0 改动**；共享源树 status 干净、无 FPGA 配置；分支 1 commit `df9d6a38e` **未合入 master、未 push**。

**findings（均不阻断）**：F1 文档数字——完成区「本轮 6 次/机」与 `node-attempts.log`（207×3+208×3＝合计 6、每机 3）不符，README 同笔误，architect 收尾改字。F2 脚本弱点——`check.py` 的 `elab.*` 5 条读存档 `.rc` 而非现场重跑，本轮已由 reviewer 6 次现场 `make verilog`（全 rc=0）覆盖，建议改现场重跑。F3 快照——主树验收前后 `git status` 0→1 行，差异系并行会话 07:45 写的 gem5 任务书（非本任务 3 文件、非本人改动）；重跑 `--inject` 按脚本设计覆盖了证据目录 `inject-9600.log`/`inject-restored.log`（内容即本轮真实输出）。

**披露核**：完成区如实写「综合增量未取（节点不通）」并指向 `m19-fpga-003`，资源数字明标「结构计数」，未冒充综合结果 ✓。
**判决：Accepted**（验收 1–7 全过、约束 0 违反；3 条文档/脚本级 finding 交 architect 收尾处理）。
