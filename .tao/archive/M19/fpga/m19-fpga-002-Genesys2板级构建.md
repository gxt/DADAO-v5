# m19-fpga-002: Genesys2 板级构建（`fpga/` 目录 + 时钟/复位/约束 + bitstream）

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-fpga-001`（资源/时序基线）、`m21-chipyard-008`（当前 RTL）
**可并行分片**：否
**预估**：6–10 h
**档位**：大改
**状态**：已验证

## 背景

Genesys2 上板的板级文件此前没有落点。用户 2026-12-02 定：仓库根建 `fpga/` 放板级内容，参考 `.cache/refs/vivado-risc-v`（**其代码允许复用**，MIT，需保留版权声明与来源 NOTICE）。

本任务只做**板级构建**：目录、约束、时钟/复位、wrapper、Vivado 流程、bitstream 生成与时序/DRC 验证。**不接板、不烧录**（硬件操作需用户在場）；TSI/UART 端口与放核链路属后续任务（chipyard 侧的 config fragment 单独立项，等 M20 chipyard 完成后再派）。

## 参考（可复用，保留 MIT 头与 NOTICE）

`.cache/refs/vivado-risc-v/board/genesys2/`：

- `Makefile.inc`：`BOARD_PART=digilentinc.com:genesys2:part0:1.1`、`XILINX_PART=xc7k325tffg900-2`、`CFG_DEVICE=SPIx4 -size 32`、`CFG_PART=s25fl256sxxxxxx0-spi-x1_x2_x4`
- `top.xdc`：系统差分时钟 `AD12/AD11`（LVDS，200 MHz）、复位 `R19`、风扇 `W19`、bitstream 配置项（`UNUSEDPIN pulldown`、`SPI_BUSWIDTH 4`、`CONFIGRATE 50`、`SPI_FALL_EDGE YES`、`CONFIG_VOLTAGE 3.3`、`CFGBVS VCCO`）
- `uart.xdc`：USB-UART `TXD=Y23`、`RXD=Y20`（LVCMOS33）——本任务只把引脚写进 XDC 备用，不接线
- 其顶层流程 `vivado.tcl`：`create_project -part` → `set_property BOARD_PART` → 加源文件 → 综合/实现/bitstream

**不照搬**其 Block Design（它是 RocketChip IP + MIG/DDR + SmartConnect）；Tiny 无 DDR/PCIe。时钟用原语 `IBUFDS + MMCME2_ADV`（chipyard `Series7MMCM` 同款），不用 `clk_wiz` IP。

## 目标

1. 新建仓库根 `fpga/`，内容：
   - `fpga/README.md`：目录说明、时钟树、引脚表、构建与烧录步骤、已知坑
   - `fpga/genesys2/Makefile.inc`：板级常量（值照抄参考）
   - `fpga/genesys2/genesys2.xdc`：时钟/复位/风扇/USB-UART 引脚 + bitstream 配置（从参考裁剪，文件头注明来源与 MIT）
   - `fpga/genesys2/top_genesys2.v`：`IBUFDS` → `MMCME2_ADV`（200 MHz → 目标频率，默认 50 MHz）→ BUFG；复位同步（`R19` + `mmcm_locked`）；`fan_en` 常 1；例化 `DigitalTop`；本任务**不接** UART/TSI
   - `fpga/genesys2/vivado.tcl`：非工程流——`read_verilog`（chipyard `make verilog CONFIG=WumingTinyConfig` 产物 + wrapper）、`read_xdc`、`synth_design`/`opt_design`/`place_design`/`route_design`、`report_*`、`write_bitstream`、`write_checkpoint`
   - `fpga/genesys2/program.tcl`：`open_hw_manager` + `program_hw_devices`（**只写脚本，不执行**）
   - `fpga/genesys2/NOTICE`：来源、MIT 声明、复用范围（板级常量与 XDC 引脚数据）
2. 构建脚本可从主控机把「私有树生成的 Verilog + `fpga/` 目录」打成载荷送到节点执行（`Process-07 §5c`：载荷不进主仓/共享源树、节点目录用完即清、只按自己进程组清理）。
3. 频率：**默认 50 MHz**；若同一流程可零成本再跑 100 MHz，附一次结果（不要求 WNS ≥ 0）。

## 验收（逐条贴真实 rc/输出）

1. `vivado.tcl` 端到端 **rc=0**，`*.bit` 存在（大小与生成时间），`write_checkpoint` 产物在。
2. **时序**（routed）：50 MHz `WNS ≥ 0` 且**余量 ≥ 0.5 ns**（带 shell 后与无 shell 的 +0.147 不同，如实报）；给 TNS / failing endpoints / 最坏路径起止点。
3. **DRC**：`report_drc` 无 critical（bitstream 生成前置）；bitstream 生成日志有 `write_bitstream Complete`。
4. **资源**：LUT/FF/BRAM/DSP 与 `m19-fpga-001` 基线（当前 RTL 为 LUT 70,961 / FF 37,171 / BRAM 68 / DSP 38）对比，shell（IBUFDS/MMCM/BUFG + 复位同步）新增应 < 1% LUT；超出须解释。
5. **可达 FAIL ≥2 路**（注入→红→`cp`+md5 还原→回绿）：
   - 把 XDC 时钟周期改到明显不可达（如 2.5 ns）⇒ WNS 红且 bitstream 仍能生成（证明判据可观测）
   - 把 `MMCME2_ADV` 的 `CLKFBOUT_MULT_F`/`CLKOUT0_DIVIDE_F` 改到 VCO 范围外（或把时钟引脚改成非法引脚）⇒ 实现/DRC 报错
6. **确定性**：同一输入连跑两次，WNS 差 < 0.5 ns、资源完全相同；两次 bitstream 的 md5 是否相同如实记录（不强制）。
7. 文件落点只在 `fpga/` 与本任务书；**不改** chipyard 补丁、`spec/`、契约、`Makefile`；不升版本号；**不接板、不烧录**。
8. `check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` 真实 rc=0。

## 约束

- 独立 `git worktree`（分支 `m19-fpga-002`）；**不提交 git**。
- Vivado 只在节点（`server207`/`server208`）执行，主控机无 Vivado；仓库修改只在主控机；载荷与节点目录按 §5c 处理，节点 `~/m19/<payload>/<freq>/` 用完即清。
- 复用参考代码必须保留 MIT 版权头，并在 `fpga/genesys2/NOTICE` 与 `fpga/README.md` 注明来源与复用范围。
- 引脚/器件常量**只能来自参考或板卡手册**，不得凭记忆写；不确定的（如 LED 引脚）宁可不接。
- 完成区 ≤30 行，不写具体 `.work/**` 路径。

## 完成区

**测试结果**：50 MHz Explore rc=0：WNS **+0.024** / TNS 0.000 / 0 failing（104014 endpoints），bit 5,227,727 B；50 MHz Default rc=0：WNS **−0.483** / TNS −13.582 / 82 failing，bit 5,225,327 B；100 MHz rc=0：WNS **−10.611** / TNS −89,526.969 / 24,346 failing，bit 6,477,375 B。`WNS ≥ 0` 达成（Explore），**`余量 ≥ 0.5 ns` 未达成**（+0.024，差 0.476 ns）。资源 LUT 70,329 / FF 36,386 / BRAM 68 / DSP 38（基线 70,961 / 37,171 / 68 / 38；shell LUT −632，<1%）；DRC 101 warning / 0 error，`write_bitstream completed successfully`。

**产物**：50 MHz Explore bit md5 `376d165276c40d4835e34db9de1750fd`（23:16）、Default `bd6f815779f78b781eaaa8d3800cac50`（22:16）；100 MHz `a5d86fe45ae7c07dd793cc9f559ca742`（22:17）；3.5 ns 注入 `ea35d38d25a1446c4aaa4138ef98d5e0`（01:14）。两次确定性 bitstream md5 因结果未取回暂缺。

**修改文件**：`fpga/README.md`、`fpga/genesys2/{Makefile.inc,genesys2.xdc,top_genesys2.v,dpi_stubs.sv,vivado.tcl,run_flow.sh,build.sh,program.tcl,NOTICE}`、本任务书。未改 chipyard/spec/契约/Makefile，未升版本号，未接板/烧录。

**验收结果**：`vivado.tcl` 端到端 rc=0（synth/opt/place/route/bitstream）；`routed.dcp` + `synth.dcp` 均在；DRC `Checks found: 101`、0 error；两次 `write_bitstream` 日志均含 `completed successfully`/`Bitgen Completed Successfully`。注入：3.5 ns 输入时钟 rc=0、WNS −6.848、bitstream 仍生成（6,505,587 B）；2.5 ns 输入时钟 rc=1、`PDRC-34`（FVCO 2000 MHz 越界）、无 bitstream；重复引脚 rc=1、`NSTD-1`/`UCIO-1`。`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks` 真实 rc=0。

**新发现/坑**：① `DigitalTop` 输出悬空时 `opt_design` 会把整核裁掉（synth 仍报 73k LUT）；须对输出 `KEEP` + 实例 `DONT_TOUCH`，否则 routed util 为 0。② MMCM VCO 由约束反推：2.5 ns 输入使 VCO=2000 MHz 触发 `PDRC-34`，不会生成 bitstream；合法可观测的「不可达时钟」取 3.5 ns（VCO 1429，核心 14 ns）。③ 不存在的 `PACKAGE_PIN AD99` 只报 critical warning 并被丢弃，不构成硬失败；重复引脚才触发 `NSTD-1/UCIO-1`。④ MMCM 输出时钟 `mmcm_clkout0` 自动派生，无需手写 generated clock。⑤ **板上 DPI/host 型 semihosting 不可用**：`dpi_stubs.sv` 把 `WumingSemi.resp_valid` 恒 0，而 `WumingCore` 离开 `sSemi` 必须 `io_semi_resp_valid`，走 DPI 会**死锁**；`WumingLoadMem` 同理仅服务仿真。板上必须走 `tohost/fromhost` 轮询通道（`spec/Kaiwu-测试机运行环境.md` §6.4），由 `m19-chipyard-019`（TSI 端口）、`fpga-004`（接线）、`fpga-005`（tohost 放核与结果回传）承接。

**遗留问题**：① **余量 ≥0.5 ns 未达成**——按用户 2026-12-03 口径，属 `m21-chipyard-009`（fpSlow rounder `split=2`，无 shell 50 MHz −0.636→+0.147）依赖；018 合入后需重测 50 MHz 单档（~40 min），本任务不改 RTL/约束/策略。② **两次确定性未取回**——restored Explore 已启动，但节点反隧道于 01:46 起中断（`server207`/`server208` 端口不可达），结果未能回收；该确定性项转 **`m19-fpga-003`**（fpga-003 目标 3），恢复后补跑并核对 WNS 差 <0.5 ns、资源完全相同。③ 100 MHz 仅作附加数据点，WNS −10.611 不要求收敛。④ 运行期节点目录（restored Explore 载荷）待取回并删除（隧道中断）。

## 审阅记录

### 第 1 轮 reviewer 验收 · 2026-12-03 03:11

**判决：Needs Revision**（唯一阻断：semihosting 披露缺失；其余 7 项复核点全部通过）

**重跑（reviewer 亲跑，真实输出/退出码）**

1. 证据脚本：任务 worktree 内执行运行期证据目录 `m19-fpga-002` 的 `run.sh check` ⇒ **rc=1**，`RESULT FAIL (4 failing checks)`：`wns_margin_ge_0.5` actual=0.024、`restored.vivado_rc`、`determinism.wns_diff_lt_0.5`、`determinism.resources_equal` actual=missing；其余 35 项 PASS。与工程师留存 `check.log` 逐行一致（未见改写/美化）。
2. 同一 `run.sh` 在主工作树执行 ⇒ `refusing to run in the main worktree`，**rc=2**（仓库根判据生效）。
3. 门控逐条：`make check-dirs` **rc=0**、`check-no-residue` **rc=0**、`check-knowledge-refs` **rc=0**、`check-tasks` **rc=0**（其报告型提示 4/9 不阻断）。
4. 原始 rpt 现场取值：Explore `WNS +0.024 / TNS 0.000 / 0 failing / 104014 endpoints`；Default `−0.483 / −13.582 / 82`；100 MHz `−10.611 / −89526.969 / 24346`；`util_route` LUT 70,329 / FF 36,386 / BRAM 68 / DSP 38；`drc.rpt` `Checks found: 101`（4 行全 Warning，0 Error / 0 Critical）；bit 5,227,727 / 5,225,327 / 6,477,375 / 6,505,587 B，四个 md5 与完成区逐一相同；日志含 `write_bitstream completed successfully`、`M19_FPGA002 FLOW_OK`。
5. 三路注入原始日志均在：3.5 ns（`CLKIN1_PERIOD bound to: 3.500000`）**rc=0**、WNS −6.848、bit 仍生成；2.5 ns（`CLKIN1_PERIOD 2.50000`）**rc=1**、`ERROR: [DRC PDRC-34]`（FVCO 2000 MHz）、无 `*.bit`；重复引脚 **rc=1**、`ERROR: [DRC NSTD-1]` + `[DRC UCIO-1]`（problem port `reset_btn_n`）、无 bitstream。载荷副本 `genesys2.xdc`/`top_genesys2.v` md5 已回到与 base 相同。
6. 独立注入复跑：按指示未修隧道、未重跑 Vivado；改以「脚本自身 rc=1 + 4 项 FAIL」证明 `check.py` 有可达 FAIL、非恒真。
7. 快照：主树与任务 worktree `git status --porcelain -uall` 验收前后均为空；`fpga/` 10 文件 md5 已记录；本轮未改任何交付物（仅覆盖重写证据目录的 `check.log`，内容与原一致）。

**约束核验**

- 落点/范围：`git diff master...HEAD` 仅 `fpga/` 10 文件 + 本任务书；主树无 `fpga/`；未动 chipyard 补丁/spec/契约/Makefile，未升版本号，未接板烧录。
- 引脚常量：与参考 `board/genesys2/{Makefile.inc,top.xdc,uart.xdc}` 逐项相同（board part、`xc7k325tffg900-2`、`SPIx4 -size 32`、`s25fl256sxxxxxx0-spi-x1_x2_x4`、AD12/AD11 LVDS 5.000 ns、R19、W19、Y23/Y20 注释备用、bitstream 7 项配置），**无凭记忆引脚**。
- MIT：`NOTICE` 含来源仓库 + commit `f87e85f7…` + 复用/未复用范围 + 完整 MIT 版权文本；XDC、`Makefile.inc` 头部注明来源。
- stub：两 stub 纯常量空实现；端口名/宽度对齐生成包装（`req_ret` 5:0↔`6'h8`、`req_op` 7:0、`addr/data` 64、`mask` 8、`mem_rdata` 64 位拼接）、参数名覆盖实参全集，综合日志无宽度告警。
- 可复现：载荷 `payload.manifest` 逐文件 md5（315 项，`md5sum -c` OK）；载荷只进运行期 staging 与节点任务前缀目录，chipyard 树走 `private_source.sh` 私有树，不进主仓/共享源树。
- 诚实性：`WNS ≥ 0 达成（Explore）`、`余量 ≥ 0.5 ns 未达成（差 0.476）`、`确定性复跑未取回（01:46 隧道中断）` 三项均如实写。

**阻断项（唯一）**：`fpga/README.md` 与本任务书**均未写**「板上 semihosting 走 tohost 而非 DPI」。RTL 依据：`WumingCore` 的 `state==5'h5` 即 `io_semi_req_valid`，离开该状态必须 `io_semi_resp_valid`，而 `dpi_stubs.sv` 把 `resp_valid` 恒 0 ⇒ 板上一旦走 host 型 semihosting 即死锁；现有唯一披露是 `dpi_stubs.sv` 注释「semihosting is not used on the FPGA (UART path instead)」，而本任务 UART 未接线，措辞不实。**改法**：`fpga/README.md`「Known pitfalls」与本任务书完成区各补 1–2 行（DPI 路径板上死锁、须走 `tohost/fromhost` 轮询通道 `spec/Kaiwu-测试机运行环境.md §6.4`、host 侧属后续任务），并订正该注释；改后 `make check-knowledge-refs` 仍须 rc=0。

**非阻断 finding**：① 完成区遗留④写了节点家目录运行期路径（AGENTS §5「任务书不写运行期路径」），改「运行期节点目录」措辞；② 完成区未写确定性项「转 `m19-fpga-003`」（fpga-003 目标 3 已承接）；③ 证据目录内 `payloads/inject-vco` 不存在（2.5 ns 原始日志在 `collected/inject-vco/50`，远端目录名为 `ev-inject-clock-*`），建议 README 注明注入标签↔收集目录映射。

**采信未复验**：Vivado 运行本身与节点侧目录清理（隧道中断，按指示未重跑、未修隧道）。

### 第 1 轮 engineer 返工（2026-12-03）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| semihosting 披露缺失（阻断） | ✅已修 | `fpga/README.md` Known pitfalls 增「板上必须走 tohost」；`dpi_stubs.sv` 注释订正为「DPI 请求会死锁」；完成区⑤补限制与 `m19-chipyard-019`/`fpga-004`/`fpga-005` 承接 | `grep -n "tohost\|deadlock\|sSemi"` 命中 README/注释；门控 rc=0 |
| 完成区遗留④写节点家目录运行期路径 | ✅已修 | 改为「运行期节点目录（restored Explore 载荷）」 | `check-knowledge-refs` rc=0 |
| 完成区未写确定性转 fpga-003 | ✅已修 | 遗留②明确「转 `m19-fpga-003`（目标 3）」 | 任务书该行 |
| 证据缺注入标签↔收集目录映射 | ✅已修 | 运行期证据目录 `README.md` 记录 `payloads/inject-vco` ↔ `collected/inject-vco` 及远端 `ev-inject-clock-*`，并重建 `payloads/inject-vco`（manifest id `25d95968640e`） | `payload.manifest` md5 与远端目录后缀一致 |

**复验**：`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks` 均 rc=0；仅改文档/注释/任务书，未改 RTL、XDC 时钟定义、directive 或综合产物。

### 第 2 轮 reviewer 验收 · 2026-12-03 03:18

**判决：Accepted**（只验返工项 `be34c560d`；第 1 轮已核项不重开）

1. `fpga/README.md`「Known pitfalls」新增条目逐字核过：板上必须走 `tohost/fromhost`（`spec/Kaiwu-测试机运行环境.md` §6.4）、`WumingSemi.resp_valid` 恒 0 ⇒ `WumingCore` 离不开 semihosting 状态即**死锁**、`WumingLoadMem` 仅仿真（stub 只放 `initDone`），并指到 `m19-chipyard-019`/`fpga-004`/`fpga-005` 承接。`sSemi` 已对私有 chipyard 源核实：`val sSemi = states(5)`、`io.semi.req.valid := state === sSemi`、`semiW0 = state === sSemi && io.semi.resp.valid`。
2. `dpi_stubs.sv`：`git diff 6e3bb6003 be34c560d` 过滤增删行后**无任何非注释行**；全文 `grep "UART path"` ⇒ none；新注释与实现（`resp_valid=0`、`done=1`）一致。
3. 完成区：`grep "~/m19"` 仅命中原始「约束」段占位 `<payload>/<freq>`（非完成区、非具体路径）；遗留④已改「运行期节点目录」，遗留②已写「转 `m19-fpga-003`（目标 3）」。运行期证据目录新增 `README.md`，含 `payloads/inject-vco` ↔ `collected/inject-vco/50` ↔ 远端 `ev-inject-clock-25d95968640e` 映射；重建载荷 `payload.manifest` md5 前 12 位 = **`25d95968640e`**，与 `driver.log` 远端后缀逐字一致，其 XDC 为 `create_clock -period 2.500`、内含 `dpi_stubs.sv` 为改动前版本（`94f1483b…`），`md5sum -c` OK。交叉印证：base 载荷 id `a8658a56732e` == `collected/base/50/out/drc.rpt` 内远端 `ev-explore50-a8658a56732e`。
4. 范围：`git show --stat be34c560d` 仅 3 文件（`fpga/README.md`、`fpga/genesys2/dpi_stubs.sv`、本任务书），RTL/XDC/`vivado.tcl`/directive/综合产物未动——`collected/base/50/out/top_genesys2_50mhz.bit` md5 仍 `376d165276c40d4835e34db9de1750fd`（mtime 未变），`run.sh`/`check.py`/`driver.log` md5 与第 1 轮逐字相同。
5. 门控（本轮亲跑）：`make check-dirs` **rc=0**、`check-no-residue` **rc=0**、`check-knowledge-refs` **rc=0**、`check-tasks` **rc=0**；主树与任务 worktree `git status --porcelain -uall` 均为空。
6. 未提交 git；第 1 轮记录原样保留。

**残留（不阻断）**：证据 README 写 `run.sh inject-vco now reproduces it`，但仓库 `dpi_stubs.sv` 注释已改，重跑会得到不同 manifest id（同文后半已自注「只改 manifest md5」）；任务书/README 引用任务号用 `fpga-004`/`fpga-005` 简写（建议写全名）。
