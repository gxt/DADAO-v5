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

现状阻断点：`spec/DADAO-12 §4.8` 明确「不设 per-cfx DMA」；保留 cfx 文本写「6–14、16–31、33–60」。本任务把已定口径落成 spec + 合约，并给出**寄存器表草案**供用户逐条确认；**不自行拍板未定项、不升版本号**。

## 目标

1. `spec/DADAO-12` 新增 `cfx_blk` 节（放在 cfx 专有节同一层级），写清：块设备层职责边界、INFO/READ/WRITE/FLUSH 命令语义、容量与 flags、单请求模型、错误分类。
2. 修订 `§4.8` 的 DMA 条款：保留「`cfx_pmem` 的 DMA」原样，增加 `cfx_blk` 例外；一致性规则与 `cfx_pmem` 同套（START 前 `clean`、DONE 后 `invalidate`、`BUSY` 期间可见性、`fence` 不替代、硬件不 snoop）。
3. 寄存器表草案（cg8+ 与 cg16）：命令/参数（LBA、扇区数、DMA 地址）、INFO 多字段读取、状态/错误、`cg16` mask/pending/ack；给出 64 位字段的大端高低位顺序与 `BUSY` 期间写忽略规则。
4. 更新 cfx 合约生成物与保留区间：`.tao/contracts/contract-cfx-aliases.md` 用生成器重生成；保留区间文本改为「34–60」；`contracts/` 侧合法性/别名投影按 `cfx_allocation.py` 派生，不写死编号。
5. 起草 `.tao/adr/adr-0070-cfx-blk.md`（状态 `Proposed`）：记录「cfx_blk 自带 DMA（相对 §4.8 的例外）」「编号 33」「不采用 virtio」「单请求无队列」四项决定及理由；decision 逐条经用户确认后才可 `Accepted`。
6. **版本号保持不动**：`spec/` 与合约的版本号升级须用户明确认可；未认可前只改内容，并在任务书「待裁定」列明待确认项。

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
7. 版本号未变（`git diff spec/ .tao/contracts/` 中无版本号改动）；`check-spec-drift` 结果如实记录（若因内容改动而红，写明是「版本待认可」的预期红，不静默改号）。
8. `make check-tasks`、`make check-knowledge-refs`、`make check-dirs` 真实 rc=0；完成区不写运行期路径。

## 约束

- **不自行裁定**：寄存器 cg/rc 分配、INFO 多字段读取方式、FLUSH 无写缓存语义、LBA 宽度、错误码表等，写成「草案 + 待裁定」，由主会话转达用户逐条确认。
- 只改 `spec/DADAO-12`、`.tao/contracts/contract-cfx-aliases.md`（生成）、`.tao/adr/adr-0070-cfx-blk.md`、必要的生成器输入；不改实现代码。
- 提交在本任务分支，不 push；完成区 ≤30 行。

## 待裁定（草案交付时逐条列出，不得静默选定）

1. 寄存器 cg/rc 分配（cg8+ 与 cg16 的具体编号）。
2. INFO 多字段的读取方式（单「字段选择 + 数据」寄存器，还是按固定顺序连读）。
3. `FLUSH` 对无写缓存设备的返回语义（立即成功 vs 仍下发介质 flush）。
4. LBA 宽度（32 位 vs 64 位）与容量上限。
5. 单次最大传输扇区数是否由 INFO 值约束设备侧校验。
6. `ERROR`/`ERR_CODE` 的完整位表（请求错误 / 介质错误各占哪些位）。
7. 是否需要 `cfx_blk_exist` / `version` 专用寄存器（cg7 已有通用 `cfx_id`/`version`）。
8. `spec/` 与合约的版本号升级（须用户认可）。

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
