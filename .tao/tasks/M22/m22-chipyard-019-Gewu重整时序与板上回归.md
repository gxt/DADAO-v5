# m22-chipyard-019: Gewu 重整后的时序与板上回归（50 MHz）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-018`（已验证）
**可并行分片**：否（板级/综合单写者）
**预估**：8–16 h
**档位**：大改（综合 + 板上，复核 ≤90 min）
**状态**：待开始
**派发条件**：`m22-chipyard-018` 已验证

## 背景

- 015–018 为断 Vast 的 Gewu 跨界组合路径（最差 `ptbr→walker→ad→cache→core memData` 21.613 ns、`ip→trapNum CE` −1.904 ns）做结构重整。
- 用户 2026-12-14 口径：**FPGA 板上测试通过即接受，不纠结 WNS/理论频率**；当前 50 MHz 未收敛，先看重整后实测与板上结果；板上失败再商讨 40/20。
- 当前 RTL 的板上 evidence 绑到 007 的新 50 MHz bit；重整后 RTL 变化，需要新 bit 与板上复跑。

## 目标

1. 对重整后的 RTL 做一次 50 MHz 标准流综合/实现，记录 WNS/TNS/失败端点/资源/Fmax 折算与关键路径（看原两条路径是否已断）。
2. 生成 50 MHz bit（即使 WNS 为负，只要 bit 生成），在 `fire` 新 attempt 跑板上代表集：cfx5、cfx32（pmem DMA）、cfx4（ptw）、cfx62/15、以及 smon/umon 链（若 008/009 已合入并注册）。
3. 板上通过即按 50 MHz 接受；失败则保留现场并报告，由用户商讨 40/20；不加实现轮次。
4. 回填 `docs/core-gewu-machine-state.md` / 周期/时延文档中的拍数变化（如 Cache/PTW 重整导致拍数变化）。
5. **可达 FAIL ≥1 路**：板上/综合证据的 bit 与 RTL 不绑定（用旧 bit）⇒ 证据检查红；换新 bit 后绿。

## 验收（逐条贴真实 rc/输出）

1. 综合：`EXIT=0`/FLOW_OK（或失败记录）、WNS/TNS/资源/bit 大小与 md5、关键路径对比（015 的两条）。
2. 板上：新 bit、新 attempt；cfx5/cfx32/cfx4/cfx62/cfx15（及 smon/umon 如有）逐项 PASS/失败现场；EXITBLOCK/签名。
3. 拍数变化记录与文档回填位置。
4. 可达 FAIL（bit/RTL 绑定）证据。
5. 门控 rc=0；不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-019`；补丁只 `make_patch`。
- 板级按 `sdd/process/Process-07`：烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认；板锁走 `Board`。
- 不加实现轮次；不改 ISA/ABI/sdd 语义。
- 完成区不写运行期路径。

## 待裁定

- 若 50 MHz 仍不收敛但板上通过，是否保留 50 MHz 作为正式基线（用户口径已给：板上通过即接受）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
