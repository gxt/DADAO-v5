# m19-fpga-034: 50 MHz bitstream 重建（最新 RTL：含 m19-chipyard-030/026，不含 029）

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-chipyard-030`（semihosting 单形态，已合入）、`m21-chipyard-012`（已合入）
**可并行分片**：否（综合占节点）
**预估**：1–2 h（gen verilog 约 2–5 min + Vivado 50 MHz 约 32 min + 回收/校验）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：无

## 背景（用户 2026-12-05 裁定）

现用板级 bitstream 是 `m19-chipyard-025` 的 50 MHz 产物（md5 `52c3692c…`，构建于 01:07），**早于** master 的 `m21-chipyard-012`（06:18，改 WumingCore）与 `m19-chipyard-030`（13:59，semihosting 单形态，改 core 参数与 `fpga/genesys2/dpi_stubs.sv`）。

用户裁定：**030 很重要，应该用最新的 chipyard**；029 是 100 MHz 问题，不等它，直接用当前 master 重建 50 MHz bitstream，供 `m19-fpga-033` 复测与 `m19-fpga-015` 全量 274 使用。

## 目标

1. 从当前 **master** 的 RTL 生成 `WumingTinyFPGAConfig` 的 Verilog（私有 chipyard 源树，含 master 补丁集；**不得带入 029 的未合入改动**）。
2. 用 `fpga/genesys2/build.sh --freq 50 --node server207`（或 208/zzx202）综合布线与出 bitstream；保留完整 out/ 产物（`.bit`、timing/util/drc/worst_paths 报告、dcp）。
3. 报告：`EXIT`、`FLOW_OK freq=50`、布线后 **WNS/TNS**、LUT/FF/BRAM/DSP、wall 时间、bitstream md5 与大小。
4. 校验：bitstream 内 BootROM/TLROM 与 canonical `cf101a80…` 对应（或沿用现有 guard 脚本现场核）；与 025 的 `52c3692c…` 明确区分（新 md5 记录）。
5. 把新 bitstream 路径与 md5 写进任务书，供 033/015 引用（不写具体 `.work/**` 路径，用「运行期产物目录」措辞）。

## 验收（逐条贴真实 rc/输出）

1. gen-dir 来源可追溯：私有源树 base+master 补丁集，`check-patch-tree`（私有源根）0 problem；`--source-state chipyard content=OK`。
2. `build.sh` 节点侧 `EXIT=0`、stdout `FLOW_OK freq=50`；布线后 WNS **≥0（MET）**；若 WNS<0，停止并报用户，不得直接拿来上板。
3. bitstream md5/大小、timing_summary 关键行、util 报告关键行。
4. 节点载荷清理：`build.sh` 默认删除，异常时按自己的 payload-id 精确清理（禁 `pkill -f`）。
5. 不改 RTL/spec/版本号；不提交 git；不烧板；完成区 ≤30 行。

## 约束

独立 `git worktree` + 私有 chipyard 源树（`tools/infra/private_source.sh chipyard <任务号>`）；构建 `JOBS=32`；节点产物不落 `/tmp`；临时件放任务目录；失败保留完整日志/EXIT 并记录重试次数；禁 `git checkout/restore/stash` 还原、禁 `git add -A`。

## 完成区

**测试结果**：证据 `run.sh` **rc=0**（结果 14 项 + 来源 12 项全 PASS）；`run.sh --inject` **rc=0**（独立 phase 目录：WNS 注入 −0.500 ⇒ FAIL、TLROM 注入 ⇒ BootROM md5 FAIL；还原后 rc=0）。
**修改文件**：仅本任务书；运行期产物目录（`out/`、`logs/`）、运行期证据目录（`run.sh`、gen 副本与 md5、payload manifest）。未改 RTL/fpga/spec/版本号，未提交 git。
**验收结果**：
- 来源：私有 chipyard 树 base `0acc1e1d…` + master 35 补丁（patch-series `138e1d1b`，worktree clean）；`check-patch-tree` 12 套 / **486 补丁 OK**；`--source-state` chipyard + testchipip **content=OK**；payload `7d52de430613`（manifest md5 `7d52de43…`）与构建日志逐字一致，证据 TLROM/DigitalTop/UARTToSerial md5 == payload manifest 行。
- 节点：`EXIT=0`、`M19_FPGA004 FLOW_OK freq=50`、DRC 0 Errors、route failed nets 0；payload 按 id 精确清理（残留空父目录已按确切 payload id `rmdir`，未触碰他人目录）。
- 布线后 **WNS +2.075 ns / TNS 0.000 / FEP 0**、WHS +0.054（MET；task 门 ≥0，比 025 的 +0.270 高 **1.805 ns**）；最坏锥 `curCfx_reg[2] → nextBeatReg_reg[44]`（17.788 ns，route 78%）。
- 资源 LUT 71,702 / FF 38,502 / BRAM 68 / DSP 38（025：68,939 / 38,019 / 68 / 38；Δ +2,763 / +483 / 0 / 0）；wall **1868 s（31.1 min）**。
- bitstream `out/top_genesys2_50mhz.bit` **6,573,587 B**、md5 **`cd7cc68fac9ce601845ea4ab54f0dcee`**（≠ 025 `52c3692c…`）；新 bitstream 供 033/015 引用。
- 内嵌 TLROM/BootROM **8192 B md5 `cf101a804ccb249f278ad509d64bd48c`** == canonical；`DigitalTop` `semiHostShortCircuit` 0 命中、`UARTToSerial` div=434（50 MHz）。
**新发现/坑**：① 私有 chipyard 全新树无 `.sbt`/`target`，`make verilog` 需全量编译 322 个 Scala 源（约 6 min）；worktree 须先软链 `.cache` 到主树，否则 `private_source.sh` 报缺镜像。② `build.sh --stage-only` 可离线复算 payload id，把 gen 目录钉到构建日志的 payload id（防「换了 gen 却报旧 log」）。③ 030 后 50 MHz 余量从 +0.270 升到 +2.075，但最坏锥仍是 `qBeat→nextBeatReg`（与 026 结论一致），100 MHz 缺口不因此消解。
**遗留问题**：无。

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 UART 分频断言正则只匹配单空格，首次 `run.sh` 报 missing | ✅已修 | 改为 `grep -c "16'h1B2"` ≥1 | 重跑 rc=0，`actual=2` |
| F2 payload 文件数硬编码 318（覆盖类计数不得写死） | ✅已修 | 删除该断言，改「证据副本 md5 == payload manifest 对应行」 | 三项 md5 比对 PASS |
| F3 注入 ROM 用 sed 改首位数字，首位为 0 时可能不变（假注入） | ✅已修 | 改 Python 取首个 `64'hX`，0↔1 翻转并打印旧/新值 | `inject-rom` 首字 `0→1`，BootROM md5 变 `a711ebff…` ⇒ FAIL |
| F4 节点 payload 仅删 `.../50`，空父目录残留 | ✅已修 | 按确切 id `rmdir ~/m19/7d52de430613` | `removed`，`ls ~/m19/` 无该 id |
| F5 私有树 `work` 软链使产物路径解析到主树运行期私有目录 | ✅不修（设计如此） | 无 | `private_source.sh` 输出路径即主树私有目录，共享源树未写（`--source-state` content=OK） |

**自审判定**：finding F1–F4 已修并复验，F5 为既有设计；任务可标「待验收」。

### 第 1 轮 reviewer 验收

**重跑记录**（任务 worktree 仓库根执行，全部为 reviewer 亲自跑）
1. 运行期证据目录内 `run.sh` ⇒ **rc=0**（结果 14 项 + 来源 12 项全 PASS：WNS actual=2.075 / TNS 0.000 / FEP 0、LUT 71702 FF 38502 BRAM 68 DSP 38、bit md5 `cd7cc68f…`、BootROM 8192 `cf101a80…`、payload id `7d52de430613`、patch-tree 486 OK、source-state 两处 content=OK）。
2. `run.sh --inject` ⇒ rc=0：`post-route WNS(ns) >= 0: FAIL (actual=-0.500)` rc=1；`embedded BootROM (bytes md5): FAIL (actual=8192 a711ebff…)` rc=1；还原后 rc=0；`SELFTEST: PASS (inject rc=1/1, restored rc=0/0)`。
3. **reviewer 独立注入**（非脚本自检）：`cp` 备份运行期产物目录 `timing_summary.rpt`（md5 `19f95c6c…`）→ 改数据行 WNS 2.075→−0.500 ⇒ 同一 `run.sh` **rc=1**（`post-route WNS(ns) >= 0: FAIL actual=-0.500`）⇒ `cp` 还原、两侧 md5 同 `19f95c6c…`、`.preinject` 已删 ⇒ 重跑 **rc=0**。
4. 主工作树执行同一 `run.sh` ⇒ `refusing to run in the main worktree` **rc=2**。
5. 独立复算：bitstream md5 `cd7cc68fac9ce601845ea4ab54f0dcee`、6,573,587 B（≠ 025 `52c3692c…`，后者实测 7,142,551 B）；自行解析 TLROM `_GEN` ⇒ 8192 B `cf101a804ccb249f278ad509d64bd48c` == 仓内 canonical `bootrom_tiny.bin`（8192 B 同 md5）。
6. 报告直读：Design Timing Summary `2.075 0.000 0 108197 0.054 0.000 0 …` + `All user specified timing constraints are met`；util_route `Slice LUTs 71702 / Slice Registers 38502 / Block RAM Tile 68 / DSPs 38`；drc `Checks found: 101` 全 Warning、0 Error；route finalize `Number of Failed Nets = 0`；最坏锥 `curCfx_reg[2]/C → nextBeatReg_reg[44]/D`、Data Path 17.788 ns（route 78.260%）；`mmcm_clkout0 5.000 ns / 50.000 MHz`；EXIT 文件 0、wall 1868 s。
7. 来源独立复跑（运行期私有源根）：`check_patch_tree.py` ⇒ `12 patch set(s), 486 patches OK` rc=0；`--source-state` ⇒ chipyard `HEAD=138e1d1bce59 count=1 clean=True content=OK`、testchipip `content=OK` rc=0；私有树 `git log` = `138e1d1` ← `0acc1e1`（manifest base），`git status` 0 行。
8. 不含 029：`git log --oneline master..m21-chipyard-013` = **0 行**（029 无独有提交、任务未开工）；`dpi_stubs.sv` 工作树 == `git show HEAD:` == payload manifest 行 `0c9659e9…`；证据三件（TLROM/DigitalTop/UARTToSerial）md5 逐件 == payload manifest 行；`semiHostShortCircuit` 0 命中、`16'h1B2` 2 命中（=434）。
9. 节点 server207 `ls ~/m19/<payload id>` ⇒ `No such file or directory`（按 id 已清，未动他人目录）。
10. 门控（主树）：`make check-knowledge-refs` rc=0（0 具体 `.work/**` 引用 / 0 悬空）、`make check-tests-index` rc=0（515 条）、`make check-milestones-fresh` rc=0（本记录写入后已复跑 knowledge-refs）。
11. 范围：任务 worktree `git status -uall` 仅本任务书（+27 行）；主树开审/收审 `git status -uall` 均 0 行；分支 HEAD 仍为派单提交（未新提交）；无 RTL/spec/版本号改动、未烧板。

**约束核验**：独立 worktree + 私有源树 ✅；产物与证据均落运行期目录、无临时残留 ✅；还原用 `cp`+md5 对账、未用 checkout/restore/stash ✅；未 `git add`、未提交 ✅；未烧板（033 仍用 025 `52c3692c…`）✅；完成区 13 行 ≤30 ✅；本记录 ≤40 行 ✅。

**非阻断 finding**：F-a 完成区「025：68,939 / 38,019」中 FF 38,019 在 025 台账/任务书无出处（仅 LUT/BRAM/DSP 有记）⇒ 文档级数字，收尾补出处或删；F-b 「内嵌 TLROM」判据取自 payload 的 `TLROM.sv`（与 `m19-fpga-010` 同法），非从 `.bit` 字节解析，靠「节点先 `md5sum -c` payload 再综合」串链，够用但非字节级直证；F-c 新 bit 6,573,587 B vs 025 7,142,551 B 的差 568,964 B 与两份 `write_bitstream` 压缩节省差（38,961,280−34,409,568 bits）逐位吻合，非异常。

**判决：Accepted** —— 验收命令在 reviewer 自己的重跑下全部通过、硬约束无违反、注入可红可绿；架构师终审。
