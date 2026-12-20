# m24-chipyard-014: 第三轮 RTL 实质改动的仿真与综合回归

**模块**：chipyard
**项目里程碑**：M24
**依赖**：第三轮复审报告第 4 节「未覆盖」第 1 项；`m24-chipyard-010/011/012/013`、`m24-spec-009`（相关 RTL 改动已合入）
**可并行分片**：否（共享 chipyard 私有源/生成物验证）
**预估**：2–4 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：已验证
**执行环境**：本地（私有源/隔离构建；不写共享源/共享安装根）

## 背景

第三轮复审只读代码检查了 RTL 补丁，未做仿真、综合或上板；45+ 个 Scala 补丁中仅 `GewuCache`、`GewuWalker`、`WumingCore`、`WumingFP` 四个文件有实质变化（其余仅注释）。需要对实质改动做 RTL 仿真与综合回归验证，补齐未覆盖面；**不含上板/物理硬件操作**（需用户在场另行安排）。

## 目标 / 范围

1. 核对第三轮范围（`cba4f4808..f3f48c076` 及之后相关）内 RTL 实质改动清单：确认除 `GewuCache`（数据阵列单写口）、`GewuWalker`（PTWACCERR）、`WumingCore`（PTW detail/断言）、`WumingFP`（FP 下溢）外无其他实质变化；对注释-only 做机械去注释代码流比对（若发现实质遗漏记录并纳入验证或立问题）。
2. 隔离/私有源构建与仿真：
   - `WumingVastConfig` / `WumingTinyConfig` `make verilog`/必要 Verilator 构建 rc=0、`%Error=0`；
   - 运行针对 `GewuCache`/`GewuWalker`/`WumingCore`/`WumingFP` 的代表性 RTL 仿真/单元回归（如 `ptw-acc`/`arch-ptw`、GewuPtw 单元台、FP/缓存相关既有单元/向量，按任务现有 chipyard 验证口径；不能只读代码）；
   - 若工具环境可用，做 Vast/Tiny 综合（沿用 `m24-chipyard-010` 的 Vivado 口径或现有综合脚本，确认 BRAM/资源/时序/无多驱动等；记录真实 rc/报告；不可用或环境限制须如实记录）。
3. 独立验证：对上述实质路径做至少 1 路反例注入（改坏/回退关键逻辑或断言→仿真/综合门控 FAIL→`cp`+md5 还原重建回绿；禁 git checkout/restore/stash）；把结果与第三轮复审声明逐项对齐。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；日志按规范（`<任务号>-<用途>.log` 或 `check-*.log`）；运行期长任务落 PID/EXIT 并按 §4 证据规则留痕；不写共享源/共享安装根；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不 commit/push；不改 RTL 语义/补丁（本任务只验证；如发现缺陷另立任务/披露）。

## 验收标准

1. 实质改动清单核实完成（4 文件，无遗漏/披露遗漏）；Tiny/Vast RTL 生成与必要仿真 rc=0；代表路径仿真/单元回归 PASS；综合按环境实际记录（可用则 rc/资源/时序通过，不可用则给出具体环境原因与未覆盖披露）。
2. 独立注入可达 FAIL→还原回绿；证据脚本合规；未修改 RTL/补丁/spec/contracts/版本；无共享根污染；完成区/自审合规。

## 约束

- 允许改：本任务书、运行期证据/日志/临时构建产物（私有源/隔离目录）；如需补测试脚本/配置须在任务书完成区披露并仅限验证用途；不写共享源/共享安装根；不物理上板/硬件操作；不 commit/push；临时目录按 `AGENTS.md §8`；勿用 `git add -A`/`git checkout/restore/stash`；勿用裸 `flock` 包 make。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 rc=0（`SUMMARY phase=default pass=47 fail=0`）：实质改动机械去注释审计 `total=55 code_changed=4 comment_only=51`（仅 `GewuCache`/`GewuWalker`/`WumingCore`/`WumingFP`；`f3f48c076..HEAD` 无后续 RTL 改动）；GewuCache 单元台 `denied/corrupt/writeback` 全过、GewuPtw 单元台 `ptw_fault PASS`、WumingFP `unit_run.py TOTAL failed=0`（`fo2ft` 35 例/`mul ft` 10 例 0 差）；私有 `WumingVastConfig`/`WumingTinyConfig` `VERILOG_RC=0`/`MAKE_RC=0`/`%Error=0`；全片 `ptw-acc-026/027`、`arch-ptw` 9 例、`arch-cache-001/002`、Tiny FP 册 50/50（108 例）均 PASS；8 项 L1 门控与变更集 PASS。`--inject` 段 rc=0（`SUMMARY phase=inject pass=29 fail=0`）：WumingFP 旧下溢判定红（`TOTAL failed=38`）、GewuCache store 全 beat 红（`FAIL wb hit`）、GewuWalker PTWACCERR `cause_info=VA` 红（`FAIL l1-oob/l2-oob count=4`），`cp`+md5 还原后重建全绿；主工作树直跑 rc=2、非 git rc=2。
**修改文件**：本任务书（仅任务书；未改 RTL/补丁/series/spec/contracts/版本/清单；运行期证据、日志与私有源在允许的运行期目录）。
**验收结果**：本机无 Vivado；按 `m24-chipyard-010` 口径在构建节点用 Vivado 2025.1 `module_synth.tcl` 做模块级综合（`xc7k325tffg900-2`，runtimeoptimized），日志/报告/EXIT 存运行期证据目录：Vast `GewuCacheArray` rc=0、Block RAM 72（RAMB36 72）/LUT 5771/FF 5652；Vast `GewuWalker` rc=0、BRAM 0/LUT 2179/FF 2718；Vast `WumingCore` rc=0、BRAM 144/LUT 116942/FF 95308/DSP 58；Tiny `WumingCore` rc=0、BRAM 0/LUT 62819/FF 31588/DSP 58；四者均 0 error/0 critical warning、无 multi-driven/Unsupported RAM。综合为模块级（未做全片 place/route/timing 与 Vast DDR/MIG 流）。
**新发现/坑**：① 模块级综合证实单写口后 `GewuCacheArray` BRAM 72 与 010 基线一致，Vast `WumingCore` 含双缓存阵列 BRAM 144（2×72）；② 节点综合同 top 并发/复用同名目录会互相删除并致 Vivado 崩溃（EXIT 139/134），须按配置分目录与日志；③ 私有树 sbt 1.8.2 boot 首次解析过慢，复制共享树 `.sbt`/`.ivy2` 后一次成功；④ `make -k check` rc=2 仅两处无关红：`check-patch-tree` gem5 `process.hh`/`se_workload.cc` 4 problem，`check-milestones-fresh` 2 项他任务 worktree 未入台账；本任务相关门控全 rc=0。
**遗留问题**：模块级综合未覆盖全片 place/route 时序（WNS）、DRC 与 Vast DDR3/MIG 流（本机无 Vivado，环境限制已披露）；`make -k check` 两项基线/他任务红非本任务改动；四路径未发现功能缺陷，无功能遗留。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：任务书要求的范围核实、证据脚本默认/注入逻辑、综合脚本、运行结果与第三轮复审声明逐项对齐；无源码改动（只验证），逐项检查证据真实性与约束。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `synth.sh` 初版 log/输出/节点目录未含配置前缀，Vast/Tiny 同 top `WumingCore` 并发时互相覆盖/删除，Vivado segfault/abort（EXIT 139/134） | ✅已修 | 路径改为 `<config>-<top>`；两配置独立目录重跑 | Vast/Tiny `WumingCore` 均 rc=0、报告/日志分目录完整、0 error |
| F2 `synth.sh` 初版在重定向组内 `exit $RC`，提前退出不写 `EXIT`/判定行 | ✅已修 | 组内只赋 `RC`，组后写 `EXIT` 并输出 `SYNTH_PASS/FAIL` | 两配置日志 `EXIT=0`/`SYNTH_PASS` 且报告存在 |
| F3 私有树 sbt boot 首次解析过慢（前一次进程终止并保留日志） | ✅已修（绕行） | 从共享树复制 `.sbt`/`.ivy2` 后重启（重试 1 次） | 私有 Vast/Tiny `VERILOG_RC=0`/`MAKE_RC=0`、`%Error=0` |
| F4 注入仅覆盖 3 个单元路径（Cache/FP/Walker），WumingCore 的 PTW 映射未做全片反例注入 | ⏸延后（非阻断） | 默认段已以全片 `ptw-acc-026/027` + 9 例 `arch-ptw` 覆盖 WumingCore；注入 ≥1 路要求已由 3 路单元台满足 | 默认 `ptw-acc`/`arch-ptw` 全 PASS；注入 3 路红→cp+md5 还原绿 |
| F5 完成区/审阅记录禁止运行期/宿主路径残留 | ✅已核对 | 仅用「运行期证据目录/运行期日志目录」措辞；未列具体路径 | 写后复跑 `check-knowledge-refs`/`check_task_number_refs --check` rc=0 |
| F6 `make -k check` rc=2 需逐项归因，不得误记为本任务红 | ✅已核对 | 记录两处无关红（gem5 补丁、他任务台账行）与 8 项本任务门控 rc=0 | 运行期日志逐行核对 |

**判决**：F1/F2/F3/F5/F6 已修/核对，F4 非阻断延后；无未修阻断 finding；状态置 `待验收`。

### architect 提交 + 文件集审核（第 1 轮）

**档位**：WIP（reviewer 尚未验收，状态 `待验收`）。

**文件集对账**：显式 staging 仅任务书 1 项（`git diff --cached --name-only` = 本任务书）；无 RTL/补丁/series/spec/contracts/版本/清单改动；运行期证据/日志/私有源未入库；`.tao/tasks/M24/` 无 `.manifests.toml`（非受管目录）。

**关键核验**（抽查证据，不重跑长构建/综合）：substantive-audit `total=55 code_changed=4 comment_only=51 range=cba4f4808..f3f48c076`（4 文件一致，`f3f48c076..HEAD` 无后续 RTL）；default `pass=47 fail=0`、inject `pass=29 fail=0`；GewuCache `denied/corrupt/writeback` RESULT、GewuPtw `ptw_fault PASS`、WumingFP `TOTAL failed=0`；inject 红（FP 38 / cache `FAIL wb hit` / ptw `count=4`）→ cp+md5 还原绿；主树拒绝 rc=2、非 git rc=2；rebuild vast/tiny `VERILOG_RC=0`/`MAKE_RC=0`；综合 4 模块资源数与任务书一致（GewuCacheArray LUT5771/FF5652/BRAM72、GewuWalker LUT2179/FF2718/BRAM0、Vast WumingCore LUT116942/FF95308/BRAM144/DSP58、Tiny WumingCore LUT62819/FF31588/BRAM0/DSP58），均 0 error/0 critical warning；`make -k check` rc=2 归因 gem5 4 problem + milestones 2 项他任务 worktree，均非本任务。

**任务书合规**：无运行期/宿主路径；完成区 7 行 ≤30、审阅记录 ≤40；run.sh 内 `gate-check-knowledge-refs`/`gate-check-task-number-refs` PASS。

**首个提交**：`4db817550825b4f0ca656fa2ed9e0100441f400b`。

### 第 1 轮 reviewer 验收

**复核口径**：快检查全量重跑（默认段、注入段各一次，均单进程无并发）+ 独立反例注入（reviewer 自选、改生成物后重跑同一检查）+ 综合按长跑口径只做输入绑定与报告独立解析（不重跑）。

**输入绑定（reviewer 实跑，仓库根相对路径）**：
- `git rev-parse HEAD`=`987d4e2217570a3da853d4406ad39609325b0fe9`；`git cat-file -t` 对 `85433ee0b`/`987d4e221`/`b6d60b649` 均 `commit`；`git diff --name-only b6d60b649..HEAD` 仅本任务书；`f3f48c076..HEAD -- hdl/chipyard/patches` 为空。
- 默认段 `check_patch_tree.py --source-state chipyard` 3 行 `OK`（chipyard `cc83bd9da48f`、testchipip `7a4cc0806202`、rocket-chip `a14f00cbabf1`，count=1 clean=True content=OK）；`make_patch.py` 幂等 `0 written, 67 unchanged`；私有源树 `git status --porcelain` 前后均空。
- 仿真器/BootROM：`bootrom_guard.verify` 两配置 `ok=True`（Vast 窗口 2792 B、Tiny 8192 B，窗内 diff=0，嵌入 md5 与 canonical 相等）；仿真器二进制 md5 与本轮重建产物现场一致。
- 实质改动独立审计（reviewer 自实现去注释比对）：`TOTAL_PATCHES 55 / CODE_CHANGED 4 / MATCHES_DECLARED_4 True`，仅 GewuCache/GewuWalker/WumingCore/WumingFP；私有树四文件语义抽查命中：单写口 1 处、`GewuPtwDetail.PTWACCERR` 4 处、`assert(r.detail =/= 0.U`、`common_underflow = common_inexact && midR.tinyAfterRounding`。

**重跑（仓库根执行运行期证据目录内的 `run.sh`）**：
- 默认段（单进程）：`SUMMARY phase=default pass=47 fail=0`、`rc=0`（首次尝试因 reviewer 并发启动注入段干扰、第二次因他会话 `build-qemu` writer 守卫 `writer-guard: REFUSED … component=qemu, target=build-qemu, pid=181598` 报 `reg-fp-inst actual_rc=75`；两次均保留原始日志，第三次单进程复跑全绿）。
- 关键断言：`SUBSTANTIVE total=55 code_changed=4 comment_only=51`；`unit-fp` `TOTAL failed=0`（`fo2ft` 35 例/`mul ft` 10 例，table-diff=0）；`unit-cache` `RESULT denied/corrupt error_fill=1 victim_mismatches=0`、`RESULT writeback put_beats=8 dirty_merge=1`；`unit-ptw` `RESULT ptw_fault PASS l1_oob=1 l2_oob=1 l1_err=1 l2_err=1 miss=1 valid=1`；`struct/unit`、`struct/vast` `RESULT single_write_port=PASS`；`ptw-acc-026/027`、`arch-cache-001/002`、`arch-ptw` 9 例（001/002/004/006/007/009/010/011/013）全 PASS；`rebuild/vast`、`rebuild/tiny` `VERILOG_RC=0`/`MAKE_RC=0`；Tiny FP 册 `run_asm_suite: 50/50 镜像通过（50 个 id；链例 + 故障链 108 例）`；8 项门控 PASS。
- 注入段（单进程）：`SUMMARY phase=inject pass=29 fail=0`、`rc=0`；红：FP 旧下溢 `TOTAL failed=38`、cache 全 beat `FAIL wb hit beat=0 err=0 data=0011223355667788 expected=a5a5000000000000`、walker `cause_info=VA` `RESULT ptw_fault FAIL count=4`；`cp`+md5 还原（`inject-*-restored md5` 全 PASS、私有树 clean）后 `unit-fp/green`、`unit-cache/green`、`unit-ptw/green` 全绿、`struct/cache-green` `RESULT single_write_port=PASS`。
- 主工作树直跑 `run.sh` 实测 `refusing to run in the main worktree`、`rc=2`；非 git 目录 `rc=2`（默认段 `self-main-refuse`/`self-non-git`）。

**独立反例注入（reviewer 自选，临时树内进行，未触碰交付物）**：取 Vast 生成物 `gewu_dcache_data_array_0.sv` 加第二写口（先备份并记 md5）→ 重跑同一结构检查脚本：`FAIL data bank … has write ports [0, 1] (want [0])`、`INJECT_RC=1` → `cp` 还原且 md5 相等 → `RESULT single_write_port=PASS`、`RESTORE_RC=0`。

**综合（节点长跑：输入绑定 + 报告独立解析，未重跑）**：四模块 `vivado.log` 均 `synth_design completed successfully`、`{333,232}/{214,77}/{14,5}/{510,335} Infos, Warnings, 0 Critical Warnings and 0 Errors`、`VIVADO_RC=0`；独立解析 `util.rpt`：GewuCacheArray LUT5771/FF5652/BRAM72、GewuWalker LUT2179/FF2718/BRAM0、Vast WumingCore LUT116942/FF95308/BRAM144/DSP58、Tiny WumingCore LUT62819/FF31588/BRAM0/DSP58，与完成区逐项一致；0 `Unsupported RAM template`、0 multi-driven；`xc7k325tffg900-2` + `runtimeoptimized` 与 `m24-chipyard-010` 同口径。

**约束逐条**：① 变更集 = 未提交 ∪ `b6d60b649..HEAD` = 仅本任务书（`git status --porcelain -uall` 空、diff 仅任务书）；② 未改 RTL/补丁/series/spec/contracts/版本/清单（补丁集无改动；测试 harness 文件均来自 010/011/012 既有提交）；③ 共享源/共享安装根未污染（私有树 clean、`make-patch` 0 written）；④ 无硬件操作、无 commit/push；⑤ `run.sh` 无 `git checkout/restore/stash`、`git add -A`、裸 `flock`，主树拒绝 rc=2 可达；⑥ 完成区 ≤30 行、无运行期/宿主路径；⑦ `make -k check` 两处红为他项（gem5 补丁树 4 problem、`check-milestones-fresh` 2 项他任务 worktree），非本任务。

**finding（非阻断，按 6.5 记录）**：
- F1 综合目录 `vast-GewuCacheArray`、`vast-GewuWalker` 由旧版 `synth.sh` 产出，缺 `EXIT` 文件（rc 仅存于 `VIVADO_RC=0` 与 Vivado 成功行）；建议后续综合一律写 `EXIT`。
- F2 reviewer 首次复跑并发启动 `--inject`，其退出清理临时 harness 使默认段 `unit-cache` 报 `No such file or directory`（`SBT_RC=1`）；备份现场后单进程复跑即绿，属 reviewer 侧干扰，脚本本身无缺陷。
- F3 工程师侧 run 日志未落 `RC`/`EXIT` 行（仅 `SUMMARY`）；本轮复跑已补 `rc` 落盘。

**判决**：Accepted —— 快检查全量重跑通过（默认段 47/47、注入段 29/29，红→还原→回绿），独立注入可达 FAIL 且可还原回绿，综合输入绑定与报告独立解析与完成区一致，约束无违反；F1–F3 为证据完整性建议，不构成阻断。

### 交叉复核（/complete 步骤 2.5）

**结论**：复核确认 reviewer Accepted 成立，验收标准 1/2 与约束 ①–⑦ 全覆盖、无遗漏、无过严过松；同意 Accepted。

**关键核验**（快查盘上，不重跑长构建/综合）：
- 分支已 rebase 至 master `82fe87cd8`，原两提交重放为 `5c529df07`（任务书完成区/自审）+ `1c028644d`（architect 审核记录）；`git diff --name-only master...HEAD` 仅本任务书；`git status --porcelain -uall` 仅本任务书未提交（reviewer 记录）。
- RTL 补丁在旧 master `b6d60b649`→新 `82fe87cd8` 间无改动（`-- hdl/chipyard/patches` 空）、`f3f48c076..HEAD -- hdl/chipyard/patches` 空，reviewer 输入绑定对 RTL 面仍成立。
- F1 属实：`vast-GewuCacheArray`/`vast-GewuWalker` 综合目录无 `EXIT`，`vast-WumingCore`/`tiny-WumingCore` `EXIT=0`（rc 存于 `VIVADO_RC=0` 与成功行）；证据目录 `run.sh` 与四模块 util.rpt/vivado.log 完好。

**F1–F3 处置**：F1 非阻断（证据完整性建议，转后续综合规范统一写 EXIT）；F2 非缺陷（reviewer 并发干扰，脚本无问题）；F3 本轮已补 rc 落盘（建议后续按规范落 RC/EXIT）。均不改变本任务验证语义。

**rebase 后提交号口径**：本分支现 `5c529df07` + `1c028644d`，本次记录提交后为第 3 个；reviewer 记录内 `987d4e221`/`b6d60b649` 为 rebase 前历史号，仅作其当时复核现场依据，不影响结论。
