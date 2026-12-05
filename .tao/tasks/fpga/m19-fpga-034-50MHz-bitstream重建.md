# m19-fpga-034: 50 MHz bitstream 重建（最新 RTL：含 m19-chipyard-030/026，不含 029）

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-chipyard-030`（semihosting 单形态，已合入）、`m19-chipyard-026`（已合入）
**可并行分片**：否（综合占节点）
**预估**：1–2 h（gen verilog 约 2–5 min + Vivado 50 MHz 约 32 min + 回收/校验）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：无

## 背景（用户 2026-12-05 裁定）

现用板级 bitstream 是 `m19-chipyard-025` 的 50 MHz 产物（md5 `52c3692c…`，构建于 01:07），**早于** master 的 `m19-chipyard-026`（06:18，改 WumingCore）与 `m19-chipyard-030`（13:59，semihosting 单形态，改 core 参数与 `fpga/genesys2/dpi_stubs.sv`）。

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
