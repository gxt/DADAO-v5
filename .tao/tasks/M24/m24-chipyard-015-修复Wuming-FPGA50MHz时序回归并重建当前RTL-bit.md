# m24-chipyard-015: 修复 Wuming FPGA 50MHz 时序回归并重建当前 RTL bit

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-infra-036` FPGA 验证发现（Wuming 当前 RTL 50MHz 时序失败）；`m24-chipyard-010/011/012/013`（第三轮 RTL 改动）
**可并行分片**：否（共享 chipyard 补丁/RTL/FPGA 流程）
**预估**：4–6 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：待开始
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

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
