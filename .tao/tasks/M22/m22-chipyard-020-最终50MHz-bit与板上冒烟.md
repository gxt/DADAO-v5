# m22-chipyard-020: 最终 50 MHz bit（master 全量 RTL）与板上冒烟

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-007`（dma 64 位修复）、`m22-chipyard-019`（Gewu 重整后时序）均已合入 master
**可并行分片**：否（综合/板级单写者）
**预估**：8–16 h
**档位**：大改（综合 + 板上，复核 ≤90 min）
**状态**：待开始
**派发条件**：无

## 背景

- 019 的 50 MHz bit（`8d4fa419…`，payload `e7a67c38f2e2`）构建于 007 合入之前，**缺少 `dma_src/dst` 64 位修复**；007 的 bit（`e6f8e1f7…`）又缺少 016–018 的 Gewu 重整。
- 当前 master 已同时包含 015–019（Gewu 重整）与 007（pmem dma 64 位 + ddr 测试维护），**尚无一份绑定这棵最终 RTL 的 50 MHz bit**；008/009 复用 019 bit 只是过渡证据。
- 用户 2026-12-14 口径：**FPGA 板上测试通过即接受 50 MHz，不纠结 WNS**。

## 目标

1. 对当前 master RTL 做一次 50 MHz 综合/实现（`WumingVastFPGAConfig`，含 DDR/MIG；`--node server208`、`--route-dir RuntimeOptimized`），产出一份**最终 bit**；记录 WNS/TNS/资源/关键路径（50 MHz 核组 + 200 MHz 组）与 bit md5/payload。
2. 板上（`fire`，新 attempt，Board 锁）：跑最终 RTL bit 的代表集：cfx5 探针、cfx32 pmem（`arch-pmem-vast-001`）、cfx4 ptw、cfx62/15、`arch-ddr-001`（修好的 clean/invalidate 测试）；若 008/009 已合入则加 `arch-smon-001/002`、`arch-umon-vast-001` 及现有 9 例回归。通过即接受 50 MHz。
3. 记录最终拍数/行为是否有相对 019 的变化（预期仅 dma 64 位，功能不变）；更新 `docs/core-gewu-machine-state.md` / `docs/core-wuming-latency-and-fmax.md` 若需标注最终 bit 来源。
4. **可达 FAIL ≥1 路**：bit 与 RTL 不绑定（旧 bit/缺 007 或 019 修改）⇒ 证据检查红；换最终 bit 后绿。
5. 门控：9 门控 + manifests + `docs/check_gewu_rocket_structure.py` rc=0；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. 综合/时序：EXIT/FLOW_OK、50 MHz 核组与全设计 WNS/TNS/资源、bit 大小/md5/payload。
2. 板上：新 bit、新 attempt；代表集逐项 PASS/失败现场；EXITBLOCK/签名。
3. 与 019/007 bit 的差异说明（为何需要最终 bit）；文档回填位置。
4. 可达 FAIL（bit/RTL 绑定）证据。
5. 门控 rc=0；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-020`；补丁只 `make_patch`（本任务不改 RTL 时可不改补丁）。
- 板级按 `sdd/process/Process-07`：烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认；板锁走 `Board`。
- 不加实现轮次；不改 ISA/ABI/sdd 语义；不提交 git。
- 完成区不写运行期路径。

## 待裁定

- 无（板上通过即接受 50 MHz）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
