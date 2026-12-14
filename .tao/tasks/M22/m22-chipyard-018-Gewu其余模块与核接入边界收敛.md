# m22-chipyard-018: Gewu 其余模块与核接入边界收敛

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-017`（已验证：Cache 重整）
**可并行分片**：否（`dadao-gewu`/`dadao-wuming` 补丁集单写者）
**预估**：16–24 h
**档位**：大改（HDL，复核 ≤90 min）
**状态**：待开始
**派发条件**：`m22-chipyard-017` 已验证

## 背景

- 015 断点表第二条：`core/ip_reg[45]` → `core/gewu/trapNum_7_reg[*]/CE`，slack ≈ −1.90 ns。
- `GewuFile` 的异常帧/计数器副作用、`GewuPmem` DMA、`GewuTime`、外设端口及核侧 `WumingMemUnit`/LSU 边界尚未统一为 Rocket 风格的寄存/Decoupled 形态。

## 目标

1. `GewuFile`：`trapNum`/`syncNum`/`excp`/`escape` 等跨核副作用出口寄存/握手（断 `ip→trapNum CE` 及类似路径）；寄存器读语义不变。
2. `GewuPmem`/`GewuTime`/`GewuUart`/`GewuBlk`/`GewuLlc`：端口统一 `Decoupled`/`Valid` 边界并寄存输出；中断同步打拍；`GewuTime` tick 源保持参数化（时间源仍未定）。
3. 核侧 `WumingMemUnit`/LSU ↔ Gewu：`req`/`resp` 寄存边界，`memData` 来自寄存响应；不跨 Gewu 组合。
4. 语义不变：cfx 寄存器、pmem/time/中断语义按 `sdd/contracts`；回归 `run_arch --cfx 4/5/32/62/15`、`tdd/inst` 代表集、Tiny/TinyFPGA 等价、gem5/QEMU 不受影响。
5. 可达 FAIL ≥2 路：① 去掉 `trapNum` 出口寄存（或恢复 `ip` 直连 CE）⇒ 结构/路径断言红；② 越界不置 `PA_FAULT` 或 `DONE` 不置位 ⇒ 用例红；`cp`+md5 还原后绿。
6. 文档同步 `docs/core-gewu-machine-state.md` 对应章节；不改 sdd/spec/contracts。

## 验收（逐条贴真实 rc/输出）

1. 结构：各模块寄存/握手位置；`grep` 证明无上述跨界组合直连。
2. 回归：cfx4/5/32/62/15、inst 110/110、Tiny 等价；`run.sh`/`--inject` rc=0。
3. 可达 FAIL 两路，注入/还原 `cp`+md5。
4. 综合/资源记录；9 门控 + manifests rc=0。
5. 不提交 git；完成区 ≤30 行；不写运行期路径；无任务号进入代码。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-018`；补丁只 `make_patch`。
- 不改 ISA/ABI/sdd 语义；不改时间源裁定。
- 与 `m22-testcases-007` 并行：007 在 `GewuFile.scala.patch` 有 `dma_src/dst` 64 位修复（未合入）；你只改异常/计数/外设边界相关行，勿动 `dma_src`/`dma_dst` 字段，合并时由主会话三方归并。
- 完成区不写运行期路径。

## 待裁定

- `GewuFile` 出口采用纯寄存器还是 Decoupled 握手；默认按 015 规格。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
