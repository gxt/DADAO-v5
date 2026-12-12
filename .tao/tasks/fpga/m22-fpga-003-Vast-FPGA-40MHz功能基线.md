# m22-fpga-003: Vast FPGA 40 MHz 功能基线

**模块**：fpga
**项目里程碑**：M22
**依赖**：`m22-chipyard-009`（Gewu 重构链收口，Vast RTL 稳定）
**可并行分片**：否（同一 bit/板级链路，单写者）
**预估**：8–16 h
**档位**：中改（配置 + 综合/板上，复核 ≤40 min）
**状态**：待开始
**派发条件**：`m22-chipyard-009` Accepted

## 背景

- `m22-chipyard-004` 交付版在 50 MHz 标准流 WNS −0.133，post-route phys_opt 才 +0.029；功能验证不宜建立在「刚好不红」的时序上。
- 用户裁定（2026-12-12）：功能验证频率初定 **40 MHz**（不足可 20 MHz）；50 MHz 只作频率/时延探针，不进功能验收；频率实测决定，不设 WNS 下限的旧口径只用于探针。
- 板级壳：`fpga/genesys2/top_genesys2_vast.v` 的 `FREQ_MHZ` 与 chipyard 的 `WithUniformBusFrequencies(50.0)` 必须一致；UART 分频由总线频率派生（`freqHz/115200`），MIG 的 `clk_mig` 固定 200 MHz、核心到 MIG 有 clock converter，降频不影响 DDR。

## 目标

1. 新增 40 MHz profile（chipyard 配置 + 板级 `FREQ_MHZ` 同步）；保留 50 MHz profile 作探针，不删除。
2. 重建 Vast FPGA RTL 并综合/实现，要求 **WNS ≥ 0**（40 MHz），记录 LUT/FF/BRAM/DSP、DRC、bit md5；不改 RTL 逻辑，只改频率参数。
3. 板上代表集（`fire`）：cfx5 cache、cfx4 ptw、cfx62 time、cfx15 hart、cfx32 pmem DMA；逐项签名/退出块 PASS。
4. 板级入口默认 bit 名切到 40 MHz（或显式参数），避免误烧；时间/tick 期望按 40 MHz 派生，不得沿用 50 MHz 常量。
5. 记录 40 MHz 下实测余量（WNS/TNS）与 50 MHz 探针结果；给出后续是否回 50 MHz 的依据。
6. **可达 FAIL ≥1 路**：沿用 50 MHz 的 `cfx_time` tick/超时期望 ⇒ 对应用例红；按 40 MHz 派生后绿。

## 验收（逐条贴真实 rc/输出）

1. 配置：chipyard 频率参数与板级 `FREQ_MHZ` 一致（贴文件差异）；UART 分频按 40 MHz 派生（`40e6/115200`）。
2. 综合/实现：`EXIT=0`/`FLOW_OK`，**WNS ≥ 0**、TNS/失败端点、资源、DRC、bit 大小与 md5。
3. 板上：新 attempt，cfx5/cfx4/cfx62/cfx15/cfx32 代表集逐项 PASS；`EXITBLOCK`/签名；烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认。
4. 时间基：`cfx_time`/`cfx_hart cycle` 的 tick 换算有证据（40 MHz）。
5. 可达 FAIL（见目标 6），注入/还原 `cp`+md5。
6. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
7. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-fpga-003`；补丁只 `make_patch`。
- 不改 `spec/`/`contracts/`；不改 RTL 逻辑（只改频率参数与板级入口）。
- 板级按 `docs/Process-07`：载荷最小、`--max-reburn` ≤3；烧录失败自动重烧，超限再找用户。
- 完成区不写运行期路径。

## 待裁定

- 40 MHz 作为默认功能基线后，50 MHz 探针是否保留为独立 Makefile 目标（默认保留）。
- 若 40 MHz WNS 仍不足，是否直接降 20 MHz（用户已允许）；由实测决定，本任务先试 40。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
