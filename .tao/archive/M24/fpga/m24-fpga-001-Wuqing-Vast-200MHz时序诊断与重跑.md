# m24-fpga-001: Wuqing Vast 200 MHz MIG/AXI 时序诊断与实现重跑

**模块**：fpga
**项目里程碑**：M24
**依赖**：`m24-infra-014`
**可并行分片**：否（同 `hdl/chipyard` 组件与共享实现流程，须与 chipyard 任务串行）
**预估**：2–4 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：已验证
**执行环境**：本地 + 实现节点（Vivado 流程）

## 背景

`m22-linux-005` 交付的 Wuqing Vast 50 MHz bit（payload `65597914ade8`，bit md5 `de5bffeafec4608bb76693b4bf80e262`）：50 MHz 核组 WNS +1.693/TNS 0/0 failing；全设计/200 MHz `clk_pll_i` MIG/AXI 组 WNS −0.182 / TNS −1.186 / 11 failing，最差路径 `u_axi_dw` → MIG `ar_cmd_fsm_0/axready_reg`（5.112 ns/10 级）。前版 `m22-chipyard-024` bit 全设计 +0.126/0 failing；`m22-linux-005` 仅改 Wuqing 核内 RTL，200 MHz 路径逻辑未变（疑似 P&R/布线变化）；板上功能已通过。用户 2026-12-18 裁定：**先诊断 + 重跑实现，再定是否加流水**（不预先改 RTL 流水）。

## 目标 / 范围

1. **诊断**：核对两次实现（024 与 linux-005）的约束/XDC、时钟组划分、综合/实现报告与关键路径（200 MHz MIG/AXI 组 11 failing 的端点/逻辑/布线延迟、跨时钟/约束是否有误、与 50 MHz 核组隔离关系）；确认是约束问题、流程/种子/放置布线波动，还是真实逻辑路径问题。
2. **实现重跑**：在闲置节点用现有 `WuqingVastFPGAConfig` 流程（同 024/005：synth runtimeoptimized / place ExtraTimingOpt / route RuntimeOptimized，记录工具版本/参数/日志）重跑实现；记录 exit/FLOW_OK、50 MHz 核组与全设计/200 MHz 组 WNS/TNS/failing 端点、资源、bit md5/payload；与 024 和 linux-005 对照。若本次重跑未收敛，保持原 bit 交付不变，不静默替换。
3. **处置边界**：
   - 若纯重跑即闭合 200 MHz（WNS≥0/0 failing）且 50 MHz 核组不回归：记录新 bit md5/payload 与差异；按需跑仿真/板上最小冒烟（板上烧录可远程自动，物理上下电/复位须用户在场；若需硬件操作先报主会话）。
   - 若重跑仍负：检查是否有纯约束/非语义修正可闭合（如必要的时钟组/约束修正，须证明不改变逻辑功能且 50 MHz 不回归）；若仍需加流水或改 RTL，则**不改 RTL**，输出最小修法方案（路径/级数/预估代价与风险）交主会话转用户裁定。
4. 验证与证据：综合/实现日志/报告/命令/退出码/bit 产物落运行期证据目录；运行期证据目录 `run.sh` 默认段 rc=0（校验日志/报告数字与 bit md5/report 存在、不伪报）、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`；若仅诊断/无仓库源码改动，变更集仅任务书。
5. 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check` rc=0；如改约束/补丁则 `check-patch-tree`（chipyard 段 0 problem、`--source-state` E1）与 `check-component-changelog` 同步 rc=0。

## 验收标准

1. 给出可复现的诊断结论（约束/流程/路径三类归因之一或分项）与前后两组报告逐项对照；重跑实现有真实 exit/日志/报告。
2. 结果处置符合用户裁定：未获裁定不擅自加流水/改 RTL；若新增 bit 给出 md5/payload/WNS/资源与验证证据；若未收敛如实记录并给最小方案。
3. 门控与证据脚本合规；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 允许改：必要的约束/非语义修正（须披露）、同步的 `hdl/chipyard` 文档/changelog、本任务书；不改 Wuqing 核 RTL 流水（未获用户批准前）、不改其它组件/功能、不改 `sdd/spec`/`sdd/contracts`；同 `hdl/chipyard` 组件串行（排在 `m24-chipyard-003`/`004` 后）；不 commit/push；临时目录按 `AGENTS.md` §8；实现节点使用遵守 `remote.py status`/磁盘前置与节点一致性。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 rc=0（check.py 全 PASS；主工作树/非 git 目录均 rc=2 且无产物；门控 `check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-task-number-refs`/`check-milestone-residue`/`check-component-changelog`/私有树 `check-patch-tree`（chipyard 0 problem）/`check-source-state` 全 rc=0）；`--inject` rc=0（payload manifest、timing_summary 数字、EXIT=1 三路红→cp+md5 还原→绿，独立 phase 目录，默认证据 md5 不变）。
**诊断结论**：024→005 的 11 条 200 MHz 违例全在 `clk_pll_i` 组（`u_axi_dw`→`u_mig`，10 级、route 4.0–4.27 ns 占 80–86%）；两次实现 XDC/板壳/IP 配置/指令/工具/节点相同，payload 仅 2 个 50 MHz 核 gen 文件不同（200 MHz IP 网表相同）；post-physopt/rip-up 轨迹不同（+0.070 vs +0.011，初始 route 均 +0.119），历史同 29161 端点组在 −0.182~+0.134 摆动 → 归因 P&R/布线波动（非约束错误、非 200 MHz 逻辑改动）；本质是跨 IP 紧裕量真实路径。
**重跑结果**：stacked RTL（HEAD `5aca1f2bd`，与已合入 003/004 内容一致）私有 chipyard 树重 elab → payload `1a60716d5837` / manifest md5 `1a60716d58373ea9bb565733acb49336`（较 005 仅 `GewuFile`/`GewuTime`/`WumingMul`/`WuqingMdu` 4 个 50 MHz gen 文件变化）；server208、Vivado v2025.1、threads=32、synth runtimeoptimized / place ExtraTimingOpt / route RuntimeOptimized，8865 s，EXIT 0 / FLOW_OK：全设计 WNS `+0.028`/TNS 0/0 failing（402191 端点）；200 MHz `clk_pll_i` 组 `+0.028`/0/0 failing（29161，最差 `u_axi_dw` 内 W 路 4.233 ns/6 级）；50 MHz `mmcm_clkout0` 组 `+0.294`/0/0 failing（371757，最差 `id2ex_ctrl_alu`→`resQ_0_wr0` 19.708 ns/36 级）；资源 LUT 154590/FF 135738/BRAM 205/DSP 58；DRC 0 error/0 critical；新 bit 8,994,788 B md5 `25f259b00939bd7d10b52095ff9b7586`。
**对照与处置**：024 +0.126/0 failing（50 MHz +1.925）；005 −0.182/11 failing（50 MHz +1.693）；重跑 200 MHz 闭合（+0.028/0 failing）。50 MHz 核组仍 0 failing，但裕量因继承 003/004 的 `WuqingMdu` 组合单拍 `WumingMul` 降至 +0.294 ns（<0.5 ns 上板建议）；200 MHz 仅 +0.028 ns。新 bit 仅记候选，原 005 交付 bit（`de5bffeafec4608bb76693b4bf80e262`）与 `board_linux_run` pin 不变（交付不变）；未改 RTL/约束/补丁/其它组件/003/004 改动；任务书已提交于任务分支。
**验收结果**：`run.sh` 默认段 rc=0、`--inject` rc=0；变更集（BASE=647fd4ff26d5）入库改动仅本任务书（已提交于任务分支），BASE..HEAD 仅 003/004 继承 19 文件与本次任务书；诊断/重跑数值与 024/005 逐项对照、bit md5/大小/资源/EXIT/FLOW_OK 已核对。L1 `make check` rc=2：3 红均非本任务改动——`check-patch-tree`（共享 chipyard 源树尚未重放 003/004 合并；私有树 chipyard 0 problem）、`check-milestones-fresh`（本栈分支台账仍「待开始」，master 已移「进行中」，分支基线早于派单提交）、`check-temp-dirs`（他任务陈旧临时目录）；其余项全 PASS。
**新发现/坑**：① 相同 200 MHz AXI/MIG IP 网表跨实现 WNS 在 −0.182~+0.134 摆动（endpoint 29161 恒定），P&R 波动足以翻转 0.1 ns 级路径；② 003/004 的 `WuqingMdu` 组合单拍 `WumingMul` 使 50 MHz 核组裕量 +1.693→+0.294；③ 重跑与 longrace run2 并存（server208 load 16→20，未删改其进程）。
**遗留问题**：新 bit 未上板冒烟、未替换交付 pin（含未上板验证的 stacked RTL，且两档裕量均 <0.5 ns）；如需提升裕量，最小方案为 `hdl/board-genesys2/top_genesys2_vast.v` 在 `u_axi_dw`↔`u_mig` 间加 1 级 `axi_register_slice`（1 拍、~150–250 LUT/FF），50 MHz 裕量属 003/004 RTL 口径需另立任务；待用户裁定。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查证据脚本、诊断/重跑数据与任务书改动（无仓库源码/RTL/约束改动）：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 诊断脚本 directives 正则误取 Tcl 回显行 | ✅已修 | 改为行首锚定匹配 | 诊断 024/005 指令/工具逐项 PASS |
| F2 流程标记检查把注释掉的 `M22FPGA002: ... failed` 当失败 | ✅已修 | 改为行首正则 | synth/flow markers PASS |
| F3 私有树 `.conda-env` 未忽略致 `--source-state` FAIL | ✅已修 | 写入私有树 `.git/info/exclude` | 私有 `check-patch-tree` 550 patches OK / source-state clean |
| F4 run.sh 私有 `check-source-state` 需限定 chipyard | ✅已修 | 显式 `--source-state chipyard` + 自愈重建私有树 | 门控 rc=0 |
| F5 board pin 检查误要求 payload id 字符串 | ✅已修 | 改核交付 bit md5 pin | keep PASS |
| F6 首轮 elab 用相对 PATH 落到系统 Java 21 | ✅已修 | 换为绝对路径 conda env Java 20 重跑 | elab rc=0，gen 320 文件与 payload 一致 |
| F7 gates 检查 Path 与 `%` 优先级致 TypeError | ✅已修 | 补括号 | `check.py --groups gates` PASS |
| F8 inject 合成组漏拷 util_synth/clock_networks 致还原后仍红 | ✅已修 | 补齐注入 phase 拷贝清单 | `run.sh --inject` rc=0（3 路红→还原→绿，默认证据 md5 不变） |

自审判决：finding 全修，无未修项；无仓库源码/RTL/约束/补丁改动；任务书完成区无运行期/宿主路径、≤30 行；状态置 `待验收`。

**L1 `make check` 红项归因**：3 红均非本任务改动（共享源树未重放/栈分支台账基线/他任务临时目录），明细见完成区「验收结果」；本任务要求的 5 门控 + 私有 `check-patch-tree`/`check-source-state` + `check-component-changelog` 全 rc=0。

### 第 1 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`）：
- `run.sh` 默认段 rc=0（11 项 CHECK 全 PASS，SUMMARY fail=0 inject=0）；`run.sh --inject` rc=0（12 项 CHECK 全 PASS，SUMMARY fail=0 inject=1）。
- 主工作树拒绝：在主工作树执行 `run.sh` → `refusing to run in the main worktree` rc=2。
- 注入三路（独立 phase-inject 目录）：payload manifest md5 `1a60716d`→`dba418d8`→还原 `1a60716d`（red_rc=1/green_rc=0）；timing_summary `690fe5d6`→`d32e1a87`→还原（red_rc=1/green_rc=0）；EXIT `89731692`→`b026324c`→还原（red_rc=1/green_rc=0）；`default-evidence-untouched=True`。
- 原始报告独立核对：全设计 WNS +0.028/TNS 0/0 failing（402191 端点）；200MHz `clk_pll_i` +0.028/0/0（29161）；50MHz `mmcm_clkout0` +0.294/0/0（371757）；LUT 154590/FF 135738/BRAM 205/DSP 58；DRC 0 Error/0 Critical；bit 8994788 B md5 `25f259b00939bd7d10b52095ff9b7586`；EXIT=0/8865 s/FLOW_OK；Vivado v2025.1/xc7k325tffg900-2/threads=32/directives 一致。
- 诊断独立核对：024/005 payload diff 仅 `WuqingExecute.sv`/`WuqingId.sv` 2 文件；11 条违例全 `clk_pll_i` `u_axi_dw`→`u_mig` 10 级 route 80–86%；024/005 指令/工具/节点/板壳/XDC 一致；`board_linux_run.py` pin 仍 `de5bffeafec4608bb76693b4bf80e262`；任务书无运行期/宿主路径。
- 门控：`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-component-changelog` 全 rc=0；私有树 `check-patch-tree` 550 patches OK/`--source-state chipyard` clean rc=0。
- `make check` rc=2：3 红均环境基线——`check-patch-tree`（共享 chipyard 源树 20 problem，003/004 合并未重放）、`check-milestones-fresh`（台账「待开始」vs 任务书「待验收」）、`check-temp-dirs`（他任务 4 个陈旧临时目录）。

**约束核验**：文件集 `git status` 空、`git diff --name-only 5aca1f2bd..HEAD` 仅任务书、无 bit/日志/补丁/源码入库；未改 RTL/约束/交付 bit；任务书如实标注 200MHz 裕量 +0.028、50MHz +0.294、候选 bit 未上板/待用户裁定；完成区 ≤30 行。

**判决**：Accepted。
