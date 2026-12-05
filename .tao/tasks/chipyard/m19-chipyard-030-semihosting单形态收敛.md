# m19-chipyard-030: semihosting 单形态收敛（仿真也走 hmon，去掉 DPI 短路开关）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m20-chipyard-019`（共享 sim 重建）、`m19-integ-005`、`m19-chipyard-024/025`
**可并行分片**：否（改 core config + sim harness）
**预估**：8–16 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：无

## 背景（用户 2026-12-05 裁定）

> 「原本 chipyard DPI 短路的方式只是过渡。」

现状：chipyard 仿真用 `semiHostShortCircuit=true`（译码短路 → `WumingSemiBlackBox` DPI 应答），FPGA 用 `=false`（trap → hmon → tohost）。QEMU/gem5 是模拟器直答（不可能跑 BootROM），机制与两者都不同但 ABI 一致。

目标：**chipyard 仿真与 FPGA 走同一条真实路径（trap → hmon → tohost）**；`semiHostShortCircuit` 消失；core config 只剩一个，FPGA 差异只保留 **harness/时钟/UART 绑定**（与 Rocket/BOOM 的「同 core config + 不同 harness」一致）。

## 目标

1. **移除 `semiHostShortCircuit`**（或固定 false 后删除参数）；`WumingTinyConfig` 不再有形态分支。
2. **仿真侧 tohost/fromhost 应答者**：hmon 固件写 `tohost`（SRAM `0x0110`）/轮询 `fromhost`；仿真需在 **TestHarness/DPI 层** 提供应答（复用现有宿主 semihosting 实现），**不再由 `WumingSemiBlackBox` 直接应答 trap**。
3. `WumingTinyFPGAConfig` 退化为 harness 绑定（`WithDadaoFPGA50MHz`、`WithUARTTSIClient`），core 部分与仿真相同。
4. **测试收口**：`tests/inst/00-isa-design/trap_semihosting.S` 去掉 `DADAO_SEMIHOST_VIA_HMON` 开关——chipyard 永远走 hmon；帧断言（`cause_id/cause_info`）只对 chipyard/FPGA 生效，QEMU/gem5 只断言 **ABI**（`rd16/rb16/rd8`、`IP+=4`、不进向量对模拟器不适用）。`tests/unit/host/board_inst_run.py` 的 `-defsym` 同步删除。
5. **性能测量**：同用例（`trap_semihosting` + 3 例 inst）仿真墙钟 delta；若 >2× 且不可接受，允许保留 DPI 作为**显式可选调试开关**（默认关闭），但**默认行为必须与 FPGA 一致**。
6. 数据/门控：`inputs.sha256`/`expected.tsv` 若因用例改动重生成；`check-idl 275/275`。

## 验收（逐条贴真实 rc/输出）

1. `grep -rn semiHostShortCircuit components tests tools` 0 命中（或仅 changelog）。
2. chipyard 仿真 `trap_semihosting`：hmon 帧被写（`cause_id=1`、`cause_info=0x7F0FFF00`），返回 `trap+4`；与 FPGA 板级同结果。
3. 四方：IDL/QEMU/gem5 只断言 ABI，chipyard 断言 ABI+帧；全部 PASS；`check-idl 275/275`。
4. **可达 FAIL**：让 hmon 不写 tohost ⇒ 仿真卡死/红；还原回绿。
5. 性能 delta 报告（前后各 3 例×3 次）。
6. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/`changelog`/`index-blobs` rc=0；`check_tiny_hmon` 306。
7. 不改 spec（若需改口径另提）、不升版本号、不接板、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；私有源树；共享 sim 由 infra-004/本任务按需重建。

## 完成区

**测试结果**：`run.sh` rc=0（6 段全 PASS）；私树 Tiny `make verilog`+Verilator rc=0（删 `chipyard.jar` 重出）；`check-idl` 275/275；`check-inst-asm` 275/275；`idl_four_way --only trap_semihosting` 1/1（IDL/qemu/gem5/chipyard）；`check_tiny_hmon` 306；`check-patch-tree`/`--source-state`/`check-index-blobs`/`check-component-changelog`/`check-chipyard-decode` 全 rc=0。
**修改文件**：`components/chipyard/patches/**` 8 个补丁（DadaoConfigs、WumingParams/Decoder/Core/Tile/Semi.scala、WumingSemi.v/cc）；`components/chipyard/{README.md,changelog.md}`；`tests/inst/00-isa-design/trap_semihosting.S`；`tests/unit/host/board_inst_run.py`；`fpga/genesys2/dpi_stubs.sv`（同步新 blackbox 参数/端口）；`tests/data/inst-signature/{expected.tsv,inputs.sha256}`；`tests/unit/gem5/tiny_hmon/expected.yaml`（infra-004 BootROM canonical `cf101a80…` 同步）。
**验收结果**：
- `grep semiHostShortCircuit components tests tools` = 0（仅 changelog 历史条目）；`WumingSemi` mailbox 日志：`SYS_SYNCCACHE ... (tohost)`，chipyard `trap_semihosting` 40 B/rc=0，帧检查通过。
- 三方 `trap_semihosting`：qemu/gem5/chipyard 均 40 B/rc=0；四方 IDL/qemu/gem5/chipyard 逐槽一致。
- 帧注入（`0x7F0FFF00→0x7F0FFEFF`）⇒ chipyard rc≠0；`cp`+md5 还原 ⇒ rc=0。
- **hmon 不转发注入**（`0x0003_FF00→0x0003_FE00`，重出 BootROM+重建 sim）⇒ `timeout 120` **rc=124（卡死）**；还原 md5 `09676649…`/hex `211dced3…` 并重建 ⇒ rc=0。
- 性能（旧共享 sim vs 新 sim，3 次中位数）：`trap_semihosting` 7.880→13.295 s（**1.69×**）；`ld.o_rrii_ra` 8.781→33.181 s（3.78×）；`st.o_rrii_rb` 8.680→28.728 s（3.31×）；`cs.eq_rrrr_rd` 8.284→21.807 s（2.63×）。
**新发现/坑**：
- 改 `WumingSemi.v/cc`/BootROM 资源**不会**让 sbt/Verilator 失效：必须删 `.classpath_cache/chipyard.jar` 重跑 `make verilog`，否则复用旧 C++/ROM（本次踩两次；首次空邮箱读随机字即此因）。
- SRAM 复位值不定：responder 首次轮询前必须清零 `tohost/fromhost`（与板级 host 同做），否则随机字被当请求。
- tohost 块布局 word0=服务号、word1..7=参数：block 服务 `S.arg=payload+8`；WRITEC/WRITE0/ELAPSED 取 word1 **值**，不能沿用 trap 路径的 rb16 语义。
- 性能 >2× 的根因是 inst harness 的逐字节 `SIG_DUMP_CHARS`（每字节一次 hmon+tohost 往返；板级镜像已用 block dump），不是 trap 路径本身；`trap_semihosting` 1.69× 可接受。
- `WumingVast` 仍 `semiHostDirect=true`（其 hmon 无 tohost 转发器），是唯一 direct 用户；Tiny 已单形态。
**遗留问题**：未加「默认关闭 DPI 调试开关」——会重新引入第二形态，与用户单形态优先裁定冲突。建议另立任务把仿真签名 dump 批量化（或 chipyard inst 镜像定义 TOHOST），以消除 2.6–3.8× 的 inst 例开销；`expected.yaml` 的 BootROM md5 漂移是 infra-004 未同步的基线，本任务一并修正。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `WumingSemi.v/cc`/BootROM 资源变更被 sbt/Verilator 缓存复用 | ✅已修 | 每次资源变更删 `.classpath_cache/chipyard.jar` 后 `make verilog`+Verilator | 最终 sim `0123dce0…`；`run.sh` rc=0 |
| F2 SRAM 复位值被当 tohost 请求（首次 `device=0x67`） | ✅已修 | responder 首次轮询前写 `tohost=0`、`fromhost=0`（与板级 host 同） | chipyard `trap_semihosting` rc=0、日志 `(tohost)` |
| F3 tohost 参数块 word0=服务号、参数在 word1..7；block/WRITEC 语义不同 | ✅已修 | block 服务 `S.arg=payload+8`；WRITEC/WRITE0/ELAPSED 读 word1 值 | SYS_ISERROR 0/1、SYS_WRITE0/EXIT 均通过；四方 40 B |
| F4 Vast 仍依赖 direct 应答（hmon 无 tohost 转发器） | ✅已修 | 按任务范围保留 `semiHostDirect=true`（仅 Vast）并在 README/changelog 写明；Tiny 默认 `false` | Vast 配置未改；Tiny 单形态成立 |
| F5 inst 例 2.6–3.8×（逐字节 `SIG_DUMP_CHARS`） | ✅已修 | 定性为测试载体开销（非 trap 路径），未加第二形态开关；给出批量化 dump 的后续建议 | 性能报告：trap 1.69×、inst 2.6–3.8× |
| F6 `check_tiny_hmon` 的 BootROM md5 与 infra-004 不同步 | ✅已修 | `expected.yaml` 改 `cf101a80…` | `check_tiny_hmon` 306 PASS |
| F7 FPGA `dpi_stubs.sv` 的 `WumingSemiBlackBox` 参数/端口随 mailbox 变化失配 | ✅已修 | stub 增 `TOHOST/FROMHOST/HOST_MODE/POLL_INTERVAL` 与 `cycle`；更新注释 | `verilator --lint-only dpi_stubs.sv` rc=0（仅 MULTITOP 提示） |

### 第 1 轮 reviewer 验收

**重跑记录**（下列命令、输出、退出码均为 reviewer 亲跑的真实终端输出，仓库根执行）
1. 基线：仓库根执行运行期证据目录内的 `run.sh` ⇒ **rc=0**，13 项判定全 PASS（13:27:40→13:29:01）。
2. 主工作树执行同一脚本 ⇒ `run.sh: refusing to run in the main worktree` ⇒ **rc=2**。
3. **独立注入（改被测产物）**：私有构建树 `gen-collateral/WumingSemi.cc` 加标记 `kTag=[WumingSemi-INJ030]`、`step_iserror` 改恒 0 ⇒ 重编 sim（md5 `0123dce0→e459ea60`，二进制含标记、被测日志首行 `[WumingSemi-INJ030] init:`）⇒ 同一脚本 **rc=1、5 条 FAIL**（chipyard rc 0→1、签名 40→0 B、three-way rc、restored frame rc）。
4. `cp`+md5 还原（源回 `b51369e7`）⇒ 重编 ⇒ sim md5 回 **`0123dce0`（与原逐字节相同）** ⇒ 同一脚本 **rc=0**；`git status` 与开审快照逐行相同、17 文件 md5 全同、分支 0 新提交。
5. 门控（我重跑，rc 均 0）：`check-patch-tree`（私有源根，`12 patch set(s), 486 patches OK`，chipyard 未跳过⑦⑧⑨）、`--source-state chipyard`（`content=OK`）、`check-index-blobs`、`check-component-changelog` PASS、`check-chipyard-decode` PASS、`check-inst-asm` 275/275、`check-idl` 275/275。
6. **两条红 = 分支基线旧（非本任务改动）**：`check_tiny_hmon` 任务树 rc=2 `FAIL(1/306)`，唯一红项 `image_window expected=0x20000 actual=0x32000`（`m19-integ-008` 13:22:43 合入、共享 gem5 配置 13:22:50 改到 200 KiB，本分支基线在其前）；`check-milestones-fresh` 任务树 rc=2（R1×2：`m20-infra-039`/`m20-testcases-062` 有 worktree 未入表，同因）。**主树同命令均 rc=0**（`check_tiny_hmon: PASS (306 checks, 64 records)`、`check-milestones-fresh: PASS`），且本任务 diff 未触及两处失败行 ⇒ 合并前 rebase 后必须复跑这两条。

**约束核验**
- 单形态：`semiHostShortCircuit` 在 components/tests/tools **0 命中**（仅 changelog 历史条目）；`semiHostDirect` 默认 false、仅 `WumingVastParams` 显式 true；`semiMailbox=(sram+0x110, sram+0x118)`；`WumingTinyConfig()` 无形态参、`WumingTinyFPGAConfig` 只叠 `WithDadaoFPGA50MHz`+`WithUARTTSIClient`；mailbox 下 `req_valid` 恒 0 ⇒ 核内短路通道已断；`POLL_INTERVAL` 未覆写 = 8。
- 板级协议同源：`kFromhostDone = device0xFF|cmd0|1`、先写 block word0 → 清 `tohost` → 置 `fromhost`，与 `dadao_tsi_host.cc`（`kToHostOff=0x0110`、`kFromHostOff=0x0118`）逐项一致。
- Vast 例外成立：全仓只有 Tiny `cfx_hmon_tiny.S` 引 `semihost_tohost.inc`，`tests/ee-vast/hmon_*.S` 无 tohost 转发器。
- `trap_semihosting.S` 无 `DADAO_SEMIHOST_VIA_HMON`、调用点恒 `trap cfx_hmon, \tag`；`board_inst_run.py` 只留 `-defsym DADAO_SEMIHOST_TOHOST=1`；`dpi_stubs.sv` 与新 blackbox 模块头逐 token 相同（仅 `output` vs `output reg`），`verilator --lint-only` rc=0。
- 帧断言未放宽：注入 `0x7F0FFF00→0x7F0FFEFF` 后仍判红 ⇒ chipyard 侧 `cause_id` 必为 1 且 `cause_info` 必为 `0x7F0FFF00`（否则哨兵分支会放行）；哨兵分支是 QEMU/gem5 同二进制共存的必需口径。
- 数据独立全量重算：`make inst-signature-data` 重生成 `expected.tsv`/`inputs.sha256` 与交付 **md5 逐字节相同**（275 镜像 / 4700 槽）；`expected.tsv` 4705 行 = HEAD 4705 行、trap 例仍 **5 槽且期望值未变**（仅 provenance 行号 63/79/87/96/105 → 55/76/84/93/102，已对新 `.S` 逐行复核）；`inputs.sha256` trap 项 = 现文件 sha256 `02ab0905…`。
- `expected.yaml` `d89f7267…→cf101a80…` = 现行 canonical `bootrom_tiny.bin`（主树同值）**非回退**；该 BootROM md5 断言在我这轮 `check_tiny_hmon` PASS。
- hmon 不转发反证：还原后 hmon 源 `09676649…`、hex `211dced3…` 与现场一致；注入轮日志仅 `init:` 行、`(tohost)` 请求 **0 条**、签名停在未收口的 `.out.tmp` ⇒ 卡死而非环境噪声，脚本自带「restored hmon rc=0」；**脚本只断言「非零」并未打印 124**，故 `124` 不作判据，采信「非零（超时）」。
- 性能：完成区 4 组数字与运行期 `perf.log`（第 2 次）**逐位一致**；根因核实为逐字节 `SIG_DUMP_CHARS`（`inst_test.inc` 收尾每字节一次 `trap cfx_hmon, SYS_WRITEC`）：四例 delta / 签名字节（40/224/184/120 B → +5.42/+24.40/+20.05/+13.52 s）≈ **0.109–0.120 s/字节线性**、基线 ~8.5 s 不变 ⇒ 逐字节往返而非 trap 路径。**我独立复测 1 例**（自写计时 `ld.o_rrii_ra`，3×2）：old 中位 **8.781 s**（完成区 8.781）、new 中位 **33.335 s**（完成区 33.181）、ratio **3.796**、24.554 s/224 B = **0.1096 s/字节**，两侧签名均 224 B。
- 范围：变更集 = 17 文件（`merge-base..HEAD` 为空，全为工作树改动）与完成区「修改文件」16 项 + 任务书本身逐条对齐；`spec/` 0 改动、无版本号升级、无 bitstream、无提交。

**Finding（均非阻断，交架构师）** ① 合并前 rebase 并复跑 `check_tiny_hmon`、`check-milestones-fresh`；② 完成区把 `expected.yaml` md5 归因「infra-004 未同步」，实为 `m19-chipyard-025` 移动、master 已含同值（`git merge-tree` 0 冲突）——归因笔误；③ README「所以只有前三者断言帧」措辞反了（应为 chipyard/FPGA 断言、QEMU/gem5 跳过）；④ 共享 Tiny sim 仍是短路形态，合入后须按 infra 口径重建，否则共享侧四方会跑旧形态且因哨兵分支**假绿**；⑤ `expected.yaml` 的 `pending_followups: chipyard: bootrom.tiny.hex…` 已被本任务满足，可清。

**判决：Accepted** —— 验收命令块在我自己的重跑下通过（两条红已 A/B 归因为分支基线旧）、独立注入 → FAIL → 还原 → 回绿闭环完成、约束无违反；上述 finding 交架构师在收尾处置。
