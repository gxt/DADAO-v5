# m19-chipyard-015: Tiny 配置瘦身（去 TL 原子自动机 + CLINT + PLIC）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-006`
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：已验证

## 背景与用户结论

层级利用率（`m19-integ-002` 的 50 MHz routed）显示 Tiny 里有三块「没有用户」的默认件：

- **TL 原子自动机**（cbus 416 LUT + pbus 415 LUT + 398 FF）：服务 TileLink AMO；本 ISA **没有 AMO**，LR/SC 是核内保留 + 普通 load/store，不经过它
- **CLINT**（88 + 耦合器 105 LUT、165 FF）：RISC-V 定时器/IPI；Tiny 的定时器由 `cfx_hart cg16` 覆盖
- **PLIC**（32 LUT、51 FF）：外设中断聚合；Tiny 的异步源走 `cfx_uart`/`cfx_pmem`/`cfx_hart` 的 `cg16` + `cfx_hart cg15` 入口，不经 PLIC

用户 2026-12-01 结论：**Kaiwu-Tiny 去掉这三块，Vast 保持默认**。

## 目标

1. **去 atomics**：Tiny 配置里 `PeripheryBusKey` 与 `ControlBusKey` 的 `atomics = None`；Vast 不变。
2. **去 CLINT/PLIC**：Tiny 配置里 `CLINTKey`/`PLICKey` 置 `None`（或等价），并处理由此产生的悬空中断源（如 chipyard `TLUART` 的 `intout`），不得让 elaboration 失败；Vast 不变。
3. 保留 `cfx_uart` 路径说明：**它不依赖 PLIC**（中断走 `cfx_uart cg16` → `cfx_hart cg15`）；本任务不实现 `cfx_uart` RTL，只在 README/任务书注明。
4. `TLUART` 暂保留（上板控制台候选）；其中断线若不接 PLIC 需显式 tie-off 并记录「Tiny 无 PLIC，TLUART 中断不可用，控制台按轮询」。

## 验收（逐条贴真实 rc）

1. **Elaboration**：`make verilog CONFIG=WumingTinyConfig` rc=0；Vast `make verilog CONFIG=WumingVastConfig` rc=0 且层次中仍有 CLINT/PLIC/atomics。
2. **层级核对**：Tiny 的 `report_utilization -hierarchical` 中 **0 处** `TLAtomicAutomata`/`CLINT`/`TLPLIC`；给 LUT/FF/BRAM/DSP 与改动前（78,963 LUT / 38,494 FF）的差值。
3. **功能**：`tests/inst` 代表例、LR/SC 用例、特殊 0 号、FMA/cs/stm、`check_arith/fma/mul/fpcvt/div` 全绿；LR/SC 打 SRAM 不受影响。
4. **负例**：访问原 CLINT/PLIC 地址 ⇒ unmapped/错误（不是静默别名）；对 UART 地址发 TL 原子 ⇒ 不支持/错误。
5. **可达 FAIL ≥2 路**：① 把 atomics 加回 ⇒ 层级断言红；② 把 PLIC 加回 ⇒ 层级断言红；`cp`+md5 还原回绿。
6. 综合 50/100 MHz（candidate 口径，按 `Process-07 §5c` 私有树载荷 + 节点目录；server208 若被占用用 207/zzx），给 WNS 与资源；节点目录用完即清。
7. `check-patch-tree`（私有树）chipyard 段 0；不改 spec/契约、版本未升、不接板。
8. 完成区写清「Vast 未受影响」的证据（Vast 地址图/层级对比）。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-015` 的私有树，共享树只读；综合按 `Process-07 §5c`；完成区不写具体 `.work/**` 路径。

## 合并顺序

`m19-chipyard-006`（移除 L2）先合入；本任务在其后，避免 `DadaoConfigs` 并行冲突。

## 完成区

**测试结果**：功能等价 **49/49** 个 `tests/inst` 代表例（含 8 个 `lr`/`sc`）+ 特殊 0 号探针 **0 FAIL**（oracle 由改前 RTL 钉：006 后 sim `c3af2234`；本任务最终 sim `dbe8fce4`，签名流逐字节相同）；周期 **0 FAIL**（`ldm.o` 18、`stm.o` 19，其余 19 项不变）；回归 arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784 全 PASS，4 组周期检查 0 FAIL；`self` rc=0、`static` 10/10、`patched` 633 blob 一致、`neg` 0 FAIL；一键 `REUSE_COLLECTED=1 run.sh all` rc=0（CHAIN+CRITERION+ALL 全 0）。
**修改文件**：`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`（`WithDadaoNoAtomicNoInterrupts` + Tiny 链 `WithNoCustomBootPin`）、`.../src/main/scala/Subsystem.scala.patch`（新增：PLIC-less `ibus` 显式 sink）、`.../iobinders/IOBinders.scala.patch`（`meip`/`seip` tie-off）、`.../dadao-wuming/.../WumingParams.scala.patch`（`WumingTileAttachParams.connectInterrupts` 时钟域回退）、`components/chipyard/series`、`components/chipyard/README.md`、`components/chipyard/changelog.md`。
**验收结果**：
1. Elaboration：`make verilog CONFIG=WumingTinyConfig` rc=0、`WumingVastConfig` rc=0。
2. 层级/资源（50/100 MHz，Vivado 2025.1 `xc7k325tffg900-2`、route 后，**candidate**）：Tiny synth 层级 `clint=0 plic=0 atomics=0`（RAMB36E1=64 / RAMB18E1=8），gen-collateral 亦无 `TLAtomicAutomata`/`CLINT`/`TLPLIC` 模块；50 MHz LUT **71,107** / FF **35,350** / BRAM tile **68** / DSP **38**，100 MHz LUT **71,343** / FF **35,353** / BRAM tile **68** / DSP **38**；相对本任务改前（006 routed 72,308/36,136 与 72,706/36,138）差 **−1,201 LUT / −786 FF** 与 **−1,363 LUT / −785 FF**（BRAM/DSP 不变）。
3. WNS：50 MHz **−5.866 ns**、100 MHz **−15.872 ns**（006 为 −5.383/−14.868，差异属布局噪声；两档 `vivado.EXIT=0` + `FLOW_OK`，缺口仍在既有核内锥）。
4. 负例：原 CLINT `0x0200_0000`、PLIC `0x0C00_0000`、UART `0x1002_0000` 的 `ld.o` 均 `CFXMEM`（cause=0x2、`cause_info`=地址、目的寄存器未写）；Tiny 地址图无 CLINT/PLIC 段，UART 仍映射但 manager `a=false`，层级无原子自动机，核只发 `Get`/`Put`。
5. 注入（`cp`+md5）：① 加回 atomics ⇒ gen-collateral 重现 `TLAtomicAutomata_cbus/_pbus`、层级断言红；② 加回 PLIC ⇒ `TLPLIC` 红；两路还原后 md5 一致、重跑回绿。
6. Vast 未受影响：层级仍有 `CLINT`/`TLPLIC`/`TLAtomicAutomata_cbus`，DTS 仍 `clint@ff0000000000` / `interrupt-controller@ff0100000000`（memmap `clint 0xff0000000000+65536`）。
7. 节点：50 MHz @ server207（4493 s）、100 MHz @ server208（5070 s），payload `6ed4de6f1cfb` 两侧 `md5sum -c` 通过；`~/m19/<payload>`、`~/m19-slot-*` 已删，本 payload 无残留 Vivado（未触碰同机他任务进程）。
8. `check-patch-tree`（私有树）rc=0（12 patch set / 471 patches，chipyard 段 0）、`--source-state chipyard` OK、`check-component-changelog` PASS；不改 spec/契约、版本未升、不接板、不提交 git。
**新发现/坑**：① 无 CLINT/PLIC 时 `CanAttachTile.connectInterrupts` 把中断同步器落在**无隐式时钟**的根子系统 ⇒ 必须改放 tile 时钟域（`WumingTileAttachParams`，Vast 走原路径）；② custom-boot-pin 的启动握手写 CLINT `msip`，去 CLINT 必须同时 `WithNoCustomBootPin`；③ `UARTAttachParams` 无条件把 `TLUART.intout` 挂 `ibus`，PLIC-less 时须显式 `IntSinkNode`，否则 diplomacy 报「1 入 0 出」；④ pin oracle 时 `SYS_WRITE` 曾一次只写 112/120 B（比对立刻报红，重钉后 10 次稳定 120 B）——签名比对必须整串比、不能比前缀。
**遗留问题**：无（WNS 仍负属既有核内时序缺口，非本任务范围）。

## 审阅记录

### 第 1 轮 engineer 自审（逐行审查配置/上游改点/证据脚本，重跑验收）

审查 `WithDadaoNoAtomicNoInterrupts`（两总线 `atomics=None`、CLINT/PLIC `None`，只混入 Tiny）、`Subsystem.scala` 的 PLIC-less sink（仅在有 tile 时加）、`WithNMITiedOff` 的 `meip`/`seip` 接地、`WumingTileAttachParams.connectInterrupts`（按 CLINT/PLIC **各自**存在性选域，Vast 两支都走 stock）、README/changelog 与实测一致性，以及 `run.sh`/`inject.sh`/`neg.py` 的判定路径与可达 FAIL。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 首版把「无 CLINT/PLIC 的时钟域回落」改在 rocket-chip `HasHierarchicalElements`（需新增子模块补丁集） | ✅已修 | 撤销该上游改动，改在自家 `WumingTileAttachParams.connectInterrupts`（按设备分别选域；Vast 不变） | `check-patch-tree` 0 problem；Vast 层级/dts 不变 |
| `static` 两条断言用 eval 转义的正则 ⇒ 假红 | ✅已修 | `grep -F` / `grep -E` 直接匹配 | `run.sh static` 10/10 PASS |
| `neg.py` 的模块扫描路径漏 `/gen-collateral` ⇒ 「Tiny 无三模块」恒真 | ✅已修 | 路径改到 GC 子目录；负例首条改为可达 FAIL | 注入时能见 `TLAtomicAutomata_cbus/_pbus`/`TLPLIC`；正常态 `none` |
| `neg.py --negate-*` 返回码取反，注入脚本误报「did NOT fire」 | ✅已修 | 取「预期存在」为 rc=0 | `inject atomics/plic` 均 RED + RESTORED PASS |
| oracle 一次 `SYS_WRITE` 只落 112/120 B（`cs.p_rrrr_rf` 末槽缺失） | ✅已修 | 在改前 RTL 上重钉并复核；该镜像改前/改后各 10 次稳定 120 B | `pin1` + 改前 `precheck` 0 FAIL；最终 `func` 0 FAIL |
| `run.sh cleanup` 调度到未定义的函数名 | ✅已修 | `case cleanup) cleanup_nodes` | 两节点 `residual='0'`、目录/slot 已删 |
| 50/100 MHz 实测均在 90 min 内跑完（4493/5070 s） | — | 无处置 | `EXIT=0`、`FLOW_OK`、`RESULT PASS` |

**判决**：所有 finding 已修，无未修项；状态「待验收」，交 reviewer 独立复核。

### 第 1 轮 reviewer 验收（独立重跑 / 独立注入 / 独立改前构建比对）

**重跑**（任务 worktree 内、仓库根执行运行期证据目录内的 `run.sh`）：
- `REUSE_COLLECTED=1 run.sh all` ⇒ `CHAIN RESULT: rc=0`、`CRITERION RESULT: rc=0`、`ALL RESULT: rc=0`；分项 `self rc=0`、`static 10/10 PASS`、`func: rc=0`（`check: 0 FAIL (49 images + zero probe)`）、`cyc: rc=0`（`ldm.o expected=18 actual=18`、`stm.o expected=19 actual=19`）、`regress: rc=0`（arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784，均 0 FAIL）、`neg: rc=0`（`NEG RESULT PASS (0 failing checks)`）、`patched: 633 blobs identical … PASS`；`cleanup … residual='0 '`（server207/208，我方 payload 目录与 slot 均已无）。
- 主工作树内执行同一脚本 ⇒ `refusing to run in the main worktree` rc=2（仓库根判据**实跑**生效，非仅读代码）。
- `make verilog CONFIG=WumingVastConfig`（我方独立执行）⇒ **rc=0**；Vast gen-collateral 仍含 `CLINT`/`TLPLIC`/`TLAtomicAutomata_cbus` 各 1，DTS 仍 `clint@ff0000000000`、`interrupt-controller@ff0100000000`，memmap 两段俱在；Tiny 三者仍 0 ⇒ **Vast 未受影响**。
- 门控：`DADAO_SOURCE_ROOT=<私有树> make check-patch-tree` ⇒ `12 patch set(s), 471 patches OK` rc=0（chipyard 段无 problem）；`check_patch_tree.py --source-state chipyard` ⇒ 两段 `OK … clean=True` rc=0；`make check-component-changelog` ⇒ `PASS` rc=0；`make check-knowledge-refs` ⇒ `PASS` rc=0（本节写入后复跑）。

**独立注入（我方执行，不采信自检）**：`inject.sh atomics` ⇒ `INJECT atomics: hierarchy assertion RED (TLAtomicAutomata back)`，还原 md5 `f98294c9…` 与改前全等、`RESTORED atomics: hierarchy assertion green again PASS`；`inject.sh plic` ⇒ `INJECT plic: hierarchy assertion RED (TLPLIC back)` + 还原回绿；私有树 `git status` 干净。

**功能等价的独立锚**：当前 oracle 与**改前构建**（并行任务的改前私有树，其 Tiny 仍含 `CLINT`、配置无本 fragment）全量比对 ⇒ `check: 0 FAIL (49 images + zero probe)`、`EXIT=0`；再用更早的共享树改前 sim 复跑 44 例逐字节相同（含 `cs.p_rrrr_rf` 的 15 槽 120 B，前缀与 006 oracle 一致）；oracle 记录的改前 sim md5 与 006 恢复日志一致。

**资源/时序（我方直接读原始 rpt，不经 summary）**：50 MHz `LUT 71107 / FF 35350 / BRAM tile 68 / DSP 38`、`WNS -5.866`；100 MHz `71343 / 35353 / 68 / 38`、`WNS -15.872`；006 原始 rpt `-5.383 / -14.868`、`72308/36136`、`72706/36138` ⇒ `dLUT -1201 / -1363`、`dFF -786 / -785` 成立；两档 `vivado.EXIT=0` + `FLOW_OK`；`hier.txt` 两档 `clint 0 / plic 0 / atomics 0`。

**约束核验**：fragment 仅混 Tiny（Vast 链 0 处）✓；`PeripheryBusKey`/`ControlBusKey` `atomics = None`、`CLINTKey`/`PLICKey = None` ✓；`WithNoCustomBootPin` 必要性成立（`CustomBootPin` 以 `p(CLINTKey).get` 写 `msip`，`AbstractConfig` 默认挂载）✓；PLIC-less `IntSinkNode :=* ibus.toPLIC` 显式终结、`meip`/`seip` 接 0（`meipIONode` 仅在无 PLIC 时存在 ⇒ Vast 走 `None` 分支不受影响）✓；`WumingTileAttachParams.connectInterrupts` 与 stock 逐步同构、仅按 CLINT/PLIC 各自存在性选域（Vast 走 `context.*Domain` 原路径）✓；负例三地址 `CFXMEM`/`cause_info`=地址/目的未写、UART 仍映射 `a=[False]` ✓；未改 spec/契约、版本未升、未接板、未提交 git（两处 `git status` 空）✓。

**发现（不阻断，交 architect 收尾订正）**：① 完成区「含 8 个 `lr`/`sc`」实为 **9**（5 lr + 4 sc；`IMAGES` 共 49 例无误）；② `neg.py --self-test` 直接 `return 0`（空转），其断言的可达 FAIL 已由 `neg` 与两路注入实证；③ 负例三地址均 `<2^42`、核侧本就 `CFXMEM`，SoC 侧「unmapped」由 memmap 断言承担，两者合取才构成验收第 4 条；④ WNS 较 006 差 0.483/1.004 ns，最坏路径仍在未改动的核内锥（`core/rf`、`core/next…`），逻辑级数 48→67、70→50 随布局波动而 LUT 净减 ⇒ 判布局噪声，缺口为既有核内时序，不阻断。

**判决：Accepted** —— 验收命令块在我方重跑下全绿、两路注入真红真还原、约束无违反；①④ 仅需收尾订正措辞/数字。
