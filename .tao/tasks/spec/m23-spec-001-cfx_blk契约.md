# m23-spec-001: cfx_blk（cfxha 33）契约与寄存器表草案

**模块**：spec
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否（单点契约改动；与 `m23-userland-001` 无文件交集，可并行）
**预估**：8–16 h
**档位**：大改/契约（复核 ≤60 min）
**状态**：待开始

## 背景

M23 已定 `cfx_blk` 口径（见 `.tao/knowledge/milestones-m23.md`「`cfx_blk` 已定口径」）：

- 块设备层、编号 `cfxha = 33`；SD 协议在设备侧（QEMU/gem5/FPGA 各自实现）。
- 扇区大小由 `INFO` 上报；INFO 返回扇区大小 + 总扇区数 + flags（只读/可移除/写保护）+ 单次最大传输扇区数。
- 命令集首期 `INFO / READ / WRITE / FLUSH`，单请求、无队列。
- **自带 DMA**；地址 56 位 PA、8 字节对齐；长度 = 扇区数 × 扇区大小。
- 完成通知 = 状态位（BUSY/DONE/ERROR）+ `cg16` 中断（mask/pending/ack，异步进 `cfx_hart`）。
- 错误 = `ERROR` + `ERR_CODE` 分两类 one-hot（请求错误 / 介质错误）。

现状阻断点：`spec/DADAO-12 §4.8` 明确「不设 per-cfx DMA」；保留 cfx 文本写「6–14、16–31、33–60」。**用户 2026-12-08 已逐条裁定 8 项口径（见下节），本任务只落已定口径；具体 rc 编号/位名/命令字编码由本任务草案化，审阅时确认。**

## 已定口径（用户 2026-12-08 逐条裁定，不得改动）

1. 寄存器布局 = **`cg8`（INFO/几何：`exist`、扇区大小、总扇区数、flags、最大传输）+ `cg15`（命令/DMA：LBA、扇区数、DMA 地址、命令+START、status/err）+ `cg16`（中断 mask/pending/ack）**，与 `cfx_pmem` 同构。
2. INFO 的 4 个值 = **固定字段寄存器**（INFO START 后设备装入 `cg8` 固定 rc，CPU 直接读）。
3. `FLUSH` = **介质 flush**（之前写命令落介质后 DONE；无写缓存可立即 DONE）。
4. LBA = **64 位**（`cg15` 两个 rc：lo/hi；当前 SD 只填低 32 位）。
5. INFO 上报的最大传输扇区数 = **设备硬校验**（count 超限 ⇒ 请求错误、不启动）。
6. `ERR_CODE` = **单寄存器双位段**：bit0–7 请求错误 one-hot、bit8–15 介质错误 one-hot。
7. `cg8 rc0 = exist`（与 uart/pmem 一致）；`version` 用 `cg7` 通用寄存器，不另设。
8. **版本号升 0.8.5-rc**：`DADAO-12` 与 `DADAO-22`（SBI）同号；各册文末补变更记录；`README.md` 版本表同步。

## 目标

1. `spec/DADAO-12` 新增 `cfx_blk` 节（放在 cfx 专有节同一层级），写清：块设备层职责边界、INFO/READ/WRITE/FLUSH 命令语义、容量与 flags、单请求模型、错误分类。
2. 修订 `§4.8` 的 DMA 条款：保留「`cfx_pmem` 的 DMA」原样，增加 `cfx_blk` 例外；一致性规则与 `cfx_pmem` 同套（START 前 `clean`、DONE 后 `invalidate`、`BUSY` 期间可见性、`fence` 不替代、硬件不 snoop）。
3. 寄存器表草案（`cg8`/`cg15`/`cg16`）：命令/参数（LBA、扇区数、DMA 地址）、INFO 固定字段、状态/错误、`cg16` mask/pending/ack；给出 64 位字段的大端高低位顺序与 `BUSY` 期间写忽略规则。
4. 更新 cfx 合约生成物与保留区间：`.tao/contracts/contract-cfx-aliases.md` 用生成器重生成；保留区间文本改为「34–60」；`contracts/` 侧合法性/别名投影按 `cfx_allocation.py` 派生，不写死编号。
5. 起草 `.tao/adr/adr-0070-cfx-blk.md`（状态 `Proposed`）：记录「cfx_blk 自带 DMA（相对 §4.8 的例外）」「编号 33」「不采用 virtio」「单请求无队列」四项决定及理由；decision 逐条经用户确认后才可 `Accepted`。
6. **版本号升 `0.8.5-rc`**：`DADAO-12` 与 `DADAO-22` 同步；两册文末各补变更记录（SBI 侧写「随 SEE 组升号，语义不变」）；`README.md`「当前版本号」表把 SEE/SBI 在研版本改为 `0.8.5-rc`；`.tao/contracts/contract-see*.md` 的版本投影同步。

## 接口规范

- 输入：`.tao/knowledge/milestones-m23.md` 的已定口径；`spec/DADAO-12` 现有 cfx 章节与 §4.8；`.tao/adr/` 现有格式。
- 输出：`spec/DADAO-12` 的 `cfx_blk` 节与 §4.8 修订；重生成的 `.tao/contracts/contract-cfx-aliases.md`；`adr-0070`（Proposed）；寄存器表草案（正文 + 待裁定清单）。
- 约束：不改 QEMU/gem5/内核/`userland/`；不改已 Accepted ADR；不手改生成物；改动须过 `check-cfx-aliases` / `check-cfx-alias-table` / `check-legality-invariants` / `check-contract-spec-facts`。

## 验收标准（逐条贴真实 rc/输出）

1. `make check-cfx-aliases` rc=0（含 `cfx_allocation.py --self-test`）；`make check-cfx-alias-table` rc=0；`make check-legality-invariants` rc=0。
2. 生成器重跑后 `git diff` 只含预期文件；手改生成物 0 处（`cfx-aliases.md` 头部的 AUTO-GENERATED 标记保留）。
3. 保留区间断言：`cfxha 33` 已分配、`34–60` 保留；`trap`/`escape` 到 33 合法、到 34 仍 ILLI（给出探针/gate 输出）。
4. 寄存器表草案完整性：`INFO/READ/WRITE/FLUSH` 四个命令各有参数/状态/错误路径；`cg16` 位定义与 `cfx_pmem` 同构（mask/pending/ack）。
5. DMA 条款：§4.8 原文的「不设 per-cfx DMA」与 `cfx_blk` 例外同时可见；一致性规则四要素（clean 时机、invalidate 时机、BUSY 可见性、fence 不替代）逐条在正文出现。
6. **可达 FAIL ≥2 路**：① 把保留区间文本写回「33–60」⇒ `check-cfx-aliases` 红（`cp`+md5 还原后回绿）；② 把 `cfx_blk` 编号改为已占用的 61 ⇒ 冲突断言红；均贴注入前后输出。
7. 版本号 = **`0.8.5-rc`**，且 `DADAO-12`/`DADAO-22` 同号；两册文末变更记录与 `README.md` 版本表一致；`make check-spec-drift` rc=0（若红，逐条给出原因，不静默改号）。
8. `make check-tasks`、`make check-knowledge-refs`、`make check-dirs` 真实 rc=0；完成区不写运行期路径。

## 约束

- **已定口径不得改**（见「已定口径」8 条）；只可草案化具体 rc 编号、错误位名、命令字编码等机械细节。
- 只改 `spec/DADAO-12`、`.tao/contracts/contract-cfx-aliases.md`（生成）、`.tao/adr/adr-0070-cfx-blk.md`、必要的生成器输入；不改实现代码。
- 提交在本任务分支，不 push；完成区 ≤30 行。

## 待裁定（只剩机械细节，草案化后随审阅确认）

1. `cg8`/`cg15`/`cg16` 内每个字段的具体 rc 编号。
2. `ERR_CODE` 各错误位的命名与位序（请求错误 bit0–7、介质错误 bit8–15 的位段已定）。
3. `flags` 的位定义（只读/可移除/写保护）。
4. `cg15` 命令字的 opcode 编码（INFO/READ/WRITE/FLUSH + START）。
5. 64 位字段（总扇区数、LBA、DMA 地址）在 rc 对中的高低位顺序。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
