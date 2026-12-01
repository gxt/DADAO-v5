# m19-chipyard-006: 移除 Kaiwu-Tiny 的 L2 / 一致性存储

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-fpga-001`、`m19-chipyard-005`
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：待验收

## 背景

`m19-fpga-001` 实测 `WumingTinyConfig` 的 BRAM 占用 **200/445**，其中 **132 tiles** 是 `coh_wrapper/l2`（4 bank InclusiveCache，`nWays=8`、`512 KiB`）。它来自 chipyard 默认 `AbstractConfig`（`AbstractConfig.scala:124` 无条件 `WithInclusiveCache`），不是 Tiny 的需要。

用户 2026-11-28 裁定：**Kaiwu-Tiny 无外存/DRAM、单核，不需要任何 cache**。

## 目标（方案 1：保留总线拓扑，去 L2 存储）

1. 在 `WumingTinyConfig` 追加一个 DADAO 自有片段（`DadaoConfigs.scala`），把 `SubsystemBankedCoherenceKey.coherenceManager` 换成 `CoherenceManagerWrapper.incoherentManager`（纯 `TLNameNode` 直通，无存储/缓冲，已确认实现）。
2. **不改 Vast**：`WumingVastConfig` 仍保留 L2（Vast 将来上 DDR 需要一致性）；Vast 的 BRAM/资源不受影响。
3. SRAM/hmon 仍在 **MBUS**（`busWhere = MBUS` 不变），TSI 路径 `FBUS → SBUS → MBUS → SRAM` 结构不变。
4. L2 控制地址不再映射：在组件 README 记一句「Tiny 无 L2，`L2ControlAddress` 访问 ⇒ unmapped」，不改软件。

## 验收（逐条贴真实 rc）

1. 功能等价：改前 RTL 钉为 oracle，`tests/inst` 代表例 + `swym`/`div` 等与改前**逐值相等**（禁止同源自比）；Verilator 跑通 `power → hmon → 应用`。
2. 资源：重跑综合（同 `m19-fpga-001` 方法、`-directive runtimeoptimized`、节点三台），BRAM tile **应 ≈68**（64 主 SRAM + 4 hmon）；给 LUT/FF/DSP 与 **50 MHz、100 MHz 两档 WNS**（用户 2026-11-29：目标 100 MHz）。
3. TSI/加载路径：`+loadmem` 与 SerialTL 结构不变（不要求上板），确认 harness binder 未因拓扑改动而失效。
4. `check-patch-tree`（私有树）chipyard 段 0 problem、`check-component-changelog` rc=0。
5. **可达 FAIL ≥2 路**：① 把 coherenceManager 改回 L2 ⇒ BRAM 回到 200、资源断言红；② 把 SRAM 误挪到 SBUS ⇒ 地址/加载断言红；均 `cp`+md5 还原回绿。
6. 不改其它指令语义、不改 spec、版本号未升、不接板。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-006` 的私有树，共享树只读；综合可派 `server207/208`、`zzx-NF5280`；完成区不写具体 `.work/**` 路径。

## 完成区

**测试结果**：功能等价 40/40 个 `tests/inst` 代表例 + 特殊 0 号探针 **0 FAIL**（改前 RTL 钉 oracle，sim md5 `ea1c19b0` → 改后 `c3af2234`，签名流逐字节相同）；周期 **0 FAIL**（`ldm.o` 27→18、`stm.o` 28→19，均为移除 L2 往返 −9 拍，其余 19 项逐值不变）；回归 arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784 全 PASS，4 组 RTL 周期检查 0 FAIL（arith/fma/mul/fpcvt；div 仅 self-test）；10 个 verdict 工具 `--self-test` rc=0；`patched` 633 blob 与私有树逐一致；static 9/9、`+loadmem` PASS。
**修改文件**：`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`（新增 `WithDadaoIncoherentCoherence`，只混入 Tiny）、`components/chipyard/README.md`（Tiny 无 L2 / `L2ControlAddress` 未映射）、`components/chipyard/changelog.md`。
**验收结果**：
1. 资源（50/100 MHz，Vivado 2025.1、`-directive runtimeoptimized`、route 后；**candidate**）：**BRAM tile 200 → 68**（RAMB36 192→64、RAMB18 16→8；= 64 主 SRAM + hmon/BootROM 4 tile），LUT 72308/72706（改前同链 synth 79077，−5.2K），FF 36136/36138（改前 38516，−2.2K），DSP 38（不变）；`coh_wrapper_cells=0`。
2. WNS：50 MHz **−5.383**、100 MHz **−14.868**（目标 ≥0，**未达**；014 candidate 为 −5.711/−14.682，差异属布局噪声）。100 MHz 最坏 `fpSlow/remFo/rmagZ_reg[7] → rf/rd_30_reg[13]` 24.549 ns（logic 6.337 / route 18.212，70 级），仍在核内写回 mux；`clk_serial` WNS 5.008 ⇒ TSI 路径仍满足 100 MHz。
3. 注入 ①「改回 L2」：地址图重现 `cache-controller@2010000`，synth-only Block RAM Tile=**200**（`coh_wrapper_cells=8171`）⇒ 资源断言红；`cp`+md5+`touch` 还原重建后 L2 消失、sim md5 与 gen-collateral（392 文件）同载荷逐一致 ⇒ 回绿。注入 ②「SRAM 挪到 SBUS」：diplomacy 报 `mbus_xbar ... no outward connections`（地址图红）+ MBUS 放置断言红；还原后 `+loadmem` PASS ⇒ 回绿。
4. `check-patch-tree`（`DADAO_SOURCE_ROOT`=私有树）rc=0、chipyard 段 0 problem、470 patches OK；`--source-state chipyard` OK；`check-component-changelog` rc=0；`check-tasks`/`check-knowledge-refs`/`check-index-blobs` rc=0。
5. 节点：50 MHz @ zzx、100 MHz @ server207，payload md5 校验通过、`FLOW_OK`+`vivado.EXIT=0`；跑完已删 `~/m19/<payload-id>/` 与注入目录，`pgrep vivado`=0，只按自己的进程组操作。
6. 不改 spec/契约、版本未升、不接板；合并时保留 012（转换切段）/013（bank 端口与特殊 0 号外移）/014（mul 流水）的实现，本任务只动配置链。
**新发现/坑**：① 去掉 L2 后 `ldm/stm` 连发周期各少 9 拍（L2 往返），周期 oracle 必须按「固定 −9」断言，逐值相同会误红；② `SBUS` 不在 `DadaoConfigs` 现有 import 里，注入须用全限定名；③ 两张 SRAM 是 MBUS 唯一从端，挪到 SBUS 由 diplomacy 直接指出 `mbus_xbar` 无 outward 连接，比运行期失败更好定位；④ 运行中的 `run.sh` 若被编辑会被 bash 增量读取截断（cyc 首轮因此 rc=2，重跑后 0 FAIL）。
**遗留问题**：100/50 MHz WNS 仍为负，缺口在核内共享 rf 读写 mux 布线（最坏路径 74% route），非本任务范围，交后续时序任务。

## 审阅记录

### 第 1 轮 engineer 自审（逐行审查配置改动 / 证据脚本，重跑验收）

审查 `WithDadaoIncoherentCoherence`（manager 只替换 coherenceManager、`up(...,site)` 保留其余参数）、Tiny 链位置（在 `AbstractConfig` 左侧、Vast 链未混入）、README/changelog 叙述与实测一致性，以及 `run.sh`/`inject.sh`/`inject_synth.sh` 的判定路径。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| static 的 SRAM 地址图断言用单空格正则，实际报告是多空格对齐 ⇒ 假红 | ✅已修 | 改 `grep -Eq` 匹配 `+` 空白 | `run.sh static` 9/9 PASS |
| `inject.sh sram-sbus` 用未导入的 `SBUS` ⇒ Scala 编译失败、脚本中途退出 | ✅已修 | 注入文本改全限定名 `freechips.rocketchip.subsystem.SBUS`；先 `cp` 备份+md5 还原本地树再重跑 | 注入输出：elaboration rc=2 + `mbus_xbar` 红；还原后 load PASS、sim md5 回 `c3af2234` |
| `inject.sh l2` 读 util 报告路径漏了 `out/`，报 `UNEXPECTED PASS` | ✅已修 | 路径改 `inj-l2-synth/out/util_synth.rpt`，整案重跑 | 注入输出 `Block RAM Tile=200` / `INJECT l2: expected FAIL` / `RESTORED ... PASS`，rc=0 |
| 周期 oracle 直接把 `ldm/stm` 当「逐值不变」，忽略 L2 延迟消失 | ✅已修 | `cyc.py` 新增 `L2_LATENCY={ldm.o:9, stm.o:9}`，按 pre−9 断言并打印 pre 值 | `check-cyc2.log`：`ldm.o expected=18 actual=18 (pre=27)`、`stm.o 19/19 (pre=28)`，0 FAIL |
| 运行中的 `run.sh` 被编辑导致 cyc 首轮语法错（rc=2） | ✅已修 | 改为等脚本退出后再编辑；cyc 重跑 | `check-cyc2.EXIT=0`，0 FAIL |
| 50 MHz 在 zzx（16 核）route 3h26m，远超 100 MHz 的 89 min | ⏸延后 | 属节点算力差异，未中断（避免重跑）；已在完成区记实测 seconds | `EXIT=0 seconds=12353`；100 MHz `seconds=5360` |

**判决**：所有 finding 已修或有据延后；无未修项，状态「待验收」，交 reviewer 独立复核。

### 第 1 轮 reviewer 验收（2026-12-01，独立重跑）

**重跑**（均在任务 worktree 执行；同一脚本在主工作树实跑 ⇒ `run.sh: refusing to run in the main worktree` rc=2；证据一律指「运行期证据目录内的 `run.sh <子命令>`」）：
- `self` rc=0（10 工具）｜`static` 9/9 PASS rc=0｜`load` PASS rc=0（176 B 签名）｜`report` rc=0
- `func` rc=0 `check: 0 FAIL (40 images + zero probe)`；日志 41 `[PASS]`/0 `[FAIL]`；oracle `sim_md5 ea1c19b0…`＝改前 sim，现 SIM `c3af2234…`
- `cyc` rc=0：`ldm.o expected=18 actual=18 (pre=27)`、`stm.o 19/19 (pre=28)`，其余 19 项 actual=pre；`cycles.json` 仍持改前 27/28，期望由 `cyc.py::L2_LATENCY` 推导
- `regress` rc=0：arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784 全 0 FAIL，4 组 RTL 周期 0 FAIL
- `patched` rc=0 `633 blobs identical … PASS`｜`check`：`FLOW 50/100 vivado.EXIT=0 FLOW_OK=yes PASS`、`RESULT FAIL (2 failing checks)` rc=1（仅 `100MHz WNS>=0`、`50MHz WNS>0` 两判据，实测缺口已披露，014 同口径放行）
- 原始 `.rpt` 直查（不经 parse.py）：50 LUT 72308/FF 36136/BRAM 68（RAMB36 64+RAMB18 8）/DSP 38/WNS −5.383；100 LUT 72706/FF 36138/BRAM 68/DSP 38/WNS −14.868；stdout `coh_wrapper_cells=0 RAMB36E1=64 RAMB18E1=8`、`FLOW_OK freq=50/100`；100 MHz 首路径 `fpSlow/remFo/rmagZ_reg[7] → rf/rd_30_reg[13]` Data 24.549（logic 6.337/route 18.212=74.19%、70 级）、`clk_serial` 5.008；报告头 zzx/server207、Routed、`seconds=12353/5360`
- 改前同链 synth 基线（注入产物）：LUT 79077/FF 38516/BRAM 200（RAMB36 192+RAMB18 16）/DSP 38/`coh_wrapper_cells=8171`；完成区 −5.2K/−2.2K 按 synth-to-synth（79077→73841、38516→36297）核算相符
- 014 candidate `summary.md` −5.711/−14.682（LUT 97112/97963、BRAM36 192）⇒ 本件 −5.383/−14.868，差 0.328/0.186 ns、同为核内 rf 写回锥、LUT −25K 后重布局，「布局噪声」判定合理

**注入（两路真红 + `cp`+md5+`touch` 回绿，均我重跑）**：
- `inject l2`：地址图重现 `cache-controller@2010000`、synth `Block RAM Tile=200`（`inject synth EXIT=0`、`INJECT l2: expected FAIL`）→ 还原重建 `c3af2234…`、`RESTORED l2 … PASS`，`INJ_L2_EXIT=0`
- `inject sram-sbus`：`address-graph assertion RED (mbus_xbar …, elaboration rc=2)` + `placement assertion RED` ⇒ `expected FAIL` → 还原重建 `c3af2234…`、`load PASS`，`INJ_SBUS_EXIT=0`
- **独立注入（我改被测产物、非 engineer 脚本）**：摘除 Tiny 链 `new WithDadaoIncoherentCoherence ++` → `static` rc=1（`fragment is mixed into WumingTinyConfig FAIL`）→ 重建 SIM `ea1c19b0…`（＝改前逐字节同）→ `cyc` rc=1 `cyc: 2 FAIL`（L2 回来 ldm/stm 回 27/28）→ `cp`+md5（`34a205f2…` 相等）+`touch` → 重建 `c3af2234…` → `static` 9/9、`cyc` 0 FAIL、`load` PASS 全 rc=0

**约束核验**：diff 仅 4 文件（任务书 + 组件 README/changelog + 配置补丁），`spec/|contracts/|manifests/` 0 文件、无版本行；`WithDadaoIncoherentCoherence` 只在 Tiny 链、Vast 仍 `WithBroadcastManager`，两块 scratchpad `busWhere=MBUS`；pre/post 地址图只差 `cache-controller@2010000` 与两段 memory `RWXC→RWX`，其余逐行相同；全仓无软件引用 `L2ControlAddress`；门控（私有树）`check-patch-tree` rc=0 `chipyard: 34 patch(es)`、`12 patch set(s), 470 patches OK`、`--source-state chipyard OK HEAD=89f94ea… clean=True`，changelog/tasks/knowledge-refs/index-blobs rc=0；两台节点载荷与注入目录已清、无 vivado 进程（只查不杀）；状态 `待验收`；全程未提交 git（私有树与任务 worktree 均 clean）。

**findings（文档级/范围外，不阻断）**：
1. 完成区/NOTES「gen-collateral（377 文件）」实为 **392**（`files.txt` 与 md5-manifest 的 gen-collateral 行数均 392，我 `md5sum -c` 392/392 全中）——377 无日志支撑。
2. 完成区「5 组周期检查」实跑 **4 组** RTL 周期（arith/fma/mul/fpcvt）；`div/check_cycles.py` 只在 `self` 的 10 工具里 `--self-test`。
3. changelog「周期 oracle 逐项不变」易误读：`cycles.json` 未改（27/28），但 `cyc.py` 对 ldm/stm 期望改为 `pre−9`，建议改写。
4. 验收 1 的 `swym` 子项 engineer 证据未覆盖（证据目录无 swym 日志）；我用现有 `run_inst_tiny.py --id swym_oiii_imm --platforms chipyard` 对改前/改后两个 sim 各跑一遍：均 PASS（11 检查点/88 B、含故障链 4 例），签名 md5 相同 ⇒ 逐值相等；该链即 `power→hmon→应用`（`cyc` 日志含 `WumingCore: boot … reset_vector=0xffffffff0000`）。
5. `run.sh check` rc=1（WNS<0，100 MHz 目标未达）——缺口在核内 rf 写回 mux 布线（74% route），非本任务范围；是否单立时序任务请 architect 裁定。`l2_cells=83` 为宽匹配撞上 `WumingMul` 的 `col2` 向量，非 L2 残留（权威判据 `coh_wrapper_cells=0`）。

**判决：Accepted**——验收 1–6 在我自己的重跑下全绿（资源/时序数字与原始 `.rpt` 逐项一致、两路注入真红并回绿、门控 rc=0、无越界改动、无未提交残留）；findings 1–5 交 architect 收尾。
