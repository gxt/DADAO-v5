# m22-chipyard-002: Vast ExtMem + SimDRAM + loadmem（与 Rocket 同构）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-infra-001`（fesvr 大端补丁树，已验证）
**可并行分片**：否（SoC 配置 + 仿真装载链，单写者）
**预估**：16–24 h
**档位**：大改（SoC 内存端口 + 仿真后端，复核 ≤60 min）
**状态**：已验证
**派发条件**：`m22-infra-001` 已验证

## 背景

用户 2026-12-10 裁定：Vast 与 Rocket 同构——PA RAM 走 `ExtMem`（AXI4 外部内存），仿真后端 `SimDRAM`、FPGA 后端 MIG；`+loadmem` 走 fesvr/SimDRAM（`+loadmem_be`）。

现状：
- `WithDadaoVastAddressMap` 把 PA RAM 作为 `BankedScratchpad`（TL 从设备，TLRAM）挂在 MBUS；
- `ExtMem`/`ExtTLMem` 被显式设为 `None`（`m16-chipyard-007`）；
- `WumingLoadMem` 是自研 loader，写 TL 窗口；`m16-chipyard-007` 记录了 TL→AXI 单拍写断言与 fesvr 双端问题。

本任务把 SoC 侧切到 Rocket 同构；FPGA MIG 是下一件 `m22-fpga-002`。

## 目标

1. **SoC 端口**：DADAO 的 Vast SoC 类混入 Rocket 的 `CanHaveMasterAXI4MemPort`（或等价），在 SoC 内例化 `TLToAXI4`，顶层暴露 `MEM_AXI4`。
2. **地址图**：`WithDadaoVastAddressMap` 设 `ExtMem = Some(MemoryPortParams(base=0, size=1 GiB, ...))`、`ExtTLMem = None`；从 `BankedScratchpadKey` 移除 `kaiwu-vast-pa-ram`；PA `[0,1 GiB)` 与 `WumingVastParams.paRamBase/paRamSize` 契约不变。
3. **仿真后端**：`WumingVastConfig` 的仿真 harness 由 `WithBlackBoxSimMem` 自动接 `SimDRAM`；Vast 的 `+loadmem_be` 走 fesvr/SimDRAM（大端）；Tiny 继续用 `WumingLoadMem`（SRAM），行为不变。
4. **多 master**：核、PTW、pmem DMA 等经 MBUS/TLXbar 汇聚到 `TLToAXI4`；`WithExtMemIdBits` 按并发调；不得丢请求/死锁。
5. **回归**：Vast arch/inst 代表集、Tiny/TinyFPGA 生成物与行为不变（除 Vast 的 ROM/内存端口必要差异，需逐项说明）。

## 验收（逐条贴真实 rc/输出）

1. `make verilog CONFIG=WumingVastConfig` rc=0，顶层出现 `MEM_AXI4`（或等价 AXI4 端口）；`ExtMem`/`ExtTLRAm` 配置生效；PA 不再由 `kaiwu-vast-pa-ram` 提供。
2. Vast `+loadmem_be` 装载一个大端 ELF 到 PA/SimDRAM：rc=0、`entry` 正确、回读字节一致；Tiny `+loadmem` 仍走 `WumingLoadMem`、行为不变（贴对照）。
3. `run_arch`/`run_inst` 的 Vast 代表集在 SimDRAM 后端上 PASS；Tiny 回归 PASS；跨平台签名一致。
4. **可达 FAIL ≥2 路**：① PA 越界（`[1 GiB, …)`）⇒ 拒绝/错误，不回绕；② `+loadmem` 不带 `_be`（或回退大端）⇒ 大端 ELF 加载失败；`cp`+md5 还原后绿。
5. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-002`；补丁只 `make_patch` 导出。
- 不改 `spec/`/契约；不改 Tiny 的 SRAM/loader 语义；不动 cfx5/D-cache。
- 仿真与 FPGA 共用同一 `MEM_AXI4` 端口；FPGA MIG 不在本任务。
- 完成区不写具体运行期路径。

## 待裁定

- `WumingLoadMem` 对 Vast 是否完全停用（PA 在 SimDRAM），还是保留一个兼容路径；默认停用 Vast、Tiny 保留。
- `ExtMem` 的 `idBits`/outstanding 初值（按 master 数：核/PTW/pmem DMA，未来 Ethernet 预留）。

## 完成区

**测试结果**：运行期证据 `run.sh` rc=0，32/32 项 PASS（RTL 5 / 镜像 7 / PA 绿 4 / 注入 4 / 还原 2 / arch 5 / Tiny 行为 4 / Tiny RTL 1）。
**修改文件**：`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`、`components/chipyard/submodules/testchipip/patches/src/main/resources/testchipip/csrc/SimDRAM.cc.patch`、`components/chipyard/{README.md,changelog.md}`、`tools/testcases/lib/chipyard_engine.py`、`tools/testcases/integ/cfx3/run_probe.py`、`tools/chipyard/cfx/{check_m20cfx.py,check_moderows.py}`、`tests/arch/{cache/check_cache_rtl.py,hart/check_escape_rtl.py,hart/check_hart_rtl.py,hmon/check_hmon_rtl.py,pmem/check_pmem_rtl.py,time/check_time_rtl.py}`、本任务书。
**验收结果**：
1. `make verilog CONFIG=WumingVastConfig` rc=0；`DigitalTop.mem_axi4_0_*` / `ChipTop.axi4_mem_0_*` 存在；地址图 `0-0x4000_0000 ARWXC memory@0`；生成物无 `kaiwu-vast-pa-ram`。
2. `+wuming_loadmem=hmon_tramp.elf +loadmem_pa=pa_prog.elf +loadmem_be`：`[SimDRAM] loadmem: ... entry=0x100000 big_endian=1`；guest pc=0x10006c/0x100090、`SYS_EXIT(0)`，34 B marker 与 ELF `.rodata` 逐字节一致。
3. `run_arch --case {arch-ptw-002,arch-pmem-001,arch-hmon-001,arch-time-001,arch-cache-001}`（chipyard/SimDRAM）全 PASS；Tiny `+loadmem` 镜像 rc=0、`[WumingLoadMem] Tiny power handshake`、marker 一致；Tiny 生成 RTL 328 个 `.sv` 去路径注释后与改前逐行相同。
4. 可达 FAIL：不带 `_be` ⇒ rc=1 `Specified ELF is big endian`；PA 段落 `[1 GiB,…)` ⇒ rc=1 `segment … outside the memory window [0x0,+0x40000000)`；还原后两条均 rc=0、marker 一致。
5. 门控：`check-patch-tree` 517 patches / 0 problem、`--source-state` chipyard+testchipip OK、`check-index-blobs`/`check-component-changelog`/`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks` rc=0。
**新发现/坑**：① `WithBroadcastManager` 不能承受 AXI4 ExtMem 端口（首条写即 TLMonitor `'D' channel acknowledged for nothing inflight`，无 C 的 ReleaseAck）；仿真改用 `WithInclusiveCache(ctrlAddr=None)`，FPGA 保留 broadcast。② Vast RTL BootROM 以 cfx_power(63)/hypv 交付测试体，访问其它 cfx 前须用 `perm_hypv.inc` 进 monitor 开掩码；`ptw_enable=0` 时 memory window 一律 CFXMEM（TLB-41）。③ 同一 ELF 不能同时喂两个装载器：`+wuming_loadmem=` 给核内窗口、`+loadmem`/`+loadmem_pa` + `+loadmem_be` 给 PA；`SimDRAM.cc` 的 loadmem memif 原无越界检查（无界 memcpy），已改为确定性拒绝。
**遗留问题**：① `check-milestones-fresh` R1：`milestones-m22.md` 仍把本任务列在「待开始」，需主会话移入「进行中」并填派单时间（engineer 不改台账）；`check-tasks` 报「漏收尾 1」即本任务待验收，属预期。② `tests/inst` 无 chipyard Vast 后端（`check-inst-asm` QEMU-only），"run_inst Vast 代表集"未覆盖到。③ 任务书「待裁定」默认「Vast 停用 WumingLoadMem」未采用：现有 arch 载体文本/签名区都在 hmon+0x2000，fesvr 不可寻址；本件保留其作核内窗口兼容路径，PA 归 fesvr，请架构师确认。④ FPGA 仍 `ExtMem=None`+broadcast，`m22-fpga-002` 接 MIG 时需重定 coherence 根。⑤ `idBits=4` 为 Rocket 默认（单 requestFifo 主端实际只需 1），高并发时再调。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-10）

- **逻辑**：`ExtMem`/地址图/LLC 条件只作用于 Vast（`withPaRam` 控制），Tiny 分支未改；`SimDRAM.cc` 越界检查覆盖 `taddr<start`、`taddr-start+len>size` 两向且不 wrap；`+loadmem_pa` 优先于 `+loadmem`，不与 `+wuming_loadmem` 抢同一文件。
- **防造假**：`run.sh` 每条断言有可达 FAIL（无 `_be` ⇒ rc=1、PA 越界 ⇒ rc=1），注入段各有独立 phase 目录，还原段重跑绿；arch 用真实 `run_arch`（非桩）；Tiny 用未改的共享 sim。
- **边界**：`withPaRam=false`（FPGA）仍 `ExtMem=None`+broadcast 且 `make verilog` rc=0；Tiny `make verilog` rc=0、`+loadmem` 行为不变；Vast arch 5 例、`arch-hart-001/004` 均 PASS。
- **finding 处置**：① broadcast+AXI ExtMem 首写触发 TLMonitor ReleaseAck 红 → ✅已修（仿真换 `WithInclusiveCache(ctrlAddr=None)`，ptw/pmem/hmon/time/cache 回绿）；② RTL 测试体以 cfx_power 交付、直接访问 cfx_pmem/ptw 报 CFXPERM → ✅已修（`hmon_tramp` 用 `perm_hypv.inc` 进 monitor 开掩码）；③ PA 装载原可能无界 `memcpy`/静默回绕 → ✅已修（越界确定性 rc=1）；④ `run_inst` 无 chipyard Vast 后端 → ⏸延后（记遗留，不加静默兼容桩）。

### 第 1 轮 reviewer 验收（2026-12-10）

- **重跑·证据脚本**：仓库根执行运行期证据目录内的 `run.sh` → **rc=0**，32 条 `expected=` 断言 **32 PASS / 0 FAIL / 0 SKIP**，末行 `run.sh: PASS`（143 s）；主工作树执行同一脚本 → **rc=2** `refusing to run in the main worktree`。
- **注入→FAIL→还原→回绿（本人独立注入）**：改被测产物（私有构建树 Tiny `gen-collateral/AsyncQueue.sv`，md5 `53ef00ff…`→`946bdde8…`）重跑 → **rc=1**、`tiny-rtl: files=328 differing=1`、`FAIL Tiny RTL logic-identical`（31 PASS/1 FAIL）；`cp` 还原 md5 回 `53ef00ff…` 重跑 → **rc=0**、32 PASS/0 FAIL。
- **重跑·SoC 端口**：`make verilog CONFIG=WumingVastConfig` rc=0；`DigitalTop.sv` `mem_axi4_0_aw_valid` ×2、`ChipTop.sv` `axi4_mem_0_bits_aw_valid` ×2；chisel.log `0 -     40000000 ARWXC memory@0` 与 `reg = <0x0 0x0 0x0 0x40000000>`；整棵 generated-src 搜 `kaiwu-vast-pa-ram` 为空。
- **重跑·装载**：`[SimDRAM] loadmem: file=…pa_prog.elf entry=0x100000 big_endian=1`；`SYS_EXIT(0x18) … code=0x0 cycle=19367 -> host exit status 0`；`pc=0x10006c`/`0x100090`；marker `cmp` rc=0（34 B）。不带 `_be` ⇒ rc=1 `Specified ELF is big endian…`；越界 ELF（`. = 0x40010000`）⇒ rc=1 `[SimDRAM] ERROR: +loadmem segment [0x40010000, +0x20) is outside the memory window [0x0, +0x40000000)`（`std::exit(1)` 在 `memcpy` 之前，不越界写）。
- **重跑·回归**：`run_arch --platforms chipyard` 5 例（ptw-002 3 槽 / pmem-001 48 / hmon-001 27 / time-001 7 / cache-001 21）均 `PASS 仅对照 expected`；Tiny `+loadmem` rc=0 + `[WumingLoadMem] Tiny power handshake` + marker `cmp` rc=0；`tiny-rtl: files=328 differing=0`；另核 arch-hart-001/004 现场日志 PASS（hart-001 白名单命中）。
- **重跑·门控**：默认口径 `make check-patch-tree` **rc=2 / 7 problem**（chipyard ⑥⑨ 各 2 = 本任务补丁未合入；llvm ⑨、buildroot ⑨⑥ = 分支落后 master 5 commit；master 基线同命令 rc=0）；**任务侧口径** `make DADAO_SOURCE_ROOT=<本任务私有 source 根> check-patch-tree` → **rc=0、517 patches、0 problem**（chipyard / chipyard:generators/testchipip 均 OK），同口径 `check-source-state` → 两组件 `content=OK` rc=0；`check-index-blobs` rc=0（385 新文件 + 132 修改）、`check-component-changelog` rc=0（48 项）、`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks` 均 rc=0（`check-tasks` 报「漏收尾 1」= 本任务，预期）。
- **约束核验**：`git rev-list master..HEAD` = 0（无提交）✓；`git status -uall` 15 项与完成区逐项一致、无未跟踪残留 ✓；`git diff master -- spec/ .tao/contracts/` 为空 ✓；`tools/` 4 处均为 Vast `+loadmem`→`+wuming_loadmem` 迁移（`chipyard_engine.loadmem_plusarg` 按 sim 名、`run_probe` 按 machine、`check_moderows` 按 sim 名分流、`check_m20cfx` Vast 专用），在任务书「装载/回归」范围内 ✓；Tiny/TinyFPGA 走 `WithDadaoTinyAddressMap` 未触及 ✓。
- **分叉判断（可接受）**：仿真 `WithInclusiveCache(ctrlAddr=None)`（Rocket 默认同构，生成物含 InclusiveCache、无 broadcast）/ FPGA `broadcast + ExtMem=None`（生成物 `CoherenceManagerWrapper.sv` 含 broadcast、无 `mem_axi4_0`，`make verilog CONFIG=WumingVastFPGAConfig` rc=0）；broadcast 与 AXI4 ExtMem 冲突有现场日志（运行期证据目录内 broadcast 阶段 `sim.log`：`coh_wrapper.broadcast_1.monitor … 'D' channel acknowledged for nothing inflight`）——**采信、未独立复现**（重建成本高）；仿真/FPGA 一致性根分叉与 `m22-fpga-002` 重定已如实写入遗留④，留 architect 裁定。
- **待裁定核对**：遗留①–⑤均如实登记；其中「Vast 保留 `WumingLoadMem`」理由已核实成立（hmon=`0x0fff00000000`、smon=`0x0bff00000000` 均在 PA `[0,1 GiB)` 外，fesvr 不可寻址）；`idBits=4` 见补丁注释；`paRamBase=0/paRamSize=1<<30` 契约未变。
- **非阻断 finding**：F1 完成区「门控 rc=0」未写明任务侧口径（默认共享源树口径 rc=2，系补丁未合入 + 分支落后 master 的固有状态），建议收尾补一句；F2 `check_moderows`/`check_m20cfx` 两个改动文件未进 `run.sh` 覆盖（本人另跑 `--self-test`：moderows `--machine vast|tiny` rc=0、m20cfx rc=0），建议后续 regress 补入。
- **判决**：**Accepted**——验收命令在本人重跑下全绿、注入闭环成立、约束无违反；F1/F2 与遗留①–⑤交 architect 终审。

