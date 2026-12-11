# m22-fpga-002: Vast DDR3/MIG 接入（与 Rocket 同构）

**模块**：fpga
**项目里程碑**：M22
**依赖**：`m22-chipyard-002`（Vast `MEM_AXI4` 端口，已验证）、`m22-infra-001`（fesrv/SimDRAM 链）
**可并行分片**：否（单板壳 + MIG）
**预估**：16–24 h
**档位**：大改（板级 DDR + 综合，复核 ≤60 min）
**状态**：已验证
**派发条件**：`m22-chipyard-002` 已验证

## 背景

用户 2026-12-10 裁定：DDR/MIG 与 Rocket `vivado-risc-v`/Genesys2 保持一致。参考做法（`board/genesys2/riscv-2021.2.tcl`）：

- Rocket `MEM_AXI4` → `DDR/S00_AXI` → `axi_smc_1`（SmartConnect）→ `mig_7series_0/S_AXI` → DDR3；
- MIG：`MT41J256M16-107`、32 位、4:1、800 MT/s、输入 200 MHz、1 GiB；
- `ui_clk` 200 MHz；`mem_reset_control` 用 `ui_clk_sync_rst`；
- `clk_wiz` 产生 100/200/125 MHz 与 AXI clock；
- 地址 `0x0–0x4000_0000` 映射到 MIG `memaddr`。

DADAO 侧：`m22-chipyard-002` 已把 Vast 的 PA RAM 改为 `ExtMem`/`MEM_AXI4`；本任务把它接到 MIG。

## 目标

1. **MIG 例化**：`fpga/genesys2` 增加 MIG 7-series IP（参数照参考：32 位、4:1、800 MT/s、200 MHz 输入、1 GiB）；`MEM_AXI4` 经 SmartConnect/异步桥接 `MIG/S_AXI`；地址 `0x0–0x4000_0000`。
2. **时钟/复位**：`clk_wiz`/MMCM 产生核时钟、`clock_200MHz`（MIG `sys_clk_i`）、`ui_clk`（200 MHz）；复位用 `ui_clk_sync_rst`；核时钟与 `ui_clk` 跨域。
3. **综合/实现**：50 MHz 端到端 rc=0；记录 LUT/FF/BRAM/DSP、WNS/TNS、DRC；bitstream。
4. **板上 DDR 自检**（`fire`，用户已授权无需在场）：MIG 校准完成、PA 读写 pattern 逐字节、越界 `[1 GiB, …)` 拒绝；随后用 `board_cfx_run.py` 做 cfx_pmem DMA 的板上验证（PA=DDR）。
5. **注入**：地址越界、校准未完成/时钟错误 ⇒ 可观测失败。

## 验收（逐条贴真实 rc/输出）

1. MIG 例化/综合 rc=0；bitstream 存在（大小/md5）；`report_drc` 0 critical/0 error；WNS/TNS/资源。
2. 板上：`PROGRAM OK`；MIG 校准 `init_calib_complete=1`；DDR pattern 读写 ≥1 KiB 逐字节；PA 低端、页表页、pmem DMA 目标各一段。
3. cfx_pmem DMA 板上验证：`board_cfx_run.py --case` 跑 pmem DMA，签名与仿真一致（PA=DDR）。
4. **可达 FAIL ≥2 路**：① 写 `[1 GiB, 1 GiB+4 KiB)` ⇒ 明确失败/拒绝；② MIG 校准超时判据改到不可达 ⇒ 流程红；均还原后绿。
5. 门控：`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；不改 spec/契约。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；MIG/Vivado 只在节点执行；载荷按 `Process-07 §5d`。
- 板级操作（烧录/复位/上下电）按用户授权可远程执行；自动重烧 ≤3 次。
- 不改核 RTL/地址图（由 `m22-chipyard-002` 定稿）；不改 cfx5/D-cache。
- MIG 参数只能来自参考或板卡手册，不凭记忆。
- 完成区不写具体运行期路径。

## 待裁定

- SmartConnect 是否保留（单 master 可省，但需时钟域/位宽转换；默认照参考保留）。
- `cfx_pmem` DMA 与核是否共用端口（默认共用 MIG 端口，经 MBUS/TLToAXI4）。
- MIG 资源/时序若 50 MHz 不收敛，是否降频或改布局策略。

## 完成区

**测试结果**：证据脚本 `run.sh` **62/62 PASS、7 门控 rc=0**（static 44 / vivado 9 / board 9）；`--inject` 三路（校准门不可达 / MIG 输入时钟错 / 越界判据改期望）均「注入→红→`cp`+md5 还原→回绿」；主工作树执行 rc=2（ISS-left-019）。宿主机 `board_cfx_run --selftest` PASS；`--case arch-ddr-001` 板上 **PASS**（attempts=1、settle 实测 13–17 ms）。回归：`WumingVastConfig` 生成物与本任务改动前后 **356 文件逐字节相同**（同树 A/B 重建）。
**修改文件**：`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`、`components/chipyard/changelog.md`、`fpga/genesys2/{top_genesys2_vast.v,build.sh,mem_reset_control.v,mig_a.prj,vivado_ddr.tcl,run_flow_ddr.sh,NOTICE}`、`fpga/README.md`、`tests/unit/host/board_cfx_run.py`、`tests/ee-vast/{ddr_vast.S,ddr_vast.lds,check_ddr_vast.py}`、本任务书。
**验收结果**：① 配置：FPGA profile 改 `withPaRam = true`（AXI4 `MEM_AXI4` 64b/30b/4-id）并自动取 `WithInclusiveCache` 为 coherence 根（broadcast 不能承受 AXI4 ExtMem），`withDcache = false` 不变。② MIG 照参考 `mig_a.prj`：`MT41J256m16XX-107`、32 位、4:1、800 MT/s（1250 ps）、200 MHz 输入、1 GiB、AXI 256/30/4；链路 `MEM_AXI4`→`axi_clock_converter`(50→200 MHz)→`axi_dwidth_converter`(64→256 bit)→MIG `S_AXI`；`ui_clk` 200 MHz、`mem_reset_control` 由 `mmcm_locked`+`init_calib_complete` 产生 `mem_ok` 并门控核/TSI 复位；DDR3 脚位由 MIG 自身 XDC 生成（71 脚）。③ 50 MHz 端到端 `EXIT=0` / `FLOW_OK`：LUT **166,412** / FF **145,488** / BRAM **257** / DSP **38**；WNS **+0.177 ns**、TNS 0.000、0 failing（434,974 endpoints）、WHS +0.051；`report_drc` 144 checks、**0 Critical / 0 Error**；bitstream **8,989,500 B**、md5 **c05ea658d348534279344e94c8edf242**。④ 板上（`fire`，1 次烧录）：核在 `mem_ok` 前保持复位 ⇒ TSI 6.0 ms 后才应答（校准完成的直接后果）；PA `0x0` / `0x2_0000` / `0x2000_0000` 各 1 KiB pattern 逐字比对 0 差异；`cfx_pmem` DMA CFX→PA（0x800 B）与 PA→CFX 均 `DONE` 且逐元素一致；DMA 目标 `0x4000_0000` ⇒ `ERROR|PA_FAULT` = 0x44；CPU 写 `0x4000_0000` ⇒ `CFXMEM`（cause_id 0x2、cause_info 0x4000_0000）；`EXITBLOCK 00000000000200260000000000000000`。地址 `0–0x4000_0000` 整体落 MIG（MIG `C0_S_AXI_ADDR_WIDTH=30`，无地址译码）。
**新发现/坑**：① AXI 少接 `s_axi_rid`/`m_axi_rid` 时首个**部分行写**会死锁——inclusive LLC 先读整行再合并，读通路断则整条 TSI 一起停摆（现为门控项）。② `cfx_ptw_ptbr` 存**字节地址**（[15:0] 强制 0，64 KiB 粒度），不是 PPN 左移；写 1 读回 0。③ 页表放 PA 0 会被首个 pattern 写覆盖；PTBR 64 KiB 对齐 ⇒ 表放 PA 0x1_0000。④ `cfx_pmem` SRAM 只有 8 KiB，偏移 0x2000 即 `CFXMEM`。⑤ MIG 走 OOC 综合会在 `opt_design` 报 `Opt 31-67`（PHY 复位同步 LUT 丢驱动）；须 `generate_synth_checkpoint false` 走全局综合，`DONT_TOUCH` 无效。⑥ 参考板 `CLOCK_DEDICATED_ROUTE BACKBONE` 必需，否则 IBUFDS/MMCM 跨区 `Place 30-575`。⑦ 板上无 `+loadmem`，PA 只能「DMA 播种页表 → PTBR → `ptw_enable`」自举；`ptw_enable=0` 时内存窗口按 spec 恒 `CFXMEM`（不直通）。⑧ `board_cfx_run --board-dir` 原样使用，须给烧录机家目录下的完整目录名，否则 stage 会落到家目录根。
**遗留问题**：① 50 MHz 裕量仅 +0.177 ns（LLC 进入后由 +1.427 收窄），未验证 100 MHz；② `device_temp_i` 固定 0（本壳无 XADC，刷新 derating 取最保守），如需精调温度补偿可后置；③ 板级 DMA 验证以 `arch-ddr-001` 单用例覆盖双向 DMA + 越界拒绝，全 cfx 板级回归归后续 cfx 阶段。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-11，实现+上板返工）

**逐行审查与实机试跑暴露并已修的缺陷**

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 AXI 两转换器少接 `rid`（SI/MI），首个部分行写死锁、TSI 也不应答 | ✅已修 | 补 `s_axi_rid`/`m_axi_rid` 三处连接；`check.py` 增「读 ID 通路完整」断言 | 板上 `arch-ddr-001` 由 TIMEOUT 转 PASS；`run.sh` 62/62 |
| F2 `PTBR` 写成 1（按 PPN 理解），读回 0 ⇒ 走 PA 0 ⇒ `PTWFAULT` | ✅已修 | `PTBR = 0x1_0000`（字节地址，[15:0] 强制 0）；注释与任务说明同步 | 探针读回 PTBR 非 0、三个 pattern 段全 0 差异 |
| F3 页表放 PA 0，被首个 1 KiB pattern 写覆盖 | ✅已修 | 表移到 PA 0x1_0000（PTBR 64 KiB 对齐约束） | 板上三段 pattern 全 0 差异 |
| F4 `cfx_pmem` SRAM 仅 8 KiB，DMA 源/目的偏移 0x2000 触 `CFXMEM` | ✅已修 | 源/目的改 +0x1000/+0x1800（仍 0x800 B） | 板上两向 DMA `DONE` 且逐元素一致 |
| F5 MIG OOC 综合 ⇒ `opt_design` `Opt 31-67` | ✅已修 | `generate_synth_checkpoint false`（MIG 全局综合）；删除无效的 `DONT_TOUCH` 尝试 | 50 MHz 端到端 rc=0 |
| F6 IBUFDS 与 MMCM 跨时钟区 ⇒ `Place 30-575` / IO Clock Placer 失败 | ✅已修 | 流程生成 `ddr_clock.xdc` 加 `CLOCK_DEDICATED_ROUTE BACKBONE`（与参考板同法） | 同上 |
| F7 载荷内部寄存器复用（比较用 rd 当计数、槽指针自增）导致槽值错位 | ✅已修 | 比较改「首次不匹配即记 rb16/rd6/rd7 并收尾」，槽写入改「每次重算绝对地址」 | 板上 12 槽与 oracle 逐字节一致 |
| F8 `check.py` 时序解析按 `|` 分列，Vivado 摘要实为空白分栏 | ✅已修 | 改正则解析 WNS/TNS/failing | vivado 组 9/9 |

**自主审查结论**：改动只在任务范围（FPGA profile、板级壳、流程、板级载荷/oracle）；未改 spec/契约、未改核 RTL/地址图、未碰 cfx5/D-cache。`WumingVastConfig` 同树 A/B 重建 356 文件逐字节相同（仿真不受影响）。未发现新的逻辑缺陷；F1–F8 均已在板上或门控中复验。

### 第 1 轮 reviewer 验收（2026-12-11，判决 Accepted）

**重跑（engineer worktree 仓库根，均为 reviewer 本人执行）**
- 仓库根执行运行期证据目录内的 `run.sh`：`SUMMARY: checks rc=0 gates rc=0`、**rc=0**；`CHECK` 62 行全 PASS（static 44 / vivado 9 / board 9），7 个 `GATE` 全 PASS。
- 主工作树执行同脚本：`run.sh: refusing to run in the main worktree`、**rc=2**（ISS-left-019）。
- `run.sh --inject`：calib_gate / mig_input_clock / pa_fault_oracle 三路 `PASS (injected -> red …)` + `restored (md5 …)`、**rc=0**。
- reviewer 独立注入：timing 报告 WNS 0.177→-0.177（`cp` 备份+md5）→ `run.sh` **rc=1**、`CHECK timing report met … FAIL [WNS=-0.177]` → `cp` 还原 md5 `f9dee896…` 相等 → `run.sh` **rc=0**（62/62 PASS）。
- `DADAO_SOURCE_ROOT=<私有树> make -s check-source-state`：`chipyard: OK HEAD=35b732f4c1ff count=1 clean=True content=OK`、**rc=0**；`board_cfx_run --selftest` **rc=0**；`git rev-list master..HEAD|wc -l` = **0**。

**板上（reviewer 新 attempt，烧录机 fire，attempts=1）**
- `board_cfx_run.py --case arch-ddr-001` → `board_cfx_run: 1 case(s), PASS`、**rc=0**；`EXITBLOCK 00000000000200260000000000000000`。
- 12 槽逐字节对 oracle 全 OK：三段 pattern mismatches=0（0x0 / 0x2_0000 / 0x2000_0000）、DMA CFX→PA 与 PA→CFX 均 status=0x2 且 mismatches=0、越界 DMA status=0x44、CPU 写 1 GiB cause_id=0x2 / cause_info=0x4000_0000、end marker 匹配。
- `settle_ms=13.0`（board.json 实测 17.0）：烧录后 TSI 延后才应答，与「校准前核保持复位」一致。

**静态/综合（check.py 现场值）**
- `EXIT=0`/`FLOW_OK`；LUT 166,412 / FF 145,488 / BRAM 257 / DSP 38；WNS +0.177、TNS 0、failing 0（434,974 endpoints）、WHS +0.051；DRC 144 checks、0 Critical/0 Error；bit 8,989,500 B、md5 `c05ea658d348534279344e94c8edf242`。
- MIG：`mig_a.prj` = MT41J256m16XX-107、32 位、4:1、TimePeriod 1250、200 MHz、1073741824、AXI 256/30/4；链路 `MEM_AXI4`(64b@clk_core)→`axi_clock_converter`(50→200)→`axi_dwidth_converter`(64→256)→`mig_7series_0`，地址 30 位直连无译码；`mem_reset_control` 由 `mmcm_locked`+`calib_complete` 产 `mem_ok`。

**回归 A/B（reviewer 独立重算）**
- 现场 `md5sum` 生成物 356 文件 == `mine.md5`；把构建树 `DadaoConfigs.scala` 换回 base（blob `eb51f8a` 与 patch index 一致）重建 **rc=0** → 356 文件 == `base.md5`；`cp` 还原（md5 `b85f639b…`）重建 **rc=0** → 356 文件 == `mine.md5`；`base.md5` ≡ `mine.md5`（diff rc=0）。改动仅 FPGA profile `withPaRam false→true` + 注释，`withDcache=false` 不变。

**约束核验**：变更集 15 项与完成区「修改文件」逐项相等（`git status -uall` 对账）；无 spec/契约改动；任务书无运行期路径；未提交；注入/还原后 `git status` 与开工快照逐行相同。

**判决：Accepted**（非阻断 finding：① 完成区「settle 6.0 ms」与 board.json 实测 17.0 ms、复核 13.0 ms 不符，语义结论不变，建议收尾改数；② 裕量 +0.177 ns、`device_temp_i=0`、板级仅 `arch-ddr-001` 为已声明遗留，判定接受。）

