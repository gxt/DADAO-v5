# ADR-0070: cfx_blk 块设备层（cfxha 33）

**状态**：Proposed（本 ADR 由 `m23-spec-001` 起草；四项 decision 逐条待用户确认后才可转 `Accepted`，不自行标 Accepted）
**日期**：2026-12-09
**关联**：`ADR-0053`（Gewu = cfx 寄存器堆，cfx 设备面的边界）；`ADR-0064`（源侧 pending/mask/ack）；`.tao/knowledge/milestones-m23.md`（用户 2026-12-08 已定的 `cfx_blk` 口径）；`spec/DADAO-12` 的 `cfx_blk` 专有节与 `cfx_pmem` DMA 条款。
**规范落点**：`spec/DADAO-12`（`cfx_blk` 专有节、DMA 条款的例外、保留区间与异步源列表）、`spec/DADAO-22`（版本号随 SEE/SBI 组）、`.tao/contracts/contract-cfx-aliases.md`（重生成）。

## Context（背景）

M23 的 rootfs 需要块设备：QEMU/gem5 的 user 模式直接挂宿主目录，**Vast 走 SD 卡**，与 FPGA 通道对齐。DADAO 的设备资源统一由 cfx 管理，块设备的寄存器面必须落在某个 cfx 上；同时 `spec/DADAO-12` 的 DMA 条款原本规定「不设 per-cfx DMA」，块设备若不能 DMA，只能由 CPU 逐字搬运扇区，既无法对齐 SD 协议，也不满足 rootfs 的吞吐要求。用户 2026-12-08 已逐条裁定 `cfx_blk` 的方向（编号、寄存器布局、命令集、DMA、错误分类、版本号），本 ADR 记录其中的四项架构决定与理由，具体寄存器/位定义见规范正文。

## Decision（决策）

- **D1 `cfx_blk` 自带 DMA（相对「不设 per-cfx DMA」的例外）**：设备在介质与物理存储器之间直接搬运扇区，不经 CPU、不经 D-cache；它是该条款的**唯一例外**，与 `cfx_pmem` 共用同一套 D-cache 一致性规则（`START` 前 `clean`、完成后 `invalidate`、`BUSY` 期间无保证、`fence` 不替代、硬件不 snoop）。理由：块设备的最小传输单位是扇区，CPU 逐字搬运会引入不可接受的拷贝与中断开销；复用既有 DMA 一致性模型，不新增第二套内存一致性语义。
- **D2 编号 33（`cfxha = 33`）**：`cfx_llc` 删除后 33 自 0.8.1 起归 reserved，紧邻 `cfx_pmem`(32)，且不与 61–63 的外设编号冲突。理由：按分配表顺延即可，无需重排任何既有编号或别名；保留区间相应收为 `34–60`。
- **D3 不采用 virtio**：不引入 virtqueue/描述符环与 PCI/MMIO 传输层，块设备直接以 cfx 寄存器面暴露。理由：DADAO 的设备已由各自 cfx 统一管理，virtio 等于在 cfx 之上再造一层通用总线与设备模型（用户 2026-12-08 已裁定不采用）。
- **D4 单请求、无队列**：同一时刻至多一个命令在执行，`BUSY` 期间新的 `START` 被忽略。理由：首期只需 rootfs 的只读挂载与顺序读写，单请求已足够；队列需要请求槽、完成序与并发仲裁，属未验证需求；后续可以新 opcode/新寄存器扩展，不破坏现有语义。

## Rationale（理由）

- 四项决定共同把 `cfx_blk` 收敛为「一个 cfx + 一组命令寄存器 + 一个完成中断源」，与 `cfx_pmem` 同构（`cg8` 几何/INFO、`cg15` 命令/DMA/状态、`cg16` mask/pending/ack），软件与三实现（QEMU/gem5/FPGA）只需复用既有 cfx 访问与异步处理路径。
- 错误分类拆成「请求错误（软件请求不合法，`START` 时判定、不启动）」与「介质错误（介质/设备侧故障）」两段 one-hot，使驱动能区分「改请求重试」与「介质问题上报」，且不把设备协议细节带进 SEE。

## 被否方案

- ① 采用 virtio-blk：需要 virtqueue 与通用传输层，违背「设备由各自 cfx 管理」，且与 FPGA SD 通道无法直接对齐。
- ② 无 DMA、CPU 逐字搬运：吞吐与协议对齐都不可行，且会让每个块操作占用 hart。
- ③ 多请求队列：首期无并发读写需求，队列的完成序与仲裁会显著扩大寄存器面与三实现工作量。
- ④ 把块设备做成 `cfx_pmem` 之上的软件层：SD 协议与介质错误仍需设备侧实现，软件层只会增加一次拷贝与一层错误映射。

## Consequences（影响）

- **正面**：Vast 的 SD 与 QEMU/gem5 的块设备有同一寄存器面；驱动只写一份；DMA 一致性规则与 `cfx_pmem` 同套，无需新模型。
- **负面/约束**：`spec/DADAO-12` 的 DMA 条款从「不设 per-cfx DMA」变为「有一个具名例外」，实现方须保证 `cfx_blk` 的 DMA 与 cache 维护时序；单请求意味着驱动须自行串行化并发访问（本节不定义锁）。
- **不变**：其它 cfx 仍不设 per-cfx DMA；`cfx_pmem` 的寄存器与语义不变；SBI 功能码、入参、返回值与调用约定不变（`cfx_blk` 不提供 SBI 服务，由设备驱动直接访问寄存器面）。

## 状态说明

四项 decision 的用户确认待记录；确认前本 ADR 保持 `Proposed`，不影响 `spec/DADAO-12` 已落地的寄存器表草案随任务审阅。确认后由用户授权把状态改为 `Accepted`。
