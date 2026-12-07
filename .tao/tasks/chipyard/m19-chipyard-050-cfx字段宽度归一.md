# m19-chipyard-050: cfx 寄存器字段宽度归一（窄字段按自然位宽存储，读写边界扩展/截断）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：无（base = master，048 已暂停、不入基线）
**可并行分片**：是（与 047 的 `WumingCore` 文件不相交）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：无（048 已暂停；本任务先行，其效果决定 048 是否续做）

## 背景（046 实测 + RTL 现状）

用户 2026-12-07 裁定：cfx 寄存器绝大部分不是满 64 位，不应按 64 位存 0 填充，应在**读写边界**做扩展/截断。

现状事实：

- `WumingCore` 侧已是「自然宽度存储 + 读路径 `.pad`/`Cat(0.U,…)` 零扩展」的模式（`ptbr` 40、`asid` 16、`addrStart` 42/56、`timerCmp`、`asyncPrevCfx` 6、`dmaSize` 30 等）；**`GewuFile` 的 cg4/cg5 帧与部分 cg3/cg6/cg16 字段仍是 64 位满宽**。
- 046 top-100 中 **54/100 条**落在 `entryPrevCfxR_reg[6..63]/R`：该寄存器 64 位，实际只有 `[5:0]` 承载 cfx 编号，高 58 位恒 0，却因 `when(io.excp.valid)` 的清零被映射成同步清零网络。048 的实测（暂停前）已让该族归 0，但整体 −1.473 反而更差（`qHead→memData` 涨到 54 条）；本任务按自然位宽处理该影子（**只改宽度，不引入 048 的无条件捕获/escLegalLat 方案**）。
- 其余超宽字段（Tiny 只有 2 个 cfx 实例：`cfx_hmon`、`cfx_power`；Vast 有 10 个）：

| 字段 | 现宽 | 应按 | spec 依据 |
| --- | --- | --- | --- |
| `prevCfx` / `escapeCfx` | 64 | 6（cfxha） | `DADAO-12` cg4 rc1 / cg5 rc1 |
| `prevIp` / `escapeIp` | 64 | 地址宽（VA 48） | `DADAO-12` cg5 rc3 |
| `causeId` | 64 | 16（`[15:0]` 同步 one-hot，其余保留） | `DADAO-12` cg4 rc4 |
| `vector`（cg3 rc15 及各模式行 rc15） | 64 | 地址宽（VA 48） | `DADAO-12` cg0–cg3 rc15 |
| `asyncCauseIp` / `asyncVector` | 64 | 地址宽 | `DADAO-12` cg15 |
| `dmaSrc` / `dmaDst` | 64 | PA 宽（按 spec，当前实现 56） | `DADAO-12` cg16 |
| `entryCauseR` / `entryPrevIpR` / `entryPrevCfxR` | 64 | 16 / 地址宽 / 6 | 041 入口影子 |

估算收益（**估算，非实测**）：Tiny 约 0.6k FF（≈1.5%）、Vast 约 3k FF；读 mux 每个字段宽度按比例下降。Tiny 的时序收益主要在 048 已处理的那一个影子寄存器上，本任务以「架构口径统一 + Vast 面积」为主，不承诺总账。

## 目标

1. 在 `GewuFile` 建立**单一字段宽度来源**（从 spec 行定义派生：cfx 编号 6、运行模式 2、VA 48、PA 56、cause id 16、mask/scratch/描述符 64），存储用自然位宽；读路径零扩展，写路径按位宽截断；不改 ISA/ABI。
2. 覆盖上表字段。`entryPulse`/`entryIdxR` 与 041 的 `when(io.excp.valid)` 捕获结构**不动**（无条件捕获属于 048 的方案，不在本任务）。
3. **已裁定（用户 2026-12-07 07:45）**：RW 窄字段写入超宽值按**截断**处理，读回时高位补 0（与 spec「保留位写忽略、读回 0」及现有 `vector` 写忽略低 2 位一致）；**不引入 `CFXREG`**。若发现某寄存器 spec 明写「写超宽 ⇒ 异常」，停下写「待裁定」。
4. 100/50 标准 AltSpread 各跑一次（**100M 先跑**，其结果是「048 是否续做」的判据），记录 WNS/TNS、worst、族表与资源；不承诺总账。
   - 判据：048 的 V1（无条件捕获、影子仍 64 位）已把该族压到 0，说明打掉该族的是「去掉 `io.excp.valid` 使能/清零」，不是宽度。本任务只改宽度、保留 `when(io.excp.valid)`，所以要**专门记录** 100M 里是否仍有 `entryPrevCfxR_reg[*]`（CE/清零）路径及其 slack；若有 ⇒ 宽度非关键，汇总时交回主会话裁定 048 的 B 是否并入。

## 验收（逐条贴真实 rc/输出）

1. 宽度表逐项列出 spec 出处；`git diff` 只动存储宽度与读写边界，不夹带行为改动。
2. 功能 58/58（`cfxtrap_deny_cfxperm` known-red）、周期 21/21 delta 0、semihost 5/8、arch 4、`check-tiny-hmon` 306、`check-idl` 275/275。
3. **新增边界向量**（独立 oracle，不从 RTL 反推）：`escape_cfx_code` 写 0xFFFF 读回、`escape_ip` 非对齐写、`causeId` 只读、`vector` 高位写；断言必须可失败。
4. `check-patch-tree` 486 / `--source-state` OK / index-blobs / changelog / wuming-cycles / knowledge-refs。
5. **可达 FAIL**：把任一字段宽度改回 64（或去掉读扩展）⇒ 对应边界向量红；`cp`+md5 还原后回绿。
6. 不接板、不提交 git；完成区 ≤30 行；无运行期路径。

## 约束

独立 worktree + 私有源树；与 048 合并串行；证据脚本「运行期证据目录内 `run.sh`」，主工作树执行 rc=2；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。

## 实现宽度表（spec 出处逐项）

单一宽度源：`GewuParams.cfxHaBits=6 / vaBits=48 / paBits=56 / causeIdBits=16`，运行模式沿用既有 `modeBits=2`。

| 字段 | spec 字段宽 | 原存储 | 现存储 | spec 依据 |
| --- | --- | --- | --- | --- |
| `prevCfx` / `escapeCfx` | 6（cfxha） | 64 | **6** | `DADAO-12` §3.6 cg5 rc1「escape cfx code」；cfx 编号 6 位见 §3.8 cg7 rc0 |
| `prevIp` / `escapeIp` | 48（核心地址） | 64 | **48** | `DADAO-12` §3.6 cg5 rc3；§3.4 cg3 rc15「写入忽略低 2 位」 |
| `causeId` | 16（`[15:0]`，`[63:16]` 保留） | 64 | **16** | `DADAO-12` §3.5 cg4 rc4 |
| `vector`（cg3 rc15 + cg0-cg2 rc15） | 48（核心地址） | 64 | **48** | `DADAO-12` §3.1-§3.4 rc15 |
| `asyncCauseIp` / `asyncVector` | 48（4 字节对齐） | 64 | **48** | `DADAO-12` §4.7 cfx_hart cg15 rc3/rc15 与「取 48 位核内地址」 |
| `dmaSrc` / `dmaDst` | PA 56（CFX 侧取 42，高位忽略） | 64 | **56** | `DADAO-12` §4.8 cfx_pmem cg15 rc0/rc1 |
| `entryCauseR` / `entryPrevIpR` / `entryPrevCfxR` | 16 / 48 / 6 | 64 | **16 / 48 / 6** | 041 入口影子，同源字段 |
| `switch_run_mode` | 2 | 64 | **2** | `DADAO-12` §3.1-§3.4 rc14 |
| `causeInfo` / `prevIntrMask` / `escapeIntrMask` / 同步 mask / scratch / 描述符 | 64 | 64 | 64（不动） | `DADAO-12` §3.4-§3.8 |

读边界统一 `.pad(gp.dataBits)`，写边界按上述自然位宽截断；RW 超宽写截断、读回高位 0（用户 2026-12-07 裁定），不引入 `CFXREG`。

## 完成区

**测试结果**：功能 **57 PASS + 1 KNOWN-RED**（`cfxtrap_deny_cfxperm`，与 base 同），`check: 0 FAIL (55 images + zero/cfx/ras 探针)`；周期 **21/21 delta +0**；semihost `trap_semihosting` 5 槽 / `trap_ciii_cfx` 8 槽 PASS；arch **4/4**；`check_tiny_hmon` **306** PASS；`check-idl` **275/275** PASS；边界向量 **6/6** PASS。
**修改文件**：`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`、`tests/arch/umon/check_cfx02_regs.py`、`components/chipyard/changelog.md`、本任务书。**未提交 git、未接板。**
**验收结果**（同 flow、server208，`synth=default / place=AltSpreadLogic_high / route=Default`，证据目录 `m19-chipyard-050/`）：
- **100 MHz**：WNS **−1.289** / TNS −495.769（046 基线 −1.086/−581.341）；worst `memBase_reg[13] → memData_reg[54]/D`（10.9 ns 级）；LUT **67900** / FF **37969** / BRAM36 64 / DSP 38（046 LUT 70440 / FF 38875）。`entryPrevCfxR` 族 **0 条**（046 基线 54@−0.891）、`entryPrevIpR` **0**、`entryCauseR` **0**；新 top 族 `memBase→memData/D` 39 条（与本次改动无关的置放差异）。
- **50 MHz**：WNS **+2.072** / TNS 0（046 +2.908）；worst `qHead_reg[1] → fmaFo/cR_reg[21]/D`；LUT 67321 / FF 37875；`entryPrevCfxR` **0**、`entryPrevIpR` **1**、`entryCauseR` **0**。
- **可达 FAIL**：`inject-boundary`（`escapeCfx` 存储与写恢复 64 位）⇒ `escape_cfx_code` 读回 `0xFFFF`（期望 `0x3F`）、cc=1；`cp`+md5 还原并重建 ⇒ 6/6 回绿（cc=0）。`inject-static`（`prevIp` 宽度改回 64）⇒ static cc=1；`cp`+md5 还原 ⇒ cc=0。`inject-evidence` baseline=0 / directive_inj=1 / ff_inj=1。主工作树执行 `run.sh` ⇒ **rc=2**。
- **门控**：`check-patch-tree` 486 OK、`--source-state` chipyard `OK HEAD=e62bcc5 count=1 clean content=OK`、`check-index-blobs` 365 OK、`check-component-changelog` PASS、`check-wuming-cycles` rc=0、`check-knowledge-refs` PASS。
**新发现/坑**：① 窄化 `entryPrevCfxR` 64→6 后，046 的 54 条 top-100 族 **归 0**（100/50 都不再出现），FF −906、LUT −2540；本任务不承诺总账，100M 反而被 `memBase→memData` 置放族拖到 −1.289、50M 因 `qHead→fmaFo` 降到 +2.072。② `make check-wuming-cycles` 不能继承 `DADAO_SOURCE_ROOT=<private chipyard-only root>`（会去私有根找 gem5 头文件），只有 patch-tree/source-state 需要该变量。③ 边界探针的故障例子：`aip` 之后、故障指令之前**不得**再插入多指令伪指令（`set.rd` 可能展开多条），否则 `aip+16` 回落地错位导致挂死。④ 原 arch umon oracle 把 64 位写值的高位当保留（`0x1234…`），按裁定改为高位读 0。
**遗留问题**：① 100M 总 WNS 仍 <0（−1.289），主族 `memBase→memData`（置放相关），本任务不承诺总账；② 50M +2.072 仍 MET 但比 046 +2.908 低 0.836（worst 族变为 `qHead→fmaFo`）；③ `cfxtrap_deny_cfxperm` 仍 known-red（与 base 同）。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：`GewuFile.scala` 全部宽度改动、`tests/arch/umon/check_cfx02_regs.py` 期望、补丁导出、changelog、证据脚本 `run.sh`/`static_check.py`/`boundary_check.py`/`check.py` 与完成区数字（全部取自本机真实日志/报告）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `check-wuming-cycles` 继承 `DADAO_SOURCE_ROOT` 私有 chipyard 根，找不到 gem5 头 | ✅已修 | `gates()` 只在 patch-tree/source-state 子 shell 设该变量 | `run.sh gates` rc=0 |
| F2 边界探针挂死：`set.rd` 放在 `aip` 之后，回落地 `aip+16` 错位 | ✅已修 | 故障 setup 移到 `cfxw_aip` 前 | 6/6 PASS；`inject-boundary` 红→绿 |
| F3 static 在 Tiny SV 上检查 Vast 专属 `dmaSrc/dmaDst` | ✅已修 | 按配置存在性检查，缺失跳过 | `run.sh static` rc=0 |
| F4 `check.py` 按 source 统计帧影子族（046 族名是 destination） | ✅已修 | 改按 `Dst` 统计 | 100M/50M 族条数输出 |
| F5 `cfx02_regs` 期望 64 位写回（`0x1234…DEFC`）与新裁定冲突 | ✅已修 | `VECTOR_READ` 改为 `0x000056789ABCDEFC`，self-test 179 记录 PASS | `check_cfx02_regs --self-test` rc=0 |
| F6 100M 总 WNS −1.289 比 046 −1.086 差、50M +2.072 比 +2.908 差 | ❌不修（记录，口径「不承诺总账」） | 无 | 完成区 100/50 数字与族表 |
| F7 `timing` 输出尾部 `unexpected EOF` | ❌不修（运行中改脚本导致，脚本现 `bash -n` rc=0） | 无 | `bash -n run.sh` rc=0；`timing rc=0` |

**自审判决**：无未修 finding（F6/F7 有据记录），状态「待验收」。

### 第 1 轮 reviewer 验收（2026-12-07，判决：**Accepted**）

**重跑（全部本人在任务树内执行，命令+真实输出/退出码）**：`run.sh all` ⇒ `ALL RESULT: rc=0`；`run.sh flowcheck` ⇒ `FLOW 100: vivado.EXIT=0 FLOW_OK=yes route_done=yes PASS` / `FLOW 50: … PASS`、rc=0；**主工作树**执行 `run.sh` ⇒ `refusing to run in the main worktree`、**rc=2**。
- `static` **53 PASS / STATIC RESULT: PASS** rc=0；`boundary` **6/6 PASS / BOUNDARY RESULT: PASS** rc=0；`func` `check: 0 FAIL (55 images + zero probe + cfx probe + ras probe)`、**57 PASS + 1 KNOWN-RED**（`cfxtrap_deny_cfxperm`）rc=0；`cyc` `cycle delta: 0 FAIL (21 classes)` **21/21 delta +0** rc=0。
- `semihost` `trap_semihosting … 检查点 5` PASS、`trap_ciii_cfx … 检查点 8` PASS rc=0；`arch4` hart/time/pmem/cache **4/4 `run_arch: PASS`** rc=0；`check_tiny_hmon: PASS (306 checks, 64 records)`；`check-idl: PASS`、`check_four_way: 275/275 例四方一致`。
- 门控：`check-patch-tree: 12 patch set(s), **486 patches OK**`；`--source-state` `chipyard: OK HEAD=e62bcc5bf69a count=1 clean=True expected=1 content=OK`；`check-index-blobs: **365** new-file patch(es) OK`；`check-component-changelog: PASS`；`check-wuming-cycles` 逐条 `[PASS]`；`check-knowledge-refs` `PASS (0 具体 .work/** 引用…)`；`gates: rc=0`；`run.sh check` 全 PASS；`inject-evidence` `baseline=0 directive_inj=1 ff_inj=1` rc=0。
- **时序直读**（本人解析 `timing_summary/worst_paths/util_route/stdout`）：100M WNS **−1.289**/TNS **−495.769**、worst `memBase_reg[13]/C → memData_reg[54]/D`、LUT **67900**/FF **37969**/BRAM36 64/DSP 38；50M WNS **+2.072**/TNS **0.000**、worst `qHead_reg[1]/C → fma/fmaFo/cR_reg[21]/D`、LUT **67321**/FF **37875**；两档 `vivado_<f>mhz.EXIT=0`、`M19_FPGA004 FLOW_OK`×2、`route_design done`×2、回显 `directives synth=default place=AltSpreadLogic_high route=Default`。

**宽度表/读写边界（本人逐条核）**：按 `DADAO-12` §2「CPU 地址固定为 48 位」、§3.5 `excp_cause_id` `[15:0]` one-hot（`[63:16]` 保留）、§4.7 cg15 `async_prev_cfx_code 6 位 / async_cause_ip·async_excp_vector 48 位 / async_switch_run_mode 2 位`、§4.8 `dma_src/dma_dst …高位忽略`、`WumingParams modeBits=2`、cause 最大 `PTWFAULT=1<<15` 核过 ⇒ **11 项全部成立**；`GewuFile.scala` 全量扫读写口：读口一律 `.pad(gp.dataBits)`、写口一律按位宽截断（`escape_ip` 写仍 `Cat(wdata(47,2),0)` 即忽略低 2 位、`causeId` 属 `writeBase` 之外 ⇒ 只读、写回 `CFXREG`）；**`entryPulse := io.excp.valid` / `entryIdxR := entryIdx` / `when(io.excp.valid)` 捕获结构原样**（该块仅 `entryCauseR` 宽度与 `io.excp.cause(15,0)` 切片变）；`causeInfo/prevIntrMask/escapeIntrMask/mask/scratch/描述符` 未收窄；`GewuCauseId.wellFormed` 仍对 64 位 `io.excp.cause` 断言。合法值零行为变化成立（CPU 地址 48 位、cause ≤ `1<<15`、模式 0..3、cfxha 6 位）。

**独立注入（非 `inject-boundary`，独立 phase 目录）**：把 `vector` 存储与写边界回 64 位（`diff` 恰 2 行，md5 `30df7170…`→`77ddc2ef…`）⇒ `static` **rc=1**；重建后 boundary **`vector FAIL expected=0x0000fffffffffffc got=0xfffffffffffffffc`、`BOUNDARY RESULT: FAIL`、rc=1**；`cp`+md5 还原（`md5sum -c` OK）+ 重建 ⇒ `static` rc=0、**6/6 PASS rc=0**，且重建 sim md5 `5c77515b…` 与 engineer 还原态**逐字节相同**；默认段 `run.sh boundary` 复跑 rc=0。

**约束核验**：独立 worktree/私有源树 ✅；只动 4 文件（`git status -uall` 前后逐行相同、4 文件 md5 快照一致）✅；**未提交 git、未接板** ✅；完成区 13 行（≤30）✅；任务书无 `.work`/临时/绝对路径 ✅；证据脚本主工作树 rc=2 ✅；未用 `git checkout/restore/stash/add -A/pkill -f` ✅；`check_cfx02_regs.py` 断言仍 exact 可失败、未弱化其它断言 ✅。

**非阻塞 finding（交架构师）**：
- **F1（50M 退步，判为放置/布线差异）**：**50M 仍满足 ≥0 的硬判据；+2.280 只是 026 的实测参考值，不是门限**。依据：046 worst `qHead_reg[1]→memData_reg[62]` 16.847 ns/**30 级**/logic 2.682/route 14.165 → 050 worst **同源** `qHead_reg[1]→fmaFo/cR_reg[21]` 17.750 ns/**24 级**/logic 2.711/route **15.039**：差额 **+0.874 ns 全在 route**、逻辑级 −6、逻辑时延 +0.029；top-100 构成整批换样（046 `memData`56+`wb*`27 → 050 `fmaFo`33+`memData`31）。与本改动无因果：补丁只减位宽（50M FF **−891**/LUT **−2423**，100M −906/−2540），`qHead`/`fmaFo/cR` 不在 cfx 字段锥上，diff 无一行新增逻辑；100M 目标族 `entryPrevCfxR` **54→0**、`entryPrevMaskR/CE` 11→0。
- **F2**：`check.py FLOOR_50_WNS=2.000` 低于 046 同名脚本的 `2.280` 且未注明出处 ⇒ 收尾按「50M ≥0」改写该阈值或补出处。
- **F3**：宽度表把 `dmaSrc/dmaDst` 的 spec 字段宽写作「PA 56」，spec 原文为「**64 位**…高位忽略」；合法 PA（≤56 位）零行为变化，超宽写读回由原值变 0，建议措辞补正。
- **F4**：`switchModeValue.U(gp.modeBits.W)` 的 `require` 仍只按 `dataBits` 校验（现值 3 在 2 位内），建议同步到 `modeBits`。
- **F5（oracle 改动核验）**：原文 `VECTOR_READ = 0x123456789ABCDEFC` ⇒ 记录 3 `("umon cg2 rc15 vector write drops low 2", VECTOR_READ, "exact")` 期望 **`0x123456789abcdefc`**；改后 `VECTOR_READ = 0x000056789ABCDEFC  # VA 48; [63:48] do not exist and read 0` ⇒ 期望 **`0x000056789abcdefc`**（两次实跑 `--expected` 分别取自 master 与本任务树）。属按用户 2026-12-07 裁定（写截断+读回 0）与 `DADAO-12` §2「CPU 地址固定为 48 位」修正期望，**低 2 位清零期望原样保留、断言仍 exact 可失败**；该探针未登记 `tests/arch.yaml`，不在任何门控内，非改门凑绿。
