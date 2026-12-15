# m21-chipyard-057: wuqing 规格按 Gewu 复用接口对齐（T1 修订）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-049`（T1 规格）、`m21-chipyard-050`（可合入后执行，避免与规格文件双写者）；M22 `m22-chipyard-015`–`019`（Gewu 重整已合入）
**可并行分片**：否（只改文档；先于 051/054 接口实现）
**预估**：2–4 h（纯文档/ADR，不动 RTL）
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地（只读源码/文档；独立 worktree 写文档）

## 背景与口径

用户 2026-12-15 裁定：**Gewu 是多设计共用模块**，wuqing 与 wuming 都复用同一份 `dadao-gewu`；**对外接口应简单一致**，内部以 **MCP/寄存为主**（满足不同频率要求），尽量借鉴 RocketChip；现有设计在 wuming 已跑通，如需调整可同步修订。

`m21-chipyard-049` 已在 `docs/core-wuqing-microarch.md` §1.2/§5.6/§8 写了“全部 Gewu 交互 request/response 握手/MCP、禁止同拍组合直通”的笼统口径，与已合入的 Gewu 实际接口冲突（事实依据：`hdl/chipyard/patches/generators/dadao-gewu/.../GewuFile.scala.patch`、`docs/core-gewu-structure-rocket.md`、`WumingCore.scala.patch`）：

- `GewuFile` 读保持**组合读**（核已寄存 `addr.ha/cg/rc` → 同拍 `rdata`/`readOk`/`writeOk`/`permDenied`），访存/长操作由 Gewu 内部寄存/MCP 承担（PTW walk、cache 命中流水/refill、TLB A-D、PMA/DMA 等）；写 `wEn`/`wdata` 为提交拍输入。
- `excp`/`escape` 输入经 Gewu 寄存 1 拍提交，`redirect.valid/target/cause/...` 再寄存输出（wuming 用 `sRedir` holding 状态等待）。
- `intr.valid`（源 pending/mask 过滤后的寄存输出）/`intr.ack`/`intr.vector`/`intr.causeIp` 为异步中断接口；ack 后一拍提交入口帧，源 pending 仅软件 ack 清。
- 单 `addr` 端口读/写共用；核侧按级分时使用，冲突在核内 stall/排序；不新增 Gewu 多端口。

## 目标

1. 修订 `docs/core-wuqing-microarch.md`（只改 Gewu 相关规格段，不动已定的骨架/流水/裁定）：
   - §1.2 允许组合直通清单第 7 条：从“Gewu 端口禁止同拍组合直通；全部握手/MCP”改为“复用 `GewuFile` 简单一致接口：核已寄存 address 的同拍组合读（终点核寄存器）允许；长操作由 Gewu 内部 MCP/寄存承担；`excp`/`escape`/`redirect`/`intr` 按 Gewu 寄存提交/输出协议，核以 holding/边界状态等待，不假设同拍返回”；
   - §5.6/§8：改写为 Gewu 多设计共用、wuqing/wuming 复用同一接口；明确四项：cfx 组合读、单 `addr` 端口分级仲裁、`excp`/`escape` 事件脉冲 + `redirect.valid` 寄存等待（照 wuming `sRedir`）、`intr.valid/ack/vector/causeIp` 边界协议；保留“Gewu 架构写/异常在 WB 提交”“Gewu 非流水级”“长路径不跨模块组合直通”；
   - §5.5.2 异步中断：按 Gewu `intr.valid/ack` 寄存协议细化（核可在排空老指令/wbq 后再 ack；pending 保持，不丢；swym/边界不变量不变）；
   - §9/历史不改语义，只同步 Gewu 条款。
2. 同步 `.tao/adr/adr-0069-wuqing-microarchitecture.md` D3（Gewu 边界/接口复用口径）与状态说明（2026-12-15 裁定留痕）；不动 D1/D2/D4/D5 语义；`ADR-0068` 仅如涉 Gewu 共享接口表述需要才最小改。
3. 不改 `hdl/`、`sdd/`、任务书范围外文档；不改已确定的其他裁定（1A–7、异步中断不变量、频率/MCP 原则）。

## 验收

1. 文档逐条落实上述四项，且与现场 `GewuFile.scala.patch`/`WumingCore.scala.patch`/`docs/core-gewu-structure-rocket.md` 一致（给出源码/文档出处，不凭记忆）；不再出现“Gewu 交互全部 MCP/禁止同拍组合读”的冲突句式；仍保留“长路径不跨模块组合直通、内部 MCP/寄存”。
2. 可达 FAIL：`run.sh`（运行期证据目录内）检查关键条款存在与冲突句式清零；注入（把 §1.2 第 7 条改回“禁止同拍组合直通”或删除 `redirect` 等待条款）⇒ FAIL；`cp`+md5 还原回绿；`sdd/`、`hdl/` 变更集零改动。
3. 门控：`check-knowledge-refs`、`check-manifests-guard`、`check-index-blobs`、`check-task-number-refs` 等 rc=0；`docs/` 不新增任务号；完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审；不提交/不 push。

## 约束

- 只改 `docs/core-wuqing-microarch.md`、`.tao/adr/adr-0069-wuqing-microarchitecture.md`（必要时 `adr-0068`）、任务书。
- Gewu 代码与 wuming 本件不动；若发现必须改 Gewu 的接口冲突，写「待裁定」由主会话协调，不擅自改。
- Rocket 只结构参考，不复制代码。

## 待裁定

- 无新增（用户 2026-12-15 已裁定复用 Gewu 现有设计；如实现暴露共享接口缺口需协调同步修订时另记）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
