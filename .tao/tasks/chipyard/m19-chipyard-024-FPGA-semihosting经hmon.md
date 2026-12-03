# m19-chipyard-024: FPGA 形态 semihosting——RTL 开关 + hmon 转发

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-spec-007`（spec 收紧与交付机制）、`m19-fpga-005`（tohost 客户端）
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：待开始

## 背景（用户 2026-12-04 裁定 A）

- **语义**：semihosting = `trap cfx_hmon` 且 `immu18[17:8] == 0x3FF`（spec 收紧）。
- **仿真**：保持现状（译码短路 → DPI 应答者）。
- **FPGA**：**不短路**，正常进 hmon 向量；hmon 判 `immu18[17:8] == 0x3FF` ⇒ 走 `tohost` 与宿主通信；否则按正常 trap 流程。

RTL 现状已具备两条分支：`d.isSemi := imm18(17,8)===0x3FF`（**不查 cfxha**）→ `sSemi`（宿主应答）；`state === sTrap && !semiIsHost` → CFXTRAP 进向量。本任务把「短路/转发」变成**构建期选择**并收紧 cfxha。

## 目标

1. **RTL**（`WumingCore`/`WumingParams`）：
   - 新增参数（如 `semiHostShortCircuit: Boolean = true`），`d.isSemi` 受其门控；`WumingTinyFPGAConfig` 置 **false**，仿真配置保持 true。
   - 收紧 cfxha：semihosting 判定加 `cfxha == 3`（hmon）；`trap` 到其它 cfxha 且落 `0x3FFxx` ⇒ 非 semihosting（Tiny 上为未实现 cfx ⇒ ILLI）。
2. **hmon 固件**（`tests/ee-tiny/cfx_hmon_tiny.S`）：入口判 `immu18[17:8] == 0x3FF`：
   - 是 ⇒ 取服务号 `rd16`、参数指针 `rb16`，调用 tohost 客户端（复用 `tests/shared/asm/semihost_tohost.inc` 的协议；hmon 侧可直接内联实现）；
   - 等 `fromhost` → 结果写 **`rd8`** → `escape` 回 **`trap+4`**；
   - 否 ⇒ 现有正常 trap 流程**逐字不变**。
   - 空间：8 KiB BootROM（power 400 B + hmon 1352 B），新增 handler 后仍须满足 §6.2 的几何约束。
3. **BootROM hex 重生成** + chipyard 补丁重导出（`bootrom.tiny.hex`），`check-index-blobs` 过。
4. **验证**：
   - 仿真：现有 45 例 + arith/fma/mul/fpcvt/div 全绿（短路路径不变，hmon 新分支在仿真中是死代码，但必须不破坏正常 trap）。
   - **FPGA 形态的仿真**（如可行）：加一个 `semiHostShortCircuit=false` 的 chipyard 配置，跑一条 semihosting 用例 + 宿主（可用 mock）——若无宿主通道，至少验证「进 hmon、hmon 识别 0x3FF、发出 tohost 请求」的行为（用 mock SRAM 或单测）。
   - 板级：等 `m19-testcases-015` 的新用例与 bitstream 重建后做端到端（另立任务）。
5. 时序：50/100 MHz 各一档（用 `ExtraTimingOpt`+Explore，见 `m19-integ-003`）；hmon 改动不改 core 关键路径，但要实测确认。

## 验收（逐条贴真实 rc/输出）

1. RTL 参数与 cfxha 收紧：源码可 grep；**仿真配置行为不变**（45 例逐字节）；FPGA 配置下 `trap cfx_hmon,0x3FFxx` 进 hmon（给 trace/波形或单测证据）。
2. hmon：`0x3FF` 服务经 tohost 往返（服务号/参数/返回寄存器 `rd8`/`escape` 到 `trap+4`）有可失败断言；非 semihosting trap 行为逐字不变。
3. hex 与补丁：`check-index-blobs`、私有树 `check-patch-tree`、`--source-state`、`check-component-changelog` rc=0。
4. 两档综合：`EXIT=0`+`FLOW_OK`，WNS 与 018 同量级（不得明显退化）。
5. **可达 FAIL ≥3**：① 开关恒 true（FPGA 仍短路）⇒ 板上语义不可达（用配置断言红）；② hmon 不判 `0x3FF` ⇒ 服务走正常 trap 路径（单测红）；③ 返回点用 `trap` 而非 `+4` ⇒ 用例重入。
6. 不改 spec/契约语义（本任务只实现）、不升版本号、不接板、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有树（`private_source.sh chipyard m19-chipyard-024`），共享树只读；综合按 §5c。

## 待裁定

- 是否新增「FPGA 语义的 chipyard 配置」作为常驻回归（本任务至少给一个可跑的最小验证）。
