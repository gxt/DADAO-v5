# m24-chipyard-015: 修复 Wuming FPGA 50MHz 时序回归并重建当前 RTL bit

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-infra-036` FPGA 验证发现（Wuming 当前 RTL 50MHz 时序失败）；`m24-chipyard-010/011/012/013`（第三轮 RTL 改动）
**可并行分片**：否（共享 chipyard 补丁/RTL/FPGA 流程）
**预估**：4–6 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：已验证
**执行环境**：本地 + 既有构建节点（Vivado/上板走既有 board 流程）

## 背景

`m24-infra-036` 在当前 RTL（`9b78673bd` 附近）上做 FPGA 验证（用户 2026-12-20 要求 wuming/wuqing × inst/fuzz/Linux shell，≤4h）：
- **Wuqing 当前 RTL**：Tiny bit `2c7092ac…` WNS +0.593 / Vast bit `cf9d0d9f…` WNS +0.042，0 failing；上板 `tdd/inst` 16/16、`tdd/fuzz` 10/10×repeat2、Linux shell 4/4（guest_exit=7）均 PASS（attempts=1）。
- **Wuming 当前 RTL**：Tiny 首轮综合/实现 WNS **−5.634**、Vast 中间 WNS **−4.031**，50MHz 时序失败；Explore/RuntimeOptimized 在 4h 时限内未产出 bit（日志/阶段快照保留）；为限时完成上板，Wuming 三测试临时使用**旧 RTL bit**（Tiny `4d7755ef…`、Vast `d05fb2a5…`）并明确标注非当前 RTL（inst 16/16、fuzz 10/10×repeat2、Linux shell 4/4 PASS）。这不能作为当前 RTL 的 FPGA 验收证据。
- 需修复 Wuming 当前 RTL 的 50MHz 时序回归（第三轮 RTL 实质改动后出现，特别核查 `m24-chipyard-011` WumingFP 下溢判定/`m24-chipyard-012`/`013` 等对关键路径影响），重建当前 RTL Wuming Tiny/Vast bit，并用当前 RTL bit 重跑 Wuming 上板验证。

## 目标 / 范围

1. 分析 `m24-infra-036` 留下的 Vivado 时序/阶段日志与当前 Wuming RTL 改动（重点 WumingFP 下溢判定、GewuWalker/WumingCore 等第三轮实质改动；与既有 `m24-chipyard-003` what-if 时序基线对比），定位关键路径根因；修复 RTL 补丁（保持语义/功能/既有 RTL 单元/全片向量通过；不弱化断言/不改 spec/contracts/版本），使 Wuming Tiny 与 Vast FPGA 配置在 50MHz 达到 WNS ≥ 0 / TNS 0 / 0 failing（含全设计组按既有板级标准；记录资源/时序/DRC）。
2. 在构建节点按既有 `hdl/board-genesys2` 流程并行/串行重新生成当前 RTL Wuming Tiny/Vast bit（真实日志/EXIT/bit md5/payload md5，绑定当前 RTL commit），若 bit 替代已 pin 的 Wuming Vast Linux bit 须同步必要的 board profile/pin 与文档（`tdd/unit/host/board_linux_run.py`/相关 README/任务书；不改无关代码）。
3. 用**当前 RTL 新 bit** 重跑 Wuming 上板测试：`tdd/inst`、`tdd/fuzz --engine board`（同口径/固定 seed）、Linux 启动到 guest `/bin/sh` 执行简单脚本（复用既有 board runner；用户 2026-12-20 4h 时限内要求测试 wuming/wuqing × inst/fuzz + Linux shell；本任务补做 Wuming 当前 RTL 结果；记录真实命令/rc/通过数/attempts/bit md5/耗时；烧录/JTAG 可远程自动，板锁串行，不做上下电/物理拔插/物理复位）；确认 Wuqing 当前 RTL 结果不回归（可引用 036 的当前 RTL 通过证据/必要抽查）。
4. 独立反例/输入绑定：验证旧 bit 与当前 RTL 新 bit 的 md5/payload 绑定（注入旧 bit 预期应 FAIL/拒绝），RTL 修复注入/回归测试可达 FAIL→`cp`+md5 还原重建回绿；补丁经 `make_patch` 重导出、`series` 不变、私有源 `check_patch_tree`/`--source-state` OK；门控 L1/组件门控与 `check_knowledge_refs`/`check_manifests_guard` 等；证据 `run.sh` 落运行期证据目录（默认+注入、主树拒绝 rc=2、变更集口径；长 FPGA 构建/上板按 §4 长跑证据规则留日志/PID/EXIT/输入绑定，reviewer 可抽样不重跑全量）；完成区≤30行、无运行期/宿主路径；第1轮自审写任务书；`**状态**`改`待验收`；不 commit/push；不改 spec/contracts/版本/qemu/gem5/内核。

## 验收标准

1. Wuming 当前 RTL 50MHz Tiny/Vast 实现通过（WNS/TNS/failing/DRC/资源有据）；当前 RTL Wuming Tiny/Vast bit 生成且 md5/payload 绑定当前 RTL；taskbook/报告如实记录。
2. 用当前 RTL 新 bit 完成 Wuming 上板 `tdd/inst`、`tdd/fuzz`（固定 seed/repeat）、Linux->shell 简单脚本，全部 PASS（真实日志/attempts/耗时）；旧 bit 仅作为历史对照不得冒充当前 RTL。
3. RTL 修复语义/既有回归不退化、补丁工具导出/私有源门控/证据/门控合规；无越界/版本/spec/contracts 改动；完成区/自审格式合规。

## 约束

- 允许改：本任务书、`hdl/chipyard/patches/generators/**` 相关 RTL 补丁（含 `hdl/chipyard/changelog.md`）、必要 `tdd/unit/host/board_linux_run.py` profile pin/相关文档（若替换 Wuming bit）、运行期构建/上板产物日志/证据。
- 不写共享源/共享安装根；不物理上下电/拔插/物理复位；烧录/JTAG 重配置仅按既有 board 流程；不 commit/push；不改 spec/contracts/版本/qemu/gem5/内核；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock` 包 make。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 rc=0（含 `check_evidence.py` 与 9 项门控，证据 100+ 项全过）；`--inject` rc=0（`inj-ras` 重构 `oldest` 刷新撤除后 `call_iiii_ra` 检查点 18 红→`cp`+md5 还原重建 1/1 PASS；负 WNS 副本/失败 fuzz 副本/旧 RTL bit 均被拒）。私有源 `check_patch_tree` 555 patches OK、`--source-state chipyard` OK（`e81ddb09a943` clean content=OK）、`make_patch` 幂等 `0 written, 67 unchanged`、`series` 仍 67 条。Tiny `tdd/inst` 275/275（主控 chipyard 仿），Vast `arch-hart-001` PASS（既有 DIV-17 白名单）；主工作树直跑 `run.sh` rc=2。
**修改文件**：`hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`、`WumingRegFile.scala.patch`、`hdl/chipyard/changelog.md`、`tdd/unit/host/board_linux_run.py`、本任务书。
**验收结果**：① 根因：`ra0` 软件写同拍用写回数据 `swWriteData[53:48]` 生成 RAS `rdOvIdx`，把 `EXEC` 写回锥（含 `mul.*` 组合乘锥）经 `raRData`/`readC` 连到 `memData`；预修 Tiny 综合后 WNS **−2.906**/678 failing（036 routed −5.634）。改为 `swRefreshPending` 寄存 + 下一空闲 RA 读口周期用寄存 `racnt` 刷新 oldest shadow（`readPortFree` 排除操作数读/RAS 操作），综合后 WNS **+2.422**/0 failing。② 当前 RTL 50 MHz 实现：Tiny 全设计 WNS **+0.373**/TNS 0/0 failing、WHS +0.046/0，LUT 67091/FF 35443/BRAM 68/DSP 58，DRC 0 error/0 critical，bit 7,311,911 B md5 `6af1259a4e76f2a239a5ca331e8c23d7`、payload `1b7b55d8e8c9`（2060 s）；Vast 全设计 WNS **+0.054**/TNS 0/0 failing（50 MHz 组 +0.401、200 MHz 组 +0.117，均 0 failing）、WHS +0.056/0，LUT 132185/FF 108652/BRAM 205/DSP 58，DRC 0 error/0 critical，bit 8,951,988 B md5 `b7f3d3ea2b86d5282a0fd3f82d613a7a`、payload `e965304216b8`（7897 s）；两 bit 输入均绑定当前 RTL 生成物（`gen-binding` 重算一致）。③ 当前 RTL 新 bit 上板 Wuming：`tdd/inst` 16/16（attempts=1，81.4 s）、`tdd/fuzz --engine board --seed 24036 --count 10 --repeat 2` 10/10 failures=0（57.4 s，`board.bit_sha256` 绑定）、Linux shell 4/4 guest-exit=7 attempts=1（1168 s）；三测试 bit 本地=板端 md5，payload md5 清单/PROGRAM OK/board lock inode 齐备；Wuqing 当前 RTL 引用 036 证据（bit `2c7092ac`/`cf9d0d9f`，inst 16/16、fuzz 10/10×2、Linux 4/4 guest-exit 7）且本任务 RTL 仅改 `dadao-wuming`。④ 旧 Vast bit `d05fb2a5` 被新 pin 拒绝；`board_linux_run.py` pin 更新为新 md5，selftest 22/22、`--preflight` PASS。
**新发现/坑**：① 组合 `mul.*`（`m24-chipyard-003`）本身在 50 MHz 可收敛（what‑if +1.917），回归主因是 RAS `ra0` 软件写把写回锥接入 `ra` 读口地址的隐蔽组合链；② `rdOvIdx` 同拍依赖写回数据会让任意写 `ra0` 指令的写回锥串入 `memData`，刷新必须与写回解耦；③ Vast `WumingVastFPGAConfig` 需 `--ddr` 工程流，Vivado 项目流 `stop_stage=1` 可先扫综合时序定位路径；④ inject 重建源码须 `touch` 触发 classpath 重编，还原后 sim md5 可复现（`b84c2b4f…`）。
**遗留问题**：`make -k check` rc=2 三类红：`check-patch-tree` 共享源树 4 problem（本任务 2 个 wuming 补丁未重放进共享源树，按约束不写共享源，合并后 replay 消除）；`check-milestones-fresh` A1/R1 2 项（台账 `m24-chipyard-015` 仍在「待开始」而任务书已 `待验收`/worktree 已建，派单时主会话未移入「进行中」，主会话收尾同步台账）；`check-temp-dirs` 5 项（他任务陈旧临时目录，非本任务）。无功能遗留。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`WumingCore.scala.patch`/`WumingRegFile.scala.patch`（`readPortFree`、`swRefreshPending`、延迟刷新）、`board_linux_run.py` pin、`changelog.md`、证据 `run.sh`/`check_evidence.py`/`fpga_board.sh` 与运行结果；逐行审查逻辑/边界/注释/防造假/范围。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 迟刷新须确保同拍不占 RA 读口：`readPortFree` 只排除操作数读还不够，须同时排除同拍 RAS 操作 | ✅已修（实现内建并复核边界） | `ras.io.readPortFree := !any(rEn&&rBank==RA) && rasOp===NONE`；逐状态核 `sFreq`/`sExec`/`sDual`/`sSlow`/`sMwait`/`sCopy`/`sCls`/`sCs` 与 `rdOvEn` 互斥 | 全册 `tdd/inst` 275/275；`call_iiii_ra` 检查点 18 与 `ret_riii_ra` 均 PASS；注入撤刷新即检查点 18 红 |
| F2 初步定位曾疑 `WumingFP` 下溢/`mul` 组合锥；实际关键路径为 `w0Data`→`ra0DataNow`→`swWriteData`→`rdOvIdx`→`raRIdx`→`raRData`→`readC`→`memData` | ✅已定根因并修 | 仅改 RAS 刷新时序，不动 `mul` 单拍/FP/周期口径 | 预修 worst `d_imm→memData_reg[40]` 25.43 ns（WNS −2.906）；修后 worst `d_imm→rf/ra_33_reg[41]` 19.54 ns（+0.373 routed） |
| F3 证据脚本初版把预修 synth 报告覆盖进 `scan-tiny`，且 `parse_timing` 只认 12 列（综合后报告 8 列）→ 前后时序检查假失败/漏判 | ✅已修 | 恢复 `scan-tiny` 为修后 +2.422、`inj-prefix` 为预修 −2.906；`parse_timing` 改为按表头取前 4 列兼容 8/12 列 | `check_evidence.py` pre/post 时序检查转 PASS |
| F4 `check_evidence.py` 初版 `tag in b`（在子字典内查 tag）与 `source_state` 子串不匹配导致误报 | ✅已修 | 改 `bool(b)`；source-state 断言改为完整行匹配 | `check_evidence.py` 非遗留项全 PASS |
| F5 `board_linux_run.py` wuming pin 必须随新 Vast bit 更新，否则 Linux 证据与新 bit 脱钩；旧 bit 必须拒绝 | ✅已修 | pin 改为 `b7f3d3ea…`；证据目录 `bit/` 放当前 RTL Vast bit 以匹配 discovery | selftest 22/22；`--preflight` PASS；注入旧 bit 拒绝；Linux 4/4 guest-exit 7 bit 本地=板端 |
| F6 注释/范围：补丁无任务号/日期/ADR/§ 数字，说明只述接口/不变量与关键因果；只改允许的 5 文件，无 spec/contracts/版本/series 变更 | ✅已核对 | 复核两补丁与 changelog；`git diff` 范围 | `check_task_number_refs --check`、`check_knowledge_refs`、`check_dirs`、`check_manifests_guard`、`check_milestone_residue --check`、`check_component_changelog`、`check_index_blobs` 均 rc=0 |

**判决**：全部 finding 已修/核对并复验；无未修阻断 finding；状态置 `待验收`。

### 第 1 轮 architect 提交 + 文件集审核

**档位**：WIP（状态 `待验收`，reviewer 尚未验收，首个提交加 `WIP:` 前缀）。
**提交号**：`07529359f7f70d69a9d5d572166696b4a52dc114`（engineer 文件，4 文件，`git rev-parse HEAD` 原样）。

**文件集对账结论**（显式 staging，`git diff --cached --name-only` 与完成区「修改文件」逐项对账）：
- 提交集 = 完成区声明的 5 文件减去本任务书（本任务书在审核记录提交）：`WumingCore.scala.patch`、`WumingRegFile.scala.patch`、`hdl/chipyard/changelog.md`、`tdd/unit/host/board_linux_run.py`，无漏提/多提/越界。
- 范围合规：`git diff --name-only HEAD` 无 spec/contracts/版本/qemu/gem5/kernel/userland/toolchain/sim 改动；`series`（67 条）未变；`check_manifests_guard`/`check_component_changelog`/`check_task_number_refs --check`/`check_knowledge_refs`/`check_index_blobs` 均 rc=0（本轮独立复跑）。
- RTL 修复语义/最小性：`WumingRegFile` 新增 `readPortFree` 输入 + `swRefreshPending` 寄存，将 `oldest` 影子刷新延后到 RA 读口空闲且无 RAS 的下一拍、改用寄存 `racnt` 读 `ra[64-RACNT]`，删去同拍 `swWriteData[53:48]` 组合链；`WumingCore` 生成 `readPortFree := !any(rEn&&rBank==RA) && rasOp===NONE`，与既有 `rdOvEn`/`rdOvIdx`（PUSH 满环/SPILL/POP）互斥；未改 mul 单拍/FP/周期口径。深语义（`ra0` 软件写后紧邻 RAS 操作改变 `racnt` 致刷新读新 `ra[64-racnt]` 的时序正确性）留 reviewer 复核。
- `board_linux_run.py` wuming pin `d05fb2a5…`→`b7f3d3ea2b86d5282a0fd3f82d613a7a`，与完成区/changelog Vast bit md5 一致；wuqing pin 未动；其余 `d05fb2a5`/`4d7755ef` 引用均为历史 changelog/归档条目，不属活 pin。
- 补丁/changelog 无任务号/日期/ADR/§ 数字；任务书完成区 5 行（≤30）、无运行期/宿主路径。

**已知后续**（不阻断）：① 分支基于旧基线 `10879aeac`，master 已前进 `5c76a6255`，合并前主会话 rebase；② 本任务 2 个 wuming 补丁未 replay 进共享源树（`check-patch-tree` 共享源 4 problem 基线红），合并后主会话按流程 replay + `check_patch_tree` + rebuild/同步；③ `check_milestones_fresh` A1/R1 台账同步、`check_temp_dirs` 他任务陈旧目录，主会话收尾处置。

### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 执行，命令相对仓库根）：
- 运行期证据目录内 `run.sh --default`：rc=0；9 项门控全 PASS、`check_evidence.py` 106 passed/0 failed、`call_iiii_ra` 1/1 PASS、主工作树直跑 rc=2 带拒绝文案、变更集现场 5 文件。
- `python3 sdd/flow/check_patch_tree.py`（`DADAO_SOURCE_ROOT`=私有源根）：rc=0，`14 patch set(s), 555 patches OK`；`--source-state chipyard`：rc=0，`HEAD=e81ddb09a943 count=1 clean=True content=OK`（testchipip/rocket-chip 同 OK）；`make_patch` 幂等 `0 written, 67 unchanged`。
- `python3 tdd/unit/host/board_linux_run.py --selftest`：rc=0，`22/22 checks passed`；`--core wuming --preflight`：rc=0，`preflight: PASS`。
- 独立反例注入（非 engineer 点位）：把 `board_linux_run.py` wuming pin 改为旧 bit md5 `d05fb2a5…` → `check_evidence.py` rc=1、`105 passed, 1 failed`（`AssertionError: pin d05fb2a5… != new bit md5`）；`cp`+md5 还原（md5 `bcb780f5e92a9074ae33b93d7a5ad29d` 前后相等）→ `check_evidence.py` rc=0、`106 passed, 0 failed`。
- 工作区快照：验收前后 `git status --porcelain -uall` 均为空；仅本 reviewer 追加任务书后呈本任务书 M（属审阅记录写入），无其它残留。

**输入绑定/抽样**：Tiny bit `6af1259a4e76f2a239a5ca331e8c23d7`/7,311,911B/payload `1b7b55d8e8c9`、Vast bit `b7f3d3ea2b86d5282a0fd3f82d613a7a`/8,951,988B/payload `e965304216b8`；两 bit `gen-binding` 现场重算（365/355 files，md5 `3b25a604…`/`30a9d0aa…`）一致，私有源 clean+content=OK。时序：Tiny WNS +0.373/TNS 0/0 failing/WHS +0.046；Vast WNS +0.054/TNS 0/0 failing/WHS +0.056（`mmcm_clkout0` +0.401、`clk_pll_i` +0.117），DRC 0 error/0 critical，资源与完成区一致。上板：inst 16/16 attempts=1/81.4s、fuzz seed 24036 10/10×2 failures=0/57.4s、Linux 4/4 guest_exit=7 attempts=1/1168s；bit 本地=板端 md5、PROGRAM OK、board lock inode 齐；旧 bit 被 pin 拒绝。抽样：`call_iiii_ra` 检查点 18 PASS（`rd2ra ra0` 刷新→spill oldest）、Tiny 全册 275/275、Vast `arch-hart-001` PASS（DIV-17 白名单）。

**语义结论**：`swRefreshPending` 寄存 + `readPortFree` 延迟刷新成立——`ra0` 写后必经 `sFreq`（`rEn=0`/`rasOp=NONE`）下一拍即刷新，早于下条指令 `sExec` 用 `oldest`；刷新用寄存 `racnt`/`rasBase`，PUSH/POP 保持 oldest 物理槽、SPILL/REFILL 自行写 oldest；`swWriteEn`/`swArrWriteEn` 互斥（`w1Bank` 恒 RD、`storeRd` 排除 idx0）；未改 `mul.*`/FP/周期口径。

**约束核验**：变更集=未提交∪`5c76a6255..HEAD` 精确 5 文件；series 67 条不变；无 spec/contracts/版本/qemu/gem5/内核改动；未写共享源/安装根；工程师未 commit/push；任务书完成区≤30 行、无运行期路径。

**findings（文档级，不阻断）**：① architect 记录引用的 `07529359f…` 为 rebase 前提交（当前 `59fc49487`/`f3da7ae0b`），请收尾时更新；② 根 README M22 历史段仍列旧 Wuming bit `d05fb2a5…`（历史摘要、非活 pin，活 pin 已在 `board_linux_run.py`）；③ 证据目录 `fuzz-selftest.log` 为 `--selftest` 用法报错的游离日志（非本任务声称的 selftest）；④ 旧 `phase-default/evidence.out` 的补丁变更集行曾显示 `base..HEAD=''`，已由本次重跑的两补丁行覆盖。

**判决**：**Accepted**（快检查全量重跑 + 长跑证据输入绑定/抽样/独立注入全过；无阻断问题）。

### 第 1 轮 cross-review 交叉复核（/complete 步骤 2.5 提交前审核）

**复核判决**：**Accepted 确认**（reviewer 第 1 轮验收无遗漏、无越界；提交前审核通过，reviewer 判决 Accepted ⇒ 正常提交审阅记录，无 `WIP:` 前缀）。

**关键核验**（未重跑 bit 构建/板测/长跑）：
- 变更集 `master...HEAD` 精确 5 文件，与完成区「修改文件」逐项一致：`WumingCore.scala.patch`、`WumingRegFile.scala.patch`、`hdl/chipyard/changelog.md`、`tdd/unit/host/board_linux_run.py`、本任务书；无漏提/多提/越界。
- 内容最小性复核：`WumingCore.scala.patch` 仅 +2 行（`readPortFree := !any(rEn&&rBank==RA) && rasOp===NONE`）；`WumingRegFile.scala.patch` 新增 `readPortFree` 输入 + `swRefreshPending` 寄存 + 延迟刷新（删同拍 `swWriteData[53:48]` 组合链）；`board_linux_run.py` wuming pin `d05fb2a5…`→`b7f3d3ea…`；changelog 新增 M24 条目。
- 门控快核：`check_manifests_guard` rc=0 PASS、`check_task_number_refs --check` rc=0 PASS、`check_knowledge_refs` rc=0 PASS；补丁/changelog/`board_linux_run.py` 无任务号/日期/ADR/§ 数字。
- master 前进：当前 `master=99f036f41`（相对本分支 rebase 基 `5c76a6255` 新增 `dcb0320e4`/`99f036f41` 两提交，仅触及 `milestones-m24.md` 与 `m24-spec-017`/`m24-llvm-010` 两任务书）；与本任务 5 文件**无交集**，合并前主会话 rebase 无冲突预期。

**finding 处置**（对应 reviewer ①②③④，均不阻断）：
- ① 换基注记：architect 记录提交号 `07529359f…`（engineer 文件）与 `93e3191f1`（审核记录）为 rebase 前提交，已换基为 `f3da7ae0b` / `59fc49487`（`git reflog` 实证）；不改历史原文、此处加注（若后续直接改引用须注明换基）。
- ② 根 README M22 历史段旧 Wuming bit `d05fb2a5…`：历史摘要、非活 pin（活 pin 已在 `board_linux_run.py`），本任务不越界改根 README；如需修订由主会话另行评估。
- ③ `fuzz-selftest.log`：运行期证据目录内错误用法日志，非入库文件，不入库不处置。
- ④ 旧 `phase-default/evidence.out` 变更集行：已被本次重跑覆盖，无需处置。

**已知后续**（合并后主会话）：① rebase 到最新 master 后 `merge --squash`；② 共享源 chipyard `replay_source.sh` + `check_patch_tree` + rebuild/同步（本任务 2 个 wuming 补丁未 replay 进共享源树，`check-patch-tree` 共享源 4 problem 基线红）；③ 台账同步（`check_milestones_fresh` A1/R1）与陈旧临时目录清理（`check_temp_dirs` 他任务 5 项）。
