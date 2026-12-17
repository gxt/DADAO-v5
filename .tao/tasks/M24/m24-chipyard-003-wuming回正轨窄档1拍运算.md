# m24-chipyard-003: wuming 回正轨窄档 1 拍运算

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-infra-014`
**可并行分片**：否（改 `hdl/chipyard` 补丁集/文档；同组件单写者）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m22-chipyard-001` 测量：「回正轨 1 拍运算」窄档 = 整数 ALU + 整数乘 1 拍（运算单元 `start→done` 同拍），50 MHz WNS +1.917/0 failing，LUT 约 +357、DSP +12，整数乘由多拍降到与 ALU 同 1 拍；中/宽档（含 FP/FMA 单拍）50 MHz 不可收敛（实测约 20–21 MHz）。用户 2026-12-18 裁定采用**窄档**立项。当前 wuming 经 `m22-chipyard-011` 已去除部分时序切段（简单指令执行/写回同拍），但整数乘仍走多周期 MCP；本任务按窄档把整数 ALU 与整数乘执行统一为 1 拍，`div/rem` 保持迭代、FP/转换/慢路径保持多周期、访存保持 `MemUnit` MCP；整条指令取指/译码/写回拍数不额外回退。

## 目标 / 范围

1. 核对当前 `WumingCore`/`WumingMul`/`WumingExecute`/`WumingParams`（或实际对应模块）执行级结构，确认整数 ALU 与整数乘（各宽度 `mul.*`）的现有拍数；实现窄档：整数运算（含整数乘）`start→done` 同拍（执行 1 拍），`mul.*` 数值语义与溢出/标志/写回时序与原实现逐位一致；`div/rem`、FP、转换保持既有 MCP。
2. 同步文档与规格口径：更新架构/周期文档中的 wuming 运算拍数口径（`docs/core-wuming-cycle-model.md`、`docs/core-wuming-latency-and-fmax.md` 等受影响处）、`hdl/chipyard/README.md` 相关描述与 `hdl/chipyard/changelog.md`（只记事实，不写任务号）；`docs/core-gewu-machine-state.md` 若受影响一并同步。
3. 可达 FAIL 与行为证据：
   - 仿真拍数：整数乘（如 `mul.uw`/`mul.o` 等代表）由多拍降为执行 1 拍（整条指令同 `add.si`/原基线口径，明确区分「执行 1 拍」与「整条 N 拍」）；ALU 代表不回归；
   - 功能回归：`tdd/inst` 代表集、`arch` 中受影响用例（含 FP/div/mul/访存）在 chipyard 上 PASS / 与既有登记差异一致；用私有树重建仿真器（允许私有树构建，共享源树只读；构建后如需共享产物留给主会话/说明）；
   - 综合可行性：若沿用 `m22-chipyard-001` 的 50 MHz what-if/综合流程，记录核组 WNS/TNS/failing 与资源，确认 50 MHz 不回归；如环境/时间限制无法重跑，给出可复现命令与既有测量引用并如实标 KNOWN-GAP（不伪报已跑）。
4. 注入：将整数乘改回多周期或破坏一个结果位 ⇒ 拍数/功能检查红，`cp`+md5 还原并按需重建 ⇒ 回绿（独立 phase）。
5. 门控：`check-patch-tree`（chipyard 段 0 problem、`--source-state` E1）、`check-component-changelog`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check` rc=0；`make check` 记录基线红归因；证据脚本落运行期证据目录 `run.sh` 默认段+注入段 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`。

## 验收标准

1. 整数 ALU+整数乘执行 1 拍实现落地（只改 `hdl/chipyard` 必要补丁，单写者）；功能/数值/写入行为不回归；div/FP/访存保持原 MCP 口径。
2. 拍数 trace 佐证（前后对照、区分执行拍与整条拍）；文档与代码一致；50 MHz 综合结论有实跑或明确 KNOWN-GAP 证据。
3. 门控全绿；注入红→还原回绿；证据脚本与完成区合规；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 允许改：`hdl/chipyard/patches/generators/dadao-wuming/**`（及必要的 `hdl/chipyard/series` 重生成）、`hdl/chipyard/README.md`、`hdl/chipyard/changelog.md`、`docs/core-wuming-*`/`docs/core-gewu-machine-state.md`（必要处）、`tdd` 中受影响期望（如确需且说明）、本任务书；不 `git add -A`；不改 `sdd/spec`/`sdd/contracts` 语义、不改共享 `dadao-gewu` 语义、不 commit/push；临时目录按 `AGENTS.md` §8。
- 共享源树只读：构建在私有树；若需绑定私有仿真器，在任务书披露路径以「运行期私有构建树」措辞，不写具体 `.work/**`。

## 完成区

（待填写）

## 审阅记录

（待填写）
