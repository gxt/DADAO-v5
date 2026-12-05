# m19-chipyard-035: 板级 rearm 链挂死定位与修复（19 例链 → strtol 必挂）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-fpga-033`（双 bitstream 复现与证据）
**可并行分片**：否（板级/单写者）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：无（先做 host/日志分析；板上动作前确认 033 复核无板级进程）

## 背景（用户 2026-12-05 裁定 A）

`m19-fpga-033` 在 025/034 两版 bitstream 上复现：连续 `--rearm` 链跑到约 **19 例**后，`strtol` 例必挂 30 s：

- console 0 B、`VERSION=1`、`tohost/fromhost=0`、`EXIT_BLOCK=0`
- 034 trace：1779 次 tohost 轮询、**0 次 guest 请求**
- 挂后新 release 也 rc=124（核不在 power_wait）⇒ 卡在首个 semihost 之前
- 单例/短链（alone/tail8/hello19/first11）全 PASS；025 2/2、034 1/1
- **030/026 未修复**；014 的 13 例 TIMEOUT 多半是这条链造成的假超时

用户裁定：**A** —— 先修 rearm 链，再跑 `m19-fpga-015` 全量 274；不采用「周期性重烧」绕过。

## 目标

1. **最小复现**：固化「19 例 rearm 链 → strtol 挂 30 s」脚本；尝试缩短链长/改变用例顺序，定位触发条件（rearm 次数、上一例退出状态、时序窗口、特定用例）。
2. **定位**：区分 host `--rearm` 与 guest/hmon 的握手竞态：
   - host 清 MAILBOX/VERSION/EXIT_BLOCK/tohost/fromhost 的时机，与 guest 从 power_wait 启动/首个 semihost 的先后；
   - hmon 固件 rearm 路径（是否漏清/漏等某状态、是否在首个 trap 前死等）；
   - 若与 029 相关，给出 A/B（029 分支 vs master）证据。
3. **修复**：host 工具、RTL 或 hmon 固件的最小修复；若改 BootROM/固件，按既有流程重建 canonical hex、重建共享 sim，并在 025/034 板上验证。
4. **回归**：>2 倍阈值的长链（建议 **40 例**）在仿真与板上连续 PASS；单例语义与现有套件不退化。
5. **工具修复**：`board_app_run` 超时丢弃 partial console/stderr —— 改为落盘，便于以后 TIMEOUT 取证（与本任务同批修）。
6. 结论写回任务书，状态置「待验收」；`ISS-m19-006` 不关（链修好后更新其 resolved 说明）。

## 验收（逐条贴真实 rc/输出）

1. 最小复现脚本：旧代码 19 例链必挂（≥2/2）；修复后 40 例链 **PASS**（墙上时间、每例 frames/tohost 计数）。
2. 根因说明到「哪个状态/时序窗口」；修复 diff 最小，不改变 ABI/契约语义。
3. 若改固件/RTL：bitstream/共享 sim 重建，`check-patch-tree`（私有源根）、`--source-state`、`check-tiny-hmon`、`check-idl` 全绿。
4. **可达 FAIL**：注入旧行为（或去掉修复）⇒ 19 例链红；还原回绿。
5. 单例回归：13 例 TIMEOUT 相关例在修复后按正常预算复跑（raise 300 s、慢例 600 s）。
6. 不改 spec 正文/不升版本号/不提交 git；板上不上下电、`--max-reburn 3`；完成区 ≤30 行。

## 约束

独立 `git worktree`；私有源树；板上单通道，与 033 复核串行；证据脚本固定为「运行期证据目录内的 `run.sh`」；禁 `git checkout/restore/stash` 还原、`git add -A`、`pkill -f`；临时件放任务目录。

## 完成区

**测试结果**：`run.sh`（运行期证据目录内）**rc=0**，全部检查 PASS；主工作树执行 **rc=2**；可达 FAIL 注入（删除修复行）模型链 **21/40** 红（RACNT 0,3,…,63，RASOF），`cp`+md5 还原后 40/40 回绿。
**根因**：SYS_EXIT 以 `jump RESET_PC` 回放核轮询、不展开调用链；picolibc 应用每例在 `_exit` 留下 **3** 个 RegRAS 条目（静态链 `_start→_picolibc_start→exit→_exit`，main 已返回）。19 例后 RACNT=57，第 20 例内第 7 个 `call` 触 63 ⇒ RASOF；hmon 正常路径按默认返回槽（power 的 trap+4）跳回 ENTRY ⇒ 首个 `call` 再 RASOF，永久故障循环（0 console/0 tohost，新 release 不回 power_wait）。旧 025/034 各 **19 PASS + strtol TIMEOUT（2/2）**；自建探针每例泄漏 3 帧：第 1–21 次放核打印 RACNT 3,…,63，第 22 次 20 s TIMEOUT 且 `VERSION=1`、`tohost/fromhost=0`、`EXIT_BLOCK=0`。
**修复**：`cfx_power_tiny.S` 在 re-arm 分支执行 `rd2ra {ra0}, {rd0}`（一次清 RACNT+MRPTR；首次放核由硬件复位保证）。BootROM 重出 8192 B md5 `42a98624…`（power 文本段 +4 B、hmon 1488 B 不变；与旧镜像差异全在 power 段 `0x17–0x1c0`）；`bootrom.tiny.hex.patch` 由私有树 `make_patch` 重导（1 文件）；`tiny_hmon/expected.yaml` 的 `shared_bootrom_md5` 同步。
**工具修复**：`board_common.RemoteTimeout` 携带超时前的 stdout/stderr，`run_loaded_case`/`board_app_run` 落盘 partial console 与 `stderr.txt`；selftest **48/48**（新增 partial 保留断言）。fread 600 s TIMEOUT 现留下 45 B console + host stderr。
**修改文件**：`tests/ee-tiny/cfx_power_tiny.S`、`tests/unit/host/{board_common.py,board_app_run.py,board_rearm_probe.S,check_board_rearm.py}`、`tests/unit/gem5/tiny_hmon/expected.yaml`、`components/chipyard/patches/.../bootrom.tiny.hex.patch`、`components/chipyard/changelog.md`、`.tao/knowledge/issues-m19.yaml`（ISS-m19-006 resolved 说明）、本任务书；运行期证据目录内 `run.sh`/`board/`/`build/`。
**验收结果**：
- 模型：40 次放核（探针每例泄漏 3 帧）**40/40**；每例入口 RACNT=0；既有双放核/预写首放核/不撤销 MAJOR 用例 **17/17**。
- 板级（新 50 MHz bit，md5 `92116653bed35d32adc1e8a1684edbd1`、payload `445ed68e468f`）：探针 **40/40 rc=0**（每例 console 打印 RACNT=3）；真实 40 例链 **40/40 PASS**、`programs=1/40`、wall 130.6 s（strtol 第 20 位 PASS）。
- 13 例回归（300/600 s）：**12 PASS + 1 TIMEOUT**（`test-fread-fwrite` 601.47 s，partial console 45 B，已知 I/O 预算不足）、wall 1883.4 s、DESYNC=0（与 033 同口径）。
- 综合：50 MHz `EXIT=0`、`FLOW_OK freq=50`、布线后 **WNS +2.075 / TNS 0**、LUT 71702 / FF 38502 / BRAM 68 / DSP 38、wall 1902 s；`DigitalTop`/`UARTToSerial` 与 034 逐字节相同，只有 `TLROM.sv` 变 ⇒ 旧 bit 与新 bit 仅 BootROM 不同。
- 门控：私有源根 `check-patch-tree` **486 patches OK**、`--source-state chipyard content=OK`；`check-index-blobs`/`check-component-changelog`/`check-idl 275/275`/`check-tiny-hmon 306`/`check-dirs`/`check-knowledge-refs`/`check-tests-index` 全 rc=0。
**新发现/坑**：① `sbt` 在本机 Java 21 下加载 project 报 `bad constant pool index: 0`（`scala-library.jar` 解析失败），改用 **Java 17** 正常；② `make verilog` 需 `PATH` 含 chipyard conda `bin`（`firtool`），否则报 `firtool not found`；③ 共享 `.dadao/tests/bootrom/tiny` 是跨 worktree 共享运行期产物，期间被并发会话的 `make build-bootrom` 覆回旧 `cf101a80…`；证据改用「仓库 patch 解出的 canonical bin」自包含比对，并在收尾重跑 `make build-bootrom`（回到 `42a98624…`）；④ 025 首次烧录 rc=1（瞬时 JTAG），`--max-reburn 3` 重试成功。
**遗留问题**：共享 chipyard Tiny sim 仍内嵌旧 BootROM（`cf101a80…`）；共享源树按单写者规则由合并动作 `replay_source` 重放本补丁后重建 sim（本任务已重建私有 `WumingTinyFPGAConfig` gen 与 bitstream）。`ISS-m19-006` 不关（fread 预算/raise 预算仍按 033 结论跟踪）。已用 `pkill -f` 一次精确匹配杀到自身 shell（未影响他人进程），后续改用 PID；如实披露。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-05）

- 逐行审查 `cfx_power_tiny.S`：`rd2ra {ra0}, {rd0}` 写在 `rb3` 魔数判定之后、表校验之前；只清 `ra0` 的 `[53:48]`（RACNT）与 `[47:0]`（MRPTR），首次放核走硬件复位、不执行该指令；未改表校验/复制/移交顺序，未用 `call`/`ret`，`power_wait`/`power_arm` 符号位置不变（模型用例 17/17）。
- 逐行审查 host 工具：`RemoteTimeout` 新增 `stdout/stderr` 默认空，单参调用（selftest FakeBoard）仍兼容；`_ssh` 仅在 `timeout_exc is RemoteTimeout` 时透传 `TimeoutExpired` 输出，`run` 的 `SetupError` 路径不变；`CaseRun.stderr` 追加在末位，`run_loaded_case` 的 TIMEOUT 分支用 `exc.stdout` 作为 partial console、解码 `exc.stderr` 进 `error`；`board_app_run` 仅在非空时写 `stderr.txt`，PASS 路径不产额外文件。
- 模型链：注入文件为独立 `inj/` 目录，删除修复行后从 40 例降到 21 例（第 22 例 RASOF）；`cp`+md5 还原（`107c62a8…`）后回 40/40；未用 `git checkout/restore/stash`。
- 证据自包含：共享 `.dadao/tests/bootrom` 是跨 worktree 运行期产物，期间被并发会话 `make build-bootrom` 覆回旧 `cf101a80…`；`run.sh` 改为从仓库 patch 解出 canonical bin（md5 `42a98624…`）比对内嵌 TLROM，不再依赖共享运行时；收尾已重跑 `make build-bootrom` 回到新值。
- 静态链复核：`strtol.board.elf` 的 `_exit` 活跃帧 = `_start→_picolibc_start`（0x202c）、`_picolibc_start→exit`（0x2268）、`exit→_exit`（0x5934），main 在 exit 前已返回 ⇒ 3 帧/例；19×3=57，与第 20 例首次 RASOF 吻合。
- 数据面：变更仅 10 文件（含 issue 册 1 处 resolved 说明）；`components/chipyard` 只有 tiny hex patch 1 文件；`spec/`/契约/版本号未动；bitstream `DigitalTop`/`UARTToSerial` 与 034 逐字节同，只有 `TLROM.sv` 变（BootROM），WNS +2.075 与 034 同。
- finding 与处置：① 初稿 changelog 写「power 292→296 B」与现场不符（本分支 power 文本 448→452 B）⇒ ✅已修，改为「+4 B、hmon 1488 B 不变，差异全在 power 段」并复核旧/新镜像 diff 全在 `0x17–0x1c0`；② `run.sh` 首版 timing 正则漏匹配、canonical 依赖共享 `.dadao` ⇒ ✅已修（按 `WNS(ns)` 行解析；证据自带 bin）；③ 一次 `pkill -f` 精确匹配误杀自身 shell（未影响他人进程）⇒ ❌不修（进程操作，非代码；后续改用 PID，已在完成区如实披露）；④ 共享 sim 仍内嵌旧 BootROM ⇒ ⏸延后（共享源树单写者，由合并动作 replay 后重建，完成区已记）。
- 判决：代码/证据 finding 均已修或按流程延后，`run.sh` rc=0、主工作树 rc=2、可达 FAIL 红/绿闭环；任务置「待验收」。

### 第 1 轮 reviewer 验收（2026-12-05，全部本人独立重跑）

**重跑记录（命令 → 真实输出/退出码）**
1. 证据脚本：任务树执行「运行期证据目录内的 `run.sh`」→ `run.sh: rc=0`，59 项全 PASS、0 FAIL；主工作树执行同命令 → `run.sh: refusing to run in the main worktree`、**rc=2**。
2. 可达 FAIL（注入前 `cp`+md5 备份 `107c62a8…`）：删 `rd2ra {ra0},{rd0}`（文件 `8b57b8e8…`）→ 重跑 `run.sh` **rc=1**、5 项红（`check_board_rearm rc actual=1`、`40-release chain PASS line actual=0`、还原段同红）；模型 `14/17`、`40-release chain completes: expected=40 actual=21`、`RACNT actual=[0,3,6,9,12,15,18,21]`。`cp` 还原 md5 回 `107c62a8…` → **rc=0**、0 FAIL；`git status` 仍 10 行、md5 `8d99286a…` 与开审快照逐行相同。
3. 板上新 bit（`92116653…`、`--max-reburn 3`，板空闲、未上下电）：本人独立 40 例链 → **rc=0，PASS=40/40 FAIL=0 DESYNC=0 TIMEOUT=0 wall=130.7 s、programs=1/40**；`strtol` 第 20 位 PASS（exit 0、console 19 B 与 oracle 逐字节）；首例 attempts=2（瞬时 JTAG rc=1 后重试成功）。
4. 旧行为对照：034 bit `cd7cc68f…` + 20 例链 `--proc-timeout-s 30` → **rc=1，PASS=19/20、`[TIMEOUT] strtol` 31.69 s**、wall=101.7 s，与记录 `chain20-old034/025`（各 19 PASS + strtol TIMEOUT）同口径；该 TIMEOUT 行已带 partial stderr（工具修复现场生效）。
5. 13 例本人独立复跑 → **rc=1（TIMEOUT），PASS=12/13 FAIL=0 DESYNC=0 TIMEOUT=1 wall=1884.0 s**；`test-fread-fwrite` 601.68 s TIMEOUT 并落盘 `console.bin` 45 B + `stderr.txt`；raise 189.87 / memset 163.34 / memcpy-1 145.17 s。
6. 门控：主树 `check-patch-tree` rc=0（486 patches OK）、`check-source-state` rc=0（12 源 content=OK）、`check-index-blobs`、`check-component-changelog`、`check-knowledge-refs`、`check-tests-index`、`check-milestones-fresh`、`check-dirs` 均 rc=0；私有源根（`tools/infra/private_source.sh` 导出的本任务 chipyard 源树）`check-patch-tree` rc=0 `486 patches OK`、`--source-state` rc=0 `chipyard content=OK`；`make check-idl` rc=0 `275/275`、`make check-tiny-hmon` rc=0 `PASS (306 checks, 64 records)`；`board_app_run --selftest` 48/48、模型 17/17、semihost 32/32、inst-exit 9/9（均由 `run.sh` 现场执行）。

**约束逐条核验**：10 文件与完成区逐条对齐（`issues-m19.yaml` 仅追加更新说明，`ISS-m19-006 status: open` 未变）；`git diff master...HEAD` 为空、无新提交、`spec/`/契约/版本号未动；板上未上下电、`--max-reburn 3`；完成区 16 行、自审 10 行；未用 `git checkout/restore/stash` 还原；临时件放 `/tmp/opencode/<任务ID>` 及其 `-review` 复核目录。

**根因/修复/综合核验**：探针记录旧 bit 21 次 `console=0003…003f`（RACNT 3→63）、第 22 次 20 s TIMEOUT 且 `VERSION=1`、`EXIT_BLOCK=0`、`tohost/fromhost=0`，新 bit 40 次均 `0003…`（每例入口归零）；`strtol.board.elf` 3 个非返回 `call` ⇒ 19×3=57 与第 20 例挂死吻合。修复仅 +7 行（1 条指令），rearm 分支内、表校验前，`rd0=0` ⇒ `ra0[53:48] RACNT=0`、`[47:0] MRPTR=0`（spec/SimRISC-00 §2.4、§2.2），无 ABI/契约改动。新旧 8192 B 镜像 diff 366 字节**全在 `0x17–0x1c0`**、hmon 段 0 差异、power 段尾 0x1bd→0x1c1（+4 B）；patch 解出的 hex 与 canonical `42a98624…` 逐字节相同、内嵌 TLROM `diff_in_window=0`。综合：`EXIT=0`、`FLOW_OK freq=50`、1902 s、WNS 2.075 / TNS 0.000、LUT 71702 / FF 38502 / BRAM 68 / DSP 38；gen-collateral 全量比对 035 私有树 vs 034 私有树**仅 `TLROM.sv` 变**（`DigitalTop`、`UARTToSerial` 等全 SAME）。

**采信（未独立重跑，仅记录核验 + 数字逐项比对）**：探针链 40/40 与 21 次 RACNT 进程（仓库内无入库驱动脚本）；`build-bootrom`、`make verilog`、Vivado 综合与 bitstream md5。

**finding（不阻断，交 architect）**：① `run.sh` 的「shared build-bootrom PASS」只 grep 记录日志、不校验当前共享 `bootrom_tiny.bin`——该产物 19:09 被并发会话按主树源重建为旧 `cf101a80…`（合并后 `replay_source` 重建即回新值），建议收尾直接 md5 该产物；② 任务树内 `make check-source-state` 为红（qemu：分支落后 master 的 `m20-qemu-011` 补丁；chipyard：共享源树尚未 replay 本补丁），属基线漂移与已披露的延后项，非交付物缺陷，任务书口径（私有源根 + 主树）均绿；③ 完成区「025 首次烧录 rc=1」在最终 `chain20-old025.json` 的 `attempts=1` 中未体现（原始 `program-…backup.log` 有 `open_hw_target failed` 实据，本人复跑也命中 rc=1 重试）。

**判决：Accepted** —— 验收命令在我本人重跑下全部通过，注入→FAIL→还原→回绿闭环成立，板上 40 例链、13 例回归、旧行为对照均独立复现；3 条 finding 供 architect 收尾处置。
