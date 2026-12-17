# m24-fpga-001: Wuqing Vast 200 MHz MIG/AXI 时序诊断与实现重跑

**模块**：fpga
**项目里程碑**：M24
**依赖**：`m24-infra-014`
**可并行分片**：否（同 `hdl/chipyard` 组件与共享实现流程，须与 chipyard 任务串行）
**预估**：2–4 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）
