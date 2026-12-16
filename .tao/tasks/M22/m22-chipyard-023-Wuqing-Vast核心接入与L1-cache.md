# m22-chipyard-023: Wuqing Vast 核心接入（VM/TLB/PTW 与 L1 cache）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-021/022`、`m22-linux-001/002/003/004` 均已合入 master；本任务可派单
**可并行分片**：否（wuqing RTL/Gewu 核接口单写者）
**预估**：16–24 h
**档位**：大改（RTL/Gewu/核接入，复核 ≤90 min）
**状态**：已验证
**派发条件**：无

## 背景

- rtl-wuqing 已在 Kaiwu-Tiny 上验证完成（M21 归档）；当前 `WuqingParams` 仍硬编码 Tiny-only：`require(!useVM && !useCache)`，`useVM/icache/dcache` 固定为 None；`WuqingGewuParams` 只配 `cfx_hmon`/`cfx_power`（加测试用 `cfx_hart`）；`WuqingTile` 只有取指/访存两个 TileLink 主口，无 `GewuCache`/`GewuPtw`/`GewuPmem`/`GewuTime` 等 Vast 面。
- M22 已有可复用的共享 Gewu 实现：`GewuFile`、`GewuPtw`（TLB/walker/PTE 缓存）、RocketChip 形 64 KiB/侧 `GewuCache`（命中 2 拍、TrueLRU）、`GewuPmem`、`GewuTime` 等；Vast 无系统 LLC、pass-through coherence（021 已定）；Vast `hmon_k0`/`smon_k0`、Linux ABI、semihosting 宿主通道和外部 initramfs 镜像链已在 M22 打通。
- 本任务只做 **Wuqing core 的 Vast RTL 接入**（仿真可 elaborate/跑通），不建 FPGA bit、不改 Linux 镜像/宿主链；FPGA bit/板上冒烟归 `m22-chipyard-024`，Vast RTL 覆盖率归 `m22-testcases-010`，Linux 启动归 `m22-linux-005`。
- 当前 master 已合入 003/004：Wuming 已能在 Vast FPGA 启动 Linux 到 shell（bit `d05fb2a5…`/vmlinux `61f85ccc…`/minifs 425 applets，显式 `fpga-linux-shell` 入口可用）；003 的 `GewuFile` 异步入口 `intr.valid&&ack` 同拍 `runMode/curCfx` 修复、`cfx_cache` supv 权限/内核 cache 维护、smon_k0 DMA 修复等共享基线与 021（去 LLC、64 KiB L1）均已落地；Wuqing Vast 应复用这些 Gewu/BootROM/镜像链，不重复实现。

## 目标

1. **放开 Tiny-only 参数并保持 Tiny 不回归**：`WuqingParams` 允许 `useVM=true/useCache=true`；`WuqingParams` 的 Vast 配置接入 Vast 地址图/PA RAM/load windows（复用 `WithDadaoVastAddressMap`/`WithDadaoIncoherentCoherence`，不引入系统 LLC）；Tiny 配置仍 require 无 VM/cache，生成物/行为不回归。
2. **核内取指/访存接入 VM/TLB/PTW/缓存**：按 `docs/core-wuqing-microarch.md` + 共享 `GewuPtw`/`GewuCache` 接口（ADR-0069 D3）接：
   - 取指路径接 I-cache（64 KiB/侧，RocketChip 形、命中 2 拍）与 PTW/翻译；`s0/s1/s2/fq`、outstanding fetch/redirect 与 PTW 查询协同；
   - MEM 单次访存/迭代器接 D-cache（64 KiB/侧，write-back/write-allocate，PTW 第二请求口）、PTW/walker 与同步 `cfx5` clean/invalidate/flush 维护（all/单行/区间，PA 区间语义）；PTW 页表访问/页表写入可见性按 003 的 cache 维护规则；
   - 页权限/异常（PTWFAULT/CFXMEM/CFXPERM/MALIGN 等）在 WB 提交边界保持精确；核内窗口（SRAM/hmon/BootROM/cfx）与内存窗口路由按 Vast/Tiny 既有口径；
   - 缓存/PTW 访问与核内 `cfx2rd/cfx2rc` 单 `addr` 端口仲裁保持 Gewu 协议；不复制/私改 Gewu 内部实现（共享模块需要的最小通用扩展须在完成区/待裁定说明）。
3. **Vast Gewu cfx 面**：`WuqingGewuParams` 增加 Vast profile：按 `sdd/spec/Kaiwu` 的 Vast 实现集（cfx0/2/3/4/5/15/32/61/62/63；cfx33 blk 按 FPGA 现有范围不实现/配置化）配置 `GewuFile` 寄存器行、复位/权限/supv 权限面，接入 `GewuPmem/Time/Uart` 端口预留与 `GewuPtw/Cache` 状态；hmon/smon/kernel 启动链所需权限与 `GewuFile` 接口保持一致。
4. **验证桥接准备**：提供 `WuqingVastConfig`（sim 基线）或在 `WuqingConfigs` 中可 elaborate 的 Vast 配置（供 024 扩展 FPGA 配置、010 跑测试）；确保 `make verilog`/elaboration 无 error，Vast 生成物具备 PTW/cache/PMEM/TIME 等 Gewu 模块。
5. **可达 FAIL ≥1 路**：例如把 Vast 配置误改回 `require(!useVM)`/缺 PTW/D-cache 维护错误 ⇒ elaboration/结构或功能测试红；`cp`+md5 还原后绿；保留证据脚本（运行期证据目录内 `run.sh`）。
6. **文档/门控**：最小更新 `docs/core-wuqing-microarch.md`/`hdl/chipyard/README.md`/`changelog.md` 的 Vast 接入事实；不改 `sdd/spec`/`sdd/contracts` 语义与版本号；`check-patch-tree`（私有源树）、`--source-state`、9 门控 + manifests rc=0；完成区 ≤30 行、不写运行期路径；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. `WuqingVastConfig`/Tiny config 均能 elaborate；Tiny/TinyFPGA 生成物与行为不回归（列出对照）；Vast 生成物中 `GewuPtw`/`GewuCache`/`GewuPmem`/`GewuTime`/GewuFile 连接与参数可核。
2. VM/PTW/cache/cfx5 维护/cfx 权限的 RTL 结构/功能基本验证通过（可编写或沿用最小 chipyard smoke；完整 Vast 代表集归 `m22-testcases-010`）；关键接口/参数表与 `docs/core-wuqing-microarch.md`/ADR-0069 对照。
3. 可达 FAIL ≥1 路（注入→红→`cp`+md5 还原→绿）；`run.sh` 默认/注入 rc=0。
4. 门控 9 项 + manifests + `check-patch-tree`/`--source-state`（私有源树口径）rc=0；未改 sdd/spec/contracts、未提交 git；完成区 ≤30 行、无运行期路径。
5. 变更集与完成区「修改文件」逐项对账；给出给 024/010/005 的接口/配置交接说明。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-023`，补丁只 `make_patch`；不提交 git。
- 不改 `sdd/spec`/`sdd/contracts` 语义与版本号；不改 Linux BootROM/semihosting guest ABI/镜像（归 003/005）；不新增第二 Vast FPGA config（024 负责唯一 `WuqingVastFPGAConfig` 规划）。
- 复用共享 `dadao-gewu` 模块，不造私有 wrapper/私有 Gewu 接口；Tiny 行为不回归；现有 `WuqingTinyConfig`/`WuqingTinyFPGAConfig` 保持可用。
- 新文件落点：chipyard 生成器补丁按现有 `dadao-wuqing`/`chipyard config` 树；测试/驱动若要临时落点沿现有 `hdl/tools/chipyard/`、`tdd/unit/host/`；不新建无关目录。
- 临时目录 `/tmp/opencode/m22-chipyard-023/`；完成区不写运行期路径/宿主绝对路径；代码注释不写任务号。

## 待裁定

- 若 Vast 接入需要共享 `Gewu*` 模块新增通用参数/端口（影响 wuming/已有测试），先记录最小接口方案；若触及 Gewu 语义/契约变更停下请示，不私自改共用行为。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 rc=0：三配置 `make verilog` rc=0、Vast/Tiny sim 构建 rc=0、结构检查 34/34；既有 arch carrier 功能 smoke Vast 16/16（`arch-ptw-002/006/010/013/016/022`、`arch-cache-001/002/003`、`arch-hart-004(umon)`、`arch-hmon-001`、`arch-smon-001(smon)`、`arch-pmem-001`、`arch-time-001/002`、`arch-power-001`）；Tiny 同源回归 `run_inst_tiny --books-root tdd/inst` 7/7（ld/st、cs/br、cfx2rd、trap，chipyard==qemu）；9 门控（含 manifests-guard）与 scope 检查 rc=0；`run.sh --inject` rc=0（注入 `WuqingVastParams` 改 `useVM=false/useCache=false`：elab rc=2 且 structure rc=1 红；`cp`+md5 `17b4e74b6fa00c6e19b53ca34b40c441` 还原、重建 structure 34/34 绿且 `WuqingCore.sv` 与注入前逐字节相同）；主工作树执行 `run.sh` 拒绝 rc=2；`manifest-check`/`check-task-number-refs` rc=0；私有源树本任务文件 `git diff --check` rc=0。
**修改文件**：`docs/core-wuqing-microarch.md`；`hdl/chipyard/{README.md,changelog.md,series}`；`hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WuqingConfigs.scala.patch`；`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/{WuqingBench,WuqingBuses,WuqingCore,WuqingExecute,WuqingFrontend,WuqingId,WuqingMemory,WuqingParams,WuqingTile,WuqingWriteback,WuqingVastFetch,WuqingVastMem}.scala.patch`；本任务书。
**验收结果**：① Vast 生成物含 `GewuFile`/`GewuPtw`/`GewuCache`（I/D 两实例，各 128 sets×8 ways×64 B=64 KiB，PTW 第二请求口）/`GewuPmem`/`GewuTime`/`WuqingVastFetch`/`WuqingVastMem`，`WuqingTile` 实例化 `GewuTime`/`GewuPmem`，无 `InclusiveCache`/`TLCacheCork`；Tiny/TinyFPGA 生成物无 Vast 模块/实例，elab 参数 `useVM=false useCache=false cfx=3,63`。② 参数/接口对照 `docs/core-wuqing-microarch.md` 附录 F 与 ADR-0069 D3：单共享 `GewuPtw` 仲裁（fetch/data/`tlb_control` 命令优先）、I-cache 只读、D-cache 写回+写分配、核内窗口直连、内存窗口翻译后 PA 后备检查、WB 精确提交 `PTWFAULT`+`PTWACCERR`/`CFXMEM`/`CFXPERM`/`CFXESC`/`MALIGN`、`cfx5` 维护 I→D 顺序与失败报告、Vast trap/escape 模式路由、direct semihost `rd16/rb16/rd8`、最早未提交边界异步中断；Tiny 路径按 `useVM` 门控保持。③ 私有树 `check-patch-tree`（14 集 67 patches）与 `--source-state` chipyard base+1 clean content=OK；未改 `sdd/spec`/`sdd/contracts`、未改共享 `dadao-gewu` 模块接口/语义、无第二 Vast FPGA config、未改 BootROM/guest ABI、未提交 git；代码注释无任务号。④ 交接：`024` 从 `WuqingVastConfig` 派生唯一 `WuqingVastFPGAConfig`（50 MHz/UART-TSI/Linux BootROM，保留 `WuqingVastParams`）；`010` 的 chipyard 承载需让 `hdl/tools/lib/chipyard_engine.py` 识别 `WuqingVast` 配置名（当前按 `WumingVast` 判 `+wuming_loadmem=`），Vast cache/time 用例依赖 WB `cfx2` trace 的 `mode=` 字段，新增 Vast 向量须独立派生；`005` 可复用 `WuqingVastConfig` 与 direct semihost，FPGA 镜像链由 024/005 接。
**新发现/坑**：① `WuqingVastConfig` 在现有 `run_arch.py` 下需以 `WumingVastConfig` 名包装仿真器（`chipyard_engine.py` 按配置名决定 `+wuming_loadmem=`），本任务证据脚本用运行期副本规避、未改仓库驱动；② `arch-cache-001` 依赖 `cfx2` trace 含 `mode=`，已在 WB 补打印；③ 异步中断取最早未提交边界需杀 younger ID/EX/MEM 并保持 ack 同拍提交，否则 `arch-hart-004`/`arch-pmem-001` 的 `cause_ip` 偏 4；Tiny 分支按 `useVM` 门控；④ `run_inst_tiny.py` 默认 books root 仅 `01-load-store` 且静默忽略未知 id，跨册需 `--books-root tdd/inst` 且应现场校验请求 id 数=PASS 数；⑤ `make_patch.py` E1 要求私有树 HEAD=base+1（须 amend 补丁集提交）、门控工具需 Python 3.12（conda 3.10 无 `tomllib`）。
**遗留问题**：未提交 git（由主会话提交/合并）；`WuqingVastConfig` 未包含 `WithDadaoNoAtomicNoInterrupts`（与 `WumingVastBaseConfig` 同口径，交 024 决定 FPGA 配置是否加）；`hdl/tools/lib/chipyard_engine.py` 的 Vast 配置名识别交 010/024 补齐；`arch-*` 功能 smoke 为既有 carrier 冒烟，完整 Vast 代表集与新增向量归 010；无未修自审 finding。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 首版 `run.sh` Tiny 回归传 4 个 id，其中 `br.eq_rrii_rd` 不在默认 books root，工具静默忽略只跑 3 个 | ✅已修 | 改用 `--books-root tdd/inst`，扩为 load/store+条件设置/分支+`cfx2rd`+`trap` 7 个 id，并现场校验请求 id 数=PASS 数、FAIL=0 | Tiny 7/7 PASS、`TINY ids=7 pass=7 fail=0` |
| F2 结构检查对 `GewuCache` 64 KiB 仅匹配数组名，未证明 128×8×64 B 几何 | ✅已修 | `check.py` 按每实例校验 7-bit set 索引、344-bit tag 行（8×43-bit）、8×512-bit 数据行、8×64-bit 行字 | structure 34/34，I/D 两实例 64 KiB 校验 PASS |
| F3 新配置文件头注释仍写 Tiny-only、Tile 头注释描述无 loader/semihost/pmem 与现状不符 | ✅已修 | 更新两处注释并 amend 私有源树补丁集、重新 `make_patch` | make_patch 2 written/65 unchanged；重跑默认/注入段 rc=0 |
| F4 首版 `run.sh` 门控阶段未建目录且 conda Python 3.10 缺 `tomllib`，9 门控误红 | ✅已修 | 门控前建证据子目录，门控命令显式用系统 Python 调用 Makefile | 9 门控+scope rc=0 |
| F5 首版最早异步边界无条件启用会改变 TinyAsync 行为 | ✅已修 | `intrBoundaryNow` 与 `mem.io.hold` 中 intr hold 按 `params.useVM` 门控，Tiny 保留原 `pipeEmpty` 条件与 hold 语义 | Tiny 7/7 PASS；代码对照旧补丁 pipeEmpty 等价 |

**自主审查结论**：改动限定在 Wuqing 生成器补丁、`WuqingVastConfig`、文档/README/changelog 与任务书，未改 `sdd/spec`/`sdd/contracts`、共享 Gewu 模块、BootROM/guest ABI 或 Tiny 行为；未新增第二 Vast FPGA config；注释仅留规范指针/事实/不变量，无任务号与运行期路径；功能与结构检查均经真实重建并带可达 FAIL 注入（红→`cp`+md5 还原→绿）；未提交 git；状态置待验收。

### 第 1 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内的 run.sh；长日志重定向到运行期日志目录）：
- `check-patch-tree` rc=0（14 集 550 patches；chipyard 67）；`check-source-state` rc=0。
- `run.sh` 默认段 rc=0：ELAB 3 配置、SIM-BUILD 2、STRUCTURE 34/34、FUNCTIONAL 16/16、TINY 7/7、9 门控、SCOPE 18 changed。
- `run.sh --inject` rc=0：注入 elab_rc=2/structure_rc=1 红，还原 elab_rc=0/structure_rc=0/core_sv_cmp=0 绿。
- 独立反例注入（改生成物 `GewuCacheArray.sv` set 索引 `[6:0]`→`[5:0]`）：check.py rc=1（`vast-cache-icache-64KiB-array` FAIL）；`cp`+md5 还原（md5 `8dd0cd688d3d732e6a1fb1a6aa0b99d4`）后 check.py rc=0。
- 主工作树执行 run.sh rc=2（拒绝）；`check-task-number-refs` rc=0；`manifest-check` rc=0。

**约束核验**：① 18 变更文件（16 修改+2 新增 patch）与完成区一致；② 未改 `sdd/spec`/`sdd/contracts`、共享 Gewu 模块、BootROM/guest ABI；③ 无第二 Vast FPGA config；④ 注释无任务号/运行期路径；⑤ 完成区 7 行 ≤30；⑥ 分支基点 `2975e72b8`，master `1831cdc09` 仅改台账，无重叠。

**判决：Accepted**（快检查全量重跑 + 长跑证据输入绑定/抽样/注入全过；约束无违反）。

**非阻断 finding**：① `hdl/tools/lib/chipyard_engine.py:180` 按 `WumingVast` 判 `+wuming_loadmem=`，`WuqingVastConfig` 不被识别，交 010；② WB `cfx2` trace 的 `mode=` 依赖交 010；③ `WuqingVastConfig` 缺 `WithDadaoNoAtomicNoInterrupts`，交 024；④ `arch-*` 为既有 carrier 冒烟，完整代表集归 010；⑤ 合并无重叠，可 squash。
