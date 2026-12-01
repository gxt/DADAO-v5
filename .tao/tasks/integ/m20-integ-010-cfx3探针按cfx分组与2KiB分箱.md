# m20-integ-010: cfx3 探针按 cfx 分组 + 2 KiB 签名分箱（ISS-m20-052）

**模块**：integ
**项目里程碑**：M20
**依赖**：无（改 `tools/integ/cfx3/`）
**可并行分片**：否（同一组生成器/驱动器）
**预估**：1–2 天
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景（用户 2026-12-01 裁定）

`ISS-m20-052`：Vast mode SRAM 的 `SIGNATURE` 固定 2 KiB（256 槽），而 cfx3 三方探针按现有分组最大一组 `g5`（cfx32+61 合并）要 **1272 槽 = 10 KiB**，现实现把签名写到 `+0xC000`（spec 的 STACK 区）——与规范冲突。

用户裁定：
1. **cfx 本来就该分组测**（不应把 cfx32 与 cfx61 合成一组）；
2. **SIGNATURE 不动，保持 2 KiB**（不改 spec、不扩代码窗口）。

## 目标

1. **分组改为「每个 cfx 一组」**（`reserved` 采样单独一组），不再合并多个 cfxha。
2. **2 KiB 分箱**：每组若超出 256 槽（= 2 KiB ÷ 8 B），按**确定性顺序**（`row` 升序、点序）切成多个子批，每子批槽数 ≤ **240**（留 16 槽余量）；子批命名 `<组名>a/<组名>b/...`，`plan.json` 记录 `parent_group`/`slot_base`/`slots`。
3. **签名落点回到 `SIGNATURE`（`base+0x1000`）**：`vast-rtl` 的 `SIG_BUF` 改为 `0x0FFF_0000_1000`；`SIG_SLOTS` 每子批 ≤240；**不得再使用 `+0xC000` 栈区**。
4. **宿主/驱动器**：`run_probe.py` 按子批逐个 build/run/读回并**拼接为整组**结果的字节流（与现在按组对拍一致）；`plan.json`/报告记录「组 → 子批 → 槽区间」映射；失败/超时定位到子批。
5. **确定性**：同一 `matrix` 两次生成的子批划分与槽序完全一致（`--check` 可比）。

## 验收

1. 生成器：`python3 tools/integ/cfx3/gen_probe.py --check`（或等价）rc=0；打印每组/子批的槽数与「最大子批 ≤240」。
2. 探针：至少 `vast-rtl` + `vast-qemu` + `tiny` 各跑一组（含一个被拆成 ≥2 子批的 cfx），结果与拆分前**逐字节一致**（同组同槽序）；签名地址实测为 `base+0x1000`，`+0xC000` 无写入（可用注入：把 SIG_BUF 改回 `0xC000` ⇒ 断言红）。
3. **不复制规范**：`spec/`、`contracts/` 零改动；`SIGNATURE` 仍 2 KiB。
4. 报告：组/子批表（cfxha、rows、points、slots、子批数），以及「最大槽数 ≤240」的现场统计。
5. 证据 `run.sh`；`check-tests-index`、`check-knowledge-refs` rc=0；不改 `components/**`。

## 约束

独立 worktree（分支 = `m20-integ-010`）；不提交 git；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-190`–`199`；跑批按 3/4 并发规则；清理只按自己的 PID/进程组。
