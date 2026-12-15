# m21-chipyard-057: wuqing 规格按 Gewu 复用接口对齐（T1 修订）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-049`（T1 规格）、`m21-chipyard-050`（可合入后执行，避免与规格文件双写者）；M22 `m22-chipyard-015`–`019`（Gewu 重整已合入）
**可并行分片**：否（只改文档；先于 051/054 接口实现）
**预估**：2–4 h（纯文档/ADR，不动 RTL）
**档位**：小改（复核 ≤20 min）
**状态**：已验证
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
2. 同步 `.tao/adr/adr-0069-wuqing-microarchitecture.md` D3（Gewu 边界/接口复用口径）与状态说明（2026-12-15 裁定留痕）；D1/D5 语义不变；D2/D4 仅同步 Gewu 接口措辞（语义不变）；`ADR-0068` 仅如涉 Gewu 共享接口表述需要才最小改。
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

**测试结果**：运行期证据目录内的 `run.sh`：`SUMMARY: PASSES=7 FAILS=0 injections=2/2`（默认条款检查 rc=0；两次注入均 FAIL、`cp`+md5 还原回绿）。门控 `check-knowledge-refs`、`check-manifests-guard`、`check-index-blobs`、`check-task-number-refs` 均 rc=0。
**修改文件**：`docs/core-wuqing-microarch.md`；`.tao/adr/adr-0069-wuqing-microarchitecture.md`；本任务书。
**验收结果**：`run.sh` 逐项 PASS（四项接口条款、冲突句式 10 模式计数 0、`hdl/`+`sdd/` 改动 0、改集仅 docs/ADR/任务书、docs 无新增任务号）；注入 1（§1.2 第 7 条改回 `**禁止**同拍组合直通`）冲突计数 2、FAIL；注入 2（删 `redirect` 寄存等待条款）条款缺失、FAIL；还原 md5 一致并回绿。源码对账：`GewuFile.scala.patch` 的 `excpValidR`/`redirectValidR`/`io.intr.ack` 与 `WumingCore.scala.patch` 的 `sRedir`/`gewu.io.redirect.valid` 均命中。
**新发现/坑**：`GewuFile` 实读为组合 `rdata`/`readOk`/`writeOk`/`permDenied`，`excp`/`escape` 经 `excpValidR`/`escapeValidR` 寄存后提交帧并由 `redirectValidR` 寄存输出，核侧 `sRedir` 等待；`intr.ack` 在 `intrValid` 拍触发 `intrCommitR` 下一拍提交入口帧，源 pending 不清。建议沉淀：wuqing 规格 §1.2/§5.5.2/§5.6/§8 已按共享 `GewuFile` 复用接口对齐（2026-12-15 用户裁定）。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：`docs/core-wuqing-microarch.md`（§1.1/§1.2/§2.3/§2.6/§3/§4/§5.5/§5.6/§6/§7/§8/§9/附录 A）与 `ADR-0069` D2/D3/D4/Consequences/状态说明。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 ADR 状态说明 2026-12-14 段仍写「核侧全 request/response 握手」 | ✅已修 | 改为接口口径并指向 2026-12-15 修订 | `run.sh` 冲突句式计数 0（10 模式） |
| F2 docs §1.2 边界条目 3/§2.6 提交判定/§4.1 WB 仍残留「Gewu 握手」 | ✅已修 | 改为「Gewu 寄存提交/`redirect` 等待」/复用接口 | 全库 grep + `run.sh` PASS |
| F3 `run.sh` 冲突模式未覆盖加粗 `**禁止**同拍组合直通`，首轮注入仅靠条款缺失判 FAIL | ✅已修 | 模式加 `**禁止**同拍组合直通` 与 `MCP/握手 stall`；复跑注入 | 注入段 `FAIL: conflict phrases zero (expected=0 actual=2)`，还原回绿 |
| F4 检查条款须与现场源码一致（不凭记忆） | ✅已修 | §5.6/§8 引 `GewuFile` 组合读、`excpValidR`/`escapeValidR`、`redirectValidR`、`intr.ack` 与 `docs/core-gewu-structure-rocket.md §3.3` | `run.sh` 源码指针 6 项 PASS |

自审判决：全部 finding 已修，无未修项；冲突句式清零、四条接口条款与源码对账一致、`hdl/`/`sdd/` 零改动、任务书状态更新为 `待验收`。

#### 第 1 轮 reviewer 验收

**快照对账**：验收前后 `git status --porcelain -uall` 均为 3 行（`docs/core-wuqing-microarch.md`、`.tao/adr/adr-0069-wuqing-microarchitecture.md`、本任务书），`git diff --stat` = 3 files changed / +77 / −62；`BASE=$(git merge-base HEAD master)` = `31d2d99e9` = HEAD，`master..HEAD` 0 提交、未 push；`adr-0068`、`hdl/`、`sdd/` 零改动。与完成区「修改文件」3 项逐项一致。

**重跑记录（命令均在仓库根、相对路径）**
1. `bash 运行期证据目录内 run.sh` → `SUMMARY: PASSES=7 FAILS=0 injections=2/2`，`EXIT=0`（与完成区数字一致）；注入 1 `FAIL: conflict phrases zero (expected=0 actual=2)`、注入 2 `FAIL: section 5.6 .../doc cites gewu structure rocket missing`，两段 `INJ[..]: PASS injected_rc=1 restored_rc=0`，还原后 md5 与注入前相等。
2. 在主工作树执行同一 `run.sh` → `run.sh: refusing to run in the main worktree`、`MAIN_RC=2`（先于任何写盘拒绝，主树 `git status` 无变化）。
3. **reviewer 独立注入 3 次（自选，非 engineer 指定）**：① §5.6「入口帧由 Gewu 在 ack 后一拍提交」→「ack 当拍即提交」⇒ `FAIL: section 5.6 ack commits frame next cycle`、`SUMMARY: PASSES=3 FAILS=4`、`RC=1`；`cp` 还原 md5 相等 ⇒ 回 `PASSES=7 FAILS=0`。② 临时探针文件入 `hdl/` ⇒ `FAIL: hdl/ and sdd/ unchanged (actual=1)` + `change-set subset ... unexpected=1`，删除后复绿。③ docs 追加 `m21-chipyard-999` ⇒ `FAIL: docs no new task numbers (actual=1)`、`RC=1`，还原回绿。
4. 门控 `make check-knowledge-refs` / `check-manifests-guard` / `check-index-blobs` / `check-task-number-refs` 均 `rc=0`；`python3 tools/infra/check_task_number_refs.py --root .` → `PASS (0 hits)`。
5. L1 `make check` → `check_test_artifacts: FAIL (1 problem)`（测试产物顶层 3 个未归属目录）；主工作树同命令 `[FAIL]` 行**逐行相同**（`diff` rc=0）⇒ 基线/环境红，非本件交付物（本件仅 3 个文档）。

**源码/文档对账（现场核，不凭记忆）**：`GewuFile.scala.patch` 单 `addr` bundle（注释 `one cfx2 read or write per cycle`）、`io.rdata/readOk/writeOk/permDenied` 为组合 `:=`、`excpValidR/escapeValidR` 寄存、`redirectValidR := excpValidR || escapeCommit` 驱动 `io.redirect.valid`、`intrCommitR := io.intr.ack && io.intr.valid` 下一拍提交帧、源 pending 只由 ack 清；`WumingCore.scala.patch` `sRedir` + `is(sRedir){ when(gewu.io.redirect.valid) ...}`、`gewu.io.intr.ack/causeIp/vector`；`docs/core-gewu-structure-rocket.md §3.3`「读保持组合、写提交 1 拍、redirect/intr 寄存输出」。文档 §1.1/§1.2/§2.3/§2.6/§4.2/§5.5.1/§5.5.2/§5.6/§6.2/§6.3/§7 S17/§8/§9/W12/W14/附录 A 与之相符；`grep`「核侧所有 Gewu 交互 / Gewu 全握手 / 全部握手/MCP / 禁止同拍组合直通」在 `docs/`+`.tao/adr/` **0 命中**；「长路径不跨模块组合直通」「内部 MCP/寄存」在 §1.1/§5.6/§6.2/§8 保留。

**裁定落实**：2026-12-15 五点（多设计共用、对外接口简单一致、内部以 MCP/寄存为主、借鉴 Rocket、可同步修订）在 §1.1/§5.6/§8 与 ADR-0069 D3+状态说明逐项落文字；D3 增「2026-12-15 修订」①–④ 并保留 Gewu 非流水级、架构写/异常 WB 提交、长路径不跨模块直通、内部 MCP/寄存；D1、D5 逐字未动；D2 仅 `cfx2rd` 一句、D4 仅「Gewu 侧接口」一句同步（状态说明已披露），频率/五功能段/首期范围语义未变；附录 A 1A/2A/4A/5A/6/7/8 与 §5.5.2 不变量 1/2/4/5/8 未动，仅 3A/9 的 Gewu 接口措辞与 §5.5.2 第 3/6/7 条同步；S9/S11 不同源登记未动；`ADR-0068` 未改。

**非阻断 finding（记档，不返工）**：① 任务书「D1/D2/D4/D5 语义不变」与实际 D2/D4 措辞改动字面略冲（状态说明已如实披露、语义未变）；② `m21-chipyard-049` 任务书第 9 条仍写「核侧所有 Gewu 交互以 request/response 握手」（历史任务书，建议收尾补一句「已由本件修订」）；③ `m21-chipyard-054` 任务书第 31/32 行仍见「Gewu MCP 进入 / 边界全寄存/MCP」旧措辞（其第 14/19/20/29 行已按 2026-12-15 裁定更新）。

**判决：Accepted** —— 快检查全量重跑 + 3 次独立注入红/还原绿 + 源码对账 + 变更集/门控/状态全过（纯文档，无长跑证据）。`m21-chipyard-051`（ID/EX/MEM 主干与冒险 Rocket 化）依赖 `049`/`050` 均已合入、任务书内无冲突 Gewu 表述 ⇒ **可派**。
