# m21-chipyard-054: wuqing Gewu 复用接入与异步中断边界（架构写迁 WB）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-049`（规格 T1）、`057`（Gewu 复用接口规格）、`051`/`052`/`053`（主干/MEM/WB 提交边界）；M22 `m22-chipyard-015`/`018`/`019`（Gewu 结构重整已合入）；同组件串行
**可并行分片**：否（`WuqingCore`/`WuqingWriteback`/`WuqingMemory` 与 Gewu 接口）
**预估**：16–24 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树）

## 背景与口径

用户 2026-12-15 补充裁定：**Gewu 是多设计共用模块**，wuqing 与 wuming 都复用同一份 `dadao-gewu` 设计；**对外接口应简单一致**，内部以 **MCP/寄存为主**（满足不同频率需求），尽量借鉴 RocketChip 设计；现有设计虽在 wuming 已跑通，如需调整可同步修订（不单为 wuqing 改私有接口）。据此本件按 Gewu 现有 `GewuFile`/外设接口复用接入（与 wuming 同协议），不另做 wuqing 专用 wrapper，不复制 Gewu 状态；发现接口/内部冲突时登记并协调（可同步改 Gewu + wuming 回归）。

用户 2026-12-14 裁定 3A 与异步中断/Gewu 口径：

- **3A**：照 Rocket 将**所有 Gewu 架构写（`trap`/`escape` 帧、`cfx2rc`）与异常提交统一到 WB**；MEM 只检测与传递；`cfx2rd` 读保留在 ID/EX；端口仲裁规则重写。
- **Gewu 复用（2026-12-15 裁定修正）**：Gewu 由 M22（`m22-chipyard-015`–`019`）重整，内部以寄存/MCP 为主（PTW/cache/DMA 等），对外接口简单一致、wuming 已跑通。wuqing **复用同一 `GewuFile` 协议**（不另造 wrapper）：
  - `GewuFile` 读保持组合读（核已寄存的 `addr` → `rdata`/`readOk`/`writeOk`/`permDenied`，同拍捕获到核寄存器；cfx 读属短路径，不强制 MCP）；写 `wEn`/`wdata` 在提交拍给出（GewuFile 寄存/提交）；
  - `excp`/`escape` 输入经 Gewu 寄存提交，`redirect.valid/target/cause` 为寄存输出：核在 WB 提交点发事件脉冲后进入 **holding/等待状态**（照 wuming `sRedir`），以 `gewu.io.redirect.valid` 的重定向输出为准，不在核内自算向量/帧；
  - `intr.valid`（源 pending/mask 过滤、寄存输出）/`intr.ack`/`intr.vector`/`intr.causeIp`：核在指令边界采样、满足边界不变量后给 `intr.ack` 并重定向到 `intr.vector`；入口帧 ack 后一拍提交；源 pending 仅软件 ack 清；
  - 单 `addr` 端口（读/写共用）由核按级分时使用（ID/EX cfx 读、WB 的 `cfx2rc`/异常/escape 写），核侧同拍冲突 stall/排序，不新增 Gewu 端口；
  - Gewu 内部长路径一律 MCP/寄存；wuming 与 wuqing 共同复用；如需为共享性/频率同步调整 Gewu（及 wuming 回归），走协调任务，保持两核接口一致。
- **异步中断**：只在指令边界进入；**不打断/不 flush/不 abort wbq**（老条目 FIFO 排空不丢不乱）；边界前老指令全部提交（含多目的写排空、MDU 退休、store 完成）；只按 `seq` 杀年轻状态；`swym` 期间不取中断；源 pending 仅软件 ack 清除（`DADAO-12 §5.3/§5.4`）；Tiny 目前 `gewu.io.intr` 绑死 0，但结构与规格须支持。

## 053/057 接口挂点与约束（必须保持；来自 053 验收与 057 规格）

1. **Gewu 写口挂点**：Gewu 架构写（`trap`/`escape` 帧、`cfx2rc`）以 053 的 WB `commit/commitBusy`、`resMatch`、`rasConflict` 为挂点：WB 提交拍发事件/写使能；holding 期间保持 `mem.io.hold` 含 `commitBusy` 继续挡住 MEM；Gewu 写口仍受 WB 写口「每 bank 每拍一写」约束，不绕过。
2. `cfxPortBusy`/`cfxWriteBusy` 从 MEM 侧改由 WB 侧 pending 驱动（参照 `fcsrBusy`/`raPending` 模板），并补 owner-tag/早清类断言。
3. `flushYoung/killSeq` 现为 `wbRedirect ? wb.io.in.bits.seq : mem.io.ctrlRedirectSeq` 二选一；异步中断需**第三源**（队列/仲裁）；只按 `seq` 杀年轻、不得 drop 已提交 wbq 条目（`wbq.io.pop.ready` 恒真，holding 态仍逐拍排空，可作「中断不 flush wbq」断言基线）；需保持只杀 `isYounger`。
4. **Gewu 复用协议（057 已合入规格）**：
   - `GewuFile` 读保持组合读（核已寄存 addr → 同拍 rdata/readOk/writeOk/permDenied 捕获到核寄存器）；写 `wEn`/`wdata` 提交拍输入；
   - `excp`/`escape` 输入经 Gewu 寄存提交，`redirect.valid/target/cause` 为寄存输出：核在 WB 提交点发事件脉冲后进入 holding 等待（照 wuming `sRedir`），以 `gewu.io.redirect.valid` 为准，不在核内自算向量/帧；
   - `intr.valid/ack/vector/causeIp`：核在指令边界满足 wbq 排空不变量后 ack/重定向；入口帧 ack 后一拍提交；源 pending 仅软件 ack 清；`swym` 不取中断；
   - 单 `addr` 端口读/写共用，核按级分时仲裁/冲突 stall，不新增 Gewu 端口；不造 wuqing 私有 wrapper/不复制 Gewu 状态；Gewu 内部长路径 MCP/寄存；如需改 Gewu（共享接口/内部）须协调同步修订并回归 wuming，不单方面改私有接口。
5. **输入绑定**：改 `WuqingMemory`/`WuqingCore`/`WuqingWriteback` 后必须从交付源重建 verilog+SoC sim，证据生成 SV/elab 日志同步；`run.sh` 必须做私有树新构建 SV 与证据 SV 逐 md5 对账（禁同源自比）与新建 sim 实跑全部证据。
6. 051/052/053 约束继续守住：`in.ready` WB 空才接受、`curValid/curDstInfo` 覆盖、`ctrlRedirectValid` 被 `wbRedirect` 屏蔽、三子块边界/struct_check 保持；`WuqingPipeHarness` 可保编译。
7. Tiny 无异步源（`gewu.io.intr.valid` 恒 0），结构与断言须支持：用 bench/harness 注入 pending/valid 或参数化测试验证，不得只测 Tiny 绑死路径。

## 目标

1. wuqing 核侧按 Gewu 现有接口复用接入（与 wuming 同协议，不造私有 wrapper）：`cfx2rd` 组合读 + 核寄存器捕获、`cfx2rc`/写口提交、`trap`/`escape` 事件脉冲 + `redirect` 寄存等待、`intr.valid/ack/vector/causeIp` 异步进入、单 `addr` 端口分级仲裁/冲突 stall；核侧不复制 Gewu 状态、不依赖 Gewu 内部组合长路径。
2. Gewu 架构写与异常提交统一到 WB：MEM 只产出检测/请求信息并随流水传到 WB；WB 在提交拍发出事件/写使能，等待 Gewu 寄存输出/redirect（holding 状态）；提交/退休顺序与 wbq/写口一致；不出现 MEM 直接写 Gewu 的路径。
3. 异步中断边界实现：不变量（上述）落为 RTL 机制与断言；实现“停发射→老指令全部提交/排空→杀年轻→发 Gewu `intr.ack` 并按 Gewu 寄存协议重定向 handler”；`swym` 原子；pending/ack 语义；与同步异常/`escape` 共用提交边界。
4. 验证长路径不跨模块组合直连（Gewu 内部 MCP/寄存；核侧允许已寄存 addr 的同拍组合读捕获到核寄存器）；记录 LUT/FF 与路径统计（不作频率目标）。

## 验收

1. 275/275 签名 + 40/40 trace 零差；专项：`trap`/`escape`/`cfx2rd`/`cfx2rc`/`cfxreg`/`cfxperm`、同步异常、MCP 等待多拍、异步源 timer/UART/DMA/BLK（若平台源可用；至少 bench/定向注入 pending）、每拍相位来中断、多目的 wbq 排空中来中断、`swym` 期间中断、pending ack、MDU 在飞时中断/异常。
2. 断言：tag ≤ 提交界 wbq 条目永不丢/乱序；中断不 flush wbq；handler 进入前老指令已提交；年老/年轻 kill 正确；FCSR 不被年轻写；注入（中断 flush wbq、未排空进 handler、Gewu 接口违反寄存协议/长路径组合直连、MEM 写帧）逐条红；`cp`+md5 还原回绿。
3. 周期：逐镜像拍数记录（T7 重标）；功能零差硬判据；MCP 等待拍数按实测记录。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；不改 `sdd/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 chipyard wuqing 补丁（+ Gewu 补丁仅在 M22 已合入接口需要的最小适配，且不越 M22 范围）+ `docs/core-wuqing-microarch.md` + `changelog.md` + 任务书；不复制 Rocket 代码。
- 组件补丁私有树 `make_patch`；证据脚本运行期证据目录 `run.sh`；后台/日志/`*_EXIT`。

## 待裁定

- 无（2026-12-15 用户已裁定复用 Gewu 现有设计；若实现中发现必须调整 Gewu 接口/内部以兼容 wuqing 与 wuming，登记后由主会话协调同步修订，不单方面改私有接口）。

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
