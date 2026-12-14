# m22-chipyard-016: GewuPtw 重整（Rocket 形态寄存/MCP 边界）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-015`（已验证：规格）
**可并行分片**：否（`dadao-gewu` 补丁集单写者）
**预估**：16–24 h
**档位**：大改（HDL，复核 ≤90 min）
**状态**：待开始
**派发条件**：`m22-chipyard-015` 已验证

## 背景

- 015 的断点表指出：`GewuWalker` 组合输出直喂 `GewuTlbAd`/`GewuCache`，PTE 读/A-D 请求与 cache 地址/ tag 组合同拍；`ptbr→walker→ad→cache→core memData` 为 21.6 ns 最差路径。
- Rocket `PTW.scala` 的 walker 每步经 Decoupled `mem` 口发 PTE 读、等响应；A/D 更新是独立请求；L2TLB/PTE cache 命中在寄存级判断。

## 目标

1. 按 015 规格重整 `GewuWalker`/`GewuTlbAd`/`GewuTlbCmd`/`GewuTlb`/`GewuPtw` 的模块边界：walker 的 `mem.req`、A-D 的 `mem.req`、cache 回包到 walker/A-D 均有寄存/Queue；`ptbr` 到 cache/核不再有组合通路。
2. TLB 查表输出在核的寄存边界给核；PTE 缓存按 015 形态（2×8 PLRU、只叶子、命中不读内存）保留。
3. 语义不变：`sdd/contracts/contract-tlb.md` TLB-01…37（clean/invalid/flush、回写失败保留+遇错即停、同步完成）；`arch-ptw` 22/22、cfx4 不回归。
4. 可达 FAIL ≥2 路：① 去掉 walker 出口寄存（恢复组合直连）⇒ 结构/路径断言红或时序报告重现跨界路径；② `flush`→`invalid` ⇒ 用例红；`cp`+md5 还原后绿。
5. 记录资源、综合时序（不设 WNS 门限，供 019 参考）。
6. 文档同步 `docs/core-gewu-machine-state.md` 的 PTW 部分；不改 sdd/spec/contracts。

## 验收（逐条贴真实 rc/输出）

1. 结构：寄存器/Queue 位置、端口、状态；`grep` 证明无 `ptbr→walker→cache` 组合直连。
2. 回归：`run_arch --cfx 4` 22/22、cfx5 不回退、Tiny/TinyFPGA 等价；`run.sh`/`--inject` rc=0。
3. 可达 FAIL 两路，注入/还原 `cp`+md5。
4. 综合/资源记录；9 门控 + manifests rc=0。
5. 不提交 git；完成区 ≤30 行；不写运行期路径；无任务号进入代码。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-016`；补丁只 `make_patch`。
- 不改 ISA/ABI/sdd 语义；只改 Gewu PTW 结构。
- 与 `m22-testcases-007` 并行：不要改 `GewuFile.scala.patch`（007 有 `dma_src/dst` 64 位修复），如确需改则先在完成区报告；补丁只 `make_patch`。
- 完成区不写运行期路径。

## 待裁定

- 015 规格中的 Cache 流水形态；若 016 先做，PTW 侧只加边界寄存、不假设 Cache 形态。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
